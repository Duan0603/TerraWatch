"""Cache public source pages and retrieval provenance; HTTP success is NOT verification.
Never supplies account cookies, bypasses login or infers occurrence from publication.
"""
import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse, urlunparse
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'data/raw/label_source_pages'


class PageText(HTMLParser):
    def __init__(self):
        super().__init__(); self.skip = 0; self.lines = []; self.titles = []; self.in_title = False
    def handle_starttag(self,tag,attrs):
        if tag in {'script','style','noscript'}: self.skip += 1
        if tag == 'title': self.in_title = True
        if tag in {'p','div','br','h1','h2','li'}: self.lines.append('\n')
    def handle_endtag(self,tag):
        if tag in {'script','style','noscript'}: self.skip = max(0,self.skip-1)
        if tag == 'title': self.in_title = False
    def handle_data(self,data):
        if not self.skip:
            self.lines.append(data)
            if self.in_title: self.titles.append(data)


def access_urls(url):
    parsed = urlparse(url)
    if parsed.netloc in {'www.google.com','google.com'}:
        target = parse_qs(parsed.query).get('url',parse_qs(parsed.query).get('q',[]))
        if target: parsed = urlparse(target[0])
    if parsed.scheme not in {'http','https'} or not parsed.netloc or parsed.username:
        return []
    parsed = parsed._replace(scheme='https',fragment='')
    urls = [urlunparse(parsed)]
    if parsed.hostname == 'english.vietnamnet.vn':
        match = re.search(r'/(\d+)/([^/]+)\.html$',parsed.path)
        if match:
            slug = re.sub('-+','-',match[2])
            urls.insert(0,f'https://vietnamnet.vn/en/{slug}-E{match[1]}.html')
    return list(dict.fromkeys(urls))


def fetch(url):
    key = hashlib.sha256(url.encode()).hexdigest()[:20]
    cache = OUT/(key+'.json')
    if cache.exists():
        previous = json.loads(cache.read_text(encoding='utf-8'))
        if previous.get('page_file') and (OUT/previous['page_file']).exists():
            if hashlib.sha256((OUT/previous['page_file']).read_bytes()).hexdigest() == previous.get('sha256'):
                return previous
    row = {'source_url':url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),
        'verification_status':'NOT_REVIEWED','attempts':[],'page_file':None,'title':None}
    for candidate in access_urls(url):
        try:
            with requests.get(candidate,timeout=(8,16),stream=True) as response:
                attempt = {'requested_url':candidate,'final_url':response.url,'status_code':response.status_code,
                    'content_type':response.headers.get('Content-Type','')}
                row['attempts'].append(attempt)
                response.raise_for_status()
                payload = bytearray()
                for chunk in response.iter_content(65536):
                    payload.extend(chunk)
                    if len(payload)>3_000_000: raise ValueError('Page exceeds 3MB bounded fetch')
            content = bytes(payload)
            if 'html' not in attempt['content_type'].lower():
                raise ValueError('Non-HTML source requires separate review')
            page = OUT/(key+'.html'); page.write_bytes(content)
            match = re.search(br'charset=["\s]*([A-Za-z0-9_-]+)',content[:12000],re.I)
            encoding = match[1].decode() if match else 'utf-8'
            try: text = content.decode(encoding,errors='replace')
            except LookupError: text = content.decode('utf-8',errors='replace')
            parser = PageText(); parser.feed(text)
            (OUT/(key+'.txt')).write_text('\n'.join(' '.join(s.split()) for s in ''.join(parser.lines).splitlines() if s.strip()),encoding='utf-8')
            row.update(page_file=page.name,sha256=hashlib.sha256(content).hexdigest(),title=' '.join(parser.titles).strip(),
                text_file=key+'.txt',access_status='HTML_RETRIEVED_NOT_CONTENT_VERIFIED')
            break
        except (requests.RequestException,ValueError) as error:
            row['attempts'].append({'requested_url':candidate,'error':type(error).__name__+': '+str(error)[:180]})
    row.setdefault('access_status','UNAVAILABLE_IN_THIS_FETCH')
    cache.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
    return row


def source_access_row(inventory, properties, lookup):
    url = properties.get('source_link') or ''
    result = lookup.get(url,{'access_status':'MISSING_SOURCE_URL'})
    return {'objectid':properties['objectid'],'inventory':inventory,'source_url':url,
        'access_status':result['access_status'],'cached_text':result.get('text_file',''),'content_verified':False}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    records = []
    for name in ['vietnam_reports_points.geojson','vietnam_event_points.geojson']:
        inventory = 'reports' if 'reports' in name else 'mapped'
        records.extend((inventory,f) for f in json.loads((ROOT/'data/raw'/name).read_text(encoding='utf-8'))['features'])
    urls = sorted({f['properties'].get('source_link') for _,f in records if f['properties'].get('source_link')})
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = {pool.submit(fetch,url):url for url in urls}
        for future in as_completed(pending):
            row = future.result(); results.append(row)
            print(len(results),'/',len(urls),row['access_status'],urlparse(row['source_url']).netloc,flush=True)
    results.sort(key=lambda r:r['source_url'])
    (OUT/'manifest.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    lookup = {r['source_url']:r for r in results}
    with (OUT/'record_source_access.csv').open('w',newline='',encoding='utf-8-sig') as file:
        writer = csv.DictWriter(file,fieldnames=['objectid','inventory','source_url','access_status','cached_text','content_verified'])
        writer.writeheader()
        for inventory,f in records:
            writer.writerow(source_access_row(inventory,f['properties'],lookup))


if __name__ == '__main__':
    main()
