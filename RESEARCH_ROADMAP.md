# AutoResearch product objective

A single project-centric research application that converts an objective into a reproducible sequence of experiments, persists its evidence, compares actual scores against baselines and improves autonomously under finite resource budgets. The canonical engine is the source of truth. The Workbench is its control surface, not a second research scheduler.

## Current verified baseline

- Streaming provider chat, project storage, file uploads, PDF/LaTeX/figure library.
- Native goal links, read-only journal adapter, bounded deduplicated evidence snapshots, automatic capture after native task batches.
- Queue-only Kaggle intake through the existing official workflow; no live auth/network verification in this release.
- 40 automated tests passed; read-only native journal verification: 30 goals, one archive with 14 nodes and 42 events, another with 9 evidence records.
- Portable Windows runtime; previous lightweight release remains a rollback option.

## Prioritized backlog and acceptance tests

| Priority | Deliverable | Acceptance |
|---|---|---|
| P0 | Project-native goal creation and typed research contract | Create goal from objective, metric, chronological or otherwise appropriate validation, resource budget and dataset references; validate inputs; reopen and recover identical native ID. |
| P0 | Native autonomous director controls | Use canonical coordinator and registered adapters; persistent bounded start/pause/resume; demonstrate crash recovery without duplicate work; preserve holdout and champion. |
| P0 | Automatic evidence capture from all native workers | Project-linked results, errors, configs, model/dataset hashes and logs; deduplicate events; recover after restart without losing an experiment. |
| P0 | Large dataset registry | Reference approved local/remote data without copying into chat or app package; hash/version input, verify permissions and split definitions. |
| P1 | Remote worker adapter | Dispatch typed bounded jobs to authorized VPS/desktop GPU; persist job IDs, resource limits and checkpoint artifacts; verify disconnect/recovery and score parity. |
| P1 | Kaggle research pipeline | Official access, explicit rule review, download receipt, data profile, registered scorer, baseline, experiments and candidate artifact; no blind submission. |
| P1 | Research evaluation dashboard | Compare candidates on identical scope/metric/budget, show runtime and uncertainty, never rank incompatible results as champions. |
| P1 | Paper provenance | Link every claimed metric, figure and citation to saved evidence and source version; export reproducible report. |
| P2 | Shell footprint and installer polish | Only after core research milestones; measure actual CPU/RAM/startup/installer differences, preserve features. |

Work cycles must recover state, prioritize by measured research value and compute, implement, test, record evidence, then select the next hypothesis. Do not equate implementation with winning a competition or demonstrated scientific uplift. No automatic rule acceptance, credential export, unverified model promotion or external submission.

## Unified live research workspace (next product milestone)

Priority order: goal control and evidence first; agent collaboration and provider controls second; further visual polish last. Retain the existing native director rather than introducing a competing queue.

| Priority | Feature | Acceptance |
|---|---|---|
| P0 | Live chat activity | Stream project-scoped public lifecycle events (planning, queued, executing, validating, checkpointed, blocked, completed), elapsed time, verified metrics and linked artifact IDs; reconnect from persisted event cursor without losing or duplicating events. Do not expose private model reasoning. |
| P0 | Long-running goal panel | Show persistent objective, metric, baseline, resource/time/call budget, remaining budget, current task, last checkpoint, and exact terminal reason. Start/pause/resume/stop through the canonical coordinator, with restart and duplicate-admission tests. |
| P0 | Data and document context | Drag/drop and large local dataset references, hashes/version and split provenance; explicit per-request context selection, bounded PDF/text extraction, no automatic private data upload to providers. |
| P1 | Provider/model capability profiles | Persist per-project default model, provider and supported reasoning effort; validate settings against provider/model capabilities, distinguish unsupported options and free/paid limits, verify request shape with mocked transports; never silently upgrade to a paid model. |
| P1 | Multi-agent research team | Director, literature/data researcher, experiment designer, implementation worker, evaluator and report writer as logical roles; 2–4 non-overlapping lanes by default; typed proposals, durable task ownership, independent metric validation and resource arbitration. Role is not evidence that an agent is currently running. |
| P1 | Shared project memory | Evidence-linked hypothesis ledger, failed experiment deduplication, checkpoint references, model comparisons and artifact provenance; restore project context after app restart. |

Current gap: resident worker has a finite fixed research goal, durable intent/admission/result receipts, resource gates and advisor-driven proposals, but arbitrary project-specific long-running goals and multi-role execution are not yet exposed by the UI. Current chat accepts model IDs but has no provider-specific reasoning effort controls. This section is a specification, not a claim of completed implementation.

## Live research increment (implemented)

Chat embeds project-scoped native lifecycle events with incremental sequence cursor, task names, running counts, verified resident metrics, bounded resident/batch log tails and batch checkpoint references. Event UI keeps 80 recent entries; native journal is the durable source. Project-scoped experiment memory indexes up to 1000 terminal nodes and 1000 resident terminal evidence rows per linked goal per poll, with deduplicated node identities, safe parameter summaries, metric, recipe and scope fingerprints. Persisted in workspace SQLite; evidence does not imply a comparable validation scope or champion. Memory is synchronized on project activity queries (not continuously while GUI is closed). Advisors can use a bounded explicitly selected memory summary to avoid repeating known trials; no automatic model retraining or hypothesis admission.

