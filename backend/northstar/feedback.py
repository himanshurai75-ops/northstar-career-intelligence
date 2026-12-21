"""Northstar v1.0 private listing feedback."""
from typing import Literal, Annotated
from fastapi import HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import Field
from backend.northstar.account import Strict
from backend.northstar.applications import identity
from backend.northstar.discovery import safe


class Target(Strict):
    profile_key: str = Field(pattern='^[0-9a-f]{32}$')


class Restore(Target):
    id: str = Field(pattern='^[0-9a-f]{64}$')


class Decision(Target):
    url: str = Field(max_length=4096)
    title: str = Field(min_length=1,max_length=500)
    company: str = Field(default='',max_length=300)
    reasons: list[Annotated[str,Field(min_length=1,max_length=60)]] = Field(min_length=1,max_length=15)
    note: str = Field(default='',max_length=400)
    mode: Literal['only','lower','hide']
    traits: dict[Literal['title','company','industry','location','phrase'],
                 Annotated[str,Field(min_length=1,max_length=300)]]


def register(api,private,audit):
    @api.get('/feedback')
    def history(request:Request):
        with private(request) as (c,uid,t,pid):
            rows=c.execute("""SELECT identity,payload,changed FROM dismissals
                WHERE tenant_id=%s AND profile_id=%s ORDER BY changed DESC""",(t,pid))
            return dict(profile_key=pid.hex,items=[dict(data,id=k,changed=date) for k,data,date in rows])

    @api.post('/feedback')
    def dismiss(request:Request,body:Decision):
        if (not safe(body.url) or (body.mode!='only' and not body.traits)
                or any(not any(ch.isalnum() for ch in v) for v in body.traits.values())):
            raise HTTPException(422,'Check the link and matching signals.')
        with private(request) as (c,uid,t,pid):
            if pid.hex!=body.profile_key:
                raise HTTPException(409,'Reload your profile.')
            key=identity(body.url)
            data=body.model_dump(exclude={'profile_key'})
            date=c.execute("""INSERT INTO dismissals(tenant_id,profile_id,identity,payload)
                VALUES(%s,%s,%s,%s) ON CONFLICT(tenant_id,profile_id,identity)
                DO UPDATE SET payload=excluded.payload,changed=now() RETURNING changed""",
                (t,pid,key,Jsonb(data))).fetchone()[0]
            audit(c,t,'listing dismissed')
            return dict(data,id=key,changed=date)

    @api.post('/feedback/restore')
    def restore(request:Request,body:Restore):
        with private(request) as (c,uid,t,pid):
            if pid.hex!=body.profile_key:
                raise HTTPException(409,'Reload your profile.')
            if not c.execute("""DELETE FROM dismissals WHERE tenant_id=%s
                    AND profile_id=%s AND identity=%s""",(t,pid,body.id)).rowcount:
                raise HTTPException(404,'Feedback already removed. Refresh the board.')
            audit(c,t,'listing restored')
            return {'restored':True}
