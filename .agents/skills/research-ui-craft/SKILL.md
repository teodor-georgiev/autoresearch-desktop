---
name: research-ui-craft
description: Use when refining a research IDE, dashboard, chat, agent timeline, file explorer, scientific document editor, experiment view or other dense professional interface, especially when it feels generic, cluttered or inconsistent.
---
# Research UI craft — reference-driven design

## Overview
Improve Impeccable's general design guidance with proven professional interaction patterns. Adapt the task, not a product's visual identity.

Read DESIGN.md, research-ui-design, research-ui-verification and the pinned Impeccable Operate/craft-floor guidance. Use docs/design-reference/PRODUCT_PATTERNS.md and docs/design-reference/patterns.json to choose the closest real software reference.

## Workflow
1. Recover existing state; capture synthetic before screenshots at shipping sizes. State the task and one measurable usability target.
2. Select one primary reference and at most one complementary one. Read its linked official source or inspect a public reference screenshot. Distinguish observed behavior from proposed adaptation.
3. Record a small design contract: task, reference URL, borrowed interaction, existing behavior to preserve, acceptance tests. Implement in the current frontend, not a replacement product.
4. Prefer familiar, accessible controls and existing semantic tokens. No new dependency or upstream executable hook without a justified isolated test.
5. Exercise the relevant scenario from the reference index. Verify actual behavior and rendered appearance; compare against baseline. Score the applicable review dimensions using evidence, mark untested dimensions N/A.
6. Record source commit, tests, screenshots, limitations and the next highest-value gap.

## Quick routing

| Surface | Primary reference |
|---|---|
| Panels, navigation, editor tabs | VS Code |
| Chat, approvals and tool activity | shadcn/ui AI Elements |
| PDF and literature evidence | Zotero |
| Chapters and revision review | Overleaf |
| Experiment tracking | MLflow |
| Code diffs | GitHub |
| Code, outputs and runtime state | JupyterLab |

## Common mistakes
A screenshot is not an implemented workflow. A running badge requires real runtime evidence. A narrower panel must not discard unsaved drafts. Citation or score cards must retain source identity and scope. No generic card grids, copied branding, fake progress, silent provider context upload or unsafe host execution. A passing schema check is not independent agent compliance or improved usability. Use actual user workflows and verified results.
