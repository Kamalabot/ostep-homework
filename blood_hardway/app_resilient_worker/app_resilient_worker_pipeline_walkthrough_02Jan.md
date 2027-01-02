# `app_resilient_worker` — Concurrent Tasks, Schedule, Ratelimit & Cache Walkthrough

## What This App Does
`app_resilient_worker` integrates four systems primitives into one concurrent pipeline: exponential retry backoff (`schedule`), token-bucket rate limiting (`ratelimit`), TTL in-memory caching (`cache`), and structured multi-threaded concurrency (`scope`, `fork`, `std.tasks.PoolTasks`, `std.sync.Channel`).

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `schedule` (`caps: [.Clock]`), `ratelimit`, `cache`
- **Package `caps`**: `[.Stdio, .Clock, .Scheduler, .Random]`

## Key Concepts to Read in `src\main.blood`
1. `compute_backoff_ms` builds a capped exponential backoff schedule (`schedule.exponential(...)`) and steps `schedule.Driver` deterministically.
2. `run_pipeline` enforces a burst-3 rate limit (`ratelimit.AtomicLimiter`), stores entries in a TTL `cache.Cache`, and spawns two `fork` workers inside `scope { ... }` that read from the cache and push results into a `std.sync.Channel<u64>`.
3. `main()` wires `std.tasks.PoolTasks` for OS thread-pool execution, while `test` swaps in `std.tasks.Tasks.Deterministic` for reproducible testing.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_resilient_worker
blood check
blood test
blood build src/main.blood -o app_resilient_worker.exe
app_resilient_worker.exe
```
