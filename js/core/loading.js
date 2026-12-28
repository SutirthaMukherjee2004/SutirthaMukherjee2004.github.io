export function runWhenIdle(fn, timeout = 1800, fallbackDelay = 250) {
  if ('requestIdleCallback' in window) window.requestIdleCallback(fn, { timeout });
  else setTimeout(fn, fallbackDelay);
}

export function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.async = true;
    script.fetchPriority = 'low';
    script.onload = resolve;
    script.onerror = reject;
    document.head.appendChild(script);
  });
}
