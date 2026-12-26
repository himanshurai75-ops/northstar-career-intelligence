
const fs=require('fs'),assert=require('node:assert/strict')
const base=fs.readFileSync('backend/northstar/api/account.js','utf8')
const li=fs.readFileSync('backend/northstar/api/linkedin.js','utf8')
const cut=(a,b)=>base.slice(base.indexOf(a),base.indexOf(b,base.indexOf(a)))
const dom={},writes=[]
function node(tag,textContent){return {tag,textContent,children:[],append(...args){this.children.push(...args)},replaceChildren(...args){this.children=args},setAttribute(){}}}
const el=id=>dom[id]??=node('div','')
el('roleScope').checked=true
const code=[cut('function signalText','function signalQuery'),cut('function listingKey','function explain('),cut('const sectors=','function selected('),cut('function leadershipMatch','function rememberScope'),cut('function action(','function canClose('),
"const window={},currentProfile={name:'Test',functions:['Operations'],industries:['Healthcare']},profile_key='test',appReady=true",
"const feedback=[],dismissKeys=new Set(),knownApp=()=>null,stamp=t=>t,external=(label,url)=>({tag:'a',textContent:label,url}),feedbackAction=()=>{},confirm=()=>true,picks=()=>Object.keys(sectors)",
"async function request(p,m,d){if(m)writes.push([p,d]);return {id:'saved',notes:{},profile_key,proof:['Managed clinics'],sources:[]}}",
li,'return window.postBoard'].join('\n')
const board=Function('node','el','writes',code)(node,el,writes)
const all=e=>[e,...(e.children||[]).flatMap(all)]
const find=(e,t)=>all(e).find(x=>x.textContent===t)
const post={author_name:'Anita Rao',post_text:'We are hiring a Head of Operations in healthcare in Mumbai. DM me.',posted:new Date().toISOString(),url:'https://www.linkedin.com/feed/update/urn:li:activity:1234567890123456789/'}
async function run(items,manual=[]){
 await board.centre([{}, {items:[]},{items:manual},{items},{}],()=>true)
 return all(el('nsFocus')).filter(x=>x.tag==='article')
}
;(async()=>{
 for(const text of [
   'Meet Joe, Senior Recruiter at Care Operations. Leadership hiring. Join our team.',
   'Now hiring Healthcare Services Manager. Healthcare operations. Evaluating AI responses.',
   'Urgent hiring Hospital Admin & Operations Manager. Experience: 2\u20133 Years',
   'Hiring AVP US Healthcare Staffing. Lead our recruitment operations in Noida.'
 ])assert.equal((await run([{...post,post_text:text}])).length,0,text)
 for(const posted of ['',new Date(Date.now()-73*3600000).toISOString()])assert.equal((await run([{...post,posted}])).length,0)
 assert.equal((await run([{...post,post_text:'Hiring Director of Customer Experience for a hospital in Mumbai. Experience: 10-15 years.'}])).length,1)
 const c=await run([post,{...post,author_name:'Ravi',post_text:'We are hiring a Head of Operations in healthcare in Mumbai. No DMs. Email hr@example.org',url:post.url.replace('1234','8765')}],[{...post,id:'abc',evidence:post.post_text},{...post,url:post.url.replace('1234','4321'),stage:'Contacted'}])
 assert.equal(c.length,2)
 const a=c.find(x=>find(x,'Anita Rao')),b=c.find(x=>find(x,'Ravi'))
 assert(all(a).some(x=>x.tag==='textarea'&&x.value.includes('Hi Anita')))
 assert(!find(b,'LinkedIn DM')&&find(b,'Email'))
 assert.equal(writes.length,0)
 for(const card of [a,b]){const btn=find(card,'Mark contacted');await btn.onclick({currentTarget:btn})}
 assert.deepEqual(writes.map(x=>x[0]),['leads/abc','leads','leads/saved'])
 assert.equal(writes[2][1].stage,'Contacted')
 console.log('Outreach, deduplication, contact stages and channel checks passed.')
 if(process.argv[2]){
 const items=Object.values(JSON.parse(fs.readFileSync(process.argv[2],'utf8')))
 const cards=await run(items)
 console.log(el('nsFocus').children[0].children[2].textContent,cards.length,'cards rendered')
 }
})()

