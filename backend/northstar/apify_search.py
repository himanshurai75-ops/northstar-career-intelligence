"""Private, opt-in indexed job discovery. No candidate data goes to search."""
import hashlib
import json
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from threading import Lock
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException, Request
from pydantic import SecretStr
from backend.northstar import discovery as ds
from backend.northstar.alerts import ALERTS, link, plain
from backend.northstar.feedback import Target
from backend.northstar.sheets import protect

BASE=ds.ROOT/'.local'/'apify'
FREE_LIMIT=Decimal('5')
BUFFER=Decimal('1')
CAP=FREE_LIMIT-BUFFER
LOCK=Lock()
SECTOR=re.compile(r'\b(health ?care|health ?tech|tele[ -]?health|tele[ -]?medicine|virtual care|doctor onboarding|consultation delivery|hospitals?|clinics?|diagnostics?|wellness|patient|digital health|medical)\b',re.I)
EXCLUDE=re.compile(r'\b(real estate|pharma\w*|clinical trials?|drug development|engineer(?:ing)?|job seeker|open to work|happy to (?:share|announce)|no longer accepting|position filled|job expired)\b',re.I)


class Connect(Target):
    token:SecretStr


def read(path):
    return json.loads(path.read_text('utf8')) if path.exists() else {}


def save(path,value):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_name(uuid4().hex+'.tmp')
    tmp.write_bytes(value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode())
    tmp.replace(path)


@contextmanager
def exclusive():
    # Serialise reservations across overlapping desktop server processes.
    import msvcrt
    BASE.mkdir(parents=True,exist_ok=True)
    with LOCK,(BASE/'scan.lock').open('a+b') as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def client(token):
    return httpx.Client(base_url='https://api.apify.com/v2/',timeout=20,trust_env=False,
                        follow_redirects=False,headers={'Authorization':'Bearer '+token})


def account(c,now):
    user=c.get('users/me').raise_for_status().json()['data']
    p=user['plan']
    if p['tier']!='FREE' or p['monthlyBasePriceUsd']!=0 or p['isEnabled'] is not True:
        raise ValueError('Free plan required')
    data=c.get('users/me/limits').raise_for_status().json()['data']
    cycle=data['monthlyUsageCycle']
    start,end=[datetime.fromisoformat(cycle[k]) for k in ('startAt','endAt')]
    if not start<=now<end or not user['id']:
        raise ValueError('Invalid billing cycle')
    used=Decimal(str(data['current']['monthlyUsageUsd']))
    credits=Decimal(str(p['monthlyUsageCreditsUsd']))
    limit=Decimal(str(data['limits']['maxMonthlyUsageUsd']))
    if not credits.is_finite() or not limit.is_finite():
        raise ValueError('Missing limits')
    # Refuse a platform ceiling that would permit overages. This also protects
    # usage-based Actors whose compute charge is not bounded by maxTotalChargeUsd.
    if limit > min(FREE_LIMIT,credits):
        raise ValueError('Account limit exceeds free allowance')
    ceiling=min(CAP,credits-BUFFER,limit)
    if not used.is_finite() or used<0 or ceiling<=0:
        raise ValueError('Invalid free allowance')
    return dict(owner=hashlib.sha256(user['id'].encode()).hexdigest(),cycle=start.isoformat(),
                reset=end.timestamp(),used=float(used),ceiling=float(ceiling),checked=now.timestamp())


IST=timezone(timedelta(hours=5,minutes=30))
# name, actor, IST hour, weekdays, cycle allocation and per-slot reservation in cents
DAILY=tuple(range(7))
PLAN=(
    ('LinkedIn jobs','actorforgehq~linkedin-jobs-scraper',8,DAILY,100,3),
    ('Hiring posts','harvestapi~linkedin-post-search',9,DAILY,150,4),
    ('iimjobs','data_daemon~iimjobs-jobs-scraper',10,(0,3),75,7),
    ('Indeed','misceres~indeed-scraper',12,(4,),25,5),
    ('India feed','data_daemon~india-jobs-feed',11,(2,),50,10),
)
D=Decimal
TERMS=['healthcare operations','hospital operations','patient experience','telehealth operations','healthcare customer success']

