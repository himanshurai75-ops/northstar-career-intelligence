const fs=require('fs'),assert=require('node:assert/strict')
const code=fs.readFileSync('backend/northstar/api/account.js','utf8')
const store=new Map()
const localStorage={getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)}
function node(tag,textContent){
  return {tag,textContent,children:[],dataset:{},append(...items){this.children.push(...items)},
    addEventListener(k,f){this[k]=f},setAttribute(k,v){this[k]=v}}
}
const {linkedinTarget,external}=Function('localStorage','node',
  "const profile_key='test',document={querySelectorAll:()=>[]};"+
  "function action(label,click){return {...node('button',label),click}}"+
  code.slice(code.indexOf('function linkedinTarget'),code.indexOf('function signalText'))+
  'return {linkedinTarget,external}')(localStorage,node)
const url='https://in.linkedin.com/comm/jobs/view/manager-4503500769/?trk=abc'
const target=linkedinTarget(url)
assert.equal(target.view,'https://www.linkedin.com/jobs/view/4503500769/')
assert.equal(linkedinTarget(target.alt).key,target.key)
assert.equal(linkedinTarget('https://linkedin.com.example.org/jobs/view/4503500769/'),null)
assert.equal(linkedinTarget('https://www.linkedin.com/in/author/'),null)
const post=linkedinTarget('https://www.linkedin.com/posts/name-activity-7538581203386523648-6oWe?abc=1')
assert.equal(post.view,'https://www.linkedin.com/feed/update/urn:li:activity:7538581203386523648/')
assert.equal(linkedinTarget(post.view).key,post.key)
const [view,verify,note,panel]=external('Open original',url).children
assert.equal(view.target,'_blank')
assert.equal(verify.disabled,true)
view.click()
assert.equal(store.size,0)
assert.equal(verify.disabled,false)
verify.click()
assert.equal(panel.hidden,false)
panel.children.find(x=>x.textContent==='Wrong listing').click()
assert.match(note.textContent,/Wrong listing/)
assert.match(external('Check listing',target.view).children[2].textContent,/Wrong listing/)
assert.equal(external('Verify listing','https://www.linkedin.com/jobs/view/4503500777/').children[2].textContent,'Not verified')
panel.children.find(x=>x.textContent==='Clear check').click()
assert.equal(store.size,0)
if(process.argv[2]){
 const urls=JSON.parse(fs.readFileSync(0,'utf8'))
 const failures=urls.filter(u=>!linkedinTarget(u)||linkedinTarget(linkedinTarget(u).view)?.key!==linkedinTarget(u).key)
 console.log(urls.length,'saved links tested,',failures.length,'failed')
 assert.equal(failures.length,0)
}
console.log('Listing review checks passed')
