"""memory_graph integration with DOT/SVG output and structured JSON fallback."""

from __future__ import annotations

import html
import logging
import shutil
import subprocess
from typing import Any

logger = logging.getLogger("sim_visualiser.engines.memory_graph")


_DOT_HEALTH: bool | None = None


def has_graphviz_dot() -> bool:
    """Return True if the system Graphviz `dot` executable is on PATH."""
    return shutil.which("dot") is not None


def _build_structured_graph(scope: dict[str, Any], max_nodes: int = 36) -> dict[str, Any]:
    """Build a deterministic node-edge Python reference graph for fallback and inspection."""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    seen_ids: dict[int, str] = {}

    root_id = "frame_scope"
    nodes.append(
        {
            "id": root_id,
            "label": "Active Scope",
            "kind": "frame",
            "fields": [],
        }
    )

    def add_value(val: Any, label_hint: str, depth: int) -> str:
        obj_key = id(val)
        is_container = isinstance(val, (list, tuple, dict, set)) or hasattr(val, "__dict__")
        if is_container and obj_key in seen_ids:
            return seen_ids[obj_key]
        if len(nodes) >= max_nodes:
            trunc_id = f"trunc_{len(nodes)}"
            if not any(n["id"] == trunc_id for n in nodes):
                nodes.append({"id": trunc_id, "label": "...", "kind": "primitive", "fields": []})
            return trunc_id

        node_id = f"n_{len(nodes)}_{obj_key % 10000}"
        if is_container:
            seen_ids[obj_key] = node_id

        if isinstance(val, (int, float, bool, str)) or val is None:
            txt = repr(val)
            if len(txt) > 36:
                txt = txt[:33] + "..."
            nodes.append({"id": node_id, "label": f"{label_hint}: {txt}", "kind": "primitive", "fields": []})
            return node_id

        if isinstance(val, (list, tuple)):
            kind_name = type(val).__name__
            items = list(val)[:8]
            nodes.append(
                {
                    "id": node_id,
                    "label": f"{kind_name} (len={len(val)})",
                    "kind": "sequence",
                    "fields": [f"[{i}] = {repr(v)[:28]}" for i, v in enumerate(items)],
                }
            )
            if depth < 2:
                for i, item in enumerate(items[:4]):
                    if isinstance(item, (list, dict, tuple)) or hasattr(item, "__dict__"):
                        child_id = add_value(item, f"[{i}]", depth + 1)
                        edges.append({"from": node_id, "to": child_id, "label": f"[{i}]"})
            return node_id

        if isinstance(val, dict):
            items = list(val.items())[:8]
            nodes.append(
                {
                    "id": node_id,
                    "label": f"dict (len={len(val)})",
                    "kind": "dict",
                    "fields": [f"{repr(k)[:16]}: {repr(v)[:24]}" for k, v in items],
                }
            )
            if depth < 2:
                for k, v in items[:4]:
                    if isinstance(v, (list, dict, tuple)) or hasattr(v, "__dict__"):
                        child_id = add_value(v, str(k), depth + 1)
                        edges.append({"from": node_id, "to": child_id, "label": str(k)[:16]})
            return node_id

        if hasattr(val, "__dict__"):
            attrs = [(k, v) for k, v in vars(val).items() if not k.startswith("_")][:10]
            nodes.append(
                {
                    "id": node_id,
                    "label": f"{type(val).__name__}",
                    "kind": "object",
                    "fields": [f"{k} = {repr(v)[:24]}" for k, v in attrs[:6]],
                }
            )
            if depth < 2:
                for k, v in attrs[:5]:
                    if isinstance(v, (list, dict, tuple)) or hasattr(v, "__dict__"):
                        child_id = add_value(v, k, depth + 1)
                        edges.append({"from": node_id, "to": child_id, "label": k})
            return node_id

        nodes.append({"id": node_id, "label": repr(val)[:36], "kind": "primitive", "fields": []})
        return node_id

    for var_name, var_val in list(scope.items())[:14]:
        child = add_value(var_val, var_name, 0)
        edges.append({"from": root_id, "to": child, "label": var_name})

    return {"nodes": nodes, "edges": edges}


