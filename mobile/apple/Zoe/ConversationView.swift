import AVFoundation
import SwiftUI
import UIKit

/// Zoe Next-Gen Chat Interface for Apple (iPhone, iPad & iPhone Duo Fold · v1.0.0):
///   - Real user bubbles + Zoe portrait-crested reply cards with collapsible Glass-Box Kloster telemetry
///   - Top Brain Switcher (`Zoe Stem` offline · `BYO Model` multi-provider optional keys for Gemini/Claude/ChatGPT/Grok)
///   - Persistent multi-thread private history, Approval-Gated Multi-Step Action Plans,
///     and zero-key 1-tap handoff to external Claude, Grok, ChatGPT & Gemini.
struct ConversationView: View {
    enum BrainMode: String, CaseIterable {
        case auto = "⚡ Auto"
        case stem = "Zoe Stem"
        case cloud = "BYO Model"
    }

    var initialPrompt: String = ""
    var onGoHome: () -> Void = {}
    var onOpenMapsSafety: () -> Void = {}
    var onOpenBrainFocus: (String) -> Void = { _ in }
    @State private var didDispatchInitialPrompt = false

    @StateObject private var speech = SpeechController()
    @StateObject private var speaker = Speaker()
    @StateObject private var nativeVoice = ZoeNativeVoice()
    @State private var brain = ZoeBrainEngine(defaults: .standard)

    @State private var brainMode: BrainMode = .auto
    @State private var webSearchEnabled = false
    @State private var activeProvider: MultiAiClient.Provider = .claude
    @State private var selectedSisterId: String = "zoe"
    @State private var useKokoroLoopback = false
    @State private var useRomeLoopback = false
    @State private var includeClaraCheck = true
    @State private var threads: [MultiAiClient.ChatThread] = []
    @State private var currentThreadIndex = 0
    @State private var expandedGlassIds: Set<String> = []
    @State private var pendingPlan: [OsToolsBridge.ActionSuggestion] = []

    @State private var active = false
    @State private var activeRequestId: UInt64 = 0
    @State private var resumeListeningAfterSpeech = false
    @State private var useNativeVoice = false
    @State private var torchOn = false
    @State private var typedMessage = ""
    @State private var status = "⚡ Auto ready (Creative Intelligence · 9 Sisters + Clara)."
    @State private var lastResponse = "Hi, I'm Zoe. What shall we explore together today?"
    @State private var showBrainSheet = false
    @State private var showThreadsSheet = false
    @Environment(\.openURL) private var openURL

    private static let threadsStorageKey = "zoe_swift_chat_threads_v1"

    private static let loopbackSession: URLSession = {
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = 0.85
        cfg.timeoutIntervalForResource = 2.0
        cfg.waitsForConnectivity = false
        return URLSession(configuration: cfg)
    }()

    private var selectedSister: ZoeSisters.SisterProfile {
        ZoeSisters.resolve(selectedSisterId)
    }

    private var currentMessages: [MultiAiClient.ChatMessage] {
        guard threads.indices.contains(currentThreadIndex) else { return [] }
        return threads[currentThreadIndex].messages
    }

    var body: some View {
        VStack(spacing: 0) {
            // Top Live Brain Mode Switcher Strip
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    modeChip("⚡ Auto", selected: brainMode == .auto) {
                        brainMode = .auto
                        status = "⚡ Auto ready (offline-first + optional BYO Model & Web)."
                    }
                    modeChip(webSearchEnabled ? "Web: on" : "Web: off", selected: webSearchEnabled) {
                        webSearchEnabled.toggle()
                        status = webSearchEnabled
                            ? "Live Web Grounding ON (zero-key DuckDuckGo + Wikipedia citations)."
                            : "Live Web Grounding OFF (100% offline local mode)."
                    }
                    modeChip("Zoe Stem", selected: brainMode == .stem) {
                        brainMode = .stem
                        status = "Zoe Stem active (offline · Kloster A_0.08 + SHA-256 memory)."
                    }
                    modeChip(activeProvider.displayName.components(separatedBy: " ").last ?? "BYO Model", selected: brainMode == .cloud) {
                        brainMode = .cloud
                        status = "BYO Model selected (\(activeProvider.displayName)). Tap Brain to set optional key."
                    }
                    modeChip("⚙ Brain", selected: false) { showBrainSheet = true }
                    modeChip("Threads", selected: false) { showThreadsSheet = true }
                    modeChip("+ New", selected: false) { startNewThread() }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 6)
            }

