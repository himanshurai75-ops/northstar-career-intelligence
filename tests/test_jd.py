from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime, timezone
from contextlib import nullcontext
import httpx
from backend.northstar import posting, apify_search as search

class JD(TestCase):
    url='https://www.linkedin.com/jobs/view/123456789/'
    text='Manage hospital operations in India. '*35

    @patch('backend.northstar.posting.httpx.stream')
    def test_upgrade(self,stream):
        with TemporaryDirectory() as root, patch.object(search,'ALERTS',Path(root)):
            folder=Path(root)/'profile'
            row=dict(title='Hospital Operations Head India',url=self.url)
            now=datetime.now(timezone.utc)
            with patch.object(search,'verify',return_value={}):
                for r in (row,dict(row,jd=self.text),row):
                    search.import_results(folder,[r],now)
            self.assertEqual(posting.lookup(self.url+'?trk=test',folder),self.text.strip())
            stream.assert_not_called()

    @patch('backend.northstar.posting.httpx.stream')
    def test_public(self,stream):
        for html in ['<script type="application/ld+json">{"@type":"JobPosting","description":"'+self.text+'"}</script>',
                     '<div class="show-more-less-html__markup"><p>'+self.text+'</p></div>']:
            stream.return_value=nullcontext(httpx.Response(200,text=html))
            self.assertEqual(posting.lookup(self.url,None),self.text.strip())

    @patch('backend.northstar.posting.httpx.stream')
    def test_blocked(self,stream):
        self.assertFalse(posting.lookup('https://example.com/jobs/view/123456789/',None))
        stream.assert_not_called()
        for status in (403,302,200):
            stream.return_value=nullcontext(httpx.Response(status,text='Sign in. '*100))
            self.assertFalse(posting.lookup(self.url,None))

    @patch('backend.northstar.posting.httpx.stream')
    def test_full_length(self,stream):
        from backend.northstar.applications import Record
        text='Hospital operations and service delivery. '*1500+'Final requirement.'
        html='<div id="jobDescriptionText">'+text+'</div>'
        stream.return_value=nullcontext(httpx.Response(200,text=html))
        self.assertEqual(posting.lookup(self.url,None),text)
        with TemporaryDirectory() as root, patch.object(search,'ALERTS',Path(root)):
            folder=Path(root)/'profile'
            row=dict(title='Hospital Operations Head India',url=self.url,jd=text)
            with patch.object(search,'verify',return_value={}):
                search.import_results(folder,[row],datetime.now(timezone.utc))
            jd=posting.lookup(self.url,folder)
            record=Record(profile_key='a'*32,title=row['title'],url=self.url,jd=jd)
            self.assertEqual(Record.model_validate_json(record.model_dump_json()).jd,text)
            self.assertEqual(stream.call_count,1)
