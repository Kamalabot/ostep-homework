"""Non-invasive Python 2 compatibility shim and headless Tkinter canvas stub."""

from __future__ import annotations

import ast
import logging
import re
import types
from collections import deque
from typing import Any, Callable

logger = logging.getLogger("sim_visualiser.core.compat_shim")

_PRINT_STMT_RE = re.compile(r"^([ \t]*)print\s+(?!\()(.+?)\s*$")


def py2_div(a: Any, b: Any) -> Any:
    """Emulate Python 2 `/` division semantics: int/int -> floor div, float -> true div."""
    if isinstance(a, int) and isinstance(b, int):
        return a // b
    return a / b


class _Py2DivTransformer(ast.NodeTransformer):
    """Rewrites BinOp(Div) into `_py2_div(left, right)` preserving source line numbers."""

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        self.generic_visit(node)
        if isinstance(node.op, ast.Div):
            call = ast.Call(
                func=ast.Name(id="_py2_div", ctx=ast.Load()),
                args=[node.left, node.right],
                keywords=[],
            )
            return ast.copy_location(call, node)
        return node


def compile_with_py2_compat(source: str, filename: str) -> tuple[Any, bool]:
    """Compile Python source, applying Py2 print/Tkinter/division compatibility if needed."""
    try:
        return compile(source, filename, "exec"), False
    except SyntaxError:
        fixed = preprocess_python2_source(source)
        tree = ast.parse(fixed, filename=filename)
        if "division" not in fixed:
            tree = _Py2DivTransformer().visit(tree)
            ast.fix_missing_locations(tree)
        return compile(tree, filename, "exec"), True


def preprocess_python2_source(source: str) -> str:
    """Convert Python 2 print statements and Tkinter imports in-memory for Python 3 execution.

    Preserves exact line count so source line numbers match the original file on disk.
    """
    out_lines: list[str] = []
    for raw_line in source.splitlines():
        stripped = raw_line.strip()
        if stripped == "from Tkinter import *":
            out_lines.append("from tkinter import *")
            continue
        if stripped.startswith("#"):
            out_lines.append(raw_line)
            continue

        match = _PRINT_STMT_RE.match(raw_line)
        if match:
            indent, expr = match.group(1), match.group(2)
            # Strip trailing inline comment outside quotes cautiously if needed
            if expr.endswith(","):
                out_lines.append(f"{indent}print({expr[:-1].strip()}, end=' ')")
            else:
                out_lines.append(f"{indent}print({expr})")
        else:
            out_lines.append(raw_line)

    result = "\n".join(out_lines)
    if source.endswith("\n"):
        result += "\n"
    return result


class HeadlessCanvas:
    """Minimal headless replacement for tkinter.Canvas recording drawn shapes."""

    def __init__(self, master: Any = None, **kwargs: Any) -> None:
        self.master = master
        self.width = kwargs.get("width", 800)
        self.height = kwargs.get("height", 600)
        self._next_id = 1
        self.items: dict[int, dict[str, Any]] = {}

    def pack(self, *args: Any, **kwargs: Any) -> None:
        return None

    def bind(self, *args: Any, **kwargs: Any) -> None:
        return None

    def _create(self, kind: str, *args: Any, **kwargs: Any) -> int:
        item_id = self._next_id
        self._next_id += 1
        self.items[item_id] = {"kind": kind, "coords": list(args), "opts": dict(kwargs)}
        return item_id

    def create_rectangle(self, *args: Any, **kwargs: Any) -> int:
        return self._create("rectangle", *args, **kwargs)

    def create_oval(self, *args: Any, **kwargs: Any) -> int:
        return self._create("oval", *args, **kwargs)

    def create_line(self, *args: Any, **kwargs: Any) -> int:
        return self._create("line", *args, **kwargs)

    def create_text(self, *args: Any, **kwargs: Any) -> int:
        return self._create("text", *args, **kwargs)

    def create_polygon(self, *args: Any, **kwargs: Any) -> int:
        return self._create("polygon", *args, **kwargs)

    def create_arc(self, *args: Any, **kwargs: Any) -> int:
        return self._create("arc", *args, **kwargs)

    def coords(self, item_id: int, *args: Any) -> list[Any]:
        if item_id in self.items:
            if args:
                self.items[item_id]["coords"] = list(args)
            return self.items[item_id]["coords"]
        return []

    def itemconfig(self, item_id: int, **kwargs: Any) -> None:
        if item_id in self.items:
            self.items[item_id]["opts"].update(kwargs)

    def itemconfigure(self, item_id: int, **kwargs: Any) -> None:
        self.itemconfig(item_id, **kwargs)

    def delete(self, item_id: Any) -> None:
        if item_id == "all":
            self.items.clear()
        else:
            self.items.pop(item_id, None)


