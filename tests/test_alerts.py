import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4
from backend.northstar import alerts as mod


class Alerts(unittest.TestCase):
    def test_link_safety(self):
        self.assertEqual(mod.link('https://in.indeed.com/rc/clk/dl?jk=12345678&uid=secret')[-1],
                         'https://in.indeed.com/viewjob?jk=12345678')
        self.assertEqual(mod.link('https://cm.iimjobs.com?redirect=https%3A%2F%2Fwww.iimjobs.com%2Fj%2Fexample-12345%3Ft%3Dsecret')[-1],
                         'https://www.iimjobs.com/j/example-12345')
        self.assertEqual(mod.link('https://www.naukri.com/jd/job-listings-example-1234567890?tracking=1')[-1],
                         'https://www.naukri.com/job-listings-example-1234567890')
        with self.assertRaises(ValueError):
            mod.link('https://www.linkedin.com.invalid/jobs/view/123456789')
        self.assertFalse(mod.valid_feed('https://www.google.com/alerts/feeds/123/456?url=x'))
        self.assertTrue(mod.valid_feed('https://www.google.com/alerts/feeds/123/456'))

    def test_eml(self):
        raw=b'From: Job Alerts <jobalerts-noreply@linkedin.com>\nSubject: Job alert\nDate: Fri, 11 Dec 2026 01:00:00 +0000\nContent-Type: text/html\n\n<a href="https://www.linkedin.com/comm/jobs/view/123456789/?x=abc">Head of Operations</a>'
        self.assertEqual(list(mod.extract_eml(raw.replace(b'Job alert',b'Your application'))),[])
        with TemporaryDirectory() as d:
            for name in ('a.eml','b.eml'):
                (Path(d)/name).write_bytes(raw)
            rows,bad=mod.read_alerts(Path(d),{'roles':['Head of Operations']})
            self.assertEqual((len(rows),bad),(1,0))
            self.assertEqual(rows[0]['terms'],['Head of Operations'])
            self.assertNotIn('abc',rows[0]['url'])

    def test_atom(self):
        raw=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>We are hiring</title><link href="https://www.google.com/url?url=https%3A%2F%2Fwww.linkedin.com%2Fposts%2Fdemo-activity-1234567890123456-abc"/></entry></feed>'
        self.assertEqual(mod.link(next(mod.atom(raw))['url'])[0],'LinkedIn Posts')
        with self.assertRaises(ValueError):
            list(mod.atom(b'<!DOCTYPE feed>'+raw))

    def test_owner_only(self):
        with TemporaryDirectory() as d, patch.object(mod,'LOCAL',Path(d)),patch.object(mod,'ALERTS',Path(d)/'alerts'):
            seed=Path(d)/'first-profile.json'
            seed.write_text('{"name":"Example"}')
            batch=Path(d)/'alerts-20261214.json'
            batch.write_text('[]')
            conn=Mock()
            record=(uuid4(),{'name':'Example'},datetime.now(timezone.utc)-timedelta(days=1))
            for rows in ([record,record],[],[(record[0],{},record[2])]):
                conn.execute.return_value.fetchall.return_value=rows
                mod.bind_initial(conn)
                self.assertTrue(batch.exists())
            conn.execute.return_value.fetchall.return_value=[record]
            mod.bind_initial(conn)
            self.assertTrue((mod.ALERTS/record[0].hex/batch.name).exists())
