const el=id=>document.getElementById(id)
const groups={
 Workspace:{overview:'Overview',jobs:'Job feed',review:'Review queue',saved:'Shortlisted',applications:'Applications',outreach:'Outreach',signals:'Hiring signals',activity:'Activity'},
 Discovery:{metrics:'Discovery dashboard',company:'Company jobs',posts:'LinkedIn posts',mail:'Job alerts',research:'Signal research',searches:'Build a search',apify:'Apify'},
 Management:{docs:'Application studio',archive:'Dismissed',analytics:'Analytics',careerflow:'Careerflow sync',agents:'Agents',requests:'Requests'},
 Account:{profile:'Career profile',preferences:'Edit profile',settings:'Board settings'}
}
const labels=Object.assign({},...Object.values(groups))
let page=Object.hasOwn(labels,location.hash.slice(1))?location.hash.slice(1):'overview',data,seq=0,expiry,limit=24,busy=false
function put(parent,tag,text){const n=document.createElement(tag);n.textContent=text||'';parent.append(n);return n}
function button(p,t,fn,primary=false){const b=put(p,'button',t);b.onclick=fn;if(primary)b.className='primary';return b}
function link(p,t,url){const a=put(p,'a',t);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
function drawer(on){el('side').classList.toggle('open',on);el('menu').setAttribute('aria-expanded',String(on))}
el('menu').onclick=()=>drawer(!el('side').classList.contains('open'))
document.addEventListener('keydown',e=>{if(e.key==='Escape')drawer(false)})
function go(key){page=key;limit=24;drawer(false);el('search').value='';el('flash').textContent='';render();window.scrollTo(0,0)}
for(const [group,items] of Object.entries(groups)){
 put(el('side'),'small',group)
 for(const [key,t] of Object.entries(items))button(el('side'),t,()=>{if(location.hash==='#'+key)go(key);else location.hash=key}).dataset.page=key
}
const tabs=[...document.querySelectorAll('[data-page]')]
window.onhashchange=()=>go(Object.hasOwn(labels,location.hash.slice(1))?location.hash.slice(1):'overview')
const list=el('list'),dialog=el('dialog'),editor=el('editor')
function modal(title){editor.replaceChildren();put(editor,'h2',title);if(!dialog.open)dialog.showModal()}
el('close').onclick=()=>dialog.close()
dialog.onclose=()=>editor.replaceChildren()
function download(name,text){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}))
 a.download=name.replace(/[^a-z0-9. -]/gi,'_');a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
