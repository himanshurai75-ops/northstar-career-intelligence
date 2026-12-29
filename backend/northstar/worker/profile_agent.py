"""Agent 01. Candidate facts, search preferences and prior decisions."""
from datetime import date
from pathlib import Path
from uuid import UUID
from pydantic import model_validator
import psycopg
from backend.northstar.account import Profile, Strict, Terms, Item
from backend.northstar.db import tenant_transaction
from backend.northstar.worker import supervisor


class Pay(Strict):
    minimum: int
    priority: int
    maximum: int

    @model_validator(mode="after")
    def ordered(self):
        if not 0 < self.minimum <= self.priority <= self.maximum <= 10000:
            raise ValueError("Invalid salary preferences")
        return self

    def band(self, low=None, high=None):
        """A single number is a fixed salary. A range that spans priority needs review."""
        if low is None:
            return "undisclosed"
        high = low if high is None else high
        if high < low or low <= 0:
            raise ValueError("Invalid posted range")
        if high < self.minimum or low > self.maximum:
            return "outside"
        if low >= self.priority:
            return "priority"
        return "overlaps_priority" if high >= self.priority else "eligible"


class Evidence(Strict):
    # An explicitly selected supplement. Never discover another user's file by name.
    profile_id: str
    subject: Item
    sources: Terms
    experience_floor: int
    employment: Terms
    exclusions: Terms
    achievements: Terms
    career: Terms
    education: Terms
    tools: Terms
    goals: Terms
    limitations: Terms
    pending: Terms
    country: Item
    employment_ends: dict[str,str] = {}
    target_lpa: Pay | None = None

    @model_validator(mode="after")
    def valid_dates(self):
        for value in self.employment_ends.values():
            date.fromisoformat(value)
        UUID(self.profile_id)
        return self


PRIVATE = Path(__file__).resolve().parents[3] / ".local" / "profile-intelligence"


def load_evidence(profile_id):
    path = PRIVATE / (UUID(str(profile_id)).hex + ".json")
    if path.is_symlink() or not path.is_file():
        raise ValueError("Profile evidence unavailable")
    ev = Evidence.model_validate_json(path.read_bytes())
    if UUID(ev.profile_id) != UUID(str(profile_id)):
        raise PermissionError("Profile mismatch")
    return ev


def build(profile, revision, evidence, applications, dismissals):
    """None means history is unavailable. An empty list means checked and empty."""
    if profile.name.casefold() != evidence.subject.casefold():
        raise PermissionError("Candidate mismatch")
    if not evidence.sources or not evidence.achievements or not profile.roles or not profile.functions:
        raise ValueError("Missing profile evidence or targets")
    if not 0 <= evidence.experience_floor <= 90:
        raise ValueError("Invalid experience floor")
    preferences = profile.model_dump(exclude={"name"})
    notes = list(evidence.pending)
    if evidence.target_lpa:
        pay = evidence.target_lpa
        preferences.update(min_lpa=pay.minimum, max_lpa=pay.maximum)
    if profile.years < evidence.experience_floor:
        preferences["years"] = evidence.experience_floor
        notes.append("Saved experience is below the resume minimum. Used the resume floor for this run.")
    history = {"applications": {}, "dismissals": {}}
    for key,stage,dated in applications or []:
        history["applications"][key] = {
            "stage":stage, "suppress": bool(dated) or stage in {
                "Applied","Screening","Interview","Final Round","Offer","Rejected","Withdrawn","Already Applied"}}
    for key,mode,reasons,traits in dismissals or []:
        history["dismissals"][key] = {"mode":mode, "reasons":reasons, "traits":traits}
    return dict(schema_version=1, profile_revision=revision, preferences=preferences,
                evidence=evidence.model_dump(exclude={"profile_id","subject","pending"}),
                review=notes, history=history,
                history_checked=applications is not None and dismissals is not None)


def snapshot(conn, tenant, job, evidence):
    profile_id = UUID(job["profile_id"])
    if UUID(evidence.profile_id) != profile_id:
        raise PermissionError("Wrong evidence owner")
    with tenant_transaction(conn,tenant,snapshot=True):
        row = conn.execute("""SELECT p.display_name,p.preferences,p.revision FROM profiles p
            JOIN accounts a USING(tenant_id)
            WHERE p.tenant_id=%s AND p.id=%s AND a.profile_id=p.id AND a.enabled AND a.role='candidate'""",
            (tenant,profile_id)).fetchone()
        if not row:
            raise PermissionError("No enabled account")
        profile = Profile.model_validate(dict(row[1],name=row[0]))
        apps = conn.execute("""SELECT DISTINCT ON(identity) identity,payload->>'stage',
            coalesce(payload->>'applied','')<>'' FROM applications
            WHERE tenant_id=%s ORDER BY identity,revision DESC""",(tenant,)).fetchall()
        dismissed = conn.execute("""SELECT identity,payload->>'mode',payload->'reasons',payload->'traits'
            FROM dismissals WHERE tenant_id=%s AND profile_id=%s""",(tenant,profile_id)).fetchall()
    return build(profile,row[2],evidence,apps,dismissed)


def run(conn,tenant,run_id,evidence=None):
    job = supervisor.claim(conn,tenant,run_id,"01")
    if not job:
        return None
    try:
        if evidence is None:
            evidence = load_evidence(job["profile_id"])
        output = snapshot(conn,tenant,job,evidence)
    except PermissionError:
        failure = "access"
    except ValueError:
        failure = "invalid"
    except (OSError,psycopg.OperationalError,psycopg.errors.SerializationFailure):
        failure = "transient"
    else:
        return supervisor.finish(conn,tenant,run_id,job["token"],output=output)
    return supervisor.finish(conn,tenant,run_id,job["token"],failure=failure)
