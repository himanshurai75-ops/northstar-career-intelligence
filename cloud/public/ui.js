const el=id=>document.getElementById(id)
const groups={
 Workspace:{overview:'Overview',ready:'Ready to apply',jobs:'Job feed',review:'Review queue',saved:'Shortlisted',pipeline:'Application pipeline',applications:'Applications',outreach:'Outreach',networking:'Networking Hub',signals:'Hiring signals',activity:'Activity'},
 Discovery:{connections:'Discovery sources',metrics:'Discovery dashboard',company:'Company jobs',posts:'LinkedIn posts',mail:'Job alerts',research:'Signal research',searches:'Build a search',apify:'Apify'},
 Management:{docs:'Application studio',archive:'Dismissed',analytics:'Analytics',agents:'Agents',requests:'Requests',schedule:'Scan schedule',desktop:'Desktop activity',revisions:'Application history'},
 Account:{profile:'Career profile',preferences:'Edit profile',settings:'Board settings'}
}
const labels=Object.assign({},...Object.values(groups))
let page=Object.hasOwn(labels,location.hash.slice(1))?location.hash.slice(1):'overview',data,seq=0,expiry,limit=24,busy=false
function put(parent,tag,text){const n=document.createElement(tag);n.textContent=text||'';parent.append(n);return n}
function button(p,t,fn,primary=false){const b=put(p,'button',t);b.onclick=fn;if(primary)b.className='primary';return b}
function link(p,t,url){const a=put(p,'a',t);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
const narrow=matchMedia('(max-width:740px)')
let folded=false
try{folded=localStorage.getItem('ns.folded')==='1'}catch{}
function drawer(on){
 const visible=narrow.matches?on:!folded
 const side=el('side'),toggle=el('menu')
 const restoreFocus=!visible&&side.contains(document.activeElement)
 side.classList.toggle('open',visible)
 side.hidden=side.inert=!visible
 el('shade').hidden=!narrow.matches||!visible
 document.body.classList.toggle('folded',!visible)
 toggle.setAttribute('aria-expanded',String(visible))
 toggle.title=visible?'Collapse menu':'Show menu'
 toggle.textContent=visible?'☰ Menu':'☰ Show menu'
 if(restoreFocus)toggle.focus({preventScroll:true})
}
function setMenu(open){
 if(!narrow.matches){
  folded=!open
  try{localStorage.setItem('ns.folded',folded?'1':'0')}catch{}
 }
 drawer(open)
 if(open&&narrow.matches)el('collapseMenu').focus()
}
el('menu').onclick=()=>setMenu(el('side').hidden)
el('collapseMenu').onclick=el('shade').onclick=()=>setMenu(false)
narrow.addEventListener('change',()=>drawer(false))
drawer(false)
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!el('dialog').open&&!el('home').hidden&&!el('side').hidden&&
    (narrow.matches||el('side').contains(e.target)||e.target===el('menu')))setMenu(false)
})
function go(key){if(busy)return;if(dirty&&!confirm('Discard your unsaved changes?')){history.replaceState(null,'','#'+page);return}
 dirty=false;page=key
 for(const [group,items] of Object.entries(groups))if(Object.hasOwn(items,key))expandGroup(group,true)
 limit=data?.settings.Board.rows||24;drawer(false);el('search').value='';el('flash').textContent='';render();window.scrollTo(0,0)}
