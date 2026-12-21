from contextlib import nullcontext
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime
from unittest import TestCase
from unittest.mock import patch,Mock
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.northstar import apify_search as a
from backend.northstar.schedule import schedule_table

class Controls(TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(a,'BASE',root))
        self.pid=uuid4()
        self.folder=root/self.pid.hex
        app=FastAPI()
        a.register(app,lambda request:nullcontext((None,None,None,self.pid)),Mock())
        self.web=TestClient(app)
    def switch(self,paused,source='LinkedIn jobs',key=None):
        return self.web.put('/apify/source',json=dict(profile_key=key or self.pid.hex,source=source,paused=paused))
    def test_privacy(self):
        self.assertEqual(self.switch(True,key=uuid4().hex).status_code,409)
        self.assertEqual(self.switch(True,'invalid').status_code,422)
        self.assertFalse(self.folder.exists())
    def test_switch(self):
        self.assertEqual(self.switch(True).status_code,200)
        self.assertEqual(schedule_table(self.pid.hex)[1][6],'Paused')
        ts=datetime(2026,12,17,13,tzinfo=a.IST).timestamp()
        info=dict(owner='mock',used=0,ceiling=4,cycle='mock',reset=ts+86400)
        self.assertEqual(a.reserve(info,ts,a.paused_sources(self.folder))[0][0],'Hiring posts')
        self.assertEqual(self.switch(False).json()['paused'],[])
        self.assertEqual(a.reserve(info,ts)[0][0],'LinkedIn jobs')
    def test_all_off(self):
        for name,*_ in a.PLAN:
            self.assertEqual(self.switch(True,name).status_code,200)
        (self.folder/'scheduled.private').write_bytes(b'fixture')
        with patch.object(a,'client') as c:
            a.tick(self.folder)
            c.assert_not_called()
        self.switch(False)
        self.assertEqual(a.read(self.folder/'status.json')['next'],0)

