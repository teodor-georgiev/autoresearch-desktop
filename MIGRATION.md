# Electron migration v0.1.0

The React renderer uses the existing Workbench API, project format, scientific exports and provider adapters. The original browser application and the research worker are unchanged.

## Run

With Node 24 and Python 3.12 available, install Python dependencies from requirements.txt, then run npm ci, npm run build, npm start. Set AUTORESEARCH_REPO to the existing engine directory and AUTORESEARCH_WORKSPACE to the existing workspace if different from the defaults. Do not run two writing clients against the same workspace concurrently until multi-client locking is verified.

## Acceptance receipts

2026-12-11: TypeScript + Vite production build succeeded (234 ms Vite build); 2 desktop static checks and 20 Python unit tests passed. Chromium integration test passed after repairing an incorrect test selector (4.687 s), covering project creation, notes, uploads, guidance, mocked provider requests, PDF export, equation preview, monitor and reload. Electron 45.7.0 native startup and authenticated API handshake passed with an isolated synthetic workspace. No paid provider request was made.

## Remaining backlog

P0: preserve unsaved drafts across refresh and project switching; add operation concurrency and workspace locking tests; verify live provider integrations with user-authorized calls.
P1: package Windows installer including Python runtime strategy, signing and update channel; add full Electron interaction test and release smoke checks; test existing workspace copy and migrations.
P2: editable research task controls through explicitly scoped engine API, streaming chat and richer editor features.

Do not promote this development build to the installed application before release checks. No change to the resident engine or its data.

## Frontend optimization — 2026-12-11

Implemented indexed cursor pagination (60 initial messages, up to 200 per request), stable message identity, memoized history, in-memory per-project drafts, project search, collapsible context, refreshed desktop styling and visibility-aware non-overlapping monitor polling. Legacy API calls without a limit still return full history. Existing workspace data format is retained; SQLite creates an additive index.

Matched Chromium benchmark: five runs per version, 2,000 synthetic messages, 1440×920 viewport. Median load 805.37→496.50 ms (38.35% lower); initial project response 1,393,197→42,145 bytes (96.97% lower); message elements 2,000→60; all DOM elements 6,055→429 (92.91% lower). Frame-based input measurement 33.2→33.1 ms, no meaningful difference. Raw receipts: benchmark-before.json and benchmark-after.json. These are local synthetic results, not a production workload or resident-engine speedup. The updated JS bundle is 234.81 KB versus 231.59 KB previously.

Verification: TypeScript/Vite build passed; 21 prior Python/browser tests passed; two new tests passed (cursor order, boundary, project isolation, 125-message recovery, unsaved draft switching and reload after upload, sidebar search and context collapse); two Node checks and native Electron startup passed. No provider charges or production workspace writes.

Backlog update: project-switch and update draft preservation implemented for the current session. Cross-restart draft persistence, full cross-process workspace locking, native installer, live provider calls, full native interaction coverage and actual project workload profiling remain pending. The development branch remains separate from the installed application.

## Streaming, task controls and Windows package

The React client defaults to streaming and offers a non-streaming toggle. The authenticated loopback /stream endpoint emits bounded NDJSON deltas and a terminal receipt. Provider adapters decode OpenAI-compatible and Anthropic SSE; only complete responses are saved as assistant messages. No automatic retries. Live provider connectivity and fees are not verified; tests use synthetic SSE and mocked transports.

Tasks displays the native V5 goal journal and permits finite, explicitly confirmed batches of 1–5 previously registered nodes using the existing goals.worker entry point. Resource and resident-active guards prevent starting competing work; receipts persist locally. Existing resident process stop is cooperative, not a kill. New goal creation, free-planner admission from the UI, indefinite orchestration and full cross-process arbitration remain out of scope. An uncertain prior batch fails closed. Production trial was not stopped or dispatched in tests.

Windows build (x64, NSIS, per-user): install Python 3.12 and pip install -r requirements.txt; set AUTORESEARCH_PYTHON if Python is not on PATH and AUTORESEARCH_REPO to the existing engine checkout. For research execution set AUTORESEARCH_ENGINE_PYTHON to the engine environment if different. Build renderer using npm ci and npm run build, then install electron-builder@26.18.0 in a separate tooling directory and run electron-builder --win nsis --x64 --config electron-builder.yml --publish never. Installer contains Electron and the Python backend source but not Python or engine dependencies. It is unsigned, with no updater or signing certificate. No real workspace data is bundled. Test in an isolated workspace before replacing the old install.

Verification: final source passed 20 core Python tests, 7 focused streaming/task/history/browser tests, 2 Node desktop checks and TypeScript/Vite build. The native goal journal was read successfully: 30 goals, 0 queued nodes at inspection. No production task was run. The first package built successfully and its unpacked executable passed native startup; a corrected final package is built in a separate output directory. Final package receipt must be verified before publishing the installer.

## Standalone Workbench runtime and TypeScript supervisor

The Windows installer now stages a private CPython 3.12.10 distribution from uv plus twelve pinned Workbench dependencies. `prepare-runtime.ps1` provisions it inside the build directory (no global PATH or interpreter changes); `runtime-requirements.txt` records versions. The Electron main process uses the compiled `BackendSupervisor` TypeScript class, which owns only the GUI backend child, validates its loopback handshake, enforces startup timeout, cleans up on exit and reports unexpected exit rather than silently retrying in-flight requests. In packaged mode the bundled runtime is mandatory by default; an explicit AUTORESEARCH_PYTHON override remains supported. The original ML engine, datasets and resident worker are unchanged.

