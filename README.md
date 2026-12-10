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

The API is then available at `http://127.0.0.1:8000`; interactive docs are at `/docs`.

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

AI processing is a separate, optional permission. Only after reviewing the AI disclosure below should a participant set `ai_processing_consent` to `true`. Disabling assistance requires AI consent to be false and blocks all analysis, calendar-context, suggestions, and feedback routes for that participant. Preferences are isolated by participant ID and stored in SQLite.

The current consent version is `privacy-v1`. If the disclosure changes, increment the server's `CONSENT_VERSION` and require participants to review the new wording before opting in again.

### Optional AI provider

AI is **off by default**. The default `AI_PROVIDER=rules` mode uses deterministic local heuristics and makes no AI-provider request.

To enable OpenAI on the server:

```bash
export AI_PROVIDER=openai
export OPENAI_API_KEY='your-server-side-api-key'
export OPENAI_MODEL='gpt-4.1-mini'
```

A participant's `ai_processing_consent` must also be true before any excerpt is sent to the OpenAI Responses API. When enabled, the submitted message excerpt, selected tone, and coarse availability (if supplied) are sent to OpenAI to produce structured analysis or draft replies. Obtain informed consent before enabling this, and review the provider's current data controls and terms. Keep the API key on the server; never put it in an iPhone Shortcut or app bundle. If the provider fails or returns invalid data, the service falls back to local rules. The feature does not intentionally log or persist message content.

**AI disclosure for participants:** "If I enable AI processing, the message excerpt I submit, plus the tone and coarse availability I provide, may be sent to the configured AI provider to generate analysis or reply suggestions. My calendar events are not uploaded. I can withdraw this permission by turning AI processing consent off or disabling assistance. Suggestions are drafts and are never sent automatically."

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

Set `ASSISTANT_PREFERENCES_DB` to a durable, access-controlled SQLite file path in production. If running in Docker, mount a persistent volume for the database directory; otherwise preferences may be lost when the container is replaced. Protect the database file and backups because they contain participant consent settings. Use HTTPS, a secrets manager for bearer tokens and the OpenAI key, and an authenticated administrative process for token rotation. This prototype does not yet provide self-service token revocation or account deletion.

## Develop from a Windows PC\n\nSee [docs/windows-pc-setup.md](docs/windows-pc-setup.md) for Windows installation, local backend setup, automated tests, and hosted macOS iOS builds.\n\n## Native iPhone app (Step 6)\n\nA SwiftUI iOS 17+ client is available in [`ios/`](ios/README.md). It includes participant settings, Keychain token storage, consent controls, and private reply-draft suggestions. Generate the Xcode project with XcodeGen and build on macOS; signing and real-device validation are still required. The app does not read Apple Messages or send messages.\n\n## iPhone Shortcuts prototype guide

See [docs/ios-shortcuts-setup.md](docs/ios-shortcuts-setup.md) for instructions to configure participant consent and build a private, consent-based "Suggest a reply" Shortcut. This is a manual configuration guide, not an installable Shortcut export; validate behavior on the target iOS version.

## Important iOS limitations

iOS does not provide a general-purpose API for silently reading all SMS/iMessage threads, monitoring every incoming and outgoing message continuously, or sending messages invisibly in the background. Message Personal Automations and Shortcuts capabilities vary by device, OS version, and user settings. Treat automation as a user-configured convenience, not guaranteed interception.

## Roadmap

- [x] Initial FastAPI service and v1 route scaffolding
- [x] Per-participant bearer-token authentication
- [x] Persistent per-participant assistance opt-in and separate AI consent controls
- [x] Configurable AI provider with local fallback and consent gating
- [x] Document a consent-based iOS Shortcuts prototype flow (real-device validation remains outstanding)\n- [x] Add native SwiftUI iPhone client source and project configuration (Xcode/device validation outstanding)
- [ ] Self-service token revocation and account deletion
- [ ] Persist feedback safely with retention controls
- [ ] Execute tests in CI and add coverage for deployment and operational edge cases
- [ ] Add deployment and operational security guidance
