"""Opt-in Northstar -> Careerflow sync. No discovery, messaging or submission calls."""
import base64, hashlib, json, secrets, time
from datetime import datetime, timezone
from threading import Lock, Event
from urllib.parse import urlsplit, urlencode
from uuid import UUID
import httpx
from fastapi import Request, HTTPException
from pydantic import SecretStr, Field
from .applications import identity
from .db import tenant_transaction
from .discovery import ROOT
from .feedback import Target
from .local_runtime import ORIGIN
from .sheets import save, protect

BASE=ROOT/'.local'/'careerflow'
HOST='https://mcp.careerflow.ai'
MCP=HOST+'/mcp'
REDIRECT=ORIGIN+'/?careerflow=1'
LOCK=Lock()
WAKE=Event()
PENDING={}
INTERVAL=900
def excluded_keys():
    path=BASE/'excluded.txt'
    return set(path.read_text('ascii').splitlines()) if path.exists() else set()

STAGE={'Interested':'Saved','To Apply':'Saved','Applied':'Applied',
       'Interview':'Interviewing','Final Round':'Interviewing','Offer':'Offer','Rejected':'Rejected'}

class Options(Target):
    contacts:bool=False
    history:bool=False

class Finish(Target):
    state:str=Field(max_length=160)
    code:SecretStr=Field(min_length=1,max_length=4096)

class Failure(Exception):
    pass

def read(path):
    return json.loads(protect(path.read_bytes(),True))

