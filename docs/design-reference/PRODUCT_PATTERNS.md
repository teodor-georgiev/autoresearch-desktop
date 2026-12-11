# Real-product patterns for research software

Reviewed 2026-12-11. These references describe documented interaction patterns, not copied screens, assets, code or a claim that the products were independently usability-tested. See patterns.json for machine-readable source, adaptation, anti-pattern and acceptance contract.

## VS Code — navigation

[Official documentation](https://code.visualstudio.com/docs/configure/custom-layout)

**Observed pattern:** Editor groups and movable workbench panels support different working arrangements; the command palette exposes navigation and layout commands.

**Apply:** One project scope, left file/navigation pane, central artifact or chat, optional evidence inspector and an output pane. Persist panel sizes and open artifacts. Offer keyboard quick navigation.

**Avoid:** Do not add a separate dashboard card for every action or copy VS Code branding.

**Acceptance:**
- At 900x600 and 1440x920, users can reach all panes with keyboard and mouse.
- Resize/collapse/restore preserves the active artifact, unsaved draft and current project.

## shadcn/ui AI Elements — chat

[Official documentation](https://ui.shadcn.com/docs/ai-elements)

**Observed pattern:** The documented patterns distinguish messages, tool confirmations, execution traces, citations and code blocks.

**Apply:** Compact composer, visible provider and model, approved context chips, observable execution events, collapsed tool details, copyable code and source-linked citations. Scroll-follow only when the user is near the bottom.

**Avoid:** No simulated reasoning trace, fake progress percentage, or fabricated source. Do not silently include private context.

**Acceptance:**
- Waiting, streaming, success, failure and reconnection are testable independently.
- Copy returns exact source text; approval identifies exact operations and attached context; old messages remain readable.

## Zotero — literature

[Official documentation](https://www.zotero.org/support/pdf_reader)

**Observed pattern:** Annotations can be transferred from a PDF into notes, with navigation back to the source page where supported.

**Apply:** Document collection, PDF page view, annotation/evidence inspector, source page and hash; linked evidence reusable in thesis and chat without modifying original PDF.

**Avoid:** Do not treat AI summaries as primary evidence or replace original source text with generated text.

**Acceptance:**
- Open a saved evidence row at its exact PDF page; verify source identity.
- Save and reopen a note after restart; original PDF hash stays unchanged.

## Overleaf — manuscript

[Official documentation](https://docs.overleaf.com/collaborating/track-changes)

**Observed pattern:** Reviewing mode shows proposed changes from collaborators and supports a distinct review workflow.

**Apply:** Chapter tree and focused writing pane, versioned manuscript, explicit accept/reject of proposed edits, visible revision identity, exports and preview. Preserve author intent and supervisor instructions.

**Avoid:** No overwriting entire chapters silently, decorative text boxes for each paragraph or claiming DOCX fidelity without checks.

**Acceptance:**
- Proposed edits can be reviewed and rejected without altering the accepted revision.
- Saved chapter and revision history survive reload; exported draft matches selected revision.

## MLflow — experiments

[Official documentation](https://www.mlflow.org/docs/latest/ml/tracking/)

**Observed pattern:** Tracking connects parameters, code versions, metrics and output artifacts; results can be inspected and compared.

**Apply:** Run table linked to native execution IDs, validation scope, score, duration, parameters and artifacts; comparable runs plotted together, failed runs retained. Use real lifecycle states.

**Avoid:** No ranking incomparable splits, invented progress, metric-only champion promotion or duplicated scheduler.

**Acceptance:**
- Compare only runs with compatible metric, split and objective.
- Each result opens its exact run receipt; failed and pending runs remain distinct.

## GitHub — code-review

[Official documentation](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/reviewing-proposed-changes-in-a-pull-request)

**Observed pattern:** Reviewers inspect file diffs and make line-specific comments or suggestions before accepting changes.

**Apply:** Changed-file list, before/after diff, provenance and execution/test receipt tied to an exact revision. Keep edits separate from accepted source until explicitly applied where required.

**Avoid:** No applying unreviewed agent tool plans, unsupported private repository access or simulated successful tests.

**Acceptance:**
- Inspect exact changed lines and commit or revision identity.
- Rejecting a proposed change preserves accepted content; stale revisions fail safely.

## JupyterLab — notebooks

[Official documentation](https://jupyterlab.readthedocs.io/en/stable/user/interface.html)

**Observed pattern:** Workspace combines file browser, documents, command palette and a view of running kernels and terminals.

**Apply:** Code, saved outputs, figures and logs in one experiment view; display actual environment identity, run state and artifact provenance. Separate editable code from immutable result receipts.

**Avoid:** Do not enable host execution merely to imitate a notebook; do not imply a kernel is alive without evidence.

**Acceptance:**
- A saved output references the exact executed code revision and run ID.
- Failed or unavailable execution remains visible with recovery guidance; results reopen without rerunning code.

## Reference selection

Pick one primary product for the actual task, and at most one complementary reference. Use official documentation or public product screenshots to confirm the interaction before adapting it. Preserve the existing product's purpose, visual identity, backend contract and accessibility. Do not copy brand assets or a distinctive screen wholesale. Read original guidance where the pattern is unclear. Never add a feature simply because the reference product has it.

## Evidence-based design review

For each dimension use 0 (fails an observed workflow), 1 (works with meaningful friction), 2 (passes a specific measurable acceptance test), or N/A (not exercised). Record the evidence and exact test. Do not award 2 on visual impression alone.

| Dimension | Evidence |
|---|---|
| Task clarity | User can find and complete the primary action; count steps or failed attempts. |
| Layout | Actual screenshot; pane sizes, overflow, target sizes, independent scrolling. |
| Accessibility | Keyboard focus and actions, selected contrast pairs, accessible names. |
| State and recovery | Loading, empty, error, success, unavailable worker, restart. |
| Research integrity | Document/experiment/revision identity, comparable scope, source links. |
| Performance | Matched render/startup/interaction timing and bundle delta where relevant. |
| Continuity | Drafts, artifacts, workspace settings survive project switches and restart. |

Never replace a failed result with a speculative improvement score. A missing test is N/A; a known broken workflow is 0. A new UI must preserve critical behavior before visual refinements are promoted.

## Current AutoResearch gap analysis

Grounded in the previous actual native screenshots and source inspection (commit 4f59977), not a competitive visual benchmark. VS Code-inspired panel resizing and editor tabs remain a priority. Zotero-style visual annotations are not fully implemented: current PDF reader extracts page text. Overleaf-style chapter revision review is incomplete. Native experiment records exist, but cross-run comparable visualization and integrated output pane still need work. Existing compact composer, timing, project context, revision records and source identity must survive those improvements.

## Implementation backlog

P0: persistent resizable panes and artifact navigation; unified chat/tool activity with actual execution receipts; evidence-to-chapter navigation.
P1: chapter diff review, visual PDF annotation, comparable experiment run table, integrated notebook-style output pane.
P2: advanced component dependencies only after a measured need and isolated build.

## Scenario suite

- **navigation:** Switch among a long thesis, code and chat at minimum window size. Preserve: Unsaved draft and project selection. Verify: Keyboard navigation, resize and reopen.
- **chat:** Read history while a long reply streams, then a tool fails. Preserve: Read position, original messages, explicit confirmation. Verify: Gated mock streaming, scroll position and failure receipt.
- **literature:** Review a paper and reuse a quotation in a chapter. Preserve: Source PDF hash, page and note. Verify: Page navigation and reload, compare source SHA-256.
- **manuscript:** Review an agent's rewrite of a chapter. Preserve: Original accepted revision and supervisor comments. Verify: Reject, accept and reopen revisions.
- **experiments:** Compare two model runs and one failed run. Preserve: Validation scope, failure state and metric direction. Verify: Comparable-scope fixture and run receipt links.
- **code-review:** Review a proposed source change while another revision is saved. Preserve: Accepted source and revision conflict guard. Verify: Diff inspection, stale revision rejection.
- **notebooks:** Inspect saved output after a worker is unavailable. Preserve: Output, executed revision and runtime truth. Verify: Reopen output; simulate unavailable runner.

These are future agent/application acceptance scenarios. The structural test checks that references and scenarios are present and linked; it does not demonstrate agent obedience, product parity, or improved usability on its own.
