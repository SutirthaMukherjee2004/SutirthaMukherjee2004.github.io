function slugFromHref(href) {
  var file = decodeURIComponent(String(href || '').split('/').pop() || '');
  return file.replace(/\.pdf$/i, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function makeImage(src, cls) {
  var img = document.createElement('img');
  img.src = src;
  img.alt = '';
  img.className = cls;
  img.loading = 'lazy';
  img.decoding = 'async';
  img.onerror = function () { img.remove(); };
  return img;
}

function addPdfVisual(card) {
  if (!card || card.querySelector('.pdf-visual')) return;
  var href = card.getAttribute('href') || '';
  var slug = card.getAttribute('data-pdf-slug') || slugFromHref(href);
  if (!slug) return;

  card.classList.add('pdf-card');
  var shell = document.createElement('div');
  shell.className = 'pdf-visual';
  shell.setAttribute('aria-hidden', 'true');
  shell.appendChild(makeImage('../images/pdf-previews/' + slug + '-cover.jpg', 'pdf-cover-image'));

  var strip = document.createElement('div');
  strip.className = 'pdf-page-strip';
  [2, 3, 4].forEach(function (page) {
    strip.appendChild(makeImage('../images/pdf-previews/' + slug + '-page-' + page + '.jpg', 'pdf-page-image'));
  });
  shell.appendChild(strip);

  window.setTimeout(function () {
    if (shell.querySelector('img')) return;
    var nativePdf = document.createElement('object');
    nativePdf.className = 'pdf-native';
    nativePdf.type = 'application/pdf';
    nativePdf.data = href + '#page=1&toolbar=0&navpanes=0&scrollbar=0';
    shell.appendChild(nativePdf);
  }, 500);

  card.insertBefore(shell, card.firstChild);
}

function initPdfVisuals() {
  document.querySelectorAll('.resources-grid a[type="application/pdf"], .resources-grid a[href$=".pdf"]').forEach(addPdfVisual);
}

initPdfVisuals();
