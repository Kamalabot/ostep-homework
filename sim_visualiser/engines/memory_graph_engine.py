"""memory_graph integration with Call Stack, Loaded Modules, Heap aliasing, DOT/SVG output, and full data capture."""

from __future__ import annotations

import html
import logging
import optparse
import shutil
import subprocess
import types
from functools import lru_cache
from itertools import islice
from typing import Any

logger = logging.getLogger("sim_visualiser.engines.memory_graph")

_PROXY_CLASSES: dict[str, type] = {}


@lru_cache(maxsize=1)
def has_graphviz_dot() -> bool:
    """Return True if the system Graphviz `dot` executable is on PATH (cached)."""
    return shutil.which("dot") is not None


class _LargeSequenceSummary:
    """Lightweight wrapper passed to `memory_graph` for huge buffers (>96 items) to keep DOT fast."""

    def __init__(self, seq: list[Any] | tuple[Any, ...]) -> None:
        self.type = type(seq).__name__
        self.length = len(seq)
        self.head = list(seq[:8])
        non_default = [(i, v) for i, v in enumerate(seq) if v not in (0, 0x7F, None, "", False)][:12]
        self.non_zero = {str(i): v for i, v in non_default}


def _sanitize_for_mg(val: Any, seen: dict[int, Any] | None = None, depth: int = 0) -> Any:
    """Recursively sanitize objects for `memory_graph` while preserving identity/aliasing."""
    if seen is None:
        seen = {}
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, types.ModuleType):
        return f"<module '{val.__name__}'>"
    if callable(val) and not hasattr(val, "__dict__"):
        return f"<fn {getattr(val, '__name__', type(val).__name__)}>"
    if isinstance(val, optparse.OptionParser):
        return f"<OptionParser ({len(val.option_list)} options)>"
    if isinstance(val, optparse.Values):
        return dict(vars(val))
    tname = type(val).__name__
    if tname in ("HeadlessTk", "HeadlessCanvas", "_StubWidget"):
        return f"<{tname} (headless)>"

    oid = id(val)
    if oid in seen:
        return seen[oid]
    if depth >= 3:
        return _format_scalar(val, 40)

    seq_cap = 32 if depth == 0 else 12
    if isinstance(val, (list, tuple)):
        if len(val) > seq_cap:
            summary = _LargeSequenceSummary(val)
            seen[oid] = summary
            return summary
        out_seq: list[Any] = []
        seen[oid] = out_seq if isinstance(val, list) else None
        for item in val:
            out_seq.append(_sanitize_for_mg(item, seen, depth + 1))
        res_seq: Any = out_seq if isinstance(val, list) else tuple(out_seq)
        seen[oid] = res_seq
        return res_seq

    if isinstance(val, dict):
        dict_cap = 32 if depth == 0 else 16
        out_dict: dict[Any, Any] = {}
        seen[oid] = out_dict
        for k, v in islice(val.items(), dict_cap):
            out_dict[k] = _sanitize_for_mg(v, seen, depth + 1)
        if len(val) > dict_cap:
            out_dict["...total_keys"] = len(val)
        return out_dict

    if hasattr(val, "__dict__"):
        # Build lightweight proxy with cached class matching original name
        proxy_cls = _PROXY_CLASSES.get(tname)
        if proxy_cls is None:
            proxy_cls = type(tname, (), {})
            _PROXY_CLASSES[tname] = proxy_cls
        proxy = proxy_cls()
        seen[oid] = proxy
        for k, v in islice(vars(val).items(), 28):
            if k.startswith("__"):
                continue
            setattr(proxy, k, _sanitize_for_mg(v, seen, depth + 1))
        return proxy

    return val


def _format_scalar(val: Any, max_len: int = 44) -> str:
    if isinstance(val, (list, tuple, set)) and len(val) > 24:
        return f"{type(val).__name__}(len={len(val)})"
    if isinstance(val, dict) and len(val) > 24:
        return f"dict(len={len(val)})"
    try:
        txt = repr(val)
    except Exception:
        txt = f"<{type(val).__name__}>"
    return txt if len(txt) <= max_len else txt[: max_len - 3] + "..."


