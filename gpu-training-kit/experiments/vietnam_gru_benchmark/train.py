"""Independent GRU benchmark on published Vietnam data; NOT NEXT24H validation."""
import argparse
import copy
import hashlib
import io
import json
import random
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_auc_score)
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

COMMIT = '18d3836e8d70b7d03449eab8f9874a01ddf4a424'
ZIP_SHA = '69b29dbc66b02e3bfaf184adebae1510d1959cc0e199ce80577ab9153e1ebe88'
URL = f'https://raw.githubusercontent.com/spacekatze/vietnam-gru/{COMMIT}/data-and-scripts.zip'
MEMBER = '0_Data/vietnam_dataMatrix_modelling2.csv'
STATIC = ['area', 'reliefMax', 'reliefSD', 'slopeMax', 'slopeSD', 'slopeME',
          'plancurME', 'profcurvME', 'fautltDiME', 'sinAspME', 'sinAspSD', 'cosAspME', 'cosAspSD']
RAIN = [f'F{i}_{kind}' for i in range(17, 31) for kind in ('max', 'sum')]
CAUTION = ('Published author labels and retrospective rainfall windows; occurrence dates may '
           'represent multi-day inventories, zero labels are not independently monitored negatives. '
           'No coordinates/as-issued input times supplied in this matrix. Results do not establish '
           'NEXT24H forecast skill or nationwide Vietnam performance.')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(zip_path, out):
    if not zip_path.exists():
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        response = requests.get(URL, timeout=120)
        response.raise_for_status()
        assert hashlib.sha256(response.content).hexdigest() == ZIP_SHA, 'Source hash mismatch'
        zip_path.write_bytes(response.content)
    assert sha(zip_path) == ZIP_SHA, 'Source hash mismatch'
    with zipfile.ZipFile(zip_path) as archive:
        source = archive.read(MEMBER)  # Read only the audited CSV, never execute downloaded code.
    df = pd.read_csv(io.BytesIO(source))
    assert df.shape == (2759, 89) and df.keep.eq('Y').all()
    assert df.landslide.value_counts().to_dict() == {0: 1587, 1: 1172}
    assert not df.duplicated(['su_ID', 'eventDate']).any()
    df['date'] = pd.to_datetime(df.eventDate, format='%d/%m/%y')
    assert set(df.date.dt.year) == {2017, 2018, 2020}
    df['split'] = df.date.dt.year.map({2017: 'train', 2018: 'val', 2020: 'test'})
    # Retain a repeated slope unit only in its latest partition. Earlier copies are excluded.
    excluded = []
    seen = set()
    for split in ('test', 'val', 'train'):
        current = df[df.split == split]
        overlap = current.su_ID.isin(seen)
        excluded.extend(current.index[overlap].tolist())
        seen.update(current.su_ID)
    df['excluded_cross_partition_unit'] = df.index.isin(excluded)
    df['source_row'] = np.arange(len(df))
    df[['source_row', 'su_ID', 'inventory', 'eventDate', 'landslide', 'split',
        'excluded_cross_partition_unit']].to_csv(out / 'split_manifest.csv', index=False)
    used = df[~df.excluded_cross_partition_unit].copy()
    parts = [used[used.split == split] for split in ('train', 'val', 'test')]
    for i, a in enumerate(parts):
        assert set(a.landslide) == {0, 1}
        assert np.isfinite(a[STATIC + RAIN].to_numpy(dtype=float)).all()
        assert (a[RAIN].to_numpy() >= 0).all()
        for b in parts[i+1:]:
            assert not set(a.su_ID) & set(b.su_ID)
            assert not set(a.inventory) & set(b.inventory)
            assert (b.date.min() - a.date.max()).days > 30
    rain_scaler, static_scaler = StandardScaler(), StandardScaler()
    rain_scaler.fit(np.log1p(parts[0][RAIN].to_numpy().reshape(-1, 2)))
    static_scaler.fit(parts[0][STATIC])
    arrays = []
    for part in parts:
        rain = rain_scaler.transform(np.log1p(part[RAIN].to_numpy().reshape(-1, 2)))
        arrays.append((rain.reshape(-1, 14, 2).astype('float32'),
                       static_scaler.transform(part[STATIC]).astype('float32'),
                       part.landslide.to_numpy(dtype='float32')))
    manifest = {'source_url': URL, 'source_repository_commit': COMMIT, 'source_zip_sha256': ZIP_SHA,
        'source_csv_sha256': hashlib.sha256(source).hexdigest(),
        'source_rows': len(df), 'excluded_earlier_partition_rows': len(excluded),
        'counts': {split: {'rows': len(part), 'positive': int(part.landslide.sum()),
                    'source_zero': int((part.landslide == 0).sum()),
                    'inventory_ids': sorted(int(x) for x in part.inventory.unique())}
                   for split, part in zip(('train', 'val', 'test'), parts)},
        'rain_features_in_source_index_order': RAIN, 'static_features': STATIC,
        'rain_time_order': 'F17 through F30, following author notebook; actual issue-time alignment unverified',
        'preprocessing': 'log1p nonnegative rain, then per-channel standardization; all scalers fit train only',
        'scalers': {'rain_mean': rain_scaler.mean_.tolist(), 'rain_scale': rain_scaler.scale_.tolist(),
                    'static_mean': static_scaler.mean_.tolist(), 'static_scale': static_scaler.scale_.tolist()},
        'license': 'No explicit repository license found; retain source separately, do not redistribute as licensed open data',
        'split_manifest_sha256': sha(out / 'split_manifest.csv'), 'caution': CAUTION,
        'verified_next24h_training_ready': False}
    (out / 'data_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return arrays, parts, manifest


class RainTerrainGRU(nn.Module):
    def __init__(self):
        super().__init__()
        self.gru = nn.GRU(2, 24, batch_first=True)
        self.static = nn.Sequential(nn.Linear(len(STATIC), 16), nn.ReLU())
        self.head = nn.Sequential(nn.Linear(40, 16), nn.ReLU(), nn.Linear(16, 1))

    def forward(self, rain, static):
        _, hidden = self.gru(rain)
        return self.head(torch.cat((hidden[-1], self.static(static)), dim=1)).squeeze(1)


def evaluate(y, probability, threshold):
    matrix = confusion_matrix(y, probability >= threshold, labels=[0, 1])
    tn, fp, fn, tp = matrix.ravel()
    return {'average_precision': float(average_precision_score(y, probability)),
        'roc_auc': float(roc_auc_score(y, probability)), 'prevalence': float(y.mean()),
        'predicted_positive_fraction': float(np.mean(probability >= threshold)),
        'false_positive_rate': float(fp/max(fp+tn, 1)),
        'threshold': float(threshold), 'confusion_matrix_tn_fp_fn_tp': matrix.tolist(),
        'precision': float(tp/max(tp+fp, 1)), 'recall': float(tp/max(tp+fn, 1))}


def choose_threshold(y, probability):
    precision, recall, thresholds = precision_recall_curve(y, probability)
    f1 = 2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1], 1e-12)
    return float(thresholds[int(np.argmax(f1))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument('--source-zip', type=Path, default=here / 'source/data-and-scripts.zip')
    parser.add_argument('--out', type=Path, default=here / 'outputs')
    parser.add_argument('--device', choices=['auto', 'cpu', 'cuda'], default='auto')
    parser.add_argument('--epochs', type=int, default=40)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--omit-fault-distance', action='store_true',
                        help='Controlled ablation: zero the standardized fault-distance channel in all partitions.')
    parser.add_argument('--validation-only', action='store_true',
                        help='Development experiment: never predict or evaluate the test partition.')
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error('--epochs must be positive')
    if args.validation_only and (args.out / 'test_predictions.csv').exists():
        parser.error('Validation-only requires an output folder without old test predictions; choose a new --out.')
    args.out.mkdir(parents=True, exist_ok=True)
    arrays, parts, manifest = prepare(args.source_zip, args.out)
    if args.omit_fault_distance:
        for rain, static, y in arrays:
            static[:, STATIC.index('fautltDiME')] = 0
        manifest['inactive_static_features'] = ['fautltDiME']
        manifest['ablation'] = 'Standardized fault-distance input set to zero in every partition; source values unchanged.'
        (args.out / 'data_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest['counts']), flush=True)
    if args.prepare_only:
        return
    random.seed(42); np.random.seed(42); torch.manual_seed(42)
    torch.set_num_threads(4)
    device = 'cuda' if args.device == 'auto' and torch.cuda.is_available() else args.device
    device = 'cpu' if device == 'auto' else device
    if device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA requested but unavailable; install the correct GPU PyTorch build.')
    if device == 'cuda':
        torch.cuda.manual_seed_all(42)
    tensors = [tuple(torch.from_numpy(a) for a in row) for row in arrays]
    train_loader = DataLoader(TensorDataset(*tensors[0]), batch_size=64, shuffle=True,
                              generator=torch.Generator().manual_seed(42))
    model = RainTerrainGRU().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=.001)
    ytrain = arrays[0][2]
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(float((1-ytrain).sum()/ytrain.sum()), device=device))

    def predict(row):
        model.eval()
        with torch.no_grad():
            return torch.sigmoid(model(row[0].to(device), row[1].to(device))).cpu().numpy()

    best_score, best_state, best_epoch, history = -1, None, 0, []
    for epoch in range(1, args.epochs+1):
        model.train()
        total_loss = 0.
        for rain, static, y in train_loader:
            optimizer.zero_grad()
            loss = criterion(model(rain.to(device), static.to(device)), y.to(device))
            assert torch.isfinite(loss)
            loss.backward(); optimizer.step()
            total_loss += loss.item()*len(y)
        val = predict(tensors[1])
        score = float(average_precision_score(arrays[1][2], val))
        history.append({'epoch': epoch, 'train_loss': total_loss/len(ytrain), 'val_average_precision': score})
        if score > best_score:
            best_score, best_state, best_epoch = score, copy.deepcopy(model.state_dict()), epoch
        if epoch == 1 or epoch % 5 == 0:
            print(json.dumps(history[-1]), flush=True)
        if epoch-best_epoch >= 8:
            break
    model.load_state_dict(best_state)
    val = predict(tensors[1])
    test = None if args.validation_only else predict(tensors[2])
    threshold = choose_threshold(arrays[1][2], val)
    # Identical holdout and preprocessing for a simple baseline; test is never used to select the model.
    flat = [np.concatenate((a.reshape(len(a), -1), b), axis=1) for a,b,y in arrays]
    baseline = LogisticRegression(max_iter=2000, class_weight='balanced', random_state=42)
    baseline.fit(flat[0], arrays[0][2])
    baseline_val = baseline.predict_proba(flat[1])[:, 1]
    baseline_test = None if args.validation_only else baseline.predict_proba(flat[2])[:, 1]
    metrics = {'mode': 'PUBLISHED_LABEL_RETROSPECTIVE_BENCHMARK', 'caution': CAUTION,
        'device': device, 'torch_version': torch.__version__, 'seed': 42,
        'best_epoch_by_validation_ap': best_epoch, 'epochs_completed': len(history),
        'validation': evaluate(arrays[1][2], val, threshold),
        'logistic_baseline_validation': evaluate(arrays[1][2], baseline_val,
                               choose_threshold(arrays[1][2], baseline_val)),
        'evaluation_scope': 'VALIDATION_ONLY_TEST_NOT_SCORED' if args.validation_only else 'VALIDATION_AND_TEST',
        'inactive_static_features': manifest.get('inactive_static_features', []),
        'verified_next24h_forecast_evaluation': False}
    if not args.validation_only:
        metrics['test'] = evaluate(arrays[2][2], test, threshold)
        metrics['logistic_baseline_test'] = evaluate(arrays[2][2], baseline_test,
                               choose_threshold(arrays[1][2], baseline_val))
    checkpoint = {'model_state': {k:v.cpu() for k,v in best_state.items()},
                  'data_manifest': manifest, 'threshold_from_validation': threshold,
                  'mode': metrics['mode']}
    torch.save(checkpoint, args.out / 'gru_benchmark.pt')
    model.load_state_dict(torch.load(args.out / 'gru_benchmark.pt', map_location=device, weights_only=True)['model_state'])
    assert np.allclose(predict(tensors[1]), val), 'Checkpoint round-trip mismatch'
    prediction = parts[1][['source_row', 'su_ID', 'inventory', 'eventDate', 'landslide']].copy()
    prediction['gru_score'] = val.astype(np.float64)
    prediction['logistic_score'] = baseline_val
    prediction['gru_predicted_label'] = (val >= threshold).astype(np.int8)
    prediction.to_csv(args.out / 'validation_predictions.csv', index=False)
    if not args.validation_only:
        assert np.allclose(predict(tensors[2]), test), 'Test checkpoint round-trip mismatch'
        prediction = parts[2][['source_row', 'su_ID', 'inventory', 'eventDate', 'landslide']].copy()
        prediction['gru_score'] = test.astype(np.float64)
        prediction['logistic_score'] = baseline_test
        prediction['gru_predicted_label'] = (test >= threshold).astype(np.int8)
        prediction.to_csv(args.out / 'test_predictions.csv', index=False)
    (args.out / 'history.json').write_text(json.dumps(history, indent=2), encoding='utf-8')
    (args.out / 'metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
    print(json.dumps(metrics, indent=2), flush=True)


if __name__ == '__main__':
    main()
