import SwiftUI
import UIKit

struct RootView: View {
    @EnvironmentObject private var model: AssistantViewModel
    @State private var selectedTab = 0

    var body: some View {
        TabView(selection: $selectedTab) {
            SuggestionsView()
                .tabItem { Label("Suggestions", systemImage: "text.bubble") }
                .tag(0)
            SettingsView()
                .tabItem { Label("Privacy & Settings", systemImage: "lock.shield") }
                .tag(1)
        }
        .tint(.indigo)
        .alert("Something needs attention", isPresented: Binding(
            get: { model.errorMessage != nil },
            set: { if !$0 { model.errorMessage = nil } }
        )) {
            Button("OK", role: .cancel) { model.errorMessage = nil }
        } message: {
            Text(model.errorMessage ?? "")
        }
    }
}

struct SettingsView: View {
    @EnvironmentObject private var model: AssistantViewModel
    @State private var tokenDraft = ""
    @State private var assistance = false
    @State private var aiConsent = false

    var body: some View {
        NavigationStack {
            Form {
                Section("Server connection") {
                    TextField("https://your-server.example.com", text: $model.serverURL)
                        .textInputAutocapitalization(.never)
                        .keyboardType(.URL)
                        .autocorrectionDisabled()
                    SecureField("Personal bearer token", text: $tokenDraft)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Button("Save token to iPhone Keychain") {
                        model.saveToken(tokenDraft)
                        tokenDraft = ""
                    }
                    .disabled(tokenDraft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    if model.hasToken {
                        Button("Remove token from this iPhone", role: .destructive) {
                            model.removeToken()
                        }
                    }
                    Button {
                        Task { await model.refreshPreferences(); syncToggles() }
                    } label: {
                        HStack {
                            Text("Connect and load preferences")
                            Spacer()
                            if model.isBusy { ProgressView() }
                        }
                    }
                    Label(model.isConnected ? "Connected" : "Not connected",
                          systemImage: model.isConnected ? "checkmark.circle.fill" : "circle")
                        .foregroundStyle(model.isConnected ? .green : .secondary)
                }

                Section("Your consent") {
                    Toggle("Enable assistance", isOn: $assistance)
                        .disabled(!model.isConnected || model.isBusy)
                        .onChange(of: assistance) { _, enabled in
                            if !enabled {
                                aiConsent = false
                                Task {
                                    await model.updatePreferences(assistance: false, aiConsent: false)
                                    syncToggles()
                                }
                            }
                        }
                    Toggle("Allow optional AI processing", isOn: $aiConsent)
                        .disabled(!assistance || !model.isConnected || model.isBusy)
                    Text("AI processing is optional. If enabled, the message excerpt you submit, your selected tone, and coarse availability may be sent to the server's configured AI provider. Calendar events are not uploaded.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    Button("Save consent settings") {
                        Task { await model.updatePreferences(assistance: assistance, aiConsent: aiConsent) }
                    }
                    .disabled(!model.isConnected || model.isBusy)
                }

                Section("Privacy commitments") {
                    Label("Calendar events are not accessed or uploaded", systemImage: "calendar")
                    Label("Only coarse availability is sent", systemImage: "clock")
                    Label("Messages are never sent automatically", systemImage: "hand.raised")
                    Label("Your token is stored in iOS Keychain", systemImage: "key")
                    Text("Disabling assistance blocks the participant's protected API features. Removing this app or token does not revoke the server token; ask the service operator to rotate it.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Privacy & Settings")
            .toolbar { if model.isBusy { ProgressView() } }
            .onAppear { syncToggles() }
            .onChange(of: model.preferences?.updated_at) { _, _ in syncToggles() }
        }
    }

    private func syncToggles() {
        assistance = model.preferences?.assistance_enabled ?? false
        aiConsent = model.preferences?.ai_processing_consent ?? false
    }
}

struct SuggestionsView: View {
    @EnvironmentObject private var model: AssistantViewModel
    @State private var message = ""
    @State private var tone = "friendly"
    @State private var availability = "unknown"

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("Paste only the message excerpt you want help with. Nothing is read from Apple Messages automatically.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    TextEditor(text: $message)
                        .frame(minHeight: 130)
                        .overlay(alignment: .topLeading) {
                            if message.isEmpty {
                                Text("Paste message excerpt…")
                                    .foregroundStyle(.tertiary)
                                    .padding(.top, 8)
                                    .padding(.leading, 5)
                                    .allowsHitTesting(false)
                            }
                        }
                } header: { Text("Message excerpt") }

                Section("Reply preferences") {
                    Picker("Tone", selection: $tone) {
                        Text("Friendly").tag("friendly")
                        Text("Neutral").tag("neutral")
                        Text("Professional").tag("professional")
                    }
                    Picker("My availability", selection: $availability) {
                        Text("Unknown").tag("unknown")
                        Text("Available").tag("available")
                        Text("Busy").tag("busy")
                    }
                    Text("Choose availability yourself. Do not enter calendar event details.")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }

                Section {
                    Button {
                        Task {
                            await model.generateSuggestions(
                                message: message, tone: tone, availability: availability
                            )
                        }
                    } label: {
                        HStack {
                            Spacer()
                            if model.isBusy { ProgressView() }
                            Text("Generate reply suggestions")
                            Spacer()
                        }
                    }
                    .disabled(model.isBusy || model.preferences?.assistance_enabled != true)
                }

                if !model.suggestions.isEmpty {
                    Section("Drafts — review before use") {
                        ForEach(Array(model.suggestions.enumerated()), id: \.offset) { index, suggestion in
                            VStack(alignment: .leading, spacing: 10) {
                                Text(suggestion).textSelection(.enabled)
                                Button {
                                    UIPasteboard.general.string = suggestion
                                    model.statusMessage = "Draft copied. Review it in Messages before sending."
                                } label: {
                                    Label("Copy draft", systemImage: "doc.on.doc")
                                }
                                .font(.subheadline)
                            }
                            .padding(.vertical, 5)
                        }
                    }
                }

                if let status = model.statusMessage {
                    Section { Text(status).font(.footnote).foregroundStyle(.secondary) }
                }
            }
            .navigationTitle("Reply Assistant")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    if model.preferences?.assistance_enabled == true {
                        Label("On", systemImage: "checkmark.shield.fill").foregroundStyle(.green)
                    } else {
                        Label("Off", systemImage: "shield.slash").foregroundStyle(.secondary)
                    }
                }
            }
        }
    }
}
