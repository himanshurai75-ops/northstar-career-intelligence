"""Exercise the real dashboard with synthetic records and a sealed mock transport."""
import tempfile,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'backend/northstar/api'
mock="""<script>
const key='a'.repeat(32)
window.onerror=(m,s,l)=>document.title='ERROR '+m+' '+l
window.onunhandledrejection=e=>document.title='ERROR '+e.reason
const role={title:'Head of Hospital Operations',company:'Test Hospital',location:'Mumbai',url:'https://example.org/job/1'}
window.fetch=async u=>{
 const path=u.split('/v1/')[1]
 const value={
 profile:{name:'Example',locations:['Mumbai'],skills:[],roles:['Head'],functions:['Operations'],industries:['Healthcare'],arrangements:[],years:26,leadership:17},
 opportunities:{sources:[],jobs:[{...role,first_seen:new Date().toISOString(),active:true,published:new Date().toISOString(),score:86,coverage:85,dimensions:{Function:{fraction:1,reason:'Operations'}}}]},
 alerts:{items:[role,{...role,url:'https://www.naukri.com/job-1234567',company:'Clinic',title:'Hospital Operations Manager'},{...role,url:'https://example.org/engineer',title:'Software Engineering Manager'}]},
 applications:{items:[{...role,url:'https://indeed.com/viewjob?jk=test',company:'B',id:1,changed:'2026-01-01',stage:'Applied'}]},
 'analytics/summary':{tables:{Source:[['Source','Applied'],['Indeed',1]],Schedule:[[],['Indeed','Weekly','','','Upcoming','','Friday']],Activity:[['Time']]}}
 }[path]||{items:[]}
 return {ok:true,json:async()=>({profile_key:key,...value})}
}
setTimeout(()=>{
if(document.title.startsWith('ERROR'))return
const check=(v,msg)=>{if(!v)throw Error(msg)}
check(document.querySelectorAll('#nsSnapshot article').length===3,'period cards')
check(document.querySelector('#nsSnapshot dd').textContent==='1','today count')
check(document.querySelector('#nsSnapshot').offsetHeight>0,'visible')
const btns=()=>[...document.querySelectorAll('#nsStats button')]
check(btns()[0]?.innerText.startsWith('2'),'review')
check(btns()[1].innerText.startsWith('1'),'priority')
check(document.querySelectorAll('#nsRows article').length===2,'duplicate or exclusion')
btns()[3].click()
check(document.querySelector('#nsRows').innerText.includes('Indeed'),'application')
document.querySelector('[data-view=editor]').click()
check(document.querySelector('#desk').hidden,'navigate')
signedOut()
check(!document.querySelector('#nsRows').textContent,'clear')
check(!document.querySelector('#nsSnapshot').textContent,'clear summary')
document.title='PASS'
},500)
</script>"""
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test.html'
 page=(root/'account.html').read_text('utf8').replace('/account.css',(root/'account.css').as_uri()).replace('<script src="/account.js" defer></script>',mock).replace('</body>','<script src="'+(root/'account.js').as_uri()+'"></script></body>')
 p.write_text(page,'utf8')
 run=subprocess.run([r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe','--headless','--disable-background-networking','--no-first-run','--disable-extensions','--user-data-dir='+d+'/user','--virtual-time-budget=1800','--dump-dom',p.as_uri()],capture_output=True,timeout=30)
 html=run.stdout.decode('utf8','replace')
 print(html.split('<title>')[-1].split('</title>')[0][:150] or run.stderr[:300])
 assert '<title>PASS</title>' in html

