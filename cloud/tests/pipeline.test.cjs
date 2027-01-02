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
test('IST freshness and truthful run outcomes across both boards',()=>{
 const now=Date.parse('2026-12-31T07:30:00Z')
 const {runStatus}=global.NorthstarPipeline
 assert.equal(runStatus({date:'2026-12-31 10:59 IST',status:'Partial'},4,now),'Partial')
 assert.equal(runStatus({date:'2026-12-31 07:00:00',status:'Completed'},4,now),'Stale · Completed')
 assert.match(runStatus({date:'bad',status:'Completed'},4,now),/Time unconfirmed/)
 const event={module:'Supervisor',agent:'00',date:'2026-12-31 11:00 IST',status:'Started'}
 assert.match(audit(['Supervisor'],[event,{...event,date:'2026-12-31T05:00:00Z',status:'Completed'}],now)[0].status,/outcome unconfirmed/)
})
test('overnight pause does not raise a missed supervisor run',()=>{
 const last={date:'2026-12-30 20:58 IST',status:'Partial'}
 assert.equal(global.NorthstarPipeline.runStatus(last,4,Date.parse('2026-12-31T01:45Z')),'Partial')
 assert.equal(global.NorthstarPipeline.runStatus(last,4,Date.parse('2026-12-31T02:31Z')),'Stale · Partial')
})

test('a missing supervisor receipt is visible after the grace period, including overnight',()=>{
 const {missingSlot}=global.NorthstarPipeline
 const event={module:'Supervisor',agent:'00',runId:'NS-20261231-11-IST'}
 assert.equal(missingSlot([event],Date.parse('2026-12-31T13:44:00+05:30')),'')
 assert.equal(missingSlot([event],Date.parse('2026-12-31T13:45:00+05:30')),'2026-12-31 13:00')
 assert.equal(missingSlot([],Date.parse('2027-01-01T07:25:00+05:30')),'2026-12-31 21:00')
})

test('IST receipt gaps respect grace, pause, rollover and completed retries',()=>{
 const {coverageGaps}=global.NorthstarPipeline
 const event={agent:'00',module:'Supervisor',runId:'NS-20261231-17-IST',status:'Partial',detail:'Public posts started'}
 const at=t=>Date.parse(t+'+05:30')
 const gaps=coverageGaps([event],[],at('2026-12-31T17:59'))
 assert.ok(gaps.includes('Supervisor 2026-12-31 17:00 · start only'))
 assert.ok(!gaps.some(s=>s.includes('2026-12-31 17:15')))
 assert.ok(coverageGaps([],[],at('2026-12-31T18:00')).includes('Gmail 2026-12-31 17:15 · missing receipt'))
 assert.ok(!coverageGaps([],null,at('2026-12-31T18:00')).some(s=>s.startsWith('Gmail')))
 const next=coverageGaps([event,{...event,detail:'Checked 12 sources'}],[{date:'2026-12-31 17:18:00',finish:'2026-12-31 17:21:00',status:'Failed'}],at('2027-01-01T01:00'))
 assert.ok(!next.some(s=>s.includes('2026-12-31 17:')))
 assert.ok(next.some(s=>s.includes('2026-12-31 22:15')))
})

test('interrupted work and shifted receipt columns cannot count as completion',()=>{
 const {coverageGaps,runStatus}=global.NorthstarPipeline
 const now=Date.parse('2027-01-02T10:30:00+05:30')
 const job={agent:'00',module:'Supervisor',runId:'NS-20270102-09-IST',date:'2027-01-02 09:01',status:'Partial',detail:'Progress | 2 checked'}
 const bad={date:'2027-01-02 07:15',finish:'Partial',status:'656'}
 assert.match(runStatus(bad,10,now),/Invalid receipt/)
 assert.match(runStatus(job,4,now),/Progress saved/)
 const gaps=coverageGaps([job],[bad],now)
 assert.ok(gaps.includes('Supervisor 2027-01-02 09:00 · progress saved, final result missing'))
 assert.ok(gaps.includes('Gmail 2027-01-02 07:15 · incomplete or invalid receipt'))
 for(const finish of ['2027-01-02 07:14','2027-01-03 07:22','']){
  assert.match(runStatus({...bad,status:'Completed',finish},10,now),/Invalid receipt/)
 }
 const done={...job,detail:'Final | 2 checked, verification pending'}
 assert.equal(runStatus(done,4,now),'Partial')
 assert.ok(!coverageGaps([job,done],[bad,{...bad,status:'Partial',finish:'2027-01-02 07:23'}],now).some(g=>/2027-01-02 (07:15|09:00)/.test(g)))
})
