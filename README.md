# AutoResearch Desktop

A local Windows research workspace and optional monitoring client for the AutoResearch resident supervisor.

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
