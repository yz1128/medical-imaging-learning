document.querySelectorAll('[data-filter-group]').forEach(group=>{const target=group.dataset.filterGroup;group.querySelectorAll('button').forEach(button=>button.addEventListener('click',()=>{group.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));document.querySelectorAll(`[data-filter-target="${target}"]`).forEach(card=>{card.dataset.hidden=String(button.dataset.filter!=='all'&&card.dataset.category!==button.dataset.filter)})}))});
document.querySelectorAll('[data-quiz]').forEach(quiz=>{const answer=quiz.dataset.answer;const feedback=quiz.querySelector('.quiz-feedback');quiz.querySelectorAll('.quiz-option').forEach(option=>option.addEventListener('click',()=>{quiz.querySelectorAll('.quiz-option').forEach(o=>{o.classList.remove('correct','wrong');o.disabled=true});option.classList.add(option.dataset.choice===answer?'correct':'wrong');quiz.querySelector(`[data-choice="${answer}"]`).classList.add('correct');feedback.textContent=option.dataset.choice===answer?`答对了。${quiz.dataset.explain}`:`再记住这个关键点：${quiz.dataset.explain}`}))});
const boxes=[...document.querySelectorAll('[data-check-id]')];if(boxes.length){const key='medical-imaging-learning-progress-v1';let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch{}const update=()=>{const done=boxes.filter(b=>b.checked).length;document.querySelector('.progress div').style.width=`${done/boxes.length*100}%`;document.querySelector('.progress-text').textContent=`已完成 ${done} / ${boxes.length} 项（仅保存在此浏览器）`};boxes.forEach(box=>{box.checked=!!saved[box.dataset.checkId];box.addEventListener('change',()=>{saved[box.dataset.checkId]=box.checked;localStorage.setItem(key,JSON.stringify(saved));update()})});update()}

// Each page gets a short contents list with targets that also power full-text search.
const pageSections=[...document.querySelectorAll('main > section[id]')].filter(section=>section.querySelector('h2'));
const hero=document.querySelector('main > .hero');
if(hero&&pageSections.length>1){
  const toc=document.createElement('aside');toc.className='page-toc';toc.setAttribute('aria-label','本页目录');
  const toggle=document.createElement('button');toggle.type='button';toggle.className='toc-toggle';toggle.setAttribute('aria-controls','page-toc-links');
  const links=document.createElement('nav');links.id='page-toc-links';links.className='toc-links';links.setAttribute('aria-label','本页章节');links.hidden=true;
  const title=document.createElement('h2');title.textContent='本页目录';links.append(title);
  pageSections.forEach(section=>{const a=document.createElement('a');a.href=`#${section.id}`;a.textContent=section.querySelector('h2').textContent;links.append(a)});
  const backdrop=document.createElement('button');backdrop.type='button';backdrop.className='toc-backdrop';backdrop.setAttribute('aria-label','关闭目录');backdrop.hidden=true;
  const setOpen=open=>{links.hidden=!open;backdrop.hidden=!open;toc.classList.toggle('is-open',open);toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'收起目录':'展开目录');toggle.title=open?'收起目录':'展开目录';toggle.textContent=open?'❮':'❯'};
  toggle.addEventListener('click',()=>setOpen(links.hidden));backdrop.addEventListener('click',()=>{setOpen(false);toggle.focus()});
  links.addEventListener('click',event=>{if(event.target.closest('a')&&matchMedia('(max-width:700px)').matches)setOpen(false)});
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!links.hidden){setOpen(false);toggle.focus()}});
  toc.append(toggle,links);document.body.append(backdrop,toc);setOpen(false);
}

