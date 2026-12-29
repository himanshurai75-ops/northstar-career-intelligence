"""Agent 02. Plan searches from a private Agent 01 snapshot. No network I/O."""
import re
from datetime import date
from typing import Literal
import psycopg
from pydantic import Field
from backend.northstar.account import Strict, Item, Terms, Profile
from backend.northstar.worker.profile_agent import Pay
from backend.northstar.worker import supervisor
from backend.northstar.db import tenant_transaction


class Track(Strict):
    key: Item
    functions: Terms
    domains: Terms
    evidence_terms: Terms
    titles: Terms
    employers: Terms
    review: Item


# Public vocabulary only. Employer watchlists are not evidence of vacancies.
TRACKS = (
    Track(key="Digital care delivery",
          functions=["operations","service delivery","workforce","customer success"],
          domains=["telehealth","digital health","healthtech","healthcare"],
          evidence_terms=["coach","telehealth","consultations","workforce"],
          titles=["Head of Operations","Associate Director Operations","Program Manager"],
          employers=["Apollo 24|7","MediBuddy","Practo","Tata 1mg","Eka Care"],
          review="Check ownership of service delivery, capacity and quality beyond project coordination."),
    Track(key="Regional clinic operations",
          functions=["operations","service delivery","clinical operations"],
          domains=["clinic","healthcare","wellness","diagnostics"],
          evidence_terms=["clinics","multi-site","multi-clinic","regional revenue"],
          titles=["Cluster Head","Regional Operations Manager","City Operations Manager","Area Manager"],
          employers=["Allo Health","Oliva Skin & Hair Clinic","Clove Dental","Indira IVF","2070Health"],
          review="Check number of sites, team authority, travel and responsibility for financial results."),
    Track(key="Patient and customer experience",
          functions=["customer experience","service delivery","customer success","patient experience"],
          domains=["healthcare","healthtech","hospital","clinic"],
          evidence_terms=["CSAT","customer experience","patient experience","service quality"],
          titles=["Head of Customer Experience","Patient Experience Lead","Head of Customer Support"],
          employers=["Practo","MediBuddy","Everhope Oncology","Cloudnine Hospitals","Apollo Hospitals"],
          review="Check team leadership, hospital-specific tenure and mandatory degrees."),
    Track(key="Care programme operations",
          functions=["operations","service delivery","workforce"],
          domains=["wellness","nutrition","digital health","healthcare"],
          evidence_terms=["coach","consultations","nutrition","training"],
          titles=["Senior Manager Operations","Head of Coaching","Program Director"],
          employers=["HealthifyMe","Fitelo","Traya","Fitterfly","BeatO"],
          review="Distinguish leadership of coaches from individual clinical or sales targets."),
)


def terms(values, text):
    return [v for v in values if re.search(r'(?<!\w)'+re.escape(v)+r'(?!\w)',text,re.I)]


def quoted(items):
    return "(" + " OR ".join('"'+s+'"' for s in items) + ")"


def plan(packet, tracks=TRACKS):
    if packet["schema_version"] != 1 or packet["evidence"]["country"] != "India":
        raise ValueError("Unsupported profile or geography")
    p = Profile.model_validate({**packet["preferences"],"name":"Candidate"})
    e = packet["evidence"]
    history = packet["history"]
    text = " ".join(e["achievements"] + e["career"] + p.skills)
    domains = " ".join(p.industries)
    functions = " ".join(p.functions)
    pay = Pay.model_validate(e["target_lpa"]) if e.get("target_lpa") else None
    excluded = {v.casefold() for v in e["exclusions"]}
    routes = []
    for t in tracks:
        supported = terms(t.evidence_terms,text)
        relevant = terms(t.functions,functions)
        sectors = [d for d in t.domains if d.casefold() not in excluded]
        if not (supported and relevant and terms(sectors,domains)):
            continue
        query = quoted(t.titles)+" "+quoted(sectors)+" India"
        searches = {
            "listing":query,
            "hiring_post":'site:linkedin.com/posts ("hiring" OR "join my team" OR "looking for") '+query,
            "employer":quoted(t.employers)+' '+quoted(t.titles)+' India careers',
        }
        routes.append(dict(track=t.key, evidence=supported, functions=relevant,
                           roles=t.titles, employers=t.employers, queries=searches, check=t.review))
    if not routes:
        raise ValueError("No evidence-supported search strategy")
    skip = {k for k,v in history["applications"].items() if v["suppress"]}
    skip.update(history["dismissals"])
    holds = [k for k,v in history["applications"].items() if v["stage"]=="On Hold" and k not in skip]
    for rank,route in enumerate(routes,1):
        route["priority"]=rank
    return dict(schema_version=1, profile_revision=packet["profile_revision"],
        strategy="healthcare-india-v1", routes=routes,
        filters=dict(country="India",locations=p.locations,arrangements=p.arrangements,
            target_roles=p.roles,employment=e["employment"],exclude_industries=e["exclusions"],
            salary_lpa=pay.model_dump() if pay else dict(minimum=p.min_lpa,maximum=p.max_lpa),
            include_undisclosed=p.include_undisclosed,preferred_hours=24,max_hours=72),
        controls=dict(skip=sorted(skip),hold=sorted(holds),history_checked=packet["history_checked"],
            as_of=packet.get("workbook_as_of"),review=e["limitations"],
            feedback={k:v for k,v in history["dismissals"].items() if v["mode"] in ("lower","hide")}),
        channels=["Employer careers and ATS","LinkedIn hiring posts","LinkedIn Jobs","Naukri","iimjobs","Indeed","Gmail alerts"])


