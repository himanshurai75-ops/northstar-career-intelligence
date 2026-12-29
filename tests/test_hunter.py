from datetime import datetime,timezone,timedelta
from unittest import TestCase
from backend.northstar.worker.hunter import merge,identity


class Hunter(TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.s=dict(routes=[dict(employers=["Demo"],roles=["Head of Operations"])],
            controls=dict(skip=[],hold=[],history_checked=True),
            filters=dict(max_hours=72,preferred_hours=24,exclude_industries=["Engineering"],
                         salary_lpa=dict(minimum=20)))
        self.item=dict(title="Head of Operations",company="Demo",url="https://example.org/role")

    def batch(self,src,*rows):
        return dict(source=src,status="checked",rows=list(rows),checked=self.now.isoformat())

    def run_rows(self,*rows):
        return merge(self.s,[self.batch("Browser",*rows)],self.now)

    def test_receipt_is_not_publication(self):
        out=self.run_rows(dict(self.item,received=self.now.isoformat()))
        self.assertEqual(out["review"][0]["recency"],"unknown")
        self.assertFalse(out["review"][0]["verified"])

    def test_age(self):
        stamp=lambda n:(self.now-timedelta(hours=n)).isoformat()
        self.assertEqual(self.run_rows(dict(self.item,published=stamp(72)))["review"][0]["recency"],"within_72h")
        self.assertEqual(self.run_rows(dict(self.item,published=stamp(73)))["review"],[])
        self.assertEqual(len(self.run_rows(dict(self.item,received=stamp(96)))["backlog"]),1)

    def test_reconciliation(self):
        alias="https://www.linkedin.com/jobs/view/4505501644/"
        feeds=[self.batch("Gmail",dict(self.item,url=alias)),self.batch("Browser",dict(self.item,aliases=[alias]))]
        result=merge(self.s,feeds,self.now)
        self.assertEqual(len(result["review"]),1)
        self.assertEqual(len(result["review"][0]["sources"]),2)
        self.s["controls"]["skip"]=[identity(alias)]
        self.assertFalse(merge(self.s,feeds,self.now)["review"])

    def test_resolution(self):
        self.assertEqual(len(self.run_rows(self.item,dict(self.item,closed=True))["closed"]),1)
        self.assertFalse(self.run_rows(dict(self.item,older=True))["review"])
        self.assertFalse(self.run_rows(dict(self.item,max_lpa=12))["review"])
        self.assertFalse(self.run_rows(dict(self.item,url="javascript:alert(1)"))["review"])
        self.s["controls"]["hold"]=[identity(self.item["url"])]
        self.assertEqual(self.run_rows(self.item)["counts"]["held"],1)

    def test_signals(self):
        post=dict(self.item,kind="Post",title="Hiring Head of Operations for Healthcare")
        self.assertEqual(len(self.run_rows(post)["signals"]),1)
        self.assertFalse(self.run_rows(dict(post,description="Open to work"))["signals"])
        self.assertFalse(self.run_rows(dict(post,title="Happy to announce my new role"))["signals"])
        expansion=dict(self.item,kind="Expansion",title="New healthcare clinics")
        self.assertEqual(self.run_rows(expansion)["signals"][0]["recency"],"background")
