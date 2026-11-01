"""Audit source labels without inventing exact times, negatives or verified truth.
Writes NEW outputs; original inventories/rasters remain unchanged.
"""
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, date, timezone
from pathlib import Path
from urllib.parse import urlparse
import numpy as np
import shapefile
import shapely
from shapely import STRtree
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw'
OUT = ROOT / 'data/processed/label_audit'
RAIN = {'rain', 'downpour', 'continuous_rain', 'tropical_cyclone', 'monsoon'}


def normalize_url(value):
    parsed = urlparse(str(value or '').strip())
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return ''
    return parsed.netloc.lower().removeprefix('www.') + parsed.path.rstrip('/') + ('?' + parsed.query if parsed.query else '')


def parse_day(value):
    if value is None:
        return ''
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, timezone.utc).date().isoformat()
        return date.fromisoformat(str(value)).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return ''


def image_days(value):
    return sorted({d for d in re.findall(r'\b\d{4}-\d{2}-\d{2}\b', str(value or '')) if parse_day(d)})


def from_feature(feature, inventory):
    p = feature['properties']
    coords = (feature.get('geometry') or {}).get('coordinates', [])
    lon, lat = (coords[:2] if len(coords) >= 2 else [None, None])
    flags = []
    valid = isinstance(lon, (float, int)) and isinstance(lat, (float, int)) and math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90
    if not valid:
        flags.append('invalid_coordinate')
    if valid and all(p.get(k) is not None for k in ['latitude', 'longitude']):
        if abs(lon - p['longitude']) > .0001 or abs(lat - p['latitude']) > .0001:
            flags.append('geometry_property_coordinate_disagreement')
    day = parse_day(p.get('event_date'))
    if not day:
        flags.append('missing_or_invalid_occurrence_date')
    return {'record_id': f"{inventory}:{p['objectid']}", 'inventory': inventory,
        'source_objectid': str(p['objectid']), 'source_event_id': str(p.get('event_id', '')),
        'longitude': lon, 'latitude': lat, 'coordinate_valid': valid, 'inside_research_boundary': False,
        'catalog_date': day, 'occurrence_date_start': day, 'occurrence_date_end_inclusive': day,
        'occurrence_timezone': 'not_documented', 'reported_time_text': p.get('event_time') or '',
        'time_text_well_formed': bool(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', str(p.get('event_time') or ''))),
        'trigger': str(p.get('landslide_trigger') or '').lower(), 'method': p.get('method') or 'report',
        'landslide_category': p.get('landslide_category') or '', 'landslide_setting': p.get('landslide_setting') or '',
        'event_title': p.get('event_title') or '', 'location_description': p.get('location_description') or '',
        'location_accuracy_text': p.get('location_accuracy') or '',
        'source_name': p.get('source_name') or '', 'source_link': p.get('source_link') or '',
        'citation': p.get('citation') or '', 'source_link_syntactically_valid': bool(normalize_url(p.get('source_link'))),
        'date_evidence': 'catalog_date_only_not_exact_time', 'original_district': '', 'original_year': '',
        'matched_original_row': '', 'image_before_text': p.get('sat_date_before') or '',
        'image_after_text': p.get('sat_date_after') or '', 'image_window_days': '',
        'suspected_duplicate_of': '', 'flags': flags,
        'source_review_status': 'NOT_REVIEWED', 'reviewed_source_url': '',
        'reviewed_clock_time_text': '', 'source_review_note': '',
        'forecast_24h_verified_label': False, 'negative_label': False}


def enrich_original(row, record, index, windows):
    row['original_district'] = record['District']
    row['original_year'] = int(record['Year'])
    row['matched_original_row'] = index
    bounds = windows['districts'].get(record['District'])
    if bounds and bounds[0].startswith(str(record['Year'])):
        row['occurrence_date_start'], row['occurrence_date_end_inclusive'] = bounds
        row['date_evidence'] = 'publication_table_1_event_attribution_not_per_point_confirmation'
        if row['catalog_date'] and not bounds[0] <= row['catalog_date'] <= bounds[1]:
            row['flags'].append('catalog_vs_publication_date_disagreement')
    else:
        row['occurrence_date_start'] = f"{int(record['Year'])}-01-01"
        row['occurrence_date_end_inclusive'] = f"{int(record['Year'])}-12-31"
        row['date_evidence'] = 'original_year_only'


def apply_source_review(row, review):
    if row['source_link'] != review['source_url']:
        raise ValueError('Source review URL does not match original record')
    snapshot = ROOT / review['snapshot_file']
    if not snapshot.exists() or hashlib.sha256(snapshot.read_bytes()).hexdigest() != review['snapshot_sha256']:
        row['flags'].append('source_review_snapshot_missing_or_changed')
        return
    day = parse_day(review['source_supported_local_date'])
    if not day:
        raise ValueError('Invalid reviewed occurrence date')
    row['source_review_status'] = review['source_review_status']
    row['reviewed_source_url'] = review['accessed_url']
    row['reviewed_clock_time_text'] = review['reviewed_clock_time_text']
    row['source_review_note'] = review['note']
    row['occurrence_date_start'] = row['occurrence_date_end_inclusive'] = day
    row['occurrence_timezone'] = 'Asia/Ho_Chi_Minh_inferred_from_local_narrative'
    row['date_evidence'] = 'publisher_article_day_supported_not_independent_ground_truth'
    if row['catalog_date'] != day:
        row['flags'].append('catalog_occurrence_day_corrected_from_source')
    if row['time_text_well_formed']:
        row['flags'].append('catalog_clock_time_not_supported_by_source')


def finalize(row, today):
    flags = row['flags']
    a, b = row['occurrence_date_start'], row['occurrence_date_end_inclusive']
    if a and b:
        if a > b:
            flags.append('reversed_occurrence_dates')
        if b > today:
            flags.append('future_occurrence_date')
        row['date_span_days_inclusive'] = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    else:
        row['date_span_days_inclusive'] = 0
    before, after = image_days(row['image_before_text']), image_days(row['image_after_text'])
    if before and after:
        row['image_window_days'] = (date.fromisoformat(after[-1]) - date.fromisoformat(before[0])).days
        if before[0] > after[-1]:
            flags.append('reversed_image_dates')
        if a and b and (b < before[0] or a > after[-1]):
            flags.append('event_date_outside_image_window')
    accuracy = re.fullmatch(r'(\d+(?:\.\d+)?)km', row['location_accuracy_text'])
    row['reported_location_uncertainty_m'] = float(accuracy[1]) * 1000 if accuracy else ''
    mapped = row['inventory'] != 'reports'
    row['spatial_evidence'] = 'mapped_inventory_accuracy_not_quantified' if mapped else 'report_location_uncertainty'
    if mapped and row['date_evidence'] == 'catalog_date_only_not_exact_time':
        flags.append('mapped_date_attribution_needs_source_verification')
    if not row['inside_research_boundary']:
        flags.append('outside_research_boundary_needs_review')
    if row['trigger'] not in RAIN:
        flags.append('nonrain_or_uncertain_trigger')
    if row['landslide_category'] == 'riverbank_collapse' or row['landslide_setting'] == 'above_river':
        flags.append('riverbank_mechanism_requires_target_review')
    if not mapped and (not accuracy or float(accuracy[1]) > 5):
        flags.append('report_location_too_coarse_or_unknown')
    if not row['source_link_syntactically_valid']:
        flags.append('missing_or_invalid_source_url')
    if row['suspected_duplicate_of']:
        flags.append('suspected_duplicate_source_record')
    hard = set(flags) - {'nearby_same_window_review', 'catalog_occurrence_day_corrected_from_source',
        'catalog_clock_time_not_supported_by_source'}
    usable = not hard and bool(a and b)
    row['candidate_status'] = ('HOLD_FOR_REVIEW' if not usable else
        'MULTIDAY_EVENT_CANDIDATE' if row['date_span_days_inclusive'] > 1 else 'DAILY_EVENT_CANDIDATE')
    row['retrospective_candidate'] = usable
    row['forecast_24h_blockers'] = 'unverified_target_window_and_timezone;no_verified_non_events;no_aligned_as_issued_forecast_and_input_availability'
    row['flags'] = ';'.join(sorted(set(flags)))


def write_csv(name, rows):
    if not rows:
        (OUT / name).write_text('', encoding='utf-8-sig')
        return
    fields = list(rows[0])
    with (OUT / name).open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    windows = json.loads((ROOT / 'lower_mekong_event_windows.json').read_text(encoding='utf-8'))
    inputs = [RAW / 'vietnam_reports_points.geojson', RAW / 'vietnam_event_points.geojson',
              RAW / 'vietnam.geojson', ROOT / 'lower_mekong_event_windows.json']
    review_path = ROOT/'source_evidence_reviews.json'
    reviews = json.loads(review_path.read_text(encoding='utf-8'))['records'] if review_path.exists() else []
    if reviews:
        inputs.append(review_path)
    access_path = RAW/'label_source_pages/manifest.json'
    source_access = json.loads(access_path.read_text(encoding='utf-8')) if access_path.exists() else []
    if source_access: inputs.append(access_path)
    records = []
    for filename, inventory in [('vietnam_reports_points.geojson', 'reports'), ('vietnam_event_points.geojson', 'mapped')]:
        records.extend(from_feature(f, inventory) for f in json.loads((RAW / filename).read_text(encoding='utf-8'))['features'])
    nasa_count = len(records)
    original_path = next((RAW / 'lower_mekong_original').rglob('Landslides_LMR.shp'))
    inputs.extend(original_path.with_suffix(ext) for ext in ['.shp', '.dbf', '.prj'])
    reader = shapefile.Reader(str(original_path))
    mapped_indices = [i for i, r in enumerate(records) if r['coordinate_valid'] and '10.1002/gdj3.145' in r['source_link']]
    x, y = transform('EPSG:4326', 'EPSG:32648', [records[i]['longitude'] for i in mapped_indices], [records[i]['latitude'] for i in mapped_indices])
    tree = STRtree(shapely.points(x, y))
    crosswalk, matched, supplemented = [], 0, 0
    for index, item in enumerate(reader.iterShapeRecords()):
        record = item.record.as_dict()
        if record['Country'] != 'Vietnam':
            continue
        lon, lat = item.shape.points[0]
        xx, yy = transform('EPSG:4326', 'EPSG:32648', [lon], [lat])
        point = shapely.Point(xx[0], yy[0])
        candidates = [mapped_indices[j] for j in tree.query(point, predicate='dwithin', distance=1)
                      if records[mapped_indices[j]]['catalog_date'].startswith(str(int(record['Year'])))]
        if len(candidates) == 1:
            row = records[candidates[0]]
            matched += 1
            relation = 'same_inventory_source_copy_within_1m_same_year'
            enrich_original(row, record, index, windows)
        elif not candidates:
            feature = {'geometry': {'coordinates': [lon, lat]}, 'properties': {'objectid': index,
                'event_id': '', 'landslide_trigger': 'rain', 'method': 'publication_mapped',
                'source_name': 'Original Lower Mekong Figshare inventory', 'source_link': 'https://doi.org/10.6084/m9.figshare.14199227',
                'citation': windows['citation']}}
            row = from_feature(feature, 'original_supplement')
            row['flags'].remove('missing_or_invalid_occurrence_date')
            enrich_original(row, record, index, windows)
            records.append(row)
            supplemented += 1
            relation = 'additional_original_point_not_in_nasa_within_1m'
        else:
            for i in candidates:
                records[i]['flags'].append('ambiguous_original_match')
            crosswalk.append({'original_row': index, 'district': record['District'], 'year': record['Year'],
                              'relation': 'ambiguous_multiple_matches_needs_review', 'canonical_record_id': ';'.join(records[i]['record_id'] for i in candidates)})
            continue
        crosswalk.append({'original_row': index, 'district': record['District'], 'year': record['Year'],
                          'relation': relation, 'canonical_record_id': row['record_id']})
    by_id = {row['record_id']:row for row in records}
    for review in reviews:
        apply_source_review(by_id[review['record_id']], review)
        snapshot = ROOT/review['snapshot_file']
        if snapshot.exists(): inputs.append(snapshot)
    boundary = shapely.union_all([shapely.geometry.shape(f['geometry']) for f in json.loads((RAW / 'vietnam.geojson').read_text(encoding='utf-8'))['features']])
    if not boundary.is_valid:
        raise ValueError('Invalid country boundary; inspect rather than silently repair')
    for row in records:
        if row['coordinate_valid']:
            row['inside_research_boundary'] = bool(boundary.covers(shapely.Point(row['longitude'], row['latitude'])))
    seen = {}
    for row in records:
        key = (round(row['longitude'], 7), round(row['latitude'], 7), row['occurrence_date_start'],
               row['occurrence_date_end_inclusive'], normalize_url(row['source_link'])) if row['coordinate_valid'] and row['occurrence_date_start'] else None
        if key and key in seen:
            row['suspected_duplicate_of'] = seen[key]
        elif key:
            seen[key] = row['record_id']
    indices = [i for i,r in enumerate(records) if r['coordinate_valid'] and r['occurrence_date_start'] and not r['suspected_duplicate_of']]
    x, y = transform('EPSG:4326','EPSG:32648',[records[i]['longitude'] for i in indices],[records[i]['latitude'] for i in indices])
    points = shapely.points(x,y)
    nearby, tree = [], STRtree(points)
    for local, point in enumerate(points):
        for other in tree.query(point, predicate='dwithin', distance=5):
            if other <= local:
                continue
            a, b = records[indices[local]], records[indices[other]]
            if a['occurrence_date_start'] <= b['occurrence_date_end_inclusive'] and b['occurrence_date_start'] <= a['occurrence_date_end_inclusive']:
                nearby.append({'record_a': a['record_id'], 'record_b': b['record_id'], 'distance_m': round(float(point.distance(points[other])), 3), 'action': 'REVIEW_NOT_AUTOMATICALLY_REMOVED'})
                a['flags'].append('nearby_same_window_review'); b['flags'].append('nearby_same_window_review')
    today = datetime.now(timezone.utc).date().isoformat()
    for row in records:
        finalize(row, today)
    canonical = list(records)  # Suspected duplicate evidence is insufficient to remove distinct event IDs.
    candidates = [r for r in canonical if r['retrospective_candidate']]
    groups = defaultdict(list)
    for row in candidates:
        groups[(row['occurrence_date_start'], row['occurrence_date_end_inclusive'])].append(row)
    group_rows = [{'date_start': a, 'date_end_inclusive': b, 'candidate_points': len(rows),
                   'mapped_points': sum(r['inventory'] != 'reports' for r in rows),
                   'is_independent_storm_verified': False} for (a,b),rows in sorted(groups.items())]
    write_csv('all_audited_records.csv', records)
    write_csv('canonical_records.csv', canonical)
    write_csv('retrospective_candidates.csv', candidates)
    write_csv('source_reviewed_records.csv', [r for r in records if r['source_review_status'] != 'NOT_REVIEWED'])
    write_csv('original_inventory_crosswalk.csv', crosswalk)
    write_csv('nearby_pairs_for_review.csv', nearby)
    write_csv('event_date_windows.csv', group_rows)
    summary = {'generated_utc': datetime.now(timezone.utc).isoformat(), 'nasa_records': nasa_count,
        'original_vietnam_points': len(crosswalk), 'original_matched_source_copies': matched, 'original_supplement_points': supplemented,
        'audited_records': len(records), 'canonical_records': len(canonical), 'exact_duplicate_records': 0,
        'suspected_duplicate_records': sum(bool(r['suspected_duplicate_of']) for r in records),
        'status_counts': dict(Counter(r['candidate_status'] for r in records)),
        'inventory_counts': dict(Counter(r['inventory'] for r in records)),
        'flag_counts': dict(Counter(flag for r in records for flag in r['flags'].split(';') if flag)),
        'date_windows_of_candidates': len(group_rows), 'nearby_pairs_for_review': len(nearby),
        'reports_with_time_text': sum(r['time_text_well_formed'] for r in canonical if r['inventory']=='reports'),
        'article_day_supported_records': sum(r['source_review_status']=='ARTICLE_DAY_SUPPORTED_NOT_INDEPENDENT_GROUND_TRUTH' for r in records),
        'catalog_occurrence_days_corrected': sum('catalog_occurrence_day_corrected_from_source' in r['flags'] for r in records),
        'verified_24h_forecast_labels': 0, 'verified_negative_labels': 0,
        'real_training_ready': False, 'source_urls_checked_live': bool(source_access),
        'source_url_access_attempts': len(source_access),
        'source_access_status_counts': dict(Counter(r['access_status'] for r in source_access)),
        'source_hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
        'notes': ['Candidates are source-supported retrospective event associations, not independently verified per-point 24h labels.',
                  'Original publication uses multi-day event windows; NASA calendar dates do not establish exact occurrence times.',
                  'Nearby pairs are not deleted automatically; separate landslides may occur close together.',
                  'Footprint polygons alone do not establish monitored non-events in a 24h window.',
                  'No future observed rainfall, invented negative labels, fabricated issue times or split assignments were generated.']}
    (OUT / 'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    assert len({r['record_id'] for r in records}) == len(records)
    assert all(r['suspected_duplicate_of'] in {q['record_id'] for q in records} for r in records if r['suspected_duplicate_of'])
    print(json.dumps({k:v for k,v in summary.items() if k not in ['source_hashes','notes']},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
