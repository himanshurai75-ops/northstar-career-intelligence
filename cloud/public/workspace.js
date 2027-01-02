let studioId='',studioGroup='All roles',studioTab='Resume'
const docTypes=['Job description','Resume','Cover letter','Outreach']
function launchStudio(job,initialTab='Resume'){
 studioId=job.id;studioGroup='All roles';studioTab=initialTab
 if(location.hash==='#docs')go('docs');else location.hash='docs'
}
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true}})
function applicationStudio(d){
 el('count').hidden=el('search').hidden=true
 el('summary').textContent='Choose a role, check the evidence and prepare your application. You control what gets sent.'
 const root=put(list,'div');root.className='kit'
 const picker=put(root,'article')
 const groups={'All roles':[...d.saved,...d.jobs,...d.applications,...d.archive],'Shortlisted':d.saved,'Job feed':d.verifiedFeed||[],'Applications':d.applications,'Archived':d.archive,'With drafts':d.docs}
 const all=[...new Map(groups['All roles'].map(r=>[r.id,r])).values()]
 button(picker,'Add job or post',()=>{if(!dirty)manualLead();else el('flash').textContent='Save your edits before adding another role.'})
 const menu=put(picker,'div');menu.className='kitrow'
 const filter=put(menu,'select');filter.setAttribute('aria-label','Role group')
 for(const group of Object.keys(groups))put(filter,'option',group)
 filter.value=studioGroup
 const query=put(menu,'input');query.placeholder='Find a company, role or location';query.type='search';query.setAttribute('aria-label','Find a role')
 const choose=put(picker,'select');choose.setAttribute('aria-label','Choose a role')
 const hint=put(picker,'small')
 function choices(){
  const ids=new Set(groups[filter.value].map(r=>r.id))
  const rows=all.filter(r=>ids.has(r.id)&&[r.title,r.company,r.place].join(' ').toLowerCase().includes(query.value.trim().toLowerCase()))
  choose.replaceChildren();put(choose,'option',rows.length?'Select a role':'No matching roles').value=''
  for(const r of rows.slice(0,250).concat(rows.slice(250).filter(x=>x.id===studioId)))put(choose,'option',[r.company,r.title,r.place].filter(Boolean).join(' · ').slice(0,155)).value=r.id
  if(rows.some(x=>x.id===studioId))choose.value=studioId
  hint.textContent=rows.length+(rows.length>250?' roles · Showing first 250. Search to narrow results.':' roles · Select to open')
 }
 query.oninput=choices;filter.onchange=()=>{studioGroup=filter.value;choices()}
 choose.onchange=()=>{
  if(!choose.value||choose.value===studioId)return
  if(dirty&&!confirm('Switch roles and discard unsaved edits?')){choices();return}
  dirty=false;studioId=choose.value;studioTab='Resume';el('flash').textContent='';render()
 }
 const job=all.find(r=>r.id===studioId)||all.find(r=>d.docs.some(x=>x.id===r.id))||d.saved[0]||NorthstarKit.prioritize(d.jobs,d.settings.Profile)[0]||all[0]
 if(job&&!groups[studioGroup].some(r=>r.id===job.id)){filter.value=studioGroup='All roles'}
 if(!job){put(root,'p','No roles yet. Start from the job feed.');return}
 studioId=job.id;choices()
 const saved=d.docs.filter(r=>r.id===job.id)
 const profile=d.settings.Profile, cv=profile.resumeText||''
 let prior={}
 try{prior=JSON.parse(saved.find(r=>r.status==='Studio details')?.detail||'{}')||{}}catch{}
 const title=put(picker,'h2',prior.role||job.title)
 put(picker,'p',[job.company,job.place,job.status].filter(Boolean).join(' · '))
 if(job.url)link(picker,'Original listing ↗',job.url)
 const closed=d.archive.some(r=>r.id===job.id),tracked=d.applications.some(r=>r.id===job.id),applied=tracked&&!['Interested','To Apply','Recruiter Contacted','On Hold'].includes(job.status)
 const info=put(picker,'details');put(info,'summary','Role, stage, contact and follow-up')
 const meta=put(info,'div');meta.className='fields'
 function field(label,key,initial,type='text',opts){
  const l=put(meta,'label',label),n=put(l,opts?'select':'input')
  if(opts)for(const t of opts)put(n,'option',t)
  else n.type=type
  if(type==='checkbox'){n.checked=prior[key]??initial;l.className='check'}
  else{n.value=prior[key]??initial;n.maxLength=500}
  n.oninput=()=>{dirty=true}
  return n
 }
 const role=field('Target role','role',job.title.slice(0,180))
 const org=field('Company','company',job.company==='Company unconfirmed'?'':job.company||'')
 const originalStage=closed?'Expired':tracked?job.status:d.saved.some(r=>r.id===job.id)?'Shortlist':'Review'
 const stage=field('Stage','stage',originalStage,'text',[...new Set([originalStage,...(tracked?d.stages:closed?['Restore']:['Shortlist','Interested','To Apply','Recruiter Contacted','Applied','Expired'])])])
 stage.value=originalStage
 const date=field('Applied on','applied',applied?job.date?.slice(0,10)||'':'','date')
 const follow=field('Follow up on','follow','','date')
 if(job.status==='Withdrawn')follow.value=''
 const notes=field('Notes','notes','')
 const contact=field('Recruiter name','contact','')
 const email=field('Recruiter email','email','','email')
 const people=link(info,'Find hiring team on LinkedIn ↗','https://www.linkedin.com/search/results/people/?keywords='+encodeURIComponent((org.value||role.value)+' recruiter'))
 org.addEventListener('input',()=>people.href='https://www.linkedin.com/search/results/people/?keywords='+encodeURIComponent((org.value||role.value)+' recruiter'))
 if(!closed&&!applied&&job.url)link(picker,'Open application ↗',job.apply||job.url)
 if(job.status==='On Hold')put(picker,'p','Pending application. Check that the vacancy is still open. Prepare your documents and outreach here, then mark applied only after submitting. Nothing is sent automatically.')
 if(closed||applied)put(picker,'p',closed?'Archived role · Use outreach to ask about other openings.':'Already tracked in Applications. Check the status before contacting anyone.')
 const status=put(root,'div');status.setAttribute('role','status');status.className='notice'
 const notice=t=>{status.textContent=t}
 const inputs=put(root,'article')
 put(inputs,'small','01   /   Source material')
 put(inputs,'h2','Job description')
 const initial=saved.find(r=>r.status===docTypes[0])?.detail||job.jd||''
 const jd=put(inputs,'textarea');jd.setAttribute('aria-label','Job description');jd.rows=6;jd.maxLength=24000;jd.value=initial
 jd.placeholder='Paste the responsibilities and requirements from the original listing.'
 put(inputs,'p',initial?'Review the imported text and add any missing requirements.':'No description in the workbook. Paste the JD here or ask Agent 05 to verify the vacancy.')
 button(inputs,'Load employer JD',async e=>{
  if(!job.url&&!job.apply){notice('No listing link. Paste the description.');return}
  if(jd.value.trim()&&!confirm('Replace this description with the employer copy if available?'))return
  const btn=e.currentTarget;btn.disabled=true;const previous=jd.value;notice('Checking the employer listing…')
  try{
   const r=await fetch('/api/board?description='+encodeURIComponent(job.id),{cache:'no-store',headers:{'X-NS-Workspace':data.workspace}})
   if(!r.ok)throw Error()
   const result=await r.json()
   if(jd.value!==previous||!jd.isConnected)return
   jd.value=result.jd;jd.oninput();notice('Employer description loaded. Review it before saving.')
  }catch{notice('Employer text unavailable. Open the listing and paste the full description.')}
  finally{btn.disabled=false}
 })
 if(!initial&&job.detail){const more=put(inputs,'details');put(more,'summary','View listing notes');put(more,'p',job.detail)}
 put(inputs,'strong',cv?'Master résumé · '+(profile.resumeName||'Saved text'):'No master résumé saved')
 const edit=put(inputs,'a',cv?'Review profile':'Attach résumé');edit.href='#preferences'
 const analysisBox=put(root,'article');put(analysisBox,'small','02   /   Evidence check')
 const summary=put(analysisBox,'div')
 let analysis
 function compare(){
  summary.replaceChildren()
  analysis=NorthstarKit.compare(jd.value,cv)
  if(!cv||!jd.value.trim()){put(summary,'h2','Add a résumé and job description to compare');return}
  if(!analysis.total){put(summary,'p','No tracked terms found. Review the requirements manually.');return}
  put(summary,'h2',analysis.matched.length+' of '+analysis.total+' tracked JD terms found')
  put(summary,'p','Exact term coverage in the master résumé. Employers may use different criteria.')
  for(const [label,terms] of [['Found in résumé',analysis.matched],['Check for missing wording or experience',analysis.missing]]){
   if(!terms.length)continue
   put(summary,'strong',label)
   const row=put(summary,'div');row.className='terms'
   for(const t of terms)put(row,'span',t)
  }
  if(analysis.evidence.length){const evidence=put(summary,'details');put(evidence,'summary','See matching résumé lines');for(const l of analysis.evidence)put(evidence,'p',l)}
 }
 compare()
 jd.oninput=()=>{dirty=true;compare();notice('JD changed. Existing drafts stay as written until you regenerate them.')}
 const drafts=put(root,'article')
 put(drafts,'small','03   /   Application package')
 put(drafts,'h2','Review your drafts')
 const area={},switches={}
 const template=field('Résumé template','template','Executive','text',['Executive','ATS','Compact'])
 const attach=field('Include résumé','attach',true,'checkbox')
 const letter=field('Include cover letter','letter',true,'checkbox')
 const prefs=put(drafts,'div');prefs.className='fields'
 prefs.append(template.parentElement,attach.parentElement,letter.parentElement)
 put(drafts,'p','Executive highlights results. ATS uses a plain layout. Compact limits bullets. Checkboxes control the ZIP and email draft.')
 const tools=put(drafts,'div')
 const bar=put(drafts,'div');bar.className='kitrow'
 const tab=k=>{studioTab=k;for(const t of Object.keys(area)){area[t].hidden=k!==t;switches[t].setAttribute('aria-pressed',String(t===k))}}
 for(const t of docTypes.slice(1)){
  switches[t]=button(bar,t,()=>tab(t));const n=area[t]=put(drafts,'textarea')
  n.value=saved.find(r=>r.status===t)?.detail||'';n.rows=14;n.maxLength=28000;n.setAttribute('aria-label',t+' draft')
  n.placeholder='Generate a first draft or write your own here.'
  n.oninput=()=>{dirty=true;notice('Unsaved edits')}
 }
 tab(studioTab)
 button(tools,'Generate drafts',()=>{
  if(!cv||jd.value.trim().length<60){notice('Attach your résumé and add at least 60 characters of job description.');jd.focus();return}
  if(closed||stage.value==='Expired'){notice('This role is archived. Write an outreach note about alternatives.');tab('Outreach');return}
  if(Object.values(area).some(n=>n.value.trim())&&!confirm('Replace all three drafts in this editor? Saved copies stay unchanged until you save.'))return
  const kit=NorthstarKit.compose(role.value.trim(),org.value.trim(),cv,profile.name,analysis,stage.value,template.value,contact.value.trim())
  for(const k in kit)area[k].value=kit[k]
  dirty=true;notice('First drafts generated locally. Verify the title, achievements and any bracketed text before sharing.');tab('Resume')
 },true)
 put(drafts,'p','Drafts use your saved text and matched terms. The master résumé stays unchanged.')
 const feedback=put(drafts,'p');feedback.setAttribute('role','status')
 button(tools,'Refresh outreach only',()=>{
  if(area.Outreach.value.trim()&&!confirm('Replace only the outreach draft?'))return
  area.Outreach.value=NorthstarKit.compose(role.value,org.value,cv,profile.name,analysis,stage.value,template.value,contact.value).Outreach
  tab('Outreach');dirty=true
 })
 const footer=put(drafts,'div')
 async function savePack(){
  if(!d.edit){feedback.textContent='Enable editing with Google to save.';return}
  if(busy)return
  if(!role.value.trim()||!email.checkValidity()){info.open=true;feedback.textContent='Check the role and contact email.';return}
  const details=JSON.stringify({role:role.value,company:org.value,applied:date.value,follow:follow.value,notes:notes.value,contact:contact.value,email:email.value,template:template.value,attach:attach.checked,letter:letter.checked})
  const fields={'Job description':jd,...area,'Studio details':{value:details}}
  const changes=Object.keys(fields).filter(t=>fields[t].value!==(saved.find(r=>r.status===t)?.detail||''))
  if(!changes.length&&stage.value===originalStage){feedback.textContent='No changes to save.';return}
  if(changes.some(t=>!fields[t].value.trim()||fields[t].value.length>28000)){feedback.textContent='Each changed document must contain 1–28,000 characters. Empty drafts cannot overwrite saved copies.';return}
  const items=changes.map(action=>({id:job.id,action,note:fields[action].value,version:d.versions[job.id+action]||'',event:crypto.randomUUID()}))
  if(stage.value!==originalStage)items.push({id:job.id,action:stage.value,version:d.versions[job.id]||'',event:crypto.randomUUID()})
  busy=true;root.inert=true;send.disabled=true;feedback.textContent='Saving and checking your drafts…'
  for(const n of Object.values(fields))n.readOnly=true
  try{
   const r=await fetch('/api/board?action',{method:'POST',headers:{'Content-Type':'application/json','X-NS-Workspace':data.workspace},body:JSON.stringify({items})})
   if(r.status===409){feedback.textContent='Newer drafts exist. Download your edits before refreshing.';return}
   if(!r.ok)throw Error()
   const check=await fetch('/api/board',{cache:'no-store'})
   if(!check.ok)throw Error()
   const next=await check.json();if(next.workspace!==d.workspace)throw Error()
   if(!items.every(x=>next.versions[x.id+(fields[x.action]?x.action:'')]===x.event))throw Error()
   if(data===d&&page==='docs'&&studioId===job.id){dirty=false;data=next;render();el('flash').textContent='Saved and verified · '+items.map(i=>i.action).join(', ')}
  }catch{feedback.textContent='Save unconfirmed. Download a copy before refreshing.'}
  finally{busy=false;root.inert=false;send.disabled=false;for(const n of Object.values(fields))n.readOnly=false}
 }
 const send=button(footer,'Save package',savePack,true)
 if(!closed&&!applied){
  button(footer,'Mark applied',()=>{if(confirm('Save your edits and record an application you submitted yourself?')){stage.value='Applied';if(!date.value)date.value=new Date(Date.now()+19800000).toISOString().slice(0,10);savePack()}})
  if(!tracked)button(footer,'Closed · outreach',()=>{stage.value='Expired';info.open=true;tab('Outreach');dirty=true;notice('Refresh outreach for alternative openings, then save the package.')})
 }
 const filename=()=>[org.value,role.value].filter(Boolean).join(' - ').slice(0,100).replace(/[^a-z0-9_ -]/gi,'_')||'Application'
 async function exportDoc(all){
  const types=all?docTypes.slice(1).filter(t=>t==='Resume'?attach.checked:t==='Cover letter'?letter.checked:true):[studioTab]
  if(types.some(t=>!area[t].value.trim())){feedback.textContent='Finish the selected drafts before downloading.';return}
  try{
   const zip=await import('/vendor/fflate.mjs'),files={}
   for(const t of types)files[filename()+' - '+t+'.docx']=NorthstarKit.docx(area[t].value,zip,template.value)
   download(all?filename()+' - Application.zip':Object.keys(files)[0],all?zip.zipSync(files):Object.values(files)[0])
  }catch{feedback.textContent='Export unavailable. Copy the draft before leaving.'}
 }
 button(footer,'Download DOCX',()=>exportDoc(false))
 button(footer,'Download all (.zip)',()=>exportDoc(true))
 button(footer,'Copy draft',async()=>{try{await navigator.clipboard.writeText(area[studioTab].value);feedback.textContent='Copied '+studioTab}catch{area[studioTab].select();feedback.textContent='Press Ctrl+C to copy.'}})
 button(footer,'Email draft (.eml)',async()=>{
  if(!email.checkValidity()||!area.Outreach.value.trim()){feedback.textContent='Check the recipient and outreach text.';return}
  try{
   const zip=await import('/vendor/fflate.mjs')
   const files={}
   for(const t of ['Resume','Cover letter'])if(t==='Resume'?attach.checked:letter.checked){
    if(!area[t].value.trim()){feedback.textContent='Complete or uncheck '+t;return}
    files[filename()+' - '+t+'.docx']=NorthstarKit.docx(area[t].value,zip,template.value)
   }
   download(filename()+'.eml',NorthstarKit.email(email.value,role.value,area.Outreach.value,files))
  }catch{feedback.textContent='Could not prepare email. No message was sent.'}
 })
 button(footer,'Print / PDF',()=>{if(!area[studioTab].value.trim())return;modal('Print '+studioTab);put(editor,'pre',area[studioTab].value);window.print();dialog.close()})
 if(d.member)return
 const agents=put(root,'article');put(agents,'h2','Agent review')
 put(agents,'p','Save your edits first. Requests are processed on scheduled runs. Results appear here and in Requests.')
 for(const [id,name] of [['05','Verify vacancy'],['08','Tailor résumé'],['09','Research outreach']]){
  const pending=d.requests.some(r=>r.jobId===job.id&&r.agentId===id&&r.status==='Queued')
  const b=button(agents,pending?name+' · Queued':name,()=>{
   if(dirty){notice('Save your edits before requesting review.');return}
   request(id,job)
   editor.querySelector('textarea').value=name+' for this exact role. Use verified evidence and report any missing information. Draft only.'
  })
  b.disabled=pending||(closed&&id!=='09')
 }
 for(const r of d.requests.filter(r=>r.jobId===job.id)){put(agents,'strong',r.title+' · '+r.status);put(agents,'p',r.detail)}
}

