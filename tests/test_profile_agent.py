from unittest import TestCase
from uuid import uuid4
from backend.northstar.worker.profile_agent import Profile,Evidence,Pay,build
from backend.northstar.worker.profile_history import convert,preview


class ProfileTests(TestCase):
    def setUp(self):
        self.p = Profile(name="Test",years=25,leadership=17,min_lpa=25,max_lpa=40,
                         roles=["Head"],functions=["Operations"])
        self.e = Evidence(profile_id=uuid4().hex,subject="Test",sources=["Resume"],
            experience_floor=26,employment=["Full-time"],exclusions=["Engineering"],
            achievements=["Example"],career=[],education=[],tools=[],goals=[],limitations=[],
            country="India",pending=[],employment_ends={"Example":"2026-07-01"},
            target_lpa=dict(minimum=20,priority=25,maximum=40))

    def test_pay(self):
        pay=self.e.target_lpa
        self.assertEqual([pay.band(x) for x in (None,19,20,24.9,25,40,41)],
            ["undisclosed","outside","eligible","eligible","priority","priority","outside"])
        self.assertEqual(pay.band(22,30),"overlaps_priority")
        with self.assertRaises(ValueError):
            Pay(minimum=25,priority=20,maximum=40)

    def test_preview(self):
        out=build(self.p,None,self.e,None,None)
        self.assertFalse(out["history_checked"])
        self.assertEqual(out["preferences"]["years"],26)
        self.assertEqual(out["preferences"]["min_lpa"],20)
        self.assertEqual(out["evidence"]["employment_ends"]["Example"],"2026-07-01")
        self.assertEqual(self.p.min_lpa,25)
        self.assertEqual(self.p.years,25)

    def test_owner(self):
        with self.assertRaises(PermissionError):
            build(self.p,1,self.e.model_copy(update={"subject":"Other"}),[],[])
        with self.assertRaises(PermissionError):
            preview(self.p,self.e,dict(profile_id=uuid4().hex))

    def test_history(self):
        a=[["Stage","Applied date","Template attached","Letter attached","Listing"],
           ["Applied","","","","https://www.linkedin.com/jobs/view/1234567890/"],
           ["On Hold","","","","https://example.org/2"],
           ["Withdrawn","","","","https://example.org/3"]]
        d=[["Company","Listing","Reasons","Preference","Signals"],
           ["A","Test","Role, Skills","lower","phrase = sample"],["B","Only this","Role","only"]]
        data=convert(self.e.profile_id,"2026-12-28",a,d)
        result=preview(self.p,self.e,data)
        self.assertEqual(result["dismissal_counts"],dict(lower=1,only=1))
        self.assertEqual(result["dismissal_reasons"]["Role"],2)
        self.assertEqual(result["history"]["dismissals"],{})
        self.assertEqual([v["suppress"] for v in result["history"]["applications"].values()],[True,False,True])
        with self.assertRaises(ValueError):
            convert(self.e.profile_id,"2026-12-28",a+[a[1]],d)
