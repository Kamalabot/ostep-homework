/* Interactive memory_graph Renderer (Viz.js Graphviz DOT + Offline Layered Stack/Heap DAG SVG)
   Supports pan-and-zoom, Fit vs 1:1 readable scaling, Call Stack frames, Loaded Modules,
   shared Heap object references, and click-to-inspect full data nodes. */

(function () {
  let vizInstancePromise = null;
  const renderGeneration = new WeakMap();

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getVizInstance() {
    if (typeof window.Viz === "undefined" || typeof window.Viz.instance !== "function") {
      return null;
    }
    if (!vizInstancePromise) {
      vizInstancePromise = window.Viz.instance().catch((err) => {
        console.warn("Viz.js initialization skipped:", err);
        vizInstancePromise = null;
        return null;
      });
    }
    return vizInstancePromise;
  }

  function attachPanHandlers(container) {
    if (container.dataset.panAttached === "1") return;
    container.dataset.panAttached = "1";
    let dragging = false;
    let startX = 0;
    let startY = 0;
    let startSL = 0;
    let startST = 0;

    container.addEventListener("mousedown", (e) => {
      if (e.button !== 0 || e.target.closest("[data-node-id]")) return;
      dragging = true;
      startX = e.clientX;
      startY = e.clientY;
      startSL = container.scrollLeft;
      startST = container.scrollTop;
      container.classList.add("is-panning");
    });

    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      container.scrollLeft = startSL - (e.clientX - startX);
      container.scrollTop = startST - (e.clientY - startY);
    });

    window.addEventListener("mouseup", () => {
      if (!dragging) return;
      dragging = false;
      container.classList.remove("is-panning");
    });
  }

  function normalizeSvgDimensions(svgEl, container, mode) {
    if (!svgEl) return;
    let vb = svgEl.viewBox && svgEl.viewBox.baseVal;
    let naturalW = vb && vb.width ? vb.width : parseFloat(svgEl.getAttribute("width")) || 800;
    let naturalH = vb && vb.height ? vb.height : parseFloat(svgEl.getAttribute("height")) || 500;
    if (String(svgEl.getAttribute("width") || "").endsWith("pt")) {
      naturalW = parseFloat(svgEl.getAttribute("width")) * 1.333;
    }
    if (String(svgEl.getAttribute("height") || "").endsWith("pt")) {
      naturalH = parseFloat(svgEl.getAttribute("height")) * 1.333;
    }
    if (!svgEl.getAttribute("viewBox")) {
      svgEl.setAttribute("viewBox", `0 0 ${Math.ceil(naturalW)} ${Math.ceil(naturalH)}`);
    }
    svgEl.dataset.naturalW = String(Math.ceil(naturalW));
    svgEl.dataset.naturalH = String(Math.ceil(naturalH));
    applySvgScale(container, svgEl, mode);
  }

  function applySvgScale(container, svgEl, zoomOrFit) {
    if (!svgEl) return;
    const natW = Number(svgEl.dataset.naturalW) || 800;
    const natH = Number(svgEl.dataset.naturalH) || 500;
    if (zoomOrFit === "fit") {
      const cw = Math.max(240, container.clientWidth - 20);
      const ch = Math.max(200, container.clientHeight - 20);
      const scale = Math.min(1.25, Math.min(cw / natW, ch / natH));
      svgEl.style.width = `${Math.max(220, Math.round(natW * scale))}px`;
      svgEl.style.height = `${Math.max(160, Math.round(natH * scale))}px`;
    } else {
      const z = typeof zoomOrFit === "number" ? zoomOrFit : 1.0;
      svgEl.style.width = `${Math.round(natW * z)}px`;
      svgEl.style.height = `${Math.round(natH * z)}px`;
    }
  }

  function fieldText(f) {
    if (f && typeof f === "object") {
      return `${f.key ?? ""}: ${f.value ?? ""}`;
    }
    return String(f ?? "");
  }

  function renderStructuredSvg(container, memGraph, opts) {
    const graph = memGraph.graph || { nodes: [], edges: [] };
    const showModules = opts.showModules !== false;
    const rawNodes = graph.nodes || [];
    const rawEdges = graph.edges || [];

    const nodes = showModules
      ? rawNodes
      : rawNodes.filter((n) => n.kind !== "module" && n.kind !== "callable");
    const visibleIds = new Set(nodes.map((n) => n.id));
    const edges = rawEdges.filter((e) => visibleIds.has(e.from) && visibleIds.has(e.to));

    if (!nodes.length) {
      container.innerHTML = '<p class="empty-note">Scope has no variables at this step yet.</p>';
      return;
    }

    const palette = {
      frame: { fill: "#dbeafe", stroke: "#2563eb", header: "#bfdbfe" },
      module: { fill: "#ccfbf1", stroke: "#0d9488", header: "#99f6e4" },
      callable: { fill: "#e0e7ff", stroke: "#4f46e5", header: "#c7d2fe" },
      object: { fill: "#ede9fe", stroke: "#7c3aed", header: "#ddd6fe" },
      dict: { fill: "#dcfce7", stroke: "#16a34a", header: "#bbf7d0" },
      sequence: { fill: "#fef3c7", stroke: "#d97706", header: "#fde68a" },
      set: { fill: "#fce7f3", stroke: "#db2777", header: "#fbcfe8" },
      primitive: { fill: "#f1f5f9", stroke: "#64748b", header: "#e2e8f0" },
    };

    // BFS topological column assignment from Call Stack frames
    const depthMap = {};
    const adj = {};
    nodes.forEach((n) => {
      adj[n.id] = [];
      if (n.kind === "frame") depthMap[n.id] = 0;
    });
    edges.forEach((e) => {
      if (e.style !== "dashed" && adj[e.from]) adj[e.from].push(e.to);
    });
    const queue = nodes.filter((n) => n.kind === "frame").map((n) => n.id);
    while (queue.length) {
      const cur = queue.shift();
      const d = depthMap[cur] ?? 0;
      (adj[cur] || []).forEach((nxt) => {
        if (depthMap[nxt] === undefined || depthMap[nxt] > d + 1) {
          depthMap[nxt] = Math.min(d + 1, 5);
          queue.push(nxt);
        }
      });
    }

    // Separate module/callable utility nodes neatly into a dedicated column or bottom row if present
    const columns = {};
    nodes.forEach((n) => {
      let col = n.kind === "frame" ? 0 : depthMap[n.id] ?? n.depth ?? 1;
      if (n.kind === "module" || n.kind === "callable") col = 1;
      if (!columns[col]) columns[col] = [];
      columns[col].push(n);
    });

    // Dynamic node sizing based on actual labels and ALL fields (never sliced to 6!)
    const pos = {};
    const colIndices = Object.keys(columns).map(Number).sort((a, b) => a - b);
    let currX = 24;
    let maxTotalH = 260;

    colIndices.forEach((colIdx) => {
      const colNodes = columns[colIdx];
      // Frames ordered cleanly; in Col 1 put live data containers before modules/callables
      colNodes.sort((a, b) => {
        const rank = (k) => (k === "module" || k === "callable" ? 2 : 1);
        return rank(a.kind) - rank(b.kind);
      });

      let maxColW = 220;
      colNodes.forEach((n) => {
        const fields = n.fields || [];
        const longestField = fields.reduce((m, f) => Math.max(m, fieldText(f).length), n.label.length);
        const w = Math.min(360, Math.max(210, longestField * 6.8 + 28));
        if (w > maxColW) maxColW = w;
        n._calcW = w;
        n._calcH = 34 + fields.length * 17 + 8;
      });

      let currY = 22;
      colNodes.forEach((n) => {
        pos[n.id] = { x: currX, y: currY, w: n._calcW, h: n._calcH, node: n };
        currY += n._calcH + 22;
      });
      maxTotalH = Math.max(maxTotalH, currY + 24);
      currX += maxColW + 90;
    });

    const totalW = Math.max(540, currX + 20);
    const totalH = Math.max(280, maxTotalH);

    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${totalW} ${totalH}" width="${totalW}" height="${totalH}" class="mg-svg-canvas">
      <defs>
        <marker id="mg-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/>
        </marker>
        <marker id="mg-arrow-call" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563eb"/>
        </marker>
      </defs>`;

    edges.forEach((e) => {
      const a = pos[e.from];
      const b = pos[e.to];
      if (!a || !b) return;
      if (e.style === "dashed") {
        // Call stack frame-to-frame vertical connector
        const fx = a.x + a.w / 2;
        const fy = a.y + a.h;
        const tx = b.x + b.w / 2;
        const ty = b.y;
        svg += `<line x1="${fx}" y1="${fy}" x2="${tx}" y2="${ty}" stroke="#2563eb" stroke-width="1.8" stroke-dasharray="5 3" marker-end="url(#mg-arrow-call)"/>`;
        svg += `<text x="${fx + 6}" y="${(fy + ty) / 2 + 3}" font-size="9.5" fill="#1d4ed8" font-weight="600">calls</text>`;
        return;
      }
      const x1 = a.x + a.w;
      const y1 = e.port !== undefined ? a.y + 38 + e.port * 17 : a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + 18;
      const mx = (x1 + x2) / 2;
      svg += `<path d="M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}" fill="none" stroke="#475569" stroke-width="1.5" marker-end="url(#mg-arrow)"/>`;
      if (e.label) {
        svg += `<text x="${mx}" y="${(y1 + y2) / 2 - 4}" text-anchor="middle" font-size="9.5" fill="#334155" font-family="Segoe UI, sans-serif">${esc(e.label)}</text>`;
      }
    });

    nodes.forEach((n) => {
      const p = pos[n.id];
      const col = palette[n.kind] || palette.primitive;
      const fields = n.fields || [];
      svg += `<g class="mg-node" data-node-id="${esc(n.id)}" style="cursor:pointer">
        <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="8" fill="${col.fill}" stroke="${col.stroke}" stroke-width="1.8"/>
        <rect x="${p.x}" y="${p.y}" width="${p.w}" height="25" rx="7" fill="${col.header}"/>
        <text x="${p.x + 10}" y="${p.y + 17}" font-size="11" font-weight="700" fill="#0f172a" font-family="Segoe UI, sans-serif">${esc(n.label)}</text>`;
      fields.forEach((f, fi) => {
        const txt = fieldText(f);
        const isPtr = f && typeof f === "object" && f.target;
        const fy = p.y + 41 + fi * 17;
        svg += `<text x="${p.x + 10}" y="${fy}" font-size="10.2" fill="${isPtr ? "#1e40af" : "#1e293b"}" font-weight="${isPtr ? "600" : "400"}" font-family="Consolas, monospace">${esc(txt.slice(0, 52))}</text>`;
      });
      svg += "</g>";
    });

    svg += "</svg>";
    container.innerHTML = svg;
    const svgEl = container.querySelector("svg");
    normalizeSvgDimensions(svgEl, container, opts.zoomMode || 1.0);
  }

  function renderMemoryGraphFallback(container, memGraph, opts = {}) {
    attachPanHandlers(container);
    const gen = (renderGeneration.get(container) || 0) + 1;
    renderGeneration.set(container, gen);

    if (!memGraph) {
      container.innerHTML = '<p class="empty-note">No memory snapshot at this checkpoint.</p>';
      return;
    }

    const layoutPref = opts.layout || "auto";
    const zoomMode = opts.zoomMode || 1.0;

    if (layoutPref !== "structured") {
      if (memGraph.svg && memGraph.svg.includes("<svg") && opts.showModules !== false) {
        container.innerHTML = memGraph.svg;
        normalizeSvgDimensions(container.querySelector("svg"), container, zoomMode);
        return;
      }

      if (memGraph.dot && opts.showModules !== false) {
        const vp = getVizInstance();
        if (vp) {
          // Render structured SVG instantly while Viz.js resolves async
          renderStructuredSvg(container, memGraph, opts);
          vp.then((viz) => {
            if (!viz || renderGeneration.get(container) !== gen) return;
            try {
              const svgEl = viz.renderSVGElement(memGraph.dot);
              container.innerHTML = "";
              container.appendChild(svgEl);
              normalizeSvgDimensions(svgEl, container, zoomMode);
              if (typeof opts.onEngineResolved === "function") {
                opts.onEngineResolved(`${memGraph.engine} (Viz.js)`);
              }
            } catch (err) {
              console.warn("Viz.js render error, keeping interactive SVG:", err);
            }
          });
          return;
        }
      }
    }

    renderStructuredSvg(container, memGraph, opts);
  }

  window.renderMemoryGraphFallback = renderMemoryGraphFallback;
  window.applyMemoryGraphScale = function (container, zoomOrFit) {
    const svgEl = container && container.querySelector("svg");
    if (svgEl) applySvgScale(container, svgEl, zoomOrFit);
  };
})();
