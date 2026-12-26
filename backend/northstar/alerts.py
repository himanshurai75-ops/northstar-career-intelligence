"""Private alert review. Never put these records in the shared jobs cache."""
import json
import re
import html
import os
import time
from pathlib import Path
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime,parseaddr
from urllib.parse import urlsplit,parse_qs
from datetime import datetime,timezone
from xml.etree import ElementTree


import httpx
from fastapi import HTTPException,Request
from pydantic import SecretStr
from backend.northstar.account import Strict
from backend.northstar.leads import identify,classify
from backend.northstar.discovery import ROOT,stamp,date

LOCAL=ROOT/'.local'
ALERTS=LOCAL/'alerts'

ALLOWED={'LinkedIn Posts','LinkedIn Jobs','Indeed','Naukri','iimjobs','Glassdoor'}


def bind_initial(conn):
    # Adopt only a pre-existing, uniquely matching original owner. Never bind by current login.
    batch=LOCAL/'alerts-20261214.json'
    seed=LOCAL/'first-profile.json'
    if not batch.exists() or not seed.exists():
        return
    original=json.loads(seed.read_text(encoding='utf8'))
    rows=conn.execute("""SELECT a.profile_id,v.snapshot,v.saved_at FROM accounts a
        JOIN profile_versions v ON a.profile_id=v.profile_id AND a.tenant_id=v.tenant_id
        WHERE v.revision=1""").fetchall()
    if len(rows)!=1 or rows[0][1]!=original or rows[0][2].timestamp()>=batch.stat().st_mtime:
        return
    dest=ALERTS/rows[0][0].hex
    dest.mkdir(parents=True,exist_ok=True)
    if not (dest/batch.name).exists():
        batch.rename(dest/batch.name)


def plain(value):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',value or '')).split())[:350]


def link(raw):
    u=urlsplit(html.unescape(raw))
    if u.scheme!='https' or u.hostname!=u.netloc.lower():
        raise ValueError()
    if u.hostname in ('cm.iimjobs.com','www.google.com'):
        q=parse_qs(u.query)
        u=urlsplit((q.get('redirect') or q.get('url') or q.get('q') or [''])[0])
    if u.scheme!='https' or u.hostname!=u.netloc.lower():
        raise ValueError()
    if u.hostname in ('iimjobs.com','www.iimjobs.com') and u.path=='/one-click-apply':
        ref=parse_qs(u.query).get('jobId',[''])[0]
        if not re.fullmatch(r'[0-9]{4,12}',ref): raise ValueError()
        return identify('https://www.iimjobs.com/j/job-'+ref)
    path=u.path
    if u.hostname in ('www.linkedin.com','linkedin.com','in.linkedin.com'):
        path=re.sub('^/comm/','/',path)
    if u.hostname=='www.naukri.com':
        path=re.sub('^/jd/','/',path)
    if u.hostname in ('www.indeed.com','in.indeed.com','indeed.com') and ('jk' in parse_qs(u.query) or 'vjk' in parse_qs(u.query)):
        if 'jk' not in parse_qs(u.query):u=u._replace(query='jk='+parse_qs(u.query)['vjk'][0])
        path='/viewjob'
    board,key,url=identify(u._replace(path=path).geturl())
    if board not in ALLOWED:
        raise ValueError()
    return board,key,url


