/* Detailed Real-World Peripheral & Live Stack/Heap Data-Flow VectorMation Stage Renderer
   Draws specialized hardware subsystems for all 33 OSTEP labs PLUS an animated
   Stack Frames & Heap Sources -> Operation/Call ALU -> Heap/Target Updates flow band. */

(function () {
  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function clip(val, max = 32) {
    const s = String(val ?? "");
    return s.length <= max ? s : s.slice(0, max - 3) + "...";
  }

  function defsHeader() {
    return `<defs>
      <marker id="hw-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/>
      </marker>
      <marker id="hw-arrow-warn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/>
      </marker>
      <marker id="hw-arrow-ok" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/>
      </marker>
      <radialGradient id="hwPlatter" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="#1e293b"/>
        <stop offset="70%" stop-color="#0f172a"/>
        <stop offset="100%" stop-color="#1e1b4b"/>
      </radialGradient>
    </defs>`;
  }

  function telemetryHeader(nar) {
    const calls = (nar && nar.calls_highlighted) || [];
    const reads = (nar && nar.memory_reads) || [];
    const writes = (nar && nar.memory_writes) || [];
    const trans = (nar && nar.state_transition) || "IDLE";
    const branch = (nar && nar.branch_check) || "";
    const df = (nar && nar.data_flow) || {};
    const frames = df.stack_frames || [];

    const stackTxt = frames.length
      ? frames.slice(-3).map((f) => f.name).join(" → ")
      : calls.length
      ? calls[0]
      : "Main Script";

    const memTxt = reads.length
      ? `READ ${reads[0].target} → ${reads[0].value}`
      : writes.length
      ? `WRITE ${writes[0].target} = ${writes[0].new}`
      : branch
      ? `IF ${branch}`
      : (df.operation && df.operation.label) || "Stack / Variable Step";

    return `
      <rect x="20" y="8" width="320" height="28" rx="6" fill="#312e81" stroke="#818cf8" stroke-width="1.4"/>
      <text x="30" y="26" fill="#e0e7ff" font-size="11" font-weight="700">⚡ Stack: ${esc(clip(stackTxt, 38))}</text>
      <rect x="350" y="8" width="350" height="28" rx="6" fill="${reads.length ? "#064e3b" : writes.length ? "#78350f" : "#1e293b"}" stroke="${reads.length ? "#34d399" : writes.length ? "#fbbf24" : "#475569"}" stroke-width="1.4"/>
      <text x="360" y="26" fill="#f8fafc" font-size="11" font-weight="700">💾 ${esc(clip(memTxt, 44))}</text>
      <rect x="710" y="8" width="230" height="28" rx="6" fill="#0c4a6e" stroke="#38bdf8" stroke-width="1.4"/>
      <text x="720" y="26" fill="#bae6fd" font-size="11" font-weight="700">🔀 ${esc(clip(trans, 28))}</text>
    `;
  }

  function box(x, y, w, h, title, fill, stroke) {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="11" fill="${fill}" stroke="${stroke}" stroke-width="2"/>
      <text x="${x + 12}" y="${y + 21}" fill="#e2e8f0" font-size="12" font-weight="700" font-family="Segoe UI, sans-serif">${esc(title)}</text>`;
  }

  function animatedBus(x1, y1, x2, y2, label, active, color = "#38bdf8", marker = "hw-arrow") {
    const stroke = active ? color : "#475569";
    const mx = (x1 + x2) / 2;
    const my = (y1 + y2) / 2 - 7;
    let out = `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${active ? 2.8 : 1.6}" ${active ? 'stroke-dasharray="6 4"' : ""} marker-end="url(#${marker})"/>`;
    if (active) {
      out += `<circle r="4.2" fill="${color}" stroke="#fff" stroke-width="1.2">
        <animateMotion dur="1.0s" repeatCount="indefinite" path="M ${x1} ${y1} L ${x2} ${y2}"/>
      </circle>`;
    }
    if (label) {
      out += `<text x="${mx}" y="${my}" text-anchor="middle" fill="${active ? "#bae6fd" : "#64748b"}" font-size="10" font-weight="600">${esc(label)}</text>`;
    }
    return out;
  }

  // Live Stack & Heap Variable Data-Flow Pipeline (Lower Band: y=396..634)
  function renderDataFlowBand(nar) {
    const df = (nar && nar.data_flow) || {};
    const sources = df.sources || [];
    const op = df.operation || {};
    const targets = df.targets || [];
    const frames = df.stack_frames || [];
    const heapRefs = df.heap_refs || [];

    const hasFlow = sources.length > 0 || targets.length > 0;
    let s = "";

    // Left: Stack Frames & Variable/Heap Input Sources
    s += box(20, 396, 295, 238, `Stack & Heap Sources (${frames.length || 1} Frame${frames.length === 1 ? "" : "s"})`, "#0f172a", "#3b82f6");
    if (frames.length) {
      const fChain = frames.slice(-3).map((fr) => `${fr.name}(L${fr.line})`).join(" → ");
      s += `<rect x="32" y="424" width="271" height="22" rx="5" fill="#1e293b" stroke="#60a5fa"/>
        <text x="40" y="439" fill="#93c5fd" font-size="10" font-family="Consolas, monospace">${esc(clip(fChain, 39))}</text>`;
    }
    if (sources.length) {
      sources.slice(0, 5).forEach((src, i) => {
        const sy = 454 + i * 33;
        const orig = (src.origin || "stack").toUpperCase();
        const badgeFill = orig === "HEAP" ? "#065f46" : orig === "MODULE" ? "#0f766e" : "#1d4ed8";
        const badgeTxt = orig === "HEAP" ? "HEAP" : orig === "MODULE" ? "MOD" : "STK";
        s += `<rect x="32" y="${sy}" width="271" height="27" rx="5" fill="#1e293b" stroke="${badgeFill}"/>
          <rect x="36" y="${sy + 4}" width="36" height="19" rx="4" fill="${badgeFill}"/>
          <text x="54" y="${sy + 17}" text-anchor="middle" fill="#fff" font-size="9" font-weight="700">${badgeTxt}</text>
          <text x="78" y="${sy + 17}" fill="#e2e8f0" font-size="10.5" font-family="Consolas, monospace">${esc(clip(src.name, 14))} = ${esc(clip(src.value, 16))}</text>`;
      });
    } else if (frames.length && frames[frames.length - 1].vars && frames[frames.length - 1].vars.length) {
      frames[frames.length - 1].vars.slice(0, 5).forEach((v, i) => {
        const sy = 454 + i * 33;
        s += `<rect x="32" y="${sy}" width="271" height="27" rx="5" fill="#1e293b" stroke="#475569"/>
          <text x="40" y="${sy + 17}" fill="#cbd5e1" font-size="10.5" font-family="Consolas, monospace">${esc(clip(v.name, 14))} = ${esc(clip(v.value, 18))}</text>`;
      });
    } else {
      s += `<text x="36" y="486" fill="#94a3b8" font-size="11">Awaiting stack variable reads...</text>`;
    }

    s += animatedBus(315, 515, 362, 515, "Read Inputs", hasFlow || sources.length > 0, "#38bdf8", "hw-arrow");

    // Center: Operation / Expression / Call ALU
    const opLabel = op.label || "EXECUTION STEP";
    const expr = op.expr || (nar && nar.detail) || "Advancing simulation";
    s += box(362, 396, 240, 238, opLabel, "#1e1b4b", "#818cf8");
    s += `<rect x="376" y="434" width="212" height="90" rx="8" fill="#0f172a" stroke="#6366f1" stroke-width="1.6"/>
      <text x="482" y="458" text-anchor="middle" fill="#c7d2fe" font-size="10" font-weight="700">EXPRESSION / CALL</text>
      <text x="482" y="480" text-anchor="middle" fill="#f8fafc" font-size="11" font-family="Consolas, monospace">${esc(expr.slice(0, 28))}</text>
      <text x="482" y="499" text-anchor="middle" fill="#cbd5e1" font-size="10.5" font-family="Consolas, monospace">${esc(expr.slice(28, 56))}</text>`;
    if (op.result) {
      s += `<rect x="376" y="538" width="212" height="36" rx="7" fill="#312e81" stroke="#38bdf8"/>
        <text x="482" y="560" text-anchor="middle" fill="#bae6fd" font-size="11.5" font-weight="700">Result → ${esc(clip(op.result, 24))}</text>`;
    }
    if (heapRefs.length) {
      const hr = heapRefs[0];
      s += `<text x="378" y="610" fill="#a5b4fc" font-size="10" font-family="Consolas, monospace">Touched Heap: ${esc(clip(hr.name + " " + hr.summary, 33))}</text>`;
    }

    s += animatedBus(602, 515, 650, 515, "Commit Result", targets.length > 0 || Boolean(op.result), "#22c55e", "hw-arrow-ok");

    // Right: Heap & Stack Target Mutations
    s += box(650, 396, 290, 238, `Heap & Target Updates (${targets.length})`, "#064e3b", "#34d399");
    if (targets.length) {
      targets.slice(0, 5).forEach((t, i) => {
        const ty = 434 + i * 36;
        const isHeap = (t.dest || "stack") === "heap";
        const diff = t.old ? `${clip(t.old, 10)} → ${clip(t.new, 12)}` : clip(t.new, 22);
        s += `<rect x="662" y="${ty}" width="266" height="29" rx="5" fill="#047857" stroke="${isHeap ? "#fde68a" : "#6ee7b7"}"/>
          <rect x="666" y="${ty + 5}" width="36" height="19" rx="4" fill="${isHeap ? "#b45309" : "#0284c7"}"/>
          <text x="684" y="${ty + 18}" text-anchor="middle" fill="#fff" font-size="9" font-weight="700">${isHeap ? "HEAP" : "STK"}</text>
          <text x="708" y="${ty + 18}" fill="#ecfdf5" font-size="10.5" font-family="Consolas, monospace">${esc(clip(t.name, 13))}: ${esc(diff)}</text>`;
      });
    } else if (heapRefs.length) {
      heapRefs.slice(0, 4).forEach((hr, i) => {
        const ty = 434 + i * 36;
        s += `<rect x="662" y="${ty}" width="266" height="29" rx="5" fill="#1e293b" stroke="#34d399"/>
          <text x="672" y="${ty + 18}" fill="#a7f3d0" font-size="10.5" font-family="Consolas, monospace">${esc(clip(hr.name, 12))} (${esc(hr.id)}): ${esc(clip(hr.summary, 18))}</text>`;
      });
    } else {
      s += `<text x="668" y="476" fill="#a7f3d0" font-size="11">No variable mutation on this step</text>`;
    }

    return s;
  }

  function wrapSvg(nar, hwBody) {
    return `<svg class="peripheral-svg" viewBox="0 0 960 645">${defsHeader()}${telemetryHeader(nar)}${hwBody}${renderDataFlowBand(nar)}</svg>`;
  }

  // 1. CPU & Processes
  function renderCpuProcess(hw, nar) {
    const procs = hw.processes || [];
    const curr = hw.curr_proc;
    const running = procs.find((p) => p.pid === curr || p.state === "RUNNING");
    const ready = procs.filter((p) => p.state === "READY");
    const waiting = procs.filter((p) => p.state === "WAITING");
    const done = procs.filter((p) => p.state === "DONE");

    let s = box(20, 46, 255, 195, `RAM: Ready Queue (${ready.length})`, "#0f172a", "#3b82f6");
    ready.slice(0, 4).forEach((p, i) => {
      s += `<rect x="34" y="${78 + i * 38}" width="227" height="30" rx="6" fill="#1e3a8a" stroke="#60a5fa"/>
        <text x="44" y="${97 + i * 38}" fill="#e0f2fe" font-size="11">PCB ${p.pid}: ${esc(p.next_op)} (${p.pc}/${p.total})</text>`;
    });

    s += box(334, 46, 290, 195, "Physical CPU Core (Fetch → Execute)", running ? "#0c4a6e" : "#0f172a", running ? "#38bdf8" : "#475569");
    if (running) {
      const pct = Math.max(10, Math.round((running.pc / Math.max(1, running.total)) * 216));
      s += `<rect x="352" y="78" width="254" height="92" rx="9" fill="#0284c7" stroke="#bae6fd" stroke-width="2"/>
        <text x="479" y="102" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">PID ${running.pid} EXECUTING</text>
        <text x="479" y="122" text-anchor="middle" fill="#e0f2fe" font-size="11.5">Op: ${esc(running.next_op)} | PC: ${running.pc}/${running.total}</text>
        <rect x="370" y="138" width="216" height="14" rx="4" fill="#0c4a6e"/>
        <rect x="370" y="138" width="${pct}" height="14" rx="4" fill="#38bdf8"/>
        <text x="479" y="198" text-anchor="middle" fill="#7dd3fc" font-size="10.5" font-weight="700">Switch: ${esc(hw.switch_policy || "SWITCH_ON_IO")} | IRQ: ${hw.interrupt_overhead || 0}</text>`;
    } else {
      s += `<text x="479" y="148" text-anchor="middle" fill="#94a3b8" font-size="13">CPU IDLE (Awaiting Interrupt)</text>`;
    }

    s += box(685, 46, 255, 195, `Disk / I/O Controller (${waiting.length})`, "#1c1917", "#f59e0b");
    waiting.slice(0, 4).forEach((p, i) => {
      s += `<rect x="699" y="${78 + i * 38}" width="227" height="30" rx="6" fill="#78350f" stroke="#fbbf24"/>
        <text x="709" y="${97 + i * 38}" fill="#fef3c7" font-size="11">PID ${p.pid} DMA/Disk I/O Active</text>`;
    });

    s += animatedBus(275, 122, 334, 122, "Dispatch", Boolean(running), "#38bdf8", "hw-arrow");
    s += animatedBus(624, 122, 685, 122, "I/O Trap", waiting.length > 0, "#f59e0b", "hw-arrow-warn");
    s += animatedBus(685, 206, 275, 206, "IRQ Complete → Wake", waiting.length > 0, "#22c55e", "hw-arrow-ok");

    s += box(20, 252, 920, 132, `Process Control Blocks & Lifecycle (Completed: ${done.length})`, "#0f172a", "#334155");
    procs.slice(0, 6).forEach((p, idx) => {
      const x = 36 + (idx % 3) * 300;
      const y = 282 + Math.floor(idx / 3) * 48;
      const badgeColor = p.state === "RUNNING" ? "#0284c7" : p.state === "WAITING" ? "#d97706" : p.state === "DONE" ? "#16a34a" : "#475569";
      s += `<rect x="${x}" y="${y}" width="284" height="40" rx="7" fill="#1e293b" stroke="${badgeColor}" stroke-width="1.8"/>
        <text x="${x + 10}" y="${y + 17}" fill="#f8fafc" font-size="11.5" font-weight="600">App ${p.pid}: ${esc(p.state)}</text>
        <text x="${x + 10}" y="${y + 32}" fill="#94a3b8" font-size="10.5">Step ${p.pc}/${p.total} | Next: ${esc(p.next_op)}</text>`;
    });
    return wrapSvg(nar, s);
  }

  // 2. CPU Schedulers (FIFO / SJF / RR / Lottery)
  function renderCpuSched(hw, nar) {
    const jobs = hw.joblist || [];
    const policy = hw.policy || "FIFO";
    const currJob = hw.curr_job;
    const winner = hw.winner;
    const currTime = hw.curr_time ?? 0;

    let s = box(20, 46, 315, 338, `Job List & Run Queue (${esc(policy)})`, "#0f172a", "#3b82f6");
    jobs.slice(0, 7).forEach((j, idx) => {
      const jid = Array.isArray(j) ? j[0] : idx;
      const jlen = Array.isArray(j) ? j[1] : j;
      const tix = Array.isArray(j) && j.length > 2 ? ` (${j[2]} tix)` : "";
      const active = String(jid) === String(currJob);
      s += `<rect x="34" y="${80 + idx * 41}" width="287" height="33" rx="6" fill="${active ? "#0284c7" : "#1e293b"}" stroke="${active ? "#7dd3fc" : "#475569"}"/>
        <text x="46" y="${101 + idx * 41}" fill="#f8fafc" font-size="11.5" font-weight="${active ? "700" : "500"}">Job ${esc(jid)} • len=${esc(jlen)}${esc(tix)}${active ? " ★" : ""}</text>`;
    });

    s += animatedBus(335, 200, 385, 200, policy === "LOTTERY" ? "Draw Ticket" : "Dispatch", currJob !== null && currJob !== undefined, "#38bdf8");

    s += box(385, 46, 255, 338, `CPU Dispatch (t = ${esc(currTime)})`, "#0c4a6e", "#38bdf8");
    s += `<circle cx="512" cy="182" r="64" fill="#1e1b4b" stroke="#818cf8" stroke-width="2.5"/>
      <text x="512" y="175" text-anchor="middle" fill="#fff" font-size="17" font-weight="700">Job ${esc(currJob ?? "-")}</text>
      <text x="512" y="198" text-anchor="middle" fill="#bae6fd" font-size="11.5">${winner !== null && winner !== undefined ? `Winning Ticket #${esc(winner)}` : `Slice: ${esc(hw.ranfor ?? hw.quantum ?? "-")}`}</text>`;
    if (hw.tick_total) {
      s += `<text x="512" y="286" text-anchor="middle" fill="#fde68a" font-size="11.5">Total Tickets: ${esc(hw.tick_total)} | RunTotal: ${esc(hw.run_total ?? 0)}</text>`;
    } else if (hw.runlist && hw.runlist.length) {
      s += `<text x="512" y="286" text-anchor="middle" fill="#93c5fd" font-size="11">Runlist: ${esc(clip(JSON.stringify(hw.runlist), 28))}</text>`;
    }

    s += animatedBus(640, 200, 685, 200, "Record Stats", Boolean(Object.keys(hw.wait || {}).length), "#22c55e", "hw-arrow-ok");

    s += box(685, 46, 255, 338, "Wait, Response & Turnaround", "#064e3b", "#22c55e");
    const waitMap = hw.wait || {};
    const turnMap = hw.turnaround || {};
    const respMap = hw.response || {};
    const keys = Object.keys(waitMap);
    if (keys.length) {
      keys.slice(0, 7).forEach((k, idx) => {
        s += `<rect x="700" y="${82 + idx * 40}" width="225" height="32" rx="6" fill="#047857" stroke="#34d399"/>
          <text x="710" y="${102 + idx * 40}" fill="#ecfdf5" font-size="10.5" font-family="Consolas, monospace">J${esc(k)} R:${esc(respMap[k] ?? "-")} W:${esc(waitMap[k])} T:${esc(turnMap[k] ?? "-")}</text>`;
      });
    } else {
      s += `<text x="702" y="130" fill="#a7f3d0" font-size="11.5">Stats accumulate as jobs run</text>`;
    }
    return wrapSvg(nar, s);
  }

  // 3. Hard Disk Drive
  function renderHddDisk(hw, nar) {
    const cx = 670;
    const cy = 220;
    const angleDeg = hw.angle || 0;
    const rad = (angleDeg * Math.PI) / 180;
    const track = Math.min(3, Math.max(0, hw.arm_track || 0));
    const armRadius = 116 - track * 22;
    const headX = cx - armRadius;
    const spinX = cx + Math.cos(rad) * 110;
    const spinY = cy + Math.sin(rad) * 110;
    const stateNames = ["IDLE", "SEEKING TRACK", "ROTATING SECTOR", "TRANSFERRING BYTES", "DONE"];
    const stateColors = ["#64748b", "#f59e0b", "#38bdf8", "#22c55e", "#a855f7"];
    const st = hw.state || 0;

    let s = box(20, 46, 360, 338, `Disk Scheduler (${esc(hw.policy || "FIFO")})`, "#0f172a", "#3b82f6");
    s += `<rect x="36" y="78" width="328" height="40" rx="8" fill="#1e293b" stroke="${stateColors[st]}" stroke-width="2"/>
      <text x="50" y="103" fill="#f8fafc" font-size="12.5" font-weight="700">${stateNames[st] || "ACTIVE"} • Target Blk ${hw.current_block ?? "-"}</text>`;

    s += `<rect x="36" y="128" width="102" height="26" rx="6" fill="${st === 1 ? "#78350f" : "#1e293b"}" stroke="#f59e0b"/><text x="87" y="145" text-anchor="middle" fill="#fde68a" font-size="10.5">1. SEEK</text>`;
    s += `<rect x="149" y="128" width="102" height="26" rx="6" fill="${st === 2 ? "#0c4a6e" : "#1e293b"}" stroke="#38bdf8"/><text x="200" y="145" text-anchor="middle" fill="#bae6fd" font-size="10.5">2. ROTATE</text>`;
    s += `<rect x="262" y="128" width="102" height="26" rx="6" fill="${st === 3 ? "#064e3b" : "#1e293b"}" stroke="#22c55e"/><text x="313" y="145" text-anchor="middle" fill="#bbf7d0" font-size="10.5">3. XFER</text>`;

    s += `<text x="36" y="178" fill="#93c5fd" font-size="11.5" font-weight="700">I/O Request Queue</text>`;
    (hw.queue || []).slice(0, 8).forEach((item, i) => {
      const bx = 36 + (i % 4) * 82;
      const by = 188 + Math.floor(i / 4) * 32;
      s += `<rect x="${bx}" y="${by}" width="74" height="25" rx="5" fill="#1e3a8a" stroke="#60a5fa"/>
        <text x="${bx + 37}" y="${by + 16}" text-anchor="middle" fill="#fff" font-size="10.5">Blk ${esc(Array.isArray(item) ? item[0] : item)}</text>`;
    });

    s += `<rect x="36" y="264" width="328" height="106" rx="8" fill="#090e1a" stroke="#334155"/>
      <text x="52" y="288" fill="#fbbf24" font-size="11.5">Seek Time: ${Math.round(hw.seek_total || 0)} ticks</text>
      <text x="52" y="310" fill="#38bdf8" font-size="11.5">Rotation Time: ${Math.round(hw.rot_total || 0)} ticks</text>
      <text x="52" y="332" fill="#4ade80" font-size="11.5">Transfer Time: ${Math.round(hw.xfer_total || 0)} ticks</text>
      <text x="52" y="354" fill="#cbd5e1" font-size="11">Total Clock: ${Math.round(hw.timer || 0)} ticks</text>`;

    s += animatedBus(380, cy, headX, cy, st === 3 ? "DMA Read" : "Seek/Wait", st > 0 && st < 4, stateColors[st]);

    s += box(420, 46, 520, 338, "Magnetic Platter, Concentric Tracks & Actuator Arm", "#090e1a", "#7c3aed");
    s += `<circle cx="${cx}" cy="${cy}" r="126" fill="url(#hwPlatter)" stroke="#475569" stroke-width="2.5"/>`;
    [116, 94, 72, 50].forEach((r, idx) => {
      const sel = idx === Math.round(track);
      s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${sel ? "#38bdf8" : "#334155"}" stroke-width="${sel ? 2.8 : 1.2}"/>`;
    });
    for (let k = 0; k < 12; k++) {
      const a = ((k * 30 + angleDeg) * Math.PI) / 180;
      const x1 = cx + Math.cos(a) * 42;
      const y1 = cy + Math.sin(a) * 42;
      const x2 = cx + Math.cos(a) * 122;
      const y2 = cy + Math.sin(a) * 122;
      s += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#1e293b" stroke-width="1.2"/>`;
    }
    s += `<circle cx="${cx}" cy="${cy}" r="20" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>`;
    s += `<line x1="${cx}" y1="${cy}" x2="${spinX.toFixed(1)}" y2="${spinY.toFixed(1)}" stroke="#818cf8" stroke-width="2.5"/>`;
    s += `<circle cx="${spinX.toFixed(1)}" cy="${spinY.toFixed(1)}" r="5.5" fill="#38bdf8"/>`;
    s += `<line x1="458" y1="336" x2="${headX.toFixed(1)}" y2="${cy}" stroke="#f59e0b" stroke-width="7.5" stroke-linecap="round"/>`;
    s += `<circle cx="458" cy="336" r="14" fill="#475569" stroke="#e2e8f0" stroke-width="2"/>`;
    s += `<rect x="${(headX - 8).toFixed(1)}" y="${cy - 8}" width="16" height="16" rx="4" fill="${stateColors[st]}" stroke="#fff" stroke-width="2"/>`;
    if (st === 3) {
      s += `<circle cx="${headX.toFixed(1)}" cy="${cy}" r="18" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-dasharray="4 3">
        <animate attributeName="r" values="12;24;12" dur="0.9s" repeatCount="indefinite"/>
      </circle>`;
    }
    s += `<text x="670" y="370" text-anchor="middle" fill="#94a3b8" font-size="11">Angle: ${Math.round(angleDeg % 360)}° | Arm Track: ${track.toFixed(1)} | Target: ${Math.round(hw.arm_target || 0)}</text>`;
    return wrapSvg(nar, s);
  }

  // 4. SSD + FTL + NAND + Garbage Collector
  function renderSsdFtl(hw, nar) {
    const blocks = (hw.blocks && hw.blocks.length) ? hw.blocks : [0, 1, 2, 3].map((i) => ({ block_id: i, pages: [0, 0, 0, 0] }));
    const fmap = hw.forward_map || {};
    const gcActive = (hw.gc_count || 0) > 0;

    let s = box(20, 46, 290, 338, `SSD Controller (${esc(hw.ssd_type || "log")} FTL)`, "#0f172a", "#22c55e");
    s += `<rect x="34" y="78" width="262" height="58" rx="8" fill="#064e3b" stroke="#34d399"/>
      <text x="46" y="98" fill="#ecfdf5" font-size="11.5" font-weight="700">Cursor: Blk ${hw.current_block ?? 0}, Pg ${hw.current_page ?? 0}</text>
      <text x="46" y="114" fill="${gcActive ? "#fde68a" : "#a7f3d0"}" font-size="10.5">GC Runs: ${hw.gc_count ?? 0} (Hi:${hw.gc_high ?? "-"} Lo:${hw.gc_low ?? "-"})</text>
      <text x="46" y="130" fill="#cbd5e1" font-size="10">Reads:${hw.reads_phys ?? 0} Prog:${hw.programs_phys ?? 0} Erase:${hw.erases_phys ?? 0}</text>`;

    s += `<text x="36" y="158" fill="#93c5fd" font-size="11.5" font-weight="700">FTL Map (LBA → Physical Page)</text>`;
    Object.entries(fmap).slice(0, 10).forEach(([lpa, ppa], i) => {
      const isAct = String(hw.active_lba) === String(lpa);
      s += `<text x="38" y="${178 + i * 19}" fill="${isAct ? "#38bdf8" : "#cbd5e1"}" font-weight="${isAct ? "700" : "400"}" font-size="10.5" font-family="Consolas, monospace">LBA ${esc(lpa)} ──► Flash Page ${esc(ppa)}</text>`;
    });

    s += animatedBus(310, 165, 370, 165, "Write", true, "#38bdf8", "hw-arrow");
    if (gcActive) {
      s += animatedBus(370, 265, 310, 265, "GC Erase", true, "#f59e0b", "hw-arrow-warn");
    }

    s += box(370, 46, 570, 338, "NAND Flash Blocks (Green=Valid, Red=Invalid/Stale, Gray=Erased)", "#090e1a", "#f59e0b");
    blocks.slice(0, 12).forEach((blk, bIdx) => {
      const bx = 386 + (bIdx % 4) * 134;
      const by = 78 + Math.floor(bIdx / 4) * 100;
      const isCur = bIdx === hw.current_block;
      s += `<rect x="${bx}" y="${by}" width="124" height="88" rx="8" fill="#1e293b" stroke="${isCur ? "#38bdf8" : "#475569"}" stroke-width="${isCur ? 2.4 : 1.3}"/>
        <text x="${bx + 8}" y="${by + 16}" fill="#e2e8f0" font-size="10.5" font-weight="700">Block ${blk.block_id}${isCur ? " ★" : ""}</text>`;
      (blk.pages || []).slice(0, 12).forEach((pState, pIdx) => {
        const px = bx + 8 + (pIdx % 4) * 27;
        const py = by + 24 + Math.floor(pIdx / 4) * 20;
        const stLower = String(pState).toLowerCase();
        const isVal = (stLower.includes("valid") && !stLower.includes("in")) || pState === 1;
        const isInv = stLower.includes("invalid") || pState === 2;
        const fill = isVal ? "#16a34a" : isInv ? "#dc2626" : "#334155";
        s += `<rect x="${px}" y="${py}" width="22" height="15" rx="3" fill="${fill}" stroke="#94a3b8" stroke-width="0.8"/>`;
        if (isInv) s += `<line x1="${px + 2}" y1="${py + 2}" x2="${px + 20}" y2="${py + 13}" stroke="#fecaca" stroke-width="1.2"/>`;
      });
    });
    return wrapSvg(nar, s);
  }

  // 5. RAID Array + XOR Parity ALU
  function renderRaidArray(hw, nar) {
    const disks = hw.disks || [];
    const level = Number(hw.level ?? 0);
    let s = box(20, 46, 260, 338, `RAID-${esc(level)} Controller`, "#0f172a", "#8b5cf6");
    s += `<circle cx="150" cy="186" r="54" fill="#312e81" stroke="#a78bfa" stroke-width="2.5"/>
      <text x="150" y="180" text-anchor="middle" fill="#fff" font-size="24" font-weight="700">${level >= 4 ? "⊕" : level === 1 ? "⇄" : "≡"}</text>
      <text x="150" y="204" text-anchor="middle" fill="#ddd6fe" font-size="11" font-weight="600">${level >= 4 ? "XOR Parity ALU" : level === 1 ? "Mirror Splitter" : "Stripe Engine"}</text>
      <text x="150" y="278" text-anchor="middle" fill="#cbd5e1" font-size="11">${level >= 4 ? "D0 ⊕ D1 ⊕ D2 = Parity" : "Chunk: " + esc(hw.chunk_size || 4096)}</text>`;
    if (hw.count_reads !== undefined) {
      s += `<text x="150" y="306" text-anchor="middle" fill="#86efac" font-size="11">Reads: ${hw.count_reads} | Writes: ${hw.count_writes}</text>`;
    }

    s += animatedBus(280, 214, 344, 214, `${esc(hw.active_op || "Stripe")} I/O`, true, "#a78bfa");
    s += box(344, 46, 596, 338, `Physical Storage Rack (${disks.length || 4} Drives)`, "#090e1a", "#0284c7");
    (disks.length ? disks : [{ id: 0 }, { id: 1 }, { id: 2 }, { id: 3 }]).slice(0, 6).forEach((d, idx) => {
      const dx = 362 + (idx % 4) * 140;
      const dy = 82 + Math.floor(idx / 4) * 148;
      const isParity = level === 4 && idx === disks.length - 1;
      const isAct = hw.active_disk === d.id;
      s += `<rect x="${dx}" y="${dy}" width="126" height="138" rx="9" fill="#1e293b" stroke="${isAct ? "#22c55e" : isParity ? "#f59e0b" : "#38bdf8"}" stroke-width="${isAct ? 2.6 : 2}"/>
        <text x="${dx + 63}" y="${dy + 22}" text-anchor="middle" fill="#f8fafc" font-size="12.5" font-weight="700">Disk ${d.id}${isParity ? " [P]" : ""}</text>
        <circle cx="${dx + 63}" cy="${dy + 68}" r="26" fill="#0f172a" stroke="#64748b" stroke-width="2"/>
        <circle cx="${dx + 63}" cy="${dy + 68}" r="6.5" fill="${isParity ? "#f59e0b" : "#38bdf8"}"/>
        <text x="${dx + 63}" y="${dy + 112}" text-anchor="middle" fill="#cbd5e1" font-size="10.5">Head: ${esc(d.curr_addr ?? 0)}</text>
        <text x="${dx + 63}" y="${dy + 128}" text-anchor="middle" fill="#86efac" font-size="10.5">IOs: ${esc(d.count_io ?? 0)}</text>`;
    });
    return wrapSvg(nar, s);
  }

  // 6. Virtual Memory / Segmentation / Malloc / Linear & 2-Level Page Walk / Policy Swap
  function renderVm(hw, nar) {
    let s = "";
    if (hw.type === "vm_malloc") {
      const free = hw.freelist || [];
      const alloc = hw.allocated || {};
      s += box(20, 46, 920, 165, `Heap Address Space Bar (Policy: ${esc(hw.policy)} | Coalesce: ${hw.coalesce ? "ON" : "OFF"} | Req: ${esc(hw.req_size ?? "-")}B)`, "#0f172a", "#3b82f6");
      const totalItems = free.length + Object.keys(alloc).length || 1;
      let cursorX = 38;
      const unitW = Math.max(30, Math.floor(880 / Math.min(14, totalItems)));
      Object.entries(alloc).slice(0, 7).forEach(([addr, sz]) => {
        s += `<rect x="${cursorX}" y="90" width="${unitW - 5}" height="80" rx="6" fill="#4f46e5" stroke="#a5b4fc" stroke-width="1.5"/>
          <text x="${cursorX + (unitW - 5) / 2}" y="124" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">USED</text>
          <text x="${cursorX + (unitW - 5) / 2}" y="144" text-anchor="middle" fill="#e0e7ff" font-size="10">${esc(addr)} (${esc(sz)}B)</text>`;
        cursorX += unitW;
      });
      free.slice(0, 7).forEach((f) => {
        if (cursorX + unitW > 920) return;
        s += `<rect x="${cursorX}" y="90" width="${unitW - 5}" height="80" rx="6" fill="#065f46" stroke="#34d399" stroke-width="1.5"/>
          <text x="${cursorX + (unitW - 5) / 2}" y="124" text-anchor="middle" fill="#ecfdf5" font-size="11" font-weight="700">FREE</text>
          <text x="${cursorX + (unitW - 5) / 2}" y="144" text-anchor="middle" fill="#a7f3d0" font-size="10">${esc(f.addr)} (${esc(f.size)}B)</text>`;
        cursorX += unitW;
      });
      s += box(20, 224, 920, 160, `Free-List Linked Chain (${free.length} Holes)`, "#090e1a", "#22c55e");
      free.slice(0, 6).forEach((f, idx) => {
        const fx = 38 + idx * 148;
        s += `<rect x="${fx}" y="272" width="120" height="68" rx="7" fill="#1e293b" stroke="#34d399"/>
          <text x="${fx + 60}" y="300" text-anchor="middle" fill="#ecfdf5" font-size="12" font-weight="700">Addr ${f.addr}</text>
          <text x="${fx + 60}" y="322" text-anchor="middle" fill="#86efac" font-size="11">${f.size} bytes</text>`;
        if (idx < Math.min(5, free.length - 1)) s += animatedBus(fx + 120, 306, fx + 148, 306, "", true, "#34d399", "hw-arrow-ok");
      });
      return wrapSvg(nar, s);
    }

    if (hw.type === "vm_policy") {
      const mem = hw.memory || [];
      const ref = hw.ref_bits || {};
      s += box(20, 46, 240, 338, "CPU Memory Access", "#0f172a", "#38bdf8");
      s += `<rect x="42" y="138" width="196" height="90" rx="10" fill="#0369a1" stroke="#7dd3fc" stroke-width="2"/>
        <text x="140" y="176" text-anchor="middle" fill="#fff" font-size="16" font-weight="700">Page ${esc(hw.addr ?? "-")}</text>
        <text x="140" y="204" text-anchor="middle" fill="#bae6fd" font-size="12">Policy: ${esc(hw.policy)}</text>`;
      if (hw.victim !== null && hw.victim !== undefined && hw.victim !== -1) {
        s += `<text x="140" y="264" text-anchor="middle" fill="#fbbf24" font-size="11.5" font-weight="700">Evicted Victim: Page ${esc(hw.victim)}</text>`;
      }
      s += animatedBus(260, 194, 330, 194, "Lookup RAM", true, "#38bdf8");

      s += box(330, 46, 330, 338, `Physical RAM (${hw.cachesize || 3} Frames)`, "#090e1a", "#22c55e");
      mem.slice(0, 8).forEach((pg, i) => {
        const refTxt = ref[String(pg)] !== undefined ? ` (ref=${ref[String(pg)]})` : "";
        s += `<rect x="350" y="${84 + i * 31}" width="290" height="25" rx="6" fill="#065f46" stroke="#34d399"/>
          <text x="495" y="${101 + i * 31}" text-anchor="middle" fill="#ecfdf5" font-size="11.5" font-weight="600">Frame ${i}: Page ${esc(pg)}${esc(refTxt)}</text>`;
      });
      s += `<text x="352" y="362" fill="#4ade80" font-size="13" font-weight="700">Hits: ${hw.hits ?? 0}   |   Misses (Swap): ${hw.misses ?? 0}</text>`;

      s += animatedBus(660, 194, 728, 194, "Evict/Swap", (hw.misses || 0) > 0, "#f59e0b", "hw-arrow-warn");
      s += box(728, 46, 212, 338, "Swap Disk", "#1c1917", "#f59e0b");
      s += `<circle cx="834" cy="202" r="56" fill="#292524" stroke="#f59e0b" stroke-width="2"/>
        <text x="834" y="206" text-anchor="middle" fill="#fde68a" font-size="12" font-weight="700">Backing Store</text>`;
      return wrapSvg(nar, s);
    }

    if (hw.type === "vm_seg") {
      s += box(20, 46, 245, 338, "Virtual Address & Seg Bit", "#0f172a", "#3b82f6");
      s += `<rect x="38" y="108" width="209" height="54" rx="8" fill="#1e3a8a" stroke="#60a5fa"/>
        <text x="142" y="138" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">VA: ${esc(hw.vaddr ?? "-")}</text>
        <rect x="38" y="182" width="209" height="60" rx="8" fill="#1e293b" stroke="#38bdf8"/>
        <text x="142" y="208" text-anchor="middle" fill="#93c5fd" font-size="12" font-weight="700">Active Segment: ${esc(hw.seg ?? "-")}</text>
        <text x="142" y="228" text-anchor="middle" fill="#cbd5e1" font-size="10.5">${hw.seg === 0 ? "Grows Forward (+)" : hw.seg === 1 ? "Stack Grows Backward (−)" : "Addr Space: " + esc(hw.asize)}</text>`;

      s += animatedBus(265, 200, 335, 200, "Seg Bounds", true, "#38bdf8");
      s += box(335, 46, 290, 338, "Segment Registers (MMU)", "#1e1b4b", "#8b5cf6");
      s += `<rect x="353" y="96" width="254" height="72" rx="8" fill="${hw.seg === 0 ? "#312e81" : "#1e293b"}" stroke="${hw.seg === 0 ? "#38bdf8" : "#64748b"}" stroke-width="2"/>
        <text x="480" y="122" text-anchor="middle" fill="#e0e7ff" font-size="12" font-weight="700">Seg 0 (Code/Heap ↑)</text>
        <text x="480" y="146" text-anchor="middle" fill="#c4b5fd" font-size="11">Base=${esc(hw.base0)} | Limit=${esc(hw.len0)}</text>`;
      s += `<rect x="353" y="186" width="254" height="72" rx="8" fill="${hw.seg === 1 ? "#312e81" : "#1e293b"}" stroke="${hw.seg === 1 ? "#38bdf8" : "#64748b"}" stroke-width="2"/>
        <text x="480" y="212" text-anchor="middle" fill="#86efac" font-size="12" font-weight="700">Seg 1 (Stack ↓)</text>
        <text x="480" y="236" text-anchor="middle" fill="#bbf7d0" font-size="11">Base=${esc(hw.base1)} (nbase=${esc(hw.nbase1)}) | Len=${esc(hw.len1)}</text>`;

      s += animatedBus(625, 200, 695, 200, "Relocate", true, "#22c55e", "hw-arrow-ok");
      s += box(695, 46, 245, 338, "Physical RAM", "#064e3b", "#22c55e");
      s += `<rect x="713" y="140" width="209" height="72" rx="8" fill="#047857" stroke="#34d399"/>
        <text x="817" y="172" text-anchor="middle" fill="#fff" font-size="15" font-weight="700">PA: ${esc(hw.paddr ?? "-")}</text>
        <text x="817" y="196" text-anchor="middle" fill="#a7f3d0" font-size="11">Phys Size: ${esc(hw.psize)}</text>`;
      return wrapSvg(nar, s);
    }

    // 2-Level Page Walk, Linear Paging, or Base+Bounds Relocation
    s += box(20, 46, 245, 338, "Virtual Address Decoder", "#0f172a", "#3b82f6");
    s += `<rect x="38" y="98" width="209" height="52" rx="8" fill="#1e3a8a" stroke="#60a5fa"/>
      <text x="142" y="129" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">VA: ${esc(hw.vaddr ?? hw.va ?? "-")}</text>`;
    if (hw.vpn !== undefined && hw.vpn !== null) {
      s += `<text x="44" y="182" fill="#93c5fd" font-size="12">VPN: ${esc(hw.vpn)} | Offset: ${esc(hw.offset)}</text>`;
    }
    if (hw.pde_bits !== undefined && hw.pde_bits !== null) {
      s += `<rect x="38" y="172" width="209" height="72" rx="7" fill="#1e293b" stroke="#38bdf8"/>
        <text x="50" y="196" fill="#93c5fd" font-size="11.5">PDE Index: ${esc(hw.pde_bits)}</text>
        <text x="50" y="216" fill="#86efac" font-size="11.5">PTE Index: ${esc(hw.pte_bits)}</text>
        <text x="50" y="236" fill="#fde68a" font-size="11.5">Byte Offset: ${esc(hw.offset)}</text>`;
    }

    s += animatedBus(265, 200, 335, 200, "MMU Walk", true, "#38bdf8");
    s += box(335, 46, 290, 338, "MMU Hardware Translation", "#1e1b4b", "#8b5cf6");
    s += `<rect x="353" y="98" width="254" height="58" rx="8" fill="#312e81" stroke="#a78bfa"/>
      <text x="480" y="122" text-anchor="middle" fill="#e0e7ff" font-size="11.5" font-weight="700">${hw.base !== undefined ? `Check VA < Limit (${esc(hw.limit)})` : hw.type === "vm_paging" ? `Page Table Size: ${esc((hw.page_table || []).length)}` : `PDBR[PID ${esc(hw.pid ?? 0)}] = Page ${esc(hw.pdbr ?? 0)}`}</text>
      <text x="480" y="142" text-anchor="middle" fill="#c4b5fd" font-size="11">${hw.base !== undefined ? (hw.valid ? "PASS" : "CHECK") : hw.type === "vm_paging" ? `Lookup pt[${esc(hw.vpn ?? "-")}]` : `PDE Addr: ${esc(hw.pde_addr ?? "-")} → PT ${esc(hw.pt_ptr ?? "-")}`}</text>`;
    s += `<rect x="353" y="176" width="254" height="58" rx="8" fill="#312e81" stroke="#86efac"/>
      <text x="480" y="200" text-anchor="middle" fill="#86efac" font-size="11.5" font-weight="700">${hw.base !== undefined ? `+ Base (${esc(hw.base)})` : hw.type === "vm_paging" ? `PFN: ${esc(hw.pfn ?? "-")}` : `PTE Addr: ${esc(hw.pte_addr ?? "-")}`}</text>
      <text x="480" y="220" text-anchor="middle" fill="#bbf7d0" font-size="11">${hw.base !== undefined ? "Linear Relocate" : hw.type === "vm_paging" ? "(PFN << pagebits) | Offset" : `Valid: ${esc(hw.valid ?? "-")} | Data PFN: ${esc(hw.pfn ?? "-")}`}</text>`;

    s += animatedBus(625, 200, 695, 200, "Physical Bus", true, "#22c55e", "hw-arrow-ok");
    s += box(695, 46, 245, 338, "Physical RAM", "#064e3b", "#22c55e");
    s += `<rect x="713" y="136" width="209" height="72" rx="8" fill="#047857" stroke="#34d399"/>
      <text x="817" y="168" text-anchor="middle" fill="#fff" font-size="15" font-weight="700">PA: ${esc(hw.paddr ?? hw.pa ?? "-")}</text>
      <text x="817" y="192" text-anchor="middle" fill="#a7f3d0" font-size="11">Used Pages: ${esc(hw.used_pages ?? hw.psize ?? "-")}</text>`;
    return wrapSvg(nar, s);
  }

  // 7. Concurrency / Locks / C Labs / x86 Threads
  function renderConcurrency(hw, nar) {
    const threads = hw.threads || [];
    const locks = hw.locks || {};
    const regs = hw.regs || {};
    const hazard = hw.hazard || "";
    let s = "";
    if (hazard) {
      s += `<rect x="20" y="44" width="920" height="32" rx="8" fill="#7f1d1d" stroke="#ef4444" stroke-width="2"/>
        <text x="480" y="65" text-anchor="middle" fill="#fecaca" font-size="12.5" font-weight="700">⚠ ${esc(hazard)}</text>`;
    }
    const topY = hazard ? 84 : 46;
    const hBox = 384 - topY;
    s += box(20, topY, 495, hBox, `Thread Execution Pipelines (${threads.length})`, "#0f172a", "#3b82f6");
    threads.slice(0, 4).forEach((t, i) => {
      const ty = topY + 36 + i * 62;
      const isBad = String(t.state).includes("DEAD") || String(t.state).includes("FAIL");
      const isAct = hw.curr_tid !== undefined && hw.curr_tid === t.tid;
      s += `<rect x="36" y="${ty}" width="463" height="52" rx="8" fill="#1e293b" stroke="${isBad ? "#ef4444" : isAct ? "#22c55e" : "#38bdf8"}" stroke-width="${isAct ? 2.4 : 1.6}"/>
        <text x="50" y="${ty + 20}" fill="#f8fafc" font-size="12" font-weight="700">Thread ${esc(t.tid)} — ${esc(t.state || (isAct ? "RUNNING" : "READY"))}</text>
        <text x="50" y="${ty + 38}" fill="#93c5fd" font-size="10.5">${esc(t.op || ("PC=" + t.pc + " Regs: " + clip(JSON.stringify(t.regs || {}), 44)))}</text>`;
    });

    s += animatedBus(515, topY + 135, 575, topY + 135, "Atomic Bus", true, hazard ? "#f59e0b" : "#38bdf8");
    s += box(575, topY, 365, hBox, "Locks, Registers & Shared Memory", "#090e1a", "#f59e0b");
    let rowY = topY + 42;
    Object.entries(locks).forEach(([k, v]) => {
      s += `<rect x="591" y="${rowY}" width="333" height="28" rx="6" fill="#312e81" stroke="#a78bfa"/>
        <text x="603" y="${rowY + 18}" fill="#ede9fe" font-size="11.5">🔒 ${esc(k)}: ${esc(v)}</text>`;
      rowY += 34;
    });
    if (Object.keys(regs).length) {
      s += `<text x="593" y="${rowY + 14}" fill="#93c5fd" font-size="10.5" font-family="Consolas, monospace">CPU Regs: ${esc(clip(JSON.stringify(regs), 42))}</text>`;
      rowY += 24;
    }
    const mem = hw.shared || hw.memory || {};
    Object.entries(mem).slice(0, 6).forEach(([k, v]) => {
      s += `<text x="593" y="${rowY + 14}" fill="#fde68a" font-size="11" font-family="Consolas, monospace">${esc(k)} = ${esc(JSON.stringify(v))}</text>`;
      rowY += 22;
    });
    return wrapSvg(nar, s);
  }

  // 8. File Systems & Integrity (VSFS, FFS 2D Groups, FSCK, LFS Log, Checksum)
  function renderFileSystem(hw, nar) {
    let s = "";
    if (hw.type === "fs_checksum") {
      s += box(20, 46, 300, 338, "Data Block Bytes", "#0f172a", "#3b82f6");
      (hw.values || []).slice(0, 12).forEach((v, i) => {
        s += `<rect x="${40 + (i % 4) * 64}" y="${96 + Math.floor(i / 4) * 58}" width="54" height="44" rx="6" fill="#1e3a8a" stroke="#60a5fa"/>
          <text x="${67 + (i % 4) * 64}" y="${123 + Math.floor(i / 4) * 58}" text-anchor="middle" fill="#fff" font-size="12.5">${esc(v)}</text>`;
      });
      s += animatedBus(320, 214, 390, 214, "Bitwise Scan", true, "#22c55e", "hw-arrow-ok");
      s += box(390, 46, 550, 338, "Data Integrity Checksum ALU", "#064e3b", "#22c55e");
      s += `<text x="420" y="136" fill="#ecfdf5" font-size="15" font-weight="700">Addition Checksum: ${esc(hw.add)}</text>
        <text x="420" y="182" fill="#93c5fd" font-size="15" font-weight="700">XOR Parity Checksum: ${esc(hw.xor)}</text>
        <text x="420" y="228" fill="#fde68a" font-size="15" font-weight="700">Fletcher Order-Aware: (${esc(hw.fletcher_a)}, ${esc(hw.fletcher_b)})</text>
        <text x="420" y="280" fill="#a7f3d0" font-size="12">Current Byte: ${esc(hw.curr_val ?? "-")}</text>`;
      return wrapSvg(nar, s);
    }

    if (hw.type === "fs_lfs") {
      const disk = hw.disk || [];
      s += box(20, 46, 920, 216, `LFS Sequential Log (${hw.disk_len ?? disk.length} Blocks) | CR: ${esc(JSON.stringify(hw.cr || []))}`, "#0f172a", "#8b5cf6");
      disk.slice(0, 18).forEach((blk, idx) => {
        const bx = 38 + (idx % 6) * 148;
        const by = 84 + Math.floor(idx / 6) * 56;
        const live = typeof blk === "object" ? blk.live !== false : true;
        const btype = typeof blk === "object" ? blk.btype : String(blk);
        s += `<rect x="${bx}" y="${by}" width="138" height="46" rx="6" fill="${live ? "#065f46" : "#7f1d1d"}" stroke="${live ? "#34d399" : "#ef4444"}"/>
          <text x="${bx + 8}" y="${by + 18}" fill="#fff" font-size="10.5" font-weight="700">@${idx} ${esc(clip(btype, 13))}</text>
          <text x="${bx + 8}" y="${by + 36}" fill="#cbd5e1" font-size="10">${live ? "LIVE" : "DEAD / STALE"}</text>`;
      });
      s += box(20, 272, 920, 112, "Inode Map (inum → Disk Log Address)", "#090e1a", "#38bdf8");
      Object.entries(hw.inode_map || {}).slice(0, 10).forEach(([inum, addr], i) => {
        const ix = 38 + (i % 5) * 176;
        const iy = 304 + Math.floor(i / 5) * 34;
        s += `<rect x="${ix}" y="${iy}" width="164" height="26" rx="5" fill="#1e293b" stroke="#60a5fa"/>
          <text x="${ix + 82}" y="${iy + 17}" text-anchor="middle" fill="#e0f2fe" font-size="11">Inode ${esc(inum)} → @${esc(addr)}</text>`;
      });
      return wrapSvg(nar, s);
    }

    if (hw.type === "fs_ffs" && Array.isArray(hw.groups)) {
      s += box(20, 46, 920, 338, `FFS Cylinder Groups (${hw.num_groups ?? hw.groups.length} Groups | Free Inodes: ${hw.total_inodes_free ?? 0} | Free Data: ${hw.total_data_free ?? 0})`, "#0f172a", "#0284c7");
      hw.groups.slice(0, 5).forEach((g, gi) => {
        const gy = 84 + gi * 56;
        s += `<rect x="34" y="${gy}" width="892" height="46" rx="7" fill="#1e293b" stroke="#334155"/>
          <text x="46" y="${gy + 28}" fill="#93c5fd" font-size="11.5" font-weight="700">Group ${g.group}</text>
          <text x="118" y="${gy + 20}" fill="#60a5fa" font-size="10">Inodes</text>`;
        (g.ibitmap || []).slice(0, 12).forEach((b, bi) => {
          s += `<rect x="${160 + bi * 22}" y="${gy + 10}" width="18" height="24" rx="3" fill="${b ? "#2563eb" : "#0f172a"}" stroke="#475569"/>`;
        });
        s += `<text x="456" y="${gy + 20}" fill="#86efac" font-size="10">Data</text>`;
        (g.dbitmap || []).slice(0, 16).forEach((b, bi) => {
          s += `<rect x="${492 + bi * 25}" y="${gy + 10}" width="20" height="24" rx="3" fill="${b ? "#16a34a" : "#0f172a"}" stroke="#475569"/>`;
        });
      });
      return wrapSvg(nar, s);
    }

    const ib = hw.ibitmap || [];
    const db = hw.dbitmap || [];
    s += box(20, 46, 920, 174, `On-Disk Bitmaps & Allocation Tables (${esc(hw.type)})`, "#0f172a", "#0284c7");
    s += `<text x="40" y="88" fill="#93c5fd" font-size="11.5" font-weight="700">Inode Bitmap (1 = Allocated):</text>`;
    ib.slice(0, 24).forEach((b, i) => {
      s += `<rect x="${40 + i * 34}" y="98" width="28" height="24" rx="4" fill="${b ? "#2563eb" : "#1e293b"}" stroke="#475569"/>
        <text x="${54 + i * 34}" y="114" text-anchor="middle" fill="#fff" font-size="11">${esc(b)}</text>`;
    });
    s += `<text x="40" y="150" fill="#86efac" font-size="11.5" font-weight="700">Data Block Bitmap (1 = Allocated):</text>`;
    db.slice(0, 24).forEach((b, i) => {
      s += `<rect x="${40 + i * 34}" y="160" width="28" height="24" rx="4" fill="${b ? "#16a34a" : "#1e293b"}" stroke="#475569"/>
        <text x="${54 + i * 34}" y="176" text-anchor="middle" fill="#fff" font-size="11">${esc(b)}</text>`;
    });

    s += box(20, 232, 920, 152, "Live Inodes, Files & Directories", "#090e1a", "#8b5cf6");
    const items = (hw.inodes && hw.inodes.length ? hw.inodes : hw.files || []).slice(0, 8);
    items.forEach((it, idx) => {
      const bx = 40 + (idx % 4) * 220;
      const by = 266 + Math.floor(idx / 4) * 52;
      const label = typeof it === "object" && it.inum !== undefined ? `Inode ${it.inum} (${it.ftype}) blk:${it.addr}` : clip(JSON.stringify(it), 28);
      s += `<rect x="${bx}" y="${by}" width="206" height="42" rx="6" fill="#1e293b" stroke="#818cf8"/>
        <text x="${bx + 10}" y="${by + 25}" fill="#e2e8f0" font-size="11">${esc(label)}</text>`;
    });
    return wrapSvg(nar, s);
  }

  // 9. Distributed AFS / NFS
  function renderDistributed(hw, nar) {
    let s = "";
    if (hw.type === "dist_nfs") {
      s += box(20, 46, 285, 338, `NFS Client Hosts (${(hw.hosts || []).length})`, "#0f172a", "#22c55e");
      (hw.hosts || []).slice(0, 6).forEach((h, i) => {
        const active = h === hw.last_host;
        s += `<rect x="38" y="${84 + i * 44}" width="248" height="35" rx="6" fill="${active ? "#065f46" : "#1e293b"}" stroke="${active ? "#34d399" : "#475569"}"/>
          <text x="52" y="${106 + i * 44}" fill="#ecfdf5" font-size="11.5">Host ${esc(h)} ${active ? "← SENDING" : ""}</text>`;
      });
      s += animatedBus(305, 208, 480, 208, `${esc(hw.last_op)} (${esc(hw.last_rw)})`, true, "#38bdf8");
      s += box(480, 46, 460, 338, `NFS Server (${hw.packet_index || 0}/${hw.total_packets || 0} RPCs)`, "#090e1a", "#3b82f6");
      s += `<text x="502" y="96" fill="#93c5fd" font-size="12" font-weight="700">RPC Operation Counts:</text>`;
      Object.entries(hw.op_counts || {}).slice(0, 7).forEach(([op, cnt], i) => {
        s += `<text x="502" y="${124 + i * 28}" fill="#e2e8f0" font-size="12">${esc(op)}: ${cnt} calls</text>`;
      });
      return wrapSvg(nar, s);
    }

    const clients = hw.clients || [];
    s += box(20, 46, 330, 338, `AFS Client Workstations (${clients.length})`, "#0f172a", "#22c55e");
    clients.slice(0, 3).forEach((c, i) => {
      s += `<rect x="36" y="${82 + i * 94}" width="298" height="82" rx="8" fill="#1e293b" stroke="#34d399"/>
        <text x="48" y="${104 + i * 94}" fill="#ecfdf5" font-size="12" font-weight="700">Client ${esc(c.name)} (Reads:${c.reads} Writes:${c.writes})</text>
        <text x="48" y="${128 + i * 94}" fill="#94a3b8" font-size="10.5">Cache: ${esc(clip(JSON.stringify(c.cache), 38))}</text>`;
    });
    s += animatedBus(350, 165, 545, 165, "RPC GET / PUT", true, "#38bdf8");
    s += animatedBus(545, 255, 350, 255, "Callback Invalidate", (hw.server_puts || 0) > 0, "#f59e0b", "hw-arrow-warn");
    s += box(545, 46, 395, 338, "Central AFS File Server", "#090e1a", "#3b82f6");
    s += `<text x="566" y="92" fill="#93c5fd" font-size="12" font-weight="700">Server GETs: ${hw.server_gets || 0} | PUTs: ${hw.server_puts || 0}</text>`;
    Object.entries(hw.server_files || {}).slice(0, 8).forEach(([fn, val], i) => {
      s += `<text x="566" y="${122 + i * 28}" fill="#e2e8f0" font-size="12">${esc(fn)} → ${esc(JSON.stringify(val))}</text>`;
    });
    return wrapSvg(nar, s);
  }

  // 10. Fork Tree / MLFQ / Multi-CPU
  function renderCpuExtended(hw, nar) {
    if (hw.type === "cpu_sched") return renderCpuSched(hw, nar);

    if (hw.type === "cpu_fork") {
      const procs = hw.procs || [];
      let s = box(20, 46, 920, 338, `Process Family Hierarchy (${procs.length} Processes${hw.is_generator ? " • C Code Generator" : ""})`, "#0f172a", "#3b82f6");
      procs.slice(0, 12).forEach((p, idx) => {
        const px = 46 + (idx % 4) * 222;
        const py = 92 + Math.floor(idx / 4) * 92;
        s += `<rect x="${px}" y="${py}" width="194" height="68" rx="9" fill="${p.exited ? "#334155" : "#1e3a8a"}" stroke="${p.exited ? "#f59e0b" : "#60a5fa"}" stroke-width="2"/>
          <text x="${px + 97}" y="${py + 26}" text-anchor="middle" fill="#fff" font-size="13.5" font-weight="700">PID "${esc(p.name)}"${p.exited ? " [EXIT]" : ""}</text>
          <text x="${px + 97}" y="${py + 48}" text-anchor="middle" fill="#bfdbfe" font-size="11">Parent: ${esc(p.parent || "ROOT")} | Kids: ${(p.children || []).length}</text>`;
      });
      return wrapSvg(nar, s);
    }

    if (hw.type === "cpu_mlfq") {
      const queues = hw.queues || {};
      let s = box(20, 46, 920, 338, `MLFQ Priority Lanes (Clock Tick: ${hw.curr_time || 0} | Active: Job ${esc(hw.curr_job ?? "-")})`, "#0f172a", "#8b5cf6");
      Object.entries(queues).slice(0, 4).forEach(([qName, items], idx) => {
        const qy = 84 + idx * 72;
        s += `<rect x="40" y="${qy}" width="880" height="58" rx="8" fill="#1e293b" stroke="#6366f1"/>
          <text x="58" y="${qy + 34}" fill="#c4b5fd" font-size="12.5" font-weight="700">${esc(qName)} ${idx === 0 ? "(Top Priority)" : ""}</text>`;
        (items || []).slice(0, 8).forEach((jobId, jIdx) => {
          s += `<rect x="${240 + jIdx * 78}" y="${qy + 11}" width="66" height="36" rx="6" fill="#0284c7" stroke="#7dd3fc"/>
            <text x="${273 + jIdx * 78}" y="${qy + 34}" text-anchor="middle" fill="#fff" font-size="11.5" font-weight="700">Job ${esc(jobId)}</text>`;
        });
      });
      return wrapSvg(nar, s);
    }

    const cpus = hw.cpus || [];
    let s = box(20, 46, 920, 338, `Multi-Core CPUs & Private L1/L2 Caches (${cpus.length} Cores)`, "#0f172a", "#0284c7");
    cpus.slice(0, 4).forEach((c, idx) => {
      const cx = 44 + idx * 222;
      s += `<rect x="${cx}" y="86" width="202" height="278" rx="10" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
        <text x="${cx + 101}" y="114" text-anchor="middle" fill="#f8fafc" font-size="13.5" font-weight="700">CPU Core ${c.cpu_id}</text>
        <rect x="${cx + 16}" y="130" width="170" height="54" rx="7" fill="#0369a1"/>
        <text x="${cx + 101}" y="162" text-anchor="middle" fill="#fff" font-size="12">Running: ${esc(c.running || "IDLE")}</text>
        <rect x="${cx + 16}" y="200" width="170" height="148" rx="7" fill="#090e1a" stroke="#22c55e"/>
        <text x="${cx + 101}" y="226" text-anchor="middle" fill="#86efac" font-size="11.5" font-weight="700">L1/L2 Cache Affinity</text>
        <text x="${cx + 26}" y="254" fill="#cbd5e1" font-size="10.5">${esc(clip(JSON.stringify(c.cache_contents), 24))}</text>`;
    });
    return wrapSvg(nar, s);
  }

  const RENDERERS = {
    cpu_process: renderCpuProcess,
    cpu_fork: renderCpuExtended,
    cpu_sched: renderCpuSched,
    cpu_mlfq: renderCpuExtended,
    cpu_multi: renderCpuExtended,
    vm_reloc: renderVm,
    vm_seg: renderVm,
    vm_malloc: renderVm,
    vm_paging: renderVm,
    vm_multilevel: renderVm,
    vm_policy: renderVm,
    x86_threads: renderConcurrency,
    c_concurrency: renderConcurrency,
    hdd_disk: renderHddDisk,
    raid_array: renderRaidArray,
    ssd_ftl: renderSsdFtl,
    fs_vsfs: renderFileSystem,
    fs_ffs: renderFileSystem,
    fs_fsck: renderFileSystem,
    fs_lfs: renderFileSystem,
    fs_checksum: renderFileSystem,
    dist_afs: renderDistributed,
    dist_nfs: renderDistributed,
  };

  window.renderPeripheralHardware = function (container, hwState, narration) {
    if (!hwState || !hwState.type) {
      container.innerHTML = '<p class="empty-note">Hardware diagram &amp; Stack/Heap Data Flow update automatically when execution begins.</p>';
      return;
    }
    const fn = RENDERERS[hwState.type] || renderCpuProcess;
    container.innerHTML = fn(hwState, narration || {});
  };
})();
