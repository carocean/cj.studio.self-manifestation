/* Native details remains functional without JS; close navigation on same-page navigation and Escape. */
document.querySelectorAll('.portal-menu').forEach(menu => {
  menu.querySelectorAll('a').forEach(link => link.addEventListener('click', () => { menu.open = false; }));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.open) {
      menu.open = false;
      menu.querySelector('summary')?.focus();
    }
  });
  document.addEventListener('pointerdown', event => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  const wide=matchMedia('(min-width:761px), (min-width:600px) and (orientation:landscape)');
  wide.addEventListener?.('change', event => { if(event.matches) menu.open=false; });
});

document.querySelectorAll('[data-announcements]').forEach(strip => {
  const items = [...strip.querySelectorAll('[data-announcement-item]')];
  const prev = strip.querySelector('[data-announcement-prev]');
  const next = strip.querySelector('[data-announcement-next]');
  if (items.length < 2 || !prev || !next) return;
  let active = 0;
  function show(i) {
    active = (i + items.length) % items.length;
    items.forEach((item, index) => { item.hidden = index !== active; });
  }
  prev.hidden = false;
  next.hidden = false;
  prev.addEventListener('click', () => show(active - 1));
  next.addEventListener('click', () => show(active + 1));
});
