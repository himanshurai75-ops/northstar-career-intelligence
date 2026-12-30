const {randomBytes,createHash,createCipheriv,createDecipheriv}=require('node:crypto')
const rnd=()=>randomBytes(32).toString('base64url')
const hash=s=>createHash('sha256').update(s).digest('base64url')
function seal(data,key){
 const iv=randomBytes(12), c=createCipheriv('aes-256-gcm',key,iv)
 return Buffer.concat([iv,c.update(JSON.stringify(data)),c.final(),c.getAuthTag()]).toString('base64url')
}
function open(raw,key){
 try{
  const b=Buffer.from(raw,'base64url'),d=createDecipheriv('aes-256-gcm',key,b.subarray(0,12))
  d.setAuthTag(b.subarray(-16))
  const v=JSON.parse(Buffer.concat([d.update(b.subarray(12,-16)),d.final()]))
  if(v.exp>Date.now())return v
 }catch{}
 return {}
}
const sections=[
 ['Agent Review','A1:R1000','Checked IST','Job ID',10],
 ['Agent Review','W1:AB2000','Time IST','Run ID',5],
 ['Applications','A1:H1000','Company','Listing',7],
 ['Cloud Review','A1:H500','Found IST','Review',7],
 ['Gmail Intake','A1:F151','Received IST','Listing',5],
 ['Dismissed','A1:F1000','Dismissed IST','Listing',2]
]
const link=s=>{try{let u=new URL(s);if(u.protocol==='https:'&&!u.username&&!u.password)return u.href}catch{}return ''}
function board(ranges){
 const [review,events,apps,cloud,mail,hidden]=sections.map(([, ,first,last,col],i)=>{
  const [head,...rows]=ranges[i].values
  if(head[0]!==first||head[col]!==last)throw Error('Schema')
  return rows.filter(r=>r.length)
 })
 const clean=s=>String(s||'').trim().toLowerCase().replace(/\s+/g,' ')
 const pair=(c,t)=>clean(c)+'|'+clean(t)
 const omit=new Set([...hidden.map(r=>pair(r[1],r[2])),...apps.map(r=>pair(r[0],r[1]))])
 const skip=new Set(apps.map(r=>link(r[7])).filter(Boolean))
 const jobs=[]
 function add(r){
  r.url=link(r.url)
  const k=pair(r.company,r.title)
  if(!r.title||!r.url||skip.has(r.url)||omit.has(k))return
  skip.add(r.url);jobs.push(r)
 }
 for(const r of review)if(!/run|exclu|closed|applied|expired|dismiss|reject|archiv/i.test(r[1]))add({title:r[3],company:r[2],place:r[4],status:r[1],detail:r[6],url:r[7],date:r[0],score:r[5]})
 for(const r of cloud)if(!/dismiss|closed|expired|applied|reject|hide/i.test(r[7]))add({title:r[2],company:r[1],place:r[3],detail:r[4],url:r[5],date:r[0],status:'Review'})
 for(const r of mail)add({title:r[2],company:r[3],place:r[4],url:r[5],date:r[0],status:'Email lead'})
 return {jobs:jobs.sort((a,b)=>String(b.date).localeCompare(String(a.date))),
 applications:apps.filter(r=>r[0]&&r[1]).map(r=>({title:r[1],company:r[0],place:r[2],status:r[3],date:r[4],url:link(r[7])})),
 activity:events.filter(r=>r[5]).reverse().map(r=>({title:r[1]+' · '+r[2],status:r[3],detail:r[4],date:r[0]})),
 last:review.filter(r=>r[1]==='Run'&&/^NS-\d{8}-\d{2}-IST$/.test(r[10])).sort((a,b)=>b[10].localeCompare(a[10]))[0]?.[6]||''}
}
async function get(url,opt={}){
 const r=await fetch(url,{...opt,signal:AbortSignal.timeout(12000),redirect:'error'})
 if(!r.ok)throw Error('Remote request failed')
 return r.json()
}
module.exports=async(req,res)=>{
 res.setHeader('Cache-Control','private, no-store')
 const json=(code,v)=>{res.statusCode=code;res.setHeader('Content-Type','application/json');res.end(JSON.stringify(v))}
 const redirect=url=>{res.statusCode=303;res.setHeader('Location',url);res.end()}
 const {NS_ORIGIN:origin,NS_OWNER:owner,GOOGLE_CLIENT_ID:client_id,GOOGLE_CLIENT_SECRET:client_secret,NS_SHEET:sheet,NS_SESSION_KEY:secret}=process.env
 if(!origin||!owner||!client_id||!client_secret||!sheet||!secret||!/^https:\/\/[a-z0-9.-]+$/.test(origin)||!/^[-\w]+$/.test(sheet)||!/^([0-9a-f]{64})$/i.test(secret))return json(503,{error:'setup'})
 if(req.headers.host!==new URL(origin).host){
  if(req.method==='GET'&&req.url==='/api/board?login')return redirect(origin+'/api/board?login')
  return json(403,{error:'domain',origin})
 }
 const key=Buffer.from(secret,'hex'), q=new URL(req.url,origin).searchParams
 const sid='__Host-ns',ttl=2700
 const state=open((req.headers.cookie||'').split(/;\s*/).find(x=>x.startsWith(sid+'='))?.slice(sid.length+1),key)
 const cookie=(v,n)=>res.setHeader('Set-Cookie',sid+'='+(n?seal({...v,exp:Date.now()+n*1000},key):'')+'; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age='+n)
 const redirect_uri=origin+'/api/board',scope='openid email https://www.googleapis.com/auth/spreadsheets.readonly'
 if(req.method==='POST'&&req.headers.origin===origin&&q.has('logout')){cookie({},0);return json(200,{ok:true})}
 if(req.method!=='GET')return json(405,{error:'method'})
 try{
  if(q.has('login')){
   const state=rnd(),verifier=rnd()
   cookie({state,verifier},600)
   return redirect('https://accounts.google.com/o/oauth2/v2/auth?'+new URLSearchParams({client_id,redirect_uri,scope,response_type:'code',state,code_challenge:hash(verifier),code_challenge_method:'S256',prompt:'select_account'}))
  }
  if(q.has('code')||q.has('error')){
   if(!state.state||state.state!==q.get('state')||!q.has('code'))return redirect('/?access=denied')
   const token=await get('https://oauth2.googleapis.com/token',{method:'POST',body:new URLSearchParams({client_id,client_secret,redirect_uri,code:q.get('code'),grant_type:'authorization_code',code_verifier:state.verifier})})
   const user=await get('https://openidconnect.googleapis.com/v1/userinfo',{headers:{Authorization:'Bearer '+token.access_token}})
   if(user.email_verified!==true||user.email?.toLowerCase()!==owner.toLowerCase()){cookie({},0);return redirect('/?access=denied')}
   cookie({token:token.access_token,owner,sheet},Math.min(ttl,token.expires_in||ttl))
   return redirect('/')
  }
  if(!state.token||state.owner!==owner||state.sheet!==sheet)return json(401,{error:'login'})
  const params=new URLSearchParams()
  for(const [tab,range] of sections)params.append('ranges',"'"+tab+"'!"+range)
  const result=await get('https://sheets.googleapis.com/v4/spreadsheets/'+sheet+'/values:batchGet?'+params,{headers:{Authorization:'Bearer '+state.token}})
  return json(200,board(result.valueRanges))
 }catch{return q.has('code')?redirect('/?access=denied'):json(502,{error:'unavailable'})}
}
