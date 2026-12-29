"""Agent 04. Merge untrusted observations for verification, never for auto-apply."""
from collections import Counter
from datetime import datetime, timezone
import json
import re
from uuid import UUID
import psycopg
from backend.northstar import alerts, discovery
from backend.northstar.applications import identity
from backend.northstar.db import tenant_transaction
from backend.northstar.worker import hunter_apify, supervisor

HIRING = re.compile(r"\b(hiring|join (?:my|our) team|looking for (?:an? |our )?(?:head|manager|director|lead|senior|experienced)|we.re recruiting|we are looking for|open position)\b",re.I)
NOISE = re.compile(r"open\s*to\s*work|looking for (?:a job|opportunities|a new role)|seeking (?:a |new )?opportunities|happy to (?:share|announce)|excited to (?:start|join)|i.ve joined|job seeker",re.I)
LEADER = re.compile(r"\b(manager|head|lead|director|avp|vp|general manager|gm|chief|president|regional|cluster)\b",re.I)
FUNCTION = re.compile(r"\b(operations?|ops|cx|patient experience|customer (?:experience|support|success)|service delivery|workforce|program(?:me)?|clinic|care delivery|coaching|chief of staff)\b",re.I)
SECTOR = re.compile(r"\b(health\s*(?:care|tech)|health|clinic\w*|telehealth|telemedicine|hospitals?|wellness|patient|diagnostic\w*|pharma\w*|medical|nutrition|aesthetics)\b",re.I)
OTHER = re.compile(r"\b(real estate|engineering|engineer|software developer|clinical trials?|sales operations|hr operations|assistant manager|household operations|internship|trainee)\b",re.I)


def age(instant,now):
    try:
        hours=(now-datetime.fromisoformat(instant)).total_seconds()/3600
        return hours if hours>=0 else None
    except (TypeError,ValueError,OverflowError):
        return None


def batches(profile,now,boards=None):
    """Use the shared hourly ATS worker and paired mail sync, without refreshing twice."""
    boards=discovery.snapshot() if boards is None else boards
    for source,slug,company,_ in discovery.BOARDS:
        board=boards.get(slug,{})
        rows=board.get("jobs",[])
        hours=age(board.get("checked"),now)
        state=("missing" if not board else "failed" if board.get("error") else
               "stale" if hours is None or hours>2 else
               "cached" if any(r.get("listed") for r in rows) else "empty_check_required")
        yield dict(source="ATS/"+slug,status=state,checked=board.get("checked"),rows=rows)
    root=alerts.ALERTS/UUID(str(profile)).hex
    browser=root/"hunter-browser.json"
    if browser.is_file() and not (root.is_symlink() or browser.is_symlink()):
        try:
            observations=json.loads(browser.read_text(encoding="utf8"))
            hours=age(observations["checked"],now)
            if hours is not None and hours<=24 and isinstance(observations["rows"],list):
                yield dict(source="Browser",status="cached",checked=observations["checked"],rows=observations["rows"])
            else:
                yield dict(source="Browser",status="stale",rows=[])
        except (OSError,ValueError,KeyError,TypeError):
            yield dict(source="Browser",status="unavailable",rows=[])
    else:
        yield dict(source="Browser",status="missing",rows=[])
    for name,file,field in (("Gmail","intake.cache","rows"),("Cloud review","cloud.cache","items")):
        try:
            path=root/file
            if root.is_symlink() or path.is_symlink():
                raise ValueError("Unexpected cache path")
            cache=json.loads(path.read_text(encoding="utf8"))
            rows=cache[field]
            rows=list(rows.values()) if isinstance(rows,dict) else rows
            if not isinstance(rows,list):
                raise ValueError("Invalid cache")
            checked=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()
            yield dict(source=name,status="cached",checked=checked,rows=rows)
        except (OSError,ValueError,KeyError,TypeError):
            yield dict(source=name,status="unavailable",rows=[])


