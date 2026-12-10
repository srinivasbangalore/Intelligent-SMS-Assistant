import SwiftUI

@main
struct IntelligentSMSAssistantApp: App {
    @StateObject private var model = AssistantViewModel()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(model)
        }
    }
}