def _dot_to_svg(dot_source: str) -> str | None:
    """Render DOT source to SVG string via Graphviz `dot` executable with caching and strict timeout."""
    global _DOT_HEALTH
    if _DOT_HEALTH is False or not has_graphviz_dot():
        return None
    try:
        proc = subprocess.run(
            ["dot", "-Tsvg"],
            input=dot_source,
            text=True,
            capture_output=True,
            timeout=2.0,
        )
        if proc.returncode == 0 and "<svg" in proc.stdout:
            _DOT_HEALTH = True
            return proc.stdout
        logger.debug("dot exited %d: %s", proc.returncode, proc.stderr[:200])
        _DOT_HEALTH = False
    except Exception as exc:
        logger.info("Graphviz dot subprocess unavailable/timed out (%s); using fast browser graph fallback", exc)
        _DOT_HEALTH = False
    return None


def _structured_to_dot(graph_data: dict[str, Any]) -> str:
    """Convert structured nodes/edges into clean Graphviz DOT syntax."""
    lines = [
        'digraph memory_graph {',
        '  rankdir=LR;',
        '  node [shape=record, fontname="Segoe UI, sans-serif", fontsize=10, style="filled,rounded"];',
        '  edge [fontname="Segoe UI, sans-serif", fontsize=9, color="#64748b"];',
    ]
    colors = {
        "frame": "#dbeafe",
        "object": "#ede9fe",
        "dict": "#dcfce7",
        "sequence": "#fef3c7",
        "primitive": "#f1f5f9",
    }
    for n in graph_data["nodes"]:
        fill = colors.get(n["kind"], "#f1f5f9")
        parts = [html.escape(n["label"])] + [html.escape(f) for f in n.get("fields", [])]
        rec_label = " | ".join(p.replace("{", "(").replace("}", ")").replace("<", "&lt;").replace(">", "&gt;") for p in parts)
        lines.append(f'  "{n["id"]}" [label="{{{rec_label}}}", fillcolor="{fill}", color="#94a3b8"];')
    for e in graph_data["edges"]:
        lbl = e.get("label", "").replace('"', "'")
        lines.append(f'  "{e["from"]}" -> "{e["to"]}" [label="{lbl}"];')
    lines.append("}")
    return "\n".join(lines)


def capture_memory_graph(scope: dict[str, Any], render_svg: bool = True) -> dict[str, Any]:
    """Generate a memory_graph visualization using `memory_graph` library with safe fallback."""
    structured = _build_structured_graph(scope)
    dot_text = ""
    svg_text: str | None = None
    engine_used = "fallback_structured"

    if scope:
        try:
            import memory_graph as mg  # type: ignore

            if hasattr(mg, "config") and hasattr(mg.config, "max_tree_depth"):
                mg.config.max_tree_depth = 3
            digraph = mg.create_graph(scope)
            dot_text = str(getattr(digraph, "source", digraph))
            engine_used = "memory_graph"
            if render_svg:
                svg_text = _dot_to_svg(dot_text)
        except Exception as exc:
            logger.debug("memory_graph unavailable or skipped (%s); using structured DOT", exc)
            dot_text = _structured_to_dot(structured)
            if render_svg:
                svg_text = _dot_to_svg(dot_text)
    else:
        dot_text = _structured_to_dot(structured)
        if render_svg:
            svg_text = _dot_to_svg(dot_text)

    return {
        "engine": engine_used,
        "has_dot_binary": bool(_DOT_HEALTH) if _DOT_HEALTH is not None else has_graphviz_dot(),
        "svg": svg_text,
        "dot": dot_text,
        "graph": structured,
    }
