import { el } from '../core/dom.js';

export function initScrollTop() {
  var upIcon = '<i class="bi bi-chevron-double-up" aria-hidden="true"></i>';
  var pageBtn = el('button', 'scroll-top-page');
  pageBtn.type = 'button';
  pageBtn.setAttribute('aria-label', 'Scroll page to top');
  pageBtn.innerHTML = upIcon;
  document.body.appendChild(pageBtn);

  function updatePageButton() {
    pageBtn.classList.toggle('is-visible', window.scrollY > 260);
  }
  pageBtn.addEventListener('click', function () {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
  window.addEventListener('scroll', updatePageButton, { passive: true });
  updatePageButton();

  function hasVerticalScroll(node) {
    if (!node || node === document.body || node === document.documentElement) return false;
    var style = window.getComputedStyle(node);
    if (style.overflowY !== 'auto' && style.overflowY !== 'scroll') return false;
    return node.scrollHeight > node.clientHeight + 16 && node.clientHeight > 60;
  }

  function placePanelButton(scroller, button) {
    var rect = scroller.getBoundingClientRect();
    var visible = scroller.scrollTop > 22 && rect.bottom > 0 && rect.top < window.innerHeight && hasVerticalScroll(scroller);
    var left = Math.min(window.innerWidth - 42, Math.max(8, rect.right - 34));
    var top = Math.min(window.innerHeight - 42, Math.max(8, rect.bottom - 34));
    button.style.left = left + 'px';
    button.style.top = top + 'px';
    button.classList.toggle('is-visible', visible);
  }

  function attachPanelButton(scroller) {
    if (!hasVerticalScroll(scroller) || scroller.__sutirthaScrollTopButton) return;
    var button = el('button', 'scroll-top-panel');
    button.type = 'button';
    button.setAttribute('aria-label', 'Scroll this section to top');
    button.innerHTML = upIcon;
    document.body.appendChild(button);
    scroller.__sutirthaScrollTopButton = button;

    function update() { placePanelButton(scroller, button); }
    scroller.addEventListener('scroll', update, { passive: true });
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    button.addEventListener('click', function () {
      scroller.scrollTo({ top: 0, behavior: 'smooth' });
    });
    update();
  }

  function scanScrollers() {
    var candidates = document.querySelectorAll(
      '#kp-list, #pub-list, .timeline, #github-repos-container, .snav-drawer, [data-scroll-top]'
    );
    Array.prototype.forEach.call(candidates, attachPanelButton);
    Array.prototype.forEach.call(document.querySelectorAll('.scroll-top-panel'), function (button) {
      button.classList.remove('is-visible');
    });
    Array.prototype.forEach.call(candidates, function (node) {
      if (node.__sutirthaScrollTopButton) placePanelButton(node, node.__sutirthaScrollTopButton);
    });
  }

  var scanTimer = null;
  function scheduleScan() {
    window.clearTimeout(scanTimer);
    scanTimer = window.setTimeout(scanScrollers, 120);
  }
  scanScrollers();
  window.setTimeout(scanScrollers, 700);
  window.setTimeout(scanScrollers, 1800);
  if ('MutationObserver' in window) {
    new MutationObserver(scheduleScan).observe(document.body, { childList: true, subtree: true });
  }
}
