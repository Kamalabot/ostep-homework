"""Domain-aware live state, call-stack, module, and hardware snapshot extractor for all OSTEP scripts."""

from __future__ import annotations

import logging
import types
from itertools import islice
from pathlib import Path
from typing import Any

logger = logging.getLogger("sim_visualiser.core.state_extractor")

_INTERNAL_DUNDER_SKIP = {
    "__builtins__", "__name__", "__doc__", "__package__", "__loader__",
    "__spec__", "__file__", "__cached__", "__annotations__", "_py2_div",
}


def _safe_repr(val: Any, max_len: int = 120) -> Any:
    """Convert any Python object to a compact JSON-friendly summary in O(1) bounded time."""
    if val is None or isinstance(val, (bool, int, float)):
        return val
    if isinstance(val, str):
        return val if len(val) <= max_len else val[: max_len - 3] + "..."
    if isinstance(val, (list, tuple)):
        return [_safe_repr(v, 60) for v in islice(val, 48)]
    if isinstance(val, dict):
        return {str(k): _safe_repr(v, 60) for k, v in islice(val.items(), 40)}
    if isinstance(val, types.ModuleType):
        return f"<module '{val.__name__}'>"
    if hasattr(val, "__dict__"):
        return f"<{type(val).__name__}>"
    s = repr(val)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def _safe_short_text(val: Any, max_len: int = 180) -> str:
    """Format any object as a compact string without calling repr() on huge containers."""
    if isinstance(val, (list, tuple, set)) and len(val) > 32:
        head = ", ".join(repr(x)[:20] for x in islice(val, 8))
        return f"{type(val).__name__}(len={len(val)}) [{head}, ...]"
    if isinstance(val, dict) and len(val) > 32:
        head = ", ".join(f"{k!r}:{v!r}"[:24] for k, v in islice(val.items(), 6))
        return f"dict(len={len(val)}) {{{head}, ...}}"
    try:
        r = repr(val)
    except Exception:
        r = f"<{type(val).__name__}>"
    return r if len(r) <= max_len else r[: max_len - 3] + "..."


def _find_instance(scope: dict[str, Any], *class_names: str) -> Any | None:
    """Locate the active simulator instance in local or global execution scope."""
    if "self" in scope:
        obj = scope["self"]
        if type(obj).__name__ in class_names:
            return obj
    for val in scope.values():
        if val is not None and type(val).__name__ in class_names:
            return val
    return None


