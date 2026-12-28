import { qsa } from '../core/dom.js';

export function initDrawer() {
  // On phones the section menu scrolls sideways: bring the current page into view.
  const menu = document.getElementById('menu');
  const current = menu && menu.querySelector('.active, .redcol');
  if (current) menu.scrollLeft = current.offsetLeft - menu.offsetLeft - 20;

  const button = document.querySelector('.snav-toggle');

  function setOpen(open) {
    document.body.classList.toggle('snav-open', open);
    button.classList.toggle('is-open', open);
    button.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
  }

  button.addEventListener('click', () => setOpen(!document.body.classList.contains('snav-open')));
  document.querySelector('.snav-close').addEventListener('click', () => setOpen(false));
  document.querySelector('.snav-overlay').addEventListener('click', () => setOpen(false));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setOpen(false); });

  qsa('.snav-sub-toggle').forEach((toggle) => {
    toggle.addEventListener('click', (e) => {
      e.preventDefault();
      toggle.closest('li').classList.toggle('open');
    });
  });
}
