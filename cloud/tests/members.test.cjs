const test=require('node:test'),assert=require('node:assert/strict')
const api=require('../api/board.js')
test('two isolated accounts, setup, invitation boundaries and revocation',async t=>{
 const old=global.fetch
 t.after(()=>{global.fetch=old})
 const origin='https://example.org'
 Object.assign(process.env,{NS_OWNER:'owner@example.org',NS_SHEET:'main',NS_SESSION_KEY:'cd'.repeat(32),GOOGLE_CLIENT_ID:'demo',GOOGLE_CLIENT_SECRET:'demo',NS_ORIGIN:origin,NS_INVITE_EPOCH:'1',NS_MEMBERS_DISABLED:'0'})
 const call=async(url='',cookie='',workspace,body)=>{
  const res={setHeader(k,v){this[k]=v},end(v){this.body=v&&JSON.parse(v)}}
  await api({url:'/api/board'+url,method:body?'POST':'GET',body,headers:{origin,host:'example.org',cookie,'content-type':'application/json','x-ns-workspace':workspace}},res)
  return res
 }
 const files={},rows={},access=[]
 let who='owner',shared=false
 global.fetch=async(url,opt)=>{
  const token=opt.headers?.Authorization?.slice(7)
  if(url.includes('/token'))return response({access_token:who,scope:'https://www.googleapis.com/auth/'+(who==='owner'?'spreadsheets':'drive.file')})
  if(url.includes('userinfo'))return response({email:who+'@example.org',sub:who,email_verified:true})
  if(url.includes('/drive/v3/')){
   if(opt.method==='POST'){
    const file=files[token]={...JSON.parse(opt.body),ownedByMe:true,shared:false,id:'book-'+token,trashed:false}
    rows[token]=[]
    return response(file)
   }
   return response({files:files[token]?[{...files[token],shared}]:[]})
  }
  if(token==='owner'){
   assert.ok(url.includes('/main/'))
   return response({valueRanges:[[['Checked IST','','','','','','','','','','Job ID']],[['Time IST','','','','','Run ID']],[['Company','','','','','','','Listing'],['Private owner','Role']],[['Found IST','','','','','','','Review']],[['Received IST','','','','','Listing']],[['Dismissed IST','','Listing']],[['Time IST','Event ID','Listing key','Action','Company','Role','Listing URL','Notes or draft','Agent','Result','Completed IST']],[],[],[],[],[],[],[],[]].map(values=>({values}))})
  }
  access.push([token,url])
  if(!url.includes('/book-'+token))throw Error('wrong workbook')
  if(url.includes('?fields='))return response({sheets:[{properties:{title:'Sheet1'}}]})
  if(opt.body){
   const {values}=JSON.parse(opt.body)
   rows[token].push(...values)
   return response({updatedData:{values},updates:{updatedData:{values}}})
  }
  return response({values:rows[token]})
 }
 function response(data){return {ok:true,json:async()=>structuredClone(data)}}
 const session=r=>r['Set-Cookie'].split(';')[0]
 async function login(name,invite=''){
  who=name
  const r=await call('?login'+(invite?'&invite='+invite:''))
  const q=new URL(r.Location).searchParams
  if(invite)assert.equal(q.get('scope'),'openid email https://www.googleapis.com/auth/drive.file')
  return call('?code=test&state='+q.get('state'),session(r))
 }
 const owner=session(await login('owner'))
 const board=(await call('',owner)).body
 assert.equal(board.applications[0].company,'Private owner')
 const invite=async name=>(await call('?action&invite',owner,board.workspace,{email:name+'@example.org'})).body.url.split('#invite=')[1]
 const first=await invite('first')
 assert.equal((await login('second',first)).Location,'/?access=denied')
 assert.equal((await call('?login&invite='+first+'bad')).Location,'/?access=expired')
 async function setup(name,code){
  const cookie=session(await login(name,code))
  const start=await call('',cookie)
  assert.equal(start.statusCode,428)
  assert.equal(files[name],undefined)
  const key=start.body.workspace
  assert.equal((await call('?action&setup',cookie,key,{})).statusCode,200)
  const d=(await call('',cookie)).body
  assert.equal(d.member,true);assert.equal(d.applications.length,0);assert.equal(d.settings.Apify.enabled,false)
  return {cookie,key}
 }
 const a=await setup('first',first),b=await setup('second',await invite('second'))
 assert.notEqual(a.key,b.key)
 const lead={event:crypto.randomUUID(),action:'Manual lead',title:'Private draft',company:'Demo',url:'https://example.org/job'}
 assert.equal((await call('?action',b.cookie,a.key,lead)).statusCode,409)
 assert.equal((await call('?action',owner,a.key,lead)).statusCode,409)
 assert.equal((await call('?action&invite',a.cookie,a.key,{})).statusCode,403)
 assert.equal((await call('?action',a.cookie,a.key,{action:'Request'})).statusCode,403)
 assert.equal((await call('?action',a.cookie,a.key,lead)).statusCode,200)
 assert.equal((await call('',session(await login('first',first)))).body.jobs[0].title,lead.title)
 assert.equal((await call('',b.cookie)).body.jobs.length,0)
 assert.ok(access.every(([user,url])=>url.includes('/book-'+user)))
 shared=true
 assert.equal((await call('',a.cookie)).statusCode,424)
 process.env.NS_INVITE_EPOCH='2'
 assert.equal((await call('',a.cookie)).statusCode,401)
 assert.equal((await call('?login&invite='+first)).Location,'/?access=expired')
 assert.equal((await call('',owner)).statusCode,200)
})