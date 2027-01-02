const readyToApply=require('../lib/ready.cjs')
const emailAuth=require('../lib/email.cjs')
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
 ['Gmail Intake','A1:H1002','Received IST','Listing',5],
 ['Dismissed','A1:F1000','Dismissed IST','Listing',2]
]
const link=s=>{try{let u=new URL(s);if(u.protocol==='https:'&&!u.username&&!u.password)return u.href}catch{}return ''}
const header=["Time IST","Event ID","Listing key","Action","Company","Role","Listing URL","Notes or draft","Agent","Result","Completed IST"]
const agents=['Supervisor','Profile Intelligence','Career Strategist','Personal Branding','Job Hunter','Vacancy Verifier','Matching Analyst','Company Researcher','Resume Tailor','Networker','WIN Strategist','Interview Coach','Salary Negotiator','Board Manager','Application Tracker','Quality & Learning']
const stages=['Applied','Interested','To Apply','Recruiter Contacted','Screening','Interview','Final Round','On Hold','Offer','Rejected','Withdrawn','Accepted']
const moves=['Shortlist',...stages,'Dismiss','Expired','Restore']
const drafts=['Resume','Cover letter','Outreach','Job description','Studio details']
const channels=['LinkedIn jobs','Hiring posts','iimjobs','Indeed','India feed']
const defaults={Sources:{"gmail":true,"linkedin":true,"naukri":true,"indeed":true,"iimjobs":true,"glassdoor":true,"posts":true,"employers":true,"other":true},Profile:{resumeName:'',resumeText:'',email:'',phone:'',name:'',headline:'',city:'',experience:0,leadership:0,roles:'',industries:'',locations:'',mode:'Any',minimum:0,target:0,exclude:'',skills:''},Board:{email:true,threshold:85,hours:72,rows:24},Apify:{enabled:true,cap:4,sources:channels,show:true}}
const int=(x,min,max)=>Number.isInteger(x)&&x>=min&&x<=max
function validateConfig(action,note){
 try{
  const v=JSON.parse(note),base=defaults[action]
  if(action==='Profile'&&v&&typeof v==='object')for(const k of ['resumeName','resumeText','email','phone'])if(!Object.hasOwn(v,k))v[k]=''
  if(!v||!Object.hasOwn(defaults,action)||Object.keys(v).length!==Object.keys(base).length||Object.keys(base).some(k=>!Object.hasOwn(v,k)||typeof v[k]!==typeof base[k]))return
  if(action==='Sources')return v
  if(action==='Profile'){
   if(!['Any','Prefer remote or hybrid','Remote only','Hybrid only','On-site only'].includes(v.mode)||!int(v.experience,0,80)||!int(v.leadership,0,v.experience)||!int(v.minimum,0,9999)||!int(v.target,v.minimum,9999))return
   if(v.resumeText.length>20000||v.resumeText.includes('\x00'))return
   for(const k in v)if(k!=='resumeText'&&typeof v[k]==='string'&&(v[k].length>600||/[\x00-\x1f]/.test(v[k])))return
   if(!v.name.trim()||!v.roles.trim())return
  }else if(action==='Board'){
   if(!int(v.threshold,85,100)||![24,48,72].includes(v.hours)||![12,24,48].includes(v.rows))return
  }else if(!Array.isArray(v.sources)||v.sources.some(s=>!channels.includes(s))||new Set(v.sources).size!==v.sources.length||Math.round(v.cap*100)/100!==v.cap||v.cap<0||v.cap>4||(v.enabled&&(!v.sources.length||!v.cap)))return
  return v
 }catch{return}
}
function journal(data,rows){
 if(!rows||header.some((v,i)=>v!==rows[0]?.[i]))throw Error('Actions header')
 const records=new Map(),original=new Map(),states=new Map()
 const identify=r=>r.id|| (r.url?hash(r.url):hash(JSON.stringify([r.company,r.title,r.date,r.place])))
 for(const r of [...data.jobs,...data.applications]){
  r.id=identify(r)
  records.set(r.id,r)
 }
 for(const r of data.applications)original.set(r.id,r)
 const allApps=data.applications
 const docs=new Map()
 data.versions={}
 data.settings={...defaults};data.savedAt={};data.channels=channels
 data.stages=stages
 data.requests=[];data.history=[]
 for(const [date,event,id,action,company,title,url,note,agent,result,finished] of rows.slice(1)){
  if(!event)continue
  if(Object.hasOwn(defaults,action)&&id==='settings-'+action){
   const v=validateConfig(action,note)
   if(v){data.settings[action]=v;data.versions[id]=event;data.savedAt[action]=date}
   continue
  }
  if(action==='Request'){
   data.requests.unshift({jobId:id,agentId:agent,title:agent+' · '+agents[Number(agent)],status:finished?'Processed':'Queued',date:finished||date,detail:[title,note,result].filter(Boolean).join('\n'),url:link(url)})
   continue
  }
  if(!records.has(id)&&link(url)&&hash(url)===id)records.set(id,{id,company,title,url,date,status:'Saved lead'})
  const job=records.get(id)
  if(!job)continue
  if(action==='Manual lead'){job.jd=note;job.source='Manual';job.status='Review';continue}
  if(moves.includes(action)){
   data.versions[id]=event;states.set(id,{action,date,title,company,note,applied:action==='Applied'?date:states.get(id)?.applied})
   data.history.unshift({title,company,status:action,date,detail:note,url:job.url})
  }
  if(drafts.includes(action))data.versions[id+action]=event
  if(drafts.includes(action))docs.set(id+action,{...job,status:action,date,detail:note})
 }
 for(const doc of docs.values())if(doc.status==='Studio details'){
  const job=records.get(doc.id)
  try{
   const info=JSON.parse(doc.detail)
   if(typeof info.company==='string'&&info.company.trim())job.company=info.company
   if(typeof info.role==='string'&&info.role.trim())job.title=info.role
   if(/^\d{4}-\d\d-\d\d$/.test(info.follow))job.follow=info.follow
   if(/^\d{4}-\d\d-\d\d$/.test(info.applied))job.applied=info.applied
  }catch{}
 }
 data.saved=[];data.archive=[];data.jobs=[];data.applications=[...allApps]
 for(const job of records.values()){
  const s=states.get(job.id),action=s?.action
  if(original.has(job.id)){
   if(stages.includes(action))job.status=action
   if(job.applied||s?.applied)job.date=job.applied||s.applied
   continue
  }
  else if(stages.includes(action))data.applications.unshift({...job,status:action,cloud:true,date:job.applied||s.applied||(['Interested','To Apply','Recruiter Contacted'].includes(action)?'':s.date),detail:'Updated '+s.date+' IST'})
  else if(action==='Shortlist')data.saved.unshift({...job,status:'Shortlisted',date:s.date})
  else if(action==='Dismiss'||action==='Expired')data.archive.unshift({...job,detail:s.note||job.detail,title:s.title||job.title,company:s.company||job.company,date:s.date,status:action==='Dismiss'?'Dismissed':action})
  else data.jobs.push(job)
 }
 data.captures=data.jobs.filter(x=>x.status==='Apify')
 for(const r of data.applications)if(r.status==='Withdrawn')delete r.follow
 if(!data.settings.Apify.show)data.jobs=data.jobs.filter(x=>x.status!=='Apify')
 data.docs=[...docs.values()].sort((a,b)=>b.date.localeCompare(a.date))
 data.agents=agents.map((name,i)=>{
  const id=String(i).padStart(2,'0'),last=data.activity.find(r=>r.title.startsWith(id+' · '))
  return {agent:id,title:id+' · '+name,status:last?.status||'No recorded event',date:last?.date,detail:last?last.title+' — '+last.detail:''}
 })
 data.activity=[...data.activity,...data.history].sort((a,b)=>b.date.localeCompare(a.date))
 return {data,records,original,states}
}
function prepare(input,ctx,rows){
 const {id,action,event,note='',agent='',version=''}=input||{}
 if(typeof event!=='string'||!/^[-a-z0-9]{36}$/i.test(event)||typeof note!=='string'||note.length>28000)return
 if(action==='Manual lead'){
  const {url,title,company=''}=input
  if(typeof url!=='string'||!link(url)||url.length>1800||typeof title!=='string'||!title.trim()||title.length>300||typeof company!=='string'||company.length>160)return
  const key=hash(link(url))
  if(ctx.records.has(key)||rows.some(r=>r[1]===event))return {conflict:true}
  return {row:[new Date(Date.now()+19800000).toISOString().slice(0,19).replace('T',' '),event,key,action,company.trim(),title.trim(),link(url),note,'']}
 }
 const job=ctx.records.get(id)
 if(typeof action!=='string')return
 if(Object.hasOwn(defaults,action)){
  if(id!=='settings-'+action||!validateConfig(action,note))return
 }else if(action==='Request'){
  if(typeof agent!=='string'||!/^0[0-9]$|^1[0-5]$/.test(agent)||(!job&&id!=='general')||note.length>1600)return
 }else if(!job||(!moves.includes(action)&&!drafts.includes(action)))return
 const old=rows.find(r=>r[1]===event)
 if(old)return old[2]===id&&old[3]===action?{duplicate:true}:null
 if(moves.includes(action)&&ctx.original.has(id)&&!stages.includes(action))return
 if(stages.includes(action)&&!['Applied','Interested','To Apply','Recruiter Contacted'].includes(action)&&!ctx.data.applications.some(r=>r.id===id))return
 if(drafts.includes(action)&&!note.trim())return
 const prev=rows.slice(1).reverse().find(r=>r[2]===id&&(moves.includes(action)?moves.includes(r[3]):r[3]===action))
 if(action!=='Request'&&version!==(prev?.[1]||''))return {conflict:true}
 if(action==='Request'&&rows.some(r=>r[2]===id&&r[3]===action&&r[8]===agent&&!r[10]))return {duplicate:true}
 const time=new Date(Date.now()+19800000).toISOString().slice(0,19).replace('T',' ')
 return {row:[time,event,id,action,job?.company||'',job?.title||'',job?.url||'',note,agent]}
}

