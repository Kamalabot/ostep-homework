/* Client-side interactive SVG fallback renderer for memory_graph node/edge data
   when system Graphviz `dot` binary is not installed on PATH. */

(function () {
  function esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function renderMemoryGraphFallback(container, memGraph) {
    if (!memGraph) {
      container.innerHTML = '<p class="empty-note">No memory snapshot at this checkpoint.</p>';
      return;
    }
    if (memGraph.svg && memGraph.svg.includes("<svg")) {
      container.innerHTML = memGraph.svg;
      return;
    }

    const graph = memGraph.graph || { nodes: [], edges: [] };
    const nodes = graph.nodes || [];
    const edges = graph.edges || [];
    if (!nodes.length) {
      container.innerHTML = '<p class="empty-note">Scope is empty at this step.</p>';
      return;
    }

    const palette = {
      frame: { fill: "#dbeafe", stroke: "#2563eb" },
      object: { fill: "#ede9fe", stroke: "#7c3aed" },
      dict: { fill: "#dcfce7", stroke: "#16a34a" },
      sequence: { fill: "#fef3c7", stroke: "#d97706" },
      primitive: { fill: "#f1f5f9", stroke: "#64748b" },
    };

    // Simple layered placement: root on left, references in columns to the right
    const pos = {};
    const colWidth = 230;
    const nodeW = 195;
    let col0Y = 20;
    let col1Y = 20;
    let col2Y = 20;

    nodes.forEach((n, idx) => {
      const h = 34 + (n.fields ? Math.min(n.fields.length, 6) * 16 : 0);
      let x = 18;
      let y = 20;
      if (idx === 0) {
        x = 18;
        y = col0Y;
        col0Y += h + 18;
      } else if (n.kind === "primitive" && idx > 6) {
        x = 18 + colWidth * 2;
        y = col2Y;
        col2Y += h + 14;
      } else {
        x = 18 + colWidth;
        y = col1Y;
        col1Y += h + 16;
      }
      pos[n.id] = { x, y, w: nodeW, h, node: n };
    });

    const totalH = Math.max(col0Y, col1Y, col2Y, 220) + 20;
    const totalW = colWidth * 3 + 30;

    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${totalW} ${totalH}">
      <defs>
        <marker id="mg-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/>
        </marker>
      </defs>`;

    edges.forEach((e) => {
      const a = pos[e.from];
      const b = pos[e.to];
      if (!a || !b) return;
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const mx = (x1 + x2) / 2;
      svg += `<path d="M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}" fill="none" stroke="#64748b" stroke-width="1.6" marker-end="url(#mg-arrow)"/>`;
      if (e.label) {
        svg += `<text x="${mx}" y="${(y1 + y2) / 2 - 4}" text-anchor="middle" font-size="10" fill="#334155" font-family="Segoe UI, sans-serif">${esc(e.label)}</text>`;
      }
    });

    nodes.forEach((n) => {
      const p = pos[n.id];
      const col = palette[n.kind] || palette.primitive;
      svg += `<rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="8" fill="${col.fill}" stroke="${col.stroke}" stroke-width="1.8"/>`;
      svg += `<text x="${p.x + 10}" y="${p.y + 19}" font-size="11" font-weight="700" fill="#0f172a" font-family="Segoe UI, sans-serif">${esc(n.label)}</text>`;
      (n.fields || []).slice(0, 6).forEach((f, fi) => {
        svg += `<text x="${p.x + 10}" y="${p.y + 36 + fi * 15}" font-size="10" fill="#334155" font-family="Consolas, monospace">${esc(f)}</text>`;
      });
    });

    svg += "</svg>";
    container.innerHTML = svg;
  }

  window.renderMemoryGraphFallback = renderMemoryGraphFallback;
})();
