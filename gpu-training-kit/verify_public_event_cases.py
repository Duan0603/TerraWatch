"""Cross-reference public cases with existing inventories without merging or labeling."""
import hashlib
import json
import math
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd
from rasterio.warp import transform

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data/processed/public_case_verification'
RAW = ROOT / 'data/raw/public_case_followup'
NS = {'k': 'http://www.opengis.net/kml/2.2'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_pins(pins):
    for name, expected in pins.items():
        if sha(ROOT / name) != expected:
            raise ValueError(f'Changed evidence: {name}')


def validate_followup_sources(manifest):
    pins = manifest['source_sha256']
    sources = {}
    for source in manifest['sources']:
        source_id = source['source_id']
        if source_id in sources:
            raise ValueError('Duplicate followup source identifier')
        sources[source_id] = source
        if source['status'] != 'RETRIEVED':
            continue
        metadata = RAW / (source_id + '.json')
        paths = [source['path'], metadata.relative_to(ROOT).as_posix()]
        if source['kind'] != 'KMZ':
            paths.append(source['text_path'])
        if any(path not in pins for path in paths) or source['sha256'] != pins[source['path']]:
            raise ValueError('Followup source outside validated closure')
        if json.loads(metadata.read_text(encoding='utf-8')) != source:
            raise ValueError('Followup source differs from pinned metadata')
    return sources


def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower().replace('đ', 'd'))
                   if unicodedata.category(c) != 'Mn')


def date_overlap(start, end, other_start, other_end):
    return bool(other_start and other_end and start <= other_end and other_start <= end)


def dms(text):
    match = re.fullmatch(r'(\d+):(\d+):([\d.]+)\s*([NSEW])', text)
    if not match:
        raise ValueError('Unexpected DMS format')
    degrees, minutes, seconds = map(float, match.groups()[:3])
    if minutes >= 60 or seconds >= 60:
        raise ValueError('Invalid DMS')
    return (degrees + minutes / 60 + seconds / 3600) * (-1 if match[4] in 'SW' else 1)


def kmz_points(path):
    # Read only bounded KML bytes; never extract files, fetch NetworkLink/icons or use LookAt cameras.
    with zipfile.ZipFile(path) as archive:
        infos = [i for i in archive.infolist() if i.filename.lower().endswith('.kml')]
        if len(infos) != 1 or infos[0].file_size > 5_000_000:
            raise ValueError('Expected one bounded KML')
        payload = archive.read(infos[0])
    if b'<!DOCTYPE' in payload.upper() or b'<!ENTITY' in payload.upper():
        raise ValueError('KML entity declarations rejected')
    root = ET.fromstring(payload)
    points = []
    for placemark in root.findall('.//k:Placemark', NS):
        for coordinate in placemark.findall('./k:Point/k:coordinates', NS):
            values = (coordinate.text or '').strip().split(',')
            lon, lat = map(float, values[:2])
            if not math.isfinite(lon) or not math.isfinite(lat) or not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError('Invalid KML point')
            points.append((lon, lat))
    if len(points) != 1:
        raise ValueError('Expected exactly one reference pin; no footprint inferred')
    return points[0]


def metric_points(longitudes, latitudes):
    x, y = transform('EPSG:4326', 'EPSG:32648', list(longitudes), list(latitudes))
    return list(zip(x, y))


