import ARKit
import SceneKit
import SwiftUI

/// Zoe Explore - Simultaneous Live Camera, Native ARKit 3D Space Companion & Continuous Voice for Apple (v1.0.0).
struct ZoeLiveView: View {
    @StateObject private var speech = SpeechController()
    @StateObject private var speaker = Speaker()
    @StateObject private var camera = CameraController()
    @StateObject private var nativeVoice = ZoeNativeVoice()
    @StateObject private var guidedVisionMath = ZoeGuidedVisionMathEngine()
    @StateObject private var gyroEngine = ZoeGyroscopeEngine()
    @State private var brain = ZoeBrainEngine(defaults: .standard)
    @State private var lastGyroMathMs: Int64 = 0

    @State private var active = false
    @State private var activeRequestId: UInt64 = 0
    @State private var hiZoeMode = false
    @State private var cameraOn = false
    @State private var arModeOn = false
    @State private var showWorldOn = false
    @State private var isSpeakingNow = false
    @State private var liveVoiceEnergy: Double = 0.0
    @State private var arRoamOn = true
    @State private var arStatus = "● AR · 1.2m"
    @State private var pulse = false
    @State private var useNativeVoice = false
    @State private var useKokoroLoopback = false
    @State private var useRomeLoopback = false
    @State private var includeClaraCheck = true
    @State private var selectedSisterId = "zoe"
    @State private var showToolsSheet = false
    @State private var a11yProfile: ArExploreCore.AccessibilityProfile = .standard
    @State private var kidMode = false
    @State private var typedMessage = ""
    @State private var caption = "Hi, I'm Zoe. Tap ✦ AR to explore together or tap Talk."
    @State private var stateLabel = "TAP ZOE TO TALK · MIC & CAMERA OFF"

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

