# iPhone Shortcuts integration (prototype guide)

This guide builds a **user-controlled suggestion workflow**. It does not install an automation profile, intercept Messages, or send replies. Each participant configures their own Shortcut and uses their own API token.

## What this prototype can and cannot do

- Apple Messages remains the messaging app; the Shortcut only sends text that the participant has chosen to provide.
- iOS Personal Automations for Messages can trigger on selected sender/message conditions, but available options and whether an automation can run without confirmation vary by iOS version and settings. Validate on the actual iPhone.
- Do not assume an automation can read an entire conversation, reliably capture outgoing messages, or run continuously in the background.
- The backend never sends an SMS/iMessage. It returns editable suggestions only.
- Calendar events stay on-device. The only calendar-related value sent to the API is one of `available`, `busy`, or `unknown`.
- Obtain the other participant's informed consent before forwarding any message content to the service. Do not enable this for group chats or sensitive conversations without everyone’s consent.

## Prerequisites

1. The FastAPI service is deployed behind HTTPS and reachable from the iPhone. Do not expose a development server directly to the public internet.
2. Each participant has their own participant ID and unique random bearer token (at least 32 characters), provisioned by the service operator.
3. Store each token only in that participant's own Shortcut. Never share tokens in a shared Shortcut, screenshot, chat, or repository.
4. Each participant has independently opted in and understands what message text is sent to the backend.

Set the API base URL and token as Shortcut variables. Example base URL: `https://YOUR-HOST.example`. Do not put real tokens in this repository.

## Build the "Suggest a reply" Shortcut

In the Shortcuts app, create a Shortcut named **Suggest a reply**:

1. Add **Ask for Input** (Text) with prompt "Paste the message you want help with". This deliberate input step avoids assuming that the automation can access message content.
2. Save the result as `MessageText`.
3. Add **Get Contents of URL**:
   - URL: `https://YOUR-HOST.example/v1/messages/analyze`
   - Method: POST
   - Request Body: JSON
   - JSON key `text`: Shortcut variable `MessageText`
   - Header `Authorization`: `Bearer YOUR_PRIVATE_TOKEN`
   - Header `Content-Type`: `application/json`
4. Optionally add a local calendar check before generating suggestions:
   - Use **Find Calendar Events** on this iPhone for the time window the participant is considering.
   - Evaluate the result locally. If there is a definite conflict, set `Availability` to `busy`; if there is a clear open window, set it to `available`; otherwise set it to `unknown`.
   - Do not pass event titles, attendees, locations, notes, calendars, or event identifiers to the API.
   - If the message does not identify a reliable time window, leave availability as `unknown`. A person should review the interpretation.
5. Add a second **Get Contents of URL**:
   - URL: `https://YOUR-HOST.example/v1/suggestions/generate`
   - Method: POST
   - Request Body: JSON
   - JSON key `incoming_message`: `MessageText`
   - JSON key `availability`: `Availability` (or the literal `unknown`)
   - JSON key `tone`: `friendly` (or `neutral` / `professional`)
   - Use the same Authorization and Content-Type headers.
6. Use **Get Dictionary Value** for `suggestions`, then **Choose from List` or **Show Result** to display the reply options privately.
7. Do not add **Send Message**. Copy or manually edit a suggestion and return to Messages to decide whether to send it yourself.

### Optional: Message Personal Automation

If your iOS version offers a Messages trigger under Automation:

1. Create a Personal Automation with the Messages trigger and select a narrow sender or message condition.
2. Choose **Run Shortcut** and select **Suggest a reply**, if this action is available in your iOS version.
3. Review the automation's confirmation/run settings. Choose the most transparent setting available; test whether it requires confirmation.
4. The Shortcut still asks the participant to paste or explicitly provide the text. Do not rely on the trigger to expose a full thread or outgoing messages.
5. Keep notifications private on the device. Do not send suggestions to the other participant.

If the Messages trigger or Run Shortcut behavior is unavailable or unreliable, launch **Suggest a reply** manually from the Shortcuts app or share sheet. Manual invocation is the supported fallback.

## API request examples

Message analysis:

```http
POST /v1/messages/analyze
Authorization: Bearer YOUR_PRIVATE_TOKEN
Content-Type: application/json

{"text":"Could we meet tomorrow at 3pm?"}
```

Suggestion generation:

```http
POST /v1/suggestions/generate
Authorization: Bearer YOUR_PRIVATE_TOKEN
Content-Type: application/json

{
  "incoming_message": "Could we meet tomorrow at 3pm?",
  "availability": "unknown",
  "tone": "friendly"
}
```

The response includes `suggestions` and `requires_user_review: true`.

## Privacy and safety checklist

- [ ] Each participant has explicitly opted in.
- [ ] Each participant uses a separate token and private Shortcut.
- [ ] The service is HTTPS-only; tokens are not embedded in shared files.
- [ ] Only the minimum message excerpt needed for the request is submitted.
- [ ] Calendar checks happen locally; only coarse availability is submitted.
- [ ] No event details, full conversation history, or contact list is uploaded.
- [ ] No automatic message-sending action is present.
- [ ] Notifications and Shortcut results are not visible on a shared lock screen.
- [ ] Participant can disable/delete their automation and revoke their token.

## Limitations and next steps

This is a manual-assisted prototype guide, not an installable Shortcut export. Apple changes Shortcuts action names and automation behavior across iOS releases. Confirm each action on the target device before relying on it. The current backend does not persist calendar context or feedback and uses deterministic reply rules rather than a hosted language model.