def build():
    case_dir = ROOT / 'data/processed/public_event_crawl'
    old_summary = json.loads((case_dir / 'summary.json').read_text(encoding='utf-8'))
    case_summary = json.loads((case_dir / 'case_summary.json').read_text(encoding='utf-8'))
    manifest = json.loads((RAW / 'manifest.json').read_text(encoding='utf-8'))
    verify_pins(old_summary['source_sha256'])
    verify_pins(case_summary['source_sha256'])
    verify_pins(manifest['source_sha256'])
    sources = validate_followup_sources(manifest)
    cases = pd.read_csv(case_dir / 'case_candidates.csv', keep_default_na=False).set_index('case_id')
    review_path = ROOT / 'public_case_verification_reviews.json'
    reviews = json.loads(review_path.read_text(encoding='utf-8'))
    ids = [r['case_id'] for r in reviews['cases']]
    if len(set(ids)) != len(ids) or set(ids) != set(cases.index):
        raise ValueError('Review must cover each current case exactly once')
    inventory_path = ROOT / 'data/processed/label_audit/all_audited_records.csv'
    polygons_path = ROOT / 'data/processed/polygon_audit/all_polygon_records.csv'
    inventory = pd.read_csv(inventory_path, keep_default_na=False)
    polygons = pd.read_csv(polygons_path, keep_default_na=False)
    decisions, evidence, matches, features, nearest = [], [], [], [], []
    for review in reviews['cases']:
        case_id = review['case_id']
        original = cases.loc[case_id].to_dict()
        start, end = original['date_start'], original['date_end']
        overlap = inventory[inventory.apply(lambda r: date_overlap(start, end, r.occurrence_date_start,
                                                                    r.occurrence_date_end_inclusive), axis=1)]
        for claim in review['evidence']:
            source = sources[claim['source_id']]
            if source['status'] != 'RETRIEVED':
                raise ValueError('Unavailable evidence source')
            text = (ROOT / source['text_path']).read_text(encoding='utf-8')
            if any(cue not in text for cue in claim['cues']):
                raise ValueError(f'Missing cue for {case_id}: {claim["source_id"]}')
            evidence.append(dict(case_id=case_id, source_id=claim['source_id'], source_url=source['url'],
                                 source_sha256=source['sha256'], claim=claim['claim'],
                                 cues_json=json.dumps(claim['cues'], ensure_ascii=False)))
        # Calendar overlap is only a retrieval aid, never event identity.
        if review.get('record_hint'):
            candidate = overlap[overlap.record_id == review['record_hint']]
            if len(candidate) != 1:
                raise ValueError('Report hint not a unique calendar-compatible record')
            record = candidate.iloc[0]
            place = folded(str(record.event_title) + ' ' + str(record.location_description))
            if not all(term in place for term in review['match_keywords']):
                raise ValueError('Report hint place mismatch')
            matches.append(dict(case_id=case_id, record_id=record.record_id,
                                relation='STRONG_REPORT_CORROBORATION_NOT_GEOMETRY_MATCH',
                                location_uncertainty_m=record.reported_location_uncertainty_m,
                                merged=False, training_ready=False))
        district = overlap[overlap.original_district == review.get('district_hint', '__none__')]
        for _, record in district.iterrows():
            matches.append(dict(case_id=case_id, record_id=record.record_id,
                                relation='DISTRICT_CALENDAR_ASSOCIATION_ONLY_NOT_SAME_FAILURE',
                                location_uncertainty_m=record.reported_location_uncertainty_m,
                                merged=False, training_ready=False))
        local_features = []
        if review.get('spatial_source'):
            source_id = review['spatial_source']
            source = sources[source_id]
            text = (ROOT / source['text_path']).read_text(encoding='utf-8')
            lat = re.search(r'Latitude\s*:\s*(\d+:\d+:[\d.]+ N)', text)
            lon = re.search(r'Longitude\s*:\s*(\d+:\d+:[\d.]+ E)', text)
            if not lat or not lon:
                raise ValueError('Missing explicit report coordinate fields')
            kmz_source = sources[source_id + '_kmz']
            if kmz_source['status'] != 'RETRIEVED' or kmz_source['discovered_from'] != source['url']:
                raise ValueError('KMZ parent relation mismatch')
            coords = [('REPORT_DMS', (dms(lon[1]), dms(lat[1])), source),
                      ('KMZ_PLACEMARK_POINT', kmz_points(ROOT / kmz_source['path']), kmz_source)]
            for coordinate_kind, (longitude, latitude), coordinate_source in coords:
                feature = dict(type='Feature', geometry=dict(type='Point', coordinates=[longitude, latitude]),
                               properties=dict(case_id=case_id, coordinate_kind=coordinate_kind,
                                               source_url=coordinate_source['url'], source_sha256=coordinate_source['sha256'],
                                               position_role='EVENT_REFERENCE_PIN_INITIATION_VS_IMPACT_UNSPECIFIED',
                                               location_uncertainty_m=None, assessment_unit=None,
                                               binary_label=None, training_ready=False))
                local_features.append(feature)
            features.extend(local_features)
            xy = metric_points([c[1][0] for c in coords], [c[1][1] for c in coords])
            pin_separation = math.dist(*xy)
            # Rank only district/day-associated points. Distance is not a match threshold.
            if len(district):
                positions = metric_points(district.longitude, district.latitude)
                distances = sorted((math.dist(xy[1], position), str(record_id))
                                   for position, record_id in zip(positions, district.record_id))
                for rank, (distance, record_id) in enumerate(distances[:5], 1):
                    nearest.append(dict(case_id=case_id, reference='KMZ_PLACEMARK_POINT', rank=rank,
                                        record_id=record_id, distance_m_utm48=round(distance, 3),
                                        relation='NEAREST_REVIEW_CANDIDATE_NOT_VERIFIED_MATCH', training_ready=False))
        else:
            pin_separation = ''
        row = dict(case_id=case_id, place=original['place'],
                   original_date_start=start, original_date_end=end,
                   date_start_candidate=review.get('date_start_candidate', start),
                   date_end_candidate=review.get('date_end_candidate', end),
                   inventory_status=review['inventory_status'], clock_status=review['clock_status'],
                   point_inventory_calendar_overlap_count=len(overlap),
                   district_calendar_relation_count=len(district),
                   point_inventory_same_year_count=int((inventory.occurrence_date_start.str[:4] == start[:4]).sum()),
                   polygon_inventory_same_year_count=int((polygons.publication_associated_year.astype(str) == start[:4]).sum()),
                   supporting_followup_sources=len(review['evidence']), spatial_reference_pins=len(local_features),
                   report_vs_kmz_pin_separation_m=pin_separation,
                   latitude='', longitude='', assessment_unit='', binary_label='',
                   event_date_verified=False, training_ready=False, next_action=review['next_action'])
        decisions.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in [('reviewed_cases.csv', decisions), ('source_evidence.csv', evidence),
                       ('inventory_relations.csv', matches), ('nearest_inventory_review.csv', nearest)]:
        pd.DataFrame(rows).to_csv(OUT / name, index=False, encoding='utf-8-sig')
    (OUT / 'spatial_reference_candidates.geojson').write_text(
        json.dumps(dict(type='FeatureCollection', features=features), ensure_ascii=False, indent=2), encoding='utf-8')
    pins = {p.relative_to(ROOT).as_posix(): sha(p) for p in [review_path, Path(__file__), inventory_path, polygons_path,
            case_dir / 'summary.json', case_dir / 'case_summary.json', RAW / 'manifest.json']}
    summary = dict(cases_reviewed=len(decisions), additional_sources_retrieved=sum(r['status'] == 'RETRIEVED' for r in manifest['sources']),
                   strongest_report_correspondences=sum('STRONG_REPORT' in r['relation'] for r in matches),
                   district_day_associations=len(matches) - sum('STRONG_REPORT' in r['relation'] for r in matches),
                   case_clock_status_counts=dict(Counter(r['clock_status'] for r in decisions)),
                   cases_with_reference_coordinates=sum(r['spatial_reference_pins'] > 0 for r in decisions),
                   reference_pin_features=len(features), event_footprints_retrieved=0,
                   records_merged=0, verified_training_labels_created=0, verified_absence_labels_created=0,
                   training_ready=False, source_sha256=pins,
                   output_sha256={p.name: sha(p) for p in OUT.iterdir() if p.suffix in {'.csv', '.geojson'}},
                   policy=reviews['policy'])
    (OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'source_sha256', 'output_sha256'}}, indent=2))


if __name__ == '__main__':
    build()
