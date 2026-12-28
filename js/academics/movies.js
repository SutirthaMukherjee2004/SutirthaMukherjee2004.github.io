// The Movies page: loops play while they are in view, and a click opens the movie or runs the sketch.
const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  || (navigator.connection && navigator.connection.saveData);

const watch = new IntersectionObserver((entries) => entries.forEach(({ target: video, isIntersecting }) => {
  if (!isIntersecting) {
    video.pause();
    return;
  }
  if (!video.src) video.src = video.dataset.loop; // nothing is loaded before the card is seen
  video.play().catch(() => {});
}), { rootMargin: '80px' });

document.querySelectorAll('video[data-loop]').forEach((video) => {
  video.muted = true;
  video.addEventListener('playing', () => video.classList.add('is-playing'), { once: true });
  if (!still) watch.observe(video);
});

const viewer = document.createElement('dialog');
viewer.className = 'figure-viewer movie-viewer';
viewer.innerHTML = `<div class="movie-stage"></div><nav><span></span>
  <button type="button" aria-label="Close"><i class="bi bi-x-lg"></i></button></nav>`;
document.body.append(viewer);
const stage = viewer.querySelector('.movie-stage');

function player({ movie, sketch, picture, title }) {
  const element = document.createElement(movie ? 'video' : sketch ? 'iframe' : 'img');
  element.src = movie || sketch || picture;
  if (movie) {
    Object.assign(element, { controls: true, autoplay: true, loop: true, playsInline: true, disablePictureInPicture: true });
    element.setAttribute('controlslist', 'nodownload noremoteplayback');
    element.addEventListener('contextmenu', (event) => event.preventDefault());
  } else if (sketch) {
    element.setAttribute('sandbox', 'allow-scripts allow-same-origin');
    element.addEventListener('load', () => element.focus()); // for sketches that listen to the keys
  }
  element.title = title;
  if (picture) element.alt = title;
  return element;
}

document.querySelectorAll('.image-card-main').forEach((card) => card.addEventListener('click', () => {
  const { title, credit } = card.dataset;
  stage.replaceChildren(player(card.dataset));
  viewer.querySelector('nav span').textContent = credit ? `${title}, by ${credit}` : title;
  viewer.showModal();
}));
viewer.addEventListener('click', (event) => {
  if (event.target === viewer || event.target.closest('button')) viewer.close();
});
viewer.addEventListener('close', () => stage.replaceChildren()); // stops the movie or the sketch
