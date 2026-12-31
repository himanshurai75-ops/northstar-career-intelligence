"""Private, per-profile alert intake before any sector or seniority filters."""
from datetime import datetime, timezone
import json,re,time
from threading import Lock
import httpx
from fastapi import Request,HTTPException
from pydantic import Field
from . import sheets
from .account import Profile
from .feedback import Target
from .alerts import ALERTS,link,plain
from .analytics import IST
from .matching import score,hits,norm

HEADER=['Received IST','Source','Title','Company','Location','Listing','JD from alert','Preview','Listing key']
LOCK=Lock()

def usable(t):
    return 500<=len(t.strip())<=24000 and not t.strip().endswith(('...','…')) and not re.search(r'\b(view more|read more|see full description)\s*$',t,re.I)

def flag_uncertain(records):
    groups={}
    for key,r in records.items():
        fields=tuple(' '.join(str(r.get(k,'')).lower().split()) for k in ('received','source','title','company','location'))
        groups.setdefault(fields,[]).append(key)
        r['needsReview']=bool(re.search(r'\b(?:and|plus)\s+\d+\s+(?:more\s+)?jobs?\b|\b\d+\s+new jobs? for you\b',fields[2]))
    for fields,keys in groups.items():
        if all(fields[:3]) and len(keys)>=3:
            for key in keys:records[key]['needsReview']=True

def parse(rows):
    if not rows or rows[0][:9]!=HEADER:raise ValueError('Unexpected intake columns')
    records={}
    skipped=0
    for row in rows[1:]:
        if not row:continue
        try:
            at,src,title,company,location,url,jd,preview,key=row[:9]
            source,ref,direct=link(url)
            if source=='LinkedIn Posts' or src!=source or key!=source+':'+ref or not plain(title):raise ValueError()
            when=datetime.strptime(at,'%Y-%m-%d %H:%M:%S').replace(tzinfo=IST)
            if when>datetime.now(IST):raise ValueError()
            entry=dict(key=key,source=src,title=plain(title),company=plain(company),location=plain(location),
                       url=direct,received=when.isoformat(),preview=plain(preview or (jd if not usable(jd) else '')),
                       jd=jd if usable(jd) else '',origin='Email JD' if usable(jd) else '')
            old=records.get(key)
            if not old or (bool(entry['jd']),entry['received'])>(bool(old['jd']),old['received']):records[key]=entry
        except (ValueError,TypeError,IndexError,AttributeError):skipped+=1
    flag_uncertain(records)
    return records,skipped

def load(path):
    try:return json.loads(path.read_text('utf8'))
    except (OSError,ValueError):return {}

def save(folder,rows):
    from .cloud_inbox import write
    data,skipped=parse(rows)
    if not data and len(rows)>1:raise ValueError('No valid rows')
    old=load(folder/'intake.cache').get('rows',{})
    for k,r in data.items():
        prev=old.get(k,{})
        if prev.get('origin')=='User JD' or (not r['jd'] and prev.get('jd')):
            r.update(jd=prev['jd'],origin=prev['origin'])
        r['retry']=prev.get('retry',0)
    old.update(data)
    flag_uncertain(old)
    write(folder/'intake.cache',dict(rows=old,skipped=skipped,updated=time.time()))

def rated(r,profile):
    if r.get('needsReview') or not r['jd']:return dict(score=None,coverage=0,dimensions={})
    industry=hits(profile.industries,norm(' '.join([r['company'],r['title'],r['jd']])))
    body=norm(r['company']+' '+r['title']+' '+r['jd'])
    if not industry and hits(['Healthcare','HealthTech','Digital Health'],norm(' '.join(profile.industries))) and re.search(r'\b(hospitals?|telemedicine|telehealth|patient care|clinical operations)\b',body):
        industry=['Healthcare']
    fit=score(dict(title=r['title'],description=r['jd'],industry=', '.join(industry),location=r['location']),profile)
    fit['score']=round(sum(d['weight']*(d['fraction'] or 0) for d in fit['dimensions'].values()))
    return fit

def report_table(folder,profile):
    data=load(folder/'intake.cache')
    rows=[['Received IST','Source','Title','Company','Location','Listing','JD status','Evidence points / 100','Coverage %','Evidence and gaps']]
    flag_uncertain(data.get('rows',{}))
    for r in data.get('rows',{}).values():
        fit=rated(r,profile)
        if fit['score'] is None:continue
        why=' | '.join(k+' - '+d['reason'] for k,d in fit['dimensions'].items())
        rows.append([r[k] for k in ('received','source','title','company','location','url','origin')]+[fit['score'],fit['coverage'],why])
    return rows[:1]+sorted(rows[1:],key=lambda r:(r[7],r[0]),reverse=True)


