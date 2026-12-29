"""Read-only conversion of Northstar Applications D:H and Dismissed B:F."""
from collections import Counter
from datetime import date
from uuid import UUID
from backend.northstar.applications import identity


def convert(profile_id, as_of, applications, dismissed):
    if applications[0] != ["Stage","Applied date","Template attached","Letter attached","Listing"]:
        raise ValueError("Unexpected Applications columns")
    if dismissed[0] != ["Company","Listing","Reasons","Preference","Signals"]:
        raise ValueError("Unexpected dismissal columns")
    rows = {}
    for stage,applied,_,_,url in applications[1:]:
        if not url.startswith("https://") or not stage.strip():
            raise ValueError("Incomplete application record")
        key = identity(url)
        if key in rows:
            raise ValueError("Conflicting records need reconciliation")
        rows[key] = [stage,bool(applied)]
    reasons = Counter()
    modes = Counter()
    feedback = []
    for row in dismissed[1:]:
        company,title,reason,mode,signals = (row+[""]*5)[:5]
        if mode not in {"lower","only","hide"}:
            raise ValueError("Unknown feedback scope")
        modes[mode] += 1
        reasons.update(s.strip() for s in reason.split(",") if s.strip())
        # No stable listing ID in this export. These are review hints only.
        feedback.append(dict(company=company,title=title,reasons=reason,mode=mode,signals=signals))
    return dict(profile_id=UUID(str(profile_id)).hex,as_of=date.fromisoformat(as_of).isoformat(),
                applications=rows,unlinked_feedback=feedback,modes=dict(modes),reasons=dict(reasons))


def preview(profile,evidence,export):
    from backend.northstar.worker.profile_agent import build
    if UUID(export["profile_id"]) != UUID(evidence.profile_id):
        raise PermissionError("Mismatched workbook")
    rows=[(k,*v) for k,v in export["applications"].items()]
    result=build(profile,None,evidence,rows,None)
    result.update(workbook_as_of=export["as_of"],dismissal_counts=export["modes"],
                  dismissal_reasons=export["reasons"],source="Workbook snapshot and starter profile")
    return result

def saved_preview(profile_id, profile):
    import json
    from backend.northstar.worker.profile_agent import PRIVATE,load_evidence
    key = UUID(str(profile_id)).hex
    source = PRIVATE/(key+".history.json")
    if source.is_symlink():
        raise ValueError("Invalid workbook snapshot")
    return preview(profile,load_evidence(key),json.loads(source.read_text(encoding="utf8")))
