// Classic script on purpose: it runs before first paint so the page never flashes the wrong theme.
(function () {
  var theme = 'dark';
  try { if (localStorage.getItem('sutirtha-theme') === 'light') theme = 'light'; } catch (e) { /* default */ }
  document.documentElement.setAttribute('data-theme', theme);
  document.body.classList.toggle('light-mode', theme === 'light');
})();
