import unittest,json,tempfile
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import urlparse,parse_qs
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.northstar import sheets

class TestRenew(unittest.TestCase):
    def test_same_workbook(self):
        pid=uuid4()
        @contextmanager
        def private(request):
            yield None,None,None,pid
        api=FastAPI()
        sheets.register(api,private)
        client=TestClient(api)
        with tempfile.TemporaryDirectory() as tmp,patch.object(sheets,'ROOT',Path(tmp)),patch.object(sheets,'protect',lambda b,*args:b),patch.object(sheets,'post',return_value=dict(refresh_token='new',access_token='mock')),patch.object(sheets.httpx,'get') as get:
            path=Path(tmp)/'.local'/'sheets'/(pid.hex+'.bin')
            data=dict(client=dict(client_id='test',client_secret='fake'),refresh='old',id='original',ids={'Activity':42},digest='old')
            sheets.save(path,data)
            for book in ['wrong','original']:
                url=client.post('/sheets/renew',json=dict(profile_key=pid.hex)).json()['url']
                self.assertEqual(urlparse(url).hostname,'accounts.google.com')
                state=parse_qs(urlparse(url).query)['state'][0]
                get.return_value.status_code=200
                get.return_value.json.return_value={'spreadsheetId':book}
                result=client.post('/sheets/finish',json=dict(profile_key=pid.hex,state=state,code='test'))
                if book=='wrong':
                    self.assertEqual(result.status_code,409)
                    self.assertEqual(json.loads(path.read_bytes()),data)
                else:
                    self.assertEqual(result.status_code,200)
                    data.pop('digest')
                    self.assertEqual(json.loads(path.read_bytes()),dict(data,refresh='new'))
