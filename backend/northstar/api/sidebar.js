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
    tools.length=0
    window.nsMenu.filter=''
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
  function record(result){
    const at=new Date().toISOString()
    for(const [label,items] of Object.entries(result)){
      tools.unshift({agent:label.slice(0,2),at,outcome:'Completed',result:'Private session / '+Object.keys(items).join(', ')})
    }
    tools.splice(40)
  }
  function activity(main,data,make,when){
    const events=[...tools,...(data.events||[])].sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
    const live=events.filter(e=>state(e)==='Working')
    const summary=make('div','ns-live')
    summary.setAttribute('role','status')
    summary.append(make('strong','',data.preview?'Saved activity':live.length?live.length+' working now':'No active worker reported'),
      make('span','',data.preview?'Snapshot of recorded events': (data.cloud?'Cloud and local':data.cloudUrl?'Cloud discovery synced '+data.cloudAsOf:'Local records only')+' / refreshes every 30 seconds'))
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
      const list=events.filter(e=>!select.value||e.agent===select.value)
      if(!list.length)rows.append(make('p','jb-note','No recorded events for this selection.'))
      for(const e of list){
        const label=state(e)
        const line=make('div','ns-event')
        const detail=make('div')
        const agent=e.module||names[Number(e.agent)]||'Agent'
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
    controls.append(select)
    if(data.cloudUrl)controls.append(cloud)
    main.append(controls,rows)
    draw()
  }
  return {mark,moved,clear,activity,record,filter:''}
})()
