const fs=require('node:fs'),assert=require('node:assert/strict')
const s=fs.readFileSync('backend/northstar/api/account.js','utf8')
const cut=(a,b)=>s.slice(s.indexOf(a),s.indexOf(b,s.indexOf(a)))
const p={functions:['Healthcare Operations']}
const {applyCareFit,leadershipMatch}=Function('currentProfile',cut('function signalText','function screenPost')+cut('function leadershipMatch','function inScope')+cut('function careFit','function copilotFeeds')+'return {applyCareFit,leadershipMatch}')(p)
function check(title,profile=p){
 const x={title,industry:'Hospitals and Health Care',score:55,coverage:55,dimensions:{Role:{weight:20,fraction:.75},Function:{weight:20,fraction:0},Industry:{weight:15,fraction:1},Pay:{weight:10,fraction:null}}}
 applyCareFit(x,profile)
 assert.equal(x.coverage,55)
 assert.equal(x.dimensions.Pay.fraction,null)
 return x
}
for(const title of ['Are Business Manager QI Spine Delhi Area Business Manager Multi-clinic leadership role','Operations Team Lead Zyla Health','Regional Manager overseeing multi clinic operations','Head of Patient Operations']){
 const x=check(title)
 assert.equal(x.score,91)
 assert(leadershipMatch(x))
}
for(const t of ['Area Business Manager','Sales Operations Team Lead','Operations Manager Supply Chain','HR Operations Manager','Telecaller','Operations Team Lead IT'])assert.equal(check(t).score,55)
assert.equal(check('Operations Team Lead',{functions:['Sales']}).score,55)
console.log('Care leadership matching checks passed')
