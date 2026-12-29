"""Read the paired workbook's cloud tabs. Never write to the cloud-owned sheets."""
from datetime import datetime
import json, os, re, time
from threading import Lock
from uuid import uuid4
import httpx
from fastapi import Request
from . import sheets
from .alerts import ALERTS, link, plain
from .analytics import IST
from .discovery import ROOT

TABS={'Cloud Runs':'F200','Cloud Review':'H2500','Cloud Discovery':'H2500','Cloud Screening':'E10000'}
LOCK=Lock()
FOLDER=ROOT/'.local'/'sheets'
MAIL=re.compile(r'^(?:(?:www|in)\.)?(linkedin|indeed|naukri|iimjobs)\.com$',re.I)

def instant(s):
    return datetime.strptime(s.strip()[:16],'%Y-%m-%d %H:%M').replace(tzinfo=IST)

def number(s):
    return max(0,int(str(s).replace(',','')))

def parse(tables):
    required={'Cloud Runs':['Started IST','New leads','Source issues','Feeds OK','Emails checked'],
              'Cloud Review':['Found IST','Source','Role','Location','Reason','Link','Date evidence'],
              'Cloud Discovery':['Found IST','Source','Role','Location','Priority','Link','Date evidence'],
              'Cloud Screening':['Started IST','Run type','Source','Outcome','Count']}
    for name,fields in required.items():
        if not tables.get(name) or tables[name][0][:len(fields)]!=fields:
            raise ValueError('Unexpected headers')
    runs={}
    for r in tables['Cloud Runs'][1:]:
        if not r: continue
        t=instant(r[0]).isoformat()
        runs[t]=dict(at=t,emails=number(r[4]),leads=number(r[1]),feeds=number(r[3]),
                     issue='' if r[2] in ('None','') else str(r[2])[:200],screen={})
    if not runs: raise ValueError('No cloud runs')
    for r in tables['Cloud Screening'][1:]:
        if len(r)<5 or not MAIL.fullmatch(r[2]) or r[1]!='Discovery': continue
        run=runs.get(instant(r[0]).isoformat())
        if run:
            key=plain(r[3])[:90]
            run['screen'][key]=run['screen'].get(key,0)+number(r[4])
    links={}
    skipped=0
    for tab in ('Cloud Review','Cloud Discovery'):
        for r in tables[tab][1:]:
            if not r: continue
            try:
                if len(r)>7 and str(r[7]).lower() in ('dismissed','archived','rejected','not relevant','closed'): continue
                when=instant(r[0])
                title=plain(r[2])
                mail=r[6].startswith('Alert ')
                if not mail and not MAIL.fullmatch(r[1]): continue
                source,k,url=link(r[5])
                if not title: raise ValueError()
                received=instant(r[6][6:]) if mail else when
                if received>when or when>datetime.now(IST): raise ValueError()
                label='Gmail' if mail else 'Cloud'
                stamp=when.strftime('%Y-%m-%d %H:%M')
                info=runs.get(when.isoformat(),{})
                counts=(' | checked '+str(info['emails'])) if 'emails' in info else ''
                reason=plain(r[4]) if tab=='Cloud Review' else 'Verify opening and posting date'
                row=dict(url=url,title=title,received=received.isoformat(),found=when.isoformat(),
                         review_note=f'{label} | {tab} | {stamp}{counts} | {reason}',mail=mail,source=source,tab=tab)
                if (source,k) not in links or row['found']<links[source,k]['found']: links[source,k]=row
            except (ValueError,TypeError,IndexError,AttributeError): skipped+=1
    return dict(runs=sorted(runs.values(),key=lambda x:x['at'],reverse=True),
                items=sorted(links.values(),key=lambda x:x['found'],reverse=True),skipped=skipped,
                bounded=[name for name,limit in TABS.items() if len(tables[name])>=int(limit[1:])])

def write(path,value):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.'+uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf8')
    os.replace(tmp,path)

def store(path,book,result):
    folder=ALERTS/path.stem
    result=dict(result,book=book,updated=time.time())
    previous=load(folder/'cloud.cache')
    if 'agentLog' not in result and previous.get('book')==book and 'agentLog' in previous:
        result['agentLog']=previous['agentLog']
    write(folder/'cloud.cache',result)
    write(folder/'cloud-inbox.json',result['items'])
    write(folder/'cloud.state',dict(at=time.time(),error=''))

def load(path):
    try:return json.loads(path.read_text('utf8'))
    except (OSError,ValueError):return {}

def refresh(path):
    folder=ALERTS/path.stem
    if time.time()-load(folder/'cloud.state').get('at',0)<600:return
    try:
        with sheets.LOCK:
            data=json.loads(sheets.protect(path.read_bytes(),True))
        book=data.get('id')
        if not book:return
        token=sheets.post(sheets.TOKEN,data={**data['client'],'refresh_token':data['refresh'],'grant_type':'refresh_token'})
        headers={'Authorization':'Bearer '+token['access_token']}
        resp=httpx.get(sheets.BASE+'/'+book+'/values:batchGet',headers=headers,timeout=25,
                       params=[('ranges',f"'{name}'!A1:{limit}") for name,limit in TABS.items()])
        resp.raise_for_status()
        result=parse({name:g['values'] for name,g in zip(TABS,resp.json()['valueRanges'])})
        # Optional agent timeline must never prevent the discovery inbox from syncing.
        try:
            log=httpx.get(sheets.BASE+'/'+book+"/values/'Agent Review'!W1:AB",
                          headers=headers,timeout=8)
            log.raise_for_status()
            result['agentLog']=dict(events=sheets.parse_activity(log.json().get('values',[])),
                                    at=datetime.now(IST).isoformat())
        except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
            pass
        with sheets.LOCK:
            if path.exists() and json.loads(sheets.protect(path.read_bytes(),True)).get('id')==book:
                store(path,book,result)
    except Exception as e:
        status=getattr(getattr(e,'response',None),'status_code',None) or getattr(e,'status_code',None)
        error=('Renew Google access in Analytics.' if status in (401,403,409) else
               'Check the four Cloud tabs and their column headers.' if status==400 or isinstance(e,(ValueError,KeyError,IndexError)) else
               'Google Sheets is temporarily unavailable. Retrying automatically.')
        write(folder/'cloud.state',dict(at=time.time(),error=error))

def monitor(stop):
    while not stop.is_set():
        for path in FOLDER.glob('*.bin'):
            if stop.is_set(): return
            if not re.fullmatch('[0-9a-f]{32}',path.stem):continue
            try:
                with LOCK: refresh(path)
            except OSError: pass
        stop.wait(60)

def monitor_intake(stop):
    from . import gmail_intake as intake
    while not stop.is_set():
        for path in FOLDER.glob('*.bin'):
            if stop.is_set():return
            if not re.fullmatch('[0-9a-f]{32}',path.stem):continue
            try:
                intake.sync(path)
                intake.enrich(ALERTS/path.stem,stop)
            except Exception:
                if path.exists():
                    write(ALERTS/path.stem/'intake.state',dict(at=time.time(),error='Gmail JD refresh failed. Retrying automatically.'))
        stop.wait(90)

def register(api,private):
    @api.get('/cloud/inbox')
    def inbox(request:Request):
        with private(request) as (_,uid,t,pid): key=pid.hex
        folder=ALERTS/key
        if not (FOLDER/(key+'.bin')).exists():
            return dict(profile_key=key,error='Google Sheets disconnected. Open Analytics to connect.')
        payload=load(folder/'cloud.cache')
        state=load(folder/'cloud.state')
        return dict(profile_key=key,**payload,error=state.get('error',''),attempt=state.get('at'))
