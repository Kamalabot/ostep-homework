"""VectorMation detailed operational animation generator & interactive SVG storyboard engine."""

from __future__ import annotations

import html
import importlib.util
import logging
import math
from typing import Any

from sim_visualiser.config import CACHE_DIR

logger = logging.getLogger("sim_visualiser.engines.vectormation")


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _svg_defs() -> str:
    return (
        "<defs>"
        '<marker id="vm-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/>'
        "</marker>"
        '<marker id="vm-arrow-warn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/>'
        "</marker>"
        '<marker id="vm-arrow-ok" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/>'
        "</marker>"
        '<radialGradient id="platterGrad" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#1e293b"/>'
        '<stop offset="65%" stop-color="#0f172a"/>'
        '<stop offset="100%" stop-color="#1e1b4b"/>'
        "</radialGradient>"
        "</defs>"
    )


def _telemetry_strip(nar: dict[str, Any]) -> str:
    """Render live Call, Memory Lookup, and State Transition pills across top of SVG."""
    calls = nar.get("calls_highlighted", [])
    reads = nar.get("memory_reads", [])
    writes = nar.get("memory_writes", [])
    trans = nar.get("state_transition", "")

    call_txt = calls[0] if calls else "Main Execution"
    read_txt = f"{reads[0]['target']}={reads[0]['value']}" if reads else (f"Write {writes[0]['target']}={writes[0]['new']}" if writes else "Register/State Update")

    return (
        f'<rect x="20" y="38" width="290" height="24" rx="6" fill="#312e81" stroke="#818cf8"/>'
        f'<text x="30" y="54" fill="#e0e7ff" font-size="10.5" font-weight="600">Call: {_esc(call_txt[:36])}</text>'
        f'<rect x="320" y="38" width="330" height="24" rx="6" fill="#064e3b" stroke="#34d399"/>'
        f'<text x="330" y="54" fill="#ecfdf5" font-size="10.5" font-weight="600">Mem: {_esc(read_txt[:42])}</text>'
        f'<rect x="660" y="38" width="240" height="24" rx="6" fill="#0c4a6e" stroke="#38bdf8"/>'
        f'<text x="670" y="54" fill="#e0f2fe" font-size="10.5" font-weight="600">State: {_esc((trans or "STEP")[:28])}</text>'
    )


