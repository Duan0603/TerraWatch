"""Summarize actual downloaded Vietnamese records without inventing negatives."""
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    rows = []
    summaries = {}
    for name in ['vietnam_reports_points.geojson', 'vietnam_event_points.geojson']:
        data = json.loads((root / 'data' / 'raw' / name).read_text(encoding='utf-8'))
        dates = Counter()
        for feature in data['features']:
            prop = feature['properties']
            timestamp = prop.get('event_date')
            date = datetime.fromtimestamp(timestamp / 1000, timezone.utc).date().isoformat() if timestamp is not None else ''
            dates[date] += 1
            rows.append({'inventory': name, 'objectid': prop.get('objectid'), 'event_id': prop.get('event_id'),
                         'date_utc_not_exact_occurrence_time': date, 'reported_event_time': prop.get('event_time'),
                         'trigger': prop.get('landslide_trigger'), 'country_code': prop.get('country_code'),
                         'longitude': feature['geometry']['coordinates'][0], 'latitude': feature['geometry']['coordinates'][1],
                         'source_link': prop.get('source_link'), 'citation': prop.get('citation'),
                         'location_accuracy': prop.get('location_accuracy'), 'status': 'UNVERIFIED_NOT_TRAINING_LABEL'})
        summaries[name] = {'records': len(data['features']), 'distinct_dates': len(dates), 'records_by_date': dict(sorted(dates.items()))}
    target = root / 'data' / 'processed'
    target.mkdir(parents=True, exist_ok=True)
    with (target / 'inventory_audit_candidates.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (root / 'INVENTORY_SUMMARY.json').write_text(json.dumps(summaries, indent=2), encoding='utf-8')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()
