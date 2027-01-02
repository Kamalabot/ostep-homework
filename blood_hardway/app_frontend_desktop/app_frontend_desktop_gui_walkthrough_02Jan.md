# `app_frontend_desktop` — Native Windows Desktop GUI (`pkg/ui`) Walkthrough

## What This App Does
`app_frontend_desktop` is a native Windows desktop GUI application built with Blood's `ui` and `ui.app` packages. It renders a dark-themed control panel with labels, an animated toggle switch (`ui.kit.switch`), and action buttons (`ui.kit.button`) backed by an Elm-style `draw` / `on` state machine.

## Dependencies & Capabilities (`package.blood`)
- **Dependencies**: `ui` (`allow_ffi: true`, `allow_callbacks: ["blood_ui_live_relayout_cb"]`), `ui.app` (`allow_ffi: true`)
- **Package `caps`**: `[.Stdio, .Env, .Clock, .Fs]`

## Key Concepts to Read in `src\main.blood`
1. `StudioState` (`@derive(Copy)`) and `Msg` (`@derive(Copy, Eq)`) model UI state and events cleanly.
2. `draw(s, mut v)` lays out widgets declaratively using `v.col`, `v.row`, `v.label`, `ui.kit.switch`, and `ui.kit.button`.
3. `on(mut s, move msg, mut _cmds)` handles button clicks and switch toggles deterministically, making it trivial to unit-test without opening a window.
4. `main()` provides `ui.WindowHost` to launch the native Windows window (or runs a console state check when passed `--headless`).

## How to Check, Test, Build, and Run (`cmd.exe`)

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app_frontend_desktop
blood check
blood test
blood build src/main.blood -o app_frontend_desktop.exe
app_frontend_desktop.exe
```

For a non-GUI terminal state check:

```bat
app_frontend_desktop.exe --headless
```
