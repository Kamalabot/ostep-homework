# OSTEP System Studio (`sim_visualiser`)

A unified, zero-jump web studio for learning all **27 Python simulators**, **C concurrency/VM labs**, **x86 assembly programs**, and **NFS traces** in `ostep-homework` with detailed **VectorMation** hardware operations, **`memory_graph`** live object maps, **`VizTracer`** frame manipulation, and an **In-App Perfetto UI**.

---

## Key Capabilities

- **Foldable Top Controls:** Keep only quick run/step controls visible (`▾ Controls` / `▸ Controls`) or expand full category filters, scenario presets, execution granularity, and live editable CLI parameters.
- **Full-Visual Tabbed Theater (Right) & Code Explainer (Left):**
  - Switch between full-canvas **`🎬 VectorMation (Full)`**, **`🧠 memory_graph (Full)`**, **`🔀 VectorMation + memory_graph`**, **`📊 VizTracer Frames`**, **`🔬 Perfetto UI`**, and **`💻 Console & Stack`**.
  - Left Code pane stays fixed alongside every tab with internal-only scrolling, inline beginner comments, a **Script Primer**, and a live **Code ↔ Visual Explainer** highlighting active function calls and exact memory reads/writes.
- **`⚡ Parse & Build Visuals`:** Immediately parses and generates `VectorMation`, `memory_graph`, `VizTracer`, and `Perfetto UI` visuals on demand.

---

## Setup & Launch (Windows `cmd.exe`)

Python **3.11 or 3.12+** is recommended. Create `.venv` and install requirements from the repository root:

```cmd
cd /d d:\gitFolders\ostep-homework
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Launch the studio:

```cmd
python -m sim_visualiser
```

Open **`http://127.0.0.1:8765`** in your browser.

See [WALKTHROUGH.md](WALKTHROUGH.md) for the full architecture walkthrough and **Visual Post-Check Plan**.
