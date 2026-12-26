const fs=require('fs'),assert=require('node:assert/strict')
const src=fs.readFileSync('backend/northstar/api/account.js','utf8')
const cut=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)))
const data={},els={},calls=[]
function element(tag,text=''){
 return {tag,text,children:[],value:'',append(...args){this.children.push(...args)},setAttribute(){},replaceChildren(...args){this.children=args}}
}
const el=id=>els[id]??=element(id)
el('roleScope').checked=true
const key='abc'
const jobs=[{title:'Head of Hospital Operations',company:'A',url:'https://example.org/job/1',active:true,verified:new Date().toISOString(),score:87,coverage:75,published:new Date().toISOString(),dimensions:{Function:{fraction:1,reason:'Operations'}}}]
const role=jobs[0]
data.opportunities={jobs}
data.alerts={items:[role,{title:'Hospital Operations Manager',url:'https://www.naukri.com/job-1234567'}, {...role,title:'Real estate manager',url:'https://example.org/x'},{...role,title:'Hospital Software Engineering Manager',url:'https://example.org/y'}]}
data['analytics/summary']={tables:{Source:[['Source','Applied'],['Indeed',1]],Schedule:[[],['Indeed','Weekly','','','Upcoming','','Friday']],Activity:[['Time']]}}
role.first_seen=new Date().toISOString()
data.alerts.items[0].received=role.first_seen
data.alerts.items.push({url:'https://www.linkedin.com/posts/example-activity-1234567890123456789',kind:'Post',received:role.first_seen,title:'Software Engineering Manager'})
const app={id:1,stage:'Applied',title:'Test',url:'https://indeed.com/viewjob?jk=123'}
const script=[
 cut('const sectors=', 'function selected('),cut('function leadershipMatch','function rememberScope'),
 cut('function signalText','function signalQuery'),cut('function recentVacancy', 'const stamp=iso'),
 cut('function listingKey','function explain('),cut('const hasApplied=', 'const knownApp='),
 'const picks=()=>Object.keys(sectors),feedback=[],dismissKeys=new Set(),currentProfile={roles:["Head of Operations"],functions:["Operations"],skills:["patient support"],locations:["Mumbai"],years:26,leadership:17},profile_key="abc",appReady=true,records=[app],closedStage="Closed";',
 'const syncApps=async()=>{},request=async p=>{calls.push(p);return {profile_key,...data[p]}},controls=()=>{},external=node;',
 cut('function action(', 'function canClose('),src.slice(src.indexOf('function deskSource(')).replace('return {load,clear,resetVerification}','return {load,clear,showDiscovery}'),
 ';return {desk,deskQueue,readiness}'
].join('\n')
const {desk,deskQueue,readiness}=Function('el','node','data','app','calls',script)(el,element,data,app,calls)
;(async()=>{
 desk.showDiscovery([{jobs:[
   {url:'https://example.org/1',first_seen:'2026-12-20T18:29:59Z'},
   {url:'https://example.org/2',first_seen:'2026-12-20T18:30:00Z'},
   {url:'https://example.org/1?utm_source=repeat',first_seen:'2026-12-21T00:00:00Z'},
   {url:'https://example.org/3',published:'2026-12-21T00:00:00Z'}
 ]},{},{},{}],[],Date.parse('2026-12-21T01:00:00Z'))
 assert.deepEqual(el('nsSnapshot').children[0].children.map(c=>c.children[2].children[0].children[1].text),[1,1,1])
 await desk.load()
 const cards=el('nsSnapshot').children[0].children
 assert.equal(cards.length,3)
 assert.deepEqual(cards.map(c=>c.children[2].children.map(row=>row.children[1].text)),[[2,1,0,0,1,'1 / 1'],[0,0,0,0,0,'—'],[2,1,0,0,1,'1 / 1']])
 data.alerts.items.pop()
 const buttons=el('nsStats').children
 assert.deepEqual(buttons.map(b=>b.children[0].text),[2,1,0,1,0,0,0,0])
 assert.equal(el('nsRows').children.length,2)
 buttons[3].onclick()
 assert.match(el('nsRows').children[0].children[0].text,/Indeed/)
 el('nsQuery').value='unknown';el('nsQuery').oninput()
 assert.equal(el('nsRows').children[0].tag,'p')
 const similar=deskQueue([jobs],[{...role,id:3,url:'https://another.org/job'}])[0]
 assert.equal(similar.similar.id,3);assert.equal(similar.priority,false)
 assert.equal(deskQueue([jobs],[role]).length,0)
 assert.equal(deskQueue([[],[{...role,url:'https://www.linkedin.com/posts/test',title:'Open to work in hospital operations'}]],[]).length,0)
 for(const title of ['Associate Manager - HR OPs','Associate Manager - Supply Chain']){
   assert.equal(deskQueue([[{...role,title,industry:'Healthcare',description:'operations'}]],[]).length,0)
 }
 const dimensions=Object.fromEntries(['Role','Skills','Location','Function','Industry','Experience'].map(k=>[k,{fraction:1,reason:'Match'}]))
 const eligible={...role,score:94,coverage:90,dimensions,location:'Mumbai, India',company:'Test Hospital Pvt Ltd',title:'Head of Operations'}
 const check=x=>readiness(deskQueue([[{...eligible,...x}]],[])[0])
 assert.equal(check({}),'')
 for(const x of [{score:89},{coverage:79},{location:'Canada'},{published:'2020-01-01'},{dimensions:{...dimensions,Pay:{fraction:0}}},{dimensions:{...dimensions,Location:{fraction:null}}}])assert.ok(check(x))
 const pair=deskQueue([[eligible],[{...eligible,company:'Test Hospital',title:'Operations Head',url:'https://www.linkedin.com/jobs/view/12345678'}]],[])
 assert.equal(pair.length,2)
 assert.ok(pair.every(x=>readiness(x)==='Possible duplicate'&&!x.priority))
 assert.equal(deskQueue([[{...eligible,url:'https://jobs.lever.co/example/abc/apply?ref=1'}]],[{url:'https://jobs.lever.co/example/abc'}]).length,0)
 assert.ok(!calls.includes('applications/prepare'))
 data.opportunities.jobs=Array.from({length:7},(_,i)=>({...eligible,company:'Test Hospital '+i,url:'https://example.org/job/'+(10+i)}))
 data['applications/description']={jd:'test '.repeat(10000)}
 data['applications/prepare']={jd:'test '.repeat(100),resume:'draft',letter:'letter'}
 global.localStorage={getItem:()=> 'Application ready'}
 await desk.load()
 assert.equal(calls.filter(p=>p==='applications/prepare').length,7)
 assert.equal(calls.filter(p=>p==='applications/description').length,11)
 assert.ok(!calls.includes('linkedin'))

 const li={...eligible,score:85,url:'https://www.linkedin.com/jobs/view/123456789/',easyApply:true,verified:new Date().toISOString(),description:'Healthcare operations '.repeat(30)}
 data.opportunities.jobs=[li]
 data.alerts.items=[]
 data.leads={items:[]}
 data['apify/leads']={items:[]}
 global.localStorage={getItem:k=>k.includes('assist')?'Application Copilot':null}
 async function checkPilot(patch,n){
   data.opportunities.jobs=[{...li,...patch}]
   calls.length=0
   await desk.load()
   assert.equal(calls.filter(p=>p==='applications/prepare').length,n)
   assert.equal(el('nsStats').children.at(-1).children[0].text,n)
 }
 await checkPilot({},1)
 for(const patch of [{score:84},{coverage:79},{easyApply:false},{easyApply:undefined},{published:''},{location:'Canada'},{active:false},{description:'position filled '.repeat(40)}])await checkPilot(patch,0)
 await checkPilot({easyApply:undefined,dimensions:undefined,active:undefined,description:'Healthcare operations patient support 10+ years '.repeat(18)},0)
 const find=(e,t)=>e.text===t?e:(e.children||[]).map(child=>find(child,t)).find(Boolean)
 el('nsStats').children.at(-2).onclick()
 const confirm=find(el('nsRows'),'I verified this job is open and offers Easy Apply')
 assert.ok(confirm)
 await confirm.onclick()
 assert.equal(calls.filter(p=>p==='applications/prepare').length,1)
 assert.equal(el('nsStats').children.at(-1).children[0].text,1)
 app.url=li.url
 await checkPilot({},0)
 console.log('Copilot threshold, missing data, closed, external, location and applied checks passed')
 delete global.localStorage
 delete data['analytics/summary']
 await desk.load()
 assert.equal(el('nsSnapshot').children[0].children.length,3)
 assert.match(el('nsSnapshot').children[1].text,/Each link/)
 desk.clear();assert.equal(el('nsSnapshot').children.length,0);assert.equal(el('nsRows').children.length,0)
 console.log('Command centre controls, filters, deduplication, exclusions and logout passed')
})()

