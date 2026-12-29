from unittest import TestCase
from datetime import datetime,timedelta,timezone
from backend.northstar.worker.verifier import Check,evaluate,identity,from_ats


class Verification(TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.url="https://example.org/role"
        self.row=dict(url=self.url,identity=identity(self.url),sources=[],title="Head of Operations")
        self.data=dict(schema_version=1,review=[self.row],history_checked=True,signals=[],closed=[],backlog=[],coverage=[])
        self.s=dict(controls=dict(skip=[],hold=[],history_checked=True),filters=dict(max_hours=72,salary_lpa=dict(minimum=20)))
        self.base=dict(source=self.url,employer_url=self.url,company="Example",jd_seen=True,checked=self.now,
            status="listed",control="form",note="Test",original=self.now-timedelta(hours=72))

    def classify(self,**overrides):
        check=Check(**{**self.base,**overrides})
        out=evaluate(self.data,self.s,[check],self.now)
        return next(key for key in ("review","older","below_range","held","suppressed","closed","risk","verified") if out[key])

    def test_boundary(self):
        self.assertEqual(self.classify(),"verified")
        self.assertEqual(self.classify(original=self.now-timedelta(hours=72,seconds=1)),"older")
        self.assertEqual(self.classify(original=self.now+timedelta(seconds=1)),"review")

    def test_repost(self):
        self.assertEqual(self.classify(original=None,repost=True,label="1 day ago"),"review")
        self.assertEqual(self.classify(original=None,repost=True,age_floor_hours=720),"older")

    def test_incomplete(self):
        for kw in [dict(checked=self.now-timedelta(hours=13)),dict(checked=self.now+timedelta(seconds=1)),
                   dict(employer_url=""),dict(jd_seen=False),dict(control="external"),
                   dict(status="blocked"),dict(control="disabled"),dict(original=None)]:
            self.assertEqual(self.classify(**kw),"review")

    def test_closure_and_salary(self):
        self.assertEqual(self.classify(status="closed"),"closed")
        self.assertEqual(self.classify(monthly_max=75000),"below_range")
        self.assertEqual(self.classify(monthly_max=200000),"verified")

    def test_history(self):
        self.data["preview_only"]=True
        self.assertEqual(self.classify(),"review")
        self.s["controls"]["hold"]=[identity(self.url)]
        self.assertEqual(self.classify(),"held")
        self.s["controls"]["skip"]=[identity("https://example.org/other")]
        self.assertEqual(self.classify(employer_url="https://example.org/other"),"suppressed")

    def test_risk(self):
        self.row["description"]="Please pay a registration fee"
        self.assertEqual(self.classify(),"risk")
        with self.assertRaises(ValueError):
            self.classify(employer_url="http://localhost/")

    def test_duplicate(self):
        mirror="https://mirror.test/job"
        self.data["review"].append(dict(self.row,url=mirror,identity=identity(mirror)))
        out=evaluate(self.data,self.s,[Check(**self.base),Check(**{**self.base,"source":mirror})],self.now)
        self.assertEqual((len(out["verified"]),len(out["duplicates"])),(1,1))

    def test_ats_unavailable(self):
        self.row["sources"]=[dict(channel="ATS/kenko",url=self.url)]
        checks=list(from_ats([self.row],lambda board,prior:dict(error="Timeout",jobs=[])))
        self.assertEqual(checks[0].status,"blocked")
        self.assertEqual(len(evaluate(self.data,self.s,checks,self.now)["review"]),1)