const sections=new Map(),badges=new Map()
function expandGroup(group,open){
 const {head,panel}=sections.get(group)
 panel.hidden=!open
 head.setAttribute('aria-expanded',String(open))
 try{localStorage.setItem('ns.section.'+group,open?'1':'0')}catch{}
}
for(const [group,items] of Object.entries(groups)){
 const head=button(el('side'),group,()=>expandGroup(group,panel.hidden))
 head.className='sectionToggle'
 const panel=put(el('side'),'div')
 panel.id='modules-'+group
 head.setAttribute('aria-controls',panel.id)
 sections.set(group,{head,panel})
 let open=group==='Workspace'||Object.hasOwn(items,page)
 try{const v=localStorage.getItem('ns.section.'+group);if(v!==null)open=v==='1'}catch{}
 expandGroup(group,open)
 for(const [key,t] of Object.entries(items)){
  const b=button(panel,t,()=>{if(location.hash==='#'+key)go(key);else location.hash=key})
  b.dataset.page=key
  b.setAttribute('aria-label',t)
  const badge=put(b,'span')
  badge.className='navCount'
  badge.id='badge-'+key
  badge.hidden=true
  badges.set(key,badge)
 }
}
function navCounts(d,sources){
 const totals={ready:sources.ready.length,jobs:sources.jobs.length,
  pipeline:new Set([...d.saved,...d.applications].map(r=>r.id)).size}
 for(const key of ['review','saved','applications','outreach','signals','activity','company','posts','mail','research','apify','archive','agents','requests','desktop','revisions']){
  if(Array.isArray(sources[key]))totals[key]=sources[key].length
 }
 for(const [key,n] of Object.entries(totals)){
  const badge=badges.get(key)
  badge.hidden=false
  badge.textContent=n.toLocaleString('en-IN')
  badge.parentElement.setAttribute('aria-describedby',badge.id)
  badge.parentElement.title=labels[key]+' · '+n+' before filters'
 }
 return totals
}
const tabs=[...document.querySelectorAll('[data-page]')]
window.onhashchange=()=>location.hash.startsWith('#invite=')?startBoard():go(Object.hasOwn(labels,location.hash.slice(1))?location.hash.slice(1):'overview')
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
 const version=data.versions[id+(doc?action:'')]||'',event=crypto.randomUUID()
 const msg=dialog.open?put(editor,'p','Saving…'):el('flash');msg.textContent='Saving…'
 try{
  const r=await fetch('/api/board?action',{method:'POST',headers:{'Content-Type':'application/json','X-NS-Workspace':data.workspace},body:JSON.stringify({id,action,agent,note,version,event})})
  if(!r.ok){msg.textContent=r.status===409?'Changed elsewhere. Refresh first.':r.status===401?'Session expired. Copy your draft before signing back in.':'Save unconfirmed. Refresh before retrying.';return}
  syncChannel?.postMessage('refresh')
  dirty=false;dialog.close();await load()
  el('flash').textContent=action==='Request'?'Queued for a scheduled supervisor run. Check Requests for results.':'Saved in Northstar Actions · '+action
  if(data&&action!=='Request'){
   const key=id+(doc?action:'')
   if(data.versions[key]!==event){el('flash').textContent='Could not confirm the latest status. Refresh before retrying.';return}
   const dest=data.stages.includes(action)?'applications':action==='Shortlist'?'saved':['Expired','Dismiss'].includes(action)?'archive':action==='Restore'?'jobs':null
   if(dest){
    el('flash').textContent='Saved · '+action+' · '+job.title.slice(0,65)+' '
    button(el('flash'),'View '+labels[dest],()=>{location.hash=dest})
    if(['Applied','Expired'].includes(action))button(el('flash'),'Draft outreach',()=>studio({...job,status:action},'Outreach'))
   }
  }
 }catch{msg.textContent='Save unconfirmed. Refresh before retrying.'}finally{busy=false}
}
function request(agent,job){
 if(data.member)return
 modal(data.agents[Number(agent)].title)
 put(editor,'p',(job?.title||'General request')+' · The supervisor processes one pending request per scheduled run. No applications or messages are sent.')
 let select,roles=[]
 if(!job&&['05','06','07','08','09','10','11','12','14'].includes(agent)){
  const search=put(editor,'input');search.type='search';search.placeholder='Find a role or company'
  search.setAttribute('aria-label',search.placeholder)
  const label=put(editor,'label','Link a role to this request')
  select=put(label,'select')
  roles=[...new Map([...(data.verifiedFeed||[]),...data.saved,...data.applications,...data.jobs,...data.archive].filter(x=>x.id).map(x=>[x.id,x])).values()]
  search.oninput=()=>{
   const q=search.value.trim().toLowerCase()
   select.replaceChildren()
   put(select,'option',q?'Select a matching role':'General request').value=''
   for(const r of roles.filter(x=>[x.title,x.company,x.status].join(' ').toLowerCase().includes(q)).slice(0,100))
    put(select,'option',[r.title,r.company,r.status].filter(Boolean).join(' · ')).value=r.id
   select.required=!!q
  }
  search.oninput()
 }
 const n=put(editor,'textarea');n.maxLength=1600;n.placeholder='Add context, criteria or a question';n.setAttribute('aria-label','Request details')
 button(editor,'Queue request',()=>{
  const target=job||roles.find(r=>r.id===select?.value)
  if(select&&!select.reportValidity())return
  if(select?.value&&!target)return
  return save(target,'Request',n.value,agent)
 },true)
}
function studio(job,type){
 modal(type+' · '+job.title)
 const who=job.company&&job.company!=='Company unconfirmed'?' at '+job.company:''
 const role=job.title.slice(0,120)+who
 const prior=data.docs.find(x=>x.id===job.id&&x.status===type)
 const about=job.status==='Expired'?'I noticed the '+role+' opening has closed. Would you be open to a conversation about similar roles in your team?':job.status==='Applied'?'I applied for '+role+'. May I share a brief 30-day plan for the team?':'I’m interested in '+role+'. Could you confirm whether the opening is active and who is leading the search?'
 put(editor,'p','Edit the draft or request a tailored version. Verify details before using it. Nothing is sent.')
 const n=put(editor,'textarea');n.rows=12;n.maxLength=28000;n.setAttribute('aria-label','Draft text')
 n.value=prior?.detail||(type==='Resume'&&data.settings.Profile.resumeText)||(type==='Outreach'?'Hello,\n\n'+about+'\n\nThank you.':type==='Cover letter'?'Dear Hiring Team,\n\nI am applying for '+role+'.\n\n[Connect your strongest verified achievement to the role.]\n\nI would welcome a discussion about your priorities for the first 90 days.\n\nRegards,\n[Name]':'[Name and contact details]\n'+role+'\n\nSUMMARY\n\nSELECTED ACHIEVEMENTS\n\nEXPERIENCE\n\nSKILLS\n\nEDUCATION')
 const file=(job.company||job.title.slice(0,45))+' - '+type+'.txt'
 button(editor,'Save draft',()=>save(job,type,n.value),true)
 button(editor,'Download',()=>download(file,n.value))
 const print=put(editor,'pre')
 button(editor,'Print / PDF',()=>{print.textContent=n.value;window.print()})
 if(!data.member)button(editor,'Request '+(type==='Outreach'?'Networker':'Resume Tailor'),()=>request(type==='Outreach'?'09':'08',job))
}
function resumePanel(form,values,view){
 const panel=document.createElement('section');panel.className='resume';form.prepend(panel)
 put(panel,'h3','Attached résumé')
 if(view){
  put(panel,'p',values.resumeName||'No résumé attached')
  if(values.resumeText)button(panel,'Download saved text',()=>download('Resume.txt',values.resumeText)).type='button'
  return
 }
 put(panel,'p','Choose a text-based PDF, DOCX or TXT file up to 5 MB. Parsing happens in this browser. Save profile stores reviewed text and the filename in your private workbook. The original stays on this device.')
 const file=put(panel,'input');file.type='file';file.accept='.pdf,.docx,.txt';file.setAttribute('aria-label','Attach résumé')
 const status=put(panel,'p',values.resumeName||'No résumé attached');status.setAttribute('role','status')
 const area=put(panel,'textarea');area.rows=9;area.value=values.resumeText;area.placeholder='Or paste résumé text here';area.setAttribute('aria-label','Résumé text')
 const compare=put(panel,'div')
 const control=(p,t,fn)=>{const b=button(p,t,fn);b.type='button';return b}
 let revision=0
 area.oninput=()=>{revision++;compare.replaceChildren();dirty=true;values.resumeText=area.value;values.resumeName=area.value?(values.resumeName||'Pasted résumé'):'';status.textContent=area.value.length+' / 20000 characters'}
 async function parse(source){
  const ticket=++revision
  compare.replaceChildren()
  status.textContent='Reading résumé…'
  try{
   const parser=await import('/resume.mjs')
   const text=source?await parser.readResume(source):area.value.trim()
   if(ticket!==revision||!panel.isConnected)return
   if(text.length<30)throw Error('Add at least 30 characters of résumé text.')
   area.value=values.resumeText=text;values.resumeName=source?source.name:(values.resumeName||'Pasted résumé');dirty=true
   const found=parser.parseResume(text)
   status.textContent=values.resumeName+' · '+text.length+' characters'+(text.length>20000?' · Shorten to 20,000 before saving.':' · Review before saving.')
   const titles={name:'Name',headline:'Headline',city:'Home city',email:'Email',phone:'Phone',experience:'Years of experience',leadership:'Years in leadership',skills:'Skills'}
   const keys=Object.keys(found).filter(k=>String(values[k])!==String(found[k]))
   if(!keys.length){put(compare,'p','No differing fields detected. Review the text and edit your profile below.');return}
   put(compare,'strong','Select changes to apply')
   const checks=[]
   for(const k of keys){
    const label=put(compare,'label',titles[k]+' · '+found[k]);label.className='check'
    const c=put(label,'input');c.type='checkbox';label.prepend(c);checks.push([c,k])
   }
   control(compare,'Use selected fields',()=>{
    let count=0
    for(const [c,k] of checks)if(c.checked){const n=form.elements.namedItem(k);n.value=found[k];n.dispatchEvent(new Event('input'));count++}
    status.textContent=count+' fields updated. Review the form, then choose Save profile.'
   })
  }catch(e){if(ticket===revision)status.textContent='Could not parse this résumé. '+(e.message?.startsWith('Add at least')?e.message:'Try a text PDF, DOCX or paste the text below.')}
 }
 file.onchange=()=>{if(file.files[0])parse(file.files[0])}
 control(panel,'Parse résumé text',()=>parse())
 control(panel,'Remove from profile',()=>{file.value='';area.value='';area.oninput();status.textContent='Removed from this form. Save to update the current profile. Earlier workbook versions remain.'})
}

