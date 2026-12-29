"""Agent 06. Explainable review of candidate fit, downstream of verification."""
from datetime import datetime, timezone
import json
import re

import psycopg

from backend.northstar.applications import identity
from backend.northstar.worker import supervisor, verifier

WEIGHTS = dict(function=25, sector=20, scope=15, skills=15, experience=10,
               pay=5, location=5, growth=5)

# Paired terms connect work in the JD to evidence, not to a desired title.
CAPABILITIES = {
    "customer service": (r"customer|client|patient experience|escalation",r"customer experience|csat|service delivery"),
    "team development": (r"coach(?:ing|es)?|mentor|training|team leadership|developing a team",r"training|team building|coach team"),
    "process design": (r"\bsops?\b|process(?:es)?|standard operating|workflow",r"\bsops?\b|operational excellence|process design"),
    "analytics": (r"metrics|performance|analytics|reporting|dashboard|kpi",r"tableau|mixpanel|metabase|workforce"),
    "capacity planning": (r"capacity|workforce|rostering|scheduling",r"workforce|capacity"),
    "implementation": (r"onboarding|implementation|rollout|go.live|installation",r"migration|rollout|transformation"),
    "commercial operations": (r"renewals?|revenue|business development|key accounts?|sales",r"revenue|sales manager|relationship manager"),
    "clinical delivery": (r"clinical operations|clinical delivery|health coach|telehealth|patient care",r"telehealth|clinics|consultations"),
}