def _render_hdd_operation(hw: dict[str, Any], progress: float) -> str:
    """Draw detailed spinning magnetic platter, sector blocks, pivoting actuator arm, and seek/xfer beam."""
    cx, cy = 640, 200
    angle_deg = float(hw.get("angle", progress * 360.0))
    rad = math.radians(angle_deg)
    track = min(3.0, max(0.0, float(hw.get("arm_track", progress * 3.0))))
    arm_r = 112.0 - track * 22.0
    head_x = cx - arm_r
    state = int(hw.get("state", 1))
    state_labels = {0: "IDLE", 1: "SEEKING TRACK", 2: "ROTATING SECTOR", 3: "TRANSFERRING DATA", 4: "DONE"}
    state_colors = {0: "#64748b", 1: "#f59e0b", 2: "#38bdf8", 3: "#22c55e", 4: "#a855f7"}
    sc = state_colors.get(state, "#38bdf8")

    parts = [
        '<rect x="20" y="72" width="330" height="242" rx="12" fill="#0f172a" stroke="#334155" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Disk Scheduler ({_esc(hw.get("policy", "FIFO"))})</text>',
        f'<rect x="36" y="108" width="298" height="36" rx="8" fill="#1e293b" stroke="{sc}" stroke-width="2"/>',
        f'<text x="48" y="131" fill="#f8fafc" font-size="12.5" font-weight="700">Phase: {state_labels.get(state, "ACTIVE")} (Blk {hw.get("current_block", "-")})</text>',
        # Pipeline stages
        f'<rect x="36" y="156" width="92" height="26" rx="5" fill="{"#78350f" if state == 1 else "#1e293b"}" stroke="#f59e0b"/><text x="82" y="173" text-anchor="middle" fill="#fde68a" font-size="10.5">1. SEEK</text>',
        f'<rect x="139" y="156" width="92" height="26" rx="5" fill="{"#0c4a6e" if state == 2 else "#1e293b"}" stroke="#38bdf8"/><text x="185" y="173" text-anchor="middle" fill="#bae6fd" font-size="10.5">2. ROTATE</text>',
        f'<rect x="242" y="156" width="92" height="26" rx="5" fill="{"#064e3b" if state == 3 else "#1e293b"}" stroke="#22c55e"/><text x="288" y="173" text-anchor="middle" fill="#bbf7d0" font-size="10.5">3. XFER</text>',
        f'<text x="36" y="212" fill="#fbbf24" font-size="11.5">Seek: {hw.get("seek_total", 0):.0f} | Rotate: {hw.get("rot_total", 0):.0f} | Xfer: {hw.get("xfer_total", 0):.0f}</text>',
        f'<text x="36" y="236" fill="#cbd5e1" font-size="11">Queue: {_esc(str(hw.get("queue", []))[:38])}</text>',
        f'<line x1="350" y1="200" x2="{head_x:.1f}" y2="{cy}" stroke="{sc}" stroke-width="2.5" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        f'<circle cx="{cx}" cy="{cy}" r="120" fill="url(#platterGrad)" stroke="#475569" stroke-width="2.5"/>',
    ]

    for idx, r in enumerate([112, 90, 68, 46]):
        is_sel = idx == round(track)
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{"#38bdf8" if is_sel else "#334155"}" stroke-width="{"2.6" if is_sel else "1.2"}"/>'
        )
    for s_idx in range(12):
        sa = math.radians(s_idx * 30 + angle_deg)
        x1, y1 = cx + math.cos(sa) * 42, cy + math.sin(sa) * 42
        x2, y2 = cx + math.cos(sa) * 116, cy + math.sin(sa) * 116
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1e293b" stroke-width="1.2"/>')

    sx, sy = cx + math.cos(rad) * 108, cy + math.sin(rad) * 108
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    parts.append(f'<line x1="{cx}" y1="{cy}" x2="{sx:.1f}" y2="{sy:.1f}" stroke="#818cf8" stroke-width="2.5"/>')
    parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5.5" fill="#38bdf8"/>')
    parts.append(f'<line x1="445" y1="296" x2="{head_x:.1f}" y2="{cy}" stroke="#f59e0b" stroke-width="7.5" stroke-linecap="round"/>')
    parts.append('<circle cx="445" cy="296" r="13" fill="#475569" stroke="#e2e8f0" stroke-width="2"/>')
    parts.append(f'<rect x="{head_x - 8:.1f}" y="{cy - 8}" width="16" height="16" rx="4" fill="{sc}" stroke="#ffffff" stroke-width="2"/>')
    return "\n".join(parts)