def _collect_stack_scope(frame: Any | None, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> dict[str, Any]:
    """Merge globals and all active stack frames (bottom to top) so inner/outer locals are visible."""
    merged: dict[str, Any] = dict(f_globals)
    if frame is not None:
        frames = []
        cur = frame
        target_file = frame.f_code.co_filename
        while cur is not None and len(frames) < 16:
            if cur.f_code.co_filename == target_file:
                frames.append(cur)
            cur = cur.f_back
        for fr in reversed(frames):
            merged.update(fr.f_locals)
    merged.update(f_locals)
    return merged


def _extract_cpu_process(scope: dict[str, Any]) -> dict[str, Any]:
    sched = _find_instance(scope, "scheduler")
    if sched is None:
        return {"type": "cpu_process", "processes": [], "curr_proc": -1}

    proc_info = getattr(sched, "proc_info", {})
    processes = []
    for pid, info in sorted(proc_info.items()):
        code = info.get("proc_code", [])
        pc = info.get("proc_pc", 0)
        processes.append(
            {
                "pid": pid,
                "state": info.get("proc_state", "UNKNOWN"),
                "pc": pc,
                "total": len(code),
                "next_op": code[pc] if 0 <= pc < len(code) else "DONE",
                "code": [str(x) for x in code[:24]],
            }
        )
    return {
        "type": "cpu_process",
        "curr_proc": getattr(sched, "curr_proc", -1),
        "clock_tick": scope.get("clock_tick", scope.get("tick", 0)),
        "io_finish_times": _safe_repr(getattr(sched, "io_finish_times", {})),
        "switch_policy": getattr(sched, "process_switch_behavior", ""),
        "io_done_policy": getattr(sched, "io_done_behavior", ""),
        "interrupt_overhead": getattr(sched, "interrupt_overhead", 0),
        "processes": processes,
    }


def _extract_cpu_fork(scope: dict[str, Any]) -> dict[str, Any]:
    forker = _find_instance(scope, "Forker")
    if forker is not None:
        parents = getattr(forker, "parents", {})
        children = getattr(forker, "children", {})
        name_list = getattr(forker, "process_list", getattr(forker, "name_list", []))
        all_names: list[str] = list(dict.fromkeys(list(name_list) + list(parents.keys())))
        procs = []
        for name in all_names[:36]:
            par = parents.get(name, "")
            exited = par == -1 or (name != getattr(forker, "root_name", "a") and name not in name_list)
            ch_val = children.get(name, [])
            procs.append(
                {
                    "name": name,
                    "parent": "" if par == -1 else par,
                    "children": list(ch_val) if isinstance(ch_val, list) else [],
                    "exited": exited,
                }
            )
        return {
            "type": "cpu_fork",
            "root": getattr(forker, "root_name", "a"),
            "procs": procs,
            "action_log": _safe_repr(getattr(forker, "action_list", [])),
        }

    # Support cpu-api/generator.py (ProgramGenerator / CodeGeneratorReadable / CodeGeneratorRunnable)
    gen = _find_instance(scope, "CodeGeneratorReadable", "CodeGeneratorRunnable", "ProgramGenerator")
    actions = scope.get("actions") or (getattr(gen, "actions", None) if gen else None) or []
    procs_map: dict[str, dict[str, Any]] = {"a": {"name": "a", "parent": "", "children": [], "exited": False}}
    stack = ["a"]
    if isinstance(actions, list):
        for act in actions[:40]:
            parts = str(act).split()
            if not parts:
                continue
            if parts[0] == "fork" and len(parts) >= 2:
                child = parts[1]
                parent = stack[-1] if stack else "a"
                procs_map[child] = {"name": child, "parent": parent, "children": [], "exited": False}
                if parent in procs_map:
                    procs_map[parent]["children"].append(child)
                stack.append(child)
            elif parts[0] == "exit" and len(stack) > 1:
                done_proc = stack.pop()
                if done_proc in procs_map:
                    procs_map[done_proc]["exited"] = True
    return {
        "type": "cpu_fork",
        "root": "a",
        "is_generator": gen is not None,
        "actions": _safe_repr(actions),
        "curr_thread": getattr(gen, "curr_thread", stack[-1] if stack else "a") if gen else "a",
        "procs": list(procs_map.values())[:36],
    }


def _extract_cpu_sched(scope: dict[str, Any]) -> dict[str, Any]:
    opts = scope.get("options")
    policy = scope.get("policy") or (getattr(opts, "policy", None) if opts is not None else None)
    if not policy:
        policy = "LOTTERY" if ("tickTotal" in scope or "winner" in scope) else "FIFO"

    curr_job = scope.get("wjob", scope.get("jobnum", scope.get("job", scope.get("j", None))))
    if isinstance(curr_job, list) and curr_job:
        curr_job = curr_job[0]

    return {
        "type": "cpu_sched",
        "policy": policy,
        "joblist": _safe_repr(scope.get("joblist", [])),
        "runlist": _safe_repr(scope.get("runlist", [])),
        "curr_time": scope.get("thetime", scope.get("currTime", scope.get("clock", scope.get("t", 0)))),
        "run_total": scope.get("runTotal", 0),
        "tick_total": scope.get("tickTotal", 0),
        "winner": scope.get("winner", None),
        "current_ticket": scope.get("current", None),
        "curr_job": curr_job,
        "ranfor": scope.get("ranfor", scope.get("wrun", None)),
        "quantum": scope.get("quantum", getattr(opts, "quantum", None) if opts else None),
        "turnaround": _safe_repr(scope.get("turnaround", {})),
        "wait": _safe_repr(scope.get("wait", {})),
        "response": _safe_repr(scope.get("response", {})),
    }


def _extract_cpu_mlfq(scope: dict[str, Any]) -> dict[str, Any]:
    raw_queues = scope.get("queue", {})
    queues: dict[str, list[Any]] = {}
    if isinstance(raw_queues, dict):
        for qid, items in sorted(raw_queues.items(), reverse=True):
            queues[f"Q{qid}"] = list(items)[:16]
    raw_jobs = scope.get("job", {})
    jobs = []
    if isinstance(raw_jobs, dict):
        for jid, info in sorted(raw_jobs.items()):
            if isinstance(info, dict):
                jobs.append(
                    {
                        "id": jid,
                        "priority": info.get("currPri", 0),
                        "ticks_left": info.get("ticksLeft", 0),
                        "allot_left": info.get("allotLeft", 0),
                        "time_left": info.get("timeLeft", 0),
                        "doing_io": info.get("doingIO", False),
                    }
                )
    return {
        "type": "cpu_mlfq",
        "curr_time": scope.get("currTime", 0),
        "queues": queues,
        "jobs": jobs,
        "hi_queue": scope.get("hiQueue", 0),
        "curr_job": scope.get("currJob", None),
        "boost": scope.get("boost", 0),
    }


def _extract_cpu_multi(scope: dict[str, Any]) -> dict[str, Any]:
    sched = _find_instance(scope, "scheduler")
    if sched is None:
        return {"type": "cpu_multi", "cpus": [], "queues": []}
    caches = getattr(sched, "caches", [])
    cpus = []
    for idx, c in enumerate(caches):
        sc = getattr(sched, "sched_current", None)
        running = sc.get(idx) if isinstance(sc, dict) else (sc[idx] if isinstance(sc, list) and idx < len(sc) else None)
        cpus.append(
            {
                "cpu_id": idx,
                "running": running,
                "cache_contents": _safe_repr(getattr(c, "cache_contents", [])),
                "warming": _safe_repr(getattr(c, "cache_warming", {})),
                "warmup_counter": _safe_repr(getattr(c, "cache_warming_counter", {})),
            }
        )
    return {
        "type": "cpu_multi",
        "num_cpus": getattr(sched, "num_cpus", len(cpus)),
        "per_cpu_queues": getattr(sched, "per_cpu_queues", False),
        "single_queue": _safe_repr(getattr(sched, "single_sched_queue", [])),
        "per_queues": _safe_repr(getattr(sched, "per_cpu_sched_queue", {})),
        "cpus": cpus,
    }


def _extract_vm_reloc(scope: dict[str, Any]) -> dict[str, Any]:
    vaddr = scope.get("vaddr", None)
    limit = scope.get("limit", 0)
    base = scope.get("base", 0)
    valid = vaddr is not None and isinstance(vaddr, (int, float)) and isinstance(limit, (int, float)) and vaddr < limit
    return {
        "type": "vm_reloc",
        "asize": scope.get("asize", 0),
        "psize": scope.get("psize", 0),
        "base": base,
        "limit": limit,
        "vaddr": vaddr,
        "paddr": scope.get("paddr", (base + vaddr) if valid else None),
        "valid": valid,
    }


def _extract_vm_seg(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "vm_seg",
        "asize": scope.get("asize", 0),
        "psize": scope.get("psize", 0),
        "base0": scope.get("base0", 0),
        "len0": scope.get("len0", 0),
        "base1": scope.get("base1", 0),
        "nbase1": scope.get("nbase1", scope.get("base1", 0)),
        "len1": scope.get("len1", 0),
        "vaddr": scope.get("vaddr", None),
        "seg": scope.get("seg", None),
        "paddr": scope.get("paddr", None),
        "addr_list": _safe_repr(scope.get("addrList", [])),
    }


def _extract_vm_malloc(scope: dict[str, Any]) -> dict[str, Any]:
    m = _find_instance(scope, "malloc")
    if m is None:
        return {"type": "vm_malloc", "freelist": [], "allocated": {}}
    return {
        "type": "vm_malloc",
        "size": getattr(m, "size", 100),
        "header_size": getattr(m, "headerSize", 0),
        "policy": getattr(m, "policy", "FIRST"),
        "coalesce": getattr(m, "coalesce", False),
        "req_size": scope.get("size", None),
        "free_addr": scope.get("addr", None),
        "freelist": [{"addr": a, "size": s} for a, s in getattr(m, "freelist", [])[:36]],
        "allocated": {str(k): v for k, v in list(getattr(m, "sizemap", {}).items())[:36]},
    }


def _extract_vm_paging(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "vm_paging",
        "asize": scope.get("asize", 0),
        "psize": scope.get("psize", 0),
        "pagesize": scope.get("pagesize", 0),
        "page_table": _safe_repr(scope.get("pt", [])),
        "vaddr": scope.get("vaddr", None),
        "vpn": scope.get("vpn", None),
        "pfn": scope.get("pfn", None),
        "offset": scope.get("offset", None),
        "paddr": scope.get("paddr", None),
    }


def _extract_vm_multilevel(scope: dict[str, Any]) -> dict[str, Any]:
    os_obj = _find_instance(scope, "OS")
    if os_obj is None:
        return {"type": "vm_multilevel", "pdbr": {}}
    pid = scope.get("pid", 1 if 1 in getattr(os_obj, "pdbr", {}) else 0)
    pdbr_map = getattr(os_obj, "pdbr", {})
    active_pdbr = pdbr_map.get(pid, 0) if isinstance(pdbr_map, dict) else pdbr_map
    return {
        "type": "vm_multilevel",
        "pid": pid,
        "pdbr": active_pdbr,
        "pdbr_map": _safe_repr(pdbr_map),
        "page_size": getattr(os_obj, "pageSize", 32),
        "phys_pages": getattr(os_obj, "physPages", 128),
        "used_pages": getattr(os_obj, "usedPagesCount", 0),
        "va": scope.get("virtualAddr", scope.get("vaddr", scope.get("va", None))),
        "pde_bits": scope.get("pdeBits", None),
        "pde_addr": scope.get("pdeAddr", None),
        "pt_ptr": scope.get("ptPtr", scope.get("ptePage", None)),
        "pte_bits": scope.get("pteBits", None),
        "pte_addr": scope.get("pteAddr", None),
        "pfn": scope.get("pfn", None),
        "offset": scope.get("offset", None),
        "valid": scope.get("valid", None),
        "paddr": scope.get("paddr", scope.get("pa", scope.get("r", None))),
    }


def _extract_vm_policy(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "vm_policy",
        "policy": scope.get("policy", "LRU"),
        "cachesize": scope.get("cachesize", 3),
        "memory": _safe_repr(scope.get("memory", [])),
        "hits": scope.get("hits", 0),
        "misses": scope.get("miss", scope.get("misses", 0)),
        "addr": scope.get("n", scope.get("addr", None)),
        "victim": scope.get("victim", None),
        "clock_hand": scope.get("clockhand", scope.get("hand", 0)),
        "ref_bits": _safe_repr(scope.get("ref", {})),
        "addr_index": scope.get("addrIndex", None),
    }


def _extract_x86_threads(scope: dict[str, Any]) -> dict[str, Any]:
    cpu_obj = _find_instance(scope, "cpu")
    plist_obj = _find_instance(scope, "proclist")
    proc_list = []
    if plist_obj is not None:
        for p in getattr(plist_obj, "plist", [])[:12]:
            proc_list.append(
                {
                    "tid": getattr(p, "tid", 0),
                    "pc": getattr(p, "pc", 0),
                    "done": getattr(p, "done", False),
                    "regs": _safe_repr(getattr(p, "regs", {})),
                }
            )
    mem_sample = {}
    if cpu_obj is not None and hasattr(cpu_obj, "memory"):
        raw_mem = cpu_obj.memory
        if isinstance(raw_mem, list):
            for idx, val in enumerate(raw_mem):
                if val not in (0, None, ""):
                    mem_sample[str(idx)] = _safe_repr(val, 40)
                    if len(mem_sample) >= 28:
                        break
        elif isinstance(raw_mem, dict):
            vars_map = getattr(cpu_obj, "vars", {}) or {}
            if isinstance(vars_map, dict):
                for name, addr in list(vars_map.items())[:24]:
                    if addr in raw_mem:
                        mem_sample[f"{name}@{addr}"] = _safe_repr(raw_mem[addr], 40)
            if len(raw_mem) <= 4096:
                rev_vars = {addr: name for name, addr in vars_map.items()} if isinstance(vars_map, dict) else {}
                for k, val in raw_mem.items():
                    if isinstance(val, (int, float)) and val != 0 and k not in rev_vars:
                        mem_sample[str(k)] = _safe_repr(val, 40)
                    if len(mem_sample) >= 28:
                        break
    return {
        "type": "x86_threads",
        "pc": getattr(cpu_obj, "PC", 0) if cpu_obj else 0,
        "curr_tid": getattr(plist_obj, "curr", 0) if plist_obj else 0,
        "curr_instr": _safe_repr(scope.get("curr", scope.get("inst", scope.get("instruction", "")))),
        "regs": _safe_repr(getattr(cpu_obj, "registers", {})) if cpu_obj else {},
        "cc": _safe_repr(getattr(cpu_obj, "cc", {})) if cpu_obj else {},
        "threads": proc_list,
        "memory": mem_sample,
        "vars": _safe_repr(getattr(cpu_obj, "vars", {})) if cpu_obj else {},
    }


def _extract_hdd_disk(scope: dict[str, Any]) -> dict[str, Any]:
    d = _find_instance(scope, "Disk")
    if d is None:
        return {"type": "hdd_disk", "state": 0, "angle": 0, "arm_track": 0}
    return {
        "type": "hdd_disk",
        "state": int(getattr(d, "state", 0)),
        "timer": float(getattr(d, "timer", 0)),
        "angle": float(getattr(d, "angle", 0)),
        "arm_track": float(getattr(d, "armTrack", 0)),
        "arm_target": float(getattr(d, "armTarget", 0)),
        "current_block": getattr(d, "currentBlock", -1),
        "policy": getattr(d, "policy", "FIFO"),
        "queue": _safe_repr(getattr(d, "requestQueue", [])),
        "seek_total": float(getattr(d, "seekTotal", 0)),
        "rot_total": float(getattr(d, "rotTotal", 0)),
        "xfer_total": float(getattr(d, "xferTotal", 0)),
    }


def _extract_raid_array(scope: dict[str, Any]) -> dict[str, Any]:
    r = _find_instance(scope, "raid", "Raid")
    if r is None:
        return {"type": "raid_array", "level": 0, "disks": []}
    if type(r).__name__ == "raid":
        disks = [
            {
                "id": idx,
                "curr_addr": getattr(dk, "currAddr", 0),
                "count_io": getattr(dk, "countIO", 0),
                "seek_time": getattr(dk, "seekTime", 0),
                "xfer_time": getattr(dk, "xferTime", 0),
                "queue_len": getattr(dk, "queueLen", 0),
            }
            for idx, dk in enumerate(getattr(r, "disks", []))
        ]
        return {
            "type": "raid_array",
            "level": getattr(r, "raidLevel", 0),
            "num_disks": getattr(r, "numDisks", len(disks)),
            "chunk_size": getattr(r, "chunkSize", 4096),
            "active_disk": scope.get("disk", None),
            "active_offset": scope.get("offset", None),
            "active_op": "WRITE" if scope.get("isWrite", False) else "READ",
            "disks": disks,
        }

    # Support file-raid/raid-graphics.py (`class Raid`)
    disk_count = getattr(r, "disk_count", 4)
    disk_states = getattr(r, "disk_state", {})
    head_pos = getattr(r, "head_position", {})
    curr_targets = getattr(r, "current_target", {})
    curr_optypes = getattr(r, "current_optype", {})
    active_disk = scope.get("disk", None)
    active_op = "IO"
    if isinstance(curr_optypes, dict):
        for dk, op in curr_optypes.items():
            if op != -1:
                active_op = "WRITE" if op == 1 else "READ"
                if active_disk is None:
                    active_disk = dk
                break

    disks_out = []
    for i in range(disk_count):
        st = disk_states.get(i, 0) if isinstance(disk_states, dict) else (disk_states[i] if i < len(disk_states) else 0)
        hp = head_pos.get(i, {}) if isinstance(head_pos, dict) else {}
        y_pos = hp.get("y1", 100) if isinstance(hp, dict) else hp
        track_num = max(0, int((float(y_pos) - 100) / 20))
        tgt = curr_targets.get(i, -1) if isinstance(curr_targets, dict) else -1
        disks_out.append(
            {
                "id": i,
                "state": st,
                "curr_addr": tgt if tgt != -1 else track_num,
                "count_io": (getattr(r, "count_reads", 0) + getattr(r, "count_writes", 0)) if active_disk == i else 0,
            }
        )
    return {
        "type": "raid_array",
        "level": getattr(r, "mapping", 0),
        "num_disks": disk_count,
        "timer": getattr(r, "timer", 0),
        "active_disk": active_disk,
        "active_op": active_op,
        "count_reads": getattr(r, "count_reads", 0),
        "count_writes": getattr(r, "count_writes", 0),
        "disks": disks_out,
    }


def _extract_ssd_ftl(scope: dict[str, Any]) -> dict[str, Any]:
    s = _find_instance(scope, "ssd")
    if s is None:
        return {"type": "ssd_ftl", "blocks": [], "forward_map": {}}
    pages_per_block = getattr(s, "pages_per_block", 10)
    num_blocks = getattr(s, "num_blocks", 0)
    state_list = getattr(s, "state", [])
    blocks = []
    for b in range(min(num_blocks, 16)):
        start = b * pages_per_block
        end = start + pages_per_block
        page_states = state_list[start:end] if isinstance(state_list, list) else []
        blocks.append({"block_id": b, "pages": page_states})

    raw_fmap = getattr(s, "forward_map", [])
    mapped_fmap: dict[str, int] = {}
    if isinstance(raw_fmap, list):
        for lpa, ppa in enumerate(raw_fmap):
            if ppa != -1:
                mapped_fmap[str(lpa)] = int(ppa)
    elif isinstance(raw_fmap, dict):
        mapped_fmap = {str(k): int(v) for k, v in raw_fmap.items() if v != -1}

    return {
        "type": "ssd_ftl",
        "ssd_type": getattr(s, "ssd_type", "log"),
        "pages_per_block": pages_per_block,
        "num_blocks": num_blocks,
        "current_block": getattr(s, "current_block", 0),
        "current_page": getattr(s, "current_page", 0),
        "gc_count": getattr(s, "gc_count", 0),
        "gc_high": getattr(s, "gc_high_water_mark", 0),
        "gc_low": getattr(s, "gc_low_water_mark", 0),
        "reads_phys": getattr(s, "physical_read_sum", 0),
        "programs_phys": getattr(s, "physical_program_sum", 0),
        "erases_phys": getattr(s, "physical_erase_sum", 0),
        "active_lba": scope.get("page_address", scope.get("address", None)),
        "blocks": blocks,
        "forward_map": mapped_fmap,
    }


def _extract_fs(peripheral: str, scope: dict[str, Any]) -> dict[str, Any]:
    if peripheral == "fs_checksum":
        return {
            "type": "fs_checksum",
            "values": _safe_repr(scope.get("values", [])),
            "add": scope.get("add", 0),
            "xor": scope.get("xor", 0),
            "fletcher_a": scope.get("fletcher_a", scope.get("a", 0)),
            "fletcher_b": scope.get("fletcher_b", scope.get("b", 0)),
            "curr_val": scope.get("v", scope.get("value", scope.get("val", None))),
        }
    if peripheral == "fs_lfs":
        lfs_obj = _find_instance(scope, "LFS")
        if lfs_obj is None:
            return {"type": "fs_lfs", "disk": [], "inode_map": {}}
        raw_disk = getattr(lfs_obj, "disk", [])
        live_map = getattr(lfs_obj, "live", {})
        disk_blocks = []
        for idx, blk in enumerate(raw_disk[:36]):
            if isinstance(blk, dict):
                btype = str(blk.get("block_type", "BLK")).replace("BLOCK_TYPE_", "")
                disk_blocks.append({"addr": idx, "btype": btype, "live": bool(live_map.get(idx, True))})
            else:
                disk_blocks.append({"addr": idx, "btype": str(blk)[:18], "live": bool(live_map.get(idx, True))})
        raw_imap = getattr(lfs_obj, "inode_map", {})
        active_imap = {str(k): v for k, v in raw_imap.items() if v != -1} if isinstance(raw_imap, dict) else {}
        return {
            "type": "fs_lfs",
            "disk": disk_blocks,
            "disk_len": len(raw_disk),
            "inode_map": _safe_repr(active_imap),
            "cr": _safe_repr(getattr(lfs_obj, "cr", [])),
            "live": _safe_repr(live_map),
        }
    if peripheral == "fs_ffs":
        ffs_obj = _find_instance(scope, "file_system")
        if ffs_obj is None:
            return {"type": "fs_ffs", "groups": []}
        raw_ib = getattr(ffs_obj, "inode_bitmap", [])
        raw_db = getattr(ffs_obj, "data_bitmap", [])
        free_sym = getattr(ffs_obj, "BITMAP_FREE", -1)
        groups = []
        for g in range(min(len(raw_ib), len(raw_db), 12)):
            ib_g = [0 if x == free_sym else 1 for x in raw_ib[g][:24]]
            db_g = [0 if x == free_sym else 1 for x in raw_db[g][:24]]
            groups.append({"group": g, "ibitmap": ib_g, "dbitmap": db_g, "raw_ib": _safe_repr(raw_ib[g][:16]), "raw_db": _safe_repr(raw_db[g][:16])})
        flat_ib = groups[0]["ibitmap"] if groups else []
        flat_db = groups[0]["dbitmap"] if groups else []
        return {
            "type": "fs_ffs",
            "num_groups": getattr(ffs_obj, "num_groups", len(groups)),
            "total_inodes_free": getattr(ffs_obj, "total_inodes_free", 0),
            "total_data_free": getattr(ffs_obj, "total_data_free", 0),
            "symbol_map": _safe_repr(getattr(ffs_obj, "symbol_map", {})),
            "groups": groups,
            "ibitmap": flat_ib,
            "dbitmap": flat_db,
        }
    fs_obj = _find_instance(scope, "fs")
    if fs_obj is None:
        return {"type": peripheral, "ibitmap": [], "dbitmap": []}
    ib = getattr(getattr(fs_obj, "ibitmap", None), "bmap", [])
    db = getattr(getattr(fs_obj, "dbitmap", None), "bmap", [])
    inodes_info = []
    for idx, ino in enumerate(getattr(fs_obj, "inodes", [])[:16]):
        ftype = getattr(ino, "ftype", "free")
        if ftype != "free":
            inodes_info.append({"inum": idx, "ftype": ftype, "addr": getattr(ino, "addr", -1), "ref": getattr(ino, "refCnt", 0)})
    return {
        "type": peripheral,
        "ibitmap": list(ib)[:32],
        "dbitmap": list(db)[:32],
        "files": list(getattr(fs_obj, "files", []))[:24],
        "dirs": list(getattr(fs_obj, "dirs", []))[:24],
        "inodes": inodes_info,
        "name_to_inum": _safe_repr(getattr(fs_obj, "nameToInum", {})),
    }


def _extract_dist_afs(scope: dict[str, Any]) -> dict[str, Any]:
    srv = _find_instance(scope, "server")
    cl = _find_instance(scope, "client")
    clients = scope.get("clients", scope.get("client_list", []))
    client_states = []
    if isinstance(clients, list):
        for c in clients[:8]:
            cache_obj = getattr(c, "cache", None)
            client_states.append(
                {
                    "name": getattr(c, "name", str(getattr(c, "cid", ""))),
                    "cache": _safe_repr(getattr(cache_obj, "cache", {})) if cache_obj else {},
                    "reads": getattr(c, "readcnt", 0),
                    "writes": getattr(c, "writecnt", 0),
                }
            )
    elif cl is not None:
        cache_obj = getattr(cl, "cache", None)
        client_states.append(
            {
                "name": getattr(cl, "name", "client"),
                "cache": _safe_repr(getattr(cache_obj, "cache", {})) if cache_obj else {},
                "reads": getattr(cl, "readcnt", 0),
                "writes": getattr(cl, "writecnt", 0),
            }
        )
    return {
        "type": "dist_afs",
        "server_files": _safe_repr(getattr(srv, "contents", {})) if srv else {},
        "server_gets": getattr(srv, "getcnt", 0) if srv else 0,
        "server_puts": getattr(srv, "putcnt", 0) if srv else 0,
        "clients": client_states,
    }


_EXTRACTORS = {
    "cpu_process": _extract_cpu_process,
    "cpu_fork": _extract_cpu_fork,
    "cpu_sched": _extract_cpu_sched,
    "cpu_mlfq": _extract_cpu_mlfq,
    "cpu_multi": _extract_cpu_multi,
    "vm_reloc": _extract_vm_reloc,
    "vm_seg": _extract_vm_seg,
    "vm_malloc": _extract_vm_malloc,
    "vm_paging": _extract_vm_paging,
    "vm_multilevel": _extract_vm_multilevel,
    "vm_policy": _extract_vm_policy,
    "x86_threads": _extract_x86_threads,
    "hdd_disk": _extract_hdd_disk,
    "raid_array": _extract_raid_array,
    "ssd_ftl": _extract_ssd_ftl,
    "dist_afs": _extract_dist_afs,
}


def extract_hardware_state(
    peripheral: str,
    f_locals: dict[str, Any],
    f_globals: dict[str, Any],
    frame: Any | None = None,
) -> dict[str, Any]:
    """Extract rich intermediate hardware/peripheral snapshot from live Python execution scope."""
    merged = _collect_stack_scope(frame, f_locals, f_globals)
    try:
        if peripheral in _EXTRACTORS:
            return _EXTRACTORS[peripheral](merged)
        if peripheral.startswith("fs_"):
            return _extract_fs(peripheral, merged)
    except Exception as exc:
        logger.debug("State extraction error for %s: %s", peripheral, exc)
    return {"type": peripheral}


def extract_domain_scope(f_locals: dict[str, Any], f_globals: dict[str, Any]) -> dict[str, Any]:
    """Return all user/domain variables and loaded modules (without dunder internals)."""
    scope: dict[str, Any] = {}
    for source in (f_globals, f_locals):
        for k, v in source.items():
            if k in _INTERNAL_DUNDER_SKIP or k.startswith("__"):
                continue
            scope[k] = v
    return scope


def extract_execution_scopes(
    frame: Any | None,
    script_path: str | Path | None = None,
    f_locals: dict[str, Any] | None = None,
    f_globals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract complete Call Stack frames, Loaded Modules, Script Callables, and all Variables.

    Preserves exact Python object identities across frames so `memory_graph` shows true
    stack-to-heap references, aliasing, module imports, and all variables with zero silent drops.
    """
    raw_locals = f_locals if f_locals is not None else (getattr(frame, "f_locals", {}) if frame is not None else {})
    raw_globals = f_globals if f_globals is not None else (getattr(frame, "f_globals", {}) if frame is not None else {})

    target_file = str(script_path) if script_path else (frame.f_code.co_filename if frame is not None else "")
    frame_chain: list[Any] = []
    if frame is not None:
        cur = frame
        while cur is not None and len(frame_chain) < 18:
            if cur.f_code.co_filename == frame.f_code.co_filename:
                frame_chain.append(cur)
            cur = cur.f_back
        frame_chain.reverse()

    # Ensure <module> globals frame is always first if active frame is inside a function
    has_module_frame = any(fr.f_code.co_name == "<module>" for fr in frame_chain)

    def _partition_namespace(ns: dict[str, Any], is_mod: bool) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        variables: dict[str, Any] = {}
        modules: dict[str, Any] = {}
        callables: dict[str, Any] = {}
        for k, v in ns.items():
            if k in _INTERNAL_DUNDER_SKIP or k.startswith("__"):
                continue
            if isinstance(v, types.ModuleType):
                modules[k] = v
            elif isinstance(v, (type, types.FunctionType, types.BuiltinFunctionType)) or (
                callable(v) and not hasattr(v, "__dict__")
            ):
                callables[k] = v
            else:
                variables[k] = v
        return variables, modules, callables

    frames_out: list[dict[str, Any]] = []
    if not has_module_frame:
        mod_vars, mod_mods, mod_defs = _partition_namespace(raw_globals, True)
        frames_out.append(
            {
                "id": "frame_module",
                "name": "<module>",
                "line": 1,
                "is_module": True,
                "args": {},
                "variables": mod_vars,
                "modules": mod_mods,
                "callables": mod_defs,
            }
        )

    for idx, fr in enumerate(frame_chain):
        fn = fr.f_code.co_name
        is_mod = fn == "<module>"
        ns = fr.f_globals if is_mod else fr.f_locals
        f_vars, f_mods, f_defs = _partition_namespace(ns, is_mod)
        if is_mod:
            # Include any module-frame locals merged with globals
            for k, v in fr.f_locals.items():
                if k in _INTERNAL_DUNDER_SKIP or k.startswith("__"):
                    continue
                if isinstance(v, types.ModuleType):
                    f_mods[k] = v
                elif isinstance(v, (type, types.FunctionType)):
                    f_defs[k] = v
                else:
                    f_vars[k] = v

        arg_names = list(fr.f_code.co_varnames[: fr.f_code.co_argcount])
        args_dict = {an: f_vars[an] for an in arg_names if an in f_vars}
        frames_out.append(
            {
                "id": f"frame_{idx}",
                "name": fn,
                "line": fr.f_lineno,
                "is_module": is_mod,
                "args": args_dict,
                "variables": f_vars,
                "modules": f_mods,
                "callables": f_defs,
            }
        )

    merged_vars: dict[str, Any] = {}
    all_modules: dict[str, Any] = {}
    all_callables: dict[str, Any] = {}
    for fr_info in frames_out:
        merged_vars.update(fr_info["variables"])
        all_modules.update(fr_info["modules"])
        all_callables.update(fr_info["callables"])

    # Full non-truncated watch dictionary categorized cleanly
    watch_vars: dict[str, str] = {}
    for k, v in merged_vars.items():
        watch_vars[k] = _safe_short_text(v, 180)

    return {
        "script_path": target_file,
        "frames": frames_out,
        "merged_vars": merged_vars,
        "modules": all_modules,
        "callables": all_callables,
        "watch_vars": watch_vars,
    }
