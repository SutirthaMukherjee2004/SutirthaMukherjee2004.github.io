export function initBioCollapse() {
  var bio = document.querySelector('.bio-collapsible');
  if (!bio) return;
  function setOpen(open) {
    bio.classList.toggle('is-expanded', open);
    bio.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  bio.addEventListener('click', function () {
    setOpen(!bio.classList.contains('is-expanded'));
  });
  bio.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    setOpen(!bio.classList.contains('is-expanded'));
  });
}
