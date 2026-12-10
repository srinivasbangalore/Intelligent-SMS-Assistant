import Foundation
import Security
import SwiftUI

struct ParticipantPreferences: Codable {
    let participant_id: String
    var assistance_enabled: Bool
    var ai_processing_consent: Bool
    var consent_version: String?
    var updated_at: String?
}

struct PreferencesUpdate: Encodable {
    let assistance_enabled: Bool
    let ai_processing_consent: Bool
    let consent_version: String
}

struct SuggestionPayload: Encodable {
    let incoming_message: String
    let availability: String
    let tone: String
}

struct SuggestionResult: Decodable {
    let participant_id: String
    let suggestions: [String]
    let requires_user_review: Bool
}

enum AssistantError: LocalizedError {
    case invalidServerURL
    case missingToken
    case server(String)
    case emptySuggestions

    var errorDescription: String? {
        switch self {
        case .invalidServerURL: return "Enter a valid HTTPS server URL."
        case .missingToken: return "Add your personal access token in Settings."
        case .server(let message): return message
        case .emptySuggestions: return "The server returned no suggestions."
        }
    }
}

enum TokenVault {
    private static let service = "com.srinivasbangalore.IntelligentSMSAssistant"
    private static let account = "participant-bearer-token"

    static func read() -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    static func save(_ token: String) throws {
        let data = Data(token.utf8)
        let base: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        SecItemDelete(base as CFDictionary)
        var attributes = base
        attributes[kSecValueData as String] = data
        attributes[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        let status = SecItemAdd(attributes as CFDictionary, nil)
        guard status == errSecSuccess else {
            throw AssistantError.server("Could not securely save the token (Keychain error \(status)).")
        }
    }

    static func delete() {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
        SecItemDelete(query as CFDictionary)
    }
}

@MainActor
final class AssistantViewModel: ObservableObject {
    @Published var serverURL: String {
        didSet {
            UserDefaults.standard.set(serverURL, forKey: "assistant.serverURL")
            if oldValue != serverURL {
                preferences = nil
                suggestions = []
                isConnected = false
            }
        }
    }

    init() {
        serverURL = UserDefaults.standard.string(forKey: "assistant.serverURL") ?? ""
    }
    @Published var preferences: ParticipantPreferences?
    @Published var suggestions: [String] = []
    @Published var isBusy = false
    @Published var statusMessage: String?
    @Published var errorMessage: String?
    @Published var isConnected = false

    var hasToken: Bool { !(TokenVault.read() ?? "").isEmpty }

    private var baseURL: URL? {
        guard let url = URL(string: serverURL.trimmingCharacters(in: .whitespacesAndNewlines)),
              url.scheme?.lowercased() == "https", url.host != nil else { return nil }
        return url
    }

    func saveToken(_ token: String) {
        do {
            try TokenVault.save(token.trimmingCharacters(in: .whitespacesAndNewlines))
            preferences = nil
            suggestions = []
            isConnected = false
            statusMessage = "Token saved securely on this iPhone."
            errorMessage = nil
        } catch { errorMessage = error.localizedDescription }
    }

    func removeToken() {
        TokenVault.delete()
        preferences = nil
        suggestions = []
        isConnected = false
        statusMessage = "Token removed from this iPhone."
    }

    private func perform<T: Decodable>(
        path: String, method: String, body: Data?, response: T.Type
    ) async throws -> T {
        guard let baseURL, let token = TokenVault.read(), !token.isEmpty else {
            if !hasToken { throw AssistantError.missingToken }
            throw AssistantError.invalidServerURL
        }
        let url = baseURL.appending(path: path)
        var request = URLRequest(url: url)
        request.httpMethod = method
        request.timeoutInterval = 25
        request.setValue("Bearer \\(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = body
        }
        let (data, result) = try await URLSession.shared.data(for: request)
        guard let http = result as? HTTPURLResponse else {
            throw AssistantError.server("The server response was invalid.")
        }
        guard (200..<300).contains(http.statusCode) else {
            let detail = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["detail"] as? String
            throw AssistantError.server(detail ?? "Server request failed (HTTP \\(http.statusCode)).")
        }
        return try JSONDecoder().decode(T.self, from: data)
    }

    private func get<T: Decodable>(path: String, response: T.Type) async throws -> T {
        try await perform(path: path, method: "GET", body: nil, response: response)
    }

    private func send<T: Decodable, Body: Encodable>(
        path: String, method: String, body: Body, response: T.Type
    ) async throws -> T {
        try await perform(
            path: path, method: method, body: try JSONEncoder().encode(body), response: response
        )
    }

    func refreshPreferences() async {
        isBusy = true
        defer { isBusy = false }
        do {
            let value: ParticipantPreferences = try await get(
                path: "/v1/preferences", response: ParticipantPreferences.self
            )
            preferences = value
            isConnected = true
            errorMessage = nil
        } catch {
            isConnected = false
            errorMessage = error.localizedDescription
        }
    }

    func updatePreferences(assistance: Bool, aiConsent: Bool) async {
        isBusy = true
        defer { isBusy = false }
        do {
            let body = PreferencesUpdate(
                assistance_enabled: assistance,
                ai_processing_consent: assistance && aiConsent,
                consent_version: "privacy-v1"
            )
            let value: ParticipantPreferences = try await send(
                path: "/v1/preferences", method: "PUT", body: body,
                response: ParticipantPreferences.self
            )
            preferences = value
            statusMessage = assistance ? "Your preferences were saved." : "Assistance is disabled."
            errorMessage = nil
        } catch { errorMessage = error.localizedDescription }
    }

    func generateSuggestions(message: String, tone: String, availability: String) async {
        guard !message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            errorMessage = "Paste a message excerpt first."
            return
        }
        isBusy = true
        defer { isBusy = false }
        do {
            let body = SuggestionPayload(
                incoming_message: message, availability: availability, tone: tone
            )
            let value: SuggestionResult = try await send(
                path: "/v1/suggestions/generate", method: "POST", body: body,
                response: SuggestionResult.self
            )
            suggestions = value.suggestions
            errorMessage = nil
            if suggestions.isEmpty { throw AssistantError.emptySuggestions }
        } catch { errorMessage = error.localizedDescription }
    }
}
