# `app_db_sqlite` — SQLite 3 Embedded Database Walkthrough

## What This App Does
`app_db_sqlite` demonstrates Blood's pure-Blood SQLite 3 engine (`bsqlite` package) with explicit capability tracking (`needs { std.sys.Fs }`), ACID transactions (`db.transaction(...)`), parameterized SQL (`exec_params`), typed row extraction (`OwnedVal.as_i64`, `.as_str`, `.as_f64`), and zero-disk unit testing using `std.sys.MemFs`.

## Dependencies & Capabilities (`package.blood`)
- **Dependency**: `bsqlite` (`.Blood` package)
- **Package `caps`**: `[.Clock, .Fs, .Random, .Stdio]` — required so `bsqlite` can access the filesystem, clock, and PRNG.

## Key Concepts to Read in `src\main.blood`
1. `bsqlite.Database.open_rw("inventory.db")` opens/creates a read-write SQLite file, paired with `defer bsqlite.Database.close(move db)` so the linear database handle is always closed on exit.
2. `db.transaction(...)` wraps multiple `exec_params` inserts atomically.
3. `db.query(...)` returns a `RowSet` whose `rows` and `OwnedVal` cells decode safely without null-pointer crashes.
4. The `test "in-memory sqlite transaction and query"` block swaps the real disk for `provide { std.sys.MemFs }`.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_db_sqlite
blood check
blood test
blood build src/main.blood -o app_db_sqlite.exe
app_db_sqlite.exe
```
