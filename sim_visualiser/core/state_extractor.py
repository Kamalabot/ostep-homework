"""Domain-aware live state and hardware snapshot extractor for all 27 OSTEP scripts."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("sim_visualiser.core.state_extractor")

_SKIP_NAMES = {
    "__builtins__", "__name__", "__doc__", "__package__", "__loader__", "__spec__",
    "__file__", "__cached__", "OptionParser", "parser", "options", "args",
    "random", "sys", "os", "math", "time", "copy", "string", "re", "types",
    "Decimal", "operator", "array", "collections", "Tk", "Canvas", "_py2_div",
}


def _safe_repr(val: Any, max_len: int = 120) -> Any:
    """Convert any Python object to a compact JSON-friendly summary."""
    if val is None or isinstance(val, (bool, int, float)):
        return val
    if isinstance(val, str):
        return val if len(val) <= max_len else val[: max_len - 3] + "..."
    if isinstance(val, (list, tuple)):
        return [_safe_repr(v, 60) for v in list(val)[:28]]
    if isinstance(val, dict):
        items = list(val.items())[:24]
        return {str(k): _safe_repr(v, 60) for k, v in items}
    if hasattr(val, "__dict__"):
        return f"<{type(val).__name__}>"
    s = repr(val)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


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
                "code": [str(x) for x in code[:16]],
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
    if forker is None:
        return {"type": "cpu_fork", "tree": {}, "procs": []}
    parents = getattr(forker, "parents", {})
    children = getattr(forker, "children", {})
    name_list = getattr(forker, "name_list", [])
    procs = [
        {
            "name": name,
            "parent": parents.get(name, ""),
            "children": list(children.get(name, [])),
        }
        for name in name_list[:24]
    ]
    return {
        "type": "cpu_fork",
        "root": getattr(forker, "root_name", "a"),
        "procs": procs,
        "action_log": _safe_repr(getattr(forker, "action_list", [])),
    }


def _extract_cpu_sched(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "cpu_sched",
        "policy": scope.get("policy", scope.get("options", None) and getattr(scope.get("options"), "policy", "FIFO")),
        "joblist": _safe_repr(scope.get("joblist", [])),
        "curr_time": scope.get("currTime", scope.get("thetime", scope.get("tickTotal", 0))),
        "run_total": scope.get("runTotal", 0),
        "winner": scope.get("winner", None),
        "curr_job": scope.get("job", scope.get("j", None)),
        "ran": _safe_repr(scope.get("ran", scope.get("turnaround", []))),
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
    valid = (vaddr is not None and isinstance(vaddr, (int, float)) and isinstance(limit, (int, float)) and vaddr < limit)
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
        "len1": scope.get("len1", 0),
        "vaddr": scope.get("vaddr", None),
        "seg": scope.get("seg", None),
        "paddr": scope.get("paddr", None),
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
        "freelist": [{"addr": a, "size": s} for a, s in getattr(m, "freelist", [])[:30]],
        "allocated": {str(k): v for k, v in list(getattr(m, "sizemap", {}).items())[:30]},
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
    pid = scope.get("pid", 0)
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
        "va": scope.get("virtualAddr", scope.get("va", None)),
        "pde_bits": scope.get("pdeBits", None),
        "pde_addr": scope.get("pdeAddr", None),
        "pt_ptr": scope.get("ptPtr", scope.get("ptePage", None)),
        "pte_bits": scope.get("pteBits", None),
        "pte_addr": scope.get("pteAddr", None),
        "pfn": scope.get("pfn", None),
        "offset": scope.get("offset", None),
        "valid": scope.get("valid", None),
        "paddr": scope.get("paddr", scope.get("pa", None)),
    }


def _extract_vm_policy(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "vm_policy",
        "policy": scope.get("policy", "LRU"),
        "cachesize": scope.get("cachesize", 3),
        "memory": _safe_repr(scope.get("memory", [])),
        "hits": scope.get("hits", 0),
        "misses": scope.get("misses", 0),
        "addr": scope.get("addr", scope.get("n", None)),
        "victim": scope.get("victim", None),
        "clock_hand": scope.get("clockhand", scope.get("hand", 0)),
        "ref_bits": _safe_repr(scope.get("ref", {})),
    }


def _extract_x86_threads(scope: dict[str, Any]) -> dict[str, Any]:
    cpu_obj = _find_instance(scope, "cpu")
    plist_obj = _find_instance(scope, "proclist")
    proc_list = []
    if plist_obj is not None:
        for p in getattr(plist_obj, "plist", [])[:8]:
            proc_list.append(
                {
                    "tid": getattr(p, "tid", 0),
                    "pc": getattr(p, "pc", 0),
                    "done": getattr(p, "done", False),
                    "regs": _safe_repr(getattr(p, "regs", {})),
                }
            )
    mem_sample = {}
    if cpu_obj is not None and hasattr(cpu_obj, "memory") and isinstance(cpu_obj.memory, list):
        for idx, val in enumerate(cpu_obj.memory):
            if val not in (0, None, ""):
                mem_sample[str(idx)] = _safe_repr(val, 40)
                if len(mem_sample) >= 24:
                    break
    return {
        "type": "x86_threads",
        "pc": getattr(cpu_obj, "PC", 0) if cpu_obj else 0,
        "curr_tid": getattr(plist_obj, "curr", 0) if plist_obj else 0,
        "curr_instr": _safe_repr(scope.get("curr", scope.get("inst", ""))),
        "regs": _safe_repr(getattr(cpu_obj, "registers", {})) if cpu_obj else {},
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
    disk_count = getattr(r, "disk_count", 4)
    disk_states = getattr(r, "disk_state", [0] * disk_count)
    head_pos = getattr(r, "arm_track", getattr(r, "head_pos", [0] * disk_count))
    return {
        "type": "raid_array",
        "level": getattr(r, "mapping", 0),
        "num_disks": disk_count,
        "timer": getattr(r, "timer", 0),
        "disks": [
            {
                "id": i,
                "state": disk_states[i] if i < len(disk_states) else 0,
                "curr_addr": head_pos[i] if isinstance(head_pos, list) and i < len(head_pos) else 0,
            }
            for i in range(disk_count)
        ],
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
            "curr_val": scope.get("v", scope.get("val", None)),
        }
    if peripheral == "fs_lfs":
        lfs_obj = _find_instance(scope, "LFS")
        if lfs_obj is None:
            return {"type": "fs_lfs", "disk": [], "inode_map": {}}
        return {
            "type": "fs_lfs",
            "disk": _safe_repr(getattr(lfs_obj, "disk", [])[:32]),
            "inode_map": _safe_repr(getattr(lfs_obj, "inode_map", {})),
            "cr": _safe_repr(getattr(lfs_obj, "cr", {})),
            "live": _safe_repr(getattr(lfs_obj, "live", {})),
        }
    if peripheral == "fs_ffs":
        ffs_obj = _find_instance(scope, "file_system")
        if ffs_obj is None:
            return {"type": "fs_ffs", "groups": []}
        return {
            "type": "fs_ffs",
            "num_groups": getattr(ffs_obj, "num_groups", 4),
            "ibitmap": _safe_repr(getattr(ffs_obj, "inode_bitmap", [])[:32]),
            "dbitmap": _safe_repr(getattr(ffs_obj, "data_bitmap", [])[:48]),
        }
    fs_obj = _find_instance(scope, "fs")
    if fs_obj is None:
        return {"type": peripheral, "ibitmap": [], "dbitmap": []}
    ib = getattr(getattr(fs_obj, "ibitmap", None), "bmap", [])
    db = getattr(getattr(fs_obj, "dbitmap", None), "bmap", [])
    return {
        "type": peripheral,
        "ibitmap": list(ib)[:32],
        "dbitmap": list(db)[:32],
        "files": list(getattr(fs_obj, "files", []))[:16],
        "dirs": list(getattr(fs_obj, "dirs", []))[:16],
        "name_to_inum": _safe_repr(getattr(fs_obj, "nameToInum", {})),
    }


def _extract_dist_afs(scope: dict[str, Any]) -> dict[str, Any]:
    srv = _find_instance(scope, "server")
    cl = _find_instance(scope, "client")
    clients = scope.get("client_list", scope.get("clients", []))
    client_states = []
    if isinstance(clients, list):
        for c in clients[:6]:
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


def extract_hardware_state(peripheral: str, f_locals: dict[str, Any], f_globals: dict[str, Any]) -> dict[str, Any]:
    """Extract rich intermediate hardware/peripheral snapshot from live Python execution scope."""
    merged = {**f_globals, **f_locals}
    try:
        if peripheral in _EXTRACTORS:
            return _EXTRACTORS[peripheral](merged)
        if peripheral.startswith("fs_"):
            return _extract_fs(peripheral, merged)
    except Exception as exc:
        logger.debug("State extraction error for %s: %s", peripheral, exc)
    return {"type": peripheral}


def extract_domain_scope(f_locals: dict[str, Any], f_globals: dict[str, Any]) -> dict[str, Any]:
    """Select clean domain variables for memory_graph visualization, hiding boilerplate."""
    scope: dict[str, Any] = {}
    for source in (f_globals, f_locals):
        for k, v in source.items():
            if k.startswith("_") or k in _SKIP_NAMES:
                continue
            if callable(v) and not hasattr(v, "__dict__"):
                continue
            if isinstance(v, type):
                continue
            scope[k] = v
    return scope
