from datetime import datetime,timedelta,timezone
from unittest import TestCase
from backend.northstar.worker.analyst import assess,rank,WEIGHTS
from backend.northstar.worker.verifier import Check,identity


class MatchTests(TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.profile=dict(history_checked=True,profile_revision=2,
            preferences=dict(years=26,skills=["customer experience","operational excellence","workforce","team building"]),
            evidence=dict(career=["Telehealth director"],achievements=["Built a 30-member coach team","Improved revenue and CSAT"],
                          education=["MBA"],tools=["Tableau"]))
        self.filters=dict(locations=["Mumbai"],max_hours=72,salary_lpa=dict(minimum=20,priority=25,maximum=40))
        self.strategy=dict(profile_revision=2,filters=self.filters,controls=dict(skip=[],hold=[],history_checked=True))
        url="https://example.org/jobs/1"
        check=Check(source=url,company="Demo",employer_url=url,control="form",status="listed",
                    original=self.now,checked=self.now,note="Synthetic check",jd_seen=True)
        self.row=dict(identity=identity(url),url=url,title="Head of Healthcare Operations",location="Mumbai",
            verified=True,check=check.model_dump(mode="json"),
            description=("Lead a team of health coaches and manage patient experience. "
                         "Take responsibility for operational workflows, training, capacity planning and team performance. "
                         "Build and scale healthcare operations with customer support, revenue and reporting responsibilities. "
                         "Experience of 10+ years."))
        self.data=dict(history_checked=True,verified=[self.row],review=[])

    def match(self):
        return rank(self.data,self.profile,self.strategy,self.now)

    def test_weights(self):
        self.assertEqual(sum(WEIGHTS.values()),100)
        fit=self.match()["shortlist"][0]["fit"]
        self.assertEqual(fit["coverage"],95)
        self.assertIsNone(fit["dimensions"]["pay"]["points"])

    def test_review_never_promoted(self):
        self.data["review"]=self.data.pop("verified")
        self.data["verified"]=[]
        self.assertFalse(self.match()["shortlist"])
        self.assertEqual(self.match()["review"][0]["vacancy"],"review")

    def test_expired(self):
        self.row["check"]["checked"]=(self.now-timedelta(hours=13)).isoformat()
        self.assertFalse(self.match()["shortlist"])

    def test_salary(self):
        self.row["description"]+=" Salary 12-18 LPA."
        self.assertTrue(self.match()["review"][0]["fit"]["budget_hold"])

    def test_history_and_alias(self):
        self.row["sources"]=[dict(url="https://example.org/other")]
        self.strategy["controls"]["hold"]=[identity(self.row["sources"][0]["url"])]
        self.assertEqual(self.match()["withheld"],[self.row["identity"]])

    def test_minimum_not_upper_limit(self):
        self.row["description"]=self.row["description"].replace("10+ years","2+ years")
        fit=assess(self.row,self.profile,self.filters)
        self.assertFalse(any("mismatch" in q for q in fit["questions"]))

    def test_metago_preference(self):
        self.row["description"]=self.row["description"].replace("10+ years","3-10 years. 50+ team members preferred")
        fit=assess(self.row,self.profile,self.filters)
        self.assertTrue(any("50+" in q for q in fit["questions"]))
        self.assertTrue(any("mismatch" in q for q in fit["questions"]))
        self.assertFalse(fit["specialist_checks"])

    def test_budget_conversation(self):
        self.row["budget_concern"]=True
        self.assertEqual(self.match()["review"][0]["fit"]["action"],"Resolve budget")

    def test_required_specialist(self):
        for text in ["US market access","clinical trial monitoring","social sector","direct ownership of B2B accounts"]:
            self.row["check"]["note"]=text
            self.assertTrue(self.match()["review"][0]["fit"]["specialist_checks"])

    def test_partial_input(self):
        self.data["preview_only"]=True
        self.assertFalse(self.match()["shortlist"])
        self.row["description"]=""
        self.assertIsNone(self.match()["review"][0]["fit"]["score"])
        self.profile["profile_revision"]=3
        with self.assertRaises(ValueError):
            self.match()

    def test_shift_and_limits(self):
        self.filters["include_undisclosed"]=False
        self.assertFalse(self.match()["shortlist"])
        self.row["description"]+=" Salary 30 LPA. Night shift."
        self.assertFalse(self.match()["shortlist"])
