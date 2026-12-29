"""Agent 13. Publish ranked evidence, then overlay decisions on every read."""
from datetime import datetime, timedelta, timezone
import json

import psycopg

from backend.northstar.applications import identity
from backend.northstar.worker import supervisor, verifier


def card(row):
    url = row["url"]
    if not verifier.valid(url):
        raise ValueError("Invalid listing")
    urls = [url] + [s["url"] for s in row.get("sources", []) if verifier.valid(s.get("url", ""))]
    check = row.get("check") or {}
    if check.get("employer_url"):
        urls.append(check["employer_url"])
    return dict(identity=row["identity"], aliases=sorted({row["identity"], *map(identity, urls)}),
                title=row["title"], company=row.get("company") or "", location=row.get("location") or "",
                url=url, source=", ".join(dict.fromkeys(s.get("channel", "") for s in row.get("sources", []))),
                published=row.get("published"), reason=row.get("verification") or row.get("kind", ""))


def build(strategy, verified, matches, now, skip=(), hold=()):
    if now.utcoffset() is None or any(x["schema_version"] != 1 for x in (strategy,verified,matches)):
        raise ValueError("Invalid input")
    filters = strategy["filters"]
    controls = strategy["controls"]
    live = all(x.get("history_checked") and not x.get("preview_only")
               for x in (controls,verified,matches)) and not strategy.get("preview_only")
    seen = set(skip) | set(hold) | set(controls["skip"]) | set(controls["hold"])
    rows = []
    indexed = {x["identity"]: x for x in verified["verified"] + verified["review"]}
    # Closed destinations take precedence, even when a mirror remains online.
    for raw in verified["closed"] + verified["previously_closed"]:
        item = card(raw)
        if not seen.intersection(item["aliases"]):
            rows.append(dict(item, lane="outreach", reason="Application window closed. Check for similar roles."))
        seen.update(item["aliases"])
    for lane in ("shortlist", "review"):
        for match in matches[lane]:
            raw = indexed[match["identity"]]
            item = card(raw)
            if seen.intersection(item["aliases"]):
                seen.update(item["aliases"])
                continue
            seen.update(item["aliases"])
            check = raw.get("check")
            ev = verifier.Check.model_validate_json(json.dumps(check)) if check else None
            if match["url"] != ((ev and ev.employer_url) or raw["url"]) or not verifier.valid(match["url"]):
                raise ValueError("Destination changed")
            status, reason = verifier.decide(raw, ev, filters, now)
            if status in ("closed", "risk", "older", "below_range"):
                continue
            fit = match["fit"]
            ready = (live and lane == "shortlist" and status == match["vacancy"] == "verified"
                     and raw["verified"] and identity(ev.source) == identity(raw["url"])
                     and (fit["score"] or 0) >= 80 and fit["coverage"] >= 75
                     and not fit["specialist_checks"] and not fit["budget_hold"])
            item.update(url=match["url"], company=match.get("company") or item["company"],
                        fit=fit, checked=match.get("checked"), lane="feed" if ready else "review",
                        reason=reason if status != "verified" or ready else
                        (fit["action"] if live else "Reconcile application history."))
            if ready:
                deadlines = [ev.checked + timedelta(hours=12)]
                window = timedelta(hours=filters["max_hours"])
                for stamp in (ev.original, raw.get("published")):
                    if stamp:
                        stamp = datetime.fromisoformat(stamp) if isinstance(stamp,str) else stamp
                        if stamp.tzinfo:
                            deadlines.append(stamp + window)
                if ev.age_floor_hours is not None:
                    deadlines.append(ev.checked + window - timedelta(hours=ev.age_floor_hours))
                item["expires"] = min(deadlines).isoformat()
            rows.append(item)
    for raw in verified["signals"]:
        item = card(raw)
        if not seen.intersection(item["aliases"]):
            rows.append(dict(item, lane="signals"))
        seen.update(item["aliases"])
    counts = {k:len(verified[k]) for k in ("older","below_range","risk","suppressed","held","duplicates")}
    return dict(schema_version=1, as_of=now.isoformat(), profile_revision=strategy["profile_revision"],
                history_checked=bool(live), filters=filters, channels=strategy["channels"], rows=rows,
                coverage=[{k:s.get(k) for k in ("source","status","checked","rows")} for s in verified["coverage"]],
                counts=dict(counts, backlog=verified["backlog_count"], withheld=len(matches["withheld"])))


def project(board, applications, dismissed, now):
    """Never promote a saved decision or return a stale item as an open job."""
    rows = []
    for item in board["rows"]:
        if any(k in dismissed or k in applications for k in item["aliases"]):
            continue
        row = {k:v for k,v in item.items() if k != "aliases"}
        if row["lane"] == "feed" and (not board["history_checked"] or
                not datetime.fromisoformat(board["as_of"]) <= now < datetime.fromisoformat(row["expires"])):
            row.update(lane="review",reason="Recheck the employer page and publication date.")
        rows.append(row)
    for key, data in applications.items():
        stage = data.get("stage","")
        lane = "applications"
        if not data.get("applied"):
            if stage in ("Interested","To Apply"):
                lane = "saved"
            elif stage == "On Hold" and (data.get("notes") or "").startswith("[Application window closed"):
                lane = "outreach"
        row = {k:data.get(k) or "" for k in ("title","company","url","applied","followup")}
        rows.append(dict(row,identity=key,lane=lane,stage=stage if lane!="outreach" else "Window closed"))
    rows.sort(key=lambda x: (bool(x.get("lowered")), -(x.get("fit",{}).get("score") or 0),x.get("company") or ""))
    return dict(board,rows=rows)