def _serialize_full_value(val: Any, max_items: int = 512) -> dict[str, Any]:
    """Produce full inspectable data payload for the UI Variable & Heap Inspector in bounded time."""
    if val is None or isinstance(val, (bool, int, float, str)):
        return {"kind": "primitive", "type": type(val).__name__, "repr": repr(val), "items": None}

    if isinstance(val, types.ModuleType):
        exports = [a for a in dir(val) if not a.startswith("_")][:48]
        return {
            "kind": "module",
            "type": "module",
            "repr": f"<module '{val.__name__}'>",
            "exports": exports,
        }

    if isinstance(val, (list, tuple, set)):
        total = len(val)
        sliced = [_format_scalar(x, 80) for x in islice(val, max_items)]
        non_zero = []
        if total > 32 and not isinstance(val, set):
            for i, item in enumerate(islice(val, 4096)):
                if item not in (0, 0x7F, None, "", False):
                    non_zero.append([i, _format_scalar(item, 60)])
                    if len(non_zero) >= 256:
                        break
        return {
            "kind": "sequence" if not isinstance(val, set) else "set",
            "type": type(val).__name__,
            "length": total,
            "items": sliced,
            "non_zero": non_zero,
            "truncated": total > max_items,
            "repr": f"{type(val).__name__}(len={total})",
        }

    if isinstance(val, dict):
        total = len(val)
        pairs = [[_format_scalar(k, 40), _format_scalar(v, 80)] for k, v in islice(val.items(), max_items)]
        return {
            "kind": "dict",
            "type": "dict",
            "length": total,
            "pairs": pairs,
            "truncated": total > max_items,
            "repr": f"dict(len={total})",
        }

    if isinstance(val, optparse.OptionParser):
        opts_dict = {o.get_opt_string(): f"dest={o.dest}, default={o.default!r}" for o in val.option_list}
        return {"kind": "object", "type": "OptionParser", "attrs": opts_dict, "repr": f"<OptionParser ({len(opts_dict)} options)>"}

    if type(val).__name__ in ("HeadlessTk", "HeadlessCanvas", "_StubWidget"):
        return {"kind": "object", "type": type(val).__name__, "attrs": {"mode": "headless"}, "repr": f"<{type(val).__name__}>"}

    if hasattr(val, "__dict__"):
        attrs = {
            k: _format_scalar(v, 100)
            for k, v in vars(val).items()
            if not k.startswith("__")
        }
        return {
            "kind": "object",
            "type": type(val).__name__,
            "attrs": attrs,
            "repr": f"<{type(val).__name__}>",
        }

    return {"kind": "primitive", "type": type(val).__name__, "repr": _format_scalar(val, 160), "items": None}


def _normalize_scopes(scope_or_exec: dict[str, Any]) -> dict[str, Any]:
    """Normalize either `extract_execution_scopes()` output or a plain dict into frames + modules."""
    if "frames" in scope_or_exec and isinstance(scope_or_exec["frames"], list):
        return scope_or_exec
    return {
        "frames": [
            {
                "id": "frame_0",
                "name": "<module>",
                "line": 1,
                "is_module": True,
                "args": {},
                "variables": dict(scope_or_exec),
                "modules": {},
                "callables": {},
            }
        ],
        "merged_vars": dict(scope_or_exec),
        "modules": {},
        "callables": {},
    }


