import { qsa } from '../core/dom.js';
import { initProjectMedia } from './project-media.js';

// The cards come from templates/home/_projects.html; this adds the filter and the slideshows.
export function initProjects() {
  const tabs = qsa('#kp-filters .kp-tab');
  const cards = qsa('#kp-list .kp-item');

  tabs.forEach((tab) => tab.addEventListener('click', () => {
    tabs.forEach((other) => other.classList.toggle('active', other === tab));
    cards.forEach((card) => { card.hidden = Boolean(tab.dataset.category) && card.dataset.category !== tab.dataset.category; });
    // The first two that are shown carry the New badge.
    cards.filter((card) => !card.hidden).forEach((card, index) => { card.querySelector('.kp-new-badge').hidden = index > 1; });
  }));

  qsa('.kp-media').forEach(initProjectMedia);
}
