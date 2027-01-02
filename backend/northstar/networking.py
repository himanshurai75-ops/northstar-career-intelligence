"""Private, append-only contact journal in the paired desktop workbook."""
import json
import re
from datetime import datetime
from fastapi import Request, HTTPException
import httpx
from . import sheets as s

HEADER=["Company","Contact","Designation","Target role","Stage","Follow-up IST","Channel","LinkedIn profile","WhatsApp","WA permitted","Email","Listing or evidence","Draft","Notes","Updated IST","Contact ID","Event ID","Previous event"]
STAGES=["Research","Draft ready","Invite sent","Connected","Message sent","Replied","Interview","Closed","Do not contact"]
CHANNELS=["LinkedIn DM","Connection note","WhatsApp","Email","WIN proposal"]


def plan(rows, body):
    if not rows or rows[0] != HEADER:
        raise HTTPException(409, 'Check the Networking headers in the paired workbook.')
    history = [r for r in rows[1:] if r]
    if body is None:
        return {'rows':history}
    v, contact, event, prev = (body.get(k) for k in ('values','contact','event','previous'))
    if (not isinstance(v,list) or len(v)!=14 or
        any(not isinstance(x,str) or len(x)>(4000 if i>=12 else 500) for i,x in enumerate(v)) or
        not v[0].strip() or not v[1].strip() or v[4] not in STAGES or v[6] not in CHANNELS or
        v[9] not in ('Yes','No') or
        any(not isinstance(x,str) or not re.fullmatch('[a-f0-9-]{36}',x) for x in (contact,event,prev if prev!='' else event)) or
        v[5] and not re.fullmatch(r'\d{4}-\d\d-\d\d',v[5]) or
        v[8] and (not re.fullmatch(r'\+[1-9]\d{7,14}',v[8]) or v[9]!='Yes')):
        raise HTTPException(422,'Check the contact and WhatsApp permission.')
    for r in history:
        if len(r)>16 and r[16]==event:
            if r[15]==contact and r[:14]==v:
                return {'saved':True}
            raise HTTPException(409,'Event conflict.')
    past={r[17] for r in history if len(r)>17 and r[17]}
    def key(value):
        return ' '.join(str(value).lower().split())
    for old in history:
        r=old+['']*18
        if r[15]!=contact and r[16] not in past and (
                key(r[0])==key(v[0]) and key(r[1])==key(v[1]) or
                any(v[i] and key(r[i])==key(v[i]) for i in [7,8,10])):
            raise HTTPException(409,'Duplicate contact. Reload and open the existing record.')
    current=[r for r in history if len(r)>16 and r[15]==contact]
    if any((r[17] if len(r)>17 else '')==prev for r in current) or (not any(r[16]==prev for r in current) if current else bool(prev)):
        raise HTTPException(409,'Contact changed. Refresh before editing.')
    return {'row':v+[datetime.now(s.IST).strftime('%Y-%m-%d %H:%M:%S'),contact,event,prev]}


def register(api,private):
    @api.api_route('/sheets/networking',methods=['GET','POST'])
    def networking(request:Request,body:dict|None=None):
        with private(request) as (_,uid,tenant,pid):
            path=s.ROOT/'.local'/'sheets'/(pid.hex+'.bin')
        if request.headers.get('x-ns-profile')!=pid.hex:
            raise HTTPException(409,'Reload the active profile.')
        with s.LOCK:
            if not path.is_file() or path.is_symlink():
                raise HTTPException(409,'Connect the desktop workbook in Analytics.')
            data=json.loads(s.protect(path.read_bytes(),True))
            if not data.get('id'):
                raise HTTPException(409,'Finish pairing the desktop workbook.')
            token=s.post(s.TOKEN,data={**data['client'],'refresh_token':data['refresh'],'grant_type':'refresh_token'})
            headers={'Authorization':'Bearer '+token['access_token']}
            url=s.BASE+'/'+data['id']+"/values/'Networking'!A:R"
            try:
                result=httpx.get(url,headers=headers,timeout=12)
                result.raise_for_status()
                action=plan(result.json().get('values',[]),body if request.method=='POST' else None)
            except (httpx.HTTPError,ValueError):
                raise HTTPException(503,'Check Sheets access and the Networking tab.')
            if 'row' in action:
                receipt=s.post(url+':append?valueInputOption=RAW&includeValuesInResponse=true',headers=headers,json={'values':[action['row']]})
                saved=receipt.get('updates',{}).get('updatedData',{}).get('values',[])
                if not saved or saved[0][:17]!=action['row'][:17]:
                    raise HTTPException(502,'Save uncertain. Reload to check.')
                return {'saved':True}
            return {**action,'book':data['id']}