            // 9-Sister + Clara Honeycomb Selector Strip
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(ZoeSisters.allPersonas) { sister in
                        sisterChip(sister, selected: sister.key == selectedSister.key) {
                            selectSister(sister)
                        }
                    }
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 4)
            }

            HStack(spacing: 6) {
                Circle()
                    .fill(Color(hex: selectedSister.accentHex))
                    .frame(width: 8, height: 8)
                Text("\(selectedSister.face) \(selectedSister.name) · \(selectedSister.coordLabel) · \(selectedSister.role)")
                    .font(.caption2.weight(.semibold))
                    .foregroundStyle(GemPalette.ink)
                    .lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 18)
            .padding(.bottom, 2)

            Text(status)
                .font(.caption.weight(.medium))
                .foregroundStyle(GemPalette.cobalt)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 18)
                .padding(.bottom, 4)

            // Living Chat-Bubble Feed
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 10) {
                        if currentMessages.isEmpty {
                            welcomeCanvas
                        } else {
                            ForEach(currentMessages) { msg in
                                messageBubble(msg)
                                    .id(msg.id)
                            }
                        }

                        if !pendingPlan.isEmpty {
                            approvalPlanCard
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 8)
                }
                .onChange(of: currentMessages.count) { _, _ in
                    if let lastId = currentMessages.last?.id {
                        withAnimation { proxy.scrollTo(lastId, anchor: .bottom) }
                    }
                }
            }

            // Bottom Thumb-Zone Composer Dock
            VStack(spacing: 8) {
                HStack(spacing: 6) {
                    Button {
                        stop()
                        onOpenMapsSafety()
                    } label: {
                        Image(systemName: "map")
                            .font(.system(size: 18, weight: .medium))
                            .foregroundStyle(GemPalette.ink)
                            .frame(width: 42, height: 42)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Open Maps and Safety")

                    TextField("Ask \(selectedSister.name) anything…", text: $typedMessage)
                        .textFieldStyle(.plain)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 10)
                        .submitLabel(.send)
                        .onSubmit(sendTyped)

                    Button("Send", action: sendTyped)
                        .buttonStyle(GemPrimaryButtonStyle())
                        .fixedSize()
                }
                .padding(6)
                .gemCard(radius: 28)

                HStack(spacing: 8) {
                    Button(active ? "Restart talking" : "Start talking", action: start)
                        .buttonStyle(GemPrimaryButtonStyle())
                    Button("Stop", action: stop)
                        .buttonStyle(GemKeycapButtonStyle())
                    Menu("External ↗") {
                        Button("Claude (Prefill)") { openClaude(lastUserPrompt) }
                        Button("Grok") { if let u = URL(string: OsToolsBridge.grokWebUrl()) { openURL(u) } }
                        Button("ChatGPT") { if let u = URL(string: OsToolsBridge.chatGptWebUrl()) { openURL(u) } }
                        Button("Gemini") { if let u = URL(string: OsToolsBridge.geminiWebUrl()) { openURL(u) } }
                    }
                    .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.ochre))
                }
            }
            .padding(.horizontal, 16)
            .padding(.top, 6)
            .padding(.bottom, 12)
        }
        .gemScreen()
        .sheet(isPresented: $showBrainSheet) {
            BrainCouncilSheet(
                activeProvider: $activeProvider,
                useNativeVoice: $useNativeVoice,
                useKokoroLoopback: $useKokoroLoopback,
                useRomeLoopback: $useRomeLoopback,
                includeClaraCheck: $includeClaraCheck,
                selectedSister: selectedSister,
                onSelectCloud: { brainMode = .cloud },
                onSingZoe: {
                    status = "Singing \(selectedSister.name)'s 44.1 kHz native theme (offline)…"
                    nativeVoice.singZoe(profile: selectedSister.voice)
                },
                onTestSisterVoice: {
                    status = "Testing \(selectedSister.name) voice (\(selectedSister.voice.voiceShortcut) · \(selectedSister.voice.kokoroVoiceId))…"
                    speakReply(selectedSister.greeting, sister: selectedSister, resumeListening: false)
                }
            )
            .presentationDetents([.large])
        }
        .sheet(isPresented: $showThreadsSheet) {
            NavigationStack {
                List {
                    ForEach(Array(threads.enumerated()), id: \.element.id) { idx, t in
                        Button {
                            currentThreadIndex = idx
                            showThreadsSheet = false
                        } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(t.title).font(.body.weight(.medium)).foregroundStyle(GemPalette.ink)
                                Text("\(t.messages.count) messages").font(.caption).foregroundStyle(GemPalette.muted)
                            }
                        }
                    }
                }
                .navigationTitle("Private Chats")
                .toolbar {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button("+ New") {
                            startNewThread()
                            showThreadsSheet = false
                        }
                    }
                }
            }
        }
        .onAppear {
            loadThreads()
            speech.onTranscript = handle
            speaker.onFinish = {
                let shouldResume = self.active && self.resumeListeningAfterSpeech
                self.resumeListeningAfterSpeech = false
                if shouldResume { self.speech.startIfNeeded() }
            }
            if !didDispatchInitialPrompt, !initialPrompt.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                didDispatchInitialPrompt = true
                let p = initialPrompt.trimmingCharacters(in: .whitespacesAndNewlines)
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) {
                    processUserPrompt(p, resumeVoice: false)
                }
            }
        }
        .onDisappear(perform: stop)
    }

    private var welcomeCanvas: some View {
        VStack(spacing: 12) {
            Button(action: { stop(); onGoHome() }) {
                ZoePortraitCrest(size: 58)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Return to Zoe home")

            Text(selectedSister.key == "zoe" ? "Hi, I'm Zoe" : "Hi, I'm \(selectedSister.name)")
                .font(.system(size: 26, weight: .semibold, design: .serif))
                .foregroundStyle(GemPalette.greetingGradient)
            Text("Creative Intelligence · \(selectedSister.coordLabel) · \(selectedSister.role) · $0.00 Offline + Council")
                .font(.footnote)
                .foregroundStyle(GemPalette.muted)
                .multilineTextAlignment(.center)

            ForEach([
                "What does Broca's area (BA 44) do?",
                "Where is the hippocampus and what is its role?",
                "Explain Cranial Nerve X (Vagus)",
                "Explain Kloster's A_tau(p) equation simply"
            ], id: \.self) { starter in
                Button("✦ \(starter)") {
                    typedMessage = starter
                    sendTyped()
                }
                .buttonStyle(GemKeycapButtonStyle())
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 18)
    }

    @ViewBuilder
    private func messageBubble(_ msg: MultiAiClient.ChatMessage) -> some View {
        if msg.role == "user" {
            HStack {
                Spacer(minLength: 42)
                Text(msg.text)
                    .font(.body)
                    .foregroundStyle(GemPalette.ink)
                    .textSelection(.enabled)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 12)
                    .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(GemPalette.cobalt.opacity(0.18)))
            }
        } else {
            let msgSister = ZoeSisters.resolve(msg.sisterKey)
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 8) {
                    Circle()
                        .fill(Color(hex: msgSister.accentHex))
                        .frame(width: 10, height: 10)
                    ZoePortraitCrest(size: 22)
                    Text(msg.provider.isEmpty ? "\(msgSister.name.uppercased()) · \(msgSister.coordLabel)" : msg.provider)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(GemPalette.ruby)
                }
                Text(msg.text)
                    .font(.body)
                    .foregroundStyle(GemPalette.ink)
                    .textSelection(.enabled)
                if !msg.sources.isEmpty {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 6) {
                            ForEach(msg.sources, id: \.self) { entry in
                                let parts = entry.split(separator: "|", maxSplits: 1).map(String.init)
                                if parts.count == 2, WebSearchClient.isSafeWebUrl(parts[1]), let linkUrl = URL(string: parts[1]) {
                                    Link("🔗 \(parts[0]) ↗", destination: linkUrl)
                                        .font(.caption.weight(.medium))
                                        .foregroundStyle(GemPalette.seafoam)
                                        .padding(.horizontal, 10)
                                        .padding(.vertical, 6)
                                        .background(Capsule().fill(GemPalette.surfaceHigh))
                                }
                            }
                        }
                    }
                }
                if !msg.glassBox.isEmpty {
                    let isOpen = expandedGlassIds.contains(msg.id)
                    Button(isOpen ? "✦ Glass-Box Telemetry ▾" : "✦ Glass-Box Telemetry ▸") {
                        if isOpen { expandedGlassIds.remove(msg.id) } else { expandedGlassIds.insert(msg.id) }
                    }
                    .font(.caption.weight(.medium))
                    .foregroundStyle(GemPalette.ochre)
                    if isOpen {
                        Text("\(msg.glassBox)\nHonesty: sentience_claimed=false · clone_claimed=false")
                            .font(.caption)
                            .foregroundStyle(GemPalette.muted)
                            .padding(10)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(RoundedRectangle(cornerRadius: 12).fill(GemPalette.surfaceHigh))
                    }
                }
                HStack(spacing: 10) {
                    if let neuro = NeuroscienceKnowledge.lookup(msg.text) {
                        Button("View in Dorothy 3D Brain") {
                            stop()
                            onOpenBrainFocus(neuro.focusQuery)
                        }
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(GemPalette.ochre)
                    }
                    Button("Speak") { speakReply(msg.text, sister: msgSister, resumeListening: false) }
                        .font(.caption.weight(.medium))
                    Button("Copy") { UIPasteboard.general.string = msg.text; status = "Copied reply." }
                        .font(.caption.weight(.medium))
                    Button("Ask Claude ↗") { openClaude(lastUserPrompt) }
                        .font(.caption.weight(.medium))
                }
                .foregroundStyle(GemPalette.muted)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(16)
            .gemCard(radius: 22)
        }
    }

    private var approvalPlanCard: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("APPROVAL-GATED PHONE ACTION PLAN · TAP TO RUN")
                .font(.caption.weight(.semibold))
                .foregroundStyle(GemPalette.seafoam)
            ForEach(Array(pendingPlan.enumerated()), id: \.offset) { idx, act in
                if act.kind == .navigate || act.kind == .mapSearch {
                    HStack(spacing: 8) {
                        Button("Step \(idx + 1): Apple Maps") { runAction(act, preferGoogle: false) }
                            .buttonStyle(GemPrimaryButtonStyle(accent: GemPalette.cobalt))
                        Button("Google Maps") { runAction(act, preferGoogle: true) }
                            .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.emerald))
                    }
                } else {
                    Button("Step \(idx + 1): \(act.label)") { runAction(act, preferGoogle: false) }
                        .buttonStyle(GemPrimaryButtonStyle(accent: GemPalette.cobalt))
                }
            }
            Button("Dismiss") { pendingPlan.removeAll() }
                .buttonStyle(GemKeycapButtonStyle())
        }
        .padding(14)
        .gemCard(radius: 20)
    }

    private func modeChip(_ title: String, selected: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title)
                .font(.caption.weight(.semibold))
                .foregroundStyle(selected ? GemPalette.primaryButtonInk : GemPalette.ink)
                .padding(.horizontal, 14)
                .frame(minHeight: 38)
                .background(Capsule().fill(selected ? GemPalette.primaryButtonFill : GemPalette.surface))
        }
        .buttonStyle(.plain)
    }

    private func sisterChip(_ sister: ZoeSisters.SisterProfile, selected: Bool, action: @escaping () -> Void) -> some View {
        let accent = Color(hex: sister.accentHex)
        return Button(action: action) {
            HStack(spacing: 6) {
                Circle()
                    .fill(accent)
                    .frame(width: 8, height: 8)
                Text(sister.name)
                    .font(.caption.weight(.semibold))
                Text(sister.coordLabel)
                    .font(.caption2.monospaced())
                    .opacity(0.82)
            }
            .foregroundStyle(selected ? Color.white : GemPalette.ink)
            .padding(.horizontal, 12)
            .frame(minHeight: 34)
            .background(
                Capsule().fill(selected ? GemPalette.opticalGlass : GemPalette.surface)
            )
            .overlay(
                Capsule().stroke(selected ? accent : GemPalette.hairline, lineWidth: selected ? 1.8 : 0.8)
            )
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(sister.name) at \(sister.coordLabel), \(sister.role)")
    }

    private func selectSister(_ sister: ZoeSisters.SisterProfile) {
        activeRequestId &+= 1
        active = false
        resumeListeningAfterSpeech = false
        speech.stop()
        speaker.stop()
        nativeVoice.stop()
        selectedSisterId = sister.key
        lastResponse = sister.greeting
        status = sister.greeting
    }

    private var lastUserPrompt: String {
        currentMessages.last(where: { $0.role == "user" })?.text ?? ""
    }

    private func sendTyped() {
        let msg = typedMessage.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !msg.isEmpty else { return }
        typedMessage = ""
        processUserPrompt(msg, resumeVoice: false)
    }

    private func processUserPrompt(_ msg: String, resumeVoice: Bool) {
        activeRequestId &+= 1
        let reqId = activeRequestId
        let sister = selectedSister
        appendMessage(MultiAiClient.ChatMessage(role: "user", text: msg, provider: "YOU", sisterKey: sister.key))
        let plan = OsToolsBridge.parseActionPlan(msg)
        if !plan.isEmpty { pendingPlan = plan }

        let lower = msg.lowercased()
        let isIdentityQuery = lower.contains("who are you") || lower.contains("who built you")
            || lower.contains("who made you") || lower.contains("who created you")
            || lower.contains("who controls you") || lower.contains("who owns you")
            || lower.contains("who governs you") || lower.contains("who designed you")
            || lower.contains("who programmed you") || lower.contains("who trained you")
            || lower.contains("your creator") || lower.contains("are you zoe")
            || lower.contains("are you really zoe")
            || lower.contains("what is your name") || lower.contains("what's your name")
            || lower.contains("alibaba") || lower.contains("are you qwen")

        let key = UserDefaults.standard.string(forKey: "zoe_ai_key_\(activeProvider.rawValue)") ?? ""
        let canUseCloud = activeProvider == .localOpenAI || !key.isEmpty
        let shouldRouteCloud = (brainMode == .cloud || (brainMode == .auto && canUseCloud)) && !isIdentityQuery && plan.isEmpty
        if shouldRouteCloud && canUseCloud {
            askCloudAsync(provider: activeProvider, apiKey: key, prompt: msg, sister: sister, useWeb: webSearchEnabled, resumeVoice: resumeVoice, reqId: reqId)
            return
        }
        if useRomeLoopback && brainMode != .stem && !isIdentityQuery && plan.isEmpty {
            askRomeLoopbackAsync(prompt: msg, sister: sister, includeClara: includeClaraCheck, resumeVoice: resumeVoice, reqId: reqId)
            return
        }
        if webSearchEnabled && !isIdentityQuery && plan.isEmpty {
            askLiveWebAsync(prompt: msg, sister: sister, resumeVoice: resumeVoice, reqId: reqId)
            return
        }

        respondOfflineSister(msg, sister: sister, resumeVoice: resumeVoice)
    }

    private func respondOfflineSister(
        _ prompt: String,
        sister: ZoeSisters.SisterProfile,
        resumeVoice: Bool,
        statusPrefix: String? = nil
    ) {
        let res = brain.respond(prompt, sisterQuery: sister.key, includeClaraCheck: includeClaraCheck)
        let combinedText = res.claraNote.isEmpty ? res.reply : "\(res.reply)\n\n\(res.claraNote)"
        lastResponse = res.reply
        appendMessage(MultiAiClient.ChatMessage(
            role: "zoe",
            text: combinedText,
            provider: "\(res.sister.name.uppercased()) · \(res.sister.coordLabel) · OFFLINE",
            glassBox: "\(res.telemetryBadge) · \(res.citation) · routed=\(res.routedSister.name)",
            sisterKey: res.sister.key
        ))
        status = statusPrefix ?? "\(res.sister.name) (\(res.sister.coordLabel)) replied offline (0 cloud tokens)."
        speakReply(res.reply, sister: res.sister, resumeListening: resumeVoice)
    }

    private func askRomeLoopbackAsync(
        prompt: String,
        sister: ZoeSisters.SisterProfile,
        includeClara: Bool,
        resumeVoice: Bool,
        reqId: UInt64
    ) {
        status = "\(sister.name) is gathering her thoughts via Rome :8774 (\(sister.coordLabel))…"
        Task {
            do {
                let urlStr = try MultiAiClient.romeSisterChatUrl()
                guard let url = URL(string: urlStr) else {
                    throw URLError(.badURL)
                }
                var req = URLRequest(url: url)
                req.httpMethod = "POST"
                req.setValue("application/json", forHTTPHeaderField: "Content-Type")
                req.httpBody = try MultiAiClient.buildRomeSisterChatBody(
                    sisterKey: sister.key,
                    prompt: prompt,
                    includeClaraCheck: includeClara
                )
                let (data, resp) = try await Self.loopbackSession.data(for: req)
                guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
                    throw URLError(.badServerResponse)
                }
                let parsed = try MultiAiClient.parseRomeSisterChatReply(data)
                let resolvedSister = ZoeSisters.resolve(parsed.sisterKey.isEmpty ? sister.key : parsed.sisterKey)
                let fullText = parsed.claraNote.isEmpty ? parsed.reply : "\(parsed.reply)\n\n\(parsed.claraNote)"
                await MainActor.run {
                    guard reqId == activeRequestId else { return }
                    lastResponse = parsed.reply
                    appendMessage(MultiAiClient.ChatMessage(
                        role: "zoe",
                        text: fullText,
                        provider: "\(resolvedSister.name.uppercased()) · \(resolvedSister.coordLabel) · ROME :8774",
                        glassBox: "Loopback 127.0.0.1:8774 · mode=\(parsed.mode) · routed=\(parsed.routedSisterKey)",
                        sisterKey: resolvedSister.key
                    ))
                    status = "\(resolvedSister.name) replied via Rome :8774."
                    speakReply(parsed.reply, sister: resolvedSister, resumeListening: resumeVoice)
                }
            } catch {
                await MainActor.run {
                    guard reqId == activeRequestId else { return }
                    respondOfflineSister(
                        prompt,
                        sister: sister,
                        resumeVoice: resumeVoice,
                        statusPrefix: "Rome :8774 unreachable: offline \(sister.name) replied ($0.00)."
                    )
                }
            }
        }
    }

    private func fetchLiveWeb(_ query: String) async -> WebSearchClient.SearchResult {
        let cleaned = WebSearchClient.cleanSearchQuery(query)
        guard !cleaned.isEmpty,
              let enc = cleaned.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) else {
            return WebSearchClient.SearchResult(query: cleaned, sources: [])
        }
        var combined: [WebSearchClient.Source] = []
        var seen = Set<String>()
        if let ddgUrl = URL(string: "https://api.duckduckgo.com/?q=\(enc)&format=json&no_html=1&skip_disambig=1"),
           let (data, _) = try? await URLSession.shared.data(from: ddgUrl) {
            for s in WebSearchClient.parseDuckDuckGoJson(data) where seen.insert(s.url.lowercased()).inserted {
                combined.append(s)
            }
        }
        if let wikiUrl = URL(string: "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=\(enc)&srlimit=3&utf8=1&format=json"),
           let (data, _) = try? await URLSession.shared.data(from: wikiUrl) {
            for s in WebSearchClient.parseWikipediaSearchJson(data) where combined.count < 4 && seen.insert(s.url.lowercased()).inserted {
                combined.append(s)
            }
        }
        return WebSearchClient.SearchResult(query: cleaned, sources: combined)
    }

    private func askLiveWebAsync(prompt: String, sister: ZoeSisters.SisterProfile, resumeVoice: Bool, reqId: UInt64) {
        status = "\(sister.name) is gathering her thoughts with live public web sources…"
        Task {
            let sr = await fetchLiveWeb(prompt)
            await MainActor.run {
                guard reqId == activeRequestId else { return }
                if sr.hasSources {
                    let answer = sr.formatFallbackAnswer()
                    lastResponse = answer
                    appendMessage(MultiAiClient.ChatMessage(
                        role: "zoe",
                        text: answer,
                        provider: "\(sister.name.uppercased()) · LIVE WEB",
                        glassBox: "DuckDuckGo + Wikipedia · \(sr.sources.count) verified HTTPS sources",
                        sources: sr.sourceBadges,
                        sisterKey: sister.key
                    ))
                    status = "Live Web grounded (\(sr.sources.count) sources)."
                    speakReply(answer, sister: sister, resumeListening: resumeVoice)
                } else {
                    respondOfflineSister(
                        prompt,
                        sister: sister,
                        resumeVoice: resumeVoice,
                        statusPrefix: "No direct web summary: offline \(sister.name) replied."
                    )
                }
            }
        }
    }

    private func askCloudAsync(provider: MultiAiClient.Provider, apiKey: String, prompt: String, sister: ZoeSisters.SisterProfile, useWeb: Bool, resumeVoice: Bool, reqId: UInt64) {
        status = useWeb ? "\(sister.name) is gathering her thoughts with live web + \(provider.displayName)…" : "\(sister.name) is gathering her thoughts via \(provider.displayName)…"
        let model = UserDefaults.standard.string(forKey: "zoe_ai_model_\(provider.rawValue)") ?? provider.defaultModel
        let historySnapshot = currentMessages
        Task {
            let webRes = useWeb ? await fetchLiveWeb(prompt) : nil
            let webCtx = (webRes?.hasSources == true) ? (webRes?.formatContextForPrompt(maxChars: 1200) ?? "") : ""
            let badges = webRes?.sourceBadges ?? []
            do {
                let text = try await performCloudRequest(
                    provider: provider,
                    apiKey: apiKey,
                    model: model,
                    sister: sister,
                    history: historySnapshot,
                    prompt: prompt,
                    webContext: webCtx,
                    enableSearch: useWeb
                )
                await MainActor.run {
                    guard reqId == activeRequestId else { return }
                    lastResponse = text
                    appendMessage(MultiAiClient.ChatMessage(
                        role: "zoe",
                        text: text,
                        provider: "\(sister.name.uppercased()) · \(provider.displayName.uppercased()) · \(model)\(useWeb ? " · WEB" : "")",
                        glassBox: "Sister: \(sister.name) \(sister.coordLabel) · Provider: \(provider.displayName) · Multi-turn\(webRes?.hasSources == true ? " · Live Web (\(webRes!.sources.count) sources)" : "")",
                        sources: badges,
                        sisterKey: sister.key
                    ))
                    status = "\(sister.name) via \(provider.displayName) replied."
                    speakReply(text, sister: sister, resumeListening: resumeVoice)
                }
            } catch {
                await MainActor.run {
                    guard reqId == activeRequestId else { return }
                    respondOfflineSister(
                        prompt,
                        sister: sister,
                        resumeVoice: resumeVoice,
                        statusPrefix: "\(provider.displayName) unreachable: offline \(sister.name) fallback."
                    )
                }
            }
        }
    }

    private func performCloudRequest(
        provider: MultiAiClient.Provider,
        apiKey: String,
        model: String,
        sister: ZoeSisters.SisterProfile,
        history: [MultiAiClient.ChatMessage],
        prompt: String,
        webContext: String,
        enableSearch: Bool
    ) async throws -> String {
        let baseSysPrompt = MultiAiClient.systemPrompt(for: sister, provider: provider)
        let sysPrompt = webContext.isEmpty
            ? baseSysPrompt
            : baseSysPrompt + "\n\nLive verified public web search context:\n" + webContext
        if provider == .gemini {
            let cleanModel = model.trimmingCharacters(in: .whitespacesAndNewlines)
            let urlStr = "https://generativelanguage.googleapis.com/v1beta/models/\(cleanModel):generateContent?key=\(apiKey)"
            guard let url = URL(string: urlStr) else {
                throw URLError(.badURL)
            }
            var req = URLRequest(url: url)
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try MultiAiClient.buildGeminiGenerateBody(
                systemPrompt: sysPrompt,
                history: history,
                userPrompt: prompt,
                enableGoogleSearch: enableSearch
            )
            let (data, _) = try await URLSession.shared.data(for: req)
            return try MultiAiClient.parseGeminiReply(data)
        }
        if provider == .claude {
            guard let url = URL(string: provider.endpoint) else {
                throw URLError(.badURL)
            }
            var req = URLRequest(url: url)
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.setValue(apiKey, forHTTPHeaderField: "x-api-key")
            req.setValue("2023-06-01", forHTTPHeaderField: "anthropic-version")
            req.httpBody = try MultiAiClient.buildClaudeMessagesBody(model: model, systemPrompt: sysPrompt, history: history, userPrompt: prompt)
            let (data, _) = try await URLSession.shared.data(for: req)
            return try MultiAiClient.parseClaudeMessagesReply(data)
        }
        let endpoint = try MultiAiClient.validateEndpoint(provider.endpoint)
        guard let url = URL(string: endpoint) else {
            throw URLError(.badURL)
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if !apiKey.isEmpty {
            req.setValue("Bearer \(apiKey)", forHTTPHeaderField: "Authorization")
        }
        req.httpBody = try MultiAiClient.buildOpenAiChatBody(model: model, systemPrompt: sysPrompt, history: history, userPrompt: prompt)
        let (data, _) = try await URLSession.shared.data(for: req)
        return try MultiAiClient.parseOpenAiChatReply(data)
    }

    private func openClaude(_ prompt: String) {
        if let app = URL(string: OsToolsBridge.claudeDeepLinkUrl(prompt)), UIApplication.shared.canOpenURL(app) {
            openURL(app)
        } else if let web = URL(string: OsToolsBridge.claudeWebUrl(prompt)) {
            openURL(web)
        }
    }

    private func runAction(_ act: OsToolsBridge.ActionSuggestion, preferGoogle: Bool) {
        switch act.kind {
        case .navigate:
            if preferGoogle {
                if let app = URL(string: OsToolsBridge.googleMapsAppNavigationUrl(destination: act.query)),
                   UIApplication.shared.canOpenURL(app) { openURL(app) }
                else if let web = URL(string: OsToolsBridge.googleMapsWebDirectionsUrl(destination: act.query)) { openURL(web) }
            } else if let apple = URL(string: OsToolsBridge.appleMapsNavigationUrl(destination: act.query)) {
                openURL(apple)
            }
        case .mapSearch:
            let str = preferGoogle ? OsToolsBridge.googleMapsSearchUrl(query: act.query) : OsToolsBridge.appleMapsSearchUrl(query: act.query)
            if let u = URL(string: str) { openURL(u) }
        case .openLocation, .openSafety:
            stop()
            onOpenMapsSafety()
        case .toggleTorch:
            if let dev = AVCaptureDevice.default(for: .video), dev.hasTorch {
                try? dev.lockForConfiguration()
                torchOn.toggle()
                dev.torchMode = torchOn ? .on : .off
                dev.unlockForConfiguration()
                status = torchOn ? "Flashlight on." : "Flashlight off."
            }
        case .setTimer, .setAlarm:
            status = "iOS does not let third-party apps start Clock timers/alarms silently; open Clock or ask Siri."
        case .none:
            break
        }
    }

    private func startNewThread() {
        activeRequestId &+= 1
        pendingPlan.removeAll()
        let fresh = MultiAiClient.ChatThread()
        threads.insert(fresh, at: 0)
        currentThreadIndex = 0
        saveThreads()
    }

    private func appendMessage(_ msg: MultiAiClient.ChatMessage) {
        if threads.isEmpty { threads = [MultiAiClient.ChatThread()] }
        if msg.role == "user", threads[currentThreadIndex].messages.isEmpty {
            threads[currentThreadIndex].title = MultiAiClient.titleFromPrompt(msg.text)
        }
        threads[currentThreadIndex].messages.append(msg)
        saveThreads()
    }

    private func loadThreads() {
        if let data = UserDefaults.standard.data(forKey: Self.threadsStorageKey),
           let decoded = try? JSONDecoder().decode([MultiAiClient.ChatThread].self, from: data),
           !decoded.isEmpty {
            threads = decoded
        } else {
            threads = [MultiAiClient.ChatThread()]
        }
        currentThreadIndex = 0
    }

    private func saveThreads() {
        let trimmed = Array(threads.prefix(24))
        if let data = try? JSONEncoder().encode(trimmed) {
            UserDefaults.standard.set(data, forKey: Self.threadsStorageKey)
        }
    }

    private func start() {
        active = true
        status = "\(selectedSister.name) is speaking…"
        speakReply(lastResponse, sister: selectedSister, resumeListening: true)
    }

    private func handle(_ heard: String) {
        guard active else { return }
        if ConversationResponse.isStop(heard) {
            active = false
            processUserPrompt(heard, resumeVoice: false)
            status = "Conversation stopped. The microphone is off."
        } else {
            processUserPrompt(heard, resumeVoice: true)
        }
    }

    private func speakReply(_ text: String, sister: ZoeSisters.SisterProfile? = nil, resumeListening: Bool) {
        let targetSister = sister ?? selectedSister
        resumeListeningAfterSpeech = resumeListening
        let clean = ZoeSignalAndWakeCore.sanitizeForSpeech(text)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty else {
            let shouldResume = resumeListening && active
            resumeListeningAfterSpeech = false
            if shouldResume { speech.startIfNeeded() }
            return
        }
        if useNativeVoice || useKokoroLoopback {
            nativeVoice.speak(clean, profile: targetSister.voice, preferKokoroLoopback: useKokoroLoopback) {
                let shouldResume = resumeListening && self.active && self.resumeListeningAfterSpeech
                self.resumeListeningAfterSpeech = false
                if shouldResume { self.speech.startIfNeeded() }
            }
        } else {
            speaker.speak(clean, profile: targetSister.voice)
        }
    }

    private func stop() {
        activeRequestId &+= 1
        active = false
        resumeListeningAfterSpeech = false
        speech.stop()
        speaker.stop()
        nativeVoice.stop()
        status = "Conversation stopped. The microphone is off."
    }
}

