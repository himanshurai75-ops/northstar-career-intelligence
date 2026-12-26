"""Refresh already paired discovery data while the desktop service is running."""
import json
import logging
import re
from uuid import UUID
from datetime import datetime
from . import sheets, analytics

def refresh(path):
    from .api.private import connect,tenant_transaction
    from .gmail_intake import report_table
    from .apify_search import employer_data
    with sheets.LOCK:
        data=json.loads(sheets.protect(path.read_bytes(),True))
    if not data.get('id'):
        return
    key=path.stem
    pid=UUID(key)
    with connect() as conn:
        rows=conn.execute("SELECT DISTINCT tenant_id FROM accounts WHERE enabled AND role='candidate' AND profile_id=%s",(pid,)).fetchall()
        if len(rows)!=1:
            return
        tenant=rows[0][0]
        with tenant_transaction(conn,tenant):
            name,prefs=conn.execute('SELECT display_name,preferences FROM profiles WHERE tenant_id=%s AND id=%s',(tenant,pid)).fetchone()
            leads=conn.execute('SELECT source,kind,stage,url,first_seen_at FROM leads WHERE tenant_id=%s ORDER BY first_seen_at DESC',(tenant,)).fetchall()
    profile=analytics.Profile(name=name,**prefs)
    folder=analytics.ALERTS/key
    alerts,_=analytics.read_alerts(folder,prefs)
    tables=analytics.raw_tables(analytics.snapshot()|employer_data(key),profile,alerts,leads,datetime.now(analytics.IST))
    if (folder/'intake.cache').exists():
        tables['Gmail Scores']=report_table(folder,profile)
    # A temporarily empty cache must not erase the last useful snapshot.
    with sheets.LOCK:
        if not path.exists():
            return
        current=json.loads(sheets.protect(path.read_bytes(),True))
        if current.get('id')!=data['id']:
            return
        changed={name:rows for name,rows in tables.items() if len(rows)>1
                 and name in current['ids'] and current['ids'][name]==data['ids'].get(name)
                 and current.get('hashes',{}).get(name)!=sheets.hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
        if changed:
            sheets.sync(path,changed,partial=True)

def monitor(stop):
    while not stop.is_set():
        for path in (sheets.ROOT/'.local'/'sheets').glob('*.bin'):
            if stop.is_set():
                return
            if not path.is_symlink() and re.fullmatch('[0-9a-f]{32}',path.stem):
                try:
                    refresh(path)
                except Exception as exc:
                    logging.warning('Discovery refresh failed (%s). Retrying in five minutes.',type(exc).__name__)
        stop.wait(300)
