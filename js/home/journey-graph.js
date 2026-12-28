import { getJSON } from '../core/api.js';
import { siteUrl } from '../core/paths.js';

const svgNS = 'http://www.w3.org/2000/svg';

// Which graph nodes light up while a timeline card (data-highlight) is hovered.
const highlightLogic = {
    "sem2": d => d.id === "sem2" || d.id === "summer1",
    "astronomy-institutes": d => d.id === "winter1",
    "iisc-summer": d => d.id === "summer2",
    "mpp-summer": d => d.id === "summer3" || d.id === "winter4",
    "sem8": d => d.id === "sem8",
    "iitm-bs": d => d.type && d.type.startsWith("iitm"),
    "tifr-all": d => d.type && d.type.startsWith("tifr"),
    "tifr-summer": d => d.id === "tifr_summer2",
    "tifr-pre-summer": d => d.id === "tifr_pre_summer"
};

function nodeColor(d) {
    if (d.type && d.type.startsWith('iitm')) return '#f39c12';
    if (d.type && d.type.startsWith('tifr')) {
        if (d.type === 'tifr-summer') return '#f0b429';
        if (d.type === 'tifr-winter') return '#7cc0ff';
        return '#d946ef';
    }
    if (d.type === 'semester') return '#4a90c2';
    if (d.type === 'summer') return '#ff6b35';
    if (d.type === 'winter') return '#58a6ff';
    return '#8b949e';
}

function linkColor(d) {
    if (d.direct) return '#3c434d';
    if ((d.source && d.source.startsWith('tifr')) || (d.target && d.target.startsWith('tifr'))) return '#b832d4';
    if ((d.source && d.source.startsWith('iitm')) || (d.target && d.target.startsWith('iitm'))) return '#6d5532';
    return '#3c434d';
}

export async function renderJourneyGraph() {
  const miniGraphEl = document.getElementById('miniGraph');
  const miniGraphData = await getJSON('journey/summary');
  const miniNodeEls = [];
  const miniSvg = document.createElementNS(svgNS, 'svg');
  miniSvg.setAttribute('width', '100%');
  miniSvg.setAttribute('height', '100%');
  miniSvg.setAttribute('viewBox', '0 0 430 320');
  miniSvg.addEventListener('click', function () { window.location.href = siteUrl('teaching.html'); });
  miniGraphEl.appendChild(miniSvg);

  const linkLayer = document.createElementNS(svgNS, 'g');
  const nodeLayer = document.createElementNS(svgNS, 'g');
  miniSvg.appendChild(linkLayer);
  miniSvg.appendChild(nodeLayer);

  const nodeById = {};
  miniGraphData.nodes.forEach(function (n) { nodeById[n.id] = n; });

  miniGraphData.links.forEach(function (d) {
      const source = nodeById[d.source] || {};
      const target = nodeById[d.target] || {};
      const line = document.createElementNS(svgNS, 'line');
      line.setAttribute('stroke', linkColor(d));
      line.setAttribute('stroke-width', '1.35');
      line.setAttribute('stroke-opacity', '0.75');
      line.setAttribute('x1', source.x || 0);
      line.setAttribute('y1', source.y || 0);
      line.setAttribute('x2', target.x || 0);
      line.setAttribute('y2', target.y || 0);
      linkLayer.appendChild(line);
  });

  miniGraphData.nodes.forEach(function (d) {
      const g = document.createElementNS(svgNS, 'g');
      g.setAttribute('transform', 'translate(' + d.x + ',' + d.y + ')');
      const circle = document.createElementNS(svgNS, 'circle');
      circle.setAttribute('r', d.size);
      circle.setAttribute('fill', nodeColor(d));
      circle.setAttribute('stroke', '#e6edf3');
      circle.setAttribute('stroke-width', '0.8');
      const label = document.createElementNS(svgNS, 'text');
      label.textContent = d.name;
      label.setAttribute('font-size', '8px');
      label.setAttribute('fill', '#c9d1d9');
      label.setAttribute('text-anchor', 'middle');
      label.setAttribute('dy', d.size + 12);
      g.appendChild(circle);
      g.appendChild(label);
      nodeLayer.appendChild(g);
      miniNodeEls.push({ data: d, circle: circle });
  });

  // --- Hover Functionality for Academic Graph ---
  document.querySelectorAll('.timeline-item').forEach(item => {
      const highlightType = item.dataset.highlight;
      if (highlightLogic[highlightType]) {
          item.addEventListener('mouseenter', () => {
              miniNodeEls.forEach(function (node) {
                  if (highlightLogic[highlightType](node.data)) {
                      node.circle.setAttribute('fill', '#39d353');
                      node.circle.setAttribute('r', node.data.size * 1.5);
                  }
              });
          });
          item.addEventListener('mouseleave', () => {
              miniNodeEls.forEach(function (node) {
                  node.circle.setAttribute('fill', nodeColor(node.data));
                  node.circle.setAttribute('r', node.data.size);
              });
          });
      }
  });
}
