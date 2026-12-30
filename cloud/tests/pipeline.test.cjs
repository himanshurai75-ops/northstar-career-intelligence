const test=require('node:test'),assert=require('node:assert/strict')
require('../public/pipeline.js')
const {bucket,due,csv,audit}=global.NorthstarPipeline
test('pipeline groups and deadlines',()=>{
 assert.deepEqual(['Shortlisted','Applied','Interview','Accepted','Rejected','On Hold'].map(bucket),[0,1,2,3,4,5])
 for(const stage of ['Withdrawn','Rejected','Accepted','Window closed → Outreach'])assert.equal(due({stage,follow:'2026-01-01'},'2026-01-01'),false)
 assert.ok(due({stage:'Interview',follow:'2026-01-01'},'2026-01-01'))
 assert.match(csv([{company:'=2+2',title:'a"b'}]),/"'=2\+2","a""b"/)
})
test('mismatched agent roles and start records do not establish completion',()=>{
 const result=audit(['Supervisor','Profile Intelligence'],[{agent:'00',module:'Supervisor',date:'2026-12-29',status:'Working'},{agent:'01',module:'Planner',status:'Completed'}])
 assert.match(result[0].status,/unconfirmed/)
 assert.equal(result[1].status,'No matching event')
 assert.match(result[1].detail,/Planner/)
})