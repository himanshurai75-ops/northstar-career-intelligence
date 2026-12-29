from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx
from backend.northstar.worker import hunter_apify as h
from backend.northstar import apify_search as a


class HunterApify(TestCase):
    def setUp(self):
        self.enterContext(patch.object(a,"BASE",Path(self.enterContext(TemporaryDirectory()))))
        self.job=dict(agent="04",profile_id=uuid4().hex)
        self.folder=a.BASE/self.job["profile_id"]
        self.folder.mkdir()
        (self.folder/"scheduled.private").write_bytes(b"test")
        self.strategy=dict(controls=dict(skip=[],hold=[],history_checked=True),filters=dict(max_hours=72))
        self.enterContext(patch.object(h.supervisor,"resolve",return_value=self.strategy))
        self.enterContext(patch.object(a,"protect",return_value=b"fixture"))
        self.now=datetime.now(timezone.utc)
        self.plan=dict(tier="FREE",monthlyUsageCreditsUsd=5,monthlyBasePriceUsd=0,isEnabled=True)
        self.limits=dict(monthlyUsageCycle=dict(startAt=(self.now-timedelta(days=1)).isoformat(),
                         endAt=(self.now+timedelta(days=27)).isoformat()),
                         current=dict(monthlyUsageUsd=0),limits=dict(maxMonthlyUsageUsd=5))
        def reply(req):
            if req.url.path.endswith("limits"):
                return httpx.Response(200,json=dict(data=self.limits))
            return httpx.Response(200,json=dict(data=dict(plan=self.plan,id="test")))
        self.enterContext(patch.object(a,"client",lambda _:httpx.Client(
            base_url="https://api.apify.com/v2/",transport=httpx.MockTransport(reply))))
        self.launch=self.enterContext(patch.object(a,"search"))

    def test_guard(self):
        for tier,ceiling,used,credit in [("FREE",5,4,5),("FREE",5,5,5),("FREE",6,0,5),
                       ("FREE",5,0,3),("STARTER",5,0,5),("FREE",5,None,5)]:
            a.save(self.folder/"status.json",{})
            self.plan.update(tier=tier,monthlyUsageCreditsUsd=credit)
            self.limits["limits"]["maxMonthlyUsageUsd"]=ceiling
            self.limits["current"]["monthlyUsageUsd"]=used
            self.assertIn("Paused",h.collect(None,None,self.job)["status"])
            self.launch.assert_not_called()

    def test_cached(self):
        a.save(self.folder/"status.json",dict(next=self.now.timestamp()+1000))
        data={str(i):dict(url="https://example.org/"+str(i),
            posted=(self.now-timedelta(hours=n)).isoformat()) for i,n in enumerate([1,100,5,6,-2])}
        self.strategy["controls"].update(skip=[h.identity(data["2"]["url"])],
                                         hold=[h.identity(data["3"]["url"])])
        a.save(self.folder/"leads.json",data)
        out=h.collect(None,None,self.job)
        self.assertEqual(out["counts"],dict(recent_timestamp=1,older=1,suppressed=1,held=1,unknown=1))
        self.assertFalse(any(x["verified"] for x in out["candidates"]))
        self.launch.assert_not_called()

    def test_preview(self):
        self.strategy["controls"]["history_checked"]=False
        with self.assertRaises(ValueError):
            h.collect(None,None,self.job)
        self.launch.assert_not_called()
