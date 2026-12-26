"""FastAPI REST, Perfetto UI, and WebSocket server powering OSTEP System Studio."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import CppLexer, GasLexer, PythonLexer, TextLexer

from sim_visualiser import __version__
from sim_visualiser.catalog.registry import CATEGORIES, get_all_catalog_entries, get_catalog_entry
from sim_visualiser.config import CACHE_DIR, REPO_ROOT, STATIC_DIR
from sim_visualiser.core.c_sim_runner import run_non_python_simulator
from sim_visualiser.core.step_debugger import DebugSession, run_script_full
from sim_visualiser.engines.memory_graph_engine import _dot_to_svg, has_graphviz_dot
from sim_visualiser.engines.vectormation_engine import render_declarative_svg_storyboard
from sim_visualiser.engines.viztracer_engine import (
    get_perfetto_web_dist_dir,
    load_filtered_trace_events,
)
from sim_visualiser.server.schemas import DotRenderRequest, RefreshTraceRequest, RunRequest, StoryboardRequest

logger = logging.getLogger("sim_visualiser.server.app")

app = FastAPI(title="OSTEP Unified System Studio", version=__version__)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.state.active_trace_sim_id = ""


def _engine_status() -> dict[str, bool]:
    """Report availability of integrated visualization packages."""
    return {
        "memory_graph": importlib.util.find_spec("memory_graph") is not None,
        "viztracer": importlib.util.find_spec("viztracer") is not None,
        "vectormation": importlib.util.find_spec("vectormation") is not None,
        "perfetto_ui": get_perfetto_web_dist_dir() is not None,
        "graphviz_dot": has_graphviz_dot(),
    }


def _safe_resolve_repo_file(rel_path: str) -> Path:
    """Validate that a requested relative file resides strictly inside REPO_ROOT."""
    candidate = (REPO_ROOT / rel_path).resolve()
    repo_resolved = REPO_ROOT.resolve()
    if candidate != repo_resolved and repo_resolved not in candidate.parents:
        raise HTTPException(status_code=403, detail="Access outside repository root is forbidden.")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {rel_path}")
    return candidate


def _execute_simulator(sim_id: str, args: list[str], mode: str = "script") -> dict[str, Any]:
    """Run Python or non-Python simulator and update active Perfetto trace ID."""
    meta = get_catalog_entry(sim_id)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Unknown simulator ID: {sim_id}")
    if meta["kind"] == "python":
        result = run_script_full(sim_id, args, mode=mode)
    else:
        result = run_non_python_simulator(sim_id, args, mode=mode)
    app.state.active_trace_sim_id = sim_id
    return result


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the parallel 3-column Unified Studio HTML application."""
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Health check and engine status endpoint."""
    return {"status": "ok", "version": __version__, "engines": _engine_status()}


@app.get("/api/catalog")
def catalog() -> dict[str, Any]:
    """Return categories, enriched OSTEP simulators (with primers & annotations), and engine status."""
    return {
        "categories": CATEGORIES,
        "scripts": get_all_catalog_entries(),
        "engines": _engine_status(),
    }


@app.get("/api/source")
def source_code(path: str = Query(..., description="Relative file path inside repo")) -> dict[str, Any]:
    """Return raw lines and Pygments syntax-highlighted tokens per line for internal scrolling."""
    target = _safe_resolve_repo_file(path)
    raw = target.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    preview_lines = lines[:250] if target.suffix == ".csv" and len(lines) > 250 else lines

    suffix = target.suffix.lower()
    if suffix == ".py":
        lexer = PythonLexer()
    elif suffix in (".c", ".h"):
        lexer = CppLexer()
    elif suffix == ".s":
        lexer = GasLexer()
    else:
        lexer = TextLexer()

    formatter = HtmlFormatter(nowrap=True, noclasses=False)
    highlighted_lines = [highlight(ln, lexer, formatter).rstrip("\n") for ln in preview_lines]

    return {
        "path": path,
        "total_lines": len(lines),
        "truncated": len(lines) != len(preview_lines),
        "lines": [{"num": i + 1, "raw": raw_ln, "html": hl_ln} for i, (raw_ln, hl_ln) in enumerate(zip(preview_lines, highlighted_lines))],
    }


@app.post("/api/parse_all")
def parse_and_build_all(req: RunRequest) -> JSONResponse:
    """Parse script & generate VectorMation, memory_graph, VizTracer, and Perfetto UI visuals on demand."""
    try:
        result = _execute_simulator(req.sim_id, req.args, mode="script")
        return JSONResponse(content=result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Parse & build failed for %s", req.sim_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/run")
def run_simulator(req: RunRequest) -> JSONResponse:
    """Execute a simulator in script-wise or function-wise mode and return full trace + visuals."""
    logger.info("Executing %s in mode=%s with args=%s", req.sim_id, req.mode, req.args)
    try:
        result = _execute_simulator(req.sim_id, req.args, mode=req.mode)
        return JSONResponse(content=result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Execution failed for %s", req.sim_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/viztracer/refresh")
def refresh_viztracer(req: RefreshTraceRequest) -> JSONResponse:
    """Re-run VizTracer & refresh Perfetto trace data for the selected simulator and parameters."""
    logger.info("Refreshing VizTracer & Perfetto trace for %s", req.sim_id)
    try:
        result = _execute_simulator(req.sim_id, req.args, mode="script")
        return JSONResponse(
            content={
                "sim_id": req.sim_id,
                "viztracer": result.get("viztracer"),
                "stdout": result.get("stdout", ""),
            }
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("VizTracer refresh failed for %s", req.sim_id)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/viztracer/events/{sim_id}")
def query_viztracer_events(
    sim_id: str,
    q: str = Query("", description="Filter function/glossary text"),
    min_dur_us: float = Query(0.0, description="Minimum duration filter in microseconds"),
    limit: int = Query(250, description="Maximum spans to return"),
) -> dict[str, Any]:
    """Filter and inspect recorded VizTracer frames for in-app frame manipulation."""
    meta = get_catalog_entry(sim_id)
    if meta is None:
        raise HTTPException(status_code=404, detail=f"Unknown simulator ID: {sim_id}")
    return load_filtered_trace_events(
        sim_id=sim_id,
        script_rel_path=meta["path"],
        glossary=meta.get("function_glossary", {}),
        query=q,
        min_dur_us=min_dur_us,
        limit=limit,
    )


@app.post("/api/vectormation/frame")
def vectormation_frame(req: StoryboardRequest) -> dict[str, str]:
    """Render an updated VectorMation declarative SVG storyboard for a given step."""
    svg = render_declarative_svg_storyboard(req.title, req.peripheral, req.steps, req.active_step)
    return {"svg": svg}


@app.post("/api/memory_graph/render")
def render_memory_graph_dot(req: DotRenderRequest) -> dict[str, Any]:
    """Render a Graphviz DOT string to SVG via system `dot` when available."""
    svg = _dot_to_svg(req.dot)
    return {"svg": svg, "has_dot": has_graphviz_dot()}


@app.get("/api/trace/{sim_id}")
def download_viztracer_json(sim_id: str) -> FileResponse:
    """Serve raw VizTracer Chrome Trace JSON and select it for Perfetto UI."""
    trace_file = (CACHE_DIR / f"viz_{sim_id}.json").resolve()
    if not trace_file.exists():
        raise HTTPException(status_code=404, detail="No VizTracer recording found yet; click Parse & Build Visuals first.")
    app.state.active_trace_sim_id = sim_id
    return FileResponse(trace_file, media_type="application/json", filename=f"viz_{sim_id}.json")


@app.get("/api/vectormation/script/{sim_id}", response_class=PlainTextResponse)
def download_vectormation_script(sim_id: str) -> PlainTextResponse:
    """Serve the generated standalone VectorMation Python animation script."""
    scene_file = (CACHE_DIR / f"vm_{sim_id}.py").resolve()
    if not scene_file.exists():
        raise HTTPException(status_code=404, detail="No VectorMation scene script generated yet.")
    return PlainTextResponse(scene_file.read_text(encoding="utf-8"), media_type="text/x-python")


# --- Embedded Local Perfetto UI Routes (served directly from VizTracer web_dist) ---
def _resolve_active_trace_path(sim_id: str | None = None) -> Path | None:
    sid = sim_id or getattr(app.state, "active_trace_sim_id", "")
    if not sid:
        return None
    p = (CACHE_DIR / f"viz_{sid}.json").resolve()
    return p if p.exists() else None


@app.get("/vizviewer_info")
def perfetto_vizviewer_info() -> dict[str, Any]:
    """Endpoint queried by VizTracer's bundled Perfetto UI to detect local host mode."""
    return {}


