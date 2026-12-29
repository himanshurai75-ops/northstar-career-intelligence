// Only inspect rendered posts while the user browses. No navigation, clicks, cookies or background fetches.
function relevant(t){
  const s=t.normalize('NFKC').toLowerCase()
  return /\b(hiring|looking for|join (our|my) team|open position|vacancy|recruiting|seeking|referrals welcome)\b/.test(s)&&
    /\b(health ?care|healthtech|health tech|digital health|hospitals?|clinics?|telehealth|diagnostics|wellness|patient care)\b/.test(s)&&
    /\b(head|manager|director|lead|chief|coo|vp|avp|vice president)\b/.test(s)&&
    /\b(operations?|ops|cx|customer experience|customer success|service delivery|patient experience|clinic management|hospital administration|city head|business head|unit head)\b/.test(s)&&
    !/\b(open to work|seeking opportunities|new job|looking for a job|joined as|not hiring|hiring freeze|real estate|software engineer|no longer accepting|applications closed)\b/.test(s)
}
function permalink(raw){
  try{
    const u=new URL(raw)
    if(u.origin==='https://www.linkedin.com'&&!u.username&&!u.password&&/^\/(?:posts\/[\w%.-]+(?:activity|share|ugcPost)-\d{10,22}(?:-[\w-]+)?|feed\/update\/urn:li:(?:activity|share|ugcPost):\d{10,22})\/?$/.test(u.pathname))return u.origin+u.pathname
  }catch{}
}
const seen=new Set(),marks=new WeakMap()
function scan(){
  if(document.hidden||!/^\/(feed|posts|search\/results\/content)(\/|$)/.test(location.pathname))return
  const cards=[...document.querySelectorAll('main [role="listitem"],main article,main .feed-shared-update-v2')]
    .filter(c=>c.querySelector('button[aria-label*="menu for post"],.update-components-text')||c.innerText.trim().startsWith('Feed post'))
  for(const card of cards){
    const bounds=card.getBoundingClientRect()
    if(!bounds.width||bounds.bottom<=0||bounds.top>=innerHeight)continue
    const body=card.querySelector('.update-components-text')||[...card.querySelectorAll('p')].find(p=>relevant(p.innerText))
    if(!body||!relevant(body.innerText))continue
    const text=body.innerText.trim().slice(0,5000)
    const age=card.innerText.slice(0,650).match(/\b(\d{1,3})([mhd])\s*[\u2022\u00b7]/i)
    if(!age)continue
    const minutes=(Number(age[1])+1)*({m:1,h:60,d:1440}[age[2].toLowerCase()])
    if(minutes>4320)continue
    const url=[...card.querySelectorAll('a[href]')].filter(a=>!body.contains(a)&&a.querySelector('time')).map(a=>permalink(a.href)).find(Boolean)||
      (card===cards[0]&&permalink(location.href))
    if(!url||/\u2026\s*(?:more|see more)\s*$/i.test(text)){
      if(!marks.has(card)){
        const hint=document.createElement('small')
        hint.textContent='Northstar match candidate. Open the original post and expand its text for screening.'
        hint.style.cssText='display:block;color:#006355;background:#e6f6f2;padding:10px'
        body.after(hint);marks.set(card,hint)
      }
      continue
    }
    if(seen.has(url)||!chrome.runtime.id)continue
    seen.add(url)
    chrome.runtime.sendMessage({kind:'ns-candidate',url,text,posted:new Date(Date.now()-minutes*60000).toISOString()})
      .then(r=>{if(!r?.connected)seen.delete(url)}).catch(()=>seen.delete(url))
  }
}
if(typeof document!=='undefined'){setInterval(scan,4000);scan()}