Four independent persistent role profiles: Director, Data researcher, Experiment designer, Evaluator. Supported reasoning efforts default/low/medium/high are validated for selected known OpenAI and Claude model IDs; other models default only. Team review executes 2–4 parallel bounded provider calls with explicit user confirmation, role-specific instructions, optional memory and durable per-role receipts. No automatic retries of uncertain requests, no arbitrary execution, no private chain-of-thought display. Actual live providers were not called. Team review is bounded advisory collaboration, not continuous multi-agent autonomous research.

Large dataset registry records project-scoped local absolute file references (size/mtime), version and optional supplied hash, or credential-free HTTPS/S3/GS URIs. No copy, download or content upload. Hashes supplied by user are not verified; remote access and dataset-to-trainer binding remain pending. Existing 25 MiB attachment upload unaffected.

Native task batch supports 1–2 concurrent canonical goals.worker lanes with transactional claims and automatic resource downgrade; total budget still 1–5 registered tasks. Periodic bounded log receipts, automatic terminal snapshot. Real engine source copied into an isolated fixture with synthetic adapters and a barrier proved two workers executed distinct nodes concurrently, no production job or dataset touched. Four mock providers also passed a barrier concurrency test. Actual native journal read-only fixture captured 42 lifecycle events and 14 terminal completed nodes. Desktop CPU observed 100%; full local regression initially timed out. Separate backend suite passed 32 tests and 8 Node tests; four browser workflows passed, new browser test's wait helper was corrected to respect CSP. Final native Tauri package for this increment must be rebuilt by CI.

Still P0: generalized native goal creation, persistent autonomous scheduling with budget and pause/resume, automatic typed hypothesis admission, full dataset-to-experiment binding, remote worker execution and stronger comparable-scope memory retrieval. Do not equate parallel advisor calls with four autonomous training workers.

Final local verification: corrected browser panel test passed; all 37 Python/browser tests passed across split runs, 8 desktop tests and 1 canonical native parallel test (46 distinct tests). Latest TypeScript production build and targeted native/memory/concurrency regressions passed. CI now runs the complete 37-test research suite before creating the installer. First Tauri candidate's verified 29,510,841-byte installer and 133,814,517-byte installation receipt are recorded separately.

## Research IDE increment — 2026-12-11

Persistent project-scoped versioned text artifacts (code, manuscript, data, report, note), optimistic revision conflict checks, SHA-256, source attribution, explicit assistant response import, and text export. PDF reader extracts exact pages in a separate bounded subprocess (25 MiB attachment, 20 s, 32k chars per page); notes attach to the source ID and page number without modifying original PDF. No OCR or visual PDF markup yet. Editable manuscript artifacts and existing Paper Studio are separate surfaces. Citation library deduplicates DOI/title+author identities, imports public Crossref metadata and generates basic APA/Harvard/IEEE/BibTeX templates; these are not a complete CSL engine or verified university style. Public versioned arXiv PDFs are saved as integrity-checked attachments. GitHub public repository metadata and exact commit-pinned UTF-8 source imports use official API, Git blob hash and provenance notes; no private access, git push, clone or repository-wide edits yet. CSV profiling scans at most 20k rows and 50 columns from a saved text artifact (1 MiB); numeric stats, preview and coverage visualization. Existing scientific graph library remains available.

Agent tools: a selected model profile proposes one to four strict typed actions (save new artifact, DOI, arXiv, public GitHub metadata/pinned file, run saved Python). The exact plan is persisted and displayed before explicit execution; no implicit calls or arbitrary host shell, no duplicate execution, stop on first failure, durable per-action receipts. Actual paid model calls were not made in tests. Sandbox runner requires a configured trusted pre-pulled digest-pinned Python image; no host mounts, no credentials passed to container, no network, read-only root, non-root, dropped capabilities, 1 CPU/1 GiB/64 PID cap, 45-second timeout and bounded logs. No host fallback; failed cleanup blocks subsequent runs. Docker CLI present, daemon probe timed out, so actual sandbox execution is not verified; mock tests verify command restrictions and receipts. Future: true isolated writable artifact output with quotas, remote workers, private GitHub OAuth/scoped git operations, arbitrary research goals, autonomous typed tool iterations, source search/retrieval beyond current DOI/arXiv/GitHub, complete citation styles and document export/backup with artifact manifest. No claim of superiority to Claude Code or ChatGPT.

Installation: first verified Tauri candidate commit 1171b4d installed on desktop at installed-tauri-preview; SHA-256 checked against CI receipt, native startup verified. Latest development IDE staged in separate ide-preview/resources and launched using installed native shell and bundled interpreter, isolated synthetic workspace; native window title and handle verified (PID 18548 at launch). Screenshots generated from actual renderer using synthetic content: ide-preview/research-ide.png and literature-reader.png. Real project workspace and native research worker were not altered. Live public GitHub metadata, Crossref DOI metadata and arXiv PDF download succeeded in a temporary workspace. Eight initial IDE tests passed; added sandbox contract test and full regression suite; latest release CI pending.

Final regression: 46 Python/browser tests and 8 desktop tests passed (54 tests in this run). Nine research IDE tests include mock sandbox restrictions and action-plan safety. The previous native two-lane test remains verified from its own isolated run. Actual latest development native startup passed using installed shell and bundled runtime; user demonstration window launched in interactive session 1. New installer CI must pass before promotion.
