const fs=require('fs'),assert=require('node:assert/strict')
const main=fs.readFileSync('backend/northstar/api/account.js','utf8')
const js=fs.readFileSync('backend/northstar/api/linkedin.js','utf8')
const {postReview,telehealthLeadership,postMethods}=Function(main.slice(main.indexOf('function signalText'),main.indexOf('function classifyRow'))+js.slice(0,js.indexOf('window.postBoard='))+'return {postReview,telehealthLeadership,postMethods}')()
const sample='We are looking for an experienced #Head - #Telehealth in #Mumbai. Doctor management, scheduling, consultation delivery and patient experience. MBBS is an added advantage. Interested candidates can share their updated profiles via DM.'
for(const t of [sample,sample+' #Hiring','Seeking a Director of Telemedicine in Mumbai. Apply now.','Hiring: Virtual Care Lead - Mumbai']){
 assert(telehealthLeadership(t))
 assert.equal(postReview(t,{}),'')
}
for(const t of [sample+' Applications closed','I am looking for a job as Head of Telehealth','I have joined as Head of Telehealth','Hiring a software engineer in telehealth'])assert(postReview(t,{}))
console.log('Telehealth priority and negative checks passed')
