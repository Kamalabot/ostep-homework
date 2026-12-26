"""Step-by-step, function-wise, and script-wise Python execution engine with Call Stack, Heap, and Data-Flow telemetry."""

from __future__ import annotations

import bdb
import io
import logging
import os
import queue
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

from sim_visualiser.catalog.registry import get_catalog_entry
from sim_visualiser.config import MAX_SCRIPT_STEPS, MAX_STEP_HISTORY, REPO_ROOT
from sim_visualiser.core.code_explainer import analyze_script_lines, build_rich_explainer
from sim_visualiser.core.compat_shim import (
    build_headless_tk_module,
    compile_with_py2_compat,
    py2_div,
)
from sim_visualiser.core.state_extractor import (
    extract_execution_scopes,
    extract_hardware_state,
)
from sim_visualiser.engines.memory_graph_engine import capture_memory_graph
from sim_visualiser.engines.vectormation_engine import generate_vectormation_bundle
from sim_visualiser.engines.viztracer_engine import run_with_viztracer

logger = logging.getLogger("sim_visualiser.core.step_debugger")

_EXEC_LOCK = threading.Lock()


class _TeeBuffer(io.StringIO):
    """Captures stdout/stderr writes and tracks incremental deltas per step."""

    def __init__(self) -> None:
        super().__init__()
        self._last_read = 0

    def read_delta(self) -> str:
        full = self.getvalue()
        delta = full[self._last_read :]
        self._last_read = len(full)
        return delta


def _make_win_safe_popen(orig_popen: Any) -> Any:
    """Wrap os.popen so Windows runs of OSTEP `cat <file>` return file text cleanly."""

    def _win_safe_popen(cmd: str, *args: Any, **kwargs: Any) -> Any:
        if sys.platform == "win32" and cmd.startswith("cat "):
            target = Path(cmd[4:].strip())
            if target.exists():
                return io.StringIO(target.read_text(encoding="utf-8", errors="replace"))
        return orig_popen(cmd, *args, **kwargs)

    return _win_safe_popen


def _load_script_code(script_path: Path, rel_path: str) -> tuple[Any, list[str], bool]:
    """Read and compile an OSTEP script, applying Py2 compatibility shim when required."""
    raw = script_path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    code, patched = compile_with_py2_compat(raw, str(script_path))
    if patched:
        logger.info("Applied Py2 print/Tkinter/division compatibility shim to %s", rel_path)
    return code, lines, patched


def _extract_call_args(frame: Any) -> dict[str, str]:
    """Format function call arguments concisely without mutating execution."""
    code_obj = frame.f_code
    arg_count = code_obj.co_argcount
    out: dict[str, str] = {}
    for name in code_obj.co_varnames[:arg_count]:
        if name == "self":
            continue
        if name in frame.f_locals:
            try:
                r = repr(frame.f_locals[name])
                out[name] = r if len(r) <= 36 else r[:33] + "..."
            except Exception:
                pass
    return out


