const el=id=>document.getElementById(id), tabs=[...document.querySelectorAll('[data-page]')]
let data,page='jobs',seq=0,expiry
function render(){
 if(!data)return
 for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.page===page))
 const needle=el('search').value.toLowerCase().trim(),rows=data[page].filter(r=>Object.values(r).join(' ').toLowerCase().includes(needle))
 el('count').textContent=rows.length+' records · '+(page==='jobs'?'Review leads only. Check original dates and eligibility.':'Workbook snapshot')+' · IST'
 const list=el('list');list.replaceChildren()
 for(const r of rows){
  const box=document.createElement('article')
  function put(tag,text){if(!text)return;const n=document.createElement(tag);n.textContent=text;box.append(n);return n}
  put('small',[r.status,r.date].filter(Boolean).join(' · '))
  put('h2',r.title);put('strong',[r.company,r.place].filter(Boolean).join(' · '));put('p',r.detail)
  if(r.url){const a=put('a','View listing ↗');a.href=r.url;a.target='_blank';a.rel='noopener noreferrer'}
  list.append(box)
 }
}
function lock(msg,login){
 data=null;el('home').hidden=el('out').hidden=true;el('gate').hidden=false
 el('list').replaceChildren();el('summary').textContent=el('search').value=el('count').textContent=''
 el('notice').textContent=msg;el('login').hidden=!login
}
async function load(){
 const i=++seq
 try{
  const r=await fetch('/api/board',{cache:'no-store'})
  if(i!==seq)return
  if(r.status===403){
   const info=await r.json()
   if(i===seq&&info.error==='domain'&&/^https:\/\/[a-z0-9.-]+$/.test(info.origin))return location.replace(info.origin+'/')
   return
  }
  if(r.status===503)return lock('Private access setup is pending. No personal records are displayed.',false)
  if(r.status===401)return lock(location.search.includes('denied')?'Access was declined. Use the authorised Google account.':'Sign in with your authorised Google account to read your Northstar workbook.',true)
  if(!r.ok)throw Error()
  const next=await r.json();if(i!==seq)return
  data=next;el('home').hidden=el('out').hidden=false;el('gate').hidden=true
  el('summary').textContent=data.last||'No recent supervisor report available.'
  render();clearTimeout(expiry);expiry=setTimeout(()=>{lock('Checking access…',false);load()},300000)
 }catch{if(i===seq)lock('Workbook unavailable. Reload to retry.',true)}
}
for(const b of tabs)b.onclick=()=>{page=b.dataset.page;el('search').value='';render()}
el('search').oninput=render;el('refresh').onclick=load
el('out').onclick=async()=>{++seq;clearTimeout(expiry);lock('Signing out…',false);try{if(!(await fetch('/api/board?logout',{method:'POST'})).ok)throw Error();location.replace('/')}catch{lock('Sign-out failed. Reload and retry.',false)}}
window.addEventListener('pagehide',()=>{++seq;clearTimeout(expiry);lock('Checking access…',false)})
window.addEventListener('pageshow',load)
