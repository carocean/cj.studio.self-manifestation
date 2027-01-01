(() => {
  const root = document.getElementById('isolation');
  if (!root) return;
  const parts = [...root.querySelectorAll('.part')];
  const all = root.querySelector('[data-expand]');
  const sync = () => {
    const expanded = parts.every(p => p.open);
    all.querySelector('span').textContent = expanded ? all.dataset.collapse : all.dataset.expand;
    all.setAttribute('aria-expanded', String(expanded));
  };
  parts.forEach(p => p.addEventListener('toggle', sync));
  all.addEventListener('click', () => {
    const open = !parts.every(p => p.open);
    parts.forEach(p => p.open = open);
    sync();
  });
  sync();
  all.hidden = false;
  const frame = root.querySelector('#isolation-video');
  const cover = root.querySelector('.launch');
  const watch = root.querySelector('#watch-external');
  if (!frame) return;
  let player, timer;
  let pending = null;
  let failed = false;
  let mutedRetry = false;

  function reveal() {
    clearTimeout(timer);
    cover.removeAttribute('aria-busy');
    cover.hidden = true;
    frame.style.visibility = 'visible';
    watch.hidden = false;
  }
  function unavailable() {
    failed = true;
    clearTimeout(timer);
    // The original links still work if the API is blocked or unavailable.
    if (pending !== null) {
      pending = null;
      reveal();
    }
  }
  function play() {
    const seconds = pending;
    pending = null;
    const first = !cover.hidden;
    reveal();
    try {
      // Keep the play call in the original click stack. Reuse the iframe for seeks.
      if (!first || seconds !== 0) player.seekTo(seconds, true);
      player.playVideo();
    } catch {
      unavailable();
    }
    frame.focus({preventScroll:true});
  }
  root.addEventListener('click', e => {
    const link = e.target.closest('a[data-start]');
    if (!link || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
    const start = Number(link.dataset.start);
    if (failed || !Number.isInteger(start) || start < 0 || start >= 3416) return;
    e.preventDefault();
    pending = start;
    mutedRetry = false;
    watch.href = link.href;
    if (player) play();
    else {
      // Preserve an early tap, including a chapter selected before onReady.
      cover.setAttribute('aria-busy', 'true');
      clearTimeout(timer);
      // Expose native controls on slow networks without discarding the pending tap.
      timer = setTimeout(reveal, 15000);
    }
    root.querySelectorAll('[data-start]').forEach(el => el.removeAttribute('aria-current'));
    link.setAttribute('aria-current', 'true');
    if (link !== cover) root.querySelector('#film-player').scrollIntoView({block:'center'});
  });

  function connect() {
    if (failed) return;
    try {
      new window.YT.Player(frame, {events:{
        onReady(event) {
          if (failed) return;
          player = event.target;
          root.dataset.ready = 'true';
          // Never restart a video the visitor already started via the native controls.
          if (cover.hidden && [0, 1, 2, 3].includes(player.getPlayerState())) pending = null;
          if (pending !== null) play();
        },
        onAutoplayBlocked(event) {
          // A delayed first tap can lose activation on mobile. Keep native volume controls.
          if (failed || mutedRetry || !cover.hidden || event.target.isMuted()) return;
          mutedRetry = true;
          event.target.mute();
          event.target.playVideo();
        },
        onError: unavailable
      }});
    } catch { unavailable(); }
  }
  if (window.YT && window.YT.Player) connect();
  else {
    window.onYouTubeIframeAPIReady = connect;
    const api = document.createElement('script');
    api.src = 'https://www.youtube.com/iframe_api';
    api.onerror = unavailable;
    document.head.appendChild(api);
  }
})();
