# `app_backend_api` — Backend REST JSON Server Walkthrough

## What This App Does
`app_backend_api` implements a RESTful JSON backend server using `http.App` and `http.RouterBuilder`. It handles `GET /health`, `GET /api/assets`, `GET /api/assets/{id}`, and `POST /api/assets` with typed `@derive(std.Json)` request/response serialization.

## Dependencies & Capabilities (`package.blood`)
- **Dependency**: `http` (`.Blood`) + transitive `Grant`s for `schedule`, `tls`, `tls.io`
- **Package `caps`**: `[.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`

## Key Concepts to Read in `src\main.blood`
1. `layer BackendApi: http.App` defines `routes` (binding HTTP methods, path templates, and numeric route IDs) and `handle` (dispatching on `req.route_id()`, parsing `{id}` via `req.param(0u64)`, and decoding JSON bodies via `req.json<CreateAssetReq>()`).
2. Running with no arguments executes `run_self_demo()` via `http.call(...)` (zero-socket loopback dispatch) so you can inspect all 4 endpoint responses immediately.
3. Passing `--serve` binds a live TCP HTTP server on port `8081` using `http.serve(8081u16)`.

## How to Check, Test, Build, and Run (`cmd.exe`)

Run tests and loopback demo:

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_backend_api
blood check
blood test
blood build src/main.blood -o app_backend_api.exe
app_backend_api.exe
```

Start the live TCP server on `http://127.0.0.1:8081`:

```bat
app_backend_api.exe --serve
```
