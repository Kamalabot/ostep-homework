"""VizTracer integration: Chrome-Trace recording, local Perfetto web_dist discovery, and Frame Manipulator."""

from __future__ import annotations

import importlib.util
import json
import logging
import sys
import traceback
from pathlib import Path
from typing import Any, Callable

from sim_visualiser.config import CACHE_DIR, MAX_TRACE_EVENTS, REPO_ROOT

logger = logging.getLogger("sim_visualiser.engines.viztracer")


def get_perfetto_web_dist_dir() -> Path | None:
    """Locate VizTracer's bundled local Perfetto UI (`web_dist`) directory if installed."""
    spec = importlib.util.find_spec("viztracer")
    if spec is None or not spec.origin:
        return None
    candidate = Path(spec.origin).resolve().parent / "web_dist"
    return candidate if candidate.exists() and (candidate / "index.html").exists() else None


def _simplify_trace_events(
    raw_events: list[dict[str, Any]],
    script_rel_path: str,
    glossary: dict[str, str],
) -> list[dict[str, Any]]:
    """Pair X/B/E Chrome Trace events into a filterable Beginner & Frame-Manipulator Waterfall."""
    spans: list[dict[str, Any]] = []
    open_stacks: dict[int, list[dict[str, Any]]] = {}
    target_name = Path(script_rel_path).name
    norm_rel_fwd = script_rel_path.replace("\\", "/")
    norm_rel_bck = script_rel_path.replace("/", "\\")

    for idx, ev in enumerate(raw_events):
        ph = ev.get("ph")
        name = str(ev.get("name", ""))
        tid = int(ev.get("tid", 1)) if isinstance(ev.get("tid"), int) else 1
        ts = float(ev.get("ts", 0.0))

        # Keep spans originating strictly from the target OSTEP script or C/NFS runner
        is_target = (
            norm_rel_fwd in name
            or norm_rel_bck in name
            or f"/{target_name}:" in name
            or f"\\{target_name}:" in name
            or name.startswith(("replay_nfs_trace", "run_c_sim"))
        )
        if not is_target:
            continue

        clean_name = name.split(" (")[0].strip()
        if clean_name.startswith("<"):
            clean_name = "Main Script"

        gloss = ""
        short = clean_name.split(".")[-1]
        for gk, gv in glossary.items():
            if gk.endswith(short) or gk == clean_name:
                gloss = gv
                break

        args_data = ev.get("args") if isinstance(ev.get("args"), dict) else {}

        if ph == "X":
            dur = float(ev.get("dur", 0.0))
            spans.append(
                {
                    "id": idx,
                    "name": clean_name,
                    "raw_name": name,
                    "ts_us": round(ts, 2),
                    "dur_us": round(dur, 2),
                    "tid": tid,
                    "depth": len(open_stacks.get(tid, [])),
                    "glossary": gloss,
                    "args": args_data,
                }
            )
        elif ph == "B":
            open_stacks.setdefault(tid, []).append(
                {"id": idx, "name": clean_name, "raw_name": name, "ts": ts, "glossary": gloss, "args": args_data}
            )
        elif ph == "E" and open_stacks.get(tid):
            start_ev = open_stacks[tid].pop()
            spans.append(
                {
                    "id": start_ev["id"],
                    "name": start_ev["name"],
                    "raw_name": start_ev["raw_name"],
                    "ts_us": round(start_ev["ts"], 2),
                    "dur_us": round(max(0.0, ts - start_ev["ts"]), 2),
                    "tid": tid,
                    "depth": len(open_stacks[tid]),
                    "glossary": start_ev["glossary"],
                    "args": start_ev["args"],
                }
            )

        if len(spans) >= 500:
            break

    if not spans:
        return []

    min_ts = min(s["ts_us"] for s in spans)
    for s in spans:
        s["rel_start_us"] = round(s["ts_us"] - min_ts, 2)
    return spans


