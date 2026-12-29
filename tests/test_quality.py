import unittest
from datetime import timedelta
from tests import test_board_manager as fixtures
from backend.northstar.worker import quality as q


class TestQuality(unittest.TestCase):
    def setUp(self):
        case=fixtures.BoardTest()
        case.setUp()
        self.now=case.now
        self.board=case.build()
        self.data=case.v
        self.rules=[dict(mode="only",traits={"company":"example"},reasons=["Role"])]

    def audit(self,prior=None):
        return q.audit(self.board,self.board,self.data,self.rules,prior or {},self.now)

    def test_pending(self):
        self.assertEqual(q.apply(self.board,None)["rows"][0]["lane"],"review")
        self.assertEqual(q.apply(self.board,self.audit())["rows"][0]["lane"],"feed")

    def test_lower_and_hide(self):
        self.rules[0]["mode"]="lower"
        self.assertTrue(q.apply(self.board,self.audit())["rows"][0]["lowered"])
        self.rules[0]["mode"]="hide"
        self.assertFalse(q.apply(self.board,self.audit())["rows"])
        self.rules[0]["traits"]["location"]="unrelated"
        self.assertTrue(self.audit()["allowed"])

    def test_changed_destination(self):
        expected=dict(self.board,rows=[dict(self.board["rows"][0],url="https://other.example.org")])
        self.assertTrue(q.audit(self.board,expected,self.data,[],{},self.now)["rejected"])

    def test_expired(self):
        self.now+=timedelta(hours=13)
        self.assertFalse(self.audit()["allowed"])

    def test_repeated(self):
        self.board["coverage"]=[dict(source="ATS",status="failed")]
        prior=self.audit()
        self.assertEqual(self.audit(prior)["recurring"],["ATS"])
        self.board["coverage"][0]["status"]="cached"
        self.assertFalse(self.audit(prior)["recurring"])

    def test_duplicate(self):
        self.board["rows"]*=2
        self.assertFalse(self.audit()["allowed"])
