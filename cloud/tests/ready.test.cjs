const test=require('node:test'), assert=require('node:assert/strict')
const ready=require('../lib/ready.cjs')
const now=Date.parse('2026-12-31T12:00:00+05:30')
const row=['2026-12-31 10:00:00','Verified open','Example','Director of Operations','Mumbai','88','Open checked · live employer form matches ID 42','https://example.org/jobs/42','2026-12-30T08:00:00+05:30','Employer','example:42','https://example.org/jobs/42/apply','High']
const job={company:row[2],title:row[3],url:row[7],status:'Verified open'}
const data={jobs:[job],saved:[],archive:[],applications:[],settings:{Board:{hours:72,threshold:85}}}
function edit(i,v){const copy=[...row];copy[i]=v;return copy}
test('ready requires dated open evidence, direct destination and profile fit',()=>{
 assert.equal(ready(data,[row],now)[0].score,88)
 for(const [i,v] of [[0,'2026-12-30 23:00:00'],[0,'2027-01-01 02:00:00'],[1,'Review only'],[2,''],[4,'Verify location'],[5,'84'],[5,'98%'],[6,'Apply button'],[6,row[6]+' | Deadline 2026-12-31 11:30'],[8,'2026-12-31 10:01'],[8,'2 days ago'],[8,'2026-12-27 06:00'],[10,''],[11,'https://example.org/careers'],[11,'javascript:void(0)'],[12,'Low']]){
  assert.deepEqual(ready(data,[edit(i,v)],now),[],String(v))
 }
 for(const Board of [{hours:24,threshold:85},{hours:72,threshold:90}])assert.deepEqual(ready({...data,settings:{Board}},[row],now),[])
 assert.deepEqual(ready({...data,savedAt:{Profile:'2026-12-31 11:00:00'}},[row],now),[])
})
test('shortlists stay actionable, decisions, closures and newer doubts suppress the lead',()=>{
 assert.equal(ready({...data,jobs:[],saved:[{...job,status:'Shortlisted'}]},[row],now).length,1)
 for(const field of ['archive','applications'])assert.deepEqual(ready({...data,[field]:[{...job,url:'https://example.org/other/42'}]},[row],now),[])
 for(const extra of [{applied:'2026-12-30'},{needsReview:true}])assert.deepEqual(ready({...data,jobs:[{...job,...extra}]},[row],now),[])
 const newer=edit(1,'Review only');newer[0]='2026-12-31 11:00:00'
 assert.deepEqual(ready(data,[row,newer],now),[])
 assert.deepEqual(ready(data,[row,edit(1,'Closed')],now),[])
})
test('multiple boards for a single role yield one actionable card with highest score',()=>{
 const other=edit(7,'https://other.example/jobs/123');other[5]='96';other[10]='other:123'
 const rows=ready({...data,jobs:[job,{...job,url:other[7]}]},[row,other],now)
 assert.deepEqual(rows.map(r=>r.score),[96])
})
