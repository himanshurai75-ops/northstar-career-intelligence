const test=require('node:test'),assert=require('node:assert/strict'),api=require('../api/board.js')
test('owner gate, wrong user, callback state, session, workbook read and logout',async()=>{
 const env=process.env,old=global.fetch
 try{
 let workspace
 const verifiedRows=[]
 const call=async(url='',cookie='',method='GET',origin='https://example.org',host='example.org',body)=>{
 const res={setHeader(k,v){this[k]=v},end(v){this.body=v&&JSON.parse(v)}}
 await api({url:'/api/board'+url,method,body,headers:{'x-ns-workspace':workspace,'content-type':'application/json',cookie,origin,host}},res);return res
 }
 delete env.NS_SESSION_KEY
 assert.equal((await call()).statusCode,503)
 Object.assign(env,{NS_OWNER:'owner@example.org',NS_SHEET:'test',NS_SESSION_KEY:'ab'.repeat(32),GOOGLE_CLIENT_ID:'example',GOOGLE_CLIENT_SECRET:'example',NS_ORIGIN:'https://example.org'})
 assert.equal((await call()).statusCode,401)
 const alias=q=>call(q,'','GET',undefined,'alias.example.org')
 assert.equal((await alias('')).statusCode,403)
 assert.equal((await alias('?login')).Location,'https://example.org/api/board?login')
 assert.equal((await alias('?login&code=ignored')).statusCode,403)
 assert.equal((await alias('?code=ignored&state=ignored')).Location,undefined)
 let email='other@example.org'
 const writes=[]
 global.fetch=async (url,opt)=>({ok:true,json:async()=>url.includes(':append?')?(()=>{assert.match(url,/Northstar%20Actions.*valueInputOption=RAW/);const values=JSON.parse(opt.body).values;writes.push(...values);return {updates:{updatedData:{values}}}})():url.includes('token')?{access_token:'example',refresh_token:'mock',scope:'https://www.googleapis.com/auth/spreadsheets'}:url.includes('userinfo')?{email,email_verified:true}:{valueRanges:[
 [['Checked IST','','','','','','','','','','Job ID'],...verifiedRows], [['Time IST','','','','','Run ID'],['2027-01-02 13:00:00','00','Supervisor','Partial','new','run2'],['2027-01-02 11:00:00','00','Supervisor','Completed','old','run1']], [['Company','','','','','','','Listing'],['Acme','Director'],['','Unknown employer role']], [['Found IST','','','','','','','Review']], [['Received IST','','','','','Listing'],['now','test','Director','Acme','','https://example.org'],...Array.from({length:155},()=>['now','test','Director','Acme','','https://example.org']),['now','test','Head and 12 more jobs','Example','','https://example.org/job'],['now','test','Lead','Example','','javascript:alert(1)']], [['Dismissed IST','','Listing']],[["Time IST","Event ID","Listing key","Action","Company","Role","Listing URL","Notes or draft","Agent","Result","Completed IST"],...writes],[],[],[],[],[['Seen IST','','','','','','','Listing URL'],['','Example','Closed','','','No longer listed','','https://example.org/old']],[],[],[],[['Start IST','Finish IST','Status','Listings','Added','Emails','Notes'],['2026-12-31 12:19:43','','Partial','32','7','12','Pending'],['2026-12-29 07:15:00','','Completed']]
 ].map(values=>({values}))}})
 const login=await call('?login&readonly'),state=new URL(login.Location).searchParams.get('state'),cookie=login['Set-Cookie'].split(';')[0]
 assert.equal((await call('?code=x&state=wrong',cookie)).Location,'/?access=denied')
 const cb='?code=x&state='+state
 assert.equal((await call(cb,cookie)).Location,'/?access=denied')
 email=env.NS_OWNER
 const success=await call(cb,cookie),auth=success['Set-Cookie'].split(';')[0]
 assert.match(success['Set-Cookie'],/Secure; HttpOnly/)
 assert.equal((await call('',auth)).body.jobs.length,1)
 assert.equal((await call('',auth+'xxx')).statusCode,401)
 assert.equal((await call('?logout',auth,'POST','https://bad.example')).statusCode,405)
 assert.match((await call('?logout',auth,'POST'))['Set-Cookie'],/Max-Age=0/)
 const initial=(await call('',auth)).body
 assert.equal(initial.intake.status,'Partial')
 assert.equal(initial.intake.added,'7')
 assert.ok(initial.mailWindow.count>150)
 assert.equal(initial.jobs[0].source,'test')
 assert.equal(initial.jobs[0].needsReview,true)
 assert.equal(initial.jobs[0].score,'')
 assert.deepEqual(initial.ready,[])
 verifiedRows.push([new Date(Date.now()-30000).toISOString(),'Verified open','TestCo','CX Head','Mumbai','92','Open checked | Employer form matches the role','https://example.org/jobs/543',new Date(Date.now()-3600000).toISOString(),'Employer','testco:543','https://example.org/jobs/543/apply','High'])
 const loaded=(await call('',auth)).body
 assert.equal(loaded.verifiedFeed.length,1)
 assert.equal(loaded.verifiedFeed[0].title,'CX Head')
 const live=loaded.ready
 assert.equal(live.length,1)
 assert.equal(live[0].apply,'https://example.org/jobs/543/apply')
 const outcome=['2026-12-30 19:00','Rejected','TestCo','CX Head','Mumbai','','Gmail rejection yesterday','https://example.org/jobs/543','','Gmail','testco:543']
 const sent=['2026-12-30 19:00','Applied','Example','Head','','','Sent application yesterday','','','Gmail','msg:123']
 verifiedRows.push(outcome,sent,sent,[...sent.slice(0,2),'Acme','Director',...sent.slice(4,10),'msg:234'],
  ['now','Rejected','Another','Other','','','Poor fit','','','Gmail','msg:345'])
 const reconciled=(await call('',auth)).body
 assert.equal(reconciled.applications.length,4)
 assert.equal(reconciled.applications.find(r=>r.company==='Example').date,'')
 assert.equal(reconciled.applications.find(r=>r.company==='TestCo').status,'Rejected')
 assert.ok(!reconciled.jobs.some(r=>r.company==='TestCo'))
 assert.equal(reconciled.ready.length,0)
 verifiedRows.length=0
 workspace=initial.workspace
 assert.equal(initial.applications.length,2)
 assert.equal(initial.agents.length,16)
 assert.equal(initial.agents[0].status,'Partial')
 const normal=global.fetch
 let reads=0
 global.fetch=async(url,opt)=>url.includes('values:batchGet')&&++reads===1?{ok:false,status:503}:normal(url,opt)
 assert.equal((await call('',auth)).statusCode,200)
 assert.equal(reads,2)
 reads=0
 global.fetch=async()=>{reads++;return {ok:false,status:403}}
 assert.equal((await call('',auth)).statusCode,502)
 assert.equal(reads,1)
 global.fetch=normal
 const edit=await call('?login&edit'),edcb=await call('?code=x&state='+new URL(edit.Location).searchParams.get('state'),edit['Set-Cookie'].split(';')[0]),session=edcb['Set-Cookie'].split(';')[0]
 assert.match(edcb['Set-Cookie'],/Max-Age=604800/)
 assert.equal(new URL(edit.Location).searchParams.get('access_type'),'offline')
 const network=require('../lib/network.cjs')
 const history=[network.header]
 const networkBody={contact:crypto.randomUUID(),event:crypto.randomUUID(),previous:'',values:['Company','Test','','Lead','Research','','LinkedIn DM','','','No','','','=literal','']}
 const saveNetwork=(b,c=session)=>call('?action&networking',c,'POST','https://example.org','example.org',b)
 global.fetch=async (url,opt)=>{
  assert.match(decodeURIComponent(url),/\/values\/'Networking'!A:R/)
  if(opt.method==='POST'){
   assert.match(url,/valueInputOption=RAW/)
   const values=JSON.parse(opt.body).values
   history.push(...values)
   return {ok:true,json:async()=>({updates:{updatedData:{values}}})}
  }
  return {ok:true,json:async()=>({values:history})}
 }
 assert.equal((await saveNetwork(networkBody,auth)).statusCode,403)
 assert.equal((await saveNetwork(networkBody)).statusCode,200)
 assert.equal((await saveNetwork(networkBody)).statusCode,200)
 assert.equal((await call('?networking',session)).body.rows.length,1)
 assert.equal((await saveNetwork({...networkBody,event:crypto.randomUUID()})).statusCode,409)
 global.fetch=normal
 const clock=Date.now
 try{Date.now=()=>clock()+3600000;assert.equal((await call('',session)).body.edit,true)}finally{Date.now=clock}
 const post=(body,c=session,origin='https://example.org')=>call('?action',c,'POST',origin,'example.org',body)
 const op={event:require('node:crypto').randomUUID(),id:initial.jobs[0].id,action:'Shortlist'}
 assert.equal((await post(op,auth)).statusCode,403)
 assert.equal((await post(op,session,'https://bad.example')).statusCode,405)
 assert.equal((await post({...op,action:'Delete'})).statusCode,400)
 assert.equal((await post(op)).statusCode,200)
 assert.equal((await post(op)).statusCode,200)
 assert.equal(writes.length,1)
 assert.equal((await call('',session)).body.saved.length,1)
 const fresh=()=>require('node:crypto').randomUUID()
 assert.equal((await post({...op,event:fresh(),action:'Applied'})).statusCode,409)
 assert.equal((await post({...op,event:fresh(),action:'Applied',version:op.event})).statusCode,200)
 assert.equal((await call('',session)).body.applications.length,3)
 const updated=(await call('',session)).body
 assert.equal((await post({...op,event:fresh(),version:updated.versions[op.id],action:'Interview'})).statusCode,200)
 assert.equal((await call('',session)).body.applications.find(j=>j.id===op.id).status,'Interview')
 await post({...op,event:fresh(),action:'Outreach',note:'=literal'})
 assert.equal((await call('',session)).body.docs[0].detail,'=literal')
 for(let i=0;i<2;i++)await post({...op,event:fresh(),action:'Request',agent:'07'})
 assert.equal((await call('',session)).body.requests.length,1)
 const items=['Resume','Cover letter','Job description','Studio details'].map(action=>({id:op.id,action,event:fresh(),note:action==='Studio details'?JSON.stringify({role:'Regional manager',follow:'2027-01-01'}):'sample '+action}))
 assert.equal((await post({items},auth)).statusCode,403)
 assert.equal((await post({items})).statusCode,200)
 const after=(await call('',session)).body
 assert.equal(after.applications.find(r=>r.id===op.id).follow,'2027-01-01')
 assert.equal(after.docs.length,5)
 const before=writes.length
 assert.equal((await post({items})).statusCode,200)
 assert.equal((await post({items:items.map(x=>({...x,event:fresh()}))})).statusCode,409)
 assert.equal((await post({items:[items[0],{...items[1],id:'another'}]})).statusCode,400)
 assert.equal(writes.length,before)
 const manual={action:'Manual lead',event:fresh(),title:'Test',url:'https://example.org/new',note:'Example description'}
 assert.equal((await post({...manual,url:'javascript:alert(1)'})).statusCode,400)
 assert.equal((await post(manual)).statusCode,200)
 assert.equal((await call('',session)).body.jobs.find(x=>x.url===manual.url).jd,manual.note)
 assert.equal((await post({...manual,event:fresh()})).statusCode,409)
 const existing=initial.applications[0],hold=fresh()
 assert.equal((await post({id:existing.id,event:hold,version:initial.versions[existing.id]||'',action:'On Hold'})).statusCode,200)
 const pending=(await call('',session)).body
 assert.equal(pending.applications.find(r=>r.id===existing.id).status,'On Hold')
 assert.equal((await post({id:existing.id,event:fresh(),version:hold,action:'Withdrawn',note:'Dismissed from pending applications'})).statusCode,200)
 const withdrawn=(await call('',session)).body
 assert.equal(withdrawn.applications.find(r=>r.id===existing.id).status,'Withdrawn')
 assert.equal(withdrawn.applications.length,pending.applications.length)
 assert.equal(withdrawn.applications.find(r=>r.id===existing.id).follow,undefined)
 for(const [action,prefs] of Object.entries(initial.settings)){
  const id='settings-'+action
  const fields=action==='Profile'?{...prefs,name:'Test',roles:'Director'}:prefs
  const save={id,action,event:fresh(),note:JSON.stringify(fields)}
  assert.equal((await post(save,auth)).statusCode,403)
  assert.equal((await post(save)).statusCode,200)
  assert.deepEqual((await call('',session)).body.settings[action],fields)
  assert.equal((await post({...save,event:fresh()})).statusCode,409)
  for(const bad of [action==='Profile'?{target:1,minimum:10}:action==='Board'?{threshold:84}:action==='Sources'?{gmail:'false'}:{cap:5},{token:'forbidden'}])
   assert.equal((await post({...save,event:fresh(),version:save.event,note:JSON.stringify({...fields,...bad})})).statusCode,400)
 }
 }finally{global.fetch=old}
})