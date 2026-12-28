let publications = [];
let pubHistogramResizeTimer = null;
let pubHistogramWidth = 0;

function measurePubHistogramWidth() {
  var target = document.getElementById('pub-joint-histo');
  if (!target) return 0;
  var rect = target.getBoundingClientRect ? target.getBoundingClientRect() : null;
  return Math.round((rect && rect.width) || target.clientWidth || 0);
}

function schedulePubHistogramResize() {
  window.clearTimeout(pubHistogramResizeTimer);
  pubHistogramResizeTimer = window.setTimeout(function () {
    var width = measurePubHistogramWidth();
    if (!width || Math.abs(width - pubHistogramWidth) <= 2) return;
    renderPubHistograms();
  }, 120);
}

function initPubHistogramResize() {
  var target = document.getElementById('pub-joint-histo');
  if (!target || target.__sutirthaPubResizeReady) return;
  target.__sutirthaPubResizeReady = true;
  pubHistogramWidth = measurePubHistogramWidth();
  if ('ResizeObserver' in window) {
    new ResizeObserver(schedulePubHistogramResize).observe(target.parentElement || target);
  }
  window.addEventListener('resize', schedulePubHistogramResize, { passive: true });
}

function renderJointHistogram(targetId, pubCounts, cumulativeCitations) {
  var target = document.getElementById(targetId);
  if (!target) return;
  target.innerHTML = '';
  var valueYears = Array.from(new Set(
    Object.keys(pubCounts).concat(Object.keys(cumulativeCitations))
  )).map(function (y) { return parseInt(y, 10); }).sort(function (a, b) { return a - b; });
  if (!valueYears.length) return;
  var minYear = valueYears[0];
  var maxYear = valueYears[valueYears.length - 1];
  var years = [];
  for (var year = minYear; year <= maxYear; year++) years.push(year);
  var maxPapers = Math.max(1, Math.max.apply(null, years.map(function (y) { return pubCounts[y] || 0; })));
  var maxCites = Math.max(1, Math.max.apply(null, years.map(function (y) { return cumulativeCitations[y] || 0; })));
  var maxY = Math.max(maxPapers, maxCites);
  var histo = document.createElement('div');
  histo.className = 'pub-histo';
  var targetWidth = Math.max(96, measurePubHistogramWidth() || target.clientWidth || 260);
  var axisStart = targetWidth < 210 ? 28 : 34;
  var availableWidth = Math.max(84, targetWidth - axisStart - 12);
  var responsiveWidth = Math.min(availableWidth, Math.max(84, targetWidth * 0.62));
  var groupWidth = Math.max(14, Math.min(22, Math.floor(responsiveWidth / Math.max(years.length, 1))));
  var barWidth = Math.max(3, Math.min(4, Math.floor((groupWidth - 2) / 2)));
  var groupGap = 0;
  var activeSpan = Math.max(0, (years.length - 1) * (groupWidth + groupGap));
  histo.style.setProperty('--pub-group-width', groupWidth + 'px');
  histo.style.setProperty('--pub-group-half', (groupWidth / 2) + 'px');
  histo.style.setProperty('--pub-group-gap', groupGap + 'px');
  histo.style.setProperty('--pub-bar-width', barWidth + 'px');
  histo.style.setProperty('--pub-axis-start', axisStart + 'px');
  histo.style.setProperty('--pub-axis-active', activeSpan + 'px');
  var bars = document.createElement('div');
  bars.className = 'pub-histo-bars';
  years.forEach(function (y, i) {
    var papers = pubCounts[y] || 0;
    var cites = cumulativeCitations[y] || 0;
    var group = document.createElement('div');
    group.className = 'pub-histo-year-group';
    group.title = y + ': ' + papers + ' paper' + (papers === 1 ? '' : 's') + ', ' + cites + ' cumulative citation' + (cites === 1 ? '' : 's');
    var paperBar = document.createElement('div');
    paperBar.className = 'pub-histo-bar paper';
    paperBar.style.height = (papers ? 6 + (papers / maxY) * 98 : 2) + 'px';
    var citeBar = document.createElement('div');
    citeBar.className = 'pub-histo-bar citation';
    citeBar.style.height = (cites ? 6 + (cites / maxY) * 98 : 2) + 'px';
    group.appendChild(paperBar);
    group.appendChild(citeBar);
    bars.appendChild(group);
  });
  histo.appendChild(bars);
  var yearLabels = years.map(function (y) {
    return '<span class="pub-histo-year">' + y + '</span>';
  }).join('');
  var midY = Math.ceil(maxY / 2);
  histo.insertAdjacentHTML('beforeend',
    '<div class="pub-histo-y-axis" aria-hidden="true">' +
      '<span class="pub-histo-y-mark top">' + maxY + '</span>' +
      '<span class="pub-histo-y-mark mid">' + midY + '</span>' +
      '<span class="pub-histo-y-mark zero">0</span>' +
    '</div>' +
    '<div class="pub-histo-axis"></div>' +
    '<div class="pub-histo-axis-active"></div>' +
    '<span class="pub-histo-handle start" aria-hidden="true"></span>' +
    '<span class="pub-histo-handle end" aria-hidden="true"></span>' +
    '<div class="pub-histo-years">' + yearLabels + '</div>');
  target.appendChild(histo);
  var legend = document.createElement('div');
  legend.className = 'pub-histo-legend';
  legend.innerHTML =
    '<span class="pub-histo-key" style="--key-color: #8fd3ff">papers</span>' +
    '<span class="pub-histo-key" style="--key-color: #aeb4bd">cumulative citations</span>';
  target.appendChild(legend);
}

function renderPubHistograms() {
  pubHistogramWidth = measurePubHistogramWidth();
  var pubCounts = {};
  var citationCounts = {};
  publications.forEach(function (p) {
    pubCounts[p.year] = (pubCounts[p.year] || 0) + 1;
    citationCounts[p.year] = (citationCounts[p.year] || 0) + (p.citations || 0);
  });
  var citationYears = Object.keys(citationCounts).map(function (y) { return parseInt(y, 10); }).sort(function (a, b) { return a - b; });
  var cumulativeCitations = {};
  if (citationYears.length) {
    var running = 0;
    for (var year = citationYears[0]; year <= citationYears[citationYears.length - 1]; year++) {
      running += citationCounts[year] || 0;
      cumulativeCitations[year] = running;
    }
  }
  renderJointHistogram('pub-joint-histo', pubCounts, cumulativeCitations);
}

export function initPubHistogram(items) {
  publications = items;
  renderPubHistograms();
  initPubHistogramResize();
}
