"""Explainable keyword fit, deliberately separate from source freshness."""
import re
from datetime import datetime,timezone
from backend.northstar.discovery import BOARDS,canonical
from backend.northstar.priority import closed,annotate

WEIGHTS={'Role':20,'Function':20,'Industry':15,'Experience':15,'Location':10,'Pay':10,'Skills':10}


def norm(v):
    v=re.sub('[^a-z0-9]+',' ',v.lower()).strip()
    for a,b in [('bangalore','bengaluru'),('gurgaon','gurugram'),('sr manager','senior manager'),
                ('health care','healthcare'),
                ('on site','onsite'),('health tech','healthtech')]:
        v=v.replace(a,b)
    return ' '+v+' '


def hits(options,text):
    return [term for term in options if norm(term) in text]


def score(j,p,weights=None):
    w=weights or WEIGHTS
    breakdown={}
    def put(key,value,reason):
        breakdown[key]=dict(weight=w[key],fraction=value,reason=reason)
    title=norm(j['title'])
    raw=j['title']+' '+j['description']
    body=norm(raw)
    loc=norm(j['location'])
    senior=hits(p.roles,title)
    related=re.search(r'\b(head|chief|director|lead|general manager|vp|avp|vice president)\b',title)
    put('Role',None if not p.roles else 1 if senior else .55 if related else .2 if ' manager ' in title else 0,
        ', '.join(senior) or ('Related leadership title. Confirm seniority.' if related else 'No preferred seniority in title.'))
    fn=hits(p.functions,title)
    broader=hits(p.functions,body)
    adjacent=' operations ' in title and any('operations' in t.lower() for t in p.functions)
    other=re.search(r'\b(product marketing|product management|legal|accounting|fp a|software engineer|data engineer|brand manager|hr operations|hr business partner|talent acquisition|data scientist|medical advisor)\b',title)
    conflict=other and not fn and not any(norm(other[0]) in norm(f) for f in p.functions)
    if conflict and p.functions:
        put('Function',0,'Different primary function: '+other[0]+'. Check the core responsibilities.')
    else:
        put('Function',None if not p.functions else 1 if fn else .55 if adjacent else .25 if broader else 0,
            ', '.join(fn) or ('Operations title. Confirm scope.' if adjacent else
                              'Description only: '+', '.join(broader[:3]) if broader else 'No direct function match.'))
    sector=hits(p.industries,norm(j['industry']))
    put('Industry',None if not j['industry'] or not p.industries else int(bool(sector)),
        ', '.join(sector) or j['industry'] or 'Sector unknown.')
    exp=re.search(r'\b(\d{1,2})\s*(?:(?:to|[-–])\s*(\d{1,2}))?\s*\+?\s*(?:years|yrs)\b',raw,re.I)
    if exp and p.years:
        low=int(exp[1])
        over=exp[2] and p.years>int(exp[2])
        reason='Above posted range. Check scope.' if over else 'Check domain-specific tenure.' if p.years>=low else 'Below the stated minimum.'
        put('Experience',.4 if over else int(p.years>=low),exp[0]+' · '+reason)
    else:
        put('Experience',None,'Years unclear. Confirm with employer.')
    places=hits(p.locations,loc)
    remote=' remote ' in loc and 'Remote India' in p.locations and ' india ' in loc
    modes=hits(['Remote','Hybrid','On-site'],loc)
    conflict=modes and p.arrangements and not hits(p.arrangements,loc)
    put('Location',None if not j['location'] or not p.locations else 0 if conflict else int(bool(places or remote)),
        'Work arrangement differs.' if conflict else ', '.join(places) or ('Remote India' if remote else 'Outside preferred locations.'))
    pay=re.search(r'\b(\d{1,3}(?:\.\d+)?)\s*(?:(?:to|[-–])\s*(\d{1,3}(?:\.\d+)?))?\s*(?:LPA|lakhs? per annum)\b',raw,re.I)
    if pay and p.max_lpa:
        overlap=float(pay[1])<=p.max_lpa and float(pay[2] or pay[1])>=p.min_lpa
        put('Pay',int(overlap),pay[0]+(' · overlaps target.' if overlap else ' · outside target.'))
    else:
        put('Pay',None,'No comparable annual LPA figure.')
    skills=hits(p.skills,body)
    put('Skills',None if not j['description'] or not p.skills else min(len(skills)/min(3,len(p.skills)),1),
        ', '.join(skills[:5]) or 'No exact skills found. Review requirements.')
    covered=sum(x['weight'] for x in breakdown.values() if x['fraction'] is not None)
    value=round(100*sum(x['weight']*(x['fraction'] or 0) for x in breakdown.values())/covered) if covered else None
    return dict(score=value,coverage=covered,dimensions=breakdown,has_pay=bool(pay))


def ranked(data,p,now=None):
    now=now or datetime.now(timezone.utc)
    unique={}
    sources=[]
    feeds=[(b[0],b[2],data.get(b[1],{})) for b in BOARDS]
    feeds.extend((v['board'][0],v['board'][2],v) for k,v in data.items() if k.startswith('apify:'))
    for platform,employer,board in feeds:
        rows=board.get('jobs',[])
        sources.append(dict(source=platform,company=employer,checked=board.get('checked'),
                           error=board.get('error'),count=sum(bool(j['listed']) for j in rows)))
        for x in rows:
            verified=datetime.fromisoformat(x['verified'])
            active=x['listed'] and not closed(x) and not board.get('error') and 0<=(now-verified).total_seconds()<86400
            age=(now-datetime.fromisoformat(x['published'])).total_seconds()/3600 if x['published'] else None
            bucket=0 if age is not None and 0<=age<=24 else 1 if age is not None and 0<=age<=72 else 2 if age is not None else 3
            k=(canonical(x['url']),norm(x['company']),norm(x['title']),norm(x['location']))
            previous=unique.get(k)
            refs=(previous or {}).get('references',[])+[x['key']]
            if previous and closed(previous):
                previous['references']=refs
                continue
            if previous and previous['active'] and not active and not closed(x):
                previous['references']=refs
                continue
            unique[k]=dict(x,active=active,bucket=bucket,references=refs)
    jobs=[]
    for j in unique.values():
        j.update(score(j,p))
        if not p.include_undisclosed and not j['has_pay']:
            continue
        if closed(j):
            j['vacancy_status']='closed'
        j['description']=j['description'][:480]
        jobs.append(j)
    jobs.sort(key=lambda x:(not x['active'],x['bucket'], -(x['score'] or 0),-x['coverage'],
                            -datetime.fromisoformat(x['published']).timestamp() if x['published'] else 0,x['title']))
    return annotate(dict(jobs=jobs,sources=sources,duplicates=sum(len(j['references'])-1 for j in jobs)),now)
