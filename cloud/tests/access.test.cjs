const test=require('node:test'),assert=require('node:assert/strict'),api=require('../api/board.js')
test('owner gate, wrong user, callback state, session, workbook read and logout',async()=>{
 const env=process.env,old=global.fetch
 try{
 const call=async(url='',cookie='',method='GET',origin='https://example.org',host='example.org')=>{
 const res={setHeader(k,v){this[k]=v},end(v){this.body=v&&JSON.parse(v)}}
 await api({url:'/api/board'+url,method,headers:{cookie,origin,host}},res);return res
 }
 delete env.NS_SESSION_KEY
 assert.equal((await call()).statusCode,503)
 Object.assign(env,{NS_OWNER:'owner@example.org',NS_SHEET:'test',NS_SESSION_KEY:'ab'.repeat(32),GOOGLE_CLIENT_ID:'example',GOOGLE_CLIENT_SECRET:'example',NS_ORIGIN:'https://example.org'})
 assert.equal((await call()).statusCode,401)
 const alias=q=>call(q,'','GET',undefined,'alias.example.org')
 assert.equal((await alias('')).statusCode,403)
 assert.equal((await alias('?login')).Location,'https://example.org/api/board?login')
 assert.equal((await alias('?login&code=ignored')).statusCode,403)
 assert.equal((await alias('?code=ignored&state=ignored')).Location,undefined)
 let email='other@example.org'
 global.fetch=async url=>({ok:true,json:async()=>url.includes('token')?{access_token:'example'}:url.includes('userinfo')?{email,email_verified:true}:{valueRanges:[
 [['Checked IST','','','','','','','','','','Job ID']], [['Time IST','','','','','Run ID']], [['Company','','','','','','','Listing'],['Acme','Director']], [['Found IST','','','','','','','Review']], [['Received IST','','','','','Listing'],['now','test','Director','Acme','','https://example.org'],['now','test','Head','Example','','https://example.org/job'],['now','test','Lead','Example','','javascript:alert(1)']], [['Dismissed IST','','Listing']]
 ].map(values=>({values}))}})
 const login=await call('?login'),state=new URL(login.Location).searchParams.get('state'),cookie=login['Set-Cookie'].split(';')[0]
 assert.equal((await call('?code=x&state=wrong',cookie)).Location,'/?access=denied')
 const cb='?code=x&state='+state
 assert.equal((await call(cb,cookie)).Location,'/?access=denied')
 email=env.NS_OWNER
 const success=await call(cb,cookie),auth=success['Set-Cookie'].split(';')[0]
 assert.match(success['Set-Cookie'],/Secure; HttpOnly/)
 assert.equal((await call('',auth)).body.jobs.length,1)
 assert.equal((await call('',auth+'xxx')).statusCode,401)
 assert.equal((await call('?logout',auth,'POST','https://bad.example')).statusCode,405)
 assert.match((await call('?logout',auth,'POST'))['Set-Cookie'],/Max-Age=0/)
 }finally{global.fetch=old}
})