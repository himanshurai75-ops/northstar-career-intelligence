const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm')
const read=file=>fs.readFileSync(file,'utf8')
const feed=read('apps/feed-reader/feed.js'),li=read('backend/northstar/api/linkedin.js'),main=read('backend/northstar/api/account.js')
assert(main.replace(/\r/g,'').includes(li.replace(/\r/g,'')))
const {relevant,minutesOld,cardLink}=Function(feed+';return {relevant,minutesOld,cardLink}')()
const text='We’re hiring | Delivery Operations Manager in Bangalore. Send your CV today.'
const floor='We are hiring! Position: Floor Manager Hospital Lucknow. Experience: 3–5 years in hospital administration. Manage day-to-day hospital floor operations. Monitor patient care.'
assert(relevant(text));assert(relevant(floor));assert(!relevant('Open to work operations manager looking for work'))
assert.equal(minutesOld('2d •'),4320);assert(minutesOld('3d •')>4320);assert.equal(minutesOld('17 mins ago ·'),18)
assert.equal(minutesOld('unknown'),Infinity)
const id='1234567890123456789',url='https://www.linkedin.com/posts/example-share-'+id+'-ab/'
const card={getAttribute:()=>null,querySelectorAll:()=>[{href:url+'?tracking=x',compareDocumentPosition:()=>4}]}
assert.equal(cardLink(card,{contains:()=>false},false,''),url)
assert(!cardLink(card,{contains:()=>true},false,url))
assert.equal(cardLink({...card,getAttribute:()=> 'urn:li:activity:'+id},{},false,''),'https://www.linkedin.com/feed/update/urn:li:activity:'+id+'/')
let legacy=false,receive,results=[],writes=0,fail=false,exists=false
const window={addEventListener:(_,cb)=>receive=cb,postMessage:msg=>results.push(msg.result)}
const origin='http://127.0.0.1:8102'
const ctx={window,location:{origin},URL,profile_key:'test',currentProfile:{},el:()=>({hidden:true}),status:{},
 suppressed:()=>false,listingKey:u=>u.match(/\d{19}/)[0],
 request:async(path,method,payload)=>{
 if(fail)throw Error('Unavailable')
 if(method==='POST'&&legacy){
   if(payload.published_at)throw Object.assign(Error('Check lead fields and date.'),{status:422})
   assert.match(payload.evidence,/\[Northstar feed estimate: .*Z\]$/)
 }
 if(method==='POST'){writes++;exists=true;return {id:'saved'}}
 return {profile_key:'test',items:exists?[{url}]:[]}
 }}
vm.runInNewContext(main.slice(main.indexOf('function signalText'),main.indexOf('function classifyRow'))+
li.slice(0,li.indexOf('window.postBoard='))+li.slice(li.indexOf('  // Confirm storage'),li.indexOf('  return {load,clear,centre')),ctx)
const send=async(body,override={})=>{
 results=[]
 receive({origin,source:window,data:{kind:'ns-candidate',id,url,text:body,posted:new Date().toISOString(),...override}})
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(results.length,1)
 return results[0]
}
;(async()=>{
 assert.equal(await send(text,{url:'https://www.linkedin.com.example.org/posts/example-share-'+id}),'invalid')
 assert.equal(await send(text,{posted:'invalid'}),'stale')
 assert.equal(await send(text.replace('Bangalore','Paris')),'location')
 assert.equal(await send(text+' Applications closed.'),'filtered')
 assert.equal(await send('Open to work. Anyone hiring a healthcare operations manager in India?'),'filtered')
 assert.equal(await send('We are hiring a floor manager at a retail store in India.'),'filtered')
 fail=true;assert.equal(await send(text),'retry');fail=false
 assert.equal(await send(text),'saved')
 assert.equal(await send(text,{url:'https://www.linkedin.com/feed/update/urn:li:share:'+id+'/'}),'duplicate')
 assert.equal(writes,1)
 exists=false;assert.equal(await send(floor),'saved')
 assert.equal(writes,2)
 legacy=true;exists=false;assert.equal(await send(text),'saved');assert.equal(writes,3)
 console.log('Reader and board delivery checks passed')
})().catch(e=>{console.error(e);process.exitCode=1})
