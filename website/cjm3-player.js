(() => {
  for (const link of document.querySelectorAll('.cjm3-media a[data-embed]')) {
    link.addEventListener('click', event => {
      if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const frame = document.createElement('iframe');
      frame.title = link.getAttribute('aria-label');
      frame.style.cssText = 'display:block;width:100%;aspect-ratio:910/512;height:auto;border:0;border-radius:16px;background:#071421';
      frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      frame.allowFullscreen = true;
      frame.referrerPolicy = 'strict-origin-when-cross-origin';
      frame.src = link.dataset.embed + '?autoplay=1&playsinline=1&rel=0';
      event.preventDefault();
      link.replaceWith(frame);
      frame.focus();
    });
  }
})();
