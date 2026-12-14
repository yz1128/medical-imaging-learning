  const isLocal=location.protocol==='http:'&&['127.0.0.1','localhost'].includes(location.hostname);
  const base='http://127.0.0.1:8766/';
  async function api(path,options={}){
    if(!isLocal)throw Error('请使用本地服务版：双击“启动学习站.cmd”，然后打开 http://127.0.0.1:8766/');
    let response;try{response=await fetch('/api/'+path,{...options,headers:{'Content-Type':'application/json','X-Study-Client':'study-notes-v1',...options.headers}})}catch{throw Error('本地服务未连接，请重新运行“启动学习站.cmd”')}
    const type=response.headers.get('content-type')||'';if(!type.includes('application/json'))throw Error('本地服务未连接，请重新运行“启动学习站.cmd”');
    const data=await response.json();if(!response.ok)throw Error(data.error||'操作失败');return data;
  }
  window.studyAPI=api;
  function toast(text){let el=document.querySelector('.study-toast');if(!el){el=document.createElement('div');el.className='study-toast';el.setAttribute('role','status');document.body.append(el)}el.textContent=text;el.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.hidden=true,5500)}
  window.studyToast=toast;
