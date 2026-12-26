# OSTEP Unified System Visualiser (`sim_visualiser`) — Full Build Plan

## 1. Repository Review & Key Findings

A full AST and file-system audit of `d:\gitFolders\ostep-homework` identified **27 Python simulator scripts**, **52 C/header/assembly/Makefile files** (`threads-api`, `threads-bugs`, `threads-cv`, `threads-sema`, `vm-beyondphys`, `threads-intro/*.s`, `threads-locks/*.s`), **7 FFS workload files** (`file-ffs/in.*`), and **1 NFS trace dataset** (`dist-nfs/sampleTrace.csv`).

### Critical Architectural Findings
1. **No `if __name__ == '__main__':` guards:** All 27 Python simulators parse `OptionParser` flags and immediately execute simulation loops at module top level. Running or stepping through them in a web studio requires an isolated runner (`runpy` / `exec` + `bdb.Bdb` / `sys.settrace`) with injected `sys.argv`, working-directory isolation (for relative `.s` and `in.*` files), and stdout capture—**without modifying upstream OSTEP scripts**.
2. **Python 2 vs. Python 3 Compatibility:**
   - `file-raid/raid-graphics.py` fails to parse in Python 3 due to `from Tkinter import *` (line 3) and Python 2 `print` statements (e.g., `print 'BAD STATUS', status` on line 89).
   - `file-disks/disk.py` and `file-disks/disk-precise.py` include Python 3 fallbacks (`try: from Tkinter import * except: from tkinter import *`), and only invoke `self.root.mainloop()` when `-G` (`--graphics`) is enabled.
   - **Solution:** A non-invasive compatibility shim (`sim_visualiser/core/compat_shim.py`) transforms legacy Python 2 `print` statements in memory when loading `raid-graphics.py` and injects a headless `Tkinter`/`tkinter` stub module during studio runs so `Disk` and `Raid` step through cleanly without opening blocking desktop windows.
3. **Two Simulator Patterns:**
   - **Stateful Class Simulators:** Expose rich internal objects (`scheduler`, `Forker`, `cache`, `malloc`, `OS`, `cpu`/`proclist`/`process`, `Disk`, `disk`/`raid`, `bitmap`/`block`/`inode`/`fs`, `file_system`, `LFS`, `ssd`, `server`/`client`/`cache`/`filedesc`).
   - **Procedural Top-Level Simulators:** Store live state in module-scope variables and loops (`cpu-sched/scheduler.py`, `cpu-sched-lottery/lottery.py`, `cpu-sched-mlfq/mlfq.py`, `vm-mechanism/relocation.py`, `vm-paging/paging-linear-translate.py`, `vm-segmentation/segmentation.py`, `vm-beyondphys-policy/paging-policy.py`, `file-integrity/checksum.py`).

---

## 2. Goals for Non-Technical Learners

1. **Plain-English First:** Every simulator includes a "Plain-English Story Mode", everyday analogies, clickable function glossary cards, and human-friendly scenario presets instead of raw CLI flags.
2. **Three Execution Granularities:**
   - **Script-Wise (Full Timeline):** Runs the full simulation under `VizTracer` while collecting state checkpoints and generating a scrubbable `VectorMation` animation (`0% -> 100%`).
   - **Function-Wise:** Pauses only at domain function `call` and `return` boundaries (`scheduler.next_proc()`, `OS.translate()`, `ssd.write_logging()`, etc.), showing arguments, memory changes, and return values.
   - **Step-by-Step (Line-by-Line):** Uses `bdb.Bdb` filtered strictly to the target OSTEP script (skipping Python stdlib internals by default), maintaining a snapshot history buffer so **Step Forward**, **Step Over**, **Step Into**, and **Step Back** all work smoothly.
3. **Real-World Peripheral & Data-Movement Visualisation:** Every OSTEP domain translates live simulation variables into physical hardware diagrams showing buses, packet movement, logic table updates, and process flow.

---

## 3. Unified Studio Architecture (`sim_visualiser/`)

