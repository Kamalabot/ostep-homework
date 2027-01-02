# Ten Blood `0.0.30` System Apps Overview

All 10 standalone Blood applications live under `d:\gitFolders\ostep-homework\blood_hardway\`. Each app has its own `package.blood`, `package.lock`, `src\main.blood`, compiled binary, and dedicated walkthrough file, and has been verified with `blood check`, `blood test`, `blood build`, and execution.

## How Namespaces Work in These Apps (`blood 0.0.30`)

1. **Entry Mapping (`package.blood` ↔ `src\main.blood`)**:
   - Each `package.blood` declares `entry: "<app_name>.main"`, and its `src\main.blood` opens with `namespace <app_name>.main` (for example, `entry: "app_db_sqlite.main"` matches `namespace app_db_sqlite.main`).
   - `blood build src/main.blood -o <app_name>.exe` compiles `<app_name>.main.main` as the executable entry point.
2. **No `import` Keyword**:
   - Blood `0.0.30` has no `import` statement. External packages are declared in `package.blood` (`deps: [...]`) and called by their **full namespace path** at each call site (e.g., `bsqlite.Database.open_rw(...)`, `kv.KvDb.open(...)`, `http.Client.get(...)`, `abi.C.c_decl(...)`, `mermaid.render_svg(...)`, `std.sys.Stdio.write_out(...)`).
3. **Package-Wide File Loading**:
   - `blood` loads every `.blood` file inside a package folder automatically under its declared `namespace`, so only valid, buildable `.blood` files should live inside an app's directory.

---

## 1. Databases

### 1. `app_db_sqlite` — SQLite 3 Embedded Database
- **Packages & Capabilities**: `bsqlite` | `caps: [.Clock, .Fs, .Random, .Stdio]`
- **What It Does**: Opens/creates `inventory.db` via `bsqlite.Database.open_rw`, creates tables, runs atomic `db.transaction(...)` parameterized inserts (`exec_params`), queries rows via `RowSet` / `OwnedVal`, and tests in memory with `provide { std.sys.MemFs }`.
- **Files**: `app_db_sqlite\src\main.blood`, `app_db_sqlite\package.blood`, `app_db_sqlite\app_db_sqlite_database_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_db_sqlite.exe` created `inventory.db` and printed 3 sorted rows.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_db_sqlite
  app_db_sqlite.exe
  ```

### 2. `app_kv_store` — Embedded LSM Key-Value Store & `.env` Config
- **Packages & Capabilities**: `kv`, `config` | `caps: [.Fs, .Env, .Stdio, .Clock]`
- **What It Does**: Parses `.env` settings via `config.parse_dotenv_config` / `config.dotenv.parse`, opens an LSM-tree KV database (`kv.KvDb.open`), executes `WriteBatch` writes, updates/deletes keys, flushes, and scans key prefixes (`db.scan`), plus an in-memory `MemFs` test.
- **Files**: `app_kv_store\src\main.blood`, `app_kv_store\package.blood`, `app_kv_store\app_kv_store_embedded_kv_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_kv_store.exe` scanned 2 live keys under `studio:`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_kv_store
  app_kv_store.exe
  ```

---

## 2. External HTTP API & Servers (Backend + Web & Desktop Frontends)

### 3. `app_http_client` — External HTTP/TLS API Client
- **Packages & Capabilities**: `http`, `tls`, `schedule` (with `Grant` for `["http", "tls.io"]`) | `caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`
- **What It Does**: Stacks `http.Client` middleware layers (`BaseUrl`, `DefaultHeader`, `Retry` via `schedule.recurs`) on top of `http.Client.Stub` (default offline mode) or live `http.ClientFetch` + `tls.Unaudited` + `http.DnsLookup` + `std.tasks.PoolTasks` (when passed a live URL argument), decoding JSON via `@derive(std.Json)`.
- **Files**: `app_http_client\src\main.blood`, `app_http_client\package.blood`, `app_http_client\app_http_client_api_client_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_http_client.exe` decoded `name=blood, status=ok`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_http_client
  app_http_client.exe
  ```
  Or against a live server (e.g., `app_backend_api.exe --serve`):
  ```bat
  app_http_client.exe http://127.0.0.1:8081/health
  ```

