"""Private LinkedIn post workspaces. Reuse the existing employer index and resume."""
import re
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
from fastapi import HTTPException, Request, Response
from pydantic import Field
from backend.northstar.account import Strict
from backend.northstar.alerts import ALERTS
from backend.northstar import apify_search as ap
from backend.northstar.discovery import snapshot
from backend.northstar.leads import identify

class Notes(Strict):
    profile_key:str
    url:str=Field(max_length=1800)
    text:str=Field(min_length=3,max_length=16000)
    author:str=Field(default='',max_length=140)
    company:str=Field(default='',max_length=160)
    role:str=Field(default='',max_length=200)
    finding:str=Field(default='',max_length=900)
    citation:str=Field(default='',max_length=1800)
    complete:bool=False

class Deck(Strict):
    profile_key:str
    sources:list[str]=Field(default_factory=list,max_length=3)
    slides:list[list[str]]=Field(min_length=9,max_length=9)

def pack(slides,sources=()):
    from urllib.parse import urlsplit
    links=[]
    for value in sources:
        if len(value)>2048 or re.search(r'[\x00-\x20\\]',value):
            raise HTTPException(422,'Invalid source link.')
        try:
            u=urlsplit(value)
            if u.scheme!='https' or not u.hostname or u.username or u.password: raise ValueError()
        except ValueError:
            raise HTTPException(422,'Use public HTTPS links.')
        links.append(value)
    drawing='{http://schemas.openxmlformats.org/drawingml/2006/main}'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'

    buf=BytesIO()
    with ZipFile(Path(__file__).with_name('win.pptx')) as src, ZipFile(buf,'w',ZIP_DEFLATED) as dst:
        for name in src.namelist():
            raw=src.read(name)
            if name=='ppt/slides/_rels/slide2.xml.rels' and links:
                root=ET.fromstring(raw)
                for i,url in enumerate(links):
                    ET.SubElement(root,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',
                                  Id='source'+str(i),Type=rel+'/hyperlink',Target=url,TargetMode='External')
                raw=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            m=re.fullmatch(r'ppt/slides/slide(\d+)\.xml',name)
            if m:
                values=slides[int(m[1])-1]
                if len(values)!=6 or any(len(x)>n for x,n in zip(values,[65,80,142,142,142,95])):
                    raise HTTPException(422,'Shorten the slide text.')
                root=ET.fromstring(raw)
                fields=dict(zip(['KICKER','HEADING','ROW0','ROW1','ROW2','FOOT'],values))
                if links and m[1]=='2':
                    for run in root.iter(drawing+'r'):
                        txt=run.find(drawing+'t')
                        if txt is not None and txt.text=='FOOT':
                            parent=next(p for p in root.iter(drawing+'p') if run in p)
                            parent.remove(run)
                            for i,url in enumerate(links):
                                r=ET.SubElement(parent,drawing+'r')
                                props=ET.SubElement(r,drawing+'rPr',sz='1200',b='1')
                                ET.SubElement(props,drawing+'hlinkClick',{'{'+rel+'}id':'source'+str(i)})
                                ET.SubElement(r,drawing+'t').text=('Original post' if i==0 else 'Source '+str(i+1))+'      '
                            break
                for item in root.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t'):
                    if item.text in fields:
                        item.text=re.sub(r'[\x00-\x1f]',' ',fields[item.text])
                raw=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            dst.writestr(name,raw)
    return buf.getvalue()

def context(key):
    folder=ap.BASE/key
    cv=ALERTS/key/'resume.txt'
    lines=cv.read_text('utf8').splitlines() if cv.exists() else []
    proof=[]
    if 'KEY RESULTS' in lines and 'CORE COMPETENCIES' in lines:
        proof=[x.strip(' •\x07-') for x in lines[lines.index('KEY RESULTS')+1:lines.index('CORE COMPETENCIES')] if x.strip()]
    sources=[]
    for feed in [snapshot(),ap.employer_data(key)]:
        for entry in feed.values():
            for job in entry.get('jobs',[]):
                if job.get('company') and job.get('url'):
                    sources.append([job['company'],job['title'],job['url'],job.get('posted') or entry.get('checked',''),(job.get('description') or '')[:450]])
    return dict(profile_key=key,proof=proof,sources=sources,notes=ap.read(folder/'post-notes.json'))

def register(api,private):
    @api.get('/linkedin')
    def data(request:Request):
        with private(request) as (_,uid,t,pid):
            key=pid.hex
        return context(key)

    @api.put('/linkedin')
    def update(body:Notes,request:Request):
        with private(request) as (_,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload your profile.')
        try:
            source,k,url=identify(body.url)
            if source!='LinkedIn Posts': raise ValueError()
        except ValueError:
            raise HTTPException(422,'Use a LinkedIn post URL containing an activity ID.')
        path=ap.BASE/pid.hex/'post-notes.json'
        with ap.exclusive():
            notes=ap.read(path)
            notes['post:'+k]=body.model_dump(exclude={'profile_key'})
            ap.save(path,notes)
        return {'saved':True}

    @api.post('/linkedin/win')
    def download(body:Deck,request:Request):
        with private(request) as (_,uid,t,pid):
            if body.profile_key!=pid.hex:
                raise HTTPException(409,'Reload your profile.')
        return Response(pack(body.slides,body.sources),media_type='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                        headers={'Content-Disposition':'attachment; filename="WIN.pptx"'})

