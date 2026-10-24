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
  const aliases=Object.entries(window.GLOSSARY_ALIASES).sort((a,b)=>b[0].length-a[0].length);
  const escapeRegex=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const pattern=new RegExp(aliases.map(([term])=>escapeRegex(term)).join('|'),'gi');
  const targets=document.querySelectorAll('main p, main li, main td');
  targets.forEach(target=>{
    const walker=document.createTreeWalker(target,NodeFilter.SHOW_TEXT);
    const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
    nodes.forEach(node=>{
      if(node.parentElement.closest('a,button,code,pre,.sources,.page-toc'))return;
      const input=node.nodeValue;if(!input||!pattern.test(input)){pattern.lastIndex=0;return}pattern.lastIndex=0;
      const fragment=document.createDocumentFragment();let cursor=0;let changed=false;
      for(const match of input.matchAll(pattern)){
        const raw=match[0];const start=match.index;const end=start+raw.length;
        const before=input[start-1]||'';const after=input[end]||'';
        if(/^[A-Za-z]/.test(raw)&&(/[A-Za-z]/.test(before)||/[A-Za-z]/.test(after)))continue;
        const id=window.GLOSSARY_ALIASES[raw]||window.GLOSSARY_ALIASES[Object.keys(window.GLOSSARY_ALIASES).find(k=>k.toLowerCase()===raw.toLowerCase())];
        if(!id)continue;
        fragment.append(document.createTextNode(input.slice(cursor,start)));
        const link=document.createElement('a');link.className='term-link';link.href=`glossary.html#${id}`;link.textContent=raw;
        const entry=window.GLOSSARY_TERMS?.[id];if(entry)link.title=entry.definition.slice(0,90);
        fragment.append(link);cursor=end;changed=true;
      }
      if(changed){fragment.append(document.createTextNode(input.slice(cursor)));node.replaceWith(fragment)}
    });
  });
}

};
window.linkStudyTerms();
// Search works offline: search-index.js is a local script, so file:// does not need fetch/CORS.
if(window.SEARCH_INDEX){
  const trigger=document.createElement('button');trigger.type='button';trigger.className='nav-search';trigger.textContent='⌕ 搜索';trigger.setAttribute('aria-label','搜索全部网页与术语');
  document.querySelector('.nav-links')?.append(trigger);
  const dialog=document.createElement('dialog');dialog.className='search-dialog';dialog.setAttribute('aria-label','站内搜索');
  dialog.innerHTML='<div class="search-head"><input type="search" aria-label="搜索词" placeholder="搜索术语、模型或研究问题…"><button type="button" class="search-close" aria-label="关闭搜索">×</button></div><div class="search-results" aria-live="polite"></div>';
  document.body.append(dialog);
  const input=dialog.querySelector('input');const results=dialog.querySelector('.search-results');
  const render=()=>{
    results.replaceChildren();const q=input.value.trim().toLocaleLowerCase();
    if(!q){const hint=document.createElement('p');hint.className='search-hint';hint.textContent='试试：Dice、数据泄漏、MRI、U-Net、外部验证。搜索会覆盖所有页面的章节正文和术语条目。';results.append(hint);return}
    const matches=window.SEARCH_INDEX.map(item=>{
      const title=item.title.toLocaleLowerCase(),body=item.text.toLocaleLowerCase();
      const pos=body.indexOf(q);if(!title.includes(q)&&pos<0)return null;
      return {item,pos,score:(title===q?100:0)+(title.includes(q)?20:0)+(item.page==='术语词典'?8:0)};
    }).filter(Boolean).sort((a,b)=>b.score-a.score).slice(0,30);
    const count=document.createElement('p');count.className='search-count';count.textContent=`找到 ${matches.length} 个相关入口${matches.length===30?'（仅显示前 30 个）':''}`;results.append(count);
    if(!matches.length){const p=document.createElement('p');p.className='search-hint';p.textContent='没有找到。可换一个词，或到术语词典按类别浏览。';results.append(p)}
    matches.forEach(({item,pos})=>{
      const a=document.createElement('a');a.className='search-result';a.href=item.url;
      const tag=document.createElement('span');tag.textContent=item.page;const title=document.createElement('b');title.textContent=item.title;
      const summary=document.createElement('p');summary.textContent=item.text.slice(Math.max(0,pos-45),Math.max(0,pos-45)+135)+(item.text.length>135?'…':'');
      a.append(tag,title,summary);a.addEventListener('click',()=>dialog.close());results.append(a)
    });
  };
  trigger.addEventListener('click',()=>{dialog.showModal();input.focus();render()});
  dialog.querySelector('.search-close').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
  input.addEventListener('input',render);
  document.addEventListener('keydown',event=>{if((event.key==='/'&&!/INPUT|TEXTAREA/.test(document.activeElement.tagName))||(event.key.toLowerCase()==='k'&&(event.ctrlKey||event.metaKey))){event.preventDefault();if(!dialog.open){dialog.showModal();input.focus();render()}}});
}

const topButton=document.createElement('button');topButton.className='back-to-top';topButton.type='button';topButton.textContent='↑';topButton.title='返回页首';topButton.setAttribute('aria-label','返回页首');topButton.hidden=true;document.body.append(topButton);topButton.addEventListener('click',()=>scrollTo({top:0,behavior:'smooth'}));const showTop=()=>{topButton.hidden=scrollY<650};addEventListener('scroll',showTop,{passive:true});showTop();
