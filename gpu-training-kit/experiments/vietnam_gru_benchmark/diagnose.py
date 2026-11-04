"""Diagnose the frozen first run without refitting or choosing another threshold."""
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score

import train


def validation_tradeoffs(y, score):
    rows = []
    thresholds = np.r_[np.unique(score), np.nextafter(score.max(), np.inf)]
    for limit in (.1, .2, .3):
        best = None
        for threshold in thresholds:
            positive = score >= threshold
            fpr, recall = float(np.mean(positive[y == 0])), float(np.mean(positive[y == 1]))
            if fpr <= limit and (best is None or (recall, -fpr) >
                                (best['recall_source_positives'], -best['source_zero_alarm_rate'])):
                best = {'validation_source_zero_alarm_limit': limit, 'candidate_threshold': float(threshold),
                    'source_zero_alarm_rate': fpr, 'recall_source_positives': recall,
                    'overall_alarm_fraction': float(positive.mean()), 'chosen_for_deployment': False}
        rows.append(best)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument('--run', type=Path, default=here / 'outputs')
    parser.add_argument('--source-zip', type=Path, default=here / 'source/data-and-scripts.zip')
    parser.add_argument('--out', type=Path, default=here / 'outputs/diagnostics')
    parser.add_argument('--ablation-run', type=Path, help='Optional validation-only run to compare; no new test evaluation.')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    paths = [args.run / n for n in ('gru_benchmark.pt', 'metrics.json', 'data_manifest.json',
                                   'split_manifest.csv', 'test_predictions.csv')]
    hashes = {p.name: train.sha(p) for p in paths}
    assert train.sha(args.source_zip) == train.ZIP_SHA
    checkpoint = torch.load(args.run / 'gru_benchmark.pt', map_location='cpu', weights_only=True)
    manifest = checkpoint['data_manifest']
    assert not manifest.get('inactive_static_features'), 'This diagnosis targets the original unablated run.'
    assert manifest == json.loads((args.run / 'data_manifest.json').read_text())
    metrics = json.loads((args.run / 'metrics.json').read_text())
    threshold = checkpoint['threshold_from_validation']
    assert threshold == metrics['validation']['threshold'] == metrics['test']['threshold']
    with zipfile.ZipFile(args.source_zip) as archive:
        source = archive.read(train.MEMBER)
    assert hashlib.sha256(source).hexdigest() == manifest['source_csv_sha256']
    data = pd.read_csv(io.BytesIO(source))
    splits = pd.read_csv(args.run / 'split_manifest.csv')
    model = train.RainTerrainGRU()
    model.load_state_dict(checkpoint['model_state'])
    model.eval()
    torch.set_num_threads(4)
    by_split, by_inventory, feature_rows, predictions = {}, [], [], []
    val_data, val_static, val_rain, val_score = None, None, None, None
    for split in ('train', 'val'):
        # Diagnose train/validation only; test predictions are read for original-run QA below.
        selected = splits[(splits.split == split) & ~splits.excluded_cross_partition_unit]
        part = data.iloc[selected.source_row].copy()
        static = ((part[train.STATIC].to_numpy() - manifest['scalers']['static_mean']) /
                  manifest['scalers']['static_scale']).astype('float32')
        rain = ((np.log1p(part[train.RAIN].to_numpy().reshape(-1, 2)) - manifest['scalers']['rain_mean']) /
                manifest['scalers']['rain_scale']).reshape(-1, 14, 2).astype('float32')
        with torch.no_grad():
            score = torch.sigmoid(model(torch.from_numpy(rain), torch.from_numpy(static))).numpy()
        assert np.isfinite(score).all()
        report = train.evaluate(part.landslide.to_numpy(), score, threshold)
        report['score_quantiles_min_p10_median_p90_max'] = np.quantile(score, [0, .1, .5, .9, 1]).tolist()
        by_split[split] = report
        if split == 'val':
            val_data, val_static, val_rain, val_score = part, static, rain, score
        for inv in sorted(part.inventory.unique()):
            mask = part.inventory.to_numpy() == inv
            subset, q = part[mask], score[mask]
            by_inventory.append({'split': split, 'inventory': int(inv), 'rows': int(mask.sum()),
                'source_positives': int(subset.landslide.sum()), 'score_median': float(np.median(q)),
                'source_fault_distance_min': float(subset.fautltDiME.min()),
                'source_fault_distance_median': float(subset.fautltDiME.median()),
                'source_fault_distance_max': float(subset.fautltDiME.max()),
                'max_abs_standardized_fault_distance': float(np.abs(static[mask, train.STATIC.index('fautltDiME')]).max())})
        for j, feature in enumerate(train.STATIC):
            feature_rows.append({'split': split, 'feature': feature,
                'rows_above_5_train_std': int((np.abs(static[:, j]) > 5).sum()),
                'fraction_above_5_train_std': float((np.abs(static[:, j]) > 5).mean()),
                'max_abs_train_std': float(np.abs(static[:, j]).max())})
        for row, q in zip(selected.source_row, score):
            predictions.append({'source_row': int(row), 'split': split, 'score': float(q)})
    yval = val_data.landslide.to_numpy()
    assert np.isclose(by_split['val']['average_precision'], metrics['validation']['average_precision'])
    assert by_split['val']['confusion_matrix_tn_fp_fn_tp'] == metrics['validation']['confusion_matrix_tn_fp_fn_tp']
    best_f1 = float(f1_score(yval, val_score >= threshold))
    always_f1 = float(f1_score(yval, np.ones_like(yval)))
    # Fixed-model sensitivity: replace ONE standardized input by the train mean.
    # This is a counterfactual model probe, not a data correction or a competing model.
    probe_static = val_static.copy()
    probe_static[:, train.STATIC.index('fautltDiME')] = 0
    with torch.no_grad():
        probe_score = torch.sigmoid(model(torch.from_numpy(val_rain), torch.from_numpy(probe_static))).numpy()
    sensitivity = []
    for inv in sorted(val_data.inventory.unique()):
        mask = val_data.inventory.to_numpy() == inv
        sensitivity.append({'inventory': int(inv), 'rows': int(mask.sum()),
            'original_score_median': float(np.median(val_score[mask])),
            'probe_score_median': float(np.median(probe_score[mask]))})
    saved_test = pd.read_csv(args.run / 'test_predictions.csv', float_precision='round_trip')
    original_test = train.evaluate(saved_test.landslide.to_numpy(), saved_test.gru_score.to_numpy(), threshold)
    assert original_test['confusion_matrix_tn_fp_fn_tp'] == metrics['test']['confusion_matrix_tn_fp_fn_tp']
    for path in paths:
        assert train.sha(path) == hashes[path.name], 'Frozen first run changed'
    pd.DataFrame(by_inventory).to_csv(args.out / 'inventory_diagnostics.csv', index=False)
    pd.DataFrame(feature_rows).to_csv(args.out / 'feature_shift.csv', index=False)
    pd.DataFrame(predictions).to_csv(args.out / 'train_validation_scores.csv', index=False)
    pd.DataFrame(sensitivity).to_csv(args.out / 'fault_distance_sensitivity.csv', index=False)
    result = {'mode': 'FROZEN_RUN_DIAGNOSIS_NO_MODEL_OR_THRESHOLD_SELECTION',
        'source_zip_sha256': train.ZIP_SHA, 'frozen_run_sha256': hashes,
        'selected_threshold': threshold, 'validation': by_split['val'],
        'validation_f1_at_original_threshold': best_f1, 'validation_always_positive_f1': always_f1,
        'validation_f1_gain_over_always_positive': best_f1-always_f1,
        'fault_distance_sensitivity_train_mean_replacement': sensitivity,
        'sensitivity_policy': 'Counterfactual input probe only; not a physical correction, independently confirmed feature error, candidate model, new threshold, or evaluated fix.',
        'original_test_only': original_test, 'models_retrained': 0,
        'new_threshold_selected': False, 'frozen_run_files_unchanged': True,
        'recommendation': 'Do not deploy the original threshold. Check source feature semantics and evaluate corrections using training/validation events, without choosing changes from this test. Any test-informed model redesign requires a new independent final evaluation.',
        'next24h_validated': False}
    if args.ablation_run:
        ablation_metrics = json.loads((args.ablation_run / 'metrics.json').read_text())
        assert ablation_metrics['evaluation_scope'] == 'VALIDATION_ONLY_TEST_NOT_SCORED'
        assert 'test' not in ablation_metrics
        assert not (args.ablation_run / 'test_predictions.csv').exists()
        ablation = pd.read_csv(args.ablation_run / 'validation_predictions.csv', float_precision='round_trip')
        expected_rows = splits[(splits.split == 'val') & ~splits.excluded_cross_partition_unit].source_row
        assert ablation.source_row.tolist() == expected_rows.tolist()
        assert np.array_equal(ablation.landslide, data.iloc[expected_rows].landslide)
        check = train.evaluate(ablation.landslide.to_numpy(), ablation.gru_score.to_numpy(),
                               ablation_metrics['validation']['threshold'])
        assert check['confusion_matrix_tn_fp_fn_tp'] == ablation_metrics['validation']['confusion_matrix_tn_fp_fn_tp']
        tradeoffs = validation_tradeoffs(ablation.landslide.to_numpy(), ablation.gru_score.to_numpy())
        pd.DataFrame(tradeoffs).to_csv(args.out / 'validation_tradeoffs.csv', index=False)
        result['controlled_ablation_validation_only'] = {
            'metrics': ablation_metrics, 'diagnostic_tradeoffs_not_operating_thresholds': tradeoffs,
            'run_sha256': {n: train.sha(args.ablation_run / n) for n in
                           ('metrics.json', 'data_manifest.json', 'validation_predictions.csv', 'gru_benchmark.pt')},
            'test_scored': False}
    (args.out / 'diagnosis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    bins = np.geomspace(1e-4, 1, 35)
    for mask, label, color in [(val_data.inventory.to_numpy() == 7, 'Validation inventory 7 (40 rows)', '#dc2626'),
                                (val_data.inventory.to_numpy() != 7, 'Other validation inventories', '#2563eb')]:
        axes[0].hist(val_score[mask], bins=bins, histtype='step', linewidth=2, label=label, color=color)
    axes[0].axvline(threshold, color='black', linestyle='--', label='Original F1 threshold')
    axes[0].set(xscale='log', xlabel='Frozen GRU score (log axis)', ylabel='Rows', title='Validation scores and original threshold')
    axes[0].legend(fontsize=7)
    rows = pd.DataFrame(by_inventory)
    axes[1].bar(rows.inventory.astype(str), rows.source_fault_distance_median,
                color=['#2563eb' if s == 'train' else '#dc2626' for s in rows.split])
    axes[1].set(xlabel='Source inventory ID (blue=train, red=validation)',
                ylabel='Median fautltDiME (source units)', title='Large feature shift in inventory 7')
    fig.suptitle('Diagnosis only: no retraining, new threshold or verified forecast result', fontsize=10)
    fig.tight_layout()
    fig.savefig(args.out / 'diagnosis.png', dpi=160)
    plt.close(fig)
    print(json.dumps({'threshold': threshold, 'validation_f1': best_f1,
        'always_positive_f1': always_f1, 'validation_alarm_fraction': by_split['val']['predicted_positive_fraction'],
        'sensitivity': sensitivity, 'frozen_run_unchanged': True}, indent=2))


if __name__ == '__main__':
    main()