def _build_structured_graph(
    scope_or_exec: dict[str, Any],
    max_nodes: int = 160,
    max_inline_items: int = 24,
    full_item_cap: int = 512,
) -> dict[str, Any]:
    """Build complete Call Stack + Modules + Deduplicated Heap Reference Graph with full inspection data."""
    exec_scopes = _normalize_scopes(scope_or_exec)
    frames = exec_scopes.get("frames", [])
    modules_map = exec_scopes.get("modules", {})
    callables_map = exec_scopes.get("callables", {})

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_ids: dict[int, str] = {}
    node_data_catalog: dict[str, Any] = {}

    def is_heap_container(val: Any) -> bool:
        return (
            isinstance(val, (list, tuple, dict, set))
            or (hasattr(val, "__dict__") and not isinstance(val, (types.ModuleType, type, types.FunctionType)))
        )

    def add_heap_value(val: Any, label_hint: str, depth: int) -> str | None:
        if not is_heap_container(val):
            return None

        obj_key = id(val)
        if obj_key in seen_ids:
            return seen_ids[obj_key]

        if len(nodes) >= max_nodes:
            trunc_id = f"trunc_{len(nodes)}"
            if not any(n["id"] == trunc_id for n in nodes):
                nodes.append(
                    {
                        "id": trunc_id,
                        "label": f"... ({label_hint})",
                        "kind": "primitive",
                        "depth": depth + 1,
                        "fields": [],
                    }
                )
            return trunc_id

        node_id = f"h_{obj_key % 1000000}"
        if any(n["id"] == node_id for n in nodes):
            node_id = f"h_{len(nodes)}_{obj_key % 10000}"
        seen_ids[obj_key] = node_id

        node_data_catalog[node_id] = _serialize_full_value(val, max_items=full_item_cap)

        if isinstance(val, (list, tuple, set)):
            kind_name = type(val).__name__
            total = len(val)
            fields: list[dict[str, Any]] = []

            if isinstance(val, set):
                iter_items = [(idx, item) for idx, item in enumerate(islice(val, max_inline_items))]
            elif total <= max_inline_items:
                iter_items = list(enumerate(val))
            else:
                head = [(i, val[i]) for i in range(10)]
                non_zero = []
                for i in range(10, min(total, 4096)):
                    if val[i] not in (0, 0x7F, None, "", False):
                        non_zero.append((i, val[i]))
                        if len(non_zero) >= 10:
                            break
                iter_items = head + non_zero

            node_entry: dict[str, Any] = {
                "id": node_id,
                "label": f"{kind_name} (len={total})",
                "kind": "set" if isinstance(val, set) else "sequence",
                "depth": depth + 1,
                "total_len": total,
                "addr": hex(obj_key),
                "fields": fields,
            }
            nodes.append(node_entry)

            for idx, item in iter_items:
                key_lbl = f"•" if isinstance(val, set) else f"[{idx}]"
                if is_heap_container(item) and depth < 5:
                    child_id = add_heap_value(item, key_lbl, depth + 1)
                    fields.append({"key": key_lbl, "value": f"→ {type(item).__name__}", "target": child_id})
                    if child_id:
                        edges.append({"from": node_id, "to": child_id, "label": key_lbl, "port": len(fields) - 1})
                else:
                    fields.append({"key": key_lbl, "value": _format_scalar(item, 40)})

            if total > len(iter_items):
                fields.append({"key": "...", "value": f"+{total - len(iter_items)} more (click to view all {total})"})
            return node_id

        if isinstance(val, dict):
            total = len(val)
            items = list(islice(val.items(), max_inline_items))
            fields = []
            node_entry = {
                "id": node_id,
                "label": f"dict (len={total})",
                "kind": "dict",
                "depth": depth + 1,
                "total_len": total,
                "addr": hex(obj_key),
                "fields": fields,
            }
            nodes.append(node_entry)

            for k, v in items:
                k_str = _format_scalar(k, 24)
                if is_heap_container(v) and depth < 5:
                    child_id = add_heap_value(v, k_str, depth + 1)
                    fields.append({"key": k_str, "value": f"→ {type(v).__name__}", "target": child_id})
                    if child_id:
                        edges.append({"from": node_id, "to": child_id, "label": k_str, "port": len(fields) - 1})
                else:
                    fields.append({"key": k_str, "value": _format_scalar(v, 40)})

            if total > len(items):
                fields.append({"key": "...", "value": f"+{total - len(items)} more keys (click to view all)"})
            return node_id

        # Custom class instance
        if isinstance(val, optparse.OptionParser):
            fields = [
                {"key": o.get_opt_string(), "value": f"{o.dest} (default={_format_scalar(o.default, 20)})"}
                for o in val.option_list[:16]
            ]
            nodes.append(
                {
                    "id": node_id,
                    "label": f"OptionParser ({len(val.option_list)} opts)",
                    "kind": "object",
                    "depth": depth + 1,
                    "total_len": len(val.option_list),
                    "addr": hex(obj_key),
                    "fields": fields,
                }
            )
            return node_id

        if type(val).__name__ in ("HeadlessTk", "HeadlessCanvas", "_StubWidget"):
            nodes.append(
                {
                    "id": node_id,
                    "label": f"{type(val).__name__} (headless)",
                    "kind": "object",
                    "depth": depth + 1,
                    "total_len": 1,
                    "addr": hex(obj_key),
                    "fields": [{"key": "status", "value": "headless canvas shim"}],
                }
            )
            return node_id

        attrs = [(k, v) for k, v in vars(val).items() if not k.startswith("__")]
        fields = []
        node_entry = {
            "id": node_id,
            "label": f"{type(val).__name__}",
            "kind": "object",
            "depth": depth + 1,
            "total_len": len(attrs),
            "addr": hex(obj_key),
            "fields": fields,
        }
        nodes.append(node_entry)

        for k, v in attrs[:28]:
            if is_heap_container(v) and depth < 5:
                child_id = add_heap_value(v, k, depth + 1)
                fields.append({"key": k, "value": f"→ {type(v).__name__}", "target": child_id})
                if child_id:
                    edges.append({"from": node_id, "to": child_id, "label": k, "port": len(fields) - 1})
            else:
                fields.append({"key": k, "value": _format_scalar(v, 42)})
        if len(attrs) > 28:
            fields.append({"key": "...", "value": f"+{len(attrs) - 28} more attrs"})
        return node_id

    # 1. Add ALL Call Stack Frames (ordered bottom <module> -> top current function)
    for f_idx, fr in enumerate(frames):
        frame_id = fr.get("id") or f"frame_{f_idx}"
        f_name = fr.get("name", "<module>")
        f_line = fr.get("line", 1)
        f_vars = fr.get("variables", {})
        f_mods = fr.get("modules", {})
        f_defs = fr.get("callables", {})
        frame_fields: list[dict[str, Any]] = []

        nodes.append(
            {
                "id": frame_id,
                "label": f"{'Module: <main>' if f_name == '<module>' else f_name + '()'} (L{f_line})",
                "kind": "frame",
                "depth": 0,
                "is_module": bool(fr.get("is_module")),
                "var_count": len(f_vars),
                "fields": frame_fields,
            }
        )

        # Every single variable in this frame — zero truncation!
        for var_name, var_val in f_vars.items():
            if is_heap_container(var_val):
                target_id = add_heap_value(var_val, var_name, 0)
                frame_fields.append({"key": var_name, "value": f"→ {type(var_val).__name__}", "target": target_id})
                if target_id:
                    edges.append({"from": frame_id, "to": target_id, "label": var_name, "port": len(frame_fields) - 1})
            else:
                frame_fields.append({"key": var_name, "value": _format_scalar(var_val, 44)})
                node_data_catalog[f"{frame_id}.{var_name}"] = _serialize_full_value(var_val, max_items=full_item_cap)

        # Include loaded modules and script definitions cleanly as dedicated compact nodes attached to <module>
        if fr.get("is_module") and (f_mods or modules_map):
            mods = f_mods or modules_map
            mod_id = "loaded_modules"
            mod_fields = [
                {"key": mk, "value": f"module '{getattr(mv, '__name__', mk)}'"}
                for mk, mv in mods.items()
            ]
            nodes.append(
                {
                    "id": mod_id,
                    "label": f"Loaded Modules ({len(mods)})",
                    "kind": "module",
                    "depth": 1,
                    "fields": mod_fields,
                }
            )
            edges.append({"from": frame_id, "to": mod_id, "label": "imports"})
            for mk, mv in mods.items():
                node_data_catalog[f"mod.{mk}"] = _serialize_full_value(mv, max_items=64)

        if fr.get("is_module") and (f_defs or callables_map):
            defs = f_defs or callables_map
            def_id = "loaded_callables"
            def_fields = [
                {"key": dk, "value": "class" if isinstance(dv, type) else "def()"}
                for dk, dv in defs.items()
            ]
            nodes.append(
                {
                    "id": def_id,
                    "label": f"Loaded Classes & Defs ({len(defs)})",
                    "kind": "callable",
                    "depth": 1,
                    "fields": def_fields,
                }
            )
            edges.append({"from": frame_id, "to": def_id, "label": "defs"})

    # Stack frame call chain edges (visualizes active call progression cleanly)
    frame_nodes = [n for n in nodes if n["kind"] == "frame"]
    for i in range(len(frame_nodes) - 1):
        edges.append(
            {
                "from": frame_nodes[i]["id"],
                "to": frame_nodes[i + 1]["id"],
                "label": "calls",
                "style": "dashed",
            }
        )

    # Full categorized inspector summary for frontend Variable / Module / Heap Explorer
    explorer_frames = []
    for fr in frames:
        vars_list = []
        for k, v in fr.get("variables", {}).items():
            ser = _serialize_full_value(v, max_items=full_item_cap)
            vars_list.append(
                {
                    "name": k,
                    "type": ser["type"],
                    "repr": ser["repr"],
                    "is_heap": is_heap_container(v),
                    "node_id": seen_ids.get(id(v)),
                    "data": ser,
                }
            )
        explorer_frames.append(
            {
                "id": fr.get("id"),
                "name": fr.get("name"),
                "line": fr.get("line"),
                "is_module": bool(fr.get("is_module")),
                "variables": vars_list,
            }
        )

    explorer_modules = [
        {
            "name": mk,
            "module_name": getattr(mv, "__name__", mk),
            "exports": [a for a in dir(mv) if not a.startswith("_")][:32] if isinstance(mv, types.ModuleType) else [],
        }
        for mk, mv in modules_map.items()
    ]
    explorer_callables = [
        {"name": dk, "kind": "class" if isinstance(dv, type) else "function"}
        for dk, dv in callables_map.items()
    ]

    return {
        "nodes": nodes,
        "edges": edges,
        "node_data": node_data_catalog,
        "explorer": {
            "frames": explorer_frames,
            "modules": explorer_modules,
            "callables": explorer_callables,
            "total_vars": sum(len(f["variables"]) for f in explorer_frames),
            "total_heap_nodes": sum(1 for n in nodes if n["kind"] not in ("frame", "module", "callable")),
        },
    }


