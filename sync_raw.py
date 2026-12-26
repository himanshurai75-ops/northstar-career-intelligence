"""Update only the raw tabs of the one workbook paired on this Windows account."""
import json,sys
from datetime import datetime
from pathlib import Path
from uuid import UUID
import psycopg
from fastapi import HTTPException
from backend.northstar.analytics import activity_table, apify_table, IST, Profile, raw_tables, snapshot, read_alerts, ALERTS
from backend.northstar.db import tenant_transaction
from backend.northstar.sheets import ROOT, protect, sync
from backend.northstar.workbook import workbook


def collect():
    paths=list((ROOT/'.local'/'sheets').glob('*.bin'))
    if len(paths)!=1:
        raise RuntimeError('Use Analytics in Northstar to select your connected profile.')
    path=paths[0]
    connection=json.loads(protect(path.read_bytes(),True))
    if not connection.get('id'):
        raise RuntimeError('Finish connecting Google Sheets in Analytics.')
    pid=UUID(hex=path.stem)
    runtime=json.loads((ROOT/'.local'/'development'/'private.json').read_text())[1]
    with psycopg.connect(host='127.0.0.1',port=55432,dbname='northstar',user='ns_runtime',
                         password=runtime,connect_timeout=4,autocommit=True) as c:
        tenant,=c.execute("SELECT tenant_id FROM accounts WHERE profile_id=%s AND enabled AND role='candidate'",(pid,)).fetchone()
        with tenant_transaction(c,tenant):
            name,prefs=c.execute('SELECT display_name,preferences FROM profiles WHERE id=%s AND tenant_id=%s',(pid,tenant)).fetchone()
            events=c.execute('SELECT occurred_at,action FROM account_events WHERE tenant_id=%s ORDER BY occurred_at DESC,action',(tenant,)).fetchall()
            leads=c.execute('SELECT source,kind,stage,url,first_seen_at FROM leads WHERE tenant_id=%s ORDER BY first_seen_at DESC',(tenant,)).fetchall()
    alerts,skipped=read_alerts(ALERTS/path.stem,prefs)
    cache=snapshot()
    if not cache or skipped:
        raise RuntimeError('Discovery or alert data unavailable. Check Northstar before syncing.')
    tables=raw_tables(cache,Profile(name=name,**prefs),alerts,leads,datetime.now(IST))
    tables['Activity']=activity_table(events,path.stem)
    tables['APIFY']=apify_table(path.stem)
    return connection['id'],path,tables


if __name__=='__main__':
    sheet,path,tables=collect()
    print({k:len(v)-1 for k,v in tables.items()},flush=True)
    if sys.argv[1:]==['export']:
        (ROOT.parent/'Northstar_Raw_Discovery.xlsx').write_bytes(workbook(tables))
    elif sys.argv[1:]==['sync']:
        print('https://docs.google.com/spreadsheets/d/'+sheet+'/edit')
        try:
            sync(path,tables,partial=True)
            print('Raw tables updated.')
        except HTTPException as e:
            raise SystemExit(e.detail)
    else:
        raise SystemExit('Choose export or sync.')
