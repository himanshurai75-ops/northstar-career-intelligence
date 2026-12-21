import unittest
from datetime import datetime,timezone,timedelta
from backend.northstar import priority

FORM='<h1>Head of Operations</h1><form><input type="email"><input type="file" name="resume"><button type="submit">Apply</button></form>'

class Priority(unittest.TestCase):
    def setUp(self):
        priority._cache.clear()
        self.now=datetime.now(timezone.utc)
        self.job=dict(title='Head of Operations',company='Test',source='Greenhouse',
            url='https://job-boards.greenhouse.io/test/jobs/123',active=True,listed=True,
            published=(self.now-timedelta(hours=2)).isoformat(),score=95,coverage=90,
            dimensions={k:dict(fraction=1) for k in ['Role','Function','Industry','Location']})
    def annotate(self, changes=None, body=FORM, status=200, refresh=True):
        j=dict(self.job,**(changes or {}))
        return priority.annotate({'jobs':[j]},self.now,refresh,lambda _: (status,body))['jobs'][0]
    def test_positive_and_cache(self):
        self.assertFalse(self.annotate(refresh=False)['priority_eligible'])
        self.assertTrue(self.annotate()['priority_eligible'])
        self.assertTrue(self.annotate(refresh=False)['priority_eligible'])
        self.now+=timedelta(minutes=16)
        self.assertFalse(self.annotate(refresh=False)['priority_eligible'])
    def test_closures(self):
        for phrase in ('No more applications accepted','Applications are now closed','Job has expired'):
            priority._cache.clear()
            self.assertEqual(self.annotate(body=FORM+phrase)['vacancy_status'],'closed')
            self.assertFalse(self.annotate({'description':phrase})['priority_eligible'])
        for status in (404,410):
            priority._cache.clear()
            self.assertEqual(self.annotate(status=status)['vacancy_status'],'closed')
    def test_review_only(self):
        for body,status in [('Apply now',200),(FORM.replace('type="submit"','type="submit" disabled'),200),(FORM,302),(FORM,403),(FORM,500)]:
            priority._cache.clear()
            self.assertFalse(self.annotate(body=body,status=status)['priority_eligible'])
    def test_eligibility(self):
        for changes in ({'published':None},{'published':(self.now-timedelta(days=4)).isoformat()},
                        {'title':'Head of Sales Operations'},{'score':79},{'coverage':69},
                        {'dimensions':{'Function':{'fraction':1}}},{'listed':False},
                        {'source':'Ashby'},{'url':'https://job-boards.greenhouse.io.evil.test/test/jobs/123'}):
            priority._cache.clear()
            self.assertFalse(self.annotate(changes)['priority_eligible'],changes)
    def test_expired_deadline(self):
        body=FORM+'<script type="application/ld+json">{"@type":"JobPosting","validThrough":"2020-01-01T00:00:00Z"}</script>'
        self.assertEqual(self.annotate(body=body)['vacancy_status'],'closed')
