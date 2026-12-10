# Automatic Messages-to-Assistant ingestion (iPhone prototype)

This is the first automatic-ingestion milestone for the existing Apple Messages app. It uses a Messages Personal Automation to send a message event to the assistant backend. It does **not** replace Messages, read the full Messages database, capture outgoing messages, or send replies.

## iOS 27.0.1 trigger behavior and limits

Apple's iOS 27 Shortcuts guide documents Message triggers with **Sender** and **Message Contains** criteria, but does not promise an unrestricted all-message inbox subscription. A practical community-reported workaround is to change the trigger's Sender selector to **Message** and enter a single space in the contains field. That matches messages containing a space, which covers many ordinary texts, but it is **not universal**: one-word messages, many verification codes, and some short notifications may contain no space. Treat this as a coverage experiment, not a guarantee. Do not silently label it 'every message'.

The iOS 27 editor also moved automations into **Library → Automation** and adds the trigger as the first step of a shortcut. Test whether the trigger accepts no filters first. Then test the single-space fallback separately. Finally, inspect the actual trigger input on-device: do not assume it includes a stable thread ID or sender metadata. **Confirmed on the project owner's iOS 27.0.1 device:** the Message trigger fires when Message Contains is set to one literal space, and Quick Look exposes only the message body—not the sender/contact. Therefore a catch-all shortcut cannot reliably assign messages to the right conversations. Use a separate sender-filtered Personal Automation for each contact, with that contact's fixed sender label and conversation ID in its request body. Group chats need their own dedicated automation and stable conversation ID. This is a per-contact setup, not automatic discovery of every sender.

Apple confirms Message automations can run automatically and documents **Allow Running When Locked**, but individual actions may still need permissions.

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

## Attach it to a Message automation (iOS 27.0.1)

1. Open **Shortcuts → Library → Automation → +**. If the editor opens on a description screen, tap **Edit**.
2. In the editor, choose **Automation → Communication → Message**. The Message trigger becomes the first step.
3. First try leaving both criteria empty, if the UI permits it. Save and test with a normal sentence, a one-word message, and a verification code.
4. If a blank trigger is not accepted, try the reported broad-match workaround: change the trigger selector from **Sender** to **Message**, then set **Message Contains** to one literal space. This catches messages with a space only. It will miss some one-word texts and codes, so it is not full coverage.
5. On the project owner's device, **Quick Look confirmed that the trigger input contains only the message body; sender/contact metadata is absent**. Do not map a guessed sender or conversation identifier.
6. Create one sender-filtered Personal Automation per contact you want to ingest. In each automation, set **Sender** to that exact contact and retain the single-space **Message Contains** condition required by your device. Duplicate the `Ingest Message` shortcut for each contact (for example, `Ingest Message - Alex`), and in that copy set a fixed `sender` label and unique `conversation_id` for that contact in the POST JSON body. Map the trigger's message-body variable (the one verified by Quick Look) to `text`. Use a distinct shortcut/automation identity for every group chat as well. This duplicates a small amount of configuration, but prevents messages from different people being mixed together. A single catch-all automation cannot provide correct sender attribution with the currently observed input.
7. Set the automation to run without confirmation (**Confirm Before Run** off, if shown). In the shortcut's **Info → Privacy**, enable **Allow Running When Locked**. Some individual actions may still require permission.
8. Send test messages from multiple contacts and from a number not saved in Contacts. Confirm the sender and conversation mapping in the backend before enabling broader use.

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

- [ ] A blank-filter Message trigger is accepted and fires for all test message types, or the exact limitations of the single-space fallback are documented.
- [x] The automation receives the real incoming message body.
- [x] Device test confirms sender metadata is not exposed in Quick Look.
- [ ] Sender-filtered automations with fixed sender labels and conversation IDs are configured for each contact to be ingested.
- [ ] Sender and conversation identity are correctly assigned.
- [ ] It runs automatically without a confirmation prompt.
- [ ] It runs while the phone is locked if that is a requirement.
- [ ] Two different senders land in separate conversations.
- [ ] Repeated delivery with the same event timestamp or source message ID is deduplicated.
- [ ] The normal app token can read history; the Shortcut token cannot.
- [ ] No reply is sent automatically.

The tested single-space workaround will miss messages without spaces. Because the tested trigger input exposes only message text, each contact requires a sender-filtered automation with a fixed identity. This is a useful pilot, not universal capture. This prototype does not capture outgoing messages and cannot reconstruct a complete thread from Messages.


## Delete stored message data

The authenticated iOS app bearer token can permanently delete stored message content:

- Delete one conversation: `DELETE /v1/conversations/{conversation_id}`
- Delete all ingested messages for the signed-in participant: `DELETE /v1/messages`

Both endpoints return the number of deleted messages. The all-messages endpoint remains available after assistance is switched off, so a participant can turn the feature off and then erase their stored message history. The Shortcut-only ingestion token cannot read or delete history. Deletion applies to the assistant's SQLite message store; it does not delete messages from Apple Messages or copies already sent to an AI provider.
