"""Northstar optional agents. Private, on demand, never send or submit."""
from datetime import date, datetime, timedelta, timezone
import re
from urllib.parse import urlencode

IST = timezone(timedelta(hours=5, minutes=30))
FINAL = {"Withdrawn", "Rejected", "Offer"}
TOPICS = {
    "implementation": ("implementation|migration|onboarding|project|rollout",
        "Where do customers lose time between signing and going live?",
        "days from handover to first successful use", "activation within 30 days",
        "one onboarding team", "an owner and a due date for each handoff"),
    "clinics": ("clinic|regional|multi.site|centre|city head",
        "Why do some locations complete fewer visits with the same appointment capacity?",
        "completed visits per staffed hour", "repeat visits",
        "two comparable locations", "a daily check of cancellations and available slots"),
    "service": ("customer|support|success|service|experience",
        "Which contacts turn into repeat requests and why?",
        "first contact resolution", "customer satisfaction",
        "one service queue", "a named owner for repeat escalations"),
    "operations": ("operations|capacity|workforce|process|delivery",
        "Where does demand exceed staffed capacity during the day?",
        "completion rate", "wait time at the 90th percentile",
        "one team during peak demand", "staffing aligned to hourly arrivals"),
}


def topic(title, jd):
    for text in (title, jd):
        for key, spec in TOPICS.items():
            if re.search(spec[0], text, re.I):
                return key, spec
    return "operations", TOPICS["operations"]


def rank_evidence(evidence, role, jd):
    words = set(re.findall(r"[a-z]{4,}", (role+" "+jd).lower()))
    area, spec = topic(role,jd)
    def relevance(line):
        score = len(words.intersection(re.findall(r"[a-z]{4,}", line.lower())))
        cues = dict(implementation="migration|rollout",clinics="clinic",
                    service="csat|customer",operations="team|utilisation")
        return score + 5*bool(re.search(cues[area],line,re.I))
    return sorted(evidence["achievements"],key=relevance,reverse=True)


def branding(evidence, today):
    facts = evidence["achievements"]
    first = facts[today.toordinal() % len(facts)]
    return {"Headline":" | ".join(evidence["goals"][:2]),
            "LinkedIn draft": f"{first}\n\nOne question I ask when reviewing a result like this is what changed for the customer. "
            "I would pair an output measure with one measure of service quality and review both with the frontline team every week."
            "\n\nWhich two measures do you look at together before scaling a team?"}


def research(row, jd, spec):
    facts = [s.strip()[:280] for s in re.split(r"(?<=[.!?])\s+|\n+",jd)
             if re.search(r"report[s ]|responsib|manage|lead |deliver|own |customer|launch",s,re.I)]
    return {"Source":row["url"],"Role evidence":"\n".join(facts[:3]) or "Full JD unavailable. Confirm responsibilities.",
            "Questions for the employer":spec[1]+"\nWhat is the reporting line and decision authority? Why is this position open?"}


def tailor(name, evidence, title, company, achievements, spec):
    resume = "\n".join([name, "Target role | "+title+" at "+company,
        "SELECTED RESULTS", *["- "+x for x in achievements[:4]],
        "EXPERIENCE", *evidence["career"], "EDUCATION", *evidence["education"],
        "TOOLS", ", ".join(evidence["tools"])])
    letter = (f"Dear {company} hiring team,\n\nI am interested in the {title} role. "
              f"{achievements[0]}\n\nI would start with a practical question. {spec[1]} "
              f"I would work with {spec[4]} to test {spec[5]}, then compare {spec[2]} and {spec[3]} before expanding."
              f"\n\nI would welcome a conversation about the priorities for the first quarter.\n\nRegards,\n{name}")
    return {"Resume":resume,"Cover letter":letter}


def network(name, row, fact):
    company,title = row["company"],row["title"]
    intro = ("I saw that applications have closed for" if row["lane"]=="outreach" else
             "I recently applied for" if row["lane"]=="applications" and (row.get("applied") or row.get("stage")=="Applied")
             else "I am interested in")
    question = ("Could you point me to the team handling similar openings?" if row["lane"]=="outreach"
                else "Could I share a short first-quarter plan with the hiring manager?")
    return {"Find the hiring team":"https://www.linkedin.com/search/results/people/?"+
            urlencode({"keywords":company+" talent acquisition"}),
            "Message draft":f"Hello, {intro} the {title} role at {company}. {fact} {question}\n\n{name}",
            "Referral draft":f"Would you be comfortable introducing me to the team responsible for {title} at {company}? {fact}"}


