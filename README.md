# Intelligent SMS Assistant

An iPhone-first, consent-based assistant that analyzes SMS conversations and offers private reply, translation, and scheduling suggestions. It never sends messages automatically.

## Product principles

- Apple Messages remains the user-facing messaging app.
- Suggestions are private to each opted-in participant and require an explicit human action.
- Calendar data stays on each participant's device. The backend receives only minimal availability values: `available`, `busy`, or `unknown`.
- No SMS gateway or covert message interception.
- iOS Shortcuts automations are optional triggers; behavior and available message context vary by iOS version and must be validated on real devices.

## Planned API

- `POST /v1/messages/analyze`
- `POST /v1/calendar/context`
- `POST /v1/suggestions/generate`
- `GET /v1/profile`
- `POST /v1/feedback`

## Architecture

1. Each participant explicitly opts in and receives an individual API token.
2. An iOS Shortcut may submit message text and minimal context to the FastAPI service.
3. Calendar availability is evaluated locally on that participant's iPhone; only the minimal availability result is shared.
4. The service returns suggestions for that participant only.
5. The iPhone presents suggestions privately. The user reviews and sends any reply manually in Apple Messages.

## Important iOS limitations

iOS does not provide a general-purpose API for silently reading all SMS/iMessage threads, monitoring every incoming and outgoing message continuously, or sending messages invisibly in the background. Message Personal Automations and Shortcuts capabilities vary by device, OS version, and user settings. Treat automation as a user-configured convenience, not guaranteed interception.

## Development status

This repository is being initialized. The API, iOS Shortcut workflow, privacy model, tests, and deployment configuration are planned implementation work.