Build from a fresh checkout with Node 24, uv and the pinned electron-builder 26.18.0 build tooling: npm ci; powershell -File prepare-runtime.ps1; npm run build; npm test; electron-builder --win nsis --x64 --config electron-builder.yml --publish never. The build host requires uv, but end users do not. Package includes the Workbench runtime, not the full training environment. Existing ML task dispatch still requires AUTORESEARCH_ENGINE_PYTHON pointing at a compatible research environment. Workbench chat, project data, monitoring, library and exports use the bundled runtime. Container/remote execution adapters remain future work; local Docker daemon check timed out, so no Docker dependency is imposed.

Validation so far: portable interpreter import smoke (12 pinned packages), 20 core Python tests run with bundled runtime, native Electron development startup using bundled Python and 6 desktop/supervisor tests. Final standalone package test removes system Python from PATH and requires a written authenticated startup receipt. Installer remains unsigned. No automatic replacement of existing installed application.

Additional supervisor lifecycle tests passed after correcting the test fixture to use Python rather than Node to launch the synthetic Python script: 8/8 desktop/supervisor tests in total. Tests validate actual child handshake, expected stop, malformed handshake, missing runtime and spawn failure. No live engine process was touched.

## Lightweight desktop build

Original vector navigation and action icons are implemented in icons.tsx; app icon is generated by make-app-icon.py and included for the window and installer. No additional frontend package or font. Electron's unused production node_modules are excluded because the renderer is already bundled and the main process only imports built-ins. Chromium locales limited to en-US, en-GB, de and bg. Portable Python's developer headers, libraries, Tk/IDLE, test files, pip executable modules and caches are excluded; scientific libraries and license metadata remain. This is a fixed Workbench runtime, not a package-installation environment. Python and the research engine are not rewritten. Existing application and engine remain untouched.

Initial verified unpacked footprint 532,539,502 -> 452,887,507 bytes; Chromium locale resources 51,194,848 -> 3,095,304 bytes; Python runtime 148,922,467 -> 125,611,184 bytes; app.asar 8,269,842 -> 7,667 bytes. All 20 core tests passed using the trimmed packaged interpreter with system Python excluded from PATH; equation rendering passed separately. All 8 desktop tests and 7 frontend regression tests passed. The previous full standalone installer had passed packaged startup and its receipt is preserved. No signing certificate is configured; installer is unsigned.

Final lightweight build: installer 142,058,088 bytes vs 160,360,601; installed footprint 452,995,027 vs 532,539,502 bytes. Alternating five native cold-process launches per version (fresh synthetic workspace, system Python excluded from PATH) median 1,027.20 ms vs 1,247.27 ms. All ten startup receipts verified; 35 automated tests passed (20 core, 8 desktop, 7 frontend). Startup is a local synthetic benchmark, not a clean-VM installation test. Electron executable resource editing remains disabled; custom window and installer icons included. Remaining opportunities: optional WebView2/Tauri shell evaluation and installer signing; no production cutover.

## Project-first research record

The Workbench now links a workspace project to existing native goal IDs and preserves bounded, content-addressed snapshots in its own SQLite database. A snapshot contains native goal manifest, node specs/states/results, evidence, recent events and resident logs where applicable; identical captures deduplicate. Project membership is checked on every fetch. Native journal reads are read-only, no copies of large training datasets. Captures are capped at 500 nodes/100 evidence rows/100 events and 8 MiB; oversized individual records are represented by a digest and omission metadata. Canonical engine retains full data. Native task batches dispatched with an active project automatically link the goal, capture completed/failed batch evidence and store bounded Python stdout/stderr tails; subprocess-native logs and full history remain in the engine. A failed archive is distinct from a failed batch.

New Research record page links existing goals, saves/inspects/exports snapshots, lists Kaggle competition rule and acquisition receipts, and launches the existing official competition_access_workflow with run_now=False using the configured engine environment. Explicit import confirmation; max 8 catalog files/64 MiB subject to native rules, automatic selection only when the existing workflow recognizes the catalog. A durable intake receipt and exclusive marker prevent duplicate admission; uncertain jobs require reconciliation. Successful intake automatically links the native goal and captures evidence, even when access is blocked or data selection is required. No rule acceptance, submission or model training from intake. Real Kaggle network/authentication not exercised; isolated fixture verified dispatch and project persistence. Remote execution and GUI-managed continuous planning are pending.

Project PDF/TeX/ZIP exports are saved as integrity-checked attachments and downloaded. Existing local attachment max 25 MiB. PDF preview uses pinned pypdf 6.11.0 in a separate process with a 15-second timeout, max 5 MiB input, first 10 pages, 32 Ki characters. No OCR; scanned/encrypted/invalid PDFs fail clearly. Preview text is only included in chat on explicit user action; no automatic sending. The PDF parser is a new bundled dependency.

Verification: 32 Python/Chromium tests and 8 Node supervisor tests passed, including 5 new research record integration tests. Actual native journal read-only verification found 30 goals and captured one goal (9 evidence records) into a temporary workspace; no real engine job or external provider call was dispatched. Standalone research package build dispatched separately. Previous lightweight release remains unchanged.
