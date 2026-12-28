import { writeStored } from '../core/storage.js';

const THEME_KEY = 'sutirtha-theme';

export function initTheme() {
  const button = document.querySelector('.theme-toggle');
  const root = document.documentElement;

  function syncButton(theme) {
    button.setAttribute('aria-label', theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode');
    button.setAttribute('aria-pressed', theme === 'light' ? 'true' : 'false');
    button.dataset.mode = theme;
  }

  // theme-boot.js has already applied the stored theme.
  syncButton(root.getAttribute('data-theme'));

  button.addEventListener('click', () => {
    const next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    writeStored(THEME_KEY, next);
    root.setAttribute('data-theme', next);
    document.body.classList.toggle('light-mode', next === 'light');
    syncButton(next);
  });
}
