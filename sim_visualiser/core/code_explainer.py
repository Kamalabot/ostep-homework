"""AST-backed code explainer linking Python/C lines, function calls, and memory reads/writes to visual actions."""

from __future__ import annotations

import ast
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from sim_visualiser.core.compat_shim import preprocess_python2_source

logger = logging.getLogger("sim_visualiser.core.code_explainer")


def _unparse(node: ast.AST) -> str:
    if hasattr(ast, "unparse"):
        try:
            return ast.unparse(node)
        except Exception:
            pass
    return type(node).__name__


@lru_cache(maxsize=64)
def analyze_script_lines(script_path_str: str) -> dict[int, dict[str, Any]]:
    """Analyze every line of a Python script via AST to extract calls, memory reads/writes, and branches."""
    path = Path(script_path_str)
    if not path.exists() or path.suffix != ".py":
        return {}

    raw = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(raw)
    except SyntaxError:
        try:
            tree = ast.parse(preprocess_python2_source(raw))
        except SyntaxError as exc:
            logger.debug("AST line analysis skipped for %s: %s", script_path_str, exc)
            return {}

    per_line: dict[int, dict[str, Any]] = {}

    def bucket(ln: int) -> dict[str, Any]:
        return per_line.setdefault(
            ln,
            {"calls": [], "reads": [], "writes": [], "subscripts": [], "branch": ""},
        )

    for node in ast.walk(tree):
        ln = getattr(node, "lineno", None)
        if ln is None:
            continue
        b = bucket(ln)

        if isinstance(node, ast.Call):
            fn_name = _unparse(node.func)
            if fn_name not in ("print", "range", "len", "int", "str", "float", "repr", "min", "max"):
                b["calls"].append(fn_name)
        elif isinstance(node, ast.Subscript):
            expr = _unparse(node)
            if isinstance(node.ctx, ast.Store):
                b["writes"].append(expr)
            else:
                b["subscripts"].append(expr)
                b["reads"].append(expr)
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            b["writes"].append(_unparse(node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    b["writes"].append(t.id)
        elif isinstance(node, ast.AugAssign):
            b["writes"].append(_unparse(node.target))
            b["reads"].append(_unparse(node.target))
        elif isinstance(node, (ast.If, ast.While)):
            b["branch"] = _unparse(node.test)

    # Deduplicate lists preserving order
    for b in per_line.values():
        for k in ("calls", "reads", "writes", "subscripts"):
            b[k] = list(dict.fromkeys(b[k]))[:6]
    return per_line


def _eval_memory_read_preview(expr: str, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> str | None:
    """Safely evaluate simple `obj.attr[key]` or `var[key]` memory read expressions for display."""
    merged = {**f_globals, **f_locals}
    try:
        node = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return None

    def resolve(n: ast.AST) -> Any:
        if isinstance(n, ast.Name):
            if n.id in merged:
                return merged[n.id]
            raise KeyError(n.id)
        if isinstance(n, ast.Attribute):
            obj = resolve(n.value)
            return getattr(obj, n.attr)
        if isinstance(n, ast.Subscript):
            container = resolve(n.value)
            key = resolve(n.slice)
            return container[key]
        if isinstance(n, ast.Constant):
            return n.value
        raise ValueError("unsupported")

    try:
        val = resolve(node)
        r = repr(val)
        return r if len(r) <= 44 else r[:41] + "..."
    except Exception:
        return None


def build_rich_explainer(
    meta: dict[str, Any],
    line_no: int,
    line_text: str,
    func_name: str,
    event: str,
    line_analysis: dict[str, Any],
    f_locals: dict[str, Any] | None,
    f_globals: dict[str, Any] | None,
    prev_hw: dict[str, Any] | None,
    curr_hw: dict[str, Any],
    prev_watch: dict[str, str] | None,
    curr_watch: dict[str, str],
    call_args: dict[str, str] | None = None,
    return_val: str | None = None,
    stdout_delta: str = "",
) -> dict[str, Any]:
    """Produce detailed Code <-> Hardware Visual explanation including calls, memory lookups, and state transitions."""
    glossary: dict[str, str] = meta.get("function_glossary", {})
    clean_func = func_name if func_name != "<module>" else "Main Script"
    trimmed = line_text.strip()

    # Match glossary hint
    matched_glossary = ""
    for key, desc in glossary.items():
        short = key.split(".")[-1]
        if func_name == short or key in trimmed or short in trimmed:
            matched_glossary = f"{key}: {desc}"
            break

    # Resolve live memory reads for subscript lookups on this line
    memory_reads: list[dict[str, str]] = []
    if f_locals is not None and f_globals is not None:
        for expr in line_analysis.get("subscripts", [])[:4]:
            val_str = _eval_memory_read_preview(expr, f_locals, f_globals)
            if val_str is not None:
                memory_reads.append({"target": expr, "value": val_str})

    # Detect exact variable / state mutations compared to previous step
    memory_writes: list[dict[str, str]] = []
    if prev_watch:
        for k, new_v in curr_watch.items():
            old_v = prev_watch.get(k)
            if old_v is not None and old_v != new_v:
                memory_writes.append({"target": k, "old": old_v[:28], "new": new_v[:28]})
    for w_expr in line_analysis.get("writes", [])[:3]:
        if not any(m["target"] == w_expr for m in memory_writes):
            val_str = _eval_memory_read_preview(w_expr, f_locals, f_globals) if (f_locals and f_globals) else None
            if val_str is not None:
                memory_writes.append({"target": w_expr, "old": "", "new": val_str})

    calls = list(line_analysis.get("calls", []))
    if event == "call" and clean_func != "Main Script":
        arg_txt = ", ".join(f"{k}={v}" for k, v in (call_args or {}).items())
        calls.insert(0, f"{clean_func}({arg_txt})")

    branch = line_analysis.get("branch", "")
    state_transition, visual_equiv = _describe_visual_equivalent(prev_hw, curr_hw, clean_func, event, memory_reads, calls)

    # Human headline & code action
    if event == "call":
        headline = f"Calling `{clean_func}()`"
        code_action = matched_glossary or f"Entering `{clean_func}` with arguments {call_args or {}}."
    elif event == "return":
        headline = f"Returning from `{clean_func}()`"
        code_action = f"Completed `{clean_func}`" + (f" → returned `{return_val}`." if return_val else ".")
    elif branch:
        headline = f"Evaluating Condition in `{clean_func}`"
        code_action = f"Checking `{branch}` to decide the next system branch."
    elif memory_reads:
        reads_summary = ", ".join(f"{r['target']}={r['value']}" for r in memory_reads[:2])
        headline = f"Reading Memory in `{clean_func}`"
        code_action = f"Fetched data from memory: {reads_summary}."
    elif "print" in trimmed:
        headline = "Logging Simulation Output"
        code_action = f"Output: {stdout_delta.strip()[:140]}" if stdout_delta.strip() else "Writing formatted output line."
    else:
        headline = f"Inside `{clean_func}` (Line {line_no})"
        code_action = matched_glossary or (f"Executing `{trimmed[:100]}`" if trimmed else "Advancing step.")

    return {
        "headline": headline,
        "detail": code_action,
        "glossary": matched_glossary,
        "hardware_delta": visual_equiv,
        "visual_equivalent": visual_equiv,
        "state_transition": state_transition,
        "calls_highlighted": calls[:4],
        "memory_reads": memory_reads[:4],
        "memory_writes": memory_writes[:4],
        "branch_check": branch,
    }


def _describe_visual_equivalent(
    prev: dict[str, Any] | None,
    curr: dict[str, Any],
    clean_func: str,
    event: str,
    memory_reads: list[dict[str, str]],
    calls: list[str],
) -> tuple[str, str]:
    """Map hardware & memory changes to explicit visual cues on the VectorMation and memory_graph stages."""
    ptype = curr.get("type", "")
    if not prev or prev.get("type") != ptype:
        return ("INIT", f"Hardware stage initialized for `{ptype}`; `memory_graph` shows initial objects.")

    if ptype == "cpu_process":
        if prev.get("curr_proc") != curr.get("curr_proc"):
            return (
                f"PID {prev.get('curr_proc')} → PID {curr.get('curr_proc')}",
                f"Context Switch! CPU socket hands off from Process {prev.get('curr_proc')} to Process {curr.get('curr_proc')}; PCB shuttle animates across RAM.",
            )
    elif ptype == "hdd_disk":
        names = {0: "IDLE", 1: "SEEK", 2: "ROTATE", 3: "XFER", 4: "DONE"}
        st_prev = names.get(prev.get("state", 0), "ACTIVE")
        st_curr = names.get(curr.get("state", 0), "ACTIVE")
        if prev.get("state") != curr.get("state"):
            return (
                f"{st_prev} → {st_curr}",
                f"Disk transitioned from {st_prev} to {st_curr} for Block {curr.get('current_block')}; watch the arm & platter on the Hardware stage.",
            )
        if prev.get("arm_track") != curr.get("arm_track"):
            return (
                f"Track {prev.get('arm_track'):.1f} → {curr.get('arm_track'):.1f}",
                f"Mechanical actuator arm moved radially to Track {curr.get('arm_track'):.1f}.",
            )
    elif ptype == "ssd_ftl":
        if curr.get("gc_count", 0) > prev.get("gc_count", 0):
            return (
                f"GC #{curr.get('gc_count')}",
                f"Garbage Collector swept dirty NAND blocks, copied valid pages, and erased blocks (total GC runs: {curr.get('gc_count')}).",
            )
        if prev.get("current_page") != curr.get("current_page") or prev.get("forward_map") != curr.get("forward_map"):
            return (
                f"Blk {curr.get('current_block')}:Pg {curr.get('current_page')}",
                f"FTL mapped logical page to physical NAND Block {curr.get('current_block')}, Page {curr.get('current_page')}; stale versions turned INVALID.",
            )
    elif ptype == "vm_multilevel":
        if curr.get("paddr") is not None and curr.get("paddr") != prev.get("paddr"):
            return (
                f"VA {curr.get('va')} → PA {curr.get('paddr')}",
                f"2-Level MMU Page Walk resolved PDE[{curr.get('pde_bits')}] → PTE[{curr.get('pte_bits')}] → RAM Address {curr.get('paddr')}.",
            )
    elif ptype == "vm_policy":
        if curr.get("hits", 0) > prev.get("hits", 0):
            return ("RAM HIT", f"Page {curr.get('addr')} found directly in RAM frames — zero swap disk I/O needed.")
        if curr.get("misses", 0) > prev.get("misses", 0):
            return ("PAGE FAULT", f"Page {curr.get('addr')} missed RAM — evicted victim to Swap Disk and loaded new frame.")
    elif ptype == "x86_threads":
        if prev.get("curr_tid") != curr.get("curr_tid"):
            return (
                f"T{prev.get('curr_tid')} → T{curr.get('curr_tid')}",
                f"Timer interrupt switched execution from Thread {prev.get('curr_tid')} to Thread {curr.get('curr_tid')}; watch register banks swap.",
            )
    elif ptype == "dist_afs":
        if curr.get("server_puts", 0) > prev.get("server_puts", 0):
            return ("SERVER PUT + CALLBACK", "Client pushed dirty file to AFS Server, firing Callback Invalidations across peer caches.")
        if curr.get("server_gets", 0) > prev.get("server_gets", 0):
            return ("CACHE MISS → GET", "Client requested fresh file contents over the network from the AFS Server.")

    if memory_reads:
        r0 = memory_reads[0]
        return (f"READ {r0['target']}", f"Looked up `{r0['target']}` in memory → got `{r0['value']}`; highlighted in memory_graph.")
    if calls:
        return (f"CALL {calls[0]}", f"Calling `{calls[0]}` to advance simulator logic and update live data structures.")
    return (event.upper(), f"Updating `{clean_func}` structures in memory_graph and peripheral stage.")
