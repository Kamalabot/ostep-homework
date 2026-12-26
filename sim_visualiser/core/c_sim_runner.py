"""Interactive trace & state simulators for dist-nfs/sampleTrace.csv and C concurrency/VM labs."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from sim_visualiser.catalog.registry import get_catalog_entry
from sim_visualiser.config import REPO_ROOT
from sim_visualiser.engines.memory_graph_engine import capture_memory_graph
from sim_visualiser.engines.vectormation_engine import generate_vectormation_bundle
from sim_visualiser.engines.viztracer_engine import run_with_viztracer

logger = logging.getLogger("sim_visualiser.core.c_sim_runner")


def _build_c_lab_timeline(sim_id: str, scenario: str, lines: list[str]) -> list[dict[str, Any]]:
    """Construct faithful step-by-step hardware/thread timelines for C labs."""
    # Declarative scenario table per C lab
    scenarios: dict[str, list[dict[str, Any]]] = {
        "main-race": [
            {"line": 5, "fn": "main", "headline": "Initial shared balance = 0", "detail": "Both Thread 1 and Thread 2 can access global `balance`.", "hw": {"type": "c_concurrency", "scenario": "data_race", "shared": {"balance": 0}, "locks": {}, "threads": [{"tid": 1, "state": "READY", "op": "start"}, {"tid": 2, "state": "READY", "op": "start"}], "hazard": ""}},
            {"line": 6, "fn": "worker", "headline": "Thread 1 reads balance (0)", "detail": "T1 loads `balance=0` into CPU register AX before modifying it.", "hw": {"type": "c_concurrency", "scenario": "data_race", "shared": {"balance": 0}, "locks": {}, "threads": [{"tid": 1, "state": "RUNNING", "op": "read balance=0"}, {"tid": 2, "state": "READY", "op": "waiting"}], "hazard": ""}},
            {"line": 6, "fn": "worker", "headline": "Interrupt! Thread 2 reads stale balance (0)", "detail": "Timer switches to T2 BEFORE T1 writes back. Both hold 0!", "hw": {"type": "c_concurrency", "scenario": "data_race", "shared": {"balance": 0}, "locks": {}, "threads": [{"tid": 1, "state": "READY", "op": "ax=0 (paused)"}, {"tid": 2, "state": "RUNNING", "op": "read balance=0"}], "hazard": "RACE WINDOW"}},
            {"line": 7, "fn": "worker", "headline": "Thread 2 writes balance = 1", "detail": "T2 increments 0 -> 1 and writes to RAM.", "hw": {"type": "c_concurrency", "scenario": "data_race", "shared": {"balance": 1}, "locks": {}, "threads": [{"tid": 1, "state": "READY", "op": "ax=0"}, {"tid": 2, "state": "DONE", "op": "write balance=1"}], "hazard": ""}},
            {"line": 7, "fn": "worker", "headline": "Data Race! Thread 1 overwrites balance = 1", "detail": "T1 finishes with its stale register `ax+1=1` — one update was lost!", "hw": {"type": "c_concurrency", "scenario": "data_race", "shared": {"balance": 1}, "locks": {}, "threads": [{"tid": 1, "state": "DONE", "op": "write balance=1 (LOST UPDATE!)"}, {"tid": 2, "state": "DONE", "op": "done"}], "hazard": "LOST UPDATE: expected 2, got 1"}},
        ],
        "main-deadlock": [
            {"line": 7, "fn": "worker_0", "headline": "Thread 0 acquires Lock m1", "detail": "Thread 0 holds m1 and wants m2 next.", "hw": {"type": "c_concurrency", "scenario": "deadlock", "shared": {}, "locks": {"m1": "T0", "m2": "FREE"}, "threads": [{"tid": 0, "state": "RUNNING", "op": "locked m1"}, {"tid": 1, "state": "READY", "op": "start"}], "hazard": ""}},
            {"line": 12, "fn": "worker_1", "headline": "Thread 1 acquires Lock m2", "detail": "Context switch! Thread 1 grabs m2 while Thread 0 holds m1.", "hw": {"type": "c_concurrency", "scenario": "deadlock", "shared": {}, "locks": {"m1": "T0", "m2": "T1"}, "threads": [{"tid": 0, "state": "READY", "op": "holds m1"}, {"tid": 1, "state": "RUNNING", "op": "locked m2"}], "hazard": ""}},
            {"line": 8, "fn": "worker_0", "headline": "Thread 0 blocks waiting for m2", "detail": "m2 is held by Thread 1, so Thread 0 sleeps.", "hw": {"type": "c_concurrency", "scenario": "deadlock", "shared": {}, "locks": {"m1": "T0", "m2": "T1"}, "threads": [{"tid": 0, "state": "BLOCKED (m2)", "op": "wait m2"}, {"tid": 1, "state": "RUNNING", "op": "holds m2"}], "hazard": ""}},
            {"line": 13, "fn": "worker_1", "headline": "DEADLOCK! Circular Wait (T0 ↔ T1)", "detail": "Thread 1 wants m1 (held by T0) while T0 wants m2 (held by T1). Both freeze forever.", "hw": {"type": "c_concurrency", "scenario": "deadlock", "shared": {}, "locks": {"m1": "T0", "m2": "T1"}, "threads": [{"tid": 0, "state": "DEADLOCKED", "op": "holds m1, waits m2"}, {"tid": 1, "state": "DEADLOCKED", "op": "holds m2, waits m1"}], "hazard": "DEADLOCK CYCLE: T0 -> m2 -> T1 -> m1 -> T0"}},
        ],
        "main-deadlock-global": [
            {"line": 9, "fn": "worker", "headline": "Global Lock Ordering (m1 always before m2)", "detail": "T0 acquires global lock / m1 then m2 cleanly.", "hw": {"type": "c_concurrency", "scenario": "safe_locks", "shared": {}, "locks": {"global": "T0", "m1": "T0", "m2": "T0"}, "threads": [{"tid": 0, "state": "RUNNING", "op": "acquired in order"}, {"tid": 1, "state": "WAITING", "op": "waiting global"}], "hazard": ""}},
            {"line": 15, "fn": "worker", "headline": "T0 unlocks, T1 proceeds safely", "detail": "Consistent order breaks circular wait completely.", "hw": {"type": "c_concurrency", "scenario": "safe_locks", "shared": {}, "locks": {"global": "T1", "m1": "T1", "m2": "T1"}, "threads": [{"tid": 0, "state": "DONE", "op": "unlocked"}, {"tid": 1, "state": "RUNNING", "op": "acquired safely"}], "hazard": ""}},
        ],
        "two-cvs-while": [
            {"line": 15, "fn": "producer", "headline": "Producer inserts item into empty buffer", "detail": "Buffer slots fill [item_0]; signals `fill` CV to wake Consumer.", "hw": {"type": "c_concurrency", "scenario": "prod_cons", "shared": {"buffer": ["item_0"], "capacity": 2}, "locks": {"mutex": "Producer", "fill_cv": "SIGNALLED"}, "threads": [{"tid": "P1", "state": "RUNNING", "op": "put(item_0)"}, {"tid": "C1", "state": "WAIT(fill)", "op": "sleeping"}], "hazard": ""}},
            {"line": 16, "fn": "producer", "headline": "Producer fills slot 2 and waits on `empty`", "detail": "Buffer is full [item_0, item_1]. Producer sleeps on `empty` CV.", "hw": {"type": "c_concurrency", "scenario": "prod_cons", "shared": {"buffer": ["item_0", "item_1"], "capacity": 2}, "locks": {"mutex": "FREE", "empty_cv": "WAITING"}, "threads": [{"tid": "P1", "state": "WAIT(empty)", "op": "buffer full"}, {"tid": "C1", "state": "READY", "op": "woken by fill"}], "hazard": ""}},
            {"line": 32, "fn": "consumer", "headline": "Consumer checks `while (numfull == 0)` and consumes", "detail": "Re-checks condition in a `while` loop, takes item_0, signals `empty`.", "hw": {"type": "c_concurrency", "scenario": "prod_cons", "shared": {"buffer": ["item_1"], "capacity": 2}, "locks": {"mutex": "Consumer", "empty_cv": "SIGNALLED"}, "threads": [{"tid": "P1", "state": "READY", "op": "woken by empty"}, {"tid": "C1", "state": "RUNNING", "op": "get()->item_0"}], "hazard": ""}},
        ],
        "two-cvs-if": [
            {"line": 28, "fn": "consumer", "headline": "C1 wakes up from `if (numfull == 0)`", "detail": "Producer signalled `fill`, waking C1—but C2 sneaks in first!", "hw": {"type": "c_concurrency", "scenario": "prod_cons", "shared": {"buffer": [], "capacity": 2}, "locks": {"mutex": "C2"}, "threads": [{"tid": "C1", "state": "READY (stale check)", "op": "passed `if` earlier!"}, {"tid": "C2", "state": "RUNNING", "op": "stole last item"}], "hazard": "MESA SEMANTICS BUG"}},
            {"line": 31, "fn": "consumer", "headline": "CRASH: C1 consumes from empty buffer!", "detail": "Because `if` did not re-check after waking, C1 reads an empty slot!", "hw": {"type": "c_concurrency", "scenario": "prod_cons", "shared": {"buffer": [], "capacity": 2}, "locks": {"mutex": "C1"}, "threads": [{"tid": "C1", "state": "ASSERT FAIL!", "op": "read empty slot!"}, {"tid": "C2", "state": "DONE", "op": "done"}], "hazard": "BUG: ALWAYS USE `while`, NEVER `if`"}},
        ],
        "barrier": [
            {"line": 24, "fn": "barrier", "headline": "Thread 0 & 1 reach Barrier (count=2/3)", "detail": "Threads sleep on semaphore until the 3rd thread arrives.", "hw": {"type": "c_concurrency", "scenario": "semaphore", "shared": {"arrived": 2, "needed": 3, "sem_turnstile": 0}, "locks": {"mutex": "FREE"}, "threads": [{"tid": 0, "state": "WAIT(sem)", "op": "at barrier"}, {"tid": 1, "state": "WAIT(sem)", "op": "at barrier"}, {"tid": 2, "state": "RUNNING", "op": "approaching"}], "hazard": ""}},
            {"line": 29, "fn": "barrier", "headline": "Thread 2 arrives -> Turnstile opens for all!", "detail": "All 3 threads post & pass the turnstile together.", "hw": {"type": "c_concurrency", "scenario": "semaphore", "shared": {"arrived": 3, "needed": 3, "sem_turnstile": 1}, "locks": {"mutex": "FREE"}, "threads": [{"tid": 0, "state": "PHASE 2", "op": "passed"}, {"tid": 1, "state": "PHASE 2", "op": "passed"}, {"tid": 2, "state": "PHASE 2", "op": "passed"}], "hazard": ""}},
        ],
        "mem-thrash": [
            {"line": 38, "fn": "main", "headline": "Streaming Pass 1 (Working Set > Physical RAM)", "detail": "Pages 0..3 fill physical RAM; pages 4..7 force evictions to Swap Disk.", "hw": {"type": "vm_policy", "policy": "LRU (Swap)", "cachesize": 4, "memory": [4, 5, 6, 7], "hits": 0, "misses": 8, "addr": 7}},
            {"line": 42, "fn": "main", "headline": "Pass 2: Every Page Evicted Before Reuse (Thrashing!)", "detail": "Page 0 was already evicted, causing 100% miss rate and severe disk thrashing.", "hw": {"type": "vm_policy", "policy": "LRU (Swap)", "cachesize": 4, "memory": [0, 1, 2, 3], "hits": 0, "misses": 16, "addr": 3}},
        ],
        "mem-fit": [
            {"line": 38, "fn": "main", "headline": "Pass 1: Warm-up misses fill RAM", "detail": "Working set (4 pages) fits cleanly inside 4 physical frames.", "hw": {"type": "vm_policy", "policy": "RAM Fit", "cachesize": 4, "memory": [0, 1, 2, 3], "hits": 0, "misses": 4, "addr": 3}},
            {"line": 42, "fn": "main", "headline": "Pass 2: 100% RAM Hits at Full Bandwidth!", "detail": "Zero swap disk accesses needed on subsequent loops.", "hw": {"type": "vm_policy", "policy": "RAM Fit", "cachesize": 4, "memory": [0, 1, 2, 3], "hits": 12, "misses": 4, "addr": 2}},
        ],
    }

    chosen = scenarios.get(scenario)
    if not chosen:
        # Generic fallback scenario matching the C file
        chosen = scenarios["main-deadlock"] if "deadlock" in scenario else scenarios["barrier"]

    steps: list[dict[str, Any]] = []
    stdout_acc: list[str] = []
    for idx, item in enumerate(chosen):
        line_no = min(max(1, item["line"]), max(1, len(lines)))
        line_text = lines[line_no - 1] if 1 <= line_no <= len(lines) else ""
        msg = f"[Step {idx + 1}] {item['headline']} — {item['detail']}"
        stdout_acc.append(msg)
        scope = {
            "scenario": scenario,
            "function": item["fn"],
            **item["hw"].get("shared", {}),
            "locks": item["hw"].get("locks", {}),
            "threads": item["hw"].get("threads", []),
        }
        steps.append(
            {
                "step_index": idx,
                "line": line_no,
                "line_text": line_text,
                "func": item["fn"],
                "event": "line",
                "stdout_delta": msg + "\n",
                "stdout": "\n".join(stdout_acc),
                "hardware": item["hw"],
                "narration": {
                    "headline": item["headline"],
                    "detail": item["detail"],
                    "glossary": "",
                    "hardware_delta": item["hw"].get("hazard") or item["detail"],
                    "visual_equivalent": item["hw"].get("hazard") or item["detail"],
                    "state_transition": item["hw"].get("hazard") or item["fn"],
                    "calls_highlighted": [f"{item['fn']}()"],
                    "memory_reads": [{"target": k, "value": repr(v)} for k, v in list(item["hw"].get("shared", {}).items())[:3]],
                    "memory_writes": [{"target": f"lock:{k}", "old": "", "new": str(v)} for k, v in list(item["hw"].get("locks", {}).items())[:3]],
                    "branch_check": "",
                    "data_flow": {
                        "sources": [{"name": k, "origin": "heap", "type": type(v).__name__, "value": repr(v)[:36]} for k, v in list(item["hw"].get("shared", {}).items())[:4]],
                        "operation": {"kind": "call", "label": f"THREAD {item['fn']}()", "expr": item["detail"][:72], "result": item["hw"].get("hazard") or "OK"},
                        "targets": [{"name": f"lock:{k}", "dest": "heap", "old": "", "new": str(v)} for k, v in list(item["hw"].get("locks", {}).items())[:4]],
                        "stack_frames": [{"name": item["fn"], "line": line_no, "is_module": False, "var_count": len(scope), "vars": [{"name": k, "value": repr(v)[:28], "changed": True} for k, v in list(scope.items())[:5]]}],
                        "heap_refs": [{"name": k, "kind": type(v).__name__, "id": "shared", "summary": repr(v)[:32]} for k, v in list(item["hw"].get("shared", {}).items())[:3]],
                    },
                },
                "watch_vars": {k: repr(v) for k, v in scope.items()},
                "call_stack": [{"func": item["fn"], "line": line_no}],
                "memory_graph": capture_memory_graph(scope, render_svg=False),
            }
        )
    return steps


def run_non_python_simulator(sim_id: str, cli_args: list[str], mode: str = "script") -> dict[str, Any]:
    """Execute NFS CSV trace replay or C lab simulation with VizTracer, memory_graph, and VectorMation."""
    meta = get_catalog_entry(sim_id)
    if meta is None:
        raise ValueError(f"Unknown simulator ID: {sim_id}")

    target_path = REPO_ROOT / meta["path"]
    lines = target_path.read_text(encoding="utf-8", errors="replace").splitlines() if target_path.exists() else []
    checkpoints: list[dict[str, Any]] = []
    stdout_lines: list[str] = []

    if meta["kind"] == "nfs_trace":
        limit = 25
        for i, a in enumerate(cli_args):
            if a == "--limit" and i + 1 < len(cli_args):
                try:
                    limit = max(1, min(150, int(cli_args[i + 1])))
                except ValueError:
                    pass

        def replay_nfs_trace() -> None:
            op_counts: dict[str, int] = {}
            hosts: set[str] = set()
            hot_fids: dict[str, int] = {}
            for idx, raw in enumerate(lines[:limit]):
                parts = raw.split()
                ts = parts[0] if len(parts) > 0 else "0"
                op = parts[1] if len(parts) > 1 else "RPC"
                rw = parts[2] if len(parts) > 2 else "READ"
                fid = parts[4] if len(parts) > 4 else "-"
                host = parts[-1] if len(parts) > 0 else "host"
                op_counts[op] = op_counts.get(op, 0) + 1
                hosts.add(host)
                hot_fids[fid] = hot_fids.get(fid, 0) + 1

                msg = f"[{ts}] Host {host} -> NFS Server: {op} ({rw}) FID={fid[:10]}..."
                stdout_lines.append(msg)
                hw = {
                    "type": "dist_nfs",
                    "packet_index": idx + 1,
                    "total_packets": limit,
                    "last_op": op,
                    "last_rw": rw,
                    "last_host": host,
                    "last_fid": fid[:12],
                    "hosts": sorted(hosts)[:8],
                    "op_counts": dict(op_counts),
                    "hot_fids": sorted(hot_fids.items(), key=lambda x: x[1], reverse=True)[:5],
                }
                scope = {"last_packet": {"op": op, "rw": rw, "host": host, "fid": fid}, "op_counts": op_counts}
                checkpoints.append(
                    {
                        "step_index": idx,
                        "line": idx + 1,
                        "line_text": raw,
                        "func": "replay_nfs_trace",
                        "event": "line",
                        "stdout_delta": msg + "\n",
                        "stdout": "\n".join(stdout_lines),
                        "hardware": hw,
                        "narration": {
                            "headline": f"NFS RPC #{idx + 1}: {op} ({rw})",
                            "detail": f"Client host `{host}` sent an `{op}` request over the network for file handle `{fid[:12]}`.",
                            "glossary": "",
                            "hardware_delta": f"Total NFS packets observed: {idx + 1}; unique hosts: {len(hosts)}.",
                            "visual_equivalent": f"Host `{host}` sends `{op}` packet across network wire to NFS Server.",
                            "state_transition": f"{op} ({rw})",
                            "calls_highlighted": [f"nfs_rpc({op})"],
                            "memory_reads": [{"target": "FID", "value": fid[:12]}, {"target": "HOST", "value": host}],
                            "memory_writes": [{"target": f"op_counts[{op}]", "old": "", "new": str(op_counts[op])}],
                            "branch_check": "",
                            "data_flow": {
                                "sources": [{"name": "host", "origin": "stack", "type": "str", "value": repr(host)}, {"name": "fid", "origin": "heap", "type": "str", "value": repr(fid[:12])}],
                                "operation": {"kind": "call", "label": f"RPC {op} ({rw})", "expr": f"op_counts[{op!r}] += 1", "result": str(op_counts[op])},
                                "targets": [{"name": f"op_counts[{op}]", "dest": "heap", "old": str(op_counts[op] - 1), "new": str(op_counts[op])}],
                                "stack_frames": [{"name": "replay_nfs_trace", "line": idx + 1, "is_module": False, "var_count": 4, "vars": [{"name": "op", "value": repr(op), "changed": True}, {"name": "host", "value": repr(host), "changed": True}]}],
                                "heap_refs": [{"name": "op_counts", "kind": "dict", "id": "rpc", "summary": f"dict[{len(op_counts)}]"}],
                            },
                        },
                        "watch_vars": {"op": op, "host": host, "fid": fid[:16], "op_counts": repr(op_counts)},
                        "call_stack": [{"func": "replay_nfs_trace", "line": idx + 1}],
                        "memory_graph": capture_memory_graph(scope, render_svg=False),
                    }
                )

        viz_result = run_with_viztracer(sim_id, meta["path"], meta.get("function_glossary", {}), replay_nfs_trace)
    else:
        scenario = "main-race"
        for i, a in enumerate(cli_args):
            if a == "--scenario" and i + 1 < len(cli_args):
                scenario = cli_args[i + 1]

        def run_c_sim() -> None:
            built = _build_c_lab_timeline(sim_id, scenario, lines)
            checkpoints.extend(built)
            for s in built:
                stdout_lines.append(s["stdout_delta"].strip())

        viz_result = run_with_viztracer(sim_id, meta["path"], meta.get("function_glossary", {}), run_c_sim)

    vm_bundle = generate_vectormation_bundle(sim_id, meta["title"], meta["peripheral"], checkpoints)
    return {
        "sim_id": sim_id,
        "mode": mode,
        "py2_compat_applied": False,
        "stdout": "\n".join(stdout_lines),
        "checkpoints": checkpoints,
        "viztracer": viz_result,
        "vectormation": vm_bundle,
    }
