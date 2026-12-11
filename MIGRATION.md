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
