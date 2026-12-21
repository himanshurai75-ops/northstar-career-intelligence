import unittest
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree
from backend.northstar.applications import Record,document,identity,tailor,write_letter


class Applications(unittest.TestCase):
    def setUp(self):
        self.cv='\n'.join(['Candidate','Leader','Contact','EXECUTIVE PROFILE','Summary',
            'KEY RESULTS','• Improved scheduling','• Improved clinic growth',
            'CORE COMPETENCIES','Roster planning | Clinic management',
            'PROFESSIONAL EXPERIENCE','Company | 2021–2026','• Clinic management',
            '• Workforce planning','OTHER ROLES','TECHNOLOGY & DIGITAL OPERATIONS'])
        self.body=Record(profile_key='test',title='Clinic Lead',company='Example',
                         url='https://example.org/job')

    def test_templates(self):
        for template in ['Executive','Compact','ATS']:
            draft=tailor(self.cv,self.body.title,'Clinic growth and management. Must know Kubernetes.',template)
            self.assertEqual(draft['focus'][0],'Clinic management')
            self.assertNotIn('Kubernetes',draft['resume'])
            self.assertIn('2021–2026',draft['resume'])
            with ZipFile(BytesIO(document(draft['resume'],template))) as z:
                for path in z.namelist():
                    ElementTree.fromstring(z.read(path))

    def test_duplicate_key(self):
        self.assertEqual(identity('https://in.linkedin.com/jobs/view/12345678/?trk=123'),
                         identity('https://www.linkedin.com/jobs/view/12345678/'))

    def test_no_invented_history(self):
        self.assertFalse(write_letter(self.cv,self.body,'clinics',{})['letter'])
