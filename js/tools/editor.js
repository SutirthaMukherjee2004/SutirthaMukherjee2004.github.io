/* In-place text editor: add #edit to a page's address.

   Every element marked data-ed="..." becomes editable. Save sends the text to the
   API, so it needs the site running in Flask and an admin login. On GitHub Pages,
   where there is no server, Save writes data/content/<page>.json into your project
   folder instead (or downloads it, in browsers without folder access).

   The passphrase only keeps visitors from opening the editor by accident; the
   login, or your own project folder, is what protects the text. */
import { apiUrl, getJSON } from '../core/api.js';
import { el, qsa } from '../core/dom.js';
import { siteUrl } from '../core/paths.js';

const PASS = 'smukh-edit';
const blocks = () => qsa('[data-ed]');
let toastTimer;
let projectFolder = null;

function injectCSS() {
  if (document.getElementById('sed-css')) return;
  const link = document.createElement('link');
  link.id = 'sed-css';
  link.rel = 'stylesheet';
  link.href = siteUrl('css/tools/editor.css');
  document.head.appendChild(link);
}

function toast(html, ms = 5000) {
  let box = document.getElementById('sed-toast');
  if (!box) {
    box = el('div');
    box.id = 'sed-toast';
    document.body.appendChild(box);
  }
  box.innerHTML = html;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.remove(), ms);
}

const isOn = () => Boolean(document.getElementById('sed-bar'));

function enable() {
  injectCSS();
  if (!blocks().length) {
    toast('No editable text is marked on this page. Its full text is in the admin, under <b>Page text</b>.');
    return;
  }
  blocks().forEach((node) => {
    // Always edit the English text, never a translation of it.
    if (node.hasAttribute('data-lang-original-html')) node.innerHTML = node.getAttribute('data-lang-original-html');
    node.setAttribute('contenteditable', 'true');
    node.classList.add('sed-editable');
  });
  const bar = el('div');
  bar.id = 'sed-bar';
  bar.innerHTML = '<span>Editing <b class="c">' + blocks().length + '</b> text blocks</span>' +
    '<button class="save"><i class="bi bi-check-lg"></i> Save &amp; keep</button><button class="exit"><i class="bi bi-x-lg"></i> Exit</button>';
  document.body.appendChild(bar);
  bar.querySelector('.save').addEventListener('click', save);
  bar.querySelector('.exit').addEventListener('click', disable);
}

function disable() {
  blocks().forEach((node) => {
    node.removeAttribute('contenteditable');
    node.classList.remove('sed-editable');
  });
  document.getElementById('sed-bar').remove();
  if (location.hash.toLowerCase() === '#edit') history.replaceState(null, '', location.pathname + location.search);
}

async function save() {
  const key = document.querySelector('meta[name="content-key"]').content;
  const edits = {};
  blocks().forEach((node) => {
    edits[node.dataset.ed] = node.innerHTML;
    node.setAttribute('data-lang-original-html', node.innerHTML);
  });

  const response = await fetch(apiUrl('content/' + key), {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(edits),
  }).catch(() => null);

  if (response && response.ok) toast('Saved to the database.');
  else if (response && response.status === 401) {
    toast('Please <a href="' + siteUrl('login') + '" target="_blank">log in</a> first, then press Save again.', 9000);
  } else if (response && response.status === 400) toast('Not saved: ' + (await response.json()).message);
  else await saveToFile(key, edits);
}

async function saveToFile(key, edits) {
  const name = key + '.json';
  const current = await getJSON('content/' + key).catch(() => ({}));
  const text = JSON.stringify({ ...current, ...edits }, null, 2) + '\n';

  if (window.showDirectoryPicker) {
    try {
      if (!projectFolder) {
        toast('Pick your website <b>project folder</b>…');
        projectFolder = await window.showDirectoryPicker({ mode: 'readwrite', id: 'smukh-repo' });
      }
      const data = await projectFolder.getDirectoryHandle('data');
      const folder = await data.getDirectoryHandle('content');
      const writer = await (await folder.getFileHandle(name)).createWritable();
      await writer.write(text);
      await writer.close();
      toast('Saved to <b>data/content/' + name + '</b>. Publish the site to make it live.');
      return;
    } catch (e) { /* cancelled or not the project folder: download instead */ }
  }
  const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
  const link = el('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
  toast('Downloaded <b>' + name + '</b>. Put it in <b>data/content/</b> and publish the site.');
}

function sync() {
  const wanted = location.hash.toLowerCase() === '#edit';
  if (!wanted && isOn()) disable();
  if (!wanted || isOn()) return;
  // The logged-in owner has already proved who they are.
  if (document.querySelector('.owner-bar') || window.prompt('Edit passphrase:') === PASS) enable();
  else toast('Wrong passphrase.');
}

window.addEventListener('hashchange', sync);
sync();
