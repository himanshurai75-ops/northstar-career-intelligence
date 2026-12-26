// Command centre. No outbound social actions.
function deskSource(url){
  if(!URL.canParse(url))return 'Other'
  const host=new URL(url).hostname.replace(/^(www|in)\./,'')
  return ({'linkedin.com':/\/posts\/|\/feed\/update/.test(url)?'LinkedIn Posts':'LinkedIn Jobs',
    'naukri.com':'Naukri','indeed.com':'Indeed','iimjobs.com':'iimjobs'})[host]||'Company / ATS'
}
function roleKey(x){
  const org=normalizeTrait(x.company).replace(/\b(private limited|pvt ltd|limited|ltd|inc|llp)\b/g,'').trim()
  const role=normalizeTrait(x.title).replace(/ with verification$/,'').replace(/\bsr\b/g,'senior').replace(/\bops\b/g,'operations').replace(/\bmgr\b/g,'manager').replace(/\b(of|the)\b/g,' ').split(/\s+/).filter(Boolean).sort().join(' ')
  return org&&role?org+'|'+role:''
}
function deskKey(url){
  const key=listingKey(url)
  if(!URL.canParse(url))return key
  const u=new URL(url)
  if(/^(jobs\.lever\.co|jobs\.ashbyhq\.com|apply\.workable\.com|job-boards\.greenhouse\.io|boards\.greenhouse\.io)$/.test(u.hostname)){
    return u.hostname.replace(/^job-boards\./,'boards.')+u.pathname.replace(/\/(apply|application)\/?$/,'').replace(/\/$/,'')
  }
  return key
}
// Recognise care delivery responsibilities even when job boards append a JD to the title.
function careFit(x,p){
  if(!/\b(ops|operations?|service delivery|patient experience|customer experience|clinic management)\b/.test(signalText((p?.functions||[]).join(' '))))return
  const heading=signalText(x.title).slice(0,100)
  const text=signalText([x.title,x.company,x.industry,x.description,x.evidence].join(' '))
  if(/\b(sales|marketing|hr|it|finance|logistics|warehouse|manufacturing|supply chain|trade|product|pharmacy|clinical trials?|intern|junior|assistant manager|business development|engineering|recruitment)\b/.test(heading))return
  const area=/^(?:are|area|cluster|regional|city|zonal) (?:business )?(?:manager|head|lead)\b/.test(heading)
  if(area&&/\b(?:multi|multiple|network of) clinics? (?:leadership|operations?|management|oversight)\b|\b(?:manage|oversee|lead|run) (?:a )?(?:network of|multiple|\d+) clinics?\b/.test(text))
    return 'Multi-clinic leadership and operations'
  if(/^(?:senior |sr |general |associate )?(?:operations? (?:team )?(?:lead|manager|head|director)|(?:head|director|manager|lead) (?:of )?(?:care |clinical |patient |healthcare |clinic )?operations?)\b/.test(heading)&&
     /\b(health ?care|hospitals?|clinics?|telehealth|telemedicine|digital health|patient care|care management|virtual care|diagnostics?)\b/.test(text))
    return 'Healthcare operations and team leadership'
}
function applyCareFit(x,p){
  if(!x.dimensions?.Function||!x.dimensions.Role||x.source==='LinkedIn Posts')return
  const reason=careFit(x,p)
  if(!reason)return
  const d=x.dimensions={...x.dimensions}
  for(const [name,fraction] of [['Function',1],['Role',.75]]){
    if(d[name].fraction!=null&&d[name].fraction<fraction)
      d[name]={...d[name],fraction,reason:name==='Role'?'Related leadership role. Confirm seniority.':reason}
  }
  const values=Object.values(d)
  if(x.coverage>0&&values.every(f=>Number.isFinite(f.weight)))
    x.score=Math.round(100*values.reduce((n,f)=>n+f.weight*(f.fraction??0),0)/x.coverage)
}
function copilotFeeds(feeds,checks,p){
  const jobs=new Map()
  for(const rows of feeds)for(const r of rows){
    const k=listingKey(r.url)
    if(!k.startsWith('job:')||!/^https:\/\/(?:(?:www|in)\.)?linkedin\.com\/jobs\/view\//i.test(r.url))continue
    const prev=jobs.get(k)||{}
    const x={...prev,...r}
    for(const f of ['company','location','industry','published','description','posted'])x[f]=r[f]||prev[f]
    if(prev.company&&!r.company)x.title=prev.title
    x.easy=prev.easy===false||r.easyApply===false||r.isEasyApply===false?false:
      prev.easy||r.easyApply===true||r.isEasyApply===true||r.applyType==='EASY_APPLY'||undefined
    x.closed=prev.closed||vacancyClosed(r)||r.active===false||r.stage==='Archived'||r.isExpired===true
    jobs.set(k,x)
  }
  for(const [k,x] of jobs){
    if(x.easy!==false)Object.assign(x,checks.get(k)||{})
    x.copilot=true
    if(x.easy===false)x.confirmed=false
    x.extractedJD=x.description||''
    const body=signalText([x.title,x.company,x.industry,x.description].join(' '))
    const sector=Object.keys(sectors).find(s=>sectors[s].test(body))
    x.industry=x.industry||sector||''
    if(!x.dimensions||checks.has(k)){
      const match=(list,t)=>[...new Set((list||[]).filter(v=>v&&(' '+t+' ').includes(' '+signalText(v)+' ')))]
      const title=signalText(x.title),loc=signalText(x.location)
      const skills=match(p.skills,body),places=match(p.locations,loc)
      const pay=(x.description||'').match(/\b(\d+(?:\.\d+)?)\s*(?:(?:-|–|to)\s*(\d+(?:\.\d+)?))?\s*(?:lpa|lakhs? per annum)\b/i)
      const exp=(x.description||'').match(/\b(\d{1,2})\s*(?:(?:-|–|to)\s*(\d{1,2}))?\s*\+?\s*(?:years|yrs)\b/i)
      const d={}
      function add(key,weight,fraction,reason){d[key]={weight,fraction,reason:reason||'Unconfirmed'}}
      const role=match(p.roles,title),fn=match(p.functions,title)
      add('Role',20,role.length?1:leadershipMatch(x) ? .75 : 0,role.join(', ')||'Review seniority')
      add('Function',20,fn.length?1:0,fn.join(', ')||'Check primary function')
      add('Industry',15,sector?Number(picks('sector').includes(sector)):null,sector)
      add('Location',10,loc?Number(!!places.length):null,places.join(', ')||x.location)
      add('Skills',10,p.skills?.length&&x.description?Math.min(1,skills.length/Math.min(3,p.skills.length)):null,skills.join(', '))
      add('Experience',15,exp&&p.years?Number(+p.years>=+exp[1]&&(!exp[2]||+p.years<=+exp[2])):null,exp?.[0])
      add('Pay',10,pay?Number(+pay[1]<=(p.max_lpa||40)&&+(pay[2]||pay[1])>=(p.min_lpa||20)):null,pay?.[0])
      x.dimensions=d
      x.coverage=Object.values(d).reduce((n,f)=>n+(f.fraction==null?0:f.weight),0)
      x.score=x.coverage?Math.round(100*Object.values(d).reduce((n,f)=>n+f.weight*f.fraction,0)/x.coverage):null
    }
    if(!x.published)x.posted=''
    const sinceCheck=Date.now()-Date.parse(x.verified||x.captured)
    x.active=x.closed?false:((x.confirmed===true||x.active===true)&&sinceCheck>=0&&sinceCheck<86400000)?true:undefined
  }
  return feeds.map(rows=>rows.map(r=>jobs.get(listingKey(r.url))||r))
}
function copilotReason(x,min){
  if(!x.copilot)return 'LinkedIn jobs only'
  if(x.closed||/no longer accepting|applications closed|position filled/i.test(x.extractedJD||''))return 'Closed listing'
  if(!x.easy)return x.easy===false?'External application':'Confirm Easy Apply'
  if(!x.active)return 'Verify vacancy is open'
  if(!x.fresh||Date.now()-Date.parse(x.published||x.posted)>72*3600000)return 'Verify posting date'
  if((x.extractedJD||'').trim().length<350)return 'Full job description needed'
  if(x.dimensions.Pay?.fraction==null&&currentProfile.include_undisclosed===false)return 'Pay undisclosed'
  return readiness(x,min)
}
function readiness(x,min=90){
  if(x.similar)return 'Possible duplicate'
  if(!x.company?.trim()||!x.title?.trim())return 'Company or title missing'
  if(!recentVacancy(x)||!x.fresh||x.source==='LinkedIn Posts')return 'Needs a recent listed vacancy'
  const d=x.dimensions||{}
  if(!(x.score>=min&&x.coverage>=80))return 'Requires '+min+'% fit and 80% evidence'
  for(const k of ['Function','Location','Industry','Role','Skills']){
    if(!(d[k]?.fraction>=(k==='Skills'?0.66:x.copilot&&k==='Role' ? .75 : 1)))return 'Check '+k.toLowerCase()
  }
  for(const k of ['Experience','Pay'])if(d[k]?.fraction!=null&&d[k].fraction<1)return 'Check '+k.toLowerCase()
  if(!/\b(india|lucknow|noida|delhi|gurugram|gurgaon|bengaluru|bangalore|hyderabad|mumbai|thane|chennai|pune|kolkata|ahmedabad|mohali|chandigarh)\b/.test(signalText(x.location))||/\b(usa|us only|united states|canada|uk only|united kingdom|dubai|singapore)\b/.test(signalText(x.location)))return 'Confirm India location'
  if(!leadershipMatch(x)||!x.priority)return 'Review fit or feedback'
  return ''
}
function deskQueue(feeds,tracked){
  const used=new Set(),blocked=new Set(),groups=new Map(),out=[]
  const links=x=>[x.url,x.apply].filter(Boolean).map(deskKey)
  const fingerprint=roleKey
  for(const x of tracked){
    links(x).forEach(k=>used.add(k))
    if(fingerprint(x))groups.set(fingerprint(x),x)
  }
  for(const rows of feeds)for(const x of rows){
    if(x.active===false||x.stage==='Archived'||dismissKeys.has(listingKey(x.url)))links(x).forEach(k=>blocked.add(k))
  }
  for(const [i,rows] of feeds.entries())for(const row of rows){
    if(!/^https:\/\/[^/]+/i.test(row.url)||!URL.canParse(row.url)||row.stage==='Archived')continue
    const keys=links(row)
    if(keys.some(k=>used.has(k)||blocked.has(k)||dismissKeys.has(k)))continue
    const {id,...data}=row
    const source=deskSource(row.url)
    const x=classifyRow({...data,source,title:row.title||row.evidence?.slice(0,160)||'',channel:['Company feed','Alert','Hiring signal','Apify'][i]})
    applyCareFit(x,currentProfile)
    if(!x.title||x.reason||!inScope(x)||/\b(accounting|ad sales|seo|software engineering|fleet operations|brand partnerships|digital marketing|head of marketing|ai coe)\b/.test(signalText(x.title)))continue
    const heading=signalText(x.title).slice(0,100)
    if(el('roleScope').checked&&/\b((hr|human resources) ops|supply chain (lead|manager|head|director)|(head|manager|director|lead) (of )?supply chain)\b/.test(heading))continue
    keys.forEach(k=>used.add(k))
    x.similar=groups.get(fingerprint(x))
    if(x.similar&&!x.similar.id){
      x.similar.priority=false
      x.similar.similar={url:x.url,source:x.source}
    }
    if(fingerprint(x)&&!x.similar)groups.set(fingerprint(x),x)
    const hours=(Date.now()-Date.parse(x.published||x.posted))/3600000
    x.fresh=hours>=0&&hours<=72
    x.priority=x.fresh&&x.active&&highMatch(x)&&!lowered(x)&&!x.similar
    out.push(x)
  }
  return out.sort((a,b)=>preferenceOrder(a,b)||Number(b.priority)-Number(a.priority)||Number(b.fresh)-Number(a.fresh)||(b.score||0)-(a.score||0))
}
const desk=(()=>{
  const rows=el('nsRows'),query=el('nsQuery'),stats=el('nsStats'),tools=el('nsTools'),chips=el('nsChips'),state=el('nsState')
  let seq=0,mode='Review',filter='',limit=15,sets={},feeds=[],tables={}
  let assistant='Discovery only',drafts=new Map(),failures=new Map(),busy=new Set(),incomplete=false
  const modes=['Discovery only','Application ready','Review and apply','Application Copilot']
  const checks=new Map()
  let min=85
  const pilot=()=>assistant===modes[3]
  function reasonFor(x){
    const target=typeof linkedinTarget==='function'&&linkedinTarget(x.url)
    const review=target&&listingReviewState(target)
    if(review&&review.status!=='Open')return 'LinkedIn check - '+review.status
    return pilot()?copilotReason(x,min):readiness(x)
  }
  function verifyCard(x,box){
    const reason=reasonFor(x)
    box.append(node('strong',reason||'Eligible for preparation'))
    if(x.closed||x.easy===false)return
    const details=node('details','')
    details.append(node('summary','Confirm Easy Apply and JD for Copilot'))
    const fields={}
    for(const [k,label,value] of [['title','Job title',x.title],['company','Employer',x.company],['location','Location including country',x.location],['published','Posted on (local time)',x.published||x.posted],['description','Full job description',x.extractedJD]]){
      const wrap=node('label',label),input=node(k==='description'?'textarea':'input','')
      if(k==='published'){
        input.type='datetime-local'
        const dt=new Date(value||'')
        if(Number.isFinite(+dt))input.value=new Date(+dt-dt.getTimezoneOffset()*60000).toISOString().slice(0,16)
      }else input.value=value||''
      fields[k]=input
      wrap.append(input);details.append(wrap)
    }
    const msg=node('p','')
    details.append(node('p','Check the original listing first. Confirmation lasts up to 24 hours, ending on sign-out or page reload.'),action('I verified this job is open and offers Easy Apply',()=>{
      const info=Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f.value.trim()]))
      const age=Date.now()-Date.parse(info.published)
      if(!Object.values(info).every(Boolean)||!(age>=0&&age<=72*3600000)||info.description.length<350){
        msg.textContent='Complete every field, use a posting time within 72 hours and include at least 350 characters of the JD.';return
      }
      checks.set(listingKey(x.url),{...info,verified:new Date().toISOString(),confirmed:true,easy:true})
      return load()
    }),msg)
    box.append(details)
    if(reason)return
    const answers=node('details','')
    answers.append(node('summary','Screening answers to review'))
    for(const [k,label] of [['years','total work experience'],['leadership','leadership experience']]){
      const v=currentProfile[k]
      if(v!=null&&v!=='')answers.append(node('p','I have '+v+' years of '+label+'.'))
    }
    answers.append(node('p',x.dimensions.Pay?.fraction==null?'Salary undisclosed. Confirm compensation.':'Check salary against the original listing.'),node('p','Confirm availability, expected CTC and role-specific experience before submitting.'))
    box.append(answers)
  }
  function resetDrafts(){drafts.clear();failures.clear();busy.clear()}
  function clear(){
    checks.clear();min=85;assistant=modes[0];resetDrafts()
    seq++;sets={};tables={};feeds=[];filter='';mode='Review';query.value=''
    el('desk').hidden=true
    for(const n of [el('nsEvidence'),el("nsSnapshot"),rows,stats,tools,chips,el("nsFocus"),state,el('nsHeading')])n.replaceChildren()
  }
  function tab(label,fn,on){
    const b=action(label,fn);b.setAttribute('aria-pressed',String(on));return b
  }
  function table(data){
    const t=node('table',''),wrap=node('div','')
    wrap.className='nsScroll'
    for(const [i,r] of data.entries()){
      const tr=node('tr','')
      for(const v of r)tr.append(node(i?'td':'th',v))
      t.append(tr)
    }
    wrap.append(t);return wrap
  }
  async function toggle(b,source,paused){
    const key=profile_key
    b.disabled=true
    try{
      await request('apify/source','PUT',{profile_key:key,source,paused})
      if(key===profile_key)await load()
    }catch(e){if(key===profile_key){state.textContent=e.message;b.disabled=false}}
  }
  function assistantPanel(){
    const box=node('div','');box.className='nsAssistant'
    box.append(node('strong','Apply Assistant'))
    const desc=['Review matches and prepare individual applications manually.',
      'On refresh, draft all eligible applications locally. Review and save each draft before leaving this view.',
      'Choose an eligible vacancy to draft and review. Submit on the original site yourself.', 'Review LinkedIn vacancies and verify missing details. Eligible jobs get a résumé and cover letter draft. Submit on LinkedIn yourself.']
    for(const [i,label] of modes.entries()){
      box.append(tab(label,()=>{
        if(assistant===label)return
        assistant=label;mode=pilot()?"Easy Apply review":"Review";filter="";query.value=""
        try{localStorage.setItem('northstar.assist.'+profile_key,label)}catch{}
        load()
      },label===assistant))
    }
    box.append(node('p',desc[modes.indexOf(assistant)]))
    if(pilot()){
      const label=node('label','Minimum match (%)'),input=node('input','')
      input.type='number';input.min=80;input.max=100;input.value=min
      label.append(input)
      box.append(label,action('Update threshold',()=>{
        if(!Number.isInteger(+input.value)||+input.value<80||+input.value>100){input.value=min;return}
        min=+input.value
        try{localStorage.setItem('northstar.minimum.'+profile_key,String(min))}catch{}
        load()
      }))
      box.append(node('p','India · 72 hours · 80% evidence minimum. Review pay when undisclosed. Use Ready to Apply to review drafts.'))
    }
    if(assistant!==modes[0]){
      const eligible=sets.Review.filter(x=>!reasonFor(x))
      box.append(node('p',incomplete?'Preparation paused until all feeds load.':
        eligible.length+' eligible / '+drafts.size+' drafted / '+busy.size+' preparing / '+failures.size+' need review. Requires a recent India listing, ' + (pilot()?min:90) + '% fit, 80% evidence and no duplicate flags.'))
      box.append(node('p','Drafts reset on refresh or mode change. No messages, comments or applications are sent.'))
    }
    return box
  }
  function reviewDraft(x){
    const d=drafts.get(x.url)
    if(!d||knownApp(x)||reasonFor(x))return
    openApp({postDraft:true,url:x.url,title:x.title,company:x.company,jd:d.jd,resume:d.resume,letter:d.letter,message:d.message,template:'ATS',stage:'To Apply'})
    if(el('studio').hidden)return
    changedApp=true
    el('basis').textContent='Review the job description, resume and letter before saving. Confirm screening answers against your profile: '+[currentProfile.years&&currentProfile.years+' years of experience',currentProfile.leadership&&currentProfile.leadership+' years in leadership'].filter(Boolean).join(', ')+'. Confirm salary and availability yourself.'
  }
  async function prepare(x,ticket,open=false){
    if(ticket!==seq||incomplete||assistant===modes[0]||reasonFor(x)||busy.has(x.url)||el('desk').hidden)return
    const key=profile_key
    busy.add(x.url);failures.delete(x.url)
    const update=()=>{if(!el('desk').hidden){reports();draw()}}
    update()
    try{
      const data=await request('applications/prepare','POST',{profile_key:key,title:x.title,company:x.company,url:x.url,jd:x.extractedJD||'',template:'ATS',stage:'To Apply'})
      if(ticket!==seq||key!==profile_key)return
      if(!data.jd||data.jd.trim().length<350||!data.resume||!data.letter||/\b(applications closed|position filled|no longer accepting)\b/i.test(data.jd))throw Error('Verify the full job description and vacancy status.')
      drafts.set(x.url,data)
    }catch(e){if(ticket===seq&&key===profile_key)failures.set(x.url,e.message)}
    finally{if(ticket===seq&&key===profile_key){busy.delete(x.url);update()}}
    if(open&&ticket===seq&&!el('desk').hidden)reviewDraft(x)
  }
  function reports(){
    tools.replaceChildren()
    tools.append(assistantPanel())
    if(!tables.Source)return
    const panel=node('details','')
    panel.append(node('summary','Source performance & search schedules'))
    panel.append(node('p','Application history by listing source. Interview and offer rates use applications as the denominator.'),table(tables.Source))
    panel.append(node('h3','Scheduled Apify searches · IST'),node('p','Pausing affects future searches only. Existing results, incoming alerts and company feeds remain available. Resuming uses the existing connection and budget.'))
    for(const r of (tables.Schedule||[]).slice(1)){
      const name=r[0]
      const box=node('div','');box.className='nsFeed'
      box.append(node('strong',name),node('span',[r[4],r[3]&&'Last start '+r[3],r[4]!=='Disconnected'&&r[6]!=='Paused'&&'Next slot '+r[6]].filter(Boolean).join(' · ')))
      const paused=r[6]==='Paused'
      const real=({'Naukri':'India feed','LinkedIn posts':'Hiring posts'})[name]||name
      box.append(action(paused?'Resume':'Pause',e=>toggle(e.currentTarget,real,!paused)))
      panel.append(box)
    }
    panel.append(action('Open analytics',()=>visit('analytics')),action('Manage connections',()=>visit('alerts')))
    const history=node('details','')
    history.append(node('summary','Recent activity · IST'),table((tables.Activity||[]).slice(0,21)))
    tools.append(panel,history)
  }
  function draw(){
    if(pilot()&&sets.Review){
      sets['Easy Apply review']=sets.Review.filter(x=>x.copilot&&!x.closed&&x.easy!==false)
      sets['Ready to Apply']=sets['Easy Apply review'].filter(x=>drafts.has(x.url)&&!reasonFor(x))
    }
    stats.replaceChildren();chips.replaceChildren();rows.replaceChildren()
    for(const [k,v] of Object.entries(sets)){
      const b=tab('',()=>{mode=k;filter='';limit=15;query.value='';draw()},k===mode)
      b.append(node('strong',v.length),node('span',k));stats.append(b)
    }
    const list=sets[mode]||[]
    const sources=[...new Set(list.map(x=>x.source))].sort()
    if(!sources.includes(filter))filter=''
    for(const s of ['',...sources])chips.append(tab(s||'All sources',()=>{filter=s;limit=15;draw()},s===filter))
    const matches=list.filter(x=>(!filter||x.source===filter)&&[x.title,x.company,x.source,x.location,x.stage,x.contact].join(' ').toLowerCase().includes(query.value.trim().toLowerCase()))
    el('nsHeading').textContent=mode+' · '+matches.length
    if(!matches.length)rows.append(node('p','No matching records. Check your filters or open Job alerts and Company jobs for source details.'))
    for(const x of matches.slice(0,limit)){
      const box=node('article','')
      const tag=x.id?x.stage:x.priority?'Priority':x.active?'Listed':'Verify listing'
      box.append(node('small',[x.source,x.channel,tag].filter(Boolean).join('  /  ')),node('h3',x.title))
      box.append(node('p',[x.company,x.location,x.applied&&'Applied '+x.applied,x.followup&&'Follow-up '+x.followup,x.fresh&&'Published within 72 hours',x.contact].filter(Boolean).join(' · ')))
      box.append(external('Open original',x.url))
      if(x.dimensions){
        const d=node('details','')
        d.append(node('summary',(x.score??'—')+'% match · '+x.coverage+'% evidence coverage'))
        for(const [name,f] of Object.entries(x.dimensions))d.append(node('p',name+' — '+f.reason))
        box.append(d)
      }
      if(x.similar)box.append(node('p','Possible duplicate · '+(x.similar.stage||x.similar.source)+' '),external('Compare listing',x.similar.url))
      if(!x.id&&assistant!==modes[0]){
        const reason=reasonFor(x)
        if(pilot()&&x.copilot)verifyCard(x,box)
        if(reason){if(!pilot())box.append(node('p','Manual review: '+reason))}
        else if(!incomplete){
          if(drafts.has(x.url))box.append(action('Review prepared documents',()=>reviewDraft(x)))
          else if(busy.has(x.url))box.append(node('p','Preparing documents...'))
          else{
            if(failures.has(x.url))box.append(node('p',failures.get(x.url)))
            box.append(action('Draft and review',()=>prepare(x,seq,true)))
          }
        }
      }
      if(!x.id&&x.source!=='LinkedIn Posts'){
        x.jdPanel=node('details','')
        showDescription(x)
        box.append(x.jdPanel)
      }
      if(x.id){
        if(x.stage!==closedStage)box.append(careerflowButton(()=>x))
        box.append(careerflowButton(()=>x,true))
      }
      if(x.id)box.append(action('Update record',()=>openApp(records.find(a=>a.id===x.id)||x)))
      else if(x.similar&&x.similar.id)box.append(action('Review existing application',()=>openApp(x.similar)),action('Different vacancy',()=>openApp(x)))
      else controls(box,x)
      rows.append(box)
    }
    if(matches.length>limit)rows.append(action('Show more',()=>{limit+=15;draw()}))
  }
  function showDescription(x){
    if(!x.jdPanel)return
    const label=x.extractedJD?'View JD ('+x.extractedJD.length.toLocaleString()+' characters)':x.jdChecked?'JD unavailable. Check the original listing.':'Checking job description...'
    x.jdPanel.replaceChildren(node('summary',label))
    if(x.extractedJD)x.jdPanel.append(node('p',x.extractedJD))
  }
  function showEvidence(data,now=Date.now()){
    const host=el('nsEvidence'),cloud=data[5]||{},local=data[4]?.tables||{}
    const today=new Date(now+19800000).toISOString().slice(0,10)
    const runs=(cloud.runs||[]).filter(r=>r.at.startsWith(today))
    const slots=(local.Schedule||[]).slice(1).filter(r=>r[8]===today)
    const activity=local.Activity?.slice(1)||[]
    const lines=[['Source','Due IST','Started','Finished','Status','Output','Notes']]
    for(const r of slots){
      const event=activity.find(x=>x[0]===today+' '+r[3]&&x[1]==='Apify run'&&(x[2]===r[0]||r[0]==='Naukri'&&x[2]==='India Jobs Feed'))
      const seconds=event?.[3].match(/\((\d+)s\)$/)?.[1]
      const finish=r[9]||(seconds?new Date(Date.parse(today+'T'+r[3]+'Z')+Number(seconds)*1000).toISOString().slice(11,19)+' ≈':'')
      const state=r[4]==='Completed'&&!finish&&!event?.[3].includes('Completed')?'Unconfirmed':r[4]
      lines.push([r[0],r[2]||'—',r[3]||'—',finish||'—',state,typeof r[5]==='number'?r[5]+' results':'—',r[7]||''])
    }
    const fallback=!cloud.runs
    if(!fallback)for(const h of [7,12,17,22]){
      const when=String(h).padStart(2,'0')+':00'
      const due=Date.parse(today+'T'+when+':00+05:30')
      const r=runs.find(x=>Math.abs(Date.parse(x.at)-due)<=30*60000)
      lines.push(['Gmail + employers',when,r?r.at.slice(11,16):'—','—',r?(r.issue?'Issues':'Completed'):now<due?'Upcoming':now<due+1800000?'Awaiting log':'Unconfirmed',r?r.emails+' emails':'—',r?(r.issue||r.feeds+' feeds OK'):''])
    }
    const done=lines.slice(1).filter(r=>r[4]==='Completed').length
    const due=lines.slice(1).filter(r=>r[1]!=='—'&&r[4]!=='Upcoming').length
    host.replaceChildren(node('h2','Scheduled scans · '+today+' IST'))
    host.append(node('p',slots.length?done+' completed · '+due+' slots due'+(fallback?' · Apify only':''):'Apify schedule unavailable for today.'))
    if(lines.length>1)host.append(table(lines))
    if(lines.some(r=>String(r[3]).includes('≈')))host.append(node('p','≈ Finish estimated from recorded duration.'))
    const alert=data[1]
    if(alert?.configured)host.append(node('p','Google Alerts RSS · '+(alert.status||'Awaiting first check')))
    const sync=node('p','');sync.id='nsSyncStatus'
    if(typeof document!=='undefined')sync.textContent=el('sheetStatus')?.textContent||'Checking Google Sheets…'
    host.append(sync)
    const imported=(alert?.items||[]).filter(x=>x.note?.startsWith('Gmail | ')).map(x=>{
      const parts=x.note.split(' | ')
      return {...x,found:parts[2].replace(' ','T')+':00+05:30',tab:parts[1],mail:true}
    })
    const mail=(cloud.items||imported).filter(x=>x.mail)
    const todayMail=mail.filter(x=>x.found.startsWith(today))
    host.append(action('Gmail discovery and JD scores',()=>visit('alerts')))
    host.append(node('h3','Cloud shortlist / Gmail · '+(runs.length?runs.reduce((sum,r)=>sum+r.emails,0)+' emails checked · ':'')+todayMail.length+' links found today in available records'))
    if(fallback||cloud.error)host.append(node('p',cloud.error||'Imported snapshot only. Restart Northstar to enable automatic cloud reads.'))
    if(cloud.runs?.length)host.append(node('p','Last cloud run '+cloud.runs[0].at.slice(0,16).replace('T',' ')+' IST · '+runs.reduce((n,r)=>n+r.leads,0)+' new priority leads today across all cloud sources.'))
    if(cloud.bounded?.length||cloud.skipped)host.append(node('p','Partial history · '+(cloud.skipped||0)+' invalid records · '+(cloud.bounded||[]).join(', ')))
    const reasons=new Map()
    for(const r of runs)for(const [k,v] of Object.entries(r.screen||{}))reasons.set(k,(reasons.get(k)||0)+v)
    if(reasons.size)host.append(node('p','Screening today · '+[...reasons].map(([k,v])=>k+' '+v).join(' · ')))
    const details=node('details','')
    const used=new Set((appReady?records:[]).map(x=>deskKey(x.url)))
    const queue=mail.filter(x=>{
      if(!URL.canParse(x.url)||!x.url.startsWith('https://')||!Number.isFinite(Date.parse(x.found))||now-Date.parse(x.found)>72*3600000||Date.parse(x.found)>now)return false
      const key=deskKey(x.url)
      if(used.has(key)||dismissKeys.has(listingKey(x.url))||typeof suppressed==='function'&&suppressed(x))return false
      used.add(key);return true
    }).sort((a,b)=>b.found.localeCompare(a.found))
    details.append(node('summary','Review cloud shortlist links · '+queue.length+' in the last 72 hours'),node('p','Before industry filters. Verify location, sector, original posting date and vacancy status. Tracked and dismissed links are excluded.'))
    if(!appReady)details.append(node('p','Application history unavailable. Check for earlier applications before proceeding.'))
    for(const x of queue){
      const box=node('article','')
      box.append(node('strong',x.title),node('p',[x.source,x.found.slice(0,16).replace('T',' ')+' IST',(x.review_note||x.note||'').split(' | ').at(-1)].join(' · ')),external('Verify listing',x.url))
      if(appReady)controls(box,x)
      details.append(box)
    }
    host.append(details,action('View analytics',()=>visit('analytics')))
    if(cloud.book&&/^[\w-]+$/.test(cloud.book))host.append(external('Northstar · leads and runs','https://docs.google.com/spreadsheets/d/'+cloud.book+'/edit'))
  }
  function showDiscovery(data,missing,now=Date.now()){
    const host=el('nsSnapshot'),cards=node('div','')
    const day=t=>new Date(t+19800000).toISOString().slice(0,10)
    const today=day(now),yesterday=day(now-86400000)
    const monday=day(now-((new Date(today).getUTCDay()+6)%7)*86400000)
    const date=iso=>new Date(iso+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
    const links=new Map()
    const unknown=new Set()
    for(const [i,feed] of data.slice(0,4).entries()){
      for(const row of feed.jobs||feed.items||[]){
        const key=deskKey(row.url||'')
        if(!key)continue
        const time=Date.parse([row.first_seen,row.received,row.first_seen_at,row.captured][i])
        if(!Number.isFinite(time)||time>now){unknown.add(key);continue}
        const source=deskSource(row.url)
        const isPost=source==='LinkedIn Posts'||/post/i.test(row.kind||'')
        const type=isPost?(source.startsWith('LinkedIn')?'posts':'otherPosts'):i===0?'company':i===3||row.via_apify?'apify':i===1?'alerts':'leads'
        const prior=links.get(key)
        const entry=prior||{time,type,high:false,scored:false}
        if(time<entry.time){entry.time=time;entry.type=type}
        if(row.score!=null&&row.score!==''){entry.scored=true;entry.high ||= Number(row.score)>=80}
        links.set(key,entry)
      }
    }
    const undated=[...unknown].filter(k=>!links.has(k)).length
    const labels=[['total','Unique discoveries'],['company','Company / ATS jobs'],['alerts','Job alerts'],['apify','Apify jobs'],['leads','Saved job leads'],['posts','LinkedIn posts'],['otherPosts','Other posts'],['high','Matches at 80%+']]
    const periods=[['Today’s discovery',today,today],['Yesterday’s results',yesterday,yesterday],['This week so far',monday,today]]
    const counts=periods.map(([,start,end])=>{
      const d={total:0,company:0,alerts:0,apify:0,leads:0,posts:0,otherPosts:0,high:0,scored:0}
      for(const x of links.values()){
        const when=day(x.time)
        if(when<start||when>end)continue
        d.total++;d[x.type]++;if(x.scored)d.scored++;if(x.high)d.high++
      }
      return d
    })
    for(const [i,[title,start,end]] of periods.entries()){
      const card=node('article',''),metrics=node('dl',''),d=counts[i]
      card.append(node('small',(i===2?date(start)+' – ':'')+date(end)+' IST'),node('h2',title))
      for(const [field,label] of labels){
        if(['leads','otherPosts'].includes(field)&&!counts.some(c=>c[field]))continue
        const row=node('div','')
        const value=field==='high'?(d.scored?d.high+' / '+d.scored:'—'):d[field]
        row.append(node('dt',label),node('dd',value))
        metrics.append(row)
      }
      if(data[5]?.runs){
        const group=data[5].runs.filter(x=>x.at.slice(0,10)>=start&&x.at.slice(0,10)<=end)
        const row=node('div','')
        row.append(node('dt','Gmail emails checked'),node('dd',group.length?group.reduce((n,r)=>n+r.emails,0):'—'))
        metrics.append(row)
      }
      card.append(metrics)
      cards.append(card)
    }
    const unavailable=missing.filter(x=>x!=='analytics/summary')
    if(unavailable.length===4){host.replaceChildren(node('p','Discovery feeds unavailable. Refresh records to retry.'));return}
    const note=(unavailable.length?'Partial results. Missing '+unavailable.join(', ')+'. ':'')+
      'All feeds before filters. Each link counts once at its earliest saved discovery, receipt or capture date. Matches show high scores out of scored listings. Week starts Monday.'+
      (undated?' Excluded '+undated+' records without a valid discovery time.':'')
    host.replaceChildren(cards,node('p',note))
  }
  async function load(){
    const ticket=++seq,key=profile_key
    resetDrafts()
    try{
      const saved=localStorage.getItem('northstar.assist.'+key)
      if(modes.includes(saved))assistant=saved
      if(!pilot()&&['Easy Apply review','Ready to Apply'].includes(mode))mode='Review'
      const n=Number(localStorage.getItem('northstar.minimum.'+key))
      if(Number.isInteger(n)&&n>=80&&n<=100)min=n
      if(pilot()&&mode==='Review'&&!sets.Review)mode='Easy Apply review'
    }catch{}
    el('nsEvidence').replaceChildren()
    el('nsSnapshot').replaceChildren(node('p','Loading discovery results…'))
    el('nsFocus').replaceChildren()
    state.textContent='Checking your saved records and discovery feeds…'
    rows.replaceChildren();stats.replaceChildren();tools.replaceChildren();chips.replaceChildren();sets={}
    const paths=['opportunities','alerts','leads','apify/leads','analytics/summary','cloud/inbox']
    const [results]=await Promise.all([Promise.allSettled(paths.map(p=>request(p))),syncApps()])
    if(ticket!==seq||!key||profile_key!==key||el('desk').hidden)return

    const missing=[]
    const data=results.map((r,i)=>{
      if(r.value?.profile_key===key)return r.value
      if(i!==5)missing.push(paths[i]);return {}
    })
    showDiscovery(data,missing)
    if(data[4]?.tables?.Schedule?.[0]?.length===9){
      el('nsEvidence').replaceChildren(node('p','Checking scheduled scans against the full activity log...'))
      request('analytics').then(full=>{
        if(ticket===seq&&key===profile_key&&full.profile_key===key&&!el('desk').hidden)
          showEvidence([...data.slice(0,4),full,data[5]])
      }).catch(()=>{if(ticket===seq&&key===profile_key&&!el('desk').hidden)showEvidence(data)})
    }else showEvidence(data)
    if(globalThis.postBoard?.centre)postBoard.centre(data,()=>ticket===seq&&key===profile_key&&!el('desk').hidden).catch(e=>{if(ticket===seq)el('nsFocus').textContent='Post review unavailable. '+e.message})
    if(!appReady){state.textContent='Application records unavailable. Check for prior contact before outreach.';return}
    feeds=data.slice(0,4).map(r=>r.jobs||r.items||[])
    tables=data[4].tables||{}
    const review=deskQueue(pilot()?copilotFeeds(feeds,checks,currentProfile):feeds,records)
    const rank=x=>x.source==='LinkedIn Posts'?0:x.channel==='Apify'?2:1
    review.sort((a,b)=>rank(a)-rank(b))
    const apps=records.map(x=>({...x,source:deskSource(x.url)}))
    sets={Review:review,Priority:review.filter(x=>x.priority),Pending:apps.filter(x=>!hasApplied(x)&&['Interested','To Apply'].includes(x.stage)),Applied:apps.filter(hasApplied),
      'Follow-ups':apps.filter(x=>due(x)&&x.stage!=='Offer'),Outreach:apps.filter(x=>x.contact||x.email||x.message||[closedStage,'Recruiter Contacted'].includes(x.stage)),Interviews:apps.filter(x=>['Interview','Final Round'].includes(x.stage)),Offers:apps.filter(x=>x.stage==='Offer')}
    state.textContent=(missing.length?'Unavailable: '+missing.join(', ')+'. Refresh or restart Northstar. ':'')+'Priority requires a listed role published within 72 hours, 80% fit, 70% evidence and a matching function. No automatic applications or comments.'
    incomplete=missing.some(path=>path!=='analytics/summary')
    reports();draw()
    const queue=review.filter(x=>pilot()?x.copilot:x.source!=='LinkedIn Posts')
    let cursor=0
    const current=()=>ticket===seq&&key===profile_key&&!el('desk').hidden
    async function worker(){
      while(current()&&cursor<queue.length){
        const x=queue[cursor++]
        try{
          const data=pilot()&&x.extractedJD?.length>=350?{jd:x.extractedJD}:await request('applications/description','POST',{url:x.url,profile_key:key})
          if(!current())return
          if(data.jd?.trim().length>=100)x.extractedJD=data.jd
        }catch{if(!current())return}
        x.jdChecked=true
        showDescription(x)
        if((pilot()||assistant===modes[1])&&!incomplete&&!reasonFor(x)&&!drafts.has(x.url)){
          if(x.extractedJD)await prepare(x,ticket)
          else failures.set(x.url,'Full JD unavailable. Check the original listing.')
        }
      }
    }
    await Promise.all([worker(),worker(),worker()])
    if(current()&&(pilot()||assistant===modes[1])){reports();draw()}
  }
  query.oninput=()=>{limit=15;draw()}
  el('nsRefresh').onclick=load
  function resetVerification(key){
    checks.delete(key)
    if(assistant!==modes[0]&&!el('desk').hidden){resetDrafts();draw()}
  }
  return {load,clear,resetVerification}
})()


