/* Uses the global d3 loaded in the page head. */
import { getJSON } from '../core/api.js';

const allGraphData = await getJSON('journey/graph');

// Size the graph to the on-screen space from its top to the bottom of the
// viewport, so the container never extends past the fold (which is what made
// the graph land cropped on tall/16" screens).
function sizeGraph() {
    const el = document.getElementById("graph");
    if (!el) return 0;
    const top = el.getBoundingClientRect().top;   // distance from viewport top
    const h = Math.max(360, Math.floor(window.innerHeight - top - 12));
    el.style.height = h + "px";
    return h;
}
sizeGraph();

// D3.js Graph Setup
const svg = d3.select("#graph").append("svg")
    .attr("width", "100%")
    .attr("height", "100%");

let width = document.getElementById("graph").clientWidth;
let height = document.getElementById("graph").clientHeight;

// Update dimensions on window resize
window.addEventListener('resize', () => {
    sizeGraph();
    width = document.getElementById("graph").clientWidth;
    height = document.getElementById("graph").clientHeight;
    svg.attr("width", width).attr("height", height);
    simulation.force("center", d3.forceCenter(width / 2, height / 2));
    simulation.alpha(0.3).restart();
});

const g = svg.append("g");
// While true, the view auto-fits every tick so the whole graph is ALWAYS
// visible (even during the intro popup / settling). It turns off the moment
// the user zooms or pans by hand, so we never fight their gesture.
let autoFit = true;
const zoom = d3.zoom()
    .scaleExtent([0.1, 8])
    .on("zoom", (event) => {
        if (event.sourceEvent) autoFit = false; // a real user gesture -> hand over control
        g.attr("transform", event.transform);
    });
svg.call(zoom);

let link = g.append("g").selectAll("line");
let node = g.append("g").selectAll("g");
const graphCluster = d => {
    const id = d && d.id ? d.id : "";
    if (id === "iitm_bs" || id.startsWith("iitm_")) return "iitm";
    if (id === "tifr_main" || id.startsWith("tifr_")) return "tifr";
    return "iiser";
};
const graphAnchorX = d => {
    const sidebarWidth = 220;
    const availableWidth = Math.max(420, width - sidebarWidth);
    const anchors = {
        iiser: availableWidth * 0.14,
        tifr: availableWidth * 0.50,
        iitm: availableWidth * 0.86
    };
    return anchors[graphCluster(d)] || anchors.tifr;
};
const graphLabel = d => {
    if (!d) return "";
    if (d.type === "central" || d.type === "semester" || d.id.endsWith("_dept") || d.id.endsWith("_hub") || d.id.includes("physics_")) {
        return d.name || "";
    }
    if (d.code) return d.code;
    if (typeof d.semester === "number") return (d.id || d.name || "").replace(/_\d+$/, "");
    if (typeof d.semester === "string" && d.id.startsWith("tifr_phy")) return (d.name || "").split(/\s+/)[0];
    if (typeof d.semester === "string" && d.id.startsWith("iitm_")) return d.code || (d.id || "").replace(/^iitm_/, "").toUpperCase();
    return d.name || d.id || "";
};

const simulation = d3.forceSimulation()
    .force("link", d3.forceLink()
        .id(d => d.id)
        .distance(d => d.distance || 200)
        .strength(d => d.strength || 0.1))
    .force("charge", d3.forceManyBody().strength(d => d.type === "central" ? -820 : -520))
    .force("collision", d3.forceCollide().radius(d => d.size + 8))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("x", d3.forceX(d => graphAnchorX(d)).strength(d => d.type === "central" ? 0.22 : 0.12))
    .force("y", d3.forceY(height / 2).strength(0.05));

