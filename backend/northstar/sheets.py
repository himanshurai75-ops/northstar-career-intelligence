"""Opt-in per-profile Google Sheets reporting on Windows."""
import base64, ctypes as ct, hashlib, json, secrets, time
from datetime import datetime
from threading import Lock
from urllib.parse import urlencode
import httpx
from fastapi import HTTPException, Request
from pydantic import Field, SecretStr
from backend.northstar.analytics import report, IST, stamp
from backend.northstar.feedback import Target
from backend.northstar.discovery import ROOT

BASE='https://sheets.googleapis.com/v4/spreadsheets'
import os
from backend.northstar.local_runtime import ORIGIN
REDIRECT=ORIGIN+'/'
TOKEN='https://oauth2.googleapis.com/token'
LOCK=Lock()
PENDING={}


class Client(Target):
    client_id:str=Field(pattern=r'^[\w.-]+\.apps\.googleusercontent\.com$',max_length=300)
    client_secret:SecretStr=Field(min_length=1,max_length=500)


class Code(Target):
    state:str=Field(max_length=200)
    code:SecretStr=Field(max_length=4096)


class Blob(ct.Structure):
    _fields_=[('size',ct.c_uint32),('ptr',ct.c_void_p)]


def protect(raw,decrypt=False):
    buf=ct.create_string_buffer(raw)
    src=Blob(len(raw),ct.addressof(buf))
    dst=Blob()
    fn=ct.windll.crypt32.CryptUnprotectData if decrypt else ct.windll.crypt32.CryptProtectData
    if not fn(ct.byref(src),None,None,None,None,1,ct.byref(dst)):
        raise HTTPException(409,'Windows could not unlock the Google connection. Disconnect and reconnect.')
    try:
        return ct.string_at(dst.ptr,dst.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dst.ptr))


def save(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.new')
    tmp.write_bytes(protect(json.dumps(data).encode()))
    tmp.replace(path)


def post(url,**kw):
    try:
        # Only replay deterministic replacement writes to existing managed tabs.
        import time
        operations=kw.get('json',{}).get('requests',[])
        repeatable=url.endswith(':batchUpdate') and operations and all(
            len(op)==1 and next(iter(op)) in {
                'updateSheetProperties','updateCells','repeatCell','updateDimensionProperties'
            } for op in operations)
        for attempt in range(3):
            r=httpx.post(url,timeout=25,**kw)
            if not repeatable or r.status_code not in (429,502,503,504) or attempt==2:
                break
            delay=r.headers.get('Retry-After','')
            if delay and (not delay.isdecimal() or len(delay)>2 or int(delay)>8):
                break
            time.sleep(max(2**attempt,int(delay or 0)))
        if r.status_code in (400,401) and url==TOKEN:
            raise HTTPException(409,'Google sign-in expired or invalid. Renew Google access in Analytics.')
        if r.status_code==403:
            raise HTTPException(409,'Check the Sheets API and Google account permissions.')
        if r.status_code==404:
            raise HTTPException(409,'Workbook missing. Disconnect and reconnect.')
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError,ValueError):
        raise HTTPException(503,'Google unavailable. Local records remain saved. Retry when online.') from None


