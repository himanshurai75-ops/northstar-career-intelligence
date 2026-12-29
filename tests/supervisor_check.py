"""Run with python -m tests.supervisor_check in Northstar's virtual environment."""
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import patch
import psycopg
import launch
import verify
from backend.northstar.worker.supervisor import ROUTE, enqueue, claim, finish, tenant_transaction


def check(folder, password):
    assert folder.name.startswith("test-")
    verify.migrate("upgrade", "head")
    verify.migrate("downgrade", "006")
    verify.migrate("upgrade", "head")
    tenant, profile, other = uuid4(), uuid4(), uuid4()
    with psycopg.connect() as owner:
        owner.execute("INSERT INTO tenants(id,name) VALUES (%s,'Test'),(%s,'Other')", (tenant,other))
    with psycopg.connect(user="ns_runtime", password=password, autocommit=True) as c:
        with tenant_transaction(c, tenant):
            c.execute("INSERT INTO profiles(tenant_id,id,display_name) VALUES (%s,%s,'Test')", (tenant,profile))
        now = datetime.now(timezone.utc)
        run = enqueue(c,tenant,profile,now)
        assert run == enqueue(c,tenant,profile,now)
        assert not claim(c,other,run,"01")
        assert not claim(c,tenant,run,"04")
        for i,agent in enumerate(ROUTE):
            job = claim(c,tenant,run,agent)
            assert len(job["inputs"]) == i and not claim(c,tenant,run,agent)
            args = c,tenant,run,job["token"]
            try:
                finish(*args, refs=[])
                raise AssertionError("missing evidence accepted")
            except ValueError:
                pass
            assert finish(*args,refs=["scan-zero" if agent=="04" else "fixture"]) == ("done" if agent=="15" else "ready")
            try:
                finish(*args,refs=["duplicate"])
                raise AssertionError("accepted replay")
            except ValueError:
                pass
        print("PASS route, isolation, deduplication, evidence, zero-result reference and replay")
        run = enqueue(c,tenant,profile,now-timedelta(hours=1))
        def expire():
            with tenant_transaction(c,tenant):
                c.execute("UPDATE supervisor_tasks SET available=now()-interval '1 second' WHERE run_id=%s",(run,))
        token = claim(c,tenant,run,"01")["token"]
        assert finish(c,tenant,run,token,failure="transient") == "ready"
        assert not claim(c,tenant,run,"01")
        expire()
        old = claim(c,tenant,run,"01")
        expire()
        new = claim(c,tenant,run,"01")
        assert new["attempt"] == 3
        try:
            finish(c,tenant,run,old["token"],refs=["stale"])
            raise AssertionError("accepted stale lease")
        except ValueError:
            pass
        assert finish(c,tenant,run,new["token"],failure="transient") == "blocked"
        expire()
        assert not claim(c,tenant,run,"01")
        print("PASS retry delay, recovery, stale lease rejection and retry cap")


if __name__ == "__main__":
    launch.configure()
    with patch.object(verify,"verify",check):
        launch.run(True)
