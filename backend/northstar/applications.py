import hashlib, re, os
from pathlib import Path
from tempfile import NamedTemporaryFile
import httpx
from backend.northstar.discovery import BOARDS,clean,get
from datetime import date,datetime,timedelta,timezone
from email.message import EmailMessage
from email.policy import SMTP
from io import BytesIO
from typing import Literal
from xml.sax.saxutils import escape
from zipfile import ZipFile,ZIP_DEFLATED

from fastapi import Request,Response,HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field, HttpUrl
from backend.northstar.account import Strict
from backend.northstar.alerts import ALERTS
from backend.northstar.discovery import canonical,snapshot,safe
from backend.northstar.leads import identify

MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def identity(url):
    try:
        board,key,_=identify(url)
        key=board+':'+key
    except ValueError:
        key=canonical(url)
    return hashlib.sha256(key.encode()).hexdigest()


def terms(text):
    return {w.rstrip('s') for w in re.findall('[a-zA-Z]{3,}',text.lower())
            if w not in 'and for the with from this that into will our are has years you your team role'.split()}


def tailor(cv,title,jd,template='Executive'):
    lines=cv.splitlines()
    keywords=terms(jd)
    def rank(line):
        return len(terms(line)&keywords)+2*len(terms(line)&terms(title))
    def top(rows,count):
        return sorted(rows,key=rank,reverse=True)[:count]
    if 'KEY RESULTS' not in lines or 'CORE COMPETENCIES' not in lines:
        raise HTTPException(422,'The original resume needs to be configured.')
    skills=lines[lines.index('CORE COMPETENCIES')+1].split(' | ')
    results=lines[lines.index('KEY RESULTS')+1:lines.index('CORE COMPETENCIES')]
    out=lines[:3]+['Target role | '+title]
    if template=='Compact':
        out.extend(['CORE COMPETENCIES',' | '.join(top(skills,5))])
    elif template=='ATS':
        out.extend(['CORE COMPETENCIES',' | '.join(top(skills,10))])
    i=3
    while i<len(lines):
        line=lines[i]
        if template!='Executive' and line=='CORE COMPETENCIES':
            i+=2
            continue
        if template=='Compact' and (line=='EXECUTIVE PROFILE' or line=='KEY RESULTS'):
            i+=2 if line=='EXECUTIVE PROFILE' else len(results)+1
            continue
        if template=='Compact' and i>lines.index('OTHER ROLES') and i<lines.index('TECHNOLOGY & DIGITAL OPERATIONS') and '|' not in line:
            i+=1
            continue
        if line.startswith('•'):
            j=i
            while j<len(lines) and lines[j].startswith('•'):
                j+=1
            out.extend(top(lines[i:j],1 if template=="Compact" else 3 if i<lines.index('PROFESSIONAL EXPERIENCE') or j-i>5 else 2))
            i=j
            continue
        if lines[i-1]=='CORE COMPETENCIES':
            line=' | '.join(top(skills,8))
        out.append(line)
        i+=1
    return dict(resume='\n'.join(out),focus=top(skills,3),proof=top(results,1)[0].lstrip('• '),
                overlap=sorted(terms(cv)&keywords)[:30])