def _build_step_snapshot(
    step_idx: int,
    meta: dict[str, Any],
    lines: list[str],
    line_analyses: dict[int, dict[str, Any]],
    line_no: int,
    func_name: str,
    event: str,
    frame: Any,
    stdout_delta: str,
    stdout_full: str,
    prev_hw: dict[str, Any] | None,
    prev_watch: dict[str, str] | None,
    return_val: str | None = None,
    include_memory_graph: bool = True,
    render_mg_svg: bool = True,
    full_item_cap: int = 512,
    use_mg_dot: bool = True,
) -> dict[str, Any]:
    """Construct a rich synchronized UI snapshot with hardware, Call Stack, memory_graph, and Data Flow."""
    line_text = lines[line_no - 1] if 1 <= line_no <= len(lines) else ""
    hw_state = extract_hardware_state(meta["peripheral"], frame.f_locals, frame.f_globals, frame=frame)
    exec_scopes = extract_execution_scopes(
        frame=frame,
        script_path=meta.get("path"),
        f_locals=frame.f_locals,
        f_globals=frame.f_globals,
    )
    watch_vars = exec_scopes["watch_vars"]

    call_args = _extract_call_args(frame) if event == "call" else None
    l_analysis = line_analyses.get(
        line_no,
        {"calls": [], "reads": [], "scalar_reads": [], "writes": [], "subscripts": [], "branch": "", "expr": "", "op_kind": ""},
    )

    narration = build_rich_explainer(
        meta=meta,
        line_no=line_no,
        line_text=line_text,
        func_name=func_name,
        event=event,
        line_analysis=l_analysis,
        f_locals=frame.f_locals,
        f_globals=frame.f_globals,
        prev_hw=prev_hw,
        curr_hw=hw_state,
        prev_watch=prev_watch,
        curr_watch=watch_vars,
        call_args=call_args,
        return_val=return_val,
        stdout_delta=stdout_delta,
        exec_scopes=exec_scopes,
    )

    mem_graph = (
        capture_memory_graph(exec_scopes, render_svg=render_mg_svg, full_item_cap=full_item_cap, use_mg_dot=use_mg_dot)
        if include_memory_graph
        else None
    )

    call_stack: list[dict[str, Any]] = []
    cur = frame
    while cur is not None and len(call_stack) < 16:
        if cur.f_code.co_filename == frame.f_code.co_filename:
            call_stack.append(
                {
                    "func": cur.f_code.co_name if cur.f_code.co_name != "<module>" else "Main Script",
                    "line": cur.f_lineno,
                }
            )
        cur = cur.f_back

    return {
        "step_index": step_idx,
        "line": line_no,
        "line_text": line_text,
        "func": func_name,
        "event": event,
        "stdout_delta": stdout_delta,
        "stdout": stdout_full[-6000:],
        "hardware": hw_state,
        "narration": narration,
        "watch_vars": watch_vars,
        "call_stack": call_stack,
        "memory_graph": mem_graph,
    }


class _InteractiveBdb(bdb.Bdb):
    """Bdb tracer paused at target script lines or function calls for live WebSocket stepping."""

    def __init__(self, target_path: Path, session: "DebugSession") -> None:
        super().__init__()
        self.target_canonic = self.canonic(str(target_path))
        self.session = session

    def _is_target(self, frame: Any) -> bool:
        return self.canonic(frame.f_code.co_filename) == self.target_canonic

    def user_call(self, frame: Any, argument_list: Any) -> None:
        if self._is_target(frame):
            self.session._on_pause(frame, "call")

    def user_line(self, frame: Any) -> None:
        if self._is_target(frame):
            self.session._on_pause(frame, "line")

    def user_return(self, frame: Any, return_value: Any) -> None:
        if self._is_target(frame):
            rv_str = None
            try:
                rv_str = repr(return_value)
                if len(rv_str) > 48:
                    rv_str = rv_str[:45] + "..."
            except Exception:
                pass
            self.session._on_pause(frame, "return", return_val=rv_str)


