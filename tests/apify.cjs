const fs=require('node:fs'),assert=require('node:assert/strict')
const html=fs.readFileSync('backend/northstar/api/account.html','utf8')
const js=fs.readFileSync('backend/northstar/api/account.js','utf8')
const fields={}
for(const [,id] of js.matchAll(/el\('(apify\w+)'\)/g)){
  assert.ok(html.includes('id="'+id+'"'),id)
  fields[id]={}
}
const display=Function('el','profile_key',js.slice(js.indexOf('function displayApify'),js.indexOf('async function apifyStatus'))+'return displayApify')(id=>fields[id],'test')
display({connected:true,profile_key:'test',message:'Testing',used:1.25,ceiling:4,reserved:1.5,checked:1,reset:2})
assert.equal(fields.apifyMeter.value,1.25)
assert.ok(fields.apifyBalance.textContent.includes('$2.500'))
display({connected:false,profile_key:'elsewhere'})
assert.equal(fields.apifyUsage.hidden,false)
display({connected:false,profile_key:'test'})
assert.equal(fields.apifyUsage.hidden,true)
assert.equal(fields.apifySetup.open,true)
console.log('Apify dashboard checks passed')

assert.equal(fields.apifyForm.hidden,false)
assert.equal(fields.apifySetup.hidden,false)
assert.equal(fields.apifyUnavailable.hidden,true)
assert.ok(html.indexOf('Connect and start scans')<html.indexOf('Manage tokens on Apify'))
const status=Function('el','profile_key','request','location','displayApify','let apifyTimer;'+js.slice(js.indexOf('async function apifyStatus'),js.indexOf("el('apifyRetry').onclick"))+'return apifyStatus')(id=>fields[id],'test',async()=>{throw Error('Not Found')},{host:'127.0.0.1:8102'},display)
status().then(()=>{
  assert.equal(fields.apifyForm.hidden,true)
  assert.equal(fields.apifySetup.hidden,true)
  assert.equal(fields.apifyUnavailable.hidden,false)
  assert.equal(fields.apifyCode.textContent,'test')
  assert.ok(fields.apifyStatus.textContent.includes('8102'))
  console.log('Older server and existing-token controls passed')
})
