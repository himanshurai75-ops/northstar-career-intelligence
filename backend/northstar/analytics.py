"""Northstar v1.0. Current application state plus recorded milestones."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from fastapi import Request, Response, HTTPException
from backend.northstar.leads import identify
from backend.northstar.alerts import ALERTS, read_alerts
from backend.northstar.discovery import snapshot
from backend.northstar.matching import ranked
from backend.northstar.account import Profile
from backend.northstar.workbook import workbook, csv_bytes

IST=timezone(timedelta(hours=5,minutes=30))


def stamp(dt):
    return dt.astimezone(IST).strftime('%Y-%m-%d %H:%M:%S')


def source(url):
    try:
        return identify(url)[0]
    except ValueError:
        return urlsplit(url).hostname or 'Other'


def rate(n,d):
    return round(100*n/d,1) if d else 'N/A'


def newest_first(rows, column):
    # ISO dates and IST timestamps sort directly. Keep undated records last.
    def key(row):
        value = row[column]
        return value if value and value[:1].isdigit() else ''
    return rows[:1] + sorted(rows[1:], key=key, reverse=True)


def build(history,leads,dismissed,events,today):
    latest={}
    milestones=defaultdict(set)
    changes=[['Saved IST','Company','Role','Stage','Revision']]
    for key,rev,row,at in history:
        if row['stage']=='On Hold' and (row.get('notes') or '').startswith('[Application window closed · Outreach] '):
            row=dict(row,stage='Window closed · Outreach')
        latest[key]=row
        milestones[key].add(row['stage'])
        changes.append([stamp(at),row['company'],row['title'],row['stage'],rev])
    apps=[['Company','Role','Source','Stage','Applied date','Template attached','Letter attached','Listing']]
    follow=[['Follow up','Status','Company','Role','Stage']]
    outreach=[['Company','Role','Contact saved','Draft saved','Recruiter contacted stage recorded']]
    stages=Counter()
    totals=Counter()
    groups={k:defaultdict(Counter) for k in ('Source','Applied month','Role','Company')}
    for key,row in latest.items():
        stage=row['stage']
        stages[stage]+=1
        seen=milestones[key]
        src=source(row['url'])
        org,title=row['company'],row['title']
        date=row.get('applied','')
        interview=bool(seen & {'Interview','Final Round'})
        offer='Offer' in seen
        applied=bool(date or stage in ('Applied','Screening','Interview','Final Round','Offer')
                     or (stage in ('Rejected','Withdrawn','On Hold','Recruiter Contacted') and
                         seen & {'Applied','Screening','Interview','Final Round','Offer'}))
        if stage in ('Interested','To Apply') and not date:
            interview=offer=False
        facts=dict(tracked=1,applied=int(applied),interviews=int(interview),offers=int(offer),
                   rejected=int(stage=='Rejected'))
        totals.update(facts)
        for dim,label in [('Source',src),('Role',title),('Company',org or 'Unknown'),
                          ('Applied month',date[:7] or 'Date unknown')]:
            if dim!='Applied month' or applied:
                groups[dim][label].update(facts)
        apps.append([org,title,src,stage,date or ('Unknown' if applied else ''),row.get('template','') if row.get('attach') else '', 'Yes' if row.get('attach_letter') else 'No',row['url']])
        due=row.get('followup')
        if due and stage not in ('Rejected','Withdrawn','Offer'):
            follow.append([due,'Overdue' if due<today else 'Today' if due==today else 'Upcoming',org,title,stage])
        contact=row.get('contact') or row.get('email')
        if contact or row.get('message') or 'Recruiter Contacted' in seen:
            outreach.append([org,title,'Yes' if contact else 'No','Yes' if row.get('message') else 'No',
                             'Yes' if 'Recruiter Contacted' in seen else 'No'])
    reasons=Counter()
    rejects=[['Dismissed IST','Company','Listing','Reasons','Preference','Signals']]
    for f,at in dismissed:
        reasons.update(set(f['reasons']))
        rejects.append([stamp(at),f.get('company',''),f['title'],', '.join(f['reasons']),f['mode'],
                        ', '.join(k+' = '+v for k,v in f['traits'].items())])
    n=totals['applied']
    dash=[['Metric','Value','Definition'],
          ['Tracked',len(latest),'Unique application records'],
          ['Applied',n,'Includes later stages and unknown application dates'],
          ['Interviewed',totals['interviews'],'Interview or Final Round recorded'],
          ['Offers',totals['offers'],'Offer stage recorded'],
          ['Interview rate (%)',rate(totals['interviews'],n),'Interviewed / applied'],
          ['Offer rate (%)',rate(totals['offers'],n),'Offers / applied'],
          ['Follow-ups due',sum(x[0]<=today for x in follow[1:]),'Today or overdue, IST'],
          ['Dismissed',len(dismissed),'Active dismissals only'],
          ['Saved leads',len(leads),'Private hiring inbox, including archived leads']]
    tables={'Dashboard':dash}
    for dim,rows in groups.items():
        result=[[dim,'Tracked','Applied','Interviewed','Offers','Rejected now','Interview %','Offer %']]
        for label,c in sorted(rows.items(),key=lambda i:i[0] if dim=='Applied month' else (-i[1]['applied'],-i[1]['tracked'],i[0])):
            result.append([label,c['tracked'],c['applied'],c['interviews'],c['offers'],c['rejected'],
                           rate(c['interviews'],c['applied']),rate(c['offers'],c['applied'])])
        if dim=='Applied month':
            result=newest_first([r[:1]+r[2:] for r in result],0)
        tables[dim]=result
    signals=Counter((s,k,stage) for s,k,stage,_,_ in leads)
    tables.update({
        'Stages':[['Current stage','Records','Share %']]+[[s,c,rate(c,len(latest))] for s,c in stages.most_common()],
        'Dismissal reasons':[['Reason','Listings','Share of dismissed %']]+[[r,c,rate(c,len(dismissed))] for r,c in reasons.most_common()],
        'Hiring signals':[['Source','Kind','Current stage','Saved leads']]+[[*k,c] for k,c in signals.most_common()],
        'Follow-ups':follow[:1]+sorted(follow[1:]),'Applications':newest_first(apps,4),'Outreach':outreach,
        'Dismissed':rejects,'Application history':changes[:1]+changes[:0:-1],
        'Activity':activity_table(events)})
    return tables


def local_time(value):
    return stamp(datetime.fromisoformat(value)) if value else ''


ACCOUNT_ACTIONS={
    'created':('Create account','Northstar','Account created'),
    'login':('Login','Northstar','Signed in'),
    'logout':('Logout','Northstar','Signed out'),
    'application saved':('Save application','Northstar','Application saved'),
    'listing dismissed':('Dismiss listing','Northstar','Listing dismissed'),
    'listing restored':('Restore listing','Northstar','Listing restored'),
    'lead saved':('Save lead','Northstar','Lead saved'),
    'lead stage changed':('Update lead','Northstar','Stage changed'),
    'profile saved':('Edit profile','Northstar','Profile saved'),
    'password changed':('Change password','Northstar','Password changed'),
    'alert configuration updated':('Configure alerts','Northstar','Settings updated'),
    'Apify connection updated':('Configure connection','Apify','Connection updated'),
}


def activity_row(at,action):
    if not action.startswith('Apify | '):
        return [stamp(at),*ACCOUNT_ACTIONS.get(action,(action,'Northstar',''))]
    text=action.removeprefix('Apify | ')
    if text.startswith('Run | '):
        source,_,output=text[6:].partition(' | ')
    else:
        source,sep,output=text.partition(' - ')
        if not sep:
            source,sep,output=text.partition(' | ')
        if not sep:
            source,output='Apify',text
    source={'Hiring posts':'LinkedIn posts','India feed':'India Jobs Feed'}.get(source,source)
    return [stamp(at),'Apify run',source,output.replace(' | ',' · ')]


def activity_table(events,profile_key=None):
    from backend.northstar.apify_search import run_events
    runs=run_events(profile_key) if profile_key else []
    combined=sorted([*events,*runs],key=lambda row:row[0],reverse=True)
    rows=[activity_row(*row) for row in combined]
    if profile_key:
        from backend.northstar.discovery import CACHE
        from backend.northstar.scan_history import history,public_row,feed_row
        folder=ALERTS/profile_key
        checks=history(CACHE.parent,public_row(snapshot()))+history(folder,feed_row(folder))
        rows.extend([stamp(datetime.fromisoformat(when)),*rest] for when,*rest in checks)
    return [['Time (IST)','Activity','Source','Output']]+sorted(rows,key=lambda row:row[0],reverse=True)


def apify_table(profile_key):
    from backend.northstar.apify_search import BASE, lead_index
    items=lead_index(BASE/profile_key).values()
    keys=('source','kind','title','company','location','url','posted','captured')
    rows=[['Source','Type','Title / excerpt','Company','Location','Link','Posted','Captured']]
    # Never substitute the listing date for a missing scan timestamp.
    def instant(value):
        try:
            dt=datetime.fromisoformat(value)
            return (dt if dt.tzinfo else dt.replace(tzinfo=IST)).timestamp()
        except (ValueError,TypeError,OverflowError,OSError):
            return float('-inf')
    def order(lead):
        return instant(lead.get('captured')),instant(lead.get('posted'))
    for lead in sorted(items,key=order,reverse=True):
        if lead.get('kind')=='Post':
            lead=dict(lead,title=lead.get('post_text') or lead.get('title'),company=lead.get('employer') or '')
        rows.append([lead.get(key) or '' for key in keys])
    return rows


def raw_tables(cache,profile,alerts,leads,now):
    from backend.northstar.matching import score
    rows=[['Job ID','Source','Company','Industry','Role','Location','Listing URL','Apply or listing URL',
           'Published IST','First seen IST','Last verified IST','Status','Match %','Evidence coverage %',
           'Description','Feed error']]
    for feed in cache.values():
        for j in feed.get('jobs',[]):
            fit=score(j,profile)
            recent=0<=(now-datetime.fromisoformat(j['verified'])).total_seconds()<86400
            status='No longer listed' if not j['listed'] else 'Needs recheck' if feed.get('error') or not recent else 'Listed'
            rows.append([j['key'],j['source'],j['company'],j['industry'],j['title'],j['location'],j['url'],
                         j.get('apply') or j['url'],local_time(j.get('published')),local_time(j['first_seen']),
                         local_time(j['verified']),status,fit['score'] if fit['score'] is not None else '',
                         fit['coverage'],j.get('description',''),feed.get('error') or ''])
    return {
        'Raw Discovery':newest_first(rows,9),
        'Raw Alerts':newest_first([['Source','Kind','Title','Link','Received IST','Priority','Matched terms']]+[
            [a['source'],a['kind'],a['title'],a['url'],local_time(a['received']),a['priority'],', '.join(a['terms'])] for a in alerts],4),
        'Raw Leads':[['Source','Kind','Stage','Link','First seen IST']]+[
            [src,kind,stage,url,stamp(first)] for src,kind,stage,url,first in leads]}


def report(request,private,compact=False):
    with private(request) as (c,uid,t,pid):
        history=c.execute("""SELECT identity,revision,payload - ARRAY['jd','resume','letter','notes','profile_key']::text[],changed
            FROM applications WHERE tenant_id=%s ORDER BY changed,revision""",(t,)).fetchall()
        leads=c.execute('SELECT source,kind,stage,url,first_seen_at FROM leads WHERE tenant_id=%s ORDER BY first_seen_at DESC',(t,)).fetchall()
        dismissed=c.execute('SELECT payload,changed FROM dismissals WHERE tenant_id=%s AND profile_id=%s ORDER BY changed DESC',(t,pid)).fetchall()
        events=c.execute("SELECT occurred_at,action FROM account_events WHERE tenant_id=%s ORDER BY occurred_at DESC,action",(t,)).fetchall()
        name,prefs=c.execute('SELECT display_name,preferences FROM profiles WHERE tenant_id=%s AND id=%s',(t,pid)).fetchone()
    now=datetime.now(IST)
    tables=build(history,leads,dismissed,events,now.date().isoformat())
    if compact:
        from backend.northstar.schedule import schedule_table
        return dict(profile_key=pid.hex,tables={'Source':tables['Source'],
            'Activity':activity_table(events,pid.hex)[:21],'Schedule':schedule_table(pid.hex)})
    from backend.northstar.apify_search import employer_data
    cache=snapshot()|employer_data(pid.hex)
    profile=Profile(name=name,**prefs)
    jobs=ranked(cache,profile,now)['jobs']
    alerts,skipped=read_alerts(ALERTS/pid.hex,prefs)
    counts=defaultdict(Counter)
    for j in jobs:
        counts[j['source']].update(dict(total=1,active=int(j['active']),fresh=int(j['active'] and j['bucket']<=1),
                                        high=int(j['active'] and (j.get('score') or 0)>=80)))
    tables['Discovery']=[['Employer feed','All jobs','Listed','Listed within 72h of publication','Listed with score >=80']]+[
        [key,v['total'],v['active'],v['fresh'],v['high']] for key,v in sorted(counts.items())]
    tables['Alerts']=[['Alert source','Distinct alert links']]+[list(x) for x in Counter(r['source'] for r in alerts).most_common()]
    from backend.northstar.gmail_intake import report_table
    if (ALERTS/pid.hex/'intake.cache').exists():
        tables['Gmail Scores']=report_table(ALERTS/pid.hex,profile)
    tables['Activity']=activity_table(events,pid.hex)
    from backend.northstar.schedule import schedule_table
    tables['Schedule']=schedule_table(pid.hex)
    from backend.northstar.schedule import run_table
    tables['Run history']=run_table(pid.hex)
    tables['APIFY']=apify_table(pid.hex)
    tables.update(raw_tables(cache,profile,alerts,leads,now))
    return dict(profile_key=pid.hex,tables=tables,as_of=stamp(now),skipped=skipped)


def register(api,private):
    @api.get('/analytics/summary')
    def summary(request:Request):
        return report(request,private,compact=True)

    @api.get('/analytics')
    def analytics(request:Request):
        return report(request,private)

    @api.get('/analytics/export')
    def export(request:Request,profile_key:str,table:str=''):
        data=report(request,private)
        if data['profile_key']!=profile_key:
            raise HTTPException(409,'Reload Northstar.')
        tables=data['tables']
        if table and table not in tables:
            raise HTTPException(404,'Unknown report')
        body=csv_bytes(tables[table]) if table else workbook(tables)
        mime='text/csv' if table else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        file=table.replace(' ','_')+'.csv' if table else 'Analytics.xlsx'
        return Response(body,media_type=mime,headers={'Content-Disposition':'attachment; filename="Northstar_'+file+'"'})
