const fs=require('node:fs'),assert=require('node:assert/strict')
const js=fs.readFileSync('backend/northstar/api/account.js','utf8')
const update=Function('return '+js.slice(js.indexOf('function appliedUpdate'),js.indexOf('function markSaved')))()
const original={stage:'Interested',title:'Test',id:'record',changed:'time',revision:4,resume:'CV',letter:'Letter',attach:true,attach_letter:true,followup:'2026-12-21',message:'Draft',notes:'Retain'}
const next=update(original,'2026-12-14','profile')
const {id,changed,...fields}=original
assert.deepEqual(next,{...fields,stage:'Applied',applied:'2026-12-14',profile_key:'profile'})
assert.equal(original.stage,'Interested')
assert.equal(update(original,'','profile').applied,'')
console.log('Applied update and document preservation checks passed')
