// The website on GitHub Pages for its logged-in owner. GitHub can only hand out files, so everything there is
// encrypted; after the log in this service worker opens the files in the browser, and passes everything that needs
// the Flask app (forms, /admin, the API) to the copy of it that runs in the page (js/vault/shell.js).
/* global Vault */
importScripts('/js/vault/crypto.js');

const { CHUNK, EXTRA } = Vault;
const MOST = 4; // pieces per answer while a movie plays
const SAFE = { // what GitHub Pages cannot say
  'Content-Security-Policy': "frame-ancestors 'self'", 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin',
};
const RAW = 'https://raw.githubusercontent.com/';
let session;          // {key, until}
let list;             // the list of files, see extra_utils/sealed.py
let checked = 0;
let engine;           // a port to the Flask app in the page
let runner;           // the id of that page
let waiting = [];     // requests that wait for it

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

async function currentKey() {
  if (session === undefined) session = await Vault.kept.get('session').catch(() => null) || null;
  if (session && session.until < Date.now()) await forget();
  return session && session.key;
}

async function forget() {
  session = null;
  list = undefined;
  engine = null;
  await Vault.kept.clear();
  await Promise.all([caches.delete('program'), caches.delete('files')]);
}

async function newest(key) {
  const answer = await fetch('/vault/index.bin', { cache: 'no-cache' });
  if (!answer.ok) throw new Error(`index: ${answer.status}`);
  return Vault.openList(key, new Uint8Array(await answer.arrayBuffer()));
}

// GitHub Pages needs a minute to show a change; the page that made it sends its newer list here.
async function files(key, look) {
  if (!list) list = await Vault.kept.get('list');
  if (!list || (look && Date.now() - checked > 30000)) {
    checked = Date.now();
    try {
      const online = await newest(key);
      if (!list || online.v > list.v) list = online;
    } catch (error) {
      if (error.name === 'OperationError' || !list) throw error;
    }
  }
  return list;
}

async function sealed(bin, from, to) {
  const headers = { Range: `bytes=${from}-${to}` };
  let answer = await fetch(`/${bin}`, { headers });
  if (answer.status === 404) answer = await fetch(`${list.raw || RAW}${list.repo}/${list.branch}/${bin}`, { headers });
  if (!answer.ok) throw new Error(`${bin}: ${answer.status}`);
  const data = new Uint8Array(await answer.arrayBuffer());
  return answer.status === 206 ? data : data.subarray(from, to + 1);
}

// The editor's program (12 MB), and pictures, styles and scripts that were shown once, stay in the browser, still encrypted,
// so they are there at once the next time. The name of a file changes with its contents, so nothing old is ever shown.
const tidied = {};
async function keptFile(entry, where) {
  const box = await caches.open(where);
  const address = `/${entry.b}`;
  const old = await box.match(address);
  if (old) return new Uint8Array(await old.arrayBuffer());
  const data = await sealed(entry.b, 0, entry.n + Math.max(1, Math.ceil(entry.n / CHUNK)) * EXTRA - 1);
  await box.put(address, new Response(data)).catch(() => {});
  if (tidied[where] !== list.v) { // throw away what the website no longer has
    tidied[where] = list.v;
    const used = new Set(Object.values(list.files).map(({ b }) => `/${b}`));
    for (const request of await box.keys()) if (!used.has(new URL(request.url).pathname)) await box.delete(request);
  }
  return data;
}

async function pieces(key, entry, first, last) {
  const total = entry.n + Math.max(1, Math.ceil(entry.n / CHUNK)) * EXTRA;
  const end = Math.min(total, (last + 1) * (CHUNK + EXTRA)) - 1;
  return Vault.open(key, entry.b, entry.n, await sealed(entry.b, first * (CHUNK + EXTRA), end), first);
}

