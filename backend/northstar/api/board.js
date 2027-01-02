/* Northstar v1.0 - same presentation for authenticated runs and private snapshots. */
window.northstarBoard = (() => {
  const root = document.getElementById('jobBoard')
  const preview = window.northstarSnapshot
  const names = {home:'Overview', ready:'Ready to apply', feed:'Job feed', signals:'Hiring signals', saved:'Shortlisted',
    applications:'Applications', outreach:'Outreach', review:'Review queue', activity:'Activity', settings:'Settings'}
  if(!preview)names.networking='Networking Hub'
  let networkJob=null
  let tab='home', data, version=0, timer, query='', filters={}, demo={}, warning=''
  const key='northstar.preview.13.'+preview?.as_of
  if(preview){
    try{demo=JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{}
  }
  function make(tag,cls='',text=''){
    const n=document.createElement(tag)
    n.className=cls
    n.textContent=text
    return n
  }
  function button(label,fn,cls=''){
    const n=make('button',cls,label)
    n.type='button'
    n.onclick=()=>fn(n)
    return n
  }
  function when(value){
    if(!value || !Number.isFinite(Date.parse(value)))return 'Unavailable'
    return new Date(value).toLocaleString('en-IN',{day:'numeric',month:'short',year:'numeric',
      hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})+' IST'
  }
  function go(target){
    if(['activity','signals'].includes(target)&&!preview){open(target);return}
    tab=target
    query=''
    filters={}
    render()
    if(window.nsMenu)window.scrollTo(0,0)
    else root.scrollIntoView({block:'start'})
  }
  function sample(x,stage){
    if(stage)demo[x.identity]=stage
    else delete demo[x.identity]
    try{localStorage.setItem(key,JSON.stringify(demo))}
    catch{warning='Preview changes will last only until this page is closed.'}
    go(stage||'review')
  }
  async function act(btn,x,kind){
    const original=version
    btn.disabled=true
    try{
      const key=profile_key
      if(kind==='dismiss'){askFeedback(x);return}
      if(kind==='save'){
        await request('applications','POST',{profile_key:key,title:x.title.slice(0,350),
          company:(x.company||'').slice(0,160),url:x.url,stage:'Interested',revision:0})
        if(key!==profile_key || original!==version)return
        tab='saved';query='';filters={}
        await load()
        return
      }
      await syncApps()
      if(key!==profile_key || original!==version || root.hidden)return
      if(!appReady)throw Error('Application history unavailable. Refresh before editing.')
      const existing=records.find(r=>r.id===x.identity)||knownApp(x)
      if(kind==='finishHold'||kind==='outreachHold'||kind==='dismissHold'){
        if(!existing||!['On Hold',closedStage].includes(existing.stage))throw Error('This application has changed. Refresh the board.')
        if(kind==='dismissHold')return await dismissHold(existing,key)
        openApp(existing)
        if(kind==='outreachHold')showOutreach()
        return
      }
      if(kind==='close'){
        btn.disabled=false
        await moveToOutreach(btn,existing||x)
      }else openApp(existing||x,kind==='applied'&&!hasApplied(existing||{}))
    }catch(e){
      if(original===version)root.querySelector('.jb-warning').textContent=e.message
    }finally{btn.disabled=false}
  }
  async function career(btn,x=null){
    const ticket=version
    const panel=make('div','jb-card')
    const host=root.querySelector('.jb-body')
    host.querySelector('[data-career]')?.remove()
    panel.setAttribute('data-career','1')
    host.prepend(panel)
    panel.append(button('Close tools',()=>panel.remove()),make('p','jb-meta','Private drafts for review. No submission or message is sent.'))
    const output=make('div')
    const answer=make('textarea'),fixed=make('input'),variable=make('input')
    answer.placeholder='Your practice answer'
    answer.maxLength=8000
    for(const n of [fixed,variable]){n.type='number';n.min='0';n.step='0.01'}
    function control(label,n){
      const wrap=make('label','',label)
      wrap.append(n)
      return wrap
    }
    const controls=make('div')
    panel.append(controls,output)
    async function update(kind=''){
      const key=profile_key
      const payload={identity:x?.identity||'',profile_key:key,answer:answer.value||'',
        fixed:fixed.value?Number(fixed.value):null,variable:Number(variable.value||0),export:kind}
      try{
        const r=await fetch('/api/v1/career-tools',{method:'POST',headers:{'X-Northstar':'1','Content-Type':'application/json'},body:JSON.stringify(payload)})
        if(ticket!==version||key!==profile_key||!panel.isConnected)return
        if(r.status===401){signedOut();return}
        if(!r.ok)throw Error((await r.json()).detail||'Refresh and retry.')
        if(kind){
          const a=make('a')
          a.href=URL.createObjectURL(await r.blob())
          a.download=(x.company+'_'+x.title+'_'+kind).replace(/[^a-z0-9]+/gi,'_')+'.docx'
          a.click()
          setTimeout(()=>URL.revokeObjectURL(a.href),2000)
          return
        }
        const result=await r.json()
        if(ticket!==version||key!==profile_key)return
        window.nsMenu?.record(result,key)
        if(data?.profile_key===key){
          window.nsMenu?.report?.(data)
          window.nsMenu?.mark?.('jobBoard',tab,{activity:window.nsMenu.eventCount?.(data)??0})
        }
        output.replaceChildren()
        controls.replaceChildren()
        if(result['11 Interview Coach']){
          controls.append(control('Practice answer',answer),control('Fixed LPA',fixed),control('Variable LPA',variable),
            button('Review answer and offer',()=>update()))
        }
        for(const [name,items] of Object.entries(result)){
          const d=make('details')
          d.open=true
          d.append(make('summary','',name))
          for(const [title,body] of Object.entries(items)){
            d.append(make('h3','',title))
            if(/^https:\/\/[^\s]+$/.test(body)){
              const link=make('a','','Open source')
              link.href=body;link.rel='noopener noreferrer';link.target='_blank';d.append(link)
            }else d.append(make('p','jb-copy',body))
            if(name==='08 Resume Tailor')d.append(button('Download DOCX',()=>update(title)))
          }
          output.append(d)
        }
        if(result['10 WIN Strategist'])output.append(button('Print WIN slides',()=>{
          root.classList.add('jb-print')
          window.print()
          root.classList.remove('jb-print')
        }))
        for(const d of output.children){
          if(d.tagName==='DETAILS'&&d.firstChild.textContent==='10 WIN Strategist')d.classList.add('jb-win')
        }
      }catch(err){output.replaceChildren(make('p','jb-warning',err.message))}
    }
    panel.scrollIntoView({block:'start'})
    output.append(make('p','','Preparing...'))
    await update()
  }
  async function dismissHold(existing,key){
    if(!confirm('Dismiss '+existing.title+'? It will remain in Applications as Withdrawn. Follow-up reminders will stop.'))return
    const {id,changed,folder,files,folder_error,...body}=existing
    await request('applications','POST',{...body,profile_key:key,stage:'Withdrawn',followup:''})
    if(key===profile_key)await load()
  }
  function holdCard(x){
    const box=make('div','jb-card')
    box.append(make('h3','',[x.title,x.company].filter(Boolean).join(' · ')),
      make('p','jb-meta',x.lane==='outreach'?'Window closed. Use outreach for alternatives. Only apply if it reopens.':'On Hold · Check the listing before submitting.'))
    const actions=make('div','jb-actions')
    for(const [label,kind] of [['Complete application','finishHold'],['Outreach','outreachHold'],['Dismiss','dismissHold']])
      actions.append(button(label,b=>act(b,x,kind),kind==='finishHold'?'jb-primary':''))
    box.append(actions)
    return box
  }
  function entry(x){
    const box=make('div','jb-card')
    const top=make('div','jb-flex')
    const title=make('div','jb-title')
    title.append(make('div','jb-kicker',x.company||'Employer unconfirmed'), make('h3','',x.title||'Untitled role'))
    top.append(title)
    if(x.fit)top.append(make('span','jb-score',x.fit.score==null?'No score':x.fit.score+' / 100'))
    box.append(top,make('div','jb-meta',[x.location,x.source,x.stage,x.applied&&'Applied '+x.applied,
      x.followup&&'Follow-up '+x.followup].filter(Boolean).join('  \u00b7  ')))
    if(x.reason)box.append(make('p',x.lane==='review'?'jb-flag':'',x.reason))
    if(x.fit){
      const d=make('details')
      d.append(make('summary','','Why this score \u00b7 '+x.fit.coverage+'% evidence coverage'))
      d.append(make('p','',x.fit.action+' \u00b7 '+x.fit.confidence+' confidence'))
      for(const q of [...x.fit.specialist_checks,...x.fit.questions])d.append(make('p','jb-flag',q))
      for(const [k,v] of Object.entries(x.fit.dimensions)){
        d.append(make('div','jb-fact',k+'  '+(v.points==null?'Unknown':v.points+'/'+v.weight)+'  \u2014  '+v.reason))
      }
      d.append(make('p','jb-meta','Published '+when(x.published)+' \u00b7 Checked '+when(x.checked)))
      box.append(d)
    }
    const actions=make('div','jb-actions')
    if(/^https:\/\/[^/\s]+/i.test(x.url)){
      const link=make('a','',x.lane==='feed'?'Apply on employer site':x.lane==='signals'?'View source':'View listing')
      if(x.lane==='feed')link.onclick=e=>{if(Date.now()>=(typeof x.expires==='number'?Math.min(x.expires,Date.parse(x.checked)+43200000,Date.parse(x.published)+259200000):Date.parse(x.expires))){e.preventDefault();render()}}
      link.href=x.url; link.target='_blank'; link.rel='noopener noreferrer'
      actions.append(link)
      if(preview){
        if(x.simulated)actions.append(button('Undo preview',()=>sample(x,null)))
        else if(x.lane==='review')actions.append(button('Shortlist in preview',()=>sample(x,'saved')))
      }else{
        const add=(label,kind)=>actions.append(button(label,b=>act(b,x,kind)))
        if(['feed','review'].includes(x.lane))add('Shortlist','save')
        if(x.lane==='feed')add('Prepare application','edit')
        if(['feed','review','saved'].includes(x.lane)){
          add('Already applied','applied')
          add('Expired','close')
        }
        if(['feed','review','signals'].includes(x.lane))add('Not relevant','dismiss')
        if(x.lane==='outreach')add(x.stage?'Open outreach':'Prepare outreach','close')
        if(['saved','applications'].includes(x.lane))add('Open record','edit')
      }
    }
    if(!preview&&!data.local)actions.append(button('Career tools',b=>career(b,x)))
    if(!preview)actions.append(button('Network',()=>{networkJob=x;go('networking')}))
    box.append(actions)
    return box
  }
  function facts(parent,heading,pairs){
    const card=make('div','jb-card')
    card.append(make('h3','',heading))
    for(const [a,b] of pairs){
      const line=make('div','jb-line')
      line.append(make('span','',a),make('strong','',String(b??'Unknown')))
      card.append(line)
    }
    parent.append(card)
  }
  function render(){
    if(!data)return
    const rows=data.rows.map(x=>{
      if(preview && x.lane==='review' && demo[x.identity]==='saved')return {...x,lane:'saved',simulated:true}
      if(x.lane==='feed' && !(Date.parse(x.expires)>Date.now()))
        return {...x,lane:'review',reason:'Verification expired. Recheck before applying.'}
      return x
    })
    const ready=!preview&&data.history_checked&&data.quality?NorthstarCounts.ready(rows.filter(x=>x.lane==='feed').map(x=>({...x,
      place:x.location,score:x.fit?.score,apply:x.url,expires:Date.parse(x.expires)})),Date.now(),85,data.filters?.max_hours):[]
    const held=x=>['On Hold','Window closed','Window closed · Outreach'].includes(x.stage)
    const holds=rows.filter(held)
    const list=k=>k==='ready'?ready:rows.filter(x=>x.lane===k||k==='applications'&&held(x))
    const side=make('div','jb-side')
    side.append(make('div','jb-brand','\u2726  Northstar'),make('div','jb-kicker','Career intelligence   /   v1.0'))
    for(const [id,label] of Object.entries(names)){
      const n=button(label,()=>go(id))
      if(id===tab)n.setAttribute('aria-current','page')
      if(!['home','activity','settings'].includes(id))n.append(make('span','',list(id).length))
      side.append(n)
    }
    const main=make('div','jb-body')
    const head=make('div','jb-flex')
    const heading=make('div')
    heading.append(make('div','jb-kicker',data.local?'Northstar   /   Career intelligence':preview?(data.label||'Private preview'):'Agent 13   /   Job board'),
      make('h1','',names[tab]),make('div','jb-meta',data.local?'Employer feed checks only. Application forms still need confirmation.':'Last board run   '+when(data.as_of)))
    head.append(heading)
    if(!preview)head.append(button('Refresh board',load,'jb-primary'))
    main.append(head)
    const alert=make('div','jb-warning',warning)
    alert.setAttribute('role','status')
    main.append(alert)
    if(data.postsUnavailable)main.append(make('p','jb-warning','LinkedIn post sync unavailable. Open Discovery to retry.'))
    if(preview)main.append(make('p','jb-note','Saved results. Shortlisting here changes only this preview. No application or message is sent.'))
    else if(data.local){if(data.missing.length)main.append(make("p","jb-note","Unavailable sources — "+data.missing.join(", ")))}
    else if(!data.as_of || !data.history_checked)main.append(make('p','jb-note',data.status+' \u00b7 Verified feed unavailable.'))
    if(window.nsMenu){
      root.replaceChildren(main)
      window.nsMenu.report?.(data)
      window.nsMenu.mark('jobBoard',tab,Object.fromEntries(['ready','feed','signals','saved','applications','outreach','review','activity'].map(k=>[k,k==='activity'?window.nsMenu.eventCount?.(data)??0:list(k).length])))
    }else root.replaceChildren(side,main)
    if(!preview&&tab==='networking'){
      clearTimeout(timer)
      head.lastElementChild.onclick=()=>{if(!window.nsNetworkDirty||confirm('Discard contact changes?')){window.nsNetworkDirty=false;load()}}
      const book=data.cloudUrl?.split('/d/')[1]?.split('/')[0]
      NorthstarNetwork.mount(main,{local:true,person:window.nsContactProfile,book,jobs:rows,job:networkJob,key:data.profile_key,edit:true,dirty:v=>window.nsNetworkDirty=v})
      networkJob=null
      return
    }
    if(!preview&&['home','feed','review'].includes(tab)){
      const area=make('div','jb-actions')
      main.append(area)
      const owner=data.profile_key
      request('cloud/inbox').then(inbox=>{
        if(!area.isConnected||inbox.profile_key!==owner||owner!==profile_key||!inbox.book||!/^[-\w]+$/.test(inbox.book))return
        const link=make('a','','All leads in Google Sheets ↗')
        link.href='https://docs.google.com/spreadsheets/d/'+encodeURIComponent(inbox.book)+'/edit#gid=26122602'
        link.target='_blank';link.rel='noopener noreferrer';area.append(link)
      }).catch(()=>{})
    }
    if(!preview&&tab==='home'){
      main.append(make('h2','','Pending applications · '+holds.length))
      if(holds.length)main.append(make('p','jb-meta','On Hold · Included in Applications. Opening a draft does not submit or send anything.'))
      for(const x of holds)main.append(holdCard(x))
    }
    const c=data.counts
    if(!preview && data.as_of && !data.quality)main.append(make('p','jb-note','Quality check pending. Feed on hold.'))
    if(data.quality && tab==='activity'){
      const q=data.quality
      const quality=make('details');quality.append(make('summary','','Quality and feedback'));main.append(quality)
      facts(quality,'Quality check / '+when(q.as_of),Object.entries(q.metrics))
      if(q.failed.length)main.append(make('p','jb-flag','Failed sources: '+q.failed.join(', ')))
      if(q.recurring.length)main.append(make('p','jb-flag','Failed twice in a row: '+q.recurring.join(', ')))
      if(tab==='activity')facts(quality,'Dismissal reasons',Object.entries(q.feedback))
    }
    if(tab==='home'){
      if(data.local){
        const links=make('div','jb-actions')
        links.append(button('Agent activity',()=>go('activity'),'jb-primary'),button('Discovery details',()=>visit('desk')),button('Application tracker',()=>visit('pipeline')))
        main.append(links)
      }else if(!preview)main.append(button('Personal branding',b=>career(b)))
      const metrics=make('div','jb-metrics')
      for(const [id,label] of [['ready','Ready to apply'],['feed','Verified jobs'],['review','Need review'],['saved','Shortlisted'],['applications','Tracked records']]){
        if(data.local&&id==='feed')continue
        const b=button('',()=>go(id))
        b.append(make('strong','',list(id).length),make('span','',label))
        metrics.append(b)
      }
      main.append(metrics)
      if(data.local)main.append(make('p','jb-meta',data.listed+' listed on employer feeds checked within 12 hours. '+data.recent+' also published within 72 hours.'))
      const priority=list('ready').length?'ready':'feed'
      const line=make('div','jb-flex')
      line.append(make('h2','',priority==='ready'?'Ready to apply':'Verified openings'),button('View all \u2192',()=>go(priority)))
      main.append(line)
      if(priority==='feed')main.append(make('p','jb-meta','No openings meet all Ready to apply checks. Fit alone does not confirm an active vacancy.'))
      for(const x of list(priority).slice(0,2))main.append(entry(x))
      if(!data.local)facts(main,'Run health',[['Application history',preview?'Sheet snapshot \u00b7 28 Dec':data.status],
        ['Awaiting verification in backlog',c.backlog],['Outside posting window',c.older],
        ['Below salary floor',c.below_range],['Latest worker event',data.events[0]?data.events[0].agent+' / '+data.events[0].outcome:'Unavailable']])
      main.append(button('Inspect activity',()=>go('activity')))
    }else if(tab==='activity'){
      if(data.local)main.append(make('p','jb-note','Logged entries are grouped by responsibility. Board checks run here. Cloud agent entries come from the workbook.'))
      if(window.nsMenu)window.nsMenu.activity(main,data,make,when)
      else facts(main,'Recent agent events',data.events.length?data.events.map(e=>['Agent '+e.agent+' / '+e.outcome,when(e.at)]):[['No events available','']])
      facts(main,'Screening counts',Object.entries(c).map(([k,v])=>[k.replaceAll('_',' '),v]))
      if(data.coverage.length)facts(main,'Sources and last checks',data.coverage.map(s=>[s.source+' / '+s.status,(s.rows??'?')+' rows \u00b7 '+when(s.checked)]))
    }else if(tab==='settings'){
      const f=data.filters
      if(f)facts(main,'Matching preferences',[['Market',f.country],['Locations',f.locations.join(', ')],
        ['Work modes',f.arrangements.join(', ')],['Employment',f.employment.join(', ')],
        ['Pay range','\u20b9'+f.salary_lpa.minimum+'\u2013'+f.salary_lpa.maximum+' LPA, priority from '+f.salary_lpa.priority],
        ['Freshness',f.preferred_hours+'h preferred, '+f.max_hours+'h maximum'],['Excluded',f.exclude_industries.join(', ')],
        ['Discovery',data.channels.join(', ')]])
      facts(main,'Automation',[['Agent 13 schedule','Runs after matching when a worker is active'],
        ['Cloud schedule','Unverified'],['Apify policy','Free only \u00b7 $5 maximum \u00b7 $4 internal cutoff'],
        ['Apify balance','Unverified \u00b7 this board launches no runs']])
      if(!preview)main.append(button('Edit my profile',()=>visit('editor')),button('Apify settings',()=>visit('extracted')))
    }else{
      const hints={ready:'Verified openings · Fit 85+ · Posted within 72 hours · Employer application route checked within 12 hours. Missing or expired evidence stays out.',feed:'Only verified jobs with a current employer check and a fit score of at least 80.',
        review:'Check the missing evidence before applying. Scores measure fit only.',
        saved:'Shortlisting does not confirm an opening or record an application.',
        signals:'These are hiring or growth signals. No vacancy has been confirmed.',
        outreach:'Closed listings go here for possible follow-up. Nothing is sent automatically.',
        applications:'Latest tracked status per listing, including holds and withdrawals.'}
      main.append(make('p','jb-meta',hints[tab]))
      if(tab==='signals'&&!preview)main.append(button('LinkedIn posts',()=>visit('linkedin')))
      if(data.local&&tab==='feed')main.append(button('Open review queue',()=>go('review')),button('Browse company jobs',()=>visit('vacancies')))
      const all=list(tab)
      const tools=make('div','jb-actions')
      const input=make('input')
      input.type='search';input.placeholder='Search company, role or location';input.value=query
      input.setAttribute('aria-label',input.placeholder)
      tools.append(input)
      const results=make('div')
      function draw(){
        const visible=all.filter(x=>[x.company,x.title,x.location,x.source,x.stage].join(' ').toLowerCase().includes(query.toLowerCase().trim())
          && Object.entries(filters).every(([k,v])=>!v.length||v.includes(x[k])))
        results.replaceChildren(make('p','jb-meta',visible.length+' of '+all.length+' records'))
        for(const x of visible)results.append(tab==='applications'&&held(x)?holdCard(x):entry(x))
        if(!visible.length)results.append(make('p','jb-note',all.length?'No records match these filters.':'No records in this section.'))
      }
      input.oninput=()=>{query=input.value;draw()}
      for(const k of ['stage','source','location']){
        const values=[...new Set(all.map(x=>x[k]).filter(Boolean))]
        if(values.length<2)continue
        const menu=make('details'), label=make('summary','',k)
        menu.append(label)
        const selected=filters[k]??=[]
        for(const val of values){
          const wrap=make('label'),check=make('input')
          check.type='checkbox';check.checked=selected.includes(val)
          check.onchange=()=>{
            if(check.checked)selected.push(val)
            else selected.splice(selected.indexOf(val),1)
            label.textContent=k+(selected.length?' ('+selected.length+')':'')
            draw()
          }
          wrap.append(check,document.createTextNode(val))
          menu.append(wrap)
        }
        tools.append(menu)
      }
      tools.append(button('Reset',()=>go(tab)))
      main.append(tools,results)
      draw()
      if(data.local&&tab==='review')main.append(button('Recheck employer feeds',async b=>{
        b.disabled=true
        try{await request('scan','POST');b.textContent='Scan queued. Refresh board in five minutes.'}
        catch(e){b.disabled=false;alert.textContent=e.message}
      }))
      if(!preview && tab==='review')main.append(button('Manage dismissed roles',()=>visit('dismissed')))
    }
  }
  let cachedLog=null
  function clear(){
    window.nsNetworkDirty=false;networkJob=null
    cachedLog=null
    ++version
    clearTimeout(timer)
    data=null; tab='home'; filters={};query='';warning=''
    root.replaceChildren()
  }
  function assessListing(x,now=Date.now()){
    const checkAge=now-Date.parse(x.verified),age=now-Date.parse(x.published)
    const listed=x.channel==='Company feed'&&x.listed===true&&x.active===true&&checkAge>=0&&checkAge<43200000
    const recent=age>=0&&age<=259200000
    const evidence=[listed?'Listed on employer feed at '+when(x.verified):'Employer listing unconfirmed',
      recent?'Published '+when(x.published):age>259200000?'Older than 72 hours':'Original posting date unconfirmed']
    if(/\b(?:refundable security deposit|registration fee|application fee|send your otp)\b/i.test(x.description||''))evidence.unshift('Potential risk. Review manually')
    return {listed,recent,reason:evidence.join('. ')+'. Confirm the application form before applying.'}
  }
  async function localBoard(){
    const owner=profile_key
    const paths=['applications','opportunities','alerts','leads','apify/leads','analytics/summary']
    const results=await Promise.allSettled(paths.map(path=>request(path)))
    if(!owner||profile_key!==owner)throw Error('Session changed.')
    const missing=[]
    const [history,jobs,alerts,leads,apify,report]=results.map((r,i)=>{
      if(r.status==='rejected'){missing.push(paths[i]);return {}}
      if(r.value.profile_key!==owner)throw Error('Profile changed. Refresh Northstar.')
      return r.value
    })
    if(!Array.isArray(history.items))throw Error('Application history unavailable.')
    const apps=history.items.map(fromStorage)
    const rows=apps.map(x=>({...x,identity:x.id,lane:x.stage===closedStage?'outreach':pending(x)?'saved':'applications'}))
    const feeds=[jobs,alerts,leads,apify].map(x=>x.jobs||x.items||[])
    let listed=0,recent=0,total=0
    for(const x of deskQueue(feeds,apps)){
      if(x.similar||vacancyClosed(x)||x.source==='LinkedIn Posts')continue
      const check=assessListing(x)
      total++
      if(check.listed){listed++;if(check.recent)recent++}
      rows.push({identity:x.url,url:x.url,title:x.title,company:x.company,source:x.source,location:x.location,
        lane:x.source==='LinkedIn Posts'?'signals':'review',
        reason:(Number.isFinite(x.score)?'Fit '+x.score+'/100. ':'')+check.reason})
    }
    const events=(report.tables?.Activity||[]).slice(1).map(([time,name,source,output])=>{
      const id=/^Agent\s+([01]\d)\b/i.exec(name)?.[1]
      const group=/apify|discovery|scan|job alert|company feed/i.test(name)?'04':
        /application|follow.up/i.test(name)?'14':/profile/i.test(name)?'01':/resume/i.test(name)?'08':null
      return {agent:id||group||'--',module:id||group?undefined:'Local activity',
        at:String(time).replace(' ','T')+'+05:30',result:[name,source,output].filter(Boolean).join(' / '),outcome:'Logged'}
    })
    const coverage=(jobs.sources||[]).map(s=>({source:s.company,status:s.error?'Failed':s.checked?'Checked':'Pending',rows:s.count,checked:s.checked}))
    if(!missing.includes('opportunities'))events.unshift({agent:'05',module:'Vacancy Verifier / board check',outcome:'Checked',
      at:new Date().toISOString(),result:total+' screened, '+listed+' listed on a recent employer feed, '+recent+' also published within 72 hours. Application forms unconfirmed.'})
    return {local:true,postInputs:{history,alerts,leads,apify},profile_key:owner,rows,events,coverage,listed,recent,counts:{'Review queue':rows.filter(x=>x.lane==='review').length,
      'Tracked records':apps.length},history_checked:true,status:'Local records',missing}
  }
  async function readBoard(){
    let snapshot
    try{snapshot=await request('board')}
    catch(error){
      if(error.status!==404)throw error
      snapshot=await localBoard()
    }
    if(!snapshot.local&&!snapshot.as_of&&snapshot.profile_key===profile_key){
      const fallback=await localBoard()
      fallback.workerEvents=[...(snapshot.events||[])]
      fallback.events.push(...snapshot.events||[])
      snapshot=fallback
    }
    snapshot.workerEvents=snapshot.local?(snapshot.workerEvents||[]):[...(snapshot.events||[])]
    if(window.postBoard?.signals&&snapshot.profile_key===profile_key ){
      try{
        const posts=await window.postBoard.signals(profile_key,snapshot.postInputs)
        const existing=new Set(snapshot.rows.filter(x=>x.lane!=='signals').map(x=>listingKey(x.url)))
        snapshot.rows=snapshot.rows.filter(x=>x.lane!=='signals'||x.source!=='LinkedIn Posts')
        for(const x of snapshot.rows)existing.add(listingKey(x.url))
        for(const x of posts)if(!existing.has(x.identity))snapshot.rows.push(x)
      }catch{snapshot.postsUnavailable=true}
    }
    delete snapshot.postInputs
    if(tab==='activity'&&snapshot.profile_key===profile_key){
      try{
        const cloud=await request('sheets/activity')
        if(cloud.profile_key===snapshot.profile_key&&cloud.connected){
          snapshot.events.push(...cloud.events.map(e=>({...e,imported:true})))
          snapshot.cloud=true
        }
      }catch{snapshot.cloud=false}
      if(!snapshot.cloud){
        try{
          const inbox=await request('cloud/inbox')
          if(inbox.profile_key!==profile_key||inbox.profile_key!==snapshot.profile_key)throw Error('Session changed')
          if(inbox.book&&/^[\w-]+$/.test(inbox.book)){
            snapshot.cloudUrl='https://docs.google.com/spreadsheets/d/'+inbox.book+'/edit'
            snapshot.cloudAsOf=when(new Date(inbox.updated*1000).toJSON())
            snapshot.cloudError=inbox.error||''
            if(inbox.agentLog)cachedLog={owner:profile_key,book:inbox.book,...inbox.agentLog}
            if(cachedLog?.owner===profile_key&&cachedLog.book===inbox.book){
              snapshot.events.push(...cachedLog.events.map(e=>({...e,imported:true})))
              snapshot.logAsOf=when(cachedLog.at)
            }
            for(const r of (inbox.runs||[]).slice(0,12)){
              snapshot.events.push({agent:'--',imported:true,module:'Cloud discovery',at:r.at,outcome:r.issue?'Partial':'Reported',
                result:r.feeds+' feeds, '+r.emails+' emails checked, '+r.leads+' new leads.'+(r.issue?' '+r.issue:'')})
            }
          }
        }catch{snapshot.cloudError='Cloud discovery unavailable.'}
      }
    }
    return snapshot
  }
  async function load(){
    const ticket=++version
    clearTimeout(timer)
    root.replaceChildren(make('p','','Loading job board...'))
    try{
      const result=preview||await readBoard()
      if(ticket!==version)return
      if(!preview && result.profile_key!==profile_key){signedOut();return}
      data=result
      render()
      const next=Math.min(...data.rows.filter(x=>x.lane==='feed').flatMap(x=>[Date.parse(x.expires),Date.parse(x.checked)+43200000,Date.parse(x.published)+259200000]).filter(t=>t>Date.now()))
      if(tab!=='networking'&&Number.isFinite(next)&&next>Date.now())timer=setTimeout(()=>{if(ticket===version)render()},next-Date.now()+50)
    }catch(e){
      if(ticket===version)root.replaceChildren(make('p','jb-warning','Board unavailable. '+e.message),button('Retry',load),button('Open discovery dashboard',()=>visit('desk')))
    }
  }
  if(preview)load()
  function open(page){
    tab=Object.hasOwn(names,page)?page:'home'
    filters={};query=''
    if(preview)go(tab)
    else load()
  }
  if(!preview&&window.nsMenu){
    let checking=false
    setInterval(async()=>{
      if(checking||tab!=='activity'||root.hidden||document.hidden||!data||document.activeElement?.tagName==='SELECT'&&root.contains(document.activeElement))return
      const ticket=version
      checking=true
      try{
        const update=await readBoard()
        if(ticket===version&&!root.hidden&&tab==='activity'&&update.profile_key===profile_key){
          data=update;render()
        }
      }catch{
        if(ticket===version&&tab==='activity'&&!root.hidden){
          data=null
          root.replaceChildren(make('p','jb-warning','Activity refresh failed. Current status unavailable.'),button('Retry',load),button('Open discovery dashboard',()=>visit('desk')))
        }
      }finally{checking=false}
    },30000)
  }
  return {load,clear,open}
})()
