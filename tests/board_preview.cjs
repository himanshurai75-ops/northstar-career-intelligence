// Exercise Agent 13 offline. No browser, network, live accounts or disk storage.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const source = fs.readFileSync('backend/northstar/api/board.js','utf8').replace(/\r\n/g,'\n')
const example = {as_of:'2026-12-28T12:00:00Z',preview:true,counts:{},events:[],coverage:[],
  rows:['Alpha','Beta','Gamma'].map((company,i)=>({identity:'key'+i,company,title:'Role '+i,
    source:'Source '+i,lane:'review',url:'https://example.org/'+i}))}
let snapshot=example
if(process.argv[2]){
  const html=fs.readFileSync(process.argv[2],'utf8').replace(/\r\n/g,'\n')
  assert.ok(html.includes(source.trim()),'Exported board differs from source')
  snapshot=JSON.parse(html.split('window.northstarSnapshot=')[1].split(';\n/* Northstar')[0].trim())
  assert.equal(snapshot.rows.filter(x=>x.lane==='applications').length,31)
  assert.equal(snapshot.rows.filter(x=>x.lane==='review').length,6)
}
const memory=new Map()
const storage={getItem:k=>memory.get(k),setItem:(k,v)=>memory.set(k,v)}
function element(tag){
  return {tag,children:[],textContent:'',append(...v){this.children.push(...v)},
    replaceChildren(...v){this.children=v},scrollIntoView(){},setAttribute(k,v){this[k]=v}}
}
function boot(store=storage){
  const root=element('main')
  const document={getElementById:id=>{assert.equal(id,'jobBoard');return root},
    createElement:element,createTextNode:text=>({...element('text'),textContent:text})}
  const window={northstarSnapshot:structuredClone(snapshot)}
  Function('document','window','localStorage',source)(document,window,store)
  const flatten=n=>[n,...n.children.flatMap(flatten)]
  const find=f=>flatten(root).filter(f)
  const click=t=>{
    const button=find(x=>x.tag==='button'&&x.textContent===t)[0]
    assert.ok(button,'Missing '+t)
    button.onclick()
  }
  const shows=t=>find(x=>x.textContent===t).length>0
  return {find,click,shows}
}
const count=lane=>snapshot.rows.filter(x=>x.lane===lane).length
const first=snapshot.rows.find(x=>x.lane==='review')
let ui=boot()
for(const [tab,lane] of Object.entries({'Job feed':'feed','Hiring signals':'signals',
    'Shortlisted':'saved','Applications':'applications','Outreach':'outreach','Review queue':'review'})){
  ui.click(tab)
  assert.ok(ui.shows(count(lane)+' of '+count(lane)+' records'),tab)
}
for(const name of ['Settings','Activity','Overview','Review queue']){
  ui.click(name)
  assert.ok(ui.find(x=>x.tag==='h1'&&x.textContent===name).length)
}
const search=ui.find(x=>x.type==='search')[0]
search.value=first.company
search.oninput()
assert.ok(ui.shows('1 of '+count('review')+' records'))
ui.click('Reset')
const filters=ui.find(x=>x.type==='checkbox')
for(const item of filters.slice(0,2)){item.checked=true;item.onchange()}
const sources=[...new Set(snapshot.rows.filter(x=>x.lane==='review').map(x=>x.source))].slice(0,2)
const found=snapshot.rows.filter(x=>x.lane==='review'&&sources.includes(x.source)).length
assert.ok(ui.shows(found+' of '+count('review')+' records'))
ui.click('Reset')
ui.click('Shortlist in preview')
assert.equal(memory.size,1)
ui=boot()
ui.click('Shortlisted')
assert.ok(ui.shows(first.company)&&ui.shows('1 of 1 records'))
ui.click('Undo preview')
assert.ok(ui.shows(first.company))
ui=boot()
ui.click('Shortlisted')
assert.ok(ui.shows('0 of 0 records'))
ui=boot({getItem(){throw Error()},setItem(){throw Error()}})
ui.click('Shortlist in preview')
assert.ok(ui.shows('Preview changes will last only until this page is closed.'))
console.log('PASS 9 sections, counts, search, multi-select, reset, shortlist, reinitialization, undo and unavailable storage')