def window_days(name):
    # Cover the longest scheduled gap, including the weekly wraparound.
    days=next(p[3] for p in PLAN if p[0]==name)
    return max(3,max(b-a for a,b in zip(days,days[1:]+(days[0]+7,))))

def payload(name,cents,now):
    if name=='LinkedIn jobs':
        return dict(keywords=['("healthcare" OR "hospital" OR "telehealth") AND ("operations" OR "patient experience")'],
                    location='India',datePosted='past24h',onlyNew=True,maxItems=min(90,cents*30),includeDescription=True)
    if name=='Hiring posts':
        # Keep four queries and the existing daily cap. Avoid requiring India
        # in every post: employers often give just the city or branch.
        groups=(
            'hiring "head of operations" healthcare',
            'hiring "patient experience" hospital',
            'hiring "clinical operations" manager',
            'hiring "customer experience" healthtech',
            'hiring "service delivery" healthcare India',
            'hiring "clinic operations"',
            'hiring "operations head" diagnostics',
            'hiring "business head" healthcare India',
            'hiring "operations manager" telemedicine',
            'hiring "city head" healthcare',
            'hiring "chief of staff" healthtech',
            'hiring "operations director" healthcare')
        offset=2*now.astimezone(IST).date().toordinal()%len(groups)
        queries=['(telehealth OR telemedicine) AND (head OR director) AND (hiring OR "looking for")',
                 'hiring "hospital operations"']
        queries.extend(groups[(offset+i)%len(groups)] for i in range(2))
        return dict(searchQueries=queries,postedLimitDate=(now-timedelta(hours=72)).isoformat(),
                    sortBy='date',maxPosts=max(1,min(4,cents)),scrapeComments=False,scrapeReactions=False)
    if name=='Indeed':
        return dict(country='IN',position='healthcare operations manager',maxItemsPerSearch=cents*10//6,saveOnlyUniqueItems=True)
    # Include the partial first calendar day. Enforce rolling hours locally.
    common=dict(postedWithinDays=window_days(name)+1,includeDescription=True,onlyNewSinceLastRun=True,stateName='northstar-india-v1')
    if name=='iimjobs':
        return dict(**common,queries=TERMS,maxJobs=2*cents-1)
    # India Jobs Feed is pay-per-usage. Limit the child separately and leave compute headroom.
    return dict(**common,boards=['naukri'],keywords=TERMS,maxJobsPerBoard=40,
                maxConcurrentBoards=1,maxCostPerBoardUsd=0.04,dedupeAcrossBoards=True)

def paused_sources(folder):
    return set(read(folder/'paused.json').get('sources',[]))


def reserve(info,ts,paused=()):
    ledger=BASE/(info['owner']+'.json')
    state=read(ledger)
    if state.get('cycle')!=info['cycle']:
        state={'cycle':info['cycle']}
    now=datetime.fromtimestamp(ts,IST)
    reset=info['reset']
    used=D(str(info['used']))
    ceiling=min(CAP,D(str(info['ceiling'])))
    reserved=D(str(state.get('reserved',0)))
    # Count unknown/failed requests at their full reservation. Respect other account usage too.
    high=max(used,reserved,D(str(state.get('high',0))))
    room=int((ceiling-high)*100)
    if room<1 or ts+600>=reset:
        return None,reset+60
    spent=state.setdefault('spent',{})
    last=state.setdefault('last',{})
    due=[]
    for name,actor,hour,days,limit,price in PLAN:
        if name in paused:
            continue
        cents=min(limit-spent.get(name,0),price,room)
        if cents<1 or (name=='India feed' and cents<10):
            continue
        for offset in range(8):
            slot=(now+timedelta(days=offset)).replace(hour=hour,minute=0,second=0,microsecond=0)
            if slot.weekday() in days and slot.date().isoformat()>last.get(name,''):
                due.append((slot.timestamp(),name,actor,cents))
                break
    due.sort()
    if not due or due[0][0]>ts:
        return None,min(due[0][0] if due else reset+60,reset+60)
    _,name,actor,cents=due[0]
    last[name]=now.date().isoformat()
    spent[name]=spent.get(name,0)+cents
    amount=D(cents)/100
    state.update(reserved=str(reserved+amount),high=str(high+amount),next=reset+60)
    save(ledger,state)
    wake=min([reset+60,now.replace(hour=8,minute=0,second=0,microsecond=0).timestamp()+86400]+[x[0] for x in due[1:]])
    return (name,actor,cents),max(ts+300,wake)

def search(c,now,job,archive=None):
    name,actor,cents=job
    params={'timeout':120,'waitForFinish':60}
    if name=='India feed':
        params['memory']=512
    else:
        params['maxTotalChargeUsd']=str(D(cents)/100)
    run=c.post('acts/'+actor+'/runs',json=payload(name,cents,now),timeout=90,params=params).raise_for_status().json()['data']
    if run['status'] in ('READY','RUNNING') and re.fullmatch('[a-zA-Z0-9]+',run['id']):
        run=c.get('actor-runs/'+run['id'],params={'waitForFinish':60},timeout=85).raise_for_status().json()['data']
    if run['status']!='SUCCEEDED' or not re.fullmatch('[a-zA-Z0-9]+',run['defaultDatasetId']):
        raise ValueError('Incomplete scan')
    rows=[]
    while True:
        page=c.get('datasets/'+run['defaultDatasetId']+'/items',
                   params={'limit':100,'offset':len(rows),'clean':'true'}).raise_for_status().json()
        rows.extend(page)
        if len(page)<100:
            break
    if name=='Indeed':
        for r in rows:
            if not isinstance(r,dict):
                continue
            key=r.get('id') or r.get('jobKey')
            if key and re.fullmatch('[A-Za-z0-9]+',str(key)):
                r['url']='https://in.indeed.com/viewjob?jk='+str(key)
            r['title']=r.get('title') or r.get('positionName') or r.get('position')
            age=str(r.get('postedAt','')).strip().lower()
            m=re.fullmatch(r'(\d+) (day|hour|minute)s? ago',age)
            if m and int(m[1])<=365:
                r['postedAt']=(now-timedelta(**{m[2]+'s':int(m[1])})).isoformat()
            elif age in ('today','just posted','just now'):
                r['postedAt']=now.isoformat()
        rows=[r for r in rows if isinstance(r,dict) and not r.get('isExpired')]
    cutoff=now-timedelta(days=window_days(name))
    retained=[]
    output=[]
    for r in rows:
        if not isinstance(r,dict):
            continue
        stamp=r.get('postedAt') or r.get('datePosted') or r.get('posted') or r.get('publishedAt')
        if isinstance(stamp,dict):
            stamp=stamp.get('date')
        try:
            dt=datetime.fromisoformat(stamp)
            if not dt.tzinfo:
                dt=dt.replace(tzinfo=IST)
            if not cutoff<=dt<=now:
                if name in ('LinkedIn jobs','Hiring posts'):
                    retained.append(r)
                continue
        except (ValueError,TypeError,OverflowError):
            retained.append(r)  # Keep undated raw leads for review.
            continue
        retained.append(r)
        title=r.get('title') or r.get('content') or ''
        details=' '.join(str(r.get(k) or '') for k in ('companyName','company','location','locations','industries','descriptionText','description','skills'))
        jd=max((ds.clean(r[k]) for k in ('descriptionText','description','descriptionHtml','jobDescription') if isinstance(r.get(k),str) ),key=len,default='')
        if len(jd)<100: jd=''
        output.append(dict(jd=jd,url=r.get('linkedinUrl') or r.get('url'),title=title,description=details,posted=dt.isoformat()))
    if archive:
        archive(retained)
    return output

def collect(rows,now):
    alerts={}
    targets={}
    hosts={'jobs.lever.co':'Lever','jobs.ashbyhq.com':'Ashby','job-boards.greenhouse.io':'Greenhouse'}
    for row in rows:
        if row.get('isActive') is False or row.get('active') is False or row.get('isExpired') is True or row.get('acceptingApplications') is False:
            continue
        if not isinstance(row.get('url'),str):
            continue
        url=ds.safe(row['url'])
        title=plain(str(row.get('title') or ''))
        post_body=str(row.get('title') or '')[:16000] if url and urlsplit(url).hostname in ('www.linkedin.com','in.linkedin.com','linkedin.com') and ('/posts/' in url or '/feed/update/' in url) else ''
        text=(post_body or title)+' '+plain(str(row.get('description') or ''))
        if not url or len(url)>1800 or not title or EXCLUDE.search(text) or not SECTOR.search(text):
            continue
        u=urlsplit(url)
        if u.hostname in hosts:
            m=re.fullmatch(r'/([a-zA-Z0-9_-]{1,80})/(?:jobs/)?([a-zA-Z0-9-]{4,90})/?',u.path)
            if m and not any(b[0]==hosts[u.hostname] and b[1].lower()==m[1].lower() for b in ds.BOARDS):
                targets.setdefault((hosts[u.hostname],m[1]),set()).add(m[2])
            continue
        try:
            board,key,direct=link(url)
        except ValueError:
            continue
        if board=='LinkedIn Posts' and not re.search(r'\b(hiring|join (?:our|my) team|looking for (?:a|an|experienced|senior)|seeking (?:a|an|experienced)|interested candidates|share (?:your|their) (?:updated )?(?:profiles?|cv|resume))\b',text,re.I):
            continue
        if board=='LinkedIn Posts' and re.search(r'\b(open to work|actively seeking new opportunities|looking for (?:a |my )?(?:new )?(?:job|role|opportunity)|applications closed|no longer hiring)\b',text,re.I):
            continue
        if u.hostname not in ('in.linkedin.com','in.indeed.com','www.naukri.com','naukri.com','www.iimjobs.com','iimjobs.com') and not ds.INDIA.search(text):
            continue
        jd=ds.clean(row.get('jd',row.get('description'))) if board!='LinkedIn Posts' else ''
        alerts[board,key]=dict(jd=jd if len(jd)>=100 else alerts.get((board,key),{}).get('jd',''),url=direct,title=plain(text),received=row.get('posted',now.isoformat()),
            review_note='Apify search result. Check the original for India location, publication date and open status.')
    return alerts,targets


def verify(targets,now,prior):
    # Only call supported public APIs with validated slugs, never a search-result URL.
    output={k:v for k,v in prior.items() if now.timestamp()-datetime.fromisoformat(v['checked']).timestamp()<86400}
    with httpx.Client(timeout=8,trust_env=False,follow_redirects=False) as c:
        for (vendor,slug),ids in list(targets.items())[:12]:
            board=(vendor,slug,slug,'')
            key='apify:'+vendor+':'+slug
            old=output.get(key,{}).get('jobs',[])
            ids=ids|{j['key'].split(':')[-1] for j in old}
            try:
                rows=ds.download(c,board)
                jobs=ds.merge(board,rows,old,now.isoformat())
                keep=[]
                for job in jobs:
                    if not job['listed'] or job['key'].split(':')[-1] not in ids or EXCLUDE.search(job['title']):
                        continue
                    sector=SECTOR.search(job['title']+' '+job['description'])
                    if not sector:
                        continue
                    job.update(industry=sector[0],via_apify=True)
                    keep.append(job)
                output[key]=dict(board=board,jobs=keep,checked=now.isoformat(),error=None)
            except (ValueError,KeyError,TypeError,httpx.HTTPError,AttributeError):
                if key in output:
                    output[key]['error']='Feed unavailable'
    return output


def import_results(folder,rows,now):
    alerts,targets=collect(rows,now)
    path=ALERTS/folder.name/'apify.json'
    merged={}
    for entry in read(path) or []:
        if now.timestamp()-datetime.fromisoformat(entry['received']).timestamp()<30*86400:
            merged[link(entry['url'])[:2]]=entry
    new=sum(k not in merged for k in alerts)
    for k,row in alerts.items():
        if row.get('jd') or k not in merged:
            merged[k]=row
    save(path,list(merged.values())[-800:])
    feeds=folder/'employers.json'
    verified=verify(targets,now,read(feeds))
    save(feeds,verified)
    return f'{new} new indexed links. {sum(len(v["jobs"]) for v in verified.values() if not v["error"])} employer listings confirmed in the last 24 hours.'


def employer_data(profile):
    try:
        return read(BASE/profile/'employers.json')
    except (ValueError,OSError):
        return {}


def run_history(folder):
    history=read(folder/'runs.json')
    status=read(folder/'status.json')
    start=status.get('started')
    msg=status.get('message','')
    if start and status.get('finished',0)>=start and ' - ' in msg:
        history.setdefault(str(start),dict(start=start,end=status['finished'],message=msg))
    return history


def run_events(profile):
    now=time.time()
    events=[]
    for item in run_history(BASE/profile).values():
        start=item['start']
        end=item.get('end')
        text=item['message']
        if end:
            if 'Completed' in text:
                name=text.partition(' - ')[0]
                slot=next((v[2] for v in PLAN if v[0]==name),None)
                if slot is not None:
                    text+=f" | Scheduled {slot:02d}:00 IST | Finished {datetime.fromtimestamp(end,IST):%H:%M:%S} IST"
            text+=f" ({max(0,round(end-start))}s)"
        elif now-start>900:
            text+=' | No completion recorded'
        events.append((datetime.fromtimestamp(start,IST),'Apify | '+text))
    return events


def tick(folder):
    file=folder/'scheduled.private'
    path=folder/'status.json'
    with exclusive():
        status=read(path)
        now=datetime.now(timezone.utc)
        ts=now.timestamp()
        if not file.exists() or status.get('next',0)>ts:
            return
        try:
            paused=paused_sources(folder)
            if all(p[0] in paused for p in PLAN):
                return
            secret=file.read_bytes()
            token=protect(secret,True).decode()
            with client(token) as c:
                info=account(c,now)
                status.update(info)
                job,pause=reserve(info,ts,paused)
                if not job:
                    status.update(next=pause,message='Paused until the next billing cycle.' if pause>=info['reset'] else 'Waiting for the next scan slot.')
                    save(path,status)
                    return
                history=run_history(folder)
                history[str(ts)]=dict(start=ts,message=job[0]+' | Started')
                save(folder/'runs.json',history)
                status.update(next=pause,message='Checking '+job[0]+'...',started=ts)
                save(path,status)
        except Exception as exc:
            # No actor has been requested here. Keep reservations and Free checks intact.
            delay,reason=3600,'Local credentials, account response or reservation unavailable'
            if isinstance(exc,httpx.RequestError):
                delay,reason=300,'Network unavailable during account check'
            elif isinstance(exc,httpx.HTTPStatusError):
                code=exc.response.status_code
                reason=f'Apify account check HTTP {code}'
                if 500<=code<600:
                    delay=600
            elif isinstance(exc,ValueError) and str(exc) in (
                    'Free plan required','Invalid billing cycle','Missing limits','Invalid free allowance','Account limit exceeds free allowance'):
                reason=str(exc)
            retry=datetime.fromtimestamp(ts+delay,IST).strftime('%d %b %H:%M IST')
            status.update(next=ts+delay,message=f'Paused. {reason}. Next check {retry}.')
            save(path,status)
            return
    counts=None
    try:
        with client(token) as c:
            raw=[]
            def capture(batch):
                raw.extend(batch)
                if job[0]=='Hiring posts':
                    save(folder/'post-runs'/f'{ts}.json',dict(at=now.isoformat(),queries=payload(job[0],job[2],now)['searchQueries'],rows=batch))
            results=search(c,now,job,capture)
            if not file.exists() or file.read_bytes()!=secret:
                return
            counts=store_leads(folder,raw,now,job[0])
            message='Completed | '+import_results(folder,results,now)
            try:
                info=account(c,datetime.now(timezone.utc))
            except Exception:
                message+=' Usage shown is from before the scan.'
    except httpx.HTTPStatusError as error:
        stage='Run request' if error.request.method=='POST' else 'Results request'
        message=f'{stage} failed (HTTP {error.response.status_code}). Check Apify Runs.'
    except httpx.RequestError:
        message='Network error. Check Apify Runs before trying again.'
    except Exception:
        message='Scan or import failed. Check Apify Runs. No automatic retry in this slot.'
    with exclusive():
        if counts is not None:
            message+=f" | {len(raw)} results, {counts['added']} new saved leads"
            if job[0]=='Hiring posts':
                message+=f" | {len(raw)-counts['added']-counts['skipped']} repeats, {counts['skipped']} unparsed"
        finished=time.time()
        history=run_history(folder)
        history[str(ts)]=dict(start=ts,end=finished,message=job[0]+' - '+message)
        save(folder/'runs.json',history)
        if file.exists() and file.read_bytes()==secret and read(path).get('started')==ts:
            status.update(info)
            status.update(message=job[0]+" - "+message,finished=finished)
            save(path,status)


def recover_posts(folder):
    """Read previously completed post datasets once. Never launch an actor."""
    file=folder/'scheduled.private'
    pending=[]
    for item in run_history(folder).values():
        rid=item.get('run_id','')
        if (item.get('message','').startswith('Run | LinkedIn posts | ') and
            re.fullmatch('[A-Za-z0-9]{17}',rid) and item.get('end') and
            not (folder/'post-runs'/(rid+'.json')).exists()):
            pending.append((rid,item))
    if not pending:
        return
    secret=file.read_bytes()
    with client(protect(secret,True).decode()) as c:
        for rid,item in pending[:2]:
            meta=c.get('actor-runs/'+rid).raise_for_status().json()['data']
            dataset=meta.get('defaultDatasetId','')
            if meta.get('status')!='SUCCEEDED' or not re.fullmatch('[A-Za-z0-9]+',dataset):
                continue
            rows=c.get('datasets/'+dataset+'/items',params={'clean':'true','limit':1000}).raise_for_status().json()
            if not isinstance(rows,list) or not rows or len(rows)>=1000 or file.read_bytes()!=secret:
                continue
            at=datetime.fromtimestamp(item['start'],IST)
            counts=store_leads(folder,rows,at,'Hiring posts')
            save(folder/'post-runs'/(rid+'.json'),dict(at=at.isoformat(),run=rid,rows=rows,**counts))


def monitor(stop):
    from backend.northstar.schedule import publish
    previous=None
    retries={}
    recovery={}
    while not stop.is_set():
        current=time.time()
        if previous is None or current-previous>120:
            try:
                with (BASE.parent/'scheduler.log').open('a') as log:
                    print(datetime.fromtimestamp(current,IST).isoformat(), 'started' if previous is None else f'loop gap {current-previous:.0f}s',file=log)
            except OSError:
                pass
        previous=current
        for f in BASE.glob('*/scheduled.private'):
            if stop.is_set():
                return
            if re.fullmatch('[a-f0-9]{32}',f.parent.name) and not f.is_symlink():
                try:
                    if read(f.parent/'status.json').get('next',0)<=time.time():
                        tick(f.parent)
                except Exception:
                    pass
                try:
                    recover_enabled='Hiring posts' not in paused_sources(f.parent)
                except (OSError,ValueError):
                    recover_enabled=False
                if recover_enabled and current>=recovery.get(f,0):
                    recovery[f]=current+21600
                    try:
                        recover_posts(f.parent)
                    except (OSError,httpx.HTTPError,ValueError,KeyError,HTTPException,TypeError):
                        recovery[f]=current+3600
                if time.time()>=retries.get(f,0):
                    try:
                        publish(f.parent)
                        retries[f]=time.time()+300
                    except Exception:
                        retries[f]=time.time()+600
        stop.wait(30)


def summary(folder):
    status=read(folder/'status.json')
    ledger=read(BASE/(status['owner']+'.json')) if status.get('owner') else {}
    reserved=float(ledger['reserved']) if ledger and ledger['cycle']==status['cycle'] else 0
    return dict(profile_key=folder.name,connected=(folder/'scheduled.private').exists(),
                reserved=reserved,**{k:status.get(k) for k in
                ('checked','used','ceiling','reset','next','message','started','finished')})


def validate_token(token):
    if not re.fullmatch(r'[a-zA-Z0-9_.-]{12,512}',token):
        raise HTTPException(422,'Enter a valid Apify API token.')
    try:
        with client(token) as c:
            info=account(c,datetime.now(timezone.utc))
    except httpx.HTTPStatusError as error:
        message='Check token validity and account permissions.' if error.response.status_code in (401,403) else 'Apify could not check your account. Try again later.'
        raise HTTPException(422,message) from None
    except httpx.HTTPError:
        raise HTTPException(422,'Cannot reach api.apify.com. Check your network connection.') from None
    except Exception:
        raise HTTPException(422,'Could not confirm the Apify Free plan and remaining credits. Scans are paused.') from None
    try:
        return info,protect(token.encode())
    except Exception:
        raise HTTPException(409,'Windows could not encrypt the token. Nothing saved.') from None


def update_token(folder,validated):
    with exclusive():
        path=folder/'scheduled.private'
        if validated:
            info,secret=validated
            previous=read(folder/'status.json')
            state=dict(**info,message='Connected. First check queued.',next=0)
            if previous.get('owner')==info['owner'] and previous.get('finished') and previous.get('next',0)>time.time():
                state.update({k:previous[k] for k in ('started','finished','message','next') if k in previous})
            save(folder/'status.json',state)
            save(path,secret)
        else:
            path.unlink(missing_ok=True)
            (folder/'status.json').unlink(missing_ok=True)
        return summary(folder)


PORTALS={'linkedin.com':'LinkedIn','indeed.com':'Indeed','indeed.co.in':'Indeed',
         'naukri.com':'Naukri','iimjobs.com':'iimjobs'}
SCANS={'LinkedIn jobs':'LinkedIn','Hiring posts':'LinkedIn','India feed':'Naukri','Indeed':'Indeed','iimjobs':'iimjobs'}


class LeadImport(Target):
    rows:list[dict]


def extract_lead(row,scan='',captured=''):
    def field(*names):
        for name in names:
            value=row.get(name)
            if isinstance(value,dict):
                value=value.get('name') or value.get('date') or value.get('formatted')
            if isinstance(value,list):
                value=', '.join(str(v) for v in value)
            if isinstance(value,str) and value.strip():
                return value.strip()[:4000]
        return ''
    if scan=='Hiring posts' and not field('linkedinUrl','url','postUrl') and re.fullmatch(r'[0-9]{10,22}',str(row.get('id',''))):
        row=dict(row,linkedinUrl='https://www.linkedin.com/feed/update/urn:li:activity:'+str(row['id']))
    url=ds.safe(field('linkedinUrl','jobUrl','jobLink','url','link','postUrl'))
    if not url and field('jobKey','jobkey') and re.fullmatch('[a-zA-Z0-9]+',field('jobKey','jobkey')):
        url='https://in.indeed.com/viewjob?jk='+field('jobKey','jobkey')
    host=urlsplit(url).hostname or ''
    source=next((label for domain,label in PORTALS.items() if host==domain or host.endswith('.'+domain)),None)
    if not source:
        if scan not in SCANS:
            return None
        source=SCANS[scan]
        url=''
    title=field('title','jobTitle','positionName','content','text','position')
    if not title and not url:
        return None
    extra={}
    if source=='LinkedIn' and '/jobs/view/' in url:
        flags=[row.get(k) for k in ('easyApply','isEasyApply') if type(row.get(k)) is bool]
        if flags or row.get('applyType')=='EASY_APPLY':
            extra['easyApply']=all(flags)
        if row.get('isExpired') is True or row.get('isActive') is False:
            extra['active']=False
        elif row.get('isActive') is True:
            extra['active']=True
        extra['published']=field('postedAt','posted','datePosted','publishedAt')
        extra['description']=field('descriptionText','jobDescription','jd','description')
    return dict(**extra,source=source,url=url,title=title or 'Untitled listing',
                company=field('companyName','company','author','organization'),
                location=field('location','locations','city','jobLocation'),
                posted=field('postedAt','posted','datePosted','received','publishedAt'),
                captured=captured,kind='Post' if scan=='Hiring posts' or '/posts/' in url or '/feed/update/' in url else 'Job')


def record_key(lead):
    url=lead['url']
    if lead['kind']=='Post' and url:
        m=re.search(r'(?:(?:activity|share|ugcPost)-|urn:li:(?:activity|share|ugcPost):)(\d{10,22})(?!\d)',url)
        if m:
            return 'post:'+m[1]
        return url.split('?')[0].rstrip('/')
    return url or json.dumps([lead[k] for k in ('source','title','company','location','posted')])


def lead_index(folder):
    records={}
    for row in read(ALERTS/folder.name/'apify.json') or []:
        lead=extract_lead(row)
        if lead:
            records[record_key(lead)]=lead
    for lead in read(folder/'leads.json').values():
        records[record_key(lead)]=lead
    return records


def store_leads(folder,rows,now,scan=''):
    with exclusive():
        records=lead_index(folder)
        before=len(records)
        count=0
        for row in rows:
            if not isinstance(row,dict):
                continue
            lead=extract_lead(row,scan,now.isoformat())
            if lead:
                key=record_key(lead)
                if lead['kind']=='Post':
                    # LinkedIn share URLs and the actor activity URL can identify the same post.
                    for value in (row.get('urn'),row.get('postUrn'),row.get('shareUrn'),row.get('url')):
                        alias=re.search(r'urn:li:(?:share|ugcPost):(\d{10,22})(?!\d)',str(value or ''))
                        if alias and 'post:'+alias[1] in records and key not in records:
                            key='post:'+alias[1]
                            break
                    author=row.get('author') or {}
                    if not isinstance(author,dict):
                        author={'name':author}
                    def plain_field(value):
                        return value.strip()[:160] if isinstance(value,str) else ''
                    lead.update(author_name=plain_field(author.get('name') or row.get('authorName')),
                                author_role=plain_field(author.get('headline') or author.get('info')),
                                author_url=plain_field(author.get('linkedinUrl') or author.get('url')),
                                employer=plain_field(row.get('companyName') or row.get('organization')),
                                post_text=max((v for v in (row.get('text'),row.get('content'),lead['title']) if isinstance(v,str)),key=len)[:16000])
                    old=records.get(key,{})
                    for k in ('author_name','author_role','author_url','employer','posted','url'):
                        if old.get(k) and (not lead.get(k) or k=='url'):
                            lead[k]=old[k]
                    if len(old.get('post_text',''))>len(lead['post_text']):
                        lead['post_text']=old['post_text']
                records[key]=lead
                count+=1
        save(folder/'leads.json',records)
        return dict(added=len(records)-before,skipped=len(rows)-count)


class SourceSwitch(Target):
    source: str
    paused: bool


def register(api,private,audit):
    @api.put('/apify/source')
    def switch(body:SourceSwitch,request:Request):
        with private(request) as (conn,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload this account.')
            if body.source not in {p[0] for p in PLAN}:
                raise HTTPException(422,'Unknown feed.')
            folder=BASE/pid.hex
            try:
                with exclusive():
                    paused=paused_sources(folder)
                    (paused.add if body.paused else paused.discard)(body.source)
                    save(folder/'paused.json',dict(sources=sorted(paused)))
                    if not body.paused and (folder/'scheduled.private').exists():
                        state=read(folder/'status.json')
                        state['next']=0
                        save(folder/'status.json',state)
            except OSError:
                raise HTTPException(409,'Scheduler busy. Refresh and retry.')
            audit(conn,t,'Search '+('paused' if body.paused else 'resumed')+' / '+body.source)
            return dict(profile_key=pid.hex,paused=sorted(paused))

    @api.get('/apify/leads')
    def leads(request:Request):
        with private(request) as (_,uid,t,pid):
            folder=BASE/pid.hex
        rows=sorted(lead_index(folder).values(),key=lambda r:r['captured'] or r['posted'],reverse=True)
        return dict(profile_key=pid.hex,items=rows)

    @api.post('/apify/leads')
    def upload(body:LeadImport,request:Request):
        with private(request) as (_,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload this account.')
        return store_leads(BASE/pid.hex,body.rows,datetime.now(IST))

    @api.get('/apify')
    def status(request:Request):
        with private(request) as (_,uid,t,pid):
            return summary(BASE/pid.hex)

    @api.put('/apify')
    def configure(body:Connect,request:Request):
        with private(request) as (_,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload this account.')
        folder=BASE/pid.hex
        token=body.token.get_secret_value().strip()
        validated=validate_token(token) if token else None
        with private(request) as (conn,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload this account.')
            result=update_token(folder,validated)
            audit(conn,t,'Apify connection updated')
            return result
