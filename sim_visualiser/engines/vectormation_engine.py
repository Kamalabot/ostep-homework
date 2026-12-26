"""VectorMation detailed operational animation generator & Stack/Heap Data-Flow SVG storyboard engine."""

from __future__ import annotations

import html
import importlib.util
import logging
import math
from typing import Any, Callable

from sim_visualiser.config import CACHE_DIR

logger = logging.getLogger("sim_visualiser.engines.vectormation")


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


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
    """Render live Stack/Call, Heap/Memory Lookup, and State Transition pills across top of SVG."""
    calls = nar.get("calls_highlighted", [])
    reads = nar.get("memory_reads", [])
    writes = nar.get("memory_writes", [])
    trans = nar.get("state_transition", "")
    df = nar.get("data_flow", {})
    frames = df.get("stack_frames", [])

    stack_path = " → ".join(f["name"] for f in frames[-3:]) if frames else (calls[0] if calls else "Main Script")
    if calls and not frames:
        stack_path = calls[0]
    mem_txt = (
        f"READ {reads[0]['target']}={reads[0]['value']}"
        if reads
        else (f"WRITE {writes[0]['target']}={writes[0]['new']}" if writes else df.get("operation", {}).get("label", "Step Update"))
    )

    return (
        f'<rect x="20" y="38" width="310" height="26" rx="6" fill="#312e81" stroke="#818cf8"/>'
        f'<text x="30" y="55" fill="#e0e7ff" font-size="10.5" font-weight="600">Stack: {_esc(stack_path[:40])}</text>'
        f'<rect x="340" y="38" width="330" height="26" rx="6" fill="#064e3b" stroke="#34d399"/>'
        f'<text x="350" y="55" fill="#ecfdf5" font-size="10.5" font-weight="600">Flow: {_esc(mem_txt[:42])}</text>'
        f'<rect x="680" y="38" width="240" height="26" rx="6" fill="#0c4a6e" stroke="#38bdf8"/>'
        f'<text x="690" y="55" fill="#e0f2fe" font-size="10.5" font-weight="600">State: {_esc((trans or "STEP")[:28])}</text>'
    )


def _render_hdd_operation(hw: dict[str, Any], progress: float) -> str:
    cx, cy = 650, 200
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
        '<rect x="20" y="72" width="340" height="246" rx="12" fill="#0f172a" stroke="#334155" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Disk Scheduler ({_esc(hw.get("policy", "FIFO"))})</text>',
        f'<rect x="36" y="108" width="308" height="36" rx="8" fill="#1e293b" stroke="{sc}" stroke-width="2"/>',
        f'<text x="48" y="131" fill="#f8fafc" font-size="12" font-weight="700">Phase: {state_labels.get(state, "ACTIVE")} (Blk {hw.get("current_block", "-")})</text>',
        f'<rect x="36" y="156" width="95" height="26" rx="5" fill="{"#78350f" if state == 1 else "#1e293b"}" stroke="#f59e0b"/><text x="83" y="173" text-anchor="middle" fill="#fde68a" font-size="10.5">1. SEEK</text>',
        f'<rect x="142" y="156" width="95" height="26" rx="5" fill="{"#0c4a6e" if state == 2 else "#1e293b"}" stroke="#38bdf8"/><text x="189" y="173" text-anchor="middle" fill="#bae6fd" font-size="10.5">2. ROTATE</text>',
        f'<rect x="248" y="156" width="95" height="26" rx="5" fill="{"#064e3b" if state == 3 else "#1e293b"}" stroke="#22c55e"/><text x="295" y="173" text-anchor="middle" fill="#bbf7d0" font-size="10.5">3. XFER</text>',
        f'<text x="36" y="212" fill="#fbbf24" font-size="11.5">Seek: {hw.get("seek_total", 0):.0f} | Rotate: {hw.get("rot_total", 0):.0f} | Xfer: {hw.get("xfer_total", 0):.0f}</text>',
        f'<text x="36" y="238" fill="#cbd5e1" font-size="11">Queue: {_esc(str(hw.get("queue", []))[:40])}</text>',
        f'<line x1="360" y1="200" x2="{head_x:.1f}" y2="{cy}" stroke="{sc}" stroke-width="2.5" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        f'<circle cx="{cx}" cy="{cy}" r="118" fill="url(#platterGrad)" stroke="#475569" stroke-width="2.5"/>',
    ]

    for idx, r in enumerate([110, 88, 66, 44]):
        is_sel = idx == round(track)
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{"#38bdf8" if is_sel else "#334155"}" stroke-width="{"2.6" if is_sel else "1.2"}"/>'
        )
    for s_idx in range(12):
        sa = math.radians(s_idx * 30 + angle_deg)
        x1, y1 = cx + math.cos(sa) * 40, cy + math.sin(sa) * 40
        x2, y2 = cx + math.cos(sa) * 114, cy + math.sin(sa) * 114
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1e293b" stroke-width="1.2"/>')

    sx, sy = cx + math.cos(rad) * 106, cy + math.sin(rad) * 106
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    parts.append(f'<line x1="{cx}" y1="{cy}" x2="{sx:.1f}" y2="{sy:.1f}" stroke="#818cf8" stroke-width="2.5"/>')
    parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5.5" fill="#38bdf8"/>')
    parts.append(f'<line x1="455" y1="296" x2="{head_x:.1f}" y2="{cy}" stroke="#f59e0b" stroke-width="7.5" stroke-linecap="round"/>')
    parts.append('<circle cx="455" cy="296" r="13" fill="#475569" stroke="#e2e8f0" stroke-width="2"/>')
    parts.append(f'<rect x="{head_x - 8:.1f}" y="{cy - 8}" width="16" height="16" rx="4" fill="{sc}" stroke="#ffffff" stroke-width="2"/>')
    return "\n".join(parts)


