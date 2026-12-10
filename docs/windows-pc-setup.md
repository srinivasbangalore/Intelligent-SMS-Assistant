# Windows PC setup and testing

You can edit the repository, run the FastAPI backend, and run its automated tests entirely on Windows. A native iOS app still needs Apple's Xcode toolchain on macOS; the repository's GitHub Actions workflow uses a hosted macOS runner for an unsigned iOS Simulator build.

## 1. Install Windows tools

Install:
- Git for Windows: https://git-scm.com/download/win
- Python 3.12 (enable the Python Launcher): https://www.python.org/downloads/windows/
- Visual Studio Code: https://code.visualstudio.com/

Open PowerShell and check:

```powershell
git --version
py -3.12 --version
```

## 2. Clone the project

```powershell
New-Item -ItemType Directory -Force "$HOME\source" | Out-Null
Set-Location "$HOME\source"
git clone https://github.com/srinivasbangalore/Intelligent-SMS-Assistant.git
Set-Location Intelligent-SMS-Assistant
code .
```

## 3. Create a Python environment and install the backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again.

## 4. Configure participant credentials

Generate two different random tokens (run this twice):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set the values in the same PowerShell window:

```powershell
$env:ASSISTANT_API_TOKENS = '{"alice":"PASTE_FIRST_RANDOM_TOKEN_HERE","bob":"PASTE_SECOND_RANDOM_TOKEN_HERE"}'
$env:ASSISTANT_PREFERENCES_DB = "$PWD\data\participant_preferences.sqlite3"
$env:AI_PROVIDER = "rules"
```

Do not commit real bearer tokens, API keys, or a populated `.env` file.

## 5. Run tests and start the backend

```powershell
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs. In Swagger, authorize with `Bearer YOUR_ALICE_TOKEN`, inspect `GET /v1/preferences`, and opt in using `PUT /v1/preferences`. AI processing must be explicitly enabled per participant; leave it false for local-rule tests. Stop the server with Ctrl+C.

## 6. Select your AI model

AI is off by default. Choose exactly one provider in the PowerShell window **before starting/restarting Uvicorn**. Every participant must separately set `ai_processing_consent: true` after reviewing the provider disclosure.

### Claude through Anthropic API

Claude Pro does not include Anthropic API access. You need a separate API key and API billing from the Anthropic Console:

```powershell
$env:AI_PROVIDER = "anthropic"
$env:ANTHROPIC_API_KEY = "PASTE_ANTHROPIC_API_KEY_HERE"
$env:ANTHROPIC_MODEL = "claude-sonnet-4-5-20250929"
```

Never enter your Claude password or consumer login cookie. Keep the API key private and do not commit it.

### Qwen running locally with Ollama

In PowerShell, see which models are already installed:

```powershell
ollama list
```

If you need a Qwen model, download one (this example uses a 7B model; choose a size your PC can run):

```powershell
ollama pull qwen2.5:7b
ollama run qwen2.5:7b
```

Ollama's Windows app normally runs its local API in the background at port 11434. Exit the interactive chat with `/bye`. In the backend PowerShell window:

```powershell
$env:AI_PROVIDER = "local"
$env:LOCAL_LLM_BASE_URL = "http://127.0.0.1:11434/v1"
$env:LOCAL_LLM_MODEL = "qwen2.5:7b"
$env:LOCAL_LLM_API_KEY = ""
```

Use the exact model tag shown by `ollama list`. Ollama accepts OpenAI-compatible chat-completion requests at `http://127.0.0.1:11434/v1/chat/completions` and supports JSON response mode.

**Local networking note:** the model URL is resolved from the machine running FastAPI. If FastAPI runs in the cloud, `127.0.0.1` points to the cloud machine, not your PC. Run both FastAPI and Qwen on your PC for a local-only setup. Do not expose the model server directly to the public internet. The iPhone app requires HTTPS, so connecting a phone to a locally hosted backend requires a secure HTTPS/private-network setup.

### Provider privacy

Anthropic/OpenAI send submitted excerpts to the selected cloud provider. The local option sends excerpts to the configured model server; they remain on your PC only when both FastAPI and the model server run there and no external proxy is used. Calendar events are never uploaded; only coarse availability may be included. API keys belong only in backend environment variables, never in the iPhone app or Shortcut.

## 7. Build the iPhone app without owning a Mac

The iOS source is in this repository. Open https://github.com/srinivasbangalore/Intelligent-SMS-Assistant/actions, select **iOS build**, and download the `IntelligentSMSAssistant-simulator-app` artifact after a successful run. It is an unsigned simulator app, not an installable iPhone IPA. Real-device/TestFlight installation requires Apple signing credentials and a provisioning profile.

Codemagic is another hosted macOS option: https://codemagic.io/ and https://docs.codemagic.io/yaml-quick-start/building-a-native-ios-app/.

## 8. Connect the iPhone app to a backend

The iPhone app intentionally accepts HTTPS server URLs only. Before connecting a real iPhone, deploy or securely expose the backend using HTTPS, configure unique participant bearer tokens, use durable storage for preferences, and test with non-sensitive sample text. Do not expose a development server directly to the public internet.

## What Windows cannot do

- Run Xcode or the iOS Simulator locally.
- Sign an iOS app with Apple's Xcode signing toolchain.
- Install a development build on an iPhone from an unsigned simulator artifact.

Windows can remain your main development PC. GitHub Actions or Codemagic supplies the hosted macOS build machine.
