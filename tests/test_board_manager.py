from datetime import datetime, timedelta, timezone
import unittest

from backend.northstar.worker import board_manager as b, verifier as v


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.url = 'https://jobs.example.org/job/123'
        self.alias = 'https://board.example.org/job/321'
        self.key = b.identity(self.url)
        self.strategy = dict(schema_version=1,profile_revision=1,channels=[],
            filters=dict(max_hours=72,salary_lpa=dict(minimum=20)),
            controls=dict(skip=[],hold=[],history_checked=True))
        self.raw = dict(company='Example',title='Director',url=self.alias,identity=b.identity(self.alias),
                        sources=[],verified=True)
        self.check = dict(source=self.alias,company='Example',employer_url=self.url,checked=self.now,
                          original=self.now-timedelta(hours=5),note='test',status='listed',control='form',jd_seen=True)
        self.fit = dict(score=89,coverage=90,budget_hold=False,specialist_checks=[],action='Check scope')
        self.match = dict(identity=self.raw['identity'],url=self.url,fit=self.fit,vacancy='verified')
        self.matches = dict(schema_version=1,history_checked=True,shortlist=[self.match],review=[],withheld=[])
        self.v = dict(schema_version=1,history_checked=True,backlog_count=0,verified=[self.raw],
                      **{k:[] for k in ('coverage','signals','previously_closed','review','closed','suppressed',
                                       'held','risk','below_range','older','duplicates')})

    def build(self,**kw):
        self.raw['check']=v.Check(**self.check).model_dump(mode='json')
        return b.build(self.strategy,self.v,self.matches,self.now,**kw)

    def test_expiry(self):
        data=self.build()
        self.assertEqual(data['rows'][0]['lane'],'feed')
        later=self.now+timedelta(hours=12,minutes=1)
        self.assertEqual(b.project(data,{},set(),later)['rows'][0]['lane'],'review')
        self.assertEqual(data['rows'][0]['lane'],'feed')
        self.check['original']=self.now-timedelta(hours=71)
        self.assertEqual(b.project(self.build(),{},set(),self.now+timedelta(hours=2))['rows'][0]['lane'],'review')

    def test_skip_alternate(self):
        self.assertFalse(self.build(skip=[self.key])['rows'])
        self.assertFalse(b.project(self.build(),{},{self.raw['identity']},self.now)['rows'])

    def test_overlay(self):
        for stage,notes,lane in [('Interested','','saved'),('Applied','','applications'),
                                  ('On Hold','[Application window closed - Outreach] ','outreach'),
                                  ('On Hold','other','applications')]:
            apps={self.key:dict(stage=stage,notes=notes,resume='secret',email='secret')}
            out=b.project(self.build(),apps,set(),self.now)
            self.assertNotIn('secret',str(out))
            self.assertEqual([x['lane'] for x in out['rows']],[lane])

    def test_preview_and_review(self):
        self.matches['preview_only']=True
        self.assertEqual(self.build()['rows'][0]['lane'],'review')
        self.matches.update(preview_only=False,shortlist=[],review=[self.match])
        self.assertEqual(self.build()['rows'][0]['lane'],'review')

    def test_closure_wins(self):
        self.v['previously_closed']=[dict(self.raw,identity=self.key,url=self.url)]
        self.assertEqual([r['lane'] for r in self.build()['rows']],['outreach'])

    def test_no_high_score_override(self):
        self.check.update(original=None,repost=True)
        self.assertEqual(self.build()['rows'][0]['lane'],'review')
        self.check.update(concern=True)
        self.assertFalse(self.build()['rows'])

    def test_destination_change(self):
        self.match['url']='https://wrong.example.org/'
        with self.assertRaises(ValueError):
            self.build()