def _render_ssd_operation(hw: dict[str, Any], _progress: float) -> str:
    blocks = hw.get("blocks", []) or [{"block_id": i, "pages": ["ERASED"] * 4} for i in range(4)]
    fmap = hw.get("forward_map", {})
    gc_count = hw.get("gc_count", 0)
    parts = [
        '<rect x="20" y="72" width="280" height="246" rx="12" fill="#0f172a" stroke="#22c55e" stroke-width="2"/>',
        '<text x="36" y="96" fill="#86efac" font-size="12.5" font-weight="700">SSD Controller (FTL RAM Table)</text>',
        '<rect x="36" y="108" width="248" height="44" rx="7" fill="#064e3b" stroke="#34d399"/>',
        f'<text x="46" y="127" fill="#ecfdf5" font-size="11.5" font-weight="700">Cursor: Blk {hw.get("current_block", 0)} Pg {hw.get("current_page", 0)} | GC: {gc_count}</text>',
        f'<text x="46" y="145" fill="#a7f3d0" font-size="10.5">Reads:{hw.get("reads_phys", 0)} Prog:{hw.get("programs_phys", 0)} Erase:{hw.get("erases_phys", 0)}</text>',
    ]
    for i, (lpa, ppa) in enumerate(list(fmap.items())[:7]):
        parts.append(
            f'<text x="40" y="{174 + i * 20}" fill="#cbd5e1" font-size="11" font-family="Consolas, monospace">LBA {lpa} ──► Flash Page {ppa}</text>'
        )

    parts.append('<line x1="300" y1="168" x2="358" y2="168" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>')
    parts.append('<text x="329" y="156" text-anchor="middle" fill="#7dd3fc" font-size="10">Program</text>')
    if gc_count > 0:
        parts.append('<line x1="358" y1="242" x2="300" y2="242" stroke="#f59e0b" stroke-width="2.5" stroke-dasharray="5 3" marker-end="url(#vm-arrow-warn)"/>')
        parts.append('<text x="329" y="232" text-anchor="middle" fill="#fde68a" font-size="10">GC Erase</text>')

    parts.append('<rect x="358" y="72" width="562" height="246" rx="12" fill="#0f172a" stroke="#f59e0b" stroke-width="2"/>')
    parts.append('<text x="374" y="96" fill="#fde68a" font-size="12.5" font-weight="700">NAND Flash Blocks (Green=Valid, Red=Invalid/Stale, Gray=Erased)</text>')

    for b_idx, blk in enumerate(blocks[:8]):
        bx = 374 + (b_idx % 4) * 134
        by = 110 + (b_idx // 4) * 98
        is_curr = b_idx == hw.get("current_block", -1)
        parts.append(
            f'<rect x="{bx}" y="{by}" width="122" height="86" rx="8" fill="#1e293b" stroke="{"#38bdf8" if is_curr else "#475569"}" stroke-width="{"2.4" if is_curr else "1.4"}"/>'
        )
        parts.append(f'<text x="{bx + 8}" y="{by + 16}" fill="#e2e8f0" font-size="11" font-weight="700">Block {blk.get("block_id", b_idx)}{" ★" if is_curr else ""}</text>')
        for p_idx, st in enumerate(blk.get("pages", [])[:12]):
            px = bx + 8 + (p_idx % 4) * 27
            py = by + 24 + (p_idx // 4) * 19
            st_l = str(st).lower()
            fill = "#16a34a" if ("valid" in st_l and "in" not in st_l) or st == 1 else ("#dc2626" if "invalid" in st_l or st == 2 else "#334155")
            parts.append(f'<rect x="{px}" y="{py}" width="22" height="15" rx="3" fill="{fill}" stroke="#94a3b8" stroke-width="0.6"/>')
    return "\n".join(parts)


def _render_raid_operation(hw: dict[str, Any], _progress: float) -> str:
    level = int(hw.get("level", 0) or 0)
    disks = hw.get("disks", []) or [{"id": i, "curr_addr": 0, "count_io": 0} for i in range(4)]
    parts = [
        '<rect x="20" y="72" width="250" height="246" rx="12" fill="#0f172a" stroke="#8b5cf6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#c4b5fd" font-size="12.5" font-weight="700">RAID-{level} Controller</text>',
        '<circle cx="145" cy="182" r="46" fill="#312e81" stroke="#a78bfa" stroke-width="2.5"/>',
        f'<text x="145" y="178" text-anchor="middle" fill="#ffffff" font-size="22" font-weight="700">{"⊕" if level >= 4 else "⇄"}</text>',
        f'<text x="145" y="200" text-anchor="middle" fill="#ddd6fe" font-size="11">{"XOR Parity ALU" if level >= 4 else ("Mirror Fanout" if level == 1 else "Stripe Splitter")}</text>',
        f'<text x="145" y="256" text-anchor="middle" fill="#94a3b8" font-size="11">Op: {_esc(hw.get("active_op", "IO"))} | Disk {_esc(hw.get("active_disk", "-"))}</text>',
        '<line x1="270" y1="190" x2="332" y2="190" stroke="#a78bfa" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="332" y="72" width="588" height="246" rx="12" fill="#0f172a" stroke="#0284c7" stroke-width="2"/>',
        f'<text x="348" y="96" fill="#7dd3fc" font-size="12.5" font-weight="700">Physical Storage Array ({len(disks)} Drives)</text>',
    ]
    for idx, d in enumerate(disks[:5]):
        dx = 348 + idx * 112
        is_p = level == 4 and idx == len(disks) - 1
        is_act = hw.get("active_disk") == d.get("id", idx)
        parts.append(
            f'<rect x="{dx}" y="114" width="100" height="182" rx="9" fill="#1e293b" stroke="{"#22c55e" if is_act else ("#f59e0b" if is_p else "#38bdf8")}" stroke-width="2"/>'
        )
        parts.append(f'<text x="{dx + 50}" y="136" text-anchor="middle" fill="#f8fafc" font-size="12" font-weight="700">Disk {d.get("id", idx)}{" [P]" if is_p else ""}</text>')
        parts.append(f'<circle cx="{dx + 50}" cy="186" r="27" fill="#0f172a" stroke="#64748b" stroke-width="2"/>')
        parts.append(f'<circle cx="{dx + 50}" cy="186" r="6" fill="{"#f59e0b" if is_p else "#38bdf8"}"/>')
        parts.append(f'<text x="{dx + 50}" y="242" text-anchor="middle" fill="#cbd5e1" font-size="11">Track: {d.get("curr_addr", 0)}</text>')
        parts.append(f'<text x="{dx + 50}" y="264" text-anchor="middle" fill="#86efac" font-size="11">IOs: {d.get("count_io", 0)}</text>')
    return "\n".join(parts)


def _render_cpu_operation(hw: dict[str, Any], _progress: float) -> str:
    procs = hw.get("processes", [])
    curr = hw.get("curr_proc", -1)
    running = next((p for p in procs if p.get("pid") == curr or p.get("state") == "RUNNING"), None)
    ready = [p for p in procs if p.get("state") == "READY"]
    waiting = [p for p in procs if p.get("state") == "WAITING"]

    parts = [
        '<rect x="20" y="72" width="240" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">RAM Ready Queue ({len(ready)})</text>',
        '<rect x="334" y="72" width="272" height="246" rx="12" fill="#0c4a6e" stroke="#38bdf8" stroke-width="2.5"/>',
        '<text x="470" y="96" text-anchor="middle" fill="#e0f2fe" font-size="12.5" font-weight="700">CPU Core (Fetch → Decode → Exec)</text>',
        '<rect x="680" y="72" width="240" height="246" rx="12" fill="#1c1917" stroke="#f59e0b" stroke-width="2"/>',
        f'<text x="696" y="96" fill="#fde68a" font-size="12.5" font-weight="700">Peripheral I/O Bay ({len(waiting)})</text>',
        f'<line x1="260" y1="168" x2="334" y2="168" stroke="{"#38bdf8" if running else "#475569"}" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        f'<line x1="606" y1="168" x2="680" y2="168" stroke="{"#f59e0b" if waiting else "#475569"}" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow-warn)"/>',
    ]
    for i, p in enumerate(ready[:4]):
        parts.append(f'<rect x="36" y="{114 + i * 44}" width="208" height="34" rx="7" fill="#1e3a8a" stroke="#60a5fa"/>')
        parts.append(f'<text x="46" y="{135 + i * 44}" fill="#fff" font-size="11.5">PID {p.get("pid")} • {p.get("next_op")} ({p.get("pc")}/{p.get("total")})</text>')

    if running:
        parts.append('<rect x="358" y="120" width="224" height="114" rx="10" fill="#0284c7" stroke="#bae6fd" stroke-width="2"/>')
        parts.append(f'<text x="470" y="154" text-anchor="middle" fill="#ffffff" font-size="16" font-weight="700">PID {running.get("pid")} RUNNING</text>')
        parts.append(f'<text x="470" y="182" text-anchor="middle" fill="#e0f2fe" font-size="12">Op: {_esc(running.get("next_op"))}</text>')
        parts.append(f'<text x="470" y="206" text-anchor="middle" fill="#bae6fd" font-size="11">PC: {running.get("pc")}/{running.get("total")}</text>')
    else:
        parts.append('<text x="470" y="184" text-anchor="middle" fill="#94a3b8" font-size="13">CPU Idle / Interrupt Pending</text>')

    for i, p in enumerate(waiting[:4]):
        parts.append(f'<rect x="696" y="{114 + i * 44}" width="208" height="34" rx="7" fill="#78350f" stroke="#fbbf24"/>')
        parts.append(f'<text x="706" y="{135 + i * 44}" fill="#fef3c7" font-size="11.5">PID {p.get("pid")} waiting on Disk</text>')
    return "\n".join(parts)


def _render_cpu_sched_operation(hw: dict[str, Any], _progress: float) -> str:
    jobs = hw.get("joblist", []) or []
    policy = hw.get("policy", "FIFO")
    curr_job = hw.get("curr_job")
    winner = hw.get("winner")
    curr_time = hw.get("curr_time", 0)
    parts = [
        '<rect x="20" y="72" width="320" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Job Queue ({_esc(policy)} Policy)</text>',
        '<rect x="372" y="72" width="248" height="246" rx="12" fill="#0c4a6e" stroke="#38bdf8" stroke-width="2"/>',
        f'<text x="496" y="96" text-anchor="middle" fill="#e0f2fe" font-size="12.5" font-weight="700">Scheduler Dispatch (t={_esc(curr_time)})</text>',
        '<rect x="650" y="72" width="270" height="246" rx="12" fill="#064e3b" stroke="#22c55e" stroke-width="2"/>',
        '<text x="666" y="96" fill="#86efac" font-size="12.5" font-weight="700">Job Metrics (Wait / Turnaround)</text>',
        '<line x1="340" y1="190" x2="372" y2="190" stroke="#38bdf8" stroke-width="3" marker-end="url(#vm-arrow)"/>',
        '<line x1="620" y1="190" x2="650" y2="190" stroke="#22c55e" stroke-width="3" marker-end="url(#vm-arrow-ok)"/>',
    ]
    for i, j in enumerate(jobs[:6]):
        jid = j[0] if isinstance(j, list) and j else i
        jlen = j[1] if isinstance(j, list) and len(j) > 1 else "?"
        tix = f" ({j[2]} tix)" if isinstance(j, list) and len(j) > 2 else ""
        active = str(jid) == str(curr_job)
        parts.append(f'<rect x="36" y="{112 + i * 32}" width="288" height="26" rx="6" fill="{"#0284c7" if active else "#1e293b"}" stroke="{"#7dd3fc" if active else "#475569"}"/>')
        parts.append(f'<text x="48" y="{129 + i * 32}" fill="#f8fafc" font-size="11.5">Job {jid}: length={jlen}{_esc(tix)}{" ◄ ACTIVE" if active else ""}</text>')

    parts.append('<circle cx="496" cy="180" r="52" fill="#1e1b4b" stroke="#818cf8" stroke-width="2.5"/>')
    parts.append(f'<text x="496" y="174" text-anchor="middle" fill="#fff" font-size="15" font-weight="700">Job {_esc(curr_job if curr_job is not None else "-")}</text>')
    parts.append(f'<text x="496" y="196" text-anchor="middle" fill="#93c5fd" font-size="11">{f"Ticket #{winner}" if winner is not None else f"Clock {curr_time}"}</text>')

    wait_map = hw.get("wait", {}) if isinstance(hw.get("wait"), dict) else {}
    turn_map = hw.get("turnaround", {}) if isinstance(hw.get("turnaround"), dict) else {}
    for idx, k in enumerate(list(wait_map.keys())[:6]):
        parts.append(f'<text x="666" y="{126 + idx * 28}" fill="#ecfdf5" font-size="11.5" font-family="Consolas, monospace">Job {k}: wait={wait_map.get(k, 0)} turn={turn_map.get(k, 0)}</text>')
    return "\n".join(parts)


def _render_cpu_fork_operation(hw: dict[str, Any], _progress: float) -> str:
    procs = hw.get("procs", []) or []
    parts = [
        '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Process Hierarchy ({len(procs)} Processes | Root: {_esc(hw.get("root", "a"))})</text>',
    ]
    for idx, p in enumerate(procs[:12]):
        px = 38 + (idx % 4) * 218
        py = 112 + (idx // 4) * 66
        exited = p.get("exited", False)
        parts.append(f'<rect x="{px}" y="{py}" width="198" height="52" rx="8" fill="{"#334155" if exited else "#1e3a8a"}" stroke="{"#f59e0b" if exited else "#60a5fa"}" stroke-width="1.8"/>')
        parts.append(f'<text x="{px + 12}" y="{py + 22}" fill="#fff" font-size="12.5" font-weight="700">PID "{_esc(p.get("name"))}"{" [EXITED]" if exited else ""}</text>')
        parts.append(f'<text x="{px + 12}" y="{py + 40}" fill="#bfdbfe" font-size="10.5">Parent: {_esc(p.get("parent") or "ROOT")} | Kids: {len(p.get("children", []))}</text>')
    return "\n".join(parts)


def _render_cpu_mlfq_operation(hw: dict[str, Any], _progress: float) -> str:
    queues = hw.get("queues", {})
    parts = [
        '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#8b5cf6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#c4b5fd" font-size="12.5" font-weight="700">MLFQ Priority Queues (t={hw.get("curr_time", 0)} | Active Job: {_esc(hw.get("curr_job", "-"))})</text>',
    ]
    for idx, (qname, items) in enumerate(list(queues.items())[:4]):
        qy = 110 + idx * 50
        parts.append(f'<rect x="36" y="{qy}" width="868" height="42" rx="7" fill="#1e293b" stroke="#6366f1"/>')
        parts.append(f'<text x="50" y="{qy + 26}" fill="#ddd6fe" font-size="12" font-weight="700">{_esc(qname)}</text>')
        for ji, jid in enumerate((items or [])[:10]):
            parts.append(f'<rect x="{145 + ji * 72}" y="{qy + 8}" width="62" height="26" rx="5" fill="#0284c7" stroke="#7dd3fc"/>')
            parts.append(f'<text x="{176 + ji * 72}" y="{qy + 25}" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">Job {_esc(jid)}</text>')
    return "\n".join(parts)


def _render_cpu_multi_operation(hw: dict[str, Any], _progress: float) -> str:
    cpus = hw.get("cpus", []) or []
    parts = [
        '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#0284c7" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#7dd3fc" font-size="12.5" font-weight="700">Multi-CPU Cores &amp; Cache Affinity ({len(cpus)} CPUs)</text>',
    ]
    for idx, c in enumerate(cpus[:4]):
        cx = 38 + idx * 218
        parts.append(f'<rect x="{cx}" y="112" width="200" height="190" rx="9" fill="#1e293b" stroke="#38bdf8" stroke-width="1.8"/>')
        parts.append(f'<text x="{cx + 100}" y="136" text-anchor="middle" fill="#f8fafc" font-size="13" font-weight="700">CPU {c.get("cpu_id")}</text>')
        parts.append(f'<rect x="{cx + 14}" y="150" width="172" height="44" rx="6" fill="#0369a1"/><text x="{cx + 100}" y="177" text-anchor="middle" fill="#fff" font-size="12">Running: {_esc(c.get("running") or "IDLE")}</text>')
        parts.append(f'<text x="{cx + 16}" y="220" fill="#86efac" font-size="11" font-weight="700">Warm Cache:</text>')
        parts.append(f'<text x="{cx + 16}" y="242" fill="#cbd5e1" font-size="10.5">{_esc(str(c.get("cache_contents", []))[:26])}</text>')
    return "\n".join(parts)


def _render_vm_operation(hw: dict[str, Any], _progress: float) -> str:
    ptype = hw.get("type", "")
    parts = [
        '<rect x="20" y="72" width="248" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        '<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">CPU Virtual Address</text>',
        '<line x1="268" y1="188" x2="332" y2="188" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="332" y="72" width="276" height="246" rx="12" fill="#1e1b4b" stroke="#8b5cf6" stroke-width="2"/>',
        '<text x="348" y="96" fill="#ddd6fe" font-size="12.5" font-weight="700">MMU / Memory Hardware</text>',
        '<line x1="608" y1="188" x2="672" y2="188" stroke="#22c55e" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow-ok)"/>',
        '<rect x="672" y="72" width="248" height="246" rx="12" fill="#064e3b" stroke="#22c55e" stroke-width="2"/>',
        '<text x="688" y="96" fill="#86efac" font-size="12.5" font-weight="700">Physical RAM / Swap</text>',
    ]
    if ptype == "vm_policy":
        mem = hw.get("memory", [])
        parts.append(f'<text x="40" y="152" fill="#fff" font-size="14" font-weight="700">Access Page: {_esc(hw.get("addr", "-"))}</text>')
        parts.append(f'<text x="40" y="180" fill="#93c5fd" font-size="12">Policy: {_esc(hw.get("policy", "LRU"))}</text>')
        parts.append('<circle cx="470" cy="186" r="54" fill="#0f172a" stroke="#a78bfa" stroke-width="2"/>')
        parts.append(f'<text x="470" y="180" text-anchor="middle" fill="#4ade80" font-size="13" font-weight="700">Hits: {hw.get("hits", 0)}</text>')
        parts.append(f'<text x="470" y="204" text-anchor="middle" fill="#fbbf24" font-size="13" font-weight="700">Misses: {hw.get("misses", 0)}</text>')
        for idx, pg in enumerate(mem[:5]):
            parts.append(f'<rect x="688" y="{112 + idx * 34}" width="216" height="26" rx="5" fill="#047857" stroke="#34d399"/>')
            parts.append(f'<text x="796" y="{129 + idx * 34}" text-anchor="middle" fill="#fff" font-size="12">Frame {idx}: Page {pg}</text>')
    elif ptype == "vm_seg":
        va = hw.get("vaddr", "-")
        pa = hw.get("paddr", "-")
        seg = hw.get("seg", "-")
        parts.append(f'<rect x="36" y="124" width="216" height="44" rx="7" fill="#1e3a8a"/><text x="144" y="151" text-anchor="middle" fill="#fff" font-size="13" font-weight="700">VA: {_esc(va)} (Seg {_esc(seg)})</text>')
        parts.append(f'<rect x="348" y="116" width="244" height="44" rx="7" fill="#312e81"/><text x="470" y="143" text-anchor="middle" fill="#e0e7ff" font-size="11.5">Seg0 Base={hw.get("base0")} Len={hw.get("len0")}</text>')
        parts.append(f'<rect x="348" y="178" width="244" height="44" rx="7" fill="#312e81"/><text x="470" y="205" text-anchor="middle" fill="#86efac" font-size="11.5">Seg1 Base={hw.get("base1")} Len={hw.get("len1")}</text>')
        parts.append(f'<rect x="688" y="140" width="216" height="54" rx="8" fill="#047857"/><text x="796" y="172" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">PA: {_esc(pa)}</text>')
    elif ptype == "vm_malloc":
        free = hw.get("freelist", [])
        alloc = hw.get("allocated", {})
        parts.append(f'<text x="40" y="146" fill="#fff" font-size="13" font-weight="700">Req: {_esc(hw.get("req_size", "-"))} B</text>')
        parts.append(f'<text x="40" y="176" fill="#93c5fd" font-size="11.5">Policy: {_esc(hw.get("policy"))}</text>')
        parts.append(f'<text x="348" y="146" fill="#e0e7ff" font-size="12">Allocated Blocks: {len(alloc)}</text>')
        parts.append(f'<text x="348" y="176" fill="#86efac" font-size="12">Free Holes: {len(free)}</text>')
        for i, f in enumerate(free[:4]):
            parts.append(f'<text x="688" y="{128 + i * 28}" fill="#a7f3d0" font-size="11.5">Free@{f.get("addr")}: {f.get("size")}B</text>')
    else:
        va = hw.get("vaddr") if hw.get("vaddr") is not None else hw.get("va", "-")
        pa = hw.get("paddr") if hw.get("paddr") is not None else hw.get("pa", "-")
        parts.append(f'<rect x="36" y="124" width="216" height="44" rx="7" fill="#1e3a8a"/><text x="144" y="151" text-anchor="middle" fill="#fff" font-size="13" font-weight="700">VA: {_esc(va)}</text>')
        if "limit" in hw:
            mmu_top_lbl = f"Check VA < Limit ({hw.get('limit')})"
            mmu_bot_lbl = f"+ Base ({hw.get('base')})"
        elif ptype == "vm_paging":
            mmu_top_lbl = f"VPN={hw.get('vpn', '-')} | Off={hw.get('offset', '-')}"
            mmu_bot_lbl = f"pt[VPN] -> PFN={hw.get('pfn', '-')}"
        else:
            mmu_top_lbl = f"PDBR[{hw.get('pid', 0)}] = {hw.get('pdbr', 0)} | PDE={hw.get('pde_bits', '-')}"
            mmu_bot_lbl = f"PTE={hw.get('pte_bits', '-')} | PFN={hw.get('pfn', '-')} | Off={hw.get('offset', '-')}"
        parts.append(f'<rect x="348" y="116" width="244" height="44" rx="7" fill="#312e81"/><text x="470" y="143" text-anchor="middle" fill="#e0e7ff" font-size="11.5">{_esc(mmu_top_lbl)}</text>')
        parts.append(f'<rect x="348" y="178" width="244" height="44" rx="7" fill="#312e81"/><text x="470" y="205" text-anchor="middle" fill="#86efac" font-size="11.5">{_esc(mmu_bot_lbl)}</text>')
        parts.append(f'<rect x="688" y="140" width="216" height="54" rx="8" fill="#047857"/><text x="796" y="172" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">PA: {_esc(pa)}</text>')
    return "\n".join(parts)


def _render_concurrency_operation(hw: dict[str, Any], _progress: float) -> str:
    threads = hw.get("threads", []) or []
    locks = hw.get("locks", {}) or {}
    mem = hw.get("shared") or hw.get("memory") or {}
    hazard = hw.get("hazard", "")
    parts = [
        '<rect x="20" y="72" width="460" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Thread Pipelines ({len(threads)})</text>',
        '<line x1="480" y1="190" x2="540" y2="190" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="540" y="72" width="380" height="246" rx="12" fill="#090e1a" stroke="#f59e0b" stroke-width="2"/>',
        '<text x="556" y="96" fill="#fde68a" font-size="12.5" font-weight="700">Locks, Registers &amp; Shared Memory</text>',
    ]
    for i, t in enumerate(threads[:4]):
        ty = 110 + i * 48
        parts.append(f'<rect x="36" y="{ty}" width="428" height="40" rx="7" fill="#1e293b" stroke="#38bdf8"/>')
        parts.append(f'<text x="48" y="{ty + 25}" fill="#f8fafc" font-size="11.5">T{t.get("tid")}: {_esc(t.get("state", "ACTIVE"))} | PC={t.get("pc", 0)} {_esc(t.get("op", ""))}</text>')
    ry = 122
    for lk, lv in list(locks.items())[:3]:
        parts.append(f'<text x="558" y="{ry}" fill="#ddd6fe" font-size="11.5">Lock {_esc(lk)}: {_esc(lv)}</text>')
        ry += 24
    for mk, mv in list(mem.items())[:5]:
        parts.append(f'<text x="558" y="{ry}" fill="#fde68a" font-size="11" font-family="Consolas, monospace">{_esc(mk)} = {_esc(mv)}</text>')
        ry += 22
    if hazard:
        parts.append(f'<rect x="240" y="294" width="460" height="24" rx="6" fill="#7f1d1d" stroke="#ef4444"/><text x="470" y="310" text-anchor="middle" fill="#fecaca" font-size="11.5" font-weight="700">⚠ {_esc(hazard)}</text>')
    return "\n".join(parts)


def _render_fs_operation(hw: dict[str, Any], _progress: float) -> str:
    ptype = hw.get("type", "")
    if ptype == "fs_checksum":
        return (
            '<rect x="20" y="72" width="320" height="246" rx="12" fill="#0f172a" stroke="#3b82f6" stroke-width="2"/>'
            f'<text x="36" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">Input Bytes: {_esc(str(hw.get("values", []))[:34])}</text>'
            '<line x1="340" y1="190" x2="410" y2="190" stroke="#22c55e" stroke-width="3" marker-end="url(#vm-arrow-ok)"/>'
            '<rect x="410" y="72" width="510" height="246" rx="12" fill="#064e3b" stroke="#22c55e" stroke-width="2"/>'
            f'<text x="436" y="138" fill="#ecfdf5" font-size="14" font-weight="700">Add: {_esc(hw.get("add", 0))} | XOR: {_esc(hw.get("xor", 0))}</text>'
            f'<text x="436" y="176" fill="#fde68a" font-size="14" font-weight="700">Fletcher: ({_esc(hw.get("fletcher_a", 0))}, {_esc(hw.get("fletcher_b", 0))})</text>'
        )
    if ptype == "fs_lfs":
        disk = hw.get("disk", []) or []
        parts = [
            '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#8b5cf6" stroke-width="2"/>',
            f'<text x="36" y="96" fill="#c4b5fd" font-size="12.5" font-weight="700">LFS Sequential Log ({hw.get("disk_len", len(disk))} Blocks) | CR: {_esc(hw.get("cr", []))}</text>',
        ]
        for i, blk in enumerate(disk[:18]):
            bx = 36 + (i % 6) * 145
            by = 114 + (i // 6) * 62
            live = blk.get("live", True) if isinstance(blk, dict) else True
            btype = blk.get("btype", str(blk)) if isinstance(blk, dict) else str(blk)
            parts.append(f'<rect x="{bx}" y="{by}" width="134" height="50" rx="6" fill="{"#065f46" if live else "#7f1d1d"}" stroke="{"#34d399" if live else "#ef4444"}"/>')
            parts.append(f'<text x="{bx + 8}" y="{by + 20}" fill="#fff" font-size="10.5" font-weight="700">@{i} {_esc(btype[:14])}</text>')
            parts.append(f'<text x="{bx + 8}" y="{by + 38}" fill="#cbd5e1" font-size="10">{"LIVE" if live else "DEAD"}</text>')
        return "\n".join(parts)

    groups = hw.get("groups")
    if groups:
        parts = [
            '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#0284c7" stroke-width="2"/>',
            f'<text x="36" y="96" fill="#7dd3fc" font-size="12.5" font-weight="700">FFS Cylinder Groups ({len(groups)} Groups | Free Inodes: {hw.get("total_inodes_free", 0)} Data: {hw.get("total_data_free", 0)})</text>',
        ]
        for gi, g in enumerate(groups[:4]):
            gy = 110 + gi * 50
            parts.append(f'<text x="36" y="{gy + 20}" fill="#93c5fd" font-size="11" font-weight="700">Grp {g.get("group")}</text>')
            for bi, bit in enumerate((g.get("ibitmap") or [])[:16]):
                parts.append(f'<rect x="{100 + bi * 22}" y="{gy + 4}" width="18" height="18" rx="3" fill="{"#2563eb" if bit else "#1e293b"}"/>')
            for bi, bit in enumerate((g.get("dbitmap") or [])[:16]):
                parts.append(f'<rect x="{480 + bi * 22}" y="{gy + 4}" width="18" height="18" rx="3" fill="{"#16a34a" if bit else "#1e293b"}"/>')
        return "\n".join(parts)

    ib = hw.get("ibitmap", [])
    db = hw.get("dbitmap", [])
    parts = [
        '<rect x="20" y="72" width="900" height="246" rx="12" fill="#0f172a" stroke="#0284c7" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#7dd3fc" font-size="12.5" font-weight="700">File System Bitmaps &amp; Files ({_esc(ptype)})</text>',
    ]
    for i, b in enumerate(ib[:24]):
        parts.append(f'<rect x="{36 + i * 32}" y="114" width="26" height="24" rx="4" fill="{"#2563eb" if b else "#1e293b"}"/>')
    for i, b in enumerate(db[:24]):
        parts.append(f'<rect x="{36 + i * 32}" y="152" width="26" height="24" rx="4" fill="{"#16a34a" if b else "#1e293b"}"/>')
    parts.append(f'<text x="36" y="212" fill="#cbd5e1" font-size="11.5">Files: {_esc(str(hw.get("files", []))[:78])}</text>')
    return "\n".join(parts)


def _render_dist_operation(hw: dict[str, Any], _progress: float) -> str:
    if hw.get("type") == "dist_nfs":
        hosts = hw.get("hosts", [])
        ops = hw.get("op_counts", {})
        parts = [
            '<rect x="20" y="72" width="320" height="246" rx="12" fill="#0f172a" stroke="#22c55e" stroke-width="2"/>',
            f'<text x="36" y="96" fill="#86efac" font-size="12.5" font-weight="700">NFS Hosts ({len(hosts)})</text>',
            '<line x1="340" y1="190" x2="460" y2="190" stroke="#38bdf8" stroke-width="3" marker-end="url(#vm-arrow)"/>',
            '<rect x="460" y="72" width="460" height="246" rx="12" fill="#090e1a" stroke="#3b82f6" stroke-width="2"/>',
            f'<text x="476" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">NFS Server (Packet {hw.get("packet_index", 0)}/{hw.get("total_packets", 0)})</text>',
        ]
        for i, h in enumerate(hosts[:5]):
            parts.append(f'<text x="40" y="{130 + i * 28}" fill="#ecfdf5" font-size="12">Host {_esc(h)}</text>')
        for i, (op, cnt) in enumerate(list(ops.items())[:6]):
            parts.append(f'<text x="480" y="{130 + i * 28}" fill="#e2e8f0" font-size="12">{_esc(op)}: {cnt}</text>')
        return "\n".join(parts)

    clients = hw.get("clients", [])
    parts = [
        '<rect x="20" y="72" width="340" height="246" rx="12" fill="#0f172a" stroke="#22c55e" stroke-width="2"/>',
        f'<text x="36" y="96" fill="#86efac" font-size="12.5" font-weight="700">AFS Clients ({len(clients)})</text>',
        '<line x1="360" y1="185" x2="500" y2="185" stroke="#38bdf8" stroke-width="3" marker-end="url(#vm-arrow)"/>',
        '<rect x="500" y="72" width="420" height="246" rx="12" fill="#090e1a" stroke="#3b82f6" stroke-width="2"/>',
        f'<text x="516" y="96" fill="#93c5fd" font-size="12.5" font-weight="700">AFS Server (GET:{hw.get("server_gets", 0)} PUT:{hw.get("server_puts", 0)})</text>',
    ]
    for i, c in enumerate(clients[:3]):
        parts.append(f'<text x="36" y="{130 + i * 48}" fill="#ecfdf5" font-size="11.5">Client {_esc(c.get("name"))}: R={c.get("reads")} W={c.get("writes")}</text>')
    for i, (fn, val) in enumerate(list((hw.get("server_files") or {}).items())[:6]):
        parts.append(f'<text x="518" y="{130 + i * 28}" fill="#e2e8f0" font-size="11.5">{_esc(fn)} → {_esc(val)}</text>')
    return "\n".join(parts)


def _render_data_flow_band(nar: dict[str, Any], progress: float) -> str:
    """Render detailed Stack & Heap Variable Data Flow strip across the lower band of the SVG."""
    df = nar.get("data_flow") or {}
    sources = df.get("sources", [])
    op = df.get("operation", {})
    targets = df.get("targets", [])
    heap_refs = df.get("heap_refs", [])

    parts = [
        '<rect x="20" y="330" width="275" height="214" rx="12" fill="#0f172a" stroke="#60a5fa" stroke-width="2"/>',
        '<text x="34" y="352" fill="#93c5fd" font-size="12" font-weight="700">Stack &amp; Heap Sources (Inputs)</text>',
        '<line x1="295" y1="436" x2="345" y2="436" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow)"/>',
        '<rect x="345" y="330" width="250" height="214" rx="12" fill="#1e1b4b" stroke="#818cf8" stroke-width="2"/>',
        f'<text x="470" y="352" text-anchor="middle" fill="#c7d2fe" font-size="12" font-weight="700">{_esc(op.get("label", "EXECUTION ALU"))}</text>',
        '<line x1="595" y1="436" x2="645" y2="436" stroke="#22c55e" stroke-width="3" stroke-dasharray="6 4" marker-end="url(#vm-arrow-ok)"/>',
        '<rect x="645" y="330" width="275" height="214" rx="12" fill="#064e3b" stroke="#34d399" stroke-width="2"/>',
        '<text x="659" y="352" fill="#a7f3d0" font-size="12" font-weight="700">Heap &amp; Target Updates (Outputs)</text>',
    ]

    if sources:
        for i, src in enumerate(sources[:5]):
            sy = 366 + i * 33
            origin = src.get("origin", "stack").upper()
            badge_col = "#059669" if origin == "HEAP" else ("#0d9488" if origin == "MOD" else "#2563eb")
            parts.append(f'<rect x="32" y="{sy}" width="250" height="26" rx="5" fill="#1e293b" stroke="{badge_col}"/>')
            parts.append(f'<text x="40" y="{sy + 17}" fill="#e2e8f0" font-size="10.5" font-family="Consolas, monospace">[{origin[:1]}] {_esc(src.get("name", ""))[:16]} = {_esc(src.get("value", ""))[:16]}</text>')
    else:
        parts.append('<text x="36" y="400" fill="#94a3b8" font-size="11">Control-flow / setup step</text>')

    expr = str(op.get("expr", "") or "Executing step")
    parts.append('<rect x="360" y="378" width="220" height="72" rx="8" fill="#0f172a" stroke="#6366f1"/>')
    parts.append(f'<text x="470" y="408" text-anchor="middle" fill="#f8fafc" font-size="11" font-family="Consolas, monospace">{_esc(expr[:32])}</text>')
    if len(expr) > 32:
        parts.append(f'<text x="470" y="428" text-anchor="middle" fill="#cbd5e1" font-size="10.5" font-family="Consolas, monospace">{_esc(expr[32:64])}</text>')
    res = op.get("result", "")
    if res:
        parts.append(f'<rect x="372" y="468" width="196" height="30" rx="6" fill="#312e81" stroke="#38bdf8"/>')
        parts.append(f'<text x="470" y="487" text-anchor="middle" fill="#bae6fd" font-size="11" font-weight="700">Result: {_esc(str(res)[:26])}</text>')

    if targets:
        for i, tgt in enumerate(targets[:4]):
            ty = 366 + i * 34
            val_txt = f"{tgt.get('old')} → {tgt.get('new')}" if tgt.get("old") else str(tgt.get("new", ""))
            parts.append(f'<rect x="657" y="{ty}" width="250" height="27" rx="5" fill="#047857" stroke="#6ee7b7"/>')
            parts.append(f'<text x="665" y="{ty + 17}" fill="#ecfdf5" font-size="10.5" font-family="Consolas, monospace">{_esc(tgt.get("name", ""))[:14]}: {_esc(val_txt)[:18]}</text>')
    elif heap_refs:
        for i, hr in enumerate(heap_refs[:4]):
            ty = 366 + i * 34
            parts.append(f'<rect x="657" y="{ty}" width="250" height="27" rx="5" fill="#1e293b" stroke="#34d399"/>')
            parts.append(f'<text x="665" y="{ty + 17}" fill="#a7f3d0" font-size="10.5" font-family="Consolas, monospace">Heap { _esc(hr.get("name", ""))[:12] }: {_esc(hr.get("summary", ""))[:18]}</text>')
    else:
        parts.append('<text x="660" y="400" fill="#a7f3d0" font-size="11">No target mutation on line</text>')

    # Moving packet indicator along the bus proportional to progress
    px = 300 + 340 * ((progress * 2.0) % 1.0)
    parts.append(f'<circle cx="{px:.1f}" cy="436" r="6" fill="#38bdf8" stroke="#ffffff" stroke-width="1.5"/>')
    return "\n".join(parts)


_PERIPHERAL_RENDERERS: dict[str, Callable[[dict[str, Any], float], str]] = {
    "hdd_disk": _render_hdd_operation,
    "ssd_ftl": _render_ssd_operation,
    "raid_array": _render_raid_operation,
    "cpu_process": _render_cpu_operation,
    "cpu_fork": _render_cpu_fork_operation,
    "cpu_sched": _render_cpu_sched_operation,
    "cpu_mlfq": _render_cpu_mlfq_operation,
    "cpu_multi": _render_cpu_multi_operation,
    "x86_threads": _render_concurrency_operation,
    "c_concurrency": _render_concurrency_operation,
    "dist_afs": _render_dist_operation,
    "dist_nfs": _render_dist_operation,
}


def build_vectormation_scene_source(
    sim_id: str,
    title: str,
    peripheral: str,
    steps: list[dict[str, Any]],
) -> str:
    """Generate a runnable VectorMation (`VectorMathAnim`) script with declarative Stack/Heap keyframes."""
    sampled = steps if len(steps) <= 40 else [steps[int(i * (len(steps) - 1) / 39)] for i in range(40)]
    step_dur = 0.55
    duration = max(4.0, len(sampled) * step_dur)

    keyframes: list[dict[str, Any]] = []
    for idx, st in enumerate(sampled):
        nar = st.get("narration", {})
        df = nar.get("data_flow", {})
        srcs = df.get("sources", [])
        tgts = df.get("targets", [])
        op = df.get("operation", {})
        src_txt = ", ".join(f"{s['name']}={s['value']}" for s in srcs[:3]) or "Stack/Setup"
        tgt_txt = ", ".join(f"{t['name']}={t['new']}" for t in tgts[:3]) or "No write"
        keyframes.append(
            {
                "t0": round(idx * step_dur, 2),
                "t1": round((idx + 1) * step_dur, 2),
                "headline": str(nar.get("headline", f"Step {idx + 1}"))[:58],
                "stack_src": src_txt[:56],
                "op_expr": str(op.get("expr", op.get("label", "Step")))[:56],
                "heap_dst": tgt_txt[:56],
            }
        )

    lines = [
        '"""Auto-generated VectorMation hardware + Stack/Heap data-flow animation for OSTEP System Studio."""',
        "import math",
        "from vectormation.objects import *",
        "",
        f"KEYFRAMES = {keyframes!r}",
        "",
        "def keyframe_at(t: float) -> dict:",
        "    if not KEYFRAMES:",
        '        return {"headline": "Idle", "stack_src": "-", "op_expr": "-", "heap_dst": "-"}',
        "    idx = min(len(KEYFRAMES) - 1, max(0, int(t / 0.55)))",
        "    return KEYFRAMES[idx]",
        "",
        "canvas = VectorMathAnim()",
        'canvas.set_background(fill="#0b1120")',
        "",
        f'header = Text("{title.replace(chr(34), chr(39))}", x=960, y=68, font_size=34, fill="#f8fafc")',
        "canvas.add(header)",
        "",
        "# Upper Hardware Subsystem Stage",
        "hw_left = Rectangle(width=460, height=300, x=140, y=130, fill='#0f172a', stroke='#3b82f6', stroke_width=4, rx=18)",
        "hw_mid = Circle(r=130, cx=960, cy=280, fill='#1e1b4b', stroke='#8b5cf6', stroke_width=4)",
        "hw_right = Rectangle(width=460, height=300, x=1320, y=130, fill='#064e3b', stroke='#22c55e', stroke_width=4, rx=18)",
        "hw_bus = Line(start=(600, 280), end=(1320, 280), stroke='#38bdf8', stroke_width=5)",
        f"hw_lbl = Text('Subsystem: {peripheral}', x=960, y=280, font_size=22, fill='#e0e7ff')",
        "hw_pkt = Dot(cx=600, cy=280, r=14, fill='#38bdf8')",
        f"hw_pkt.c.set(0, {duration:.1f}, lambda t: (600 + 720 * ((t % 1.1) / 1.1), 280))",
        "canvas.add(hw_bus, hw_left, hw_mid, hw_right, hw_lbl, hw_pkt)",
        "",
        "# Lower Live Stack -> Operation ALU -> Heap Target Data-Flow Pipeline",
        "stack_box = Rectangle(width=480, height=320, x=120, y=520, fill='#0f172a', stroke='#60a5fa', stroke_width=4, rx=18)",
        "alu_box = Rectangle(width=460, height=320, x=730, y=520, fill='#1e1b4b', stroke='#818cf8', stroke_width=4, rx=18)",
        "heap_box = Rectangle(width=480, height=320, x=1320, y=520, fill='#064e3b', stroke='#34d399', stroke_width=4, rx=18)",
        "flow_line = Line(start=(600, 680), end=(1320, 680), stroke='#22c55e', stroke_width=5)",
        "flow_pkt = Dot(cx=600, cy=680, r=14, fill='#fbbf24')",
        f"flow_pkt.c.set(0, {duration:.1f}, lambda t: (600 + 720 * ((t % 0.55) / 0.55), 680))",
        "stack_lbl = Text('Stack & Heap Inputs', x=360, y=575, font_size=24, fill='#93c5fd')",
        "alu_lbl = Text('Operation / Call ALU', x=960, y=575, font_size=24, fill='#c7d2fe')",
        "heap_lbl = Text('Heap / Target Updates', x=1560, y=575, font_size=24, fill='#a7f3d0')",
        "stack_val = Text(keyframe_at(0)['stack_src'], x=360, y=680, font_size=20, fill='#f8fafc')",
        "alu_val = Text(keyframe_at(0)['op_expr'], x=960, y=680, font_size=20, fill='#bae6fd')",
        "heap_val = Text(keyframe_at(0)['heap_dst'], x=1560, y=680, font_size=20, fill='#ecfdf5')",
        "caption = Text(keyframe_at(0)['headline'], x=960, y=960, font_size=26, fill='#93c5fd')",
        f"stack_val.text.set(0, {duration:.1f}, lambda t: keyframe_at(t)['stack_src'])",
        f"alu_val.text.set(0, {duration:.1f}, lambda t: keyframe_at(t)['op_expr'])",
        f"heap_val.text.set(0, {duration:.1f}, lambda t: keyframe_at(t)['heap_dst'])",
        f"caption.text.set(0, {duration:.1f}, lambda t: keyframe_at(t)['headline'])",
        "canvas.add(flow_line, stack_box, alu_box, heap_box, flow_pkt, stack_lbl, alu_lbl, heap_lbl, stack_val, alu_val, heap_val, caption)",
        "",
        'if __name__ == "__main__":',
        f"    canvas.show(end={duration:.1f})",
    ]
    return "\n".join(lines) + "\n"


def render_declarative_svg_storyboard(
    title: str,
    peripheral: str,
    steps: list[dict[str, Any]],
    active_step: int = 0,
) -> str:
    """Render synchronized Hardware + Stack/Heap Data-Flow VectorMation SVG frame."""
    total = max(1, len(steps))
    clamped = max(0, min(active_step, total - 1))
    progress = clamped / max(1, total - 1) if total > 1 else 0.5
    curr_step = steps[clamped] if steps and clamped < len(steps) else {}
    hw = curr_step.get("hardware", {"type": peripheral})
    nar = curr_step.get("narration", {})

    if peripheral.startswith("vm_"):
        hw_body = _render_vm_operation(hw, progress)
    elif peripheral.startswith("fs_"):
        hw_body = _render_fs_operation(hw, progress)
    elif peripheral in _PERIPHERAL_RENDERERS:
        hw_body = _PERIPHERAL_RENDERERS[peripheral](hw, progress)
    else:
        hw_body = _render_cpu_operation(hw, progress)

    flow_body = _render_data_flow_band(nar, progress)
    narration = nar.get("visual_equivalent") or nar.get("hardware_delta", "") or nar.get("headline", "")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 580" class="vm-storyboard-svg">'
        + _svg_defs()
        + '<rect x="0" y="0" width="940" height="580" rx="14" fill="#070d19"/>'
        + f'<text x="20" y="26" fill="#e2e8f0" font-size="14" font-weight="700" font-family="Segoe UI, sans-serif">{_esc(title)} — VectorMation Hardware &amp; Stack/Heap Flow</text>'
        + _telemetry_strip(nar)
        + hw_body
        + flow_body
        + f'<text x="20" y="566" fill="#93c5fd" font-size="11.5" font-family="Segoe UI, sans-serif">Step {clamped + 1}/{total}: {_esc(narration[:118])}</text>'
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
