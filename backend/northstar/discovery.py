"""Public employer boards. No cookies, candidate data or credentials sent."""
import html
import json
import os
import re
import time
import logging
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from concurrent.futures import ThreadPoolExecutor
import httpx

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT/'.local'/'public-jobs.json'
TRIGGER = ROOT/'.local'/'scan.request'
BOARDS = [
    ('Greenhouse','zenoti','Zenoti','Wellness and beauty'),
    ('Greenhouse','acurussolutions','Acurus Solutions','Healthcare'),
    ('Greenhouse','definitivehcindia','Definitive Healthcare','Healthcare'),
    ('Greenhouse','machinify-india','Machinify India','Healthcare'),
    ('Greenhouse','coherehealth','Cohere Health','Digital health'),
    ('Lever','dozee','Dozee','Digital health'),
    ('Lever','kenko','Kenko AI','Wellness'),
    ('Ashby','certifyos','CertifyOS','Healthcare'),
    ('Ashby','Commure','Commure','Digital health'),
    ('Ashby','flaglerhealth','Flagler Health','Healthcare'),
    ('Ashby','uptimeai','UptimeAI','Industrial software'),
    ('SmartRecruiters','DrReddysLaboratoriesLimited',"Dr. Reddy's Laboratories",'Pharma'),
    ('Workable','2070health','2070Health','Healthcare'),
    ('Workable','xponentiate','Xponentiate','Recruitment'),
    ('Workable','allucent','Allucent','Clinical research'),
    ('Greenhouse','rhythmx-ai','RhythmX AI','Digital health'),
    ('Greenhouse','konovo','Konovo','Healthcare'),
    ('Lever','100ms','100ms','Video technology'),
    ('SmartRecruiters','Intuitive','Intuitive','Medical technology'),
    ('SmartRecruiters','INDEGENELIMITED','Indegene','Healthcare services'),
    ('SmartRecruiters','IntegriChain1','IntegriChain','Pharma'),
    ('SmartRecruiters','Eurofins','Eurofins','Diagnostics'),
    ('Greenhouse','globalhealthcareexchangeinc','GHX','Healthcare'),
    ('Lever','dexcarehealth','DexCare','Digital health'),
]
INDIA = re.compile(r'\b(india|hyderabad|noida|gurgaon|gurugram|delhi|mumbai|thane|bengaluru|bangalore|lucknow|pune|chennai|kolkata|ahmedabad|kochi|mohali|jaipur|indore|chandigarh|coimbatore|vadodara|navi mumbai|remote india)\b',re.I)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def date(value):
    try:
        dt=datetime.fromisoformat(value)
        if dt.tzinfo and dt<=datetime.now(timezone.utc):
            return dt.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        pass
    return None


def clean(s):
    return ' '.join(re.sub('<[^>]{0,1500}>',' ',html.unescape(str(s or ''))).split())


def safe(url):
    try:
        u=urlsplit(url or '')
        if u.scheme!='https' or not u.hostname or u.netloc.lower()!=u.hostname or '\\' in url or any(c.isspace() for c in url):
            return ''
        return url
    except ValueError:
        return ''


def canonical(url):
    u=urlsplit(url)
    q=sorted((k,v) for k,v in parse_qsl(u.query) if not k.startswith('utm_') and k not in ('gh_src','lever-source'))
    return urlunsplit(('https',u.netloc.lower(),u.path.rstrip('/'),urlencode(q),''))


WORKABLE_HOSTS={'www.workable.com','apply.workable.com','workable.com'} | {
    slug+'.workable.com' for source,slug,_,_ in BOARDS if source=='Workable'}


def get(client,url,hops=0):
    for attempt in range(2):
        try:
            with client.stream('GET',url) as r:
                if attempt==0 and r.status_code in (502,503,504):
                    time.sleep(1)
                    continue
                if r.is_redirect and hops<4 and urlsplit(url).hostname in WORKABLE_HOSTS:
                    target=str(r.url.join(r.headers.get('location','')))
                    if safe(target) and urlsplit(target).hostname in WORKABLE_HOSTS:
                        return get(client,target,hops+1)
                    raise ValueError('Non-Workable redirect')
                r.raise_for_status()
                data=bytearray()
                for chunk in r.iter_bytes():
                    data.extend(chunk)
                    if len(data)>24000000:
                        raise ValueError('Feed too large')
                return json.loads(data)
        except (httpx.TimeoutException,httpx.ConnectError):
            if attempt:
                raise
            time.sleep(1)


