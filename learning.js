/* Database features use the local HTTP origin; static file reading stays available. */
(()=>{
  const isLocal=location.protocol==='http:'&&['127.0.0.1','localhost'].includes(location.hostname)&&location.port==='8766';
  const base='http://127.0.0.1:8766/';
  const nav=document.querySelector('.nav-links');
  [['学习库','library.html']].forEach(([name,url])=>{if(!nav?.querySelector(`a[href="${url}"]`)){const a=document.createElement('a');a.href=url;a.textContent=name;nav?.append(a)}});
  async function api(path,options={}){
    if(!isLocal)throw Error('请使用本地服务版：双击“启动学习站.cmd”，然后打开 http://127.0.0.1:8766/');
    let response;try{response=await fetch('/api/'+path,{...options,headers:{'Content-Type':'application/json','X-Study-Client':'study-notes-v1',...options.headers}})}catch{throw Error('本地服务未连接，请重新运行“启动学习站.cmd”')}
    const data=await response.json();if(!response.ok)throw Error(data.error||'操作失败');return data;
  }
  window.studyAPI=api;
  function toast(text){let el=document.querySelector('.study-toast');if(!el){el=document.createElement('div');el.className='study-toast';el.setAttribute('role','status');document.body.append(el)}el.textContent=text;el.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.hidden=true,5500)}
  window.studyToast=toast;
  if(!isLocal){const banner=document.createElement('div');banner.className='database-banner';const link=document.createElement('a');link.href=base+(location.pathname.split('/').pop()||'index.html');link.textContent='打开数据库版 →';banner.append('划词收藏需要本地服务。先双击文件夹中的“启动学习站.cmd”。 ',link);document.querySelector('header')?.after(banner);return}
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
  addEventListener('scroll',()=>menu.hidden=true,{passive:true});document.addEventListener('keydown',e=>{if(e.key==='Escape')menu.hidden=true});
  function renderContent(markdown){
    const container=document.createElement('div');container.className='saved-content';
    for(const paragraph of markdown.split(/\n\s*\n/)){
      const line=paragraph.trim();if(!line)continue;
      const block=document.createElement(line.startsWith('> ')?'blockquote':'p');
      for(const part of (line.startsWith('> ')?line.slice(2):line).split(/(\*\*[^*]+\*\*)/g)){
        if(part.startsWith('**')&&part.endsWith('**')){const strong=document.createElement('strong');strong.textContent=part.slice(2,-2);block.append(strong)}
        else block.append(document.createTextNode(part));
      }
      container.append(block);
    }
    return container;
  }
  window.renderStudyArticle=(article)=>{
    const card=document.createElement('article');card.className='card saved-article';card.id='saved-'+article.id;
    const tag=document.createElement('span');tag.className='number';tag.textContent=`已收录 · 学习库 #${article.note_id}`;
    const heading=document.createElement('h3');heading.textContent=article.title;
    const content=renderContent(article.content);
    const sources=document.createElement('ul');sources.className='sources';
    article.sources.forEach(source=>{if(!/^https?:\/\//.test(source.url))return;const li=document.createElement('li');const a=document.createElement('a');a.href=source.url;a.textContent=source.title||source.url;a.target='_blank';a.rel='noopener';li.append(a);sources.append(li)});
    const back=document.createElement('a');back.href='library.html?note='+article.note_id;back.textContent='查看学习记录与整理状态 →';
    card.append(tag,heading,content,sources,back);return card;
  };
  api('published').then(({articles})=>{
    window.SEARCH_INDEX=window.SEARCH_INDEX||[];
    const file=location.pathname.split('/').pop()||'index.html';
    articles.forEach(article=>{
      if(article.kind!=='glossary')return;
      const url='glossary.html#saved-'+article.id;
      window.SEARCH_INDEX.push({title:article.title,page:'词典 · 学习库',url,text:article.content});
      if(article.page===file){const zone=document.getElementById(article.section);if(zone){const related=document.createElement('p');related.className='study-related';const a=document.createElement('a');a.href=url;a.textContent='补充词条：'+article.title;related.append(a);zone.append(related)}}
      window.GLOSSARY_ALIASES=window.GLOSSARY_ALIASES||{};window.GLOSSARY_TERMS=window.GLOSSARY_TERMS||{};
      const id='saved-'+article.id;window.GLOSSARY_ALIASES[article.term]=id;window.GLOSSARY_TERMS[id]={name:article.title,definition:article.content};
    });
    const relevant=articles.filter(a=>file==='glossary.html'&&a.kind==='glossary');
    if(relevant.length){let zone=document.getElementById('saved-articles');if(!zone){zone=document.createElement('section');zone.id='saved-articles';const h=document.createElement('h2');h.textContent='从学习库收录的解释';zone.append(h);document.querySelector('main')?.append(zone)}zone.querySelector('.empty-state')?.remove();relevant.forEach(a=>zone.append(window.renderStudyArticle(a)))}
    window.linkStudyTerms?.();
    if(location.hash.startsWith('#saved-'))document.getElementById(location.hash.slice(1))?.scrollIntoView();
    window.dispatchEvent(new CustomEvent('study-ready'));
  }).catch(e=>{toast(e.message);const zone=document.getElementById('saved-articles');if(zone){const p=document.createElement('p');p.textContent='数据库内容未能加载，请重试或重新启动服务。';zone.append(p)}});
})();
