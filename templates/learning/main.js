  const client = {api, toast, isLocal};
  setupProgress(client);
  if (!isLocal) {
    const banner = document.createElement('div');
    banner.className = 'database-banner';
    const link = document.createElement('a');
    link.href = base + (location.pathname.split('/').pop() || 'index.html');
    link.textContent = '打开数据库版 →';
    banner.append('划词收藏需要本地服务。先双击文件夹中的“启动学习站.cmd”。 ', link);
    document.querySelector('header')?.after(banner);
    return;
  }
  setupSelection(client);
  setupArticles(client);
