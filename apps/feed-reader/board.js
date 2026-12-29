if(location.origin==='http://127.0.0.1:8102'){
  let port
  function connect(){
    if(!chrome.runtime.id)return
    const signedIn=document.querySelector('#out:not([hidden])')
    if(!signedIn){if(port)port.disconnect();port=null;return}
    if(port)return
    port=chrome.runtime.connect({name:'northstar'})
    port.onMessage.addListener(post=>window.postMessage(post,location.origin))
    port.onDisconnect.addListener(()=>{port=null})
  }
  connect()
  setInterval(connect,5000)
}
