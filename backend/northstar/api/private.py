import secrets
import time
from collections import deque
from threading import Lock, BoundedSemaphore
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware
from backend.northstar.account import Profile, Strict, Login, matches, digest, password_hash
from backend.northstar.db import tenant_transaction

api = APIRouter(prefix='/api/v1')
root = Path(__file__).parent
cookie = 'northstar_session'
attempts = deque()
lock = Lock()
budget = BoundedSemaphore(1)


class Credentials(Strict):
    login: Login
    password: SecretStr = Field(min_length=1, max_length=128)


class Change(Strict):
    current: SecretStr = Field(min_length=1, max_length=128)
    replacement: SecretStr = Field(min_length=15, max_length=128)


class Update(Profile):
    profile_key: str = Field(min_length=32,max_length=32)
    revision: int = Field(ge=1)


def connect():
    return psycopg.connect(autocommit=True, connect_timeout=3,
                           options='-c statement_timeout=5000')


@contextmanager
def limited():
    with lock:
        now = time.monotonic()
        while attempts and attempts[0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 12 or not budget.acquire(blocking=False):
            raise HTTPException(429,'Wait a minute before retrying')
        attempts.append(now)
    try:
        yield
    finally:
        budget.release()


@contextmanager
def private(request):
    key = digest(request.cookies.get(cookie,''))
    with connect() as conn:
        row = conn.execute("""SELECT a.id,a.tenant_id,a.profile_id FROM accounts a
            JOIN sessions s ON s.account_id=a.id WHERE s.digest=%s AND s.expires>now()
            AND a.enabled AND a.role='candidate'""",(key,)).fetchone()
        if not row:
            raise HTTPException(401,'Sign in again')
        uid, tenant, pid = row
        with tenant_transaction(conn,tenant):
            if not conn.execute("""SELECT 1 FROM accounts a JOIN sessions s ON a.id=s.account_id
                WHERE a.id=%s AND a.enabled AND s.digest=%s AND s.expires>now()
                AND a.tenant_id=%s AND a.profile_id=%s FOR UPDATE OF a""",
                (uid,key,tenant,pid)).fetchone():
                raise HTTPException(401,'Sign in again')
            yield conn,uid,tenant,pid


def audit(c,t,action):
    c.execute("INSERT INTO account_events(tenant_id,action) VALUES(%s,%s)",(t,action))


@api.post('/login')
def login(body:Credentials, response:Response):
    with limited(), connect() as c:
        row = c.execute("SELECT id,tenant_id,verifier FROM accounts WHERE login=%s AND enabled",
                        (body.login,)).fetchone()
        value = body.password.get_secret_value()
        if not row:
            password_hash(value)
            raise HTTPException(401,'Invalid login or password')
        uid,t,verifier = row
        if not matches(value,verifier):
            raise HTTPException(401,'Invalid login or password')
        token = secrets.token_urlsafe(32)
        with tenant_transaction(c,t):
            if not c.execute("SELECT 1 FROM accounts WHERE id=%s AND enabled AND verifier=%s FOR UPDATE",
                             (uid,verifier)).fetchone():
                raise HTTPException(401,'Sign in again')
            c.execute("DELETE FROM sessions WHERE expires<=now() OR account_id=%s",(uid,))
            c.execute("INSERT INTO sessions VALUES(%s,%s,now()+interval '8 hours')",(digest(token),uid))
            audit(c,t,'login')
    response.set_cookie(cookie,token,httponly=True,samesite='strict',max_age=28800)
    return {'status':'signed in'}


@api.post('/logout')
def logout(request:Request,response:Response):
    with private(request) as (c,uid,t,pid):
        c.execute("DELETE FROM sessions WHERE account_id=%s",(uid,))
        audit(c,t,'logout')
    response.delete_cookie(cookie)
    return {'status':'signed out'}


@api.post('/password')
def change(body:Change,request:Request,response:Response):
    old,new = body.current.get_secret_value(),body.replacement.get_secret_value()
    if not new.strip() or new==old:
        raise HTTPException(422,'Choose a different password')
    with limited(),private(request) as (c,uid,t,pid):
        if not matches(old,c.execute("SELECT verifier FROM accounts WHERE id=%s",(uid,)).fetchone()[0]):
            raise HTTPException(403,'Current password is incorrect')
        c.execute("UPDATE accounts SET verifier=%s WHERE id=%s",(password_hash(new),uid))
        c.execute("DELETE FROM sessions WHERE account_id=%s",(uid,))
        audit(c,t,'password changed')
    response.delete_cookie(cookie)
    return {'status':'signed out'}


@api.get('/profile',response_model=Update)
def read(request:Request):
    with private(request) as (c,uid,t,pid):
        name,data,rev = c.execute("""SELECT display_name,preferences,revision FROM profiles
                                      WHERE tenant_id=%s AND id=%s""",(t,pid)).fetchone()
        return Update(profile_key=pid.hex,name=name,revision=rev,**data)


@api.put('/profile',response_model=Update)
def save(body:Update,request:Request):
    with private(request) as (c,uid,t,pid):
        if body.profile_key != pid.hex:
            raise HTTPException(409,"Account changed. Reload before saving.")
        row = c.execute("""UPDATE profiles SET display_name=%s, preferences=%s,revision=revision+1
            WHERE tenant_id=%s AND id=%s AND revision=%s RETURNING revision""",
            (body.name,Jsonb(body.model_dump(exclude={'name','revision','profile_key'})),t,pid,body.revision)).fetchone()
        if not row:
            raise HTTPException(409,'Another edit was saved. Reload before editing again.')
        c.execute("INSERT INTO profile_versions VALUES(%s,%s,%s,%s,now())",
                  (t,pid,row[0],Jsonb(body.model_dump(exclude={'revision','profile_key'}))))
        audit(c,t,'profile saved')
        return body.model_copy(update={'revision':row[0]})


@api.get('/board')
def job_board(request:Request):
    from datetime import datetime, timezone
    from backend.northstar.worker.board_manager import current
    with private(request) as (c,uid,t,pid):
        return current(c,t,pid,datetime.now(timezone.utc))


class CareerInput(Strict):
    profile_key: str = Field(pattern="^[a-f0-9]{32}$")
    identity: str = Field(default="",max_length=128)
    answer: str = Field(default="",max_length=8000)
    fixed: float | None = Field(default=None,gt=0,le=10000)
    variable: float = Field(default=0,ge=0,le=10000)
    export: str = Field(default="",pattern="^(Resume|Cover letter)?$")


@api.post('/career-tools')
def career_tools(body:CareerInput, request:Request):
    from datetime import datetime, timezone
    from backend.northstar.worker import career_agents, board_manager, profile_agent
    from backend.northstar.applications import document, MIME
    with private(request) as (c,uid,t,pid):
        if body.profile_key!=pid.hex:
            raise HTTPException(409,"Reload your profile")
        name=c.execute("SELECT display_name FROM profiles WHERE tenant_id=%s AND id=%s",(t,pid)).fetchone()[0]
        try:
            verified=profile_agent.load_evidence(pid.hex)
        except (OSError,ValueError,PermissionError):
            raise HTTPException(409,"Refresh profile evidence before preparing drafts")
        if verified.subject.casefold()!=name.casefold() or not verified.achievements:
            raise HTTPException(409,"Check candidate evidence")
        row=None
        jd=""
        if body.identity:
            board=board_manager.current(c,t,pid,datetime.now(timezone.utc))
            row=next((x for x in board["rows"] if x["identity"]==body.identity),None)
            if not row:
                raise HTTPException(409,"Listing changed. Refresh the board")
            if row.get("stage"):
                source=c.execute("""SELECT payload->>'jd' FROM applications WHERE tenant_id=%s
                    AND identity=%s ORDER BY revision DESC LIMIT 1""",(t,body.identity)).fetchone()
                jd=source[0] or "" if source else ""
            elif row["lane"] in ("feed","review"):
                source=c.execute("""SELECT v.content FROM agent_outputs b JOIN supervisor_tasks t
                    USING(tenant_id,run_id) JOIN agent_outputs v USING(tenant_id,run_id)
                    WHERE b.tenant_id=%s AND t.profile_id=%s AND b.agent='13' AND v.agent='05'
                    AND b.content->>'as_of'=%s ORDER BY t.slot DESC LIMIT 1""",
                    (t,pid,board["as_of"])).fetchone()
                if source:
                    packet=source[0]
                    jd=next((x.get("description") or "" for x in packet["verified"]+packet["review"]
                             if x["identity"]==body.identity),"")
        result=career_agents.prepare(name,verified.model_dump(),row,jd,body.answer,body.fixed,body.variable)
        if body.export:
            content=result.get("08 Resume Tailor",{}).get(body.export)
            if not content:
                raise HTTPException(409,"Draft unavailable. Refresh the board")
            from urllib.parse import quote
            filename=quote(name+"_"+row["company"]+"_"+body.export+".docx",safe="")
            return Response(document(content,"ATS"),media_type=MIME,
                            headers={"Content-Disposition":"attachment; filename*=UTF-8''"+filename})
        return result


@api.get('/opportunities')
def opportunities(request:Request):
    from backend.northstar.discovery import snapshot,TRIGGER
    from backend.northstar.matching import ranked
    from backend.northstar.apify_search import employer_data
    profile=read(request)
    return dict(profile_key=profile.profile_key, revision=profile.revision,
                queued=TRIGGER.exists(), **ranked(snapshot()|employer_data(profile.profile_key),profile))


@api.post('/scan')
def scan(request:Request):
    from backend.northstar.discovery import TRIGGER
    with private(request):
        TRIGGER.touch()
    return {'queued':True}


from backend.northstar import feedback


def install(app):
    from backend.northstar import analytics
    from backend.northstar import sheets
    sheets.register(api,private)
    analytics.register(api,private)
    feedback.register(api,private,audit)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])
    from backend.northstar.leads import register
    register(api,private,audit)
    from backend.northstar import alerts
    alerts.register(api,private,audit)
    from backend.northstar import applications
    applications.register(api,private,audit)
    from backend.northstar import apify_search
    apify_search.register(api,private,audit)
    from backend.northstar import linkedin
    linkedin.register(api,private)
    from backend.northstar import careerflow
    careerflow.register(api,private)
    from backend.northstar import cloud_inbox
    cloud_inbox.register(api,private)
    from backend.northstar import gmail_intake
    gmail_intake.register(api,private)
    app.include_router(api)

    @app.get('/linkedin.js',include_in_schema=False)
    def post_script():
        return FileResponse(root/'linkedin.js',media_type='text/javascript')

    @app.middleware('http')
    async def guard(request,call_next):
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            if (request.headers.get('x-northstar')!='1' or
                (origin and origin != str(request.base_url).rstrip('/'))):
                return JSONResponse({'detail':'Request blocked'},403)
        resp = await call_next(request)
        if request.url.path != '/docs':
            resp.headers['Content-Security-Policy']="default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        resp.headers['Referrer-Policy']='no-referrer'
        resp.headers['Cache-Control']='no-store'
        return resp

    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({'detail':'Check lead fields and date.' if '/leads' in request.url.path else 'Check the fields, years and pay range.'},422)

    @app.exception_handler(psycopg.Error)
    async def failed(request,exc):
        return JSONResponse({'detail':'Database unavailable'},503)

    @app.get('/',include_in_schema=False)
    def page():
        return FileResponse(root/'account.html')

    @app.get('/sidebar.js',include_in_schema=False)
    def sidebar_script():
        return FileResponse(root/'sidebar.js',media_type='text/javascript')

    @app.get('/sidebar.css',include_in_schema=False)
    def sidebar_styles():
        return FileResponse(root/'sidebar.css',media_type='text/css')

    @app.get('/board.js',include_in_schema=False)
    def board_script():
        return FileResponse(root/'board.js',media_type='text/javascript')

    @app.get('/board.css',include_in_schema=False)
    def board_styles():
        return FileResponse(root/'board.css',media_type='text/css')

    @app.get('/account.js',include_in_schema=False)
    def script():
        return FileResponse(root/'account.js',media_type='text/javascript')

    @app.get('/account.css',include_in_schema=False)
    def css():
        return FileResponse(root/'account.css',media_type='text/css')
