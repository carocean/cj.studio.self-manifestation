(() => {
  const link = document.querySelector('a[data-s1-film]');
  if (!link || typeof document.createElement('dialog').showModal !== 'function') return;
  const zh = document.documentElement.lang.startsWith('zh');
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
    dialog.append(close, video, fallback);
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
