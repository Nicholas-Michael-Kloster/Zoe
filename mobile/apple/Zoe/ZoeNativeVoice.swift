import AVFoundation
import Foundation

/// Zoe's First-Principles On-Device Native Voice Synthesizer (iOS / iPadOS, zero cloud APIs).
///
/// Synthesizes warm soprano Rosenberg-Klatt glottal excitation filtered through a 3-formant
/// vocal tract biquad resonator cascade at 44.1 kHz mono PCM, wrapped in an in-memory RIFF/WAVE
/// buffer played cleanly via `AVAudioPlayer`.
@MainActor
final class ZoeNativeVoice: NSObject, ObservableObject, AVAudioPlayerDelegate {
    nonisolated static let sampleRate = 44_100
    private var player: AVAudioPlayer?
    private var completion: (() -> Void)?
    private var generationId: UInt64 = 0
    private var activePlayerGeneration: UInt64 = 0
    private var activeTask: Task<Void, Never>?

    private static let loopbackSession: URLSession = {
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = 0.85
        cfg.timeoutIntervalForResource = 2.0
        cfg.waitsForConnectivity = false
        return URLSession(configuration: cfg)
    }()

    nonisolated private struct FormantFrame {
        let f1: Double
        let f2: Double
        let f3: Double
        let durSec: Double
        let pitchHz: Double
        let voiced: Bool
        let fricative: Bool
    }

    func speak(_ text: String, onDone: (() -> Void)? = nil) {
        speak(text, profile: .zoe, preferKokoroLoopback: false, onDone: onDone)
    }

    func speak(
        _ text: String,
        profile: SisterVoiceProfile,
        preferKokoroLoopback: Bool = false,
        kokoroEndpoint: String = MultiAiClient.defaultKokoroBaseUrl,
        onDone: (() -> Void)? = nil
    ) {
        let trimmed = ZoeSignalAndWakeCore.sanitizeForSpeech(text)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            onDone?()
            return
        }
        stop()
        generationId &+= 1
        let gen = generationId
        completion = onDone

        let clipped = String(trimmed.prefix(180))
        if preferKokoroLoopback,
           let urlStr = try? MultiAiClient.kokoroPerformUrl(baseUrl: kokoroEndpoint),
           let url = URL(string: urlStr) {
            let kokoroText = String(trimmed.prefix(480))
            activeTask = Task { [weak self] in
                let wav = await Self.fetchKokoroWav(
                    url: url,
                    voiceId: profile.kokoroVoiceId,
                    text: kokoroText
                )
                guard let self, !Task.isCancelled, self.generationId == gen else { return }
                if let wav {
                    self.playWavInternal(wav)
                    return
                }
                let fallback = await Task.detached(priority: .userInitiated) {
                    Self.renderWav(frames: Self.textToFrames(clipped, profile: profile), profile: profile, singing: false)
                }.value
                guard !Task.isCancelled, self.generationId == gen else { return }
                self.playWavInternal(fallback)
            }
            return
        }

