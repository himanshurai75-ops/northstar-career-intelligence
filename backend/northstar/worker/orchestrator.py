"""Resume one scheduled Northstar slot with the existing durable supervisor."""
import argparse
from datetime import datetime
import json
from uuid import UUID

import psycopg

from backend.northstar.db import tenant_transaction
from backend.northstar.worker import (
    analyst, board_manager, hunter, profile_agent, quality, strategy_agent,
    supervisor, verifier,
)


def process(conn, tenant, profile, slot, *, evidence=None, batches=(), checks=()):
    """Use one idle runtime connection. Repeat with the same aware slot on retry."""
    handlers = {
        "01": (profile_agent.run, {"evidence": evidence}),
        "02": (strategy_agent.run, {}),
        "04": (hunter.run, {"public_batches": batches, "allow_apify": False}),
        "05": (verifier.run, {"checks": checks}),
        "06": (analyst.run, {}),
        "13": (board_manager.run, {}),
        "15": (quality.run, {}),
    }
    if tuple(handlers) != supervisor.ROUTE:
        raise RuntimeError("Worker route mismatch")
    run = supervisor.enqueue(conn, tenant, profile, slot)
    last = None
    for _ in range(len(handlers)+1):
        with tenant_transaction(conn, tenant):
            step,state,available,due = conn.execute("""
                SELECT step,state,available,slot<=now() AND available<=now()
                FROM supervisor_tasks WHERE tenant_id=%s AND profile_id=%s AND run_id=%s
                """,(tenant,profile,run)).fetchone()
        agent = supervisor.ROUTE[step]
        if state in ("done","blocked") or not due or step == last:
            return dict(run_id=str(run), state=state, agent=agent,
                        retry_at=None if state in ("done","blocked") else max(slot,available).isoformat())
        last = step
        handler, args = handlers[agent]
        handler(conn, tenant, run, **args)
    raise RuntimeError("Invalid route progression")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant",type=UUID,required=True)
    parser.add_argument("--profile",type=UUID,required=True)
    parser.add_argument("--slot",type=datetime.fromisoformat,required=True)
    args = parser.parse_args()
    if args.slot.utcoffset() is None:
        parser.error("Include the scheduled timezone offset")
    with psycopg.connect(autocommit=True, connect_timeout=5) as conn:
        if conn.execute("SELECT current_user").fetchone()[0] != "ns_runtime":
            parser.error("Expected ns_runtime database credentials")
        result = process(conn,args.tenant,args.profile,args.slot)
    print(json.dumps(result))
    return {"done":0,"blocked":1}.get(result["state"],75)


if __name__ == "__main__":
    raise SystemExit(main())