def endpoint(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname!='mcp.careerflow.ai' or u.port not in (None,443) or u.username or u.password or u.fragment:
        raise Failure('Unexpected Careerflow endpoint. Connection stopped.')
    return url

def begin(client,owner,options):
    meta=client.get(HOST+'/.well-known/oauth-protected-resource').raise_for_status().json()
    if HOST not in [s.rstrip('/') for s in meta['authorization_servers']]:
        raise Failure('Careerflow authorization server changed.')
    auth=client.get(HOST+'/.well-known/oauth-authorization-server').raise_for_status().json()
    if auth['issuer'].rstrip('/')!=HOST:
        raise Failure('Unexpected Careerflow issuer.')
    reg=client.post(endpoint(auth['registration_endpoint']),json=dict(
        client_name='Northstar Career Intelligence',redirect_uris=[REDIRECT],
        grant_types=['authorization_code','refresh_token'],response_types=['code'],
        token_endpoint_auth_method='none')).raise_for_status().json()
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    resource=endpoint(meta.get('resource') or MCP)
    args=dict(client_id=reg['client_id'],response_type='code',redirect_uri=REDIRECT,
              state=state,code_challenge=challenge,code_challenge_method='S256',resource=resource)
    scopes=auth.get('scopes_supported',[])
    if 'offline_access' in scopes:
        args['scope']=' '.join(s for s in scopes if s in ('offline_access','mcp','mcp:tools','mcp:access','mcp:read','mcp:write'))
    pending=dict(owner=owner,client_id=reg['client_id'],resource=resource,
                 token_url=endpoint(auth['token_endpoint']),contacts=options.contacts,
                 since=0 if options.history else time.time(),linked={},known={},uncertain={},next=0)
    with LOCK:
        for k,v in list(PENDING.items()):
            if v[0]<time.time() or v[2]['owner']==owner: del PENDING[k]
        PENDING[state]=(time.time()+600,verifier,pending)
    return endpoint(auth['authorization_endpoint'])+'?'+urlencode(args)

def token(client,d,**grant):
    r=client.post(endpoint(d['token_url']),data=dict(client_id=d['client_id'],resource=d['resource'],**grant))
    if r.status_code in (400,401,403):
        raise Failure('Authorization expired. Disconnect and reconnect Careerflow.')
    data=r.raise_for_status().json()
    d.update(access=data['access_token'],expires=time.time()+int(data.get('expires_in',3600)))
    if data.get('refresh_token'): d['refresh']=data['refresh_token']
    if not d.get('refresh'): raise Failure('Careerflow did not grant background access. Reconnect.')

def rpc(client,method,params):
    payload=dict(jsonrpc='2.0',method=method,params=params)
    if not method.startswith('notifications/'): payload['id']=secrets.token_hex(8)
    with client.stream('POST',MCP,json=payload) as r:
        if r.status_code==401: raise Failure('Careerflow authorization failed. Reconnect.')
        r.raise_for_status()
        if 'mcp-session-id' in r.headers: client.headers['Mcp-Session-Id']=r.headers['mcp-session-id']
        if 'id' not in payload: return
        if 'text/event-stream' in r.headers.get('content-type',''):
            buf=[]
            for line in r.iter_lines():
                if line.startswith('data:'): buf.append(line[5:].strip())
                if not line and buf:
                    data=json.loads('\n'.join(buf));buf=[]
                    if data.get('id')==payload['id']: break
            else: raise Failure('Incomplete Careerflow response.')
        else:
            data=json.loads(r.read())
        if data.get('id')!=payload['id'] or 'error' in data or data.get('result',{}).get('isError'):
            raise Failure('Careerflow declined a request. Check permissions and plan limits.')
        return data['result']

def session(client,d):
    client.headers.update({'Authorization':'Bearer '+d['access'],'Accept':'application/json, text/event-stream'})
    info=rpc(client,'initialize',dict(protocolVersion='2025-06-18',capabilities={},
             clientInfo=dict(name='Northstar',version='1.0')))
    client.headers['MCP-Protocol-Version']=info['protocolVersion']
    rpc(client,'notifications/initialized',{})
    def call(name,**args):
        if name not in {'list_tracked_jobs','save_job','move_job','show_contacts','add_contact'}:
            raise Failure('Unsupported Careerflow operation.')
        result=rpc(client,'tools/call',dict(name=name,arguments=args))
        if name in ('list_tracked_jobs','show_contacts'):
            if isinstance(result.get('structuredContent'),dict): return result['structuredContent']
            return json.loads(result['content'][0]['text'])
        return result
    return call

def norm(value):
    return ' '.join((value or '').casefold().split())

def rows_for(d):
    from .api.private import connect
    uid,tenant,pid=map(UUID,d['owner'])
    with connect() as c, tenant_transaction(c,tenant):
        if not c.execute("""SELECT 1 FROM accounts WHERE id=%s AND tenant_id=%s AND profile_id=%s
              AND enabled AND role='candidate'""",(uid,tenant,pid)).fetchone():
            raise Failure('Northstar account inactive.')
        return c.execute("""SELECT DISTINCT ON(identity) identity,revision,
            payload - ARRAY['resume','letter','message','jd','notes','profile_key']::text[],
            changed, coalesce(payload->>'notes','') LIKE '[Application window closed%%'
            FROM applications WHERE tenant_id=%s AND changed>=to_timestamp(%s)
            ORDER BY identity,revision DESC""",(tenant,d['since'])).fetchall()

def reconcile(d,rows,call,persist):
    jobs=call('list_tracked_jobs')['jobs']
    if not isinstance(jobs,list): raise Failure('Invalid tracker response.')
    contacts=[]
    if d['contacts']:
        book=call('show_contacts')
        contacts=book['contacts']
        if book.get('total',len(contacts))>len(contacts): raise Failure('Contact list incomplete. Check Careerflow.')
    stats=dict(jobs=0,contacts=0,moved=0,matched=0,review=0)
    issues=[]
    def flag(title,reason):
        stats['review']+=1
        if len(issues)<8: issues.append(title[:80]+' · '+reason)
    def write(tag,name,**args):
        if tag in d['uncertain']: return False
        d['uncertain'][tag]=name
        persist()
        call(name,**args)
        del d['uncertain'][tag]
        return True
    excluded=excluded_keys()
    for key,rev,x,_,closed in rows:
        company=x.get('company','').strip()
        title=x['title'].strip()
        url=x['url'].strip()
        if key in excluded or identity(url) in excluded or identity(url.split('?')[0].rstrip('/').removesuffix('/application')) in excluded:
            continue
        stage=STAGE.get(x['stage'])
        if not stage and x.get('applied'): stage='Applied'
        if not closed and stage:
            exact=[j for j in jobs if j.get('url') and identity(j['url'])==identity(url)]
            similar=[j for j in jobs if norm(j.get('title'))==norm(title) and norm(j.get('company'))==norm(company)]
            saved=d['linked'].get(key)
            if not title or not company or not url.startswith('https://'):
                flag(title,'Check company, role or URL')
            elif len(exact)>1 or (not exact and (similar or saved)):
                flag(title,'Check possible duplicate or removed listing')
            elif exact:
                j=exact[0]
                current=j.get('stage')
                if current=='Recommended Jobs':
                    flag(title,'Review recommendation in Careerflow')
                elif current==stage:
                    d['uncertain'].pop(key,None)
                    d['linked'][key]=dict(stage=stage,revision=rev,job=j.get('jobId'))
                    stats['matched']+=1
                elif (saved and current==saved['stage'] and rev>saved['revision']
                      and j.get('jobId') and saved.get('job') in (None,j['jobId'])
                      and current in ('Saved','Applied','Interviewing')
                      and stage in {'Saved':('Interviewing','Offer','Rejected'),
                                    'Applied':('Interviewing','Offer','Rejected'),
                                    'Interviewing':('Offer','Rejected')}[current]
                      and write(key,'move_job',jobId=j['jobId'],stage=stage)):
                    d['linked'][key]=dict(stage=stage,revision=rev,job=j['jobId'])
                    stats['moved']+=1
                else: flag(title,'Stage conflict or unconfirmed write')
            elif stage!='Saved' or x.get('applied'):
                flag(title,'Review existing stage before adding to Careerflow')
            elif write(key,'save_job',jobTitle=title,companyName=company,jobUrl=url,stage=stage):
                d['linked'][key]=dict(stage=stage,revision=rev)
                jobs.append(dict(url=url,title=title,company=company,stage=stage))
                stats['jobs']+=1
            else: flag(title,'Check unconfirmed save in Careerflow')
            persist()
        if not d['contacts']: continue
        name=' '.join(x.get('contact','').split())
        if not name and not x.get('email'): continue
        if not company or not name or '@' in name or norm(name) in ('hr','recruiter','hiring manager','hiring team'):
            flag(title,'Confirm contact name and company');continue
        tag='contact:'+norm(name)+'|'+norm(company)
        matches=[c for c in contacts if norm(c.get('name'))==norm(name)]
        if any(norm(c.get('company'))==norm(company) for c in matches):
            d['known'][tag]=True
            d['uncertain'].pop(tag,None)
        elif matches or tag in d['known']:
            flag(title,'Review existing contact')
        else:
            parts=name.split(' ',1)
            args=dict(firstName=parts[0],company=company)
            if len(parts)>1: args['lastName']=parts[1]
            if x.get('email'): args['email']=x['email']
            if write(tag,'add_contact',**args):
                d['known'][tag]=True
                contacts.append(dict(name=name,company=company))
                stats['contacts']+=1
            else: flag(title,'Check unconfirmed contact')
        persist()
    d.update(stats=stats,issues=issues,last=time.time())

ACTIVE=set()

def tick(path):
    with LOCK:
        d=read(path)
        if path in ACTIVE or d['next']>time.time(): return
        ACTIVE.add(path)
    def persist():
        with LOCK: save(path,d)
    try:
        rows=rows_for(d)
        with httpx.Client(timeout=20) as client:
            if d['expires']<time.time()+120:
                token(client,d,grant_type='refresh_token',refresh_token=d['refresh'])
                persist()
            call=session(client,d)
            reconcile(d,rows,call,persist)
        d.update(error='',failures=0,next=time.time()+INTERVAL)
    except Exception as e:
        failures=d.get('failures',0)+1
        d.update(error=str(e) if isinstance(e,Failure) else 'Sync interrupted. Check connectivity and Careerflow access.',
                 failures=failures,next=time.time()+min(60*2**min(failures-1,4),INTERVAL))
    finally:
        with LOCK:
            ACTIVE.discard(path)
            save(path,d)

def monitor(stop):
    while not stop.is_set():
        WAKE.clear()
        for path in BASE.glob('*.bin'):
            if stop.is_set(): return
            try: tick(path)
            except Exception: continue
        WAKE.wait(30)

def register(api,private):
    def context(request,body=None):
        with private(request) as (_,uid,tenant,pid):
            if body and body.profile_key!=pid.hex: raise HTTPException(409,'Profile changed.')
            return [uid.hex,tenant.hex,pid.hex],BASE/(pid.hex+'.bin')

    def check(path,owner):
        if not path.exists(): return None
        try: d=read(path)
        except Exception: raise HTTPException(409,'Windows could not unlock the Careerflow connection.') from None
        if d['owner']!=owner: raise HTTPException(403,'Connection belongs to another profile.')
        return d

    @api.get('/careerflow/status')
    def status(request:Request):
        owner,path=context(request)
        with LOCK:
            d=check(path,owner)
            return dict(profile_key=owner[-1],connected=bool(d),running=path in ACTIVE,
                        **{k:d.get(k) for k in ('last','next','stats','issues','error','contacts')} if d else {})

    @api.post('/careerflow/connect')
    def connect_cf(request:Request,body:Options):
        owner,path=context(request,body)
        if path.exists(): raise HTTPException(409,'Disconnect before changing accounts.')
        try:
            with httpx.Client(timeout=15) as client:
                return dict(url=begin(client,owner,body))
        except Exception as e:
            raise HTTPException(503,str(e) if isinstance(e,Failure) else 'Cannot start Careerflow sign-in. Check your connection.') from None

    @api.post('/careerflow/finish')
    def finish(request:Request,body:Finish):
        owner,path=context(request,body)
        with LOCK:
            item=PENDING.pop(body.state,None)
        if not item or item[0]<time.time() or item[2]['owner']!=owner:
            raise HTTPException(409,'Sign-in expired. Connect again.')
        _,verifier,d=item
        try:
            with httpx.Client(timeout=20) as client:
                token(client,d,grant_type='authorization_code',code=body.code.get_secret_value(),
                      redirect_uri=REDIRECT,code_verifier=verifier)
                call=session(client,d)
                if not isinstance(call('list_tracked_jobs')['jobs'],list): raise Failure('Tracker unavailable.')
                if d['contacts'] and not isinstance(call('show_contacts')['contacts'],list): raise Failure('Contacts unavailable.')
        except Exception as e:
            raise HTTPException(503,str(e) if isinstance(e,Failure) else 'Could not verify Careerflow access. Connect again.') from None
        with LOCK:
            if path.exists(): raise HTTPException(409,'Already connected.')
            save(path,d)
        WAKE.set()
        return dict(connected=True)

    @api.post('/careerflow/sync')
    def sync(request:Request,body:Target):
        owner,path=context(request,body)
        with LOCK:
            d=check(path,owner)
            if not d: raise HTTPException(409,'Connect Careerflow first.')
            if path not in ACTIVE:
                d['next']=0
                save(path,d)
        WAKE.set()
        return dict(queued=True)

    @api.post('/careerflow/disconnect')
    def disconnect(request:Request,body:Target):
        owner,path=context(request,body)
        with LOCK:
            if path in ACTIVE: raise HTTPException(409,'Sync in progress. Retry after it finishes.')
            if check(path,owner): path.unlink()
            for k,v in list(PENDING.items()):
                if v[2]['owner']==owner: del PENDING[k]
        return dict(connected=False)
