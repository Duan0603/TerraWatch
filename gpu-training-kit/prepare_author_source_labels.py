"""Retain author-defined source negatives without transferring them to fixed grid cells."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/author_single_day_source_labels'
ZIP_SHA = '69b29dbc66b02e3bfaf184adebae1510d1959cc0e199ce80577ab9153e1ebe88'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source = ROOT / 'experiments/vietnam_gru_benchmark/source/data-and-scripts.zip'
    if not source.exists():
        source = ROOT / 'references/vietnam-gru/data-and-scripts.zip'
    assert sha(source) == ZIP_SHA
    review_path = ROOT / 'experiments/vietnam_gru_benchmark/temporal_source_review.json'
    review = json.loads(review_path.read_text())
    with zipfile.ZipFile(source) as archive:
        raw = archive.read('0_Data/vietnam_dataMatrix_modelling2.csv')
    original = pd.read_csv(io.BytesIO(raw))
    assert original.shape == (2759, 89)
    days = {int(key): window[0] for key, window in review['inventory_windows'].items() if window[0] == window[1]}
    assert set(days) == {5, 7, 8, 9}
    selected = original[original.inventory.isin(days)].copy()
    assert len(selected) == 761 and selected.su_ID.nunique() == 761
    selected.insert(0, 'source_csv_row', selected.index)
    selected['source_record_id'] = selected.source_csv_row.map(lambda index: f'vietnam-gru:csv-row-{index}')
    selected['author_source_label'] = selected.landslide
    selected['source_reference_day'] = pd.to_datetime(selected.eventDate, format='%d/%m/%y').dt.strftime('%Y-%m-%d')
    assert all(row.source_reference_day == days[row.inventory] for row in selected.itertuples())
    selected['source_unit_type'] = 'AUTHOR_SLOPE_UNIT_NOT_FIXED_1KM_CELL'
    selected['geometry_or_coordinate_available_in_source_matrix'] = False
    selected['fixed_grid_crosswalk_verified'] = False
    selected['daily_absence_independently_observed'] = False
    selected['feature_calendar_mapping_verified'] = False
    selected['historical_input_availability_verified'] = False
    selected['verified_next24h_label'] = ''
    selected['training_ready_next24h'] = False
    selected['label_semantics'] = selected.author_source_label.map({
        0: 'AUTHOR_DEFINED_NO_MAPPED_OCCURRENCE_IN_SELECTED_SLOPE_UNIT',
        1: 'AUTHOR_DEFINED_MAPPED_OCCURRENCE_IN_SELECTED_SLOPE_UNIT'})
    assert selected.author_source_label.value_counts().to_dict() == {0: 543, 1: 218}
    OUT.mkdir(parents=True, exist_ok=True)
    selected.to_csv(OUT / 'author_source_labels.csv', index=False, encoding='utf-8-sig')
    selected[selected.author_source_label == 0].to_csv(OUT / 'author_source_negatives.csv', index=False, encoding='utf-8-sig')
    counts = selected.groupby(['inventory', 'source_reference_day']).author_source_label.agg(['count', 'sum']).reset_index()
    counts = counts.rename(columns={'count': 'source_rows', 'sum': 'source_positives'})
    counts['source_negatives'] = counts.source_rows-counts.source_positives
    # This is only a comparison by source inventory/day. It is explicitly not a row-level crosswalk.
    grid = pd.read_csv(ROOT / 'data/processed/label_decisions_2017_2020/source_positive_day_summary.csv')
    comparison = counts.merge(grid, left_on='source_reference_day', right_on='target_local_date', validate='one_to_one')
    comparison['individual_slope_unit_to_grid_link_established'] = False
    comparison.to_csv(OUT / 'cohort_day_comparison_not_crosswalk.csv', index=False)
    summary = {'author_source_rows': len(selected), 'author_source_positives': 218, 'author_source_negatives': 543,
        'source_reference_dates': 4, 'unique_source_slope_unit_ids': 761,
        'coordinate_geometry_columns_in_original_matrix': [],
        'fixed_grid_negative_labels_created': 0, 'independently_verified_daily_negative_labels': 0,
        'training_ready_next24h_rows': 0,
        'source_counts_by_day': counts.to_dict('records'),
        'source_semantics': 'Zeros are genuine binary absence labels supplied by the authors under their mapping/selection protocol. They are not zeros invented from UNKNOWN. They do not independently verify daily absence or map to the project fixed cells.',
        'decision': 'Retain both classes for author-unit retrospective benchmarking. Request slope-unit geometry/crosswalk and temporal extraction metadata before attempting a fixed-grid or forecast reinterpretation. Do not join labels to cells by date, row position or terrain-feature similarity.',
        'split_limitation': 'A chronological train/validation/test using Aug2018 / Nov2018 / Oct2020 would have only 28 / 40 / 693 source rows. The two Oct2020 dates must stay together under the existing dependence hold. No new deep-learning run or final split is justified solely by these counts.',
        'source_sha256': {'source_zip': ZIP_SHA, 'source_csv': hashlib.sha256(raw).hexdigest(), 'review': sha(review_path)},
        'output_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.name in
            ('author_source_labels.csv', 'author_source_negatives.csv', 'cohort_day_comparison_not_crosswalk.csv')}}
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('source_sha256', 'output_sha256')}, indent=2))


if __name__ == '__main__':
    main()
