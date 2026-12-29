const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const read = name => fs.readFileSync('backend/northstar/api/'+name,'utf8').replace(/\r\n/g,'\n')
const html = read('account.html')
for (const ext of ['css','js']) {
  assert.ok(html.includes('/account.'+ext))
  for (const mod of ['board','sidebar']) {
    assert.ok(!html.includes('/'+mod+'.'+ext))
    assert.ok(read('account.'+ext).includes(read(mod+'.'+ext)))
  }
}
const root = {replaceChildren(...nodes){this.nodes=nodes}}
let status=404, view
const context = {
  profile_key:'owner',fromStorage:x=>x,pending:()=>false,closedStage:'Closed',
  deskQueue:()=>[{title:'Example',url:'https://example.org'}],vacancyClosed:()=>false,
  window:{nsMenu:{mark(_,page,counts){view={page,counts}},activity(_,data){assert.equal(data.events[0].agent,'05');assert.equal(data.events[1].agent,'04');assert.equal(data.events[2].agent,'13');assert.equal(data.events[3].module,'Cloud discovery')}}}, notice:{}, clearTimeout, setInterval(){},
  document:{getElementById:()=>root,createElement:()=>({append(){},setAttribute(){}})},
  request:async path=>{
    if(path==='cloud/inbox')return {profile_key:'owner',book:'Test',agentLog:{at:Date.now(),events:[{agent:'13'}]},runs:[{feeds:4,emails:2,leads:1}]}
    if(path==='board')throw Object.assign(Error('test'),{status})
    return {profile_key:'owner',items:[],tables:{Activity:[[],['2026-12-29 09:00:00','Apify run','Jobs','Done']]}}
  },
  visit:id=>{view=id}
}
vm.runInNewContext(read('board.js'),context)
async function check(){
  const board=context.window.northstarBoard
  await board.load()
  assert.equal(view.page,'home');assert.equal(view.counts.review,1);assert.equal(view.counts.feed,0);assert.equal(root.nodes[0].className,'jb-body')
  board.open('activity')
  await new Promise(resolve=>setImmediate(resolve))
  assert.equal(view.page,'activity');assert.equal(root.nodes[0].className,'jb-body')
  for(status of [401,403,500]){
    view=null
    await board.load()
    assert.equal(view,null)
    assert.match(root.nodes[0].textContent,/Board unavailable/)
  }
}
check().catch(e=>{console.error(e);process.exitCode=1})
