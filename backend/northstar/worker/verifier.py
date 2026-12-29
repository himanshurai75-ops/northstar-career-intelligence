"""Agent 05. Evaluate trusted observations. No applicant actions or messages."""
from datetime import datetime, timezone, timedelta
from typing import Literal
import re
from uuid import UUID

import psycopg
from pydantic import Field, AwareDatetime
from backend.northstar import discovery
from backend.northstar.account import Strict, Item
from backend.northstar.applications import identity
from backend.northstar.db import tenant_transaction
from backend.northstar.worker import supervisor


class Check(Strict):
    source: str
    checked: AwareDatetime
    company: Item
    note: str = Field(min_length=1,max_length=1500)
    employer_url: str = ""
    status: Literal["closed","listed","blocked","unknown"]="unknown"
    control: Literal["form","button","external","disabled","unknown"]="unknown"
    jd_seen: bool=False
    original: AwareDatetime | None=None
    label: str=""
    age_floor_hours: int | None=Field(default=None,ge=0)
    repost: bool=False
    monthly_max: int | None=Field(default=None,gt=0)
    concern: bool=False


def valid(url):
    return bool(discovery.safe(url) and "." in url.split("/")[2])


def from_ats(rows,scan=None):
    """Only request configured public boards, never follow a URL supplied by a lead."""
    scan=scan or discovery.scan
    boards={b[1]:b for b in discovery.BOARDS}
    grouped={}
    for row in rows:
        for source in row["sources"]:
            ch=source["channel"]
            if ch.startswith("ATS/") and ch[4:] in boards:
                grouped.setdefault(ch[4:],[]).append(row)
                break
    for slug,group in grouped.items():
        response=scan(boards[slug],{})
        when=datetime.now(timezone.utc)
        live={identity(j["url"]):j for j in response.get("jobs",[]) if j.get("listed")}
        for row in group:
            item=live.get(identity(row["url"]))
            company=row.get("company") or boards[slug][2]
            if response.get("error") or not item:
                yield Check(source=row["url"],company=company,checked=when,status="blocked",
                            note="ATS unavailable or no matching listing. Check the original page.")
                continue
            stamp=discovery.date(item.get("published"))
            yield Check(source=row["url"],company=company,checked=when,status="listed",
                        employer_url=item["url"],original=datetime.fromisoformat(stamp) if stamp else None,
                        note="Present on employer feed. Confirm the application form in a browser.")


def refresh_history(conn,tenant,job,revision):
    pid=UUID(job["profile_id"])
    with tenant_transaction(conn,tenant,snapshot=True):
        row=conn.execute("""SELECT p.revision FROM profiles p JOIN accounts a
            ON a.tenant_id=p.tenant_id AND a.profile_id=p.id
            WHERE p.tenant_id=%s AND p.id=%s AND a.enabled AND a.role='candidate'""",(tenant,pid)).fetchone()
        if not row or row[0]!=revision:
            raise ValueError("Profile changed")
        skip={r[0] for r in conn.execute(
            "SELECT identity FROM dismissals WHERE tenant_id=%s AND profile_id=%s",(tenant,pid))}
        hold=set()
        for key,stage,dated in conn.execute("""SELECT DISTINCT ON(identity) identity,payload->>'stage',
            coalesce(payload->>'applied','')<>'' FROM applications
            WHERE tenant_id=%s ORDER BY identity,revision DESC""",(tenant,)):
            if dated or stage not in ("Interested","To Apply","On Hold","Recruiter Contacted"):
                skip.add(key)
            elif stage in ("On Hold","Recruiter Contacted"):
                hold.add(key)
    return skip,hold


