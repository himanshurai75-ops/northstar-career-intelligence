import unittest
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from backend.northstar.account import Profile
from backend.northstar.discovery import BOARDS,normalize,merge,scan,safe
from backend.northstar.matching import ranked,score

class Discovery(unittest.TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.p=Profile(name='Test',years=17,roles=['Director'],industries=['Wellness'],
            locations=['Bengaluru'],functions=['Customer Success'],skills=['Service delivery'],min_lpa=25,max_lpa=40)
        self.raw=dict(id=1,title='Director Customer Success',location={'name':'Bangalore, India'},
            absolute_url='https://job-boards.greenhouse.io/example/jobs/1',content='Service delivery 15+ years')
        self.j=merge(BOARDS[0],[self.raw],[],self.now.isoformat())[0]

    def result(self,rows,error=None):
        return ranked({'zenoti':dict(jobs=rows,error=error)},self.p,self.now)['jobs']

    def test_closed_source_overrides_duplicate(self):
        for flag in [dict(acceptingApplications=False),dict(isExpired=True),dict(status='closed')]:
            shut=merge(BOARDS[0],[dict(self.raw,**flag)],[],self.now.isoformat())[0]
            for rows in ([self.j,shut],[shut,self.j]):
                result=self.result(rows)[0]
                self.assertFalse(result['active'])
                self.assertEqual(result['vacancy_status'],'closed')

    def test_salary(self):
        self.assertEqual(score(self.j,self.p)['coverage'],90)
        self.assertEqual(score(self.j,self.p)['score'],100)
        self.assertEqual(score(dict(self.j,description='Service delivery 15+ years 10 LPA'),self.p)['score'],90)
        self.p.include_undisclosed=False
        self.assertEqual(self.result([self.j]),[])

    def test_dates(self):
        self.assertIsNone(normalize(BOARDS[0],dict(self.raw,updated_at=self.now.isoformat()))['published'])
        self.assertEqual(self.result([self.j])[0]['bucket'],3)
        for hours,expected in [(24,0),(25,1),(72,1),(73,2)]:
            j=dict(self.j,published=(self.now-timedelta(hours=hours)).isoformat())
            self.assertEqual(self.result([j])[0]['bucket'],expected)

    def test_status(self):
        self.assertTrue(self.result([self.j])[0]['active'])
        self.assertFalse(self.result([self.j],'timeout')[0]['active'])
        self.assertFalse(self.result([dict(self.j,verified=(self.now-timedelta(days=2)).isoformat())])[0]['active'])
        missing=merge(BOARDS[0],[],[self.j],self.now.isoformat())
        self.assertFalse(self.result(missing)[0]['active'])
        self.assertEqual(len(merge(BOARDS[0],[self.raw,self.raw],missing,self.now.isoformat())),1)

    def test_duplicates(self):
        dup=dict(self.j,key='2',url=self.j['url']+'?utm_source=test')
        diff=dict(self.j,key='3',url=self.j['url']+'3')
        self.assertEqual(len(self.result([self.j,dup,diff])),2)

    def test_connectors(self):
        by_source={board[0]:board for board in BOARDS}
        link='https://jobs.lever.co/example/1'
        self.assertIsNone(normalize(by_source['Greenhouse'],dict(self.raw,location={'name':'Indianapolis, US'})))
        self.assertFalse(safe('javascript:invalid'))
        lever=dict(id='1',text='Lead',categories={'location':'Bengaluru'},hostedUrl=link,applyUrl=link+'/apply')
        self.assertEqual(normalize(by_source['Lever'],lever)['apply'],link+'/apply')
        ash=dict(title='Head',location='India',jobUrl='https://jobs.ashbyhq.com/example/1',publishedAt=self.now.isoformat())
        self.assertIsNone(normalize(by_source['Ashby'],dict(ash,isListed=False)))
        self.assertTrue(normalize(by_source['Ashby'],ash)['published'])
        smart=dict(id='123',name='Director',location=dict(city='Mumbai',country='in'))
        self.assertIn('123',normalize(by_source['SmartRecruiters'],smart)['url'])

    def test_failure_retains(self):
        with patch('backend.northstar.discovery.download',side_effect=TimeoutError):
            item=scan(BOARDS[0],{'jobs':[self.j]})
        self.assertTrue(item['error'])
        self.assertEqual(item['jobs'],[self.j])

    def test_profile_recalculation(self):
        self.p.roles=['VP']
        self.assertLess(score(self.j,self.p)['score'],100)

    def test_end_to_end_cache(self):
        import tempfile
        from pathlib import Path
        from backend.northstar import discovery as d
        with patch.object(d.httpx,'Client'), tempfile.TemporaryDirectory(dir='.local') as path, patch.object(d,'CACHE',Path(path)/'tmp.json'), patch.object(d,'BOARDS',[BOARDS[0]]):
            with patch.object(d,'download',return_value=[self.raw]):
                d.cycle()
            first=ranked(d.snapshot(),self.p)
            self.assertTrue(first['jobs'][0]['active'])
            with patch.object(d,'download',side_effect=TimeoutError):
                d.cycle()
            failed=ranked(d.snapshot(),self.p)
            self.assertFalse(failed['jobs'][0]['active'])
            self.assertEqual(failed['jobs'][0]['first_seen'],first['jobs'][0]['first_seen'])

    def test_http_contracts(self):
        import httpx
        from backend.northstar.discovery import download
        fixtures={'boards-api.greenhouse.io':{'jobs':[self.raw]},'api.lever.co':[self.raw],
                  'api.ashbyhq.com':{'jobs':[self.raw]},'api.smartrecruiters.com':{'totalFound':1,'content':[self.raw]}}
        def respond(req):
            self.assertEqual(req.method,'GET')
            self.assertNotIn('authorization',req.headers)
            self.assertNotIn('cookie',req.headers)
            return httpx.Response(200,json=fixtures[req.url.host])
        with httpx.Client(transport=httpx.MockTransport(respond)) as c:
            for i in (0,5,7,-1):
                self.assertEqual(download(c,BOARDS[i]),[self.raw])

    def test_incidental_function(self):
        j=dict(self.j,title='Director Product Marketing',description='Partner with customer success. 15+ years')
        result=score(j,self.p)
        self.assertEqual(result['dimensions']['Function']['fraction'],0)
        self.assertLess(result['score'],80)

    def test_workable(self):
        board=next(b for b in BOARDS if b[0]=='Workable')
        r=dict(shortcode='TEST01',title='Head of Operations',location={'country_code':'IN'},
               shortlink='https://apply.workable.com/j/TEST01/',created_at=self.now.isoformat())
        j=normalize(board,r)
        self.assertIsNone(j['published'])
        self.assertEqual(j['location'],'India')
        self.assertIsNone(normalize(board,dict(r,state='closed')))

    def test_workable_redirect(self):
        import httpx
        from backend.northstar.discovery import get
        for target in ('https://apply.workable.com/api/accounts/2070health','https://workable.com.example.org/api','http://www.workable.com/unsafe'):
            def handle(req):
                if req.url.host=='www.workable.com':
                    return httpx.Response(302,headers={'location':target})
                return httpx.Response(200,json={'jobs':[]})
            with httpx.Client(transport=httpx.MockTransport(handle)) as c:
                if target.startswith('https://apply.'):
                    self.assertEqual(get(c,'https://www.workable.com/api/accounts/2070health'),{'jobs':[]})
                else:
                    with self.assertRaises(ValueError):
                        get(c,'https://www.workable.com/api/accounts/2070health')
