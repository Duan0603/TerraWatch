"""Bounded explicit-source followup, preserving the previous crawl snapshot."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from protego import Protego

from crawl_public_events import get_public, valid_robots_payload

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw/public_case_followup'
CONFIG = ROOT / 'public_case_followup_sources.json'
DOMAINS = ['landslides.org', 'qdnd.vn', 'baochinhphu.vn', 'vov.gov.vn', 'tuoitre.vn']
CFG = dict(allowed_domains=DOMAINS, max_body_bytes=5_000_000,
           user_agent='GeoSentryResearchBot/0.1 (bounded public academic evidence review)')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document_soup(payload):
    soup = BeautifulSoup(payload, 'html.parser')
    # ASP.NET publishers may wrap the entire article in a form.
    for element in soup.select('script,style,noscript,nav,header,footer'):
        element.decompose()
    return soup


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    robots, last, records, pins, paused = {}, {}, [], {}, set()

    def pace(host, delay=1):
        wait = delay - (time.monotonic() - last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        last[host] = time.monotonic()

    def permitted(url):
        host = urlsplit(url).hostname
        if host not in robots:
            pace(host)
            result = get_public('https://' + host + '/robots.txt', CFG,
                                redirect_guard=lambda _: False)
            path = RAW / (host + '.robots.txt')
            path.write_bytes(result['payload'])
            pins[path.relative_to(ROOT).as_posix()] = sha(path)
            status = result['status']
            valid = status == 200 and valid_robots_payload(result['payload'])
            robots[host] = (status, Protego.parse(result['payload'].decode('utf-8-sig', errors='replace')) if valid else None)
        status, parser = robots[host]
        if status == 404:
            return True, 1
        if parser is None:
            return False, 1
        delay = max(1, parser.crawl_delay(CFG['user_agent']) or 0)
        rate = parser.request_rate(CFG['user_agent'])
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        return (delay <= 60 and parser.visit_time(CFG['user_agent']) is None
                and parser.can_fetch(url, CFG['user_agent'])), delay

    pending = list(json.loads(CONFIG.read_text(encoding='utf-8')))
    def redirect_permitted(url):
        host = urlsplit(url).hostname
        if host in paused:
            return False
        okay, delay = permitted(url)
        if okay:
            pace(host, delay)
        return okay

    for source in pending:  # Only two linked KMZ files may be appended below.
        row = dict(source, checked_utc=datetime.now(timezone.utc).isoformat())
        host = urlsplit(source['url']).hostname
        try:
            if host in paused:
                row['status'] = 'DOMAIN_PAUSED'
                records.append(row)
                continue
            okay, delay = permitted(source['url'])
            if not okay:
                row['status'] = 'ROBOTS_DENIED_OR_UNAVAILABLE'
                records.append(row)
                continue
            extension = '.kmz' if source['kind'] == 'KMZ' else '.html'
            path = RAW / (source['source_id'] + extension)
            oldmeta = RAW / (source['source_id'] + '.json')
            previous = json.loads(oldmeta.read_text(encoding='utf-8')) if oldmeta.exists() else {}
            if path.exists() and previous.get('url') == source['url'] and previous.get('sha256') == sha(path):
                row.update(retrieved_utc=previous['retrieved_utc'], cache_reused=True)
                row.update({k: previous[k] for k in ['final_url', 'redirects', 'http_status'] if k in previous})
            else:
                pace(host, delay)
                result = get_public(source['url'], CFG, redirect_guard=redirect_permitted)
                row['http_status'] = result['status']
                row['final_url'] = result['final_url']
                row['redirects'] = result['redirects']
                if result['status'] in {401, 403, 429}:
                    paused.add(host)
                if result['status'] != 200:
                    raise ValueError('HTTP_UNAVAILABLE')
                if extension == '.html' and 'html' not in result['content_type'].lower():
                    raise ValueError('NON_HTML_RESPONSE')
                if extension == '.kmz' and not result['payload'].startswith(b'PK'):
                    raise ValueError('NON_ZIP_RESPONSE')
                path.write_bytes(result['payload'])
                row['retrieved_utc'] = datetime.now(timezone.utc).isoformat()
            row.update(path=path.relative_to(ROOT).as_posix(), sha256=sha(path), status='RETRIEVED')
            pins[row['path']] = row['sha256']
            if extension == '.html':
                soup = document_soup(path.read_bytes())
                text_path = RAW / (source['source_id'] + '.txt')
                text_path.write_text(soup.get_text(' ', strip=True), encoding='utf-8')
                row['text_path'] = text_path.relative_to(ROOT).as_posix()
                pins[row['text_path']] = sha(text_path)
                if source['kind'] == 'ICL_REPORT':
                    links = [urljoin(source['url'], a['href']) for a in soup.select('a[href]')
                             if urlsplit(a['href']).path.lower().endswith('.kmz')]
                    if len(links) != 1 or urlsplit(links[0]).hostname != host:
                        raise ValueError('Expected one same-host KMZ')
                    pending.append(dict(source_id=source['source_id'] + '_kmz', url=links[0], kind='KMZ',
                                        discovered_from=source['url']))
            oldmeta.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding='utf-8')
            pins[oldmeta.relative_to(ROOT).as_posix()] = sha(oldmeta)
        except (requests.RequestException, ValueError) as error:
            row.update(status='UNAVAILABLE', error_type=type(error).__name__, error=str(error)[:180])
        records.append(row)
        print(source['source_id'], row['status'], flush=True)
    for path in [CONFIG, Path(__file__), ROOT / 'crawl_public_events.py']:
        pins[path.relative_to(ROOT).as_posix()] = sha(path)
    manifest = dict(sources=records, source_sha256=pins, labels_created=0,
                    policy='No logins, external redirects or full-text subscription access. Public explicit sources only.')
    (RAW / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
