"""Store one summary per completed public scan or profile-specific feed check."""
from datetime import datetime
import json, os, re
from uuid import uuid4

def public_row(cache):
    if not cache:
        return
    checked=max(v.get('checked','') for v in cache.values())
    if not checked:
        return
    good=[v for v in cache.values() if not v.get('error')]
    jobs=[j for v in good for j in v.get('jobs',[]) if j.get('listed')]
    new=sum(bool(j.get('verified')) and j.get('first_seen')==j.get('verified') for j in jobs)
    out=f'{len(good)}/{len(cache)} boards checked, {len(jobs)} listed, {new} new'
    if len(good)<len(cache):
        out+=f', {len(cache)-len(good)} failed'
    return [checked,'Free Discovery','Employer career pages',out]

def feed_row(folder):
    try:
        text=(folder/'feed.status').read_text('utf8')
        when=text.split()[-1]
        datetime.fromisoformat(when)
        count=re.match(r'^(\d+) LinkedIn post links',text)
        if count:
            return [when,'Alert check','Google Alerts',count[1]+' LinkedIn post links']
        if text.startswith('Feed check failed'):
            return [when,'Alert check','Google Alerts','Check failed. Previous results retained']
    except (OSError,IndexError,ValueError):
        return

def history(folder,current=None,persist=False):
    path=folder/'discovery.history'
    try:
        rows=json.loads(path.read_text('utf8'))
    except FileNotFoundError:
        rows={}
    if current and current[0] not in rows:
        rows[current[0]]=current
        if persist:
            tmp=path.with_suffix('.'+uuid4().hex)
            tmp.write_text(json.dumps(rows),encoding='utf8')
            os.replace(tmp,path)
    return list(rows.values())