// Link terminology inside the prose to the exact glossary entry. Do not alter existing links or code.
window.linkStudyTerms=function(){
if(!location.pathname.endsWith('/glossary.html')&&window.GLOSSARY_ALIASES){
  const aliases=Object.keys(window.GLOSSARY_ALIASES).filter(Boolean);
  if(!aliases.length)return;
  const byName=new Map();
  for(const name of aliases){
    const key=name.toLowerCase();
    if(!byName.has(key))byName.set(key,window.GLOSSARY_ALIASES[name]);
  }
  aliases.sort((a,b)=>b.length-a.length);
  const escapeRegex=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const pattern=new RegExp(aliases.map(escapeRegex).join('|'),'gi');
  const targets=document.querySelectorAll('main p, main li, main td');
  targets.forEach(target=>{
    const walker=document.createTreeWalker(target,NodeFilter.SHOW_TEXT);
    const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
    nodes.forEach(node=>{
      const input=node.nodeValue;
      if(!input)return;
      pattern.lastIndex=0;
      let match=pattern.exec(input);
      if(!match||node.parentElement.closest('a,button,code,pre,.sources,.page-toc,.knowledge-map'))return;
      const fragment=document.createDocumentFragment();let cursor=0;let changed=false;
      for(;match;match=pattern.exec(input)){
        const raw=match[0];const start=match.index;const end=start+raw.length;
        const before=input[start-1]||'';const after=input[end]||'';
        if(/^[A-Za-z]/.test(raw)&&(/[A-Za-z]/.test(before)||/[A-Za-z]/.test(after)))continue;
        const id=window.GLOSSARY_ALIASES[raw]||byName.get(raw.toLowerCase());
        if(!id)continue;
        fragment.append(document.createTextNode(input.slice(cursor,start)));
        const link=document.createElement('a');link.className='term-link';link.href=`glossary.html#${id}`;link.textContent=raw;link.dataset.termId=id;link.setAttribute('aria-haspopup','dialog');link.setAttribute('aria-expanded','false');
        window.studyTermHints.bind(link,'glossary:'+id,()=>createGlossaryHint(id));
        fragment.append(link);cursor=end;changed=true;
      }
      if(changed){fragment.append(document.createTextNode(input.slice(cursor)));node.replaceWith(fragment)}
    });
  });
}

};
// Glossary term links: hover/focus shows the full definition and its graph neighbours.
// The href is kept, so Ctrl/middle click still opens the glossary entry normally.
// Shared controller for glossary links and saved article annotations.
window.studyTermHints=(()=>{
  const cache=new Map();
  let box=null,owner=null,pinned=false,hoverTimer=0,closeTimer=0,hoverOwner=null,suppressFocus=false;
  function cancelHover(){clearTimeout(hoverTimer);hoverOwner=null}
  function place(card,trigger){
    card.style.maxHeight='none';card.style.left='0px';card.style.top='0px';card.hidden=false;
    const rect=trigger.getBoundingClientRect();
    const above=rect.top-18,below=innerHeight-rect.bottom-18;
    const useAbove=above>=260||above>below;
    card.style.maxHeight=Math.max(48,Math.min(useAbove?above:below,innerHeight-16,560))+'px';
    const width=card.offsetWidth,height=card.offsetHeight;
    card.style.left=Math.min(Math.max(8,rect.left),Math.max(8,innerWidth-width-8))+'px';
    let top=useAbove?rect.top-height-10:rect.bottom+10;
    card.style.top=Math.max(8,Math.min(top,Math.max(8,innerHeight-height-8)))+'px';
  }
  function close(restore=false){
    cancelHover();clearTimeout(closeTimer);
    if(!box)return;
    const previous=owner;
    box.hidden=true;owner?.setAttribute('aria-expanded','false');
    box=null;owner=null;pinned=false;
    if(restore&&previous&&document.contains(previous)){
      suppressFocus=true;previous.focus();setTimeout(()=>{suppressFocus=false},0);
    }
  }
  function show(trigger,key,create){
    clearTimeout(closeTimer);
    const next=cache.get(key)||create();cache.set(key,next);
    if(box&&box!==next){box.hidden=true;owner?.setAttribute('aria-expanded','false')}
    if(owner&&owner!==trigger)owner.setAttribute('aria-expanded','false');
    box=next;owner=trigger;trigger.setAttribute('aria-expanded','true');place(next,trigger);
  }
  function hide(){
    if(!box)return;
    const keep=()=>pinned||box?.matches(':hover')||box?.contains(document.activeElement);
    if(keep())return;
    clearTimeout(closeTimer);
    closeTimer=setTimeout(()=>{if(box&&!keep())close()},140);
  }
  function bind(trigger,key,create){
    trigger.addEventListener('mouseenter',()=>{
      if(pinned&&owner!==trigger)return;
      cancelHover();hoverOwner=trigger;
      hoverTimer=setTimeout(()=>{if(hoverOwner!==trigger||!trigger.matches(':hover'))return;hoverOwner=null;show(trigger,key,create)},380);
    });
    trigger.addEventListener('mouseleave',()=>{if(hoverOwner===trigger)cancelHover();hide()});
    trigger.addEventListener('focus',()=>{if(!suppressFocus){cancelHover();pinned=false;show(trigger,key,create)}});
    trigger.addEventListener('blur',()=>{if(hoverOwner===trigger)cancelHover();hide()});
    trigger.addEventListener('click',event=>{
      if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
      if(trigger.tagName==='A')event.preventDefault();
      cancelHover();
      if(pinned&&owner===trigger){close();return}
      show(trigger,key,create);pinned=true;
    });
  }
  function attach(card){
    card.addEventListener('mouseenter',()=>clearTimeout(closeTimer));
    card.addEventListener('mouseleave',hide);
  }
  document.addEventListener('pointerdown',event=>{
    if(hoverOwner&&!hoverOwner.contains(event.target))cancelHover();
    if(box&&!box.contains(event.target)&&!owner?.contains(event.target))close();
  });
  document.addEventListener('keydown',event=>{
    if(event.key!=='Escape')return;
    cancelHover();
    if(box){const active=document.activeElement;
      if(active&&active!==document.body&&!box.contains(active)&&!owner?.contains(active))return;
      close(true);
    }
  });
  addEventListener('scroll',()=>close(),{passive:true});addEventListener('resize',()=>close());
  return {bind,attach,close,placeActive:card=>{if(box===card&&owner&&!card.hidden)place(card,owner)} };
})();
let glossaryGraphPromise;
function glossaryGraph(){
  if(!glossaryGraphPromise){
    glossaryGraphPromise=fetch('glossary-graph.json')
      .then(response=>response.ok?response.json():null)
      .catch(()=>null)
      .then(graph=>{if(!graph)glossaryGraphPromise=null;return graph});
  }
  return glossaryGraphPromise;
}
function fillGlossaryHintGraph(container,id,card){
  glossaryGraph().then(graph=>{
    const nodes=graph?.nodes||[],edges=graph?.edges||[],node=nodes.find(item=>item.id===id);
    if(!node){container.closest('.term-tip-graph')?.setAttribute('hidden','');return}
    const links=edges.filter(edge=>edge.source===id||edge.target===id);
    const note=document.createElement('p');note.className='term-tip-note';
    if(!links.length){note.textContent='这个词条在关系图里还没有连线。';container.append(note);return}
    const list=document.createElement('ul');list.className='term-tip-neighbors';
    for(const edge of links){
      const other=nodes.find(item=>item.id===(edge.source===id?edge.target:edge.source));
      if(!other)continue;
      const item=document.createElement('li');
      const link=document.createElement('a');link.href=other.anchor;link.textContent=other.label;
      const text=document.createElement('span');text.textContent=edge.note;
      item.append(link,text);list.append(item);
    }
    if(!list.childElementCount){note.textContent='这个词条在关系图里还没有连线。';container.append(note);return}
    container.append(list);
  }).catch(()=>{container.closest('.term-tip-graph')?.setAttribute('hidden','')}).finally(()=>window.studyTermHints.placeActive(card));
}
function createGlossaryHint(id){
  const entry=window.GLOSSARY_TERMS?.[id];
  const box=document.createElement('div');box.className='term-tip term-hint';box.hidden=true;box.setAttribute('role','dialog');box.setAttribute('aria-label','术语解释：'+(entry?.name||id));
  const head=document.createElement('div');head.className='term-tip-head';
  const title=document.createElement('strong');title.textContent=entry?.name||id;
  const close=document.createElement('button');close.type='button';close.className='term-tip-close';close.textContent='×';close.setAttribute('aria-label','关闭词条解释');
  head.append(title,close);
  const body=document.createElement('div');body.className='saved-content';
  if(entry?.definition){const p=document.createElement('p');p.textContent=entry.definition;body.append(p)}
  const graph=document.createElement('div');graph.className='term-tip-graph';
  const graphTitle=document.createElement('p');graphTitle.className='term-tip-graph-title';graphTitle.textContent='术语图谱';
  const graphBody=document.createElement('div');
  graph.append(graphTitle,graphBody);
  const more=document.createElement('a');more.className='term-tip-more';more.href='glossary.html#'+id;more.textContent='在词典中查看这个词条 →';
  box.append(head,body,graph,more);
  close.addEventListener('click',()=>window.studyTermHints.close(true));
  window.studyTermHints.attach(box);
  document.body.append(box);fillGlossaryHintGraph(graphBody,id,box);
  return box;
}
window.linkStudyTerms();
// Search works offline: search-index.js is a local script, so file:// does not need fetch/CORS.
if(document.querySelector('.nav-links')){
  const trigger=document.createElement('button');trigger.type='button';trigger.className='nav-search';trigger.textContent='⌕ 搜索';trigger.setAttribute('aria-label','搜索全部网页与术语');
  document.querySelector('.nav-links')?.append(trigger);
  const dialog=document.createElement('dialog');dialog.className='search-dialog';dialog.setAttribute('aria-label','站内搜索');
  dialog.innerHTML='<div class="search-head"><input type="search" aria-label="搜索词" placeholder="搜索术语、模型或研究问题…"><button type="button" class="search-close" aria-label="关闭搜索">×</button></div><div class="search-results" aria-live="polite"></div>';
  document.body.append(dialog);
  const input=dialog.querySelector('input');const results=dialog.querySelector('.search-results');
  let loading=false;
  function loadIndex(){
    if(window.SEARCH_INDEX||loading)return;
    loading=true;
    const script=document.createElement('script');
    script.src='search-index.js';
    script.onload=script.onerror=()=>{
      loading=false;
      if(!window.SEARCH_INDEX)script.remove();
      if(dialog.open)render();
    };
    document.head.append(script);
  }
  const searchFields=new WeakMap();
  const normalized=item=>{
    let fields=searchFields.get(item);
    if(!fields){
      fields={title:item.title.toLocaleLowerCase(),body:item.text.toLocaleLowerCase(),
        aliases:item.aliases?.map(name=>name.toLocaleLowerCase())};
      searchFields.set(item,fields);
    }
    return fields;
  };
  const render=()=>{
    results.replaceChildren();const q=input.value.trim().toLocaleLowerCase();
    if(!window.SEARCH_INDEX){
      results.textContent=loading?'正在加载搜索索引…':'搜索索引加载失败，请重新打开搜索重试。';
      return;
    }
    if(!q){const hint=document.createElement('p');hint.className='search-hint';hint.textContent='试试：Dice、数据泄漏、MRI、U-Net、外部验证。搜索会覆盖所有页面的章节正文和术语条目。';results.append(hint);return}
    const entries=window.SEARCH_INDEX.concat(window.studySearchEntries||[]);
    const matches=entries.map(item=>{
      const {title,body,aliases}=normalized(item);
      const alias=aliases?.includes(q),inTitle=title.includes(q);
      const pos=body.indexOf(q);if(!alias&&!inTitle&&pos<0)return null;
      return {item,pos,score:(title===q||alias?100:0)+(inTitle?20:0)+(item.page==='术语词典'?8:0)+(item.level==='subsection'?12:0)};
    }).filter(Boolean).sort((a,b)=>b.score-a.score);
    const count=document.createElement('p');count.className='search-count';count.textContent=`找到 ${matches.length} 个相关入口${matches.length>30?'（仅显示前 30 个）':''}`;results.append(count);
    if(!matches.length){const p=document.createElement('p');p.className='search-hint';p.textContent='没有找到。可换一个词，或到术语词典按类别浏览。';results.append(p)}
    matches.slice(0,30).forEach(({item,pos})=>{
      const a=document.createElement('a');a.className='search-result';a.href=item.url;
      const tag=document.createElement('span');tag.textContent=item.page;const title=document.createElement('b');title.textContent=item.title;
      const summary=document.createElement('p');summary.textContent=item.text.slice(Math.max(0,pos-45),Math.max(0,pos-45)+135)+(item.text.length>135?'…':'');
      a.append(tag,title,summary);a.addEventListener('click',()=>dialog.close());results.append(a)
    });
  };
  function openSearch(){
    dialog.showModal();
    input.focus();
    loadIndex();
    render();
  }
  trigger.addEventListener('click',openSearch);
  document.querySelectorAll('[data-search-open]').forEach(button=>button.addEventListener('click',openSearch));
  window.addEventListener('study-ready',()=>{if(dialog.open&&input.value)render()});
  dialog.querySelector('.search-close').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
  input.addEventListener('input',render);
  document.addEventListener('keydown',event=>{if((event.key==='/'&&!/INPUT|TEXTAREA/.test(document.activeElement.tagName))||(event.key.toLowerCase()==='k'&&(event.ctrlKey||event.metaKey))){event.preventDefault();if(!dialog.open)openSearch()}});
}

const topButton=document.createElement('button');topButton.className='back-to-top';topButton.type='button';topButton.textContent='↑';topButton.title='返回页首';topButton.setAttribute('aria-label','返回页首');topButton.hidden=true;document.body.append(topButton);topButton.addEventListener('click',()=>scrollTo({top:0,behavior:'smooth'}));const showTop=()=>{topButton.hidden=scrollY<650};addEventListener('scroll',showTop,{passive:true});showTop();
