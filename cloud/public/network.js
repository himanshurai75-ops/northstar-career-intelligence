;(function(root){
 'use strict'
 const header=["Company","Contact","Designation","Target role","Stage","Follow-up IST","Channel","LinkedIn profile","WhatsApp","WA permitted","Email","Listing or evidence","Draft","Notes","Updated IST","Contact ID","Event ID","Previous event"],stages=["Research","Draft ready","Invite sent","Connected","Message sent","Replied","Interview","Closed","Do not contact"],channels=["LinkedIn DM","Connection note","WhatsApp","Email","WIN proposal"]
 const day=(n=0)=>new Date(Date.now()+19800000+n*86400000).toISOString().slice(0,10)
 function profile(s){
  try{
   const u=new URL(s)
   if(u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&/^(?:[a-z]{2,3}\.)?linkedin\.com$/.test(u.hostname)&&/^\/in\/[\w%-]+\/?$/.test(u.pathname))
    return 'https://www.linkedin.com'+u.pathname.replace(/\/$/,'')
  }catch{}
  return ''
 }
 const norm=s=>String(s||'').trim().toLowerCase().replace(/\s+/g,' ')
 function same(a,b){
  return !!(profile(a[7])&&norm(profile(a[7]))===norm(profile(b[7]))||a[8]&&a[8]===b[8]||a[10]&&norm(a[10])===norm(b[10])||norm(a[0])&&norm(a[0])===norm(b[0])&&norm(a[1])&&norm(a[1])===norm(b[1]))
 }
 function latest(rows){
  const past=new Set(rows.map(r=>r[17]).filter(Boolean))
  return rows.filter(r=>!past.has(r[16])).sort((a,b)=>(a[5]||'9999').localeCompare(b[5]||'9999')||String(b[14]).localeCompare(String(a[14])))
 }
 function draft(v,person={}){
  const sender=String(person.name||'').trim()
  const sign=sender?'\n\n'+sender:''
  const skills=String(person.skills||'').split(/[,|;\n]/).map(s=>s.trim()).filter(s=>s&&s.length<=55).slice(0,2)
  const focus=skills.length?'My background includes '+skills.join(' and ')+'. ':''
  const hi='Hi '+(v[1]||'').trim().split(/\s+/)[0]+', '
  const topic=v[3]?'the '+v[3]+' role at '+v[0]:'operations leadership opportunities at '+v[0]
  if(v[6]==='Connection note')return (hi+'I’m interested in '+topic+'. I’d welcome the chance to connect and learn about your team.').slice(0,200)
  if(v[6]==='WhatsApp')return hi+(sender?'I’m '+sender+'. ':'')+'I’m reaching out about '+topic+'. May I share my profile here?'
  if(v[4]==='Message sent')return hi+'I wanted to follow up on '+topic+'. Would a short note on how I would approach the first 90 days be useful?'
  const question=v[6]==='WIN proposal'?'May I share a one-page proposal on scaling service delivery while protecting customer experience?':'Are you the right person to speak with about the team’s priorities?'
  return hi+'I’m interested in '+topic+'. '+focus+question+sign
 }
 async function mount(parent,opt){
  const el=(p,tag,t='',cls='')=>{const n=document.createElement(tag);n.textContent=t;n.className=cls;p.append(n);return n}
  const btn=(p,t,fn,c)=>{const b=el(p,'button',t,c);b.type='button';b.onclick=fn;return b}
  const link=(p,t,url)=>{const a=el(p,'a',t);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
  const wrap=el(parent,'div','','nsnet')
  const top=el(wrap,'div','','ntop')
  el(top,'strong',opt.local?'DESKTOP  /  NETWORKING':'CLOUD  /  NETWORKING')
  const status=el(wrap,'p','Loading contacts…');status.setAttribute('role','status')
  let rows=[],online=false,book=opt.book
  async function call(body){
   const headers=opt.local?{'X-Northstar':'1','X-NS-Profile':opt.key}:{'X-NS-Workspace':opt.key}
   const path=opt.local?'/api/v1/sheets/networking':'/api/board?networking'+(body?'&action':'')
   const r=await fetch(path,{method:body?'POST':'GET',headers:{...headers,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,cache:'no-store'})
   if(!r.ok)throw Error(r.status===404&&opt.local?'Restart the desktop service to enable contact sync.':r.status===409?'Check the Networking header or reload for newer edits.':r.status===401||r.status===403?'Sign in with edit access.':'Check Google Sheets access and retry.')
   return r.json()
  }
  try{
   const res=await call()
   if(!Array.isArray(res.rows))throw Error('Contact sync unavailable.')
   rows=res.rows;book=res.book;online=true
   status.textContent='Only you send messages. Record replies and sent messages here.'
  }catch(e){status.textContent=e.message+' Drafts are not saved.'}
  if(!wrap.isConnected)return
  if(book&&/^[\w-]+$/.test(book))link(top,'Networking sheet ↗','https://docs.google.com/spreadsheets/d/'+book+'/edit#gid=27103009')
  const contacts=latest(rows),active=r=>!['Closed','Do not contact'].includes(r[4]),due=r=>active(r)&&r[5]&&r[5]<=day()
  const metrics=el(wrap,'div','','nmetrics')
  for(const [title,n] of [['Contacts',contacts.length],['Due now',contacts.filter(due).length],['Replied',contacts.filter(r=>['Replied','Interview'].includes(r[4])).length],['Interviews',contacts.filter(r=>r[4]==='Interview').length]]){
   const tile=el(metrics,'div');el(tile,'strong',String(n));el(tile,'span',title)
  }
  const tools=el(wrap,'div','','ntools'),pane=el(wrap,'div'),list=el(wrap,'div')
  let changed=false
  const mark=x=>{changed=x;opt.dirty?.(x)}
  const search=el(tools,'input');search.type='search';search.placeholder='Search contacts or companies';search.setAttribute('aria-label',search.placeholder)
  const filter=el(tools,'select');filter.setAttribute('aria-label','Networking stage')
  for(const s of ['All stages','Due now',...stages])el(filter,'option',s)
  btn(tools,'+ New contact',()=>edit(),'nprimary')
  const jobs=opt.jobs.filter(x=>x&&(x.company||x.title))
  const picker=el(tools,'select');picker.setAttribute('aria-label','Choose a role to research')
  el(picker,'option','Choose a role or hiring signal')
  for(const x of jobs)el(picker,'option',[x.company,x.title,x.stage||x.status].filter(Boolean).join(' · ').slice(0,165))
  picker.onchange=()=>{const job=jobs[picker.selectedIndex-1];if(job)edit(null,job);picker.selectedIndex=0}
  function draw(){
   list.replaceChildren()
   const matches=contacts.filter(r=>(!filter.selectedIndex||(filter.selectedIndex===1?due(r):r[4]===filter.value))&&norm(r.slice(0,5).join(' ')).includes(norm(search.value)))
   if(!matches.length)el(list,'p',contacts.length?'No contacts match these filters.':'Choose a role above or start with a target company.')
   for(const r of matches){
    const box=el(list,'div','','ncontact')
    const info=el(box,'div');el(info,'strong',r[1]+' · '+r[0]);el(info,'p',[r[2],r[3]].filter(Boolean).join(' / '))
    el(box,'span',r[4]+(active(r)&&r[5]?' · '+r[5]:''),due(r)?'ndue':'')
    btn(box,'Open',()=>edit(r))
   }
  }
  search.oninput=filter.onchange=draw
  function edit(row,job){
   if(changed&&!confirm('Discard unsaved contact edits?'))return
   mark(false);pane.replaceChildren()
   const form=el(pane,'div','','nform')
   el(form,'h2',row?'Contact & history':'New contact')
   const fields=[],start=row||[job?.company||'',job?.contact||job?.author||'','',job?.title||'','Research','','LinkedIn DM','','','No','',job?.url||'','','']
   for(const i of [0,1,2,3,4,5,6,7,9,8,10,11,12,13]){
    const label=el(form,'label',i===9?'WhatsApp invited or agreed':header[i])
    const choices=i===4?stages:i===6?channels:i===9?['No','Yes']:null
    const f=fields[i]=el(label,choices?'select':i>=12?'textarea':'input')
    if(choices)for(const s of choices)el(f,'option',s)
    else if(i>=12){label.className='nwide';f.rows=i===12?5:2}
    else{f.type=i===5?'date':i===10?'email':i===8?'tel':'text';if(i===8)f.placeholder='+91…'}
    if(!choices)f.maxLength=i>=12?4000:500
    f.value=start[i]||''
   }
   const values=()=>fields.map(f=>f.value.trim())
   const actions=el(form,'div','','ntools nwide'),note=el(form,'p','','nwide');note.setAttribute('role','status')
   const savebar=el(form,'div','','ntools nwide')
   let pending=false
   function update(){
    const v=values(),[company,name]=v
    actions.replaceChildren();note.textContent=''
    const dup=contacts.find(r=>r!==row&&same(r,v))
    if(dup){note.textContent='Existing contact · '+dup[1]+' at '+dup[0]+' · '+dup[4];btn(actions,'Open existing',()=>edit(dup));return}
    if(!online)note.textContent='Offline draft only. Reconnect before contacting anyone to check prior outreach.'
    if(v[4]==='Do not contact'||row?.[4]==='Do not contact'){note.textContent='Messaging disabled for this contact.';return}
    if(company){
     for(const [t,q] of [['Find hiring managers','hiring manager operations'],['Find recruiters','talent acquisition'],['Find founders','founder']])
      link(actions,t,'https://www.linkedin.com/search/results/people/?keywords='+encodeURIComponent(company+' '+q))
    }
    if(opt.agent&&job?.id)btn(actions,'Ask Agent 09',()=>{if(!changed)opt.agent(job);else note.textContent='Save your contact first, then request research from Agents.'})
    if(profile(v[7]))link(actions,'Open LinkedIn ↗',profile(v[7]))
    if(!name||!company)return
    btn(actions,'Draft message',()=>{
     if(v[12]&&!confirm('Replace the current draft?'))return
     fields[12].value=draft(v,opt.person);mark(true);update()
    })
    if(v[12]){
     btn(actions,'Copy draft',async()=>{try{await navigator.clipboard.writeText(v[12]);note.textContent='Copied. Paste the draft in your chat.'}catch{fields[12].select();note.textContent='Copy the selected text.'}})
     if(v[9]==='Yes'&&/^\+[1-9]\d{7,14}$/.test(v[8])&&v[6]==='WhatsApp')link(actions,'Open WhatsApp ↗','https://wa.me/'+v[8].slice(1)+'?text='+encodeURIComponent(v[12]))
     if(v[6]==='Email'&&/^[\w.+-]+@[\w.-]+\.\w+$/.test(v[10]))link(actions,'Open email ↗','mailto:'+v[10]+'?subject='+encodeURIComponent(v[3]||company)+'&body='+encodeURIComponent(v[12]))
    }
   }
   form.oninput=()=>{mark(true);update()}
   fields[4].onchange=()=>{if(['Invite sent','Message sent'].includes(fields[4].value)&&!fields[5].value)fields[5].value=day(4);mark(true);update()}
   let attempt
   const save=btn(savebar,'Save contact',async()=>{
    if(pending)return
    const v=values()
    if(!v[0]||!v[1]||v[7]&&!profile(v[7])||!fields[10].checkValidity()||v[8]&&(v[9]!=='Yes'||!/^\+[1-9]\d{7,14}$/.test(v[8]))){note.textContent='Enter company and contact. Check the LinkedIn profile, email and WhatsApp permission or number.';return}
    if(contacts.some(r=>r!==row&&same(r,v))){note.textContent='Open the existing contact to avoid a duplicate.';return}
    if(row&&!row[16]){note.textContent='This row has no event ID. Update it in Sheets.';return}
    v[7]=profile(v[7]);pending=true;save.disabled=true;note.textContent='Saving…'
    try{
     if(!attempt||JSON.stringify(attempt.values)!==JSON.stringify(v))attempt={values:v,contact:row?.[15]||crypto.randomUUID(),event:crypto.randomUUID(),previous:row?.[16]||''}
     const result=await call(attempt)
     if(!result.saved)throw Error('Could not confirm save.')
     if(!wrap.isConnected)return
     mark(false);wrap.remove();await mount(parent,{...opt,job:null})
    }catch(e){note.textContent=e.message+' Refresh to check the sheet before retrying.';pending=false;save.disabled=false}
   },'nprimary')
   save.disabled=!online||!opt.edit
   if(!opt.edit)el(savebar,'span','Sign in with edit access to save.')
   btn(savebar,'Cancel',()=>{if(!pending&&(!changed||confirm('Discard unsaved contact edits?'))){mark(false);pane.replaceChildren()}})
   if(row){
    const log=el(form,'details','','nwide');el(log,'summary','Contact history')
    for(const r of rows.filter(r=>r[15]===row[15]).reverse())el(log,'p',[r[14],r[4],r[6],r[13],r[12]].filter(Boolean).join(' · '))
   }
   update();fields[0].focus()
  }
  draw()
  if(opt.job)edit(null,opt.job)
 }
 root.NorthstarNetwork={mount,latest,same,profile,draft}
})(globalThis)
