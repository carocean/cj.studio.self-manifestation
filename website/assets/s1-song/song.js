(() => {
  const video = document.getElementById('song-film');
  const reader = document.querySelector('.song-words');
  const toggle = document.querySelector('[data-song-switch]');
  const lines = Array.from(reader.querySelectorAll('[data-start]'));
  let selected;
  function move(time, play) {
    const seek = () => { video.currentTime = time; };
    if (video.readyState) seek();
    else {
      video.addEventListener('loadedmetadata', seek, {once: true});
      video.load();
    }
    if (play) video.play().catch(() => video.focus({preventScroll:true}));
  }
  const requested = Number(new URLSearchParams(location.search).get('t'));
  if (requested > 0 && requested < 450.54) move(requested, false);
  reader.addEventListener('click', e => {
    const line = e.target.closest('[data-start]');
    if (!line) return;
    move(Number(line.dataset.start), true);
    video.scrollIntoView({block:'center'});
  });
  video.addEventListener('timeupdate', () => {
    const t = video.currentTime;
    const active = lines.find(el => t >= +el.dataset.start && t < +el.dataset.end);
    if (active !== selected) {
      selected?.removeAttribute('aria-current');
      active?.setAttribute('aria-current','true');
      selected = active;
    }
    const url = new URL(toggle.href);
    if (t > 0 && !video.ended) url.searchParams.set('t', t.toFixed(2));
    else url.searchParams.delete('t');
    toggle.href = url.href;
  });
})();
