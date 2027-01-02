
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
/* Shared navigation and observed worker events. */
window.nsMenu=(()=>{
  const get=id=>document.getElementById(id)
  const nav=get('tabs'), toggle=get('navToggle'), shade=get('navShade')
  const mobile=matchMedia('(max-width: 880px)')
  const names=['Supervisor','Profile Intelligence','Career Strategist','Personal Branding','Job Hunter',
    'Vacancy Verifier','Matching Analyst','Company Researcher','Resume Tailor','Networker','WIN Strategist',
    'Interview Coach','Salary Negotiator','Board Manager','Application Tracker','Quality & Learning']
  const tasks=['Coordinating the run','Checking profile evidence','Planning target roles','Preparing LinkedIn content',
    'Collecting opportunities','Checking employer pages','Ranking eligible roles','Researching the employer',
    'Preparing application documents','Preparing a networking draft','Building the first-quarter plan',
    'Reviewing interview answers','Comparing offer terms','Updating the board','Checking applications and deadlines','Checking freshness and feedback']
  const feed=nav.querySelector?.('[data-page="feed"]')
  if(feed&&!nav.querySelector('[data-page="ready"]')){
    const ready=feed.cloneNode(true)
    ready.dataset.page='ready'
    ready.querySelector('span').textContent='Ready to apply'
    ready.onclick=()=>visit('jobBoard','ready')
    feed.before(ready)
  }
  const outreach=nav.querySelector?.('[data-page="outreach"]')
  if(outreach&&!nav.querySelector('[data-page="networking"]')){
    const hub=outreach.cloneNode(true)
    hub.dataset.page='networking'
    hub.querySelector('span').textContent='Networking Hub'
    hub.onclick=()=>visit('jobBoard','networking')
    outreach.after(hub)
  }
  const buttons=()=>Array.from(nav.querySelectorAll('button'))
  function layout(open){
    document.body.classList.toggle('nav-open',open)
    toggle.setAttribute('aria-expanded',String(open))
    nav.inert=!open
    shade.hidden=!mobile.matches||!open
  }
  function reset(){layout(!mobile.matches)}
  reset()
  mobile.addEventListener('change',reset)
  toggle.onclick=()=>{layout(nav.inert);if(mobile.matches&&!nav.inert)buttons()[0].focus()}
  function close(){layout(false);toggle.focus()}
  shade.onclick=close
  get('closeNav').onclick=close
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&mobile.matches&&!nav.inert&&!document.querySelector('dialog[open]'))close()
  })
  function mark(view,page,counts){
    let current
    for(const b of buttons()){
      const key=b.dataset.page
      const active=b.dataset.view===(view==='studio'?'pipeline':view)&&(!key||key===page)
      b.setAttribute('aria-current',active?'page':'false')
      if(active)current=b
      if(key&&counts&&key in counts)b.querySelector('em').textContent=String(counts[key])
    }
    if(current){
      const group=current.closest('details')
      if(group)group.open=true
      get('navTitle').textContent=current.querySelector('span').textContent
    }
  }
  function moved(view,page){
    mark(view,page)
    if(mobile.matches&&!nav.inert)close()
  }
  function clear(){
    document.getElementById('agentActivity')?.remove?.()
    tools.length=0;owner=''
    window.nsMenu.filter='';window.nsMenu.showImports=false
    for(const n of nav.querySelectorAll('em'))n.textContent=''
    get('navTitle').textContent='Workspace'
    reset()
  }
  function state(e){
    if(e.outcome==='Working'){const age=Date.now()-Date.parse(e.at);return age>=0&&age<1200000?'Working':'Last seen working'}
    if(e.outcome==='claimed'){
      return e.active&&Date.parse(e.until)>Date.now()?'Working':'Earlier claim'
    }
    return ({accepted:'Completed',invalid:'Blocked',access:'Blocked',timeout:'Timed out',
      transient:e.blocked?'Blocked':'Retry requested'})[e.outcome]||e.outcome
  }
  const tools=[]
  let owner=''
  function restore(key){
    if(!key||key===owner)return
    owner=key
    tools.length=0
    try{
      const records=JSON.parse(localStorage.getItem('ns.agentTimes.'+owner)||'[]')
      if(Array.isArray(records))for(const e of records.slice(0,40)){
        if(!e||!['03','07','08','09','10','11','12','14'].includes(e.agent)||typeof e.at!=='string'||e.at.length!==24)continue
        const age=Date.now()-Date.parse(e.at)
        if(age>=0&&age<30*86400000)tools.push({agent:e.agent,at:e.at,outcome:'Completed',result:'Career tools returned a result in this browser.'})
      }
    }catch{}
  }
  function record(result,key){
    restore(key)
    const at=new Date().toISOString()
    for(const [label,items] of Object.entries(result)){
      if(!items||!Object.keys(items).length||!['03','07','08','09','10','11','12','14'].includes(label.slice(0,2)))continue
      tools.unshift({agent:label.slice(0,2),at,outcome:'Completed',result:'Private session / '+Object.keys(items).join(', ')})
    }
    tools.splice(40)
    if(key)try{
      localStorage.setItem('ns.agentTimes.'+owner,JSON.stringify(tools.map(({agent,at})=>({agent,at}))))
    }catch{}
  }
  function report(data){
    const label=document.querySelector('#runSummary strong')
    if(label)label.textContent='Latest source check'
    restore(data.profile_key)
    const history=[...tools,...(data.workerEvents||data.events||[])]
    const supervisor=NorthstarCounts.supervisor(history)
    if(supervisor&&!history.some(e=>e.agent==='00'))history.push(supervisor)
    const audit=names.map((name,i)=>{
      const agent=String(i).padStart(2,'0')
      const e=history.filter(e=>e.agent===agent).sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))[0]
      return {agent,title:agent+' · '+name,date:e?.at,status:e?state(e):'No record',detail:e?.result}
    })
    const missing=audit.filter(r=>!r.date&&!NorthstarCounts.describe(r,true).trigger).length
    const failed=(data.coverage||[]).filter(x=>/failed|blocked|error|timeout|partial/i.test(x.status)).length
    NorthstarCounts.activity(nav.querySelector?.('[data-page="activity"]'),audit,data.as_of,
     missing+' missing core records · '+failed+' reported source issues'+(data.postsUnavailable?' · Signals unavailable':'')+
     (Date.now()-Date.parse(data.as_of)>86400000?' · Run older than 24h':''))
    return audit
  }
  function activity(main,data,make,when){
    const events=[...tools,...(data.events||[])].sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
    const live=(data.workerEvents||events).filter(e=>state(e)==='Working')
    const summary=make('div','ns-live')
    summary.setAttribute('role','status')
    summary.append(make('strong','',data.preview?'Saved activity':live.length?live.length+' working now':'No active worker reported'),
      make('span','',data.preview?'Snapshot of recorded events': (data.cloud?'Imported events optional. Sidebar shows desktop only':data.cloudUrl?'Cloud discovery synced '+data.cloudAsOf:'Local records only')+' / refreshes every 30 seconds'))
    main.append(summary)
    if(data.logAsOf)main.append(make('p','jb-meta','Cloud agent log imported '+data.logAsOf+'. Restart the Northstar service for automatic agent log refresh.'))
    if(data.cloudError)main.append(make('p','jb-warning',data.cloudError))
    const controls=make('div','ns-controls')
    const select=make('select')
    select.setAttribute('aria-label','Filter activity by agent')
    select.append(new Option('All agents',''))
    names.forEach((name,i)=>select.append(new Option(String(i).padStart(2,'0')+'  '+name,String(i).padStart(2,'0'))))
    select.value=window.nsMenu.filter||''
    const rows=make('div','ns-timeline')
    function draw(){
      window.nsMenu.filter=select.value
      rows.replaceChildren()
      const timeline=events.filter(e=>!e.imported||imports.checked)
      const list=timeline.filter(e=>!select.value||e.agent===select.value)
      if(data.workerEvents)rows.append(make('p','jb-meta',list.length+' of '+timeline.length+' recorded events'))
      if(!list.length)rows.append(make('p','jb-note','No recorded events for this selection.'))
      for(const e of list){
        const label=state(e)
        const line=make('div','ns-event')
        const detail=make('div')
        const agent=(e.imported?'Imported · ':'')+(e.module||names[Number(e.agent)]||'Agent')
        detail.append(make('strong','',agent),make('p','',e.result||
          (label==='Working'?tasks[Number(e.agent)]:label==='Completed'?'Stage output recorded':label==='Earlier claim'?'Work started. See later events for the outcome.':'Check the run details.')))
        detail.append(make('span','jb-meta',when(e.at)+(e.slot?'  /  Slot '+when(e.slot):'')+(e.attempt?'  /  Attempt '+e.attempt:'')))
        const badge=make('span','ns-badge',label)
        badge.dataset.state=label
        line.append(make('span','ns-number',e.agent),detail,badge)
        rows.append(line)
      }
    }
    select.onchange=draw
    const cloud=make('a','','Open workbook '+String.fromCharCode(8599))
    cloud.href=data.cloudUrl||''
    cloud.target='_blank';cloud.rel='noopener noreferrer'
    const imports=make('input')
    imports.type='checkbox'
    imports.checked=!!window.nsMenu.showImports
    imports.onchange=()=>{window.nsMenu.showImports=imports.checked;draw()}
    controls.append(select)
    if(events.some(e=>e.imported)){
      const label=make('label','','Include imported events ')
      label.append(imports);controls.append(label)
    }
    if(data.cloudUrl)controls.append(cloud)
    if(window.NorthstarPipeline){
      const audit=make('details','ns-audit')
      audit.append(make('summary','','Desktop agents · 16 roles'))
      for(const r of report(data)){
        const view=NorthstarCounts.describe(r,true)
        audit.append(make('p','jb-meta',[r.title,view.label,r.date&&when(r.date),view.trigger,r.detail].filter(Boolean).join(' · ')))
      }
      main.append(audit)
    }
    main.append(controls,rows)
    draw()
  }
  return {eventCount:data=>tools.length+(data.events||[]).filter(e=>!e.imported).length,mark,moved,clear,activity,report,record,filter:''}
})()