        let wav = Self.renderWav(frames: Self.textToFrames(clipped, profile: profile), profile: profile, singing: false)
        playWavInternal(wav)
    }

    func singZoe(profile: SisterVoiceProfile = .zoe, onDone: (() -> Void)? = nil) {
        let pitchScale = (profile.baseF0Hz + Double(profile.pitchHzOffset) * 4.5) / 209.0
        let notes: [Double] = [261.63, 329.63, 392.00, 329.63, 440.00, 392.00, 329.63, 261.63]
            .map { $0 * pitchScale }
        let vowels: [(Double, Double, Double)] = [
            (450, 880, 2500),
            (290, 2350, 3050),
            (290, 2350, 3050),
            (730, 1180, 2550),
            (730, 1180, 2550),
            (550, 1950, 2600),
            (290, 2350, 3050),
            (320, 920, 2400),
        ]
        let fScale = profile.formantScale
        let frames = zip(notes, vowels).map { note, v in
            FormantFrame(
                f1: v.0 * fScale,
                f2: v.1 * fScale,
                f3: v.2 * fScale,
                durSec: 0.28,
                pitchHz: note,
                voiced: true,
                fricative: false
            )
        }
        stop()
        generationId &+= 1
        completion = onDone
        let wav = Self.renderWav(frames: frames, profile: profile, singing: true)
        playWavInternal(wav)
    }

    func stop() {
        generationId &+= 1
        activePlayerGeneration &+= 1
        activeTask?.cancel()
        activeTask = nil
        player?.stop()
        player = nil
        completion = nil
    }

    private static func fetchKokoroWav(url: URL, voiceId: String, text: String) async -> Data? {
        do {
            var req = URLRequest(url: url)
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try MultiAiClient.buildKokoroPerformBody(voice: voiceId, text: text, spatial3d: false)
            let (data, resp) = try await loopbackSession.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
                return nil
            }
            let parsed = try MultiAiClient.parseKokoroPerformReply(data)
            if !parsed.audioBase64.isEmpty,
               let decoded = Data(base64Encoded: parsed.audioBase64),
               decoded.count >= 44,
               decoded.starts(with: Data("RIFF".utf8)),
               decoded.subdata(in: 8..<12) == Data("WAVE".utf8) {
                return decoded
            }
            return nil
        } catch {
            return nil
        }
    }

    private func playWavInternal(_ wavData: Data) {
        activeTask = nil
        activePlayerGeneration &+= 1
        let playerGen = activePlayerGeneration
        player?.stop()
        player = nil
        do {
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
            try AVAudioSession.sharedInstance().setActive(true)
            let p = try AVAudioPlayer(data: wavData)
            p.delegate = self
            player = p
            if !p.play() {
                finishPlayback(expectedGeneration: playerGen)
            }
        } catch {
            finishPlayback(expectedGeneration: playerGen)
        }
    }

    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        let finishedPlayerId = ObjectIdentifier(player)
        Task { @MainActor in
            guard let current = self.player, ObjectIdentifier(current) == finishedPlayerId else { return }
            self.finishPlayback(expectedGeneration: self.activePlayerGeneration)
        }
    }

    private func finishPlayback(expectedGeneration: UInt64) {
        guard activePlayerGeneration == expectedGeneration else { return }
        let done = completion
        completion = nil
        player = nil
        done?()
    }

    nonisolated private static func textToFrames(_ text: String, profile: SisterVoiceProfile = .zoe) -> [FormantFrame] {
        let chars = Array(text.lowercased().prefix(140))
        let count = max(1, chars.count)
        let startF0 = max(135.0, min(310.0, profile.baseF0Hz + Double(profile.pitchHzOffset) * 4.5 + profile.pitchContourSpanHz * 0.5))
        let spanF0 = profile.pitchContourSpanHz
        let durScale = 1.0 / max(0.72, min(1.35, 1.0 + Double(profile.ratePct) * 0.012))
        let fScale = profile.formantScale
        var out: [FormantFrame] = []
        for (idx, c) in chars.enumerated() {
            let progress = count <= 1 ? 0.0 : Double(idx) / Double(count - 1)
            let pitch = startF0 - spanF0 * progress + 9.0 * sin(progress * Double.pi * 2.0)
            switch c {
            case "a":
                out.append(FormantFrame(f1: 730 * fScale, f2: 1180 * fScale, f3: 2550 * fScale, durSec: 0.085 * durScale, pitchHz: pitch, voiced: true, fricative: false))
            case "e":
                out.append(FormantFrame(f1: 530 * fScale, f2: 1880 * fScale, f3: 2580 * fScale, durSec: 0.080 * durScale, pitchHz: pitch, voiced: true, fricative: false))
            case "i", "y":
                out.append(FormantFrame(f1: 280 * fScale, f2: 2350 * fScale, f3: 3050 * fScale, durSec: 0.080 * durScale, pitchHz: pitch, voiced: true, fricative: false))
            case "o":
                out.append(FormantFrame(f1: 460 * fScale, f2: 880 * fScale, f3: 2480 * fScale, durSec: 0.085 * durScale, pitchHz: pitch, voiced: true, fricative: false))
            case "u":
                out.append(FormantFrame(f1: 320 * fScale, f2: 920 * fScale, f3: 2350 * fScale, durSec: 0.085 * durScale, pitchHz: pitch, voiced: true, fricative: false))
            case "s", "z", "f", "h":
                out.append(FormantFrame(f1: 400 * fScale, f2: 1800 * fScale, f3: 3800 * fScale, durSec: 0.042 * durScale, pitchHz: pitch, voiced: c == "z", fricative: true))
            case "m", "n", "l", "r":
                out.append(FormantFrame(f1: 310 * fScale, f2: 1300 * fScale, f3: 2400 * fScale, durSec: 0.052 * durScale, pitchHz: pitch * 0.96, voiced: true, fricative: false))
            case " ", ",", ".", "?", "!":
                out.append(FormantFrame(f1: 300 * fScale, f2: 1200 * fScale, f3: 2400 * fScale, durSec: (c == " " ? 0.045 : 0.11) * durScale, pitchHz: pitch, voiced: false, fricative: false))
            default:
                break
            }
        }
        if out.isEmpty {
            out.append(FormantFrame(f1: 460 * fScale, f2: 880 * fScale, f3: 2480 * fScale, durSec: 0.14 * durScale, pitchHz: startF0, voiced: true, fricative: false))
        }
        return out
    }

    nonisolated private static func renderWav(frames: [FormantFrame], profile: SisterVoiceProfile = .zoe, singing: Bool) -> Data {
        let sr = Double(sampleRate)
        let totalSamples = frames.reduce(0) { $0 + max(1, Int((($1.durSec) * sr).rounded())) }
        var buf = [Double](repeating: 0.0, count: totalSamples)
        var phase = 0.0
        var noiseState: UInt64 = 20260401
        var y1 = [0.0, 0.0, 0.0]
        var y2 = [0.0, 0.0, 0.0]
        var pos = 0

        let bws = profile.formantBandwidths.count == 3 ? profile.formantBandwidths : [75.0, 110.0, 160.0]
        let gains = profile.formantGains.count == 3 ? profile.formantGains : [1.0, 0.58, 0.28]
        let openQuotient = max(0.40, min(0.85, profile.openQuotient))
        let breathiness = max(0.005, min(0.06, profile.breathiness))

        for frame in frames {
            let n = max(1, Int((frame.durSec * sr).rounded()))
            let freqs = [frame.f1, frame.f2, frame.f3]
            var a1 = [0.0, 0.0, 0.0]
            var a2 = [0.0, 0.0, 0.0]
            var g0 = [0.0, 0.0, 0.0]
            for k in 0..<3 {
                let r = exp(-Double.pi * bws[k] / sr)
                let w = 2.0 * Double.pi * freqs[k] / sr
                a1[k] = 2.0 * r * cos(w)
                a2[k] = -(r * r)
                g0[k] = (1.0 - r) * gains[k]
            }

            for i in 0..<n where pos < totalSamples {
                let tFrac = Double(i) / Double(n)
                let env = min(1.0, min(tFrac / 0.14, (1.0 - tFrac) / 0.14))
                let vibrato = singing ? (1.0 + 0.014 * sin(2.0 * Double.pi * 5.3 * (Double(pos) / sr))) : 1.0
                let f0 = frame.pitchHz * vibrato
                phase += f0 / sr
                if phase >= 1.0 { phase -= 1.0 }

                var glottal = 0.0
                if frame.voiced {
                    if phase < openQuotient {
                        let p = phase / openQuotient
                        glottal = 0.5 * (1.0 - cos(Double.pi * p)) - 0.15 * sin(2.0 * Double.pi * p)
                    } else {
                        let p = (phase - openQuotient) / (1.0 - openQuotient)
                        glottal = -0.25 * (1.0 - p)
                    }
                }
                noiseState = noiseState &* 6364136223846793005 &+ 1442695040888963407
                let white = (Double(noiseState >> 33) / Double(Int32.max)) - 0.5
                var exc = glottal + (frame.fricative ? 0.35 * white : breathiness * white)
                if !frame.voiced && !frame.fricative { exc = 0.0 }

                var sample = 0.0
                for k in 0..<3 {
                    let y = g0[k] * exc + a1[k] * y1[k] + a2[k] * y2[k]
                    y2[k] = y1[k]
                    y1[k] = y
                    sample += y
                }
                buf[pos] = sample * env
                pos += 1
            }
        }

        let peak = max(1e-6, buf.reduce(0.0) { max($0, abs($1)) })
        let scale = (Double(Int16.max) * 0.72) / peak
        let dataBytes = totalSamples * 2
        var wav = Data(capacity: 44 + dataBytes)

        func appendU32(_ v: UInt32) {
            var le = v.littleEndian
            withUnsafeBytes(of: &le) { wav.append(contentsOf: $0) }
        }
        func appendU16(_ v: UInt16) {
            var le = v.littleEndian
            withUnsafeBytes(of: &le) { wav.append(contentsOf: $0) }
        }

        wav.append(contentsOf: "RIFF".utf8)
        appendU32(UInt32(36 + dataBytes))
        wav.append(contentsOf: "WAVE".utf8)
        wav.append(contentsOf: "fmt ".utf8)
        appendU32(16)
        appendU16(1)
        appendU16(1)
        appendU32(UInt32(sampleRate))
        appendU32(UInt32(sampleRate * 2))
        appendU16(2)
        appendU16(16)
        wav.append(contentsOf: "data".utf8)
        appendU32(UInt32(dataBytes))

        for v in buf {
            let clamped = max(Double(Int16.min), min(Double(Int16.max), (v * scale).rounded()))
            var sample = Int16(clamped).littleEndian
            withUnsafeBytes(of: &sample) { wav.append(contentsOf: $0) }
        }
        return wav
    }
}
