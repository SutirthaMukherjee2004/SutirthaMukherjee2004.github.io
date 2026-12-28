import { getJSON } from '../core/api.js';
import { qsa } from '../core/dom.js';
import { readStored, writeStored } from '../core/storage.js';

const LANG_KEY = 'sutirtha-lang';
const LANGS = ['en', 'hi', 'bn'];

const dictionaries = { en: { html: {}, text: {} } };
let button;
let scanTimer = null;

function readLanguage() {
  const stored = readStored(LANG_KEY);
  return LANGS.includes(stored) ? stored : 'en';
}

function syncButton(lang) {
  const next = LANGS[(LANGS.indexOf(lang) + 1) % LANGS.length];
  button.textContent = lang.toUpperCase();
  button.dataset.lang = lang;
  button.setAttribute('aria-label', 'Language: ' + lang.toUpperCase() + '. Switch to ' + next.toUpperCase() + '.');
  button.setAttribute('title', 'Language: EN / HI / BN');
}

function translateHtml(node, key, lang) {
  if (!node.hasAttribute('data-lang-original-html')) {
    node.setAttribute('data-lang-original-html', node.innerHTML);
  }
  const html = lang === 'en' ? node.getAttribute('data-lang-original-html') : dictionaries[lang].html[key];
  if (html && node.innerHTML !== html) node.innerHTML = html;
}

function translateText(node, lang) {
  if (!node.hasAttribute('data-lang-original-text')) {
    node.setAttribute('data-lang-original-text', node.textContent.trim());
  }
  const original = node.getAttribute('data-lang-original-text');
  const text = lang === 'en' ? original : dictionaries[lang].text[original];
  if (text && node.textContent !== text) node.textContent = text;
}

async function applyLanguage(lang) {
  syncButton(lang);
  if (!dictionaries[lang]) {
    try { dictionaries[lang] = await getJSON('translations/' + lang); }
    catch (e) { return; }
    if (readLanguage() !== lang) return;  // switched again while loading
  }
  document.documentElement.setAttribute('lang', lang);
  qsa('[data-ed]').forEach((node) => translateHtml(node, node.getAttribute('data-ed'), lang));
  qsa('.pub-note').slice(0, 1).forEach((node) => translateHtml(node, 'pub-note', lang));
  qsa('.kp-blurb').forEach((node) => translateText(node, lang));
  qsa('.timeline [data-translation]').forEach((node) => translateHtml(node, node.dataset.translation, lang));
}

function scheduleApply() {
  window.clearTimeout(scanTimer);
  scanTimer = window.setTimeout(() => {
    // While the owner is typing in #edit mode, never overwrite the text.
    if (!document.getElementById('sed-bar')) applyLanguage(readLanguage());
  }, 80);
}

export function initLanguage() {
  button = document.querySelector('.language-toggle');
  button.addEventListener('click', () => {
    const next = LANGS[(LANGS.indexOf(readLanguage()) + 1) % LANGS.length];
    writeStored(LANG_KEY, next);
    applyLanguage(next);
  });
  applyLanguage(readLanguage());
  // Translate text that is added later too.
  new MutationObserver(scheduleApply).observe(document.body, { childList: true, subtree: true });
}
