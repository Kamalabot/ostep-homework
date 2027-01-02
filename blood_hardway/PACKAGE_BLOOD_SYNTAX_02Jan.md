# Understanding `package.blood` Syntax (Blood v0.0.30)

Unlike Rust (`Cargo.toml`) or Node (`package.json`), Blood does not use TOML or JSON for its package manifest. A `package.blood` file uses **Blood's own struct-literal syntax** (`Package { ... }`) to declare package identity, entry points, **host capability ceilings**, dependencies, transitive permission grants, and C FFI linkage.

---

## 1. Anatomy of `Package { ... }`

A full manifest looks like this:

```blood
Package {
    name: "app_http_client"
    entry: "app_http_client.main"
    caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
    deps: [
        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] },
        Dep { name: "tls", source: .Blood, caps: [.Fs] }
    ]
    test_deps: [
        Dep { name: "verify", source: .Blood }
    ]
    grants: [
        Grant { via: ["http", "schedule"], source: .Blood, caps: [.Clock] }
        Grant { via: ["http", "tls.io"], source: .Blood, caps: [.Fs, .Net] }
    ]
}
```

Notice that commas between fields/list items are optional when separated by newlines (just like in Blood struct literals).

---

## 2. Field-by-Field Breakdown

### `name` *(Required)*
```blood
name: "app_db_sqlite"
```
- Identifies the package (used as the root namespace prefix and in Windows PE `VERSIONINFO`).
- Rules: up to 128 ASCII letters, digits, `_`, `-`, `.`; each dot-separated segment must start with a letter or `_` (not `_` alone or a Windows device name). Fetched packages use `[a-z][a-z0-9_]*`.

### `entry`
```blood
entry: "app_db_sqlite.main"
```
- Sets the default program entry namespace for `blood run` (e.g. `pub fn main()` inside `namespace app_db_sqlite.main`).
- A package can still have other `pub fn main()` functions, runnable explicitly via `blood run <namespace>`.

### `caps` (Capability Ceiling)
```blood
caps: [.Clock, .Fs, .Random, .Stdio]
```
Blood enforces **least-privilege authority** at compile time. `caps` defines the **maximum host capabilities** this package is allowed to `provide` (e.g. `provide { std.sys.Host }`), require on `main`, or pass down to its dependencies.

Available capability tokens:
- `.Fs` — Filesystem (`std.sys.Fs`)
- `.Net` — Networking sockets (`std.sys.Net`)
- `.Process` — Subprocess spawning (`std.sys.Process`)
- `.Env` — Environment variables and CLI args (`std.sys.Env`, `std.os.args()`)
- `.Stdio` — Standard input/output/error (`std.sys.Stdio`)
- `.Tty` — Terminal / TTY control
- `.Clock` — Wall/monotonic system clock (`std.sys.Clock`; note `std.perf.now_ns()` needs no `.Clock`)
- `.Random` — OS entropy / RNG (`std.sys.Random`)
- `.Db` — Database capability marker
- `.Scheduler` — Task/thread pool scheduler (`std.tasks.PoolTasks`)
- `[]` — **Pure package** (zero host access)

**Important defaults:**
- If `caps` is **omitted** in a local package, all host capabilities are allowed.
- If `caps` is **omitted** in a fetched external package, **none** (`[]`) are allowed unless explicitly granted by the consumer.
- Tests also have a separate `test_caps` field if tests need extra authority beyond normal builds.

---

## 3. Dependencies: `deps` and `test_deps`

Each entry is a `Dep { ... }` struct:

```blood
deps: [
    Dep { name: "bsqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }
]
```

- **`name`**: Package name (also the namespace you reference in code, e.g., `bsqlite.Database.open(...)` — Blood has no `import` keyword).
- **`source`**: Where the dependency comes from:
  - `.Blood` — Official first-party Blood library fetched at your compiler's `vX.Y.Z` tag.
  - `.Path { path: "../shared" }` — Local workspace member relative to this `package.blood` (omitting `source` looks up a member by name in `workspace.blood`).
  - `.Git { url: "...", tag: "..." }` (or `branch`, `rev`, plus optional `path` for a subfolder) — Git repository.
- **`caps`**: Explicit capability subset granted to this direct dependency. It cannot exceed your own package's `caps` ceiling (and is further narrowed by what the dependency itself declares).
- **`allow_ffi: true`**: Required when an external dependency uses C FFI (`extern service` / native libraries).
- **`allow_callbacks: ["cb_name"]`**: Explicitly allowlists FFI callback symbols.
- **`test_deps`**: Dependencies available only during `blood test` (a package name cannot appear in both `deps` and `test_deps`).

---

## 4. Transitive Permissions: `grants`

