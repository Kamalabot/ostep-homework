"""AST-backed code explainer linking lines, function calls, and Stack/Heap data flow to visual actions."""

from __future__ import annotations

import ast
import logging
import types
from functools import lru_cache
from pathlib import Path
from typing import Any

from sim_visualiser.core.compat_shim import preprocess_python2_source

logger = logging.getLogger("sim_visualiser.core.code_explainer")

_BUILTIN_SKIP = {
    "print", "range", "len", "int", "str", "float", "repr", "min", "max",
    "list", "dict", "set", "tuple", "bool", "sorted", "enumerate", "zip",
    "abs", "round", "isinstance", "getattr", "hasattr", "True", "False", "None",
}


def _unparse(node: ast.AST) -> str:
    if hasattr(ast, "unparse"):
        try:
            return ast.unparse(node)
        except Exception:
            pass
    return type(node).__name__


def _compact_repr(val: Any, limit: int = 44) -> str:
    if isinstance(val, (list, tuple, set)) and len(val) > 24:
        return f"{type(val).__name__}(len={len(val)})"
    if isinstance(val, dict) and len(val) > 24:
        return f"dict(len={len(val)})"
    try:
        r = repr(val)
    except Exception:
        r = f"<{type(val).__name__}>"
    return r if len(r) <= limit else r[: limit - 3] + "..."


@lru_cache(maxsize=64)
def analyze_script_lines(script_path_str: str) -> dict[int, dict[str, Any]]:
    """Analyze every line of a Python script via AST for calls, reads, writes, expressions, and branches."""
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
            {
                "calls": [],
                "reads": [],
                "scalar_reads": [],
                "writes": [],
                "subscripts": [],
                "branch": "",
                "expr": "",
                "op_kind": "",
            },
        )

    for node in ast.walk(tree):
        ln = getattr(node, "lineno", None)
        if ln is None:
            continue
        b = bucket(ln)

        if isinstance(node, ast.Call):
            fn_name = _unparse(node.func)
            if fn_name not in _BUILTIN_SKIP:
                b["calls"].append(fn_name)
                if not b["expr"]:
                    b["expr"] = _unparse(node)
        elif isinstance(node, ast.Subscript):
            expr = _unparse(node)
            if isinstance(node.ctx, ast.Store):
                b["writes"].append(expr)
            else:
                b["subscripts"].append(expr)
                b["reads"].append(expr)
        elif isinstance(node, ast.Attribute):
            expr = _unparse(node)
            if isinstance(node.ctx, ast.Store):
                b["writes"].append(expr)
            elif not expr.endswith(("append", "pop", "get", "items", "keys", "values", "split", "strip", "remove")):
                b["reads"].append(expr)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id not in _BUILTIN_SKIP:
                b["scalar_reads"].append(node.id)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    b["writes"].append(t.id)
            b["expr"] = _unparse(node.value)
            b["op_kind"] = b["op_kind"] or "assign"
        elif isinstance(node, ast.AugAssign):
            tgt = _unparse(node.target)
            b["writes"].append(tgt)
            b["reads"].append(tgt)
            b["expr"] = f"{tgt} {_op_symbol(node.op)}= {_unparse(node.value)}"
            b["op_kind"] = "augassign"
        elif isinstance(node, ast.Return) and node.value is not None:
            b["expr"] = _unparse(node.value)
            b["op_kind"] = "return"
        elif isinstance(node, (ast.If, ast.While)):
            b["branch"] = _unparse(node.test)
            b["expr"] = b["expr"] or b["branch"]
            b["op_kind"] = b["op_kind"] or "branch"
        elif isinstance(node, ast.For):
            b["expr"] = f"{_unparse(node.target)} in {_unparse(node.iter)}"
            b["writes"].append(_unparse(node.target))
            b["reads"].append(_unparse(node.iter))

    for b in per_line.values():
        for k in ("calls", "reads", "scalar_reads", "writes", "subscripts"):
            b[k] = list(dict.fromkeys(b[k]))[:8]
    return per_line


