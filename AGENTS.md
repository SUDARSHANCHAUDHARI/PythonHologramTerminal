# PythonHologramTerminal Repository Instructions

## Scope

PythonHologramTerminal is a single Python 3 script, `hologram.py`, that draws a projector hologram in a terminal with 24-bit colour upper half blocks. It uses the standard library only and has no build step. `checks/js-twin.mjs` compares its scene math with the ThreeJS page. Do not add third-party packages, a framework, a backend or analytics unless the project owner explicitly asks.

## Behavior contracts

- Standard library only. `termios` and `tty` are optional imports; live controls need a POSIX terminal.
- The `PAGE` section is ported from `../../ThreeJS/ThreeJSHologram/index.html`. Keep `beam_fit`, `hash1`, `flicker`, `frame_step` constants, operation order and page values in sync. Never change the page to make the port pass.
- `checks/js-twin.mjs` cuts `beamFit`, `hash1`, `flicker` and `frame` out of the read-only page, then compares all tracked values across 180 frames. Keep the page and Python frame updates aligned.
- Each terminal cell is a `▀`: foreground is the top pixel and background is the bottom pixel. The picture approximates the page's shader output at terminal resolution. It does not decode the JPEG textures or reproduce the HDR environment, physical material response or three.js bloom.
- Page controls map to P power, C colour, `[` / `]` spin, V/F flicker, X/S scan lines, B/G glow, arrow keys for view and +/- for zoom. Mouse click adjusts the view. Space pauses. Q, Esc and Ctrl+C quit.
- `--at T` prints two status lines plus a plain-text picture using ` .,:-~=+*vxo%#&W@`, without escape codes. `COLUMNS` and `LINES` control size. At less than 40 × 16, print `Make the terminal at least 40x16.`.
- The live loop targets 30 fps. Restore termios, mouse reporting, cursor visibility and the alternate screen on every exit. The SIGTSTP handler only sets a flag; suspend between frames.
- Keep the script cache-free in the repository; invoke Python with `-B`.

## Verification

Run every check after the last edit:

```sh
python3 -B hologram.py --selftest
python3 -B hologram.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B hologram.py --at 3
COLUMNS=30 LINES=10 python3 -B hologram.py --at 1
COLUMNS=120 LINES=40 python3 -B hologram.py --bench 90
```

`checks/js-twin.mjs` expects the read-only page at `../../ThreeJS/ThreeJSHologram/index.html`. It exits 2 if it cannot read the page functions, 1 if values differ, and 0 on a match. A PTY pass should cover click, mapped keys, pause, special sequences, split F-key input, resize and clean quit.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- Visibility is not decided yet. Treat everything committed here as if it will be world-readable.
- Do not add GitHub Actions workflows.