def _render_ssd_operation(hw: dict[str, Any], _progress: float) -> str:
    """Draw SSD Controller RAM FTL table, active write cursor, NAND flash blocks, and GC sweeper."""
    blocks = hw.get("blocks", []) or [{"block_id": i, "pages": ["ERASED"] * 4} for i in range(4)]
    fmap = hw.get("forward_map", {})
    gc_count = hw.get("gc_count", 0)
    parts = [
        '<rect x="20" y="72" width="275" height="242" rx="12" fill="#0f172a" stroke="#22c55e" stroke-width="2"/>',
        '<text x="36" y="96" fill="#86efac" font-size="12.5" font-weight="700">SSD Controller (FTL RAM Table)</text>',
        '<rect x="36" y="108" width="243" height="44" rx="7" fill="#064e3b" stroke="#34d399"/>',
        f'<text x="46" y="127" fill="#ecfdf5" font-size="11.5" font-weight="700">Cursor: Blk {hw.get("current_block", 0)} Pg {hw.get("current_page", 0)} | GC: {gc_count}</text>',
        f'<text x="46" y="145" fill="#a7f3d0" font-size="10.5">Reads:{hw.get("reads_phys", 0)} Prog:{hw.get("programs_phys", 0)} Erase:{hw.get("erases_phys", 0)}</text>',
    ]
    for i, (lpa, ppa) in enumerate(list(fmap.items())[:6]):
        parts.append(
            f'<text x="40" y="{174 + i * 20}" fill="#cbd5e1" font-size="11" font-family="Consolas, monospace">LBA {lpa} ──► Flash Page {ppa}</text>'
        )

    parts.append('<line x1="295" y1="168" x2="352" y2="168" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>')
    parts.append('<text x="323" y="156" text-anchor="middle" fill="#7dd3fc" font-size="10">Program</text>')
    if gc_count > 0:
        parts.append('<line x1="352" y1="242" x2="295" y2="242" stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="5 3" marker-end="url(#vm-arrow-warn)"/>')
        parts.append('<text x="323" y="232" text-anchor="middle" fill="#fde68a" font-size="10">GC Erase</text>')

    parts.append('<rect x="352" y="72" width="548" height="242" rx="12" fill="#0f172a" stroke="#f59e0b" stroke-width="2"/>')
    parts.append('<text x="368" y="96" fill="#fde68a" font-size="12.5" font-weight="700">NAND Flash Blocks (Green=Valid, Red=Invalid/Stale, Gray=Erased)</text>')

    for b_idx, blk in enumerate(blocks[:8]):
        bx = 368 + (b_idx % 4) * 130
        by = 110 + (b_idx // 4) * 96
        is_curr = b_idx == hw.get("current_block", -1)
        parts.append(
            f'<rect x="{bx}" y="{by}" width="118" height="84" rx="8" fill="#1e293b" stroke="{"#38bdf8" if is_curr else "#475569"}" stroke-width="{"2.4" if is_curr else "1.4"}"/>'
        )
        parts.append(f'<text x="{bx + 8}" y="{by + 16}" fill="#e2e8f0" font-size="11" font-weight="700">Block {blk.get("block_id", b_idx)}{" ★" if is_curr else ""}</text>')
        for p_idx, st in enumerate(blk.get("pages", [])[:12]):
            px = bx + 8 + (p_idx % 4) * 26
            py = by + 24 + (p_idx // 4) * 18
            st_l = str(st).lower()
            fill = "#16a34a" if ("valid" in st_l and "in" not in st_l) or st == 1 else ("#dc2626" if "invalid" in st_l or st == 2 else "#334155")
            parts.append(f'<rect x="{px}" y="{py}" width="21" height="14" rx="3" fill="{fill}" stroke="#94a3b8" stroke-width="0.6"/>')
    return "\n".join(parts)


def _render_raid_operation(hw: dict[str, Any], _progress: float) -> str:
    """Draw RAID Controller + XOR Parity ALU + N Physical Disks with individual heads & parity badges."""
    level = hw.get("level", 0)
    disks = hw.get("disks", []) or [{"id": i, "curr_addr": 0, "count_io": 0} for i in range(4)]
    parts = [
        '<rect x="20" y="72" width="248" height="242" rx="12" fill="#0f172a" stroke="#8b5cf6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#c4b5fd" font-size="12.5" font-weight="700">RAID-{_esc(level)} Controller</text>',
        '<circle cx="144" cy="182" r="46" fill="#312e81" stroke="#a78bfa" stroke-width="2.5"/>',
        f'<text x="144" y="178" text-anchor="middle" fill="#ffffff" font-size="22" font-weight="700">{"⊕" if int(level) >= 4 else "⇄"}</text>',
        f'<text x="144" y="200" text-anchor="middle" fill="#ddd6fe" font-size="11">{"XOR Parity ALU" if int(level) >= 4 else ("Mirror Fanout" if int(level) == 1 else "Stripe Splitter")}</text>',
        f'<text x="144" y="256" text-anchor="middle" fill="#94a3b8" font-size="11">Op: {_esc(hw.get("active_op", "IO"))} | Disk {_esc(hw.get("active_disk", "-"))}</text>',
        '<line x1="268" y1="190" x2="328" y2="190" stroke="#a78bfa" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="328" y="72" width="572" height="242" rx="12" fill="#0f172a" stroke="#0284c7" stroke-width="2"/>',
        f'<text x="344" y="96" fill="#7dd3fc" font-size="12.5" font-weight="700">Physical Storage Array ({len(disks)} Drives)</text>',
    ]
    for idx, d in enumerate(disks[:5]):
        dx = 344 + idx * 108
        is_p = int(level) == 4 and idx == len(disks) - 1
        is_act = hw.get("active_disk") == d.get("id", idx)
        parts.append(
            f'<rect x="{dx}" y="114" width="96" height="176" rx="9" fill="#1e293b" stroke="{"#22c55e" if is_act else ("#f59e0b" if is_p else "#38bdf8")}" stroke-width="2"/>'
        )
        parts.append(f'<text x="{dx + 48}" y="136" text-anchor="middle" fill="#f8fafc" font-size="12" font-weight="700">Disk {d.get("id", idx)}{" [P]" if is_p else ""}</text>')
        parts.append(f'<circle cx="{dx + 48}" cy="186" r="27" fill="#0f172a" stroke="#64748b" stroke-width="2"/>')
        parts.append(f'<circle cx="{dx + 48}" cy="186" r="6" fill="{"#f59e0b" if is_p else "#38bdf8"}"/>')
        parts.append(f'<text x="{dx + 48}" y="240" text-anchor="middle" fill="#cbd5e1" font-size="11">Track: {d.get("curr_addr", 0)}</text>')
        parts.append(f'<text x="{dx + 48}" y="262" text-anchor="middle" fill="#86efac" font-size="11">IOs: {d.get("count_io", 0)}</text>')
    return "\n".join(parts)


def _render_cpu_operation(hw: dict[str, Any], _progress: float) -> str:
    """Draw detailed CPU Core ALU, PCB Shuttle Bus, Ready Queue, and Disk/Interrupt Bay."""
    procs = hw.get("processes", [])
    curr = hw.get("curr_proc", -1)
    running = next((p for p in procs if p.get("pid") == curr or p.get("state") == "RUNNING"), None)
    ready = [p for p in procs if p.get("state") == "READY"]
    waiting = [p for p in procs if p.get("state") == "WAITING"]

    parts = [
        '<rect x="20" y="72" width="235" height="242" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">RAM Ready Queue ({len(ready)})</text>',
        '<rect x="328" y="72" width="265" height="242" rx="12" fill="#0c4a6e" stroke="#38bdf8" stroke-width="2.5"/>',
        '<text x="460" y="96" text-anchor="middle" fill="#e0f2fe" font-size="12.5" font-weight="700">CPU Core (Fetch → Decode → Exec)</text>',
        '<rect x="665" y="72" width="235" height="242" rx="12" fill="#1c1917" stroke="#f59e0b" stroke-width="2"/>',
        f'<text x="681" y="96" fill="#fde68a" font-size="12.5" font-weight="700">Peripheral I/O Bay ({len(waiting)})</text>',
        f'<line x1="255" y1="168" x2="328" y2="168" stroke="{"#38bdf8" if running else "#475569"}" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        f'<line x1="593" y1="168" x2="665" y2="168" stroke="{"#f59e0b" if waiting else "#475569"}" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow-warn)"/>',
    ]
    for i, p in enumerate(ready[:4]):
        parts.append(f'<rect x="36" y="{114 + i * 44}" width="203" height="34" rx="7" fill="#1e3a8a" stroke="#60a5fa"/>')
        parts.append(f'<text x="46" y="{135 + i * 44}" fill="#fff" font-size="11.5">PID {p.get("pid")} • {p.get("next_op")} ({p.get("pc")}/{p.get("total")})</text>')

    if running:
        parts.append('<rect x="350" y="120" width="220" height="114" rx="10" fill="#0284c7" stroke="#bae6fd" stroke-width="2"/>')
        parts.append(f'<text x="460" y="154" text-anchor="middle" fill="#ffffff" font-size="16" font-weight="700">PID {running.get("pid")} RUNNING</text>')
        parts.append(f'<text x="460" y="182" text-anchor="middle" fill="#e0f2fe" font-size="12">Op: {_esc(running.get("next_op"))}</text>')
        parts.append(f'<text x="460" y="206" text-anchor="middle" fill="#bae6fd" font-size="11">PC: {running.get("pc")}/{running.get("total")}</text>')
    else:
        parts.append('<text x="460" y="184" text-anchor="middle" fill="#94a3b8" font-size="13">CPU Idle / Interrupt Pending</text>')

    for i, p in enumerate(waiting[:4]):
        parts.append(f'<rect x="681" y="{114 + i * 44}" width="203" height="34" rx="7" fill="#78350f" stroke="#fbbf24"/>')
        parts.append(f'<text x="691" y="{135 + i * 44}" fill="#fef3c7" font-size="11.5">PID {p.get("pid")} waiting on Disk</text>')
    return "\n".join(parts)


def _render_vm_operation(hw: dict[str, Any], _progress: float) -> str:
    """Draw MMU Bit-Slicer / Base+Bounds Adder / 2-Level Page Walk / RAM Frames / Swap Disk."""
    ptype = hw.get("type", "")
    parts = [
        '<rect x="20" y="72" width="244" height="242" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        '<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">CPU Virtual Address</text>',
        '<line x1="264" y1="185" x2="326" y2="185" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="326" y="72" width="268" height="242" rx="12" fill="#1e1b4b" stroke="#8b5cf6" stroke-width="2"/>',
        '<text x="342" y="96" fill="#ddd6fe" font-size="12.5" font-weight="700">MMU Translation Hardware</text>',
        '<line x1="594" y1="185" x2="656" y2="185" stroke="#22c55e" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow-ok)"/>',
        '<rect x="656" y="72" width="244" height="242" rx="12" fill="#064e3b" stroke="#22c55e" stroke-width="2"/>',
        '<text x="672" y="96" fill="#86efac" font-size="12.5" font-weight="700">Physical RAM / Swap</text>',
    ]
    if ptype == "vm_policy":
        mem = hw.get("memory", [])
        parts.append(f'<text x="40" y="152" fill="#fff" font-size="14" font-weight="700">Access Page: {_esc(hw.get("addr", "-"))}</text>')
        parts.append(f'<text x="40" y="180" fill="#93c5fd" font-size="12">Policy: {_esc(hw.get("policy", "LRU"))}</text>')
        parts.append('<circle cx="460" cy="182" r="54" fill="#0f172a" stroke="#a78bfa" stroke-width="2"/>')
        parts.append(f'<text x="460" y="176" text-anchor="middle" fill="#4ade80" font-size="13" font-weight="700">Hits: {hw.get("hits", 0)}</text>')
        parts.append(f'<text x="460" y="200" text-anchor="middle" fill="#fbbf24" font-size="13" font-weight="700">Misses: {hw.get("misses", 0)}</text>')
        for idx, pg in enumerate(mem[:5]):
            parts.append(f'<rect x="672" y="{112 + idx * 34}" width="212" height="26" rx="5" fill="#047857" stroke="#34d399"/>')
            parts.append(f'<text x="778" y="{129 + idx * 34}" text-anchor="middle" fill="#fff" font-size="12">Frame {idx}: Page {pg}</text>')
    else:
        va = hw.get("vaddr") or hw.get("va") or "-"
        pa = hw.get("paddr") or hw.get("pa") or "-"
        parts.append(f'<rect x="36" y="124" width="212" height="44" rx="7" fill="#1e3a8a"/><text x="142" y="151" text-anchor="middle" fill="#fff" font-size="13" font-weight="700">VA: {_esc(va)}</text>')
        mmu_top_lbl = (
            f"Check VA < Limit ({hw.get('limit')})"
            if "limit" in hw
            else f"PDBR[{hw.get('pid', 0)}] = {hw.get('pdbr', 0)} | PDE={hw.get('pde_bits', '-')}"
        )
        mmu_bot_lbl = (
            f"+ Base ({hw.get('base')})"
            if "base" in hw
            else f"PTE={hw.get('pte_bits', '-')} | PFN={hw.get('pfn', '-')} | Off={hw.get('offset', '-')}"
        )
        parts.append(f'<rect x="342" y="116" width="234" height="44" rx="7" fill="#312e81"/><text x="459" y="143" text-anchor="middle" fill="#e0e7ff" font-size="11.5">{_esc(mmu_top_lbl)}</text>')
        parts.append(f'<rect x="342" y="178" width="234" height="44" rx="7" fill="#312e81"/><text x="459" y="205" text-anchor="middle" fill="#86efac" font-size="11.5">{_esc(mmu_bot_lbl)}</text>')
        parts.append(f'<rect x="672" y="140" width="212" height="54" rx="8" fill="#047857"/><text x="778" y="172" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">PA: {_esc(pa)}</text>')
    return "\n".join(parts)


def _render_generic_operation(peripheral: str, hw: dict[str, Any], progress: float) -> str:
    """Rich operational diagram for concurrency, file systems, and distributed RPCs."""
    boxes = [
        {"label": "Initiator / Client / Thread", "x": 28, "y": 94, "w": 235, "h": 182, "fill": "#1e3a8a", "stroke": "#60a5fa"},
        {"label": "Controller / Lock / Protocol", "x": 342, "y": 94, "w": 235, "h": 182, "fill": "#312e81", "stroke": "#a78bfa"},
        {"label": "RAM / Disk / Server Store", "x": 656, "y": 94, "w": 235, "h": 182, "fill": "#064e3b", "stroke": "#34d399"},
    ]
    parts = []
    for i in range(2):
        x1 = boxes[i]["x"] + boxes[i]["w"]
        x2 = boxes[i + 1]["x"]
        parts.append(f'<line x1="{x1}" y1="185" x2="{x2}" y2="185" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>')
    for b in boxes:
        parts.append(f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" rx="12" fill="{b["fill"]}" stroke="{b["stroke"]}" stroke-width="2"/>')
        parts.append(f'<text x="{b["x"] + b["w"] / 2}" y="{b["y"] + 88}" text-anchor="middle" fill="#f8fafc" font-size="13" font-weight="700">{_esc(b["label"])}</text>')
    px = 145 + (773 - 145) * progress
    parts.append(f'<circle cx="{px:.1f}" cy="185" r="11" fill="#38bdf8" stroke="#ffffff" stroke-width="2.5"/>')
    if hw.get("hazard"):
        parts.append(f'<rect x="240" y="284" width="440" height="26" rx="6" fill="#7f1d1d" stroke="#ef4444"/><text x="460" y="301" text-anchor="middle" fill="#fecaca" font-size="12" font-weight="700">{_esc(hw["hazard"])}</text>')
    return "\n".join(parts)


def build_vectormation_scene_source(
    sim_id: str,
    title: str,
    peripheral: str,
    steps: list[dict[str, Any]],
) -> str:
    """Generate a rich, runnable VectorMation (`VectorMathAnim`) script tailored to the peripheral type."""
    duration = max(4.0, min(20.0, len(steps) * 0.45))
    step_labels = [
        (s.get("narration", {}).get("headline", f"Step {i}")).replace('"', "'")[:60]
        for i, s in enumerate(steps[:16])
    ]

    lines = [
        '"""Auto-generated VectorMation detailed hardware animation for OSTEP System Studio."""',
        "import math",
        "from vectormation.objects import *",
        "",
        "canvas = VectorMathAnim()",
        'canvas.set_background(fill="#0b1120")',
        "",
        f'header = Text("{title.replace(chr(34), chr(39))}", x=960, y=80, font_size=38, fill="#f8fafc")',
        "canvas.add(header)",
        "",
    ]

    if peripheral == "hdd_disk":
        lines.extend(
            [
                "platter_outer = Circle(r=260, cx=1320, cy=540, fill='#0f172a', stroke='#38bdf8', stroke_width=5)",
                "platter_mid = Circle(r=180, cx=1320, cy=540, fill='none', stroke='#475569', stroke_width=3)",
                "platter_inner = Circle(r=100, cx=1320, cy=540, fill='none', stroke='#475569', stroke_width=3)",
                "spindle = Circle(r=32, cx=1320, cy=540, fill='#1e293b', stroke='#94a3b8', stroke_width=3)",
                "sector_dot = Dot(cx=1560, cy=540, r=14, fill='#818cf8')",
                f"sector_dot.c.rotate_around(0, {duration:.1f}, (1320, 540), 720)",
                "arm_head = Dot(cx=1060, cy=540, r=16, fill='#f59e0b')",
                f"arm_head.c.set(0, {duration:.1f}, lambda t: (1060 + 140 * abs(math.sin(t * 1.4)), 540))",
                "queue_box = Rectangle(width=460, height=340, x=180, y=370, fill='#111827', stroke='#3b82f6', stroke_width=4, rx=20)",
                "queue_lbl = Text('Disk Request Queue & Seek Scheduler', x=410, y=540, font_size=24, fill='#93c5fd')",
                "canvas.add(platter_outer, platter_mid, platter_inner, spindle, sector_dot, arm_head, queue_box, queue_lbl)",
            ]
        )
    elif peripheral == "ssd_ftl":
        lines.extend(
            [
                "ftl_box = Rectangle(width=440, height=440, x=160, y=320, fill='#064e3b', stroke='#34d399', stroke_width=4, rx=20)",
                "ftl_lbl = Text('FTL Mapping RAM + GC Engine', x=380, y=540, font_size=24, fill='#ecfdf5')",
                "canvas.add(ftl_box, ftl_lbl)",
                "for b in range(4):",
                "    blk = Rectangle(width=180, height=340, x=760 + b * 220, y=370, fill='#1e293b', stroke='#f59e0b', stroke_width=3, rx=14)",
                "    lbl = Text(f'NAND Block {b}', x=850 + b * 220, y=410, font_size=20, fill='#fde68a')",
                "    canvas.add(blk, lbl)",
                "write_pkt = Dot(cx=600, cy=540, r=18, fill='#38bdf8')",
                f"write_pkt.c.set(0, {duration:.1f}, lambda t: (600 + 860 * ((t % 2.0) / 2.0), 540))",
                "canvas.add(write_pkt)",
            ]
        )
    elif peripheral.startswith("vm_"):
        lines.extend(
            [
                "cpu_va = Rectangle(width=360, height=260, x=160, y=400, fill='#1e3a8a', stroke='#60a5fa', stroke_width=4, rx=18)",
                "mmu_alu = Circle(r=160, cx=960, cy=530, fill='#312e81', stroke='#a78bfa', stroke_width=4)",
                "ram_pa = Rectangle(width=360, height=260, x=1400, y=400, fill='#064e3b', stroke='#34d399', stroke_width=4, rx=18)",
                "bus = Line(start=(520, 530), end=(1400, 530), stroke='#38bdf8', stroke_width=5)",
                "addr_pkt = Dot(cx=340, cy=530, r=18, fill='#38bdf8')",
                f"addr_pkt.c.set(0, {duration:.1f}, lambda t: (340 + 1240 * ((t % 2.0) / 2.0), 530))",
                "canvas.add(bus, cpu_va, mmu_alu, ram_pa, addr_pkt)",
            ]
        )
    else:
        lines.extend(
            [
                "stage_a = Rectangle(width=380, height=280, x=160, y=400, fill='#1e3a8a', stroke='#60a5fa', stroke_width=4, rx=20)",
                "stage_b = Rectangle(width=380, height=280, x=770, y=400, fill='#312e81', stroke='#a78bfa', stroke_width=4, rx=20)",
                "stage_c = Rectangle(width=380, height=280, x=1380, y=400, fill='#064e3b', stroke='#34d399', stroke_width=4, rx=20)",
                "bus_line = Line(start=(540, 540), end=(1380, 540), stroke='#38bdf8', stroke_width=6)",
                "pkt = Dot(cx=350, cy=540, r=20, fill='#38bdf8')",
                f"pkt.c.set(0, {duration:.1f}, lambda t: (350 + 1220 * ((t % 2.0) / 2.0), 540))",
                "canvas.add(bus_line, stage_a, stage_b, stage_c, pkt)",
            ]
        )

    if step_labels:
        lines.extend(
            [
                "",
                f"STEPS = {step_labels!r}",
                'caption = Text(STEPS[0], x=960, y=960, font_size=26, fill="#93c5fd")',
                "canvas.add(caption)",
            ]
        )

    lines.extend(["", 'if __name__ == "__main__":', f"    canvas.show(end={duration:.1f})"])
    return "\n".join(lines) + "\n"


def render_declarative_svg_storyboard(
    title: str,
    peripheral: str,
    steps: list[dict[str, Any]],
    active_step: int = 0,
) -> str:
    """Render detailed operational VectorMation SVG frame synchronized with the current step."""
    total = max(1, len(steps))
    clamped = max(0, min(active_step, total - 1))
    progress = clamped / max(1, total - 1) if total > 1 else 0.5
    curr_step = steps[clamped] if steps and clamped < len(steps) else {}
    hw = curr_step.get("hardware", {"type": peripheral})
    nar = curr_step.get("narration", {})

    if peripheral == "hdd_disk":
        body = _render_hdd_operation(hw, progress)
    elif peripheral == "ssd_ftl":
        body = _render_ssd_operation(hw, progress)
    elif peripheral == "raid_array":
        body = _render_raid_operation(hw, progress)
    elif peripheral == "cpu_process":
        body = _render_cpu_operation(hw, progress)
    elif peripheral.startswith("vm_"):
        body = _render_vm_operation(hw, progress)
    else:
        body = _render_generic_operation(peripheral, hw, progress)

    narration = nar.get("visual_equivalent") or nar.get("hardware_delta", "") or nar.get("headline", "")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 356" class="vm-storyboard-svg">'
        + _svg_defs()
        + '<rect x="0" y="0" width="920" height="356" rx="14" fill="#070d19"/>'
        + f'<text x="20" y="26" fill="#e2e8f0" font-size="14" font-weight="700" font-family="Segoe UI, sans-serif">{_esc(title)} — Detailed VectorMation Hardware Flow</text>'
        + _telemetry_strip(nar)
        + body
        + f'<text x="20" y="338" fill="#93c5fd" font-size="11.5" font-family="Segoe UI, sans-serif">Step {clamped + 1}/{total}: {_esc(narration[:110])}</text>'
        + "</svg>"
    )


def generate_vectormation_bundle(
    sim_id: str,
    title: str,
    peripheral: str,
    steps: list[dict[str, Any]],
) -> dict[str, Any]:
    """Produce VectorMation scene script, package availability status, and detailed SVG storyboard."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    scene_path = CACHE_DIR / f"vm_{sim_id}.py"
    scene_source = build_vectormation_scene_source(sim_id, title, peripheral, steps)
    scene_path.write_text(scene_source, encoding="utf-8")

    vectormation_installed = importlib.util.find_spec("vectormation") is not None
    last_idx = max(0, len(steps) - 1)
    svg_preview = render_declarative_svg_storyboard(title, peripheral, steps, active_step=last_idx)
    return {
        "vectormation_available": vectormation_installed,
        "scene_script_path": str(scene_path),
        "scene_source": scene_source,
        "svg_preview": svg_preview,
    }
