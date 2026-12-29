import unittest
from datetime import date
from contextlib import contextmanager
from unittest.mock import patch, MagicMock
from uuid import uuid4
from zipfile import ZipFile
from io import BytesIO

from fastapi import HTTPException
from backend.northstar.api import private
from backend.northstar.worker import career_agents as agents, profile_agent, board_manager


class TestCareer(unittest.TestCase):
    def setUp(self):
        self.pid = uuid4()
        self.ev = profile_agent.Evidence(profile_id=self.pid.hex,subject="Candidate",sources=["CV"],
            experience_floor=18,employment=["Full-time"],country="India",exclusions=[],
            achievements=["Led team of 25","CRM migration across clinics"],career=["Prior role"],
            education=["Degree"],tools=["Analytics"],limitations=[],goals=["Operations"],pending=[],
            target_lpa=profile_agent.Pay(minimum=20,priority=25,maximum=40))
        self.row = dict(identity="job",lane="feed",company="Demo",title="Implementation Manager",
                        url="https://example.org/role",fit=dict(score=92))
        self.jd="Manage new client onboarding and handoffs. "*10

    def run_case(self,**changes):
        return agents.prepare("Candidate",self.ev.model_dump(),dict(self.row,**changes),self.jd)

    def test_verified(self):
        data=self.run_case()
        self.assertEqual(len(data["10 WIN Strategist"]),6)
        resume=data["08 Resume Tailor"]["Resume"]
        self.assertLess(resume.index("CRM migration"),resume.index("Led team"))
        self.assertNotIn("LPA",resume)
        self.assertNotIn("10 WIN Strategist",self.run_case(fit=dict(score=89)))

    def test_restricted(self):
        for lane in ("signals","review","saved"):
            self.assertEqual(len(self.run_case(lane=lane)),2)
        for stage in ("Rejected","On Hold","Withdrawn"):
            self.assertEqual(len(self.run_case(lane="applications",stage=stage)),2)
        outreach=self.run_case(lane="outreach")
        self.assertIn("closed",outreach["09 Networker"]["Message draft"])
        self.assertNotIn("08 Resume Tailor",outreach)

    def test_brand(self):
        result=agents.prepare("Candidate",self.ev.model_dump())
        self.assertIn("LinkedIn draft",result["03 Personal Branding"])

    def test_interview(self):
        session=agents.prepare("Candidate",self.ev.model_dump(),dict(self.row,lane="applications",stage="Interview"),answer="We did well")
        self.assertIn("measured result",session["11 Interview Coach"]["Answer feedback"])
        self.assertNotIn("09 Networker",session)

    def test_salary(self):
        terms=agents.salary(self.ev.model_dump(),18,12)
        self.assertIn("below minimum",terms["Offer comparison"])
        self.assertIn("30 LPA",terms["Offer comparison"])
        self.assertIn("25 LPA",terms["Discussion draft"])

    def test_tracker(self):
        row=dict(self.row,stage="Applied",followup="2026-12-27")
        self.assertIn("due",agents.track(row,date(2026,12,28))["Next step"])

    def test_api(self):
        c=MagicMock()
        c.execute.return_value.fetchone.side_effect=[("Candidate",),({"verified":[dict(self.row,description=self.jd)],"review":[]},),("Candidate",)]
        @contextmanager
        def ctx(request):
            yield c,None,uuid4(),self.pid
        with patch.object(private,"private",ctx),patch.object(profile_agent,"load_evidence",return_value=self.ev),patch.object(
                board_manager,"current",return_value=dict(rows=[self.row],as_of="now")):
            payload=private.CareerInput(profile_key=self.pid.hex,identity="job",export="Resume")
            doc=private.career_tools(payload,None)
            self.assertIn(b"CRM migration",ZipFile(BytesIO(doc.body)).read("word/document.xml"))
            with self.assertRaises(HTTPException):
                private.career_tools(payload.model_copy(update={"profile_key":uuid4().hex}),None)
            with self.assertRaises(HTTPException):
                private.career_tools(payload.model_copy(update={"identity":"other"}),None)
