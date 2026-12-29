// Keep only in-flight requests. Never persist post text or fan out to other tabs.
const boards=new Set(),pending=new Map()
function finish(id,result){
  const job=pending.get(id)
  if(!job)return
  clearTimeout(job.timer);pending.delete(id);job.reply({result})
}
chrome.runtime.onConnect.addListener(port=>{
  if(port.name!=='northstar'||new URL(port.sender.url).origin!=='http://127.0.0.1:8102')return
  boards.add(port)
  port.onMessage.addListener(({id,result})=>{
    if(pending.get(id)?.dest===port)finish(id,result)
  })
  port.onDisconnect.addListener(()=>{
    boards.delete(port)
    for(const [id,job] of pending)if(job.dest===port)finish(id,'offline')
  })
})
chrome.runtime.onMessage.addListener((post,sender,reply)=>{
  if(!sender.url||new URL(sender.url).origin!=='https://www.linkedin.com'||post?.kind!=='ns-candidate')return
  const dest=[...boards].at(-1)
  if(!dest){reply({result:'offline'});return}
  const id=crypto.randomUUID()
  pending.set(id,{reply,dest,timer:setTimeout(()=>finish(id,'retry'),30000)})
  try{dest.postMessage({...post,id})}catch{finish(id,'offline')}
  return true
})