def _dot_to_svg(dot_source: str) -> str | None:
    """Render DOT source to SVG string via Graphviz `dot` executable with per-call timeout."""
    if not dot_source or not has_graphviz_dot():
        return None
    try:
        proc = subprocess.run(
            ["dot", "-Tsvg"],
            input=dot_source,
            text=True,
            capture_output=True,
            timeout=3.0,
        )
        if proc.returncode == 0 and "<svg" in proc.stdout:
            return proc.stdout
        logger.debug("dot exited %d: %s", proc.returncode, proc.stderr[:200])
    except Exception as exc:
        logger.info("Graphviz dot subprocess unavailable/timed out (%s); using browser DOT/SVG renderer", exc)
    return None


def _dot_escape(text: str) -> str:
    return (
        html.escape(str(text))
        .replace("{", "(")
        .replace("}", ")")
        .replace("|", "/")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _structured_to_dot(graph_data: dict[str, Any]) -> str:
    """Convert structured Call Stack + Modules + Heap nodes/edges into memory_graph-style Graphviz DOT."""
    lines = [
        "digraph memory_graph {",
        "  rankdir=LR;",
        '  graph [fontname="Segoe UI, sans-serif", bgcolor="#f8fafc", nodesep="0.35", ranksep="0.75"];',
        '  node [shape=record, fontname="Segoe UI, sans-serif", fontsize=10, style="filled,rounded"];',
        '  edge [fontname="Segoe UI, sans-serif", fontsize=9, color="#475569"];',
    ]
    colors = {
        "frame": ("#dbeafe", "#2563eb"),
        "module": ("#ccfbf1", "#0d9488"),
        "callable": ("#e0e7ff", "#4f46e5"),
        "object": ("#ede9fe", "#7c3aed"),
        "dict": ("#dcfce7", "#16a34a"),
        "sequence": ("#fef3c7", "#d97706"),
        "set": ("#fce7f3", "#db2777"),
        "primitive": ("#f1f5f9", "#64748b"),
    }

    for n in graph_data["nodes"]:
        fill, stroke = colors.get(n["kind"], ("#f1f5f9", "#64748b"))
        rows = [f"<title> {_dot_escape(n['label'])}"]
        for idx, f in enumerate(n.get("fields", [])):
            if isinstance(f, dict):
                txt = f"{f.get('key', '')}: {f.get('value', '')}"
            else:
                txt = str(f)
            rows.append(f"<p{idx}> {_dot_escape(txt)}")
        rec_label = " | ".join(rows)
        lines.append(
            f'  "{n["id"]}" [label="{{{rec_label}}}", fillcolor="{fill}", color="{stroke}"];'
        )

    for e in graph_data["edges"]:
        lbl = str(e.get("label", "")).replace('"', "'")
        port = e.get("port")
        src = f'"{e["from"]}":p{port}' if port is not None else f'"{e["from"]}"'
        style_attr = ', style="dashed", color="#2563eb"' if e.get("style") == "dashed" else ""
        lines.append(f'  {src} -> "{e["to"]}" [label="{lbl}"{style_attr}];')

    lines.append("}")
    return "\n".join(lines)


def capture_memory_graph(
    scope_or_exec: dict[str, Any],
    render_svg: bool = False,
    full_item_cap: int = 512,
    use_mg_dot: bool = True,
) -> dict[str, Any]:
    """Generate a memory_graph visualization using `memory_graph` library + full Call Stack/Module graph."""
    exec_scopes = _normalize_scopes(scope_or_exec)
    structured = _build_structured_graph(exec_scopes, full_item_cap=full_item_cap)

    dot_text = ""
    svg_text: str | None = None
    engine_used = "structured_memory_graph"

    frames = exec_scopes.get("frames", [])
    has_data = any(fr.get("variables") or fr.get("modules") for fr in frames)

    if has_data and use_mg_dot:
        try:
            import memory_graph as mg  # type: ignore

            if hasattr(mg, "config") and hasattr(mg.config, "max_graph_depth"):
                mg.config.max_graph_depth = 5

            # Build stack structure mirroring memory-graph.com:
            # Call stack frames with sanitized large buffers so mg.create_graph never hangs
            mg_stack_payload: dict[str, Any] = {}
            for fr in frames:
                label = "Module <main>" if fr.get("is_module") else f"{fr.get('name')}() L{fr.get('line')}"
                frame_dict = {k: _sanitize_for_mg(v) for k, v in fr.get("variables", {}).items()}
                if fr.get("is_module") and fr.get("modules"):
                    frame_dict["__modules__"] = {
                        mk: f"<module '{getattr(mv, '__name__', mk)}'>"
                        for mk, mv in fr.get("modules", {}).items()
                    }
                mg_stack_payload[label] = frame_dict

            digraph = mg.create_graph(mg_stack_payload)
            mg_dot = str(getattr(digraph, "source", digraph)).replace("ranksep=None", "ranksep=0.65")
            if "->" in mg_dot or "node" in mg_dot or "label" in mg_dot:
                dot_text = mg_dot
                engine_used = "memory_graph"
        except Exception as exc:
            logger.debug("memory_graph package unavailable or skipped (%s); using structured DOT", exc)

    if not dot_text:
        dot_text = _structured_to_dot(structured)

    if render_svg:
        svg_text = _dot_to_svg(dot_text)

    return {
        "engine": engine_used,
        "has_dot_binary": has_graphviz_dot(),
        "svg": svg_text,
        "dot": dot_text,
        "graph": structured,
    }
