from unittest import TestCase
from backend.northstar.sheets import parse_activity


class ActivityTests(TestCase):
    def test_log(self):
        header=["Time IST","Agent","Module","Status","Result or current task","Run ID"]
        good=["2026-12-28 18:57:59","14","Tracker","Partial","Receipt found","NS-20261228-19-IST"]
        rows=[header,good,[],["bad",*good[1:]], [good[0],"88",*good[2:]],good[:3]+["Unknown",*good[4:]]]
        self.assertEqual(parse_activity(rows),[dict(agent="14",at="2026-12-28T18:57:59+05:30",
                         outcome="Partial",cloud=True,result="Cloud / Receipt found")])
    def test_no_header(self):
        with self.assertRaises(ValueError):
            parse_activity([["unrelated"]])