# A review trigger never certifies an applicant's specialist tenure.
SPECIALTIES = [
    (r"market access", "US market access operations", r"u\.?s\.? market access"),
    (r"central(?:ized|ised)? monitoring|clinical trial monitoring", "Clinical-trial monitoring and degree requirements", r"clinical trial monitoring|centralized monitoring"),
    (r"social sector|social work", "Social work qualification and social-sector tenure", r"social work|social sector"),
    (r"us healthcare rcm|revenue cycle management", "US healthcare revenue cycle operations", r"revenue cycle management"),
    (r"ownership of b2b accounts|direct b2b account ownership", "Direct ownership of B2B accounts", r"b2b account ownership|owned b2b accounts"),
    (r"p\s*&\s*l ownership|own the p\s*&\s*l", "Direct P&L ownership", r"owned (?:the )?p\s*&\s*l"),
]


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def assess(row, profile, filters):
    pref, evidence = profile["preferences"], profile["evidence"]
    facts = " ".join(value for k in ("career","achievements","education","tools") for value in evidence[k])
    candidate = facts + " " + " ".join(pref["skills"])
    title, jd = row["title"], row.get("description") or ""
    check = row.get("check") or {}
    body = " ".join((title, jd, check.get("note","")))
    risks, missing, dims = [], [], {}
    def part(name, points, why):
        dims[name] = dict(points=points, weight=WEIGHTS[name], reason=why)

    for trigger,label,proof in SPECIALTIES:
        if has(trigger,body) and not has(proof,facts):
            missing.append(label)
    specialist = any(has(pattern,title+" "+jd) for pattern,_,_ in SPECIALTIES[:4])
    direct = ((has(r"customer|client success|patient experience",title) and
               has(r"customer|csat",candidate)) or
              (has(r"operations|service delivery|care delivery",title) and
               has(r"operations|service delivery",candidate)))
    implementation = has(r"implementation manager|saas implementation|direct ownership of b2b accounts",body)
    if specialist:
        part("function",8 if missing else 19,"Specialised delivery remit")
    elif direct:
        part("function",20 if implementation else 25,
             "Implementation or B2B ownership is a distinct part of the remit" if implementation else "Direct operations or service delivery overlap")
    else:
        part("function",12 if has(r"program|implementation|operations|customer",title) else 3,"Adjacent duties only")

    if has(r"night shift|8:00 pm|us/pst|us hours|overnight shift|pm.{0,12}am ist",body) and has(r"on.site|in.office",body+" "+str(row.get("location",""))):
        risks.append("Verify availability for on-site night shifts")
    sector_text=body+" "+str(row.get("industry",""))
    if has(r"life insurance",sector_text):
        part("sector",12 if has("life insurance",facts) else 4,"Insurance is outside the primary target")
    elif has(r"wellness|fitness",sector_text) and has(r"saas",sector_text):
        part("sector",13,"Software serving wellness businesses")
    elif has(r"healthcare|health tech|healthtech|telehealth|clinical|hospital|medical|patient|oncology|cancer|pharma|market access",sector_text):
        part("sector",16 if specialist else 20,"Health sector, specialised setting" if specialist else "Healthcare or digital care")
    else:
        part("sector",None,"Employer sector unconfirmed")

    senior = has(r"\b(head|director|chief|vp|avp|senior manager|general manager)\b",title)
    team = has(r"direct reports|team of|managing large teams|people manag|lead(?:ing)? (?:a |the )?(?:multidisciplinary |cross.functional )?teams?|team leadership",jd)
    if has(r"50\+ team members preferred",jd) and not has(r"\b(?:[5-9]\d|\d{3})[- ]member",facts):
        risks.append("50+ team preferred. Explain actual direct and indirect team sizes")
    if not senior:
        risks.append("Confirm decision authority, reporting span and grade")
    part("scope",15 if senior and team else 11 if senior or team else 5,
         "Leadership scope in JD" if team else "Team ownership unclear")
    hits=[k for k,(job,proof) in CAPABILITIES.items() if has(job,jd) and has(proof,candidate)]
    part("skills",min(15,3*len(hits)) if jd else None,", ".join(hits) or "No skill overlap documented")

    tenure=re.search(r"\b(\d{1,2})\s*(?:(?:-|–|to)\s*(\d{1,2}))?\s*(\+)?\s*(?:years|yrs)\b",jd,re.I)
    if tenure:
        low,high=int(tenure[1]),int(tenure[2] or tenure[1])
        if high<low or low>pref["years"]:
            missing.append("Required years exceed or conflict with documented experience")
        mismatch=bool(tenure[2] and not tenure[3] and high+5<pref["years"])
        if mismatch:
            risks.append("Advertised experience suggests a possible seniority mismatch")
        part("experience",2 if missing else 7 if mismatch or not senior else 10,
             tenure[0]+" advertised. Total career length cannot establish specialist tenure.")
    else:
        part("experience",None,"No comparable tenure found")
    pay=filters["salary_lpa"]
    # A single upper bound can rule a role out, but cannot establish a pay match.
    ceiling=check.get("monthly_max")
    salary=re.search(r"(?<![\d.,])(\d{1,3}(?:\.\d+)?)\s*(?:(?:to|[-–])\s*(\d{1,3}(?:\.\d+)?))?\s*(?:LPA|lakhs? per annum)\b",jd,re.I)
    below=bool(ceiling and ceiling*12<100000*pay["minimum"])
    if salary:
        lo,hi=float(salary[1]),float(salary[2] or salary[1])
        if hi<lo:
            raise ValueError("Invalid salary range")
        below=below or hi<pay["minimum"]
    if below or row.get("budget_concern"):
        part("pay",0,"Pay or budget concern")
        risks.append("Confirm a viable compensation band before proceeding")
    elif salary:
        part("pay",5 if lo>=pay.get("priority",pay["minimum"]) and lo<=pay["maximum"] else 3,salary[0])
    else:
        part("pay",None,"Pay not established")
        risks.append("Check compensation")
    loc=(row.get("location") or "").casefold().replace("bangalore","bengaluru")
    local=any(city.casefold() in loc for city in filters["locations"])
    part("location",5 if local else 2 if loc and loc!="india" else None,loc or "Location unknown")
    if has(r"night shift|8:00 pm|us/pst|us hours|overnight shift|pm.{0,12}am ist",body) and not any("night shift" in x for x in risks):
        risks.append("Check overnight work and transport")
    if has(r"travel to customer|travel regularly",jd):
        risks.append("Check relocation and customer-site travel")
    growth=has(r"reports to:? (the )?ceo|founder.s office|work directly with founders|p&l|build and scale|launch new",body)
    part("growth",5 if growth else None,"Executive exposure or build mandate" if growth else "Progression unconfirmed")
    covered=sum(v["weight"] for v in dims.values() if v["points"] is not None)
    score=round(100*sum(v["points"] or 0 for v in dims.values())/covered) if len(jd.strip())>=250 else None
    confidence="limited" if score is None or covered<70 else "high" if check.get("jd_seen") and covered>=95 and not missing else "moderate"
    if specialist and missing:
        confidence="limited"
    if has(r"mandatory|required|must have|licen[cs]e",jd):
        risks.append("Cross-check mandatory JD clauses before applying")
    action=("Obtain full JD" if score is None else "Resolve budget" if below or row.get("budget_concern")
            else "Check required evidence" if missing else "Check seniority and constraints" if risks else "Consider for shortlist")
    return dict(score=score,coverage=covered,confidence=confidence,dimensions=dims,
                specialist_checks=missing,questions=risks,action=action,
                preparation=hits[:3],budget_hold=bool(below or row.get("budget_concern")))


