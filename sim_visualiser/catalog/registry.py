"""Complete registry of all OSTEP homework scripts, presets, primers, glossaries, and peripheral bindings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim_visualiser.catalog.option_parser import (
    build_code_annotations,
    extract_script_options,
    inspect_script_structure,
)
from sim_visualiser.config import REPO_ROOT

CATEGORIES: list[dict[str, str]] = [
    {"id": "cpu", "name": "CPU & Processes", "icon": "cpu", "description": "How the CPU shares time between apps"},
    {"id": "vm", "name": "Memory & MMU", "icon": "memory", "description": "How programs get private, protected RAM"},
    {"id": "concurrency", "name": "Threads & Locks", "icon": "lock", "description": "How multi-core threads avoid stepping on each other"},
    {"id": "storage", "name": "Disks, RAID & SSD", "icon": "hard-drive", "description": "How physical spinning platters and flash chips store bytes"},
    {"id": "filesystem", "name": "File Systems", "icon": "folder", "description": "How folders, files, journals, and checksums live on disk"},
    {"id": "distributed", "name": "Distributed Systems", "icon": "network", "description": "How networked computers cache and sync shared files"},
    {"id": "c_exercises", "name": "C & Concurrency Labs", "icon": "code", "description": "Interactive C systems labs with animated thread/memory traces"},
]


_PERIPHERAL_PRIMERS: dict[str, dict[str, str]] = {
    "cpu_process": {
        "teaches": "CPU virtualization via Process States (READY, RUNNING, WAITING, DONE) and overlapping slow I/O with CPU compute.",
        "what_to_watch": "Watch Process Control Blocks shuttle between the Ready Queue, CPU Core, and Disk I/O Wait Bay while CPU utilization climbs under SWITCH_ON_IO.",
    },
    "cpu_fork": {
        "teaches": "POSIX process creation (`fork`), termination (`exit`), waiting (`wait`), and orphan reparenting.",
        "what_to_watch": "Watch parent-child tree branches grow on `fork()` and orphan nodes attach to `init` or a local ancestor on `exit()`.",
    },
    "cpu_sched": {
        "teaches": "Scheduling trade-offs between turnaround time (SJF), fairness/response time (Round-Robin, Lottery), and convoy stalls (FIFO).",
        "what_to_watch": "Compare how job order and time slices change total completion time and waiting delay.",
    },
    "cpu_mlfq": {
        "teaches": "Multi-Level Feedback Queue scheduling: automatically prioritizing short interactive jobs while preventing starvation via periodic boosts.",
        "what_to_watch": "Watch jobs start in the top express lane, sink on CPU-heavy slices, and rocket back up during priority boosts.",
    },
    "cpu_multi": {
        "teaches": "Multiprocessor cache affinity (keeping threads on the same CPU core to preserve warm L1/L2 caches) vs. work stealing load balance.",
        "what_to_watch": "Watch per-CPU cache warming gauges and cross-core work-stealing transfers.",
    },
    "vm_reloc": {
        "teaches": "Dynamic hardware relocation using Base & Bounds registers inside the MMU to isolate every app's private memory.",
        "what_to_watch": "Watch Virtual Addresses enter the MMU Bounds Comparator and Base Adder to produce Physical RAM addresses or trigger protection faults.",
    },
    "vm_seg": {
        "teaches": "Segmented virtual memory separating upward-growing Code/Heap from downward-growing Stack without wasting sparse middle space.",
        "what_to_watch": "Watch Segment 0 vs. Segment 1 base/limit checks route addresses into separate physical memory regions.",
    },
    "vm_malloc": {
        "teaches": "Heap free-space management (`malloc`/`free`), external fragmentation, splitting strategies (First/Best/Worst Fit), and coalescing.",
        "what_to_watch": "Watch the Heap Strip split green free space into purple allocations and weld adjacent holes back together when coalescing is enabled.",
    },
    "vm_paging": {
        "teaches": "Fixed-size paging: splitting Virtual Addresses into VPN + Offset and mapping them via a Page Table to Physical Frames (PFN).",
        "what_to_watch": "Watch the Bit-Slicer separate VPN from Offset and look up the PFN in RAM.",
    },
    "vm_multilevel": {
        "teaches": "Hierarchical 2-level page tables (`PDBR` -> Page Directory -> Page Table) saving RAM by skipping unallocated virtual memory regions.",
        "what_to_watch": "Watch the hardware walk step through `PDBR`, `PDE`, and `PTE` before reading the target physical byte.",
    },
    "vm_policy": {
        "teaches": "Page replacement algorithms (FIFO, LRU, CLOCK, OPT) deciding which RAM page to evict to Swap Disk when physical frames fill up.",
        "what_to_watch": "Watch RAM frame hits vs. eviction arrows sending victim pages to the Swap Disk.",
    },
    "x86_threads": {
        "teaches": "Instruction-level thread interleaving, non-atomic read-modify-write races, and hardware atomic primitives (`xchg`, `fetchadd`) behind locks.",
        "what_to_watch": "Watch CPU threads race on shared RAM variables and compare broken flag locks against atomic `Test-and-Set` or `Ticket` locks.",
    },
    "hdd_disk": {
        "teaches": "Physical Hard Disk Drive mechanics: Seek (arm movement) + Rotation (platter spin) + Transfer, and why SSTF/SATF beat FIFO.",
        "what_to_watch": "Watch the orange actuator arm jump across concentric tracks while the magnetic platter spins and sector beams read data.",
    },
    "raid_array": {
        "teaches": "Combining multiple physical drives via striping (RAID-0), mirroring (RAID-1), or XOR parity (RAID-4/RAID-5) for speed and fault tolerance.",
        "what_to_watch": "Watch the XOR Parity ALU compute `D0 ⊕ D1 ⊕ D2 = P` and distribute writes across the 4 physical disk cylinders.",
    },
    "ssd_ftl": {
        "teaches": "Flash SSD internals: out-of-place page writes via the Flash Translation Layer (FTL), page invalidation, write amplification, and Garbage Collection.",
        "what_to_watch": "Watch old NAND pages turn red (`INVALID`), the FTL table remap LBAs, and the GC Sweeper copy valid pages before erasing blocks.",
    },
    "fs_vsfs": {
        "teaches": "Classic Unix on-disk layout: Superblock, Inode Bitmap, Data Bitmap, Inode Table, and Data Blocks working together on every file op.",
        "what_to_watch": "Watch bitmap bits flip `0 -> 1` and inode pointers connect directories to allocated data blocks.",
    },
    "fs_ffs": {
        "teaches": "Fast File System (FFS) cylinder groups keeping directories, inodes, and file blocks physically near each other to minimize disk seeks.",
        "what_to_watch": "Watch allocations cluster inside the same Cylinder Group unless the Large-File Exception triggers.",
    },
    "fs_fsck": {
        "teaches": "Crash consistency and `fsck` verification: detecting dangling pointers, mismatched bitmaps, and wrong link counts after power loss.",
        "what_to_watch": "Watch bitmap/inode invariants highlight mismatches injected by simulated crashes.",
    },
    "fs_lfs": {
        "teaches": "Log-Structured File Systems turning random disk writes into sequential segment appends tracked via an evolving Inode Map (Imap).",
        "what_to_watch": "Watch Data, Inode, and Imap blocks append sequentially to the log tail while older blocks become dead space.",
    },
    "fs_checksum": {
        "teaches": "Data integrity checksums (Addition, XOR, and Fletcher) catching silent bit rot and byte-order corruption on storage media.",
        "what_to_watch": "Watch individual bytes feed the checksum ALU and observe how Fletcher detects swapped bytes that XOR misses.",
    },
    "dist_afs": {
        "teaches": "Andrew File System (AFS) whole-file client caching, write-on-close semantics, and server Callback Breaks invalidating stale client caches.",
        "what_to_watch": "Watch `GET`, `PUT`, and `CALLBACK` RPC packets travel between client caches and the central AFS server.",
    },
    "dist_nfs": {
        "teaches": "Stateless Sun NFS network file system traffic patterns across real client hosts and server handles.",
        "what_to_watch": "Watch authentic trace RPCs (`Open`, `Attr`, `Read`) stream from client hosts to the NFS server.",
    },
    "c_concurrency": {
        "teaches": "Practical POSIX `pthread` synchronization: preventing data races, avoiding AB-BA deadlocks, using `while` loops with condition variables, and semaphore barriers.",
        "what_to_watch": "Watch thread states, lock ownership badges, bounded ring buffers, and red hazard warnings when races or deadlock cycles form.",
    },
}


def _entry(
    sim_id: str,
    title: str,
    chapter: str,
    category: str,
    rel_path: str,
    peripheral: str,
    summary: str,
    analogy: str,
    glossary: dict[str, str],
    presets: list[dict[str, Any]],
    kind: str = "python",
    extra_files: list[str] | None = None,
    key_sections: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "id": sim_id,
        "title": title,
        "chapter": chapter,
        "category": category,
        "path": rel_path,
        "peripheral": peripheral,
        "kind": kind,
        "plain_english_summary": summary,
        "real_world_analogy": analogy,
        "function_glossary": glossary,
        "presets": presets,
        "extra_files": extra_files or [],
        "custom_sections": key_sections or [],
    }


SCRIPTS: list[dict[str, Any]] = [
    # --- CPU & PROCESSES ---
    _entry(
        "cpu_process_run",
        "Process States & CPU/IO Switching",
        "Ch. 4: Abstraction — Processes",
        "cpu",
        "cpu-intro/process-run.py",
        "cpu_process",
        "Watches two or more programs take turns on the CPU and pause while waiting on slow disk I/O.",
        "Like a chef chopping veggies for Order A, putting it in the oven (I/O), and chopping for Order B instead of staring at the oven.",
        {
            "scheduler.load": "Creates a new app recipe (sequence of CPU work and I/O waits) in memory.",
            "scheduler.move_to_running": "Hands the physical CPU chip to a Ready app.",
            "scheduler.move_to_wait": "Moves an app off the CPU to wait for slow peripheral I/O.",
            "scheduler.next_proc": "Picks which Ready app gets the CPU next.",
            "scheduler.run": "Runs the system clock tick by tick until all apps finish.",
        },
        [
            {"name": "Switch on I/O (Smart Sharing)", "description": "App 0 waits on disk; CPU immediately runs App 1.", "args": ["-l", "4:50,4:100", "-S", "SWITCH_ON_IO", "-c", "-p"]},
            {"name": "Switch on End (Wait Idle)", "description": "CPU sits idle waiting for App 0's disk I/O before starting App 1.", "args": ["-l", "1:0,4:100", "-S", "SWITCH_ON_END", "-c", "-p"]},
            {"name": "Immediate I/O Resume", "description": "Interrupt wakes App 0 and returns CPU right away.", "args": ["-l", "3:50,3:50,3:50", "-S", "SWITCH_ON_IO", "-I", "IO_RUN_IMMEDIATE", "-c", "-p"]},
        ],
        key_sections=[
            {"label": "Scheduler & State Machine", "start": 42, "end": 280, "note": "Look here to see how READY, RUNNING, WAITING, and DONE states transition on every clock tick."},
            {"label": "CLI Setup & Workload Load", "start": 295, "end": 342, "note": "Parses `-l` process recipes and runs `s.run()` to collect CPU/IO utilization stats."},
        ],
    ),
    _entry(
        "cpu_fork",
        "Process Tree & fork() / exit() / wait()",
        "Ch. 5: Process API",
        "cpu",
        "cpu-api/fork.py",
        "cpu_fork",
        "Simulates how an operating system clones running programs (`fork`), cleans them up (`exit`), and adopts orphans (`reparent`).",
        "Like a family tree at work: a manager clones a helper (`fork`) to run an errand, and if the manager leaves early, the big boss (`init`) adopts the helper.",
        {
            "Forker.fork": "Creates a duplicate child process linked to its parent PID.",
            "Forker.exit": "Terminates a process; reparents orphaned children to init or local ancestor.",
            "Forker.walk": "Walks the live process hierarchy tree to display parent-child branches.",
            "Forker.run": "Executes random or scripted fork/exit actions step by step.",
        },
        [
            {"name": "5-Step Process Family Tree", "description": "Watch processes spawn and exit in a live tree.", "args": ["-s", "1", "-a", "5", "-t", "-c"]},
            {"name": "Custom Fork & Reparent Script", "description": "Parent exits before child; observe orphan adoption.", "args": ["-A", "a+b,b+c,a-", "-t", "-c"]},
            {"name": "Local Reparenting Policy", "description": "Orphans are adopted by nearest living ancestor instead of root.", "args": ["-s", "4", "-a", "7", "-R", "-t", "-c"]},
        ],
        key_sections=[
            {"label": "Forker Process Tree Engine", "start": 44, "end": 302, "note": "Look inside `fork()` and `exit()` to see how orphan processes are reparented."},
        ],
    ),
    _entry(
        "cpu_generator",
        "C Program Fork/Wait Code Generator",
        "Ch. 5: Process API (Code Generator)",
        "cpu",
        "cpu-api/generator.py",
        "cpu_fork",
        "Generates readable C programs with nested `fork()`, `wait()`, and `exit()` calls and predicts their process tree.",
        "Like writing a script for clones before they act, then checking who waits for whom.",
        {
            "ProgramGenerator.generate": "Randomly composes valid C fork/wait/exit statements.",
            "CodeGeneratorReadable.run": "Emits human-friendly pseudo-code of the generated process tree.",
            "CodeGeneratorRunnable.run": "Emits compilable C code using standard POSIX calls.",
        },
        [
            {"name": "Readable 6-Action Tree", "description": "Generate an easy-to-read fork/wait program.", "args": ["-s", "2", "-n", "6", "-r", "../.ostep_viz_cache/gen_read", "-R", "../.ostep_viz_cache/gen_run"]},
            {"name": "Custom Fork/Wait Sequence", "description": "Explicitly spawn child, wait, and exit.", "args": ["-A", "fork b,10 {} wait", "-r", "../.ostep_viz_cache/gen_read", "-R", "../.ostep_viz_cache/gen_run"]},
        ],
    ),
    _entry(
        "cpu_scheduler",
        "Basic CPU Schedulers (FIFO, SJF, Round-Robin)",
        "Ch. 7: CPU Scheduling",
        "cpu",
        "cpu-sched/scheduler.py",
        "cpu_sched",
        "Compares how First-In-First-Out, Shortest-Job-First, and Round-Robin decide whose turn it is on the CPU.",
        "Like a checkout counter: FIFO serves in arrival order, SJF puts basket shoppers first, and Round-Robin gives everyone 1 minute at a time.",
        {
            "FIFO": "Runs each job completely before starting the next one.",
            "SJF": "Sorts jobs shortest-first to minimize average waiting time.",
            "RR": "Rotates through all ready jobs in small fixed time slices (quanta).",
        },
        [
            {"name": "Convoy Effect in FIFO", "description": "Long Job 0 blocks short Jobs 1 & 2.", "args": ["-p", "FIFO", "-l", "100,10,10", "-c"]},
            {"name": "SJF Fixes the Convoy", "description": "Short jobs finish first, slashing wait time.", "args": ["-p", "SJF", "-l", "100,10,10", "-c"]},
            {"name": "Round-Robin Time Slicing", "description": "Fair 10-unit turns for all three jobs.", "args": ["-p", "RR", "-q", "10", "-l", "30,20,25", "-c"]},
        ],
        key_sections=[
            {"label": "Scheduling Policy Loop", "start": 55, "end": 153, "note": "Look at how `SJF` sorts jobs and `RR` slices each job by `-q` quantum."},
        ],
    ),
    _entry(
        "cpu_lottery",
        "Lottery (Proportional-Share) Scheduling",
        "Ch. 9: Proportional Share",
        "cpu",
        "cpu-sched-lottery/lottery.py",
        "cpu_sched",
        "Assigns raffle tickets to processes and draws a random winning ticket every time slice.",
        "Like a raffle jar: an app with 75 tickets wins the CPU roughly 3x more often than one with 25 tickets.",
        {
            "random_seed": "Locks the random number generator for repeatable lottery draws.",
        },
        [
            {"name": "75 vs 25 Ticket Split", "description": "Watch Job 0 get ~3x more CPU turns than Job 1.", "args": ["-l", "100:75,100:25", "-q", "10", "-s", "1", "-c"]},
            {"name": "3-Way Equal Lottery", "description": "Three equal jobs competing with 50 tickets each.", "args": ["-j", "3", "-s", "3", "-q", "5", "-c"]},
        ],
        key_sections=[
            {"label": "Lottery Ticket Draw Loop", "start": 60, "end": 132, "note": "Walks the job list accumulating ticket counts until `winner` hits the winning job."},
        ],
    ),
    _entry(
        "cpu_mlfq",
        "Multi-Level Feedback Queue (MLFQ)",
        "Ch. 8: Multi-Level Feedback Queue",
        "cpu",
        "cpu-sched-mlfq/mlfq.py",
        "cpu_mlfq",
        "Automatically balances interactive apps (needing fast response) and heavy background jobs using priority lanes.",
        "Like highway express lanes: new cars start in the fast lane; hogs get bumped down, and every few minutes everyone resets to prevent starvation.",
        {
            "FindQueue": "Finds the highest non-empty priority lane ready to run.",
            "Abort": "Validates queue parameters and halts on invalid configuration.",
        },
        [
            {"name": "Interactive vs CPU Hog", "description": "Short I/O jobs stay high priority while heavy jobs sink.", "args": ["-j", "3", "-n", "3", "-q", "10", "-B", "50", "-s", "1", "-c"]},
            {"name": "Anti-Starvation Priority Boost", "description": "Every 40 ticks all jobs boost back to the top queue.", "args": ["-j", "3", "-n", "3", "-q", "8", "-B", "40", "-I", "-c"]},
        ],
        key_sections=[
            {"label": "Queue Selection (`FindQueue`)", "start": 18, "end": 26, "note": "Always scans from the highest priority queue down."},
            {"label": "MLFQ Simulation Loop", "start": 210, "end": 375, "note": "Handles priority boost (`-B`), allotment demotion, and I/O completion wakeups."},
        ],
    ),
    _entry(
        "cpu_multi",
        "Multi-CPU Scheduling & Cache Affinity",
        "Ch. 10: Multiprocessor Scheduling",
        "cpu",
        "cpu-sched-multi/multi.py",
        "cpu_multi",
        "Simulates multiple CPU cores with private L1/L2 caches, showing cache warming and work stealing between cores.",
        "Like two mechanics with personal toolboxes: keeping a car at the same bay avoids fetching tools again (warm cache).",
        {
            "cache.update_warming": "Simulates how long a job takes to fill a CPU core's local cache.",
            "scheduler.steal_jobs": "Idle CPU peeks at a busy CPU's queue and steals a job.",
            "scheduler.run_one_tick": "Advances all CPU cores, caches, and run queues by 1 tick.",
        },
        [
            {"name": "Single Shared Queue (Cache Thrashing)", "description": "2 CPUs pulling from 1 queue bounce jobs and lose warm caches.", "args": ["-n", "2", "-L", "a:30:50,b:30:50,c:30:50", "-t", "-C", "-c"]},
            {"name": "Per-CPU Queues + Work Stealing", "description": "Each CPU keeps its own queue for cache affinity and steals when idle.", "args": ["-n", "2", "-p", "-P", "10", "-L", "a:50:50,b:20:50,c:20:50", "-t", "-C", "-c"]},
        ],
    ),
    _entry(
        "io_devices",
        "I/O Devices & Interrupt Overhead",
        "Ch. 36: I/O Devices",
        "cpu",
        "file-devices/process-run.py",
        "cpu_process",
        "Extends the process simulator with explicit hardware interrupt service overhead when a disk or peripheral finishes work.",
        "Like a doorbell ringing when a package arrives: the CPU must stop briefly to sign for it (interrupt overhead).",
        {
            "scheduler.check_for_interrupts": "Delivers completed I/O interrupts with configurable CPU overhead.",
            "scheduler.move_to_running": "Schedules next process onto CPU after interrupt handling.",
        },
        [
            {"name": "5-Tick Interrupt Overhead", "description": "See CPU time spent answering peripheral interrupts.", "args": ["-l", "4:50,4:100", "-o", "5", "-I", "IO_RUN_LATER", "-c", "-p"]},
            {"name": "Immediate Resume on Interrupt", "description": "Device interrupt immediately preempts to wake the I/O requester.", "args": ["-l", "3:50,3:50", "-o", "2", "-I", "IO_RUN_IMMEDIATE", "-c", "-p"]},
        ],
    ),

    # --- VIRTUAL MEMORY & MMU ---
    _entry(
        "vm_relocation",
        "Dynamic Relocation (Base & Bounds MMU)",
        "Ch. 15: Address Translation",
        "vm",
        "vm-mechanism/relocation.py",
        "vm_reloc",
        "Shows how hardware adds a secret Base address and checks a Limit register on every memory lookup.",
        "Like hotel room numbers: the guest thinks they are on Floor 0, Room 5, while the front desk shifts them to Wing 16000 and blocks invalid rooms.",
        {
            "convert": "Parses human memory sizes like 16k or 64m into raw byte counts.",
        },
        [
            {"name": "Safe Relocation + Bounds Faults", "description": "Translate 5 virtual addresses with base=16k and limit=4k.", "args": ["-a", "4k", "-p", "32k", "-b", "16384", "-l", "4096", "-n", "6", "-c"]},
            {"name": "Random Address Space", "description": "Generate random base/bounds and check valid vs out-of-bounds.", "args": ["-s", "2", "-n", "6", "-c"]},
        ],
        key_sections=[
            {"label": "Bounds Check & Base Addition", "start": 85, "end": 126, "note": "Tests `vaddr < limit` and adds `base + vaddr` to locate physical RAM."},
        ],
    ),
    _entry(
        "vm_segmentation",
        "Segmented Memory (Code/Stack Bounds)",
        "Ch. 16: Segmentation",
        "vm",
        "vm-segmentation/segmentation.py",
        "vm_seg",
        "Splits virtual memory into independent Code (grows up) and Stack (grows down) segments to avoid wasting empty middle space.",
        "Like putting books on the left shelf growing right, and clothes on the right shelf growing left, leaving the middle free.",
        {
            "convert": "Converts K/M/G strings into exact byte sizes.",
            "abort_if": "Safety check preventing invalid overlapping physical segments.",
        },
        [
            {"name": "Dual Segment Translation", "description": "Translate addresses across upward-growing Segment 0 and downward Segment 1.", "args": ["-s", "1", "-a", "1k", "-p", "16k", "-n", "6", "-c"]},
        ],
    ),
    _entry(
        "vm_malloc",
        "Heap Free-Space Allocator (`malloc` & `free`)",
        "Ch. 17: Free-Space Management",
        "vm",
        "vm-freespace/malloc.py",
        "vm_malloc",
        "Visualizes how `malloc()` carves memory chunks from a free list and how `free()` returns and merges (coalesces) neighbors.",
        "Like parking spaces along a curb: cars leave gaps (`fragmentation`), and merging empty adjacent spaces lets bigger trucks park (`coalescing`).",
        {
            "malloc.malloc": "Searches the free list (Best/Worst/First Fit) and splits a chunk.",
            "malloc.free": "Returns an allocated pointer back to the free list (and merges neighbors if enabled).",
            "malloc.dump": "Snapshots the current free list layout and fragmentation.",
        },
        [
            {"name": "First-Fit with Coalescing", "description": "Watch chunks allocate, free, and merge back together.", "args": ["-n", "10", "-p", "FIRST", "-C", "-c"]},
            {"name": "Best-Fit Fragmentation (No Coalesce)", "description": "See tiny unusable gaps accumulate without merging.", "args": ["-n", "12", "-p", "BEST", "-l", "SIZESORT+", "-c"]},
        ],
    ),
    _entry(
        "vm_paging_linear",
        "Linear Page Table & VPN-to-PFN Translation",
        "Ch. 18: Paging Introduction",
        "vm",
        "vm-paging/paging-linear-translate.py",
        "vm_paging",
        "Chops a virtual address into a Page Number (VPN) and Offset, looks up the Physical Frame (PFN) in RAM, and combines them.",
        "Like a locker directory: look up Locker #3 in the front desk table to find Physical Hallway #7, then walk to Shelf #42 inside it.",
        {
            "mustbepowerof2": "Verifies page/memory sizes align to binary bit boundaries.",
            "convert": "Converts size strings like 16k into raw byte counts.",
        },
        [
            {"name": "16KB Space with 4KB Pages", "description": "Translate 6 addresses through a 4-entry page table.", "args": ["-a", "16k", "-p", "64k", "-P", "4k", "-n", "6", "-u", "75", "-v", "-c"]},
            {"name": "Sparse Memory (25% Valid)", "description": "Most pages are unmapped and trigger invalid access faults.", "args": ["-a", "32k", "-p", "128k", "-P", "4k", "-n", "6", "-u", "25", "-v", "-c"]},
        ],
    ),
    _entry(
        "vm_paging_multilevel",
        "Multi-Level Page Tables (2-Level Directory)",
        "Ch. 20: Smaller Page Tables",
        "vm",
        "vm-smalltables/paging-multilevel-translate.py",
        "vm_multilevel",
        "Traces a 2-step hardware page walk: PDBR → Page Directory Entry (PDE) → Page Table Entry (PTE) → Physical Byte.",
        "Like finding a book by first checking the Floor Directory (PDE) to locate a Shelf Index (PTE), skipping empty floors entirely.",
        {
            "OS.translate": "Performs the 2-level hardware walk from Virtual Address to RAM byte.",
            "OS.allocVirtualPage": "Allocates a new Page Table page on demand when needed.",
            "OS.getPageDirEntry": "Reads a Page Directory Entry from physical RAM.",
            "OS.getPageTableEntry": "Reads a Page Table Entry from the target page table.",
        },
        [
            {"name": "2-Level Hardware Page Walk", "description": "Inspect PDBR, PDE, PTE, and physical memory reads step-by-step.", "args": ["-s", "1", "-n", "6", "-c"]},
        ],
        key_sections=[
            {"label": "2-Level Page Walk (`OS.translate`)", "start": 165, "end": 207, "note": "Look here to watch bitwise masks split the Virtual Address into PDE, PTE, and Offset."},
        ],
    ),
    _entry(
        "vm_paging_policy",
        "Page Replacement Policies (FIFO, LRU, CLOCK, OPT)",
        "Ch. 22: Beyond Physical Memory — Policies",
        "vm",
        "vm-beyondphys-policy/paging-policy.py",
        "vm_policy",
        "Shows what happens when RAM fills up and the OS must evict a page to swap disk—comparing FIFO, LRU, Clock, and Belady's OPT.",
        "Like a tiny desk that holds only 3 folders: when you need a 4th, do you put away the oldest (FIFO) or the least recently used (LRU)?",
        {
            "hfunc": "Selects replacement victim according to FIFO/LRU/OPT/CLOCK/MRU/RAND.",
        },
        [
            {"name": "LRU Hit/Miss Trace", "description": "3-frame RAM cache running LRU on a 10-reference trace.", "args": ["-p", "LRU", "-C", "3", "-a", "0,1,2,0,1,3,0,3,1,2,1", "-c"]},
            {"name": "Belady's Anomaly (FIFO C=3 vs C=4)", "description": "Watch FIFO suffer on 1,2,3,4,1,2,5,1,2,3,4,5.", "args": ["-p", "FIFO", "-C", "3", "-a", "1,2,3,4,1,2,5,1,2,3,4,5", "-c"]},
            {"name": "CLOCK Sweeper (2-Bit)", "description": "Clock hand sweeps reference bits before evicting.", "args": ["-p", "CLOCK", "-C", "3", "-b", "2", "-n", "12", "-s", "2", "-c"]},
        ],
        key_sections=[
            {"label": "Page Eviction & Hit/Miss Loop", "start": 135, "end": 284, "note": "Implements FIFO, LRU, OPT, MRU, and multi-bit CLOCK replacement victims."},
        ],
    ),

    # --- CONCURRENCY & LOCKS ---
    _entry(
        "threads_intro_x86",
        "x86 Thread Interleaving & Race Conditions",
        "Ch. 26: Concurrency Introduction",
        "concurrency",
        "threads-intro/x86.py",
        "x86_threads",
        "Executes assembly instructions across two threads sharing RAM, exposing how badly timed timer interrupts corrupt shared data.",
        "Like two accountants updating the same balance sheet without talking: both read $100, add $1, and overwrite each other with $101 instead of $102.",
        {
            "cpu.run": "Runs assembly instructions across threads until completion or halt.",
            "proclist.next": "Switches the CPU to another thread on timer interrupt.",
            "cpu.load": "Loads assembly instructions from a `.s` file into memory.",
        },
        [
            {"name": "Data Race (`looping-race-nolock.s`)", "description": "Watch two threads lose updates when interrupted mid-increment.", "args": ["-p", "looping-race-nolock.s", "-t", "2", "-i", "2", "-M", "2000", "-R", "ax", "-c"]},
            {"name": "Simple Race (`simple-race.s`)", "description": "Minimal 3-instruction race condition.", "args": ["-p", "simple-race.s", "-t", "2", "-i", "1", "-M", "2000", "-R", "ax", "-c"]},
            {"name": "Spin Wait (`wait-for-me.s`)", "description": "Thread 0 waits on a shared memory flag set by Thread 1.", "args": ["-p", "wait-for-me.s", "-t", "2", "-i", "3", "-M", "2000", "-R", "ax", "-c"]},
        ],
        extra_files=[
            "threads-intro/simple-race.s",
            "threads-intro/looping-race-nolock.s",
            "threads-intro/loop.s",
            "threads-intro/wait-for-me.s",
        ],
    ),
    _entry(
        "threads_locks_x86",
        "Hardware Spinlocks (Test-and-Set, Ticket, Peterson)",
        "Ch. 28: Locks",
        "concurrency",
        "threads-locks/x86.py",
        "x86_threads",
        "Demonstrates why naive flag locks fail and how atomic `xchg` / `fetchadd` hardware instructions make locks bulletproof.",
        "Like a bathroom key on a hook: `Test-and-Set` guarantees checking and grabbing the key happen in one unbreakable hardware blink.",
        {
            "cpu.do_xchg": "Atomic hardware exchange instruction — prevents race conditions.",
            "cpu.do_fetchadd": "Atomic fetch-and-add used by Ticket Locks for fair FIFO ordering.",
            "proclist.next": "Context-switches CPU state (PC, registers, stack) between threads.",
        },
        [
            {"name": "Broken Flag Lock (`flag.s`)", "description": "Two threads both enter the critical section due to an interrupt!", "args": ["-p", "flag.s", "-t", "2", "-i", "2", "-M", "flag,count", "-R", "ax,bx", "-c"]},
            {"name": "Atomic Test-and-Set (`test-and-set.s`)", "description": "Hardware `xchg` enforces strict mutual exclusion.", "args": ["-p", "test-and-set.s", "-t", "2", "-i", "3", "-M", "mutex,count", "-R", "ax,bx", "-c"]},
            {"name": "Fair Ticket Lock (`ticket.s`)", "description": "Bakery-style turn numbers guarantee zero starvation.", "args": ["-p", "ticket.s", "-t", "2", "-i", "3", "-M", "ticket,turn,count", "-R", "ax,bx", "-c"]},
        ],
        extra_files=[
            "threads-locks/flag.s",
            "threads-locks/test-and-set.s",
            "threads-locks/test-and-test-and-set.s",
            "threads-locks/ticket.s",
            "threads-locks/peterson.s",
            "threads-locks/yield.s",
            "threads-locks/looping-race-withlock-withcallret.s",
        ],
    ),

    # --- STORAGE (HDD, RAID, SSD) ---
    _entry(
        "storage_disk",
        "Hard Disk Drive (Platters, Seek, Rotation & SSTF/SATF)",
        "Ch. 37: Hard Disk Drives",
        "storage",
        "file-disks/disk.py",
        "hdd_disk",
        "Models a spinning magnetic platter and moving read/write arm, timing Seek + Rotation + Transfer across FIFO, SSTF, and SATF.",
        "Like a vinyl record player jumping to a groove (seek), waiting for the song start to spin under the needle (rotate), and playing it (transfer).",
        {
            "Disk.DoSeek": "Moves the mechanical disk arm radially inward/outward to the target track.",
            "Disk.DoRotate": "Waits for the spinning platter sector to pass beneath the head.",
            "Disk.DoXfer": "Streams sector bytes off the platter across the controller bus.",
            "Disk.GetNextIO": "Chooses the next queued request using FIFO, SSTF, or SATF.",
        },
        [
            {"name": "FIFO vs Physical Geometry", "description": "Serve blocks 7,30,8 in strict arrival order.", "args": ["-a", "7,30,8", "-p", "FIFO", "-c"]},
            {"name": "Shortest Seek Time First (SSTF)", "description": "Minimizes arm travel distance across concentric tracks.", "args": ["-a", "7,30,8,22,1", "-p", "SSTF", "-c"]},
            {"name": "Shortest Access Time First (SATF)", "description": "Accounts for both track distance AND platter rotation angle.", "args": ["-a", "7,30,8,22,1", "-p", "SATF", "-c"]},
        ],
        key_sections=[
            {"label": "Disk Geometry & Request Queue", "start": 47, "end": 350, "note": "Builds outer/middle/inner tracks and maps logical blocks to angles."},
            {"label": "Seek / Rotate / Xfer State Machine", "start": 500, "end": 706, "note": "Look at `Animate()` and `GetNextIO()` to see how SSTF and SATF score candidate blocks."},
        ],
    ),
    _entry(
        "storage_disk_precise",
        "Precise Hard Disk Geometry Simulator",
        "Ch. 37: Hard Disk Drives (Precise)",
        "storage",
        "file-disks/disk-precise.py",
        "hdd_disk",
        "Uses high-precision `Decimal` timing to calculate exact angular platter positions, track skew, and zoning.",
        "Same spinning record player, calibrated with an atomic stopwatch to eliminate floating-point drift.",
        {
            "Disk.InitBlockLayout": "Maps logical block numbers onto physical tracks and angles with skew.",
            "Disk.Go": "Runs the seek/rotate/transfer finite state machine.",
        },
        [
            {"name": "Track Skew & Zoning", "description": "Observe track skew alignment across 5 requests.", "args": ["-a", "10,11,12,24,25", "-o", "2", "-p", "SATF", "-c"]},
        ],
    ),
    _entry(
        "storage_raid",
        "RAID Arrays (Levels 0, 1, 4 & 5 Parity)",
        "Ch. 38: RAID",
        "storage",
        "file-raid/raid.py",
        "raid_array",
        "Shows how multiple physical drives combine for speed (RAID-0), mirroring (RAID-1), or XOR parity protection (RAID-4 / RAID-5).",
        "Like splitting a book across 4 folders: RAID-0 reads faster, RAID-1 keeps an exact photocopy, and RAID-5 keeps an XOR puzzle piece so any lost folder can be rebuilt.",
        {
            "raid.bmap0": "Stripes logical blocks round-robin across all disks (RAID-0).",
            "raid.bmap1": "Mirrors every block onto twin disks (RAID-1).",
            "raid.bmap4": "Computes data disk + parity disk for RAID-4 / rotating RAID-5.",
            "raid.doSingleWrite": "Performs read-modify-write or subtractive parity update.",
        },
        [
            {"name": "RAID-0 Striping (4 Disks)", "description": "Spread 8 requests across 4 disks for parallel throughput.", "args": ["-L", "0", "-D", "4", "-n", "8", "-w", "50", "-c"]},
            {"name": "RAID-1 Mirroring", "description": "Every write hits both disks in a mirror pair.", "args": ["-L", "1", "-D", "4", "-n", "8", "-w", "50", "-c"]},
            {"name": "RAID-5 Rotating Parity", "description": "Distributes parity blocks evenly across all 4 drives.", "args": ["-L", "5", "-D", "4", "-n", "10", "-w", "60", "-c"]},
        ],
    ),
    _entry(
        "storage_raid_graphics",
        "Interactive RAID Disk-Head Trace (Py2-Compat)",
        "Ch. 38: RAID Visual Queueing",
        "storage",
        "file-raid/raid-graphics.py",
        "raid_array",
        "Simulates concurrent physical seek and transfer queues across a 4-disk RAID enclosure (ported cleanly via headless compat shim).",
        "Watch 4 independent hard-drive arms race to serve striped and parity requests simultaneously.",
        {
            "Raid.GetNextIOs": "Schedules pending physical reads, writes, and parity updates per disk.",
            "Raid.Animate": "Advances disk seek heads and sector transfers tick by tick.",
        },
        [
            {"name": "RAID-5 Mixed Workload", "description": "6 reads/writes across 4 RAID-5 disks.", "args": ["-m", "5", "-A", "6,-1,0", "-r", "0.5", "-c"]},
            {"name": "RAID-4 Bottleneck on Parity Disk", "description": "See Disk 3 absorb every parity write.", "args": ["-m", "4", "-A", "6,-1,0", "-r", "0.0", "-c"]},
        ],
    ),
    _entry(
        "storage_ssd",
        "Solid-State Drive (FTL, NAND Flash & Garbage Collection)",
        "Ch. 44: Flash-Based SSDs",
        "storage",
        "file-ssd/ssd.py",
        "ssd_ftl",
        "Reveals what happens inside an SSD: you cannot overwrite a flash page in place, so the FTL writes elsewhere and runs Garbage Collection.",
        "Like a notebook written in pen: to update page 5, you cross it out (INVALID), write the new version on a blank page, update the front index (FTL), and later copy valid notes to a clean chapter so you can shred/erase the messy chapter.",
        {
            "ssd.write_logging": "Log-structured FTL write: writes to next ERASED page and updates forward map.",
            "ssd.garbage_collect": "Copies VALID pages from a dirty block, then erases the entire block.",
            "ssd.physical_erase": "Resets all pages in a NAND block back to ERASED (slowest flash op).",
        },
        [
            {"name": "Log-Structured SSD + Garbage Collection", "description": "Watch pages turn INVALID and trigger live GC block erases.", "args": ["-T", "log", "-L", "w0:a,w1:b,w0:c,w2:d,w0:e,w1:f,w3:g,w4:h,w0:i,w5:j", "-p", "4", "-B", "4", "-l", "8", "-J", "-F", "-C", "-S", "-c"]},
            {"name": "Direct vs Log-Structured Comparison", "description": "Random mixed read/write/trim workload with FTL statistics.", "args": ["-T", "log", "-n", "18", "-P", "30/60/10", "-p", "6", "-B", "6", "-J", "-F", "-C", "-S", "-c"]},
        ],
        key_sections=[
            {"label": "FTL Write & Garbage Collector", "start": 160, "end": 340, "note": "Look at `write_logging()` and `garbage_collect()` to see out-of-place writes and valid-page migration."},
        ],
    ),

    # --- FILE SYSTEMS & DATA INTEGRITY ---
    _entry(
        "fs_vsfs",
        "Very Simple File System (Bitmaps, Inodes & Blocks)",
        "Ch. 40: File System Implementation",
        "filesystem",
        "file-implementation/vsfs.py",
        "fs_vsfs",
        "Tracks every `creat()`, `write()`, `link()`, and `unlink()` operation across Inode Bitmap, Data Bitmap, Inode Table, and Data Blocks.",
        "Like an office filing cabinet: a checklist card (bitmap) marks empty folders, an index card (inode) holds file metadata and pointers, and drawers hold the pages.",
        {
            "fs.createFile": "Allocates an inode bit, initializes inode, and links filename into parent directory.",
            "fs.writeFile": "Allocates a free data block in the data bitmap and updates inode pointer.",
            "fs.deleteFile": "Decrements link count and frees inode/data bits when references reach zero.",
        },
        [
            {"name": "8-File Creation & Write Trace", "description": "Watch bitmaps flip 0->1 and inode pointers update.", "args": ["-s", "1", "-n", "8", "-i", "8", "-d", "8", "-p", "-c"]},
        ],
    ),
    _entry(
        "fs_ffs",
        "Fast File System (Cylinder Groups & Locality)",
        "Ch. 41: Locality & Fast File System",
        "filesystem",
        "file-ffs/ffs.py",
        "fs_ffs",
        "Groups disk blocks into Cylinder Groups so files sit right next to their folders, minimizing mechanical disk seeks.",
        "Like placing kitchen tools in the kitchen and garden tools in the shed instead of throwing everything into one giant warehouse.",
        {
            "file_system.mkdir": "Places new directories into under-utilized cylinder groups.",
            "file_system.create_file": "Allocates file inode and data blocks inside the parent directory's group.",
            "file_system.read_input": "Executes file/dir/delete commands from an `in.*` workload file.",
        },
        [
            {"name": "Locality (`in.example1`)", "description": "Files `/a/c,d,e` cluster neatly inside Group 0.", "args": ["-f", "in.example1", "-T", "-B", "-v", "-c"]},
            {"name": "Fragmentation (`in.fragmented`)", "description": "Alternating deletes leave checkerboard holes before a big file arrives.", "args": ["-f", "in.fragmented", "-T", "-B", "-v", "-c"]},
            {"name": "Large-File Exception (`in.largefile`)", "description": "Large files spread across groups so they don't starve one neighborhood.", "args": ["-f", "in.largefile", "-L", "4", "-T", "-B", "-v", "-c"]},
        ],
        extra_files=[
            "file-ffs/in.example1",
            "file-ffs/in.example2",
            "file-ffs/in.fragmented",
            "file-ffs/in.largefile",
            "file-ffs/in.manyfiles",
            "file-ffs/in.medfile",
            "file-ffs/in.empty",
        ],
    ),
    _entry(
        "fs_fsck",
        "Crash Consistency & File System Checker (`fsck`)",
        "Ch. 42: Crash Consistency (FSCK & Journaling)",
        "filesystem",
        "file-journaling/fsck.py",
        "fs_fsck",
        "Injects simulated power-loss disk corruptions (mismatching bitmaps, orphan inodes, bad ref counts) to teach how `fsck` detects damage.",
        "Like auditing a bank after a sudden blackout: checking whether the receipt book (inode) matches the cash drawer (data bitmap).",
        {
            "bitmap.corrupt": "Simulates a power-loss bit flip between bitmap and inode tables.",
            "fs.doCorrupt": "Injects realistic crash inconsistencies across disk structures.",
        },
        [
            {"name": "Power-Loss Corruption Case #1", "description": "Inspect disk state before/after crash corruption.", "args": ["-s", "1", "-n", "12", "-p", "-c"]},
            {"name": "Clean File System Baseline", "description": "Run without corruption to inspect healthy invariants.", "args": ["-s", "1", "-n", "10", "-D", "-p", "-c"]},
        ],
    ),
    _entry(
        "fs_lfs",
        "Log-Structured File System (Append-Only Segments & Imap)",
        "Ch. 43: Log-Structured File Systems",
        "filesystem",
        "file-lfs/lfs.py",
        "fs_lfs",
        "Turns random writes into fast sequential log appends (Data + Inode + Imap chunks), turning old blocks into dead holes cleaned later.",
        "Like writing a diary strictly at the end of the next blank page instead of erasing earlier chapters—using an index bookmark (`Imap`) to find the latest version.",
        {
            "LFS.file_create": "Appends new directory block, inode, and updated imap chunk to the log tail.",
            "LFS.file_write": "Appends new data blocks + new inode copy without overwriting old blocks.",
            "LFS.determine_liveness": "Scans log blocks to separate live data from dead overwritten blocks.",
        },
        [
            {"name": "Sequential Append Log Trace", "description": "Watch Data, Inodes, and Imap chunks append sequentially.", "args": ["-s", "1", "-n", "6", "-o", "-i", "-v", "-c"]},
        ],
    ),
    _entry(
        "fs_checksum",
        "Data Integrity Checksums (XOR, Addition & Fletcher)",
        "Ch. 45: Data Integrity & Protection",
        "filesystem",
        "file-integrity/checksum.py",
        "fs_checksum",
        "Computes Addition, XOR, and Fletcher checksums over data bytes to demonstrate how drives catch silent bit rot.",
        "Like adding a security seal digit on a parcel: even a 1-bit flip during storage changes the seal so the drive catches the corruption.",
        {
            "print_hex": "Formats byte values and checksums in hexadecimal.",
            "print_bin": "Displays exact binary bit patterns so XOR carries are visible.",
        },
        [
            {"name": "Custom Byte Stream [10,20,30,40]", "description": "Compare Add, XOR, and Fletcher checksums side by side.", "args": ["-D", "10,20,30,40", "-c"]},
            {"name": "Swapped Bytes Trap (XOR vs Fletcher)", "description": "See why simple XOR misses byte reordering while Fletcher catches it.", "args": ["-D", "1,2,3,4", "-c"]},
        ],
    ),

    # --- DISTRIBUTED SYSTEMS ---
    _entry(
        "dist_afs",
        "Andrew File System (Client Caching & Callbacks)",
        "Ch. 50: Andrew File System (AFS)",
        "distributed",
        "dist-afs/afs.py",
        "dist_afs",
        "Models multiple clients caching whole files locally from a central server, using Callback Breaks to invalidate stale copies on close.",
        "Like checking out a Google Doc locally: you edit fast on your laptop, push on save (`close`), and the server pings teammates that their copy is outdated (`callback`).",
        {
            "client.getfile": "Checks local cache first; fetches file over network on cache miss.",
            "client.putfile": "Flushes dirty cached file back to server on `close()`, triggering callbacks.",
            "server.put": "Updates master file version and breaks callbacks on other clients.",
            "cache.invalidate": "Marks a client's local cached file stale upon callback.",
        },
        [
            {"name": "2-Client Interleaved Reads & Writes", "description": "See cache hits, network GET/PUTs, and callback invalidations.", "args": ["-C", "2", "-n", "3", "-S", "010101", "-d", "7", "-p", "-c"]},
        ],
    ),
    _entry(
        "dist_nfs",
        "NFS Real-World Trace Replay (`sampleTrace.csv`)",
        "Ch. 49: Sun Network File System (NFS)",
        "distributed",
        "dist-nfs/sampleTrace.csv",
        "dist_nfs",
        "Replays authentic Sun NFS network file system packets (Open, Attr, Read, Write, Lookup) across client hosts and the NFS server.",
        "Like watching live postal receipts between remote offices and a central file vault.",
        {
            "replay_nfs_trace": "Streams real timestamped NFS RPC operations from sampleTrace.csv.",
        },
        [
            {"name": "First 25 NFS Trace Packets", "description": "Replay real Open/Attr/Read RPCs across hosts.", "args": ["--limit", "25"]},
            {"name": "Mixed Read/Write Window (50 Packets)", "description": "Inspect file ID hot spots and host traffic.", "args": ["--limit", "50"]},
        ],
        kind="nfs_trace",
    ),

    # --- C & CONCURRENCY LABS ---
    _entry(
        "c_threads_api",
        "C Threads: Race Conditions & Deadlock Labs (`threads-api`)",
        "Ch. 27: Thread API (C Labs)",
        "c_exercises",
        "threads-api/main-race.c",
        "c_concurrency",
        "Interactive walkthrough & animated trace simulator for C `pthread` races, signal/CV patterns, and AB-BA deadlocks.",
        "Visualizes why locking in opposite order (`Thread 1: A→B`, `Thread 2: B→A`) freezes both threads forever.",
        {
            "worker": "C pthread entry function executing shared variable or lock operations.",
            "Pthread_mutex_lock": "Acquires mutex ownership or blocks until holder unlocks.",
        },
        [
            {"name": "Data Race (`main-race.c`)", "description": "Two threads update shared `balance` without a mutex.", "args": ["--scenario", "main-race"]},
            {"name": "AB-BA Deadlock (`main-deadlock.c`)", "description": "Two threads lock m1/m2 in opposite orders and freeze.", "args": ["--scenario", "main-deadlock"]},
            {"name": "Global Lock Fix (`main-deadlock-global.c`)", "description": "Consistent lock ordering prevents deadlock.", "args": ["--scenario", "main-deadlock-global"]},
            {"name": "Signal with CV (`main-signal-cv.c`)", "description": "Proper condition variable signaling without spinning.", "args": ["--scenario", "main-signal-cv"]},
        ],
        kind="c_lab",
        extra_files=[
            "threads-api/main-race.c",
            "threads-api/main-deadlock.c",
            "threads-api/main-deadlock-global.c",
            "threads-api/main-signal.c",
            "threads-api/main-signal-cv.c",
        ],
    ),
    _entry(
        "c_threads_cv",
        "Producer / Consumer & Condition Variables (`threads-cv`)",
        "Ch. 30: Condition Variables (C Labs)",
        "c_exercises",
        "threads-cv/main-two-cvs-while.c",
        "c_concurrency",
        "Animates bounded-buffer Producer/Consumer queues, showing why `while` + two condition variables (`empty`, `fill`) are required.",
        "Like a kitchen pass-through counter with 2 slots: chefs wait on `empty` when full, servers wait on `fill` when empty.",
        {
            "producer": "Produces items into the bounded ring buffer when space is available.",
            "consumer": "Consumes items from the bounded ring buffer when items exist.",
        },
        [
            {"name": "Two CVs + While Loop (Correct)", "description": "Safe multi-producer, multi-consumer buffer.", "args": ["--scenario", "two-cvs-while"]},
            {"name": "Broken Single CV + If (`main-two-cvs-if.c`)", "description": "Shows Mesa-semantics race where a woken thread steals an empty slot!", "args": ["--scenario", "two-cvs-if"]},
        ],
        kind="c_lab",
        extra_files=[
            "threads-cv/main-two-cvs-while.c",
            "threads-cv/main-two-cvs-if.c",
            "threads-cv/main-one-cv-while.c",
            "threads-cv/main-two-cvs-while-extra-unlock.c",
        ],
    ),
    _entry(
        "c_threads_sema",
        "Semaphores, Barriers & Reader-Writer Locks (`threads-sema`)",
        "Ch. 31: Semaphores (C Labs)",
        "c_exercises",
        "threads-sema/barrier.c",
        "c_concurrency",
        "Visualizes semaphore counters (`sem_wait` / `sem_post`), thread barriers, rendezvous, and starvation-free reader-writer locks.",
        "Like a turnstile with N tokens: threads decrement a counter to pass and wait when tokens hit zero.",
        {
            "barrier": "Synchronizes all N threads so none proceed until all reach the checkpoint.",
            "sem_wait": "Decrements semaphore counter or sleeps if counter <= 0.",
            "sem_post": "Increments semaphore counter and wakes a waiting thread.",
        },
        [
            {"name": "Reusable Barrier (`barrier.c`)", "description": "3 threads synchronize at Phase 1 before crossing together.", "args": ["--scenario", "barrier"]},
            {"name": "Rendezvous (`rendezvous.c`)", "description": "Two threads wait for each other midway.", "args": ["--scenario", "rendezvous"]},
            {"name": "Reader-Writer No-Starve (`reader-writer-nostarve.c`)", "description": "Fair turnstile prevents writers from starving.", "args": ["--scenario", "reader-writer-nostarve"]},
        ],
        kind="c_lab",
        extra_files=[
            "threads-sema/barrier.c",
            "threads-sema/rendezvous.c",
            "threads-sema/fork-join.c",
            "threads-sema/reader-writer.c",
            "threads-sema/reader-writer-nostarve.c",
            "threads-sema/mutex-nostarve.c",
        ],
    ),
    _entry(
        "c_threads_bugs",
        "Concurrency Bugs & Lock-Ordering Vector Add (`threads-bugs`)",
        "Ch. 32: Common Concurrency Problems",
        "c_exercises",
        "threads-bugs/vector-deadlock.c",
        "c_concurrency",
        "Compares broken vector addition (`vector-deadlock.c`, `vector-nolock.c`) against hold-and-wait avoidance and global lock ordering.",
        "Shows why adding Vector A into B while another thread adds B into A requires strict address ordering.",
        {
            "vector_add": "Locks two vector structs to add elements safely.",
        },
        [
            {"name": "Vector Deadlock (`vector-deadlock.c`)", "description": "Opposite argument order deadlocks two threads.", "args": ["--scenario", "vector-deadlock"]},
            {"name": "Global Address Ordering (`vector-global-order.c`)", "description": "Always lock lower memory address first to prevent cycles.", "args": ["--scenario", "vector-global-order"]},
        ],
        kind="c_lab",
        extra_files=[
            "threads-bugs/vector-deadlock.c",
            "threads-bugs/vector-global-order.c",
            "threads-bugs/vector-try-wait.c",
            "threads-bugs/vector-avoid-hold-and-wait.c",
            "threads-bugs/vector-nolock.c",
        ],
    ),
    _entry(
        "c_vm_beyondphys",
        "Memory Bandwidth & Swap Thrashing (`vm-beyondphys`)",
        "Ch. 21: Beyond Physical Memory — Mechanisms",
        "c_exercises",
        "vm-beyondphys/mem.c",
        "vm_policy",
        "Simulates allocating a huge array larger than physical RAM and watching page faults spike when streaming past RAM capacity.",
        "Like reading a 500-page encyclopedia on a tiny desk that fits 100 pages: every loop past page 100 forces constant swapping with the shelf.",
        {
            "main": "Allocates MB-sized buffer and loops sequentially, measuring bandwidth.",
        },
        [
            {"name": "Fits in RAM (Fast Hit Loop)", "description": "Working set fits inside physical frames.", "args": ["--scenario", "mem-fit"]},
            {"name": "Exceeds RAM (Swap Thrashing)", "description": "Working set spills to swap disk on every pass.", "args": ["--scenario", "mem-thrash"]},
        ],
        kind="c_lab",
        extra_files=["vm-beyondphys/mem.c", "vm-beyondphys/Makefile"],
    ),
]


_SCRIPT_INDEX: dict[str, dict[str, Any]] = {entry["id"]: entry for entry in SCRIPTS}


def _synthesize_sections(entry: dict[str, Any], struct: dict[str, Any]) -> list[dict[str, Any]]:
    """Build clickable code section bookmarks from explicit overrides or AST structure."""
    if entry.get("custom_sections"):
        return list(entry["custom_sections"])
    sections: list[dict[str, Any]] = []
    for cls in struct.get("classes", [])[:3]:
        sections.append(
            {
                "label": f"class {cls['name']}",
                "start": cls["line"],
                "end": cls["end_line"],
                "note": f"Defines the `{cls['name']}` subsystem ({len(cls.get('methods', []))} methods).",
            }
        )
    parse_line = int(struct.get("parse_line", 1))
    line_count = int(struct.get("line_count", 1))
    if parse_line > 1 and line_count > parse_line:
        sections.append(
            {
                "label": "Main Simulation Loop",
                "start": parse_line,
                "end": line_count,
                "note": "Parses parameters and runs the core simulation workload.",
            }
        )
    if not sections:
        sections.append(
            {
                "label": "Full Source",
                "start": 1,
                "end": max(1, line_count),
                "note": entry["plain_english_summary"],
            }
        )
    return sections


def _enrich_entry(entry: dict[str, Any]) -> dict[str, Any]:
    """Attach dynamically extracted CLI options, AST structure, primer, and inline annotations."""
    enriched = dict(entry)
    full_path = REPO_ROOT / entry["path"]
    enriched["exists"] = full_path.exists()

    if entry["kind"] == "python":
        enriched["options"] = extract_script_options(full_path, entry["path"])
        struct = inspect_script_structure(full_path, entry["path"])
        enriched["structure"] = struct
    elif entry["kind"] == "nfs_trace":
        enriched["options"] = [
            {
                "short": "--limit",
                "long": "--limit",
                "flag": "--limit",
                "dest": "limit",
                "type": "int",
                "action": "store",
                "default": 25,
                "help": "Number of NFS trace packets to replay",
            }
        ]
        struct = {"line_count": 1000, "classes": [], "functions": [{"name": "replay_nfs_trace", "line": 1, "end_line": 1, "args": []}], "parse_line": 1, "has_main_guard": False}
        enriched["structure"] = struct
    else:
        enriched["options"] = [
            {
                "short": "--scenario",
                "long": "--scenario",
                "flag": "--scenario",
                "dest": "scenario",
                "type": "string",
                "action": "store",
                "default": entry["presets"][0]["args"][1] if entry["presets"] else "",
                "help": "C lab scenario to simulate and animate",
            }
        ]
        line_count = len(full_path.read_text(encoding="utf-8", errors="replace").splitlines()) if full_path.exists() else 0
        struct = {"line_count": line_count, "classes": [], "functions": [], "parse_line": 1, "has_main_guard": False}
        enriched["structure"] = struct

    domain_primer = _PERIPHERAL_PRIMERS.get(entry["peripheral"], {})
    primer = {
        "purpose": entry["plain_english_summary"],
        "teaches": domain_primer.get("teaches", entry["chapter"]),
        "what_to_watch": domain_primer.get("what_to_watch", entry["real_world_analogy"]),
        "key_sections": _synthesize_sections(entry, struct),
    }
    enriched["primer"] = primer
    enriched["annotations"] = build_code_annotations(
        struct,
        entry.get("function_glossary", {}),
        primer,
        script_path=full_path,
    )

    extra_resolved: list[dict[str, str]] = []
    for rel in entry.get("extra_files", []):
        p = REPO_ROOT / rel
        if p.exists():
            extra_resolved.append({"path": rel, "name": Path(rel).name})
    enriched["resolved_extra_files"] = extra_resolved
    return enriched


def get_all_catalog_entries() -> list[dict[str, Any]]:
    """Return enriched metadata for every registered OSTEP simulator."""
    return [_enrich_entry(e) for e in SCRIPTS]


def get_catalog_entry(sim_id: str) -> dict[str, Any] | None:
    """Lookup and enrich a single catalog entry by ID."""
    entry = _SCRIPT_INDEX.get(sim_id)
    if entry is None:
        return None
    return _enrich_entry(entry)
