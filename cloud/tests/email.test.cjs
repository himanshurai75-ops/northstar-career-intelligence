const test=require('node:test'),assert=require('node:assert/strict')
const api=require('../api/board.js')
test('invited email members require verification, separate storage and live sessions',async t=>{
 const old=global.fetch
 t.after(()=>{global.fetch=old})
 const origin='https://example.org'
 Object.assign(process.env,{NS_OWNER:'owner@example.org',NS_SHEET:'main',NS_SESSION_KEY:'cd'.repeat(32),GOOGLE_CLIENT_ID:'demo',GOOGLE_CLIENT_SECRET:'demo',NS_ORIGIN:origin,NS_INVITE_EPOCH:'1',NS_MEMBERS_DISABLED:'0'})
 const call=async(url='',cookie='',workspace,body)=>{
  const res={setHeader(k,v){this[k]=v},end(v){this.body=v&&JSON.parse(v)}}
  await api({url:'/api/board'+url,method:body?'POST':'GET',body,headers:{origin,host:'example.org',cookie,'content-type':'application/json','x-ns-workspace':workspace}},res)
  return res
 }
 Object.assign(process.env,{NS_FIREBASE_PROJECT:'mock-project',NS_FIREBASE_API_KEY:'example',NS_EMAIL_ENABLED:'0',NS_BLOCKED_EMAILS:''})
 const session=r=>r['Set-Cookie'].split(';')[0]
 const response=data=>({ok:true,json:async()=>structuredClone(data)})
 const records={},sent=[]
 let verified=false,validSince=0
 global.fetch=async(url,opt)=>{
  if(url.includes('/token'))return response({access_token:'owner',scope:'https://www.googleapis.com/auth/spreadsheets'})
  if(url.includes('userinfo'))return response({email:'owner@example.org',sub:'owner',email_verified:true})
  const body=opt.body&&JSON.parse(opt.body)
  if(url.startsWith('https://identitytoolkit.googleapis.com/')){
   if(url.includes(':lookup'))return response({users:[{email:body.idToken+'@example.org',localId:body.idToken,emailVerified:verified,validSince}]})
   if(url.includes(':sendOobCode')){sent.push(body.requestType);return response({})}
   return response({idToken:body.email.split('@')[0],expiresIn:3600})
  }
  assert.ok(url.startsWith('https://firestore.googleapis.com/'))
  const uid=opt.headers.Authorization.slice(7)
  const path='/northstarUsers/'+uid+'/journal'
  const docs=records[uid]??={}
  if(body){
   assert.ok(url.endsWith('/documents:commit'))
   for(const w of body.writes){
    assert.ok(w.update.name.includes(path+'/'))
    assert.deepEqual(w.currentDocument,docs[w.update.name]?{updateTime:'previous'}:{exists:false})
    docs[w.update.name]={...w.update,updateTime:'previous'}
   }
   return response({writeResults:body.writes.map(()=>({}))})
  }
  assert.ok(url.includes(path+'?'))
  return response({documents:Object.keys(docs).sort().map(k=>docs[k])})
 }
 const login=await call('?login')
 const owner=session(await call('?code=test&state='+new URL(login.Location).searchParams.get('state'),session(login)))
 const key=require('node:crypto').createHash('sha256').update(JSON.stringify(['owner',origin,process.env.NS_OWNER,'main'])).digest('base64url')
 const invite=async email=>(await call('?action&invite',owner,key,{email})).body.url.split('#invite=')[1]
 const email='member@example.org',code=await invite(email)
 const auth=(mode,extra={})=>call('?action&email','',null,{mode,email,invite:code,password:'mock fixture only',...extra})
 assert.equal((await auth('login')).statusCode,503)
 process.env.NS_EMAIL_ENABLED='1'
 assert.equal((await auth('register',{email:'wrong@example.org'})).statusCode,403)
 assert.equal((await auth('register',{invite:'invalid'})).statusCode,403)
 assert.equal((await auth('register',{password:'short'})).statusCode,400)
 const inspect=invite=>call('?action&email','',null,{mode:'inspect',invite})
 assert.equal((await inspect('invalid')).statusCode,403)
 assert.deepEqual((await inspect(code)).body,{hint:'m•••er@example.org'})
 assert.deepEqual(sent,[])
 assert.equal((await auth('register',{email:undefined})).body.step,'verify')
 const pending=await auth('login')
 assert.equal(pending['Set-Cookie'],undefined)
 assert.equal(pending.body.step,'unverified')
 assert.equal((await auth('resend')).body.step,'verify')
 assert.equal((await auth('reset')).body.step,'reset')
 assert.deepEqual(sent,['VERIFY_EMAIL','VERIFY_EMAIL','PASSWORD_RESET'])
 verified=true
 const a=session(await auth('login')),b=session(await auth('login',{email:'two@example.org',invite:await invite('two@example.org')}))
 const board=(await call('',a)).body
 assert.ok(board.passwordMember)
 const lead={event:crypto.randomUUID(),action:'Manual lead',title:'Private draft',company:'Demo',url:'https://example.org/job'}
 assert.equal((await call('?action',b,board.workspace,lead)).statusCode,409)
 assert.equal((await call('?action&invite',a,board.workspace,{})).statusCode,403)
 assert.equal((await call('?action',a,board.workspace,lead)).statusCode,200)
 assert.equal((await call('',a)).body.jobs[0].title,lead.title)
 assert.equal((await call('',b)).body.jobs.length,0)
 process.env.NS_BLOCKED_EMAILS=email
 assert.equal((await call('',a)).statusCode,401)
 assert.equal((await auth('login')).statusCode,403)
 validSince=Date.now()/1000+10
 assert.equal((await call('',b)).statusCode,401)
})
