# `app_blender_sdk` — Windows C-ABI DLL SDK & Blender Python Bridge Walkthrough

## What This App Does
`app_blender_sdk` compiles Blood code into a native Windows dynamic library (`blood_blender_sdk.dll`) plus a generated C11 header (`include\blood_blender_sdk.h`), and pairs it with `blender_bridge.py` so Blender (via `bpy` + `ctypes`) or standalone Python 3 can call Blood's fast native mesh bounds and vector math directly.

## Dependencies, FFI & Capabilities (`package.blood`)
- **Dependency**: `abi` (`.Blood`)
- **FFI Allowlist**: `ffi: Ffi { symbols: ["blood_sdk_version", "blood_scale_vec3", "blood_analyze_mesh_bounds"] }`
- **Package `caps`**: `[.Stdio, .Fs]`

## Key Concepts to Read in `src\main.blood` & `blender_bridge.py`
1. `@repr(C) @derive(abi.C, Copy)` guarantees C-compatible struct layout and `_Static_assert` size/alignment checks for `Vec3` (24 bytes) and `MeshMetrics` (72 bytes).
2. Core logic lives in plain Blood helpers (`sdk_version`, `scale_vec3`, `analyze_mesh_bounds`) so both Blood tests/`main()` and thin `@export(...)` C-ABI wrappers share the same implementation.
3. `blender_bridge.py` loads `blood_blender_sdk.dll` via `ctypes.CDLL`, registers the foreign thread with `blood_thread_enter()` / `blood_thread_leave()`, and passes Blender mesh vertex arrays (`ptr, size_t`) directly to Blood.

## How to Check, Test, Build, and Run (`cmd.exe`)

1. Check, test, and build both the DLL (+ C header) and standalone demo EXE:

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_blender_sdk
blood check
blood test
blood build app_blender_sdk --emit cdylib --emit-header include/blood_blender_sdk.h -o blood_blender_sdk.dll
blood build src/main.blood -o app_blender_sdk_demo.exe
app_blender_sdk_demo.exe
```

2. Call the Blood DLL from standalone Python 3:

```bat
python blender_bridge.py
```

3. Call the Blood DLL directly inside Blender (reads active `bpy` mesh vertices):

```bat
blender --background --python blender_bridge.py
```
