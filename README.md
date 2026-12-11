# AutoResearch Desktop

A local Windows research workspace and optional monitoring client for the AutoResearch resident supervisor.

## Screenshots

Actual Windows application captures using a synthetic demonstration project.

![Paper Studio](docs/screenshots/paper-studio.png)

[Equation library](docs/screenshots/equation-library.png) · [Graph library](docs/screenshots/graph-library.png)

## Install

Requires Python 3.12+ with Tk and psutil. From the project folder:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 install.py
```

Open **AutoResearch Desktop** from the Windows Start menu. You can also run `python console.py`. To connect an existing compatible AutoResearch engine checkout, supply `--repo C:/path/to/engine` to the installer or console; without an engine the Projects and Providers tabs still work. No administrator access, background service or public network listener is required.

## Workspaces and providers

- Create named projects with separate local chat journals and file libraries.
- Upload a regular local file up to 25 MiB. UTF-8 text files up to 32 KiB can be explicitly inserted into an editable prompt. Other files stay local.
- Select OpenAI, Claude, or Muse Ember, and edit the OpenAI/Claude model ID if required by your provider account.
- Supply a session-only key in Providers, or use OPENAI_API_KEY, ANTHROPIC_API_KEY, or OPENROUTER_API_KEY from your local environment. A key present does not prove a working connection.
- Every provider send requires explicit confirmation. OpenAI and Claude API charges may apply. Muse requests are restricted to the configured :free model; availability and free access are not guaranteed. The app does not automatically retry with a paid model.
- Only the current editable prompt is sent, not your complete project or chat history. No tools or generated code execute automatically.

The workspace is saved under your user-local application data directory. It is not encrypted by the app. Do not store credentials, confidential information or regulated data in chat notes or attachments unless you have an appropriate local security and data-use policy.

## Optional engine monitoring

The monitor reads the canonical resident heartbeat, trial manifest, bounded log tails and journal through read-only connections. It displays verified scores and provider receipts, and does not start/stop training. The engine is not bundled. Launching the client alone does not create an autonomous research worker.

## Tests

```powershell
python -m unittest test_console_data test_workspace
python console.py --smoke
```

Provider tests use a mock transport: live account authentication and inference must be verified by the user. GUI smoke tests require Tk and a desktop environment. No paid calls are required for tests.

## Uninstall

Close the UI and remove only the user-local Programs/AutoResearch Desktop folder and its Start menu shortcut. Project journals and uploaded files are stored separately and remain intact. Remove them manually only if you intend to delete your projects.

This public-source release contains the desktop client only, not a complete autonomous ML engine or Commander-compatible protocol. No license grant is included; public visibility is not an open-source license.


## Paper Studio
Create a project, open Paper studio, and select it using the project picker. Write title, authors, abstract, Markdown-style section headings and references; save changes to the local workspace. The equation library provides common ML/statistics formulas and custom supported math expressions. The graph library accepts numeric CSVs (line, scatter, bar, histogram); each library belongs to one project and has a local preview. All equations and graphs are included in exports. Export a readable structured PDF draft or a ZIP with generated paper.tex and figures. The LaTeX source preview is editable and can be saved separately; edits to that source are not synchronized back to the structured manuscript. The ZIP is intended for external LaTeX compilation, with no shell escape needed. The built-in PDF renderer is not a full LaTeX compiler and supports a limited math syntax. No automatic compiler downloads or execution. Agent instructions are stored per project, and can be explicitly inserted into the editable provider-chat draft; they do not automatically govern the resident engine or grant tools. No project content is transmitted until you confirm a provider request.

Tests: python -m unittest test_console_data test_workspace test_paper_studio

### OpenRouter and OpenCode
Select OpenRouter in model connections and use a session API key or OPENROUTER_API_KEY. The default is openrouter/free; enter an explicit model ID for other models, which may cost money. Requests require confirmation, support streaming, and are not retried with paid alternatives by the app. OpenCode uses the official installed native CLI: Windows supports opening its login and an isolated project-specific coding terminal. On Linux/macOS, run opencode auth login and opencode in a terminal. No credentials are imported and no unattended OpenCode worker is started. CLI availability is not proof of authentication.

### Research tool integrations
- JupyterLab: install JupyterLab in your preferred Python environment, ensure jupyter-lab is on PATH, select a project, then create a blank notebook and launch JupyterLab in Providers. On Windows the launcher opens the official local server; on Unix launch JupyterLab manually from the project notebook directory. Notebook execution is not sandboxed and the app does not start kernels automatically. Notebook files are separate from attachment storage.
- Hugging Face: choose Models or Datasets in Research discovery. Public metadata and search receipts are project scoped; no downloads, remote code execution, private or gated authorization are automatic.
- vLLM: start your own OpenAI-compatible server (Linux/WSL or local forwarded port). Example: `vllm serve MODEL_ID --host 127.0.0.1 --port 8000`. Set AUTORESEARCH_VLLM_PORT and AUTORESEARCH_VLLM_MODEL before startup if needed. VLLM_API_KEY or a session key is optional for servers without authentication. Model discovery and chat use loopback only, without redirects or proxies. The app does not install vLLM, download weights, or start a GPU server.

### Optional statistical R runtime
Use the same coding agents and versioned Research IDE to write .R scripts. To enable bounded isolated R execution, configure AUTORESEARCH_R_SANDBOX_IMAGE with a trusted, locally pre-pulled R image pinned by sha256 digest (with Rscript available). R is optional; Python uses its existing separate image. The app does not download images, install packages, or run R on the host. Existing container resource and network limits apply.

### Academic workflow navigation
Five primary destinations: Discover (literature and institutional access), Understand (research brief, document evidence and source context), Analyze (statistics, code, figures, Jupyter), Write (manuscript, citations and exports), Research agent (chat and research activity). Providers and Settings are separate; All tools and Ctrl+K retain every previous workspace destination. Primary labels are localized in the 30 supported languages; detailed research controls still use English.

### Academic research suite
Discover supports Crossref, OpenAlex and Semantic Scholar (optional OPENALEX_API_KEY and SEMANTIC_SCHOLAR_API_KEY environment variables; respect provider quotas). Zotero-compatible RIS import/export exchanges core reference metadata, not a live account or attachment sync. A review protocol records the question and eligibility criteria, imports bounded saved scholarly searches or RIS batches, deduplicates DOI and title/year candidates, preserves screening decisions and exclusion reasons, and exports CSV or a JSON audit record. Citation networks show only returned direct references between papers in a saved search. Abstracts are displayed when supplied by the source. Search coverage is not exhaustive and counts are not a complete PRISMA report.
Analyze supports revision-linked qualitative codes, themes and memos and a structured methodology consultation draft. Write supports editable DOCX drafts with headings, references, figures and rendered equations, immutable manuscript snapshots, manually attributed supervisor comments and local PDF text-overlap checks. These are local workflow tools, not collaborative Word tracked changes, plagiarism detection, or verified methodology recommendations. Review institutional formatting, consent, evidence and citation requirements yourself.

### Autonomous literature researcher
In Discover, start a bounded public research run. The researcher searches OpenAlex, Crossref and Semantic Scholar, stores search receipts, merges candidates, imports them into the screening register, and checks at most 12 candidates. An independent Crossref DOI lookup must agree on DOI, normalized title, year and first author before an OpenAlex or Semantic Scholar abstract enters the synthesis evidence pool. The pool contains at most eight abstracts. Search and verification steps are checkpointed in the project database; resume an interrupted run using its saved ID. Public search failures are recorded without pretending the source returned no relevant papers.
Review the exact evidence and optionally authorize one request to a configured model for structured claims and research-gap hypotheses. Unknown evidence IDs and non-verbatim quotations are rejected. The researcher generates an extractive evidence document even without a model, and can save the draft as a versioned Research IDE manuscript. This is abstract-level exploratory synthesis, not full-text systematic review, independent claim entailment, automated eligibility screening, or a proof of novelty. A model request that was interrupted is not automatically repeated. No manuscript is overwritten automatically.

### Full-text scientific reviews
After a literature run independently matches citations, the Discover workflow offers a bounded full-text review (at most eight candidate DOIs, three acquired articles). Europe PMC's official OA XML API is used first; NCBI PMC E-utilities provide a fallback on repository outages or missing records. The fallback checks exact DOI in summary metadata before XML retrieval. Only explicit CC BY or CC0 articles with matching DOI/title and usable article body are accepted. Original XML attachments, SHA-256, license, repository receipts, section/paragraph locations and selected excerpts remain project-scoped. No paywall bypass or arbitrary publisher scraping is used.
The extraction model produces structured methodology, sample size, findings and limitations with exact quotation links; missing fields are null. Possible conflicts need distinct studies and a comparability caveat. A separate, differently named reviewing model must assess every item as supported, contradicted or insufficient, citing exact excerpts. Each model call requires explicit confirmation, with a bounded 6,000-token output budget; no automatic paid retries. Only reviewer-supported material can enter the generated literature chapter. Gap hypotheses lead to linked, bounded public follow-up searches after confirmation. The chapter is saved as a new versioned manuscript artifact without modifying the current paper.
Limits: PMC coverage favors biomedical and life sciences. The system analyzes selected body excerpts rather than every paragraph/table, does not establish claim truth or novelty, and different model IDs do not guarantee statistical independence. A researcher should review the original study and final manuscript. The live pilot confirmed acquisition and provenance; model extraction and review were verified with synthetic fixture outputs only.

### Evidence retrieval benchmark (2026-12-11)
Full-text review now selects up to eight 750-character windows per article using BM25 over the research question, retaining a relevant window from methods, results and discussion when present. Passage provenance includes body paragraph and character offset. The previous section-based selector is retained as a benchmark control. On Evidence Inference (pinned revision in benchmarks/evidence-inference/manifest.json), 40 validation articles and 40 held-out articles were sampled before scoring. The hybrid method recovered 76/96 alignable held-out prompts, versus 19/96 for the previous method; across all 101 evaluated prompts, 76/101 versus 19/101. Results measure exact normalized clinician-annotated passage recovery only, not the truth of conclusions or LLM extraction accuracy. The test slice is now consumed; use a new independently frozen slice for subsequent model selection. No model API was called.

### Visual research studio
The Research library has independent labeled equation and figure forms, explicit pre-save rendered previews, local PNG/JPEG/WebP attachment previews, and a foreground operation timer. Asset drafts are retained per project within the current session. Uploaded images remain separate attachments; they are not automatically inserted into paper exports or sent to AI providers. See [dark mode screenshot](docs/screenshots/visual-studio-dark.png) and [light mode screenshot](docs/screenshots/visual-studio-light.png). Screenshots use synthetic research data.