let dirty=false
function configPanel(kind){
 const view=page==='profile',cfg=data.settings[kind],box=put(list,'article')
 put(box,'small',data.savedAt[kind]?'Saved '+data.savedAt[kind]+' IST':'Default settings')
 put(box,'h2',kind==='Profile'?'Career profile':kind==='Board'?'Alerts and display':kind==='Sources'?'Northstar discovery':'Apify settings')
 const values=structuredClone(cfg)
 const form=put(box,'form'),controls=put(form,'div')
 controls.className='fields'
 function field(key,label,options){
  const val=cfg[key],wrap=put(controls,'label',label)
  if(view){put(wrap,'strong',String(val||'—'));return}
  const choice=Array.isArray(options),long=options==='long'
  if(long)wrap.className='wide'
  const n=put(wrap,choice?'select':long?'textarea':'input')
  n.name=key
  if(choice)for(const s of options)put(n,'option',String(s)).value=s
  if(typeof val==='boolean'){
   n.type='checkbox';n.checked=val;wrap.className='check wide';wrap.prepend(n)
  }else{
   if(!choice&&typeof val==='number'){
    n.type='number';n.min=key==='threshold'?85:0;n.max=key==='threshold'?100:key==='cap'?4:['experience','leadership'].includes(key)?80:9999;n.step=key==='cap'?0.01:1
   }
   if(!choice&&typeof val==='string')n.maxLength=600
   n.value=val;n.required=typeof val==='number'||['name','roles'].includes(key)
  }
  n.oninput=()=>{values[key]=typeof val==='number'?Number(n.value):typeof val==='boolean'?n.checked:n.value.trim().replace(/[\r\n]+/g,', ');dirty=true}
 }
 if(kind==='Profile'){
  resumePanel(form,values,view)
  field('name','Full name');field('city','Home city');field('email','Contact email');field('phone','Phone');field('headline','Professional headline','long')
  field('experience','Years of experience');field('leadership','Years in leadership')
  field('minimum','Minimum pay (₹ LPA)');field('target','Target pay (₹ LPA)')
  field('mode','Work arrangement',['Any','Prefer remote or hybrid','Remote only','Hybrid only','On-site only'])
  for(const [k,l] of Object.entries({roles:'Target roles',industries:'Preferred industries',locations:'Preferred locations',skills:'Skills',exclude:'Exclude from search'}))field(k,l,'long')
  if(view){button(box,'Edit profile details',()=>location.hash='preferences',true);return}
  put(form,'p',data.member?'Use commas between items. Your details are used for profile matching and private drafts.':'Use commas between items. The supervisor reads saved preferences on its next run. Contact details are for drafts only. Your sign-in and alert recipient stay unchanged.')
 }else if(kind==='Sources'){
  const names={"gmail":"Gmail job alerts","linkedin":"LinkedIn Jobs","naukri":"Naukri","indeed":"Indeed","iimjobs":"iimjobs","glassdoor":"Glassdoor","posts":"Public LinkedIn hiring posts","employers":"Employer career pages and ATS","other":"Other boards and executive search"}
  put(controls,'small','Gmail intake · 07:15 / 12:15 / 17:15 / 22:15 IST').className='wide'
  field('gmail',names.gmail)
  put(controls,'small','Job boards · Gmail and public search').className='wide'
  for(const k of ['linkedin','naukri','indeed','iimjobs','glassdoor'])field(k,names[k])
  put(controls,'small','Public search · Supervisor').className='wide'
  for(const k of ['posts','employers','other'])field(k,names[k])
  put(form,'p','Changes apply from the next scheduled Northstar run. Pausing intake keeps existing leads, outgoing alerts, application tracking and mailbox management intact. Career Radar and the Chrome reader run separately.')
 }else if(kind==='Board'){
  field('email','Email me verified high-priority matches')
  field('threshold','Minimum alert score (85–100)');field('hours','Maximum posting age in hours',[24,48,72]);field('rows','Records per page',[12,24,48])
  put(form,'p','These email rules apply to the Northstar cloud supervisor. Gmail intake continues independently.')
 }else{
  field('enabled','Allow scheduled desktop scans')
  field('cap','Billing cycle limit (USD, up to $4)')
  field('show','Show imported Apify leads in the job feed')
  const group=put(form,'fieldset');put(group,'legend','Scheduled sources')
  for(const s of data.channels){
   const l=put(group,'label',s==='India feed'?'India feed (Naukri)':s);l.className='check'
   const c=put(l,'input');c.type='checkbox';l.prepend(c);c.checked=values.sources.includes(s)
   c.onchange=()=>{dirty=true;values.sources=c.checked?[...values.sources,s]:values.sources.filter(x=>x!==s)}
  }
  put(form,'p','The Windows connector checks these limits before a scheduled scan. Restart the desktop connector after installing the update. Local pauses still apply. Saved settings do not confirm a running connector.')
  put(form,'p','The $5 free allowance includes a $1 reserve. No scan starts when you save. Manage your token on Windows only.')
  link(box,'Apify runs ↗','https://console.apify.com/actors/runs')
 }
 const error=put(form,'p');error.setAttribute('role','alert')
 const submit=put(form,'button',kind==='Profile'?'Save profile':kind==='Board'?'Save board settings':kind==='Sources'?'Save discovery sources':'Save Apify settings')
 submit.type='submit';submit.className='primary';submit.disabled=!data.edit
 if(!data.edit){controls.inert=true;form.querySelectorAll('input,select,textarea').forEach(n=>n.disabled=true);error.textContent='Enable editing with Google above to make changes.'}
 form.onsubmit=async e=>{
  e.preventDefault()
  if(kind==='Profile'&&(values.resumeText.length>20000||JSON.stringify(values).length>28000)){error.textContent='Shorten the résumé to 20,000 characters or less before saving.';return}
  if(kind==='Profile'&&(values.leadership>values.experience||values.minimum>values.target)){error.textContent='Check leadership years and the salary range.';return}
  if(kind==='Apify'&&values.enabled&&(!values.sources.length||!values.cap)){error.textContent='Choose a source and positive budget, or switch off scans.';return}
  submit.disabled=true
  try{await save({id:'settings-'+kind},kind,JSON.stringify(values))}finally{submit.disabled=!data?.edit}
 }
}

