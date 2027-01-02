# `app_kv_store` — Embedded LSM Key-Value Store & `.env` Config Walkthrough

## What This App Does
`app_kv_store` pairs Blood's `.env`/TOML configuration loader (`config`) with the embedded Log-Structured Merge-tree key-value database (`kv`) to parse settings, perform atomic `WriteBatch` writes, update/delete keys, flush to disk, and run prefix range scans (`db.scan`).

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `kv` (`.Blood`), `config` (`.Blood`)
- **Package `caps`**: `[.Fs, .Env, .Stdio, .Clock]`

## Key Concepts to Read in `src\main.blood`
1. `load_dotenv_settings`: Parses `.env` text via `config.parse_dotenv_config` and `config.dotenv.parse`, cloning values out of borrowed loop elements (`e.value.clone()`).
2. `run_kv_session`: Opens `kv.KvDb.open(dir)` with `defer kv.KvDb.close_quiet(move db)`, batches writes via `kv.WriteBatch`, deletes a key, flushes, and scans a key prefix (`"$ns_tag:"`).
3. `test "kv batch write, delete, and prefix scan over MemFs"`: Runs the full LSM engine in memory via `provide { std.sys.MemFs }`.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_kv_store
blood check
blood test
blood build src/main.blood -o app_kv_store.exe
app_kv_store.exe
```
