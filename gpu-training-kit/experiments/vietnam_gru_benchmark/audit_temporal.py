"""Audit published day attribution and rain-column semantics without inventing timestamps."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

import pandas as pd

import train


def main():
    here = Path(__file__).resolve().parent
    kit = here.parents[1]
    out = kit / 'data/processed/gru_temporal_audit'
    out.mkdir(parents=True, exist_ok=True)
    review_path = here / 'temporal_source_review.json'
    review = json.loads(review_path.read_text(encoding='utf-8'))
    pdf = kit / review['paper_relative_path_from_kit']
    assert train.sha(pdf) == review['paper_sha256']
    source_zip = here / 'source/data-and-scripts.zip'
    if not source_zip.exists():
        source_zip = kit / 'references/vietnam-gru/data-and-scripts.zip'
    assert train.sha(source_zip) == train.ZIP_SHA
    with zipfile.ZipFile(source_zip) as archive:
        source = archive.read(train.MEMBER)
        notebook_name = '1_modelling_trials/2_14-days/Exp4E-14days cleaned.ipynb'
        notebook_bytes = archive.read(notebook_name)
        notebook = json.loads(notebook_bytes)
        csv_headers = pd.read_csv(io.BytesIO(source), nrows=0).columns.tolist()
        rain_code = [dict(cell_index=i, source=''.join(cell['source']))
                     for i, cell in enumerate(notebook['cells'])
                     if cell['cell_type'] == 'code' and 'np.arange(50,78,2)' in ''.join(cell['source']).replace(' ', '')]
    # The notebook selects 14 alternating max/sum fields from columns 50 through 77.
    assert rain_code and csv_headers[50:78:2] == [f'F{i}_max' for i in range(17, 31)]
    assert csv_headers[51:78:2] == [f'F{i}_sum' for i in range(17, 31)]
    (out / 'notebook_rain_selection.json').write_text(json.dumps(rain_code, indent=2), encoding='utf-8')
    df = pd.read_csv(io.BytesIO(source))
    assert len(df) == 2759
    dates = pd.to_datetime(df.eventDate, format='%d/%m/%y')
    rows, groups = [], []
    for inventory, (start, end) in review['inventory_windows'].items():
        sub = df[df.inventory == int(inventory)]
        first, last = pd.Timestamp(start), pd.Timestamp(end)
        assert dates.loc[sub.index].eq(last).all(), 'Source reference date differs from paper'
        span = (last-first).days+1
        groups.append({'inventory': int(inventory), 'source_occurrence_start_day': start,
            'source_occurrence_end_day': end, 'reference_day_in_csv': end,
            'calendar_span_days_inclusive': span, 'rows': len(sub),
            'source_positive_rows': int(sub.landslide.sum()),
            'source_zero_rows': int(sub.landslide.eq(0).sum()),
            'single_day_at_inventory_level_only': first == last,
            'scenario_if_F30_is_D_minus_1_days_on_or_after_earliest_occurrence': min(14, max(0, span-1)),
            'scenario_if_F30_is_D_minus_1_days_strictly_after_earliest_occurrence': min(14, max(0, span-2)),
            'scenario_dates_verified': False})
        for idx, row in sub.iterrows():
            rows.append({'source_row': int(idx), 'su_ID': int(row.su_ID),
                'inventory': int(inventory), 'source_label': int(row.landslide),
                'reference_day_in_csv': end, 'source_occurrence_start_day': start,
                'source_occurrence_end_day': end, 'single_day_at_inventory_level_only': first == last,
                'feature_calendar_mapping_verified': False, 'feature_available_at_verified': False,
                'independent_daily_negative_verified': False,
                'verified_next24h_training_ready': False})
    assert len(rows) == 2759 and len(set(r['source_row'] for r in rows)) == 2759
    pd.DataFrame(groups).to_csv(out / 'inventory_temporal_audit.csv', index=False)
    pd.DataFrame(rows).sort_values('source_row').to_csv(out / 'row_temporal_eligibility.csv', index=False)
    single = df[df.inventory.isin([5, 7, 8, 9])]
    summary = {'source_rows': len(df), 'multi_day_inventory_rows': sum(g['rows'] for g in groups if not g['single_day_at_inventory_level_only']),
        'single_day_inventory_rows_not_verified_daily_labels': len(single),
        'single_day_inventory_source_positives': int(single.landslide.sum()),
        'single_day_inventory_source_zeros': int(single.landslide.eq(0).sum()),
        'verified_next24h_ready_rows': 0, 'calendar_mapping_verified': False,
        'available_at_verified': False, 'F30_same_day_rain_proven': False,
        'bookkeeping_discrepancy': {'paper_stated_total': 2759, 'paper_stated_zeros': 1572,
            'paper_stated_ones': 1172, 'paper_class_count_sum': 2744,
            'csv_zeros': int(df.landslide.eq(0).sum()), 'csv_ones': int(df.landslide.eq(1).sum())},
        'scenario_policy': 'D-14 through D-1 is a hypothetical interpretation of F17-F30, not a verified timestamp assignment. Risk counts describe that scenario only; do not infer proven leakage.',
        'decision': 'Keep the benchmark retrospective. Rebuild forecast inputs from explicitly timestamped products and availability records; do not shift source column names and assert readiness.',
        'source_sha256': {'source_zip': train.ZIP_SHA, 'paper': train.sha(pdf),
            'review': train.sha(review_path), 'source_csv': hashlib.sha256(source).hexdigest(),
            'author_14day_notebook': hashlib.sha256(notebook_bytes).hexdigest()},
        'output_sha256': {p.name: train.sha(p) for p in out.iterdir() if p.name in
            ('inventory_temporal_audit.csv', 'row_temporal_eligibility.csv', 'notebook_rain_selection.json')}}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256', 'output_sha256')}, indent=2))


if __name__ == '__main__':
    main()