function suspectMail(rows){
 const groups=new Map(),suspect=new Set()
 for(const r of rows){
  const url=link(r[5])
  if(!url)continue
  if(/\b(?:and|plus)\s+\d+\s+(?:more\s+)?jobs?\b|\b\d+\s+new jobs? for you\b/i.test(r[2]))suspect.add(url)
  if(!r[0]||!r[1]||!r[2])continue
  const key=JSON.stringify(r.slice(0,5).map(s=>String(s).trim().toLowerCase().replace(/\s+/g,' ')))
  if(!groups.has(key))groups.set(key,new Set())
  groups.get(key).add(url)
 }
 for(const group of groups.values())if(group.size>=3)for(const url of group)suspect.add(url)
 return suspect
}
function board(ranges,actions){
 const [posts,apify,stats,outreach,shared=[],schedule=[],history=[],local=[],runs=[]]=ranges.slice(sections.length+1).map(x=>x.values||[])
 const [review,events,apps,cloud,mail,hidden]=sections.map(([, ,first,last,col],i)=>{
  const [head,...rows]=ranges[i].values
  if(head[0]!==first||head[col]!==last)throw Error('Schema')
  return rows.filter(r=>r.length)
 })
 const clean=s=>String(s||'').trim().toLowerCase().replace(/\s+/g,' ')
 const pair=(c,t)=>clean(c)+'|'+clean(t)
 // Reconcile explicit email outcomes without editing the workbook or inventing application dates.
 const listing=url=>{
  const value=link(url)
  if(!value)return ''
  const u=new URL(value)
  const id=/^(?:[\w-]+\.)*linkedin\.com$/i.test(u.hostname)&&u.pathname.match(/^\/jobs\/view\/(?:.*-)?(\d+)\/?$/)?.[1]
  return id?'linkedin:'+id:value
 }
 const omit=new Set([...hidden.map(r=>pair(r[1],r[2])),...apps.map(r=>pair(r[0],r[1]))])
 const skip=new Set(apps.map(r=>listing(r[7])).filter(Boolean))
 const manual=new Map()
 for(const [,event,id,action,c,t,url] of actions.slice(1)){
  if(event&&moves.includes(action)&&link(url)&&hash(url)===id)manual.set(id,{action,key:pair(c,t),url:listing(url)})
 }
 const tracked=new Map()
 for(const [id,m] of manual)if(stages.includes(m.action)||['Dismiss','Expired'].includes(m.action)){
  tracked.set(m.key,id)
  tracked.set(m.url,id)
 }
 const inferred=[],seen=new Set()
 for(const r of review.slice().sort((a,b)=>String(b[0]).localeCompare(String(a[0])))){
  const [,stage,company,title,place,,proof,url,,source,key]=r
  if(!/^(Rejected|Applied|Expired|Closed|Dismissed)$/i.test(stage))continue
  const ref=listing(url),k=pair(company,title)
  const duplicate=omit.has(k)||(ref&&skip.has(ref))||seen.has(key)
  if(ref)skip.add(ref)
  if(clean(company)&&clean(title))omit.add(k)
  if(key)seen.add(key)
  if(duplicate||!clean(company)||!clean(title)||!clean(key)||clean(source)!=='gmail')continue
  const rejected=stage==='Rejected'&&/^Gmail rejection\b/i.test(proof)
  const sent=stage==='Applied'&&/^Sent application\b/i.test(proof)
  const confirmed=stage==='Applied'&&/^Gmail acknowledg(?:e)?ment\b/i.test(proof)
  if(!rejected&&!sent&&!confirmed)continue
  const id=hash(link(url)||'review:'+key)
  const prior=tracked.get(ref)||tracked.get(k)
  if(prior&&(prior!==id||['Dismiss','Expired'].includes(manual.get(prior).action)))continue
  inferred.push({id,company,title,place,status:stage,date:'',url:link(url),
   source:'Supervisor · Gmail',detail:(rejected?'Rejection received':sent?'Application sent':'Application acknowledged')+' · Checked '+r[0]})
 }
 if(shared.length&&(shared[0][0]!=='Seen IST'||shared[0][7]!=='Listing URL'))throw Error('Lead headers')
 const meta=new Map()
 for(const r of shared.slice(1)){
  const url=link(r[7])
  if(!url)continue
  if(/^(?:Archive|No longer listed|Closed|Expired|Dismissed|Applied|Withdrawn|On Hold|Rejected)$/i.test(r[5])){skip.add(listing(url));continue}
  if(!meta.has(url))meta.set(url,r)
 }
 const flagged=suspectMail(mail)
 const jobs=[]
 function add(r){
  r.title=String(r.title||'').trim()
  r.url=link(r.url)
  const k=pair(r.company,r.title)
  if(!r.title||!r.url||skip.has(listing(r.url))||omit.has(k))return
  const m=meta.get(r.url)
  if(m){
   r.score=r.score||m[6]||''
   r.channel=m[9];r.source=r.source||m[1];r.published=m[8];r.company=r.company||m[3];r.place=r.place||m[4]
  }
  if(flagged.has(r.url)&&r.status==='Email lead'){r.needsReview=true;r.score='';r.jd='';r.detail='Check the original listing. The email contains a digest headline or repeated details across different job IDs.'}
  if(omit.has(pair(r.company,r.title)))return
  skip.add(listing(r.url));jobs.push(r)
 }
 for(const r of review)if(!/outside window|run|exclu|closed|applied|expired|dismiss|reject|archiv/i.test(r[1]))add({title:r[3],company:r[2],place:r[4],status:r[1],detail:r[6],url:r[7],date:r[0],score:r[5],source:r[9],jd:r[17],apply:link(r[11])})
 for(const r of cloud)if(!/dismiss|closed|expired|applied|reject|hide/i.test(r[7]))add({title:r[2],company:'',source:r[1],place:r[3],detail:r[4],url:r[5],date:r[0],status:'Review'})
 for(const r of mail.slice(0,1000))add({channel:'Gmail',source:r[1],title:r[2],company:r[3],place:r[4],url:r[5],date:r[0],jd:r[6]||'',detail:r[7]||'',status:'Email lead'})
 for(const r of posts.slice(1))add({title:String(r[4]||'').slice(0,100),source:'LinkedIn post',status:'Hiring signal',jd:r[4],detail:[r[1],r[4]].join(' · '),url:r[2]})
 for(const r of apify.slice(1))add({title:r[2],company:r[3],place:r[4],source:r[0],status:'Apify',url:r[5],date:r[6]||r[7]})
 for(const r of meta.values())add({title:r[2],company:r[3],place:r[4],source:r[1],status:r[9]==='Gmail'?'Email lead':r[9]==='Apify'?'Apify':r[9]==='Employer'?'Listed':'Review',date:r[0],url:r[7]})
 const receipts=runs[0]?.[0]==='Start IST'&&runs[0]?.[2]==='Status'&&runs[0]?.[6]==='Notes'
  ?runs.slice(1).filter(r=>r[0]).sort((a,b)=>String(b[0]).localeCompare(String(a[0]))):[]
 const intake=receipts[0]
 return {mailWindow:{flagged:jobs.filter(r=>r.needsReview).length,count:Math.min(mail.length,1000),limited:mail.length>1000,oldest:mail[Math.min(mail.length,1000)-1]?.[0]},
 intakeHistory:receipts.slice(0,50).map(r=>({date:r[0],status:r[2],finish:r[1]})),
 intake:intake?{date:intake[0],finish:intake[1],status:intake[2],added:intake[4],emails:intake[5],detail:String(intake[6]||'').slice(0,800)}:null,
 schedule:schedule.slice(1).filter(r=>r[0]).map(r=>({title:r[0],status:r[4],date:r[9]||r[3],detail:[r[1],r[2],r[7],r[6]?'Next '+r[6]:''].filter(Boolean).join(' · ')})),
 revisions:history.slice(1).filter(r=>r[2]).map(r=>({title:r[2],company:r[1],date:r[0],status:r[3],detail:'Desktop revision '+r[4]})),
 desktop:local.slice(1).filter(r=>r[0]).map(r=>({date:r[0],title:r[1],status:r[2],detail:r[3]})),
 metrics:stats.slice(1).filter(r=>r[0]).map(r=>({title:r[0],detail:'Today '+r[1]+' · Yesterday '+r[2]+' · Week '+r[3]})),pipeline:outreach.slice(1).filter(r=>r[1]).map(r=>({title:r[1],company:r[0],detail:'Contact saved '+r[2]+' · Draft saved '+r[3]+' · Contacted '+r[4]})),jobs:jobs.sort((a,b)=>(Date.parse(b.date)||0)-(Date.parse(a.date)||0)),
 applications:[...inferred,...apps.filter(r=>r[1]).map(r=>({title:r[1],company:r[0]||'Company unconfirmed',place:r[2],status:r[3],date:r[4],url:link(r[7])}))],
 activity:events.filter(r=>r[5]&&r[0]).reverse().sort((a,b)=>String(b[0]).localeCompare(String(a[0]))).map(r=>({runId:r[5],title:String(r[1]).padStart(2,'0')+' · '+r[2],status:r[3],detail:r[4],date:r[0]})),
 last:review.filter(r=>r[1]==='Run'&&/^NS-\d{8}-\d{2}-IST$/.test(r[10])).sort((a,b)=>b[10].localeCompare(a[10]))[0]?.[6]||''}
}
async function employerJD(raw){
 const u=new URL(raw),parts=u.pathname.split('/').filter(Boolean)
 let value
 if(['boards.greenhouse.io','job-boards.greenhouse.io'].includes(u.hostname)&&/^[a-z0-9_-]+$/i.test(parts[0])&&parts[1]==='jobs'&&/^\d+$/.test(parts[2])){
  value=(await get('https://boards-api.greenhouse.io/v1/boards/'+parts[0]+'/jobs/'+parts[2])).content
 }else if(u.hostname==='jobs.smartrecruiters.com'&&/^[a-z0-9_-]+$/i.test(parts[0])&&/^\d{6,}(?:-|$)/.test(parts[1])){
  const j=await get('https://api.smartrecruiters.com/v1/companies/'+parts[0]+'/postings/'+parts[1].split('-')[0])
  value=Object.values(j.jobAd?.sections||{}).map(x=>[x.title,x.text].filter(Boolean).join('\n')).join('\n')
 }else if(['jobs.lever.co','jobs.eu.lever.co'].includes(u.hostname)&&/^[a-z0-9_-]+$/i.test(parts[0])&&/^[a-f0-9-]{36}$/i.test(parts[1])){
  const j=await get('https://api.'+(u.hostname==='jobs.eu.lever.co'?'eu.':'')+'lever.co/v0/postings/'+parts[0]+'/'+parts[1]+'?mode=json')
  value=[j.descriptionPlain,...(j.lists||[]).map(x=>x.text+'\n'+x.content),j.additionalPlain].filter(Boolean).join('\n')
 }else if(u.hostname==='jobs.ashbyhq.com'&&/^[a-z0-9_-]+$/i.test(parts[0])&&/^[a-f0-9-]{36}$/i.test(parts[1])){
  const j=await get('https://api.ashbyhq.com/posting-api/job-board/'+parts[0])
  value=j.jobs?.find(x=>x.jobUrl?.split('?')[0].endsWith('/'+parts[1]))?.descriptionPlain
 }
 return typeof value==='string'?value.replaceAll('&lt;','<').replaceAll('&gt;','>').replace(/<\/?(?:p|div|li|br)\b[^>]*>/gi,'\n').replace(/<[^>]*>/g,' ').replaceAll('&amp;','&').replaceAll('&nbsp;',' ').replace(/\n\s*\n/g,'\n').trim().slice(0,24000):''
}
async function get(url,opt={}){
 const r=await fetch(url,{...opt,signal:AbortSignal.timeout(12000),redirect:'error'})
 if(!r.ok)throw Object.assign(Error('Remote request failed'),{status:r.status})
 return r.json()
}
const memberScope='https://www.googleapis.com/auth/drive.file'
const drive='https://www.googleapis.com/drive/v3/files'
const sheets='https://sheets.googleapis.com/v4/spreadsheets/'
const mime='application/vnd.google-apps.spreadsheet'
function privateFile(file,tag,ownerSheet){
 if(!file||!/^[-\w]+$/.test(file.id||'')||file.id===ownerSheet||file.ownedByMe!==true||file.shared!==false||file.trashed||file.mimeType!==mime||file.appProperties?.northstar!==tag)throw Error('Private workspace required')
 return file.id
}
async function resolveMember(state,tag,ownerSheet,create){
 const headers={Authorization:'Bearer '+state.token,'Content-Type':'application/json'}
 const fields='id,ownedByMe,shared,trashed,mimeType,appProperties'
 const params=new URLSearchParams({q:"'me' in owners and trashed=false and appProperties has { key='northstar' and value='"+tag+"' }",fields:'nextPageToken,incompleteSearch,files('+fields+')',spaces:'drive',pageSize:2})
 const results=await get(drive+'?'+params,{headers})
 if(results.incompleteSearch||results.nextPageToken||!Array.isArray(results.files)||results.files.length>1)throw Error('Ambiguous workspace')
 let file=results.files[0]
 if(!file&&!create)return null
 if(!file)file=await get(drive+'?fields='+fields,{headers,method:'POST',body:JSON.stringify({name:'Northstar Career Workspace',mimeType:mime,appProperties:{northstar:tag}})})
 const id=privateFile(file,tag,ownerSheet)
 const base=sheets+id
 const book=await get(base+'?fields=sheets(properties(sheetId,title))',{headers})
 if(book.sheets?.length!==1)throw Error('Unexpected worksheet count')
 const title=book.sheets[0].properties.title
 const range="'"+title.replaceAll("'","''")+"'!"
 const url=base+'/values/'+encodeURIComponent(range+'A:K')
 const {values=[]}=await get(url,{headers})
 if(!values.length){
  if(!create)return null
  const check=await get(base+'/values/'+encodeURIComponent(range+'A1:K1')+'?valueInputOption=RAW&includeValuesInResponse=true',{headers,method:'PUT',body:JSON.stringify({values:[header]})})
  if(!header.every((h,i)=>check.updatedData?.values?.[0]?.[i]===h))throw Error('Missing header')
  values.push(header)
 }
 return {id,values,url}
}
function personalBoard(){
 return {jobs:[],applications:[],activity:[],desktop:[],revisions:[],metrics:[],pipeline:[],schedule:[],captures:[],last:''}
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
 const write=req.method==='POST'&&req.headers.origin===origin&&q.has('action')&&req.headers['content-type']?.split(';')[0]==='application/json'
 if(req.method!=='GET'&&!write)return json(405,{error:'method'})
 try{
  if(!write&&q.has('methods'))return json(200,{email:emailAuth.ready()&&process.env.NS_MEMBERS_DISABLED!=='1'})
  if(write&&q.has('email')){
   const invite=open(req.body?.invite,key)
   if(invite.kind!=='invite'||invite.origin!==origin||invite.admin!==owner||invite.epoch!==(process.env.NS_INVITE_EPOCH||'1')||process.env.NS_MEMBERS_DISABLED==='1')return json(403,{error:'invitation'})
   return await emailAuth.authenticate({input:req.body,invite,owner,cookie,json})
  }
  if(!write&&q.has('login')){
   const invite=q.has('invite')?open(q.get('invite'),key):null
   if(invite&&(emailAuth.blocked(invite.email)||invite.kind!=='invite'||invite.origin!==origin||invite.admin!==owner||invite.epoch!==(process.env.NS_INVITE_EPOCH||'1')||process.env.NS_MEMBERS_DISABLED==='1'))return redirect('/?access=expired')
   const state=rnd(),verifier=rnd()
   const edit=!q.has('readonly'),remember=edit&&!q.has('short')
   cookie({state,verifier,edit,remember,invite},600)
   return redirect('https://accounts.google.com/o/oauth2/v2/auth?'+new URLSearchParams({client_id,redirect_uri,scope:invite?'openid email '+memberScope:edit?scope.replace('.readonly',''):scope,response_type:'code',state,code_challenge:hash(verifier),code_challenge_method:'S256',...(remember?{access_type:'offline',prompt:'consent select_account'}:{prompt:'select_account'})}))
  }
  if(!write&&(q.has('code')||q.has('error'))){
   if(!state.state||state.state!==q.get('state')||!q.has('code'))return redirect('/?access=denied')
   const token=await get('https://oauth2.googleapis.com/token',{method:'POST',body:new URLSearchParams({client_id,client_secret,redirect_uri,code:q.get('code'),grant_type:'authorization_code',code_verifier:state.verifier})})
   const user=await get('https://openidconnect.googleapis.com/v1/userinfo',{headers:{Authorization:'Bearer '+token.access_token}})
   const invite=state.invite
   const address=user.email?.toLowerCase()
   if(user.email_verified!==true||!address||(invite?(emailAuth.blocked(address)||!user.sub||invite.email!==address||invite.exp<=Date.now()||address===owner.toLowerCase()||!token.scope?.split(' ').includes(memberScope)):address!==owner.toLowerCase())){cookie({},0);return redirect('/?access=denied')}
   const edit=!!invite||!!state.edit&&!!token.scope?.split(' ').includes('https://www.googleapis.com/auth/spreadsheets')
   const refresh=edit&&state.remember?token.refresh_token:undefined
   const seconds=Math.min(ttl,token.expires_in||ttl)
   const identity=invite?{member:true,sub:user.sub,email:address,until:invite.exp,epoch:invite.epoch}:{sheet}
   cookie({token:token.access_token,owner,...identity,edit,refresh,renew:Date.now()+seconds*1000},Math.min(refresh?604800:seconds,invite?Math.floor((invite.exp-Date.now())/1000):604800))
   return redirect('/')
  }
  const member=state.member===true
  if(!state.token||state.owner!==owner||(member?(!state.sub||!state.email||state.email===owner.toLowerCase()||!state.until||state.until<=Date.now()||state.epoch!==(process.env.NS_INVITE_EPOCH||'1')||process.env.NS_MEMBERS_DISABLED==='1'):state.sheet!==sheet))return json(401,{error:'login'})
  const passwordMember=member&&state.provider==='password'
  if(member&&emailAuth.blocked(state.email))return json(401,{error:'login'})
  if(passwordMember&&!(await emailAuth.validSession(state))){cookie({},0);return json(401,{error:'login'})}
  if(state.refresh&&Date.now()>=state.renew-60000){
   const token=await get('https://oauth2.googleapis.com/token',{method:'POST',body:new URLSearchParams({client_id,client_secret,refresh_token:state.refresh,grant_type:'refresh_token'})}).catch(()=>null)
   if(!token?.access_token)return json(401,{error:'login'})
   state.token=token.access_token
   state.refresh=token.refresh_token||state.refresh
   state.renew=Date.now()+Math.min(ttl,token.expires_in||ttl)*1000
   if(token.scope&&!token.scope.split(' ').includes(member?memberScope:'https://www.googleapis.com/auth/spreadsheets'))state.edit=false
   cookie(state,Math.max(1,Math.floor((state.exp-Date.now())/1000)))
  }
  const workspace=hash(JSON.stringify(member?[passwordMember?'email':'member',origin,state.sub]:['owner',origin,owner,sheet]))
  if((write||q.has('description'))&&req.headers['x-ns-workspace']!==workspace)return json(409,{error:'workspace_changed'})
  if(write&&q.has('invite')){
   if(member||!state.edit||process.env.NS_MEMBERS_DISABLED==='1')return json(403,{error:'restricted'})
   const email=typeof req.body?.email==='string'?req.body.email.trim().toLowerCase():''
   if(emailAuth.blocked(email)||email===owner.toLowerCase()||email.length>254||!/^\S+@[^@\s]+\.[^@\s]+$/.test(email))return json(400,{error:'email'})
   const exp=Date.now()+30*86400000
   const invitation=seal({kind:'invite',origin,admin:owner,email,exp,epoch:process.env.NS_INVITE_EPOCH||'1'},key)
   return json(200,{url:origin+'/#invite='+invitation,exp})
  }
  if(q.has('networking')){
   if(member||write&&!state.edit)return json(403,{error:'restricted'})
   if(req.headers['x-ns-workspace']!==workspace)return json(409,{error:'workspace_changed'})
   const url=sheets+sheet+'/values/'+encodeURIComponent("'Networking'!A:R")
   const headers={Authorization:'Bearer '+state.token,'Content-Type':'application/json'}
   const source=await get(url,{headers})
   const result=require('../lib/network.cjs').plan(source.values,write?req.body||{}:null)
   if(result.error)return json(result.code,{error:result.error})
   if(!write)return json(200,{rows:result.rows,book:sheet})
   if(result.saved)return json(200,result)
   const receipt=await get(url+':append?valueInputOption=RAW&includeValuesInResponse=true',{method:'POST',headers,body:JSON.stringify({values:[result.row]})})
   const saved=receipt.updates?.updatedData?.values?.[0]
   if(!saved||!result.row.slice(0,17).every((v,i)=>v===saved[i]))throw Error('Unconfirmed save')
   return json(200,{saved:true})
  }
  let ctx,rows,appendUrl,personal
  if(member){
   if(write&&[req.body,...(Array.isArray(req.body?.items)?req.body.items:[])].some(x=>['Request','Sources','Apify','Board'].includes(x?.action)))return json(403,{error:'restricted'})
   let file
   if(passwordMember)file=personal=await emailAuth.workspace(state,header)
   else try{file=await resolveMember(state,workspace,sheet,write&&q.has('setup'))}catch{return json(424,{error:'private_drive'})}
   if(!file)return json(428,{error:'setup_member',email:state.email,workspace})
   rows=file.values
   ctx=journal(personalBoard(),rows)
   ctx.data.settings.Sources=Object.fromEntries(Object.keys(defaults.Sources).map(k=>[k,false]))
   ctx.data.settings.Apify={enabled:false,cap:0,sources:[],show:false}
   ctx.data.settings.Board={...defaults.Board,email:false}
   appendUrl=file.url
   if(write&&q.has('setup'))return json(200,{ready:true})
  }else{
  const params=new URLSearchParams()
  for(const [tab,range] of sections)params.append('ranges',"'"+tab+"'!"+range)
  for(const name of ["'Northstar Actions'!A:K","'LinkedIn Shortlist'!A2:E500","'APIFY'!A1:H1000","'Northstar'!A1:D6","'Outreach'!A1:E1000","'All Leads'!A1:J6500","'Schedule'!A1:L20","'Application history'!A1:E500","'Local Activity'!A1:D1500"])params.append('ranges',name)
  // Only retry idempotent reads. Replaying an append can duplicate user actions.
  const read=async query=>{
   const attempt=()=>get(sheets+sheet+'/values:batchGet?'+query,{headers:{Authorization:'Bearer '+state.token}})
   try{return await attempt()}catch(e){
    if(![502,503,504].includes(e.status)&&e.name!=='TimeoutError'&&!(e instanceof TypeError))throw e
    await new Promise(resolve=>setTimeout(resolve,350))
    return attempt()
   }
  }
  const full=new URLSearchParams(params)
  full.append('ranges',"'Gmail Runs'!A:G")
  // Older workbooks may lack the optional run ledger. Only retry a rejected read.
  let result
  try{result=await read(full)}catch(e){if(e.status!==400)throw e;result=await read(params)}
  rows=result.valueRanges[sections.length].values
  ctx=journal(board(result.valueRanges,rows),rows)
  if(!write&&!q.has('description')){
   const reviews=result.valueRanges[0].values.slice(1)
   ctx.data.ready=readyToApply(ctx.data,reviews)
   ctx.data.verifiedFeed=readyToApply.verifiedFeed(ctx.data,reviews)
   ctx.data.leadsSheet='https://docs.google.com/spreadsheets/d/'+encodeURIComponent(sheet)+'/edit#gid=26122602'
  }
  appendUrl=sheets+sheet+'/values/'+encodeURIComponent("'Northstar Actions'!A:K")
  }
  if(!write&&q.has('description')){
   const job=ctx.records.get(q.get('description'))
   if(!job)return json(404,{error:'unknown'})
   const jd=await employerJD(job.apply||job.url)
   return jd?json(200,{jd}):json(422,{error:'paste'})
  }
  if(!write)return json(200,{...ctx.data,workspace,passwordMember,emailAvailable:emailAuth.ready(),account:member?state.email:owner,member,until:state.until,edit:!!state.edit,remember:!!state.refresh})
  if(!state.edit)return json(403,{error:'readonly'})
  const batch=req.body?.items
  if(batch&&(!Array.isArray(batch)||!batch.length||batch.length>6||new Set(batch.map(x=>x?.action)).size!==batch.length||new Set(batch.map(x=>x?.event)).size!==batch.length||batch.some(x=>!x||x.id!==batch[0].id||(!drafts.includes(x.action)&&!moves.includes(x.action)))||batch.filter(x=>moves.includes(x.action)).length>1))return json(400,{error:'invalid'})
  const plans=(batch||[req.body]).map(x=>prepare(x,ctx,rows))
  if(plans.some(p=>!p))return json(400,{error:'invalid'})
  if(plans.every(p=>p.duplicate))return json(200,{saved:true})
  if(plans.some(p=>p.conflict||p.duplicate))return json(409,{error:'conflict'})
  const values=plans.map(p=>p.row)
  if(personal){const status=await personal.append(values);return json(status,status===200?{saved:true}:{error:status===409?'conflict':'storage'})}

  const headers={Authorization:'Bearer '+state.token,'Content-Type':'application/json'}
  const receipt=await get(appendUrl+':append?valueInputOption=RAW&insertDataOption=INSERT_ROWS&includeValuesInResponse=true',{method:'POST',headers,body:JSON.stringify({values})})
  if(values.some((row,i)=>receipt.updates?.updatedData?.values?.[i]?.[1]!==row[1]))throw Error('Unable to verify')
  return json(200,{saved:true})
 }catch{return q.has('code')?redirect('/?access=denied'):json(502,{error:'unavailable'})}
}