```blood
grants: [
    Grant { via: ["http", "schedule"], source: .Blood, caps: [.Clock] }
    Grant { via: ["http", "tls.io"], source: .Blood, caps: [.Fs, .Net] }
]
```

In Blood, **permissions do not silently cascade** through third-party or transitive dependencies:
- A direct dependency (`http`) gets its capabilities on its `Dep { ... }` entry.
- A **transitive** dependency (such as `tls.io` or `schedule`, which `http` depends on) receives **zero** capabilities unless the root application explicitly authorizes it with a `Grant`.
- **`via`**: The dependency path from one of your direct `deps` (`"http"`) to the target transitive package (`"tls.io"`).
- **`source`**: Must specify `.Blood` or `.Git { url, path? }`.
- **`caps` / `allow_ffi` / `allow_callbacks`**: Exact capabilities/FFI permissions granted to that target (must still fit within your own `caps` ceiling).
- **Rule**: Direct dependencies cannot have a `Grant`—their authority stays on their `Dep` entry. (If you add `tls` to `deps` directly, you remove any `Grant` ending in `"tls"`.)

---

## 5. C Interop & Native Linking: `ffi`

When a package itself declares `extern service`, `@export`, `@c_fn`, or uses `std.os.Libc`, it must declare an `ffi:` block:

```blood
ffi: Ffi {
    symbols: ["my_c_fn", "blender_*"]
    windows: Link {
        libs: ["user32"]
        ld_flags: ["-Wl,/DELAYLOAD:helper.dll"]
    }
}
```

- **`symbols`**: Explicit allowlist of C symbols (`"exact_name"` or trailing wildcard `"prefix_*"`; `std.os.Libc` alone uses `Ffi {}`).
- **`common` / `macos` / `linux` / `windows`**: Platform-specific `Link { c_sources, include_dirs, c_flags, libs, lib_dirs, frameworks, ld_flags }` blocks.
- **`archives`**: Prebuilt native archives (`Archive { target, url, sha256 }`) verified by SHA-256 and cached under `v1/pkgs/native/<sha256>/`.

---

## 6. Other Optional Manifest Fields

- **`version`**: SemVer string (e.g., `"0.1.0"`), also embedded into Windows PE `VERSIONINFO`.
- **`windows`**: Windows executable metadata (`Windows { icon, product, description, company, copyright }`) without needing `rc.exe`.
- **`toolchain`**: Pins the compiler version (e.g., `"0.0.30"`).
- **`batches`**: Custom compilation batch rules (`Batch { name, marks, include, exclude }`) for separating test/leaf files.
- **`src` / `trust` / `unloaded`**: Source root override, trust configuration, or marking a package unloaded.

Companion files in a package/workspace:
- **`package.lock`**: Lockfile generated by `blood pkg add` / `blood pkg lock` pinning exact dependency revisions/hashes.
- **`workspace.blood`**: Groups multiple packages together (`Workspace { members: ["app", "pkg/*"] }`).

---

## 7. Real Examples in This Workspace

1. **Minimal `std`-only app** ([app1/package.blood](file:///d:/gitFolders/ostep-homework/blood_hardway/app1/package.blood)):
   ```blood
   Package {
       name: "app1"
       entry: "app1.main"
       caps: [.Stdio]
       deps: []
   }
   ```
   Only `.Stdio` is permitted; any attempt to read files (`std.sys.Fs`) or open sockets (`std.sys.Net`) is rejected at compile time by `blood check`.

2. **Database app** ([app_db_sqlite/package.blood](file:///d:/gitFolders/ostep-homework/blood_hardway/app_db_sqlite/package.blood)):
   ```blood
   Package {
       name: "app_db_sqlite"
       entry: "app_db_sqlite.main"
       caps: [.Clock, .Fs, .Random, .Stdio]
       deps: [Dep { name: "bsqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }]
   }
   ```
   The package ceiling includes `.Clock, .Fs, .Random, .Stdio`, and it delegates those exact four capabilities to `bsqlite`.

3. **HTTP app with transitive grants** ([app_http_client/package.blood](file:///d:/gitFolders/ostep-homework/blood_hardway/app_http_client/package.blood)):
   ```blood
   Package {
       name: "app_http_client"
       entry: "app_http_client.main"
       caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
       deps: [Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }, Dep { name: "tls", source: .Blood, caps: [.Fs] }]
       grants: [
           Grant { via: ["http", "schedule"], source: .Blood, caps: [.Clock] }
           Grant { via: ["http", "tls.io"], source: .Blood, caps: [.Fs, .Net] }
       ]
   }
   ```
   Notice how `http` and `tls` are direct `deps`, while `http`'s transitive dependencies (`schedule` and `tls.io`) receive `.Clock` and `[.Fs, .Net]` explicitly through `grants`.