def batch(tables,ids):
    requests=[]
    for name,rows in tables.items():
        sid=ids[name]
        grid={'rowCount':max(2,len(rows)),'columnCount':len(rows[0]),'frozenRowCount':1}
        requests.append({'updateSheetProperties':{'properties':{'sheetId':sid,'gridProperties':grid},
            'fields':'gridProperties.rowCount,gridProperties.columnCount,gridProperties.frozenRowCount'}})
        values=[{'values':[{'userEnteredValue':{'numberValue':v} if isinstance(v,(int,float)) else
                            {'stringValue':str(v)}} for v in row]} for row in rows]
        requests.append({'updateCells':{'range':{'sheetId':sid},'rows':values,'fields':'userEnteredValue'}})
        fmt={'backgroundColor':{'red':0.03,'green':0.38,'blue':0.36},
             'textFormat':{'bold':True,'foregroundColor':{'red':1,'green':1,'blue':1}}}
        requests.append({'repeatCell':{'range':{'sheetId':sid,'endRowIndex':1},
            'cell':{'userEnteredFormat':fmt},'fields':'userEnteredFormat'}})
        requests.append({'updateDimensionProperties':{'range':{'sheetId':sid,'dimension':'COLUMNS','startIndex':0,'endIndex':len(rows[0])},
            'properties':{'pixelSize':185},'fields':'pixelSize'}})
        if name=='Gmail Scores':
            requests.append({'updateDimensionProperties':{'range':{'sheetId':sid,'dimension':'COLUMNS','startIndex':9,'endIndex':10},'properties':{'pixelSize':530},'fields':'pixelSize'}})
        if name=='Activity' and len(rows[0])==4:
            for col,width in [(2,275),(3,480)]:
                requests.append({'updateDimensionProperties':{'range':{'sheetId':sid,'dimension':'COLUMNS',
                    'startIndex':col,'endIndex':col+1},'properties':{'pixelSize':width},'fields':'pixelSize'}})
            requests.append({'repeatCell':{'range':{'sheetId':sid},'cell':{'userEnteredFormat':{
                'wrapStrategy':'WRAP','verticalAlignment':'MIDDLE'}},
                'fields':'userEnteredFormat.wrapStrategy,userEnteredFormat.verticalAlignment'}})
    return {'requests':requests}


def ensure_tabs(path,data,tables,headers):
    # Persist chosen IDs before sending so retries can recover a lost response.
    missing=[name for name in tables if name not in data['ids']]
    if not missing:
        return
    try:
        response=httpx.get(BASE+'/'+data['id'],headers=headers,params={'fields':'sheets(properties(sheetId,title))'},timeout=20)
        response.raise_for_status()
        existing={s['properties']['sheetId']:s['properties']['title'] for s in response.json()['sheets']}
    except (httpx.HTTPError,ValueError):
        raise HTTPException(503,'Cannot read Google workbook tabs. Retry later.') from None
    pending=data.setdefault('pending',{})
    # Adopt only a verified, explicitly provisioned tab in this paired workbook.
    provision=path.with_suffix('.intake-tab')
    if 'Gmail Scores' in missing and provision.is_file():
        spec=json.loads(provision.read_text('utf8'))
        if spec.get('book')==data['id'] and existing.get(spec.get('tab'))=='Gmail Scores':
            pending['Gmail Scores']=[spec['tab'],'Gmail Scores']
    create=[]
    for name in missing:
        if name in pending and existing.get(pending[name][0])==pending[name][1]:
            continue
        title=name
        n=1
        while title.casefold() in {v.casefold() for v in existing.values()}:
            n+=1
            title=f'{name} (Northstar {n})'
        sid=secrets.randbelow(2000000000)+1
        while sid in existing:
            sid=secrets.randbelow(2000000000)+1
        existing[sid]=title
        pending[name]=[sid,title]
        create.append({'addSheet':{'properties':{'sheetId':sid,'title':title}}})
    save(path,data)
    if create:
        post(BASE+'/'+data['id']+':batchUpdate',headers=headers,json={'requests':create})
    for name in missing:
        data['ids'][name]=pending.pop(name)[0]
    save(path,data)


