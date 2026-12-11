# Intelligent SMS Assistant

An iPhone-first, consent-based assistant that analyzes participant-provided message excerpts and offers private reply, translation, and scheduling suggestions. It never sends messages automatically.

## Product principles

- Apple Messages remains the user-facing messaging app.
- Each participant independently opts in and can disable assistance at any time.
- AI processing consent is separate from basic assistance consent.
- Calendar data stays on each participant's device. The backend accepts only coarse availability values: `available`, `busy`, or `unknown`.
- No SMS gateway or covert message interception.
- iOS Shortcuts automations are optional triggers; behavior and available message context vary by iOS version and must be validated on real devices.

## Backend status

The FastAPI backend includes participant bearer-token authentication, persistent per-participant opt-in preferences, separate AI-processing consent, message analysis, coarse calendar context, editable reply suggestions, and API tests. Preferences are stored in SQLite; message content is not stored by the preferences module.

### Run locally

Requires Python 3.11 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `ASSISTANT_API_TOKENS` in your shell to a JSON object mapping participant IDs to separate, long random tokens. Example:

```bash
export ASSISTANT_API_TOKENS='{"alice":"replace-with-a-long-random-token","bob":"replace-with-another-long-random-token"}'
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive docs are at `/docs`.

Run tests from the `backend` directory:

```bash
pytest -q
```

### Participant opt-in and privacy controls

Every participant starts opted out. After authenticating with their own bearer token, the participant can read their private settings:

```http
GET /v1/preferences
Authorization: Bearer YOUR_PRIVATE_TOKEN
```

To enable the assistant using local rules only:

```http
PUT /v1/preferences
Authorization: Bearer YOUR_PRIVATE_TOKEN
Content-Type: application/json

