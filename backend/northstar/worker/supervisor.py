"""Northstar v1.0 Agent 00. Use an idle ns_runtime connection per call."""
from psycopg.types.json import Jsonb
from backend.northstar.db import tenant_transaction

ROUTE = ("01", "02", "04", "05", "06", "13", "15")


def enqueue(conn, tenant, profile, slot):
    if slot.utcoffset() is None:
        raise ValueError("Expected timezone-aware scheduled start")
    with tenant_transaction(conn, tenant):
        args = tenant, profile, slot
        conn.execute("""INSERT INTO supervisor_tasks(tenant_id,profile_id,slot)
            VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""", args)
        return conn.execute("""SELECT run_id FROM supervisor_tasks
            WHERE tenant_id=%s AND profile_id=%s AND slot=%s""", args).fetchone()[0]


def event(conn, tenant, run, step, attempt, outcome, detail):
    conn.execute("INSERT INTO supervisor_events(tenant_id,run_id,agent,attempt,outcome,detail) VALUES (%s,%s,%s,%s,%s,%s)",
                 (tenant, run, ROUTE[step], attempt, outcome, Jsonb(detail)))


def claim(conn, tenant, run, agent):
    with tenant_transaction(conn, tenant):
        row = conn.execute("""SELECT profile_id,step,state,attempts,payload FROM supervisor_tasks
            WHERE tenant_id=%s AND run_id=%s AND state IN ('ready','running')
            AND slot<=now() AND available<=now() FOR UPDATE SKIP LOCKED""", (tenant, run)).fetchone()
        if not row:
            return
        profile, step, state, attempts, payload = row
        if agent != ROUTE[step]:
            return
        if state == "running":
            event(conn, tenant, run, step, attempts, "timeout", {})
        if attempts >= 3:
            conn.execute("UPDATE supervisor_tasks SET state='blocked', token=NULL WHERE tenant_id=%s AND run_id=%s", (tenant, run))
            return
        token = conn.execute("""UPDATE supervisor_tasks SET state='running',token=gen_random_uuid(),
            attempts=attempts+1,available=now()+interval '10 minutes'
            WHERE tenant_id=%s AND run_id=%s RETURNING token""", (tenant, run)).fetchone()[0]
        event(conn, tenant, run, step, attempts+1, "claimed", {})
        return dict(version=1, run_id=str(run), profile_id=str(profile), agent=agent,
                    attempt=attempts+1, token=str(token), inputs=payload)


def finish(conn, tenant, run, token, *, refs=None, failure=None, output=None):
    """Pass internal evidence references only. A zero-result scan still needs a scan reference."""
    if output is not None:
        if refs is not None or failure is not None or not isinstance(output, dict) or not output:
            raise ValueError("Expected one nonempty worker output")
    elif failure is None:
        if not isinstance(refs, list) or not refs or not all(isinstance(v,str) and v.strip() for v in refs):
            raise ValueError("Missing evidence")
    elif failure not in ("transient", "access", "invalid") or refs is not None:
        raise ValueError("Invalid failure")
    with tenant_transaction(conn, tenant):
        row = conn.execute("""SELECT step,attempts,payload FROM supervisor_tasks
            WHERE tenant_id=%s AND run_id=%s AND token=%s AND available>now()
            FOR UPDATE""", (tenant, run, token)).fetchone()
        if not row:
            raise ValueError("Expired or already consumed lease")
        step, attempts, payload = row
        if output is not None:
            artifact = conn.execute("""INSERT INTO agent_outputs(tenant_id,run_id,agent,content)
                VALUES (%s,%s,%s,%s) RETURNING id""", (tenant,run,ROUTE[step],Jsonb(output))).fetchone()
            refs = [str(artifact[0])]
        event(conn, tenant, run, step, attempts, failure or "accepted", {"refs": refs})
        if failure:
            state = "ready" if failure == "transient" and attempts < 3 else "blocked"
            delay = attempts * 60
        else:
            payload[ROUTE[step]] = refs
            state = "done" if step == len(ROUTE)-1 else "ready"
            step += int(state == "ready")
            attempts = delay = 0
        conn.execute("""UPDATE supervisor_tasks SET state=%s,step=%s,attempts=%s,
            token=NULL,payload=%s,available=now()+%s*interval '1 second'
            WHERE tenant_id=%s AND run_id=%s""", (state,step,attempts,Jsonb(payload),delay,tenant,run))
        return state


def resolve(conn, tenant, job, agent):
    """Resolve a predecessor from a trusted claim and verify its run and owner."""
    references = job["inputs"].get(agent, [])
    if len(references) != 1 or ROUTE.index(agent) >= ROUTE.index(job["agent"]):
        raise ValueError("Missing predecessor")
    with tenant_transaction(conn, tenant):
        row = conn.execute("""SELECT o.content FROM agent_outputs o
            JOIN supervisor_tasks t USING(tenant_id,run_id)
            WHERE o.tenant_id=%s AND o.run_id=%s AND t.profile_id=%s
              AND o.agent=%s AND o.id=%s AND o.version=1
              AND t.token=%s AND t.available>now() AND t.step=%s""",
            (tenant,job["run_id"],job["profile_id"],agent,references[0],
             job["token"],ROUTE.index(job["agent"]))).fetchone()
        if row is None:
            raise ValueError("Unresolvable handover")
        return row[0]


def local_health():
    from backend.northstar.schedule import a, schedule_table
    for folder in a.BASE.iterdir() if a.BASE.exists() else []:
        if folder.is_dir() and not folder.is_symlink():
            for row in schedule_table(folder.name)[1:]:
                yield dict(date=row[8], source=row[0], scheduled=row[2], started=row[3],
                           finished=row[9], status=row[4], results=row[5], saved=row[11])


if __name__ == "__main__":
    import json
    print(json.dumps(list(local_health()), indent=2))
