'use strict'
const hour=3600000
const clean=v=>String(v||'').trim().toLowerCase().replace(/\s+/g,' ')
const pair=(c,t)=>JSON.stringify([clean(c),clean(t)])
function time(s){
 const value=String(s||'').trim().replace(/ IST$/,'')
 if(!/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d(?:\.\d{1,3})?)?(?:Z|[+-]\d\d:\d\d)?$/.test(value))return NaN
 const day=Date.parse(value.slice(0,10))
 if(!Number.isFinite(day)||new Date(day).toISOString().slice(0,10)!==value.slice(0,10))return NaN
 return Date.parse(value.replace(' ','T')+(/(Z|[+-]\d\d:\d\d)$/.test(value)?'':'+05:30'))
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
function ready(data,review,now=Date.now(),feed=false){
 const opts=data.settings.Board,cutoff=feed?80:Math.max(85,opts.threshold),hours=Math.min(72,opts.hours)
 if(!Number.isFinite(cutoff)||!Number.isFinite(hours))return []
 const denied=new Set(),seen=new Set(),candidates=[]
 const keys=(id,url,apply,company,title)=>[id&&'id:'+clean(id),destination(url),destination(apply),company&&title&&pair(company,title)].filter(Boolean)
 for(const r of [...data.applications,...data.archive])for(const key of keys('',r.url,r.apply,r.company,r.title))denied.add(key)
 const available=new Map((feed?data.jobs:[...data.jobs,...data.saved]).map(r=>[r.url,r]))
 for(const r of review){
  const [checked,stage,company,title,place,fit,proof,url,published,source,id,apply,confidence]=r
  const ids=keys(id,url,apply,company,title)
  if(/closed|expired|applied|dismiss|reject|archiv|exclu|withdrawn|outside window/i.test(stage)){
   for(const key of ids)denied.add(key)
   continue
  }
  if(stage!=='Verified open'||clean(confidence)!=='high'||!clean(id)||!clean(source)||!clean(checked))continue
  if(![company,title,place].every(v=>clean(v)&&!/^(?:unknown|unconfirmed|verify|tbd|n\/a|not specified|company unconfirmed)\b/i.test(clean(v))))continue
  if(!destination(url)||!destination(apply)||!/\bOpen checked\b/i.test(proof)||!/^\d{1,3}(\.\d+)?$/.test(fit))continue
  const job=available.get(new URL(url).href)
  if(!job||job.needsReview||job.applied||pair(company,title)!==pair(job.company,job.title))continue
  if(review.some(other=>other!==r&&other[1]!=='Run'&&
    (other[7]===url||other[10]===id)&&!(time(other[0])<time(checked))))continue
  const score=Number(fit),at=time(checked),pub=time(published)
  const until=String(proof).match(/\bDeadline\s+([^|;]+)/i)?.[1]?.trim()
  const expires=Math.min(at+12*hour,pub+hours*hour,until?time(until):Infinity)
  if(!/\bOpen checked\s*[·|:-]?\s*\S.{8,}/i.test(proof))continue
  if(!(score>=cutoff&&score<=100&&pub<=at&&at<=now&&now<expires))continue
  if(data.savedAt?.Profile&&!(time(data.savedAt.Profile)<=at))continue
  candidates.push({ids,row:{...job,apply:new URL(apply).href,checked,published,score,expires,detail:proof,source,place}})
 }
 const out=[]
 for(const {ids,row} of candidates.sort((a,b)=>b.row.score-a.row.score||a.row.expires-b.row.expires)){
  if(ids.some(key=>denied.has(key)||seen.has(key)))continue
  ids.forEach(key=>seen.add(key))
  out.push(row)
 }
 return out
}
module.exports=ready
module.exports.verifiedFeed=(data,review,now)=>ready(data,review,now,true)
