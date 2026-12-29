import re
from datetime import datetime, timezone
from urllib.parse import urlsplit, parse_qs, urlencode
from uuid import uuid4, UUID
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, AwareDatetime, field_validator
from backend.northstar.account import Strict


class Lead(Strict):
    profile_key: str
    url: str = Field(max_length=2048)
    evidence: str = Field(min_length=3,max_length=5000)
    author_name: str = Field(default='',max_length=140)
    published_at: AwareDatetime | None = None
    kind: Literal['Auto','Hiring post','Referral','Expansion','Other signal']='Auto'


    @field_validator('published_at',mode='before')
    @classmethod
    def parse_published(cls,value):
        # FastAPI decodes JSON into Python strings before strict validation.
        if isinstance(value,str):
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})',value):
                raise ValueError('Expected a timestamp with timezone')
            return datetime.fromisoformat(value.replace('Z','+00:00'))
        return value


class Stage(Strict):
    profile_key: str
    stage: Literal['Review','Shortlisted','Contacted','Archived']


def identify(url):
    if any(c.isspace() or c=='\\' for c in url):
        raise ValueError()
    u=urlsplit(url)
    host=(u.hostname or '').lower()
    if u.scheme!='https' or u.netloc.lower()!=host:
        raise ValueError()
    path=u.path.rstrip('/')
    q=parse_qs(u.query)
    source=key=''
    if host in ('linkedin.com','www.linkedin.com','in.linkedin.com'):
        post=re.fullmatch(r'/posts/[\w%.-]*?(?:activity|share|ugcPost)-(\d{10,22})(?:-[\w-]+)?|/feed/update/urn:li:(?:activity|share|ugcPost):(\d{10,22})',path)
        job=re.fullmatch(r'/jobs/view/(?:[\w%.-]+-)?(\d{6,18})',path)
        if post:
            return 'LinkedIn Posts',post[1] or post[2],'https://www.linkedin.com'+path
        if job:
            return 'LinkedIn Jobs',job[1],'https://www.linkedin.com/jobs/view/'+job[1]+'/'
    elif host in ('in.indeed.com','indeed.com','www.indeed.com') and path in ('/viewjob','/m/viewjob'):
        key=q.get('jk',[''])[0]
        if re.fullmatch('[a-zA-Z0-9]{8,32}',key):
            return 'Indeed',key,'https://'+host+'/viewjob?'+urlencode({'jk':key})
    elif host in ('glassdoor.co.in','www.glassdoor.co.in','glassdoor.com','www.glassdoor.com') and path in ('/partner/jobListing.htm','/job-listing/job-JV.htm'):
        ref=(q.get('jobListingId') or q.get('jl') or [''])[0]
        if re.fullmatch(r'[0-9]{7,18}',ref):
            return 'Glassdoor',ref,'https://www.glassdoor.co.in/partner/jobListing.htm?jobListingId='+ref
    elif host in ('www.naukri.com','naukri.com') and path.startswith('/job-listings-'):
        source='Naukri'
        key=re.search(r'-(\d{8,18})$',path)
    elif host in ('www.iimjobs.com','iimjobs.com') and path.startswith(('/j/','/job/')):
        source='iimjobs'
        key=re.search(r'-(\d{4,12})(?:\.html)?$',path)
    elif host=='apply.workable.com' and re.fullmatch(r'/(?:[a-zA-Z0-9-]+/)?j/[a-zA-Z0-9]+',path):
        return 'Workable',path.split('/')[-1],'https://'+host+path
    elif host in ('2070health.workable.com','allucent.workable.com','xponentiate.workable.com') and re.fullmatch(r'/jobs/[0-9]+',path):
        return 'Workable',host+path,'https://'+host+path
    elif host in ('job-boards.greenhouse.io','boards.greenhouse.io','jobs.ashbyhq.com','jobs.lever.co','jobs.smartrecruiters.com'):
        source={'job-boards.greenhouse.io':'Greenhouse','boards.greenhouse.io':'Greenhouse',
                'jobs.ashbyhq.com':'Ashby','jobs.lever.co':'Lever','jobs.smartrecruiters.com':'SmartRecruiters'}[host]
        parts=path.strip('/').split('/')
        if len(parts)>=2 and (len(parts)==2 or (len(parts)==3 and parts[1]=='jobs')):
            return source,parts[0].lower()+':'+parts[-1].split('-')[0] if source=='SmartRecruiters' else parts[0].lower()+':'+parts[-1],'https://'+host+path
    if source and key:
        return source,key[1],'https://'+host+path
    raise ValueError()


def classify(text):
    text=text.lower().replace('’',"'")
    if re.search(r'\b(not hiring|no longer hiring|position filled|open to work|looking for a job|hiring freeze|applications closed)\b',text):
        return 'Other signal'
    if re.search(r'\b(referrals?|refer a|recommend someone|introduce me to)\b',text):
        return 'Referral'
    if re.search(r"\b(hiring|we're looking for|we are looking for|open positions?|join our team|job opening|seeking a|apply now)\b",text):
        return 'Hiring post'
    if re.search(r'\b(expanding|expansion|new (city|clinic|centre|center|market)|launching|raised funding|series [a-e]|scaling our)\b',text):
        return 'Expansion'
    return 'Other signal'


def register(api,private,audit):
    def guard(pid,key):
        if pid.hex!=key:
            raise HTTPException(409,'Account changed. Reload the page.')

    from fastapi import Request

    @api.get('/leads')
    def inbox(request:Request):
        with private(request) as (c,uid,t,pid):
            result=c.execute("""SELECT id,source,kind,url,evidence,author_name,published_at,first_seen_at,stage
                            FROM leads WHERE tenant_id=%s ORDER BY first_seen_at DESC""",(t,))
            names=[col.name for col in result.description]
            return dict(profile_key=pid.hex,items=[dict(zip(names,r)) for r in result])

    @api.post('/leads')
    def capture(body:Lead,request:Request):
        try:
            source,key,url=identify(body.url.strip())
        except ValueError:
            raise HTTPException(422,'Use a direct post or job URL from a supported board.')
        if len(body.evidence.strip())<3 or (body.published_at and body.published_at>datetime.now(timezone.utc)):
            raise HTTPException(422,'Check the description and publication time.')
        kind='Listing'
        if source=='LinkedIn Posts':
            kind=classify(body.evidence) if body.kind=='Auto' else body.kind
        with private(request) as (c,uid,t,pid):
            guard(pid,body.profile_key)
            row=c.execute("""INSERT INTO leads(tenant_id,id,identity,source,kind,url,evidence,author_name,published_at)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,identity) DO NOTHING RETURNING id""",
                (t,uuid4(),source+':'+key,source,kind,url,body.evidence.strip(),body.author_name.strip(),body.published_at)).fetchone()
            if not row:
                raise HTTPException(409,'Already saved. Check your inbox, including archived leads.')
            audit(c,t,'lead saved')
            return dict(id=row[0],kind=kind)

    @api.put('/leads/{lead_id}')
    def update(lead_id:UUID,body:Stage,request:Request):
        with private(request) as (c,uid,t,pid):
            guard(pid,body.profile_key)
            if not c.execute("UPDATE leads SET stage=%s WHERE tenant_id=%s AND id=%s",
                             (body.stage,t,lead_id)).rowcount:
                raise HTTPException(404,'Lead not found')
            audit(c,t,'lead stage changed')
            return {'stage':body.stage}