def decide(row,ev,filters,now):
    if row.get("closed"):
        return "closed","Prior closure. Check again before outreach."
    if ev is None or not timedelta(0)<=now-ev.checked<=timedelta(hours=12):
        return "review","Missing or expired page check."
    if ev.status=="closed":
        return "closed","Applications closed."
    if ev.concern or re.search(r"(?i)\b(?:pay (?:a |the )?(?:recruitment|registration|application) fee|refundable security deposit|send (?:your )?otp)\b",row.get("description","")):
        return "risk","Manual fraud review required."
    if ev.monthly_max and ev.monthly_max*12<filters["salary_lpa"]["minimum"]*100000:
        return "below_range","Advertised monthly maximum annualises below target."
    hours=filters["max_hours"]
    stamps=[ev.original] if ev.original else []
    if row.get("published"):
        try:
            ts=datetime.fromisoformat(row["published"])
            if ts.tzinfo:
                stamps.append(ts)
        except (TypeError,ValueError):
            pass
    if stamps and max(stamps)>now:
        return "review","Invalid publication date."
    if (stamps and now-min(stamps)>timedelta(hours=hours)) or (
            ev.age_floor_hours is not None and now-ev.checked+timedelta(hours=ev.age_floor_hours)>timedelta(hours=hours)):
        return "older","Outside the publication window."
    if ev.status!="listed" or not valid(ev.employer_url) or ev.control not in ("button","form") or not ev.jd_seen:
        return "review","Employer, full job description or application route unconfirmed."
    if ev.repost and not ev.original:
        return "review","Repost only. Original publication unconfirmed."
    if not stamps:
        return "review","Need an original posting timestamp."
    return "verified","Employer page, JD, application entry and publication window confirmed."


def evaluate(data,strategy,checks,now,skip=(),hold=()):
    if now.utcoffset() is None or data["schema_version"]!=1:
        raise ValueError("Invalid run")
    controls=strategy["controls"]
    skip=set(skip)|set(controls["skip"])
    hold=set(hold)|set(controls["hold"])
    live=data["history_checked"] and controls["history_checked"] and not data.get("preview_only")
    indexed={}
    for ev in checks:
        if not valid(ev.source) or (ev.employer_url and not valid(ev.employer_url)):
            raise ValueError("Invalid evidence link")
        k=identity(ev.source)
        if k in indexed:
            raise ValueError("Conflicting observations")
        indexed[k]=ev
    groups={k:[] for k in ("verified","review","older","below_range","risk","closed","suppressed","held","duplicates")}
    seen=set()
    candidates=[]
    for row in data["review"]:
        keys={row["identity"],identity(row["url"])}
        keys.update(identity(s["url"]) for s in row["sources"] if valid(s.get("url","")))
        ev=indexed.get(identity(row["url"]))
        if ev and ev.employer_url:
            keys.add(identity(ev.employer_url))
        candidates.append((row,ev,keys))
    # Propagate existing decisions across aliases, even if the first record was a mirror.
    for blocked in (skip,hold):
        while True:
            before=len(blocked)
            for _,_,keys in candidates:
                if blocked & keys:
                    blocked.update(keys)
            if len(blocked)==before:
                break
    for row,ev,keys in candidates:
        if keys & skip:
            state,reason="suppressed","Applied or dismissed."
        elif keys & hold:
            state,reason="held","Check prior decision."
        elif keys & seen:
            state,reason="duplicates","Duplicate destination."
        else:
            state,reason=decide(row,ev,strategy["filters"],now)
            if state=="verified" and not live:
                state,reason="review","Reconcile live application history."
        seen.update(keys)
        groups[state].append(dict(row,verified=state=="verified",verification=reason,
            check=ev.model_dump(mode="json") if ev else None))
    return dict(schema_version=1,as_of=now.isoformat(),history_checked=live,
                signals=data["signals"],previously_closed=data["closed"],
                coverage=data["coverage"],backlog_count=len(data["backlog"]),**groups)


def run(conn,tenant,run_id,checks=()):
    job=supervisor.claim(conn,tenant,run_id,"05")
    if not job:
        return None
    try:
        data=supervisor.resolve(conn,tenant,job,"04")
        strategy=supervisor.resolve(conn,tenant,job,"02")
        checks=list(checks)
        covered={identity(e.source) for e in checks}
        pending=[r for r in data["review"] if identity(r["url"]) not in covered]
        checks.extend(from_ats(pending))
        skip,hold=refresh_history(conn,tenant,job,strategy["profile_revision"])
        result=evaluate(data,strategy,checks,datetime.now(timezone.utc),skip,hold)
    except (ValueError,TypeError,KeyError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except (OSError,psycopg.OperationalError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=result)