def sync(path,tables,partial=False):
    data=json.loads(protect(path.read_bytes(),True))
    digest=hashlib.sha256(json.dumps(tables,ensure_ascii=False).encode()).hexdigest()
    if partial and not data.get('id'):
        raise HTTPException(409,'Connect the workbook first.')
    if partial or data.get('digest')!=digest:
        token=post(TOKEN,data={**data['client'],'refresh_token':data['refresh'],'grant_type':'refresh_token'})
        headers={'Authorization':'Bearer '+token['access_token']}
        if 'id' not in data:
            result=post(BASE,headers=headers,json={'properties':{'title':'Northstar v1.0 - Career analytics'},
                        'sheets':[{'properties':{'title':name}} for name in tables]})
            data['id']=result['spreadsheetId']
            data['ids']={s['properties']['title']:s['properties']['sheetId'] for s in result['sheets']}
            save(path,data)
        if "Activity" in tables and "Activity" in data.get("ids",{}):
            # Previously paired workbooks can have an outdated mapping from before consolidation.
            try:
                resp=httpx.get(BASE+'/'+data['id'],headers=headers,
                               params={'fields':'sheets(properties(sheetId,title))'},timeout=12)
                resp.raise_for_status()
                current={x["properties"]["title"]:x["properties"]["sheetId"] for x in resp.json()["sheets"]}
            except (KeyError,ValueError,httpx.HTTPError):
                raise HTTPException(503,"Could not check activity destinations")
            if {"Local Activity","Agent Review","Activity"} <= current.keys():
                tables=dict(tables)
                tables["Local Activity"]=tables.pop("Activity")
                data["ids"]["Local Activity"]=current["Local Activity"]
        ensure_tabs(path,data,tables,headers)
        # Only write changed managed tabs. User-created tabs are never targets.
        hashes={name:hashlib.sha256(json.dumps(rows).encode()).hexdigest() for name,rows in tables.items()}
        changed={name:rows for name,rows in tables.items() if data.get('hashes',{}).get(name)!=hashes[name]}
        if changed:
            post(BASE+'/'+data['id']+':batchUpdate',headers=headers,json=batch(changed,data['ids']))
        data.setdefault('hashes',{}).update(hashes)
        if not partial:
            data.update(digest=digest,last=stamp(datetime.now(IST)))
        save(path,data)
    return dict(connected=True,sheet=data['id'],last=data.get('last',''))


