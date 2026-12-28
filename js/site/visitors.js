export function initVisitorCounter() {
  const badge = document.querySelector('.visitor-counter img');
  const hide = () => { badge.closest('.visitor-counter').style.display = 'none'; };
  badge.addEventListener('error', hide);
  if (badge.complete && !badge.naturalWidth) hide();
}