```
sim_visualiser/
├── __init__.py
├── __main__.py                 # Uvicorn server entrypoint (`python -m sim_visualiser`)
├── config.py                   # Workspace paths, safety limits, structured logging
├── catalog/
│   ├── registry.py             # Metadata, presets, glossaries, peripheral mappings for all scripts + C/S/CSV
│   └── option_parser.py        # AST-based OptionParser extractor for dynamic UI parameter controls
├── core/
│   ├── compat_shim.py          # Py2->Py3 in-memory print transformer + headless Tkinter recorder
│   ├── step_debugger.py        # Threaded bdb.Bdb debugger with line/function/script modes & step-back history
│   ├── state_extractor.py      # Domain-specific state snapshot builder across all 27 Python scripts
│   ├── narrator.py             # Plain-English line/function/hardware change narrator
│   └── c_sim_runner.py         # Interactive trace & code explorer for .c exercises & NFS sampleTrace.csv
├── engines/
│   ├── memory_graph_engine.py  # memory_graph integration (DOT + SVG + structured JSON fallback)
│   ├── viztracer_engine.py     # VizTracer execution profiler + Beginner Waterfall + Chrome-Trace JSON
│   └── vectormation_engine.py  # VectorMation (`VectorMathAnim`) declarative timeline builder & SVG exporter
├── server/
│   ├── app.py                  # FastAPI REST + WebSocket API + static UI hosting
│   └── schemas.py              # Pydantic models for sessions, steps, traces, and peripherals
└── static/
    ├── index.html              # 4-pane Unified Studio layout
    ├── styles.css              # Clean readable design for non-tech users
    ├── app.js                  # Studio controller, WebSocket client, FSM playback, inspector tabs
    ├── peripherals.js          # Real-world hardware SVG renderer (CPU, MMU, RAM, HDD, RAID, SSD, FS, Network)
    └── dot_fallback.js         # Zero-dependency client-side graph fallback when native Graphviz `dot` is absent
```

---

## 4. Integration of the Three Visualization Engines

### 4.1 `memory_graph` (`memory_graph_engine.py`)
- At each paused step or checkpoint, extracts relevant domain variables and active call stack frames (`mg.stack()` or filtered locals/instances).
- Generates a Graphviz object via `memory_graph.create_graph(...)` (or falls back cleanly to a structured Python reference-graph builder + DOT string if `dot.exe` is unavailable on PATH).
- Outputs both **SVG** (when Graphviz `dot` binary is available) and **structured node/edge JSON + DOT** so the browser UI renders cleanly on any Windows setup.

### 4.2 `VizTracer` (`viztracer_engine.py`)
- Wraps full script-wise runs in `viztracer.VizTracer(output_file=...)` and extracts `tracer.parse()["traceEvents"]`.
- Produces **two views**:
  1. **Beginner Function Story Waterfall:** Groups trace events into plain-English function cards with start/duration/call-depth, letting users click any function bar to jump to that point in the code and peripheral timeline.
  2. **Expert Trace JSON:** Exposes the raw Chrome Trace Event JSON for `vizviewer` / Perfetto inspection and downloadable `.json` trace export.

### 4.3 `VectorMation` (`vectormation_engine.py`)
- Uses `vectormation.objects` (`VectorMathAnim`, `Rectangle`, `Circle`, `Line`, `Arrow`, `Text`, etc.) with **declarative keyframe tracks** (no raw unbounded delta-time ladders) to compile animated SVG timelines for hardware data movement.
- Generates downloadable/viewable standalone **VectorMation Python scene scripts** and **SVG animations** per simulation run, paired with the live synchronized SVG Peripheral Stage in the browser for instantaneous step-by-step scrubbing.

---

## 5. Real-World Peripheral Visualisations by OSTEP Domain

