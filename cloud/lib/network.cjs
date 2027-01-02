'use strict'
const header=["Company","Contact","Designation","Target role","Stage","Follow-up IST","Channel","LinkedIn profile","WhatsApp","WA permitted","Email","Listing or evidence","Draft","Notes","Updated IST","Contact ID","Event ID","Previous event"],stages=["Research","Draft ready","Invite sent","Connected","Message sent","Replied","Interview","Closed","Do not contact"],channels=["LinkedIn DM","Connection note","WhatsApp","Email","WIN proposal"]
const id=s=>typeof s==='string'&&/^[a-f0-9-]{36}$/.test(s)
function plan(rows,input){
 if(!Array.isArray(rows)||JSON.stringify(rows[0])!==JSON.stringify(header))return {error:'schema',code:409}
 const history=rows.slice(1).filter(r=>r.length)
 if(!input)return {rows:history}
 const {values:v,contact,event,previous}=input
 if(!Array.isArray(v)||v.length!==14||v.some((s,i)=>typeof s!=='string'||s.length>(i>=12?4000:500))||
    !v[0].trim()||!v[1].trim()||!stages.includes(v[4])||!channels.includes(v[6])||
    !['Yes','No'].includes(v[9])||!id(contact)||!id(event)||previous!==''&&!id(previous)||
    v[5]&&!/^\d{4}-\d\d-\d\d$/.test(v[5])||v[8]&&(!/^\+[1-9]\d{7,14}$/.test(v[8])||v[9]!=='Yes'))return {error:'invalid',code:400}
 const prior=history.find(r=>r[16]===event)
 if(prior)return prior[15]===contact&&v.every((s,i)=>s===prior[i])?{saved:true}:{error:'conflict',code:409}
 const superseded=new Set(history.map(r=>r[17]).filter(Boolean))
 const key=s=>String(s||'').toLowerCase().trim().replace(/\s+/g,' ')
 if(history.some(r=>r[15]!==contact&&!superseded.has(r[16])&&(
    key(r[0])===key(v[0])&&key(r[1])===key(v[1])||
    [7,8,10].some(i=>v[i]&&key(r[i])===key(v[i])))))return {error:'conflict',code:409}
 const current=history.filter(r=>r[15]===contact)
 if(current.some(r=>r[17]===previous)||(current.length?!current.some(r=>r[16]===previous):!!previous))return {error:'conflict',code:409}
 const stamp=new Date(Date.now()+19800000).toISOString().slice(0,19).replace('T',' ')
 return {row:[...v,stamp,contact,event,previous]}
}
module.exports={plan,header}
