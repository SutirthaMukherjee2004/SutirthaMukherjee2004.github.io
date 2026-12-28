// The browser's half of extra_utils/vault.py and extra_utils/sealed.py, shared by the log in page, the service
// worker and the editor. A sealed file is cut into pieces of 1 MiB, so a movie can start before it is all here.
self.Vault = (() => {
  const CHUNK = 1 << 20;
  const EXTRA = 28; // nonce and tag
  const text = new TextEncoder();
  const bytes = (base64) => Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));

  function base64(data) {
    let out = '';
    for (let i = 0; i < data.length; i += 0x8000) out += String.fromCharCode(...data.subarray(i, i + 0x8000));
    return btoa(out);
  }

  async function derived(password, salt, iterations) {
    const typed = await crypto.subtle.importKey('raw', text.encode(password), 'PBKDF2', false, ['deriveBits']);
    const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations }, typed, 256);
    return importKey(bits);
  }

  // Not extractable: scripts can use the key but not read it.
  const importKey = (raw) => crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);

  // Fails when the password is wrong.
  async function unwrap(password, { salt, iterations, wrapped }) {
    const data = bytes(wrapped);
    const key = await derived(password, bytes(salt), iterations);
    return new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: data.slice(0, 12) }, key, data.slice(12)));
  }

  async function wrap(password, raw, iterations) {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const body = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, await derived(password, salt, iterations), raw));
    const wrapped = new Uint8Array(12 + body.length);
    wrapped.set(iv);
    wrapped.set(body, 12);
    return { salt: base64(salt), iterations, wrapped: base64(wrapped) };
  }

  const label = (name, number, size) => text.encode(`${name}|${number}|${size}`);
  const pieces = (size) => Math.max(1, Math.ceil(size / CHUNK));

  async function seal(key, name, data) {
    const out = new Uint8Array(data.length + pieces(data.length) * EXTRA);
    for (let i = 0; i < pieces(data.length); i += 1) {
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const piece = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: label(name, i, data.length) },
        key, data.subarray(i * CHUNK, (i + 1) * CHUNK));
      out.set(iv, i * (CHUNK + EXTRA));
      out.set(new Uint8Array(piece), i * (CHUNK + EXTRA) + 12);
    }
    return out;
  }

  // `data` holds whole pieces, the first of them has the number `first`.
  async function open(key, name, size, data, first = 0) {
    const out = [];
    for (let at = 0, i = first; at < data.length; at += CHUNK + EXTRA, i += 1) {
      const piece = data.subarray(at, at + CHUNK + EXTRA);
      out.push(new Uint8Array(await crypto.subtle.decrypt(
        { name: 'AES-GCM', iv: piece.slice(0, 12), additionalData: label(name, i, size) }, key, piece.slice(12))));
    }
    return new Uint8Array(await new Blob(out).arrayBuffer());
  }

  // The list of files does not know its own length beforehand, so it is sealed as one piece.
  async function openList(key, data) {
    const clear = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: data.slice(0, 12), additionalData: text.encode('index') }, key, data.slice(12));
    return JSON.parse(new TextDecoder().decode(clear));
  }

  async function sealList(key, list) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const body = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: text.encode('index') },
      key, text.encode(JSON.stringify(list)));
    return new Uint8Array(await new Blob([iv, body]).arrayBuffer());
  }

  const hex = (data) => [...data].map((byte) => byte.toString(16).padStart(2, '0')).join('');
  const newName = () => `vault/${hex(crypto.getRandomValues(new Uint8Array(16)))}.bin`;

  async function gitSha(data) { // the name git gives to these contents
    const blob = new Blob([`blob ${data.length}\0`, data]);
    return hex(new Uint8Array(await crypto.subtle.digest('SHA-1', await blob.arrayBuffer())));
  }

  // What has to survive a reload lies in IndexedDB.
  function store(mode, action) {
    return new Promise((resolve, reject) => {
      const opening = indexedDB.open('vault', 1);
      opening.onupgradeneeded = () => opening.result.createObjectStore('kept');
      opening.onerror = () => reject(opening.error);
      opening.onsuccess = () => {
        const work = opening.result.transaction('kept', mode);
        const request = action(work.objectStore('kept'));
        work.oncomplete = () => { opening.result.close(); resolve(request && request.result); };
        work.onerror = () => { opening.result.close(); reject(work.error); };
      };
    });
  }
  const kept = {
    get: (name) => store('readonly', (box) => box.get(name)),
    set: (name, value) => store('readwrite', (box) => box.put(value, name)),
    clear: () => store('readwrite', (box) => box.clear()),
  };

  return { CHUNK, EXTRA, base64, importKey, unwrap, wrap, seal, open, openList, sealList, newName, gitSha, kept };
})();
