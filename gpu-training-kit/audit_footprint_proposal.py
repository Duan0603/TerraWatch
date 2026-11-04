"""Reproduce footprint proposal counts without turning background into truth."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/footprint_proposal_audit'
DATES = {'Phong Tho': '2018-08-03', 'Nha Trang': '2018-11-18',
         'Phong Dien': '2020-10-12', 'Huong Hua': '2020-10-18'}


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def main():
    paths = {
        'relations': ROOT / 'data/processed/lmr_footprint_audit/grid_extent_relations.csv',
        'static': ROOT / 'data/processed/grid_static_features_national/fixed_unit_static_features.csv',
        'context': ROOT / 'data/processed/next24h_local_day_gfs_context/candidate_context_with_gfs.csv',
        'positive': ROOT / 'data/processed/label_decisions_2017_2020/source_positive_cohort.csv',
        'coverage': ROOT / 'data/processed/lmr_footprint_audit/district_coverage.csv',
    }
    relations = read(paths['relations'])
    static = {r['unit_id']: r for r in read(paths['static'])}
    context_rows = read(paths['context'])
    context = {(r['unit_id'], r['target_local_date']): r for r in context_rows}
    assert len(context) == len(context_rows)
    positives = {(r['unit_id'], r['target_local_date']) for r in read(paths['positive'])}
    coverage = {r['district']: r for r in read(paths['coverage'])}
    rows, candidates = [], []
    for district in sorted({r['district'] for r in relations}):
        local = [r for r in relations if r['district'] == district]
        points = [r for r in local if int(r['source_initiation_point_count']) > 0]
        background = [r for r in local if int(r['source_initiation_point_count']) == 0
                      and float(r['imagery_extent_fraction']) >= .95
                      and static.get(r['unit_id'], {}).get('static_coverage_at_least_95pct') == 'True']
        day = DATES.get(district, '')
        def complete(group):
            return sum(context.get((r['unit_id'], day), {}).get(
                'all_research_context_coverage_complete') == 'True' for r in group)
        rows.append(dict(
            district=district, proposed_single_day=day,
            point_cells_intersecting_extent=len(points),
            background_extent95_static95=len(background),
            point_cells_existing_complete_context=complete(points) if day else '',
            background_existing_complete_context=complete(background) if day else '',
            accepted_source_positive_cells=sum((r['unit_id'], day) in positives for r in points) if day else '',
            pre_dates=coverage[district]['pre_dates'], post_dates=coverage[district]['post_dates']))
        for r in background:
            candidates.append(dict(district=district, unit_id=r['unit_id'],
                proposed_single_day=day, imagery_extent_fraction=r['imagery_extent_fraction'],
                source_initiation_point_count=0, background_status='NO_SAME_DISTRICT_MAPPED_INITIATION_POINT',
                verified_next24h_label='', distance_filter_applied=False, training_ready=False))
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in [('counts.csv', rows), ('background_candidates.csv', candidates)]:
        with (OUT / name).open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    single = [r for r in rows if r['proposed_single_day']]
    summary = {
        'all_15_districts_point_cells': sum(r['point_cells_intersecting_extent'] for r in rows),
        'all_15_districts_background_cells': len(candidates),
        'single_day_extent_point_cells': sum(r['point_cells_intersecting_extent'] for r in single),
        'single_day_accepted_source_positive_cells': sum(r['accepted_source_positive_cells'] for r in single),
        'single_day_point_cells_existing_complete_context': sum(r['point_cells_existing_complete_context'] for r in single),
        'single_day_background_cells': sum(r['background_extent95_static95'] for r in single),
        'single_day_background_existing_complete_context': sum(r['background_existing_complete_context'] for r in single),
        'distance_filter_applied': False,
        'verified_labels_created': 0,
        'author_slope_unit_crosswalk_created': False,
        'training_ready': False,
        'limitations': [
            'Counts are district-grid relations, not independent events.',
            'Point counts use same-district initiation points, not all landslide impacts or runout.',
            '95 percent footprint intersection is not 95 percent observable cloud-free surface.',
            'Background is a proxy candidate pool, not verified daily absence.',
            'No event peak day is assigned to uncertain multiday outcomes.',
            'Raster presence does not certify as-issued availability or coverage for every new cell.',
        ],
        'input_sha256': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in paths.values()},
    }
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'input_sha256', 'limitations'}}, indent=2))


if __name__ == '__main__':
    main()
