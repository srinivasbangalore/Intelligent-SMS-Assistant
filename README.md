# Intelligent SMS Assistant

An iPhone-first, consent-based assistant that analyzes SMS conversations and offers private reply, translation, and scheduling suggestions. It never sends messages automatically.

## Product principles

- Apple Messages remains the user-facing messaging app.
- Suggestions are private to each opted-in participant and require an explicit human action.
- Calendar data stays on each participant's device. The backend accepts only coarse availability values: `available`, `busy`, or `unknown`.
- No SMS gateway or covert message interception.
- iOS Shortcuts automations are optional triggers; behavior and available message context vary by iOS version and must be validated on real devices.

## Backend status

The FastAPI backend includes participant bearer-token authentication, message analysis, coarse calendar context, editable reply suggestions, feedback endpoint scaffolding, a Dockerfile, and API tests. Message analysis and reply drafting can use either deterministic local rules or an explicitly enabled OpenAI provider.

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

### Optional AI provider

AI is **off by default**. The default `AI_PROVIDER=rules` mode uses deterministic local heuristics and makes no AI-provider request.

To enable OpenAI, set these server-side environment variables:

```bash
export AI_PROVIDER=openai
export OPENAI_API_KEY='your-server-side-api-key'
export OPENAI_MODEL='gpt-4.1-mini'
```

When enabled, the backend sends the submitted message excerpt, selected tone, and coarse availability (if supplied) to the OpenAI Responses API to produce structured analysis or draft replies. Do this only after informing each participant and obtaining their opt-in. Review the provider's current data controls and terms before production use. Keep the API key on the server; never place it in an iPhone Shortcut or app bundle. If the provider is unavailable or returns invalid data, the service falls back to local rules. No message content is intentionally logged or persisted by this feature.

### API endpoints

All `/v1` endpoints require an individual participant bearer token.

- `GET /v1/profile`
- `POST /v1/messages/analyze`
- `POST /v1/calendar/context`
- `POST /v1/suggestions/generate`
- `POST /v1/feedback`

Example request:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"Can we meet tomorrow at 3pm?"}' \
  http://127.0.0.1:8000/v1/messages/analyze
```

Feedback is accepted but is not persisted yet. Calendar context is not stored; only the supplied coarse availability is used for the current response.

## iPhone Shortcuts prototype guide

See [docs/ios-shortcuts-setup.md](docs/ios-shortcuts-setup.md) for step-by-step instructions to build a private, consent-based "Suggest a reply" Shortcut, optionally connect a Messages Personal Automation, keep calendar checks on-device, and display suggestions without sending messages. This is a manual configuration guide, not an installable Shortcut export; validate behavior on the target iOS version.

## Important iOS limitations

iOS does not provide a general-purpose API for silently reading all SMS/iMessage threads, monitoring every incoming and outgoing message continuously, or sending messages invisibly in the background. Message Personal Automations and Shortcuts capabilities vary by device, OS version, and user settings. Treat automation as a user-configured convenience, not guaranteed interception.

## Roadmap

- [x] Initial FastAPI service and v1 route scaffolding
- [x] Per-participant bearer-token authentication
- [x] Initial API tests and Dockerfile
- [ ] Execute tests in CI and add coverage for edge cases
- [ ] Persist opt-in profiles and feedback safely
- [x] Add an optional AI provider for richer analysis and suggestions (provider credentials and participant opt-in required)
- [x] Document a consent-based iOS Shortcuts prototype flow (real-device validation remains outstanding)
- [ ] Add deployment and operational security guidance
