"""Bounded collection of public scientific pages and explicitly linked open assets."""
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
RAW = ROOT / 'data/raw/label_validation_sources'
SOURCES = [
    ('khanh2022', 'https://link.springer.com/article/10.1186/s40677-022-00206-5'),
    ('chapter2025', 'https://link.springer.com/chapter/10.1007/978-3-031-89836-5_20'),
    ('langnu2025_preview', 'https://link.springer.com/article/10.1007/s10346-025-02490-2'),
    ('doan337_2021_preview', 'https://link.springer.com/article/10.1007/s10346-021-01664-y'),
    ('mdpi2025', 'https://www.mdpi.com/2072-4292/17/19/3270'),
    ('emsr754', 'https://mapping.emergency.copernicus.eu/activations/EMSR754/'),
]
# Exact public image URLs observed in publisher HTML during the initial source lookup.
# These can remain accessible independently of the automated HTML endpoint.
LINKED_ASSETS = [
    ('chapter2025_fig2','https://media.springernature.com/lw685/springer-static/image/chp%3A10.1007%2F978-3-031-89836-5_20/MediaObjects/978-3-031-89836-5_20_Fig2_HTML.jpg','chapter2025'),
    ('chapter2025_fig4','https://media.springernature.com/lw685/springer-static/image/chp%3A10.1007%2F978-3-031-89836-5_20/978-3-031-89836-5_20_Fig4_Print.tif','chapter2025'),
    ('khanh2022_fig5','https://media.springernature.com/lw685/springer-static/image/art%3A10.1186%2Fs40677-022-00206-5/MediaObjects/40677_2022_206_Fig5_HTML.png','khanh2022'),
    ('khanh2022_fig7','https://media.springernature.com/lw685/springer-static/image/art%3A10.1186%2Fs40677-022-00206-5/MediaObjects/40677_2022_206_Fig7_HTML.png','khanh2022'),
    ('khanh2022_fig8','https://media.springernature.com/lw685/springer-static/image/art%3A10.1186%2Fs40677-022-00206-5/MediaObjects/40677_2022_206_Fig8_HTML.png','khanh2022'),
]
CFG = dict(allowed_domains=['link.springer.com','media.springernature.com','mdpi.com','mapping.emergency.copernicus.eu'],
           max_body_bytes=35_000_000,user_agent='GeoSentryResearchBot/0.1 (user-requested scientific evidence)')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    RAW.mkdir(parents=True,exist_ok=True)
    robots,last,paused,records={}, {},set(),[]
    def pace(host,delay=1):
        wait=delay-(time.monotonic()-last.get(host,0))
        if wait>0:time.sleep(wait)
        last[host]=time.monotonic()
    def allowed(url):
        host=urlsplit(url).hostname
        if host in paused:return False
        if host not in robots:
            pace(host)
            result=get_public('https://'+host+'/robots.txt',CFG,redirect_guard=lambda _:False)
            (RAW/(host+'.robots.txt')).write_bytes(result['payload'])
            valid=result['status']==200 and valid_robots_payload(result['payload'])
            robots[host]=(result['status'],Protego.parse(result['payload'].decode('utf-8-sig',errors='replace')) if valid else None)
        status,parser=robots[host]
        if status==404:pace(host);return True
        if parser is None:return False
        delay=max(1,parser.crawl_delay(CFG['user_agent']) or 0)
        rate=parser.request_rate(CFG['user_agent'])
        if rate:delay=max(delay,rate.seconds/rate.requests)
        if delay>60 or parser.visit_time(CFG['user_agent']) is not None or not parser.can_fetch(url,CFG['user_agent']):return False
        pace(host,delay);return True
    def fetch(name,url,kind,parent=''):
        row=dict(source_id=name,url=url,kind=kind,parent_source_id=parent,checked_utc=datetime.now(timezone.utc).isoformat())
        try:
            if not allowed(url):raise ValueError('ROBOTS_OR_PAUSED_HOST')
            result=get_public(url,CFG,redirect_guard=allowed)
            row.update(http_status=result['status'],final_url=result['final_url'])
            if result['status'] in {401,403,429}:paused.add(urlsplit(url).hostname)
            if result['status']!=200:raise ValueError('HTTP_UNAVAILABLE')
            if kind=='pdf' and not result['payload'].startswith(b'%PDF'):raise ValueError('NOT_PDF')
            if kind=='html' and 'html' not in result['content_type'].lower():raise ValueError('NOT_HTML')
            if kind=='image' and not (result['content_type'].startswith('image/') or
                                      url.lower().endswith('.tif') and result['payload'][:4] in {b'II*\x00',b'MM\x00*'}):raise ValueError('NOT_IMAGE')
            extension='.'+kind if kind!='image' else ('.tif' if urlsplit(url).path.lower().endswith('.tif') else '.png' if '.png' in urlsplit(url).path.lower() else '.jpg')
            path=RAW/(name+extension);path.write_bytes(result['payload'])
            row.update(status='RETRIEVED',path=path.relative_to(ROOT).as_posix(),sha256=sha(path),bytes=path.stat().st_size)
            if kind=='html':
                soup=BeautifulSoup(result['payload'],'html.parser')
                for e in soup.select('script,style,nav,header,footer'):e.decompose()
                text_path=RAW/(name+'.txt');text_path.write_text(soup.get_text(' ',strip=True),encoding='utf-8')
                row.update(text_path=text_path.relative_to(ROOT).as_posix(),text_sha256=sha(text_path))
        except (requests.RequestException,ValueError) as error:
            row.update(status='UNAVAILABLE',error_type=type(error).__name__,reason=str(error)[:160])
        records.append(row);print(name,row['status'],flush=True)
        return row
    for name,url in SOURCES:
        row=fetch(name,url,'html')
        if row['status']!='RETRIEVED':continue
        soup=BeautifulSoup((ROOT/row['path']).read_bytes(),'html.parser')
        # Only open-access papers/chapters get linked PDFs; previews remain previews.
        if name in {'khanh2022','chapter2025'}:
            pdfs=[urljoin(url,a['href']) for a in soup.select('a[href]') if '/content/pdf/' in a['href']]
            for pdf in dict.fromkeys(pdfs):
                if name=='chapter2025' and '_20.pdf' not in pdf:continue
                fetch(name+'_pdf',pdf,'pdf',name);break
        wanted={'khanh2022':[1,5,7,8], 'chapter2025':[2,4],
                'langnu2025_preview':[1,2], 'doan337_2021_preview':[1,2]}.get(name,[])
        figures=soup.select('figure')
        for index in wanted:
            if index>len(figures):continue
            image=figures[index-1].select_one('img[src]')
            if image:fetch(name+'_fig'+str(index),urljoin(url,image['src']),'image',name)
    retrieved={r['source_id'] for r in records if r['status']=='RETRIEVED'}
    for name,url,parent in LINKED_ASSETS:
        if name not in retrieved:fetch(name,url,'image',parent)
    files=[p for p in RAW.iterdir() if p.is_file() and p.name!='manifest.json']
    manifest=dict(sources=records,source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in [Path(__file__),*files]},
                  labels_created=0,training_ready=False,policy='Public explicitly linked sources, no login or subscription PDF download. Figure image coordinates are not GIS georeferencing.')
    (RAW/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')


if __name__=='__main__':main()
