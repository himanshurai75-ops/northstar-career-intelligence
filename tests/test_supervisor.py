from unittest import TestCase
from unittest.mock import MagicMock
from datetime import datetime
from backend.northstar.worker import supervisor as s


class SupervisorTests(TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.conn.info.transaction_status = 0
        self.args = self.conn, "00000000-0000-4000-8000-000000000001", "run"
        self.row = self.conn.execute.return_value.fetchone

    def test_slot(self):
        with self.assertRaises(ValueError):
            s.enqueue(*self.args, datetime.now())

    def test_route(self):
        for i,agent in enumerate(s.ROUTE):
            self.row.return_value = i,1,{}
            state = s.finish(*self.args,"token",refs=["scan-zero"])
            self.assertEqual(state,"done" if agent=="15" else "ready")
            values = self.conn.execute.call_args.args[1]
            self.assertEqual(values[1],min(i+1,6))
            self.assertEqual(values[3].obj,{agent:["scan-zero"]})

    def test_failures(self):
        for reason,n,state in [("access",1,"blocked"),("invalid",1,"blocked"),
                               ("transient",1,"ready"),("transient",3,"blocked")]:
            self.row.return_value = 2,n,{}
            self.assertEqual(s.finish(*self.args,"token",failure=reason),state)
            self.assertEqual(self.conn.execute.call_args.args[1][1],2)

    def test_missing_evidence(self):
        for refs in (None,[],[" "],"misformatted"):
            with self.assertRaises(ValueError):
                s.finish(*self.args,"token",refs=refs)

    def test_replay(self):
        self.row.return_value = None
        with self.assertRaises(ValueError):
            s.finish(*self.args,"expired",refs=["scan"])

    def test_wrong_agent(self):
        self.row.return_value = "profile",0,"ready",0,{}
        self.assertIsNone(s.claim(*self.args,"04"))

    def test_timeout_limit(self):
        self.row.return_value = "profile",1,"running",3,{}
        self.assertIsNone(s.claim(*self.args,"02"))
        self.assertIn("blocked",self.conn.execute.call_args.args[0])