def document(text,template='Executive'):
    parts=[]
    for n,line in enumerate(text.splitlines()):
        line=re.sub(r'[\x00-\x1f]',' ',line.strip())
        if not line:
            continue
        heading=line.isupper() or line.startswith('Target role |') or bool(re.search(r'\b(?:19|20)\d\d\s*[–-]\s*\w+ (?:19|20)\d\d$',line))
        size=34 if n==0 else 23 if heading else 21
        color='105954' if heading and n else '162F46'
        if template=='ATS':
            color='111111'
        if template=='Compact' and n:
            size=21 if heading else 20
        keep='<w:keepNext/>' if heading else ''
        bold='<w:b/>' if heading else ''
        parts.append(f'<w:p><w:pPr>{keep}<w:keepLines/><w:spacing w:before="{110 if heading else 0}" w:after="66"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>{bold}<w:color w:val="{color}"/><w:sz w:val="{size}"/></w:rPr><w:t>{escape(line)}</w:t></w:r></w:p>')
    buf=BytesIO()
    with ZipFile(buf,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="{MIME}.main+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join(parts)+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="850" w:bottom="850" w:left="950" w:right="950"/></w:sectPr></w:body></w:document>')
    return buf.getvalue()


class Record(Strict):
    profile_key:str
    url:str=Field(max_length=1800)
    title:str=Field(min_length=1,max_length=350)
    company:str=Field(default='',max_length=160)
    stage:Literal['Interested','To Apply','Applied','Recruiter Contacted','Screening','Interview','Final Round','Offer','Rejected','Withdrawn','On Hold']='Interested'
    applied:str=''
    followup:str=''
    jd:str=''
    resume:str=Field(default='',max_length=30000)
    contact:str=Field(default='',max_length=150)
    email:str=Field(default='',max_length=254)
    message:str=Field(default='',max_length=7000)
    notes:str=Field(default='',max_length=5000)
    revision:int=0
    attach:bool=False
    template:Literal['Executive','ATS','Compact']='Executive'
    letter:str=Field(default='',max_length=10000)
    attach_letter:bool=False


def validate(body,pid):
    if body.profile_key!=pid.hex:
        raise HTTPException(409,'Account changed. Reload.')
    if not safe(body.url) or not body.title.strip() or any(c in body.title+body.company+body.email+body.contact for c in '\r\n'):
        raise HTTPException(422,'Check the HTTPS link and job fields.')
    try:
        HttpUrl(body.url)
        if body.applied and date.fromisoformat(body.applied)>(datetime.now(timezone.utc)+timedelta(hours=5,minutes=30)).date():
            raise ValueError()
        if body.followup:
            date.fromisoformat(body.followup)
    except ValueError:
        raise HTTPException(422,'Check the URL and dates.')
    if body.email and not re.fullmatch(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',body.email):
        raise HTTPException(422,'Check the hiring contact email.')



PACKETS=Path(__file__).resolve().parents[2]/'.local'/'Documents'


def description_key(url):
    # Match alternate links only on known ATS domains and job-specific paths.
    from urllib.parse import urlsplit
    u=urlsplit(url)
    host=(u.hostname or '').lower()
    patterns={
        'jobs.smartrecruiters.com':r'/([\w-]+)/(\d+)(?:-[^/]*)?/?',
        'jobs.lever.co':r'/([\w-]+)/([\w-]+)(?:/apply)?/?',
        'jobs.ashbyhq.com':r'/([\w-]+)/([\w-]+)(?:/application)?/?',
        'job-boards.greenhouse.io':r'/([\w-]+)/jobs/(\d+)/?',
        'apply.workable.com':r'/([\w-]+)/j/([\w-]+)/?',
    }
    if host=='boards.greenhouse.io':
        host='job-boards.greenhouse.io'
    if host in patterns and (match:=re.fullmatch(patterns[host],u.path)):
        return (host,*match.groups())
    return canonical(url)


def job_text(url,profile=None):
    # Only use trusted board keys from the local scanner. Never request the user URL.
    target=description_key(url)
    from backend.northstar.apify_search import employer_data
    for board in (snapshot()|(employer_data(profile) if profile else {})).values():
        for job in board['jobs']:
            if not any(u and description_key(u)==target for u in (job['url'],job.get('apply'))):
                continue
            cached=job.get('description') or ''
            if len(cached.strip())>=100 and job['source']!='SmartRecruiters' and not (job['source']=='Greenhouse' and len(cached)==20000):
                return cached
            vendor,slug,ref=job['key'].split(':',2)
            if not any((vendor,slug)==b[:2] for b in BOARDS) or not re.fullmatch(r'[\w-]+',ref):
                return ''
            if vendor=='SmartRecruiters':
                endpoint=f'https://api.smartrecruiters.com/v1/companies/{slug}/postings/{ref}'
            elif vendor=='Greenhouse':
                endpoint=f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{ref}'
            else:
                return ''
            try:
                with httpx.Client(timeout=6,follow_redirects=False) as client:
                    item=get(client,endpoint)
                if vendor=='Greenhouse':
                    return clean(item.get('content'))
                sections=item['jobAd']['sections']
                return '\n\n'.join(clean(sections.get(k,{}).get('text')) for k in
                    ('jobDescription','qualifications','additionalInformation','companyDescription')).strip()
            except (httpx.HTTPError,ValueError,KeyError,AttributeError,TypeError,ImportError):
                return ''
    from .posting import lookup
    return lookup(url, ALERTS/profile if profile else None)


def packet_paths(pid,key,data):
    root=PACKETS/pid.hex
    def label(value):
        return re.sub(r'[^\w-]+','_',value).strip('_')[:54]
    company=label(data.get('company','')) or 'Company_pending'
    title=label(data['title'])
    paths={}
    for field,directory,prefix in [('resume','Resume','Resume'),('letter','Cover Letters','Cover_Letter')]:
        content=data.get(field,'')
        if not content.strip():
            continue
        template=data.get('template','Executive') if field=='resume' else 'Executive'
        # A status or notes edit should not duplicate an unchanged document.
        tag=hashlib.sha256((key+'\0'+template+'\0'+content).encode()).hexdigest()[:12]
        path=root/directory/f'{prefix}_{company}_{title}_{tag}.docx'
        if not path.resolve().is_relative_to(PACKETS.resolve()) or path.is_symlink():
            raise OSError('Unsafe document path')
        paths[field]=path
    return paths


def write_packet(pid,key,data):
    paths=packet_paths(pid,key,data)
    if not paths:
        return {}
    for field,path in paths.items():
        if path.is_file():
            continue
        path.parent.mkdir(parents=True,exist_ok=True)
        content=document(data[field],data.get('template','Executive') if field=='resume' else 'Executive')
        with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            staged=Path(tmp.name)
        try:
            staged.write_bytes(content)
            try:
                staged.rename(path)
            except FileExistsError:
                if not path.is_file():
                    raise
        finally:
            staged.unlink(missing_ok=True)
    return dict(folder=str(next(iter(paths.values())).parent),
                files={field:str(path) for field,path in paths.items()})


def saved_files(pid,key,data):
    try:
        return write_packet(pid,key,data)
    except OSError:
        return dict(folder_error='Draft saved. Check document folder permissions and try again.')


class JobLink(Strict):
    url:str=Field(max_length=1800)
    profile_key:str


def register(api,private,audit):
    @api.post('/applications/description')
    def description(body:JobLink,request:Request):
        with private(request) as (c,uid,t,pid):
            if body.profile_key!=pid.hex or not safe(body.url):
                raise HTTPException(422,'Check profile and job link.')
        return dict(jd=job_text(body.url,pid.hex))

    @api.post('/applications/folders/{kind}')
    def open_documents(kind:Literal['resume','letter'],request:Request):
        with private(request) as (_,_,_,pid):
            root=PACKETS/pid.hex
            path=root/('Resume' if kind=='resume' else 'Cover Letters')
            try:
                if root.resolve().parent!=PACKETS.resolve() or path.resolve().parent!=root.resolve() or root.is_symlink() or path.is_symlink():
                    raise OSError('Invalid folder')
                path.mkdir(parents=True,exist_ok=True)
                os.startfile(str(path))
            except OSError:
                raise HTTPException(503,'Could not open the document folder in Explorer.')
        return dict(opened=True)

    @api.post('/applications/{key}/{rev}/folder')
    def open_folder(key:str,rev:int,request:Request,kind:Literal['resume','letter']='resume'):
        with private(request) as (c,uid,t,pid):
            row=c.execute('SELECT payload FROM applications WHERE tenant_id=%s AND identity=%s AND revision=%s',(t,key,rev)).fetchone()
            if not row:
                raise HTTPException(404,'Application not found.')
            try:
                path=packet_paths(pid,key,row[0]).get(kind)
                if not path or not path.is_file():
                    raise HTTPException(404,'Refresh Applications to restore the document.')
                os.startfile(str(Path(os.environ['SystemRoot'])/'explorer.exe'),'open',f'/select,"{path}"')
            except OSError:
                raise HTTPException(503,'Use Copy file path and paste it in the upload window.')
            return dict(opened=True)

    @api.get('/applications')
    def listing(request:Request):
        with private(request) as (c,uid,t,pid):
            rows=c.execute("""SELECT DISTINCT ON(identity) identity, revision,payload,changed
                FROM applications WHERE tenant_id=%s ORDER BY identity,revision DESC""",(t,)).fetchall()
        # Restore existing drafts into the shared folders without changing application history.
        return dict(profile_key=pid.hex,items=[dict(**v,id=k,revision=r,changed=at,**saved_files(pid,k,v)) for k,r,v,at in rows])

    @api.post('/applications/prepare')
    def prepare(body:Record,request:Request):
        with private(request) as (c,uid,t,pid):
            validate(body,pid)
            source=ALERTS/pid.hex/'resume.txt'
            if not source.exists():
                raise HTTPException(422,'No base resume for this profile.')
            jd=body.jd.strip()
            if not jd:
                jd=job_text(body.url,pid.hex)
            if jd.startswith('[Listing preview · verify against the original]') or len(jd)<100:
                raise HTTPException(422,'Paste the full job description first (at least 100 characters).')
            cv=source.read_text(encoding='utf8')
            draft=tailor(cv,body.title,jd,body.template)
            return dict(jd=jd,**draft,**write_letter(cv,body,jd,draft))

    @api.post('/applications')
    def save(body:Record,request:Request):
        with private(request) as (c,uid,t,pid):
            validate(body,pid)
            key=identity(body.url)
            rev=c.execute('SELECT max(revision) FROM applications WHERE tenant_id=%s AND identity=%s',(t,key)).fetchone()[0] or 0
            if rev!=body.revision:
                raise HTTPException(409,'Already recorded or changed. Reload Applications before editing.')
            if body.resume.strip() and not re.search(r'[^\W_]',body.company):
                raise HTTPException(422,'Enter the company name for the resume filename.')
            if body.attach and len(body.resume.strip())<100:
                raise HTTPException(422,'Review a resume before attaching.')
            data=body.model_dump(exclude={'revision','profile_key'})
            if body.attach_letter and len(body.letter.strip())<100:
                raise HTTPException(422,'Review the letter before attaching.')
            file=document(body.resume,body.template) if body.attach else None
            c.execute('INSERT INTO applications(tenant_id,identity,revision,payload,attachment) VALUES(%s,%s,%s,%s,%s)',
                      (t,key,rev+1,Jsonb(data),file))
            audit(c,t,'application saved')
        # The database has committed. A locked directory must not lose a saved draft.
        return dict(id=key,revision=rev+1,**saved_files(pid,key,data))

    @api.get('/applications/{key}/{rev}/{kind}')
    def export(key:str,rev:int,kind:Literal['docx','letter','eml'],request:Request):
        with private(request) as (c,uid,t,pid):
            row=c.execute('SELECT payload,attachment FROM applications WHERE tenant_id=%s AND identity=%s AND revision=%s',(t,key,rev)).fetchone()
            if not row:
                raise HTTPException(404,'Not found')
            data,file=row
            filename=re.sub('[^A-Za-z0-9]+','_',data['company']+' '+data['title'])[:65]+'_'+str(rev)
            if kind=='docx' and not file:
                raise HTTPException(404,'No attachment')
            letter=document(data['letter'],'Executive') if data['attach_letter'] else None
            if kind=='letter':
                if not letter:
                    raise HTTPException(404,'No letter')
                file=letter
                filename='Cover_Letter_'+filename
                kind='docx'
            if kind=='eml':
                msg=EmailMessage(policy=SMTP)
                msg['X-Unsent']='1'
                msg['Subject']=data['title']+(' | '+data['company'] if data['company'] else '')
                if data['email']:
                    msg['To']=data['email']
                msg.set_content(data['message'])
                if file:
                    msg.add_attachment(file,maintype='application',subtype=MIME.split('/')[1],filename='Resume_'+filename+'.docx')
                if letter:
                    msg.add_attachment(letter,maintype='application',subtype=MIME.split('/')[1],filename='Cover_Letter_'+filename+'.docx')
                file=msg.as_bytes()
            return Response(file,media_type=MIME if kind=='docx' else 'message/rfc822',
                headers={'Content-Disposition':f'attachment; filename="Northstar_{filename}.{kind}"'})
def write_letter(cv,body,jd,draft):
    # Each statement requires evidence in the private source. Never insert JD claims.
    themes=[
        (r'clinic|multi.site|centre|hospital|regional|expansion|branch','8 clinics in 6 states','consistent service across locations',
         'At Richfeel, my responsibilities grew from three clinics to eight across six states. I led a multidisciplinary team of 50 to 55 people and delivered 34% regional revenue growth.',
         'I would start by comparing patient journeys across locations, then work with centre managers on the points where patients most often drop out.'),
        (r'workforce|capacity|roster|utili[sz]ation|scheduling|staffing','86% utilisation','workforce planning',
         'At Mosaic Wellness, I used shift planning and real-time performance data to sustain 86% workforce utilisation while customer satisfaction rose from 4.0 to 4.8 out of 5.',
         'I would compare demand by time of day with actual staffing and customer wait times before changing the roster.'),
        (r'customer|patient experience|service delivery|csat|support|success','4.8 / 5.0','customer experience',
         'At Mosaic Wellness, I spoke directly with thousands of customers. Their feedback helped shape our coaching workflows. Customer satisfaction rose from 4.0 to 4.8 out of 5.',
         'I would listen to frontline teams and review repeat contacts to identify which service breakdowns deserve attention first.'),
        (r'digital|automation|crm|transformation|process improvement|operational excellence','55%','process improvement',
         'At Richfeel, I led the digitisation of patient records and the regional CRM migration. Standardising processes and introducing automation improved operational accuracy by 55%.',
         'I would map a high-volume workflow with the people using it and measure errors and turnaround time before expanding any change.'),
        (r'telehealth|coach|hiring|scale|quality|training|healthcare|operations','~600','building reliable service teams',
         'At Mosaic Wellness, I built a 30-member health coaching team that supported around 600 consultations a day at peak. I put hiring, training and quality reviews in place as the service grew.',
         'I would review demand, staffing and quality together to identify where the team needs better support as volume grows.')]
    text=(body.title+' '+jd).lower()
    options=sorted([(len(re.findall(rx,text)),topic,example,action) for rx,anchor,topic,example,action in themes if anchor in cv],key=lambda x:-x[0])
    name=cv.splitlines()[0].title()
    org=' at '+body.company if body.company else ''
    who=body.contact or 'Hiring Team'
    if not options:
        return dict(letter='',message='')
    _,topic,example,action=options[0]
    other=next((e for n,_,e,_ in options[1:] if n and e.split(',')[0]!=example.split(',')[0]),'')
    focus=', '.join(draft['focus'][:2])
    letter='\n\n'.join(x for x in [name,cv.splitlines()[2].split(' | Open to')[0],
        'Application for '+body.title+org,'Dear '+who+',',
        f'I am applying for the {body.title} position{org}. The part of the role that particularly interests me is {topic}.',
        example,other,action,
        f'I would welcome a conversation about your priorities for the first six months and how my experience could help the team.',
        'Kind regards,\n'+name] if x)
    opening='I have applied for' if body.applied or body.stage=='Applied' else 'I am interested in'
    message=f'Hello {who},\n\n{opening} the {body.title} role{org}. {example}\n\nWould you be open to a brief conversation about the team’s priorities, or could you point me to the person leading this search?\n\nRegards,\n{name}'
    return dict(letter=letter,message=message)