function updateGraph() {
    const showSemesters = document.getElementById("toggleSemesters").checked;
    const showCourses = document.getElementById("toggleCourses").checked;
    const showLabs = document.getElementById("toggleLabs").checked;

    const filteredNodes = allGraphData.nodes.filter(d => {
        const isTifrPathNode = ["tifr-admin", "tifr-project", "tifr-warning", "tifr-terminal"].includes(d.type) || d.id === "tifr_core_summary";
        const isIitmPathNode = ["iitm-level", "iitm-award", "iitm-note"].includes(d.type);
        if (!showSemesters && d.type === 'semester') return false;
        if (!showCourses && d.type !== 'semester' && d.type !== 'central' && !isTifrPathNode && !isIitmPathNode && !d.id.endsWith('_dept') && !d.id.endsWith('_hub') && !d.id.includes('physics_')) return false;
        if (!showLabs && (d.type === 'lab' || d.type === 'tifr-lab')) return false;
        return true;
    });

    const nodeIdSet = new Set(filteredNodes.map(n => n.id));
    const filteredLinks = allGraphData.links.filter(l =>
        nodeIdSet.has(l.source.id || l.source) && nodeIdSet.has(l.target.id || l.target)
    );

    node = node.data(filteredNodes, d => d.id).join(
        enter => {
            const g = enter.append("g").call(drag(simulation));
            g.append("circle")
                .attr("class", d => `node node-${d.type}`)
                .attr("r", d => d.size);
            g.append("text")
                .attr("class", "node-label")
                .attr("dy", d => d.size + 12)
                .text(d => graphLabel(d));
            return g;
        },
        update => update,
        exit => exit.remove()
    );

    link = link.data(filteredLinks, d => `${d.source.id || d.source}-${d.target.id || d.target}`).join(
        enter => enter.append("line")
            .attr("class", d => {
                if (d.color === "green") return "link-green";
                if (d.color === "iitm") return "link-iitm";
                if (d.color === "iitmOptional") return "link-iitm-optional";
                if (d.color === "iitmCoreq") return "link-iitm-coreq";
                if (d.color === "tifr") return "link-tifr";
                if (d.color === "tifrAdmin") return "link-tifr-admin";
                if (d.semesterLink) return "link-semester";
                return "link";
            })
            .attr("stroke", d => {
                if (d.color === "green") return "#48bb78";
                if (d.color === "iitm") return "#f59e0b";
                if (d.color === "iitmOptional") return "#fbbf24";
                if (d.color === "iitmCoreq") return "#fde68a";
                if (d.color === "tifr") return "#d946ef";
                if (d.color === "tifrAdmin") return "#94a3b8";
                if (d.semesterLink) return "#26a641";
                return "#484f58";
            }),
        update => update,
        exit => exit.remove()
    );

    simulation.nodes(filteredNodes);
    simulation.force("link").links(filteredLinks);
    simulation.alpha(1).restart();

    // Hover interactions
    const infoPanel = document.getElementById("infoPanel");
    const infoTitle = document.getElementById("infoTitle");
    const infoContent = document.getElementById("infoContent");

    node.on("mouseover", function(event, d) {
        const connectedNodes = new Set([d.id]);
        filteredLinks.forEach(l => {
            if ((l.source.id || l.source) === d.id) connectedNodes.add(l.target.id || l.target);
            if ((l.target.id || l.target) === d.id) connectedNodes.add(l.source.id || l.source);
        });
        node.style("opacity", n => connectedNodes.has(n.id) ? 1 : 0.15);
        link.style("stroke-opacity", l =>
            ((l.source.id || l.source) === d.id || (l.target.id || l.target) === d.id) ? 0.8 : 0.1
        );

        infoTitle.textContent = d.fullName || d.name;
        let html = "";
        if (d.program) html += `<p><strong>Program:</strong> ${d.program}</p>`;
        if (d.code) html += `<p><strong>Code:</strong> ${d.code}</p>`;
        if (d.level) {
            const levelNode = allGraphData.nodes.find(n => n.id === d.level);
            html += `<p><strong>Level:</strong> ${levelNode ? levelNode.name : d.level}</p>`;
        }
        if (d.credits) html += `<p><strong>Credits:</strong> ${d.credits}</p>`;
        if (typeof d.semester === 'number') html += `<p><strong>Semester:</strong> ${d.semester}</p>`;
        if (typeof d.semester === 'string') {
            const semesterNode = allGraphData.nodes.find(n => n.id === d.semester);
            html += `<p><strong>Semester:</strong> ${semesterNode ? semesterNode.name : d.semester}</p>`;
        }
        if (d.prerequisite) html += `<p><strong>Prerequisite:</strong> ${d.prerequisite}</p>`;
        if (d.corequisite) html += `<p><strong>Corequisite:</strong> ${d.corequisite}</p>`;
        if (d.track) html += `<p><strong>Track:</strong> ${d.track}</p>`;
        if (d.electiveGroup) html += `<p><strong>Elective Group:</strong> ${d.electiveGroup}</p>`;
        if (d.status) html += `<p><strong>Status:</strong> ${d.status}</p>`;
        if (d.codes) html += `<p><strong>Codes:</strong> ${d.codes}</p>`;
        if (d.description) html += `<p>${d.description}</p>`;
        if (d.note) html += `<p><strong>Note:</strong> ${d.note}</p>`;
        if (d.warning) html += `<p><strong>Warning:</strong> ${d.warning}</p>`;
        infoContent.innerHTML = html;
        infoPanel.style.display = "block";
    });

    node.on("mouseout", function() {
        node.style("opacity", 1);
        link.style("stroke-opacity", 0.5);
        infoPanel.style.display = "none";
    });
}

