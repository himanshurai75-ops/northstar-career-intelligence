"""One row per Apify source for the current IST day. Activity retains prior runs."""
from datetime import datetime,timedelta
import re,json
from backend.northstar import apify_search as a

def schedule_table(profile,now=None):
    now=now or datetime.now(a.IST)
    folder=a.BASE/profile
    connected=(folder/'scheduled.private').exists()
    status=a.read(folder/'status.json')
    paused=a.paused_sources(folder)
    runs=[]
    for item in a.run_history(folder).values():
        at=datetime.fromtimestamp(item['start'],a.IST)
        if at.date()==now.date():
            runs.append((at,item))
    rows=[['Source','Frequency','Scheduled IST','Actual start IST','Status','Results','Next slot IST','Failure reason / notes','Date IST','Finished IST','Duration (s)','New saved leads']]
    for name,actor,hour,days,limit,cost in sorted(a.PLAN,key=lambda p:p[2]):
        slot=now.replace(hour=hour,minute=0,second=0,microsecond=0)
        due=now.weekday() in days
        freq='Daily' if days==a.DAILY else ' / '.join('Mon Tue Wed Thu Fri Sat Sun'.split()[d] for d in days)
        label={'India feed':'Naukri','Hiring posts':'LinkedIn posts'}.get(name,name)
        prefix={'India feed':'India feed','Hiring posts':'LinkedIn posts'}.get(name,name)
        found=[(t,r) for t,r in runs if r['message'].startswith((name+' - ',name+' | ', 'Run | '+prefix+' ', 'Run | '+prefix+'|'))]
        actual=count=note=finish=seconds=added=''
        state='Not scheduled today' if not due else 'Upcoming' if now<slot else 'Overdue'
        if not connected:
            state='Disconnected'
        elif state=='Overdue':
            note=status.get('message','') if status.get('message','').startswith('Paused') else 'No start recorded'
        if found:
            note=''
            t,r=max(found,key=lambda x:x[0])
            msg=r['message']
            actual=t.strftime('%H:%M:%S')
            match=re.search(r'(\d+) results?',msg)
            count=int(match[1]) if match else ''
            if r.get('end') and r['end']>=r['start']:
                finish=datetime.fromtimestamp(r['end'],a.IST).strftime('%H:%M:%S')
                seconds=round(r['end']-r['start'])
                new=re.search(r'(\d+) new saved leads',msg)
                added=int(new[1]) if new else ''
            if not finish:
                state='Running' if (now-t).total_seconds()<900 else 'Unconfirmed'
                note='' if state=='Running' else 'No completion recorded'
            elif 'stopped early' in msg or 'some requests failed' in msg:
                state='Partial'
                note='Stopped early' if 'stopped early' in msg else 'Some requests failed'
            elif re.search('failed|error|incomplete',msg,re.I):
                state='Failed'
                note=msg
            elif 'Completed' in msg:
                state='Completed'
            else:
                state='Unconfirmed'
                note='No explicit completion status'
            if due and t-slot>=timedelta(minutes=1):
                note=' / '.join(filter(None,[note,f'{int((t-slot).total_seconds()/60)} min late']))
        nxt=next(slot+timedelta(days=i) for i in range(8) if (slot+timedelta(days=i)).weekday() in days and (i or (slot>now and not found)))
        if name in paused:
            note='Scheduled scans paused. '+note
            if not found:
                state='Paused'
        rows.append([label,freq,slot.strftime('%H:%M') if due else '',actual,state,count,'Paused' if name in paused else nxt.strftime('%d %b %Y %H:%M'),note,now.date().isoformat(),finish,seconds,added])
    return rows

def local_activity(profile):
    from uuid import UUID
    from backend.northstar.api.private import connect,tenant_transaction
    from backend.northstar.analytics import activity_table
    import psycopg
    try:
        with connect() as conn:
            tenants=conn.execute('SELECT DISTINCT tenant_id FROM accounts WHERE enabled AND profile_id=%s',(UUID(profile),)).fetchall()
            if len(tenants)!=1:
                return None
            tenant=tenants[0][0]
            with tenant_transaction(conn,tenant):
                events=conn.execute('SELECT occurred_at,action FROM account_events WHERE tenant_id=%s ORDER BY occurred_at DESC,action',(tenant,)).fetchall()
        return activity_table(events,profile)
    except (psycopg.Error,ValueError,OSError):
        return None

def publish(folder):
    from backend.northstar import sheets
    path=a.ds.ROOT/'.local'/'sheets'/(folder.name+'.bin')
    with sheets.LOCK:
        if not path.exists():
            return
        data=json.loads(sheets.protect(path.read_bytes(),True))
        if not data.get('id'):
            return
        from backend.northstar.analytics import apify_table
        tables={'Schedule':schedule_table(folder.name)}
        # Keep a dated record even if no browser is open. Never overwrite the combined Activity formula.
        tables['Run history']=run_table(folder.name)
        if 'Activity' in data.get('ids',{}):
            activity=local_activity(folder.name)
            if activity:
                tables['Activity']=activity
        # Update only the paired managed source. Keep user-created views intact.
        if (folder/'post-runs').exists() and 'APIFY' in data.get('ids',{}):
            leads=apify_table(folder.name)
            if len(leads)>1:
                tables['APIFY']=leads
        changed={k:v for k,v in tables.items() if data.get('hashes',{}).get(k)!=sheets.hashlib.sha256(json.dumps(v).encode()).hexdigest()}
        if changed:
            sheets.sync(path,changed,partial=True)


def run_table(profile,now=None,days=7):
    now=now or datetime.now(a.IST)
    result=[['Date IST','Source','Scheduled IST','Actual start IST','Finished IST','Status','Results','New saved leads','Duration (s)','Timing / issue']]
    for n in range(days):
        cutoff=now if not n else (now-timedelta(days=n)).replace(hour=23,minute=59,second=59)
        for row in schedule_table(profile,cutoff)[1:]:
            if not row[2] and not row[3]: continue
            status=row[4]
            note=row[7]
            if n and not row[3]:
                status='Unconfirmed'
                note='No local run record for this slot'
            result.append([row[8],row[0],row[2],row[3],row[9],status,row[5],row[11],row[10],note])
    return result
