  function setupProgress({api, toast, isLocal}){
    const panels=[...document.querySelectorAll('[data-course-progress]')];
    const badges=[...document.querySelectorAll('[data-course-progress-badge]')];
    const continueBox=document.querySelector('[data-continue-learning]');
    const courseLinks=[...document.querySelectorAll('[data-course-link]')];
    if(!panels.length&&!badges.length&&!continueBox)return;
    const key='medical-imaging-course-progress';
    let local={};
    try{
      const cached=JSON.parse(localStorage.getItem(key));
      if(cached && typeof cached==='object' && !Array.isArray(cached))local=cached;
    }catch{}
    const labels={not_started:'未标记',in_progress:'学习中',completed:'已完成'};
    const updateContinue=map=>{
      if(!continueBox||!courseLinks.length)return;
      const link=continueBox.querySelector('[data-continue-link]');
      const copy=continueBox.querySelector('[data-continue-copy]');
      if(!link)return;
      const active=courseLinks.find(item=>map[item.dataset.courseId]==='in_progress');
      const target=active||courseLinks.find(item=>map[item.dataset.courseId]!=='completed');
      if(!target){link.href='roadmap.html#first-project';link.textContent='进入实践项目 →';if(copy)copy.textContent=`${courseLinks.length} 门课都已标记完成。下一步用实践项目把方法、评价与复现合成一份报告。`;return}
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
    const changed=new Set();
    function persist(){
      try{localStorage.setItem(key,JSON.stringify(local));return true}
      catch{return false}
    }
    apply(local);
    if(isLocal){
      api('progress').then(({progress})=>{
        const snapshot={};
        for(const row of progress)snapshot[row.course_id]=row.status;
        for(const id of changed){
          if(local[id])snapshot[id]=local[id];
          else delete snapshot[id];
        }
        local=snapshot;
        persist();
        apply(local);
      }).catch(()=>{});
    }
    panels.forEach(panel=>panel.querySelectorAll('[data-progress-status]').forEach(button=>button.addEventListener('click',async()=>{
      const courseId=panel.dataset.courseId,status=button.dataset.progressStatus;
      panel.querySelectorAll('button').forEach(b=>b.disabled=true);
      let saved=status, failure;
      try{
        if(isLocal){
          const result=await api('progress/'+encodeURIComponent(courseId),{method:'POST',body:JSON.stringify({status})});
          saved=result.status;
        }
      }catch(error){failure=error}
      finally{panel.querySelectorAll('button').forEach(b=>b.disabled=false)}
      changed.add(courseId);
      if(saved==='not_started')delete local[courseId];else local[courseId]=saved;
      const cached=persist();
      apply(local);
      if(!cached&&(!isLocal||failure))toast('进度无法保存');
      else if(failure)toast(failure.message+'（进度已仅保存在此浏览器）');
    })));
  }
