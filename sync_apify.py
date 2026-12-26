from datetime import datetime
from uuid import UUID
import json
import psycopg
from backend.northstar.analytics import activity_table, apify_table
from backend.northstar.db import tenant_transaction
from backend.northstar.sheets import ROOT, sync, HTTPException

def activity(path):
    runtime=json.loads((ROOT/'.local/development/private.json').read_text())[1]
    with psycopg.connect(host='127.0.0.1',port=55432,dbname='northstar',user='ns_runtime',
                         password=runtime,connect_timeout=4,autocommit=True) as c:
        tenant,=c.execute("SELECT tenant_id FROM accounts WHERE profile_id=%s AND enabled AND role='candidate'",(UUID(hex=path.stem),)).fetchone()
        with tenant_transaction(c,tenant):
            events=c.execute('SELECT occurred_at,action FROM account_events WHERE tenant_id=%s ORDER BY occurred_at,action',(tenant,)).fetchall()
    return activity_table(events,path.stem)

def main():
    paths=list((ROOT/'.local'/'sheets').glob('*.bin'))
    if len(paths)!=1:
        raise SystemExit('Select your profile in Northstar Analytics and sync there.')
    path=paths[0]
    rows=apify_table(path.stem)
    print('APIFY leads:',len(rows)-1,flush=True)
    if len(rows)==1:
        raise SystemExit('No saved leads. Workbook left unchanged.')
    from backend.northstar.schedule import schedule_table
    tables={'APIFY':rows,'Schedule':schedule_table(path.stem)}
    try:
        tables['Activity']=activity(path)
    except (OSError,ValueError,TypeError,psycopg.Error):
        print('Activity skipped. Open Northstar to make account history available.',flush=True)
    try:
        sync(path,tables,partial=True)
    except HTTPException as e:
        raise SystemExit(e.detail)
    print('Sync complete for '+', '.join(tables)+'. Refresh the connected Google Sheet.')

if __name__=='__main__':
    main()
    raise SystemExit(0)
