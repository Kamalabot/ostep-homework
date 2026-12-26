/* Main controller for OSTEP Unified System Studio.
   Features foldable top controls, full-visual tabbed right theater (VectorMation,
   memory_graph, Split, VizTracer, Perfetto UI, Console), strict internal code scroll,
   and Code <-> Visual Explainer with highlighted function calls & memory lookups. */

(function () {
  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  const state = {
    categories: [],
    scripts: [],
    engines: {},
    selectedCategory: "all",
    selectedSim: null,
    selectedPresetIdx: 0,
    mode: "script",
    activeSourcePath: "",
    sourceLines: [],
    breakpoints: new Set(),
    checkpoints: [],
    cursor: -1,
    ws: null,
    liveRunning: false,
    autoPlayTimer: null,
    vectormationBundle: null,
    viztracerResult: null,
    vizAllEvents: [],
    filteredWaterfall: [],
    activeVtab: "vectormation",
    vmSubMode: "live",
    visualZoom: 1.0,
    perfettoLoaded: false,
  };

  const els = {
    engineBadges: document.getElementById("engineBadges"),
    btnToggleControls: document.getElementById("btnToggleControls"),
    foldableControls: document.getElementById("foldableControls"),
    categoryPills: document.getElementById("categoryPills"),
    simSelect: document.getElementById("simSelect"),
    presetChips: document.getElementById("presetChips"),
    modeSegmented: document.getElementById("modeSegmented"),
    btnParseAll: document.getElementById("btnParseAll"),
    btnRun: document.getElementById("btnRun"),
    btnStepBack: document.getElementById("btnStepBack"),
    btnStepOver: document.getElementById("btnStepOver"),
    btnStepInto: document.getElementById("btnStepInto"),
    btnNextFunc: document.getElementById("btnNextFunc"),
    btnSkipSetup: document.getElementById("btnSkipSetup"),
    btnContinue: document.getElementById("btnContinue"),
    btnAutoPlay: document.getElementById("btnAutoPlay"),
    btnStop: document.getElementById("btnStop"),
    playSpeed: document.getElementById("playSpeed"),
    speedLabel: document.getElementById("speedLabel"),
    btnRefreshVizTop: document.getElementById("btnRefreshVizTop"),
    btnRefreshVizPane: document.getElementById("btnRefreshVizPane"),
    paramsGrid: document.getElementById("paramsGrid"),
    cliPreview: document.getElementById("cliPreview"),
    storyStepBadge: document.getElementById("storyStepBadge"),
    storyHeadline: document.getElementById("storyHeadline"),
    storyDetail: document.getElementById("storyDetail"),
    stateTransBadge: document.getElementById("stateTransBadge"),
    expHighlights: document.getElementById("expHighlights"),
    analogyText: document.getElementById("analogyText"),
    hwDeltaText: document.getElementById("hwDeltaText"),
    fileTabs: document.getElementById("fileTabs"),
    funcJump: document.getElementById("funcJump"),
    chkInlineComments: document.getElementById("chkInlineComments"),
    primerContent: document.getElementById("primerContent"),
    codeViewer: document.getElementById("codeViewer"),
    peripheralStage: document.getElementById("peripheralStage"),
    vectormationSceneHost: document.getElementById("vectormationSceneHost"),
    vectormationSvgHost: document.getElementById("vectormationSvgHost"),
    vectormationCodePreview: document.getElementById("vectormationCodePreview"),
    btnVmModeLive: document.getElementById("btnVmModeLive"),
    btnVmModeScene: document.getElementById("btnVmModeScene"),
    btnDownloadVmScript: document.getElementById("btnDownloadVmScript"),
    timelineCounter: document.getElementById("timelineCounter"),
    timelineSlider: document.getElementById("timelineSlider"),
    memoryGraphHost: document.getElementById("memoryGraphHost"),
    mgEngineBadge: document.getElementById("mgEngineBadge"),
    watchVarsGrid: document.getElementById("watchVarsGrid"),
    splitPeripheralHost: document.getElementById("splitPeripheralHost"),
    splitMemoryGraphHost: document.getElementById("splitMemoryGraphHost"),
    vizEngineBadge: document.getElementById("vizEngineBadge"),
    btnDownloadTrace: document.getElementById("btnDownloadTrace"),
    vizSearchInput: document.getElementById("vizSearchInput"),
    vizMinDur: document.getElementById("vizMinDur"),
    vizMinDurVal: document.getElementById("vizMinDurVal"),
    vizWaterfallHost: document.getElementById("vizWaterfallHost"),
    vizFrameInspector: document.getElementById("vizFrameInspector"),
    perfettoFrame: document.getElementById("perfettoFrame"),
    perfettoPlaceholder: document.getElementById("perfettoPlaceholder"),
    btnReloadPerfetto: document.getElementById("btnReloadPerfetto"),
    btnOpenPerfettoTab: document.getElementById("btnOpenPerfettoTab"),
    callStackHost: document.getElementById("callStackHost"),
    consoleOutput: document.getElementById("consoleOutput"),
    btnGuide: document.getElementById("btnGuide"),
    btnCloseGuide: document.getElementById("btnCloseGuide"),
    guideModal: document.getElementById("guideModal"),
  };

  async function init() {
    bindEvents();
    const res = await fetch("/api/catalog");
    const data = await res.json();
    state.categories = data.categories;
    state.scripts = data.scripts;
    state.engines = data.engines;
    renderEngineBadges();
    renderCategories();
    renderSimSelect();
    if (state.scripts.length) {
      await selectSimulator(state.scripts[0].id);
    }
  }

  function renderEngineBadges() {
    const labels = [
      ["memory_graph", "MG"],
      ["viztracer", "Viz"],
      ["vectormation", "VM"],
      ["perfetto_ui", "Perfetto"],
    ];
    els.engineBadges.innerHTML = labels
      .map(([k, title]) => {
        const ok = Boolean(state.engines[k]);
        return `<span class="eng-pill ${ok ? "ok" : "warn"}">${ok ? "●" : "○"} ${title}</span>`;
      })
      .join("");
  }

  function renderCategories() {
    const all = [{ id: "all", name: "All Chapters" }, ...state.categories];
    els.categoryPills.innerHTML = all
      .map(
        (c) =>
          `<button class="cat-pill ${state.selectedCategory === c.id ? "active" : ""}" data-cat="${c.id}">${esc(c.name)}</button>`
      )
      .join("");
  }

  function filteredScripts() {
    if (state.selectedCategory === "all") return state.scripts;
    return state.scripts.filter((s) => s.category === state.selectedCategory);
  }

  function renderSimSelect() {
    const list = filteredScripts();
    els.simSelect.innerHTML = list
      .map((s) => `<option value="${esc(s.id)}">${esc(s.chapter)} — ${esc(s.title)}</option>`)
      .join("");
    if (list.length && (!state.selectedSim || !list.some((s) => s.id === state.selectedSim.id))) {
      selectSimulator(list[0].id);
    }
  }

  async function selectSimulator(simId) {
    stopExecution();
    const sim = state.scripts.find((s) => s.id === simId);
    if (!sim) return;
    state.selectedSim = sim;
    state.selectedPresetIdx = 0;
    state.breakpoints.clear();
    state.checkpoints = [];
    state.cursor = -1;
    state.perfettoLoaded = false;
    els.simSelect.value = simId;

    els.storyHeadline.textContent = sim.title;
    els.storyDetail.textContent = sim.plain_english_summary;
    els.analogyText.textContent = sim.real_world_analogy;
    els.hwDeltaText.textContent = "Click ⚡ Parse & Build Visuals to inspect full execution & diagrams.";
    els.storyStepBadge.textContent = "Ready";
    els.stateTransBadge.textContent = "IDLE";
    els.expHighlights.innerHTML = '<span class="hl-muted">Function calls &amp; memory lookups on the active line appear here.</span>';

    renderPrimer(sim);
    renderPresets();
    renderParameterInputs();
    renderFileTabs();
    renderFuncJump();
    await loadSourceFile(sim.path);
    window.renderPeripheralHardware(els.peripheralStage, { type: sim.peripheral }, {});
    window.renderPeripheralHardware(els.splitPeripheralHost, { type: sim.peripheral }, {});
    updateDebugButtons();
  }

  function renderPrimer(sim) {
    const pr = sim.primer || {};
    const sections = (pr.key_sections || [])
      .map(
        (sec) =>
          `<button class="sec-chip" data-jump-line="${sec.start}" title="${esc(sec.note)}">${esc(sec.label)} (L${sec.start}–L${sec.end})</button>`
      )
      .join("");
    els.primerContent.innerHTML = `
      <div class="primer-row"><strong>Purpose:</strong> ${esc(pr.purpose || sim.plain_english_summary)}</div>
      <div class="primer-row"><strong>What It Teaches:</strong> ${esc(pr.teaches || sim.chapter)}</div>
      <div class="primer-row"><strong>What to Watch:</strong> ${esc(pr.what_to_watch || sim.real_world_analogy)}</div>
      <div class="primer-row"><strong>Where to Look:</strong> <span class="primer-sections">${sections}</span></div>
    `;
  }

  function renderPresets() {
    const presets = state.selectedSim.presets || [];
    els.presetChips.innerHTML = presets
      .map(
        (p, idx) =>
          `<button class="preset-btn ${idx === state.selectedPresetIdx ? "active" : ""}" data-preset="${idx}" title="${esc(p.description)}">${esc(p.name)}</button>`
      )
      .join("");
  }

  function getActiveArgs() {
    const inputs = els.paramsGrid.querySelectorAll("[data-opt-flag]");
    const args = [];
    inputs.forEach((el) => {
      const flag = el.dataset.optFlag;
      const type = el.dataset.optType;
      if (type === "bool") {
        if (el.checked) args.push(flag);
      } else {
        const val = el.value.trim();
        if (val !== "" && (val !== el.dataset.defaultVal || el.dataset.fromPreset === "true")) {
          args.push(flag, val);
        }
      }
    });
    return args;
  }

  function updateCliPreview() {
    const sim = state.selectedSim;
    if (!sim) return;
    els.cliPreview.textContent = `python ${sim.path} ${getActiveArgs().join(" ")}`.trim();
  }

  function renderParameterInputs() {
    const sim = state.selectedSim;
    const preset = (sim.presets || [])[state.selectedPresetIdx] || { args: [] };
    const presetMap = {};
    const pArgs = preset.args || [];
    for (let i = 0; i < pArgs.length; i++) {
      const tok = pArgs[i];
      if (tok.startsWith("-")) {
        if (i + 1 < pArgs.length && !pArgs[i + 1].startsWith("-")) {
          presetMap[tok] = pArgs[i + 1];
          i++;
        } else {
          presetMap[tok] = true;
        }
      }
    }

    els.paramsGrid.innerHTML = (sim.options || [])
      .map((opt) => {
        const pVal = presetMap[opt.short] ?? presetMap[opt.long];
        const hasPreset = pVal !== undefined;
        const defVal = opt.default ?? "";
        const val = hasPreset ? pVal : defVal;
        if (opt.type === "bool") {
          const checked = hasPreset ? Boolean(pVal) : Boolean(opt.default);
          return `<div class="param-item">
            <label><input type="checkbox" data-opt-flag="${esc(opt.flag)}" data-opt-type="bool" ${checked ? "checked" : ""}/> ${esc(opt.flag)} (${esc(opt.dest || "flag")})</label>
            <span class="param-help" title="${esc(opt.help)}">${esc(opt.help)}</span>
          </div>`;
        }
        return `<div class="param-item">
          <label>${esc(opt.flag)} (${esc(opt.dest || "value")})</label>
          <input type="text" data-opt-flag="${esc(opt.flag)}" data-opt-type="${esc(opt.type)}" data-default-val="${esc(defVal)}" data-from-preset="${hasPreset}" value="${esc(val)}" />
          <span class="param-help" title="${esc(opt.help)}">${esc(opt.help)}</span>
        </div>`;
      })
      .join("");
    updateCliPreview();
  }

  function renderFileTabs() {
    const sim = state.selectedSim;
    const files = [{ path: sim.path, name: sim.path.split("/").pop() }, ...(sim.resolved_extra_files || [])];
    els.fileTabs.innerHTML = files
      .map(
        (f, i) =>
          `<button class="tab-btn ${i === 0 ? "active" : ""}" data-file-path="${esc(f.path)}">${esc(f.name)}</button>`
      )
      .join("");
  }

  function renderFuncJump() {
    const struct = state.selectedSim.structure || {};
    const items = [];
    (struct.functions || []).forEach((f) => items.push({ label: `${f.name}()`, line: f.line }));
    (struct.classes || []).forEach((c) => {
      items.push({ label: `class ${c.name}`, line: c.line });
      (c.methods || []).forEach((m) => items.push({ label: `  ${c.name}.${m.name}()`, line: m.line }));
    });
    els.funcJump.innerHTML =
      '<option value="">Jump to function...</option>' +
      items.map((it) => `<option value="${it.line}">${esc(it.label)} (L${it.line})</option>`).join("");
  }

  async function loadSourceFile(relPath) {
    state.activeSourcePath = relPath;
    const res = await fetch(`/api/source?path=${encodeURIComponent(relPath)}`);
    const data = await res.json();
    state.sourceLines = data.lines || [];
    renderCodeLines();
  }

  function renderCodeLines() {
    const showComments = els.chkInlineComments.checked && state.activeSourcePath === state.selectedSim?.path;
    const ann = state.selectedSim?.annotations || {};
    els.codeViewer.innerHTML = state.sourceLines
      .map((ln) => {
        const note = showComments ? ann[String(ln.num)] : null;
        const commentHtml = note
          ? `<div class="code-comment-banner"><strong>[${esc(note.badge)}]</strong> ${esc(note.comment)}</div>`
          : "";
        return (
          commentHtml +
          `<div class="code-line ${state.breakpoints.has(ln.num) ? "has-bp" : ""}" data-line="${ln.num}">
            <span class="code-ln" title="Click to toggle breakpoint"><span class="bp-dot"></span>${ln.num}</span>
            <span class="code-src">${ln.html || "&nbsp;"}</span>
          </div>`
        );
      })
      .join("");
  }

  function scrollToCodeLineInternal(lineNum) {
    els.codeViewer.querySelectorAll(".code-line.active-line").forEach((n) => n.classList.remove("active-line"));
    if (!lineNum) return;
    const target = els.codeViewer.querySelector(`.code-line[data-line="${lineNum}"]`);
    if (!target) return;
    target.classList.add("active-line");
    const desiredTop = target.offsetTop - els.codeViewer.clientHeight * 0.42;
    els.codeViewer.scrollTop = Math.max(0, desiredTop);
  }

  function applySnapshot(snap, cursor, total) {
    if (!snap) return;
    state.cursor = cursor;
    els.timelineSlider.max = Math.max(0, total - 1);
    els.timelineSlider.value = cursor;
    els.timelineSlider.disabled = total <= 1;
    els.timelineCounter.textContent = `${cursor + 1}/${total}`;

    if (state.activeSourcePath === state.selectedSim.path) {
      scrollToCodeLineInternal(snap.line);
    }

    const nar = snap.narration || {};
    els.storyStepBadge.textContent = `Step ${cursor + 1}`;
    els.storyHeadline.textContent = nar.headline || `Line ${snap.line}`;
    els.storyDetail.textContent = nar.detail || "";
    els.hwDeltaText.textContent = nar.visual_equivalent || nar.hardware_delta || "";
    els.stateTransBadge.textContent = nar.state_transition || snap.event || "STEP";

    // Render highlighted calls, memory reads, and memory writes
    const chips = [];
    (nar.calls_highlighted || []).forEach((c) => chips.push(`<span class="hl-chip hl-call">Call: ${esc(c)}</span>`));
    (nar.memory_reads || []).forEach((r) => chips.push(`<span class="hl-chip hl-read">Read ${esc(r.target)} → ${esc(r.value)}</span>`));
    (nar.memory_writes || []).forEach((w) => chips.push(`<span class="hl-chip hl-write">Write ${esc(w.target)} = ${esc(w.new)}</span>`));
    els.expHighlights.innerHTML = chips.length
      ? chips.join("")
      : '<span class="hl-muted">Executing statement logic (no memory array lookup on this line).</span>';

    // Update VectorMation (both full & split views)
    window.renderPeripheralHardware(els.peripheralStage, snap.hardware, nar);
    window.renderPeripheralHardware(els.splitPeripheralHost, snap.hardware, nar);

    // Update memory_graph (both full & split views)
    const mgSnap = snap.memory_graph || findNearestMemoryGraph(cursor);
    if (mgSnap) {
      els.mgEngineBadge.textContent = mgSnap.engine + (mgSnap.has_dot_binary ? " (SVG)" : " (Browser SVG)");
      window.renderMemoryGraphFallback(els.memoryGraphHost, mgSnap);
      window.renderMemoryGraphFallback(els.splitMemoryGraphHost, mgSnap);
      applyZoom();
    }

    const watch = snap.watch_vars || {};
    els.watchVarsGrid.innerHTML = Object.entries(watch)
      .map(([k, v]) => `<div class="watch-card"><div class="wk">${esc(k)}</div><div class="wv" title="${esc(v)}">${esc(v)}</div></div>`)
      .join("");

    els.callStackHost.innerHTML = (snap.call_stack || [])
      .map((f) => `<span class="cs-chip">${esc(f.func)} (L${f.line})</span>`)
      .join("");

    if (snap.stdout !== undefined) {
      els.consoleOutput.textContent = snap.stdout || "(no output yet)";
      els.consoleOutput.scrollTop = els.consoleOutput.scrollHeight;
    }

    if (state.vectormationBundle && state.vmSubMode === "scene") {
      updateVectormationFrame(cursor);
    }
    updateDebugButtons();
  }

  function findNearestMemoryGraph(cursor) {
    for (let i = cursor; i >= 0; i--) {
      if (state.checkpoints[i]?.memory_graph) return state.checkpoints[i].memory_graph;
    }
    return null;
  }

  async function updateVectormationFrame(stepIdx) {
    if (!state.checkpoints.length) return;
    const res = await fetch("/api/vectormation/frame", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: state.selectedSim.title,
        peripheral: state.selectedSim.peripheral,
        steps: state.checkpoints.map((c) => ({ narration: c.narration, hardware: c.hardware })),
        active_step: stepIdx,
      }),
    });
    const data = await res.json();
    if (data.svg) els.vectormationSvgHost.innerHTML = data.svg;
  }

  function renderVizTracer(viz) {
    state.viztracerResult = viz;
    if (!viz) return;
    state.vizAllEvents = viz.waterfall || [];
    els.vizEngineBadge.textContent = `${viz.engine} (${viz.total_events})`;
    els.btnDownloadTrace.href = `/api/trace/${state.selectedSim.id}`;
    els.btnDownloadTrace.classList.remove("hidden");
    filterAndRenderWaterfall();
    if (viz.perfetto_ready) reloadPerfettoIframe();
  }

  function filterAndRenderWaterfall() {
    const q = (els.vizSearchInput.value || "").trim().toLowerCase();
    const minDur = Number(els.vizMinDur.value || 0);
    els.vizMinDurVal.textContent = String(minDur);
    const filtered = state.vizAllEvents.filter(
      (w) => w.dur_us >= minDur && (!q || w.name.toLowerCase().includes(q) || (w.glossary || "").toLowerCase().includes(q))
    );

    if (!filtered.length) {
      els.vizWaterfallHost.innerHTML = '<p class="empty-note">No trace frames match current filter.</p>';
      return;
    }
    const maxDur = Math.max(1, ...filtered.map((w) => w.dur_us || 1));
    els.vizWaterfallHost.innerHTML = filtered
      .slice(0, 140)
      .map((w, idx) => {
        const pct = Math.max(6, Math.min(100, (w.dur_us / maxDur) * 100));
        return `<div class="wf-row" data-wf-idx="${idx}" data-wf-fn="${esc(w.name)}" style="margin-left:${Math.min(w.depth, 5) * 10}px">
          <div class="wf-head"><span>${esc(w.name)}</span><span>${w.dur_us} µs</span></div>
          <div class="wf-bar-wrap"><div class="wf-bar" style="width:${pct}%"></div></div>
          ${w.glossary ? `<div class="wf-gloss">${esc(w.glossary)}</div>` : ""}
        </div>`;
      })
      .join("");
    state.filteredWaterfall = filtered;
  }

  function reloadPerfettoIframe() {
    if (!state.selectedSim) return;
    if (!state.viztracerResult) {
      els.perfettoPlaceholder.textContent = "Click ⚡ Parse & Build Visuals or 🔄 Update Viz first so a trace is ready for Perfetto UI.";
      els.perfettoPlaceholder.classList.remove("hidden");
      return;
    }
    const url = `/perfetto/index.html?sim_id=${encodeURIComponent(state.selectedSim.id)}&t=${Date.now()}`;
    els.perfettoPlaceholder.classList.add("hidden");
    els.perfettoFrame.src = url;
    els.btnOpenPerfettoTab.href = url;
    state.perfettoLoaded = true;
  }

  function renderVectorMation(vm) {
    state.vectormationBundle = vm;
    if (!vm) return;
    els.vectormationSvgHost.innerHTML = vm.svg_preview || "";
    els.vectormationCodePreview.textContent = vm.scene_source || "";
    els.btnDownloadVmScript.href = `/api/vectormation/script/${state.selectedSim.id}`;
  }

  async function parseAndBuildAllVisuals() {
    stopExecution();
    const sim = state.selectedSim;
    els.storyStepBadge.textContent = "Building...";
    els.storyHeadline.textContent = `Parsing & Building All Visuals for ${sim.title}...`;
    const res = await fetch("/api/parse_all", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sim_id: sim.id, args: getActiveArgs(), mode: "script" }),
    });
    const data = await res.json();
    state.checkpoints = data.checkpoints || [];
    renderVizTracer(data.viztracer);
    renderVectorMation(data.vectormation);
    if (state.checkpoints.length) {
      applySnapshot(state.checkpoints[state.checkpoints.length - 1], state.checkpoints.length - 1, state.checkpoints.length);
    } else {
      els.consoleOutput.textContent = data.stdout || "";
    }
  }

  async function refreshVizTracerOnly() {
    if (!state.selectedSim) return;
    els.vizEngineBadge.textContent = "Refreshing...";
    const res = await fetch("/api/viztracer/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sim_id: state.selectedSim.id, args: getActiveArgs() }),
    });
    const data = await res.json();
    if (data.viztracer) renderVizTracer(data.viztracer);
  }

  async function startExecution() {
    if (state.mode === "script") {
      await parseAndBuildAllVisuals();
      return;
    }

    stopExecution();
    const sim = state.selectedSim;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws/debug`);
    state.ws = ws;
    state.liveRunning = true;
    state.checkpoints = [];
    updateDebugButtons();

    ws.onopen = () => {
      ws.send(
        JSON.stringify({
          action: "start",
          sim_id: sim.id,
          args: getActiveArgs(),
          mode: state.mode,
          breakpoints: Array.from(state.breakpoints),
          skip_setup: false,
        })
      );
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "step") {
        const snap = msg.snapshot;
        if (msg.cursor >= state.checkpoints.length) state.checkpoints.push(snap);
        else state.checkpoints[msg.cursor] = snap;
        if (msg.viztracer) renderVizTracer(msg.viztracer);
        if (msg.vectormation) renderVectorMation(msg.vectormation);
        applySnapshot(snap, msg.cursor, msg.total_history);
      } else if (msg.type === "finished") {
        state.liveRunning = false;
        pauseAutoPlay();
        els.storyStepBadge.textContent = "Finished";
        els.consoleOutput.textContent = msg.stdout || els.consoleOutput.textContent;
        if (msg.vectormation) renderVectorMation(msg.vectormation);
        if (msg.error) els.storyDetail.textContent = `Simulator notice: ${msg.error}`;
        updateDebugButtons();
      } else if (msg.type === "error") {
        state.liveRunning = false;
        pauseAutoPlay();
        els.storyHeadline.textContent = "Simulator Error";
        els.storyDetail.textContent = msg.message;
        updateDebugButtons();
      }
    };

    ws.onclose = () => {
      state.liveRunning = false;
      pauseAutoPlay();
      updateDebugButtons();
    };
  }

  function sendDebugCmd(action, extra = {}) {
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({ action, breakpoints: Array.from(state.breakpoints), ...extra }));
    } else if (state.checkpoints.length) {
      let next = state.cursor;
      if (action === "step_back") next = Math.max(0, state.cursor - 1);
      else if (action === "continue") next = state.checkpoints.length - 1;
      else next = Math.min(state.checkpoints.length - 1, state.cursor + 1);
      applySnapshot(state.checkpoints[next], next, state.checkpoints.length);
    }
  }

  function stopExecution() {
    pauseAutoPlay();
    if (state.ws) {
      try {
        if (state.ws.readyState === WebSocket.OPEN) state.ws.send(JSON.stringify({ action: "stop" }));
        state.ws.close();
      } catch (_) {}
      state.ws = null;
    }
    state.liveRunning = false;
    updateDebugButtons();
  }

  function toggleAutoPlay() {
    if (state.autoPlayTimer) {
      pauseAutoPlay();
      return;
    }
    if (!state.liveRunning && state.checkpoints.length > 1 && state.cursor >= state.checkpoints.length - 1) {
      applySnapshot(state.checkpoints[0], 0, state.checkpoints.length);
    }
    const ms = Number(els.playSpeed.value) || 550;
    els.btnAutoPlay.textContent = "⏸ Pause";
    state.autoPlayTimer = setInterval(() => {
      if (state.liveRunning) {
        sendDebugCmd(state.mode === "function" ? "next_func" : "step_over");
      } else if (state.cursor < state.checkpoints.length - 1) {
        applySnapshot(state.checkpoints[state.cursor + 1], state.cursor + 1, state.checkpoints.length);
      } else {
        pauseAutoPlay();
      }
    }, ms);
  }

  function pauseAutoPlay() {
    if (state.autoPlayTimer) {
      clearInterval(state.autoPlayTimer);
      state.autoPlayTimer = null;
    }
    els.btnAutoPlay.textContent = "▶ Auto-Play";
  }

  function updateDebugButtons() {
    const hasHistory = state.checkpoints.length > 0;
    const active = state.liveRunning || hasHistory;
    els.btnStepBack.disabled = !(active && state.cursor > 0);
    els.btnStepOver.disabled = !active;
    els.btnStepInto.disabled = !state.liveRunning;
    els.btnNextFunc.disabled = !active;
    els.btnSkipSetup.disabled = !state.liveRunning;
    els.btnContinue.disabled = !active;
    els.btnAutoPlay.disabled = !active;
    els.btnStop.disabled = !state.liveRunning;
  }

  function applyZoom() {
    const z = state.visualZoom;
    els.peripheralStage.style.transform = `scale(${z})`;
    els.vectormationSceneHost.style.transform = `scale(${z})`;
    const mgSvg = els.memoryGraphHost.querySelector("svg");
    if (mgSvg) mgSvg.style.transform = `scale(${z})`;
  }

  function bindEvents() {
    els.btnToggleControls.addEventListener("click", () => {
      const hidden = els.foldableControls.classList.toggle("hidden");
      els.btnToggleControls.textContent = hidden ? "▸ Controls" : "▾ Controls";
    });

    els.categoryPills.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cat]");
      if (!btn) return;
      state.selectedCategory = btn.dataset.cat;
      renderCategories();
      renderSimSelect();
    });

    els.simSelect.addEventListener("change", (e) => selectSimulator(e.target.value));

    els.presetChips.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-preset]");
      if (!btn) return;
      state.selectedPresetIdx = Number(btn.dataset.preset);
      renderPresets();
      renderParameterInputs();
    });

    els.paramsGrid.addEventListener("input", updateCliPreview);
    els.paramsGrid.addEventListener("change", updateCliPreview);

    els.modeSegmented.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-mode]");
      if (!btn) return;
      state.mode = btn.dataset.mode;
      els.modeSegmented.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === btn));
    });

    els.btnParseAll.addEventListener("click", parseAndBuildAllVisuals);
    els.btnRefreshVizTop.addEventListener("click", refreshVizTracerOnly);
    els.btnRefreshVizPane.addEventListener("click", refreshVizTracerOnly);
    els.btnReloadPerfetto.addEventListener("click", reloadPerfettoIframe);

    els.btnRun.addEventListener("click", startExecution);
    els.btnStepBack.addEventListener("click", () => sendDebugCmd("step_back"));
    els.btnStepOver.addEventListener("click", () => sendDebugCmd("step_over"));
    els.btnStepInto.addEventListener("click", () => sendDebugCmd("step_into"));
    els.btnNextFunc.addEventListener("click", () => sendDebugCmd("next_func"));
    els.btnSkipSetup.addEventListener("click", () => sendDebugCmd("skip_setup"));
    els.btnContinue.addEventListener("click", () => sendDebugCmd("continue"));
    els.btnAutoPlay.addEventListener("click", toggleAutoPlay);
    els.btnStop.addEventListener("click", stopExecution);

    els.playSpeed.addEventListener("input", () => {
      els.speedLabel.textContent = `${els.playSpeed.value}ms`;
      if (state.autoPlayTimer) {
        pauseAutoPlay();
        toggleAutoPlay();
      }
    });

    els.timelineSlider.addEventListener("input", (e) => {
      const idx = Number(e.target.value);
      if (state.ws && state.ws.readyState === WebSocket.OPEN) sendDebugCmd("jump", { index: idx });
      else if (state.checkpoints[idx]) applySnapshot(state.checkpoints[idx], idx, state.checkpoints.length);
    });

    els.fileTabs.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-file-path]");
      if (!btn) return;
      els.fileTabs.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      await loadSourceFile(btn.dataset.filePath);
    });

    els.chkInlineComments.addEventListener("change", renderCodeLines);

    els.primerContent.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-jump-line]");
      if (!btn) return;
      scrollToCodeLineInternal(Number(btn.dataset.jumpLine));
    });

    els.funcJump.addEventListener("change", (e) => {
      const line = Number(e.target.value);
      if (line) scrollToCodeLineInternal(line);
    });

    els.codeViewer.addEventListener("click", (e) => {
      const lnEl = e.target.closest(".code-ln");
      if (!lnEl) return;
      const row = lnEl.closest(".code-line");
      const num = Number(row.dataset.line);
      if (state.breakpoints.has(num)) state.breakpoints.delete(num);
      else state.breakpoints.add(num);
      row.classList.toggle("has-bp", state.breakpoints.has(num));
    });

    document.getElementById("visualTabs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-vtab]");
      if (!btn) return;
      const tab = btn.dataset.vtab;
      state.activeVtab = tab;
      document.querySelectorAll("#visualTabs .tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".vtab-panel").forEach((p) => p.classList.toggle("active", p.id === `vtab-${tab}`));
      if (tab === "perfetto" && !state.perfettoLoaded && state.viztracerResult) reloadPerfettoIframe();
    });

    els.btnVmModeLive.addEventListener("click", () => {
      state.vmSubMode = "live";
      els.btnVmModeLive.classList.add("active");
      els.btnVmModeScene.classList.remove("active");
      els.peripheralStage.classList.remove("hidden");
      els.vectormationSceneHost.classList.add("hidden");
    });

    els.btnVmModeScene.addEventListener("click", () => {
      state.vmSubMode = "scene";
      els.btnVmModeScene.classList.add("active");
      els.btnVmModeLive.classList.remove("active");
      els.peripheralStage.classList.add("hidden");
      els.vectormationSceneHost.classList.remove("hidden");
      if (state.vectormationBundle && state.cursor >= 0) updateVectormationFrame(state.cursor);
    });

    els.vizSearchInput.addEventListener("input", filterAndRenderWaterfall);
    els.vizMinDur.addEventListener("input", filterAndRenderWaterfall);

    els.vizWaterfallHost.addEventListener("click", (e) => {
      const row = e.target.closest("[data-wf-idx]");
      if (!row) return;
      els.vizWaterfallHost.querySelectorAll(".wf-row.selected").forEach((r) => r.classList.remove("selected"));
      row.classList.add("selected");
      const ev = state.filteredWaterfall[Number(row.dataset.wfIdx)];
      if (ev) {
        els.vizFrameInspector.classList.remove("hidden");
        els.vizFrameInspector.innerHTML = `<strong>${esc(ev.raw_name || ev.name)}</strong> • Start: ${ev.rel_start_us} µs • Duration: ${ev.dur_us} µs • Depth: ${ev.depth}<br/>${ev.glossary ? `<em>${esc(ev.glossary)}</em><br/>` : ""}<code>${esc(JSON.stringify(ev.args || {}))}</code>`;
      }
      if (state.checkpoints.length) {
        const fnShort = row.dataset.wfFn.split(".").pop();
        const idx = state.checkpoints.findIndex((c) => c.func === fnShort || c.func === row.dataset.wfFn);
        if (idx >= 0) applySnapshot(state.checkpoints[idx], idx, state.checkpoints.length);
      }
    });

    document.getElementById("btnZoomIn").addEventListener("click", () => { state.visualZoom = Math.min(2.2, state.visualZoom + 0.15); applyZoom(); });
    document.getElementById("btnZoomOut").addEventListener("click", () => { state.visualZoom = Math.max(0.5, state.visualZoom - 0.15); applyZoom(); });
    document.getElementById("btnZoomReset").addEventListener("click", () => { state.visualZoom = 1.0; applyZoom(); });

    els.btnGuide.addEventListener("click", () => els.guideModal.classList.remove("hidden"));
    els.btnCloseGuide.addEventListener("click", () => els.guideModal.classList.add("hidden"));
  }

  init();
})();