@app.get("/file_info")
def perfetto_file_info(sim_id: str = Query("", description="Optional simulator ID")) -> dict[str, Any]:
    """Return VizTracer `file_info` metadata for source-line linking inside Perfetto UI."""
    trace_path = _resolve_active_trace_path(sim_id or None)
    if trace_path is None:
        return {}
    try:
        data = json.loads(trace_path.read_text(encoding="utf-8", errors="ignore"))
        return data.get("file_info", {})
    except Exception:
        return {}


@app.get("/localtrace")
def perfetto_localtrace(sim_id: str = Query("", description="Optional simulator ID")) -> FileResponse:
    """Serve the active VizTracer JSON file directly to the embedded Perfetto UI."""
    trace_path = _resolve_active_trace_path(sim_id or None)
    if trace_path is None:
        raise HTTPException(status_code=404, detail="No trace recorded yet; click Parse & Build Visuals.")
    return FileResponse(trace_path, media_type="application/json")


@app.get("/perfetto/")
@app.get("/perfetto/{asset_path:path}")
def serve_local_perfetto(asset_path: str = "", sim_id: str = Query("")) -> FileResponse:
    """Serve VizTracer's bundled Perfetto UI assets locally inside the studio iframe."""
    if sim_id:
        app.state.active_trace_sim_id = sim_id
    web_dist = get_perfetto_web_dist_dir()
    if web_dist is None:
        raise HTTPException(status_code=404, detail="Perfetto UI assets require viztracer package installed.")

    rel = asset_path.lstrip("/") or "index.html"
    candidate = (web_dist / rel).resolve()
    web_resolved = web_dist.resolve()
    if candidate != web_resolved and web_resolved not in candidate.parents:
        raise HTTPException(status_code=403, detail="Invalid Perfetto asset path.")
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail=f"Perfetto asset not found: {rel}")
    return FileResponse(candidate)


