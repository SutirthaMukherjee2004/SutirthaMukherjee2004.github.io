// Pictures of the website (templates/partials/_figures.html): a collage grows under the mouse, a slideshow
// moves on by itself, and a click opens the large view. Without JavaScript the links open the pictures.
const PACE = 1450; // the pace of Key Projects on the home page
const still = window.matchMedia('(prefers-reduced-motion: reduce)');

const labelled = ({ label, caption }) => [label && `Figure ${label}.`, caption].filter(Boolean).join(' ');

// ---- the large view

let viewer;
let figures = [];
let current = 0;

function buildViewer() {
  viewer = document.createElement('dialog');
  viewer.className = 'figure-viewer';
  viewer.innerHTML = `<img alt=""><p></p><nav><span></span>
    <a target="_blank" rel="noopener noreferrer"><i class="bi bi-arrows-fullscreen"></i> Full resolution</a>
    <button type="button" data-step="-1" aria-label="Previous picture"><i class="bi bi-chevron-left"></i></button>
    <button type="button" data-step="1" aria-label="Next picture"><i class="bi bi-chevron-right"></i></button>
    <button type="button" data-close aria-label="Close"><i class="bi bi-x-lg"></i></button></nav>`;
  viewer.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (event.target === viewer || (button && 'close' in button.dataset)) viewer.close();
    else if (button) show(current + Number(button.dataset.step));
  });
  viewer.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft') show(current - 1);
    if (event.key === 'ArrowRight') show(current + 1);
  });
  document.body.append(viewer);
}

function show(index) {
  current = (index + figures.length) % figures.length;
  const { href, dataset } = figures[current];
  const image = viewer.querySelector('img');
  const text = labelled(dataset);
  image.src = dataset.large;
  image.alt = text;
  viewer.querySelector('p').textContent = text;
  viewer.querySelector('p').hidden = !text;
  viewer.querySelector('span').textContent = `${current + 1} / ${figures.length}`;
  viewer.querySelector('nav a').href = href;
}

function openViewer(event) {
  const link = event.target.closest('a[data-large]');
  if (!link || event.target.closest('button') || event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  hideZoom();
  if (!viewer) buildViewer();
  figures = [...link.closest('[data-figures]').querySelectorAll('a[data-large]')];
  show(figures.indexOf(link));
  viewer.showModal();
}

// ---- bigger under the mouse

let zoom;
let zoomed;

function buildZoom() {
  zoom = document.createElement('figure');
  zoom.className = 'figure-zoom';
  zoom.setAttribute('aria-hidden', 'true');
  zoom.innerHTML = '<img alt=""><figcaption></figcaption>';
  document.body.append(zoom);
}

function showZoom(link) {
  if (!zoom) buildZoom();
  zoomed = link;
  const image = zoom.querySelector('img');
  const text = zoom.querySelector('figcaption');
  const small = link.querySelector('img');
  const ratio = small.naturalWidth ? small.naturalWidth / small.naturalHeight : 1.4;
  const width = Math.min(620, window.innerWidth * 0.46, window.innerHeight * 0.62 * ratio);
  zoom.style.width = `${width}px`;
  image.style.height = `${width / ratio}px`;
  image.src = small.currentSrc || small.src;
  const large = new Image(); // the small one stands in until the large one is here
  large.onload = () => { if (zoomed === link) image.src = large.src; };
  large.src = link.dataset.large;
  text.textContent = labelled(link.dataset);
  text.hidden = !text.textContent;

  const box = link.getBoundingClientRect();
  const { offsetWidth: w, offsetHeight: h } = zoom;
  const gap = 12;
  const left = box.left - w - gap >= gap || box.left > window.innerWidth - box.right
    ? box.left - w - gap : box.right + gap;
  const top = box.top + box.height / 2 - h / 2;
  zoom.style.left = `${Math.max(gap, Math.min(left, window.innerWidth - w - gap))}px`;
  zoom.style.top = `${Math.max(gap, Math.min(top, window.innerHeight - h - gap))}px`;
  zoom.classList.add('is-open');
}

function hideZoom() {
  zoomed = null;
  if (zoom) zoom.classList.remove('is-open');
}

function enlargeOnHover(collage) {
  collage.addEventListener('pointerover', (event) => {
    const link = event.pointerType === 'mouse' && event.target.closest('a[data-large]');
    if (link && link !== zoomed) showZoom(link);
  });
  collage.addEventListener('pointerleave', hideZoom);
  collage.addEventListener('focusin', (event) => {
    if (event.target.matches('a[data-large]:focus-visible')) showZoom(event.target);
  });
  collage.addEventListener('focusout', hideZoom);
}

// ---- moving on by itself

function play(box) {
  const slides = [...box.querySelectorAll('a[data-large]')];
  const count = box.querySelector('.slideshow-count');
  let index = 0;
  let timer;
  if (slides.length < 2) return;

  // Only the slide on view and the one after it are loaded.
  const prepare = () => slides[(index + 1) % slides.length].classList.add('is-near');
  function step() {
    const next = slides[(index + 1) % slides.length];
    if (!next.querySelector('img').complete) return;
    slides[index].classList.remove('is-active');
    next.classList.add('is-active');
    index = (index + 1) % slides.length;
    count.textContent = `${index + 1} / ${slides.length}`;
    prepare();
  }
  let visible = false;
  function update() {
    window.clearInterval(timer);
    if (visible && !still.matches && !box.matches(':hover, :focus-within')) timer = window.setInterval(step, PACE);
  }
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) prepare();
    update();
  }, { threshold: 0.25 }).observe(box);
  ['pointerenter', 'pointerleave', 'focusin', 'focusout'].forEach((name) => box.addEventListener(name, () => {
    window.requestAnimationFrame(update);
  }));
  still.addEventListener('change', update);
}

export function initFigures() {
  document.querySelectorAll('[data-figures]').forEach((group) => {
    group.addEventListener('click', openViewer);
    if ('slideshow' in group.dataset) play(group);
    else enlargeOnHover(group);
  });
  window.addEventListener('scroll', hideZoom, { passive: true });
}