class DebugSession:
    """Manages an interactive line/function debugging session with step-back history."""

    def __init__(self, sim_id: str, cli_args: list[str], mode: str = "step") -> None:
        self.sim_id = sim_id
        self.cli_args = cli_args
        self.mode = mode
        meta = get_catalog_entry(sim_id)
        if meta is None or meta["kind"] != "python":
            raise ValueError(f"Interactive Python debugger requires a Python simulator, got: {sim_id}")
        self.meta = meta
        self.script_path = REPO_ROOT / meta["path"]
        self.code, self.lines, self.py2_patched = _load_script_code(self.script_path, meta["path"])
        self.line_analyses = analyze_script_lines(str(self.script_path))

        self.cmd_queue: queue.Queue[str] = queue.Queue()
        self.event_queue: queue.Queue[dict[str, Any]] = queue.Queue()
        self.breakpoints: set[int] = set()
        self.history: list[dict[str, Any]] = []
        self.cursor: int = -1
        self.finished: bool = False
        self.stopped: bool = False

        self._stdout_buf = _TeeBuffer()
        self._prev_hw: dict[str, Any] | None = None
        self._prev_watch: dict[str, str] | None = None
        self._step_counter = 0
        self._current_mode = mode
        self._skip_setup_until_line = self._detect_sim_entry_line()
        self._debugger: _InteractiveBdb | None = None
        self._thread = threading.Thread(target=self._worker_run, daemon=True, name=f"debug-{sim_id}")

    def _detect_sim_entry_line(self) -> int:
        for idx, text in enumerate(self.lines, start=1):
            if "parse_args()" in text:
                return min(len(self.lines), idx + 1)
        return 1

    def start(self) -> None:
        logger.info("Starting DebugSession(%s, mode=%s, args=%s)", self.sim_id, self.mode, self.cli_args)
        self._thread.start()

    def send_command(self, cmd: str, breakpoints: list[int] | None = None) -> dict[str, Any] | None:
        if breakpoints is not None:
            self.breakpoints = {int(b) for b in breakpoints}

        if cmd == "step_back":
            if self.cursor > 0:
                self.cursor -= 1
                return {"type": "step", "snapshot": self.history[self.cursor], "cursor": self.cursor, "total_history": len(self.history), "finished": self.finished}
            if self.history:
                return {"type": "step", "snapshot": self.history[0], "cursor": 0, "total_history": len(self.history), "finished": self.finished}
            return None

        if cmd in ("step_into", "step_over", "next_func") and self.cursor < len(self.history) - 1:
            self.cursor += 1
            return {"type": "step", "snapshot": self.history[self.cursor], "cursor": self.cursor, "total_history": len(self.history), "finished": self.finished}

        if self.finished:
            return {"type": "finished", "cursor": self.cursor, "total_history": len(self.history), "stdout": self._stdout_buf.getvalue()}

        self.cmd_queue.put(cmd)
        try:
            return self.event_queue.get(timeout=15.0)
        except queue.Empty:
            logger.warning("Timed out waiting for debugger pause on %s", self.sim_id)
            return {"type": "error", "message": "Debugger step timed out waiting for simulator."}

    def jump_to_history(self, idx: int) -> dict[str, Any] | None:
        if 0 <= idx < len(self.history):
            self.cursor = idx
            return {"type": "step", "snapshot": self.history[idx], "cursor": self.cursor, "total_history": len(self.history), "finished": self.finished}
        return None

    def stop(self) -> None:
        self.stopped = True
        self.cmd_queue.put("stop")

    def _should_pause(self, frame: Any, event: str) -> bool:
        line_no = frame.f_lineno
        if line_no in self.breakpoints and event == "line":
            return True
        if self._current_mode == "skip_setup":
            if line_no >= self._skip_setup_until_line and event == "line":
                self._current_mode = "step"
                return True
            return False
        if self._current_mode == "continue":
            return False
        if self._current_mode == "function":
            return event in ("call", "return") and frame.f_code.co_name != "<module>"
        return event == "line"

    def _on_pause(self, frame: Any, event: str, return_val: str | None = None) -> None:
        if self.stopped or self._debugger is None:
            raise bdb.BdbQuit
        if not self._should_pause(frame, event):
            return

        if len(self.history) >= MAX_STEP_HISTORY:
            self.history.pop(0)

        snap = _build_step_snapshot(
            step_idx=self._step_counter,
            meta=self.meta,
            lines=self.lines,
            line_analyses=self.line_analyses,
            line_no=frame.f_lineno,
            func_name=frame.f_code.co_name,
            event=event,
            frame=frame,
            stdout_delta=self._stdout_buf.read_delta(),
            stdout_full=self._stdout_buf.getvalue(),
            prev_hw=self._prev_hw,
            prev_watch=self._prev_watch,
            return_val=return_val,
            include_memory_graph=True,
            render_mg_svg=False,
            full_item_cap=4096,
        )
        self._prev_hw = snap["hardware"]
        self._prev_watch = snap["watch_vars"]
        self._step_counter += 1
        self.history.append(snap)
        self.cursor = len(self.history) - 1

        self.event_queue.put(
            {
                "type": "step",
                "snapshot": snap,
                "cursor": self.cursor,
                "total_history": len(self.history),
                "finished": False,
            }
        )

        while not self.stopped:
            try:
                cmd = self.cmd_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if cmd == "stop":
                self.stopped = True
                self._debugger.set_quit()
                return
            if cmd == "step_into":
                self._current_mode = "step"
                self._debugger.set_step()
                return
            if cmd == "step_over":
                self._current_mode = "step"
                self._debugger.set_next(frame)
                return
            if cmd == "next_func":
                self._current_mode = "function"
                self._debugger.set_step()
                return
            if cmd == "skip_setup":
                self._current_mode = "skip_setup"
                self._debugger.set_step()
                return
            if cmd == "continue":
                self._current_mode = "continue"
                self._debugger.set_continue()
                return

    def _worker_run(self) -> None:
        with _EXEC_LOCK:
            orig_argv = list(sys.argv)
            orig_cwd = os.getcwd()
            orig_stdout, orig_stderr = sys.stdout, sys.stderr
            orig_tk = sys.modules.get("tkinter")
            orig_tk2 = sys.modules.get("Tkinter")
            orig_popen = os.popen
            os.popen = _make_win_safe_popen(orig_popen)  # type: ignore[assignment]

            tk_stub = build_headless_tk_module()
            sys.modules["tkinter"] = tk_stub
            sys.modules["Tkinter"] = tk_stub
            sys.argv = [str(self.script_path), *self.cli_args]
            sys.stdout = self._stdout_buf
            sys.stderr = self._stdout_buf

            try:
                first_cmd = self.cmd_queue.get(timeout=30.0)
                if first_cmd == "stop":
                    return
                if first_cmd == "skip_setup":
                    self._current_mode = "skip_setup"
                elif first_cmd == "next_func":
                    self._current_mode = "function"
                elif first_cmd == "continue":
                    self._current_mode = "continue"
            except queue.Empty:
                return

            ns: dict[str, Any] = {"__name__": "__main__", "__file__": str(self.script_path), "_py2_div": py2_div}
            dbg = _InteractiveBdb(self.script_path, self)
            self._debugger = dbg
            error_msg = None
            try:
                os.chdir(self.script_path.parent)
                dbg.run(self.code, ns, ns)
            except bdb.BdbQuit:
                logger.info("Debug session %s stopped by user", self.sim_id)
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    error_msg = f"Simulator exited with status {exc.code}"
            except Exception as exc:
                error_msg = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=5)}"
                logger.warning("Runtime error in %s: %s", self.sim_id, error_msg)
            finally:
                os.popen = orig_popen  # type: ignore[assignment]
                os.chdir(orig_cwd)
                sys.argv = orig_argv
                sys.stdout, sys.stderr = orig_stdout, orig_stderr
                if orig_tk is not None:
                    sys.modules["tkinter"] = orig_tk
                else:
                    sys.modules.pop("tkinter", None)
                if orig_tk2 is not None:
                    sys.modules["Tkinter"] = orig_tk2
                else:
                    sys.modules.pop("Tkinter", None)
                self.finished = True
                vm_bundle = generate_vectormation_bundle(
                    self.sim_id,
                    self.meta["title"],
                    self.meta["peripheral"],
                    self.history,
                )
                self.event_queue.put(
                    {
                        "type": "finished",
                        "cursor": self.cursor,
                        "total_history": len(self.history),
                        "stdout": self._stdout_buf.getvalue(),
                        "error": error_msg,
                        "vectormation": vm_bundle,
                    }
                )


