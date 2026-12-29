from unittest import TestCase
from backend.northstar.worker.strategy_agent import Observation,plan,triage


class StrategyTests(TestCase):
    def setUp(self):
        self.packet=dict(schema_version=1,profile_revision=1,history_checked=True,
            preferences=dict(roles=["Director"],functions=["Business Operations","Customer Experience"],
                industries=["Healthcare","Digital Health","Wellness"],skills=["Telehealth","CSAT"]),
            evidence=dict(country="India",career=["Coach Operations at PrivateEmployer"],
                achievements=["Led eight clinics"],employment=["Full-time"],limitations=["Check hospital tenure"],
                exclusions=["Engineering","Real Estate"],target_lpa=dict(minimum=20,priority=25,maximum=40)),
            history=dict(applications={"a":dict(suppress=True,stage="Applied"),
                "b":dict(suppress=False,stage="On Hold")},
                dismissals={"d":dict(mode="lower",traits={"phrase":"Private phrase"}),
                            "e":dict(mode="only",traits={})}))
        self.s=plan(self.packet)

    def route(self, **kw):
        data=dict(identity="new",state="open",country="India",industry="Healthcare",
                  age_hours=18,scope="leadership")
        return triage(self.s,Observation(**{**data,**kw}))[0]

    def test_routes(self):
        routes=self.s["routes"]
        self.assertEqual(len(routes),4)
        self.assertEqual(sum(len(r["queries"]) for r in routes),12)
        self.assertEqual(len({v for r in routes for v in r["employers"]}),18)
        for r in routes:
            self.assertTrue(r["evidence"])
            self.assertNotIn("Private",str(r["queries"]))
            self.assertIn("India",r["queries"]["listing"])

    def test_unrelated(self):
        self.packet["preferences"]["industries"]=["Architecture"]
        with self.assertRaises(ValueError):
            plan(self.packet)

    def test_excluded(self):
        self.assertEqual(self.route(country="Canada"),"exclude")
        self.assertEqual(self.route(industry="Real Estate"),"exclude")
        self.assertEqual(self.route(industry="engineering"),"exclude")

    def test_history(self):
        for key in ["a","d","e"]:
            self.assertEqual(self.route(identity=key),"suppress")
        self.assertEqual(self.route(identity="b"),"hold")
        self.assertEqual(list(self.s["controls"]["feedback"]),["d"])
        self.s["controls"]["history_checked"]=False
        self.assertEqual(self.route(minimum_lpa=30),"review")

    def test_window(self):
        self.assertEqual(self.route(age_hours=72),"eligible")
        self.assertEqual(self.route(age_hours=72.1),"older")
        self.assertEqual(self.route(age_hours=None),"review")
        self.assertEqual(self.route(state="unconfirmed"),"review")
        self.assertEqual(self.route(state="hiring_signal"),"signal")

    def test_market_cases(self):
        self.assertEqual(self.route(state="closed"),"closed")
        self.assertEqual(self.route(unknown_requirements=["Four years in hospital operations"]),"review")
        self.assertEqual(self.route(scope="single_site",minimum_lpa=32),"review")
        self.assertEqual(self.route(age_hours=11*24),"older")
        self.assertEqual(self.route(unmet_requirements=["Required licence absent"]),"exclude")

    def test_salary(self):
        self.assertEqual(self.route(minimum_lpa=20),"eligible")
        self.assertEqual(self.route(minimum_lpa=25),"priority")
        self.assertEqual(self.route(minimum_lpa=20,maximum_lpa=28),"review")
        self.assertEqual(self.route(minimum_lpa=41),"review")
        self.assertEqual(self.route(maximum_lpa=32),"review")
        self.assertEqual(self.route(),"eligible")
