# OSTEP Unified System Visualiser (`sim_visualiser`) — Walkthrough & Visual Post-Check Plan

## 1. Architecture Walkthrough (Revamped)

### 1.1 Foldable Controls, Full-Visual Theater & Space Management ([static/index.html](static/index.html), [static/styles.css](static/styles.css), [static/app.js](static/app.js))
- **Foldable Top Controls (`▾ Controls`):** Essential actions (`Simulator Selector`, `⚡ Parse & Build Visuals`, `▶ Run`, `⏮`/`⏭`, `▶ Auto-Play`, `⏹`, Timeline Scrubber) stay compact in the header bar while Category pills, Presets, Execution Mode, and Live CLI Parameters fold cleanly out of the way.
- **Left Column — Code & Stack/Heap Explainer:**
  - **Script Primer (`📘 Script Primer`):** Explains Purpose, What It Teaches, What to Watch, and clickable `Where to Look` line sections.
  - **Live Code ↔ Visual Explainer Card:** Shows `Code Action`, `Equivalent Visual Change`, `State Transition` pill, plus live **Call**, **Heap/Stack Read**, and **Target Write** highlights.
  - **Internal-Scrolling Commented Code:** Inline `[Badge] Explanation` comments sit directly above key classes, methods, and memory/call lines, scrolling strictly internally via `codeViewer.scrollTop`.
- **Right Column — Tabbed Theater:**
  - **`🎬 VectorMation (Full)`:** Two-band synchronized SVG showing the specialized OS/hardware subsystem diagram on top AND a live **Stack Frames & Heap Sources → Operation/Call ALU → Heap & Target Updates** data-flow pipeline underneath on every step (plus runnable `VectorMathAnim` keyframe `.py` export).
  - **`🧠 memory_graph (Full)`:** Full Call Stack (`<module>` + active function frames), Loaded Modules & Classes/Defs, and Deduplicated Heap Objects rendered via Graphviz DOT (`@viz-js/viz` or Interactive Clickable DAG) inside a **click-and-drag Pan & Zoom (`Fit` / `1:1 Pan`)** viewport, paired with an **Expandable Variable, Heap & Module Explorer** (`⤢ Expand` + search filter + click-to-inspect **Full Data Inspector Modal** with `Non-Zero Only` filter for large buffers up to 4096 items).
  - **`🔀 VectorMation + memory_graph`:** Side-by-side live dual view with click-to-inspect support.
  - **`📊 VizTracer Frames`:** Searchable, duration-filtered waterfall + Selected Frame Inspector (`args`, timestamps, depth) + click-to-jump.
  - **`🔬 Perfetto UI`:** Embedded local Perfetto UI served directly from VizTracer's bundled `web_dist/`.
  - **`💻 Console & Stack`:** Live OSTEP stdout + Call Stack frames.

### 1.2 Backend Pipeline Fixes ([core/state_extractor.py](core/state_extractor.py), [core/code_explainer.py](core/code_explainer.py), [engines/memory_graph_engine.py](engines/memory_graph_engine.py), [engines/vectormation_engine.py](engines/vectormation_engine.py), [core/step_debugger.py](core/step_debugger.py))
- **Full Call Stack & Module Capture:** `extract_execution_scopes()` captures every frame (`<module>` down to deepest helper), loaded Python modules (`import ...`), classes/functions, and every variable with zero `[:14]` or `[:22]` silent truncation.
- **Every Checkpoint Covered:** Removed the `mg_built < 45` cutoff and pre-`parse_line` blind spot so module loading, setup, and every execution step carry live `memory_graph` and `data_flow` snapshots.
- **Domain Extractors Fixed:** Fixed `cpu_fork` (`process_list`), `cpu_generator` (`ProgramGenerator`/`CodeGenerator*`), `cpu_lottery`, `vm_seg`, `vm_paging_policy` (`miss`/`n`), `vm_paging_multilevel` (multi-frame walk extraction), `storage_raid_graphics` (`Raid` head/state/ops), `fs_ffs` (2D cylinder groups), `fs_lfs` (log blocks & liveness), and `threads_locks_x86` (O(vars) dict memory).

---

## 2. Visual Checks Checklist

Launch from **Windows Command Prompt (`cmd.exe`)**:

```cmd
cd /d d:\gitFolders\ostep-homework
.venv\Scripts\activate.bat
python -m sim_visualiser
```

Open **`http://127.0.0.1:8765`** and verify every check below:

