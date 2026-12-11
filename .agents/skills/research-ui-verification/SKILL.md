---
name: research-ui-verification
description: Use when testing, auditing or shipping a change to the research IDE, particularly compact layouts, responsive grids, chat controls, project management and theme behavior.
---

# Research UI verification

1. Recover branch, clean/dirty state and last known build. Use a temporary synthetic workspace; never display private documents in preview screenshots.
2. Identify one complete user flow and a baseline measurement. For desktop density record composer height, chat viewport height, horizontal overflow, accessible controls and errors at 1440x920 and 900x600.
3. Build production renderer using npm run build. Run targeted Playwright tests first, then Python/browser and Node regression suites. Use the repository's existing browser harness; native shell CI is separate.
4. Verify light/dark/system appearance, persistence, keyboard focus, accessible names, project isolation, drafts, uploads, previews, model confirmation and streamed replies. Assert actual state change; do not force-click obstructed controls or loosen CSP for tests.
5. Check every changed control at the smaller viewport. Dialogs and long text must remain scrollable. Inspect actual before/after screenshots. Test text/control contrast >=4.5:1 for normal text; do not claim full WCAG compliance from token checks.
6. Record exact dimensions, test counts, source commit, screenshot paths and any incomplete verification. If packaging has not passed CI, label development build only.

## Commands
- npm run build
- npm test
- python -m unittest -v test_compact_ux test_appearance
- Full regression modules are listed in .github/workflows/tauri-windows.yml.
- AUTORESEARCH_UX_SCREENSHOTS points to an ignored local capture folder; AUTORESEARCH_UX_BASELINE=1 records measurements without enforcing compactness targets.

## Failure scenarios
- A sticky composer intercepts dataset registration: fix scroll containment and repeat the original click.
- A theme stored in temporary origin localStorage is lost across restart: persist in workspace SQLite.
- An icon-only upload or send action lacks an accessible name: fix before release.
- A compact grid truncates a long artifact name: use ellipsis plus accessible/full title, wrap long paths and preserve full content on inspection.
- Test timeout under busy compute: split independent suites, diagnose the blocker, record all results honestly. Never count unrun or skipped cases as passes.
