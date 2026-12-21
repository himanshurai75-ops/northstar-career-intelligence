const fs=require('fs'), assert=require('node:assert/strict')
const src=fs.readFileSync('backend/northstar/api/account.js','utf8')
const {screenPost,signalQuery}=Function(src.slice(src.indexOf('function signalText'),src.indexOf('function searches()'))+';return {screenPost,signalQuery}')()
const profile={functions:['Healthcare Operations','Customer Experience'],industries:['Healthcare'],roles:['Senior Manager','Head of Operations']}
const tests={
 'Hiring post':['We are hiring a Head of Operations in India','We are looking for a Senior Manager Healthcare Operations','Hiring: Director, Customer Experience, healthcare','Immediate joining. We are hiring a clinic operations manager','We are hiring Head of Operations, join our team'],
 'Referral':['Please refer a Head of Operations for our hospital','Seeking referrals for a Healthcare Operations Manager'],
 'Expansion':['Our healthcare business is expanding into new cities'],
 'Other signal':['Happy to share that I am joining as Head of Operations','I have joined as Director, Healthcare Operations #hiring','I am looking for a senior healthcare operations role #hiring','OpenToWork Healthcare Operations Manager #Hiring','Please refer me for the role of Head of Operations','We are hiring software engineers at a healthcare company','We are hiring a junior operations manager','Head of Operations hiring trends in 2026','We are hiring a sales executive, report to Head of Operations','We are hiring a Head of Operations - position filled','We are hiring a marketing manager in healthcare','I am looking for job opportunities in healthcare operations','Customer Experience Director - new beginnings','Welcoming our new Director of Operations','#Hiring Healthcare Operations Intern','Head of Operations speaking at our webinar']
}
for(const [kind,rows] of Object.entries(tests))for(const row of rows)assert.equal(screenPost(row,profile).kind,kind,row)
assert(!signalQuery(0,'Healthcare Operations').includes('looking for'))
console.log(Object.values(tests).flat().length,'post examples and direct query passed')
const extract=src.slice(src.indexOf('function signalText'),src.indexOf('function preset()'))
const mock={sector:{value:'Healthcare & hospitals'},keywords:{value:signalQuery(0,'Healthcare Operations')},region:{value:'India'},signalLevel:{value:'leadership'},strictSearch:{checked:true},window:{value:'past-24h'},authorSearch:{value:''},postLinks:{replaceChildren(a){this.url=a}},boardRole:{value:'Operations'},boardCity:{value:'India'},boardLinks:{replaceChildren(){},append(){}}}
const helpers=src.slice(src.indexOf('const sectors='),src.indexOf('function decorate'))
const run=Function('el','external',helpers+extract+';return searches')(id=>mock[id],(_,url)=>url)
run()
const query=()=>new URL(mock.postLinks.url).searchParams.get('keywords')
assert(query().includes(' NOT (')&&query().includes('Senior Manager')&&!query().includes('"looking for"'))
mock.strictSearch.checked=false
mock.signalLevel.value='Director'
run()
assert(query().includes('real estate')&&!query().includes('open to work')&&query().includes('"Director"'))
console.log('Search link tests passed')
