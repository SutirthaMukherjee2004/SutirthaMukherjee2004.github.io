export function initInfoNote() {
  const button = document.querySelector('.site-info-toggle');

  function setOpen(open) {
    button.classList.toggle('is-open', open);
    button.setAttribute('aria-expanded', open ? 'true' : 'false');
  }

  button.addEventListener('click', () => setOpen(!button.classList.contains('is-open')));
  document.addEventListener('click', (e) => { if (!button.contains(e.target)) setOpen(false); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setOpen(false); });
}