    var body: some View {
        let fullScreen = cameraOn || arModeOn
        let largeCaptions = a11yProfile != .standard || kidMode
        let sisterAccent = Color(hex: selectedSister.accentHex)
        ZStack {
            // Layer 0: True edge-to-edge full-screen Camera / ARKit stage
            if arModeOn {
                ZoeArKitSpaceView(
                    roamEnabled: $arRoamOn,
                    statusText: $arStatus,
                    accentHex: selectedSister.accentHex
                ) { spotted in
                    let q = a11yProfile == .blindLowVision
                        ? ArExploreCore.formatGuidedSceneCue(
                            primaryLabel: spotted.primaryLabel,
                            ocrSnippet: spotted.ocrSnippet,
                            normalizedX: 0,
                            distanceMeters: spotted.distanceMeters,
                            kidFriendly: kidMode
                        )
                        : ArExploreCore.buildCuriousQuestion(for: spotted)
                    guidedVisionMath.recordContextToken("ar:\(spotted.primaryLabel)")
                    runGuidedVisionMathStep(force: true)
                    caption = q
                    if a11yProfile != .deafHoH {
                        speakClean(q)
                    }
                }
                .ignoresSafeArea()
            } else if cameraOn {
                CameraPreview(session: camera.session)
                    .ignoresSafeArea()
            }

            if fullScreen {
                VStack(spacing: 0) {
                    LinearGradient(
                        colors: [Color.black.opacity(0.55), Color.clear],
                        startPoint: .top, endPoint: .bottom
                    )
                    .frame(height: 112)
                    Spacer()
                    LinearGradient(
                        colors: [Color.black.opacity(0.68), Color.clear],
                        startPoint: .bottom, endPoint: .top
                    )
                    .frame(height: 185)
                }
                .ignoresSafeArea()
                .allowsHitTesting(false)
            }

            // Layer 1: Calm, Minimal Foreground Chrome (focus on the screen!)
            VStack(spacing: 12) {
                HStack(spacing: 8) {
                    HStack(spacing: 6) {
                        Circle()
                            .fill(sisterAccent)
                            .frame(width: 8, height: 8)
                        Text(arModeOn ? arStatus : (cameraOn ? "● Live · \(selectedSister.name)" : "\(selectedSister.name) · \(selectedSister.coordLabel)"))
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(fullScreen ? Color.white : GemPalette.ink)
                    }
                    .padding(.horizontal, 12)
                    .padding(.vertical, 7)
                    .background(
                        Capsule().fill(fullScreen ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(GemPalette.surface))
                    )
                    .overlay(
                        Capsule().stroke(fullScreen ? Color.clear : GemPalette.hairline, lineWidth: 0.8)
                    )
                    if let mathSnap = guidedVisionMath.latestSnapshot {
                        Text(mathSnap.formatHudBadge())
                            .font(.caption2.monospaced().weight(.semibold))
                            .lineLimit(1)
                            .minimumScaleFactor(0.8)
                            .foregroundStyle(
                                mathSnap.hazardAlertActive
                                    ? GemPalette.ochre
                                    : (fullScreen ? Color.white.opacity(0.92) : GemPalette.cobalt)
                            )
                            .padding(.horizontal, 10)
                            .padding(.vertical, 6)
                            .background(
                                Capsule().fill(fullScreen ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(GemPalette.surface))
                            )
                            .overlay(
                                Capsule().stroke(fullScreen ? Color.clear : GemPalette.hairline, lineWidth: 0.8)
                            )
                    }
                    Spacer()
                    Button {
                        showWorldOn.toggle()
                        if showWorldOn && !cameraOn && !arModeOn {
                            cameraOn = true
                            camera.start()
                        }
                    } label: {
                        HStack(spacing: 4) {
                            Image(systemName: "figure.stand")
                                .font(.caption.weight(.semibold))
                            Text(showWorldOn ? "Zoe 3D" : "Show World")
                                .font(.caption.weight(.semibold))
                        }
                        .foregroundStyle(showWorldOn ? Color(hex: "#0C0911") : (fullScreen ? Color.white : GemPalette.ink))
                        .padding(.horizontal, 11)
                        .frame(minHeight: 36)
                        .background(
                            Capsule().fill(
                                showWorldOn
                                    ? AnyShapeStyle(GemPalette.ochre)
                                    : (fullScreen ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(GemPalette.surface))
                            )
                        )
                        .overlay(
                            Capsule().stroke(showWorldOn ? GemPalette.ochre : (fullScreen ? Color.clear : GemPalette.hairline), lineWidth: 0.8)
                        )
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Toggle Zoe Show-Her-The-World 3D companion")

                    Button {
                        showToolsSheet = true
                    } label: {
                        Image(systemName: "slider.horizontal.3")
                            .font(.body.weight(.semibold))
                            .foregroundStyle(fullScreen ? Color.white : GemPalette.ink)
                            .frame(width: 40, height: 40)
                            .background(
                                Circle().fill(fullScreen ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(GemPalette.surface))
                            )
                            .overlay(
                                Circle().stroke(fullScreen ? Color.clear : GemPalette.hairline, lineWidth: 0.8)
                            )
                    }
                    .accessibilityLabel("Open Zoe Explore tools and accessibility settings")
                }
                .padding(.horizontal, 16)

                Spacer(minLength: 4)

                if !fullScreen {
                    Button(action: onOrbTap) {
                        ZStack {
                            Circle()
                                .fill(RadialGradient(
                                    colors: [
                                        (active ? GemPalette.emerald : sisterAccent).opacity(0.68),
                                        sisterAccent.opacity(0.28),
                                        GemPalette.cobalt.opacity(0.10),
                                        Color.clear,
                                    ],
                                    center: .center,
                                    startRadius: 16,
                                    endRadius: 116
                                ))
                                .frame(width: 224, height: 224)
                                .scaleEffect(pulse ? 1.07 : 0.94)
                                .animation(.easeInOut(duration: 2.0).repeatForever(autoreverses: true), value: pulse)

                            Ellipse()
                                .stroke(
                                    LinearGradient(
                                        colors: [sisterAccent.opacity(0.88), GemPalette.ochre.opacity(0.75), GemPalette.seafoam.opacity(0.55)],
                                        startPoint: .topLeading,
                                        endPoint: .bottomTrailing
                                    ),
                                    lineWidth: 2.4
                                )
                                .frame(width: 166, height: 118)
                                .rotationEffect(.degrees(pulse ? 26 : -14))
                                .animation(.easeInOut(duration: 3.4).repeatForever(autoreverses: true), value: pulse)

                            ZoePortraitCrest(size: 74)
                        }
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("\(selectedSister.name) Explore orb. Tap to speak or interrupt.")

                    Text(stateLabel)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(GemPalette.ochre)
                    Spacer(minLength: 4)
                }

                Text(caption)
                    .font(largeCaptions ? .title3.weight(.medium) : .subheadline)
                    .foregroundStyle(fullScreen ? Color.white : GemPalette.ink)
                    .multilineTextAlignment(.center)
                    .lineLimit(largeCaptions ? 5 : 3)
                    .padding(12)
                    .frame(maxWidth: .infinity)
                    .background(fullScreen ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(Color.clear))
                    .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
                    .padding(.horizontal, 16)

                if a11yProfile == .deafHoH {
                    HStack(spacing: 8) {
                        TextField("Type to \(selectedSister.name)…", text: $typedMessage)
                            .textFieldStyle(.roundedBorder)
                        Button("Send") {
                            let q = typedMessage.trimmingCharacters(in: .whitespacesAndNewlines)
                            guard !q.isEmpty else { return }
                            typedMessage = ""
                            respondToLiveInput(q, userEcho: "You: \(q)", shouldSpeak: false)
                        }
                        .buttonStyle(GemPrimaryButtonStyle())
                    }
                    .padding(.horizontal, 16)
                }

                if !fullScreen {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(ZoeSisters.allPersonas) { sister in
                                let isSelected = sister.key == selectedSister.key
                                let chipAccent = Color(hex: sister.accentHex)
                                Button {
                                    selectSister(sister)
                                } label: {
                                    HStack(spacing: 5) {
                                        Circle()
                                            .fill(chipAccent)
                                            .frame(width: 7, height: 7)
                                        Text(sister.name)
                                            .font(.caption.weight(.semibold))
                                        Text(sister.coordLabel)
                                            .font(.caption2.monospaced())
                                            .opacity(0.8)
                                    }
                                    .foregroundStyle(isSelected ? Color.white : GemPalette.ink)
                                    .padding(.horizontal, 11)
                                    .frame(minHeight: 32)
                                    .background(
                                        Capsule().fill(isSelected ? GemPalette.opticalGlass : GemPalette.surface)
                                    )
                                    .overlay(
                                        Capsule().stroke(isSelected ? chipAccent : GemPalette.hairline, lineWidth: isSelected ? 1.6 : 0.8)
                                    )
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(.horizontal, 16)
                    }
                }

                // Minimal 3-Button Bottom Dock
                HStack(spacing: 8) {
                    Button(arModeOn ? "● AR" : "✦ AR") {
                        if arModeOn {
                            arModeOn = false
                        } else {
                            cameraOn = false
                            camera.stop()
                            arModeOn = true
                            if a11yProfile != .deafHoH { onOrbTap() }
                        }
                    }
                    .buttonStyle(GemKeycapButtonStyle(accent: arModeOn ? GemPalette.cobalt : GemPalette.seafoam))

                    Button(active ? "Listening…" : (a11yProfile == .deafHoH && fullScreen ? "Look" : "Talk")) {
                        if a11yProfile == .deafHoH && fullScreen {
                            camera.inspect()
                            caption = camera.narration
                        } else {
                            onOrbTap()
                        }
                    }
                    .buttonStyle(GemPrimaryButtonStyle())

                    Button("End", action: stopLive)
                        .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.ruby))
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 16)
            }

            if showWorldOn {
                VStack {
                    HStack {
                        Spacer()
                        ZoeShowWorldCompanionOverlay(
                            visionSnapshot: guidedVisionMath.latestSnapshot,
                            gyroSnapshot: gyroEngine.snapshot,
                            activeSisterKey: selectedSisterId,
                            voiceEnergy: liveVoiceEnergy,
                            isSpeaking: isSpeakingNow,
                            isListening: active && !isSpeakingNow,
                            onDismiss: { showWorldOn = false }
                        )
                    }
                    .padding(.top, 64)
                    .padding(.trailing, 14)
                    Spacer()
                }
            }
        }
        .sheet(isPresented: $showToolsSheet) {
            NavigationStack {
                Form {
                    Section("Honeycomb Sister & Peer") {
                        Picker("Active Persona", selection: $selectedSisterId) {
                            ForEach(ZoeSisters.allPersonas) { sister in
                                Text("\(sister.face) \(sister.name) (\(sister.coordLabel))").tag(sister.key)
                            }
                        }
                        .onChange(of: selectedSisterId) { _, newId in
                            selectSister(ZoeSisters.resolve(newId))
                        }
                        Toggle("Clara Epistemic Balance Check", isOn: $includeClaraCheck)
                        Toggle("Rome Persona Loopback (:8774)", isOn: $useRomeLoopback)
                    }
                    Section("Accessibility & Guided Navigation") {
                        Picker("Mode", selection: $a11yProfile) {
                            Text("Standard").tag(ArExploreCore.AccessibilityProfile.standard)
                            Text("Deaf / Hard-of-Hearing").tag(ArExploreCore.AccessibilityProfile.deafHoH)
                            Text("Blind / Low-Vision Audio").tag(ArExploreCore.AccessibilityProfile.blindLowVision)
                        }
                        Toggle("Kid-Friendly Simple Mode", isOn: $kidMode)
                    }
                    Section("Camera & Spatial AR") {
                        Toggle("Show-Her-The-World (Zoe 3D)", isOn: $showWorldOn)
                        Toggle("Live Camera", isOn: Binding(
                            get: { cameraOn },
                            set: { on in
                                cameraOn = on
                                if on { camera.start() } else { camera.stop() }
                            }
                        ))
                        Toggle("Auto-Glide", isOn: $arRoamOn)
                    }
                    Section("Voice & Fun") {
                        Toggle("Hi Zoe Wake Mode", isOn: $hiZoeMode)
                        Toggle("Zoe 44.1 kHz Offline Voice", isOn: $useNativeVoice)
                        Toggle("Kokoro Local Studio (:8766)", isOn: $useKokoroLoopback)
                        Button("Calm Fact") {
                            showToolsSheet = false
                            respondToLiveInput(
                                "Tell me a short calming science fact about nature.",
                                userEcho: nil,
                                shouldSpeak: a11yProfile != .deafHoH
                            )
                        }
                        Button("Test \(selectedSister.name) Voice") {
                            showToolsSheet = false
                            if a11yProfile != .deafHoH {
                                speakClean(selectedSister.greeting)
                            }
                        }
                        Button("Sing Zoe") {
                            showToolsSheet = false
                            nativeVoice.singZoe(profile: selectedSister.voice)
                        }
                    }
                }
                .navigationTitle("Explore Tools")
                .toolbar {
                    Button("Done") { showToolsSheet = false }
                }
            }
            .presentationDetents([.medium, .large])
        }
        .gemScreen()
        .onAppear {
            pulse = true
            guidedVisionMath.setActiveSister(selectedSisterId)
            syncGyroscopeLifecycle()
            speech.onPartialTranscript = { partial in
                if active && !hiZoeMode && !partial.isEmpty {
                    caption = "You: \(partial)"
                    liveVoiceEnergy = 0.45
                    guidedVisionMath.updateAudioTelemetry(normalizedVoiceRms: 0.42, ambientNoiseFloor: 0.04)
                }
            }
            speech.onSilenceTimeout = {
                liveVoiceEnergy = 0.0
                guidedVisionMath.updateAudioTelemetry(normalizedVoiceRms: 0.02, ambientNoiseFloor: 0.04)
                if active {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.28) {
                        if active { speech.startIfNeeded() }
                    }
                }
            }
            speech.onTranscript = { heard in
                guard active else { return }
                liveVoiceEnergy = 0.58
                guidedVisionMath.updateAudioTelemetry(normalizedVoiceRms: 0.55, ambientNoiseFloor: 0.04)
                guidedVisionMath.recordContextToken("voice:\(String(heard.prefix(24)))")
                if ConversationResponse.isStop(heard) {
                    stopLive()
                    return
                }
                if hiZoeMode {
                    if ZoeSignalAndWakeCore.isHiZoeTrigger(heard) {
                        hiZoeMode = false
                        let trailing = ZoeSignalAndWakeCore.stripWakePrefix(heard)
                        if trailing.isEmpty {
                            let reply = selectedSister.greeting
                            caption = reply
                            speakClean(reply)
                        } else {
                            respondToLiveInput(trailing, userEcho: nil, shouldSpeak: true)
                        }
                    } else if active {
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                            if active { speech.startIfNeeded() }
                        }
                    }
                    return
                }
                if cameraOn {
                    camera.inspect()
                }
                let sightPrefix = cameraOn && !camera.narration.isEmpty ? "\(camera.narration) " : ""
                respondToLiveInput(sightPrefix + heard, userEcho: "You: \(heard)", shouldSpeak: true)
            }
            speaker.onFinish = {
                isSpeakingNow = false
                liveVoiceEnergy = 0.0
                if active {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.26) {
                        if active { speech.startIfNeeded() }
                    }
                }
            }
        }
        .onChange(of: cameraOn) { _, _ in
            syncGyroscopeLifecycle()
        }
        .onChange(of: arModeOn) { _, _ in
            syncGyroscopeLifecycle()
        }
        .onChange(of: showWorldOn) { _, _ in
            syncGyroscopeLifecycle()
        }
        .onChange(of: camera.inspectionCount) { _, _ in
            runGuidedVisionMathStep(force: true)
            if let topLabel = camera.labels.first {
                guidedVisionMath.recordContextToken("inspect:\(topLabel)")
            } else if !camera.recognizedText.isEmpty {
                guidedVisionMath.recordContextToken("ocr:\(String(camera.recognizedText.prefix(24)))")
            }
        }
        .onChange(of: gyroEngine.snapshot) { _, _ in
            guard cameraOn || arModeOn || showWorldOn else { return }
            runGuidedVisionMathStep(force: false)
        }
        .onDisappear(perform: stopLive)
    }

    private func selectSister(_ sister: ZoeSisters.SisterProfile) {
        activeRequestId &+= 1
        active = false
        isSpeakingNow = false
        liveVoiceEnergy = 0.0
        speech.stop()
        speaker.stop()
        nativeVoice.stop()
        selectedSisterId = sister.key
        guidedVisionMath.setActiveSister(sister.key)
        caption = sister.greeting
        stateLabel = "TAP \(sister.name.uppercased()) TO TALK · \(sister.coordLabel)"
    }

    private func syncGyroscopeLifecycle() {
        if cameraOn || arModeOn || showWorldOn {
            gyroEngine.start()
        } else {
            gyroEngine.stop()
        }
    }

    private func runGuidedVisionMathStep(force: Bool) {
        let nowMs = Int64(Date().timeIntervalSince1970 * 1000.0)
        if !force && (nowMs - lastGyroMathMs) < 250 {
            return
        }
        lastGyroMathMs = nowMs
        let gSnap = gyroEngine.snapshot
        let hasThumb = camera.latestLumaThumb8x8.count == ZoeGuidedVisionMathEngine.numPatches
        let thumb = hasThumb
            ? camera.latestLumaThumb8x8
            : [UInt8](repeating: 128, count: ZoeGuidedVisionMathEngine.numPatches)
        let delta01: Float = hasThumb ? camera.latestSceneDelta01 : 0.0
        guidedVisionMath.processFrame(
            lumaThumb8x8: thumb,
            gyroStability01: Float(gSnap.stabilityScore),
            gyroAngularDegPerSec: Float(gSnap.angularSpeedDegPerSec),
            sceneDelta01: delta01,
            nowMs: nowMs
        )
    }

    private func respondToLiveInput(_ query: String, userEcho: String?, shouldSpeak: Bool) {
        activeRequestId &+= 1
        let reqId = activeRequestId
        let sister = selectedSister
        if useRomeLoopback {
            Task {
                do {
                    let urlStr = try MultiAiClient.romeSisterChatUrl()
                    guard let url = URL(string: urlStr) else { throw URLError(.badURL) }
                    var req = URLRequest(url: url)
                    req.httpMethod = "POST"
                    req.setValue("application/json", forHTTPHeaderField: "Content-Type")
                    req.httpBody = try MultiAiClient.buildRomeSisterChatBody(
                        sisterKey: sister.key,
                        prompt: query,
                        includeClaraCheck: includeClaraCheck
                    )
                    let (data, resp) = try await Self.loopbackSession.data(for: req)
                    guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
                        throw URLError(.badServerResponse)
                    }
                    let parsed = try MultiAiClient.parseRomeSisterChatReply(data)
                    let combined = parsed.claraNote.isEmpty ? parsed.reply : "\(parsed.reply)\n\n\(parsed.claraNote)"
                    await MainActor.run {
                        guard reqId == activeRequestId else { return }
                        caption = userEcho.map { "\($0)\n\n\(combined)" } ?? combined
                        if shouldSpeak { speakClean(parsed.reply) }
                    }
                } catch {
                    await MainActor.run {
                        guard reqId == activeRequestId else { return }
                        respondOfflineLive(query, sister: sister, userEcho: userEcho, shouldSpeak: shouldSpeak)
                    }
                }
            }
            return
        }
        respondOfflineLive(query, sister: sister, userEcho: userEcho, shouldSpeak: shouldSpeak)
    }

    private func respondOfflineLive(
        _ query: String,
        sister: ZoeSisters.SisterProfile,
        userEcho: String?,
        shouldSpeak: Bool
    ) {
        let res = brain.respond(query, sisterQuery: sister.key, includeClaraCheck: includeClaraCheck)
        let combined = res.claraNote.isEmpty ? res.reply : "\(res.reply)\n\n\(res.claraNote)"
        caption = userEcho.map { "\($0)\n\n\(combined)" } ?? combined
        if shouldSpeak { speakClean(res.reply) }
    }

    private func speakClean(_ raw: String) {
        let sister = selectedSister
        let clean = ZoeSignalAndWakeCore.sanitizeForSpeech(raw)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty else {
            isSpeakingNow = false
            liveVoiceEnergy = 0.0
            if active {
                stateLabel = arModeOn ? "AR SPACE LIVE · EXPLORE & TALK" : (cameraOn ? "LIVE VOICE + SIGHT · SPEAK NATURALLY" : "LIVE · LISTENING NATURALLY")
                speech.startIfNeeded()
            } else {
                stateLabel = "TAP \(sister.name.uppercased()) TO TALK · \(sister.coordLabel)"
            }
            return
        }
        isSpeakingNow = true
        liveVoiceEnergy = 0.72
        stateLabel = "\(sister.name.uppercased()) IS SPEAKING · TAP ORB TO INTERRUPT"
        if useNativeVoice || useKokoroLoopback {
            nativeVoice.speak(clean, profile: sister.voice, preferKokoroLoopback: useKokoroLoopback) {
                isSpeakingNow = false
                liveVoiceEnergy = 0.0
                if active {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.26) {
                        if active { speech.startIfNeeded() }
                    }
                }
            }
        } else {
            speaker.speak(clean, profile: sister.voice)
        }
    }

    private func onOrbTap() {
        activeRequestId &+= 1
        isSpeakingNow = false
        liveVoiceEnergy = 0.0
        speaker.stop()
        nativeVoice.stop()
        active = true
        stateLabel = arModeOn ? "AR SPACE LIVE · EXPLORE & TALK" : (cameraOn ? "LIVE VOICE + SIGHT · SPEAK NATURALLY" : "LIVE · LISTENING NATURALLY")
        speech.startIfNeeded()
    }

    private func stopLive() {
        activeRequestId &+= 1
        active = false
        hiZoeMode = false
        cameraOn = false
        arModeOn = false
        showWorldOn = false
        isSpeakingNow = false
        liveVoiceEnergy = 0.0
        lastGyroMathMs = 0
        speech.stop()
        speaker.stop()
        nativeVoice.stop()
        camera.stop()
        gyroEngine.stop()
        guidedVisionMath.reset()
        stateLabel = "EXPLORE PAUSED · MIC & CAMERA OFF"
    }
}

