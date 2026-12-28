// Resolved from this file's own address, so it works at any page depth.
const SITE_ROOT = new URL('../../', import.meta.url);

export function siteUrl(path) {
  return new URL(path, SITE_ROOT).href;
}

// Figures and pages in the research data are written relative to research/.
export function researchUrl(path) {
  return new URL(path, siteUrl('research/')).href;
}

export function previewSrc(src) {
  if (!src || typeof src !== 'string') return src;
  return src.replace('paper-figures-web/', 'paper-figures-thumb/');
}
