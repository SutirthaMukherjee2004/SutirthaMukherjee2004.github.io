import { readStored, writeStored } from '../core/storage.js';

const LOVE_KEY = 'sutirtha-loved-site';

export function initLoveCounter() {
  const button = document.querySelector('.site-love-toggle');

  function show(loved) {
    button.classList.toggle('is-loved', loved);
    button.setAttribute('aria-label', loved ? 'Website loved' : 'Love this website');
    button.querySelector('.site-love-count').textContent = Number(button.dataset.count) + (loved ? 1 : 0);
  }

  show(readStored(LOVE_KEY) === '1');
  button.addEventListener('click', () => {
    if (readStored(LOVE_KEY) === '1') return;
    writeStored(LOVE_KEY, '1');
    show(true);
    const hit = new Image();
    hit.referrerPolicy = 'no-referrer-when-downgrade';
    hit.src = button.dataset.counterUrl + '&t=' + Date.now();
  });
}