/// Native Apple ARKit 6DoF + SceneKit Floating 3D GEM Companion View.
struct ZoeArKitSpaceView: UIViewRepresentable {
    @Binding var roamEnabled: Bool
    @Binding var statusText: String
    var accentHex: String = "#f35670"
    var onSpotTapped: (ArExploreCore.SpatialDiscovery) -> Void

    func makeCoordinator() -> Coordinator {
        Coordinator(parent: self)
    }

    func makeUIView(context: Context) -> ARSCNView {
        let view = ARSCNView(frame: .zero)
        view.delegate = context.coordinator
        view.automaticallyUpdatesLighting = true

        // Build glowing 3D GEM Prism + Halo Ring node tinted to the active Sister
        let pyramidTop = SCNPyramid(width: 0.12, height: 0.12, length: 0.12)
        pyramidTop.firstMaterial?.diffuse.contents = UIColor(hex: accentHex, alpha: 0.88)
        pyramidTop.firstMaterial?.emission.contents = UIColor(hex: accentHex, alpha: 0.45)
        let topNode = SCNNode(geometry: pyramidTop)

        let ring = SCNTorus(ringRadius: 0.14, pipeRadius: 0.004)
        ring.firstMaterial?.diffuse.contents = UIColor(hex: accentHex, alpha: 0.85)
        let ringNode = SCNNode(geometry: ring)
        ringNode.eulerAngles.x = .pi / 5

        let zoeRoot = SCNNode()
        zoeRoot.position = SCNVector3(0, -0.05, -1.1)
        zoeRoot.addChildNode(topNode)
        zoeRoot.addChildNode(ringNode)
        zoeRoot.runAction(.repeatForever(.rotateBy(x: 0, y: .pi * 2, z: 0, duration: 9.0)))
        view.scene.rootNode.addChildNode(zoeRoot)
        context.coordinator.zoeNode = zoeRoot
        context.coordinator.pyramidNode = topNode
        context.coordinator.ringNode = ringNode

        let tap = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.handleTap(_:)))
        view.addGestureRecognizer(tap)

        let cfg = ARWorldTrackingConfiguration()
        cfg.planeDetection = [.horizontal, .vertical]
        view.session.run(cfg)
        return view
    }

    func updateUIView(_ uiView: ARSCNView, context: Context) {
        context.coordinator.parent = self
        context.coordinator.pyramidNode?.geometry?.firstMaterial?.diffuse.contents = UIColor(hex: accentHex, alpha: 0.88)
        context.coordinator.pyramidNode?.geometry?.firstMaterial?.emission.contents = UIColor(hex: accentHex, alpha: 0.45)
        context.coordinator.ringNode?.geometry?.firstMaterial?.diffuse.contents = UIColor(hex: accentHex, alpha: 0.85)
    }

    static func dismantleUIView(_ uiView: ARSCNView, coordinator: Coordinator) {
        uiView.session.pause()
    }

    final class Coordinator: NSObject, ARSCNViewDelegate {
        var parent: ZoeArKitSpaceView
        weak var zoeNode: SCNNode?
        weak var pyramidNode: SCNNode?
        weak var ringNode: SCNNode?
        private var planeCount = 0

        init(parent: ZoeArKitSpaceView) {
            self.parent = parent
        }

        func renderer(_ renderer: SCNSceneRenderer, didAdd node: SCNNode, for anchor: ARAnchor) {
            guard anchor is ARPlaneAnchor else { return }
            planeCount += 1
            let count = planeCount
            DispatchQueue.main.async {
                self.parent.statusText = "● ARKit 6DoF · \(count) surfaces"
            }
        }

        @objc func handleTap(_ gesture: UITapGestureRecognizer) {
            guard let view = gesture.view as? ARSCNView else { return }
            let pt = gesture.location(in: view)
            guard let query = view.raycastQuery(from: pt, allowing: .estimatedPlane, alignment: .any),
                  let hit = view.session.raycast(query).first,
                  let zoeNode else { return }
            let t = hit.worldTransform.columns.3
            let dest = SCNVector3(t.x, t.y + ArExploreCore.hoverClearanceM, t.z)
            zoeNode.runAction(SCNAction.move(to: dest, duration: 0.85))
            let dist = sqrt(t.x * t.x + t.y * t.y + t.z * t.z)
            let disc = ArExploreCore.SpatialDiscovery(
                primaryLabel: "surface",
                ocrSnippet: "",
                position: ArExploreCore.Vec3(x: t.x, y: t.y, z: t.z),
                distanceMeters: dist
            )
            parent.onSpotTapped(disc)
        }
    }
}