def recent_events(c,tenant,pid):
    from backend.northstar.worker.supervisor import ROUTE
    events=[]
    for agent,outcome,at,attempt,slot,state,step,until,attempts,result in c.execute("""
        SELECT e.agent,e.outcome,e.recorded_at,e.attempt,t.slot,t.state,t.step,t.available,t.attempts,
            CASE WHEN e.outcome='accepted' THEN CASE e.agent
              WHEN '01' THEN 'Profile revision ' || (o.content->>'profile_revision') || ' checked'
              WHEN '02' THEN jsonb_array_length(o.content->'routes') || ' search routes planned'
              WHEN '04' THEN jsonb_array_length(o.content->'review') || ' leads for verification'
              WHEN '05' THEN jsonb_array_length(o.content->'verified') || ' verified, ' ||
                             jsonb_array_length(o.content->'review') || ' needing review'
              WHEN '06' THEN jsonb_array_length(o.content->'shortlist') || ' matched before quality checks'
              WHEN '13' THEN jsonb_array_length(o.content->'rows') || ' board records prepared'
              WHEN '15' THEN jsonb_array_length(o.content->'allowed') || ' approved at audit'
            END END
        FROM supervisor_events e JOIN supervisor_tasks t USING(tenant_id,run_id)
        LEFT JOIN agent_outputs o ON o.tenant_id=e.tenant_id AND o.run_id=e.run_id AND o.agent=e.agent
        WHERE e.tenant_id=%s AND t.profile_id=%s ORDER BY e.recorded_at DESC LIMIT 80""",(tenant,pid)):
        current=ROUTE[step]==agent and attempts==attempt
        events.append(dict(agent=agent,outcome=outcome,at=at.isoformat(),slot=slot.isoformat(),
                           attempt=attempt,active=current and state=="running",blocked=current and state=="blocked",
                           until=until.isoformat(),result=result))
    return events


def current(c, tenant, pid, now):
    """Inside the authenticated profile transaction. Pre-008 databases can still show history."""
    rev = c.execute("SELECT revision FROM profiles WHERE tenant_id=%s AND id=%s",(tenant,pid)).fetchone()[0]
    events = []
    saved = None
    status = "Worker tables unavailable"
    if c.execute("SELECT to_regclass('agent_outputs')").fetchone()[0]:
        saved = c.execute("""SELECT o.content,q.content FROM agent_outputs o JOIN supervisor_tasks t USING(tenant_id,run_id)
            LEFT JOIN agent_outputs q ON q.tenant_id=o.tenant_id AND q.run_id=o.run_id AND q.agent='15' 
            WHERE o.tenant_id=%s AND t.profile_id=%s AND o.agent='13'
            ORDER BY t.slot DESC,o.created_at DESC LIMIT 1""",(tenant,pid)).fetchone()
        events = recent_events(c,tenant,pid)
        status = "No completed board run"
    board = dict(rows=[],coverage=[],counts={},as_of=None,history_checked=False)
    if saved:
        if saved[0]["profile_revision"] == rev:
            from backend.northstar.worker.quality import apply
            board = apply(saved[0],saved[1])
            status = "History checked" if board["history_checked"] else "History unconfirmed"
        else:
            status = "Profile changed. Rerun matching."
    apps = dict(c.execute("""SELECT DISTINCT ON(identity) identity,
            jsonb_build_object('stage',payload->>'stage','company',payload->>'company',
                'title',payload->>'title','url',payload->>'url','applied',payload->>'applied',
                'followup',payload->>'followup','notes',left(payload->>'notes',26))
            FROM applications WHERE tenant_id=%s ORDER BY identity,revision DESC""",(tenant,)).fetchall())
    dismissed = {r[0] for r in c.execute("SELECT identity FROM dismissals WHERE tenant_id=%s AND profile_id=%s",
                                       (tenant,pid))}
    return dict(project(board,apps,dismissed,now), profile_key=pid.hex, events=events, status=status)


def run(conn, tenant, run_id):
    job = supervisor.claim(conn,tenant,run_id,"13")
    if not job:
        return None
    try:
        strategy,verified,matches = [supervisor.resolve(conn,tenant,job,k) for k in ("02","05","06")]
        skip,hold = verifier.refresh_history(conn,tenant,job,strategy["profile_revision"])
        output = build(strategy,verified,matches,datetime.now(timezone.utc),skip,hold)
    except (ValueError,TypeError,KeyError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except psycopg.OperationalError:
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=output)
