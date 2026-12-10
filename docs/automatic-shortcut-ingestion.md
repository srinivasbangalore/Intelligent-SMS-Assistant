# Automatic Messages-to-Assistant ingestion (iPhone prototype)

This is the first automatic-ingestion milestone for the existing Apple Messages app. It uses a Messages Personal Automation to send a message event to the assistant backend. It does **not** replace Messages, read the full Messages database, capture outgoing messages, or send replies.

## Important iOS limitation

Apple documents the Message trigger with two filters: **Sender** and **Message Contains**. It does not document a guaranteed unrestricted inbox subscription. A blank-filter automation may or may not be available on a particular iOS release. Test this before relying on it.

The Shortcut input must also be verified on the actual iPhone. Do not assume it contains a stable thread ID or sender metadata. If sender metadata is unavailable, assign a stable conversation ID and sender label in the automation; that can require one automation per sender. Group chats need their own stable conversation ID.

## Data flow

1. iOS Messages receives a message.
2. A user-configured Message Personal Automation runs a Shortcut.
3. The Shortcut posts available message text, sender label, conversation ID, and timestamp to POST /v1/ingest/messages.
4. The backend authenticates a dedicated Shortcut-only token, checks the participant's assistance opt-in, stores the message in a participant-isolated SQLite database, deduplicates retries when the same event identity is supplied, and analyzes up to the latest 12 messages in that conversation.
5. The normal app bearer token can read the participant's conversation list and history.
6. The assistant returns analysis only. No message is sent.

## Backend configuration (Windows PowerShell)

The existing ASSISTANT_API_TOKENS remain the full app credentials. Create a **different** long random token for each participant's Shortcut. These tokens can only ingest messages; they cannot read conversation history, change preferences, or call suggestion endpoints.

Generate a dedicated token:

~~~powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
~~~

Configure the backend in the same PowerShell session (replace the example values):

~~~powershell
$env:ASSISTANT_API_TOKENS = '{"alice":"YOUR_EXISTING_APP_TOKEN"}'
$env:ASSISTANT_SHORTCUT_TOKENS = '{"alice":"YOUR_NEW_SHORTCUT_ONLY_TOKEN"}'
$env:ASSISTANT_PREFERENCES_DB = "$PWD\data\participant_preferences.sqlite3"
$env:ASSISTANT_CONVERSATIONS_DB = "$PWD\data\conversations.sqlite3"
$env:AI_PROVIDER = "local"
$env:LOCAL_LLM_BASE_URL = "http://127.0.0.1:11434/v1"
$env:LOCAL_LLM_MODEL = "qwen2.5:7b"
$env:LOCAL_LLM_API_KEY = ""
~~~

Set ASSISTANT_SHORTCUT_TOKENS for every participant who will use ingestion. IDs must already exist in ASSISTANT_API_TOKENS; each Shortcut token must be at least 32 characters and unique. Keep both databases on durable, access-controlled storage. Never commit tokens or expose Ollama directly to the internet.

Enable assistance separately using the participant's normal app token:

~~~http
PUT /v1/preferences
Authorization: Bearer YOUR_EXISTING_APP_TOKEN
Content-Type: application/json

{"assistance_enabled":true,"ai_processing_consent":false,"consent_version":"privacy-v1"}
~~~

AI processing is separately optional. Set ai_processing_consent to true only after reviewing the provider disclosure in the main README. Local Qwen stays on the PC only if FastAPI and Ollama both run there and no external proxy is configured.

## Create the Shortcut

First create a Shortcut named **Ingest Message**:

1. Add **Get Contents of URL**.
2. URL: https://YOUR-HOST.example/v1/ingest/messages.
3. Method: **POST**.
4. Request Body: **JSON**.
5. Add these JSON fields:
   - conversation_id: a stable text ID for this conversation, such as contact:alex. For a group chat, assign a separate stable ID.
   - sender: the sender label. Use the sender variable from the automation only if your iOS version actually exposes it; otherwise use the contact label associated with this automation.
   - text: **Shortcut Input** from the Message automation. Verify it is the actual incoming message text.
   - received_at: the current date formatted as ISO 8601. This is the automation's capture time, not necessarily the original carrier timestamp.
6. Add request headers:
   - Authorization: Bearer YOUR_SHORTCUT_ONLY_TOKEN
   - Content-Type: application/json
7. Optionally add **Show Notification** using the response's summary field while testing. Keep previews private. You can remove this action once ingestion is verified.
8. Do not add a **Send Message** action.

The Shortcut token is a secret stored in the Shortcut definition. It is deliberately less powerful than the app token, but anyone who obtains it could submit messages as that participant until the operator rotates it. Do not share the Shortcut or screenshots containing its headers.

## Attach it to a Message automation

1. Open **Shortcuts** and create a Personal Automation.
2. Choose the **Message** trigger.
3. First test whether your iOS version permits a trigger with no Sender and no Message Contains filter. Do not use a fake phrase or a single space as a catch-all.
4. If iOS requires a sender filter, select one test contact and create an automation for that sender. Set the matching conversation_id and sender values in the Shortcut. This is a limited pilot, not universal coverage.
5. Choose **Run Shortcut** and select **Ingest Message**.
6. If offered, turn off **Ask Before Running**. Also enable running while locked where the Shortcut's privacy settings allow it. Individual actions may still require permission.
7. Send a test message from that contact and inspect the backend response / conversation history. Confirm the body and sender are correct before enabling real conversations.

## Test the API

After opting in, use the dedicated Shortcut token:

~~~powershell
$body = @{
  conversation_id = "contact:alex"
  sender = "Alex"
  text = "Could we meet tomorrow at 3pm?"
  received_at = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json

Invoke-RestMethod -Uri "https://YOUR-HOST.example/v1/ingest/messages" -Method Post -Headers @{ Authorization = "Bearer YOUR_SHORTCUT_ONLY_TOKEN" } -ContentType "application/json" -Body $body
~~~

Use the normal app token to read history:

- GET /v1/conversations
- GET /v1/conversations/contact:alex/messages

The API stores message text, sender labels, conversation IDs, and timestamps so the assistant can use recent context. These records are private to the authenticated participant. This is sensitive data: secure the host, HTTPS endpoint, SQLite file, backups, and retention policy. The current prototype does not yet include in-app deletion or automated retention cleanup.

## Acceptance test / known gaps

- [ ] An automation with no sender/phrase filter is actually allowed by this iOS version.
- [ ] The automation receives the real incoming message body.
- [ ] Sender and conversation identity are correctly assigned.
- [ ] It runs automatically without a confirmation prompt.
- [ ] It runs while the phone is locked if that is a requirement.
- [ ] Two different senders land in separate conversations.
- [ ] Repeated delivery with the same event timestamp or source message ID is deduplicated.
- [ ] The normal app token can read history; the Shortcut token cannot.
- [ ] No reply is sent automatically.

If the first test fails because iOS requires a filter, Apple Messages does not provide the universal automatic capture needed for the original every-conversation goal. We can still automate selected senders, but should not disguise that limitation. This prototype does not capture outgoing messages and cannot reconstruct a complete thread from Messages.
