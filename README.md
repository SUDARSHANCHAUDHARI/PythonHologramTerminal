# PythonHologramTerminal

**Web version:** https://hologram-three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-lightgrey)

> A turning Earth hologram rises from a small projector on a wooden desk, drawn in the terminal with 24-bit colour upper half blocks.

PythonHologramTerminal is a terminal version of ThreeJSHologram. It draws a projector, a glowing globe, a tangent beam, scan lines, an orbit and moon, plus a pool of light on the desk. Each terminal cell carries two square pixels with separate colours. The Python file uses only the standard library.

## Overview

`hologram.py` ports `beamFit`, `hash1`, `flicker` and the page's per-frame updates from `../../ThreeJS/ThreeJSHologram/index.html`. The twin check runs the page's own functions for 180 frames and compares every tracked value. The terminal picture approximates the WebGL shaders with sampled globe geometry, grid and land-like marks, a tapered beam and additive colour. The photographed HDR and JPEG materials are not decoded in Python.

## Features

- A rotating Earth-like globe, beam, orbit and moon.
- Scan lines, flicker, reveal animation and adjustable glow.
- Cyan, amber and green colour choices.
- Mouse click and keyboard view controls.
- Two status rows and a half-block truecolour renderer.
- Plain-text snapshot output for scripts and terminals without live input.

## Usage

```sh
python3 -B hologram.py
```

Quit with `Q`, `Esc` or `Ctrl-C`. The terminal is restored on exit. Use a truecolour terminal and resize it to at least 40 × 16.

## Keys

- Arrow keys: orbit view; `+` / `-`: zoom.
- `P`: power toggle; `C`: cycle cyan, amber and green.
- `[` / `]`: spin down / up.
- `V` / `F`: flicker down / up; `X` / `S`: scan down / up.
- `B` / `G`: glow down / up.
- Click: adjust view from the click position.
- `Space`: pause / resume; `Q` or `Esc`: quit.

## Options

- `--at T`: draw one plain-text frame at time T; `COLUMNS` and `LINES` set its dimensions.
- `--seed N`: set the scene seed.
- `--power on|off`, `--tint cyan|amber|green`, `--spin F`, `--flick F`, `--scan F`, `--glow F`: starting panel values.
- `--selftest`, `--selftest-control`: run the known-answer check or its deliberate failure.
- Hidden: `--dump N` for JSON frame values and `--bench N` for the renderer benchmark.

## Requirements

- Python 3 standard library only.
- Node.js for `checks/js-twin.mjs`.
- POSIX terminal for live keyboard and mouse input.

## How It Works

- **Scene math.** The `PAGE` section keeps the page's beam tangent calculation and flicker operation order. Its frame port updates reveal, planet and orbit rotation, moon position, light spill, pool opacity and bloom strength.
- **Picture.** Each pixel samples the projected globe, applies a small latitude/longitude grid and synthetic land marks, then adds the beam and orbit. This approximates the page's fragment shaders; it does not reproduce three.js rasterization, its HDR reflections, photographic textures or bloom pass.
- **Terminal.** The renderer emits a `▀` cell with the top pixel as foreground and bottom pixel as background. The live loop caps output at 30 fps.
- **Speed.** `--bench 90` at 120 × 40 measured 254.9 fps on this M4 Pro.

## Checks

```sh
python3 -B hologram.py --selftest
python3 -B hologram.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B hologram.py --at 3
COLUMNS=30 LINES=10 python3 -B hologram.py --at 1
COLUMNS=120 LINES=40 python3 -B hologram.py --bench 90
```

`checks/js-twin.mjs` reads the page at `../../ThreeJS/ThreeJSHologram/index.html`. It exits 2 if the page functions are unavailable.

## Tech Stack

- **Language**: Python 3, standard library only
- **Rendering**: 24-bit ANSI colours and upper half blocks
- **Input**: POSIX `termios`, `tty`, keyboard sequences and SGR mouse reports
- **Maths**: perspective projection, sphere sampling, beam tangent geometry, page-matched frame state
- **Checks**: Node.js twin against page functions

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE).

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