### 4. `app_backend_api` — REST JSON Backend Server
- **Packages & Capabilities**: `http` (with `Grant`s for `schedule`, `tls`, `tls.io`) | `caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`
- **What It Does**: Implements `layer BackendApi: http.App` with `RouterBuilder` routes (`GET /health`, `GET /api/assets`, `GET /api/assets/{id}`, `POST /api/assets`), `@derive(std.Json)` payloads, zero-socket `http.call(...)` self-demo by default, and live TCP serving on port `8081` with `--serve`.
- **Files**: `app_backend_api\src\main.blood`, `app_backend_api\package.blood`, `app_backend_api\app_backend_api_rest_server_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_backend_api.exe` returned HTTP `200`/`201` across all 4 routes.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_backend_api
  app_backend_api.exe
  ```
  Live TCP server (`http://127.0.0.1:8081`):
  ```bat
  app_backend_api.exe --serve
  ```

### 5. `app_frontend_web` — Web Frontend HTML + JSON Server
- **Packages & Capabilities**: `http`, `html` (with `Grant`s for `schedule`, `tls`, `tls.io`) | `caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`
- **What It Does**: Serves an HTML5/CSS/JS interactive dashboard at `GET /` using `html.escape_text` + `html.Html.raw_trusted` alongside a JSON endpoint at `GET /api/metrics`. Supports zero-socket `http.call` self-demo and live `--serve` on port `8082`.
- **Files**: `app_frontend_web\src\main.blood`, `app_frontend_web\package.blood`, `app_frontend_web\app_frontend_web_html_server_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_frontend_web.exe` served 805 bytes of HTML and `/api/metrics`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_frontend_web
  app_frontend_web.exe
  ```
  Live web server (`http://127.0.0.1:8082`):
  ```bat
  app_frontend_web.exe --serve
  ```

### 6. `app_frontend_desktop` — Native Windows Desktop GUI (`pkg/ui`)
- **Packages & Capabilities**: `ui` (`allow_ffi: true`, `allow_callbacks: ["blood_ui_live_relayout_cb"]`), `ui.app` (`allow_ffi: true`) | `caps: [.Stdio, .Env, .Clock, .Fs]`
- **What It Does**: Renders a native Windows GUI control panel (`ui.app.run`) with `v.label`, `ui.kit.switch`, and `ui.kit.button` driven by an Elm-style `draw` / `on` state machine (`StudioState` + `Msg`), plus a `--headless` console state check.
- **Files**: `app_frontend_desktop\src\main.blood`, `app_frontend_desktop\package.blood`, `app_frontend_desktop\app_frontend_desktop_gui_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_frontend_desktop.exe --headless` printed `live_render=false, frame_count=2`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_frontend_desktop
  app_frontend_desktop.exe
  ```

---

## 3. Windows Program SDKs & Bridges (Blender + Process/CLI)

### 7. `app_blender_sdk` — Windows C-ABI DLL SDK & Blender Python Bridge
- **Packages, FFI & Capabilities**: `abi` | `ffi: Ffi { symbols: ["blood_sdk_version", "blood_scale_vec3", "blood_analyze_mesh_bounds"] }` | `caps: [.Stdio, .Fs]`
- **What It Does**: Compiles Blood `@repr(C) @derive(abi.C, Copy)` structs (`Vec3`, `MeshMetrics`) and `@export(...)` functions into a native Windows DLL (`blood_blender_sdk.dll`) + C11 header (`include\blood_blender_sdk.h`), paired with `blender_bridge.py` (`ctypes`) for Blender (`bpy`) or standalone Python 3.
- **Files**: `app_blender_sdk\src\main.blood`, `app_blender_sdk\package.blood`, `app_blender_sdk\include\blood_blender_sdk.h`, `app_blender_sdk\blender_bridge.py`, `app_blender_sdk\app_blender_sdk_cdylib_bridge_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), built `blood_blender_sdk.dll` + `app_blender_sdk_demo.exe`, and ran `python blender_bridge.py` calling the DLL via `ctypes`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_blender_sdk
  app_blender_sdk_demo.exe
  python blender_bridge.py
  ```
  Inside Blender:
  ```bat
  blender --background --python blender_bridge.py
  ```

### 8. `app_win_process_sdk` — Windows Process Launcher, File Walker & JSON SDK
- **Packages & Capabilities**: `walk` (`allow_ffi: true`, `caps: [.Env, .Fs]`) | `caps: [.Stdio, .Fs, .Env, .Process]`
- **What It Does**: Lists directory entries (`std.sys.Fs.list`), classifies/excludes files via `walk.Glob.parse` + `walk.excluded`, spawns external Windows programs (`cmd.exe /c ver`, `python --version`) via `std.sys.Process.run`, and emits a `@derive(std.Json)` report.
- **Files**: `app_win_process_sdk\src\main.blood`, `app_win_process_sdk\package.blood`, `app_win_process_sdk\app_win_process_sdk_cli_driver_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_win_process_sdk.exe` captured `cmd.exe /c ver` and `Python 3.14.4` into JSON.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_win_process_sdk
  app_win_process_sdk.exe
  ```