def run_with_viztracer(
    sim_id: str,
    script_rel_path: str,
    glossary: dict[str, str],
    run_fn: Callable[[], None],
    generate_html: bool = False,
) -> dict[str, Any]:
    """Execute `run_fn` under VizTracer and return trace metadata, waterfall, and Perfetto flags."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    trace_file = CACHE_DIR / f"viz_{sim_id}.json"
    html_file = CACHE_DIR / f"viz_{sim_id}.html"

    try:
        from viztracer import VizTracer  # type: ignore

        logger.info("Starting VizTracer recording for %s -> %s", sim_id, trace_file)
        tracer = VizTracer(output_file=str(trace_file), verbose=0, ignore_frozen=True)
        tracer.start()
        error_msg = None
        try:
            run_fn()
        except SystemExit as exc:
            if exc.code not in (None, 0):
                error_msg = f"Script exited with code {exc.code}"
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=4)}"
        finally:
            tracer.stop()

        tracer.parse()
        tracer.save(output_file=str(trace_file))
        if generate_html:
            try:
                tracer.save(output_file=str(html_file))
            except Exception as html_exc:
                logger.debug("Optional HTML export skipped: %s", html_exc)

        parsed_data = getattr(tracer, "data", None)
        if not isinstance(parsed_data, dict):
            parsed_data = json.loads(trace_file.read_text(encoding="utf-8"))
        all_events = parsed_data.get("traceEvents", [])
        raw_events = all_events[:MAX_TRACE_EVENTS]
        waterfall = _simplify_trace_events(raw_events, script_rel_path, glossary)

        return {
            "available": True,
            "perfetto_ready": get_perfetto_web_dist_dir() is not None,
            "engine": "viztracer",
            "trace_file": str(trace_file.relative_to(REPO_ROOT)).replace("\\", "/"),
            "total_events": len(all_events),
            "waterfall": waterfall,
            "error": error_msg,
        }
    except ImportError as exc:
        logger.warning("VizTracer not installed (%s); running fallback sys.setprofile timeline", exc)
        return _run_fallback_profiler(sim_id, trace_file, glossary, run_fn)
    except Exception as exc:
        logger.error("VizTracer execution failed (%s); using fallback profiler", exc)
        return _run_fallback_profiler(sim_id, trace_file, glossary, run_fn)


def load_filtered_trace_events(
    sim_id: str,
    script_rel_path: str,
    glossary: dict[str, str],
    query: str = "",
    min_dur_us: float = 0.0,
    limit: int = 250,
) -> dict[str, Any]:
    """Load saved VizTracer JSON and filter/manipulate spans by name and duration."""
    trace_file = CACHE_DIR / f"viz_{sim_id}.json"
    if not trace_file.exists():
        return {"total": 0, "matched": 0, "events": []}

    data = json.loads(trace_file.read_text(encoding="utf-8"))
    raw_events = data.get("traceEvents", [])[:MAX_TRACE_EVENTS]
    waterfall = _simplify_trace_events(raw_events, script_rel_path, glossary)

    q_lower = query.strip().lower()
    filtered = [
        ev
        for ev in waterfall
        if ev["dur_us"] >= min_dur_us and (not q_lower or q_lower in ev["name"].lower() or q_lower in ev.get("glossary", "").lower())
    ]
    return {
        "total": len(waterfall),
        "matched": len(filtered),
        "events": filtered[:limit],
    }


def _run_fallback_profiler(
    sim_id: str,
    trace_file: Path,
    glossary: dict[str, str],
    run_fn: Callable[[], None],
) -> dict[str, Any]:
    """Deterministic Python sys.setprofile fallback producing Chrome-Trace JSON when VizTracer is absent."""
    import time

    events: list[dict[str, Any]] = []
    stack: list[tuple[str, float]] = []
    t0 = time.perf_counter()

    def profiler(frame: Any, event: str, _arg: Any) -> None:
        if len(events) >= MAX_TRACE_EVENTS:
            return
        fname = frame.f_code.co_filename
        if "ostep-homework" not in fname and "sim_visualiser" not in fname:
            return
        func = frame.f_code.co_name
        ts_us = (time.perf_counter() - t0) * 1_000_000.0
        if event == "call":
            stack.append((func, ts_us))
        elif event == "return" and stack:
            fn_name, start_us = stack.pop()
            events.append(
                {
                    "name": f"{fn_name} ({Path(fname).name}:{frame.f_lineno})",
                    "ph": "X",
                    "ts": start_us,
                    "dur": max(1.0, ts_us - start_us),
                    "pid": 1,
                    "tid": 1,
                    "depth": len(stack),
                }
            )

    prev = sys.getprofile()
    sys.setprofile(profiler)
    error_msg = None
    try:
        run_fn()
    except SystemExit as exc:
        if exc.code not in (None, 0):
            error_msg = f"Script exited with code {exc.code}"
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
    finally:
        sys.setprofile(prev)

    trace_payload = {"traceEvents": events}
    trace_file.write_text(json.dumps(trace_payload), encoding="utf-8")
    waterfall = _simplify_trace_events(events, sim_id, glossary)

    return {
        "available": False,
        "perfetto_ready": get_perfetto_web_dist_dir() is not None,
        "engine": "sys.setprofile_fallback",
        "trace_file": str(trace_file.relative_to(REPO_ROOT)).replace("\\", "/"),
        "total_events": len(events),
        "waterfall": waterfall,
        "error": error_msg,
    }
