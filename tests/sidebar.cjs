const assert=require('node:assert/strict'),fs=require('node:fs')
const read=name=>fs.readFileSync(name,'utf8').replace(/\r\n/g,'\n')
const dir='backend/northstar/api/'
const page=read(dir+'account.html')
const all=[...page.matchAll(/<button type="button" data-view="(\w+)"(?: data-page="(\w+)")?/g)]
assert.equal(all.filter(x=>x[2]).length,9)
for(const [,id] of all)assert.ok(page.includes('id="'+id+'"'))
function make(tag,cls,text){
  return {tag,cls,text,dataset:{},children:[],setAttribute(k,v){this[k]=v},
    append(...n){this.children.push(...n)},replaceChildren(){this.children=[]},
    focus(){},closest(){return null},querySelector(k){return this[k]??=make(k)}}
}
const nodes={},get=k=>nodes[k]??=make('div')
const nav=get('tabs'),buttons=all.map(([,view,page])=>Object.assign(make('button'),{dataset:{view,page}}))
nav.querySelectorAll=s=>s==='button'?buttons:[]
const doc={getElementById:get,body:{classList:{toggle(){}}},addEventListener(){},querySelector(){return null}}
const win={},media={matches:false,addEventListener(k,f){this.switch=f}}
const code=read(dir+'sidebar.js')
Function('window','document','matchMedia','Option',code)(win,doc,()=>media,function(t,v){this.value=v})
const ui=win.nsMenu
assert.equal(nav.inert,false)
media.matches=true;media.switch();assert.equal(nav.inert,true)
get('navToggle').onclick();assert.equal(nav.inert,false)
ui.moved('jobBoard','activity');assert.equal(nav.inert,true)
assert.equal(buttons.filter(b=>b['aria-current']==='page').length,1)
let data={events:[{agent:'04',outcome:'claimed',active:true,until:new Date(Date.now()+60000).toISOString()},
 {agent:'05',outcome:'Working',at:'2020-01-01T01:00:00Z'},
 {agent:'06',outcome:'accepted',result:'Matches'}]}
if(process.argv[2]){
  const html=read(process.argv[2])
  assert.ok(html.includes(code.trim())&&html.includes(read(dir+'board.js').trim()))
  const snapshot=JSON.parse(html.split('window.northstarSnapshot=')[1].split(';\n/* Shared navigation')[0])
  assert.ok(snapshot.events.some(e=>e.agent==='14'))
  data.events.push(...snapshot.events)
}
ui.record({'11 Interview Coach':{'Practice':'Private answer'}})
const main=make('div')
ui.activity(main,data,make,t=>t)
const [summary,controls,rows]=main.children
assert.equal(summary.children[0].text,'1 working now')
assert.ok(rows.children.some(r=>r.children[2].text==='Last seen working'))
assert.ok(!JSON.stringify(rows).includes('Private answer'))
const select=controls.children[0]
assert.equal(select.children.length,17)
select.value='11';select.onchange()
assert.equal(rows.children.length,1)
assert.equal(rows.children[0].children[1].children[0].text,'Interview Coach')
ui.clear();assert.equal(ui.filter,'')
console.log('PASS sidebar, mobile menu, 16-agent activity, filters, live leases, stale state, session privacy')