class HeadlessTk:
    """Headless Tk root that executes `after()` animation callbacks deterministically."""

    def __init__(self, max_ticks: int = 800) -> None:
        self._after_queue: deque[Callable[[], Any]] = deque()
        self._bindings: dict[str, Callable[..., Any]] = {}
        self._max_ticks = max_ticks
        self.stopped = False

    def title(self, *args: Any) -> None:
        return None

    def bind(self, seq: str, callback: Callable[..., Any] | None = None, *args: Any, **kwargs: Any) -> None:
        if callback is not None:
            self._bindings[seq] = callback

    def after(self, _ms: int, callback: Callable[..., Any], *args: Any) -> None:
        if not self.stopped:
            self._after_queue.append(lambda: callback(*args))

    def quit(self) -> None:
        self.stopped = True

    def destroy(self) -> None:
        self.stopped = True

    def mainloop(self) -> None:
        ticks = 0
        logger.info("Entering headless Tk mainloop (max_ticks=%d)", self._max_ticks)
        if not self._after_queue and "<s>" in self._bindings:
            try:
                self._bindings["<s>"](None)
            except Exception as exc:
                logger.warning("Auto-triggering <s> start binding raised %s", exc)
        while self._after_queue and not self.stopped and ticks < self._max_ticks:
            cb = self._after_queue.popleft()
            ticks += 1
            try:
                cb()
                owner = getattr(cb, "__self__", None)
                if owner is not None and (getattr(owner, "is_done", False) or getattr(owner, "isDone", False)):
                    logger.info("Headless Tk loop completed simulation at tick %d", ticks)
                    break
            except SystemExit:
                logger.info("Headless Tk loop finished cleanly via SystemExit at tick %d", ticks)
                break
            except Exception as exc:
                logger.warning("Headless Tk callback raised %s at tick %d", exc, ticks)
                break


class _StubWidget:
    """Generic stub for Tk widgets like Label, Button, Frame."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.opts = dict(kwargs)

    def pack(self, *args: Any, **kwargs: Any) -> None:
        return None

    def grid(self, *args: Any, **kwargs: Any) -> None:
        return None

    def config(self, **kwargs: Any) -> None:
        self.opts.update(kwargs)

    def configure(self, **kwargs: Any) -> None:
        self.opts.update(kwargs)


def build_headless_tk_module(max_ticks: int = 400) -> types.ModuleType:
    """Construct a drop-in module object mimicking tkinter/Tkinter headlessly."""
    mod = types.ModuleType("tkinter")
    mod.Tk = lambda: HeadlessTk(max_ticks=max_ticks)
    mod.Canvas = HeadlessCanvas
    mod.Frame = _StubWidget
    mod.Label = _StubWidget
    mod.Button = _StubWidget
    mod.LEFT = "left"
    mod.RIGHT = "right"
    mod.TOP = "top"
    mod.BOTTOM = "bottom"
    mod.BOTH = "both"
    mod.YES = True
    mod.NO = False
    mod.END = "end"
    mod.ALL = "all"
    mod.N = "n"
    mod.S = "s"
    mod.E = "e"
    mod.W = "w"
    mod.CENTER = "center"
    mod.DISABLED = "disabled"
    mod.NORMAL = "normal"
    return mod
