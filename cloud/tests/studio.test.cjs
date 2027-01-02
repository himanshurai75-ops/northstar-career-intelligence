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

test('hiring signals require recent evidence, a unique post and a relevant invitation',()=>{
 const now=Date.parse('2027-01-02T10:00:00+05:30')
 const p={roles:'Head of Operations',exclude:'Engineering'}
 const r={title:'Head of Operations',date:'2027-01-02 09:00 IST',detail:'LI feed | 3h | Example | India | We are hiring a Head of Operations',url:'https://www.linkedin.com/feed/update/urn:li:activity:123456789012345/'}
 const matches=(rows,tracked=[])=>kit.hiringSignals(rows,p,tracked,now)
 assert.deepEqual(matches([r,r]),[r])
 const copy={...r,title:'We are hiring | Head of Operations at Example Healthcare Mumbai, India, full time'}
 assert.deepEqual(matches([copy,{...copy,url:'https://www.linkedin.com/feed/update/urn:li:activity:123456789012346/'}]),[copy])
 assert.deepEqual(matches([{...r,title:'#OpenToWork Operations Leader'}]),[])
 assert.deepEqual(matches([{...r,title:'#hiring Nurse Practitioner\n\nWe support operations managers'}]),[])
 assert.deepEqual(matches([r],[{company:'Example',title:r.title}]),[])
 assert.deepEqual(matches([r],[{url:'https://www.linkedin.com/posts/example_activity-123456789012345-foo'}]),[])
 for(const patch of [{detail:'We are hiring'}, {date:'2026-12-10 08:00'}, {title:'Engineering roles'}, {detail:'LI feed | 3h | open to work, who is hiring?'},{needsReview:true},{published:'2027-01-03T10:00:00Z'}]){
  assert.deepEqual(matches([{...r,...patch}]),[])
 }
})
