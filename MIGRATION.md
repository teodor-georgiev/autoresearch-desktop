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