def parse_activity(rows):
    from datetime import timedelta,timezone
    if not rows or rows[0][:6]!=["Time IST","Agent","Module","Status","Result or current task","Run ID"]:
        raise ValueError("Missing agent log")
    events=[]
    for row in rows[1:]:
        if len(row)<6:
            continue
        stamp,number,_,state,detail,run=row[:6]
        if number not in {f"{i:02}" for i in range(16)} or state not in {
                "Started","Working","Completed","Blocked","Partial","Saved"}:
            continue
        try:
            at=datetime.strptime(stamp,"%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=5,minutes=30)))
        except (TypeError,ValueError):
            continue
        if not str(run).startswith("NS-"):
            continue
        events.append(dict(agent=number,at=at.isoformat(),outcome=state,cloud=True,
                           result="Cloud / "+str(detail)[:420]))
    return sorted(events,key=lambda x:x["at"],reverse=True)[:100]


def register(api,private):
    def account(request,body):
        with private(request) as (_,uid,t,pid):
            if pid.hex!=body.profile_key:
                raise HTTPException(409,'Reload Northstar.')
            return ROOT/'.local'/'sheets'/(pid.hex+'.bin')

    @api.get('/sheets/activity')
    def activity(request:Request):
        with private(request) as (_,uid,t,pid):
            path=ROOT/'.local'/'sheets'/(pid.hex+'.bin')
        try:
            if not path.is_file():
                return dict(profile_key=pid.hex,events=[],connected=False)
            data=json.loads(protect(path.read_bytes(),True))
            token=post(TOKEN,data={**data['client'],'refresh_token':data['refresh'],'grant_type':'refresh_token'})
            headers={'Authorization':'Bearer '+token['access_token']}
            resp=httpx.get(BASE+'/'+data['id']+"/values/'Agent Review'!W1:AB",
                           headers=headers,timeout=8)
            resp.raise_for_status()
            events=parse_activity(resp.json().get("values",[]))
            return dict(profile_key=pid.hex,events=events,connected=True)
        except (KeyError,ValueError,TypeError,OSError,httpx.HTTPError):
            raise HTTPException(503,"Cloud activity unavailable")

    @api.post('/sheets/connect')
    def connect(body:Client,request:Request):
        path=account(request,body)
        return begin(path,dict(client_id=body.client_id,client_secret=body.client_secret.get_secret_value()),None)

    @api.post('/sheets/renew')
    def renew(body:Target,request:Request):
        path=account(request,body)
        with LOCK:
            if not path.exists():
                raise HTTPException(409,'Connect Google Sheets first.')
            saved=json.loads(protect(path.read_bytes(),True))
            if not saved.get('id'):
                raise HTTPException(409,'No existing workbook to renew.')
            return begin(path,saved['client'],saved['id'])

    def begin(path,client,book):
        verifier=secrets.token_urlsafe(48)
        state=secrets.token_urlsafe(32)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        PENDING[path]=(time.monotonic(),state,verifier,client,book)
        args=dict(client_id=client['client_id'],response_type='code',redirect_uri=REDIRECT,access_type='offline',
                  scope='https://www.googleapis.com/auth/drive.file',prompt='consent',state=state,
                  code_challenge=challenge,code_challenge_method='S256')
        return {'url':'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(args)}

    @api.post('/sheets/finish')
    def finish(body:Code,request:Request):
        path=account(request,body)
        with LOCK:
            pending=PENDING.get(path)
            if not pending or time.monotonic()-pending[0]>600 or pending[1]!=body.state or path.exists()!=bool(pending[4]):
                raise HTTPException(409,'Start again from Analytics.')
            _,_,verifier,client,book=PENDING.pop(path)
            saved=json.loads(protect(path.read_bytes(),True)) if book else dict(client=client)
            if saved.get('id')!=book or saved['client']!=client:
                raise HTTPException(409,'Connection changed. Start again from Analytics.')
            result=post(TOKEN,data={**client,'code':body.code.get_secret_value(),'code_verifier':verifier,
                                    'redirect_uri':REDIRECT,'grant_type':'authorization_code'})
            if not result.get('refresh_token'):
                raise HTTPException(409,'Google did not grant offline access. Connect again.')
            if book:
                try:
                    check=httpx.get(BASE+'/'+book,params={'fields':'spreadsheetId'},
                                    headers={'Authorization':'Bearer '+result['access_token']},timeout=20)
                    if check.status_code!=200 or check.json().get('spreadsheetId')!=book:
                        raise ValueError()
                except (httpx.HTTPError,KeyError,ValueError):
                    raise HTTPException(409,'Could not verify the existing workbook. Retry with the original Google account.') from None
            saved['refresh']=result['refresh_token']
            saved.pop('digest',None)
            save(path,saved)
            (ROOT/'.local'/'alerts'/path.stem/'cloud.state').unlink(missing_ok=True)
            return {'connected':True}

    @api.post('/sheets/disconnect')
    def disconnect(body:Target,request:Request):
        path=account(request,body)
        with LOCK:
            PENDING.pop(path,None)
            path.unlink(missing_ok=True)
            path.with_suffix('.intake-tab').unlink(missing_ok=True)
            for name in ('cloud.cache','cloud.state','cloud-inbox.json','intake.cache','intake.state'):
                (ROOT/'.local'/'alerts'/path.stem/name).unlink(missing_ok=True)
        return {'connected':False}

    @api.post('/sheets/sync')
    def publish(body:Target,request:Request):
        path=account(request,body)
        with LOCK:
            if not path.exists():
                return {'connected':False}
            data=report(request,private)
            if data['profile_key']!=body.profile_key:
                raise HTTPException(409,'Reload Northstar.')
            return dict(sync(path,data['tables']),apify_count=len(data['tables'].get('APIFY',[[]]))-1)
