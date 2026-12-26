"""Read only the job-specific sections of recognised public listings."""
from html.parser import HTMLParser
import json
import re
import httpx
from .discovery import clean
from .alerts import link


class Posting(HTMLParser):
    def __init__(self):
        super().__init__()
        self.script = False
        self.depth = 0
        self.parts = []
        self.jobs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'script':
            self.script = attrs.get('type') == 'application/ld+json'
        if tag == 'div':
            if self.depth:
                self.depth += 1
            elif ('show-more-less-html__markup' in (attrs.get('class') or '').split()
                  or attrs.get('id') == 'jobDescriptionText'):
                self.depth = 1

    def handle_endtag(self, tag):
        if tag == 'script':
            self.script = False
        if tag == 'div' and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.script:
            try:
                doc = json.loads(data)
            except (ValueError, RecursionError):
                return
            nodes = doc.get('@graph',[doc]) if isinstance(doc,dict) else doc
            if isinstance(nodes,list):
                for item in nodes:
                    if isinstance(item,dict) and item.get('@type') == 'JobPosting':
                        self.jobs.append(item)
        elif self.depth:
            self.parts.append(data)

    def result(self, key):
        if len(self.jobs) > 1:
            return ''
        if self.jobs:
            job = self.jobs[0]
            if job.get('url'):
                try:
                    if link(job['url'])[:2] != key:
                        return ''
                except (TypeError, ValueError, AttributeError):
                    return ''
            if isinstance(job.get('description'),str):
                return max(clean(job['description']),clean(' '.join(self.parts)),key=len)
        return clean(' '.join(self.parts))


def lookup(url, folder):
    from .alerts import read_alerts
    try:
        board, ref, direct = link(url)
    except ValueError:
        return ''
    if board not in ('LinkedIn Jobs','Indeed','Naukri','iimjobs','Glassdoor'):
        return ''
    if folder:
        for row in read_alerts(folder,{})[0]:
            if (row['url'] == direct and row.get('has_jd') and len(row['description'].strip()) >= 100
                    and len(row['description']) not in (20000,40000) and not row['description'].rstrip().endswith(('...', '…'))):
                return row['description']
    # link() accepts only HTTPS board domains and canonical job paths.
    try:
        with httpx.stream('GET', direct, timeout=6, follow_redirects=False, trust_env=False) as response:
            if response.status_code != 200:
                return ''
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body)+len(chunk)>3000000:
                    return ''
                body.extend(chunk)
        parser = Posting()
        parser.feed(body.decode('utf8','replace'))
        parser.close()
        text = parser.result((board,ref))
        return text if len(text)>=100 else ''
    except (httpx.HTTPError,ValueError,AssertionError):
        return ''