@app.websocket("/ws/debug")
async def debug_websocket(websocket: WebSocket) -> None:
    """Bidirectional WebSocket handling Step-by-Step and Function-Wise interactive debugging."""
    await websocket.accept()
    session: DebugSession | None = None
    static_steps: list[dict[str, Any]] = []
    static_cursor = -1

    try:
        while True:
            payload = await websocket.receive_json()
            action = payload.get("action")

            if action == "start":
                if session is not None:
                    session.stop()
                    session = None

                sim_id = str(payload.get("sim_id", ""))
                args = [str(a) for a in payload.get("args", [])]
                mode = str(payload.get("mode", "step"))
                breakpoints = [int(b) for b in payload.get("breakpoints", [])]

                meta = get_catalog_entry(sim_id)
                if meta is None:
                    await websocket.send_json({"type": "error", "message": f"Unknown simulator: {sim_id}"})
                    continue

                if meta["kind"] == "python":
                    static_steps = []
                    session = DebugSession(sim_id=sim_id, cli_args=args, mode=mode)
                    session.breakpoints = set(breakpoints)
                    session.start()
                    initial_cmd = "skip_setup" if payload.get("skip_setup", False) else ("next_func" if mode == "function" else "step_into")
                    ev = await asyncio.to_thread(session.send_command, initial_cmd, breakpoints)
                    if ev:
                        await websocket.send_json(ev)
                else:
                    result = await asyncio.to_thread(run_non_python_simulator, sim_id, args, mode)
                    app.state.active_trace_sim_id = sim_id
                    static_steps = result.get("checkpoints", [])
                    static_cursor = 0 if static_steps else -1
                    if static_steps:
                        await websocket.send_json(
                            {
                                "type": "step",
                                "snapshot": static_steps[0],
                                "cursor": 0,
                                "total_history": len(static_steps),
                                "finished": len(static_steps) == 1,
                                "viztracer": result.get("viztracer"),
                                "vectormation": result.get("vectormation"),
                            }
                        )
                    else:
                        await websocket.send_json({"type": "finished", "cursor": -1, "total_history": 0, "stdout": ""})

            elif action in ("step_into", "step_over", "next_func", "skip_setup", "continue", "step_back"):
                breakpoints = payload.get("breakpoints")
                if session is not None:
                    ev = await asyncio.to_thread(session.send_command, action, breakpoints)
                    if ev:
                        await websocket.send_json(ev)
                elif static_steps:
                    if action == "step_back":
                        static_cursor = max(0, static_cursor - 1)
                    elif action == "continue":
                        static_cursor = len(static_steps) - 1
                    else:
                        static_cursor = min(len(static_steps) - 1, static_cursor + 1)
                    await websocket.send_json(
                        {
                            "type": "step",
                            "snapshot": static_steps[static_cursor],
                            "cursor": static_cursor,
                            "total_history": len(static_steps),
                            "finished": static_cursor == len(static_steps) - 1,
                        }
                    )

            elif action == "jump":
                idx = int(payload.get("index", 0))
                if session is not None:
                    ev = await asyncio.to_thread(session.jump_to_history, idx)
                    if ev:
                        await websocket.send_json(ev)
                elif static_steps and 0 <= idx < len(static_steps):
                    static_cursor = idx
                    await websocket.send_json(
                        {
                            "type": "step",
                            "snapshot": static_steps[idx],
                            "cursor": idx,
                            "total_history": len(static_steps),
                            "finished": idx == len(static_steps) - 1,
                        }
                    )

            elif action == "stop":
                if session is not None:
                    session.stop()
                    session = None
                await websocket.send_json({"type": "stopped"})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as exc:
        logger.exception("WebSocket error: %s", exc)
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        if session is not None:
            session.stop()
