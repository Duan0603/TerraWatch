"""Bounded public news crawl. Article candidates are never training labels."""
import hashlib
import json
import re
import time
import html
from importlib.metadata import version
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

import pandas as pd
import requests
from bs4 import BeautifulSoup
from protego import Protego

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw/public_event_crawl'
OUT=ROOT/'data/processed/public_event_crawl'
BODY_SELECTORS=['[itemprop="articleBody"]','.article__body','.article-body','.detail-content',
    '.detail__content','.content-detail','#content-detail','#main-detail-body',
    '[data-role="content"]','.td-post-content','[class^="ExternalClass"]',
    '[id$="RichHtmlField"]','article']


def normalize(url):
    p=urlsplit(url)
    if p.scheme not in {'http','https'} or p.username or p.password or p.port is not None:
        raise ValueError('Invalid public URL')
    host=(p.hostname or '').lower()
    query=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
           if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid'}]
    return urlunsplit(('https',host,p.path or '/',urlencode(query),''))


def allowed(url,domains):
    try:return urlsplit(normalize(url)).hostname.removeprefix('www.') in domains
    except ValueError:return False


def get_public(url,cfg,redirect_guard=None):
    redirects=[]
    origin=(urlsplit(url).scheme,urlsplit(url).netloc.lower())
    with requests.Session() as session:
        session.trust_env=False  # No netrc credentials, browser cookies or account session.
        for _ in range(4):
            if not allowed(url,cfg['allowed_domains']):raise ValueError('External redirect not followed')
            with session.get(url,headers={'User-Agent':cfg['user_agent']},timeout=(8,20),
                             allow_redirects=False,stream=True) as response:
                if response.is_redirect:
                    url=urljoin(url,response.headers['Location'])
                    if (urlsplit(url).scheme,urlsplit(url).netloc.lower())!=origin:
                        raise ValueError('Cross-origin redirect not followed; seed destination explicitly')
                    if redirect_guard and not redirect_guard(url):raise ValueError('Redirect denied by crawl policy')
                    redirects.append(url);continue
                data=bytearray()
                for chunk in response.iter_content(65536):
                    data.extend(chunk)
                    if len(data)>cfg['max_body_bytes']:raise ValueError('Response exceeds bounded size')
                return {'status':response.status_code,'final_url':url,'redirects':redirects,
                        'content_type':response.headers.get('Content-Type',''),'payload':bytes(data)}
    raise ValueError('Too many redirects')


def ld_objects(value):
    if isinstance(value,list):
        for v in value:yield from ld_objects(v)
    elif isinstance(value,dict):
        yield value
        yield from ld_objects(value.get('@graph',[]))