def download(client,board):
    source,slug,company,industry=board
    if source=='Greenhouse':
        data=get(client,f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true')
        rows=data['jobs']
        if data.get('meta',{}).get('total',len(rows))>len(rows):
            raise ValueError('Truncated board')
        return rows
    if source=='Workable':
        return get(client,f'https://www.workable.com/api/accounts/{slug}?details=true')['jobs']
    if source=='Ashby':
        return get(client,f'https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true')['jobs']
    if source=='Lever':
        return get(client,f'https://api.lever.co/v0/postings/{slug}?mode=json')
    rows=[]
    for offset in range(0,2000,100):
        part=get(client,f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?country=in&limit=100&offset={offset}')
        rows.extend(part['content'])
        if len(rows)>=int(part['totalFound']):
            return rows
        if not part['content']:
            break
        time.sleep(.35)
    raise ValueError('Incomplete listing')


def normalize(board,row):
    source,slug,company,industry=board
    ref=str(row.get('id') or '')
    if source=='Greenhouse':
        title=row['title']
        loc=row['location']['name']
        link=row['absolute_url']
        apply=''
        body=row.get('content')
        published=row.get('first_published')
    elif source=='Lever':
        title=row['text']
        cat=row.get('categories') or {}
        loc=' '.join(filter(None,[cat.get('location'),row.get('workplaceType')]))
        link=row['hostedUrl']
        apply=row.get('applyUrl')
        body=' '.join([cat.get('team','') or '',row.get('descriptionPlain') or row.get('description') or '']+
                      [str(item.get('text') or '')+' '+str(item.get('content') or '') for item in row.get('lists') or []]+
                      [row.get('additionalPlain') or row.get('additional') or ''])
        published=None
    elif source=='Workable':
        if row.get('state','published')!='published':
            return
        title=row['title']
        ref=str(row.get('shortcode') or ref)
        places=row.get('locations') or [row.get('location') or {}]
        loc=' / '.join(', '.join(dict.fromkeys(filter(None,[x.get('city'),x.get('country') or x.get('country_name'),
            'India' if str(x.get('country_code')).lower()=='in' else '',x.get('location_str')]))) for x in places)
        link=row.get('shortlink') or row.get('url')
        apply=row.get('application_url')
        body=' '.join(str(row.get(k) or '') for k in ['department','description','requirements','benefits'])
        published=row.get('published_at')
    elif source=='Ashby':
        if row.get('isListed') is False:
            return
        title=row['title']
        loc=' '.join(filter(None,[row.get('location'),row.get('workplaceType')]+
                            [x.get('location') for x in row.get('secondaryLocations',[])]))
        link=row['jobUrl']
        ref=ref or link.rstrip('/').split('/')[-1]
        apply=row.get('applyUrl')
        body=(row.get('descriptionPlain') or row.get('descriptionHtml') or '')+' '+str((row.get('compensation') or {}).get('compensationTierSummary') or '')
        published=row.get('publishedAt')
    else:
        title=row['name']
        where=row.get('location') or {}
        loc=', '.join(filter(None,[where.get('city'),where.get('region'),'India' if str(where.get('country')).lower()=='in' else where.get('country')]))
        link=f'https://jobs.smartrecruiters.com/{slug}/{ref}'
        apply=''
        body=(row.get('department') or {}).get('label','')
        published=row.get('releasedDate')
    if not ref or not safe(link) or not title or not INDIA.search(loc or ''):
        return
    return dict(key=source+':'+slug+':'+ref,company=company,industry=industry,source=source,
                title=clean(title),location=clean(loc),url=link,apply=safe(apply),
                description=clean(body),published=date(published))


def merge(board,rows,previous,now):
    if not isinstance(rows,list):
        raise ValueError('Unexpected response')
    old={x['key']:x for x in previous}
    current={}
    for raw in rows:
        j=normalize(board,raw)
        if j:
            key=j['key']
            j.update(first_seen=old.get(key,{}).get('first_seen',now),verified=now,listed=True)
            current[key]=j
    for key,j in old.items():
        if key not in current:
            current[key]=dict(j,listed=False)
    return list(current.values())


def scan(board,prior):
    now=stamp()
    old=prior.get('jobs',[])
    try:
        with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':'Northstar/1.0 personal job board reader'}) as client:
            jobs=merge(board,download(client,board),old,now)
        return dict(jobs=jobs,checked=stamp(),error=None)
    except Exception as e:
        detail='HTTP '+str(e.response.status_code) if isinstance(e,httpx.HTTPStatusError) else type(e).__name__
        return dict(jobs=old,checked=now,error=detail)


def snapshot():
    try:
        return json.loads(CACHE.read_text(encoding='utf8'))
    except (FileNotFoundError,json.JSONDecodeError):
        return {}


def cycle():
    prior=snapshot()
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending={board[1]:pool.submit(scan,board,prior.get(board[1],{})) for board in BOARDS}
        result={slug:f.result() for slug,f in pending.items()}
    tmp=CACHE.with_suffix('.next')
    tmp.write_text(json.dumps(result),encoding='utf8')
    os.replace(tmp,CACHE)
    from backend.northstar.scan_history import history,public_row
    history(CACHE.parent,public_row(result),True)
    return any(not board.get('error') for board in result.values())


def scan_interval(failures):
    # A failed network after wake should not cost a full hour.
    return (3600, 300, 600, 1200, 1800)[min(failures, 4)]


def worker():
    last=None
    failures=0
    while True:
        try:
            now=time.time()
            if last is None or now < last or now-last>=scan_interval(failures) or (TRIGGER.exists() and now-last>=300):
                TRIGGER.unlink(missing_ok=True)
                last=now
                failures+=1
                if cycle():
                    failures=0
                else:
                    logging.warning("All company feeds failed. Retry in %s seconds.",scan_interval(failures))
            from backend.northstar.alerts import ALERTS,pull
            for config in ALERTS.glob("*/feed.private"):
                pull(config.parent)
        except Exception:
            logging.exception('Scan failed')
        time.sleep(5)


if __name__=='__main__':
    from backend.northstar.local_runtime import configure
    configure()
    worker()
