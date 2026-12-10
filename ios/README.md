# iOS app (SwiftUI)

This folder contains the native iPhone client source for Step 6. It targets iOS 17+ and uses SwiftUI, URLSession, and the iOS Keychain. The Xcode project is generated from `project.yml` using [XcodeGen](https://github.com/yonaskolb/XcodeGen).

## Generate and open the Xcode project

1. Install Xcode 15 or newer and XcodeGen.
2. From this directory run:

   ```sh
   xcodegen generate
   open IntelligentSMSAssistant.xcodeproj
   ```

3. Select your iPhone or an iOS simulator as the run destination.
4. Set your Apple development Team under Signing & Capabilities. The bundle identifier may need to be changed to one registered to your team.
5. Build and run.

## Connect to the backend

1. Deploy the FastAPI backend behind HTTPS. The app deliberately rejects plain HTTP URLs.
2. In the app's Privacy & Settings tab, enter the HTTPS base URL and the participant's own bearer token.
3. Save the token. It is stored as a device-only Keychain item, not in UserDefaults.
4. Tap **Connect and load preferences**.
5. Review the disclosure and enable assistance. AI processing is a separate optional toggle and is off by default.

Each participant must use their own token. Never embed a shared token or OpenAI API key in the app.

## Included screens

- **Suggestions:** user-pasted message excerpt, tone and manually selected coarse availability; generated drafts can be copied for review.
- **Privacy & Settings:** HTTPS endpoint, Keychain token storage/removal, connection check, participant preferences, separate AI consent, and privacy disclosures.
- Disabling assistance also clears AI consent and calls the backend preferences endpoint.

## Safety and platform boundaries

- The app does not access Apple Messages, read SMS/iMessage threads, or send messages.
- It does not access or upload calendar events. Availability is entered manually as `available`, `busy`, or `unknown`.
- Drafts are only displayed or copied. The user must switch to Messages and decide whether to send.
- The backend currently does not implement self-service token revocation. Removing a token from this device does not revoke it server-side; the operator must rotate it.
- Configure a production HTTPS endpoint and valid certificate. Localhost simulator URLs and self-signed certificates are not suitable production configuration.

## Validation

This repository change provides source and XcodeGen project configuration. It has not been signed, installed, or tested on a physical iPhone. Generate the Xcode project and run an Xcode build on macOS before distribution.
