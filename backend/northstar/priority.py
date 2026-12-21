"""Fail-closed priority eligibility; feed presence is not application verification."""
import re
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from threading import Lock
from urllib.parse import urlsplit

import httpx

TTL = 900
CLOSURE = re.compile(r"\b(?:no more applications (?:are being |are )?accepted|no longer (?:hiring|available|accepting|taking applications)|not accepting applications|(?:job|listing|posting|vacancy|position|applications?|role|application window|application deadline) (?:is |are |has |have |been |now )*(?:closed|expired|filled|passed|removed)|applications? paused)\b", re.I)
LEADERSHIP = re.compile(r"\b(?:head|director|lead|manager|chief|coo|vp|avp|administrator|president)\b", re.I)
FUNCTION = re.compile(r"\b(?:ops|operations?|telehealth|telemedicine|service delivery|customer (?:success|experience|support|service)|patient (?:experience|services)|clinic|workforce|program(?:me)? management|chief of staff|coo|operational excellence)\b", re.I)
EXCLUDED = re.compile(r"\b(?:intern|trainee|junior|assistant manager|sales|marketing|finance|accounting|pharma|pharmaceuticals?|clinical trials?|engineering|human resources|hr|recruitment|product management|logistics|warehouse|manufacturing|gtm|quality assurance)\b", re.I)
_cache = {}
_lock = Lock()


def clock(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt if dt.tzinfo else None
    except (AttributeError, ValueError, TypeError):
        return None


def closed(job):
    return (job.get('vacancy_status') == 'closed' or job.get('closed') is True or job.get('isExpired') is True
            or job.get('acceptingApplications') is False or job.get('isActive') is False
            or job.get('listed') is False or bool(CLOSURE.search(' '.join(
                str(job.get(k) or '') for k in ('title','description','evidence')))))


def fit(job, now):
    posted = clock(job.get('published'))
    d = job.get('dimensions') or {}
    def fraction(k):
        return d.get(k, {}).get('fraction')
    title = job.get('title') or ''
    return bool(job.get('active') is True and not closed(job)
                and posted and 0 <= (now-posted).total_seconds() <= 72*3600
                # Ashby publication can be a repost, not an original date.
                and job.get('source') != 'Ashby'
                and (job.get('score') or 0) >= 80 and (job.get('coverage') or 0) >= 70
                and all((fraction(k) or 0) >= minimum for k,minimum in
                        [('Role',.55),('Function',.5),('Industry',1),('Location',1)])
                and all(fraction(k) != 0 for k in ('Pay','Experience'))
                and LEADERSHIP.search(title) and FUNCTION.search(title) and not EXCLUDED.search(title))


def target(job):
    """Only exact known ATS requisition paths; no redirects or credentialed requests."""
    try:
        u = urlsplit(job['url'])
        if u.scheme != 'https' or u.netloc != u.hostname or u.query and len(u.query)>1000:
            return None
        p = u.path.rstrip('/')
        if u.hostname in ('boards.greenhouse.io','job-boards.greenhouse.io') and re.fullmatch(r'/[a-zA-Z0-9_-]+/jobs/\d+',p):
            return f'https://{u.hostname}{p}'
        if u.hostname == 'jobs.lever.co' and re.fullmatch(r'/[a-zA-Z0-9_-]+/[a-zA-Z0-9-]+',p):
            return f'https://{u.hostname}{p}/apply'
    except (KeyError, ValueError, TypeError):
        pass
    return None


class Form(HTMLParser):
    def __init__(self):
        super().__init__()
        self.visible = []
        self.hidden = 0
        self.form = None
        self.forms = []
        self.jsonld = False
        self.structured = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('script','style','template'):
            self.hidden += 1
        if tag == 'script':
            self.jsonld = a.get('type') == 'application/ld+json'
        if self.hidden:
            return
        if tag == 'form':
            self.form = set()
        if self.form is not None and 'disabled' not in a:
            if tag == 'input' and a.get('type') == 'email':
                self.form.add('email')
            if tag == 'input' and a.get('type') == 'file' and re.search('resume|cv',str(a.get('name',''))+' '+str(a.get('id','')),re.I):
                self.form.add('resume')
            if tag in ('button','input') and a.get('type') == 'submit':
                self.form.add('submit')
    def handle_endtag(self, tag):
        if tag in ('script','style','template'):
            self.hidden = max(0,self.hidden-1)
        if tag == 'script':
            self.jsonld = False
        if tag == 'form' and self.form is not None:
            self.forms.append(self.form)
            self.form = None
    def handle_data(self, data):
        if self.jsonld:
            try:
                doc = json.loads(data)
                self.structured.extend(doc if isinstance(doc,list) else doc.get('@graph',[doc]) if isinstance(doc,dict) else [])
            except (ValueError, RecursionError):
                pass
        elif not self.hidden:
            self.visible.append(data)


def inspect(job, fetch=None, now=None):
    now = now or datetime.now(timezone.utc)
    url = target(job)
    if not url:
        return 'review'
    try:
        if fetch:
            status, body = fetch(url)
        else:
            with httpx.stream('GET',url,timeout=4,follow_redirects=False,trust_env=False,
                              headers={'User-Agent':'Northstar public vacancy check'}) as r:
                status = r.status_code
                chunks = bytearray()
                if status == 200:
                    for part in r.iter_bytes():
                        chunks.extend(part)
                        if len(chunks)>1000000:
                            return 'review'
                body = chunks.decode('utf8','replace')
        if status in (404,410):
            return 'closed'
        if status != 200:
            return 'review'
        parser = Form()
        parser.feed(body)
        visible = ' '.join(' '.join(parser.visible).lower().split())
        if CLOSURE.search(visible):
            return 'closed'
        for item in parser.structured:
            if isinstance(item,dict) and item.get('@type') == 'JobPosting' and item.get('validThrough'):
                deadline = clock(item['validThrough'])
                if deadline is None:
                    return 'review'
                if deadline <= now:
                    return 'closed'
        title = ' '.join(job['title'].lower().split())
        if title in visible and any({'email','resume','submit'} <= f for f in parser.forms):
            return 'verified_open'
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        pass
    return 'review'


def annotate(result, now=None, refresh=False, fetch=None):
    now = now or datetime.now(timezone.utc)
    jobs = result['jobs']
    pending = []
    def key(j):
        return (target(j),j.get('title'),j.get('company'))
    def cached(j):
        with _lock:
            entry = _cache.get(key(j))
        return entry if entry and 0 <= (now-entry[0]).total_seconds() <= TTL else None
    if refresh:
        pending = [j for j in jobs if fit(j,now) and target(j) and not cached(j)][:6]
        def check(j):
            return key(j),(now,inspect(j,fetch,now))
        with ThreadPoolExecutor(max_workers=3) as pool:
            for k,entry in pool.map(check,pending):
                with _lock:
                    if len(_cache)>1024:
                        _cache.clear()
                    _cache[k] = entry
    for j in jobs:
        entry = cached(j)
        status = 'closed' if closed(j) else entry[1] if entry else 'review'
        if status == 'closed':
            j['active'] = False
        j['vacancy_status'] = status
        j['vacancy_checked_at'] = entry[0].isoformat() if entry else None
        j['priority_eligible'] = status == 'verified_open' and fit(j,now)
    return result
