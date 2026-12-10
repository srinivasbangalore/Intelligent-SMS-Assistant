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
```

The commands above create the folder if it does not already exist.

Open the folder in VS Code:

```powershell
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

If PowerShell blocks activation, run this in the current PowerShell window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 4. Configure local-only test credentials

Generate two different random tokens. Run this twice:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set the values in the same PowerShell window. Replace both examples with the generated values:

```powershell
$env:ASSISTANT_API_TOKENS = '{"alice":"PASTE_FIRST_RANDOM_TOKEN_HERE","bob":"PASTE_SECOND_RANDOM_TOKEN_HERE"}'
$env:ASSISTANT_PREFERENCES_DB = "$PWD\data\participant_preferences.sqlite3"
$env:AI_PROVIDER = "rules"
```

Do not commit real bearer tokens, API keys, or a populated `.env` file. Keep AI off while doing local tests.

## 5. Run the full backend test suite

From the `backend` directory, with the virtual environment active:

```powershell
python -m pytest -q
```

The expanded suite currently passes 45 tests in GitHub Actions. Your local result should also show 45 passed when using the same commit and dependency versions. If it differs, copy the full error output before changing code.

## 6. Run the API locally

In that same PowerShell window:

```powershell
python -m uvicorn app.main:app --reload
```

Open:
- API health: http://127.0.0.1:8000/health
- Interactive API documentation: http://127.0.0.1:8000/docs

In Swagger, click **Authorize** and enter `Bearer YOUR_ALICE_TOKEN`. Try `GET /v1/preferences` first. It should show both consent flags as false. Then use `PUT /v1/preferences` to opt in with `ai_processing_consent: false`, and test `POST /v1/suggestions/generate`.

For example:

```json
{
  "assistance_enabled": true,
  "ai_processing_consent": false,
  "consent_version": "privacy-v1"
}
```

Use the Bob token separately and verify Bob remains opted out. Turn Alice's assistance off and verify her suggestions request returns HTTP 403. Do not use real private messages during initial tests.

Stop the server with Ctrl+C.

To rebuild from your PC after editing files, return to the repository root and push your commit:

```powershell
cd ..
git add .
git commit -m "Describe your change"
git push origin main
```

GitHub Actions runs the matching backend or iOS workflow automatically when the changed paths match the workflow filters. Check the **Actions** tab for the result.

## 7. Build the iPhone app without owning a Mac

The iOS source is already in this GitHub repository. Every push touching `ios/` or its workflow starts a GitHub Actions job on a hosted macOS runner:

1. Open https://github.com/srinivasbangalore/Intelligent-SMS-Assistant/actions
2. Select **iOS build**.
3. Open the newest run and wait for it to finish.
4. A successful run should contain an artifact named `IntelligentSMSAssistant-simulator-app`. Download it to inspect the simulator build output.

The simulator artifact is **not an installable iPhone IPA**. It is an unsigned app built for the iOS Simulator. GitHub's hosted Mac can compile the source, but signing for a real iPhone requires Apple signing credentials and a provisioning profile.

If GitHub's macOS runner is unavailable or queued/cancelled, an alternative is Codemagic:
- https://codemagic.io/
- Native iOS build guide: https://docs.codemagic.io/yaml-quick-start/building-a-native-ios-app/

Connect Codemagic to this GitHub repository and configure a native iOS workflow. Start with an unsigned simulator build. For a real-device/TestFlight build, follow its iOS signing guide and configure Apple Developer credentials:
https://docs.codemagic.io/yaml-code-signing/signing-ios/

Never put Apple signing certificates, provisioning profiles, App Store Connect private keys, backend bearer tokens, or OpenAI API keys in the repository.

## 8. Connect the iPhone app to a backend

The iPhone app intentionally accepts HTTPS server URLs only. The local development URL `http://127.0.0.1:8000` will not work in the iPhone app.

Before connecting a real iPhone:
1. Deploy the backend to a host that provides HTTPS.
2. Configure unique, random bearer tokens for each participant in the hosting provider's secret/environment settings.
3. Set `ASSISTANT_PREFERENCES_DB` to a durable storage location/volume.
4. Keep `AI_PROVIDER=rules` initially.
5. Enter the HTTPS backend URL and the participant's own token in the iPhone app.
6. Load preferences and test with non-sensitive sample text first.

Do not expose a development server directly to the public internet. Do not use real conversations until you have reviewed hosting access, logs, backups, retention, and the AI provider disclosure.

## What Windows cannot do

- Run Xcode or the iOS Simulator locally.
- Sign an iOS app with Apple's Xcode signing toolchain.
- Install a development build on an iPhone from an unsigned simulator artifact.

Windows can still be your main development PC. GitHub Actions or Codemagic supplies the hosted macOS build machine. Apple signing and real-iPhone testing are the remaining Apple-specific steps.
