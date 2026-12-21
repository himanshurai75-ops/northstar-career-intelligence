const fs=require('node:fs'),assert=require('node:assert/strict')
const src=fs.readFileSync('backend/northstar/api/account.js','utf8')
const fieldMap={jd:{value:''},url:{value:'https://www.linkedin.com/jobs/view/12345678/'}}
const ui={studio:{hidden:false},jdState:{},jdOriginal:{replaceChildren(){},append(){}}}
const handlers={}
for(const [name,f] of Object.entries(fieldMap))f.addEventListener=(e,fn)=>handlers[name+e]=fn
const pending=[]
const section=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)))
Function('field','el','request','external',
 'const profile_key="test",items=[],alertRows=[],vacancies=[];'+
 section('function listingKey(', 'function normalizeTrait')+
 section('const previewTag=',"el('loadJD').onclick") .split("el('pasteJD').onclick")[0]+
 section('let jdTimer','function exportsFor'))(
 k=>fieldMap[k],k=>ui[k],()=>new Promise(resolve=>pending.push(resolve)),()=>{})
async function test(){
 handlers.urlinput()
 await new Promise(r=>setTimeout(r,500))
 const jd='Clinic operations '.repeat(30)
 pending.shift()({jd})
 await Promise.resolve()
 assert.equal(fieldMap.jd.value,jd)
 fieldMap.jd.value=''
 handlers.urlinput();handlers.urlchange()
 fieldMap.jd.value='My own draft'
 handlers.jdinput()
 pending.shift()({jd})
 await Promise.resolve()
 assert.equal(fieldMap.jd.value,'My own draft')
 console.log('JD auto-fill and edit protection passed')
}
test()
