const fs=require('node:fs'),assert=require('node:assert/strict')
const src=fs.readFileSync('backend/northstar/api/account.js','utf8')
const part=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)))
const api=Function('items','vacancies','alertRows',
  part('const closedStage=', 'const stages=')+
  part('const hasApplied=', 'const due=')+part('const pending=', 'function folderButtons')+
  part('function listingKey(', 'function normalizeTrait')+
  part('const previewTag=', 'async function descriptionForSave')+
  'return {closureBody,fromStorage,forStorage,hasApplied,pending,listingPreview,closedStage}')(
  [],[{url:'https://example.com/job',apply:'https://example.com/apply',description:'Job description '.repeat(40)}],[])
const {closureBody,fromStorage,forStorage,hasApplied,pending,listingPreview,closedStage}=api
const row={id:'id',revision:3,stage:'To Apply',title:'Clinic Head',company:'Example',message:'My draft',notes:'Keep',attach:true,resume:'Existing',followup:'2026-12-31',jd:'Existing description'}
const saved=closureBody(row,'abc','Test')
assert.equal(saved.stage,closedStage)
assert.equal(saved.message,row.message)
assert.equal(saved.revision,3)
assert(!pending(saved)&&!hasApplied(saved))
assert.deepEqual(fromStorage(forStorage(saved)),saved)
assert(pending(fromStorage(forStorage({...saved,stage:'To Apply'}))))
assert.throws(()=>closureBody({...row,stage:'Applied'},'abc','Test'))
assert.throws(()=>closureBody({...row,applied:'2026-12-15'},'abc','Test'))
assert.match(closureBody({...row,message:''},'abc','Test').message,/Clinic Head role at Example has closed/)
assert.match(listingPreview({url:'https://example.com/apply?utm_ref=test'}),/^\[Listing preview/)
assert.equal(listingPreview({url:'https://example.com/other',title:'Health'}),'')
assert.equal(listingPreview({url:'https://example.com/other',description:'Operations'}),'')
console.log('Closure, draft retention, reopening and JD preview checks passed')
