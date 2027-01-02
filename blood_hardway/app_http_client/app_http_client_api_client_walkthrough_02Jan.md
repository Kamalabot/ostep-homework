# `app_http_client` — External HTTP API Client (BaseUrl, Retry & TLS) Walkthrough

## What This App Does
`app_http_client` demonstrates Blood's layered `http.Client` architecture. It stacks middleware layers (`BaseUrl`, `DefaultHeader`, `Retry` powered by `schedule`) on top of either an offline deterministic `http.Client.Stub` (when run with no arguments) or a live network `http.ClientFetch` + `tls.Unaudited` stack (when passed a live URL argument).

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `http`, `tls`, `schedule` (`.Blood` packages) + transitive `Grant` for `["http", "tls.io"]`
- **Package `caps`**: `[.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`

## Key Concepts to Read in `src\main.blood`
1. `fetch_endpoint(path)` only declares `needs { http.Client } fails { http.ClientError }` — it has no idea whether it is talking to a stub or a live TCP/TLS socket.
2. Middleware layers compose left-to-right inside `provide { ... }`: `Client.Stub(...)`, `Client.BaseUrl(...)`, `Client.DefaultHeader(...)`, `Client.Retry(...)`.
3. Passing a URL argument uses `http.ClientFetch` + `std.tasks.PoolTasks` + `http.DnsLookup` + `tls.Unaudited` to make a real HTTP/HTTPS request and decode JSON via `@derive(std.Json)`.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_http_client
blood check
blood test
blood build src/main.blood -o app_http_client.exe
app_http_client.exe
```

To hit a live HTTP server (for example, `app_backend_api.exe --serve` running on port `8081`):

```bat
app_http_client.exe http://127.0.0.1:8081/health
```
