const test=require('node:test'),assert=require('node:assert/strict')
const {header,plan}=require('../lib/network.cjs')
require('../public/network.js')
const {same,profile,draft,latest}=global.NorthstarNetwork
const input={contact:crypto.randomUUID(),event:crypto.randomUUID(),previous:'',values:['Clinic','Test','','Head','Research','','LinkedIn DM','','','No','','','','']}
test('contact identity, channel permissions and drafts',()=>{
 const v=input.values.slice()
 assert.ok(same(v,[' clinic ','TEST']))
 assert.match(draft(v,{name:'Sample Owner',skills:'Team leadership'}),/Team leadership.*\n\nSample Owner$/)
 assert.doesNotMatch(draft(v),/Sample Owner/)
 assert.equal(profile('https://linkedin.com.example.org/in/test'),'')
 assert.equal(profile('https://in.linkedin.com/in/test/?x=1'),'https://www.linkedin.com/in/test')
 v[6]='WhatsApp';v[8]='+919999999999'
 assert.match(draft(v),/May I share/)
 assert.equal(plan([header],{...input,values:v}).code,400)
 v[9]='Yes'
 assert.ok(plan([header],{...input,values:v}).row)
})
test('revision history rejects stale writes and tolerates reordering',()=>{
 const rows=[header,plan([header],input).row]
 const edit={...input,previous:input.event,event:crypto.randomUUID()}
 const next=plan(rows,edit).row
 assert.deepEqual(latest([next,rows[1]]),[next])
 assert.equal(plan([...rows,next],{...edit,event:crypto.randomUUID()}).code,409)
 assert.equal(plan([['wrong']],input).code,409)
})