### Check 1 — `memory_graph` Site Parity (Call Stack, Modules Loading & All Variables)
1. Select **`vm_paging_multilevel`**, switch mode to **`Step-by-Step`**, click **`▶ Run`**.
2. Open **`🧠 memory_graph (Full)`** and step forward line by line (`⏭`) from line 1 through `import` statements, `os = OS()`, and inside `os.translate()`.
3. **Verify:**
   - Loaded modules (`sys`, `random`, `math`), classes/functions, and `options`/`args` appear in `Module: <main>` and **`Loaded Modules & Defs`** explorer tab.
   - Inside `os.translate()` -> `getPageDirEntry()`, multiple stacked Call Stack frames (`Module: <main>` -> `translate()` -> `getPageDirEntry()`) appear with arrows pointing to the **same shared `OS` Heap object** (aliasing).
   - Switch to **`Script-Wise`** -> **`⚡ Parse & Build Visuals`**, scrub from Step 1 to the final step, and verify `memory_graph` updates at **every** step (no stale freeze after step 45).

### Check 2 — `memory_graph` Space Management & Full Data Inspection
1. On **`vm_paging_multilevel`** or **`storage_raid_graphics`** (`🧠 memory_graph (Full)`):
2. Test **`Fit`**, **`1:1 Pan`**, **`−`**, **`+`**, drag the canvas background with your mouse to pan, toggle **`Modules & Defs`**, and switch Layout between **`Auto (Viz.js / Graphviz)`** and **`Interactive Clickable DAG`**.
3. Click **`⤢ Expand`** on the bottom Explorer, switch between **`Stack & All Variables`**, **`Heap Objects`**, and **`Loaded Modules & Defs`**, and filter with the search box.
4. Click `os.memory` (4096 bytes) in the graph or Explorer and toggle **`Non-Zero Only`** in the Data Inspector Modal.
5. **Verify:** No variable text is crushed to unreadable size, no variables/fields are silently dropped, and all 4096 RAM bytes / non-zero page directory entries are inspectable.

### Check 3 — VectorMation Heap/Stack Variable Data Flow on Variable-Only Steps
1. Select **`cpu_scheduler`** (`RR`), **`cpu_lottery`**, **`vm_segmentation`**, and **`fs_checksum`**, click **`⚡ Parse & Build Visuals`**, and step/scrub through variable assignments and loops (`runtime -= quantum`, `wait[jobnum] += currwait`, `winner = int(r % tickTotal)`, `paddr = nbase1 + (vaddr - asize)`).
2. **Verify inside `🎬 VectorMation (Full)` (`Live Hardware + Stack/Heap Flow`):**
   - Upper band animates the dedicated hardware diagram (Scheduler Job Queue + Active Job + Metrics, Seg 0 vs Seg 1 MMU bounds, Checksum ALU — no blank generic boxes).
   - Lower band animates **Stack & Heap Sources (`STK`/`HEAP`/`MOD` badges)** → moving bus packet → **Operation / Call ALU (exact expression & result)** → moving bus packet → **Heap & Target Updates (`old → new`)** on every variable step.
3. Switch sub-mode to **`VectorMathAnim Scene & Script`**, scrub the slider, and expand the generated Python code to verify declarative `KEYFRAMES` + `keyframe_at(t)` animations.

### Check 4 — Fixed Hardware Visuals Across All Domains
1. **`cpu_fork` & `cpu_generator`:** Verify process tree hierarchy boxes populate with parent/child counts and `[EXIT]` badges.
2. **`vm_paging_policy` (`CLOCK`):** Verify `Hits`, `Misses`, active `Page`, `ref` bits, and evicted `Victim` update live.
3. **`storage_raid_graphics`:** Verify all 4 RAID-5 disks, head positions, read/write counts, and XOR parity (`⊕`) update with zero Tkinter popups.
4. **`fs_ffs` & `fs_lfs`:** Verify 2D cylinder-group inode/data bitmaps (`fs_ffs`) and sequential `LIVE`/`DEAD` log blocks + Inode Map (`fs_lfs`).
5. **`threads_locks_x86` & `dist_afs`:** Verify `flag` / `count` shared memory values (`mem_sample`) in `x86.py`, and AFS client caches + server `GET`/`PUT`/callback arrows.

### Check 5 — Split View, VizTracer, Perfetto & Zero-Jump Scrolling
1. Test **`🔀 VectorMation + memory_graph`** side by side while auto-playing (`▶ Auto-Play`) and folding **`▾ Controls`**.
2. Test **`📊 VizTracer Frames`** filter + click-to-jump and **`🔬 Perfetto UI`** (`🔄 Load Current Trace` + `↗ Pop Out`).
3. Verify the outer browser window never jumps or scrolls during playback.
