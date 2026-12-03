import SwiftUI

/// Adaptive root for iPhone, iPhone Duo / Fold (folded cover vs unfolded canvas), and iPad.
/// - Compact width (iPhone, folded outer display): NavigationStack over the Symmetrical Illuminated Fine-Press Folio Home.
/// - Regular width (unfolded inner display, iPad): NavigationSplitView keeping sidebar cleanly
///   to one side of the fold crease so no control ever spans the hinge.
/// Selected Zapp is preserved per scene via @SceneStorage across folding, unfolding, and resizing.
struct RootView: View {
    @AppStorage(ZoeticTheme.storageKey) private var themeRaw = ZoeticTheme.system.rawValue
    @SceneStorage("zoe.selectedZapp") private var selectedRaw = ""
    @StateObject private var store = ZappOrderStore()
    @State private var path: [ZappID] = []
    @State private var brainLaunchTab = ""
    @State private var brainFocusQuery = ""
    @State private var chatInitialPrompt = ""
    @Environment(\.horizontalSizeClass) private var sizeClass
    @Environment(\.colorScheme) private var systemScheme

    private var theme: Binding<ZoeticTheme> {
        Binding(
            get: { ZoeticTheme(rawValue: themeRaw) ?? .system },
            set: { themeRaw = $0.rawValue }
        )
    }

    private var selected: ZappID? {
        ZappID(rawValue: selectedRaw)
    }

    var body: some View {
        Group {
            if sizeClass == .regular {
                splitLayout
            } else {
                stackLayout
            }
        }
        .tint(GemPalette.ruby)
        .preferredColorScheme(theme.wrappedValue.colorScheme)
        .onChange(of: sizeClass) { _, newValue in
            if newValue == .regular {
                if selectedRaw.isEmpty, let last = path.last { selectedRaw = last.rawValue }
            } else if let current = selected, path.isEmpty {
                path = [current]
            }
        }
    }

    private func goHome() {
        selectedRaw = ""
        path.removeAll()
    }

    private func openZapp(_ zapp: ZappID) {
        if zapp != .brain {
            brainLaunchTab = ""
            brainFocusQuery = ""
        }
        selectedRaw = zapp.rawValue
        if sizeClass != .regular {
            path = [zapp]
        }
    }

    private func openBrain(tab: String = "", focus: String = "") {
        brainLaunchTab = tab
        brainFocusQuery = focus
        selectedRaw = ZappID.brain.rawValue
        if sizeClass != .regular {
            path = [.brain]
        }
    }

    private func openChat(prompt: String = "") {
        chatInitialPrompt = prompt
        selectedRaw = ZappID.talk.rawValue
        if sizeClass != .regular {
            path = [.talk]
        }
    }

    // MARK: Compact (iPhone & folded iPhone Duo)