def sync(path):
    from .cloud_inbox import write
    folder=ALERTS/path.stem
    if time.time()-load(folder/'intake.state').get('at',0)<600:return
    try:
        with sheets.LOCK:
            info=json.loads(sheets.protect(path.read_bytes(),True))
        if not info.get('id'):return
        token=sheets.post(sheets.TOKEN,data={**info['client'],'refresh_token':info['refresh'],'grant_type':'refresh_token'})
        result=httpx.get(sheets.BASE+'/'+info['id']+'/values/%27Gmail%20Intake%27!A1:I',
            headers={'Authorization':'Bearer '+token['access_token']},timeout=30)
        result.raise_for_status()
        with sheets.LOCK,LOCK:
            if not path.exists() or json.loads(sheets.protect(path.read_bytes(),True)).get('id')!=info['id']:return
            save(folder,result.json()['values'])
            write(folder/'intake.state',dict(at=time.time(),error=''))
    except Exception:
        write(folder/'intake.state',dict(at=time.time(),error='Could not refresh Gmail Intake. Previous records retained.'))

def enrich(folder,stop):
    from .cloud_inbox import write
    from .posting import lookup
    from .apify_search import BASE,lead_index
    data=load(folder/'intake.cache')
    if not data.get('rows'):return
    cached={}
    for item in lead_index(BASE/folder.name).values():
        try:
            board,ref,_=link(item['url'])
            jd=item.get('jd') or item.get('description') or ''
            if usable(jd) and len(jd) not in (20000,4000,5000):cached[board+':'+ref]=jd
        except (ValueError,KeyError,TypeError):continue
    changes={}
    tried=set()
    for key,r in sorted(data['rows'].items(),key=lambda kv:kv[1]['received'],reverse=True):
        if stop.is_set():break
        if r['jd']:continue
        if key in cached:
            changes[key]=dict(jd=cached[key],origin='Matching archived JD')
        elif r['source']!='LinkedIn Jobs' and r['source'] not in tried and r.get('retry',0)<time.time():
            if not re.fullmatch(r'https://(?:in\.indeed\.com/viewjob\?jk=[a-zA-Z0-9]+|www\.naukri\.com/job-listings-[\w.-]+|www\.iimjobs\.com/j/[\w.-]+|www\.glassdoor\.co\.in/partner/jobListing\.htm\?jobListingId=\d+)',r['url']):continue
            tried.add(r['source'])
            jd=lookup(r['url'],None)
            changes[key]=dict(retry=time.time()+86400)
            if usable(jd):changes[key].update(jd=jd,origin='Public job description')
    if changes:
        with LOCK:
            current=load(folder/'intake.cache')
            for key,change in changes.items():
                record=current.get('rows',{}).get(key)
                if record and not record['jd']:record.update(change)
            if current:write(folder/'intake.cache',current)

class EnterJD(Target):
    key:str=Field(max_length=90)
    jd:str=Field(min_length=500,max_length=24000)

def register(api,private):
    @api.get('/gmail/intake')
    def inbox(request:Request):
        with private(request) as (c,uid,t,pid):
            name,prefs=c.execute('SELECT display_name,preferences FROM profiles WHERE tenant_id=%s AND id=%s',(t,pid)).fetchone()
        profile=Profile(name=name,**prefs)
        folder=ALERTS/pid.hex
        data=load(folder/'intake.cache')
        flag_uncertain(data.get('rows',{}))
        items=[dict(r,**rated(r,profile)) for r in data.get('rows',{}).values()]
        items.sort(key=lambda x:(x['score'] is not None,x['score'] or 0,x['received']),reverse=True)
        return dict(profile_key=pid.hex,items=items,updated=data.get('updated'),skipped=data.get('skipped',0),
                    error=load(folder/'intake.state').get('error',''))

    @api.post('/gmail/jd')
    def add_jd(body:EnterJD,request:Request):
        from .cloud_inbox import write
        with private(request) as (_,uid,t,pid):
            if pid.hex!=body.profile_key:raise HTTPException(409,'Reload Northstar.')
        if not usable(body.jd):raise HTTPException(422,'Provide the full job description.')
        with LOCK:
            file=ALERTS/pid.hex/'intake.cache'
            data=load(file)
            r=data.get('rows',{}).get(body.key)
            if not r:raise HTTPException(404,'Listing missing.')
            r.update(jd=body.jd,origin='User JD')
            write(file,data)
        return {'ok':True}