def extract_eml(raw):
    msg=BytesParser(policy=policy.default).parsebytes(raw)
    sender=parseaddr(str(msg.get('From','')))[1].lower().split('@')[-1]
    if not any(sender==d or sender.endswith('.'+d) for d in ('linkedin.com','naukri.com','indeed.com','indeedmail.com','iimjobs.com','glassdoor.com','glassdoor.co.in')):
        return
    if re.search(r'your application|application received|indeed application|applied for|unsuccessful|rejection|interview invitation',str(msg.get('Subject','')),re.I):
        return
    when=parsedate_to_datetime(str(msg.get('Date')))
    received=date(when.isoformat())
    for part in msg.walk():
        if part.get_content_type()!='text/html' or part.get_filename():
            continue
        text=part.get_content()
        for m in re.finditer(r"""<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",text,re.I|re.S):
            title=plain(m[2])
            if len(title)<5 or re.match('apply|view job|see more|click here|unsubscribe',title,re.I):
                continue
            yield dict(title=title,url=m[1],received=received)


def atom(data):
    if len(data)>2000000 or b'\0' in data or re.search(b'<!DOCTYPE|<!ENTITY',data,re.I):
        raise ValueError('Invalid feed')
    root=ElementTree.fromstring(data)
    for e in root.findall('.//{*}entry')[:250]:
        anchor=e.find('{*}link')
        if anchor is None:
            continue
        title=plain(' '.join(e.findtext('{*}'+f,'') for f in ('title','content','summary')))
        yield dict(title=title,url=anchor.get('href',''),received=date(e.findtext('{*}published')))


def valid_feed(url):
    return bool(re.fullmatch(r'https://www\.google\.com/alerts/feeds/[0-9]{1,30}/[0-9]{1,30}',url))


def pull(folder):
    config=folder/'feed.private'
    if not config.exists():
        return
    url=config.read_text().strip()
    if not valid_feed(url):
        return
    state=folder/'feed.status'
    if state.exists() and time.time()-state.stat().st_mtime<3600:
        return
    try:
        with httpx.stream('GET',url,timeout=12,follow_redirects=False,trust_env=False) as r:
            r.raise_for_status()
            data=bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data)>2000000:
                    raise ValueError()
        rows=[]
        for event in atom(bytes(data)):
            try:
                board,_,direct=link(event['url'])
            except ValueError:
                continue
            if board=='LinkedIn Posts':
                rows.append(dict(event,url=direct))
        current=folder/'google.json'
        old=json.loads(current.read_text()) if current.exists() else []
        combined={item['url']:item for item in old+rows}
        tmp=folder/'google.next'
        tmp.write_text(json.dumps(list(combined.values())[-1000:]))
        os.replace(tmp,current)
        message=f'{len(rows)} LinkedIn post links in last feed check'
    except Exception:
        message='Feed check failed. Previous results retained'
    state.write_text(message+' · '+stamp(),encoding='utf8')

    from backend.northstar.scan_history import history,feed_row
    history(folder,feed_row(folder),True)


def read_alerts(folder,profile):
    unique={}
    skipped=0
    for f in sorted(folder.glob('*')):
        if f.suffix.lower() not in ('.eml','.json') or not f.is_file() or f.is_symlink():
            continue
        try:
            if f.stat().st_size>(32000000 if f.name=='apify.json' else 5000000):
                raise ValueError()
            rows=extract_eml(f.read_bytes()) if f.suffix.lower()=='.eml' else json.loads(f.read_text(encoding='utf8'))
            for row in rows:
                try:
                    board,key,url=link(row['url'])
                    title=plain(row['title'])
                    if not title:
                        continue
                    when=date(row.get('received'))
                    previous=unique.get((board,key))
                    indexed=f.name=='apify.json'
                    if previous and (previous['has_jd'],bool(previous['description']),previous['received'] or '') >= (bool(row.get('jd')),bool(row.get('jd') or row.get('description')),when or ''):
                        continue
                    matchtext=' '+re.sub('[^a-z0-9]+',' ',title.lower())+' '
                    hits={}
                    for group in ('roles','functions','industries','locations'):
                        hits[group]=[term for term in profile.get(group,[]) if
                            ' '+re.sub('[^a-z0-9]+',' ',term.lower())+' ' in matchtext]
                    priority=sum(bool(hits[g])*v for g,v in [('roles',3),('functions',4),('industries',3),('locations',1)])
                    if re.search(r'\b(operations|clinic|hospital|medicare|wellness|telehealth|patient)\b',matchtext):
                        priority+=2
                    note=row.get('review_note','') if f.suffix.lower()=='.json' else ''
                    if 'head of operations' in matchtext and any(word in matchtext for word in ('medicare','health','clinic','hospital')):
                        priority+=5
                    maximum=row.get('max_lpa')
                    if isinstance(maximum,(int,float)) and maximum<profile.get('min_lpa',0):
                        priority-=20
                        note='Below your salary minimum. '+str(note)
                    kind=classify(title) if board=='LinkedIn Posts' else 'Listing'
                    unique[board,key]=dict(source=board,title=title,url=url,received=when,kind=kind,via_apify=indexed,
                        description=str(row.get('jd') or row.get('description') or ''),has_jd=bool(row.get('jd')),
                        priority=priority,note=str(note)[:400],terms=list(dict.fromkeys(x for group in hits.values() for x in group)))
                except (ValueError,KeyError,TypeError,AttributeError):
                    continue
        except Exception:
            skipped+=1
    return sorted(unique.values(),key=lambda a:(a['priority'],a['received'] or ''),reverse=True),skipped


class Feed(Strict):
    profile_key:str
    url:SecretStr


def register(api,private,audit):
    @api.get('/alerts')
    def alerts(request:Request):
        with private(request) as (c,uid,t,pid):
            prefs=c.execute('SELECT preferences FROM profiles WHERE tenant_id=%s AND id=%s',(t,pid)).fetchone()[0]
        folder=ALERTS/pid.hex
        rows,skipped=read_alerts(folder,prefs)
        status=folder/'feed.status'
        return dict(profile_key=pid.hex,items=rows,skipped=skipped,
                    configured=(folder/'feed.private').exists(),
                    status=status.read_text(encoding='utf8') if status.exists() else '')

    @api.put('/alerts/feed')
    def feed(body:Feed,request:Request):
        url=body.url.get_secret_value().strip()
        if url and not valid_feed(url):
            raise HTTPException(422,'Use a Google Alerts RSS feed link.')
        with private(request) as (c,uid,t,pid):
            if pid.hex!=body.profile_key:
                raise HTTPException(409,'Reload this account.')
            folder=ALERTS/pid.hex
            folder.mkdir(parents=True,exist_ok=True)
            config=folder/'feed.private'
            if url:
                config.write_text(url)
            else:
                config.unlink(missing_ok=True)
            (folder/'feed.status').unlink(missing_ok=True)
            audit(c,t,'alert configuration updated')
        return {'configured':bool(url)}
