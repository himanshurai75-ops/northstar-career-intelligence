const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm')
const source=fs.readFileSync(require.resolve('../backend/northstar/api/account.js'),'utf8')
const route=vm.runInNewContext(source.slice(source.indexOf('function sharedBoardTarget('),source.indexOf('const sharedTarget='))+';sharedBoardTarget',{URLSearchParams})
const local='http://127.0.0.1:8102/',web='https://northstar-career-intelligence-cloud.vercel.app/#'
for(const [suffix,target] of [['','overview'],['#applications','applications'],['#feed','jobs'],['#activity','activity'],['#ready','ready'],['?v=123#review','review'],['?private=abc#unknown','overview']]){
 assert.equal(route(new URL(local+suffix),true),web+target)
}
for(const suffix of ['?state=private&code=secret','?tools=1','?error=cancelled','#desk','api/board'])assert.equal(route(new URL(local+suffix),true),'')
assert.equal(route(new URL(local),false),'')
assert.equal(route(new URL('https://other.example/'),true),'')
console.log('Shared navigation, offline access, local tools and OAuth routing passed')