async function opened(key, entry, range, keep) {
  const headers = { 'Content-Type': entry.t, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store', ...SAFE };
  const wish = /^bytes=(\d+)-(\d*)$/.exec(range || '');
  const lastPiece = Math.max(0, Math.ceil(entry.n / CHUNK) - 1);
  if (wish) {
    const from = Number(wish[1]);
    if (from >= entry.n) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${entry.n}` } });
    const first = Math.floor(from / CHUNK);
    const last = Math.min(lastPiece, first + MOST - 1, wish[2] ? Math.floor(Number(wish[2]) / CHUNK) : Infinity);
    const data = await pieces(key, entry, first, last);
    const to = Math.min(wish[2] ? Number(wish[2]) : Infinity, first * CHUNK + data.length - 1);
    const part = data.subarray(from - first * CHUNK, to + 1 - first * CHUNK);
    return new Response(part, {
      status: 206, headers: { ...headers, 'Content-Length': part.length, 'Content-Range': `bytes ${from}-${to}/${entry.n}` },
    });
  }
  headers['Content-Length'] = entry.n;
  if (keep || lastPiece < MOST) {
    return new Response(await Vault.open(key, entry.b, entry.n, await keptFile(entry, keep ? 'program' : 'files'), 0), { headers });
  }
  let next = 0;
  return new Response(new ReadableStream({
    async pull(stream) {
      stream.enqueue(await pieces(key, entry, next, Math.min(lastPiece, next + MOST - 1)));
      next += MOST;
      if (next > lastPiece) stream.close();
    },
  }), { headers });
}

// --- the Flask app in the page

function connected() {
  if (engine) return Promise.resolve(engine);
  return new Promise((resolve, reject) => {
    const entry = { resolve, reject };
    waiting.push(entry);
    self.clients.matchAll({ includeUncontrolled: true, type: 'window' })
      .then((pages) => pages.forEach((page) => page.postMessage({ vault: 'who runs the app' })));
    setTimeout(() => {
      waiting = waiting.filter((other) => other !== entry);
      reject(new Error('the editor did not start'));
    }, 120000);
  });
}

// A page that was closed or loaded anew does not answer any more; waiting for it would only cost time.
async function running() {
  if (engine && runner && !await self.clients.get(runner)) engine = null;
  return engine;
}

async function ask(request, once) {
  await running();
  const port = await connected();
  const url = new URL(request.url);
  const body = ['GET', 'HEAD'].includes(request.method) ? null : await request.clone().arrayBuffer();
  const answer = await new Promise((resolve) => {
    const { port1, port2 } = new MessageChannel();
    const gone = setTimeout(() => resolve(null), 5000); // the page answers at once that it is working on it
    port1.onmessage = ({ data }) => { clearTimeout(gone); if (data !== 'working') resolve(data); };
    port.postMessage({ method: request.method, url: url.pathname + url.search, type: request.headers.get('Content-Type'), body }, [port2]);
  });
  if (!answer) {
    engine = null; // that page was closed
    if (once) throw new Error('the editor does not answer');
    return ask(request, true);
  }
  const headers = new Headers(answer.headers);
  if (answer.status >= 300 && answer.status < 400) {
    return Response.redirect(new URL(headers.get('Location'), request.url), answer.status);
  }
  return new Response([204, 304].includes(answer.status) ? null : answer.body, { status: answer.status, headers });
}

const note = (message) => new Response(`<!DOCTYPE html><meta charset="utf-8"><body style="background:#0d1117;color:#c9d1d9;`
  + `font:16px sans-serif;padding:3rem;text-align:center">${message}`, { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } });

async function answer(event) {
  const { request } = event;
  const url = new URL(request.url);
  if (url.pathname.startsWith('//')) return Response.redirect('/', 303); // looks like the address of another website
  const key = await currentKey();
  if (!key) return fetch(request);
  let path = decodeURIComponent(url.pathname).slice(1);
  if (path === '' || path.endsWith('/')) path = path.startsWith('admin') ? path : `${path}index.html`;
  if (path === 'logout') {
    await forget();
    return Response.redirect('/', 303);
  }
  if (path === 'login' || path === 'login.html') return Response.redirect('/', 303);

  let all;
  try {
    all = await files(key, request.mode === 'navigate');
  } catch (error) {
    if (error.name === 'OperationError') await forget(); // the website has a new key
    return fetch(request);
  }
  const entry = all.files[path];
  const writes = request.method !== 'GET' && request.method !== 'HEAD';
  // Another website may send a form to a whole window, never into a frame of this one.
  if (writes && request.destination === 'document') return note('Not allowed');

  if (request.mode === 'navigate' && request.destination === 'document' && (!entry || entry.t.startsWith('text/html'))) {
    return opened(key, all.files['vault/shell.html'], null);
  }
  if (!writes && entry) {
    if (entry.p && await running()) { // the app knows the latest changes; without it, the page as it was saved
      try { return await ask(request, true); } catch (error) { /* that tab was closed */ }
    }
    if (all.open && !entry.p && !entry.x) { // a public website has its files unencrypted
      const online = await fetch(request);
      if (online.status !== 404) return online;
    } else {
      try {
        return await opened(key, entry, request.headers.get('Range'), /^(vendor\/pyodide|vault)\//.test(path));
      } catch (error) {
        if (!engine) throw error;
      }
    }
  }
  try {
    return await ask(request);
  } catch (error) {
    return note(`The editor could not be reached (${error.message}). Please reload the page.`);
  }
}

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || /^\/(vault\/(index\.bin|lock\.json|[0-9a-f]{32}\.bin)|sw\.js)$/.test(url.pathname)) return;
  event.respondWith(answer(event));
});

self.addEventListener('message', (event) => {
  const { data, ports } = event;
  if (data.vault === 'open') { // from the log in page
    event.waitUntil((async () => {
      try {
        const key = await Vault.importKey(data.raw);
        await forget();
        list = await newest(key);
        checked = Date.now();
        session = { key, until: Date.now() + 12 * 3600 * 1000 };
        await Vault.kept.set('session', session);
        ports[0].postMessage('open');
      } catch (error) {
        ports[0].postMessage(error.message || 'error');
      }
    })());
  } else if (data.vault === 'app') { // the page that runs the Flask app
    [engine] = ports;
    runner = event.source && event.source.id;
    waiting.splice(0).forEach(({ resolve }) => resolve(engine));
  } else if (data.vault === 'list') { // that page has changed something
    list = data.list;
    event.waitUntil(Vault.kept.set('list', list));
  }
});