---

## 4. Concurrency & Multi-System Integrations

### 9. `app_resilient_worker` — Concurrent Tasks, Schedule, Ratelimit & Cache
- **Packages & Capabilities**: `schedule` (`caps: [.Clock]`), `ratelimit`, `cache` | `caps: [.Stdio, .Clock, .Scheduler, .Random]`
- **What It Does**: Combines capped exponential backoff (`schedule.exponential` + `schedule.Driver`), token-bucket rate limiting (`ratelimit.AtomicLimiter`), TTL caching (`cache.Cache`), and structured concurrency (`scope`, `fork`, `std.tasks.PoolTasks`, `std.sync.Channel<u64>`), plus deterministic VM testing (`std.tasks.Tasks.Deterministic`).
- **Files**: `app_resilient_worker\src\main.blood`, `app_resilient_worker\package.blood`, `app_resilient_worker\app_resilient_worker_pipeline_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_resilient_worker.exe` output backoff `[10, 20, 40, 80]`, `accepted=3, throttled=2`, and `total=350`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_resilient_worker
  app_resilient_worker.exe
  ```

### 10. `app_telemetry_integration` — Logs, Metrics, OTel, Config, CSV & Mermaid
- **Packages & Capabilities**: `config`, `log`, `metrics`, `otel`, `csv`, `mermaid` | `caps: [.Stdio, .Fs, .Env, .Clock, .Random]`
- **What It Does**: Parses `.env` settings (`config`), fans structured logs to JSONL stderr + `log.Ring.Buffer` (`std.Log` + `log`), records Prometheus counters (`metrics.Registry`), constructs `otel.Resource` + attributes, counts CSV rows (`csv.count_rows`), and renders a Mermaid flowchart to both terminal Unicode text and `architecture.svg`.
- **Files**: `app_telemetry_integration\src\main.blood`, `app_telemetry_integration\package.blood`, `app_telemetry_integration\architecture.svg`, `app_telemetry_integration\app_telemetry_integration_observability_walkthrough_02Jan.md`
- **Verified**: `blood check`, `blood test` (`1 passed, 0 failed`), `blood build`, and `app_telemetry_integration.exe` emitted JSONL logs, `Counter + CSV rows = 9`, terminal Mermaid art, and `architecture.svg`.
- **Run (`cmd.exe`)**:
  ```bat
  cd /d d:\gitFolders\ostep-homework\blood_hardway\app_telemetry_integration
  app_telemetry_integration.exe
  ```
