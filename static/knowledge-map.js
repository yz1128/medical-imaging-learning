(() => {
  const map = document.querySelector('[data-knowledge-map]');
  const branches = [...map.querySelectorAll('[data-branch]')];
  const lists = [...map.querySelectorAll('[data-topic-list]')];
  const topics = [...map.querySelectorAll('[data-topic]')];
  const previews = [...map.querySelectorAll('[data-preview]')];
  const ids = new Map(previews.map(item => ['#' + item.id, item]));
  const picker = document.createElement('select');
  picker.className = 'map-picker';
  picker.setAttribute('aria-label', '选择知识点');
  map.querySelector('.map-lists').prepend(picker);

  function mark(link, selected) {
    if (selected) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }

  function show(hash) {
    const current = ids.get(hash) || previews[0];
    const group = current.dataset.preview;
    branches.forEach(link => mark(link, link.dataset.branch === group));
    topics.forEach(link => mark(link, link.hash === '#' + current.id));
    previews.forEach(item => { item.hidden = item !== current; });
    for (const list of lists) {
      list.hidden = list.dataset.topicList !== group;
      if (!list.hidden && picker.dataset.group !== group) {
        picker.dataset.group = group;
        picker.replaceChildren(...[...list.querySelectorAll('[data-topic]')].map(link =>
          new Option(link.querySelector('small').textContent + '　' + link.lastChild.textContent, link.hash)));
      }
    }
    picker.value = '#' + current.id;
    map.dataset.group = group;
    return current;
  }

  function visit(hash, focus) {
    if (hash !== location.hash) history.pushState(null, '', hash);
    const current = show(hash);
    if (focus) current.focus({preventScroll:true});
    const bounds = map.getBoundingClientRect();
    const top = document.querySelector('.topbar').getBoundingClientRect().bottom;
    if (bounds.top < top || bounds.top > innerHeight / 2) map.scrollIntoView({block:'start'});
  }

  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[href^="#map-"]');
    if (!link || !ids.has(link.hash)) return;
    event.preventDefault();
    visit(link.hash, !link.matches('[data-branch],[data-topic]'));
  });
  picker.addEventListener('change', () => visit(picker.value, false));
  window.addEventListener('popstate', () => show(location.hash));
  window.addEventListener('hashchange', () => {
    if (ids.has(location.hash)) show(location.hash);
  });
  show(location.hash);
  map.classList.add('is-ready');
})();
