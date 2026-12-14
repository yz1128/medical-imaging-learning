  function setupSelection({api, toast}) {
    const menu=document.createElement('div');menu.className='selection-menu';menu.hidden=true;menu.setAttribute('role','group');menu.setAttribute('aria-label','保存选中文字');
    const label=document.createElement('span');label.textContent='添加到学习库';menu.append(label);
    let picked=null,busy=false;
    [['不懂',null],['概念','concept'],['公式','formula'],['代码','code']].forEach(([name,blocker])=>{
      const b=document.createElement('button');b.type='button';b.textContent=name;b.addEventListener('pointerdown',e=>e.preventDefault());
      b.addEventListener('click',async()=>{if(!picked||busy)return;busy=true;menu.querySelectorAll('button').forEach(b=>b.disabled=true);try{const data=await api('notes',{method:'POST',body:JSON.stringify({...picked,kind:'confused',blocker})});toast(data.duplicate?`学习库已有此记录 #${data.note.id}`:`已保存为“${name}” #${data.note.id}，可在学习库整理`);menu.hidden=true;getSelection()?.removeAllRanges()}catch(e){toast(e.message)}finally{busy=false;menu.querySelectorAll('button').forEach(b=>b.disabled=false)}});menu.append(b)
    });document.body.append(menu);
    function selection(){
      if(busy)return;const selected=getSelection();const text=selected?.toString().trim();
      if(!text||text.length>2000||selected.rangeCount===0){menu.hidden=true;return}
      const node=selected.anchorNode;const el=node?.nodeType===Node.ELEMENT_NODE?node:node?.parentElement;
      const end=selected.focusNode?.nodeType===Node.ELEMENT_NODE?selected.focusNode:selected.focusNode?.parentElement;
      if(!el?.closest('main')||!end?.closest('main')||el.closest('input,textarea,button,dialog,[contenteditable="true"],.selection-menu')){menu.hidden=true;return}
      const section=el.closest('section[id],article[id]');
      picked={text,page:location.pathname.split('/').pop()||'index.html',section:section?.id||'',context:(el.closest('p,li,td,.card')?.textContent||text).trim().slice(0,4000)};
      const rect=selected.getRangeAt(0).getBoundingClientRect();menu.hidden=false;
      menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,rect.left))+'px';menu.style.top=Math.max(8,Math.min(innerHeight-menu.offsetHeight-8,rect.bottom+8))+'px';
    }
    let timer;document.addEventListener('selectionchange',()=>{clearTimeout(timer);timer=setTimeout(selection,180)});
    addEventListener('scroll',()=>{menu.hidden=true},{passive:true});document.addEventListener('keydown',e=>{if(e.key==='Escape')menu.hidden=true});
  }
