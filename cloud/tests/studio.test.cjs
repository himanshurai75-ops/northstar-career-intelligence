const test=require('node:test'),assert=require('node:assert/strict'),zip=require('fflate'),kit=require('../public/kit')
test('evidence and Word export preserve source and escape text',()=>{
 const cv='Example Person\nLucknow\nEXPERIENCE\nLed a team of 30 in telehealth, improving service delivery & quality.\n• One\n• Two\n• Three'
 const a=kit.compare('Need service delivery, telehealth and SQL',cv)
 assert.deepEqual(a.missing,['sql'])
 assert.equal(a.evidence.length,1)
 for(const template of ['ATS','Executive','Compact']){
  const pack=kit.compose('Head','Sample',cv,'Example Person',a,'Review',template)
  assert.ok(!pack.Resume.includes('SQL'))
  assert.ok(pack.Resume.includes('Led a team'))
  assert.equal(pack.Resume.includes('Three'),template!=='Compact')
  const buf=kit.docx(pack.Resume,zip,template)
  const content=zip.strFromU8(zip.unzipSync(buf)['word/document.xml'])
  assert.match(content,/&amp;/)
  assert.match(kit.email('','Role',pack.Outreach,{'sample.docx':buf}),/X-Unsent: 1/)
 }
 assert.throws(()=>kit.email('a@example.org\nBcc: b@example.org','Role','Text',{}))
})
test('focus honours exclusions while keeping all raw leads',()=>{
 const rows=[{title:'Software Engineer',score:95},{title:'Head of Operations',company:'Healthcare'}]
 const out=kit.prioritize(rows,{roles:'Head of Operations',industries:'Healthcare',exclude:'Engineering'})
 assert.equal(out[0].title,'Head of Operations')
 assert.equal(out[1].priority,0)
 assert.equal(rows[0].priority,undefined)
})

test('a senior title alone cannot outrank matching operations work',()=>{
 const rows=[{title:'Director Sales, BFSI'},{title:'Director of Clinical Operations'}]
 const out=kit.prioritize(rows,{roles:'Head of Operations, Director',industries:'BFSI, Telehealth',exclude:'Pure sales'})
 assert.equal(out[0].title,'Director of Clinical Operations')
 assert.equal(out[1].priority,0)
})
test('multi-role digest subjects stay out of profile focus',()=>{
 const jobs=[{title:'COO at Example. 27 more Associate Director,healthcare operations jobs'}]
 assert.equal(kit.prioritize(jobs,{roles:'Director, Operations'})[0].priority,0)
})
test('ambiguous email titles cannot enter profile focus',()=>{
 const [row]=kit.prioritize([{title:'Head of Operations',needsReview:true,score:100}],{roles:'Head of Operations'})
 assert.equal(row.priority,0)
})
