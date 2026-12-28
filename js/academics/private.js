// The private page on GitHub Pages. The password never leaves the browser: it opens the key, and the key opens the
// text and the movies, which are encrypted files (the other half is extra_utils/vault.py).
import { activate } from './movies.js';

const form = document.getElementById('unlock');
const KEPT = 'private-page-key'; // for this tab only, so a reload does not ask again

const bytes = (text) => Uint8Array.from(atob(text), (char) => char.charCodeAt(0));
const importKey = (raw) => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['decrypt']);
const decrypt = (key, data) => crypto.subtle.decrypt({ name: 'AES-GCM', iv: data.slice(0, 12) }, key, data.slice(12));

async function keyFrom(password) {
  const { salt, iterations, wrapped } = JSON.parse(form.dataset.lock);
  const typed = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: bytes(salt), iterations }, typed, 256);
  return new Uint8Array(await decrypt(await importKey(bits), bytes(wrapped))); // fails when the password is wrong
}

async function show(raw) {
  const key = await importKey(raw);
  const grid = document.getElementById('sealed');
  const cards = document.createElement('template');
  cards.innerHTML = new TextDecoder().decode(await decrypt(key, bytes(grid.dataset.text)));

  const opened = new Map();
  const open = (address, type = 'video/mp4') => {
    if (!opened.has(address)) {
      opened.set(address, fetch(address).then((answer) => {
        if (!answer.ok) throw new Error(`${address}: ${answer.status}`);
        return answer.arrayBuffer();
      }).then((data) => decrypt(key, data)).then((data) => URL.createObjectURL(new Blob([data], { type }))));
    }
    return opened.get(address);
  };
  cards.content.querySelectorAll('img[data-sealed]').forEach((img) => {
    open(img.dataset.sealed, 'image/webp').then((url) => { img.src = url; });
  });
  grid.replaceChildren(cards.content);
  activate(grid, open);
  form.hidden = true;
  grid.hidden = false;
  document.getElementById('lock-again').hidden = false;
}

function lockAgain() {
  sessionStorage.removeItem(KEPT);
  window.location.reload();
}

if (form) {
  const message = form.querySelector('.unlock-message');
  const kept = sessionStorage.getItem(KEPT);
  if (kept) show(bytes(kept)).catch(() => sessionStorage.removeItem(KEPT)); // the password was changed meanwhile

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const field = form.querySelector('input');
    const button = form.querySelector('button');
    message.textContent = 'Opening…';
    button.disabled = true;
    try {
      const raw = await keyFrom(field.value);
      await show(raw);
      sessionStorage.setItem(KEPT, btoa(String.fromCharCode(...raw)));
      message.textContent = '';
    } catch (error) {
      message.textContent = error.name === 'OperationError' ? 'Wrong password' : 'The page could not be opened. Please try again.';
      field.select();
    } finally {
      button.disabled = false;
    }
  });
  document.querySelector('.unlock-again').addEventListener('click', lockAgain);
}
