// Email pilot. Firebase performs credential verification and handles recovery mail.
const clock=()=>Date.now()
const ready=()=>process.env.NS_EMAIL_ENABLED==='1'&&/^[-a-z0-9]{6,30}$/.test(process.env.NS_FIREBASE_PROJECT||'')&&!!process.env.NS_FIREBASE_API_KEY
const blocked=address=>(process.env.NS_BLOCKED_EMAILS||'').toLowerCase().split(',').map(s=>s.trim()).includes(address)
async function firebase(op,body){
 const url='https://identitytoolkit.googleapis.com/v1/accounts:'+op+'?key='+encodeURIComponent(process.env.NS_FIREBASE_API_KEY)
 const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(12000),redirect:'error'})
 if(!response.ok){
  const message=(await response.json().catch(()=>({}))).error?.message
  const err=new Error('Identity unavailable')
  err.code=message
  throw err
 }
 return response.json()
}
async function verified(token,email){
 const account=(await firebase('lookup',{idToken:token})).users?.[0]
 if(!account||account.disabled||account.email?.toLowerCase()!==email||!/^[-a-zA-Z0-9_]{1,128}$/.test(account.localId))return null
 return account
}
async function authenticate({input,invite,owner,cookie,json}){
 if(!ready())return json(503,{error:'disabled'})
 const {email,password,mode}=input||{}
 if(!invite?.email||blocked(invite.email)||invite.email===owner.toLowerCase())return json(403,{error:'invitation'})
 if(mode==='inspect'){
  const [local,domain]=invite.email.split('@')
  return json(200,{hint:local[0]+'•••'+(local.length>4?local.slice(-2):'')+'@'+domain})
 }
 // The server uses only the signed invitation address. Reject mismatches from older clients.
 if(email!==undefined&&(typeof email!=='string'||email.trim().toLowerCase()!==invite.email))return json(403,{error:'invitation'})
 if(mode==='reset'){
  try{await firebase('sendOobCode',{requestType:'PASSWORD_RESET',email:invite.email})}
  catch(e){if(e.code!=='EMAIL_NOT_FOUND')return json(503,{error:'retry'})}
  return json(200,{step:'reset'})
 }
 if(!['register','login','resend'].includes(mode)||typeof password!=='string'||password.length>256||!password||(mode==='register'&&password.length<12))return json(400,{error:'invalid'})
 try{
  const auth=await firebase(mode==='register'?'signUp':'signInWithPassword',{email:invite.email,password,returnSecureToken:true})
  if(!auth.idToken)return json(401,{error:'credentials'})
  const account=await verified(auth.idToken,invite.email)
  if(!account)return json(401,{error:'credentials'})
  if(account.emailVerified!==true){
   if(mode==='login')return json(200,{step:'unverified'})
   try{await firebase('sendOobCode',{requestType:'VERIFY_EMAIL',idToken:auth.idToken})}
   catch{return json(503,{error:'delivery'})}
   return json(200,{step:'verify'})
  }
  const ttl=Math.min(2700,Number(auth.expiresIn)-60,Math.floor((invite.exp-clock())/1000))
  if(!(ttl>0))return json(401,{error:'expired'})
  cookie({owner,member:true,provider:'password',token:auth.idToken,sub:account.localId,email:invite.email,epoch:invite.epoch,until:invite.exp,edit:true,project:process.env.NS_FIREBASE_PROJECT,issued:Math.floor(clock()/1000)},ttl)
  return json(200,{step:'ready'})
 }catch(e){
  if(['INVALID_LOGIN_CREDENTIALS','EMAIL_EXISTS','INVALID_PASSWORD','EMAIL_NOT_FOUND','USER_DISABLED'].includes(e.code))return json(401,{error:'credentials'})
  return json(503,{error:'retry'})
 }
}
async function validSession(state){
 if(!ready()||state.project!==process.env.NS_FIREBASE_PROJECT||blocked(state.email))return false
 const user=await verified(state.token,state.email)
 return user?.emailVerified===true&&user.localId===state.sub&&Number(user.validSince||0)<=state.issued
}
async function workspace(state,header){
 const root='projects/'+state.project+'/databases/(default)/documents'
 const path=root+'/northstarUsers/'+state.sub
 const base='https://firestore.googleapis.com/v1/'
 const headers={Authorization:'Bearer '+state.token,'Content-Type':'application/json'}
 const opts={headers,redirect:'error'}
 const rows=[header]
 let cursor,head,revision=0,total=0
 do{
  const params=new URLSearchParams({pageSize:'100',orderBy:'__name__'})
  if(cursor)params.set('pageToken',cursor)
  const res=await fetch(base+path+'/journal?'+params,{...opts,signal:AbortSignal.timeout(12000)})
  if(!res.ok)throw Error('Storage unavailable')
  const page=await res.json()
  for(const entry of page.documents||[]){
   const raw=entry.fields?.payload?.stringValue
   total+=Buffer.byteLength(raw)
   if(total>3000000)throw Error('Board capacity')
   if(entry.name===path+'/journal/head'){
    head=entry.updateTime
    revision=Number(raw)
   }else{
    if(entry.name!==path+'/journal/'+String(rows.length).padStart(10,'0'))throw Error('Journal ordering')
    const row=JSON.parse(raw)
    if(!Array.isArray(row)||!row.every(v=>typeof v==='string'))throw Error('Invalid journal')
    rows.push(row)
   }
  }
  cursor=page.nextPageToken
 }while(cursor)
 if(revision!==rows.length-1)throw Error('Journal changed')
 return {values:rows,async append(values){
  const write=(id,payload,currentDocument)=>({update:{name:path+'/journal/'+id,fields:{payload:{stringValue:payload}}},currentDocument})
  const writes=values.map((row,i)=>write(String(revision+i+1).padStart(10,'0'),JSON.stringify(row),{exists:false}))
  if(total+Buffer.byteLength(JSON.stringify(writes))>3000000)return 413
  writes.push(write('head',String(revision+values.length),head?{updateTime:head}:{exists:false}))
  const r=await fetch(base+root+':commit',{...opts,method:'POST',signal:AbortSignal.timeout(12000),body:JSON.stringify({writes})})
  if(!r.ok)return [409,412].includes(r.status)?409:502
  return (await r.json()).writeResults?.length===writes.length?200:502
 }}
}
module.exports={ready,blocked,authenticate,validSession,workspace}