def valid_robots_payload(payload):
    text=payload.decode('utf-8-sig',errors='replace').lstrip()
    if text.startswith(('<','{','[')):return False
    lines=[line for line in text.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    return not lines or bool(re.search(r'(?im)^\s*(user-agent|allow|disallow|sitemap|crawl-delay|request-rate|visit-time|host)\s*:',text))


def extract(payload,url):
    soup=BeautifulSoup(payload,'html.parser')
    linked=[urljoin(url,a['href']) for a in soup.select('a[href]')
            if any(k in a.get_text(' ',strip=True).casefold() for k in ['sạt lở','lũ quét','sạt trượt'])]
    title=soup.select_one('meta[property="og:title"]')
    title=title.get('content','') if title else (soup.title.get_text(' ',strip=True) if soup.title else '')
    published='';body='';method='NO_ARTICLE_BODY_EXTRACTED'
    lead='';lead_method=''
    for selector in ['.detail-sapo','.article__sapo','.article-sapo','.detail__sapo','[itemprop="description"]']:
        element=soup.select_one(selector)
        if element:
            lead=element.get_text(' ',strip=True);lead_method='SELECTOR:'+selector
            if lead:break
    for script in soup.select('script[type="application/ld+json"]'):
        try:objects=list(ld_objects(json.loads(script.string or script.get_text())))
        except (ValueError,TypeError):continue
        for item in objects:
            kind=item.get('@type',[]);kind=[kind] if isinstance(kind,str) else kind
            kind=[k for k in kind if isinstance(k,str)] if isinstance(kind,list) else []
            if not set(kind)&{'NewsArticle','Article','ReportageNewsArticle'}:continue
            if isinstance(item.get('headline'),str):title=item['headline']
            if isinstance(item.get('datePublished'),str):published=item['datePublished']
            if isinstance(item.get('articleBody'),str) and len(item['articleBody'])>100:
                body=BeautifulSoup(item['articleBody'],'html.parser').get_text(' ',strip=True)
                method='JSONLD_ARTICLE_BODY'
    if not published:
        meta=soup.select_one('meta[property="article:published_time"],meta[name="pubdate"],meta[name="publication_date"]')
        if meta:published=meta.get('content','')
    path=urlsplit(url).path
    listing='/tu-khoa/' in path or '/tag/' in path or bool(re.search(r'-tag\d+\.html$',path))
    if listing:body='';method='LISTING_NOT_EVENT_ARTICLE'
    elif not body:
        explicit_body_present=False
        for selector in BODY_SELECTORS[:-1]:
            if soup.select(selector):explicit_body_present=True
            for element in soup.select(selector):
                # Work on a copy; avoid corrupting later selectors or discovery links.
                candidate=BeautifulSoup(str(element),'html.parser')
                for tag in candidate.select('script,style,noscript,nav,aside,header,footer,form,.related-news,.related-articles,.advertisement'):
                    tag.decompose()
                text=candidate.get_text(' ',strip=True)
                if len(text)>=100:
                    body=text;method='SELECTOR:'+selector;break
            if body:break
        # Never fall through from an empty/video-only body to unrelated article cards.
        if not body and not explicit_body_present and published and len(soup.select('article'))==1:
            candidate=BeautifulSoup(str(soup.select_one('article')),'html.parser')
            for tag in candidate.select('script,style,noscript,nav,aside,header,footer,form'):tag.decompose()
            text=candidate.get_text(' ',strip=True)
            if len(text)>=100:body=text;method='SELECTOR:article'
    dates=list(dict.fromkeys(re.findall(r'\b(?:0?[1-9]|[12]\d|3[01])[/.-](?:0?[1-9]|1[0-2])(?:[/.-](?:19|20)\d{2})?\b',body)))[:40]
    title=html.unescape(str(title));low=title.casefold()
    kind=('LISTING_NOT_EVENT_ARTICLE' if listing else
          'WARNING_OR_PREPAREDNESS_NOT_EVENT' if any(k in low for k in ['cảnh báo','nguy cơ','phòng ngừa','ứng phó']) else
          'RIVERBANK_OR_COASTAL_SCOPE_REVIEW' if any(k in low for k in ['bờ sông','bờ biển','xói lở']) else
          'ENGINEERED_SLOPE_OR_WORKS_SCOPE_REVIEW' if any(k in low for k in ['khởi tố','ta luy','taluy','công trình']) else
          'EVENT_OR_CONTEXT_CANDIDATE_NOT_VERIFIED')
    return {'title':str(title),'published_at_raw':published,'body_text':body,'lead_text':lead,
            'lead_extraction_method':lead_method,
            'body_extraction_method':method,'title_screening_heuristic':kind,
            'date_like_strings_not_event_dates':dates,'links':linked}


def main():
    config_path=ROOT/'public_crawl_sources.json'
    cfg=json.loads(config_path.read_text(encoding='utf-8'))
    RAW.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    (RAW/'robots').mkdir(exist_ok=True)
    robots={};robot_sources=[];last_request={}
    def pace(host,delay):
        host=host.removeprefix('www.')
        wait=delay-(time.monotonic()-last_request.get(host,0))
        if wait>0:time.sleep(wait)
        last_request[host]=time.monotonic()
    def permitted(url):
        host=urlsplit(url).hostname
        if host not in robots:
            try:
                pace(host,cfg['request_delay_seconds'])
                result=get_public('https://'+host+'/robots.txt',cfg)
                path=RAW/'robots'/(host+'.txt');path.write_bytes(result['payload'])
                rp=Protego.parse(result['payload'].decode('utf-8-sig',errors='replace'))
                valid=result['status']==200 and valid_robots_payload(result['payload'])
                robots[host]=(rp if valid else None,result['status'])
                robot_sources.append({'host':host,'status':result['status'],'path':path.relative_to(ROOT).as_posix(),
                    'sha256':hashlib.sha256(result['payload']).hexdigest()})
            except (requests.RequestException,ValueError) as error:
                robots[host]=(None,0);robot_sources.append({'host':host,'status':0,'error_type':type(error).__name__})
        rp,status=robots[host]
        if status==404:return True,'ROBOTS_404_NO_RULES',cfg['request_delay_seconds']
        if rp is None:return False,'ROBOTS_UNAVAILABLE_OR_INVALID',cfg['request_delay_seconds']
        delay=max(cfg['request_delay_seconds'],rp.crawl_delay(cfg['user_agent']) or 0)
        rate=rp.request_rate(cfg['user_agent'])
        if rate:delay=max(delay,rate.seconds/rate.requests)
        if delay>60 or rp.visit_time(cfg['user_agent']) is not None:
            return False,'DEFERRED_EXTENDED_CRAWL_TIMING_RULE',delay
        return rp.can_fetch(url,cfg['user_agent']),'ROBOTS_RULES_CHECKED',delay
    def redirect_permitted(url):
        if not allowed(url,cfg['allowed_domains']):return False
        okay,policy,delay=permitted(url)
        if urlsplit(url).hostname.removeprefix('www.') in paused_hosts:return False
        if okay:pace(urlsplit(url).hostname,delay)
        return okay
    pending=deque((u,0,'SEARCH_SEED') for u in cfg['seed_urls'])
    seen=set();per_host=Counter();records=[];paused_hosts=set()
    while pending and len(records)<cfg['max_pages']:
        raw_url,depth,discovered=pending.popleft()
        try:url=normalize(raw_url)
        except ValueError:continue
        if not allowed(url,cfg['allowed_domains']) or url in seen:continue
        seen.add(url);host=urlsplit(url).hostname.removeprefix('www.')
        if per_host[host]>=cfg['max_pages_per_domain']:continue
        per_host[host]+=1
        key=hashlib.sha256(url.encode()).hexdigest()[:20]
        row={'article_id':key,'source_url':url,'depth':depth,'discovered_via':discovered,
             'retrieved_utc':datetime.now(timezone.utc).isoformat(),'status':'NOT_FETCHED',
             'event_date_verified':False,'binary_label':'','training_ready':False}
        if host in paused_hosts:
            row['status']='DOMAIN_PAUSED_AFTER_ACCESS_OR_RATE_LIMIT';records.append(row);continue
        okay,policy,delay=permitted(url);row['robots_policy']=policy
        if not okay:
            row['status']='ROBOTS_DENIED_OR_UNAVAILABLE';records.append(row);continue
        page=RAW/(key+'.html');meta=RAW/(key+'.json')
        try:
            cached=json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
            if page.exists() and cached.get('source_url')==url and cached.get('html_sha256')==hashlib.sha256(page.read_bytes()).hexdigest():
                payload=page.read_bytes();row.update(cached);row['cache_reused']=True
            else:
                pace(host,delay);result=get_public(url,cfg,redirect_guard=redirect_permitted)
                row.update(http_status=result['status'],final_url=result['final_url'])
                if result['status'] in {401,403,429}:paused_hosts.add(host)
                if result['status']!=200 or 'html' not in result['content_type'].lower():
                    row['status']='HTTP_OR_NON_HTML_UNAVAILABLE';records.append(row);continue
                payload=result['payload'];page.write_bytes(payload)
                row['html_sha256']=hashlib.sha256(payload).hexdigest()
            info=extract(payload,row.get('final_url',url));linked=info.pop('links');body=info.pop('body_text');lead=info.pop('lead_text')
            text_path=RAW/(key+'.txt');text_path.write_text(body,encoding='utf-8')
            lead_path=RAW/(key+'.lead.txt');lead_path.write_text(lead,encoding='utf-8')
            row.update(info,html_file=page.relative_to(ROOT).as_posix(),
                text_file=text_path.relative_to(ROOT).as_posix(),body_text_sha256=hashlib.sha256(body.encode()).hexdigest(),
                lead_file=lead_path.relative_to(ROOT).as_posix(),lead_text_sha256=hashlib.sha256(lead.encode()).hexdigest(),
                body_characters=len(body),status='ARTICLE_EXTRACTED_NOT_VERIFIED' if body else 'HTML_RETRIEVED_NO_ARTICLE_BODY')
            meta.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
            if depth<cfg['max_depth']:
                pending.extend((u,depth+1,key) for u in linked if allowed(u,cfg['allowed_domains']))
        except (requests.RequestException,ValueError) as error:
            row['status']='FETCH_FAILED';row['error_type']=type(error).__name__
        records.append(row)
        print('PUBLIC_CRAWL',len(records),'/',cfg['max_pages'],host,row['status'],flush=True)
    bodies={}
    for row in records:
        digest=row.get('body_text_sha256') if row.get('body_characters',0)>0 else None
        row['exact_body_duplicate_of_article_id']=bodies.get(digest,'') if digest else ''
        if digest:bodies.setdefault(digest,row['article_id'])
    (RAW/'run_manifest.json').write_text(json.dumps({'pages':records,'robots':robot_sources},ensure_ascii=False,indent=2),encoding='utf-8')
    table=pd.DataFrame([{**r,'date_like_strings_not_event_dates':json.dumps(r.get('date_like_strings_not_event_dates',[]),ensure_ascii=False)} for r in records])
    table.to_csv(OUT/'article_candidates.csv',index=False,encoding='utf-8-sig')
    summary={'article_urls_considered':len(records),'status_counts':dict(Counter(r['status'] for r in records)),
        'host_counts':dict(Counter(urlsplit(r['source_url']).hostname for r in records)),
        'organization_domain_counts':dict(Counter(urlsplit(r['source_url']).hostname.removeprefix('www.') for r in records)),
        'title_heuristic_counts':dict(Counter(r.get('title_screening_heuristic','NOT_EXTRACTED') for r in records)),
        'exact_body_duplicate_articles':sum(bool(r['exact_body_duplicate_of_article_id']) for r in records),
        'extractor_dependency_versions':{name:version(name) for name in ['beautifulsoup4','protego']},
        'event_labels_created':0,'training_ready':False,
        'scope':'Bounded initial crawl, not exhaustive national coverage. Search seeds plus one link hop, within configured domain/page limits. Robots denied/unavailable pages are not fetched. No account/login or browser session.',
        'evidence_policy':'Publication metadata and date-like text are NOT occurrence dates. Titles are screening heuristics, not event adjudication. No coordinates inferred from publisher/organization metadata. Articles may repeat events, discuss warnings, riverbanks, historic incidents or several events.',
        'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in {config_path,Path(__file__).resolve(),RAW/'run_manifest.json',
                      *[ROOT/r[k] for r in records for k in ['html_file','text_file','lead_file'] if r.get(k)],
                      *[RAW/(r['article_id']+'.json') for r in records if r.get('html_file')],
                      *[ROOT/r['path'] for r in robot_sources if r.get('path')]}},
        'output_sha256':hashlib.sha256((OUT/'article_candidates.csv').read_bytes()).hexdigest()}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='source_sha256'},ensure_ascii=True,indent=2),flush=True)


if __name__=='__main__':main()
