/* Database features use the local HTTP origin; static file reading stays available. */
(()=>{
  const isLocal=location.protocol==='http:'&&['127.0.0.1','localhost'].includes(location.hostname);
  const base='http://127.0.0.1:8766/';
  const nav=document.querySelector('.nav-links');
  [['学习库','library.html']].forEach(([name,url])=>{if(!nav?.querySelector(`a[href="${url}"]`)){const a=document.createElement('a');a.href=url;a.textContent=name;nav?.append(a)}});
  async function api(path,options={}){
    if(!isLocal)throw Error('请使用本地服务版：双击“启动学习站.cmd”，然后打开 http://127.0.0.1:8766/');
    let response;try{response=await fetch('/api/'+path,{...options,headers:{'Content-Type':'application/json','X-Study-Client':'study-notes-v1',...options.headers}})}catch{throw Error('本地服务未连接，请重新运行“启动学习站.cmd”')}
    const type=response.headers.get('content-type')||'';if(!type.includes('application/json'))throw Error('本地服务未连接，请重新运行“启动学习站.cmd”');
    const data=await response.json();if(!response.ok)throw Error(data.error||'操作失败');return data;
  }
  window.studyAPI=api;
  function toast(text){let el=document.querySelector('.study-toast');if(!el){el=document.createElement('div');el.className='study-toast';el.setAttribute('role','status');document.body.append(el)}el.textContent=text;el.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.hidden=true,5500)}
  window.studyToast=toast;
  function setupProgress(){
    const panels=[...document.querySelectorAll('[data-course-progress]')];
    const badges=[...document.querySelectorAll('[data-course-progress-badge]')];
    const continueBox=document.querySelector('[data-continue-learning]');
    const courseLinks=[...document.querySelectorAll('[data-course-link]')];
    if(!panels.length&&!badges.length&&!continueBox)return;
    const key='medical-imaging-course-progress';let local={};try{local=JSON.parse(localStorage.getItem(key)||'{}')}catch{}
    const labels={not_started:'未标记',in_progress:'学习中',completed:'已完成'};
    const updateContinue=map=>{
      if(!continueBox||!courseLinks.length)return;
      const link=continueBox.querySelector('[data-continue-link]');
      const copy=continueBox.querySelector('[data-continue-copy]');
      if(!link)return;
      const active=courseLinks.find(item=>map[item.dataset.courseId]==='in_progress');
      const target=active||courseLinks.find(item=>map[item.dataset.courseId]!=='completed');
      if(!target){link.href='roadmap.html#first-project';link.textContent='进入实践项目 →';if(copy)copy.textContent='九节课都已标记完成。下一步用实践项目把方法、评价与复现合成一份报告。';return}
      link.href=target.getAttribute('href');
      link.textContent=`继续学习 ${target.dataset.courseId} ${target.dataset.courseTitle} →`;
      if(copy)copy.textContent=active?'你标记为“学习中”的课程还没完成，先从这里接着学。':'按课程顺序，这是第一门尚未标记完成的课。';
    };
    const apply=map=>{
      panels.forEach(panel=>{
        const status=map[panel.dataset.courseId]||'not_started';
        const label=panel.querySelector('.lesson-progress-status');if(label)label.textContent='学习进度：'+labels[status];
        panel.dataset.status=status;
        panel.querySelectorAll('[data-progress-status]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.progressStatus===status)));
      });
      badges.forEach(badge=>{
        const status=map[badge.dataset.courseProgressBadge]||'not_started';
        badge.textContent=labels[status];badge.dataset.status=status;
      });
      updateContinue(map);
    };
    const current=()=>{
      if(!isLocal)return Promise.resolve(local);
      return api('progress').then(data=>{const map={};for(const row of data.progress||[])map[row.course_id]=row.status;local=map;localStorage.setItem(key,JSON.stringify(local));return map}).catch(()=>local);
    };
    current().then(apply);
    panels.forEach(panel=>panel.querySelectorAll('[data-progress-status]').forEach(button=>button.addEventListener('click',async()=>{
      const courseId=panel.dataset.courseId,status=button.dataset.progressStatus;
      panel.querySelectorAll('button').forEach(b=>b.disabled=true);
      try{
        if(isLocal){await api('progress/'+encodeURIComponent(courseId),{method:'POST',body:JSON.stringify({status})});apply(await current())}
        else{
          if(status==='not_started')delete local[courseId];else local[courseId]=status;
          localStorage.setItem(key,JSON.stringify(local));apply(local);
        }
      }catch(error){
        if(status==='not_started')delete local[courseId];else local[courseId]=status;
        localStorage.setItem(key,JSON.stringify(local));apply(local);
        toast(error.message+'（进度已仅保存在此浏览器）');
      }finally{panel.querySelectorAll('button').forEach(b=>b.disabled=false)}
    })));
  }
  setupProgress();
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
  addEventListener('scroll',()=>{menu.hidden=true},{passive:true});document.addEventListener('keydown',e=>{if(e.key==='Escape')menu.hidden=true});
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
  /* 已收录词条：在正文原位置画虚线标注，悬停显示完整解释与术语图谱。 */
  let graphPromise=null;
  function graphData(){
    if(!graphPromise)graphPromise=fetch('glossary-graph.json').then(response=>response.ok?response.json():null).catch(()=>null);
    return graphPromise;
  }
  function fillGraph(container,article){
    graphData().then(graph=>{
      const nodes=graph?.nodes||[],edges=graph?.edges||[];
      const clean=value=>String(value||'').replace(/[（(][^）)]*[）)]/g,'').trim().toLowerCase();
      const names=[clean(article.term),clean(article.title)].filter(Boolean);
      const node=nodes.find(item=>names.includes(clean(item.label)));
      const note=document.createElement('p');note.className='term-tip-note';
      if(!node){note.textContent='这个词条还没有加入词典关系图。';container.append(note);return}
      const center=document.createElement('p');center.className='term-tip-center';center.textContent=node.label;container.append(center);
      const links=edges.filter(edge=>edge.source===node.id||edge.target===node.id);
      if(!links.length){note.textContent='这个词条在关系图里还没有连线。';container.append(note);return}
      const list=document.createElement('ul');list.className='term-tip-neighbors';
      for(const edge of links){
        const other=nodes.find(item=>item.id===(edge.source===node.id?edge.target:edge.source));
        if(!other)continue;
        const item=document.createElement('li');
        const link=document.createElement('a');link.href=other.anchor;link.textContent=other.label;
        const text=document.createElement('span');text.textContent=edge.note;
        item.append(link,text);list.append(item);
      }
      container.append(list);
    });
  }
  function createTermTip(article,url){
    const box=document.createElement('div');box.className='term-tip';box.hidden=true;box.setAttribute('role','dialog');box.setAttribute('aria-label','词条解释：'+article.title);
    const head=document.createElement('div');head.className='term-tip-head';
    const title=document.createElement('strong');title.textContent=article.title;
    const close=document.createElement('button');close.type='button';close.className='term-tip-close';close.textContent='×';close.setAttribute('aria-label','关闭词条解释');
    head.append(title,close);
    const graph=document.createElement('div');graph.className='term-tip-graph';
    const graphTitle=document.createElement('p');graphTitle.className='term-tip-graph-title';graphTitle.textContent='术语图谱';graph.append(graphTitle);
    const sources=document.createElement('ul');sources.className='sources';
    article.sources.forEach(source=>{if(!/^https?:\/\//.test(source.url))return;const li=document.createElement('li');const a=document.createElement('a');a.href=source.url;a.textContent=source.title||source.url;a.target='_blank';a.rel='noopener';li.append(a);sources.append(li)});
    const more=document.createElement('a');more.className='term-tip-more';more.href=url;more.textContent='在词典中查看这个词条 →';
    box.append(head,renderContent(article.content),graph,sources,more);
    close.addEventListener('click',()=>window.studyTermHints.close(true));
    window.studyTermHints.attach(box);
    document.body.append(box);fillGraph(graph,article);
    return box;
  }
  function annotateArticle(article,url){
    const candidates=[article.term,article.title,String(article.title||'').replace(/[（(][^）)]*[）)]/g,'').trim()]
      .filter(Boolean).sort((a,b)=>b.length-a.length);
    if(!candidates.length)return;
    const makeButton=text=>{
      const button=document.createElement('button');button.type='button';button.className='term-annotation';
      button.textContent=text;
      button.setAttribute('aria-expanded','false');button.setAttribute('aria-label',text+'：悬停查看解释与术语图谱');
      window.studyTermHints.bind(button,'saved:'+article.id,()=>createTermTip(article,url));
      return button;
    };
    const pattern=new RegExp(candidates.map(word=>word.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|'),'gi');
    const targets=document.querySelectorAll('main p,main li,main td');
    targets.forEach(target=>{
      if(target.closest('.saved-content,.sources,.page-toc,.term-tip'))return;
      const walker=document.createTreeWalker(target,NodeFilter.SHOW_TEXT);
      const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
      nodes.forEach(node=>{
        const parent=node.parentElement;
        if(!parent||parent.closest('button,code,pre,.saved-content,.sources,.page-toc,.term-tip'))return;
        const link=parent.closest('a');
        if(link&&(!link.classList.contains('term-link')||link.textContent!==node.nodeValue))return;
        const input=node.nodeValue||'';pattern.lastIndex=0;
        const matches=[...input.matchAll(pattern)].filter(match=>{
          const start=match.index,end=start+match[0].length;
          return !/^[A-Za-z]/.test(match[0])||(!/[A-Za-z]/.test(input[start-1]||'')&&!/[A-Za-z]/.test(input[end]||''));
        });
        if(!matches.length)return;
        const fragment=document.createDocumentFragment();let cursor=0;
        matches.forEach(match=>{fragment.append(input.slice(cursor,match.index),makeButton(match[0]));cursor=match.index+match[0].length});
        fragment.append(input.slice(cursor));
        if(link)link.replaceWith(fragment);else node.replaceWith(fragment);
      });
    });
  }
  api('published').then(({articles})=>{
    window.SEARCH_INDEX=window.SEARCH_INDEX||[];
    const file=location.pathname.split('/').pop()||'index.html';
    articles.forEach(article=>{
      if(article.kind!=='glossary')return;
      const url='glossary.html#saved-'+article.id;
      window.SEARCH_INDEX.push({title:article.title,page:'词典 · 学习库',url,text:article.content});
      annotateArticle(article,url);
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
