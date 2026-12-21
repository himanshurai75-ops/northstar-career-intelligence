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
    rows=[['Source','Frequency','Scheduled IST','Actual start IST','Status','Results','Next slot IST','Failure reason / notes','Date IST']]
    for name,actor,hour,days,limit,cost in sorted(a.PLAN,key=lambda p:p[2]):
        slot=now.replace(hour=hour,minute=0,second=0,microsecond=0)
        due=now.weekday() in days
        freq='Daily' if days==a.DAILY else ' / '.join('Mon Tue Wed Thu Fri Sat Sun'.split()[d] for d in days)
        label={'India feed':'Naukri','Hiring posts':'LinkedIn posts'}.get(name,name)
        prefix={'India feed':'India feed','Hiring posts':'LinkedIn posts'}.get(name,name)
        found=[(t,r) for t,r in runs if r['message'].startswith((name+' - ',name+' | ', 'Run | '+prefix+' ', 'Run | '+prefix+'|'))]
        actual=count=note=''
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
            if not r.get('end'):
                state='Running' if (now-t).total_seconds()<900 else 'Unconfirmed'
                note='' if state=='Running' else 'No completion recorded'
            elif 'stopped early' in msg or 'some requests failed' in msg:
                state='Partial'
                note='Stopped early' if 'stopped early' in msg else 'Some requests failed'
            elif re.search('failed|error|incomplete',msg,re.I):
                state='Failed'
                note=msg
            else:
                state='Completed'
            if due and t-slot>=timedelta(minutes=1):
                note=' / '.join(filter(None,[note,f'{int((t-slot).total_seconds()/60)} min late']))
        nxt=next(slot+timedelta(days=i) for i in range(8) if (slot+timedelta(days=i)).weekday() in days and (i or (slot>now and not found)))
        if name in paused:
            note='Scheduled scans paused. '+note
            if not found:
                state='Paused'
        rows.append([label,freq,slot.strftime('%H:%M') if due else '',actual,state,count,'Paused' if name in paused else nxt.strftime('%d %b %Y %H:%M'),note,now.date().isoformat()])
    return rows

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
        # Update only the paired managed source. Keep user-created views intact.
        if (folder/'post-runs').exists() and 'APIFY' in data.get('ids',{}):
            leads=apify_table(folder.name)
            if len(leads)>1:
                tables['APIFY']=leads
        changed={k:v for k,v in tables.items() if data.get('hashes',{}).get(k)!=sheets.hashlib.sha256(json.dumps(v).encode()).hexdigest()}
        if changed:
            sheets.sync(path,changed,partial=True)
