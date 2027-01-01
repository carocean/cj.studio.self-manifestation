(() => {
  'use strict';
  const media = document.querySelector('.cjm3-media');
  if (!media) return;
  const cover = media.querySelector('.cjm3-cover');
  const frame = media.querySelector('.cjm3-youtube');
  let player;
  let requested = false;
  let failed = false;
  let timer;

  function reveal() {
    cover.removeAttribute('aria-busy');
    cover.hidden = true;
    frame.hidden = false;
    frame.focus({preventScroll:true});
  }
  function start() {
    clearTimeout(timer);
    reveal();
    // Keep the ready path synchronous with the original touch/click.
    try { player.playVideo(); } catch { /* Native controls remain accessible. */ }
  }
  function unavailable() {
    failed = true;
    clearTimeout(timer);
    if (requested && frame.hidden) reveal();
  }
  cover.addEventListener('click', event => {
    // Without the API the poster is still a regular watch link.
    if (failed || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (requested) return;
    requested = true;
    if (player) {
      start();
    } else {
      // Remember an early tap while the iframe finishes loading.
      cover.setAttribute('aria-busy','true');
      timer = setTimeout(unavailable, 8000);
    }
  });
  function connect() {
    if (failed) return;
    try {
      new YT.Player(frame, {events:{
        onReady(event) {
          if (failed) return;
          player = event.target;
          media.dataset.ready = 'true';
          if (requested) start();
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
