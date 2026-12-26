/* Detailed Real-World Peripheral & VectorMation Operational Stage Renderer
   Draws complete multi-stage operations, live Call + Memory Read/Write telemetry strip,
   animated bus packets, mechanical disk arms, NAND GC sweepers, MMU bit-slicers, and lock cycles. */

(function () {
  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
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

    const callTxt = calls.length ? calls[0] : "Top-Level Step";
    const memTxt = reads.length
      ? `READ ${reads[0].target} → ${reads[0].value}`
      : writes.length
      ? `WRITE ${writes[0].target} = ${writes[0].new}`
      : branch
      ? `IF ${branch}`
      : "No direct memory lookup on line";

    return `
      <rect x="20" y="10" width="290" height="28" rx="6" fill="#312e81" stroke="#818cf8" stroke-width="1.4"/>
      <text x="30" y="28" fill="#e0e7ff" font-size="11" font-weight="700">⚡ Call: ${esc(callTxt.slice(0, 34))}</text>
      <rect x="320" y="10" width="335" height="28" rx="6" fill="${reads.length ? "#064e3b" : writes.length ? "#78350f" : "#1e293b"}" stroke="${reads.length ? "#34d399" : writes.length ? "#fbbf24" : "#475569"}" stroke-width="1.4"/>
      <text x="330" y="28" fill="#f8fafc" font-size="11" font-weight="700">💾 ${esc(memTxt.slice(0, 42))}</text>
      <rect x="665" y="10" width="215" height="28" rx="6" fill="#0c4a6e" stroke="#38bdf8" stroke-width="1.4"/>
      <text x="675" y="28" fill="#bae6fd" font-size="11" font-weight="700">🔀 ${esc(trans.slice(0, 26))}</text>
    `;
  }

  function box(x, y, w, h, title, fill, stroke) {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="12" fill="${fill}" stroke="${stroke}" stroke-width="2"/>
      <text x="${x + 12}" y="${y + 22}" fill="#e2e8f0" font-size="12.5" font-weight="700" font-family="Segoe UI, sans-serif">${esc(title)}</text>`;
  }

  function animatedBus(x1, y1, x2, y2, label, active, color = "#38bdf8", marker = "hw-arrow") {
    const stroke = active ? color : "#475569";
    const mx = (x1 + x2) / 2;
    const my = (y1 + y2) / 2 - 8;
    let out = `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${active ? 3 : 1.8}" ${active ? 'stroke-dasharray="6 4"' : ""} marker-end="url(#${marker})"/>`;
    if (active) {
      out += `<circle r="4.5" fill="${color}" stroke="#fff" stroke-width="1.2">
        <animateMotion dur="1.0s" repeatCount="indefinite" path="M ${x1} ${y1} L ${x2} ${y2}"/>
      </circle>`;
    }
    if (label) {
      out += `<text x="${mx}" y="${my}" text-anchor="middle" fill="${active ? "#bae6fd" : "#64748b"}" font-size="10.5" font-weight="600">${esc(label)}</text>`;
    }
    return out;
  }

  // 1. CPU & Processes
  function renderCpuProcess(hw, nar) {
    const procs = hw.processes || [];
    const curr = hw.curr_proc;
    const running = procs.find((p) => p.pid === curr || p.state === "RUNNING");
    const ready = procs.filter((p) => p.state === "READY");
    const waiting = procs.filter((p) => p.state === "WAITING");
    const done = procs.filter((p) => p.state === "DONE");

    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    s += box(20, 48, 240, 210, `RAM: Ready Queue (${ready.length})`, "#0f172a", "#3b82f6");
    ready.slice(0, 4).forEach((p, i) => {
      s += `<rect x="34" y="${82 + i * 40}" width="212" height="32" rx="6" fill="#1e3a8a" stroke="#60a5fa"/>
        <text x="44" y="${102 + i * 40}" fill="#e0f2fe" font-size="11.5">PCB ${p.pid}: ${esc(p.next_op)} (${p.pc}/${p.total})</text>`;
    });

    s += box(316, 48, 268, 210, "Physical CPU Core (Fetch → Execute)", running ? "#0c4a6e" : "#0f172a", running ? "#38bdf8" : "#475569");
    if (running) {
      const pct = Math.max(10, Math.round((running.pc / Math.max(1, running.total)) * 196));
      s += `<rect x="334" y="82" width="232" height="100" rx="10" fill="#0284c7" stroke="#bae6fd" stroke-width="2"/>
        <text x="450" y="108" text-anchor="middle" fill="#fff" font-size="15" font-weight="700">PID ${running.pid} EXECUTING</text>
        <text x="450" y="130" text-anchor="middle" fill="#e0f2fe" font-size="12">Op: ${esc(running.next_op)} | PC: ${running.pc}/${running.total}</text>
        <rect x="352" y="146" width="196" height="16" rx="4" fill="#0c4a6e"/>
        <rect x="352" y="146" width="${pct}" height="16" rx="4" fill="#38bdf8"/>
        <rect x="334" y="192" width="232" height="52" rx="7" fill="#0f172a" stroke="#38bdf8"/>
        <text x="450" y="214" text-anchor="middle" fill="#7dd3fc" font-size="11" font-weight="700">Switch Policy: ${esc(hw.switch_policy || "SWITCH_ON_IO")}</text>
        <text x="450" y="232" text-anchor="middle" fill="#94a3b8" font-size="10.5">IRQ Overhead: ${hw.interrupt_overhead || 0} ticks</text>`;
    } else {
      s += `<text x="450" y="156" text-anchor="middle" fill="#94a3b8" font-size="13">CPU IDLE (Awaiting Interrupt)</text>`;
    }

    s += box(640, 48, 240, 210, `Disk / I/O Controller (${waiting.length})`, "#1c1917", "#f59e0b");
    waiting.slice(0, 4).forEach((p, i) => {
      s += `<rect x="654" y="${82 + i * 40}" width="212" height="32" rx="6" fill="#78350f" stroke="#fbbf24"/>
        <text x="664" y="${102 + i * 40}" fill="#fef3c7" font-size="11.5">PID ${p.pid} DMA/Disk I/O Active</text>`;
    });

    s += animatedBus(260, 128, 316, 128, "Dispatch", Boolean(running), "#38bdf8", "hw-arrow");
    s += animatedBus(584, 128, 640, 128, "I/O Trap", waiting.length > 0, "#f59e0b", "hw-arrow-warn");
    s += animatedBus(640, 210, 260, 210, "IRQ Complete → Wake Ready", waiting.length > 0, "#22c55e", "hw-arrow-ok");

    s += box(20, 276, 860, 154, `Process Control Blocks & Lifecycle (Completed: ${done.length})`, "#0f172a", "#334155");
    procs.slice(0, 6).forEach((p, idx) => {
      const x = 36 + (idx % 3) * 280;
      const y = 310 + Math.floor(idx / 3) * 54;
      const badgeColor = p.state === "RUNNING" ? "#0284c7" : p.state === "WAITING" ? "#d97706" : p.state === "DONE" ? "#16a34a" : "#475569";
      s += `<rect x="${x}" y="${y}" width="264" height="44" rx="7" fill="#1e293b" stroke="${badgeColor}" stroke-width="1.8"/>
        <text x="${x + 10}" y="${y + 18}" fill="#f8fafc" font-size="12" font-weight="600">App ${p.pid}: ${esc(p.state)}</text>
        <text x="${x + 10}" y="${y + 35}" fill="#94a3b8" font-size="11">Step ${p.pc}/${p.total} | Next: ${esc(p.next_op)}</text>`;
    });
    return s + "</svg>";
  }

  // 2. Hard Disk Drive
  function renderHddDisk(hw, nar) {
    const cx = 640;
    const cy = 232;
    const angleDeg = hw.angle || 0;
    const rad = (angleDeg * Math.PI) / 180;
    const track = Math.min(3, Math.max(0, hw.arm_track || 0));
    const armRadius = 132 - track * 24;
    const headX = cx - armRadius;
    const spinX = cx + Math.cos(rad) * 124;
    const spinY = cy + Math.sin(rad) * 124;
    const stateNames = ["IDLE", "SEEKING TRACK", "ROTATING SECTOR", "TRANSFERRING BYTES", "DONE"];
    const stateColors = ["#64748b", "#f59e0b", "#38bdf8", "#22c55e", "#a855f7"];
    const st = hw.state || 0;

    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    s += box(20, 48, 344, 380, `Disk Scheduler (${esc(hw.policy || "FIFO")})`, "#0f172a", "#3b82f6");
    s += `<rect x="36" y="84" width="312" height="44" rx="8" fill="#1e293b" stroke="${stateColors[st]}" stroke-width="2"/>
      <text x="50" y="111" fill="#f8fafc" font-size="13" font-weight="700">${stateNames[st] || "ACTIVE"} • Target Blk ${hw.current_block ?? "-"}</text>`;

    // 3-Stage Pipeline Badges
    s += `<rect x="36" y="140" width="96" height="28" rx="6" fill="${st === 1 ? "#78350f" : "#1e293b"}" stroke="#f59e0b"/><text x="84" y="158" text-anchor="middle" fill="#fde68a" font-size="11">1. SEEK</text>`;
    s += `<rect x="144" y="140" width="96" height="28" rx="6" fill="${st === 2 ? "#0c4a6e" : "#1e293b"}" stroke="#38bdf8"/><text x="192" y="158" text-anchor="middle" fill="#bae6fd" font-size="11">2. ROTATE</text>`;
    s += `<rect x="252" y="140" width="96" height="28" rx="6" fill="${st === 3 ? "#064e3b" : "#1e293b"}" stroke="#22c55e"/><text x="300" y="158" text-anchor="middle" fill="#bbf7d0" font-size="11">3. XFER</text>`;

    s += `<text x="36" y="194" fill="#93c5fd" font-size="12" font-weight="700">I/O Request Queue</text>`;
    (hw.queue || []).slice(0, 8).forEach((item, i) => {
      const bx = 36 + (i % 4) * 78;
      const by = 204 + Math.floor(i / 4) * 34;
      s += `<rect x="${bx}" y="${by}" width="70" height="26" rx="5" fill="#1e3a8a" stroke="#60a5fa"/>
        <text x="${bx + 35}" y="${by + 17}" text-anchor="middle" fill="#fff" font-size="11">Blk ${esc(Array.isArray(item) ? item[0] : item)}</text>`;
    });

    s += `<rect x="36" y="286" width="312" height="126" rx="8" fill="#090e1a" stroke="#334155"/>
      <text x="52" y="312" fill="#fbbf24" font-size="12">Seek Time: ${Math.round(hw.seek_total || 0)} ticks</text>
      <text x="52" y="338" fill="#38bdf8" font-size="12">Rotation Time: ${Math.round(hw.rot_total || 0)} ticks</text>
      <text x="52" y="364" fill="#4ade80" font-size="12">Transfer Time: ${Math.round(hw.xfer_total || 0)} ticks</text>
      <text x="52" y="392" fill="#cbd5e1" font-size="11">Total Clock: ${Math.round(hw.timer || 0)} ticks</text>`;

    s += animatedBus(364, cy, headX, cy, st === 3 ? "DMA Read" : "Seek/Wait", st > 0 && st < 4, stateColors[st]);

    s += box(392, 48, 488, 380, "Magnetic Platter, Concentric Tracks & Actuator Arm", "#090e1a", "#7c3aed");
    s += `<circle cx="${cx}" cy="${cy}" r="144" fill="url(#hwPlatter)" stroke="#475569" stroke-width="2.5"/>`;
    [132, 108, 84, 60].forEach((r, idx) => {
      const sel = idx === Math.round(track);
      s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${sel ? "#38bdf8" : "#334155"}" stroke-width="${sel ? 2.8 : 1.2}"/>`;
    });
    for (let k = 0; k < 12; k++) {
      const a = ((k * 30 + angleDeg) * Math.PI) / 180;
      const x1 = cx + Math.cos(a) * 48;
      const y1 = cy + Math.sin(a) * 48;
      const x2 = cx + Math.cos(a) * 138;
      const y2 = cy + Math.sin(a) * 138;
      s += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#1e293b" stroke-width="1.3"/>`;
    }
    s += `<circle cx="${cx}" cy="${cy}" r="22" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>`;
    s += `<line x1="${cx}" y1="${cy}" x2="${spinX.toFixed(1)}" y2="${spinY.toFixed(1)}" stroke="#818cf8" stroke-width="2.5"/>`;
    s += `<circle cx="${spinX.toFixed(1)}" cy="${spinY.toFixed(1)}" r="6" fill="#38bdf8"/>`;
    s += `<line x1="424" y1="360" x2="${headX.toFixed(1)}" y2="${cy}" stroke="#f59e0b" stroke-width="8" stroke-linecap="round"/>`;
    s += `<circle cx="424" cy="360" r="16" fill="#475569" stroke="#e2e8f0" stroke-width="2"/>`;
    s += `<rect x="${(headX - 9).toFixed(1)}" y="${cy - 9}" width="18" height="18" rx="4" fill="${stateColors[st]}" stroke="#fff" stroke-width="2"/>`;
    if (st === 3) {
      s += `<circle cx="${headX.toFixed(1)}" cy="${cy}" r="18" fill="none" stroke="#22c55e" stroke-width="2.5" stroke-dasharray="4 3">
        <animate attributeName="r" values="12;24;12" dur="0.9s" repeatCount="indefinite"/>
      </circle>`;
    }
    s += `<text x="640" y="408" text-anchor="middle" fill="#94a3b8" font-size="11.5">Angle: ${Math.round(angleDeg % 360)}° | Arm Track: ${track.toFixed(1)} | Target: ${Math.round(hw.arm_target || 0)}</text>`;
    return s + "</svg>";
  }

  // 3. SSD + FTL + NAND + Garbage Collector
  function renderSsdFtl(hw, nar) {
    const blocks = (hw.blocks && hw.blocks.length) ? hw.blocks : [0, 1, 2, 3].map((i) => ({ block_id: i, pages: [0, 0, 0, 0] }));
    const fmap = hw.forward_map || {};
    const gcActive = (hw.gc_count || 0) > 0;

    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    s += box(20, 48, 275, 380, `SSD Controller (${esc(hw.ssd_type || "log")} FTL)`, "#0f172a", "#22c55e");
    s += `<rect x="34" y="84" width="247" height="60" rx="8" fill="#064e3b" stroke="#34d399"/>
      <text x="46" y="104" fill="#ecfdf5" font-size="12" font-weight="700">Cursor: Blk ${hw.current_block ?? 0}, Pg ${hw.current_page ?? 0}</text>
      <text x="46" y="122" fill="${gcActive ? "#fde68a" : "#a7f3d0"}" font-size="11">GC Runs: ${hw.gc_count ?? 0} (Hi:${hw.gc_high ?? "-"} Lo:${hw.gc_low ?? "-"})</text>
      <text x="46" y="138" fill="#cbd5e1" font-size="10.5">Reads:${hw.reads_phys ?? 0} Prog:${hw.programs_phys ?? 0} Erase:${hw.erases_phys ?? 0}</text>`;

    s += `<text x="36" y="166" fill="#93c5fd" font-size="12" font-weight="700">FTL Map (Logical LBA → Physical Page)</text>`;
    Object.entries(fmap).slice(0, 10).forEach(([lpa, ppa], i) => {
      const isAct = String(hw.active_lba) === String(lpa);
      s += `<text x="38" y="${188 + i * 21}" fill="${isAct ? "#38bdf8" : "#cbd5e1"}" font-weight="${isAct ? "700" : "400"}" font-size="11" font-family="Consolas, monospace">LBA ${esc(lpa)} ──► Flash Page ${esc(ppa)}</text>`;
    });

    s += animatedBus(295, 170, 355, 170, "Out-of-Place Write", true, "#38bdf8", "hw-arrow");
    if (gcActive) {
      s += animatedBus(355, 280, 295, 280, "GC Copy & Erase", true, "#f59e0b", "hw-arrow-warn");
    }

    s += box(355, 48, 525, 380, "NAND Flash Blocks (Green=Valid, Red=Stale/Invalid, Gray=Erased)", "#090e1a", "#f59e0b");
    blocks.slice(0, 12).forEach((blk, bIdx) => {
      const bx = 372 + (bIdx % 4) * 124;
      const by = 84 + Math.floor(bIdx / 4) * 110;
      const isCur = bIdx === hw.current_block;
      s += `<rect x="${bx}" y="${by}" width="114" height="98" rx="8" fill="#1e293b" stroke="${isCur ? "#38bdf8" : "#475569"}" stroke-width="${isCur ? 2.4 : 1.3}"/>
        <text x="${bx + 8}" y="${by + 16}" fill="#e2e8f0" font-size="11" font-weight="700">Block ${blk.block_id}${isCur ? " ★" : ""}</text>`;
      (blk.pages || []).slice(0, 12).forEach((pState, pIdx) => {
        const px = bx + 8 + (pIdx % 4) * 25;
        const py = by + 24 + Math.floor(pIdx / 4) * 22;
        const stLower = String(pState).toLowerCase();
        const isVal = (stLower.includes("valid") && !stLower.includes("in")) || pState === 1;
        const isInv = stLower.includes("invalid") || pState === 2;
        const fill = isVal ? "#16a34a" : isInv ? "#dc2626" : "#334155";
        s += `<rect x="${px}" y="${py}" width="21" height="17" rx="3" fill="${fill}" stroke="#94a3b8" stroke-width="0.8"/>`;
        if (isInv) s += `<line x1="${px + 2}" y1="${py + 2}" x2="${px + 19}" y2="${py + 15}" stroke="#fecaca" stroke-width="1.2"/>`;
      });
    });
    return s + "</svg>";
  }

  // 4. RAID Array + XOR Parity ALU
  function renderRaidArray(hw, nar) {
    const disks = hw.disks || [];
    const level = hw.level ?? 0;
    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    s += box(20, 62, 248, 350, `RAID-${esc(level)} Controller`, "#0f172a", "#8b5cf6");
    s += `<circle cx="144" cy="206" r="56" fill="#312e81" stroke="#a78bfa" stroke-width="2.5"/>
      <text x="144" y="200" text-anchor="middle" fill="#fff" font-size="26" font-weight="700">${level >= 4 ? "⊕" : level === 1 ? "⇄" : "≡"}</text>
      <text x="144" y="226" text-anchor="middle" fill="#ddd6fe" font-size="11.5" font-weight="600">${level >= 4 ? "XOR Parity ALU" : level === 1 ? "Mirror Splitter" : "Stripe Engine"}</text>
      <text x="144" y="302" text-anchor="middle" fill="#cbd5e1" font-size="11.5">${level >= 4 ? "D0 ⊕ D1 ⊕ D2 = Parity" : "Chunk Size: " + esc(hw.chunk_size || 4096)}</text>`;

    s += animatedBus(268, 224, 328, 224, `${esc(hw.active_op || "Stripe")} I/O`, true, "#a78bfa");
    s += box(328, 48, 552, 380, `Physical Storage Rack (${disks.length || 4} Drives)`, "#090e1a", "#0284c7");
    (disks.length ? disks : [{ id: 0 }, { id: 1 }, { id: 2 }, { id: 3 }]).slice(0, 6).forEach((d, idx) => {
      const dx = 346 + (idx % 4) * 130;
      const dy = 86 + Math.floor(idx / 4) * 165;
      const isParity = Number(level) === 4 && idx === disks.length - 1;
      const isAct = hw.active_disk === d.id;
      s += `<rect x="${dx}" y="${dy}" width="118" height="152" rx="9" fill="#1e293b" stroke="${isAct ? "#22c55e" : isParity ? "#f59e0b" : "#38bdf8"}" stroke-width="${isAct ? 2.6 : 2}"/>
        <text x="${dx + 59}" y="${dy + 22}" text-anchor="middle" fill="#f8fafc" font-size="13" font-weight="700">Disk ${d.id}${isParity ? " [P]" : ""}</text>
        <circle cx="${dx + 59}" cy="${dy + 74}" r="29" fill="#0f172a" stroke="#64748b" stroke-width="2"/>
        <circle cx="${dx + 59}" cy="${dy + 74}" r="7" fill="${isParity ? "#f59e0b" : "#38bdf8"}"/>
        <text x="${dx + 59}" y="${dy + 122}" text-anchor="middle" fill="#cbd5e1" font-size="11">Head: ${esc(d.curr_addr ?? 0)}</text>
        <text x="${dx + 59}" y="${dy + 140}" text-anchor="middle" fill="#86efac" font-size="11">IOs: ${esc(d.count_io ?? 0)}</text>`;
    });
    return s + "</svg>";
  }

  // 5. Virtual Memory / MMU Hardware Gates / Malloc / Multi-Level Walk / Policy Swap
  function renderVm(hw, nar) {
    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    if (hw.type === "vm_malloc") {
      const free = hw.freelist || [];
      const alloc = hw.allocated || {};
      s += box(20, 48, 860, 180, `Heap Address Space Bar (Policy: ${esc(hw.policy)} | Coalesce: ${hw.coalesce ? "ON" : "OFF"})`, "#0f172a", "#3b82f6");
      const totalItems = free.length + Object.keys(alloc).length || 1;
      let cursorX = 38;
      const unitW = Math.max(30, Math.floor(820 / Math.min(14, totalItems)));
      Object.entries(alloc).slice(0, 7).forEach(([addr, sz]) => {
        s += `<rect x="${cursorX}" y="96" width="${unitW - 5}" height="86" rx="6" fill="#4f46e5" stroke="#a5b4fc" stroke-width="1.5"/>
          <text x="${cursorX + (unitW - 5) / 2}" y="132" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">USED</text>
          <text x="${cursorX + (unitW - 5) / 2}" y="152" text-anchor="middle" fill="#e0e7ff" font-size="10">${esc(addr)} (${esc(sz)}B)</text>`;
        cursorX += unitW;
      });
      free.slice(0, 7).forEach((f) => {
        if (cursorX + unitW > 860) return;
        s += `<rect x="${cursorX}" y="96" width="${unitW - 5}" height="86" rx="6" fill="#065f46" stroke="#34d399" stroke-width="1.5"/>
          <text x="${cursorX + (unitW - 5) / 2}" y="132" text-anchor="middle" fill="#ecfdf5" font-size="11" font-weight="700">FREE</text>
          <text x="${cursorX + (unitW - 5) / 2}" y="152" text-anchor="middle" fill="#a7f3d0" font-size="10">${esc(f.addr)} (${esc(f.size)}B)</text>`;
        cursorX += unitW;
      });
      s += box(20, 244, 860, 184, `Free-List Linked Chain (${free.length} Holes)`, "#090e1a", "#22c55e");
      free.slice(0, 6).forEach((f, idx) => {
        const fx = 38 + idx * 138;
        s += `<rect x="${fx}" y="296" width="114" height="68" rx="7" fill="#1e293b" stroke="#34d399"/>
          <text x="${fx + 57}" y="324" text-anchor="middle" fill="#ecfdf5" font-size="12" font-weight="700">Addr ${f.addr}</text>
          <text x="${fx + 57}" y="346" text-anchor="middle" fill="#86efac" font-size="11">${f.size} bytes</text>`;
        if (idx < Math.min(5, free.length - 1)) s += animatedBus(fx + 114, 330, fx + 138, 330, "", true, "#34d399", "hw-arrow-ok");
      });
      return s + "</svg>";
    }

    if (hw.type === "vm_policy") {
      const mem = hw.memory || [];
      s += box(20, 48, 225, 380, "CPU Memory Access", "#0f172a", "#38bdf8");
      s += `<rect x="42" y="156" width="180" height="94" rx="10" fill="#0369a1" stroke="#7dd3fc" stroke-width="2"/>
        <text x="132" y="196" text-anchor="middle" fill="#fff" font-size="16" font-weight="700">Page ${esc(hw.addr ?? "-")}</text>
        <text x="132" y="224" text-anchor="middle" fill="#bae6fd" font-size="12">Policy: ${esc(hw.policy)}</text>`;
      s += animatedBus(245, 202, 315, 202, "Lookup RAM", true, "#38bdf8");

      s += box(315, 48, 310, 380, `Physical RAM (${hw.cachesize || 3} Frames)`, "#090e1a", "#22c55e");
      mem.slice(0, 8).forEach((pg, i) => {
        s += `<rect x="338" y="${92 + i * 33}" width="264" height="26" rx="6" fill="#065f46" stroke="#34d399"/>
          <text x="470" y="${109 + i * 33}" text-anchor="middle" fill="#ecfdf5" font-size="12" font-weight="600">Frame ${i}: Virtual Page ${esc(pg)}</text>`;
      });
      s += `<text x="338" y="388" fill="#4ade80" font-size="13" font-weight="700">Hits: ${hw.hits ?? 0}   |   Misses (Swap): ${hw.misses ?? 0}</text>`;

      s += animatedBus(625, 202, 688, 202, "Evict/Swap", (hw.misses || 0) > 0, "#f59e0b", "hw-arrow-warn");
      s += box(688, 48, 192, 380, "Swap Disk", "#1c1917", "#f59e0b");
      s += `<circle cx="784" cy="212" r="56" fill="#292524" stroke="#f59e0b" stroke-width="2"/>
        <text x="784" y="216" text-anchor="middle" fill="#fde68a" font-size="12" font-weight="700">Backing Store</text>`;
      return s + "</svg>";
    }

    // 2-Level Page Walk or Base/Bounds MMU
    s += box(20, 48, 230, 380, "Virtual Address Decoder", "#0f172a", "#3b82f6");
    s += `<rect x="38" y="106" width="194" height="54" rx="8" fill="#1e3a8a" stroke="#60a5fa"/>
      <text x="135" y="138" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">VA: ${esc(hw.vaddr ?? hw.va ?? "-")}</text>`;
    if (hw.vpn !== undefined && hw.vpn !== null) {
      s += `<text x="42" y="192" fill="#93c5fd" font-size="12">VPN: ${esc(hw.vpn)} | Offset: ${esc(hw.offset)}</text>`;
    }
    if (hw.pde_bits !== undefined && hw.pde_bits !== null) {
      s += `<rect x="38" y="180" width="194" height="72" rx="7" fill="#1e293b" stroke="#38bdf8"/>
        <text x="50" y="204" fill="#93c5fd" font-size="11.5">PDE Index: ${esc(hw.pde_bits)}</text>
        <text x="50" y="224" fill="#86efac" font-size="11.5">PTE Index: ${esc(hw.pte_bits)}</text>
        <text x="50" y="244" fill="#fde68a" font-size="11.5">Byte Offset: ${esc(hw.offset)}</text>`;
    }

    s += animatedBus(250, 212, 316, 212, "MMU Walk", true, "#38bdf8");
    s += box(316, 48, 274, 380, "MMU Hardware Translation", "#1e1b4b", "#8b5cf6");
    s += `<rect x="334" y="106" width="238" height="58" rx="8" fill="#312e81" stroke="#a78bfa"/>
      <text x="453" y="130" text-anchor="middle" fill="#e0e7ff" font-size="11.5" font-weight="700">${hw.base !== undefined ? `Check VA < Limit (${esc(hw.limit)})` : `PDBR[PID ${esc(hw.pid ?? 0)}] = Page ${esc(hw.pdbr ?? 0)}`}</text>
      <text x="453" y="150" text-anchor="middle" fill="#c4b5fd" font-size="11">${hw.base !== undefined ? (hw.valid ? "PASS" : "CHECK") : `PDE Addr: ${esc(hw.pde_addr ?? "-")} → PT Page ${esc(hw.pt_ptr ?? "-")}`}</text>`;
    s += `<rect x="334" y="184" width="238" height="58" rx="8" fill="#312e81" stroke="#86efac"/>
      <text x="453" y="208" text-anchor="middle" fill="#86efac" font-size="11.5" font-weight="700">${hw.base !== undefined ? `+ Base (${esc(hw.base)})` : `PTE Addr: ${esc(hw.pte_addr ?? "-")}`}</text>
      <text x="453" y="228" text-anchor="middle" fill="#bbf7d0" font-size="11">${hw.base !== undefined ? "Linear Relocate" : `Valid: ${esc(hw.valid ?? "-")} | Data PFN: ${esc(hw.pfn ?? "-")}`}</text>`;

    s += animatedBus(590, 212, 650, 212, "Physical Bus", true, "#22c55e", "hw-arrow-ok");
    s += box(650, 48, 230, 380, "Physical RAM", "#064e3b", "#22c55e");
    s += `<rect x="668" y="140" width="194" height="72" rx="8" fill="#047857" stroke="#34d399"/>
      <text x="765" y="174" text-anchor="middle" fill="#fff" font-size="15" font-weight="700">PA: ${esc(hw.paddr ?? hw.pa ?? "-")}</text>
      <text x="765" y="198" text-anchor="middle" fill="#a7f3d0" font-size="11">Used Pages: ${esc(hw.used_pages ?? hw.psize ?? "-")}</text>`;
    return s + "</svg>";
  }

  // 6. Concurrency / Locks / C Labs
  function renderConcurrency(hw, nar) {
    const threads = hw.threads || [];
    const locks = hw.locks || {};
    const hazard = hw.hazard || "";
    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    if (hazard) {
      s += `<rect x="20" y="46" width="860" height="34" rx="8" fill="#7f1d1d" stroke="#ef4444" stroke-width="2"/>
        <text x="450" y="68" text-anchor="middle" fill="#fecaca" font-size="13" font-weight="700">⚠ ${esc(hazard)}</text>`;
    }
    const topY = hazard ? 90 : 48;
    const hBox = 430 - topY;
    s += box(20, topY, 470, hBox, `Thread Execution Pipelines (${threads.length})`, "#0f172a", "#3b82f6");
    threads.slice(0, 4).forEach((t, i) => {
      const ty = topY + 40 + i * 66;
      const isBad = String(t.state).includes("DEAD") || String(t.state).includes("FAIL");
      s += `<rect x="36" y="${ty}" width="438" height="54" rx="8" fill="#1e293b" stroke="${isBad ? "#ef4444" : "#38bdf8"}" stroke-width="1.8"/>
        <text x="50" y="${ty + 21}" fill="#f8fafc" font-size="12.5" font-weight="700">Thread ${esc(t.tid)} — ${esc(t.state || "ACTIVE")}</text>
        <text x="50" y="${ty + 41}" fill="#93c5fd" font-size="11">${esc(t.op || ("PC=" + t.pc + " Regs: " + JSON.stringify(t.regs || {})))}</text>`;
    });

    s += animatedBus(490, topY + 150, 548, topY + 150, "Atomic Bus", true, hazard ? "#f59e0b" : "#38bdf8");
    s += box(548, topY, 332, hBox, "Locks, Turnstiles & Shared RAM", "#090e1a", "#f59e0b");
    let rowY = topY + 46;
    Object.entries(locks).forEach(([k, v]) => {
      s += `<rect x="564" y="${rowY}" width="300" height="30" rx="6" fill="#312e81" stroke="#a78bfa"/>
        <text x="576" y="${rowY + 19}" fill="#ede9fe" font-size="12">🔒 ${esc(k)}: ${esc(v)}</text>`;
      rowY += 38;
    });
    const mem = hw.shared || hw.memory || {};
    Object.entries(mem).slice(0, 6).forEach(([k, v]) => {
      s += `<text x="568" y="${rowY + 16}" fill="#fde68a" font-size="11.5" font-family="Consolas, monospace">${esc(k)} = ${esc(JSON.stringify(v))}</text>`;
      rowY += 23;
    });
    return s + "</svg>";
  }

  // 7. File Systems & Integrity
  function renderFileSystem(hw, nar) {
    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    if (hw.type === "fs_checksum") {
      s += box(20, 68, 270, 340, "Data Block Bytes", "#0f172a", "#3b82f6");
      (hw.values || []).slice(0, 8).forEach((v, i) => {
        s += `<rect x="${40 + (i % 4) * 58}" y="${124 + Math.floor(i / 4) * 58}" width="50" height="42" rx="6" fill="#1e3a8a" stroke="#60a5fa"/>
          <text x="${65 + (i % 4) * 58}" y="${150 + Math.floor(i / 4) * 58}" text-anchor="middle" fill="#fff" font-size="12.5">${esc(v)}</text>`;
      });
      s += animatedBus(290, 224, 355, 224, "Bitwise Scan", true, "#22c55e", "hw-arrow-ok");
      s += box(355, 68, 525, 340, "Data Integrity Checksum ALU", "#064e3b", "#22c55e");
      s += `<text x="385" y="150" fill="#ecfdf5" font-size="15" font-weight="700">Addition Checksum: ${esc(hw.add)}</text>
        <text x="385" y="195" fill="#93c5fd" font-size="15" font-weight="700">XOR Parity Checksum: ${esc(hw.xor)}</text>
        <text x="385" y="240" fill="#fde68a" font-size="15" font-weight="700">Fletcher Order-Aware: (${esc(hw.fletcher_a)}, ${esc(hw.fletcher_b)})</text>`;
      return s + "</svg>";
    }

    const ib = hw.ibitmap || hw.inode_bitmap || [];
    const db = hw.dbitmap || hw.data_bitmap || [];
    s += box(20, 48, 860, 178, `On-Disk Bitmaps & Allocation Tables (${esc(hw.type)})`, "#0f172a", "#0284c7");
    s += `<text x="40" y="92" fill="#93c5fd" font-size="12" font-weight="700">Inode Bitmap (1 = Allocated):</text>`;
    ib.slice(0, 24).forEach((b, i) => {
      s += `<rect x="${40 + i * 32}" y="104" width="27" height="25" rx="4" fill="${b ? "#2563eb" : "#1e293b"}" stroke="#475569"/>
        <text x="${53.5 + i * 32}" y="121" text-anchor="middle" fill="#fff" font-size="11">${esc(b)}</text>`;
    });
    s += `<text x="40" y="158" fill="#86efac" font-size="12" font-weight="700">Data Block Bitmap (1 = Allocated):</text>`;
    db.slice(0, 24).forEach((b, i) => {
      s += `<rect x="${40 + i * 32}" y="170" width="27" height="25" rx="4" fill="${b ? "#16a34a" : "#1e293b"}" stroke="#475569"/>
        <text x="${53.5 + i * 32}" y="187" text-anchor="middle" fill="#fff" font-size="11">${esc(b)}</text>`;
    });

    s += box(20, 240, 860, 188, "Live Files, Directories & Log Blocks", "#090e1a", "#8b5cf6");
    (hw.files || hw.disk || []).slice(0, 8).forEach((it, idx) => {
      const bx = 40 + (idx % 4) * 208;
      const by = 282 + Math.floor(idx / 4) * 60;
      s += `<rect x="${bx}" y="${by}" width="194" height="46" rx="6" fill="#1e293b" stroke="#818cf8"/>
        <text x="${bx + 10}" y="${by + 28}" fill="#e2e8f0" font-size="11">${esc(JSON.stringify(it)).slice(0, 28)}</text>`;
    });
    return s + "</svg>";
  }

  // 8. Distributed AFS / NFS
  function renderDistributed(hw, nar) {
    let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
    if (hw.type === "dist_nfs") {
      s += box(20, 48, 265, 380, `NFS Client Hosts (${(hw.hosts || []).length})`, "#0f172a", "#22c55e");
      (hw.hosts || []).slice(0, 6).forEach((h, i) => {
        const active = h === hw.last_host;
        s += `<rect x="38" y="${90 + i * 44}" width="228" height="36" rx="6" fill="${active ? "#065f46" : "#1e293b"}" stroke="${active ? "#34d399" : "#475569"}"/>
          <text x="52" y="${113 + i * 44}" fill="#ecfdf5" font-size="12">Host ${esc(h)} ${active ? "← SENDING" : ""}</text>`;
      });
      s += animatedBus(285, 224, 470, 224, `${esc(hw.last_op)} (${esc(hw.last_rw)})`, true, "#38bdf8");
      s += box(470, 48, 410, 380, `NFS Server (${hw.packet_index || 0}/${hw.total_packets || 0} RPCs)`, "#090e1a", "#3b82f6");
      s += `<text x="492" y="102" fill="#93c5fd" font-size="12.5" font-weight="700">RPC Operation Counts:</text>`;
      Object.entries(hw.op_counts || {}).slice(0, 6).forEach(([op, cnt], i) => {
        s += `<text x="492" y="${132 + i * 28}" fill="#e2e8f0" font-size="12.5">${esc(op)}: ${cnt} calls</text>`;
      });
      return s + "</svg>";
    }

    const clients = hw.clients || [];
    s += box(20, 48, 300, 380, `AFS Client Workstations (${clients.length})`, "#0f172a", "#22c55e");
    clients.slice(0, 3).forEach((c, i) => {
      s += `<rect x="38" y="${88 + i * 102}" width="264" height="88" rx="8" fill="#1e293b" stroke="#34d399"/>
        <text x="50" y="${110 + i * 102}" fill="#ecfdf5" font-size="12.5" font-weight="700">Client ${esc(c.name)} (Reads:${c.reads} Writes:${c.writes})</text>
        <text x="50" y="${134 + i * 102}" fill="#94a3b8" font-size="11">Local Disk Cache: ${esc(JSON.stringify(c.cache)).slice(0, 32)}</text>`;
    });
    s += animatedBus(320, 175, 535, 175, "RPC GET / PUT Flush", true, "#38bdf8");
    s += animatedBus(535, 275, 320, 275, "Callback Invalidate", (hw.server_puts || 0) > 0, "#f59e0b", "hw-arrow-warn");
    s += box(535, 48, 345, 380, "Central AFS File Server", "#090e1a", "#3b82f6");
    s += `<text x="556" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Server GETs: ${hw.server_gets || 0} | PUTs: ${hw.server_puts || 0}</text>`;
    Object.entries(hw.server_files || {}).slice(0, 8).forEach(([fn, val], i) => {
      s += `<text x="556" y="${128 + i * 28}" fill="#e2e8f0" font-size="12">${esc(fn)} → ${esc(JSON.stringify(val))}</text>`;
    });
    return s + "</svg>";
  }

  // 9. Fork Tree / MLFQ / Multi-CPU
  function renderCpuExtended(hw, nar) {
    if (hw.type === "cpu_fork") {
      const procs = hw.procs || [];
      let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
      s += box(20, 48, 860, 380, `Process Family Hierarchy (${procs.length} Processes)`, "#0f172a", "#3b82f6");
      procs.slice(0, 12).forEach((p, idx) => {
        const px = 52 + (idx % 4) * 202;
        const py = 98 + Math.floor(idx / 4) * 102;
        s += `<rect x="${px}" y="${py}" width="166" height="64" rx="9" fill="#1e3a8a" stroke="#60a5fa" stroke-width="2"/>
          <text x="${px + 83}" y="${py + 26}" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">PID "${esc(p.name)}"</text>
          <text x="${px + 83}" y="${py + 48}" text-anchor="middle" fill="#bfdbfe" font-size="11">Parent: ${esc(p.parent || "ROOT")}</text>`;
      });
      return s + "</svg>";
    }

    if (hw.type === "cpu_mlfq") {
      const queues = hw.queues || {};
      let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
      s += box(20, 48, 860, 380, `MLFQ Priority Lanes (Clock Tick: ${hw.curr_time || 0})`, "#0f172a", "#8b5cf6");
      Object.entries(queues).forEach(([qName, items], idx) => {
        const qy = 90 + idx * 102;
        s += `<rect x="40" y="${qy}" width="820" height="76" rx="8" fill="#1e293b" stroke="#6366f1"/>
          <text x="58" y="${qy + 28}" fill="#c4b5fd" font-size="13" font-weight="700">${esc(qName)} ${idx === 0 ? "(Express Priority Lane)" : ""}</text>`;
        (items || []).slice(0, 8).forEach((jobId, jIdx) => {
          s += `<rect x="${270 + jIdx * 70}" y="${qy + 18}" width="60" height="40" rx="6" fill="#0284c7" stroke="#7dd3fc"/>
            <text x="${300 + jIdx * 70}" y="${qy + 43}" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">Job ${esc(jobId)}</text>`;
        });
      });
      return s + "</svg>";
    }

    if (hw.type === "cpu_multi") {
      const cpus = hw.cpus || [];
      let s = `<svg class="peripheral-svg" viewBox="0 0 900 445">${defsHeader()}${telemetryHeader(nar)}`;
      s += box(20, 48, 860, 380, `Multi-Core CPUs & Private L1/L2 Caches (${cpus.length} Cores)`, "#0f172a", "#0284c7");
      cpus.slice(0, 4).forEach((c, idx) => {
        const cx = 44 + idx * 206;
        s += `<rect x="${cx}" y="92" width="188" height="312" rx="10" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
          <text x="${cx + 94}" y="120" text-anchor="middle" fill="#f8fafc" font-size="14" font-weight="700">CPU Core ${c.cpu_id}</text>
          <rect x="${cx + 16}" y="138" width="156" height="62" rx="7" fill="#0369a1"/>
          <text x="${cx + 94}" y="174" text-anchor="middle" fill="#fff" font-size="12.5">Running: ${esc(c.running ?? "IDLE")}</text>
          <rect x="${cx + 16}" y="218" width="156" height="162" rx="7" fill="#090e1a" stroke="#22c55e"/>
          <text x="${cx + 94}" y="246" text-anchor="middle" fill="#86efac" font-size="12" font-weight="700">L1/L2 Cache Affinity</text>
          <text x="${cx + 26}" y="274" fill="#cbd5e1" font-size="11">${esc(JSON.stringify(c.cache_contents)).slice(0, 22)}</text>`;
      });
      return s + "</svg>";
    }

    return renderCpuProcess({
      processes: (hw.joblist || []).map((j, idx) => ({
        pid: Array.isArray(j) ? j[0] : idx,
        state: "READY",
        pc: 0,
        total: Array.isArray(j) ? j[1] : 10,
        next_op: `Policy: ${hw.policy || "FIFO"}`,
      })),
      curr_proc: -1,
      switch_policy: hw.policy,
    }, nar);
  }

  const RENDERERS = {
    cpu_process: renderCpuProcess,
    cpu_fork: renderCpuExtended,
    cpu_sched: renderCpuExtended,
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
      container.innerHTML = '<p class="empty-note">Hardware diagram updates automatically when execution begins.</p>';
      return;
    }
    const fn = RENDERERS[hwState.type] || renderCpuProcess;
    container.innerHTML = fn(hwState, narration || {});
  };
})();
