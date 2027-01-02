# `app_frontend_web` — Web Frontend HTML + JSON Server Walkthrough

## What This App Does
`app_frontend_web` serves an interactive dark-themed HTML5/CSS/JS frontend dashboard at `GET /` alongside a live JSON endpoint at `GET /api/metrics`, using `http.App` and Blood's `html` escaping package (`html.escape_text`, `html.Html.raw_trusted`).

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `http`, `html` (`.Blood`) + transitive `Grant`s for `schedule`, `tls`, `tls.io`
- **Package `caps`**: `[.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]`

## Key Concepts to Read in `src\main.blood`
1. `render_dashboard` escapes dynamic text with `html.escape_text(...)` before assembling the HTML page.
2. `FrontendWebApp` serves `http.Response.html(200u16, html.Html.raw_trusted(move page))` for `/` and `application/json` for `/api/metrics`.
3. Run without arguments for a quick loopback check, or with `--serve` to open `http://127.0.0.1:8082` in a browser.

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_frontend_web
blood check
blood test
blood build src/main.blood -o app_frontend_web.exe
app_frontend_web.exe
```

Start the live web frontend on `http://127.0.0.1:8082`:

```bat
app_frontend_web.exe --serve
```