async function save(job,action,note='',agent=''){
 if(busy)return
 if(!data.edit){modal('Enable editing');put(editor,'p','Google asks for spreadsheet editing permission. Northstar only appends to Northstar Actions in your career workbook.');const a=put(editor,'a','Enable editing with Google');a.href='/api/board?login&edit';return}
 busy=true
 const id=job?.id||'general',doc=['Resume','Cover letter','Outreach'].includes(action)
 const version=data.versions[id+(doc?action:'')]||''
 const msg=dialog.open?put(editor,'p','Saving…'):el('flash');msg.textContent='Saving…'
 try{
  const r=await fetch('/api/board?action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,action,agent,note,version,event:crypto.randomUUID()})})
  if(!r.ok){msg.textContent=r.status===409?'Changed elsewhere. Refresh first.':r.status===401?'Session expired. Copy your draft before signing back in.':'Save unconfirmed. Refresh before retrying.';return}
  dialog.close();await load()
  el('flash').textContent=action==='Request'?'Queued for a scheduled supervisor run. Check Requests for results.':'Saved in Northstar Actions · '+action
  if(data&&['Applied','Expired'].includes(action))studio({...job,status:action},'Outreach')
 }catch{msg.textContent='Save unconfirmed. Refresh before retrying.'}finally{busy=false}
}
function request(agent,job){
 modal(data.agents[Number(agent)].title)
 put(editor,'p',(job?.title||'General request')+' · The supervisor processes one pending request per scheduled run. No applications or messages are sent.')
 const n=put(editor,'textarea');n.maxLength=1600;n.placeholder='Add context, criteria or a question';n.setAttribute('aria-label','Request details')
 button(editor,'Queue request',()=>save(job,'Request',n.value,agent),true)
}
function studio(job,type){
 modal(type+' · '+job.title)
 const who=job.company&&job.company!=='Company unconfirmed'?' at '+job.company:''
 const role=job.title.slice(0,120)+who
 const prior=data.docs.find(x=>x.id===job.id&&x.status===type)
 const about=job.status==='Expired'?'I noticed the '+role+' opening has closed. Would you be open to a conversation about similar roles in your team?':job.status==='Applied'?'I applied for '+role+'. May I share a brief 30-day plan for the team?':'I’m interested in '+role+'. Could you confirm whether the opening is active and who is leading the search?'
 put(editor,'p','Edit the draft or request a tailored version. Verify details before using it. Nothing is sent.')
 const n=put(editor,'textarea');n.rows=12;n.maxLength=28000;n.setAttribute('aria-label','Draft text')
 n.value=prior?.detail||(type==='Outreach'?'Hello,\n\n'+about+'\n\nThank you.':type==='Cover letter'?'Dear Hiring Team,\n\nI am applying for '+role+'.\n\n[Connect your strongest verified achievement to the role.]\n\nI would welcome a discussion about your priorities for the first 90 days.\n\nRegards,\n[Name]':'[Name and contact details]\n'+role+'\n\nSUMMARY\n\nSELECTED ACHIEVEMENTS\n\nEXPERIENCE\n\nSKILLS\n\nEDUCATION')
 const file=(job.company||job.title.slice(0,45))+' - '+type+'.txt'
 button(editor,'Save draft',()=>save(job,type,n.value),true)
 button(editor,'Download',()=>download(file,n.value))
 const print=put(editor,'pre')
 button(editor,'Print / PDF',()=>{print.textContent=n.value;window.print()})
 button(editor,'Request '+(type==='Outreach'?'Networker':'Resume Tailor'),()=>request(type==='Outreach'?'09':'08',job))
}
function render(){
 if(!data)return
 el('menu').hidden=false;el('edit').hidden=data.edit
 for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.page===page))
 el('title').textContent=labels[page]
 list.replaceChildren()
 const d=data,j=d.jobs
 const posts=j.filter(x=>/linkedin\.com\/(posts|feed)/i.test(x.url))
 const sources={...d,overview:d.activity.slice(0,6),review:j.filter(x=>/review|verify/i.test(x.status)),posts,signals:posts,mail:j.filter(x=>x.status==='Email lead'),apify:j.filter(x=>x.status==='Apify'),company:j.filter(x=>/greenhouse|lever\.co|workday|ashbyhq|careers\.|jobs\.|smartrecruiters|successfactors|jobvite/i.test(x.url)&&!x.url.includes('linkedin.com')),research:posts,outreach:[...d.docs.filter(x=>x.status==='Outreach'),...d.pipeline],docs:d.docs.filter(x=>x.status!=='Outreach'),careerflow:d.applications,searches:j,profile:d.requests.filter(x=>x.title.startsWith('01')),preferences:d.requests.filter(x=>x.title.startsWith('01')),settings:[],analytics:Object.entries(d.applications.reduce((o,x)=>{const key=x.status||'Unknown';o[key]=(o[key]||0)+1;return o},Object.create(null))).map(([title,v])=>({title,detail:v+' applications'}))}
 const summary={overview:'Latest supervisor update · '+(d.last||'No run recorded'),jobs:'Review leads · Check the original listing for eligibility and closing date.',agents:'Last recorded event by agent ID. Older module names may differ. Queue requests for the next available run.',requests:'Scheduled processing · One pending request per supervisor run.',archive:'Cloud dismissals and expired listings. Restore returns a lead to the feed.',docs:'Resume Studio · Select a job below or open a saved draft.',outreach:'Drafts and existing contact records. Sending is manual.',settings:'Supervisor every two hours from 07:00 to 21:00 IST. Gmail intake at 07:15, 12:15, 17:15 and 22:15. Verified priority alerts require 85+ and publication within 72 hours.',careerflow:'Manual CSV transfer. No automatic Careerflow connection.',profile:'Ask Profile Intelligence for the latest confirmed career profile. Results appear here and in Requests.',preferences:'Propose a preference change for review. The current matching rules stay in place until confirmed.',apify:'Workbook captures only. No paid runs are launched here.',searches:'Search the board below or request a new search from Job Hunter.',activity:'Recorded events · A working status means the run started. Completion is reported separately.'}
 el('summary').textContent=summary[page]||'Northstar · Career workbook'
 if(page==='overview'){
  const box=put(list,'article');put(box,'small','WORKSPACE')
  for(const k of ['jobs','saved','applications','requests'])button(box,labels[k]+' · '+d[k].length,()=>location.hash=k)
  put(box,'p','Last event · '+(d.activity[0]?.date||'Unknown')+' IST')
  put(list,'h2','Recent activity')
 }
 if(page==='careerflow')button(list,'Export applications CSV',()=>download('Applications.csv',[['Company','Role','Stage','Date','URL'],...d.applications.map(x=>[x.company,x.title,x.status,x.date,x.url])].map(row=>row.map(v=>'"'+String(v||'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')))
 if(page==='profile'||page==='preferences')button(list,'Request profile review',()=>request('01'))
 if(page==='searches')button(list,'Request job search',()=>request('04'))
 if(page==='settings'){
  put(list,'p',d.edit?'Workbook updates enabled':'Read-only session')
  button(list,'Request supervisor check',()=>request('00'))
  link(list,'Check high-match emails ↗','https://mail.google.com/mail/u/0/#search/subject%3A%28Northstar+high+match%29')
 }
 if(page==='docs'||page==='outreach'){
  const select=put(list,'select');select.setAttribute('aria-label','Choose a role')
  const choices=[...d.saved,...d.applications,...d.archive,...j]
  for(const r of choices)put(select,'option',[r.company,r.title].filter(Boolean).join(' · ').slice(0,110))
  if(choices.length)for(const type of page==='docs'?['Resume','Cover letter']:['Outreach'])button(list,'New '+type,()=>studio(choices[select.selectedIndex],type))
 }
 const needle=el('search').value.toLowerCase().trim(),rows=sources[page].filter(r=>Object.values(r).join(' ').toLowerCase().includes(needle))
 el('count').textContent=rows.length+' records · IST'
 el('count').hidden=el('search').hidden=page==='settings'
 for(const r of rows.slice(0,limit)){
  const box=put(list,'article')
  put(box,'small',[r.status,r.score?'Fit '+r.score:'',r.date].filter(Boolean).join(' · '))
  put(box,'h2',r.title)
  put(box,'strong',[r.company,r.place,r.source].filter(Boolean).join(' · '))
  if(r.detail)put(box,'p',r.detail)
  if(r.jd){const details=put(box,'details');put(details,'summary','Job description');put(details,'p',r.jd)}
  if(r.url)link(box,'View listing ↗',r.url)
  if(r.agent)button(box,'Request agent',()=>request(r.agent))
  if(!r.id)continue
  if(['docs','outreach'].includes(page)){button(box,'Edit draft',()=>studio(r,r.status));continue}
  if(['applications','careerflow','archive'].includes(page)){
   if(page==='archive'||r.cloud)button(box,'Restore',()=>save(r,'Restore'))
  }else{
   if(page!=='saved')button(box,'Shortlist',()=>save(r,'Shortlist'),true)
   else button(box,'Remove shortlist',()=>save(r,'Restore'))
   link(box,'Apply ↗',r.apply||r.url)
   button(box,'Already applied',()=>save(r,'Applied'))
   button(box,'Dismiss',()=>save(r,'Dismiss'))
   button(box,'Expired',()=>save(r,'Expired'))
   button(box,'Verify vacancy',()=>request('05',r))
  }
  button(box,'Resume',()=>studio(r,'Resume'))
  button(box,'Outreach',()=>studio(r,'Outreach'))
  button(box,'Research',()=>request('07',r))
 }
 if(rows.length>limit)button(list,'Show more',()=>{limit+=24;render()})
}
function lock(msg,login){
 dialog.close();editor.replaceChildren();el('menu').hidden=true;el('flash').textContent='';drawer(false);data=null;el('home').hidden=el('out').hidden=true;el('gate').hidden=false
 el('list').replaceChildren();el('summary').textContent=el('search').value=el('count').textContent=''
 el('notice').textContent=msg;el('login').hidden=!login
}
async function load(){
 const i=++seq
 try{
  const r=await fetch('/api/board',{cache:'no-store'})
  if(i!==seq)return
  if(r.status===403){
   const info=await r.json()
   if(i===seq&&info.error==='domain'&&/^https:\/\/[a-z0-9.-]+$/.test(info.origin))return location.replace(info.origin+'/')
   return
  }
  if(r.status===503)return lock('Private access setup is pending. No personal records are displayed.',false)
  if(r.status===401)return lock(location.search.includes('denied')?'Access was declined. Use the authorised Google account.':'Sign in with your authorised Google account to read your Northstar workbook.',true)
  if(!r.ok)throw Error()
  const next=await r.json();if(i!==seq)return
  data=next;el('home').hidden=el('out').hidden=false;el('gate').hidden=true
  el('summary').textContent=data.last||'No recent supervisor report available.'
  render();clearTimeout(expiry);expiry=setTimeout(function poll(){if(!dialog.open&&!busy)load();else expiry=setTimeout(poll,30000)},300000)
 }catch{if(i===seq)lock('Workbook unavailable. Reload to retry.',true)}
}
el('search').oninput=render;el('refresh').onclick=load
el('out').onclick=async()=>{++seq;clearTimeout(expiry);lock('Signing out…',false);try{if(!(await fetch('/api/board?logout',{method:'POST'})).ok)throw Error();location.replace('/')}catch{lock('Sign-out failed. Reload and retry.',false)}}
window.addEventListener('pagehide',()=>{++seq;clearTimeout(expiry);lock('Checking access…',false)})
window.addEventListener('pageshow',load)
