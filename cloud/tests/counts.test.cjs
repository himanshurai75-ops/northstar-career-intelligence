const test=require('node:test'),assert=require('node:assert/strict')
require('../public/pipeline.js')
const {ready,time,distinct}=global.NorthstarCounts
const now=Date.parse('2027-01-02T06:30:00Z')
const row={score:85,checked:'2027-01-02 11:00 IST',published:'2027-01-01T22:00:00+05:30',
 company:'Example',title:'Operations director',place:'Delhi',source:'Employer',
 url:'https://example.org/jobs/123',apply:'https://example.org/apply/123',expires:now+50000}
test('same readiness gate on both hosts, including Indian time and deduplication',()=>{
 assert.equal(time(row.checked),now-3600000)
 assert.equal(ready([row,{...row,score:95}],now)[0].score,95)
 assert.equal(ready([row,{...row,score:95}],now).length,1)
 for(const bad of [{checked:''},{published:null},{published:'2026-12-30 12:00'},{checked:'2027-01-02 00:00'},{checked:'2027-01-02 13:00'},{score:84},{apply:'https://example.org/jobs'},{source:''},{expires:now},{place:'Unknown'}])
  assert.equal(ready([{...row,...bad}],now).length,0,JSON.stringify(bad))
 assert.equal(ready([row],now,90).length,0)
 assert.equal(ready([row],now,85,10).length,0)
 assert.equal(distinct([row,{...row,url:row.url+'?utm_campaign=abc'}]).length,1)
})
test('audit keeps missing agents visible and does not pass an incomplete run',()=>{
 const rows=global.NorthstarPipeline.audit(Array.from({length:16},(_,i)=>'Role '+i),
 [{agent:'01',module:'Role 1',date:row.checked,status:'Completed'},{agent:'01',module:'Role 1',date:'2027-01-02 11:10',status:'Working'}],now)
 assert.equal(rows.length,16)
 assert.match(rows[1].status,/unconfirmed/)
 assert.equal(rows.filter(r=>!r.date).length,15)
})

test('verified feed uses the same evidence as Ready with a lower fit floor',()=>{
 const gate=require('../lib/ready.cjs')
 const job={...row,id:'example'}
 const d={settings:{Board:{hours:72,threshold:85}},jobs:[job],applications:[],archive:[],saved:[]}
 const evidence=[row.checked,'Verified open',row.company,row.title,row.place,'80','Open checked | Employer form present',row.url,row.published,row.source,job.id,row.apply,'High']
 assert.equal(gate.verifiedFeed(d,[evidence],now).length,1)
 assert.equal(gate(d,[evidence],now).length,0)
 assert.equal(gate.verifiedFeed(d,[evidence],now+12*3600000).length,0)
 for(const [i,v] of [[1,'Review'],[5,'79'],[6,''],[11,''],[12,'Low']]){
  const bad=[...evidence];bad[i]=v
  assert.equal(gate.verifiedFeed(d,[bad],now).length,0)
 }
 assert.equal(gate.verifiedFeed({...d,applications:[{...job,status:'On Hold'}]},[evidence],now).length,0)
})

test('conditional triggers, queues, missing records and older results stay distinct',()=>{
 const {describe,supervisor}=global.NorthstarCounts
 assert.match(describe({agent:'12'}).trigger,/offer/)
 assert.match(describe({agent:'03'},true).trigger,/branding/)
 assert.match(describe({agent:'01'}).label,/Missing/)
 assert.match(describe({agent:'08',pending:1}).label,/Queued/)
 assert.match(describe({agent:'09',date:'2026-12-01',status:'Blocked'},false,now).label,/Last known/)
 const core=['01','02','04','05','06','13','15'].map(agent=>({agent,at:'2027-01-02T07:04Z',slot:'2027-01-02T07:00Z',outcome:'accepted'}))
 assert.equal(supervisor([]),null)
 assert.equal(supervisor(core).outcome,'Core stages complete')
 assert.equal(supervisor([...core,{...core[0],slot:'2027-01-02T09:00Z'}]).outcome,'Core stages incomplete')
 assert.equal(supervisor([...core.slice(1),core[1]]).outcome,'Core stages incomplete')
})