| Domain | Repo Scripts | Peripherals & Physical Components Visualised | Data Movement, Logic Updates & Process Flow |
| :--- | :--- | :--- | :--- |
| **CPU & Processes** | `cpu-intro/process-run.py`, `cpu-api/fork.py`, `generator.py`, `cpu-sched/*`, `file-devices/process-run.py` | CPU Core(s), L1/L2 Cache (`multi.py`), Timer Interrupt Chip, RAM PCB Table, Ready/Wait/Done Queues, Process Tree | Context-switch register packets CPU↔RAM, MLFQ priority lane demotion & boost, `fork()`/`wait()` tree branching, I/O interrupt pulses |
| **Virtual Memory & MMU** | `vm-mechanism/relocation.py`, `vm-segmentation/segmentation.py`, `vm-freespace/malloc.py`, `vm-paging/*`, `vm-smalltables/*`, `vm-beyondphys-policy/*` | Virtual Address Register, Base/Bounds ALU, Segment Table, TLB Cache, PDBR → Page Directory → Page Table, Physical RAM Frames, Swap Disk, Heap Free-List | Bit-field address slicing (`VPN\|Offset`), multi-level page-walk hops, page-fault trap arrows to disk, heap block splitting & coalescing |
| **Concurrency & Locks** | `threads-intro/x86.py`, `threads-locks/x86.py`, `*.s`, `threads-api/*.c`, `threads-bugs/*.c`, `threads-cv/*.c`, `threads-sema/*.c` | Multi-Core CPU Pipelines, Shared RAM Bus, Atomic `XCHG`/Bus-Lock Pulse, Thread Register/Stack Cards, Lock/CV/Semaphore Wait Queues | Interleaved thread schedules, race-condition read-modify-write collisions, lock acquisition/release ownership, deadlock cycle highlights |
| **Hard Disks & RAID** | `file-disks/disk.py`, `disk-precise.py`, `file-raid/raid.py`, `raid-graphics.py` | Rotating Disk Platter(s), Concentric Track Rings, Physical Actuator Arm, Read/Write Head, Multi-Drive RAID Rack, XOR Parity Chip | `SEEK → ROTATE → XFER` sector trajectory, angular rotation, stripe-to-disk address mapping, RAID-4/5 parity XOR (`D0⊕D1⊕D2=P`), degraded disk state |
| **Solid-State Drives (SSD)** | `file-ssd/ssd.py` | Host LBA Interface, SSD Controller RAM (**FTL Forward Map** + Write Cursor), NAND Flash Blocks & Pages (`ERASED`/`VALID`/`INVALID`), Garbage Collector Engine | Out-of-place page writes, old page invalidation, write-amplification counter, GC migrating valid pages before block erase |
| **File Systems & Integrity** | `vsfs.py`, `ffs.py`, `fsck.py`, `lfs.py`, `checksum.py` | On-Disk Superblock, Inode & Data Bitmaps, Inode Table, Data Blocks, Cylinder Groups (`ffs`), Log Segment & Imap (`lfs`), Checksum ALU | Allocation bitmap flips, inode pointer chains, `fsck` orphan/mismatch detection & repair, log cleaning, XOR/Fletcher checksum verification |
| **Distributed Systems** | `dist-afs/afs.py`, `dist-nfs/sampleTrace.csv` | Client Workstations (Local File Cache + FD Table), Network Wire, Central AFS/NFS Server + Version/Callback Table | Animated `GET` / `PUT` / `CALLBACK BREAK` RPC packets, cache hit/miss/stale-invalidation transitions, NFS trace replay |

---

## 6. Phased Delivery Checklist

- [x] **Phase 0:** Repository audit, `.gitignore`, `requirements.txt`, and `build_plan.md`.
- [ ] **Phase 1:** `sim_visualiser/catalog/` — Complete registry of all 27 Python scripts, `.s`/`.c`/`in.*`/`sampleTrace.csv` workloads, AST `OptionParser` form extraction, and scenario presets.
- [ ] **Phase 2:** `sim_visualiser/core/` — Py2-to-Py3 headless Tk shim, `bdb.Bdb` step/function/script debugger with step-back snapshots, domain `StateExtractor`, plain-English `Narrator`, and C/NFS simulator engine.
- [ ] **Phase 3:** `sim_visualiser/engines/` — `memory_graph`, `VizTracer`, and `VectorMation` (`VectorMathAnim`) integrations with graceful fallbacks.
- [ ] **Phase 4:** `sim_visualiser/server/` & `sim_visualiser/static/` — FastAPI + WebSocket server and 4-pane Unified Studio UI with interactive Real-World Peripheral SVG animations.
- [ ] **Phase 5:** Compile verification across all Python modules, `sim_visualiser/README.md`, `sim_visualiser/WALKTHROUGH.md`, and detailed Visual Testing Roster handover.
