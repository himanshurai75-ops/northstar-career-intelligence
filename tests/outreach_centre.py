"""Exercise the real dashboard with synthetic records and a sealed mock transport."""
import tempfile,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'backend/northstar/api'
mock="""<script>
const key='a'.repeat(32)
window.onerror=(m,s,l)=>document.title='ERROR '+m+' '+l
window.onunhandledrejection=e=>document.title='ERROR '+e.reason
const role={title:'Head of Hospital Operations',company:'Test Hospital',location:'Mumbai',url:'https://example.org/job/1'}
const post={author_name:'Anita Rao',post_text:'We are hiring a Head of Operations in healthcare in Mumbai. DM me.',posted:new Date().toISOString(),url:'https://www.linkedin.com/feed/update/urn:li:activity:1234567890123456789/'}
window.confirm=()=>true
const writes=[]
window.fetch=async (u,opt)=>{
 if(opt.method==='PUT'||opt.method==='POST')writes.push([u,opt.body])
 const path=u.split('/v1/')[1]
 const value={
 linkedin:{notes:{},proof:['Managed clinics'],sources:[]},
 leads:{items:[{...post,id:'abc',evidence:post.post_text},{...post,url:post.url.replace('1234','4321'),stage:'Contacted'}]},
 'apify/leads':{items:[post,{...post,author_name:'Ravi',post_text:'We are hiring a Head of Operations in healthcare in Mumbai. No DMs. Email hr@example.org',url:post.url.replace('1234','8765')}]},
 profile:{name:'Example',locations:['Mumbai'],skills:[],roles:['Head'],functions:['Operations'],industries:['Healthcare'],arrangements:[],years:26,leadership:17},
 opportunities:{sources:[],jobs:[{...role,active:true,published:new Date().toISOString(),score:86,coverage:85,dimensions:{Function:{fraction:1,reason:'Operations'}}}]},
 alerts:{items:[role,{...role,url:'https://www.naukri.com/job-1234567',company:'Clinic',title:'Hospital Operations Manager'},{...role,url:'https://example.org/engineer',title:'Software Engineering Manager'}]},
 applications:{items:[{...role,url:'https://indeed.com/viewjob?jk=test',company:'B',id:1,changed:'2026-01-01',stage:'Applied'}]},
 'analytics/summary':{tables:{Source:[['Source','Applied'],['Indeed',1]],Schedule:[[],['Indeed','Weekly','','','Upcoming','','Friday']],Activity:[['Time']]}}
 }[path]||{items:[]}
 return {ok:true,json:async()=>({profile_key:key,...value})}
}
setTimeout(async()=>{
if(document.title.startsWith('ERROR'))return
const check=(v,msg)=>{if(!v)throw Error(msg)}
const focus=document.querySelector('#nsFocus')
const cards=[...focus.querySelectorAll('article')]
check(cards.length===2,'cards '+focus.textContent.slice(0,100))
const card=cards.find(c=>c.textContent.includes('Anita'))
check(card.querySelector('textarea').value.includes('Hi Anita'),'dm')
check(!cards.find(c=>c!==card).innerText.includes('LinkedIn DM'),'no DM')
check(focus.innerText.indexOf('FREE DISCOVERY')<focus.innerText.indexOf('APIFY'),'order')
const button=(c,l)=>[...c.querySelectorAll('button')].find(e=>e.textContent===l)
await button(card,'Mark contacted').onclick({currentTarget:button(card,'Mark contacted')})
check(writes.some(([p,v])=>p.endsWith('leads/abc')&&v.includes('Contacted')),'contact')
button(cards.find(c=>c!==card),'Review & tailor').click()
await new Promise(r=>setTimeout(r,80))
check(!document.querySelector('#linkedin').hidden&&document.querySelector('#liBody textarea'),'edit')
signedOut()
check(!focus.textContent,'clear')
document.title='PASS'
},500)
</script>"""
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.html'
 page=(root/'account.html').read_text('utf8').replace('/account.css',(root/'account.css').as_uri()).replace('<script src="/account.js" defer></script>',mock).replace('</body>','<script src="'+(root/'account.js').as_uri()+'"></script></body>')
 p.write_text(page,'utf8')
 run=subprocess.run([r'C:\Program Files\Google\Chrome\Application\chrome.exe','--headless','--disable-gpu','--disable-background-networking','--no-first-run','--disable-extensions','--user-data-dir='+d+'/user','--virtual-time-budget=1800','--dump-dom',p.as_uri()],capture_output=True,timeout=30)
 html=run.stdout.decode('utf8','replace')
 print(html.split('<title>')[-1].split('</title>')[0][:150] or run.stderr[:300])
 assert '<title>PASS</title>' in html