def _op_symbol(op: ast.operator) -> str:
    return {
        ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/",
        ast.FloorDiv: "//", ast.Mod: "%", ast.BitXor: "^",
        ast.BitOr: "|", ast.BitAnd: "&", ast.LShift: "<<", ast.RShift: ">>",
    }.get(type(op), "op")


def _resolve_expr_value(expr: str, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> tuple[bool, Any]:
    """Safely resolve simple `name`, `obj.attr`, or `container[key]` expressions against live scope."""
    merged = {**f_globals, **f_locals}
    try:
        node = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return False, None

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
        return True, resolve(node)
    except Exception:
        return False, None


def _eval_memory_read_preview(expr: str, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> str | None:
    ok, val = _resolve_expr_value(expr, f_locals, f_globals)
    if not ok or callable(val) and not hasattr(val, "__dict__"):
        return None
    return _compact_repr(val, 44)


def _classify_origin(expr: str, val: Any, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> str:
    if isinstance(val, types.ModuleType):
        return "module"
    root_name = expr.split(".")[0].split("[")[0]
    if "[" in expr or "." in expr:
        if root_name in f_globals and isinstance(f_globals.get(root_name), types.ModuleType):
            return "module"
        return "heap"
    if isinstance(val, (list, dict, set, tuple)) or hasattr(val, "__dict__"):
        return "heap"
    if root_name in f_locals:
        return "stack"
    if root_name in f_globals:
        return "module"
    return "stack"


def _build_data_flow(
    line_analysis: dict[str, Any],
    clean_func: str,
    event: str,
    trimmed: str,
    f_locals: dict[str, Any] | None,
    f_globals: dict[str, Any] | None,
    exec_scopes: dict[str, Any] | None,
    prev_watch: dict[str, str] | None,
    curr_watch: dict[str, str],
    call_args: dict[str, str] | None,
    return_val: str | None,
    memory_reads: list[dict[str, str]],
    memory_writes: list[dict[str, str]],
    calls: list[str],
) -> dict[str, Any]:
    """Build detailed Stack & Heap variable data-flow payload for VectorMation animations."""
    sources: list[dict[str, Any]] = []
    seen_src: set[str] = set()

    if f_locals is not None and f_globals is not None:
        # Prioritize subscripts and attributes (direct heap reads), then scalar locals/globals
        candidates = list(line_analysis.get("reads", [])) + list(line_analysis.get("scalar_reads", []))
        for expr in candidates:
            if expr in seen_src or len(sources) >= 6:
                continue
            ok, val = _resolve_expr_value(expr, f_locals, f_globals)
            if not ok:
                continue
            if callable(val) and not hasattr(val, "__dict__") and not isinstance(val, types.ModuleType):
                continue
            seen_src.add(expr)
            origin = _classify_origin(expr, val, f_locals, f_globals)
            sources.append(
                {
                    "name": expr,
                    "origin": origin,
                    "type": type(val).__name__,
                    "value": _compact_repr(val, 36),
                }
            )

    if event == "call" and call_args:
        for arg_k, arg_v in list(call_args.items())[:4]:
            if arg_k not in seen_src and len(sources) < 6:
                seen_src.add(arg_k)
                sources.append({"name": arg_k, "origin": "stack", "type": "arg", "value": arg_v})

    # Targets: combine line AST writes + mutated variables
    targets: list[dict[str, Any]] = []
    seen_tgt: set[str] = set()
    for w in memory_writes:
        tgt = w["target"]
        if tgt in seen_tgt:
            continue
        seen_tgt.add(tgt)
        dest = "heap" if ("." in tgt or "[" in tgt or (f_locals and tgt not in f_locals and f_globals and tgt in f_globals)) else "stack"
        targets.append({"name": tgt, "dest": dest, "old": w.get("old", ""), "new": w.get("new", "")})

    # Operation descriptor
    branch = line_analysis.get("branch", "")
    expr_txt = line_analysis.get("expr", "") or trimmed
    if event == "call" and clean_func != "Main Script":
        op_kind = "call"
        op_label = f"CALL {clean_func}()"
    elif event == "return":
        op_kind = "return"
        op_label = f"RETURN from {clean_func}"
    elif branch:
        op_kind = "branch"
        op_label = "BRANCH CHECK"
    elif line_analysis.get("op_kind") == "augassign":
        op_kind = "augassign"
        op_label = "UPDATE IN PLACE"
    elif targets:
        op_kind = "write"
        op_label = "ASSIGN / MUTATE"
    elif memory_reads:
        op_kind = "lookup"
        op_label = "HEAP LOOKUP"
    elif "print" in trimmed:
        op_kind = "io"
        op_label = "CONSOLE EMIT"
    else:
        op_kind = "step"
        op_label = f"EXEC {clean_func}"

    result_preview = return_val or (targets[0]["new"] if targets else (memory_reads[0]["value"] if memory_reads else ""))

    # Active Stack Frame cards
    stack_frames: list[dict[str, Any]] = []
    heap_refs: list[dict[str, Any]] = []
    if exec_scopes:
        for fr in exec_scopes.get("frames", [])[-4:]:
            v_items = []
            for vk, vv in list(fr.get("variables", {}).items())[-6:]:
                old_v = prev_watch.get(vk) if prev_watch else None
                new_v = curr_watch.get(vk, _compact_repr(vv, 32))
                v_items.append(
                    {
                        "name": vk,
                        "value": _compact_repr(vv, 28),
                        "changed": old_v is not None and old_v != new_v,
                    }
                )
            stack_frames.append(
                {
                    "name": fr["name"],
                    "line": fr["line"],
                    "is_module": fr["is_module"],
                    "var_count": len(fr.get("variables", {})),
                    "vars": v_items,
                }
            )

        # Pick active heap containers / instances from merged vars
        for k, v in exec_scopes.get("merged_vars", {}).items():
            if len(heap_refs) >= 4:
                break
            if isinstance(v, (list, dict, set)) or hasattr(v, "__dict__"):
                if isinstance(v, (list, dict, set)):
                    summary = f"{type(v).__name__}[{len(v)}]"
                else:
                    attrs = [ak for ak in vars(v).keys() if not ak.startswith("_")][:4]
                    summary = f"{type(v).__name__}({', '.join(attrs)})"
                heap_refs.append({"name": k, "kind": type(v).__name__, "id": hex(id(v))[-6:], "summary": summary})

    return {
        "sources": sources[:6],
        "operation": {
            "kind": op_kind,
            "label": op_label,
            "expr": expr_txt[:96],
            "result": str(result_preview)[:48],
        },
        "targets": targets[:6],
        "stack_frames": stack_frames,
        "heap_refs": heap_refs,
    }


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
    exec_scopes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Produce detailed Code <-> Hardware & Stack/Heap Data-Flow explanation for every step."""
    glossary: dict[str, str] = meta.get("function_glossary", {})
    clean_func = func_name if func_name != "<module>" else "Main Script"
    trimmed = line_text.strip()

    matched_glossary = ""
    for key, desc in glossary.items():
        short = key.split(".")[-1]
        if func_name == short or key in trimmed or short in trimmed:
            matched_glossary = f"{key}: {desc}"
            break

    memory_reads: list[dict[str, str]] = []
    if f_locals is not None and f_globals is not None:
        for expr in line_analysis.get("subscripts", [])[:4]:
            val_str = _eval_memory_read_preview(expr, f_locals, f_globals)
            if val_str is not None:
                memory_reads.append({"target": expr, "value": val_str})

    memory_writes: list[dict[str, str]] = []
    if prev_watch:
        for k, new_v in curr_watch.items():
            old_v = prev_watch.get(k)
            if old_v is not None and old_v != new_v:
                memory_writes.append({"target": k, "old": old_v[:32], "new": new_v[:32]})
            elif old_v is None and k in line_analysis.get("writes", []):
                memory_writes.append({"target": k, "old": "<new>", "new": new_v[:32]})
    for w_expr in line_analysis.get("writes", [])[:4]:
        if not any(m["target"] == w_expr for m in memory_writes):
            val_str = _eval_memory_read_preview(w_expr, f_locals, f_globals) if (f_locals is not None and f_globals is not None) else None
            if val_str is not None:
                memory_writes.append({"target": w_expr, "old": "", "new": val_str})

    calls = list(line_analysis.get("calls", []))
    if event == "call" and clean_func != "Main Script":
        arg_txt = ", ".join(f"{k}={v}" for k, v in (call_args or {}).items())
        calls.insert(0, f"{clean_func}({arg_txt})")

    data_flow = _build_data_flow(
        line_analysis=line_analysis,
        clean_func=clean_func,
        event=event,
        trimmed=trimmed,
        f_locals=f_locals,
        f_globals=f_globals,
        exec_scopes=exec_scopes,
        prev_watch=prev_watch,
        curr_watch=curr_watch,
        call_args=call_args,
        return_val=return_val,
        memory_reads=memory_reads,
        memory_writes=memory_writes,
        calls=calls,
    )

    branch = line_analysis.get("branch", "")
    state_transition, visual_equiv = _describe_visual_equivalent(
        prev_hw, curr_hw, clean_func, event, memory_reads, memory_writes, calls, data_flow
    )

    if event == "call":
        headline = f"Calling `{clean_func}()`"
        code_action = matched_glossary or f"Pushing `{clean_func}` frame onto Call Stack with args {call_args or {}}."
    elif event == "return":
        headline = f"Returning from `{clean_func}()`"
        code_action = f"Popping `{clean_func}` frame" + (f" → returned `{return_val}`." if return_val else ".")
    elif branch:
        headline = f"Evaluating Condition in `{clean_func}`"
        code_action = f"Checking `{branch}` to select the next execution branch."
    elif memory_reads:
        reads_summary = ", ".join(f"{r['target']}={r['value']}" for r in memory_reads[:2])
        headline = f"Reading Heap/Memory in `{clean_func}`"
        code_action = f"Fetched from memory: {reads_summary}."
    elif memory_writes:
        wr = memory_writes[0]
        headline = f"Updating `{wr['target']}` in `{clean_func}`"
        code_action = f"{wr['target']}: {wr['old']} → {wr['new']}" if wr.get("old") else f"Set {wr['target']} = {wr['new']}"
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
        "data_flow": data_flow,
    }


def _describe_visual_equivalent(
    prev: dict[str, Any] | None,
    curr: dict[str, Any],
    clean_func: str,
    event: str,
    memory_reads: list[dict[str, str]],
    memory_writes: list[dict[str, str]],
    calls: list[str],
    data_flow: dict[str, Any],
) -> tuple[str, str]:
    """Map hardware & Stack/Heap variable changes to explicit cues on VectorMation & memory_graph."""
    ptype = curr.get("type", "")
    if not prev or prev.get("type") != ptype:
        return ("INIT", f"Stage initialized for `{ptype}`; Call Stack & Heap objects populated in `memory_graph`.")

    if ptype == "cpu_process" and prev.get("curr_proc") != curr.get("curr_proc"):
        return (
            f"PID {prev.get('curr_proc')} → PID {curr.get('curr_proc')}",
            f"Context Switch! CPU hands off from PID {prev.get('curr_proc')} to PID {curr.get('curr_proc')}.",
        )
    if ptype == "cpu_sched":
        if curr.get("winner") is not None and curr.get("winner") != prev.get("winner"):
            return (
                f"Ticket {curr.get('winner')} → Job {curr.get('curr_job')}",
                f"Lottery draw picked winning ticket {curr.get('winner')}; dispatching Job {curr.get('curr_job')} onto CPU.",
            )
        if curr.get("curr_time") != prev.get("curr_time"):
            return (
                f"t={prev.get('curr_time')} → t={curr.get('curr_time')}",
                f"Scheduler advanced clock to t={curr.get('curr_time')} running Job {curr.get('curr_job')}.",
            )
    if ptype == "hdd_disk":
        names = {0: "IDLE", 1: "SEEK", 2: "ROTATE", 3: "XFER", 4: "DONE"}
        if prev.get("state") != curr.get("state"):
            return (
                f"{names.get(prev.get('state', 0), 'ACTIVE')} → {names.get(curr.get('state', 0), 'ACTIVE')}",
                f"Disk transitioned to {names.get(curr.get('state', 0), 'ACTIVE')} for Block {curr.get('current_block')}.",
            )
        if prev.get("arm_track") != curr.get("arm_track"):
            return (
                f"Track {prev.get('arm_track'):.1f} → {curr.get('arm_track'):.1f}",
                f"Actuator arm moved radially to Track {curr.get('arm_track'):.1f}.",
            )
    if ptype == "ssd_ftl":
        if curr.get("gc_count", 0) > prev.get("gc_count", 0):
            return (
                f"GC #{curr.get('gc_count')}",
                f"Garbage Collector swept dirty NAND blocks and erased stale pages (GC runs: {curr.get('gc_count')}).",
            )
        if prev.get("current_page") != curr.get("current_page") or prev.get("forward_map") != curr.get("forward_map"):
            return (
                f"Blk {curr.get('current_block')}:Pg {curr.get('current_page')}",
                f"FTL mapped logical page to NAND Block {curr.get('current_block')}, Page {curr.get('current_page')}.",
            )
    if ptype == "vm_multilevel" and curr.get("paddr") is not None and curr.get("paddr") != prev.get("paddr"):
        return (
            f"VA {curr.get('va')} → PA {curr.get('paddr')}",
            f"2-Level MMU Walk resolved PDE[{curr.get('pde_bits')}] → PTE[{curr.get('pte_bits')}] → PA {curr.get('paddr')}.",
        )
    if ptype == "vm_seg" and curr.get("paddr") is not None and curr.get("paddr") != prev.get("paddr"):
        return (
            f"Seg {curr.get('seg')}: VA {curr.get('vaddr')} → PA {curr.get('paddr')}",
            f"Segment {curr.get('seg')} bounds check passed and relocated VA {curr.get('vaddr')} to PA {curr.get('paddr')}.",
        )
    if ptype == "vm_policy":
        if curr.get("hits", 0) > prev.get("hits", 0):
            return ("RAM HIT", f"Page {curr.get('addr')} found directly in RAM frames — zero swap I/O.")
        if curr.get("misses", 0) > prev.get("misses", 0):
            return ("PAGE FAULT", f"Page {curr.get('addr')} missed RAM — swapping into physical frames.")
    if ptype == "x86_threads" and prev.get("curr_tid") != curr.get("curr_tid"):
        return (
            f"T{prev.get('curr_tid')} → T{curr.get('curr_tid')}",
            f"Timer interrupt switched execution from Thread {prev.get('curr_tid')} to Thread {curr.get('curr_tid')}.",
        )
    if ptype == "dist_afs":
        if curr.get("server_puts", 0) > prev.get("server_puts", 0):
            return ("SERVER PUT + CALLBACK", "Client flushed dirty file to AFS Server, firing Callback Invalidations.")
        if curr.get("server_gets", 0) > prev.get("server_gets", 0):
            return ("CACHE MISS → GET", "Client requested fresh file contents over network from AFS Server.")

    # Rich Stack/Heap Variable Flow cue when variables/calls update
    if memory_writes:
        w0 = memory_writes[0]
        src_hint = ", ".join(s["name"] for s in data_flow.get("sources", [])[:2])
        flow_txt = f"Data flow: {src_hint or 'expr'} → `{w0['target']} = {w0['new']}`"
        return (f"WRITE {w0['target']}", flow_txt)
    if memory_reads:
        r0 = memory_reads[0]
        return (f"READ {r0['target']}", f"Loaded `{r0['target']}` from Heap/RAM → `{r0['value']}` into Stack/ALU.")
    if calls:
        return (f"CALL {calls[0]}", f"Pushed Stack Frame for `{calls[0]}` and passed arguments from Heap/Stack.")
    return (event.upper(), f"Executing `{clean_func}` — inspect Stack & Heap Data Flow below.")
