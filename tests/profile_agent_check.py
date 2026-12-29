"""Exercise the real queue in a new disposable PostgreSQL database only."""
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from uuid import uuid4
import launch, verify, psycopg
from psycopg.types.json import Jsonb
from backend.northstar.db import tenant_transaction
from backend.northstar.worker import profile_agent as agent, supervisor as sup, strategy_agent


def check(folder,password):
    assert folder.name.startswith("test-")
    verify.migrate("upgrade","head")
    verify.migrate("downgrade","006")
    verify.migrate("upgrade","head")
    t,other,p = uuid4(),uuid4(),uuid4()
    with psycopg.connect() as owner:
        owner.execute("INSERT INTO tenants(id,name) VALUES (%s,'Test'),(%s,'Other')",(t,other))
    with psycopg.connect(user="ns_runtime",password=password,autocommit=True) as c:
        with tenant_transaction(c,t):
            c.execute("INSERT INTO profiles(tenant_id,id,display_name,preferences) VALUES(%s,%s,'Tester',%s)",
                      (t,p,Jsonb(dict(years=25,roles=["Head"],functions=["Operations"],industries=["Healthcare"],skills=["Telehealth"]))))
            for rev,stage in enumerate(["Interested","Applied"],1):
                c.execute("INSERT INTO applications(tenant_id,identity,revision,payload) VALUES(%s,'a',%s,%s)",
                          (t,rev,Jsonb(dict(stage=stage,email="secret@example.test",resume="private"))))
            c.execute("INSERT INTO dismissals(tenant_id,identity,profile_id,payload) VALUES(%s,'d',%s,%s)",
                      (t,p,Jsonb(dict(mode="only",reasons=["Too junior"],traits={},note="private"))))
        with psycopg.connect() as owner:
            owner.execute("INSERT INTO accounts(id,login,verifier,tenant_id,profile_id) VALUES(%s,'test','x',%s,%s)",
                          (uuid4(),t,p))
        ev=agent.Evidence(profile_id=p.hex,subject="Tester",sources=["Test resume"],experience_floor=26,
            achievements=["Test result"],career=[],education=[],tools=[],limitations=[],goals=[],
            pending=[],employment=["Full-time"],country="India",exclusions=["Real Estate"])
        slot=datetime.now(timezone.utc)
        run=sup.enqueue(c,t,p,slot)
        assert agent.run(c,t,run,ev)=="ready"
        assert agent.run(c,t,run,ev) is None
        job=sup.claim(c,t,run,"02")
        result=sup.resolve(c,t,job,"01")
        assert result["preferences"]["years"]==26 and result["history_checked"]
        assert result["history"]["applications"]["a"]["suppress"]
        assert result["history"]["dismissals"]["d"]["mode"]=="only"
        assert "private" not in str(result) and "secret" not in str(result)
        with tenant_transaction(c,other):
            assert not c.execute("SELECT * FROM agent_outputs").fetchall()
        bad=sup.enqueue(c,t,p,slot-timedelta(minutes=1))
        assert agent.run(c,t,bad,ev.model_copy(update=dict(profile_id=uuid4().hex)))=="blocked"
        with tenant_transaction(c,t):
            assert c.execute("SELECT count(*) FROM agent_outputs").fetchone()[0]==1
            assert c.execute("SELECT preferences->>'years' FROM profiles").fetchone()[0]=="25"
        assert sup.finish(c,t,run,job["token"],output={"test":True})=="ready"
        try:
            sup.resolve(c,t,job,"01")
            raise AssertionError("expired claim")
        except ValueError:
            pass
        def next_run(n):
            key=sup.enqueue(c,t,p,slot-timedelta(minutes=n))
            assert agent.run(c,t,key,ev)=="ready"
            return key
        good=next_run(2)
        assert strategy_agent.run(c,other,good) is None
        assert strategy_agent.run(c,t,good)=="ready"
        assert strategy_agent.run(c,t,good) is None
        hunter=sup.claim(c,t,good,"04")
        strategy=sup.resolve(c,t,hunter,"02")
        assert strategy["routes"][0]["track"]=="Digital care delivery"
        assert strategy["controls"]["skip"]==["a","d"]
        assert "secret" not in str(strategy)
        from backend.northstar.worker import hunter as worker
        scan=next_run(5)
        assert strategy_agent.run(c,t,scan)=="ready"
        fixture=dict(source="Browser",status="checked",checked=slot.isoformat(),rows=[
            dict(title="Head of Healthcare Operations",company="Demo",url="https://example.org/demo",
                 published=slot.isoformat())])
        with patch.object(worker,"batches",return_value=[]), patch.object(
                worker.hunter_apify,"collect",return_value=dict(status="disconnected",candidates=[])):
            assert worker.run(c,other,scan,[fixture]) is None
            assert worker.run(c,t,scan,[fixture])=="ready"
            assert worker.run(c,t,scan,[fixture]) is None
        from backend.northstar.worker import verifier
        evidence=verifier.Check(source="https://example.org/demo",company="Demo",checked=slot,
            status="listed",employer_url="https://example.org/demo",control="form",
            note="Synthetic employer fixture",jd_seen=True,original=slot)
        assert verifier.run(c,other,scan,[evidence]) is None
        assert verifier.run(c,t,scan,[evidence])=="ready"
        assert verifier.run(c,t,scan,[evidence]) is None
        from backend.northstar.worker import analyst
        assert analyst.run(c,other,scan) is None
        assert analyst.run(c,t,scan)=="ready"
        assert analyst.run(c,t,scan) is None
        from backend.northstar.worker import board_manager as board
        assert board.run(c,other,scan) is None
        assert board.run(c,t,scan)=="ready"
        assert board.run(c,t,scan) is None
        from backend.northstar.worker import quality
        with tenant_transaction(c,t):
            assert board.current(c,t,p,slot)["quality"] is None
        assert quality.run(c,other,scan) is None
        assert quality.run(c,t,scan)=="done"
        assert quality.run(c,t,scan) is None
        with tenant_transaction(c,t):
            snapshot=board.current(c,t,p,slot)
            assert any(e["agent"]=="13" and "board records" in (e["result"] or "") for e in snapshot["events"])
            assert any(e["active"] for e in snapshot["events"] if e["outcome"]=="claimed")
            assert snapshot["quality"]["feedback"]=={"Too junior":1}
            data=c.execute("SELECT content FROM agent_outputs WHERE tenant_id=%s AND run_id=%s AND agent='06'",(t,scan)).fetchone()[0]
            assert not data["shortlist"] and data["review"][0]["fit"]["score"] is None
            assert data["review"][0]["vacancy"]=="verified"
            assert sorted(r["lane"] for r in snapshot["rows"])==["applications","review"]
            assert len(snapshot["rows"])==2 and snapshot["events"]
            assert "secret" not in str(snapshot) and "private" not in str(snapshot)
        print("PASS 05 -> 06 -> 13 -> 15, incomplete JD in review, board history and replay")
        from backend.northstar.worker import orchestrator
        tick=slot-timedelta(minutes=7)
        with patch.object(worker,"batches",return_value=[]), patch.object(
                worker.hunter_apify,"collect",side_effect=AssertionError("Unexpected Apify call")):
            receipt=orchestrator.process(c,t,p,tick,evidence=ev,batches=[fixture],checks=[evidence])
            assert receipt["state"]=="done" and receipt["agent"]=="15"
            assert orchestrator.process(c,t,p,tick)==receipt
            wait=orchestrator.process(c,t,p,slot-timedelta(minutes=8),evidence=ev)
            assert wait["state"]=="ready" and wait["agent"]=="04" and wait["retry_at"]
            assert orchestrator.process(c,t,p,slot-timedelta(minutes=8))==wait
            future=orchestrator.process(c,t,p,slot+timedelta(days=1))
            assert future["state"]=="ready" and future["agent"]=="01"
        print("PASS scheduled route, replay, no Apify, retry backoff and future slot")
        race=next_run(6)
        assert strategy_agent.run(c,t,race)=="ready"
        with patch.object(worker,"batches",return_value=[]), patch.object(
                worker.hunter_apify,"collect",return_value=dict(status="disconnected",candidates=[])):
            assert worker.run(c,t,race,[fixture])=="ready"
        with tenant_transaction(c,t):
            c.execute("INSERT INTO applications(tenant_id,identity,revision,payload) VALUES(%s,%s,1,%s)",
                      (t,verifier.identity(evidence.source),Jsonb(dict(stage="Applied"))))
            view=board.current(c,t,p,slot)
            assert len(view["rows"])==2 and all(x["lane"]=="applications" for x in view["rows"])
        assert verifier.run(c,t,race,[evidence])=="ready"
        data=sup.resolve(c,t,sup.claim(c,t,race,"06"),"05")
        assert len(data["suppressed"])==1 and not data["verified"]
        print("PASS 04 -> 05 -> 06, cross-tenant isolation, replay, application added during run")
        stale=next_run(3)
        with tenant_transaction(c,t):
            c.execute("UPDATE profiles SET revision=revision+1 WHERE tenant_id=%s AND id=%s",(t,p))
        assert strategy_agent.run(c,t,stale)=="blocked"
        assert not sup.claim(c,t,stale,"04")
        partial=sup.enqueue(c,t,p,slot-timedelta(minutes=4))
        partial_job=sup.claim(c,t,partial,"01")
        sup.finish(c,t,partial,partial_job["token"],output={**result,"history_checked":False})
        assert strategy_agent.run(c,t,partial)=="blocked"
        assert not sup.claim(c,t,partial,"04")
        print("PASS Agent 01 -> 02 -> 04, cross-tenant rejection, no replay, stale profile and incomplete history blocked")
        print("PASS migration round trip, account binding, history, privacy, immutable profile, replay, tenant isolation and Agent 02 handover")


if __name__=="__main__":
    launch.configure()
    with patch.object(verify,"verify",check):
        launch.run(True)
