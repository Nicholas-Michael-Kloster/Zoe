import SwiftUI
import ZoeCore

struct GuidedVisionView: View {
    @Binding var selection: Int
    @StateObject private var camera = CameraController()
    @StateObject private var speech = SpeechController()
    @StateObject private var speaker = Speaker()
    @StateObject private var guidedVisionMath = ZoeGuidedVisionMathEngine()
    @StateObject private var gyroEngine = ZoeGyroscopeEngine()
    @Environment(\.openURL) private var openURL
    @State private var improveExpanded = false
    @State private var teachLabel = ""
    @State private var structuralNote = ""
    @State private var learnedLabels: [String] = []
    @State private var showWorldOn = false
    @State private var isSpeakingNow = false
    @State private var isListeningNow = false
    @State private var liveVoiceEnergy = 0.0
    @State private var lastGyroMathMs: Int64 = 0

    var body: some View {
        ZStack(alignment: .topTrailing) {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if camera.isRunning {
                        ZStack(alignment: .topTrailing) {
                            CameraPreview(session: camera.session)
                                .frame(height: 290)
                                .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
                                .accessibilityLabel("Camera preview. Analyze only when Inspect is pressed.")

                            Text(gyroEngine.snapshot.compactHudLabel)
                                .font(.caption2.monospaced().weight(.semibold))
                                .foregroundStyle(Color(hex: "#FAF3F5"))
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                                .background(Capsule().fill(Color(hex: "#0C0911").opacity(0.66)))
                                .overlay(Capsule().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.7))
                                .padding(10)
                        }
                    } else {
                        VStack(spacing: 8) {
                            Image(systemName: "eye")
                                .font(.system(size: 32, weight: .light))
                                .foregroundStyle(GemPalette.ochre)
                            Text("Camera is off")
                                .font(.headline)
                                .foregroundStyle(.white)
                            Text("Tap Start camera when you are ready.\nNothing listens, watches, or saves without your tap.")
                                .font(.subheadline)
                                .multilineTextAlignment(.center)
                                .foregroundStyle(Color.white.opacity(0.80))
                        }
                        .frame(maxWidth: .infinity, minHeight: 200)
                        .background(GemPalette.opticalGlass)
                        .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
                        .overlay(
                            RoundedRectangle(cornerRadius: 22, style: .continuous)
                                .stroke(GemPalette.ochre.opacity(0.45), lineWidth: 1)
                        )
                    }

                    HStack(spacing: 8) {
                        Text(camera.status)
                            .font(.footnote)
                            .foregroundStyle(GemPalette.muted)
                        Spacer(minLength: 8)
                        Button {
                            showWorldOn.toggle()
                            syncGyroscopeLifecycle()
                        } label: {
                            HStack(spacing: 4) {
                                Image(systemName: "figure.stand")
                                    .font(.caption.weight(.semibold))
                                Text(showWorldOn ? "Zoe 3D On" : "Show World")
                                    .font(.caption.weight(.semibold))
                            }
                            .foregroundStyle(showWorldOn ? Color(hex: "#0C0911") : GemPalette.ink)
                            .padding(.horizontal, 11)
                            .frame(minHeight: 32)
                            .background(Capsule().fill(showWorldOn ? GemPalette.ochre : GemPalette.surface))
                            .overlay(Capsule().stroke(GemPalette.ochre.opacity(0.45), lineWidth: 0.8))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("Toggle Zoe Show-Her-The-World 3D companion")
                    }

                    if let snap = guidedVisionMath.latestSnapshot {
                        HStack(spacing: 8) {
                            Text(snap.formatHudBadge())
                                .font(.caption.monospaced().weight(.semibold))
                                .foregroundStyle(snap.hazardAlertActive ? GemPalette.ruby : GemPalette.seafoam)
                            Text("Advisory · ROI \(snap.smoothedRoi.formatCompact())")
                                .font(.caption2.monospaced())
                                .foregroundStyle(GemPalette.muted)
                            Spacer(minLength: 0)
                        }
                        .padding(.horizontal, 12)
                        .padding(.vertical, 6)
                        .gemCard(radius: 12)
                        .accessibilityElement(children: .combine)
                    }

                    HStack(spacing: 10) {
                        Button("Start camera") { camera.start() }
                            .buttonStyle(GemPrimaryButtonStyle())
                        Button("Inspect once") { camera.inspect() }
                            .buttonStyle(GemKeycapButtonStyle())
                            .disabled(camera.isBusy)
                    }

                    HStack(spacing: 10) {
                        Button("Voice") {
                            isListeningNow = true
                            liveVoiceEnergy = 0.25
                            speech.start()
                        }
                        .buttonStyle(GemKeycapButtonStyle())
                        Button("Speak") {
                            isSpeakingNow = true
                            liveVoiceEnergy = 0.70
                            speaker.speak(camera.narration)
                        }
                        .buttonStyle(GemKeycapButtonStyle())
                        Button("Stop") {
                            isListeningNow = false
                            isSpeakingNow = false
                            liveVoiceEnergy = 0.0
                            speech.stop()
                            speaker.stop()
                        }
                        .buttonStyle(GemKeycapButtonStyle())
                    }

                    Text(speech.status)
                        .font(.footnote)
                        .foregroundStyle(GemPalette.muted)

                    Text(camera.shareText)
                        .font(.body)
                        .foregroundStyle(GemPalette.ink)
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(18)
                        .gemCard(radius: 22)

                    DisclosureGroup("Improve recognition (Offline memory: \(learnedLabels.count))", isExpanded: $improveExpanded) {
                        VStack(alignment: .leading, spacing: 10) {
                            if !structuralNote.isEmpty {
                                Text(structuralNote)
                                    .font(.footnote)
                                    .foregroundStyle(GemPalette.seafoam)
                            }
                            HStack(spacing: 8) {
                                TextField("Teach Zoe object name…", text: $teachLabel)
                                    .textFieldStyle(.roundedBorder)
                                Button("Learn") {
                                    let cleaned = teachLabel.trimmingCharacters(in: .whitespacesAndNewlines)
                                    guard !cleaned.isEmpty else { return }
                                    if !learnedLabels.contains(where: { $0.caseInsensitiveCompare(cleaned) == .orderedSame }) {
                                        learnedLabels.append(cleaned)
                                    }
                                    guidedVisionMath.recordContextToken("learn:\(cleaned)")
                                    structuralNote = "Learned \"\(cleaned)\" locally on-device to sharpen future Guided Vision & Explore recognition."
                                    teachLabel = ""
                                }
                                .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.emerald))
                            }
                            Button("Silent Patent Structural Prior (CPC Physical)") {
                                runSilentPatentPrior()
                            }
                            .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.seafoam))
                        }
                        .padding(.top, 8)
                    }
                    .padding(14)
                    .gemCard(radius: 18)

                    HStack(spacing: 10) {
                        ShareLink(item: camera.shareText)
                            .buttonStyle(GemKeycapButtonStyle())
                        Button("External Gemini") {
                            if let url = URL(string: "https://gemini.google.com") { openURL(url) }
                        }
                        .buttonStyle(GemKeycapButtonStyle(accent: GemPalette.ochre))
                    }

                    Text("Voice commands: inspect, repeat, stop, measure, battery. Image labels are computational advisory outputs, not proof of identity or safety.")
                        .font(.footnote)
                        .foregroundStyle(GemPalette.muted)
                }
                .padding(18)
            }

            if showWorldOn {
                ZoeShowWorldCompanionOverlay(
                    visionSnapshot: guidedVisionMath.latestSnapshot,
                    gyroSnapshot: gyroEngine.snapshot,
                    activeSisterKey: "zoe",
                    voiceEnergy: liveVoiceEnergy,
                    isSpeaking: isSpeakingNow,
                    isListening: isListeningNow,
                    onDismiss: {
                        showWorldOn = false
                        syncGyroscopeLifecycle()
                    }
                )
                .padding(.top, 18)
                .padding(.trailing, 18)
            }
        }
        .gemScreen()
        .onAppear {
            speech.onCommand = handle
            speech.onPartialTranscript = { partial in
                if !partial.isEmpty {
                    liveVoiceEnergy = 0.42
                    guidedVisionMath.updateAudioTelemetry(normalizedVoiceRms: 0.42, ambientNoiseFloor: 0.04)
                }
            }
            speech.onSilenceTimeout = {
                isListeningNow = false
                liveVoiceEnergy = 0.0
                guidedVisionMath.updateAudioTelemetry(normalizedVoiceRms: 0.02, ambientNoiseFloor: 0.04)
            }
            speaker.onFinish = {
                isSpeakingNow = false
                liveVoiceEnergy = 0.0
            }
            syncGyroscopeLifecycle()
        }
        .onChange(of: camera.isRunning) { _, _ in
            syncGyroscopeLifecycle()
        }
        .onChange(of: gyroEngine.snapshot) { _, _ in
            guard camera.isRunning || showWorldOn else { return }
            runGuidedVisionMathStep(force: false)
        }
        .onChange(of: camera.inspectionCount) { _, _ in
            runGuidedVisionMathStep(force: true)
            if let topLabel = camera.labels.first {
                guidedVisionMath.recordContextToken("label:\(topLabel)")
            } else if !camera.recognizedText.isEmpty {
                guidedVisionMath.recordContextToken("ocr:\(String(camera.recognizedText.prefix(24)))")
            }
        }
        .onDisappear {
            camera.stop()
            speech.stop()
            speaker.stop()
            gyroEngine.stop()
            showWorldOn = false
            isSpeakingNow = false
            isListeningNow = false
            liveVoiceEnergy = 0.0
            lastGyroMathMs = 0
            guidedVisionMath.reset()
        }
    }

    private func syncGyroscopeLifecycle() {
        if camera.isRunning || showWorldOn {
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

    private func runSilentPatentPrior() {
        let base = camera.narration.trimmingCharacters(in: .whitespacesAndNewlines)
        let detected = ScientificVisualAndPatentCore.extractPatentNumber(from: base)
        let rawQ = detected.isEmpty ? String(base.prefix(64)) : detected
        let filtered = ScientificVisualAndPatentCore.applyPhysicalCpcFilter(query: rawQ.isEmpty ? "optical prism gear" : rawQ, detectedPatentId: detected)
        structuralNote = "Checking physical patent classes (A47/B25/F16/G01/G02/H01) silently…"
        let inner = "q=\(filtered.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? "prism")&num=3"
        let encoded = inner.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? inner
        guard let url = URL(string: "https://patents.google.com/xhr/query?url=\(encoded)") else { return }
        Task {
            do {
                let (data, _) = try await URLSession.shared.data(from: url)
                let raw = String(data: data, encoding: .utf8) ?? ""
                let matches = ScientificVisualAndPatentCore.parseGooglePatentsJson(raw, maxResults: 3)
                await MainActor.run {
                    if let top = matches.first {
                        let concept = ScientificVisualAndPatentCore.cleanPhysicalConcept(top.title)
                        if !learnedLabels.contains(where: { $0.caseInsensitiveCompare(concept) == .orderedSame }) {
                            learnedLabels.append(concept)
                        }
                        let dims = top.dimensionsNote.isEmpty ? "" : " · Scale: \(top.dimensionsNote)"
                        structuralNote = "Refined & learned offline: \(concept)\(dims)"
                    } else {
                        structuralNote = "No high-confidence physical patent match, type an object name above to teach Zoe directly."
                    }
                }
            } catch {
                await MainActor.run {
                    structuralNote = "Offline right now, type an object name above to teach Zoe directly."
                }
            }
        }
    }

    private func handle(_ command: VoiceCommand) {
        isListeningNow = false
        switch command {
        case .inspect:
            liveVoiceEnergy = 0.0
            camera.inspect()
        case .repeatResult:
            isSpeakingNow = true
            liveVoiceEnergy = 0.70
            speaker.speak(camera.narration)
        case .stop:
            isSpeakingNow = false
            liveVoiceEnergy = 0.0
            speech.stop()
            speaker.stop()
        case .measure: selection = 1
        case .vision: selection = 0
        case .device: selection = 2
        case .gemini:
            if let url = URL(string: "https://gemini.google.com") { openURL(url) }
        case .unknown:
            liveVoiceEnergy = 0.0
            speech.status = "No supported command found. Try inspect, repeat, measure, battery, Gemini, or stop."
        }
    }
}
