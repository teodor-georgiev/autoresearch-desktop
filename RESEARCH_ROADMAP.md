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
