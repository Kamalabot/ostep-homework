# OSTEP Unified System Visualiser (`sim_visualiser`) — Walkthrough & Visual Post-Check Plan

## 1. Architecture Walkthrough

### 1.1 Foldable Controls & Full-Visual Tabbed Layout ([static/index.html](static/index.html), [static/styles.css](static/styles.css), [static/app.js](static/app.js))
- **Foldable Top Controls (`▾ Controls`):** Essential action buttons (`Simulator Selector`, `⚡ Parse & Build Visuals`, `▶ Run`, `⏮`/`⏭`, `▶ Auto-Play`, `⏹`, Timeline Scrubber) stay compact in the header bar while Category pills, Presets, Mode selector, Speed, and Live Parameters fold away cleanly in one click to maximize visual canvas space.
- **Left Column — Code & Detailed Equivalent Visual Explainer:**
  - **Script Primer (`📘 Script Primer`):** Explains Purpose, What It Teaches, What to Watch, and clickable `Where to Look` line sections.
  - **Live Code ↔ Visual Explainer Card:** Shows `Code Action`, `Equivalent Visual Change`, `State Transition` pill (`READY → RUNNING`, `ERASED → VALID`, etc.), plus live **Highlighted Function Calls (`Call: ...`)**, **Memory Reads (`Read target → value`)**, and **Memory Writes (`Write target = value`)**.
  - **Internal-Scrolling Commented Code:** Inline `[Badge] Explanation` comments sit directly above key classes, methods, and memory/call lines (toggleable via `Comments`), scrolling strictly internally via `codeViewer.scrollTop` so the page never jumps.
- **Right Column — Full-Visual Tabbed Theater:**
  - **`🎬 VectorMation (Full)`:** Full-canvas detailed VectorMation live hardware operations + `VectorMathAnim` scene & `.py` export.
  - **`🧠 memory_graph (Full)`:** Full-canvas `memory_graph` object reference diagram + Watch Variable cards.
  - **`🔀 VectorMation + memory_graph`:** Side-by-side dual view when watching both at once.
  - **`📊 VizTracer Frames`:** Searchable, duration-filtered waterfall + Selected Frame Inspector (`args`, timestamps, depth) + click-to-jump.
  - **`🔬 Perfetto UI`:** Embedded local Perfetto UI served directly from VizTracer's bundled `web_dist/`.
  - **`💻 Console & Stack`:** Live OSTEP stdout + Call Stack frames.

### 1.2 AST Code Explainer, Call/Memory Highlighting & Enriched Hardware Flows ([core/code_explainer.py](core/code_explainer.py), [core/step_debugger.py](core/step_debugger.py), [core/state_extractor.py](core/state_extractor.py))
- `analyze_script_lines()` statically extracts function calls, subscript memory reads, attribute/subscript writes, and conditional branches from every script line.
- During `Script-Wise`, `Function-Wise`, and `Step-by-Step` execution, `_build_step_snapshot()` evaluates live subscript lookups (`self.pdbr[pid]`, `self.forward_map[page]`, `self.memory[addr]`, etc.), detects variable mutations across steps, extracts call arguments and return values, and feeds the top **Call / Memory / State Telemetry Ribbon** rendered directly inside VectorMation SVGs ([engines/vectormation_engine.py](engines/vectormation_engine.py) and [static/peripherals.js](static/peripherals.js)).

---

## 2. Visual Post-Check Plan (Self-Guided Verification)

Start the studio from **Windows Command Prompt (`cmd.exe`)**:

```cmd
cd /d d:\gitFolders\ostep-homework
.venv\Scripts\activate.bat
python -m sim_visualiser
```

Open **`http://127.0.0.1:8765`** and verify every checkpoint below:

### Check 1 — Foldable Controls & Zero-Jump Internal Scrolling
1. Click **`▾ Controls`** in the top-right header to fold the top control drawer away, then click **`▸ Controls`** to expand it back.
2. Select **`cpu_process_run`**, click **`⚡ Parse & Build Visuals`**, then click **`▶ Auto-Play`**.
3. **Verify:** The outer browser page does not scroll or bounce; code scrolls smoothly only inside the left Code pane.

### Check 2 — Code ↔ Visual Explainer, Call Highlights & Memory Reads
1. Select **`vm_paging_multilevel`** (`2-Level Hardware Page Walk`) and click **`⚡ Parse & Build Visuals`**.
2. Scrub the timeline slider step by step (`Step 1` → end) or switch to **`Step-by-Step`** (`▶ Run` → `⏩ Skip Setup` → `⏭`).
3. **Verify:**
   - The **Explainer Card** updates `Code Action`, `Equivalent Visual Change`, and `Call:` / `Read ... → ...` / `Write ...` pills on every line.
   - Inside **`🎬 VectorMation (Full)`**, the top SVG ribbon mirrors the active **`⚡ Call`**, **`💾 READ/WRITE`**, and **`🔀 State`** while highlighting `PDBR[PID]`, `PDE Index`, `PTE Index`, `Data PFN`, and `PA` on the MMU diagram.
   - Toggle **`Comments`** off/on in the Code header and click **`Where to Look`** chips inside `📘 Script Primer`.

### Check 3 — Full-Visual Tab Switching (`VectorMation`, `memory_graph`, `Split`, `VizTracer`, `Perfetto`)
1. Test **`🎬 VectorMation (Full)`** (both `Live Interactive Operation` and `VectorMathAnim Scene & Script` sub-modes).
2. Switch to **`🧠 memory_graph (Full)`** and verify full-canvas object pointer graph + `−` / `100%` / `+` zoom.
3. Switch to **`🔀 VectorMation + memory_graph`** and confirm both render side by side while scrubbing the timeline slider.
4. Switch to **`📊 VizTracer Frames`**, filter by function name (e.g. `translate` or `write`), adjust `Min µs`, click a bar to inspect `args` & jump to that step, and test **`🔄 Update Viz`**.
5. Switch to **`🔬 Perfetto UI`**, verify the local Perfetto timeline renders inside the tab, and test **`🔄 Load Current Trace`** and **`↗ Pop Out`**.

### Check 4 — Multi-Step Hardware Details Across All Peripherals
- **`storage_disk` (`SSTF`):** Watch the 3-stage `1. SEEK → 2. ROTATE → 3. XFER` badges, rotating sector platter, moving actuator arm, and pulsing DMA transfer ring.
- **`storage_ssd` (`Log-Structured SSD + Garbage Collection`):** Watch `FTL Map` highlight active LBA, NAND pages flip green (`VALID`) → red strikethrough (`INVALID`), `★` cursor move, and `GC Erase` bus fire.
- **`storage_raid_graphics`:** Verify Python 2 shim runs cleanly with zero Tkinter popup and animates 4 RAID-5 disks + XOR Parity ALU (`⊕`).
- **`c_threads_api` (`AB-BA Deadlock`) & `c_threads_cv` (`Two CVs + If`):** Verify red hazard banners, lock ownership badges, and thread states.
- **`dist_afs` & `dist_nfs`:** Verify animated client-to-server RPC packets and callback invalidation arrows.
