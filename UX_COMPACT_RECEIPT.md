# Compact research workspace — verification receipt

Baseline: existing renderer at the start of this change (0ef19f1 lineage). Measured with the same synthetic workspace, Chromium, two window sizes, no provider calls.

| Metric | Baseline | Updated |
|---|---:|---:|
| Composer height, 1440x920 | 223.8 px | 114 px |
| Chat thread height, 1440x920 | 567.2 px | 711 px |
| Composer height, 900x600 | 269.5 px | 114 px |
| Chat thread height, 900x600 | 217.5 px | 407 px |

Changes: compact rounded composer, labeled icon actions for attachments/note/send, same provider/model and explicit confirmation, single new-project introduction, right-aligned user bubbles, bounded searchable file list, bounded project list, agent and dataset grids, paper metadata grid, consistent theme tokens and spacing. No new library. Existing native min window 900x600; a narrower context drawer is implemented but not fully tested. Final production renderer 289.12 kB JS (86.98 kB gzip), 17.12 kB CSS (4.41 kB gzip). Existing scientific functions unchanged.

Verification: initial full suite 53 Python/browser + 8 Node tests passed; after final project-list/grid refinement, production build and test_compact_ux/test_appearance passed. Compact browser test checks upload through chat control, file search, context visibility, note saving, agent/dataset/paper navigation, no page errors, two viewport metrics. Theme test validates persistence and selected contrast pairs. Playwright on authorized desktop is used because the local native app/test server is not exposed to the cloud browser. Screenshots saved under ignored ux-preview/ before and after, synthetic content only. Native installer CI pending for this increment. New repository skills are reusable instructions, not globally installed or independently agent-compliance tested.

## Chat response telemetry

Animated three-dot indicator, elapsed client timer, waiting/streaming/saving states, model label and scroll following when near the bottom. Reduced-motion mode disables animation. Response duration and first streamed chunk latency measured with backend monotonic clock and saved transactionally with assistant/error messages in an additive message_timings table. Legacy messages have no timing. Nonstreaming requests have no first-chunk measurement. No estimated progress percentage or private model reasoning. Six targeted timing/stream/native fixture tests passed, including a gated mock stream with actual browser waiting, streaming and completion states and reload persistence. No live paid provider request. Screenshots: ux-preview/timing/. New installer CI pending.

## Adjustable workspace — real-product reference increment

Reference: https://code.visualstudio.com/docs/configure/custom-layout (customizable sidebars and reset layout). Acceptance: drag/keyboard resizing, minimum central workspace at 900x600, focus mode and restoration, draft preservation across project switches, persisted preference across backend reconstruction, accessible resize handles and reset. Baseline center width 960px at 1440x920; new default 948px (12px resize handles), focus 1440px (+50% versus baseline). Content remains readable at its existing text-width cap. Added 1.32 kB compressed JavaScript vs previous 89.47 kB, no dependencies. Preference stored in app_preferences with validated width/visibility fields. Focus is transient, not persisted; narrow effective widths are computed separately from saved preferred widths. Before and after Chromium screenshots inspected; narrow header initially hid project name, corrected to use two lines and tested title width. Final production build and 2 layout tests passed (6.519 s); earlier revision passed 7 Python/browser and 8 Node regression tests. Screenshots: ux-preview/layout-final. Native package verification pending. No change to canonical research engine.