def rank(data,profile,strategy,now,skip=(),hold=()):
    if profile["profile_revision"]!=strategy["profile_revision"]:
        raise ValueError("Profile revision mismatch")
    controls=strategy["controls"]
    live=all(x["history_checked"] and not x.get("preview_only") for x in (profile,controls,data))
    blocked=set(skip)|set(hold)|set(controls["skip"])|set(controls["hold"])
    results={"shortlist":[],"review":[],"withheld":[]}
    for group in ("verified","review"):
        for row in data[group]:
            check=row.get("check") or {}
            keys={row["identity"],identity(row["url"])}
            keys.update(identity(s["url"]) for s in row.get("sources",[]) if s.get("url"))
            if check.get("employer_url"):
                keys.add(identity(check["employer_url"]))
            if blocked & keys:
                results["withheld"].append(row["identity"])
                continue
            blocked.update(keys)
            fit=assess(row,profile,strategy["filters"])
            status="review"
            if live and group=="verified" and row["verified"] and check:
                ev=verifier.Check.model_validate_json(json.dumps(check))
                if identity(ev.source)==identity(row["url"]):
                    status,_=verifier.decide(row,ev,strategy["filters"],now)
            if status in ("closed","older","risk","below_range"):
                results["withheld"].append(row["identity"])
                continue
            caution=any("overnight" in q or "night shift" in q for q in fit["questions"])
            if not strategy["filters"].get("include_undisclosed",True) and fit["dimensions"]["pay"]["points"] is None:
                caution=True
            if any(q.startswith("Cross-check mandatory") for q in fit["questions"]):
                caution=True
            if row.get("check_sector"):
                caution=True
            ready=(not caution and status=="verified" and not fit["specialist_checks"] and not fit["budget_hold"]
                   and (fit["score"] or 0)>=80 and fit["coverage"]>=75)
            result=dict(identity=row["identity"],title=row["title"],company=check.get("company") or row.get("company"),
                        url=check.get("employer_url") or row["url"],vacancy=status,fit=fit,
                        verification=row.get("verification",""),checked=check.get("checked"),
                        location=row.get("location",""),published=row.get("published"))
            results["shortlist" if ready else "review"].append(result)
    for group in ("shortlist","review"):
        results[group].sort(key=lambda r: (r["fit"]["budget_hold"],-(r["fit"]["score"] or 0),r["identity"]))
    return dict(schema_version=1,as_of=now.isoformat(),history_checked=live,weights=WEIGHTS,**results)


def run(conn,tenant,run_id):
    job=supervisor.claim(conn,tenant,run_id,"06")
    if not job:
        return None
    try:
        profile,strategy,data=[supervisor.resolve(conn,tenant,job,k) for k in ("01","02","05")]
        skip,hold=verifier.refresh_history(conn,tenant,job,strategy["profile_revision"])
        output=rank(data,profile,strategy,datetime.now(timezone.utc),skip,hold)
    except (ValueError,TypeError,KeyError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except psycopg.OperationalError:
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=output)
