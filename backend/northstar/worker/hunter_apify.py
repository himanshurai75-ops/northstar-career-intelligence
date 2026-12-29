"""Agent 04 Apify source. Reuse the existing single Windows scheduler and ledger."""
from collections import Counter
from datetime import datetime, timezone
from uuid import UUID

from backend.northstar import apify_search as apify
from backend.northstar.applications import identity
from backend.northstar.worker import supervisor


def collect_cached(folder, strategy, now):
    """Unverified discovery data. Stored timestamps may be alert receipt times."""
    controls=strategy["controls"]
    skip=set(controls["skip"])
    hold=set(controls["hold"])
    counts=Counter()
    leads={}
    for item in apify.read(folder/"leads.json").values():
        url=item.get("url","")
        if not isinstance(url,str) or not url.startswith("https://"):
            counts["invalid"]+=1
            continue
        try:
            key=identity(url)
        except ValueError:
            counts["invalid"]+=1
            continue
        if key in skip or key in hold:
            counts["suppressed" if key in skip else "held"]+=1
            continue
        if key in leads:
            counts["duplicate"]+=1
            continue
        raw=item.get("published") or item.get("posted")
        try:
            stamp=datetime.fromisoformat(raw)
            hours=(now-stamp).total_seconds()/3600
        except (ValueError,TypeError):
            hours=None
        if hours is not None and hours>strategy["filters"]["max_hours"]:
            counts["older"]+=1
            continue
        bucket="unknown" if hours is None or hours<0 else "recent_timestamp"
        counts[bucket]+=1
        leads[key]=dict(identity=key,source=item.get("source"),url=url,
                        title=item.get("title"),location=item.get("location"),
                        company=item.get("company"),kind=item.get("kind"),
                        timestamp=raw,captured=item.get("captured"),bucket=bucket,
                        description=item.get("description") or item.get("post_text",""),
                        closed=item.get("active") is False, verified=False)
    return dict(provider="Apify",counts=dict(counts),candidates=list(leads.values()),
                history_checked=controls["history_checked"])


def collect(conn,tenant,job):
    """Only an active Agent 04 lease can request a due scan. Never force a slot."""
    if job["agent"]!="04":
        raise ValueError("Expected a Hunter claim")
    strategy=supervisor.resolve(conn,tenant,job,"02")
    if not strategy["controls"]["history_checked"]:
        raise ValueError("Preview cannot request scans")
    folder=apify.BASE/UUID(job["profile_id"]).hex
    if folder.is_symlink() or (folder/"scheduled.private").is_symlink():
        raise ValueError("Unexpected source path")
    if not (folder/"scheduled.private").is_file():
        return dict(provider="Apify",status="disconnected",candidates=[])
    try:
        apify.tick(folder)
        status=apify.summary(folder)
        result=collect_cached(folder,strategy,datetime.now(timezone.utc))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return dict(provider="Apify",status="unavailable",candidates=[])
    result["status"]=status.get("message") or "No confirmed scan"
    result["account_snapshot"]={k:status.get(k) for k in
        ("checked","reset","used","reserved","ceiling","next")}
    return result
