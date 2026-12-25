(() => {
  const zh = document.documentElement.lang.startsWith('zh');
  const link = document.querySelector('a[data-s1-film]');
  const pageButton = document.querySelector('button[data-share]');
  function bindShare(button, data) {
    const native = typeof navigator.share === 'function';
    const shareLabel = zh ? '分享影片' : 'Share film';
    const copyLabel = zh ? '复制影片链接' : 'Copy film link';
    button.title = native ? shareLabel : copyLabel;
    button.setAttribute('aria-label', button.title);
    const status = document.createElement('span');
    status.className = 's1-notice';
    status.setAttribute('role', 'status');
    button.after(status);
    let timer;
    async function copyLink() {
      try {
        await navigator.clipboard.writeText(data.url);
        clearTimeout(timer);
        status.textContent = zh ? '影片链接已复制' : 'Film link copied';
        timer = setTimeout(() => { status.textContent = ''; }, 2200);
      } catch {
        if (button.isConnected) window.prompt(copyLabel, data.url);
      }
    }
    if (native) {
      const copy = document.createElement('button');
      copy.type = 'button';
      copy.className = 's1-copy';
      copy.textContent = zh ? '复制链接' : 'Copy link';
      copy.addEventListener('click', copyLink);
      button.before(copy);
    }
    button.addEventListener('click', async () => {
      if (native) {
        try { await navigator.share(data); return; }
        catch (error) { if (error.name === 'AbortError' || !button.isConnected) return; }
      }
      await copyLink();
    });
  }

  if (document.body.classList.contains('s1-standalone')) {
    bindShare(pageButton, {
      title: document.title,
      text: document.querySelector('meta[name="description"]').content,
      url: document.querySelector('link[rel="canonical"]').href
    });
    return;
  }
  if (!link || typeof document.createElement('dialog').showModal !== 'function') return;
  link.setAttribute('aria-haspopup', 'dialog');

  link.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return;
    event.preventDefault();
    const dialog = document.createElement('dialog');
    const video = document.createElement('video');
    const close = document.createElement('button');
    const fallback = document.createElement('a');
    const title = link.getAttribute('aria-label');
    dialog.className = 's1-view-dialog';
    dialog.setAttribute('aria-label', title);
    close.type = 'button';
    close.textContent = '×';
    close.setAttribute('aria-label', zh ? '关闭影片' : 'Close film');
    close.addEventListener('click', () => dialog.close());
    video.controls = true;
    video.playsInline = true;
    video.setAttribute('aria-label', title);
    fallback.href = link.href;
    fallback.textContent = zh ? '直接打开视频' : 'Open video directly';
    fallback.hidden = true;
    const tools = document.createElement('div');
    tools.className = 's1-tools';
    const share = document.createElement('button');
    share.type = 'button';
    share.className = 's1-share';
    share.append(pageButton.querySelector('svg').cloneNode(true));
    tools.append(share, close);
    bindShare(share, {
      title: link.dataset.shareTitle,
      text: link.dataset.shareText,
      url: link.dataset.shareUrl
    });
    dialog.append(tools, video, fallback);
    document.body.append(dialog);

    function stop() {
      video.pause();
      video.removeAttribute('src');
      video.load();
      dialog.remove();
      document.documentElement.classList.remove('s1-view-open');
      window.removeEventListener('pagehide', stop);
      if (event.detail) link.blur();
      else link.focus({preventScroll: true});
    }
    dialog.addEventListener('close', stop, {once: true});
    window.addEventListener('pagehide', stop, {once: true});
    dialog.showModal();
    document.documentElement.classList.add('s1-view-open');

    function play(src) {
      video.src = src;
      // Stay inside the original user gesture for unmuted iOS playback.
      video.play().catch(() => {
        if (dialog.open && video.getAttribute('src') === src) fallback.hidden = false;
      });
    }
    video.addEventListener('error', () => {
      if (!dialog.open || !video.isConnected) return;
      if (video.src !== link.href) play(link.href);
      else fallback.hidden = false;
    });
    const hd = matchMedia('(min-width: 1024px)').matches && !navigator.connection?.saveData;
    play(hd ? link.dataset.hd : link.href);
  });
})();
