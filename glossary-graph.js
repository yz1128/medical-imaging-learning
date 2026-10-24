(async()=>{
  const cards=[...document.querySelectorAll('.term-card[id]')];
  if(!cards.length)return;
  let graph;
  try{
    const response=await fetch('glossary-graph.json');
    if(!response.ok)throw new Error(String(response.status));
    graph=await response.json();
  }catch{return}

  const nodes=new Map(graph.nodes.map(node=>[node.id,node]));
  const degree=new Map(graph.nodes.map(node=>[node.id,0]));
  const prerequisites=new Map(graph.nodes.map(node=>[node.id,[]]));
  const nextSteps=new Map(graph.nodes.map(node=>[node.id,[]]));
  for(const edge of graph.edges){
    degree.set(edge.source,(degree.get(edge.source)||0)+1);
    degree.set(edge.target,(degree.get(edge.target)||0)+1);
    if(edge.type==='depends'){
      // The graph defines source (A) as depending on target (B).
      prerequisites.get(edge.source)?.push(edge.target);
      nextSteps.get(edge.target)?.push(edge.source);
    }
  }
  const ranked=ids=>ids.filter(id=>nodes.has(id)).sort((a,b)=>degree.get(b)-degree.get(a)||a.localeCompare(b)).slice(0,5);
  const navigation=id=>{
    const before=ranked(prerequisites.get(id)||[]);
    const after=ranked(nextSteps.get(id)||[]);
    if(!before.length&&!after.length)return null;
    const wrapper=document.createElement('div');
    wrapper.className='term-dependencies';
    for(const [label,ids,empty] of [
      ['先修（学它之前先会）：',before,'先修：无（可直接学）'],
      ['后续（学完可以接）：',after,'后续：无']
    ]){
      const line=document.createElement('p');
      if(!ids.length)line.textContent=empty;
      else{
        line.append(document.createTextNode(label));
        ids.forEach((other,index)=>{
          if(index)line.append(document.createTextNode('、'));
          const link=document.createElement('a');
          link.href=nodes.get(other).anchor;
          link.textContent=nodes.get(other).label;
          line.append(link);
        });
      }
      wrapper.append(line);
    }
    return wrapper;
  };
  const colors=['#83e4c7','#7bc8f7','#ffd58d','#ff9eaa','#b7a7f3','#a9c4cc'];
  const groups=[...new Set(graph.nodes.map(node=>node.group))];
  const colorOf=new Map(groups.map((group,index)=>[group,colors[index]]));
  const panel=document.createElement('section');
  panel.className='graph-inline-panel';
  panel.setAttribute('aria-label','术语图谱');
  const title=document.createElement('h4');
  title.textContent='术语图谱';
  const diagram=document.createElement('div');
  diagram.className='graph-inline-diagram';
  const canvas=document.createElement('canvas');
  canvas.className='graph-inline-lines';
  canvas.setAttribute('aria-hidden','true');
  diagram.append(canvas);
  const legend=document.createElement('p');
  legend.className='graph-legend';
  legend.textContent='没有标注先修的词条都是起点，可直接开始。';
  panel.append(title,diagram,legend);

  let current=null;
  let button=null;
  let connections=[];
  let center=null;
  const hide=()=>{
    panel.remove();
    if(button)button.setAttribute('aria-expanded','false');
    current=null;
    button=null;
  };
  const nodeLink=(node,className)=>{
    const link=document.createElement('a');
    link.className=className;
    link.href=node.anchor;
    link.textContent=node.label;
    link.style.setProperty('--graph-color',colorOf.get(node.group));
    return link;
  };
  const draw=()=>{
    if(!panel.isConnected||!center)return;
    const context=canvas.getContext('2d');
    if(!context)return;
    const rect=diagram.getBoundingClientRect();
    const ratio=Math.min(window.devicePixelRatio||1,2);
    canvas.width=Math.round(rect.width*ratio);
    canvas.height=Math.round(rect.height*ratio);
    context.setTransform(ratio,0,0,ratio,0,0);
    context.clearRect(0,0,rect.width,rect.height);
    if(window.matchMedia('(max-width: 759px), (prefers-reduced-motion: reduce)').matches)return;
    const point=element=>{
      const box=element.getBoundingClientRect();
      return{x:box.left+box.width/2-rect.left,y:box.top+box.height/2-rect.top};
    };
    const start=point(center);
    for(const {edge,link} of connections){
      const end=point(link);
      context.beginPath();
      context.strokeStyle=edge.type==='risk'?'#ff9eaa':edge.weight==='weak'?'#698491':'#83e4c7';
      context.lineWidth=edge.weight==='weak'?1.5:2;
      context.setLineDash(edge.weight==='weak'?[4,5]:edge.type==='convert'?[8,3,2,3]:[]);
      context.moveTo(start.x,start.y);
      context.lineTo(end.x,end.y);
      context.stroke();
    }
    context.setLineDash([]);
  };
  const resizeObserver=new ResizeObserver(()=>requestAnimationFrame(draw));
  resizeObserver.observe(diagram);

  const show=(card,toggle)=>{
    hide();
    const node=nodes.get(card.id);
    if(!node)return;
    current=card;
    button=toggle;
    button.setAttribute('aria-expanded','true');
    diagram.replaceChildren(canvas);
    connections=[];
    const edges=graph.edges.filter(edge=>edge.source===node.id||edge.target===node.id);
    const rows=Math.max(1,Math.ceil(edges.length/2));
    diagram.style.setProperty('--graph-rows',String(rows));
    center=nodeLink(node,'graph-inline-center');
    center.style.gridRow=`1 / span ${rows}`;
    diagram.append(center);
    edges.forEach((edge,index)=>{
      const other=nodes.get(edge.source===node.id?edge.target:edge.source);
      if(!other)return;
      const item=document.createElement('div');
      item.className='graph-inline-neighbor';
      item.style.gridColumn=index<rows?'1':'3';
      item.style.gridRow=String(index<rows?index+1:index-rows+1);
      const link=nodeLink(other,'graph-inline-link');
      const note=document.createElement('span');
      note.className='graph-inline-note';
      note.textContent=edge.note;
      item.append(link,note);
      diagram.append(item);
      connections.push({edge,link});
    });
    card.insertAdjacentElement('afterend',panel);
    panel.querySelector('.term-dependencies')?.remove();
    const dependencies=navigation(node.id);
    if(dependencies)panel.append(dependencies);
    requestAnimationFrame(draw);
  };
  for(const card of cards){
    if(!nodes.has(card.id))continue;
    const heading=card.querySelector(':scope > h3');
    if(!heading)continue;
    const toggle=document.createElement('button');
    toggle.type='button';
    toggle.className='term-graph-toggle';
    toggle.textContent=heading.textContent;
    toggle.title='术语图谱';
    toggle.setAttribute('aria-expanded','false');
    toggle.addEventListener('click',()=>current===card?hide():show(card,toggle));
    heading.replaceChildren(toggle);
    const dependencies=navigation(card.id);
    if(dependencies)card.append(dependencies);
  }
})();