def win(company, title, spec, fact):
    _,question,metric,guard,team,change = spec
    return {"01 | "+company:title+"\nA proposed first quarter. Validate assumptions with the team.",
            "02 | Relevant experience":fact,
            "03 | Demand and completion":question+" Compare arrivals, completed cases and unresolved demand by week.",
            "04 | Days 1 to 30":f"Map handoffs with {team}. Establish the baseline for {metric} and {guard}.",
            "05 | Days 31 to 60":f"Pilot {change}. Automate exception reporting and review missed cases weekly.",
            "06 | Days 61 to 90":f"Compare {metric} with the baseline. Expand only if {guard} holds up. Agree costs and ownership before rollout."}


def coach(spec, fact, answer):
    result = {"Mock interview":spec[1]+"\nWhat did you personally change? Which metric convinced you it worked?",
              "Evidence to consider":fact}
    if answer.strip():
        tests = [(r"\bI\b","Distinguish your own decisions from team activity."),
                 (r"\d","Add a measured result you can substantiate."),
                 (r"\b(from|before|baseline|initially)\b","Give the starting point."),
                 (r"\b(because|instead|trade.off|risk)\b","Explain a trade-off or why you chose the approach.")]
        gaps = [msg for regex,msg in tests if not re.search(regex,answer,re.I)]
        result["Answer feedback"]="\n".join(gaps) or "Structure covered. Verify the figures and be ready to explain causality."
    return result


def salary(evidence, fixed, variable):
    band=evidence.get("target_lpa")
    result={"Discussion draft":"Could you share the approved fixed range, variable payout history, benefits and decision scope for this role?"}
    if not band:
        return result
    result["Private target"]=f"INR {band['minimum']} to {band['maximum']} LPA. Priority from {band['priority']} LPA."
    if fixed is not None:
        if not 0 < fixed <= 10000 or not 0 <= variable <= 10000:
            raise ValueError("Invalid compensation")
        result["Offer comparison"]=f"Fixed {fixed:g} LPA. At full variable payout {fixed+variable:g} LPA. " + (
            "Fixed below minimum." if fixed<band["minimum"] else
            "Fixed below priority." if fixed<band["priority"] else "Fixed meets priority.")
        if fixed<band["priority"]:
            result["Discussion draft"]=f"Thank you for the offer. Given the scope, could we explore INR {band['priority']} LPA in fixed compensation and review the variable terms separately?"
    return result


def track(row,today):
    stage=row.get("stage") or row["lane"]
    result={"Recorded stage":stage}
    if stage in FINAL:
        result["Next step"]="Review offer terms." if stage=="Offer" else "Closed. No follow-up."
    elif row["lane"]=="outreach":
        result["Next step"]="Closed listing. Consider related roles only."
    elif row.get("followup"):
        try:
            due=date.fromisoformat(row["followup"])
            result["Next step"]=("Follow-up due " if due<=today else "Follow-up planned ")+str(due)
        except ValueError:
            result["Next step"]="Check the saved follow-up date."
    elif stage=="On Hold":
        result["Next step"]="Wait for a status change."
    elif row["lane"]=="applications":
        result["Next step"]="Check for a reply or questionnaire before arranging follow-up."
    else:
        result["Next step"]="Confirm current eligibility and application status before proceeding."
    return result


def prepare(name,evidence,row=None,jd="",answer="",fixed=None,variable=0,today=None):
    today=today or datetime.now(IST).date()
    if row is None:
        return {"03 Personal Branding":branding(evidence,today)}
    result={"14 Application Tracker":track(row,today)}
    title,company=row["title"],row["company"]
    _,spec=topic(title,jd)
    result["07 Company Researcher"]=research(row,jd,spec)
    stage=row.get("stage")
    if row["lane"] in ("review","signals","saved") or stage in ("Rejected","Withdrawn","On Hold"):
        return result
    facts=rank_evidence(evidence,title,jd)
    if row["lane"]=="outreach":
        result["09 Networker"]=network(name,row,facts[0])
        return result
    if row["lane"]=="feed" and len(jd.strip())>=250:
        result["08 Resume Tailor"]=tailor(name,evidence,title,company,facts,spec)
    if row["lane"]=="feed" or stage=="Applied":
        result["09 Networker"]=network(name,row,facts[0])
    if (row.get("fit",{}).get("score") or 0)>=90 or stage in ("Interview","Final Round"):
        result["10 WIN Strategist"]=win(company,title,spec,facts[0])
    result["11 Interview Coach"]=coach(spec,facts[0],answer)
    result["12 Salary Negotiator"]=salary(evidence,fixed,variable)
    return result
