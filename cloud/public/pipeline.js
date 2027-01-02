// One renderer for the Windows and web boards. Storage is provided by the host.
(function(root){
'use strict'
const groups=[
 ['To prepare',['Shortlist','Shortlisted','Saved','Interested','To Apply']],
 ['In touch',['Applied','Recruiter Contacted']],
 ['Interviews',['Screening','Interview','Final Round']],
 ['Offers',['Offer','Accepted']],
 ['Closed',['Rejected','Withdrawn','Expired','Window closed → Outreach']],
 ['Other',['On Hold']]
]
function bucket(s){
 const i=groups.findIndex(([,stages])=>stages.includes(s))
 return /^Window closed/i.test(s)?4:i<0?5:i
}
function due(r,day){return !!r.follow&&r.follow<=day&&bucket(r.stage)!==4&&r.stage!=='Accepted'}
function csv(rows){
 return [['Company','Role','Stage','Applied on','Follow-up','Contact','URL'],...rows.map(r=>[r.company,r.title,r.stage,r.applied,r.follow,r.contact,r.url])]
 .map(row=>row.map(x=>'"'+String(x||'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')
}
function render(host,rows,actions){
 const add=(p,t,v,c)=>{const n=document.createElement(t);n.textContent=v||'';if(c)n.className=c;p.append(n);return n}
 const btn=(p,t,fn)=>{const b=add(p,'button',t);b.type='button';b.onclick=fn;return b}
 const today=new Date(Date.now()+19800000).toISOString().slice(0,10)
 host.replaceChildren()
 const bar=add(host,'div','','ns-tools'),q=add(bar,'input'),view=add(bar,'select')
 q.type='search';q.placeholder='Role, company or contact';q.setAttribute('aria-label','Find tracked roles')
 view.setAttribute('aria-label','Pipeline filter')
 for(const v of ['All stages','Follow-ups due',...groups.map(g=>g[0])])add(view,'option',v)
 let visible=[]
 btn(bar,'Export CSV',()=>{
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',csv(visible)],{type:'text/csv;charset=utf-8'}))
  a.download='Northstar-applications.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 })
 const info=add(host,'p');info.setAttribute('role','status')
 const grid=add(host,'div','','ns-lanes')
 function draw(){
  grid.replaceChildren()
  const i=view.selectedIndex
  visible=rows.filter(r=>[r.title,r.company,r.contact,r.stage].join(' ').toLowerCase().includes(q.value.toLowerCase().trim())&&(!i||(i===1?due(r,today):bucket(r.stage)===i-2)))
  info.textContent=visible.length+' roles · '+visible.filter(r=>due(r,today)).length+' due · Stage changes only update your records.'
  groups.forEach(([label],idx)=>{
   const matches=visible.filter(r=>bucket(r.stage)===idx).sort((a,b)=>(a.follow||'9999').localeCompare(b.follow||'9999'))
   if(!matches.length)return
   const lane=add(grid,'div','','ns-lane')
   add(lane,'h3',label+' · '+matches.length)
   for(const r of matches){
    const card=add(lane,'div','','ns-role')
    add(card,'small',r.stage);add(card,'strong',r.title||'Untitled role');add(card,'div',r.company)
    if(r.contact)add(card,'div',r.contact)
    if(r.applied)add(card,'div','Applied '+r.applied)
    if(r.follow)add(card,'div',(due(r,today)?'Due · ':'Follow up · ')+r.follow,due(r,today)?'ns-due':'')
    btn(card,'Open studio',()=>actions.open(r))
    if(/^https?:\/\//i.test(r.url)){
     const a=add(card,'a','Listing ↗');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer'
    }
    const stages=actions.stages(r).filter(s=>s!==r.stage)
    if(!stages.length)continue
    const picker=add(card,'select');picker.setAttribute('aria-label','New stage for '+r.title)
    add(picker,'option','Choose stage').value=''
    stages.forEach(s=>add(picker,'option',s))
    const b=btn(card,'Update stage',()=>{if(picker.value&&confirm('Record '+r.title+' as '+picker.value+' in Northstar? No application will be sent.'))actions.move(r,picker.value)})
    b.disabled=true;picker.onchange=()=>b.disabled=!picker.value
   }
  })
  if(!visible.length)add(grid,'p','No matching roles. Try another filter or add a job.')
 }
 q.oninput=view.onchange=draw;draw()
}
// Workbook timestamps without an offset are India local time. Desktop ISO values carry an offset.
function stamp(value){
 const raw=String(value||'').trim().replace(/ IST$/,'')
 if(!raw)return NaN
 return Date.parse(/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d)?$/.test(raw)?raw.replace(' ','T')+'+05:30':raw)
}
function progress(e){
 if(/^(started|working|claimed|running|in progress|earlier claim)\b/i.test(String(e.status||'').trim()))return true
 return /^partial$/i.test(e.status)&&!/^Final\s*\|/i.test(e.detail)&&
  (/^Progress\s*\|/i.test(e.detail)||/\b(started|verification pending)[. ]*$/i.test(e.detail))
}
function validReceipt(e,now){
 const finish=stamp(e.finish)
 return /^(Completed|Partial|Failed|Blocked)$/i.test(e.status)&&
  /^\d{4}-\d\d-\d\d[ T]\d\d:\d\d/.test(e.finish)&&finish>=stamp(e.date)&&finish<=now+300000
}
function runStatus(event,maxHours,now=Date.now()){
 if(!event)return 'No matching event'
 const age=now-stamp(event.date)
 const status=String(event.status||'').trim()
 const outcome=progress(event)?(/^Progress\s*\|/i.test(event.detail)?'Progress saved · final result pending':'Started · outcome unconfirmed'):
  Object.hasOwn(event,'finish')&&!validReceipt(event,now)?'Invalid receipt · outcome unconfirmed':status||'Outcome missing'
 if(!Number.isFinite(age)||age< -300000)return 'Time unconfirmed · '+outcome
 // The last supervisor slot is 21:00 IST. Allow its receipt through 08:00 next day.
 const local=new Date(stamp(event.date)+19800000)
 const overnight=maxHours===4&&local.getUTCHours()*60+local.getUTCMinutes()>=1245
 const deadline=overnight?Date.UTC(local.getUTCFullYear(),local.getUTCMonth(),local.getUTCDate()+1,2,30):0
 if(maxHours&&age>maxHours*3600000&&now>deadline)return 'Stale · '+outcome
 return outcome
}
function audit(names,events,now=Date.now()){
 return names.map((name,i)=>{
  const agent=String(i).padStart(2,'0')
  const all=events.filter(e=>e.agent===agent).sort((a,b)=>(stamp(b.date)||0)-(stamp(a.date)||0))
  const last=all.find(e=>e.module===name||(agent==='06'&&e.module==='Scorer'))
  const other=all.find(e=>e.module&&e.module!==name&&e.module!==last?.module)
  return {agent,title:agent+' · '+name,date:last?.date,
   status:last?runStatus(last,agent==='00'?4:0,now):'No matching event',
   detail:[last?.detail,other&&'Separate historical module: '+other.module].filter(Boolean).join(' · ')}
 })
}
function missingSlot(events,now=Date.now()){
 // Check the last slot whose 45-minute reporting grace period has ended.
 const local=new Date(now+19800000-45*60000)
 let hour=local.getUTCHours()
 if(hour<7){local.setUTCDate(local.getUTCDate()-1);hour=21}
 hour=Math.min(21,hour-(hour%2===0?1:0))
 const day=local.toISOString().slice(0,10)
 const hh=String(hour).padStart(2,'0')
 const id='NS-'+day.replaceAll('-','')+'-'+hh+'-IST'
 return events.some(e=>e.agent==='00'&&e.module==='Supervisor'&&e.runId===id)?'':day+' '+hh+':00'
}
function coverageGaps(events,receipts,now=Date.now()){
 const gaps=[],minute=60000,offset=330*minute
 const today=Math.floor((now+offset)/86400000)*86400000-offset
 for(const start of [today-86400000,today]){
  for(const h of [7,9,11,13,15,17,19,21]){
   const t=start+h*3600000
   if(now-t<45*minute||now-t>=86400000)continue
   const slot=new Date(t+offset).toISOString().slice(0,16).replace('T',' ')
   const id='NS-'+slot.slice(0,10).replaceAll('-','')+'-'+slot.slice(11,13)+'-IST'
   const rows=events.filter(e=>e.agent==='00'&&e.module==='Supervisor'&&e.runId===id)
   if(!rows.length)gaps.push('Supervisor '+slot+' · missing receipt')
   else if(rows.every(e=>progress(e)||!String(e.status||'').trim())){
    const label=rows.some(e=>/^Progress\s*\|/i.test(e.detail))?'progress saved, final result missing':
     rows.some(progress)?'start only':'missing outcome'
    gaps.push('Supervisor '+slot+' · '+label)
   }
  }
  if(receipts)for(const h of [7,12,17,22]){
   const t=start+(h*60+15)*minute
   if(now-t<45*minute||now-t>=86400000)continue
   const rows=receipts.filter(e=>stamp(e.date)>=t-10*minute&&stamp(e.date)<=t+45*minute)
   if(!rows.length||!rows.some(e=>validReceipt(e,now)))gaps.push('Gmail '+new Date(t+offset).toISOString().slice(0,16).replace('T',' ')+(rows.length?' · incomplete or invalid receipt':' · missing receipt'))
  }
 }
 return gaps
}
root.NorthstarPipeline={coverageGaps,missingSlot,render,bucket,due,csv,audit,runStatus}
})(globalThis)

// Both hosts supply only their own records. No credentials or state cross boards.
;(function(root){
 const hour=3600000
 function time(raw){
  const s=String(raw||'').replace(/ IST$/,'').trim()
  return Date.parse(/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(s)?s.replace(' ','T')+'+05:30':s)
 }
 const fmt=new Intl.DateTimeFormat('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
 function date(v){return Number.isFinite(time(v))?fmt.format(time(v))+' IST':'Unconfirmed'}
 function describe(r,desktop=false,now=Date.now()){
  const web={
   '03':'Sunday leadership draft', '05':'A job to verify', '06':'An eligible vacancy to score',
   '07':'A qualifying role or employer request', '08':'Verified match and résumé evidence',
   '09':'A suitable role and contact evidence', '10':'Verified fit of 90+ or confirmed interview',
   '11':'Confirmed interview', '12':'An actual offer', '14':'Application review or daily summary'
  }
  const local={
   '03':'Overview → Personal branding', '07':'Open Career tools on a job',
   '08':'Career tools on a verified job with a full description',
   '09':'Career tools on a verified, applied or closed role',
   '10':'Career tools for fit 90+ or an interview',
   '11':'Career tools on a verified job or active application',
   '12':'Enter offer terms in Career tools', '14':'Open Career tools on a tracked role'
  }
  const trigger=(desktop?local:web)[r.agent]||''
  const age=now-time(r.date)
  const old=age>=86400000
  const label=r.pending?'Queued · '+r.pending:!r.date?
    (trigger?(desktop?'On demand':'Conditional')+' · no run logged':'Missing run evidence'):
    !Number.isFinite(age)||age< -300000?'Time unconfirmed':
    old?'Last known · '+r.status:r.status
  return {label,trigger,recent:!r.pending&&age>=0&&!old}
 }
 function supervisor(events){
  const core=['01','02','04','05','06','13','15']
  const last=events.filter(e=>core.includes(e.agent)&&Number.isFinite(Date.parse(e.slot)))
   .sort((a,b)=>Date.parse(b.slot)-Date.parse(a.slot))[0]
  if(!last)return null
  const batch=events.filter(e=>e.slot===last.slot&&core.includes(e.agent)).sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
  const accepted=new Set(batch.filter(e=>e.outcome==='accepted').map(e=>e.agent))
  return {agent:'00',at:batch[0].at,slot:last.slot,outcome:batch[0].blocked?'Blocked':accepted.size===core.length?'Core stages complete':'Core stages incomplete',
   result:'Derived from this slot · '+accepted.size+' of 7 core stages accepted. No separate supervisor receipt.'}
 }
 function activity(anchor,audit,last,gaps,now=Date.now()){
  if(!anchor?.after)return
  let box=document.getElementById('agentActivity')
  if(!box){
   box=document.createElement('details');box.id='agentActivity';anchor.after(box)
   box.style.cssText='background:transparent;color:#dcecee;padding:8px 4px;border:0;border-top:1px solid #37606b;border-radius:0;font:13px/1.5 system-ui'
   const head=document.createElement('summary')
   head.style.cssText='cursor:pointer;color:#91e2cd;font-size:12px;font-weight:700;padding:9px 5px'
   box.append(head,document.createElement('div'))
  }
  const body=box.lastElementChild
  body.replaceChildren()
  const line=(label,color)=>{
   const n=document.createElement('div');n.textContent=label
   n.style.cssText='padding:2px 6px;overflow-wrap:anywhere;color:'+color
   body.append(n);return n
  }
  const desktop=anchor.dataset.page==='activity'
  const recent=r=>describe(r,desktop,now).recent
  const done=audit.filter(r=>recent(r)&&r.status==='Completed').length
  box.firstElementChild.textContent='Agent activity · '+audit.length
  line((anchor.dataset.page==='activity'?'Last board run':'Last supervisor run')+' · '+date(last),'#fff')
  line(done+' agents with a recent completion · 24h','#97ebcd')
  line(gaps,'#ffda9a')
  line('Only recorded work counts. Older results show the last known status.','#bed2d6')
  for(const r of audit){
   const n=line(r.title,'#fff');n.style.borderTop='1px solid #36545e';n.style.marginTop='7px';n.style.paddingTop='7px'
   const {label:status,trigger}=describe(r,desktop,now)
   line(status,status==='Completed'&&recent(r)?'#97ebcd':status==='Working'?'#8bdcff':'#ffda9a')
   if(r.date)line((r.pending?'Previous · ':'')+date(r.date),'#bed2d6').style.fontSize='11px'
   if(trigger)line(trigger,'#bed2d6').style.fontSize='12px'
   if(desktop&&r.agent==='00'&&r.detail)line(r.detail,'#bed2d6')
  }
 }
function destination(s){
 try{
  const u=new URL(s)
  if(u.protocol!=='https:'||u.username||u.password||!u.hostname.includes('.')||/^(?:www\.)?(?:bit\.ly|t\.co|lnkd\.in|tinyurl\.com)$/.test(u.hostname))return ''
  if(/^\/(?:careers?|jobs?|search|login|signin|apply|jobs\/search)?\/?$/i.test(u.pathname)&&!u.searchParams.has('jk')&&!u.searchParams.has('gh_jid'))return ''
  if(/\/(?:login|signin|authwall|search|jobs\/search)(?:\/|$)/i.test(u.pathname))return ''
  for(const k of [...u.searchParams.keys()])if(/^(?:utm_.*|trk|trackingId|refId|source|ref)$/i.test(k))u.searchParams.delete(k)
  u.hash=''
  return u.href
 }catch{return ''}
}

 function eligible(r,now,threshold=85,hours=72){
  const checked=time(r.checked),published=time(r.published)
  const score=Number(r.score)
  return score>=Math.max(85,threshold)&&score<=100&&checked<=now&&published<=checked&&
   now<Math.min(checked+12*hour,published+Math.min(hours,72)*hour,Number(r.expires))&&
   [r.company,r.title,r.place].every(v=>v&&String(v).trim()&&!/^(unknown|unconfirmed|verify|tbd|n\/a|not specified|company unconfirmed)\b/i.test(String(v).trim()))&&
   !!(r.source&&destination(r.url)&&destination(r.apply))
 }
 function distinct(rows){
  const seen=new Set()
  return rows.filter(r=>{
   const k=destination(r.url)||r.url||r.id||r.identity
   if(!k)return true
   if(seen.has(k))return false
   seen.add(k);return true
  })
 }
 function ready(rows,now,threshold,hours){
  const used=new Set()
  return rows.filter(r=>eligible(r,now,threshold,hours)).sort((a,b)=>b.score-a.score||a.expires-b.expires).filter(r=>{
   const keys=[destination(r.url),destination(r.apply),JSON.stringify([r.company,r.title].map(v=>String(v).trim().replace(/\s+/g,' ').toLowerCase()))]
   if(keys.some(k=>used.has(k)))return false
   keys.forEach(k=>used.add(k));return true
  })
 }
 root.NorthstarCounts={ready,distinct,activity,time,describe,supervisor}
})(globalThis)
