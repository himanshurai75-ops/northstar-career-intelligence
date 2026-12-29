'use strict'
function postMethods(t){
  t=String(t||'').replace(/\u2019/g,"'")
  const addresses=[...new Set(t.match(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi)||[])]
  const subject=t.match(/\bsubject(?: line)?\s*[:=-]?\s*["\u201c]([^"\u201d\n]{1,130})["\u201d]/i)?.[1]||t.match(/\bsubject(?: line)?\s*(?:is\s+|should be\s+|[:=-]\s*)["\u201c]?([^\n"\u201d]{1,130})/i)?.[1]?.trim()||''
  const phone=t.match(/(?:whats\s*app|wa\b)[^\d+]{0,35}(\+?\d[\d -]{8,15}\d)/i)?.[1]||''
  const links=Array.from(t.matchAll(/https:\/\/[^\s<>"']+/gi),m=>m[0].replace(/[.,;:!)]+$/,'')).filter(postLink)
  const form=/\b(?:google forms?|application form|fill (?:in |out )?(?:the |this |a )?form|via (?:the )?form|form only|forms\.gle|docs\.google\.com\/forms|forms\.office\.com|typeform\.com)\b/i.test(t)
  const onlyForm=/\b(?:only (?:via|through|using) (?:the |this )?(?:google )?(?:form|link|website)|apply (?:via|through) (?:this |the )?form only)\b/i.test(t)||/\b(?:form|link|portal|online|website)\s+only\b|\bonly (?:apply |applications? )?(?:via|through|using|on) (?:the |this )?(?:google )?(?:form|link|portal|website)|\bapply only online\b/i.test(t)
  const onlyMail=/\b(?:only apply (?:by|via) e-?mail|e-?mail applications only)\b/i.test(t)||/\be-?mail only\b|\bonly (?:via |by )?e-?mail\b/i.test(t)
  const onlyDM=/\bdms? only\b|\bonly (?:via )?dms?\b/i.test(t)
  const noMail=onlyForm||onlyDM||/\b(?:no (?:direct )?e-?mails?|do not (?:send )?e-?mail|don't (?:send )?e-?mail|e-?mails? (?:will not be|not) accepted)\b/i.test(t)
  const email=!noMail&&addresses.length===1?addresses[0]:''
  const noDM=/\b(?:no (?:personal |direct |private )?dms?|do not (?:send |drop )?(?:me )?(?:a )?(?:direct )?messages?|dms? (?:won't|will not) be (?:answered|considered|responded to)|please avoid messaging)\b/i.test(t)||onlyForm||onlyMail||/\b(?:no (?:linkedin )?dms?|do not send (?:me )?(?:a )?dm|don\'t send (?:me )?(?:a )?dm|dms? (?:will be ignored|are closed)|refrain from dming)\b/i.test(t)||/\b(?:no (?:direct |private )?messages?|don['’]t (?:dm|message)|(?:email|apply online|portal|applications? via link) only|no inbox|dms? (?:will not be|not) (?:read|entertained|accepted))\b/i.test(t)||/\b(no dms?|do not (?:dm|message)|don't (?:dm|message)|avoid dms?|please refrain from (?:messaging|sending))/i.test(t)
  const options=[]
  if(!onlyMail&&!onlyDM&&(form||onlyForm||/\bapply (?:here|online|via (?:the |this )?(?:link|portal|website)|through (?:the |this )?(?:link|portal|website)|using (?:the )?link|at https|on (?:our|the) website|now\s*[:\-]?\s*https)|application link|apply\s*[:\-]\s*https/i.test(t)))options.push(form?'Form':'Application link')
  if(!noMail&&(addresses.length||onlyMail||/\be-?mail (?:your|us|me|to)|via e-?mail/i.test(t)))options.push('Email')
  if(!noDM&&(onlyDM||/\b(dm|inbox|message me|direct message|reach out to me)\b/i.test(t)))options.push('LinkedIn DM')
  if(!onlyMail&&!onlyDM&&!onlyForm){
    if(/whats\s*app|wa\.me\//i.test(t))options.push('WhatsApp')
    if(/\bcomment\b/i.test(t)&&!/\b(?:no comments?|do not comment|don't comment|in the comments?)\b/i.test(t))options.push('Comment')
  }
  const warnings=[]
  if(options.includes('Email')&&!email)warnings.push(addresses.length?'Multiple addresses. Confirm the correct recipient.':'Check the original for the email address.')
  if(options.some(k=>['Form','Application link'].includes(k))&&links.length!==1)warnings.push('Verify the application link on the original post.')
  if(!options.length)warnings.push('No clear method. Verify the original before choosing a channel.')
  return {options,email,phone,links,noDM,subject,warnings,label:options.join(' / ')||'Check original for instructions'}

}
function postLink(v){
  try{const u=new URL(v);return u.protocol==='https:'&&!u.username&&!u.password}catch{return false}
}
function feedPosts(inbox,owner){
  if(!owner||inbox?.profile_key!==owner)return []
  const out=[]
  for(const x of inbox.items||[]){
    if(x.source!=='LinkedIn Posts'||!postLink(x.url)||!listingKey(x.url).startsWith('post:'))continue
    const m=String(x.review_note||'').match(/(?:^|\|\s*)LI feed\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*(.+)$/i)
    if(!m)continue
    const [,age,employer,location,evidence]=m
    const a=age.match(/^(\d{1,4})([mhd])$/i)
    const seen=Date.parse(x.found)
    // Relative UI ages are rounded down. Use the oldest possible time.
    const time=a?seen-(Number(a[1])+1)*({m:60000,h:3600000,d:86400000}[a[2].toLowerCase()]):
      /^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(age)?Date.parse(age):NaN
    if(!(time<=seen&&seen<=Date.now()&&time>0))continue
    out.push({url:x.url,role:x.title,employer,location,post_text:evidence+' / '+employer+' / '+location,
      posted:new Date(time).toISOString(),complete:false,relative:!!a,cloudPost:true})
  }
  return out
}
function postReview(t,p){
  t=t.normalize('NFKC').replace(/[\u200b-\u200d]/g,'').replace(/[’‘]/g,"'")
  if(/\b(?:hiring for .{1,100}\?\s*(?:let.s connect|tag a recruiter)|seeking employment|help me find|i am open to work|looking for my next|job hunting|seeking opportunities|hiring trends|not currently hiring)\b/i.test(t))return 'Personal update or no open role'
  if(/\b(?:property management|short.term rental|malaysia|philippines|dubai|singapore|ksa|saudi arabia)\b/i.test(t.slice(0,400))&&!/\b(?:india|bengaluru|mumbai|hyderabad|delhi)\b/i.test(t))return 'Outside target market'
  if(/\b(?:we[' ]?re|we are|i[' ]?m|i am|our team is)\s+(?:actively\s+)?(?:looking for|seeking)\s+(?:a |an )?(?:senior |regional |associate |group )?(?:head|director|manager|vp|avp|lead|chief|operations manager)\b/i.test(t))t='Hiring for '+t
  let {kind,reason}=screenPost(t.replace(/[’‘]/g,"'"),p)
  if(/real estate|associate manager.{0,12}supply chain|engineering manager|software developer|civil engineer|accounting specialist|radiologist|hiring[\s:–-]+doctors/i.test(t))reason='Outside target function or industry'
  if(/(role|vacancy|position|applications?) (?:is |now |has been )?(?:closed|filled)|no longer accepting/i.test(t))reason='Closed'
  if(/\b(hello recruiters|open to .{0,45}opportunities|seeking new opportunities|job search advice|job search tips|looking for new opportunities)\b/i.test(t.slice(0,240)))reason='Personal career update'
  if(/\b(payroll|sap apo|graduate engineer|counsellor|accounting specialist|radiologist|doctors for medical audit)\b/i.test(t.slice(0,140)))reason='Outside target function or industry'
  if(!reason&&!['Hiring post','Referral'].includes(kind))reason='No explicit vacancy'
  if(!reason){
    const opening=signalText(t).split(/\b(?:about the role|reports? to|reporting to|responsibilities|about the company|about us|qualifications)\b/)[0].slice(0,300)
    const discipline='(?:operations?|ops|customer success|customer experience|cx|patient experience|customer support|service delivery|workforce management|operational excellence|process excellence|business transformation|strategy and transformation|hospital administration|telehealth|telemedicine|virtual care|clinical services|clinic management|healthcare services)'
    const level='(?:manager|head|director|lead|vp|avp|vice president|gm|chief)'
    const adjacent=new RegExp('\\b(?:'+level+'(?: \\w+){0,4} '+discipline+'|'+discipline+'(?: \\w+){0,3} '+level+'|coo|chief of staff|chief operating officer|(?:business|cluster|city|unit|regional|centre|center|clinic) head)\\b')
    if(!adjacent.test(opening))reason='No clear operations or CX leadership title in the opening'
  }
  return reason||''
}
function postTheme(t){
  if(/expan|launch|new clinic|multi.site|new cit|new cent/i.test(t))return [
    'Consistent service across locations','Can each new site deliver the same standard of care as established sites?',
    'compare two sites and identify the handoff with the largest variation in wait time',
    'pilot a shared handoff checklist and a weekly review with site leads',
    'wait time by site, repeat visits and service audit scores',/clinic|multi.site/i]
  if(/retention|churn|renewal|engagement/i.test(t))return [
    'Patient engagement and retention','At which point do customers stop returning, and why?',
    'map repeat use by cohort and interview customers who drop off after their first visit',
    'test a follow-up workflow with one cohort and compare with usual care',
    '30-day retention, repeat bookings and opt-outs',/retention|coach|customer/i]
  if(/customer experience|patient experience|customer success|csat|complaint/i.test(t))return [
    'Resolution and customer experience','Which handoffs create the most repeat contacts?',
    'trace repeat contacts to the first unresolved issue and identify who owns it',
    'give one team ownership through resolution and audit reopened cases',
    'first-contact resolution, repeat contacts and CSAT',/csat|response/i]
  return ['Capacity and service delivery','Where could demand outpace available staff without warning?',
    'compare hourly demand with staffed capacity and review the longest waits',
    'pilot staggered shifts and an escalation rule during peak hours',
    'time to first response, utilisation and quality scores',/consultation|utilisation|workforce/i]
}
function postPlan(x,context,name){
  const norm=s=>signalText(s).replace(/ (pvt ltd|private limited|limited|inc|ltd)$/,'')
  const jobs=context.sources.filter(j=>norm(x.company)&&norm(j[0])===norm(x.company)&&postLink(j[2]))
  const focus=postTheme([x.finding,x.role,x.text,...jobs.slice(0,3).map(j=>j[1])].join(' '))
  const [topic,question,diagnose,pilot,kpi,pattern]=focus
  const proof=context.proof.find(s=>pattern.test(s))||context.proof[0]||''
  const role=x.role||suggestedPostRole(x.text)||x.text.match(/\b(?:head|director|senior manager|manager|lead|vp)\s+(?:of\s+)?(?:healthcare |clinical |hospital |clinic |telehealth |business )?(?:operations|customer experience|service delivery|patient experience)\b/i)?.[0]||'the advertised role',at=x.company?' at '+x.company:''
  const hi='Hi '+(x.author.trim().split(/\s/)[0]||'there')+','
  const method=postMethods(x.text)
  const intro='I\u2019m interested in '+role+at+'.'
  const evidence=proof?'\n\n'+proof:''
  const fit='I would bring that experience to '+topic.toLowerCase()+', with a focus on '+kpi+'.'
  const statement=intro+evidence+'\n\n'+(proof?fit:'My initial focus would be '+kpi+'.')
  const drafts={
    Email:'Subject: '+(method.subject||role+' | '+name)+'\n\n'+hi+'\n\n'+statement+'\n\nCould we discuss what you would like the new hire to achieve in the first few months?\n\nRegards,\n'+name,
    'LinkedIn DM':hi+'\n\n'+intro+evidence+'\n\nWould you be open to a short conversation about the role?\n\n'+name,
    Form:statement,
    'Application link':statement,
    WhatsApp:hi+' I\u2019m '+name+'. '+intro+' May I share my CV?',
    Comment:'Interested in '+role+at+'. I\u2019d be glad to discuss the role.',
    Connection:(hi+' I saw your post about '+role+at+'. I\u2019d like to connect.').slice(0,200)
  }
  const clip=(v,n)=>{v=v.replace(/\s+/g,' ').trim();return v.length>n?v.slice(0,n-1).replace(/\s+\S*$/,'')+'…':v}
  const setup=x.company||'Company to confirm'
  const slides=[
    [topic,role,setup,'A first 90-day proposal from '+name],
    ['What the hiring post tells us',x.text.replace(/https?:\/\/\S+|[\w.+-]+@[\w.-]+|\+?\d[\d -]{8,}\d/g,'').trim(),x.finding||'Confirm the immediate business priority with the hiring team.',jobs.length?'Other indexed role · '+jobs[0][1]:'Ask which outcome led to this opening.'],
    ['A question to validate',question,'The post signals a hiring need. Internal performance is unknown.','Validate the hypothesis with frontline staff, customer feedback and operational data.'],
    ['Where I would start','First, '+diagnose+'.','Segment the results by team, time and customer journey stage.','Choose one recurring bottleneck with a named owner.'],
    ['Design a small pilot','I would '+pilot+'.','Compare with a similar team over the same time period.','Review service quality and workload weekly before expanding.'],
    ['The first 90 days','Days 1–30 · '+diagnose+'.','Days 31–60 · '+pilot+'.','Days 61–90 · Compare outcomes, refine the workflow and agree on rollout criteria.'],
    ['How to measure impact','Track '+kpi+'.','Agree on baselines and targets with the team before the pilot.','Scale only if gains hold without compromising service quality.'],
    ['Relevant experience',proof||'Add a verified achievement before sharing.',context.proof.find(v=>v!==proof)||'Discuss how the operating environment differs here.','Apply the learning to '+topic.toLowerCase()+' with the local team.'],
    ['A conversation about priorities','Which outcome would make this hire successful in six months?','What has the team already tried, and where did progress stall?','Proposed next step · Agree on a pilot team and the first measure to review.']
  ].map(([title,...rows],i)=>[clip(i<2?'W   /   WHERE THE BUSINESS STANDS':i<5?'I   /   IDENTIFY OPPORTUNITIES':'N   /   NAVIGATE EXECUTION',60),title,...rows.map(v=>clip(v,123)),clip(name+'   /   '+setup+'   /   Discussion draft',84)])
  return {jobs,topic,question,proof,drafts,slides}
}

function suggestedPostRole(text){
  const match=text.match(/^\s*(?:\p{Extended_Pictographic}\s*)?(?:we(?:['’]re| are) )?hiring\s*[|:–-]\s*([^|\n]{4,200}?)\s*(?=\p{Extended_Pictographic}|\n|\||\bExperience\s*:)/iu)
  return match?.[1].trim()||''
}
function postSearch(q='hiring "healthcare operations"',period='past-24h'){
  return 'https://www.linkedin.com/search/results/content/?sortBy=%22date_posted%22&datePosted='+encodeURIComponent(JSON.stringify([period]))+'&keywords='+encodeURIComponent(q)
}
function postSearchLinks(parent){
  for(const [label,q] of [['Hospital operations','hiring "hospital operations"'],['Telehealth','hiring telehealth head'],['Patient experience','hiring "patient experience"'],['Healthtech CX','hiring "customer experience" healthtech']]){
    parent.append(external(label,postSearch(q,'past-week')),' ')
  }
}
function tentativePost(x){
  const t=signalText(x.text)
  return x.reason==='No clear target leadership role'&&
    /\b(?:recruitment drive|multiple openings|hiring for multiple|hiring drive|multiple positions)\b/.test(t)&&
    /\b(?:hospital operations|clinical operations|patient experience|telehealth operations|clinic operations)\b/.test(t)&&
    !/\b(?:freshers only|internship|entry level only|trainees only|no longer hiring)\b/.test(t)
}
function routeNotes(m){
  return [...m.warnings,m.options.includes('Form')||m.options.includes('Application link')?'Use the draft for a fit or motivation question. Check the actual fields and word limit.':'',
    m.options.includes('Email')?'Verify the recipient, subject and any requested attachments.':''].filter(Boolean).join(' ')
}
window.postBoard=(()=>{
  const body=el('liBody'),status=el('liStatus'),filters=el('liFilters')
  let openAfterLoad=null
  let temporary={},rows=[],ctx,version=0,filter='Relevant',query=''
  function clear(){
    openAfterLoad=null;version++;temporary={};rows=[];ctx=null;filter='Relevant';query=''
    body.replaceChildren();filters.replaceChildren();status.textContent='';el('linkedin').hidden=true
  }
  function error(e){status.textContent=e.message;status.scrollIntoView({block:'nearest'})}
  function panel(parent){
    const box=node('div','');box.className='panel';parent.append(box);return box
  }
  function collect(raw,manual,ctx,alerts){
      const byId=new Map()
      for(const r of [...alerts,...raw.items,...manual.items,...Object.values(ctx.notes||{})]){
        const id=listingKey(r.url)
        if(!id.startsWith('post:')||!postLink(r.url))continue
        const prev=byId.get(id)||{}
        const incoming=r.evidence||r.post_text||r.title||''
        const text=r.text||((prev.text||'').length>incoming.length?prev.text:incoming)
        const hint=r.captured&&!r.author_name&&typeof r.company==='string'?r.company:''
        byId.set(id,{...prev,...r,id:manual.items.includes(r)?r.id:prev.id,text,hint:hint||prev.hint||'',author:r.author||r.author_name||prev.author||'',company:r.company!==undefined&&r.text!==undefined?r.company:r.employer||prev.company||'',
          role:r.role??prev.role??'',finding:r.finding||'',citation:r.citation||'',posted:r.published_at||r.posted||prev.posted||'',
          complete:r.complete??Boolean((r.evidence||r.post_text)&&![349,350,4000,5000,16000].includes(text.length))})
      }
      return [...byId.values()].map(x=>{
        const app=knownApp(x),method=postMethods(x.text)
        const reason=suppressed({...x,title:x.role||x.text,evidence:x.text})||x.stage==='Archived'?'Dismissed or archived':postReview(x.text,currentProfile)
        const points=[['Hiring intent',25],['Leadership & function',25]]
        if(/healthcare|healthtech|hospital|clinic|telehealth|patient|wellness|diagnostic/i.test(x.text))points.push(['Healthcare',20])
        if(/india|bengaluru|delhi|lucknow|hyderabad|mumbai|pune|gurugram|noida/i.test(x.text))points.push(['Location',10])
        if(method.options.length)points.push(['Application route',10])
        const recent=Date.parse(x.posted)<=Date.now()&&Date.now()-Date.parse(x.posted)<=72*3600000
        if(recent)points.push(['Within 72 hours',10])
        const score=reason?0:points.reduce((n,p)=>n+p[1],0)
        return {...x,app,method,reason,score,points,tele:!reason&&!app&&telehealthLeadership(x.text),group:app||x.stage==='Contacted'?'Tracked':reason?'Filtered':recent?'Relevant':'Older or undated'}
      }).sort((a,b)=>preferenceOrder(a,b)||Number(b.tele)-Number(a.tele)||b.score-a.score||(Date.parse(b.posted)||0)-(Date.parse(a.posted)||0))
  }
  async function readContext(key){
    try{return await request('linkedin')}
    catch(e){if(e.message!=='Not Found')throw e}
    const result=await request('opportunities')
    const sources=(result.jobs||[]).map(j=>[j.company||'',j.title||'',j.url,j.posted||'',j.description||''])
    return {profile_key:result.profile_key,notes:temporary,proof:[],sources,legacy:true}
  }
  async function fromInbox(owner){
    try{return feedPosts(await request('cloud/inbox'),owner)}
    catch{return null}
  }
  async function readArchive(){
    try{return await request('apify/leads')}
    catch(e){if(e.message!=='Not Found')throw e}
    const result=await request('alerts')
    return {...result,items:result.items.map(x=>({...x,posted:x.received}))}
  }
  async function load(){
    openAfterLoad=null
    const key=profile_key,seq=++version
    ctx=null
    status.textContent='Reading saved posts…';body.replaceChildren();filters.replaceChildren()
    try{
      const [raw,manual,data,alerts,cloud]=await Promise.all([readArchive(),request('leads'),readContext(key),request('alerts').catch(()=>({profile_key:key,items:[]})),fromInbox(key),syncApps()])
      if(seq!==version||key!==profile_key)return
      if([raw,manual,data,alerts].some(r=>r.profile_key!==key))throw Error('Profile changed. Reload Northstar.')
      ctx=data
      rows=collect(raw,manual,ctx,[...alerts.items||[],...cloud||[]])
      status.textContent=rows.length+' unique post links · '+rows.filter(x=>!x.complete).length+' to check for missing text'+(appReady?'':' · Application tracker unavailable')
      const matches=rows.filter(x=>x.group==='Relevant').length
      status.textContent+=' / '+(cloud===null?'Cloud posts unavailable':cloud.length+' cloud post'+(cloud.length===1?'':'s'))+' / '+matches+' recent match'+(matches===1?'':'es')
      if(ctx.legacy)status.textContent+=' · Compatibility mode. Post edits last until reload or sign-out. Save your résumé and message in Applications.'
      const search=node('input','');search.placeholder='Search posts, companies or authors';search.value=query
      search.oninput=()=>{query=search.value;list()}
      for(const group of ['Relevant','Older or undated','Tracked','Filtered','All']){
        const b=action(group+' ('+rows.filter(x=>group==='All'||x.group===group).length+')',()=>{filter=group;list()})
        b.dataset.group=group;filters.append(b)
      }
      const finder=panel(filters)
      finder.append(node('h3','Search LinkedIn posts from the last 24 hours'),
        node('p','Public posts are checked at 9 AM, 1 PM and 5 PM IST. For a personal feed post, use Add post with the original permalink, text and publication time.'),
        external('Open my LinkedIn feed','https://www.linkedin.com/feed/'),node('span','  '),external('Healthcare operations today',postSearch()),node('p','Search the past week'))
      postSearchLinks(finder)
      filters.append(search);list()
      if(openAfterLoad){const target=openAfterLoad;openAfterLoad=null;edit(target)}
    }catch(e){if(seq===version)error(e.message==='Not Found'?Error('Restart Northstar to activate LinkedIn posts.'):e)}
  }
  function list(){
    body.replaceChildren()
    for(const b of filters.querySelectorAll('button'))b.setAttribute('aria-pressed',b.dataset.group===filter)
    for(const x of rows){
      if(filter!=='All'&&x.group!==filter||![x.text,x.company,x.author,x.role].join(' ').toLowerCase().includes(query.toLowerCase()))continue
      const box=panel(body)
      box.append(node('small',[x.app?.stage||x.reason||(x.tele?'Telehealth leadership':null)||('Priority '+x.score+'/100'),x.posted&&Number.isFinite(Date.parse(x.posted))?(x.relative||x.published_at?'Approx. ':'')+stamp(x.posted):'Date unknown',x.complete?'':'Check preview'].filter(Boolean).join('   ·   ')),
        node('h3',x.role||x.text.slice(0,105)),node('p',[x.author,x.company,x.method.label].filter(Boolean).join(' · ')),
        action('Review post',()=>edit(x)),external('Original post',x.url))
      if(x.cloudPost)box.append(node('p',x.text))
      if(x.app)box.append(action('Open application',()=>openApp(x.app)))
      if(!x.reason&&!x.app)feedbackAction(box,{...x,title:x.role||x.text.slice(0,130),evidence:x.text,source:'LinkedIn Posts'})
    }
    if(!body.children.length)body.append(node('p','No posts in this view. Relevant shows matches from the last 72 hours. Check All for other saved posts.'))
  }
  function edit(x={}){
    const back=()=>load()
    filters.replaceChildren(action('← Back to posts',back))
    body.replaceChildren()
    const box=panel(body),result=node('div',''),fields={}
    body.append(result)
    box.append(node('h2',x.url?'Review the original':'Add a LinkedIn post'))
    if(x.url)box.append(external('Open post',x.url))
    if(x.score)box.append(node('p','Priority '+x.score+'/100 · '+x.points.map(p=>p.join(' +')).join(' · ')))
    if(x.author_role)box.append(node('p',x.author_role))
    if(postLink(x.author_url)&&/^https:\/\/([\w-]+\.)?linkedin\.com\//i.test(x.author_url))box.append(external('Author profile',x.author_url))
    function input(parent,id,title,max,h=0){
      const label=node('label',title),f=node(h?'textarea':'input','');f.maxLength=max;f.value=x[id]||''
      if(h)f.rows=h
      label.append(f);parent.append(label);fields[id]=f;return f
    }
    input(box,'url','LinkedIn post URL',1800).readOnly=!!x.url
    input(box,'text','Post text · replace any shortened preview',16000,5)
    const published=node('input','')
    published.type='datetime-local'
    const timeLabel=node('label','Published (local time, leave blank if unknown)')
    timeLabel.append(published)
    if(!x.id&&!x.posted)box.append(timeLabel)
    const check=node('input','');check.type='checkbox';check.checked=!!x.complete
    const label=node('label','');label.append(check,' Full post or job description available');box.append(label)
    const pair=node('div','');pair.className='pair';box.append(pair)
    input(pair,'author','Author',140);input(pair,'company','Company',160)
    const roleField=input(box,'role','Target role',200)
    if(!roleField.value && x.url){
      roleField.value=suggestedPostRole(fields.text.value)
      if(roleField.value)box.append(node('small','Check the suggested role against the original post.'))
    }
    const warning=node('p','')
    warning.setAttribute('role','alert')
    box.append(warning)
    function ready(d){
      const invalid=!postLink(d.url)||!listingKey(d.url).startsWith('post:')
      const missing=[invalid&&'LinkedIn post URL with an activity ID',!d.company&&'company',!d.role&&'target role'].filter(Boolean)
      if(!missing.length)return true
      warning.textContent='Please enter the '+missing.join(' and ')+'.'
      if(!d.company)warning.textContent+=' Check the original post for the employer name.'
      const first=invalid?fields.url:!d.company?fields.company:fields.role
      first.focus()
      first.scrollIntoView({block:'center'})
      return false
    }
    input(box,'finding','Additional company finding (optional)',900,2)
    input(box,'citation','Source for finding · HTTPS link',1800)
    function read(){
      return {...Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f.value.trim()])),complete:check.checked}
    }
    let override=false
    function render(){
      result.replaceChildren()
      const d=read()
      if(!d.text)return
      const m=postMethods(d.text),reason=postReview(d.text,currentProfile),route=panel(result)
      route.append(node('h2','How to apply'),node('p',reason||'Potential match · check the opening is still active.'))
      const shift=d.text.match(/[^.\n]{0,50}(?:mandatory|night shift|required shift)[^.\n]{0,60}/i)
      if(shift)route.append(node('p','Check eligibility · '+shift[0]))
      if(!d.complete)route.append(node('strong','Preview only. Verify missing instructions and paste the full post before tailoring.'))
      route.append(node('p',[m.label,m.email,m.phone,m.noDM?'Author discourages DMs':''].filter(Boolean).join(' · ')))
      if(routeNotes(m))route.append(node('p',routeNotes(m)))
      for(const url of m.links)route.append(external(new URL(url).hostname,url))
      const app=knownApp(d)
      if(app)route.append(action('Open existing application · '+app.stage,()=>openApp(app)))
      if(reason&&!override){route.append(action('Review as a potential match',()=>{override=true;render()}));return}
      const plan=postPlan(d,ctx,currentProfile.name),research=panel(result)
      research.append(node('h2','Company research'),node('p',plan.jobs.length?'Matching employer listings in Northstar. Verify the dates and company identity.':'No matching employer listings in the local index. Add a sourced finding above.'))
      for(const j of plan.jobs.slice(0,4))research.append(external(j[1],j[2]),node('p',(j[3]||'Date unknown')+' · '+j[4].slice(0,230)))
      if(d.company)research.append(external('Research company news','https://www.google.com/search?q='+encodeURIComponent('"'+d.company+'" expansion operations news')))
      if(postLink(d.citation))research.append(external('Finding source',d.citation))
      research.append(node('h3','Working hypothesis · '+plan.topic),node('p',plan.question),node('p','Based on the post and available evidence. Validate with the hiring team.'))
      const draft=panel(result),message=node('textarea',''),tabs=node('div','')
      message.rows=10;message.maxLength=7000
      draft.append(node('h2','Outreach drafts'),node('p','Follow the author’s instructions. Review wording and contact details before sending.'),tabs,message)
      const channels=m.options
      if(!channels.length){
        draft.replaceChildren(node('h2','Confirm how to apply'),node('p','Add the hiring instructions from the original post to preview a channel-specific draft.'))
      }
      function choose(k){
        message.value=plan.drafts[k];message.oninput=()=>plan.drafts[k]=message.value
        for(const b of tabs.children)b.setAttribute('aria-pressed',b.textContent===k)
      }
      for(const k of channels)tabs.append(action(k,()=>choose(k)))
      if(channels.length)choose(channels[0])
      if(channels.length)draft.append(action('Copy draft',async e=>{try{await navigator.clipboard.writeText(message.value);e.target.textContent='Copied'}catch{message.select()}}))
      if(channels.length)draft.append(careerflowButton(()=>({...d,email:m.email,noDM:m.noDM,message:message.value}),true))
      if(!app&&appReady){
        const start=async tailor=>{
          if(!ready(d))return
          if(tailor&&(!d.complete||d.text.length<100))return error(Error('Paste the full description (at least 100 characters) and confirm completeness.'))
          if(!await save()||el('linkedin').hidden||!draft.isConnected)return
          openApp({postDraft:true,url:d.url,title:d.role,company:d.company,jd:d.complete?d.text:previewTag+d.text,contact:d.author,email:m.email,message:message.value,template:'ATS',stage:'To Apply'})
          if(el('studio').hidden)return
          changedApp=true
          if(!tailor)return
          const before=JSON.stringify(record())
          try{
            const out=await request('applications/prepare','POST',record())
            if(el('studio').hidden||JSON.stringify(record())!==before)return
            field('resume').value=out.resume;field('letter').value=out.letter
            notice.textContent='ATS résumé, cover letter and selected outreach draft ready for review. Save to add to Applications.'
          }catch(e){notice.textContent=e.message}
        }
        draft.append(action('Prepare application',()=>start(false)),action('Tailor résumé & letter',()=>start(true)))
      }
      const win=panel(result)
      win.append(node('h2','WIN presentation'),node('p','Nine editable slides. Check the hypothesis and résumé evidence before sharing.'))
      for(const s of plan.slides){
        const details=node('details',''),summary=node('summary',s[1]);details.append(summary)
        s.slice(2,5).forEach((v,i)=>{const f=node('textarea','');f.rows=2;f.maxLength=130;f.value=v;f.oninput=()=>s[i+2]=f.value;details.append(f)})
        win.append(details)
      }
      win.append(action('Download editable PowerPoint',async()=>{
        if(!ready(d))return
        if(!d.complete)return error(Error('Confirm the full post text before export.'))
        if(d.finding&&!postLink(d.citation))return error(Error('Add an HTTPS source for the company finding.'))
        try{
          const key=profile_key
          const r=ctx.legacy?{ok:true,blob:()=>localWin(plan.slides,[d.url,d.citation,plan.jobs[0]?.[2]].filter(postLink))}:await fetch('/api/v1/linkedin/win',{method:'POST',headers:{'Content-Type':'application/json','X-Northstar':'1'},body:JSON.stringify({profile_key:key,slides:plan.slides,sources:[d.url,d.citation,plan.jobs[0]?.[2]].filter(Boolean)})})
          if(!r.ok)throw Error('Unable to export. Check your session or shorten slide text.')
          const a=node('a','');a.href=URL.createObjectURL(await r.blob());a.download='WIN_'+d.company.replace(/[^\w-]/g,'_')+'.pptx'
          if(profile_key===key)a.click()
          setTimeout(()=>URL.revokeObjectURL(a.href),10000)
        }catch(e){error(e)}
      }))
    }
    async function save(){
      const d=read(),key=profile_key
      if(!postLink(d.url)||!listingKey(d.url).startsWith('post:')||d.text.length<3)return error(Error('Provide a LinkedIn post link with an activity ID and the post text.'))
      if(d.finding&&!postLink(d.citation))return error(Error('Include an HTTPS source for the finding.'))
      try{
        const time=published.value?new Date(published.value).toISOString():x.posted
        if(time&&Date.parse(time)>Date.now())throw Error('Publication time cannot be in the future.')
        if(!ctx.legacy&&!rows.some(r=>listingKey(r.url)===listingKey(d.url)&&r.id)&&!postReview(d.text,currentProfile)){
          try{await request('leads','POST',{profile_key:key,url:d.url,evidence:d.text.slice(0,5000),author_name:d.author,...(time?{published_at:time}:{})})}
          catch(e){if(!/Already saved/i.test(e.message))throw e}
        }
        if(ctx.legacy){
          if(!rows.some(r=>listingKey(r.url)===listingKey(d.url)&&r.id)){
            try{
              await request('leads','POST',{profile_key:key,url:d.url,evidence:d.text.slice(0,5000),author_name:d.author,...(time?{published_at:time}:{})})
            }catch(e){if(!/Already saved/i.test(e.message))throw e}
          }
          if(key!==profile_key)return false
          temporary[listingKey(d.url)]=d
          status.textContent='Post saved to Hiring signals. Additional edits are available during this session.'
          return true
        }
        await request('linkedin','PUT',{...d,profile_key:key})
        if(key!==profile_key)return false
        status.textContent='Post saved. Drafts regenerate from the saved details. Save edited messages in Applications.'
        return true
      }catch(e){error(e);return false}
    }
    box.append(action('Save & refresh posts',async()=>{if(await save()){filter='All';query='';await load()}}),action('Update analysis',render))
    box.oninput=e=>{warning.textContent="";if(e.target===fields.text){check.checked=false;override=false}result.replaceChildren(node('p','Select Update analysis to refresh drafts and slides.'))}
    render();box.scrollIntoView({block:'start'})
  }
  el('liRefresh').onclick=load
  el('liAdd').onclick=()=>{if(ctx)edit()}

  async function centre(data,isCurrent){
    const root=el('nsFocus'),key=profile_key
    const context=await readContext(key).catch(()=>null)
    if(!isCurrent()||context&&context.profile_key!==key)return
    const info={proof:[],sources:[],notes:{},...context}
    const posts=collect({items:data[3].items||[]},{items:data[2].items||[]},info,data[1].items||[])
    const fresh=x=>Date.parse(x.posted)<=Date.now()&&Date.now()-Date.parse(x.posted)<=72*3600000
    const candidates=posts.filter(x=>fresh(x)&&x.group==='Relevant'&&inScope({...x,title:x.role||x.text,evidence:x.text})).sort((a,b)=>Number(fresh(b))-Number(fresh(a))||preferenceOrder(a,b))
    const recent=posts.filter(fresh)
    const checked=x=>x.group!=='Tracked'&&!suppressed({...x,title:x.role||x.text,evidence:x.text})&&x.stage!=='Archived'
    const possible=recent.filter(x=>checked(x)&&tentativePost(x))
    const backup=posts.filter(x=>x.group==='Older or undated'&&checked(x)&&
      (!Number.isFinite(Date.parse(x.posted))||(Date.parse(x.posted)<Date.now()&&Date.now()-Date.parse(x.posted)<=7*86400000))&&
      inScope({...x,title:x.role||x.text,evidence:x.text}))
    const remaining=node('p','')
    function recount(){remaining.textContent=posts.length+' saved posts / '+recent.length+' published in the last 72 hours / '+candidates.length+' matching your filters'}
    recount()
    const primary=node('div','');primary.className='nsPrimary'
    const search=postSearch()
    primary.append(node('small','01   /   AUTHOR OUTREACH'),node('h2','LinkedIn hiring posts'),
      remaining,
      external('Search LinkedIn · 24h',search),action('All posts & filters',()=>visit('linkedin')),action('Add post',()=>jump({})))
    if(!context||!data[2].items||!data[3].items||!data[1].items)primary.append(node('p','Partial results. Check the unavailable feeds before contacting anyone.'))
    const groups=[...new Set([...(data[3].items||[]),...(data[1].items||[])].map(r=>r.url).filter(u=>postLink(u)&&/^https:\/\/(?:www\.|in\.)?linkedin\.com\/feed\/update\/urn:li:groupPost:\d+-\d+\/?$/.test(u)))]
    if(groups.length){
      const links=node('details','')
      links.append(node('summary','Group posts for manual review ('+groups.length+')'))
      groups.forEach((url,i)=>links.append(external('Group post '+(i+1),url)))
      primary.append(links)
    }
    const scan=(data[4]?.tables?.Schedule||[]).find(r=>r[0]==='LinkedIn posts')
    if(scan)primary.append(node('p',[scan[8],scan[3]&&scan[3]+' IST',scan[4],typeof scan[5]==='number'?scan[5]+' posts returned before screening':''].filter(Boolean).join(' / ')))
    if(!candidates.length)primary.append(node('strong','No confirmed leadership match in the last 72 hours.'))
    const breakdown=node('details',''),counts=new Map()
    for(const x of recent){
      if(candidates.includes(x))continue
      const why=x.group==='Tracked'?'Already tracked':possible.includes(x)?'Seniority unclear on a hiring drive':x.reason||'Outside selected filters'
      counts.set(why,(counts.get(why)||0)+1)
    }
    breakdown.append(node('summary','Why posts were excluded'))
    for(const [why,n] of [...counts].sort((a,b)=>b[1]-a[1]))breakdown.append(node('p',n+' / '+why))
    breakdown.append(node('p',(posts.length-recent.length)+' older or without a usable date.'))
    primary.append(breakdown)
    function suggestions(list,label){
      if(!list.length)return
      const area=node('details','')
      area.open=!candidates.length
      area.append(node('summary',label+' ('+list.length+')'))
      for(const x of list.slice(0,6)){
        const entry=panel(area)
        entry.append(node('strong',x.role||x.text.split('\n').find(t=>t.trim())?.slice(0,120)||'Review post'),
          node('p',Number.isFinite(Date.parse(x.posted))?stamp(x.posted):'Publication date unknown'),
          node('p',tentativePost(x)?'Hospital or care operations mentioned. Check the level and location with the recruiter.':'Check whether this vacancy is still accepting applications.'),
          external('Original post',x.url),action('Review post',()=>jump(x)))
      }
      primary.append(area)
    }
    suggestions(possible,'Hiring drives / level unconfirmed')
    suggestions(backup,'Older or undated leads to verify')
    if(!candidates.length){
      primary.append(node('p','Search LinkedIn directly / past week'))
      postSearchLinks(primary)
    }
    function jump(x){
      visit('linkedin')
      if(!el('linkedin').hidden)openAfterLoad=x
    }
    const cards=node('div','')
    primary.append(cards)
    let count=0
    function more(){
      for(const x of candidates.slice(count,count+3)){
        const box=node('article',''),m=x.method
        const role=x.role||suggestedPostRole(x.text)
        const author=x.author||x.hint
        box.append(node('small',[(fresh(x)?'Recent':x.posted?'Older · verify opening':'Date unknown'),x.posted&&stamp(x.posted),!x.complete&&'Preview only'].filter(Boolean).join('  /  ')),
          node('h3',role||x.text.split('\n')[0].slice(0,125)),node('strong',[x.author|| (x.hint?'Possible author · '+x.hint:'Check author on original'),x.company].filter(Boolean).join(' · ')),
          node('p',x.text.slice(0,320)+(x.text.length>320?'…':'')),
          node('p',[m.noDM&&'No direct messages',m.label,m.email,m.phone].filter(Boolean).join(' · ')),external('Original post',x.url))
        if(postLink(x.author_url)&&/^https:\/\/(?:[a-z]{2,3}\.)?linkedin\.com\/in\/[^/?#]+/i.test(x.author_url))box.append(external('Author profile',x.author_url))
        else if(author)box.append(external('Find author on LinkedIn','https://www.linkedin.com/search/results/people/?keywords='+encodeURIComponent([author,x.company].filter(Boolean).join(' '))))
        if(m.options.includes('Form')||m.options.includes('Application link'))for(const link of m.links.slice(0,2))box.append(external('Check '+new URL(link).hostname,link))
        box.append(action('Review & tailor',()=>jump(x)))
        const channels=m.options
        if(routeNotes(m))box.append(node('p',routeNotes(m)))
        if(channels.length){
          const details=node('details',''),area=node('textarea',''),buttons=node('div','')
          const plan=postPlan({...x,role},info,currentProfile.name)
          area.rows=6;area.setAttribute('aria-label','Editable outreach draft')
          function choose(k){
            area.value=plan.drafts[k];area.oninput=()=>plan.drafts[k]=area.value
            for(const b of buttons.children)b.setAttribute('aria-pressed',b.textContent===k)
          }
          for(const k of channels)buttons.append(action(k,()=>choose(k)))
          choose(channels[0])
          const msg=node('span','')
          details.append(node('summary','Draft outreach · '+channels[0]),node('p','Verify the author and instructions on the original. Copy edits before leaving this page.'),buttons,area,
            action('Copy draft',async()=>{try{await navigator.clipboard.writeText(area.value);msg.textContent='Copied. Nothing sent.'}catch{area.select();msg.textContent='Press Ctrl+C to copy.'}}),msg)
          box.append(details,careerflowButton(()=>({...x,role,email:m.email,noDM:m.noDM,message:area.value}),true))
        }
        if(appReady&&data[2].items&&x.text.trim().length>=3)box.append(action('Mark contacted',async e=>{
          if(!isCurrent()||!confirm('Have you already contacted this author? This only updates Hiring signals.'))return
          const b=e.currentTarget;b.disabled=true
          try{
            if(!x.id)x.id=(await request('leads','POST',{profile_key:key,url:x.url,evidence:x.text.slice(0,5000),author_name:x.author.slice(0,140),kind:'Hiring post'})).id
            if(!isCurrent())return
            await request('leads/'+x.id,'PUT',{profile_key:key,stage:'Contacted'})
            if(isCurrent()){candidates.splice(candidates.indexOf(x),1);count--;recount();box.replaceChildren(node('strong','Contacted · '+(author||x.text.slice(0,70))),action('Hiring signals',()=>visit('signals')))}
          }catch(err){b.disabled=false;box.append(node('p',err.message))}
        }))
        feedbackAction(box,{...x,title:role||x.text.slice(0,130),evidence:x.text,source:'LinkedIn Posts'})
        cards.append(box)
      }
      count+=3;next.hidden=count>=candidates.length
    }
    const next=action('Show more posts',more);primary.append(next);more()
    const secondary=node('div','');secondary.className='nsSecondary'
    const free=panel(secondary),cloud=panel(secondary)
    const summary=data[0].sources?scanSummary(data[0]):null
    const last=(data[4].tables?.Activity||[]).find(r=>r[1]==='Free Discovery')
    free.append(node('small','02   /   FREE DISCOVERY'),node('h3','Employer career pages'),node('p',summary?summary.time+' · '+summary.detail:'Scan status unavailable'))
    if(last)free.append(node('p',last[3]+' · before profile filters'))
    free.append(action('Company jobs',()=>visit('vacancies')),action('Request free scan',()=>{visit('vacancies');el('runScan').onclick()}),action('Job alerts',()=>visit('alerts')))
    const extra=node('details','')
    extra.append(node('summary','Search additional employers · past week'),node('p','These searches open public results. Check the posting date and vacancy on the employer’s site.'))
    for(const name of ['Practo','Apollo 24/7','Traya','Fitelo','MediBuddy','Allo Health','Tata 1mg','HealthifyMe','cult.fit','Pristyn Care','PharmEasy','Niva Bupa']){
      const terms='"'+name+'" ("head of operations" OR "operations manager" OR "customer experience" OR "service delivery") (careers OR hiring OR jobs) India'
      extra.append(external(name,'https://www.google.com/search?tbs=qdr:w&q='+encodeURIComponent(terms)))
    }
    free.append(extra)
    cloud.append(node('small','03   /   APIFY'),node('h3','Supplementary searches'),node('p',data[3].items?data[3].items.length+' saved leads, including posts shown above.':'Saved leads unavailable.'),action('Saved Apify leads',()=>visit('extracted')),action('Usage & connection',()=>{visit('alerts');el('apifyPanel').scrollIntoView()}))
    root.replaceChildren(primary,secondary)
  }
  async function signals(owner,inputs){
    const [raw,manual,context,alerts,cloud,history]=await Promise.all([inputs?.apify||readArchive(),inputs?.leads||request('leads'),readContext(owner),inputs?.alerts||request('alerts'),fromInbox(owner),inputs?.history||request('applications')])
    if(owner!==profile_key||[raw,manual,context,alerts,history].some(r=>r.profile_key!==owner))throw Error('Profile changed.')
    const tracked=new Set(history.items.map(x=>listingKey(x.url)))
    const roles=new Set(history.items.map(roleKey).filter(Boolean))
    return collect(raw,manual,context,[...alerts.items||[],...cloud||[]]).filter(x=>x.group==='Relevant'&&!tracked.has(listingKey(x.url))&&!roles.has(roleKey({company:x.company,title:x.role})))
      .map(x=>({identity:listingKey(x.url),lane:'signals',title:x.role||x.text.slice(0,110),company:x.company||x.author,
        source:'LinkedIn Posts',url:x.url,location:x.location,published:x.posted,
        reason:(x.relative||x.published_at?'Approx. ':'')+stamp(x.posted)+' / '+x.text.slice(0,300)+' / Confirm the opening and requirements on LinkedIn.'}))
  }
  // Only the signed-in page can save a candidate. Validate again before writing.
  let importing=Promise.resolve()
  window.addEventListener?.('message',event=>{
    if(event.origin!==location.origin||event.source!==window||event.data?.kind!=='ns-candidate'||!profile_key)return
    const owner=profile_key,{url,text,posted}=event.data
    if(typeof url!=='string'||typeof text!=='string'||typeof posted!=='string'||text.length>5000||url.length>1800)return
    if(!/^https:\/\/www\.linkedin\.com\/(?:posts\/|feed\/update\/)/.test(url)||!listingKey(url).startsWith('post:'))return
    const age=Date.now()-Date.parse(posted)
    if(!(age>=0&&age<=72*3600000)||postReview(text,currentProfile)||suppressed({url,title:text,evidence:text}))return
    if(!/\b(?:india|bengaluru|bangalore|delhi|lucknow|hyderabad|mumbai|thane|pune|ahmedabad|gurugram|gurgaon|noida|kochi|chennai|mohali|kolkata|jaipur|chandigarh|ncr)\b/i.test(text))return
    importing=importing.then(async()=>{
      if(profile_key!==owner)return
      const [apps,leads]=await Promise.all([request('applications'),request('leads')])
      if(profile_key!==owner||apps.profile_key!==owner||leads.profile_key!==owner)return
      if([...apps.items,...leads.items].some(x=>listingKey(x.url)===listingKey(url)))return
      await request('leads','POST',{profile_key:owner,url,evidence:text,kind:'Hiring post',published_at:posted})
      if(owner===profile_key)status.textContent='Feed candidate saved for review. Refresh saved posts to see it.'
    }).catch(e=>{if(owner===profile_key&&e.status!==409)status.textContent='Feed import failed. Recheck the original post.'})
  })
  return {load,clear,centre,signals}

})()

