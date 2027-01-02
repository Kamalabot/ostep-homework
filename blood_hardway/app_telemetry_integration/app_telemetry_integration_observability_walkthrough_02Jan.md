# `app_telemetry_integration` — Logs, Metrics, OTel, Config, CSV & Mermaid Walkthrough

## What This App Does
`app_telemetry_integration` brings together six observability and data-integration packages in one pipeline:
- `config` parses `.env` settings,
- `log` + `std.Log` stream JSONL structured logs to stderr and an in-memory `log.Ring.Buffer`,
- `metrics` records Prometheus counters via `metrics.Registry`,
- `otel` constructs OpenTelemetry resource and span attributes,
- `csv` counts RFC-4180 CSV rows, and
- `mermaid` renders an architecture flowchart both to terminal Unicode text and to `architecture.svg` on disk.

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `config`, `log`, `metrics`, `otel`, `csv`, `mermaid` (`.Blood` packages)
- **Package `caps`**: `[.Stdio, .Fs, .Env, .Clock, .Random]`

## Key Concepts to Read in `src\main.blood`
1. Effect-layer stacking: `provide { std.Log.Null, log.Stderr(...), log.Ring(ring) }` fans every `std.Log.info(...)` call to both JSONL stderr and the ring buffer simultaneously.
2. `defer log.Ring.Buffer.close(move ring)` and `defer metrics.Registry.close(move reg)` guarantee linear resource cleanup on both success and failure exits.
3. `mermaid.render_text` and `mermaid.render_svg` produce instant visual documentation from Blood code.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_telemetry_integration
blood check
blood test
blood build src/main.blood -o app_telemetry_integration.exe
app_telemetry_integration.exe
```
