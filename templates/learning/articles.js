  function setupArticles({api, toast}) {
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
    function fillGraph(container,article){
      window.glossaryGraph().then(graph=>{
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
    function annotationRule(article,url){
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
      return {pattern,makeButton};
    }
    function annotateArticles(rules){
      const main=document.querySelector('main');
      if(!main||!rules.length||!window.studyTermHints)return;
      const text=main.textContent;
      const active=rules.filter(({pattern})=>pattern.test(text));
      if(!active.length)return;
      const walker=document.createTreeWalker(main,NodeFilter.SHOW_TEXT);
      const nodes=[];
      while(walker.nextNode()){
        const node=walker.currentNode;
        const parent=node.parentElement;
        if(!parent.closest('p,li,td')||parent.closest('button,code,pre,.saved-content,.sources,.page-toc,.term-tip'))continue;
        const link=parent.closest('a');
        if(link&&(!link.classList.contains('term-link')||link.textContent!==node.nodeValue))continue;
        if(node.nodeValue.trim())nodes.push(node);
      }
      for(const node of nodes){
        let parts=[node.nodeValue];
        for(const {pattern,makeButton} of active){
          pattern.lastIndex=0;
          if(!pattern.test(node.nodeValue))continue;
          const next=[];
          for(const input of parts){
            if(typeof input!=='string'){next.push(input);continue}
            pattern.lastIndex=0;
            let cursor=0;
            for(let match; (match=pattern.exec(input)); ){
              const start=match.index,end=start+match[0].length;
              if(/^[A-Za-z]/.test(match[0])&&(/[A-Za-z]/.test(input[start-1]||'')||/[A-Za-z]/.test(input[end]||'')))continue;
              if(start>cursor)next.push(input.slice(cursor,start));
              next.push(makeButton(match[0]));
              cursor=end;
            }
            if(cursor<input.length)next.push(input.slice(cursor));
          }
          parts=next;
        }
        if(parts.some(part=>typeof part!=='string')){
          const target=node.parentElement.closest('a.term-link')||node;
          target.replaceWith(...parts);
        }
      }
    }
    api('published').then(({articles})=>{
      window.studySearchEntries=[];
      const file=location.pathname.split('/').pop()||'index.html';
      const rules=[];
      articles.forEach(article=>{
        if(article.kind!=='glossary')return;
        const url='glossary.html#saved-'+article.id;
        window.studySearchEntries.push({title:article.title,page:'词典 · 学习库',url,text:article.content});
        const rule=annotationRule(article,url);
        if(rule)rules.push(rule);
      });
      annotateArticles(rules);
      const relevant=articles.filter(a=>file==='glossary.html'&&a.kind==='glossary');
      if(relevant.length){let zone=document.getElementById('saved-articles');if(!zone){zone=document.createElement('section');zone.id='saved-articles';const h=document.createElement('h2');h.textContent='从学习库收录的解释';zone.append(h);document.querySelector('main')?.append(zone)}zone.querySelector('.empty-state')?.remove();relevant.forEach(a=>zone.append(window.renderStudyArticle(a)))}

      if(location.hash.startsWith('#saved-'))document.getElementById(location.hash.slice(1))?.scrollIntoView();
      window.dispatchEvent(new CustomEvent('study-ready'));
    }).catch(e=>{toast(e.message);const zone=document.getElementById('saved-articles');if(zone){const p=document.createElement('p');p.textContent='数据库内容未能加载，请重试或重新启动服务。';zone.append(p)}});
  }
