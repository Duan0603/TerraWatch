"""CNN1D + static/forecast MLP. Explicit splits; no synthetic fallback."""
import argparse
import copy
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from sklearn.ensemble import HistGradientBoostingClassifier

STATIC = ['slope_deg', 'elevation_m', 'clay_pct', 'sand_pct', 'bulk_density_g_cm3', 'forecast_24h_mm']
META = ['sample_id', 'unit_id', 'storm_id', 'spatial_block', 'issue_time', 'available_at', 'forecast_available_at', 'split', 'label']


def validate(df):
    rain = sorted(c for c in df if c.startswith('rain_h'))
    if rain != [f'rain_h{i:03}' for i in range(1, 169)]:
        raise ValueError('Require rain_h001..rain_h168: oldest to newest hourly amounts in mm.')
    missing = set(META + STATIC) - set(df)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    if df.empty or df.sample_id.duplicated().any() or df[META].isna().any().any():
        raise ValueError('Empty dataset, duplicate sample_id, or missing metadata.')
    if df.duplicated(['unit_id', 'issue_time']).any():
        raise ValueError('Duplicate unit/time windows.')
    if set(df.split) != {'train', 'val', 'test'} or not df.label.isin([0, 1]).all():
        raise ValueError('Require train/val/test and binary labels.')
    features = df[rain + STATIC].to_numpy(dtype=np.float32)
    if not np.isfinite(features).all():
        raise ValueError('Incomplete/nonfinite features: do not replace missing rain with zero.')
    limits = {'slope_deg': (0, 90), 'elevation_m': (-500, 9000), 'clay_pct': (0, 100),
              'sand_pct': (0, 100), 'bulk_density_g_cm3': (0.1, 3)}
    for field, (low, high) in limits.items():
        if not df[field].between(low, high).all():
            raise ValueError(f'{field} outside physical limits; check nodata/units.')
    if (df[rain + ['forecast_24h_mm']].to_numpy() < 0).any():
        raise ValueError('Negative rain.')
    times = pd.to_datetime(df.issue_time, utc=True, errors='raise')
    if times.isna().any():
        raise ValueError('Invalid issue times.')
    for field in ['available_at', 'forecast_available_at']:
        available = pd.to_datetime(df[field], utc=True, errors='raise')
        if available.isna().any() or (available > times).any():
            raise ValueError(f'{field} exceeds issue time: look-ahead leakage.')
    parts = [df[df.split == s] for s in ['train', 'val', 'test']]
    for part in parts:
        if set(part.label) != {0, 1}:
            raise ValueError('Both classes required in each split.')
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            for field in ['storm_id', 'spatial_block', 'unit_id']:
                if set(a[field]) & set(b[field]):
                    raise ValueError(f'{field} overlaps splits; prepare disjoint spatial/storm holdouts.')
    ranges = [(times.loc[p.index].min(), times.loc[p.index].max()) for p in parts]
    # 168h antecedent window + 24h target horizon cannot overlap across partitions.
    for a, b in zip(ranges, ranges[1:]):
        if b[0] - a[1] <= pd.Timedelta(hours=192):
            raise ValueError('Require chronological splits and >192h embargo between partitions.')
    return rain, parts


class ForecastNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.rain = nn.Sequential(nn.Conv1d(1, 32, 5, padding=2), nn.ReLU(),
                                  nn.Conv1d(32, 64, 5, padding=2), nn.ReLU(),
                                  nn.AdaptiveAvgPool1d(7), nn.Flatten())
        self.static = nn.Sequential(nn.Linear(len(STATIC), 32), nn.ReLU())
        self.head = nn.Sequential(nn.Linear(64 * 7 + 32, 32), nn.ReLU(), nn.Dropout(.2), nn.Linear(32, 1))

    def forward(self, rain, static):
        return self.head(torch.cat([self.rain(rain), self.static(static)], 1)).squeeze(1)


