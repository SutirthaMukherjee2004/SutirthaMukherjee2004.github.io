// The log in on GitHub Pages. The password never leaves the browser: it opens the key, and the key opens the website.
/* global Vault */
(() => {
  // Never inside another website: there the password could be watched or the click be stolen.
  let own = window.top === window.self;
  try { own = own || window.top.location.origin === window.location.origin; } catch (error) { /* another website */ }
  if (!own) {
    document.body.textContent = 'Please open this website in a window of its own.';
    return;
  }
  const form = document.getElementById('unlock');
  const start = document.getElementById('start');
  const message = form.querySelector('.message');
  const field = form.querySelector('input[type=password]');
  const button = form.querySelector('button');

  // Browsers keep a page for ten minutes. When the website was opened for everybody meanwhile, show it at once.
  if (start) {
    fetch(window.location.href, { cache: 'reload' }).then((answer) => answer.text())
      .then((text) => { if (text && !text.includes('id="unlock"')) window.location.reload(); }).catch(() => {});
  }

  if (start) {
    start.addEventListener('click', () => {
      start.hidden = true;
      form.hidden = false;
      field.focus();
    });
  }

  function tell(worker, data) {
    return new Promise((resolve) => {
      const { port1, port2 } = new MessageChannel();
      port1.onmessage = (event) => resolve(event.data);
      worker.postMessage(data, [port2]);
    });
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!('serviceWorker' in navigator) || !crypto.subtle) {
      message.textContent = 'This browser cannot open the website. Please use a normal, not a private, window.';
      return;
    }
    message.textContent = 'Opening…';
    button.disabled = true;
    try {
      const lock = await fetch('/vault/lock.json', { cache: 'no-cache' }).then((answer) => answer.json());
      const raw = await Vault.unwrap(field.value, lock);
      await navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' });
      const { active } = await navigator.serviceWorker.ready;
      const answer = await tell(active, { vault: 'open', raw });
      if (answer !== 'open') throw new Error(answer);
      window.location.replace(/^\/(login(\.html)?|404\.html)$/.test(window.location.pathname) ? '/' : window.location.href);
    } catch (error) {
      message.textContent = error.name === 'OperationError' ? 'Wrong password' : `Please try again (${error.message}).`;
      field.select();
      button.disabled = false;
    }
  });
})();