    private var stackLayout: some View {
        NavigationStack(path: $path) {
            DeskHomeView(
                store: store,
                theme: theme,
                onOpen: { zapp in openZapp(zapp) },
                onOpenBrain: { tab, focus in openBrain(tab: tab, focus: focus) },
                onAskBrainPrompt: { prompt in openChat(prompt: prompt) }
            )
            .navigationDestination(for: ZappID.self) { zapp in
                ZappScreen(
                    zapp: zapp,
                    selection: selectionBinding,
                    brainInitialTab: brainLaunchTab,
                    brainFocusQuery: brainFocusQuery,
                    chatInitialPrompt: chatInitialPrompt,
                    onGoHome: goHome,
                    onOpenZapp: openZapp,
                    onOpenBrain: { tab, focus in openBrain(tab: tab, focus: focus) }
                )
                    .navigationTitle(zapp.title)
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .topBarTrailing) {
                            Button(action: goHome) {
                                ZoePortraitCrest(size: 30)
                            }
                            .accessibilityLabel("Return to Zoe home")
                        }
                    }
            }
        }
    }

    // MARK: Regular (unfolded iPhone Duo & iPad)

    private var splitLayout: some View {
        NavigationSplitView {
            List {
                Section {
                    ForEach(store.order) { zapp in
                        Button {
                            selectedRaw = zapp.rawValue
                        } label: {
                            HStack(spacing: 12) {
                                Image(systemName: zapp.systemImage)
                                    .foregroundStyle(zapp.accent)
                                    .frame(width: 30, height: 30)
                                VStack(alignment: .leading, spacing: 1) {
                                    Text(zapp.title)
                                        .font(.body)
                                        .foregroundStyle(GemPalette.ink)
                                    Text(zapp.simpleHelper)
                                        .font(.caption)
                                        .foregroundStyle(GemPalette.muted)
                                        .lineLimit(1)
                                }
                            }
                            .frame(minHeight: 50, alignment: .leading)
                        }
                        .listRowBackground(
                            selected == zapp ? GemPalette.surface : Color.clear
                        )
                        .accessibilityAddTraits(selected == zapp ? [.isSelected] : [])
                    }
                } header: {
                    Button(action: goHome) {
                        HStack(spacing: 8) {
                            ZoePortraitCrest(size: 24)
                            Text("Zoe · 9 Sisters")
                                .font(.subheadline.weight(.medium))
                                .foregroundStyle(GemPalette.ink)
                        }
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Return to Zoe home")
                }
                Section {
                    Button {
                        theme.wrappedValue = theme.wrappedValue.toggled(from: systemScheme)
                    } label: {
                        Label("Appearance: \(theme.wrappedValue.label)", systemImage: "circle.lefthalf.filled")
                            .frame(minHeight: 48, alignment: .leading)
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(GeminiAmbientBackdrop())
            .navigationTitle("Zoe")
        } detail: {
            if let zapp = selected {
                ZappScreen(
                    zapp: zapp,
                    selection: selectionBinding,
                    brainInitialTab: brainLaunchTab,
                    brainFocusQuery: brainFocusQuery,
                    chatInitialPrompt: chatInitialPrompt,
                    onGoHome: goHome,
                    onOpenZapp: openZapp,
                    onOpenBrain: { tab, focus in openBrain(tab: tab, focus: focus) }
                )
                    .navigationTitle(zapp.title)
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .topBarTrailing) {
                            Button(action: goHome) {
                                ZoePortraitCrest(size: 30)
                            }
                            .accessibilityLabel("Return to Zoe home")
                        }
                    }
            } else {
                DeskHomeView(
                    store: store,
                    theme: theme,
                    onOpen: { zapp in openZapp(zapp) },
                    onOpenBrain: { tab, focus in openBrain(tab: tab, focus: focus) },
                    onAskBrainPrompt: { prompt in openChat(prompt: prompt) }
                )
            }
        }
    }

    private var selectionBinding: Binding<Int> {
        Binding(
            get: {
                switch selected {
                case .some(.trinity): return 1
                case .some(.device): return 2
                default: return 0
                }
            },
            set: { index in
                let target: ZappID
                switch index {
                case 1: target = .trinity
                case 2: target = .device
                default: target = .vision
                }
                selectedRaw = target.rawValue
                if sizeClass != .regular { path = [target] }
            }
        )
    }
}

/// Clean native Zapp host (zero retro chrome).
struct ZappScreen: View {
    let zapp: ZappID
    @Binding var selection: Int
    var brainInitialTab: String = ""
    var brainFocusQuery: String = ""
    var chatInitialPrompt: String = ""
    var onGoHome: () -> Void = {}
    var onOpenZapp: (ZappID) -> Void = { _ in }
    var onOpenBrain: (String, String) -> Void = { _, _ in }

    var body: some View {
        content
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .gemScreen()
    }

    @ViewBuilder
    private var content: some View {
        switch zapp {
        case .body: ZoeBodyPresenceView(onOpenTalk: { onOpenZapp(.talk) })
        case .brain: DorothyBrainObservatoryView(initialTab: brainInitialTab, focusQuery: brainFocusQuery)
        case .vision: GuidedVisionView(selection: $selection)
        case .talk:
            ConversationView(
                initialPrompt: chatInitialPrompt,
                onGoHome: onGoHome,
                onOpenMapsSafety: { onOpenZapp(.maps) },
                onOpenBrainFocus: { focus in onOpenBrain("", focus) }
            )
        case .live: ZoeLiveView()
        case .creative: CreativeStudioView()
        case .arcade: ZoeArcadeView()
        case .vault: PrivacyVaultView()
        case .maps: MapsSafetyView(onOpenSafeConvert: { onOpenZapp(.safeconvert) })
        case .volume: VolumeView()
        case .trinity: TrinityView()
        case .device: DeviceView()
        case .safeconvert: SafeConvertView().ignoresSafeArea(edges: .bottom)
        }
    }
}