{
  "assistance_enabled": true,
  "ai_processing_consent": false,
  "consent_version": "privacy-v1"
}
```

AI processing is a separate, optional permission. Only after reviewing the AI disclosure below should a participant set `ai_processing_consent` to `true`. Disabling assistance requires AI consent to be false and blocks all protected assistance routes for that participant. Preferences are isolated by participant ID and stored in SQLite.

The current consent version is `privacy-v1`. If the disclosure changes, increment the server's `CONSENT_VERSION` and require participants to review the new wording before opting in again.

### Choose an AI provider

AI is **off by default**. Set one provider on the backend host:

| `AI_PROVIDER` | Behavior | Credential |
|---|---|---|
| `rules` | Deterministic local rules; no model request | None |
| `anthropic` | Claude through Anthropic Messages API | `ANTHROPIC_API_KEY` |
| `openai` | OpenAI Responses API | `OPENAI_API_KEY` |
| `local` | Qwen or another model through a local OpenAI-compatible server | Usually none |

The participant's `ai_processing_consent` must also be true before any message excerpt is sent to a model. Provider failure falls back to local deterministic rules.

#### Claude / Anthropic

A Claude Pro subscription gives access to Claude's consumer app, **not automatically to Anthropic API usage**. Create a separate API key in the Anthropic Console and configure API billing there. Do not enter your Claude account password or reuse your consumer login cookie.

PowerShell example:

```powershell
$env:AI_PROVIDER = "anthropic"
$env:ANTHROPIC_API_KEY = "YOUR_ANTHROPIC_API_KEY"
$env:ANTHROPIC_MODEL = "claude-sonnet-4-5-20250929"
```

#### Local Qwen on your Windows PC

Run Qwen through Ollama's OpenAI-compatible endpoint. The backend sends requests to `LOCAL_LLM_BASE_URL + /chat/completions`.

**Pull and run a Qwen model** in PowerShell (choose a model tag and size your PC can handle):

```powershell
ollama list
ollama pull qwen2.5:7b
ollama run qwen2.5:7b
```

Exit the interactive chat with `/bye`. Ollama normally runs its local API in the background on port 11434. In a PowerShell window where you run the backend:

```powershell
$env:AI_PROVIDER = "local"
$env:LOCAL_LLM_BASE_URL = "http://127.0.0.1:11434/v1"
$env:LOCAL_LLM_MODEL = "qwen2.5:7b"
$env:LOCAL_LLM_API_KEY = ""
python -m uvicorn app.main:app --reload
```

Use the exact model tag shown by `ollama list`. Ollama's OpenAI-compatible API supports chat completions and JSON mode.

**Important network boundary:** `127.0.0.1` means the machine running the FastAPI backend. If the backend is deployed in the cloud, it will point to the cloud server—not your Windows PC. To keep Qwen local, run the backend on your PC, or deliberately set up a private authenticated network connection. Do not expose llama.cpp or Ollama directly to the public internet. The iPhone app currently requires an HTTPS backend URL; a local Windows backend therefore needs a secure HTTPS/private-network arrangement before the phone can connect to it.

#### Privacy and participant disclosure

When a cloud provider (Anthropic or OpenAI) is selected, submitted message excerpts and relevant request context are transmitted to that provider. With the local provider, requests go to the configured local model server; they stay on the PC only if the backend and model server are actually running there and no external proxy/forwarding is configured. Calendar event details are never sent; only coarse availability may be included.

**AI disclosure for participants:** "If I enable AI processing, the message excerpt I submit, plus the tone and coarse availability I provide, may be sent to the configured AI provider to generate analysis or reply suggestions. With a local model, the excerpt is sent to the configured local model server. My calendar events are not uploaded. I can withdraw this permission by turning AI processing consent off or disabling assistance. Suggestions are drafts and are never sent automatically."

Keep all API keys on the backend host, never in an iPhone Shortcut, app bundle, or Git commit. Review provider terms and data controls before using real conversations. This project does not intentionally log or persist message content in the provider adapter.

### API endpoints

All `/v1` endpoints require an individual participant bearer token.

- `GET /v1/profile`
- `GET /v1/preferences`
- `PUT /v1/preferences`
- `POST /v1/messages/analyze`
- `POST /v1/calendar/context`
- `POST /v1/suggestions/generate`
- `POST /v1/feedback`

### Persistence and deployment note

Set `ASSISTANT_PREFERENCES_DB` to a durable, access-controlled SQLite file path in production. If running in Docker, mount a persistent volume for the database directory; otherwise preferences may be lost when the container is replaced. Protect the database file and backups because they contain participant consent settings. Use HTTPS and a secrets manager for bearer tokens and provider keys. This prototype does not yet provide self-service token revocation or account deletion.

## Develop from a Windows PC

See [docs/windows-pc-setup.md](docs/windows-pc-setup.md) for Windows installation, local backend setup, automated tests, and hosted macOS iOS builds.

## Native iPhone app (Step 6)

A SwiftUI iOS 17+ client is available in [`ios/`](ios/README.md). It includes participant settings, Keychain token storage, consent controls, and private reply-draft suggestions. Generate the Xcode project with XcodeGen and build on macOS; signing and real-device validation are still required. The app does not read Apple Messages or send messages.

## Automatic iPhone Messages ingestion pilot

See [docs/automatic-shortcut-ingestion.md](docs/automatic-shortcut-ingestion.md) for the new Message Personal Automation bridge, dedicated ingestion-only credentials, persistent participant-isolated conversation history, and on-device validation checklist. This is a configured Shortcut workflow, not an installable Shortcut export. Universal all-sender capture is not guaranteed by iOS. For a private iPhone-to-Windows pilot without a public API endpoint, follow [docs/tailscale-private-pilot.md](docs/tailscale-private-pilot.md).

## Important iOS limitations

iOS does not provide a general-purpose API for silently reading all SMS/iMessage threads, monitoring every incoming and outgoing message continuously, or sending messages invisibly in the background. Message Personal Automations and Shortcuts capabilities vary by device, OS version, and user settings. Treat automation as a user-configured convenience, not guaranteed interception.

## Roadmap

- [x] Initial FastAPI service and v1 route scaffolding
- [x] Per-participant bearer-token authentication
- [x] Persistent per-participant assistance opt-in and separate AI consent controls
- [x] Configurable AI providers with local fallback and consent gating
- [x] Document a consent-based iOS Shortcuts prototype flow (real-device validation remains outstanding)
- [x] Add native SwiftUI iPhone client source and project configuration (Xcode/device validation outstanding)
- [x] Add scoped Shortcut-only ingestion credentials and authenticated message ingestion
- [x] Persist participant-isolated conversation history with deduplication and bounded context analysis
- [ ] Validate universal Message-trigger capture on a physical iPhone
- [ ] Self-service token revocation and account deletion
- [ ] Persist feedback safely with retention controls
- [x] Run backend tests in CI and build the backend Docker image
- [ ] Add deployment and operational security guidance
