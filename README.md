# Intelligent SMS Assistant

An iPhone-first, consent-based assistant that analyzes SMS conversations and offers private reply, translation, and scheduling suggestions. It never sends messages automatically.

## Product principles

- Apple Messages remains the user-facing messaging app.
- Suggestions are private to each opted-in participant and require an explicit human action.
- Calendar data stays on each participant's device. The backend accepts only coarse availability values: `available`, `busy`, or `unknown`.
- No SMS gateway or covert message interception.
- iOS Shortcuts automations are optional triggers; behavior and available message context vary by iOS version and must be validated on real devices.

## Backend status

The first FastAPI API milestone is committed under `backend/`. It includes bearer-token participant authentication, message scheduling heuristics, coarse calendar context, editable reply starters, feedback endpoint scaffolding, a Dockerfile, and initial API tests.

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

The initial analysis and reply suggestions use simple deterministic rules, not an external AI model. Feedback is accepted but is not persisted yet. Calendar context is not stored; only the supplied coarse availability is echoed in the response.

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
- [ ] Add a configurable AI provider for richer analysis and suggestions
- [x] Document a consent-based iOS Shortcuts prototype flow (real-device validation remains outstanding)
- [ ] Add deployment and operational security guidance
