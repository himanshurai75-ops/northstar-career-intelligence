const fs=require('fs'),assert=require('assert')
const js=fs.readFileSync('backend/northstar/api/account.js','utf8')
const labels=['','LinkedIn','Naukri','Indeed','iimjobs']
const rawPortal={options:labels.map(value=>({value}))},rawFind={value:''},rawList={replaceChildren(){this.rows=[]},append(x){this.rows.push(x)}}
const fields={rawPortal,rawFind,rawList,rawMore:{},rawCount:{}}
const draw=Function('el','node','external','rawRows','let rawLimit;'+js.slice(js.indexOf('function drawExtracted'),js.indexOf('async function loadExtracted'))+'return drawExtracted')(id=>fields[id],()=>({append(){}}),()=>null,labels.slice(1).map(source=>({source,title:source+' role'})))
for(const name of labels){
 rawPortal.value=name
 draw()
 assert.equal(rawList.rows.length,name?1:4)
}
rawFind.value='no match'
draw()
assert.equal(rawList.rows.length,0)
console.log('Portal filters passed')
