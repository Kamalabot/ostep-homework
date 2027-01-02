# `app_win_process_sdk` — Windows Process Launcher, File Walker & JSON SDK Walkthrough

## What This App Does
`app_win_process_sdk` shows how Blood integrates with external Windows programs and tools (such as `cmd.exe`, Python, or `blender.exe`). It scans directory entries using `std.sys.Fs.list`, filters build artifacts (`*.exe`, `*.dll`, `target/`) with `walk.Glob`, spawns external Windows processes via `std.sys.Process.run`, and emits a `@derive(std.Json)` report.

## Dependencies & Capabilities (`package.blood`)
- **Dependency**: `walk` (`.Blood`, `caps: [.Env, .Fs]`, `allow_ffi: true`)
- **Package `caps`**: `[.Stdio, .Fs, .Env, .Process]`

## Key Concepts to Read in `src\main.blood`
1. `classify_workspace_paths` uses `walk.Glob.parse` and `walk.excluded` to separate `.blood` / `.py` sources from compiled `.exe` / `.dll` binaries.
2. `run_program(prog, args)` constructs a `std.sys.Command` (`std.sys.command(prog)` + `std.sys.arg(mut cmd, a)`) and captures stdout safely, handling missing executables with `try / catch`.
3. `std.json.encode(report)` serializes `WorkspaceReport` for downstream automation or CLI pipelines.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_win_process_sdk
blood check
blood test
blood build src/main.blood -o app_win_process_sdk.exe
app_win_process_sdk.exe
```
