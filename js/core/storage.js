// localStorage throws in some private-browsing modes; the site still works without it.
export function readStored(key) {
  try { return localStorage.getItem(key); }
  catch (e) { return null; }
}

export function writeStored(key, value) {
  try { localStorage.setItem(key, value); }
  catch (e) { /* not persisted */ }
}