const memberPages=new Set(['overview','jobs','saved','applications','pipeline','outreach','activity','docs','archive','analytics','profile','preferences','settings'])
function accountPanel(d){
 const card=put(list,'article')
 put(card,'small',d.member?'PRIVATE MEMBER WORKSPACE':'WORKSPACE OWNER')
 put(card,'h2',d.account)
 if(d.member){
  put(card,'p',(d.passwordMember?'Your private board is stored in Firestore. Email sessions last up to 45 minutes.':'Private files stay in your Google Drive.')+' Keep your invitation link to sign back in. Access ends '+new Date(d.until).toLocaleDateString()+'.')
  put(card,'p','The pilot includes manual jobs, profile, résumé tools and application tracking. Scheduled searches, email alerts and agent requests are unavailable.')
  return
 }
 put(card,'p','Invite someone to a separate private board. Your jobs, drafts, Google account and scheduled services stay separate.')
 if(!d.edit){put(card,'p','Sign in with editing enabled to create invitations.');return}
 if(d.emailAvailable)put(card,'p','Members can use email and password with any email provider. Google and password sign-ins create separate boards. Choose one method and keep using it.')
 put(card,'p','Google sign-in is in testing. Add the guest address to Google Auth Platform → Audience → Test users before sharing a link. This step applies only to Google sign-in.')
 const form=put(card,'form'),input=put(put(form,'label',d.emailAvailable?'Guest email':'Guest Google email'),'input')
 input.type='email';input.required=true;input.maxLength=254
 const submit=put(form,'button','Create invitation link');submit.type='submit';submit.className='primary'
 const result=put(card,'div');result.setAttribute('role','status')
 put(card,'p','Link valid for 30 days for this email address. No email is sent. Access expires automatically. Early access blocks require a server configuration change.')
 input.oninput=()=>result.replaceChildren()
 form.onsubmit=async e=>{
  e.preventDefault()
  submit.disabled=input.disabled=true
  result.textContent='Creating invitation…'
  try{
   const r=await fetch('/api/board?action&invite',{method:'POST',headers:{'Content-Type':'application/json','X-NS-Workspace':d.workspace},body:JSON.stringify({email:input.value})})
   if(!r.ok)throw Error()
   const info=await r.json()
   result.textContent='Share privately with '+input.value+' only. Expires '+new Date(info.exp).toLocaleDateString()+'.'
   const output=put(result,'textarea');output.readOnly=true;output.value=info.url;output.setAttribute('aria-label','Private invitation link')
   button(result,'Copy invitation',async e=>{try{await navigator.clipboard.writeText(output.value);e.target.textContent='Copied'}catch{output.select()}})
  }catch{result.textContent='Unable to create an invitation. Check the address and refresh your session.'}
  finally{submit.disabled=input.disabled=false}
 }
}
function memberSetup(info){
 lock('Signed in as '+info.email+'. Create a private Northstar spreadsheet in your Google Drive to start. Keep your invitation link for later sign-ins.',false)
 const box=el('setup')
 const b=button(box,'Create my workspace',async()=>{
  b.disabled=true
  try{
   const r=await fetch('/api/board?action&setup',{method:'POST',headers:{'Content-Type':'application/json','X-NS-Workspace':info.workspace},body:'{}'})
   if(!r.ok)throw Error()
   await load()
  }catch{el('notice').textContent='Could not verify setup. Reload before retrying.'}
 },true)
 button(box,'Sign out',()=>el('out').click())
}
async function emailForm(invite,id){
 let hint
 try{
  const r=await fetch('/api/board?methods',{cache:'no-store'})
  if(!r.ok||!(await r.json()).email||id!==seq)return
  const check=await fetch('/api/board?action&email',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:'inspect',invite})})
  const info=await check.json()
  if(id!==seq)return
  if(info.error==='invitation')return lock('This invitation is invalid, expired or disabled. Ask the owner for a new link.',false)
  if(!check.ok||!info.hint)throw Error()
  hint=info.hint
 }catch{if(id===seq)el('notice').textContent='Could not verify this invitation. Reload to try again.';return}
 el('notice').textContent='Keep this invitation for future sign-ins. Use the invited address. Signing in switches this browser to your private board.'
 const panel=el('setup')
 put(panel,'p','Google requires test-user access. Email works with any provider. Each method opens a separate board.')
 const form=put(panel,'form')
 put(form,'h3','Sign in with email')
 put(form,'p','Invited email · '+hint)
 const password=put(put(form,'label','Northstar password'),'input')
 password.type='password';password.autocomplete='current-password';password.maxLength=256
 put(form,'p','New here? Choose a unique password of at least 12 characters and select Create account.')
 const buttons=[]
 for(const [value,label] of Object.entries({login:'Sign in',register:'Create account',reset:'Reset password',resend:'Resend verification'})){
  const b=put(form,'button',label);b.type='submit';b.value=value;buttons.push(b)
  if(value==='login')b.className='primary'
 }
 const status=put(form,'p');status.setAttribute('role','status')
 form.onsubmit=async e=>{
  e.preventDefault()
  if(buttons[0].disabled)return
  const mode=e.submitter?.value||'login'
  if(mode!=='reset'&&!password.value){status.textContent='Enter your Northstar password.';return}
  if(mode==='register'&&password.value.length<12){status.textContent='Choose at least 12 characters.';return}
  buttons.forEach(b=>b.disabled=true)
  status.textContent='Please wait…'
  try{
   const body=JSON.stringify({invite,mode,password:mode==='reset'?undefined:password.value})
   password.value=''
   const res=await fetch('/api/board?action&email',{method:'POST',headers:{'Content-Type':'application/json'},body})
   const result=await res.json()
   if(id!==seq)return
   if(res.ok&&result.step==='ready'){history.replaceState(null,'','/#overview');location.reload();return}
   status.textContent=({verify:'Open the verification email, then return to this invitation and sign in.',unverified:'Verify your email first. To resend the link, enter your password again and select Resend verification.',reset:'If registered, check your inbox for a reset link. Return here to sign in.',delivery:'Your account exists, but the verification email request failed. Re-enter your password and select Resend verification.',invitation:'The invitation expired or was disabled. Ask for a new link.',credentials:'Check your password. If already registered, sign in or reset your password.'})[result.step||result.error]||'Email access is unavailable. Try again later.'
  }catch{status.textContent='Connection failed. Please try again.'}
  finally{buttons.forEach(b=>b.disabled=false)}
 }
}
function startBoard(){
 const invite=location.hash.match(/^#invite=([A-Za-z0-9_-]{40,1800})$/)
 if(!invite)return load()
 ++seq;clearTimeout(expiry)
 emailForm(invite[1],seq)
 lock('You are invited to a separate Northstar workspace. Use the invited Google address. During testing, the owner must also register you with Google as a test user. This will switch the signed-in account in this browser. Keep this link for future sign-ins.',false)
 put(el('setup'),'a','Continue with Google').href='/api/board?login&invite='+invite[1]
}
let networkJob=null
function networkFor(r){networkJob=r;location.hash='networking'}
function render(){
 if(!data)return
 el('setup').replaceChildren()
 el('identity').textContent=data.member?'PRIVATE BOARD · '+data.account:'CAREER INTELLIGENCE · V1.0'
 if(data.member&&!memberPages.has(page))page='overview'
 for(const b of tabs)b.hidden=data.member&&!memberPages.has(b.dataset.page)
 for(const {head,panel} of sections.values())head.hidden=![...panel.children].some(b=>!b.hidden)
 el('menu').hidden=false;el('edit').hidden=data.edit
 for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.page===page))
 el('title').textContent=labels[page]
 list.replaceChildren()
 const d=data,j=d.jobs
 const posts=j.filter(x=>/linkedin\.com\/(posts|feed)/i.test(x.url))
 const evidence=d.activity.filter(e=>e.runId&&!e.company&&/^\d\d · /.test(e.title)).map(e=>({...e,agent:e.title.slice(0,2),module:e.title.slice(5)}))
 const audit=NorthstarPipeline.audit(d.agents.map(a=>a.title.slice(5)),evidence)
 for(const r of audit){
  const pending=d.requests.filter(x=>x.agentId===r.agent&&x.status==='Queued').length
  r.pending=pending
  const view=NorthstarCounts.describe(r)
  r.detail=[view.trigger&&'Trigger · '+view.trigger,r.detail,pending&&pending+' pending request(s)'].filter(Boolean).join(' · ')
  if(!r.date||pending)r.status=view.label
 }
 if(!d.member){
  const missed=NorthstarPipeline.coverageGaps(evidence,d.settings.Sources?.gmail===false?null:d.intakeHistory)
  NorthstarCounts.activity(sections.get('Workspace').panel,audit,audit[0]?.date,
   audit.filter(r=>!r.date&&!r.pending&&!NorthstarCounts.describe(r).trigger).length+' missing scheduled records · '+missed.length+' scheduled gaps in 24h')
 }else document.getElementById('agentActivity')?.remove()
 const ready=NorthstarCounts.ready(d.ready||[],Date.now(),d.settings.Board.threshold,d.settings.Board.hours)
 const verified=(d.verifiedFeed||[]).filter(r=>r.expires>Date.now())
 const sources={...d,jobs:verified,ready,agents:audit,overview:d.activity.slice(0,6),review:j.filter(x=>/review|verify/i.test(x.status)),posts,signals:NorthstarKit.hiringSignals(posts,d.settings.Profile,[...d.applications,...d.saved,...d.archive]),mail:j.filter(x=>x.status==='Email lead'),apify:d.captures,company:j.filter(x=>x.channel==='Employer'||/greenhouse|lever\.co|workday|ashbyhq|careers\.|jobs\.|smartrecruiters|successfactors|jobvite/i.test(x.url)&&!x.url.includes('linkedin.com')),research:posts,outreach:[...d.docs.filter(x=>x.status==='Outreach'),...d.pipeline],docs:d.docs.filter(x=>x.status!=='Outreach'),searches:j,profile:d.requests.filter(x=>x.title.startsWith('01')),preferences:d.requests.filter(x=>x.title.startsWith('01')),settings:[],connections:[],analytics:Object.entries(d.applications.reduce((o,x)=>{const key=x.status||'Unknown';o[key]=(o[key]||0)+1;return o},Object.create(null))).map(([title,v])=>({title,detail:v+' applications'}))}
 const counts=navCounts(d,sources)
 if(page==='networking'&&!d.member){
  el('count').hidden=el('search').hidden=true
  el('summary').textContent='Find hiring teams, prepare a personal note and track follow-ups.'
  const jobs=[...new Map([...d.saved,...d.applications,...sources.signals,...d.jobs,...d.archive].map(x=>[x.id||x.url||x.title,x])).values()]
  NorthstarNetwork.mount(list,{jobs,person:d.settings.Profile,job:networkJob,edit:d.edit,key:d.workspace,dirty:v=>dirty=v,agent:r=>request('09',r)})
  networkJob=null
  return
 }
 const summary={signals:'Recent hiring posts matching your profile within 72 hours. Check LinkedIn posts for all captures. Verify the application route before acting.',posts:'All captured LinkedIn posts, including older or unverified leads. Hiring signals shows recent matches.',ready:'Verified openings only · '+Math.max(85,d.settings.Board.threshold)+'/100 or higher · Posted within '+Math.min(72,d.settings.Board.hours)+' hours · Application route checked within 12 hours.',connections:'Select the sources Northstar checks. The Apify connector has separate controls.',overview:'Latest supervisor update · '+(d.last||'No run recorded'),jobs:'Verified openings only · Fit 80+ · Checked within 12 hours. All captured leads remain in the workbook.',agents:'Latest matching role and ID. Dates show the last recorded evidence. Queue requests for the next available run.',requests:'Scheduled processing · One pending request per supervisor run.',archive:'Cloud dismissals and expired listings. Restore returns a lead to the feed.',docs:'Resume Studio · Select a job below or open a saved draft.',outreach:'Drafts and existing contact records. Sending is manual.',settings:'Supervisor every two hours from 07:00 to 21:00 IST. Gmail intake at 07:15, 12:15, 17:15 and 22:15.',pipeline:'Track roles from shortlist to offer. Open the studio for documents, contacts, notes and follow-ups.',profile:'Your saved profile and search preferences.',preferences:'Update your profile and job search preferences.',apify:'Manage sources and review imported listings.',searches:'Search the board below or request a new search from Job Hunter.',activity:'Recorded events · A working status means the run started. Completion is reported separately.'}
 el('summary').textContent=summary[page]||'Northstar · Career workbook'
 if(['overview','jobs'].includes(page)&&d.leadsSheet&&!d.member)link(list,'All leads in Google Sheets ↗',d.leadsSheet)
 const holds=d.applications.filter(r=>r.status==='On Hold')
 function holdButtons(box,r){
  button(box,'Complete application',()=>launchStudio(r),true)
  button(box,'Outreach',()=>{launchStudio(r,'Outreach')})
  button(box,'Dismiss',()=>{
   if(confirm('Dismiss '+r.title+'? It will remain in Applications as Withdrawn. Follow-up reminders will stop.'))return save(r,'Withdrawn','Dismissed from pending applications')
  })
 }
 if(page==='overview'){
  put(list,'h2','Pending applications · '+holds.length)
  if(holds.length)put(list,'p','On Hold · Included in Applications. Check whether the role is open before applying. Nothing is sent automatically.')
  for(const r of holds){
   const box=put(list,'article')
   put(box,'strong',[r.title,r.company].filter(Boolean).join(' · '))
   put(box,'p','On Hold')
   holdButtons(box,r)
  }
 }
 if(!d.member&&['agents','activity'].includes(page)){
  const box=put(list,'article')
  put(box,'h2','Agent coverage')
  put(box,'p','Scheduled agents need a run record. Conditional agents run when their trigger is met. A queued request still needs a result.')
  if(audit[0]?.detail)put(box,'p',audit[0].detail)
  if(page==='activity')button(box,'View all 16 agents',()=>location.hash='agents')
 }
 if(page==='overview'&&!d.member)button(list,'Ready to apply · '+ready.length,()=>location.hash='ready',true)
 if(!d.member&&['overview','activity','agents','mail','schedule'].includes(page)){
  const box=put(list,'article')
  put(box,'small','AUTOMATION HEALTH · IST')
  const supervisor=audit[0]
  const gaps=NorthstarPipeline.coverageGaps(evidence,d.settings.Sources?.gmail===false?null:d.intakeHistory)
  if(gaps.length){
   const info=put(box,'details')
   put(info,'summary',gaps.length+' scheduled checks without a final receipt in the last 24 hours')
   for(const gap of gaps)put(info,'p',gap)
  }
  put(box,'p',['Supervisor',supervisor.status,supervisor.date?.replace(/ IST$/,'')].filter(Boolean).join(' · '))
  const intake=d.intake
  const outcome=intake?NorthstarPipeline.runStatus(intake,10):'No run receipt'
  put(box,'p',['Gmail intake',outcome,intake?.date,d.settings.Sources?.gmail===false?'Currently paused':''].filter(Boolean).join(' · '))
  if(intake){
   const info=put(box,'details')
   put(info,'summary',(intake.emails||'—')+' emails checked · '+(intake.added||'—')+' rows added')
   put(info,'p',intake.detail||'No notes recorded.')
  }
  const flagged=j.filter(r=>r.needsReview).length
  if(flagged)put(box,'p',flagged+' email leads need a title check. They remain in Job alerts and are excluded from Profile focus.')
  if(d.mailWindow?.limited)put(box,'p','Showing the first '+d.mailWindow.count+' Gmail rows before filtering. Older records remain in the workbook.')
  if(page==='mail'||page==='schedule')put(box,'p','Stale means no supervisor record for 4 hours (with an overnight pause) or no Gmail intake record for 10 hours. Desktop schedules are tracked separately.')
 }
 if(page==='overview'&&d.member){
  el('summary').textContent='Your personal workspace · Manual tracking and Application Studio'
  button(list,'Set up profile',()=>location.hash='preferences')
  button(list,'Add job or post',manualLead,true)
 }
 if(page==='overview'){
  const box=put(list,'article');put(box,'small','WORKSPACE')
  for(const k of d.member?['jobs','saved','applications']:['jobs','saved','applications','requests'])button(box,labels[k]+' · '+counts[k].toLocaleString('en-IN'),()=>location.hash=k)
  put(box,'p','Last event · '+(d.activity[0]?.date||'Unknown')+' IST')
  const due=d.applications.filter(r=>r.follow&&r.follow<=new Date(Date.now()+19800000).toISOString().slice(0,10)&&!['Rejected','Accepted','Withdrawn'].includes(r.status))
  if(due.length)button(box,'Follow-ups due · '+due.length,()=>{filters.set('applications',{due:'Due now'});location.hash='applications'})
  put(list,'h2','Recent activity')
 }
 if(page==='applications')button(list,'Open pipeline',()=>location.hash='pipeline',true)
 if(page==='applications')button(list,'Export applications CSV',()=>download('Applications.csv',[['Company','Role','Stage','Date','URL'],...d.applications.map(x=>[x.company,x.title,x.status,x.date,x.url])].map(row=>row.map(v=>'"'+String(v||'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')))
 if(page==='profile'||page==='preferences')configPanel('Profile')
 if(page==='connections'){
  const box=put(list,'article')
  put(box,'small','WINDOWS CONNECTOR')
  put(box,'h2','Apify · '+(d.settings.Apify.enabled?'Scans allowed':'Paused'))
  put(box,'p',d.settings.Apify.sources.length+' selected sources · USD '+d.settings.Apify.cap.toFixed(2)+' cycle limit · '+d.captures.length+' open leads')
  button(box,'Configure Apify',()=>location.hash='apify',true)
  configPanel('Sources')
  button(list,'Email alert settings',()=>location.hash='settings')
 }
 if(page==='apify')configPanel('Apify')
 if(page==='mail')button(list,'Configure Gmail sources',()=>location.hash='connections')
 if(['jobs','posts','applications','saved'].includes(page))button(list,'Add job or post',manualLead,true)
 if(['research','signals','searches'].includes(page))buildSearch(d.settings.Profile,page!=='searches')
 if(page==='company')button(list,'Request employer scan',()=>request('04'))
 if(page==='analytics'){
  const metrics=put(list,'article')
  put(metrics,'h2','Application pipeline')
  put(metrics,'p',d.applications.length+' tracked · '+d.saved.length+' shortlisted · '+d.archive.length+' archived in the cloud')
  button(metrics,'Download application history',()=>download('Application-history.csv',[['Date','Company','Role','Stage'],...[...d.revisions,...d.history].map(r=>[r.date,r.company,r.title,r.status])].map(row=>row.map(x=>'"'+String(x||'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')))
 }
 if(page==='searches')button(list,'Request job search',()=>request('04'))
 if(page==='settings'){
  accountPanel(d)
  if(d.member){el('count').hidden=el('search').hidden=true;el('summary').textContent='Workspace access';return}
  button(list,'Edit career profile',()=>location.hash='preferences')
  button(list,'Manage Apify',()=>location.hash='apify')
  configPanel('Board')
  put(list,'p',d.edit?(d.remember?'Editing enabled · Up to 7 days on this browser':'Editing enabled · Short session'):'Read-only session')
  if(d.edit&&!d.remember)put(list,'a','Keep me signed in for 7 days').href='/api/board?login&edit'
  button(list,'Request supervisor check',()=>request('00'))
  link(list,'Check high-match emails ↗','https://mail.google.com/mail/u/0/#search/subject%3A%28Northstar+high+match%29')
 }
 if(page==='pipeline'){
  el('count').hidden=el('search').hidden=true
  button(list,'Add job or post',manualLead,true)
  button(list,'View application list',()=>location.hash='applications')
  const host=put(list,'div')
  const tracked=new Map()
  for(const r of [...d.saved,...d.applications]){
   let meta={}
   try{meta=JSON.parse(d.docs.find(x=>x.id===r.id&&x.status==='Studio details')?.detail||'{}')||{}}catch{}
   tracked.set(r.id,{...r,stage:d.saved.includes(r)?'Shortlisted':r.status,contact:meta.contact||meta.email,applied:meta.applied||r.applied||(r.status==='Applied'?r.date:'')})
  }
  NorthstarPipeline.render(host,[...tracked.values()],{open:launchStudio,move:(r,s)=>save(r,s),stages:r=>r.stage==='Shortlisted'?['Interested','To Apply','Recruiter Contacted','Applied']:d.stages})
  return
 }
 if(page==='docs')return applicationStudio({...d,verifiedFeed:verified})
 if(page==='outreach'){
  const select=put(list,'select');select.setAttribute('aria-label','Choose a role')
  const choices=[...d.saved,...d.applications,...d.archive,...j]
  for(const r of choices)put(select,'option',[r.company,r.title].filter(Boolean).join(' · ').slice(0,110))
  if(choices.length)for(const type of page==='docs'?['Resume','Cover letter']:['Outreach'])button(list,'New '+type,()=>studio(choices[select.selectedIndex],type))
 }
 const records=['jobs','applications','company','mail','apify','posts','saved','review'].includes(page)?sourceFilters(sources[page]):sources[page]
 const needle=el('search').value.toLowerCase().trim(),rows=records.filter(r=>Object.values(r).join(' ').toLowerCase().includes(needle))
 el('count').textContent=rows.length+' records · IST'
 el('count').hidden=['profile','preferences','settings','connections'].includes(page)
 el('search').hidden=el('count').hidden||page==='apify'
 if(page==='ready'&&!ready.length){
  const empty=put(list,'article')
  put(empty,'h2','No verified openings ready right now')
  put(empty,'p','Unverified leads stay in Review queue. Applied, dismissed and expired roles stay out of this list.')
  if(!audit[0]?.date||audit[0].status!=='Completed')put(empty,'p','Discovery coverage is incomplete. Check Activity for the latest run.')
  button(empty,'View activity',()=>location.hash='activity')
 }else if(!rows.length&&!el('count').hidden)put(list,'p','No matching records in this view.')
 for(const r of rows.slice(0,limit)){
  const box=put(list,'article')
  if(['ready','jobs'].includes(page))put(box,'small','Fit '+r.score+'/100 · Verified open'+(r.status==='Shortlisted'?' · Shortlisted':''))
  else put(box,'small',[r.needsReview?'Check listing title':r.status,r.score?'Fit '+r.score:'',r.date].filter(Boolean).join(' · '))
  put(box,'h2',r.title)
  put(box,'strong',[r.company,r.place,r.source].filter(Boolean).join(' · '))
  if(['ready','jobs'].includes(page)){
   put(box,'p','Posted '+r.published+' · Checked '+r.checked+' IST')
   const apply=link(box,'Apply ↗',r.apply)
   apply.className='primary'
   apply.onclick=e=>{if(Date.now()>=r.expires){e.preventDefault();render()}}
   button(box,'Application Studio',()=>launchStudio(r))
  }else if(r.published)put(box,'p','Date evidence · '+r.published)
  if(r.why)put(box,'p','Profile signals · '+r.why)
  if(r.detail)put(box,'p',r.detail)
  if(r.follow)put(box,'p','Follow up · '+r.follow)
  if(r.jd){const details=put(box,'details');put(details,'summary','Job description');put(details,'p',r.jd)}
  if(r.url&&(page!=='ready'||r.url!==r.apply))link(box,'View listing ↗',r.url)
  if(r.agent&&!d.member)button(box,r.pending?'View queued requests':'Request agent',()=>r.pending?location.hash='requests':request(r.agent))
  if(!d.member&&r.id&&page!=='docs')button(box,'Network',()=>networkFor(r))
  if(!r.id)continue
  if(['docs','outreach'].includes(page)){button(box,'Edit draft',()=>studio(r,r.status));continue}
  if(page==='applications'){
   if(r.status==='On Hold')holdButtons(box,r)
   const label=put(box,'label','Application status')
   const stage=put(label,'select')
   for(const s of new Set([r.status||'Choose status',...d.stages]))put(stage,'option',s)
   stage.onchange=async()=>{if(!d.stages.includes(stage.value)||stage.value===r.status)return;stage.disabled=true;try{await save(r,stage.value)}finally{stage.selectedIndex=0;stage.disabled=false}}
  }
  if(['applications','archive'].includes(page)){
   if(page==='archive'||r.cloud)button(box,'Restore',()=>save(r,'Restore'))
  }else{
   if(r.status!=='Shortlisted'&&page!=='saved')button(box,'Shortlist',()=>save(r,'Shortlist'),page!=='ready')
   else button(box,'Remove shortlist',()=>save(r,'Restore'))
   if(!['ready','jobs'].includes(page))link(box,'Apply ↗',r.apply||r.url)
   button(box,'Already applied',()=>save(r,'Applied'))
   button(box,'Dismiss',()=>{
    modal('Dismiss this listing')
    put(editor,'p',r.title)
    const reason=put(editor,'select');reason.setAttribute('aria-label','Reason')
    for(const option of ['Not relevant','Role or seniority','Industry','Salary','Location','Work arrangement','Duplicate','Other'])put(reason,'option',option)
    const notes=put(editor,'textarea');notes.placeholder='Optional feedback';notes.maxLength=600
    button(editor,'Confirm dismissal',()=>save(r,'Dismiss',[reason.value,notes.value.trim()].filter(Boolean).join(' · ')),true)
   })
   button(box,'Expired',()=>save(r,'Expired'))
   if(!['jobs','ready'].includes(page)&&!d.member)button(box,'Verify vacancy',()=>request('05',r))
  }
  if(['ready','jobs'].includes(page)||page==='applications'&&r.status==='On Hold')continue
  button(box,'Application Studio',()=>launchStudio(r),true)
  button(box,'Outreach',()=>studio(r,'Outreach'))
  if(!d.member)button(box,'Research',()=>request('07',r))
 }
 if(rows.length>limit)button(list,'Show more',()=>{limit+=data.settings.Board.rows;render()})
}
function lock(msg,login){
 networkJob=null
 el('setup').replaceChildren();el('alternatives').hidden=!login;el('identity').textContent=''
 dirty=false;dialog.close();editor.replaceChildren();el('menu').hidden=true;el('flash').textContent='';drawer(false);document.getElementById('agentActivity')?.remove();data=null;el('home').hidden=el('out').hidden=true;el('gate').hidden=false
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
  if(r.status===424)return lock('Private Drive workspace unavailable. Check that Google Drive access is enabled and the original spreadsheet remains private, with one tab. Reopen your invitation to retry.',false)
  if(r.status===428){const info=await r.json();if(i===seq)memberSetup(info);return}
  if(r.status===503)return lock('Private access setup is pending. No personal records are displayed.',false)
  if(r.status===401)return lock(location.search.includes('expired')?'Invitation expired or disabled. Ask the owner for a new link.':location.search.includes('denied')?'Access declined. Owners should use their authorised Google account. Guests must open their personal invitation link.':'Sign in with your authorised Google account to read your Northstar workbook.',true)
  if(!r.ok)throw Error()
  const next=await r.json();if(i!==seq)return
  if(data&&data.workspace!==next.workspace)return lock('The signed-in account changed. Reload to open the active workspace.',false)
  if(dirty)return
  if(!data||data.settings.Board.rows!==next.settings.Board.rows)limit=next.settings.Board.rows
  data=next;el('home').hidden=el('out').hidden=false;el('gate').hidden=true
  el('summary').textContent=data.last||'No recent supervisor report available.'
  render();clearTimeout(expiry);expiry=setTimeout(function poll(){if(!dialog.open&&!busy&&!dirty)load();else expiry=setTimeout(poll,30000)},Math.min(300000,...[...(data.ready||[]),...(data.verifiedFeed||[])].filter(r=>r.expires>Date.now()).map(r=>r.expires-Date.now()+100)))
 }catch{if(i===seq)lock('Workbook unavailable. Reload to retry.',true)}
}
el('search').oninput=render;el('refresh').onclick=()=>{if(!dirty||confirm('Discard unsaved changes and refresh?')){dirty=false;load()}}
el('out').onclick=async()=>{++seq;clearTimeout(expiry);lock('Signing out…',false);try{if(!(await fetch('/api/board?logout',{method:'POST'})).ok)throw Error();location.replace('/')}catch{lock('Sign-out failed. Reload and retry.',false)}}
window.addEventListener('pagehide',()=>{++seq;clearTimeout(expiry);lock('Checking access…',false)})
window.addEventListener('pageshow',startBoard)
let syncChannel,refreshPending=false
function refreshSharedBoard(){
 if(!document.hidden&&data&&!dialog.open&&!dirty&&!busy&&(!el('search').value||refreshPending)){
  refreshPending=false
  load()
 }
}
try{
 syncChannel=new BroadcastChannel('northstar-board-v1')
 syncChannel.onmessage=e=>{if(e.data==='refresh'){refreshPending=true;refreshSharedBoard()}}
}catch{}
document.addEventListener('visibilitychange',()=>{if(refreshPending||['jobs','ready'].includes(page))refreshSharedBoard()})