struct BrainCouncilSheet: View {
    @Binding var activeProvider: MultiAiClient.Provider
    @Binding var useNativeVoice: Bool
    @Binding var useKokoroLoopback: Bool
    @Binding var useRomeLoopback: Bool
    @Binding var includeClaraCheck: Bool
    var selectedSister: ZoeSisters.SisterProfile
    var onSelectCloud: () -> Void
    var onSingZoe: () -> Void
    var onTestSisterVoice: () -> Void
    @State private var apiKey = ""
    @State private var modelName = ""
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section("Active Sister & Epistemic Balance") {
                    Text("\(selectedSister.face) \(selectedSister.name) · \(selectedSister.coordLabel)")
                        .font(.headline)
                    Text(selectedSister.role)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Toggle("Clara Epistemic Balance Check", isOn: $includeClaraCheck)
                    Toggle("Rome Persona Loopback (:8774)", isOn: $useRomeLoopback)
                }
                Section("BYO Model Provider (Optional)") {
                    Picker("Provider", selection: $activeProvider) {
                        ForEach(MultiAiClient.Provider.allCases) { p in
                            Text(p.displayName).tag(p)
                        }
                    }
                    SecureField("API Key (stored privately on device)", text: $apiKey)
                    TextField("Model ID", text: $modelName)
                    Button("Save & Activate Provider") {
                        UserDefaults.standard.set(apiKey.trimmingCharacters(in: .whitespacesAndNewlines),
                                                  forKey: "zoe_ai_key_\(activeProvider.rawValue)")
                        UserDefaults.standard.set(modelName.trimmingCharacters(in: .whitespacesAndNewlines),
                                                  forKey: "zoe_ai_model_\(activeProvider.rawValue)")
                        onSelectCloud()
                        dismiss()
                    }
                }
                Section("Sister Voice & Local Studio") {
                    Toggle("Use Zoe Native Formant Synth (Offline 44.1 kHz)", isOn: $useNativeVoice)
                    Toggle("Kokoro Local Studio (:8766)", isOn: $useKokoroLoopback)
                    Button("Test Sister Voice (\(selectedSister.name))") { onTestSisterVoice() }
                    Button("Sing Zoe") { onSingZoe() }
                }
            }
            .navigationTitle("Zoe Brain & Council")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) { Button("Done") { dismiss() } }
            }
            .onAppear(perform: loadFields)
            .onChange(of: activeProvider) { _, _ in loadFields() }
        }
    }

    private func loadFields() {
        apiKey = UserDefaults.standard.string(forKey: "zoe_ai_key_\(activeProvider.rawValue)") ?? ""
        modelName = UserDefaults.standard.string(forKey: "zoe_ai_model_\(activeProvider.rawValue)") ?? activeProvider.defaultModel
    }
}
