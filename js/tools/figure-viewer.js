// Opens the figures of a paper large, with their captions. Without JavaScript the links open the picture.
const viewer = document.createElement('dialog');
viewer.className = 'figure-viewer';
viewer.innerHTML = `<img alt=""><p></p><nav><span></span>
  <button type="button" data-step="-1" aria-label="Previous figure"><i class="bi bi-chevron-left"></i></button>
  <button type="button" data-step="1" aria-label="Next figure"><i class="bi bi-chevron-right"></i></button>
  <button type="button" data-close aria-label="Close"><i class="bi bi-x-lg"></i></button></nav>`;
document.body.append(viewer);

let figures = [];
let current = 0;

function show(index) {
  current = (index + figures.length) % figures.length;
  const { href, dataset } = figures[current];
  const image = viewer.querySelector('img');
  image.src = href;
  image.alt = `Figure ${dataset.label}`;
  viewer.querySelector('p').textContent = `Figure ${dataset.label}. ${dataset.caption}`;
  viewer.querySelector('span').textContent = `${current + 1} / ${figures.length}`;
}

document.querySelectorAll('.pub-figures').forEach((strip) => strip.addEventListener('click', (event) => {
  const link = event.target.closest('a');
  if (!link || event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  figures = [...strip.querySelectorAll('a')];
  show(figures.indexOf(link));
  viewer.showModal();
}));

viewer.addEventListener('click', (event) => {
  const button = event.target.closest('button');
  if (event.target === viewer || (button && 'close' in button.dataset)) viewer.close();
  else if (button) show(current + Number(button.dataset.step));
});
viewer.addEventListener('keydown', (event) => {
  if (event.key === 'ArrowLeft') show(current - 1);
  if (event.key === 'ArrowRight') show(current + 1);
});