def merge(strategy,inputs,now):
    if now.utcoffset() is None:
        raise ValueError("Require an aware scan time")
    rules=strategy["controls"]
    skip=set(rules["skip"])
    held=set(rules["hold"])
    watch={name.casefold() for route in strategy["routes"] for name in route["employers"]}
    titles={role.casefold() for route in strategy["routes"] for role in route["roles"]}
    filters=strategy["filters"]
    records={}
    counts=Counter()
    coverage=[]
    inputs=list(inputs)
    aliases={}
    for batch in inputs:
        if batch["source"]!="Browser":
            continue
        for obs in batch["rows"]:
            if not isinstance(obs,dict) or not discovery.safe(obs.get("url")):
                continue
            canonical=identity(obs["url"])
            for alias in obs.get("aliases",[]):
                if discovery.safe(alias):
                    aliases[identity(alias)]=canonical
    skip.update(aliases[k] for k in list(skip) if k in aliases)
    held.update(aliases[k] for k in list(held) if k in aliases)
    for batch in inputs:
        src=batch["source"]
        rows=batch["rows"]
        coverage.append(dict(source=src,status=batch["status"],checked=batch.get("checked"),rows=len(rows)))
        for r in rows:
            counts["raw"]+=1
            if not isinstance(r,dict) or not isinstance(r.get("url"),str) or not discovery.safe(r["url"]):
                counts["invalid"]+=1
                continue
            key=identity(r["url"])
            key=aliases.get(key,key)
            if key in skip or key in held:
                counts["suppressed" if key in skip else "held"]+=1
                continue
            title=discovery.clean(r.get("title"))[:400]
            company=discovery.clean(r.get("company"))[:200]
            jd=discovery.clean(r.get("description") or r.get("jd") or r.get("preview"))[:16000]
            kind=r.get("kind","Job")
            entry=records.setdefault(key,dict(identity=key,url=r["url"],title=title,company=company,
                location=discovery.clean(r.get("location"))[:250],description="",kind=kind,
                sources=[],published=None,closed=False,industry="",verified=False))
            if entry["sources"]:
                counts["merged"]+=1
            if src=="Browser":
                entry.update(url=r["url"],title=title or entry["title"],
                    older=bool(r.get("older")),evidence=r.get("evidence",""),
                    posted_label=r.get("posted_label",""),max_lpa=r.get("max_lpa"))
            entry["sources"].append(dict(channel=src,url=r["url"],via=str(r.get("source",""))[:50],
                observed=r.get("received") or r.get("captured") or r.get("found") or batch.get("checked"),
                reported_time=r.get("timestamp") or r.get("published")))
            entry["closed"] |= bool(r.get("closed") or r.get("listed") is False)
            if kind in ("Post","Expansion"):
                entry["kind"]=kind
            if len(jd)>len(entry["description"]):
                entry["description"]=jd
            for field in ("title","company","location","industry"):
                if not entry[field]:
                    entry[field]=discovery.clean(r.get(field))[:400]
            # Receipt, collection and first-seen dates must never stand in for publication.
            published=r.get("published")
            hours=age(published,now)
            if hours is not None and (not entry["published"] or hours>age(entry["published"],now)):
                entry["published"]=published

    pools={"review":[],"signals":[],"closed":[],"backlog":[]}
    for row in records.values():
        title=row["title"]
        body=title+" "+row["description"]
        post=row["kind"]=="Post"
        expansion=row["kind"]=="Expansion"
        focus=body if post else title
        if row["closed"]:
            counts["closed"]+=1
            if LEADER.search(focus) and FUNCTION.search(focus):
                pools["closed"].append(row)
            continue
        if row.get("older") and not expansion:
            counts["older"]+=1
            continue
        if row.get("max_lpa") is not None and row["max_lpa"]<filters["salary_lpa"]["minimum"]:
            counts["below_range"]+=1
            continue
        if post and (NOISE.search(body) or not HIRING.search(body)):
            counts["post_noise"]+=1
            continue
        if not expansion and (OTHER.search(focus) or not (LEADER.search(focus) and FUNCTION.search(focus))):
            counts["outside_role"]+=1
            continue
        if row["industry"].casefold() in {s.casefold() for s in filters["exclude_industries"]}:
            counts["excluded"]+=1
            continue
        relevant=bool(SECTOR.search(body+" "+row["company"]+" "+row["industry"]) or row["company"].casefold() in watch)
        if not relevant and (post or expansion or not any(t in title.casefold() for t in titles)):
            counts["outside_sector"]+=1
            continue
        hours=age(row["published"],now)
        if hours is not None and hours>filters["max_hours"] and not expansion:
            counts["older"]+=1
            continue
        row["recency"]=("unknown" if hours is None else "within_24h" if hours<=filters["preferred_hours"]
                        else "within_72h" if hours<=filters["max_hours"] else "background")
        row["check_sector"]=not relevant
        observations=[age(s["observed"],now) for s in row["sources"]]
        recent=any(v is not None and v<=filters["max_hours"] for v in observations)
        if expansion:
            row["recency"]="background"
        if not expansion and (not relevant or (hours is None and not recent)):
            pools["backlog"].append(row)
        else:
            pools["signals" if post or expansion else "review"].append(row)
    for pool in pools.values():
        pool.sort(key=lambda r:(r.get("recency") in ("unknown","background"),age(r["published"],now) or 0,r["identity"]))
    return dict(schema_version=1,as_of=now.isoformat(),history_checked=rules["history_checked"],
                coverage=coverage,counts=dict(counts),**pools)


def run(conn,tenant,run_id,public_batches=(), *, allow_apify=True):
    """Pass public observations from a trusted connector for this run only."""
    job=supervisor.claim(conn,tenant,run_id,"04")
    if not job:
        return None
    try:
        strategy=supervisor.resolve(conn,tenant,job,"02")
        with tenant_transaction(conn,tenant,snapshot=True):
            row=conn.execute("""SELECT p.revision FROM profiles p JOIN accounts a
                ON a.tenant_id=p.tenant_id AND a.profile_id=p.id
                WHERE p.tenant_id=%s AND p.id=%s AND a.enabled AND a.role='candidate'""",
                (tenant,job["profile_id"])).fetchone()
        if not row or row[0]!=strategy["profile_revision"] or not strategy["controls"]["history_checked"]:
            raise ValueError("Refresh profile")
        batch=(hunter_apify.collect(conn,tenant,job) if allow_apify else dict(status="disabled",candidates=[]))
        now=datetime.now(timezone.utc)
        inputs=list(batches(job["profile_id"],now))
        inputs.append(dict(source="Apify",status=batch["status"],rows=batch["candidates"]))
        inputs.extend(public_batches)
        if not any(b["status"] in ("cached","checked") or (b["source"]=="Apify" and b["rows"]) for b in inputs):
            return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
        output=merge(strategy,inputs,now)
        output["apify_counts"]=batch.get("counts",{})
        output["apify_account"]=batch.get("account_snapshot")
    except (KeyError,ValueError,TypeError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except (OSError,psycopg.OperationalError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=output)