def run_script_full(sim_id: str, cli_args: list[str], mode: str = "script") -> dict[str, Any]:
    """Execute an OSTEP Python script, recording VizTracer timeline, Call Stack memory_graphs, and VectorMation."""
    meta = get_catalog_entry(sim_id)
    if meta is None or meta["kind"] != "python":
        raise ValueError(f"Expected Python simulator ID, got: {sim_id}")

    script_path = REPO_ROOT / meta["path"]
    code, lines, py2_patched = _load_script_code(script_path, meta["path"])
    line_analyses = analyze_script_lines(str(script_path))
    parse_line = int(meta.get("structure", {}).get("parse_line", 1))

    checkpoints: list[dict[str, Any]] = []
    stdout_buf = _TeeBuffer()
    prev_hw: list[dict[str, Any] | None] = [None]
    prev_watch: list[dict[str, str] | None] = [None]
    line_counter = [0]
    seen_setup_keys: set[str] = set()
    compactions = [0]
    eligible_counter = [0]
    per_func_hits: dict[str, int] = {}
    per_line_hits: dict[tuple[str, int], int] = {}
    mg_dot_budget_end = [time.perf_counter() + 2.5]
    target_canonic = os.path.normcase(os.path.abspath(str(script_path)))
    _SKIP_CALL_BODIES = {"memoryDump", "dump", "fillPage", "initPageDir", "initPageTablePage", "init_memory"}
    _INIT_HEAVY = ("init", "fill", "Init", "__init__", "findFree", "procAlloc")
    _MICRO_HELPERS = {
        "zassert", "dospace", "get_reg", "set_reg", "get_regnum", "get_regname",
        "get_cond", "set_cond", "get_condlist", "get_regnums", "get_pc", "set_pc",
        "getcurr", "gettid", "isdone", "removecommas", "getarg",
    }

    def trace_collector(frame: Any, event: str, arg: Any) -> Any:
        if os.path.normcase(os.path.abspath(frame.f_code.co_filename)) != target_canonic:
            return None
        fn = frame.f_code.co_name
        if event == "call" and fn in _SKIP_CALL_BODIES:
            return None
        if fn in _MICRO_HELPERS and mode == "script":
            return None
        if event == "line":
            line_counter[0] += 1
        if line_counter[0] > MAX_SCRIPT_STEPS:
            return None

        ln = frame.f_lineno
        txt = lines[ln - 1] if 1 <= ln <= len(lines) else ""

        # Before parse_args(): capture module imports, class/def bindings, and parser/options setup
        if fn == "<module>" and ln < parse_line:
            curr_keys = {k for k in frame.f_globals.keys() if not k.startswith("__")}
            new_keys = curr_keys - seen_setup_keys
            is_import_or_def = txt.lstrip().startswith(("import ", "from ", "class ", "def ")) or "parse_args" in txt
            if not (new_keys or is_import_or_def):
                return trace_collector
            seen_setup_keys.update(new_keys)
            should_capture = True
        else:
            l_info = line_analyses.get(ln, {})
            has_mem_read = bool(l_info.get("subscripts"))
            has_mem_or_call = bool(has_mem_read or l_info.get("calls") or l_info.get("writes"))

            if any(fn.startswith(p) for p in _INIT_HEAVY):
                per_func_hits[fn] = per_func_hits.get(fn, 0) + 1
                if per_func_hits[fn] > 6 and event != "return":
                    return trace_collector

            # Prevent tight initialization/data loops (e.g. range(1024)) from flooding all 220 slots
            if event == "line":
                lk = (fn, ln)
                hits = per_line_hits.get(lk, 0) + 1
                per_line_hits[lk] = hits
                if hits > 8 and (hits & (hits - 1)) != 0:
                    return trace_collector

            if mode == "function":
                should_capture = event in ("call", "return") and fn != "<module>"
            else:
                should_capture = (
                    (event in ("call", "return") and fn != "<module>")
                    or (event == "line" and (has_mem_read or "print" in txt or has_mem_or_call))
                    or (event == "line" and line_counter[0] % 8 == 1)
                )

        if should_capture:
            eligible_counter[0] += 1
            stride = 1 << min(compactions[0], 5)
            if eligible_counter[0] % stride != 0:
                return trace_collector
            if len(checkpoints) >= 220:
                checkpoints[:] = checkpoints[::2]
                compactions[0] += 1

            rv = None
            if event == "return":
                try:
                    rv = repr(arg)[:48]
                except Exception:
                    pass
            use_mg = (event in ("call", "return") or len(checkpoints) % 4 == 0) and (time.perf_counter() < mg_dot_budget_end[0])
            snap = _build_step_snapshot(
                step_idx=len(checkpoints),
                meta=meta,
                lines=lines,
                line_analyses=line_analyses,
                line_no=ln,
                func_name=fn,
                event=event,
                frame=frame,
                stdout_delta=stdout_buf.read_delta(),
                stdout_full=stdout_buf.getvalue(),
                prev_hw=prev_hw[0],
                prev_watch=prev_watch[0],
                return_val=rv,
                include_memory_graph=True,
                render_mg_svg=False,
                full_item_cap=128,
                use_mg_dot=use_mg,
            )
            prev_hw[0] = snap["hardware"]
            prev_watch[0] = snap["watch_vars"]
            checkpoints.append(snap)
        return trace_collector

    def run_viz_only() -> None:
        ns_viz: dict[str, Any] = {"__name__": "__main__", "__file__": str(script_path), "_py2_div": py2_div}
        exec(code, ns_viz, ns_viz)

    def run_checkpoints() -> None:
        mg_dot_budget_end[0] = time.perf_counter() + 2.5
        ns: dict[str, Any] = {"__name__": "__main__", "__file__": str(script_path), "_py2_div": py2_div}
        prev_trace = sys.gettrace()
        sys.settrace(trace_collector)
        try:
            exec(code, ns, ns)
        finally:
            sys.settrace(prev_trace)

            class _FinalFrame:
                def __init__(self, f_ns: dict[str, Any]) -> None:
                    self.f_locals = f_ns
                    self.f_globals = f_ns
                    self.f_lineno = len(lines)
                    self.f_code = type(
                        "C",
                        (),
                        {
                            "co_filename": str(script_path),
                            "co_name": "<module>",
                            "co_varnames": (),
                            "co_argcount": 0,
                        },
                    )()
                    self.f_back = None

            final_snap = _build_step_snapshot(
                step_idx=len(checkpoints),
                meta=meta,
                lines=lines,
                line_analyses=line_analyses,
                line_no=len(lines),
                func_name="<module>",
                event="return",
                frame=_FinalFrame(ns),
                stdout_delta=stdout_buf.read_delta(),
                stdout_full=stdout_buf.getvalue(),
                prev_hw=prev_hw[0],
                prev_watch=prev_watch[0],
                include_memory_graph=True,
                render_mg_svg=False,
                full_item_cap=4096,
            )
            checkpoints.append(final_snap)

    with _EXEC_LOCK:
        orig_argv = list(sys.argv)
        orig_cwd = os.getcwd()
        orig_stdout, orig_stderr = sys.stdout, sys.stderr
        orig_tk = sys.modules.get("tkinter")
        orig_tk2 = sys.modules.get("Tkinter")
        orig_popen = os.popen
        os.popen = _make_win_safe_popen(orig_popen)  # type: ignore[assignment]

        tk_stub = build_headless_tk_module()
        sys.modules["tkinter"] = tk_stub
        sys.modules["Tkinter"] = tk_stub
        sys.argv = [str(script_path), *cli_args]
        sys.stdout = _TeeBuffer()
        sys.stderr = sys.stdout
        try:
            os.chdir(script_path.parent)
            viz_result = run_with_viztracer(
                sim_id=sim_id,
                script_rel_path=meta["path"],
                glossary=meta.get("function_glossary", {}),
                run_fn=run_viz_only,
            )
            sys.stdout = stdout_buf
            sys.stderr = stdout_buf
            try:
                run_checkpoints()
            except SystemExit:
                pass
            except Exception as exc:
                logger.warning("Checkpoint pass raised %s", exc)
                if not viz_result.get("error"):
                    viz_result["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            os.popen = orig_popen  # type: ignore[assignment]
            os.chdir(orig_cwd)
            sys.argv = orig_argv
            sys.stdout, sys.stderr = orig_stdout, orig_stderr
            if orig_tk is not None:
                sys.modules["tkinter"] = orig_tk
            else:
                sys.modules.pop("tkinter", None)
            if orig_tk2 is not None:
                sys.modules["Tkinter"] = orig_tk2
            else:
                sys.modules.pop("Tkinter", None)

    vm_bundle = generate_vectormation_bundle(
        sim_id=sim_id,
        title=meta["title"],
        peripheral=meta["peripheral"],
        steps=checkpoints,
    )

    return {
        "sim_id": sim_id,
        "mode": mode,
        "py2_compat_applied": py2_patched,
        "stdout": stdout_buf.getvalue(),
        "checkpoints": checkpoints,
        "viztracer": viz_result,
        "vectormation": vm_bundle,
    }
