// Only inspect rendered posts while the user browses. No navigation, clicks, cookies or background fetches.
function relevant(t){
  const s=t.normalize('NFKC').toLowerCase()
  return /\b(hiring|wearehiring|looking for|join (our|my) team|open position|vacancy|recruiting|seeking|referrals welcome)\b/.test(s)&&
    /\b(head|manager|director|lead|chief|coo|vp|avp|vice president)\b/.test(s)&&
    /\b(operations?|ops|cx|customer experience|customer success|customer support|workforce management|operational excellence|service delivery|patient experience|clinic management|hospital administration|city head|business head|unit head)\b/.test(s)&&
    !/\b(open to work|seeking opportunities|new job|looking for a job|joined as|not hiring|hiring freeze|property operations|real estate|software engineer|no longer accepting|applications closed)\b/.test(s)
}
function permalink(raw){
  try{
    const u=new URL(raw)
    if(u.origin==='https://www.linkedin.com'&&!u.username&&!u.password&&/^\/(?:posts\/[\w%.-]+(?:activity|share|ugcPost)-\d{10,22}(?:-[\w-]+)?|feed\/update\/urn:li:(?:activity|share|ugcPost):\d{10,22})\/?$/.test(u.pathname))return u.origin+u.pathname
  }catch{}
}
function cardLink(card,body,first,page){
  const direct=first&&permalink(page)
  if(direct)return direct
  for(const key of ['data-urn','data-id']){
    const urn=card.getAttribute(key)
    if(/^urn:li:(activity|share|ugcPost):\d{10,22}$/.test(urn))return 'https://www.linkedin.com/feed/update/'+urn+'/'
  }
  const urls=new Set()
  for(const a of card.querySelectorAll('a[href]')){
    if(body.contains(a)||!(a.compareDocumentPosition(body)&4))continue
    const url=permalink(a.href)
    if(url)urls.add(url)
  }
  if(urls.size===1)return [...urls][0]
}
function minutesOld(header){
  const a=header.match(/\b(\d{1,3})\s*(m|min|mins|minutes?|h|hr|hrs|hours?|d|days?)\s*(?:ago\s*)?[•·]/i)
  return a?(Number(a[1])+1)*({m:1,h:60,d:1440}[a[2][0].toLowerCase()]):Infinity
}
const labels={
  saved:'Saved to Northstar · Discovery / LinkedIn posts',duplicate:'Already on Northstar',
  filtered:'Northstar skipped this post after role and hiring checks',location:'Northstar needs a clear India location',
  dismissed:'Hidden by your Northstar preferences',invalid:'Northstar could not validate the post',
  stale:'Outside the 72-hour window',offline:'Open Northstar and sign in here in Chrome. Retrying…',
  retry:'Save unconfirmed. Retrying…',pending:'Checking with Northstar…',
  link:'Northstar match · Use the post menu → Copy link to post → View post to finish screening.',
  expand:'Northstar match · Expand the full post to finish screening.'
}
const jobs=new Map(),marks=new WeakMap()
function show(body,state){
  let mark=marks.get(body)
  if(!mark?.isConnected){
    mark=document.createElement('small')
    mark.style.cssText='display:block;color:#006355;background:#e6f6f2;padding:10px'
    body.after(mark);marks.set(body,mark)
  }
  if(mark.textContent!==labels[state])mark.textContent=labels[state]
}
async function deliver(body,url,text,minutes){
  const prior=jobs.get(url)
  if(prior&&prior.until>Date.now())return show(body,prior.state)
  const job={state:'pending',until:Date.now()+35000,tries:(prior?.tries||0)+1}
  jobs.set(url,job);show(body,'pending')
  let state
  try{
    const result=await chrome.runtime.sendMessage({kind:'ns-candidate',url,text,posted:new Date(Date.now()-minutes*60000).toISOString()})
    state=result?.result
  }catch{}
  if(jobs.get(url)!==job)return
  if(!Object.hasOwn(labels,state)||['pending','link','expand'].includes(state))state='retry'
  job.state=state
  job.until=Date.now()+(['offline','retry'].includes(state)?Math.min(60000,4000*2**Math.min(job.tries,4)):3600000)
  if(body.isConnected&&body.innerText.trim().slice(0,5000)===text)show(body,state)
  if(jobs.size>500)jobs.delete(jobs.keys().next().value)
}
function scan(){
  if(document.hidden||!chrome.runtime?.id||!/^\/(feed|posts|search\/results\/content)(\/|$)/.test(location.pathname))return
  const cards=[...document.querySelectorAll('main [role="listitem"],main article,main .feed-shared-update-v2')]
    .filter(c=>c.querySelector('button[aria-label*="menu for post"],.update-components-text')||c.innerText.trim().startsWith('Feed post'))
  for(const card of cards){
    const bounds=card.getBoundingClientRect()
    if(!bounds.width||bounds.bottom<=0||bounds.top>=innerHeight)continue
    const body=card.querySelector('.update-components-text')||[...card.querySelectorAll('p')].find(p=>relevant(p.innerText))
    if(!body||!relevant(body.innerText))continue
    const full=body.innerText.trim(),text=full.slice(0,5000)
    const minutes=minutesOld(card.innerText.split(full.slice(0,45))[0].slice(0,650))
    if(minutes>4320)continue
    const url=cardLink(card,body,card===cards[0],location.href)
    if(!url){show(body,'link');continue}
    if(/(?:…|\.{3})\s*(?:more|see more)\s*$/i.test(full)){show(body,'expand');continue}
    void deliver(body,url,text,minutes)
  }
}
if(typeof document!=='undefined'){setInterval(scan,4000);scan()}
