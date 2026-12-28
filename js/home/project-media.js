import { researchUrl as url } from '../core/paths.js';

function setHighResolutionTarget(media, slide) {
  var button = media && media.querySelector('.kp-highres');
  if (!button || !slide) return;
  button.setAttribute('data-full', slide.getAttribute('data-full') || slide.src);
}

// Fetch only the picture on show and the one after it, however many the project has.
function loadSlides(slides, index) {
  [slides[index], slides[(index + 1) % slides.length]].forEach(function (slide) {
    if (!slide.hasAttribute('src')) slide.src = slide.dataset.src;
  });
}

function hydrateProjectSlides(media, images, title) {
  var slideshow = media && media.querySelector('.kp-slideshow');
  if (!slideshow) return [];
  if (!slideshow.__hydrated) {
    slideshow.__hydrated = true;
    images.forEach(function (item, index) {
      var img = document.createElement('img');
      img.className = 'kp-slide' + (index === 0 ? ' is-active' : '');
      img.dataset.src = url(item.src);
      img.alt = item.caption || (title + ' image ' + (index + 1));
      img.decoding = 'async';
      img.setAttribute('data-full', url(item.full || item.src));
      slideshow.appendChild(img);
    });
  }
  return Array.from(slideshow.querySelectorAll('.kp-slide'));
}

function startProjectSlides(media, images, title) {
  var slides = hydrateProjectSlides(media, images, title);
  if (!slides.length || media.__slideTimer) return;
  var index = Math.max(0, slides.findIndex(function (slide) { return slide.classList.contains('is-active'); }));
  loadSlides(slides, index);
  setHighResolutionTarget(media, slides[index]);
  if (slides.length < 2) return;
  media.__slideTimer = window.setInterval(function () {
    slides[index].classList.remove('is-active');
    index = (index + 1) % slides.length;
    loadSlides(slides, index);
    slides[index].classList.add('is-active');
    setHighResolutionTarget(media, slides[index]);
  }, 1450);
}

function stopProjectSlides(media) {
  if (!media || !media.__slideTimer) return;
  window.clearInterval(media.__slideTimer);
  media.__slideTimer = null;
}

function positionProjectSlideshow(media) {
  if (!media) return;
  var rect = media.getBoundingClientRect();
  var gap = 10;
  var margin = 14;
  var viewportW = window.innerWidth || document.documentElement.clientWidth || 1200;
  var viewportH = window.innerHeight || document.documentElement.clientHeight || 800;
  var width = Math.min(360, Math.max(250, viewportW * 0.36));
  var height = Math.min(230, Math.max(170, viewportH * 0.32));

  if (viewportW <= 520) {
    width = Math.min(360, viewportW - margin * 2);
    height = Math.min(230, Math.max(170, viewportH * 0.34));
  }

  var left = rect.left - width - gap;
  if (left < margin) left = Math.min(rect.right + gap, viewportW - width - margin);
  if (left < margin) left = margin;
  if (left + width > viewportW - margin) left = viewportW - width - margin;

  var top = rect.top + (rect.height / 2) - (height / 2);
  if (top < margin) top = margin;
  if (top + height > viewportH - margin) top = viewportH - height - margin;

  media.style.setProperty('--kp-float-left', Math.round(left) + 'px');
  media.style.setProperty('--kp-float-top', Math.round(top) + 'px');
  media.style.setProperty('--kp-float-width', Math.round(width) + 'px');
  media.style.setProperty('--kp-float-height', Math.round(height) + 'px');
}

export function initProjectMedia(media) {
  var images = JSON.parse(media.dataset.images);
  var title = media.dataset.title;
  var highres = media.querySelector('.kp-highres');
  highres.addEventListener('click', function (event) {
    event.preventDefault();
    event.stopPropagation();
    window.open(highres.getAttribute('data-full') || url(images[0].full), '_blank', 'noopener,noreferrer');
  });
  highres.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    highres.click();
  });
  function start() { positionProjectSlideshow(media); startProjectSlides(media, images, title); }
  function follow() { if (media.matches(':hover, :focus-within')) positionProjectSlideshow(media); }
  media.addEventListener('mouseenter', start);
  media.addEventListener('mouseleave', function () { stopProjectSlides(media); });
  media.addEventListener('focusin', start);
  media.addEventListener('focusout', function () { stopProjectSlides(media); });
  window.addEventListener('resize', follow);
  window.addEventListener('scroll', follow, true);
}
