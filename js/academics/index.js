import './graph.js';
import { hideIntro, showIntro } from './intro.js';

document.querySelector('[data-intro="hide"]').addEventListener('click', hideIntro);
document.querySelector('[data-intro="show"]').addEventListener('click', showIntro);

// Auto-hide the intro after 10 seconds (reveals and fits the full graph).
setTimeout(() => {
  if (document.getElementById('introText').style.display !== 'none') hideIntro();
}, 10000);
