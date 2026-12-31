import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from backend.northstar import gmail_intake as g,sheets
from backend.northstar.alerts import link

class GmailIntakeTests(unittest.TestCase):
    def row(self,src,ref,url,jd=''):
        return ['2026-12-20 10:00:00',src,'Head of Operations','Health','Mumbai',url,jd,'Preview',src+':'+ref]

    def test_digest_quality(self):
        rows=[self.row('LinkedIn Jobs',str(i),'https://www.linkedin.com/jobs/view/'+str(i),'Operations '*70) for i in range(12345678,12345682)]
        rows[-1][2]='Director and 12 more jobs for you'
        records,skipped=g.parse([g.HEADER]+rows)
        self.assertEqual((len(records),skipped),(4,0))
        for r in records.values():
            self.assertTrue(r['needsReview'])
            self.assertIsNone(g.rated(r,None)['score'])
        records,_=g.parse([g.HEADER]+rows[:1]*3)
        self.assertFalse(next(iter(records.values()))['needsReview'])

    def test_five_sources(self):
        rows=[self.row('LinkedIn Jobs','12345678','https://www.linkedin.com/comm/jobs/view/12345678/?trackingId=example'),
              self.row('Indeed','abcdef0123','https://in.indeed.com/rc/clk/dl?vjk=abcdef0123'),
              self.row('Naukri','123456789','https://www.naukri.com/jd/job-listings-head-123456789'),
              self.row('iimjobs','123456','https://cm.iimjobs.com/?redirect=https%3A%2F%2Fwww.iimjobs.com%2Fone-click-apply%3FjobId%3D123456%26jsAuth%3Dexample'),
              self.row('Glassdoor','123456789','https://www.glassdoor.co.in/partner/jobListing.htm?jobListingId=123456789&guid=example')]
        parsed,sk=g.parse([g.HEADER]+rows+rows)
        self.assertEqual((len(parsed),sk),(5,0))
        for row in parsed.values():
            self.assertNotIn('example',row['url'])
            self.assertNotIn('apply',row['url'])
            self.assertIsNone(g.rated(row,g.Profile(name='Candidate'))['score'])
    def test_no_invented_fit(self):
        url='https://www.linkedin.com/jobs/view/12345678/'
        r=self.row('LinkedIn Jobs','12345678',url,'Manage healthcare operations and patient care. '*15)
        bad=r.copy()
        bad[8]='LinkedIn Jobs:22222222'
        items,sk=g.parse([g.HEADER,r,bad])
        self.assertEqual(sk,1)
        fit=g.rated(items[r[8]],g.Profile(name='Candidate',functions=['Healthcare Operations'],industries=['Healthcare'],roles=['Head of Operations']))
        self.assertLessEqual(fit['score'],fit['coverage'])
        self.assertGreater(fit['score'],0)
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            g.save(folder,[g.HEADER,r])
            r[6]='Short snippet'
            g.save(folder,[g.HEADER,r])
            self.assertTrue(g.load(folder/'intake.cache')['rows'][r[8]]['jd'])
        with self.assertRaises(ValueError):link('https://www.glassdoor.com.example.org/partner/jobListing.htm?jobListingId=123456789')

    def test_paired_tab(self):
        with tempfile.TemporaryDirectory() as d,patch.object(sheets,'save'),patch.object(sheets.httpx,'get') as get,patch.object(sheets,'post') as post:
            path=Path(d)/'profile.bin'
            path.with_suffix('.intake-tab').write_text('{"book":"test","tab":123}')
            get.return_value.json.return_value={'sheets':[{'properties':{'sheetId':123,'title':'Gmail Scores'}}]}
            data={'id':'test','ids':{}}
            sheets.ensure_tabs(path,data,{'Gmail Scores':[]},{})
            self.assertEqual(data['ids']['Gmail Scores'],123)
            post.assert_not_called()

