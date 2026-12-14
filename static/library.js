(()=>{
  const $=id=>document.getElementById(id);let active=null,sourceList=[],requestId=0,openRequest=0,sessionId=0,formRevision=0,savePromise=null,pendingDraft=null,aiReady=false,savedSnapshot='',returnFocus=null;
  const kindName={confused:'不懂'},statusName={pending:'待整理',researching:'整理中',published:'已收录'},blockerName={concept:'概念不清',formula:'公式推不出',code:'不知道怎么写代码'};
  const showError=e=>{($('editor-dialog').open?$('editor-message'):$('library-message')).textContent=e.message||String(e)};
  function editorData(){return {title:$('edit-title').value,content:$('edit-content').value,remark:$('edit-remark').value,status:$('edit-status').value,sources:sourceList}}
  const snapshot=()=>JSON.stringify({...editorData(),sourceTitle:$('source-title').value,sourceUrl:$('source-url').value});
  function closeEditor(){if(snapshot()!==savedSnapshot&&!confirm('有未保存的修改，确定关闭吗？'))return;$('editor-dialog').close()}
  $('close-editor').onclick=closeEditor;
  ['edit-title','edit-content','edit-remark','source-title','source-url'].forEach(id=>$(id).addEventListener('input',()=>{formRevision++}));
  $('edit-status').addEventListener('change',()=>{formRevision++});
  $('editor-dialog').addEventListener('click',e=>{const dialog=e.currentTarget,rect=dialog.getBoundingClientRect();if(e.target===dialog&&(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom))closeEditor()});
  $('editor-dialog').addEventListener('cancel',e=>{if(snapshot()!==savedSnapshot&&!confirm('有未保存的修改，确定关闭吗？'))e.preventDefault()});
  $('editor-dialog').addEventListener('close',()=>{sessionId++;active=null;pendingDraft=null;$('apply-ai-draft').hidden=true;(returnFocus?.isConnected?returnFocus:$('note-list').querySelector('.note-actions button'))?.focus();returnFocus=null});
  function renderSources(){const ul=$('edit-sources');ul.replaceChildren();sourceList.forEach((s,i)=>{const li=document.createElement('li');const a=document.createElement('a');a.href=s.url;a.textContent=s.title;a.target='_blank';a.rel='noopener';const b=document.createElement('button');b.textContent='移除';b.type='button';b.className='pill';b.onclick=()=>{sourceList.splice(i,1);formRevision++;renderSources()};li.append(a,' ',b);ul.append(li)})}
  async function loadAiConfig(){try{const config=await studyAPI('ai-config');$('ai-name').value=config.name||'';$('ai-base-url').value=config.base_url||'';$('ai-model').value=config.model||'';aiReady=!!(config.name&&config.base_url&&config.model&&config.has_key);$('ai-draft').hidden=!aiReady||active?.kind!=='confused';$('ai-message').textContent=aiReady?'':'未配置 AI 供应商。填入接口地址、模型名和密钥，只保存在本机。'}catch(e){$('ai-draft').hidden=true;$('ai-message').textContent='AI 配置暂不可用，可以手动编写。'}}
  $('ai-config-form').onsubmit=async e=>{e.preventDefault();const button=e.submitter||$('ai-config-form').querySelector('button');button.disabled=true;try{await studyAPI('ai-config',{method:'POST',body:JSON.stringify({name:$('ai-name').value,base_url:$('ai-base-url').value,model:$('ai-model').value,key:$('ai-key').value})});$('ai-key').value='';await loadAiConfig();$('ai-message').textContent='AI 配置已保存在本机。';$('ai-settings').open=false}catch(error){$('ai-message').textContent='AI 配置失败：'+error.message}finally{button.disabled=false}};
  function applyDraft(draft){$('edit-title').value=draft.title;$('edit-content').value=draft.content;sourceList=draft.sources;renderSources();formRevision++;pendingDraft=null;$('apply-ai-draft').hidden=true}
  async function draftActive(){if(!active||!aiReady)return;const button=$('ai-draft'),noteId=active.id,session=sessionId,revision=formRevision;button.disabled=true;$('ai-message').textContent='正在起草…最多等 60 秒。';try{const draft=await studyAPI('ai-draft',{method:'POST',body:JSON.stringify({note_id:noteId})});if(session!==sessionId||active?.id!==noteId||!$('editor-dialog').open)return;if(formRevision!==revision){pendingDraft={session,draft};$('apply-ai-draft').hidden=false;$('ai-message').textContent='AI 草稿已返回，但等待期间内容有修改；当前输入已保留。可点“应用 AI 草稿”覆盖。';return}applyDraft(draft);$('ai-message').textContent='草稿已填入下方编辑框。请逐条核对来源，再点收录。'}catch(error){if(session===sessionId)$('ai-message').textContent='AI 起草失败：'+error.message+'。可以重试，或手动编写。'}finally{button.disabled=false}};
  $('ai-draft').onclick=draftActive;
  $('apply-ai-draft').onclick=()=>{if(!pendingDraft||pendingDraft.session!==sessionId||!active)return;applyDraft(pendingDraft.draft);$('ai-message').textContent='草稿已填入下方编辑框。请逐条核对来源，再点收录。'};
  async function draftNote(noteId,button,progress){
    if(!aiReady){$('library-message').textContent='未配置 AI 供应商。请点编辑后配置 AI。';return}
    button.disabled=true;
    try{
      const note=await studyAPI('notes/'+noteId);
      if(note.kind!=='confused'||note.status==='published'){$('library-message').textContent='已收录的记录不能再被 AI 草稿覆盖。要改内容请点「编辑」。';return}
      if((note.title||note.content||note.sources.length)&&!confirm('这条记录已有标题、正文或来源。覆盖后原内容不再保留，状态会改成「整理中」。确定覆盖吗？'))return;
      progress.textContent='正在起草…最多等 60 秒。';
      const draft=await studyAPI('ai-draft',{method:'POST',body:JSON.stringify({note_id:noteId})});
      await studyAPI('notes/'+noteId,{method:'PATCH',body:JSON.stringify({...draft,status:'researching'})});
      await load();
      $('library-message').textContent='AI 草稿已保存，状态为「整理中」。请点「编辑」逐条核对来源，再决定是否收录。';
    }catch(error){$('library-message').textContent='AI 起草失败：'+error.message+'。可以重试，或手动编写。'}
    finally{button.disabled=false;progress.textContent=''}
  }
  async function openNote(id,ai=false,trigger=null){
    if(active&&String(active.id)===String(id)&&$('editor-dialog').open){$('edit-heading').focus();return}
    if($('editor-dialog').open&&active&&String(active.id)!==String(id)&&snapshot()!==savedSnapshot&&!confirm('当前记录有未保存的修改，切换会丢失，确定继续吗？'))return;
    const request=++openRequest;
    try{
      const note=await studyAPI('notes/'+id);
      if(request!==openRequest)return;
      sessionId++;active=note;pendingDraft=null;$('apply-ai-draft').hidden=true;
      $('editor-message').textContent='';
      $('edit-heading').textContent=`#${note.id} · ${kindName[note.kind]||note.kind} · ${statusName[note.status]}`;
      $('original-text').textContent=note.text;
      $('original-context').textContent=note.context;
      $('original-link').href=note.page+(note.section?'#'+encodeURIComponent(note.section):'');
      $('edit-title').value=note.title||note.text.slice(0,150);
      $('edit-content').value=note.content;
      $('edit-remark').value=note.remark;
      $('edit-status').value=note.status;
      $('edit-status').disabled=note.status==='published';
      $('save-draft').disabled=note.status==='published';
      $('publish-note').textContent=note.status==='published'?'更新收录':'收录进词典';
      $('publish-note').disabled=note.kind!=='confused';
      $('ai-draft').hidden=!aiReady||note.kind!=='confused';
      sourceList=note.sources;renderSources();
      $('source-title').value='';$('source-url').value='';
      $('note-history').textContent=note.history.map(e=>`${new Date(e.created_at).toLocaleString()} ${e.action}`).join('\n');
      $('published-link').hidden=!note.article_id||note.kind!=='confused';
      if(note.article_id&&note.kind==='confused'){$('published-link').href='glossary.html#saved-'+note.article_id}
      formRevision=0;savedSnapshot=snapshot();
      if(!$('editor-dialog').open){returnFocus=trigger||document.activeElement;$('editor-dialog').showModal()}
      $('edit-heading').focus();
      if(ai){if(aiReady)await draftActive();else $('ai-settings').open=true}
    }catch(e){if(request===openRequest)showError(e)}
  }
  async function load(){
    const token=++requestId;
    try{
      const params=new URLSearchParams({q:$('note-query').value,kind:$('note-kind').value,status:$('note-status').value});
      const {notes}=await studyAPI('notes?'+params);
      if(token!==requestId)return;
      $('note-count').textContent=`${notes.length} 条记录`;
      const rows=document.createDocumentFragment();
      if(!notes.length){
        const p=document.createElement('p');p.className='empty-state';p.textContent='没有匹配记录。在正文选中文字后选择「不懂」，也可在下方手动添加。';rows.append(p);
      }
      notes.forEach(note=>{
        const row=document.createElement('article');row.className='note-row';
        const title=document.createElement('b');title.textContent=note.text;
        const detail=document.createElement('span');detail.textContent=`#${note.id} · ${kindName[note.kind]||note.kind} · ${statusName[note.status]} · ${note.page}`;
        const actions=document.createElement('div');actions.className='note-actions';
        const ai=document.createElement('button');ai.className='button';ai.type='button';ai.textContent='AI 编写';
        const progress=document.createElement('span');progress.setAttribute('role','status');ai.onclick=()=>draftNote(note.id,ai,progress);
        const edit=document.createElement('button');edit.className='button';edit.type='button';edit.textContent='编辑';edit.onclick=()=>openNote(note.id,false,edit);actions.append(ai,edit);
        if(note.status==='researching'&&note.kind==='confused'){const publish=document.createElement('button');publish.className='button primary';publish.type='button';publish.textContent='收录';publish.onclick=async()=>{await openNote(note.id,false,publish);if($('editor-dialog').open&&active?.id===note.id)$('publish-note').focus()};actions.append(publish)}
        const remove=document.createElement('button');remove.className='button danger';remove.type='button';remove.textContent='删除';
        remove.onclick=async()=>{
          if(!confirm(`删除 #${note.id} · ${statusName[note.status]||note.status}？${note.article_id?'对应词典词条会一起删除。':''}删除后不可恢复。`))return;
          remove.disabled=true;
          try{await studyAPI('notes/'+note.id,{method:'DELETE'});if(active?.id===note.id){active=null;$('editor-dialog').close()}$('library-message').textContent=`已删除记录 #${note.id}。`;await load()}catch(e){showError(e);remove.disabled=false}
        };
        actions.append(remove);
        const blocker=blockerName[note.blocker];
        if(blocker){const badge=document.createElement('span');badge.className='note-blocker';badge.textContent=blocker;row.append(title,detail,badge,actions,progress)}else row.append(title,detail,actions,progress);
        rows.append(row);
      });
      $('note-list').replaceChildren(rows);
    }catch(e){showError(e)}
  }
  $('note-filters').onsubmit=e=>{e.preventDefault();load()};['note-kind','note-status'].forEach(id=>$(id).onchange=load);
  $('manual-form').onsubmit=async e=>{e.preventDefault();try{const data=await studyAPI('notes',{method:'POST',body:JSON.stringify({text:$('manual-text').value,kind:'confused',page:'library.html',section:'manual',context:''})});$('manual-text').value='';studyToast(data.duplicate?'已存在，打开原记录':'已加入学习库');await load();await openNote(data.note.id)}catch(e){showError(e)}};
  $('save-draft').onclick=async()=>{if(!active||savePromise)return;const noteId=active.id,session=sessionId,body=editorData(),submitted=snapshot();savePromise=(async()=>{try{const note=await studyAPI('notes/'+noteId,{method:'PATCH',body:JSON.stringify(body)});if(session===sessionId){savedSnapshot=submitted;$('edit-heading').textContent=`#${note.id} · ${kindName[note.kind]||note.kind} · ${statusName[note.status]}`;$('editor-message').textContent='草稿和整理状态已保存'}await load()}catch(e){if(session===sessionId)showError(e)}finally{savePromise=null}})();await savePromise};
  $('publish-note').onclick=async()=>{if(!active||savePromise)return;const b=$('publish-note'),noteId=active.id,session=sessionId,body=editorData(),submitted=snapshot();b.disabled=true;savePromise=(async()=>{try{const note=await studyAPI('notes/'+noteId+'/publish',{method:'POST',body:JSON.stringify(body)});if(session===sessionId){savedSnapshot=submitted;$('edit-heading').textContent=`#${note.id} · ${kindName[note.kind]||note.kind} · ${statusName[note.status]}`;$('published-link').hidden=!note.article_id||note.kind!=='confused';if(note.article_id&&note.kind==='confused')$('published-link').href='glossary.html#saved-'+note.article_id;$('editor-message').textContent='收录成功，数据库已标记为已收录'}await load()}catch(e){if(session===sessionId)showError(e)}finally{b.disabled=false;savePromise=null}})();await savePromise};
  $('add-source').onsubmit=e=>{e.preventDefault();try{const url=new URL($('source-url').value);if(!['http:','https:'].includes(url.protocol))throw Error('请填写 http/https 来源链接');if(sourceList.length>=20)throw Error('最多保存20条来源');sourceList.push({title:$('source-title').value||url.href,url:url.href});formRevision++;renderSources();$('source-title').value='';$('source-url').value=''}catch(e){showError(e)}};
  $('export-notes').onclick=async()=>{try{const data=await studyAPI('export');const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='learning-notes.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){showError(e)}};
  loadAiConfig();load();const note=new URLSearchParams(location.search).get('note');if(note&&/^\d+$/.test(note))openNote(note);
})();