@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    scores = []
    for rain, static, _ in loader:
        scores.extend(torch.sigmoid(model(rain.to(device), static.to(device))).cpu().tolist())
    return np.asarray(scores)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--epochs', type=int, default=50)
    p.add_argument('--batch-size', type=int, default=128)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--cpu', action='store_true')
    p.add_argument('--smoke', action='store_true', help='Explicit synthetic pipeline check; no scientific claims')
    p.add_argument('--provenance', type=Path, help='Required for real training: JSON source versions, label audit, forecast run availability policy')
    args = p.parse_args()
    if args.epochs < 1 or args.batch_size < 1:
        p.error('epochs and batch-size must be positive')
    if args.out.exists():
        p.error('Choose a NEW output directory to preserve previous runs')
    df = pd.read_csv(args.data, dtype={c: str for c in META if c != 'label'})
    rain_cols, parts = validate(df)
    if not args.smoke and not args.provenance:
        p.error('Real training requires --provenance path/to/provenance.json')
    provenance = json.loads(args.provenance.read_text(encoding='utf-8')) if args.provenance else {'synthetic': True}
    if not args.smoke:
        for key in ['rain_source', 'forecast_source', 'terrain_source', 'soil_source', 'label_audit', 'availability_policy']:
            if not provenance.get(key):
                raise ValueError(f'Provenance requires {key}')
    if ('synthetic' in df and df.synthetic.astype(str).str.lower().isin(['true', '1']).any()) and not args.smoke:
        raise ValueError('Synthetic data requires --smoke')
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(4)
    device = torch.device('cuda' if torch.cuda.is_available() and not args.cpu else 'cpu')
    if device.type != 'cuda' and not args.cpu:
        raise RuntimeError('GPU not detected. Use --cpu explicitly for local checks.')
    train = parts[0]
    rmean = float(train[rain_cols].to_numpy().mean())
    rstd = max(float(train[rain_cols].to_numpy().std()), 1e-6)
    smean = train[STATIC].mean().to_numpy(dtype=np.float32)
    sstd = np.maximum(train[STATIC].std(ddof=0).to_numpy(dtype=np.float32), 1e-6)
    loaders, flat = [], []
    for part in parts:
        r = ((part[rain_cols].to_numpy(dtype=np.float32) - rmean) / rstd)[:, None, :]
        s = (part[STATIC].to_numpy(dtype=np.float32) - smean) / sstd
        y = part.label.to_numpy(dtype=np.float32)
        loaders.append(DataLoader(TensorDataset(torch.from_numpy(r), torch.from_numpy(s), torch.from_numpy(y)),
                                  batch_size=args.batch_size, shuffle=False))
        flat.append(np.concatenate([r[:, 0], s], 1))
    model = ForecastNet().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=.0001)
    pos = int(train.label.sum())
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(train) - pos) / pos, device=device))
    scaler = torch.amp.GradScaler('cuda', enabled=device.type == 'cuda')
    train_loader = DataLoader(loaders[0].dataset, batch_size=args.batch_size, shuffle=True)
    args.out.mkdir(parents=True)
    best, wait, log = -1., 0, []
    print('Device:', device, 'GPU:', torch.cuda.get_device_name(0) if device.type == 'cuda' else 'none')
    for epoch in range(args.epochs):
        model.train()
        for r, s, y in train_loader:
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, enabled=device.type == 'cuda'):
                loss = loss_fn(model(r.to(device), s.to(device)), y.to(device))
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 5.)
            scaler.step(optimizer)
            scaler.update()
        ap = float(average_precision_score(parts[1].label, predict(model, loaders[1], device)))
        log.append({'epoch': epoch + 1, 'validation_average_precision': ap})
        print(log[-1], flush=True)
        torch.save({'epoch': epoch + 1, 'model': model.state_dict(), 'optimizer': optimizer.state_dict(),
                    'scaler': scaler.state_dict()}, args.out / 'last_checkpoint.pt')
        if ap > best:
            best, wait = ap, 0
            state = copy.deepcopy(model.state_dict())
            torch.save(state, args.out / 'model_best.pt')
        else:
            wait += 1
        if wait >= 8:
            break
    model.load_state_dict(state)
    val = predict(model, loaders[1], device)
    precision, recall, thresholds = precision_recall_curve(parts[1].label, val)
    # F1 operating point selected using validation ONLY, not an operational safety target.
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-9)
    threshold = float(thresholds[np.argmax(f1)])
    baseline = HistGradientBoostingClassifier(max_iter=100, random_state=args.seed).fit(flat[0], parts[0].label)
    scores = predict(model, loaders[2], device)
    tn, fp, fn, tp = confusion_matrix(parts[2].label, scores >= threshold, labels=[0, 1]).ravel()
    report = {'experimental': True, 'synthetic': args.smoke, 'probability_calibrated': False,
              'metrics_scope': 'sample/window-level only; event recall and lead-time NOT evaluated',
              'seed': args.seed, 'device': str(device), 'torch_version': torch.__version__,
              'data_sha256': hashlib.sha256(args.data.read_bytes()).hexdigest(),
              'validation_average_precision': best, 'threshold': threshold,
              'test_average_precision': float(average_precision_score(parts[2].label, scores)),
              'baseline_test_average_precision': float(average_precision_score(parts[2].label, baseline.predict_proba(flat[2])[:, 1])),
              'test_recall': int(tp) / max(int(tp + fn), 1), 'test_precision': int(tp) / max(int(tp + fp), 1),
              'confusion_matrix': [int(tn), int(fp), int(fn), int(tp)], 'split_counts': [len(x) for x in parts]}
    np.savez(args.out / 'normalization.npz', rain_mean=rmean, rain_std=rstd, static_mean=smean, static_std=sstd)
    (args.out / 'feature_schema.json').write_text(json.dumps({'rain': rain_cols, 'static': STATIC}), encoding='utf-8')
    (args.out / 'metrics.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (args.out / 'history.json').write_text(json.dumps(log, indent=2), encoding='utf-8')
    (args.out / 'provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    df[META].to_csv(args.out / 'split_manifest.csv', index=False)
    parts[2][['sample_id', 'label']].assign(experimental_score=scores).to_csv(args.out / 'test_scores.csv', index=False)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
