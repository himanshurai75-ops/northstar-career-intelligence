if(location.origin==='http://127.0.0.1:8102'){
  let port
  function connect(){
    if(!chrome.runtime.id)return
    if(!document.querySelector('#out:not([hidden])')){
      port?.disconnect();port=null;return
    }
    if(port)return
    const channel=chrome.runtime.connect({name:'northstar'})
    port=channel
    channel.onMessage.addListener(post=>window.postMessage(post,location.origin))
    channel.onDisconnect.addListener(()=>{if(port===channel)port=null})
  }
  window.addEventListener('message',e=>{
    if(e.origin!==location.origin||e.source!==window||e.data?.kind!=='ns-result')return
    const {id,result}=e.data
    port?.postMessage({id,result})
  })
  connect()
  setInterval(connect,4000)
}