simulation.on("tick", () => {
    link.attr("x1", d => d.source.x)
        .attr("y1", d => d.source.y)
        .attr("x2", d => d.target.x)
        .attr("y2", d => d.target.y);
    node.attr("transform", d => `translate(${d.x},${d.y})`);
    // Continuously keep the ENTIRE graph in frame while it moves/settles.
    if (autoFit) fitToView(0);
});

// --- Zoom-to-fit: keep every node inside the viewport (no cropping) ---
export function fitToView(duration = 500, padding = 42) {
    const nodes = simulation.nodes();
    if (!nodes || !nodes.length) return;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    nodes.forEach(d => {
        if (d.x == null || d.y == null) return;
        const rad = (d.size || 10);
        // Labels are centred UNDER each node and are far wider than the dot,
        // so measure their real footprint or edge nodes get clipped.
        const nameLen = graphLabel(d).length;
        const halfLabel = nameLen * 3.5 + 8;          // ~half the rendered label width
        const halfW = Math.max(rad + 10, halfLabel);
        minX = Math.min(minX, d.x - halfW);
        maxX = Math.max(maxX, d.x + halfW);
        minY = Math.min(minY, d.y - rad - 14);        // top of the dot
        maxY = Math.max(maxY, d.y + rad + 26);        // bottom of the label under it
    });
    if (!isFinite(minX)) return;
    const el = document.getElementById("graph");
    const rect = el.getBoundingClientRect();
    const w = el.clientWidth;
    // Never fit into space past the fold: cap height to what's on screen.
    const h = Math.max(160, Math.min(el.clientHeight, window.innerHeight - rect.top - 10));
    if (!w || !h) return;
    const rightSidebar = w > 720 ? 205 : 0; // stay clear of the controls panel on wide screens
    const availW = Math.max(120, w - rightSidebar - padding * 2);
    const availH = Math.max(120, h - padding * 2);
    const gw = maxX - minX, gh = maxY - minY;
    if (gw <= 0 || gh <= 0) return;
    const scale = Math.max(0.1, Math.min(8, Math.min(availW / gw, availH / gh)));
    const cx = padding + availW / 2, cy = padding + availH / 2;
    const gcx = (minX + maxX) / 2, gcy = (minY + maxY) / 2;
    const tx = cx - scale * gcx, ty = cy - scale * gcy;
    const t = d3.zoomIdentity.translate(tx, ty).scale(scale);
    if (duration > 0) {
        svg.transition().duration(duration).call(zoom.transform, t);
    } else {
        svg.call(zoom.transform, t); // instant — used on every tick, no queued transitions
    }
}
// Crisp final fit when the layout settles (only if still auto-fitting).
simulation.on("end", () => { if (autoFit) fitToView(0); });
// A resize is a strong "re-frame everything" signal — always refit.
window.addEventListener('resize', () => { autoFit = true; setTimeout(() => fitToView(200), 150); });

function drag(simulation) {
    function dragstarted(event, d) {
        autoFit = false; // user is manipulating the graph -> stop auto-fitting
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
    }
    function dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    }
    function dragended(event, d) {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
    }
    return d3.drag()
        .on("start", dragstarted)
        .on("drag", dragged)
        .on("end", dragended);
}

// Control listeners
document.getElementById("linkDistance").addEventListener("input", e => {
    simulation.force("link").distance(+e.target.value);
    simulation.alpha(0.3).restart();
});

document.getElementById("chargeForce").addEventListener("input", e => {
    simulation.force("charge").strength(+e.target.value);
    simulation.alpha(0.3).restart();
});

document.getElementById("toggleSemesters").addEventListener("change", updateGraph);
document.getElementById("toggleCourses").addEventListener("change", updateGraph);
document.getElementById("toggleLabs").addEventListener("change", updateGraph);
// A filter change is a new node set -> re-frame the whole thing.
["toggleSemesters","toggleCourses","toggleLabs"].forEach(id =>
    document.getElementById(id).addEventListener("change", () => { autoFit = true; }));

updateGraph();
// The per-tick auto-fit (see the tick handler) keeps the ENTIRE graph in
// frame from the very first frame through settling — no landing crop.
// Re-measure after the header image/fonts finish loading (they shift the
// graph's top position), then re-fit.
const refit = () => { sizeGraph(); autoFit = true; setTimeout(() => fitToView(300), 60); };
if (document.readyState === 'complete') refit();
else window.addEventListener('load', refit);
[150, 500, 1200].forEach(ms => setTimeout(() => { sizeGraph(); }, ms));
