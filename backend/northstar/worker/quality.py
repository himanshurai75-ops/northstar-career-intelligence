"""Agent 15. Independent publication checks and explicit candidate preferences."""
from collections import Counter
from datetime import datetime, timezone
import re

import psycopg

from backend.northstar.db import tenant_transaction
from backend.northstar.worker import analyst, board_manager, supervisor, verifier


def normalize(value):
    return " ".join(re.findall(r"\w+", (value or "").casefold()))


def preference(row, rules):
    fields = {k: normalize(row.get(k)) for k in ("title","company","location","industry","description")}
    result = None
    for rule in rules:
        traits = rule.get("traits") or {}
        if not traits or rule["mode"] not in ("hide","lower"):
            continue
        def matches(k, value):
            term = normalize(value)
            if not term:
                return False
            if k == "phrase":
                return any(f" {term} " in f" {field} " for field in fields.values())
            return fields.get(k) == term
        if all(matches(k,v) for k,v in traits.items()):
            if rule["mode"] == "hide":
                return "hide"
            result = "lower"
    return result


def audit(board, expected, evidence, rules, previous, now):
    indexed = {r["identity"]: r for r in expected["rows"] if r["lane"] == "feed"}
    raw = {r["identity"]:r for r in evidence["verified"] + evidence["review"]}
    allowed, hidden, lowered, rejected = [], [], [], []
    seen = set()
    for row in board["rows"]:
        key = row["identity"]
        if row["lane"] not in ("feed","review"):
            continue
        mode = preference(raw.get(key,row), rules)
        if mode == "hide":
            hidden.append(key)
        elif mode == "lower":
            lowered.append(key)
        elif row["lane"] == "feed":
            aliases = set(row["aliases"])
            if (row == indexed.get(key) and not aliases & seen and board["history_checked"]
                    and datetime.fromisoformat(board["as_of"]) <= now < datetime.fromisoformat(row["expires"])):
                allowed.append(key)
            else:
                rejected.append(key)
        seen.update(row["aliases"])
    # A repeated identity invalidates even the first copy.
    ids = Counter(r["identity"] for r in board["rows"])
    for key in list(allowed):
        if ids[key] > 1:
            allowed.remove(key)
            rejected.append(key)
    sources = board["coverage"]
    failed = sorted({s["source"] for s in sources if s["status"] in
                     ("failed","error","blocked","unavailable","disconnected","timeout")})
    cached = sum(s["status"] in ("cached","cache only") for s in sources)
    feedback = Counter(reason for rule in rules for reason in set(rule.get("reasons") or []))
    metrics = {"Approved at audit":len(allowed), "Failed publication checks":len(set(rejected)),
               "Hidden by preference":len(hidden), "Lower priority":len(lowered),
               "Cached source checks":cached, "Source failures":len(failed),
               "Verification backlog":board["counts"]["backlog"]}
    repeated = sorted(set(failed).intersection(previous.get("failed",[])))
    if previous:
        metrics["Backlog change"] = metrics["Verification backlog"] - previous["metrics"]["Verification backlog"]
    return dict(schema_version=1, as_of=now.isoformat(), allowed=allowed, hidden=hidden,
                lowered=lowered, rejected=sorted(set(rejected)), metrics=metrics, failed=failed,
                recurring=repeated, feedback=dict(feedback.most_common()))


def apply(board, report):
    result = []
    for item in board["rows"]:
        row = item.copy()
        key = row["identity"]
        if report and key in report["hidden"] and row["lane"] in ("feed","review"):
            continue
        if report and key in report["lowered"] and row["lane"] in ("feed","review"):
            row.update(lane="review",lowered=True,reason="Lower priority from saved feedback. "+row["reason"])
        elif row["lane"] == "feed" and (not report or key not in report["allowed"]):
            row.update(lane="review",reason="Quality check pending." if not report else "Recheck eligibility or freshness.")
        result.append(row)
    summary = {k:report[k] for k in ("metrics","feedback","failed","recurring","as_of")} if report else None
    return dict(board,rows=result,quality=summary)


def run(conn, tenant, run_id):
    job = supervisor.claim(conn,tenant,run_id,"15")
    if not job:
        return None
    try:
        profile,strategy,evidence,board = [supervisor.resolve(conn,tenant,job,k) for k in ("01","02","05","13")]
        skip,hold = verifier.refresh_history(conn,tenant,job,strategy["profile_revision"])
        with tenant_transaction(conn,tenant,snapshot=True):
            rules = [x[0] for x in conn.execute("""SELECT payload FROM dismissals
                WHERE tenant_id=%s AND profile_id=%s""",(tenant,job["profile_id"]))]
            prior = conn.execute("""SELECT o.content FROM agent_outputs o
                JOIN supervisor_tasks t USING(tenant_id,run_id)
                WHERE t.tenant_id=%s AND t.profile_id=%s AND o.agent='15'
                AND t.slot < (SELECT slot FROM supervisor_tasks WHERE tenant_id=%s AND run_id=%s)
                ORDER BY t.slot DESC LIMIT 1""",(tenant,job["profile_id"],tenant,run_id)).fetchone()
        now = datetime.now(timezone.utc)
        fresh = analyst.rank(evidence,profile,strategy,now,skip,hold)
        expected = board_manager.build(strategy,evidence,fresh,now,skip,hold)
        report = audit(board,expected,evidence,rules,prior[0] if prior else {},now)
    except (ValueError,KeyError,TypeError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except psycopg.OperationalError:
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=report)
