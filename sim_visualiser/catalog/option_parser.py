"""AST-based CLI option, code-structure, and inline teaching annotation extractor."""

from __future__ import annotations

import ast
import logging
from pathlib import Path
from typing import Any

from sim_visualiser.core.compat_shim import preprocess_python2_source

logger = logging.getLogger("sim_visualiser.catalog.option_parser")


def _literal_eval_safe(node: ast.AST | None) -> Any:
    """Safely evaluate an AST literal or return a clean string fallback."""
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except Exception:
        if hasattr(ast, "unparse"):
            return ast.unparse(node)
        return str(node)


def _parse_ast_safe(source: str, rel_path: str) -> ast.Module | None:
    """Parse Python source into AST, applying Py2 print shim automatically if needed."""
    try:
        return ast.parse(source)
    except SyntaxError as exc:
        logger.info("SyntaxError parsing %s (%s); applying Py2 print compat shim", rel_path, exc)
        patched = preprocess_python2_source(source)
        try:
            return ast.parse(patched)
        except SyntaxError as exc2:
            logger.warning("Failed to parse %s even after compat shim: %s", rel_path, exc2)
            return None


def extract_script_options(script_path: Path, rel_path: str = "") -> list[dict[str, Any]]:
    """Extract OptionParser.add_option definitions directly from script AST."""
    if not script_path.exists():
        return []

    source = script_path.read_text(encoding="utf-8", errors="replace")
    tree = _parse_ast_safe(source, rel_path or script_path.name)
    if tree is None:
        return []

    options: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr == "add_option"):
            continue

        flags: list[str] = []
        for arg in node.args:
            val = _literal_eval_safe(arg)
            if isinstance(val, str) and val.startswith("-"):
                flags.append(val)

        kw: dict[str, Any] = {}
        for k in node.keywords:
            if k.arg:
                kw[k.arg] = _literal_eval_safe(k.value)

        short_flag = next((f for f in flags if f.startswith("-") and not f.startswith("--")), "")
        long_flag = next((f for f in flags if f.startswith("--")), "")
        action = kw.get("action", "store")
        opt_type = "bool" if action in ("store_true", "store_false") else str(kw.get("type", "string"))
        default_val = kw.get("default")
        if opt_type == "bool" and default_val is None:
            default_val = action == "store_false"

        options.append(
            {
                "short": short_flag,
                "long": long_flag,
                "flag": short_flag or long_flag,
                "dest": str(kw.get("dest", "")),
                "type": opt_type,
                "action": action,
                "default": default_val,
                "help": str(kw.get("help", "")).strip(),
            }
        )

    return options


def inspect_script_structure(script_path: Path, rel_path: str = "") -> dict[str, Any]:
    """Return classes, functions, parse_args line, and line count for code navigation."""
    if not script_path.exists():
        return {"line_count": 0, "classes": [], "functions": [], "parse_line": 1, "has_main_guard": False}

    source = script_path.read_text(encoding="utf-8", errors="replace")
    lines = source.splitlines()
    parse_line = next((idx for idx, ln in enumerate(lines, start=1) if "parse_args()" in ln), 1)
    tree = _parse_ast_safe(source, rel_path or script_path.name)
    if tree is None:
        return {
            "line_count": len(lines),
            "classes": [],
            "functions": [],
            "parse_line": parse_line,
            "has_main_guard": "__main__" in source,
        }

    classes: list[dict[str, Any]] = []
    functions: list[dict[str, Any]] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = []
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    methods.append(
                        {
                            "name": item.name,
                            "line": item.lineno,
                            "end_line": getattr(item, "end_lineno", item.lineno),
                            "args": [a.arg for a in item.args.args if a.arg != "self"],
                        }
                    )
            classes.append(
                {
                    "name": node.name,
                    "line": node.lineno,
                    "end_line": getattr(node, "end_lineno", node.lineno),
                    "methods": methods,
                }
            )
        elif isinstance(node, ast.FunctionDef):
            functions.append(
                {
                    "name": node.name,
                    "line": node.lineno,
                    "end_line": getattr(node, "end_lineno", node.lineno),
                    "args": [a.arg for a in node.args.args],
                }
            )

    return {
        "line_count": len(lines),
        "classes": classes,
        "functions": functions,
        "parse_line": parse_line,
        "has_main_guard": "__main__" in source and "__name__" in source,
    }


def build_code_annotations(
    structure: dict[str, Any],
    glossary: dict[str, str],
    primer: dict[str, Any],
    script_path: Path | None = None,
) -> dict[int, dict[str, str]]:
    """Generate beginner-friendly inline code comments mapped to exact line numbers."""
    from sim_visualiser.core.code_explainer import analyze_script_lines

    annotations: dict[int, dict[str, str]] = {}

    if primer.get("purpose"):
        annotations[1] = {
            "badge": "Script Overview",
            "comment": f"{primer['purpose']} ({primer.get('teaches', '')})",
        }

    for sec in primer.get("key_sections", []):
        start = int(sec.get("start", 1))
        annotations[start] = {
            "badge": sec.get("label", "Key Section"),
            "comment": sec.get("note", ""),
        }

    for cls in structure.get("classes", []):
        cls_name = cls["name"]
        cls_line = int(cls["line"])
        if cls_line not in annotations:
            annotations[cls_line] = {
                "badge": f"Class {cls_name}",
                "comment": f"Models the `{cls_name}` system component and holds its live state.",
            }
        for meth in cls.get("methods", []):
            m_line = int(meth["line"])
            full_key = f"{cls_name}.{meth['name']}"
            desc = glossary.get(full_key) or glossary.get(meth["name"])
            if not desc:
                if meth["name"] == "__init__":
                    desc = f"Initializes `{cls_name}` hardware/memory tables before simulation begins."
                else:
                    args_txt = ", ".join(meth.get("args", [])) or "no extra args"
                    desc = f"Performs `{meth['name']}` ({args_txt}) on `{cls_name}`."
            annotations[m_line] = {"badge": full_key, "comment": desc}

    for fn in structure.get("functions", []):
        f_line = int(fn["line"])
        f_name = fn["name"]
        desc = glossary.get(f_name) or f"Helper function `{f_name}({', '.join(fn.get('args', []))})`."
        if f_line not in annotations:
            annotations[f_line] = {"badge": f"{f_name}()", "comment": desc}

    parse_line = int(structure.get("parse_line", 1))
    if parse_line > 1 and parse_line not in annotations:
        annotations[parse_line] = {
            "badge": "Simulation Entry",
            "comment": "Reads CLI parameters and launches the main simulation loop right below.",
        }

    # Add concise Memory Read / Call / Write comments on key executable lines
    if script_path is not None and script_path.exists() and script_path.suffix == ".py":
        line_map = analyze_script_lines(str(script_path))
        added_mem = 0
        for ln, info in sorted(line_map.items()):
            if ln in annotations or added_mem >= 28:
                continue
            subs = info.get("subscripts", [])
            calls = info.get("calls", [])
            writes = info.get("writes", [])
            if subs and (writes or calls):
                annotations[ln] = {
                    "badge": "Memory & Call",
                    "comment": f"Reads {', '.join(subs[:2])}" + (f" | Calls {', '.join(calls[:2])}" if calls else "") + (f" | Updates {', '.join(writes[:2])}" if writes else ""),
                }
                added_mem += 1
            elif len(calls) >= 1 and ln >= parse_line:
                annotations[ln] = {
                    "badge": "Action Call",
                    "comment": f"Invokes {', '.join(calls[:2])} to advance the simulation.",
                }
                added_mem += 1

    return annotations
