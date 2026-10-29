"""Resumable national IMERG monthly queue. Run on local CPU, not a rented GPU.
Exports research rainfall; does not manufacture labels or as-issued forecasts.
"""
import argparse
import json
import hashlib
import subprocess
import sys
import time
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
import ee
from export_gee import create_task

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'data' / 'raw' / 'rain_history_jobs.json'
SCOPE = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
         for name in ['data/raw/vietnam.geojson', 'export_gee.py']}


def months(start, end):
    cursor = start
    while cursor < end:
        following = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
        stop = min(following, end)
        yield cursor.isoformat(), stop.isoformat()
        cursor = stop


def save(jobs, end):
    temp = MANIFEST.with_suffix('.tmp')
    temp.write_text(json.dumps({'source': 'NASA/GPM_L3/IMERG_V07', 'mode': 'retrospective_revised_not_as_issued',
                               'end_exclusive': end.isoformat(), 'project': 'nhien-504619', 'scope_sha256': SCOPE, 'jobs': jobs}, indent=2), encoding='utf-8')
    temp.replace(MANIFEST)
    (ROOT / 'NIGHT_PROGRESS.json').write_text(json.dumps({
        'updated_utc': datetime.now(timezone.utc).isoformat(),
        'months_total': len(jobs),
        'counts': {s: sum(j['state'] == s for j in jobs) for s in sorted({j['state'] for j in jobs})},
        'real_training_ready': False}, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', default='1998-01-01')
    parser.add_argument('--end', default='2026-10-28', help='Last complete day +1; excludes incomplete newest day')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if start >= end:
        parser.error('start must precede end')
    intervals = list(months(start, end))
    if MANIFEST.exists():
        existing = json.loads(MANIFEST.read_text(encoding='utf-8'))
        jobs = existing['jobs']
        if existing.get('scope_sha256', SCOPE) != SCOPE:
            raise ValueError('Boundary/export configuration changed; do not mix retrievals')
        if [(j['start'], j['end']) for j in jobs] != intervals:
            raise ValueError('Existing manifest interval differs; preserve manifest and choose scope explicitly')
    else:
        jobs = [{'start': a, 'end': b, 'state': 'NEW', 'attempts': 0} for a, b in intervals]
        save(jobs, end)
    ee.Initialize(project='nhien-504619')
    raw = ROOT / 'data' / 'raw'
    country = ee.FeatureCollection(json.loads((raw / 'vietnam.geojson').read_text(encoding='utf-8'))).geometry()
    event_dates = json.loads((ROOT / 'INVENTORY_SUMMARY.json').read_text(encoding='utf-8'))
    core = [date.fromisoformat(d) for d in event_dates['vietnam_event_points.geojson']['records_by_date']]
    reports = [date.fromisoformat(d) for d in event_dates['vietnam_reports_points.geojson']['records_by_date']]
    def priority(job):
        a, b = date.fromisoformat(job['start']), date.fromisoformat(job['end'])
        intersects = lambda dates: any(d >= a and d - timedelta(days=7) < b for d in dates)
        return (0 if intersects(core) else 1 if intersects(reports) else 2, -a.toordinal())
    # Reconcile submissions interrupted before returned operation ID was persisted.
    operations = ee.data.listOperations()
    for job in jobs:
        if job['state'] in ['NEW', 'COMPLETED']:
            continue
        name = 'vietnam_rain_' + job['start'].replace('-', '') + '_' + job['end'].replace('-', '')
        matches = [o for o in operations if o.get('metadata', {}).get('description') == name]
        if matches:
            latest = max(matches, key=lambda o: o['metadata'].get('createTime', ''))
            job['id'] = latest['name'].rsplit('/', 1)[-1]
            job['state'] = 'READY'
        elif job.get('request_id'):
            job['state'] = 'UNSUBMITTED'
        elif job.get('id'):
            raise ValueError('Unmatched legacy submission without request ID; inspect server operations before resubmitting')
    last_download = 0
    final_download_failures = 0
    while True:
        active = [j for j in jobs if j.get('id') and j['state'] not in ['COMPLETED', 'FAILED', 'CANCELLED', 'UNSUBMITTED']]
        if active:
            states = ee.data.getTaskStatus([j['id'] for j in active])
            for job, state in zip(active, states):
                job['state'] = state['state']
                job['eecu_seconds'] = state.get('batch_eecu_usage_seconds')
                if state['state'] == 'COMPLETED':
                    destinations = state.get('destination_uris', [])
                    if not any('1Wsmj7t7n6EBrAy7wZMxbNr6rq1PJ1uYW' in uri for uri in destinations):
                        raise RuntimeError('Export resolved a different Drive folder; inspect destination before proceeding')
                if state['state'] in ['FAILED', 'CANCELLED']:
                    job['error'] = state.get('error_message', state['state'])
                if state['state'] == 'UNKNOWN':
                    save(jobs, end)
                    raise RuntimeError('Unknown operation ID; restart to reconcile server operation identity')
        # Ready + running queue bounded to avoid flooding the account.
        capacity = 12 - sum(j['state'] in ['READY', 'RUNNING'] for j in jobs)
        for job in sorted(jobs, key=priority):
            if capacity <= 0:
                break
            if job['state'] in ['NEW', 'UNSUBMITTED'] or (job['state'] == 'FAILED' and job['attempts'] < 2):
                template = create_task('rain', country, job['start'], job['end'])
                # Reserve/persist id BEFORE submit. Starting same id is idempotent on retry.
                if job['state'] == 'FAILED':
                    job.pop('request_id', None)
                    job.pop('id', None)
                if not job.get('request_id'):
                    job['request_id'] = ee.data.newTaskId()[0]
                    job['attempts'] += 1
                    job['state'] = 'UNSUBMITTED'
                    save(jobs, end)
                response = ee.data.exportImage(job['request_id'], template.config)
                job['id'] = response['name'].rsplit('/', 1)[-1]
                job['state'] = 'READY'
                save(jobs, end)
                print('QUEUED', job['start'], job['end'], job['id'], flush=True)
                capacity -= 1
        save(jobs, end)
        counts = {s: sum(j['state'] == s for j in jobs) for s in sorted({j['state'] for j in jobs})}
        print('PROGRESS', json.dumps(counts), '/', len(jobs), flush=True)
        pending = [j for j in jobs if j['state'] not in ['COMPLETED', 'FAILED', 'CANCELLED'] or (j['state'] == 'FAILED' and j['attempts'] < 2)]
        if args.download and (time.monotonic() - last_download > 180 or not pending):
            command = [sys.executable, str(ROOT / 'download_drive.py')]
            if not pending:
                command.append('--require-history')
            result = subprocess.run(command, check=False)
            if result.returncode:
                print('Download incomplete; retry at next pass', flush=True)
                if not pending:
                    final_download_failures += 1
                    if final_download_failures >= 6:
                        raise RuntimeError('Final local download coverage still incomplete after 6 attempts')
                    time.sleep(30)
                    continue
            last_download = time.monotonic()
        if not pending:
            if any(j['state'] != 'COMPLETED' for j in jobs):
                raise SystemExit('Some exports failed; inspect manifest, do not claim completeness.')
            print('ALL_EXPORTS_COMPLETED', len(jobs), flush=True)
            if args.download:
                subprocess.run([sys.executable, str(ROOT / 'verify_rasters.py')], check=True)
                status_path = ROOT / 'STATUS.json'
                status = json.loads(status_path.read_text(encoding='utf-8'))
                status['raster_collection_complete'] = True
                status['real_training_ready'] = False
                status['rain_months_complete'] = len(jobs)
                status['remaining'] = ['Audit labels, spatial/time uncertainty and monitored non-event samples',
                    'Acquire archived forecasts overlapping occurrence dates', 'Build real CSV and provenance manifest']
                status_path.write_text(json.dumps(status, indent=2), encoding='utf-8')
                subprocess.run([sys.executable, str(ROOT / 'package.py')], check=True)
            return
        time.sleep(20)


if __name__ == '__main__':
    if sys.platform == 'win32':
        import ctypes
        # Keep this machine awake while downloading; display may still turn off.
        if not ctypes.windll.kernel32.SetThreadExecutionState(0x80000001):
            print('WARNING: could not prevent system sleep', flush=True)
    for attempt in range(6):
        try:
            main()
            break
        except (ee.EEException, ConnectionError, TimeoutError, RuntimeError) as error:
            print('RETRY', attempt + 1, type(error).__name__, str(error)[:600], flush=True)
            if attempt == 5:
                raise
            time.sleep(min(10 * 2 ** attempt, 45))
