const assert=require('node:assert/strict')
const src=require('node:fs').readFileSync('backend/northstar/api/account.js','utf8')
const buttons={},requests=[],copies=[]
const node=()=>({style:{},append(){}})
const render=Function('node','action','request','navigator','notice',
  src.slice(src.indexOf('function folderButtons'),src.indexOf('const previewTag='))+'return folderButtons')(
    node,(label,click)=>buttons[label]=click,(...args)=>requests.push(args),
    {clipboard:{writeText:path=>copies.push(path)}},{})
const files={resume:'C:\\Resume\\Resume_Apollo_Ops.docx',letter:'C:\\Cover Letters\\Cover_Letter_Apollo_Ops.docx'}
render(node(),{folder:'C:\\Resume',id:'abc',revision:2,files})
Promise.all([buttons['Open Resume folder'](),buttons['Copy resume path'](),
  buttons['Open Cover Letters folder'](),buttons['Copy cover letter path']()]).then(()=>{
  assert.deepEqual(copies,[files.resume,files.letter])
  assert.deepEqual(requests.map(x=>x[0]),['applications/abc/2/folder?kind=resume','applications/abc/2/folder?kind=letter'])
  console.log('Document selection and copy controls passed')
})
