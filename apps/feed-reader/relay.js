// Keep the destination fixed. Do not persist post data or broadcast to multiple profiles.
const boards=new Set()
chrome.runtime.onConnect.addListener(port=>{
  if(port.name!=='northstar'||new URL(port.sender.url).origin!=='http://127.0.0.1:8102')return
  boards.add(port)
  port.onDisconnect.addListener(()=>boards.delete(port))
})
chrome.runtime.onMessage.addListener((post,sender,reply)=>{
  if(!sender.url||new URL(sender.url).origin!=='https://www.linkedin.com')return
  const dest=[...boards].at(-1)
  if(dest&&post?.kind==='ns-candidate')dest.postMessage(post)
  reply({connected:!!dest})
})