class Observation(Strict):
    # Downstream agents must supply checked facts. No inferred date or qualification.
    identity: Item
    state: Literal["closed","open","unconfirmed","hiring_signal"]
    country: str = ""
    industry: str = ""
    age_hours: float | None = Field(default=None,ge=0,allow_inf_nan=False)
    minimum_lpa: float | None = Field(default=None,gt=0,allow_inf_nan=False)
    maximum_lpa: float | None = Field(default=None,gt=0,allow_inf_nan=False)
    scope: Literal["leadership","single_site","unclear"]="unclear"
    unmet_requirements: Terms = []
    unknown_requirements: Terms = []


def triage(strategy, obs):
    """Triage discovery evidence. This never authorises applying or messaging."""
    f,c = strategy["filters"],strategy["controls"]
    if obs.identity in c["skip"]:
        return "suppress",["Previous application or dismissal"]
    if obs.identity in c["hold"]:
        return "hold",["Existing on-hold decision"]
    if obs.state=="closed":
        return "closed",["Listing unavailable"]
    if obs.country and obs.country.casefold()!=f["country"].casefold():
        return "exclude",["Outside target country"]
    if obs.industry and obs.industry.casefold() in {s.casefold() for s in f["exclude_industries"]}:
        return "exclude",["Excluded industry"]
    if obs.unmet_requirements:
        return "exclude",obs.unmet_requirements
    if obs.age_hours is not None and obs.age_hours>f["max_hours"]:
        return "older",["Outside discovery window"]
    if obs.state=="hiring_signal":
        return "signal",["Verify the vacancy separately"]
    issues=list(obs.unknown_requirements)
    if obs.state!="open":
        issues.append("Verify the application window")
    if not obs.country:
        issues.append("Verify India eligibility")
    if not obs.industry:
        issues.append("Verify industry")
    if obs.scope!="leadership":
        issues.append("Confirm leadership scope")
    if obs.age_hours is None:
        issues.append("Verify publication time")
    if not c["history_checked"]:
        issues.append("Reconcile live history")
    salary=f["salary_lpa"]
    if obs.minimum_lpa is None and obs.maximum_lpa is not None:
        issues.append("Only a salary ceiling is available")
    elif obs.minimum_lpa is None:
        if not f["include_undisclosed"]:
            issues.append("Pay undisclosed")
    elif "priority" in salary:
        band=Pay.model_validate(salary).band(obs.minimum_lpa,obs.maximum_lpa)
        if band in ("outside","overlaps_priority"):
            issues.append("Check salary range")
        elif band=="priority" and not issues:
            return "priority",["Within preferred salary band"]
    elif salary["maximum"] and (obs.minimum_lpa>salary["maximum"] or
                               (obs.maximum_lpa or obs.minimum_lpa)<salary["minimum"]):
        issues.append("Check salary range")
    if issues:
        return "review",issues
    return "eligible",["Pay undisclosed" if obs.minimum_lpa is None else "Within search range"]


def run(conn,tenant,run_id):
    job=supervisor.claim(conn,tenant,run_id,"02")
    if not job:
        return None
    try:
        packet=supervisor.resolve(conn,tenant,job,"01")
        if not packet["history_checked"]:
            raise ValueError("Preview cannot advance live queue")
        with tenant_transaction(conn,tenant,snapshot=True):
            row=conn.execute("""SELECT p.revision FROM profiles p JOIN accounts a
                ON a.tenant_id=p.tenant_id AND a.profile_id=p.id
                WHERE p.tenant_id=%s AND p.id=%s AND a.enabled AND a.role='candidate'""",
                (tenant,job["profile_id"])).fetchone()
            if not row or row[0]!=packet["profile_revision"]:
                raise ValueError("Refresh the candidate profile")
        output=plan(packet)
    except (ValueError,KeyError,TypeError):
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="invalid")
    except psycopg.OperationalError:
        return supervisor.finish(conn,tenant,run_id,job["token"],failure="transient")
    return supervisor.finish(conn,tenant,run_id,job["token"],output=output)
