import unittest
from contextlib import nullcontext
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.northstar import apify_search as a

class Archive(unittest.TestCase):
    def test_private_import(self):
        with TemporaryDirectory() as tmp, patch.object(a,'BASE',Path(tmp)),patch.object(a,'ALERTS',Path(tmp)/'alerts'):
            pid=uuid4()
            app=FastAPI()
            a.register(app,lambda r:nullcontext((None,None,None,pid)),None)
            with TestClient(app) as c:
                rows=[dict(title='Operations',url='https://'+domain+'/jobs/123') for domain in ['linkedin.com','naukri.com','iimjobs.com']]
                rows.extend([dict(jobKey='abc123',jobTitle='Manager'),dict(url='https://fakeindeed.com/',title='invalid')])
                body=dict(rows=rows,profile_key=pid.hex)
                self.assertEqual(c.post('/apify/leads',json=body).json(),dict(added=4,skipped=1))
                self.assertEqual(c.post('/apify/leads',json=body).json()['added'],0)
                self.assertEqual({r['source'] for r in c.get('/apify/leads').json()['items']},set(a.PORTALS.values()))
                pid=uuid4()
                self.assertEqual(c.get('/apify/leads').json()['items'],[])
                self.assertEqual(c.post('/apify/leads',json=body).status_code,409)