const filters=new Map()
function sourceFilters(rows){
 const state=filters.get(page)||{focus:''}
 filters.set(page,state)
 const group=put(list,'article');group.className='kitrow'
 function select(key,title,options){
  const box=put(group,'select');box.setAttribute('aria-label',title)
  put(box,'option',title).value=''
  for(const name of options)put(box,'option',name)
  box.value=state[key]||''
  if(box.selectedIndex<0){state[key]='';box.selectedIndex=0}
  box.onchange=()=>{state[key]=box.value;limit=data.settings.Board.rows;render()}
 }
 const unique=k=>[...new Set(rows.map(x=>x[k]).filter(Boolean))].sort()
 if(page==='jobs'){
  select('focus','All verified leads',['Profile focus'])
  if(state.focus)rows=NorthstarKit.prioritize(rows,data.settings.Profile).filter(x=>x.priority>0)
 }
 select('source','All sources',unique('source'))
 if(page==='applications'){
  select('status','All stages',unique('status'))
  select('due','All follow-ups',['Due now','Upcoming','No date'])
 }else{
  select('window','Publication date',['Last 24 hours','Last 72 hours','Unknown'])
  select('score','All scores',['60+','80+','85+','Unscored'])
 }
 button(group,'Clear filters',()=>{filters.set(page,{});el('search').value='';render()})
 const today=new Date(Date.now()+19800000).toISOString().slice(0,10)
 return rows.filter(r=>{
  if(state.source&&r.source!==state.source||state.status&&r.status!==state.status)return false
  if(state.due&&state.due!==(!r.follow?'No date':r.follow<=today?'Due now':'Upcoming'))return false
  if(state.score&&(state.score==='Unscored'?!!r.score:!(parseFloat(r.score)>=parseInt(state.score))))return false
  if(state.window){
   const s=r.published||''
   const t=/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d)?$/.test(s)?Date.parse(s.replace(' ','T')+'+05:30'):/^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(s)?Date.parse(s):NaN
   if(state.window==='Unknown')return !Number.isFinite(t)
   if(!Number.isFinite(t)||t>Date.now()||Date.now()-t>(state.window.includes('24')?24:72)*3600000)return false
  }
  return true
 })
}
function manualLead(){
 modal('Add a job or hiring post')
 const url=put(editor,'input');url.type='url';url.placeholder='Original HTTPS listing link';url.setAttribute('aria-label','Original listing URL');url.maxLength=1800
 const role=put(editor,'input');role.placeholder='Role';role.maxLength=300;role.setAttribute('aria-label','Role')
 const org=put(editor,'input');org.placeholder='Company';org.maxLength=160;org.setAttribute('aria-label','Company')
 const jd=put(editor,'textarea');jd.placeholder='Paste the job description or hiring post';jd.maxLength=24000;jd.setAttribute('aria-label','Description')
 const msg=put(editor,'p')
 const submit=button(editor,'Save and open Studio',async()=>{
  if(!data.edit){msg.textContent='Enable editing first.';return}
  let link
  try{link=new URL(url.value.trim());if(link.protocol!=='https:'||link.username||link.password)throw Error()}catch{msg.textContent='Enter the original HTTPS link.';return}
  const existing=[...data.jobs,...data.applications,...data.archive,...data.saved].find(r=>r.url===link.href)
  if(existing){dialog.close();launchStudio(existing);return}
  if(!role.value.trim()){msg.textContent='Enter the job title.';return}
  submit.disabled=true
  try{
   const r=await fetch('/api/board?action',{method:'POST',headers:{'Content-Type':'application/json','X-NS-Workspace':data.workspace},body:JSON.stringify({event:crypto.randomUUID(),action:'Manual lead',title:role.value,company:org.value,url:link.href,note:jd.value})})
   if(!r.ok)throw Error()
   await load()
   const job=data.jobs.find(r=>r.url===link.href)
   if(!job)throw Error()
   dialog.close();launchStudio(job)
  }catch{msg.textContent='Could not verify the save. Refresh and check for an existing listing.'}finally{submit.disabled=false}
 },true)
}
function buildSearch(profile,posts){
 const box=put(list,'article');put(box,'h2',posts?'Find hiring posts':'Build a job search')
 const roles=put(box,'select');roles.setAttribute('aria-label','Preferred role')
 for(const role of profile.roles.split(',').map(x=>x.trim()).filter(Boolean))put(roles,'option',role)
 const place=put(box,'select');place.setAttribute('aria-label','Preferred location')
 for(const city of ['India',...profile.locations.split(',').map(x=>x.trim()).filter(Boolean)])put(place,'option',city)
 const q=put(box,'input');q.setAttribute('aria-label','Search terms');q.type='search'
 const links=put(box,'div')
 function update(){
  links.replaceChildren()
  const term=encodeURIComponent(q.value.trim()),city=encodeURIComponent(place.value)
  link(links,posts?'LinkedIn posts ↗':'LinkedIn Jobs ↗',posts?'https://www.linkedin.com/search/results/content/?keywords='+term+'%20'+city:'https://www.linkedin.com/jobs/search/?keywords='+term+'&location='+city)
  if(!posts)link(links,'Indeed ↗','https://in.indeed.com/jobs?q='+term+'&l='+city)
  button(links,'Copy search',async e=>{const b=e.currentTarget;try{await navigator.clipboard.writeText(q.value+' '+place.value);b.textContent='Copied'}catch{q.select()}})
 }
 roles.onchange=()=>{q.value=(posts?'("hiring" OR "join my team" OR "we are looking") ':'')+roles.value;update()}
 q.oninput=place.onchange=update;roles.onchange()
}
