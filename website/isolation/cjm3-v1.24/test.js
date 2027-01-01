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
  const frame = root.querySelector('#film-player');
  const watch = root.querySelector('#watch-external');
  root.addEventListener('click', e => {
    const link = e.target.closest('a[data-start]');
    if (!link || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
    const start = Number(link.dataset.start);
    if (!Number.isInteger(start) || start < 0 || start >= 3416) return;
    e.preventDefault();
    const player = document.createElement('iframe');
    player.title = root.querySelector('.summary h2').textContent;
    player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    player.allowFullscreen = true;
    player.referrerPolicy = 'strict-origin-when-cross-origin';
    player.src = 'https://www.youtube-nocookie.com/embed/' + root.dataset.film + '?autoplay=1&playsinline=1&rel=0&start=' + start;
    watch.href = link.href;
    watch.hidden = false;
    frame.replaceChildren(player);
    root.querySelectorAll('[data-start]').forEach(el => el.removeAttribute('aria-current'));
    link.setAttribute('aria-current', 'true');
    frame.scrollIntoView({block:'center'});
    player.focus({preventScroll:true});
  });
})();
