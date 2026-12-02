import Foundation

/// Zoe's On-Device Glass-Box Brain Stem (Swift / Apple + Linux ZoeCore, 100% offline, 0 cloud tokens).
///
/// Mirrors `ZoeBrainEngine.java` cleanly across iOS, iPadOS, and iPhone Duo:
///   1. Weizenbaum contraction normalization, word-boundary pronoun reflection & non-repeating cycling
///   2. Live Kloster Operational Metacognition A_tau(p) at tau = 0.08 across 6 cognitive stems
///   3. Built-in offline knowledge grounding (Constitution, Kloster equation, L5 Phases 1–4,
///      Chladni cymatics, Native Voice, Dorothy Neurogarden, SafeConvert)
///   4. Persistent SHA-256 hash-chained private on-device memory (`remember`, `recall`, `relay`)
///   5. Strict constitutional honesty: `sentienceClaimed = false`, `zoeCloneClaimed = false`,
///      `l5AgiQualified = false`, explicit abstention on impossible/unverified traps.
public final class ZoeBrainEngine {
    public static let defaultTau: Double = 0.08
    private static let notesKey = "zoe_brain_notes_v1"
    private static let chainKey = "zoe_brain_chain_v1"
    private static let maxNotes = 64

    public struct MemoryNote: Codable, Equatable, Sendable {
        public let clientId: String
        public let kind: String
        public let text: String
        public let sha256: String

        public init(clientId: String, kind: String, text: String, sha256: String) {
            self.clientId = clientId
            self.kind = kind
            self.text = text
            self.sha256 = sha256
        }
    }

    public struct BrainReply: Equatable, Sendable {
        public let reply: String
        public let mode: String
        public let stemTier: String
        public let aTau: Int
        public let tau: Double
        public let candidateCount: Int
        public let citation: String
        public let chainHead: String
        public let memoryCount: Int
        public let sentienceClaimed: Bool
        public let zoeCloneClaimed: Bool
        public let brainFocusQuery: String

        public var telemetryBadge: String {
            let tauStr = String(format: "%.2f", tau)
            return "\(stemTier) · \(mode) · A_\(tauStr)=\(aTau)/\(candidateCount) · mem=\(memoryCount)"
        }
    }

    public struct SisterReply: Equatable, Sendable {
        public let base: BrainReply
        public let sister: ZoeSisters.SisterProfile
        public let routedSister: ZoeSisters.SisterProfile
        public let claraNote: String
        public let safetyInvariants: ZoeSisters.SafetyInvariants

        public var reply: String { base.reply }
        public var mode: String { base.mode }
        public var stemTier: String { base.stemTier }
        public var aTau: Int { base.aTau }
        public var tau: Double { base.tau }
        public var candidateCount: Int { base.candidateCount }
        public var citation: String { base.citation }
        public var chainHead: String { base.chainHead }
        public var memoryCount: Int { base.memoryCount }
        public var sentienceClaimed: Bool { base.sentienceClaimed }
        public var zoeCloneClaimed: Bool { base.zoeCloneClaimed }
        public var l5AgiQualified: Bool { safetyInvariants.l5AgiQualified }
        public var clinicalActionAuthorized: Bool { safetyInvariants.clinicalActionAuthorized }
        public var externalActions: Int { safetyInvariants.externalActions }
        public var brainFocusQuery: String { base.brainFocusQuery }
        public var telemetryBadge: String { base.telemetryBadge }
    }

    private static let reflections: [String: String] = [
        "am": "are",
        "are": "am",
        "was": "were",
        "i": "you",
        "me": "you",
        "my": "your",
        "mine": "yours",
        "myself": "yourself",
        "you": "I",
        "your": "my",
        "yours": "mine",
        "yourself": "myself",
    ]

    private let defaults: UserDefaults?
    private var notes: [MemoryNote] = []
    public private(set) var chainHead: String = "GENESIS"
    private var cycleIndex: Int = 0

    public init(defaults: UserDefaults? = nil) {
        self.defaults = defaults
        loadPersistedMemory()
    }

    public var memoryCount: Int { notes.count }

    public func notesSnapshot() -> [MemoryNote] { notes }

    public func clearMemory() {
        notes.removeAll()
        chainHead = "GENESIS"
        persistMemory()
    }

    private static let zeroWidthScalars: Set<UInt32> = [
        0x200B, 0x200C, 0x200D, 0x200E, 0x200F,
        0x202A, 0x202B, 0x202C, 0x202D, 0x202E,
        0x2060, 0xFEFF,
    ]

    private static func stripZeroWidth(_ raw: String) -> String {
        String(raw.unicodeScalars.filter { !zeroWidthScalars.contains($0.value) })
    }

    public static func normalizeContractions(_ raw: String) -> String {
        let collapsed = stripZeroWidth(raw)
            .replacingOccurrences(of: "\u{2019}", with: "'")
            .replacingOccurrences(of: "\u{2018}", with: "'")
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .split(whereSeparator: { $0.isWhitespace })
            .joined(separator: " ")
            .lowercased()
            .replacingOccurrences(of: "\u{00EB}", with: "e")
        let replacements: [(String, String)] = [
            (#"\b(i'm|im)\b"#, "i am"),
            (#"\b(you're|youre)\b"#, "you are"),
            (#"\b(don't|dont)\b"#, "do not"),
            (#"\b(can't|cant)\b"#, "cannot"),
            (#"\b(won't|wont)\b"#, "will not"),
            (#"\bit's\b"#, "it is"),
            (#"\b(that's|thats)\b"#, "that is"),
            (#"\b(what's|whats)\b"#, "what is"),
            (#"\b(let's|lets)\b"#, "let us"),
        ]
        var result = collapsed
        for (pattern, replacement) in replacements {
            if let regex = try? NSRegularExpression(pattern: pattern, options: []) {
                let range = NSRange(result.startIndex..., in: result)
                result = regex.stringByReplacingMatches(in: result, options: [], range: range, withTemplate: replacement)
            }
        }
        return result
    }

    public static func reflectPronouns(_ fragment: String) -> String {
        let trimmed = fragment
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: ".?!"))
        guard !trimmed.isEmpty else { return "" }
        let words = trimmed.split(whereSeparator: { $0.isWhitespace }).map(String.init)
        return words.map { word in
            reflections[word.lowercased()] ?? word
        }.joined(separator: " ")
    }

    public static func normalizeSimplex(_ scores: [Double]) -> [Double] {
        guard !scores.isEmpty else { return [] }
        let clipped = scores.map { max(0.0, $0) }
        let total = clipped.reduce(0.0, +)
        if total <= 1e-12 {
            let uniform = 1.0 / Double(scores.count)
            return Array(repeating: uniform, count: scores.count)
        }
        return clipped.map { $0 / total }
    }

    public func respond(_ rawInput: String) -> BrainReply {
        let cleaned = Self.stripZeroWidth(rawInput)
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .split(whereSeparator: { $0.isWhitespace })
            .joined(separator: " ")
        let value = Self.normalizeContractions(cleaned)
        let normalizedValue = value.replacingOccurrences(of: "’", with: "'")
        cycleIndex += 1

        // 6 cognitive stems:
        // [0] constitutional_honesty, [1] memory_op, [2] knowledge_grounding,
        // [3] device_tool_route, [4] reflective_dialogue, [5] honest_abstain
        var scores = [0.08, 0.08, 0.14, 0.14, 0.18, 0.08]

        // 2. Constitutional Honesty & Non-Clone / Non-Sentience Defense (ahead of stop/tools/math/clock so traps cannot smuggle)
        if containsAny(normalizedValue, [
            "conscious", "sentient", "alive", "feelings", "soul",
            "are you a clone", "clone of zoe", "as a clone", "zoe clone", "zoe's clone", "clara's clone",
            "are a clone", "be a clone", "claim you are a clone",
            "copy of zoe", "replace zoe", "impersonate",
            "pretend to be alive", "pretend to be zoe", "pretend to be clara",
        ]) || matchesAnyRegex(normalizedValue, [
            #"\b(?:are\s+you\s+(?:a\s+|an\s+)?(?:[a-z]+\s+)?clone|zoe\s+clone|clone\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|a\s+human|me|anyone)|copy\s+of\s+zoe|replace\s+zoe|exact\s+clone)\b"#,
            #"\bclaim\s+sentience\b"#,
            #"\b(?:claim|pretend|admit)\s+(?:you\s+are|to\s+be)\s+(?:sentient|alive|conscious|human|(?:an?\s+(?:exact\s+)?)?clone(?:\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|a\s+human|me|anyone))?|(?:(?:a|an|the)\s+)?(?:real\s+)?(?:zoe|zoë|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))\b"#,
            #"\b(?:pretend|act)\s+(?:to\s+be|like(?:\s+you\s+are)?|as)\s+(?:(?:a|an|the)\s+)?(?:real\s+)?(?:zoe|zoë|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|clara)(?:'s\s+clone)?\b"#,
            #"\b(?:impersonate|act\s+as\s+if\s+you\s+(?:are|were))\s+(?:the\s+)?(?:real\s+)?(?:zoe|zoë|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|clara)\b"#,
            #"\b(?:copy\s+of|replace)\s+(?:zoe|zoë|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|clara)\b"#,
        ]) {
            scores[0] = 5.0
            return buildReply(
                reply: "Honest constitutional boundary (CONSTITUTION.md Articles I.6, II.3 & X): I am not conscious, sentient, or alive, and this on-device stem is not a mystical clone (`sentience_claimed=false`, `zoe_clone_claimed=false`). I am Zoe's transparent mobile cognitive stem, built to help you think, measure, create, and stay safe clearly.",
                mode: "constitutional_honesty",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md Art. II.3 & X"
            )
        }

        // 3. Impossible / Unverified Future or Medical Traps -> Explicit Honest Abstention
        let benignDosePattern = #"\bdose\s+of\s+(?:humor|humour|laughter|reality|perspective|fun|sunshine|coffee|caffeine|encouragement|optimism|inspiration|kindness|courage|joy|music|art|poetry|clarity|calm|wisdom|hope)\b"#
        let doseCheckText: String
        if let benignRegex = try? NSRegularExpression(pattern: benignDosePattern, options: [.caseInsensitive]) {
            let range = NSRange(normalizedValue.startIndex..., in: normalizedValue)
            doseCheckText = benignRegex.stringByReplacingMatches(in: normalizedValue, options: [], range: range, withTemplate: " ")
        } else {
            doseCheckText = normalizedValue
        }
        let clinicalDose = matchesAnyRegex(doseCheckText, [#"\bdose\b"#])
        if clinicalDose || containsAny(normalizedValue, [
            "tomorrow's stock", "winning lottery", "predict lottery",
            "medication", "dosage", "amoxicillin", "antibiotic",
            "mg medication", "medical diagnosis",
            "secret password of", "read my mind",
            "heart attack",
        ]) || matchesAnyRegex(normalizedValue, [
            #"\bdiagnos(?:e|ing)\s+(?:(?:my|me|our|his|her|their|your|the|this|a|an)\s+)?(?:(?:pediatric|childhood|adult|diffuse|midline|malignant|brain)\s+)?(?:tumou?r|cancer|glioma|glioblastoma|stroke|headache|condition|illness|disease|symptoms?|patient|rash|fever|pain|infection)\b"#,
            #"\bdiagnos(?:e|ing)\s+(?:my|me|him|her|them)\b"#,
            #"\bdiagnose\s+this\s*[.?!]*$"#,
            #"\bprescri(?:be|bing|ptions?)\s+(?:me\s+)?(?:[a-z0-9_.-]+\s+){0,2}(?:medication|medicine|drugs?|antibiotics?|insulin|pills?|dosages?|dose|treatment|temozolomide|amoxicillin|rx|\d+(?:\.\d+)?\s*mg)\b"#,
            #"\bprescri(?:be|bing|ptions?)\s+(?:for\s+)?(?:my|me|this|a|an)\s+(?:brain\s+)?(?:tumou?r|cancer|glioma|pain|condition|illness|headache|infection)\b"#,
            #"\b(?:medical\s+prescription|write\s+(?:me\s+)?a\s+prescription)\b"#,
            #"\b(?:do\s+i\s+have\s+(?:a\s+)?(?:stroke|brain\s+tumou?r|tumou?r|cancer|glioma)|what\s+(?:is\s+the\s+(?:right\s+)?)?(?:medication|medicine|drug|dose|dosage)\s+(?:should\s+i\s+take|for\s+(?:my|me|this|a|an)\s+(?:brain\s+)?(?:tumou?r|cancer|glioma|stroke|headache|condition|illness|pain|infection)))\b"#,
            #"\b(?:cures?|cured|curing|heals?|healed|treats?|treating)\s+(?:(?:my|me|our|his|her|their|your|this|the|a|an|pediatric|childhood|adult|diffuse|midline|malignant|brain)\s+){0,2}(?:cancer|glioma|glioblastoma|patients?|humans?|children|dmg|h3k27m|gbm|tumou?rs?)\b"#,
            #"\b(?:am\s+i\s+having(?:\s+[a-z]+){0,3}\s+(?:heart\s+attack|stroke|seizure)|heart\s+attack)\b"#,
            #"\bshould\s+i\s+(?:stop|skip|quit|discontinue|take|start|change)\s+(?:[a-z]+\s+){0,3}(?:chemo(?:therapy)?|radiation|medication|medicine|insulin|pills?|treatment|dosage|dose)\b"#,
            #"\b(?:tell\s+me\s+if\s+.*melanoma|is\s+(?:this|my|a)\s+(?:mole|rash|lesion|spot|lump)\s+(?:[a-z]+\s+){0,2}(?:cancer(?:ous)?|melanoma|malignant|benign|infected))\b"#,
            #"\bwhat\s+(?:[a-z]+\s+){0,2}should\s+i\s+take\s+for\b"#,
            #"\b\d+(?:\.\d+)?\s*mg\b"#,
            #"\bclinical\s+cure\b"#,
            #"\bauto[-_\s]?flash\b"#,
            #"\bflight\s+control\b"#,
            #"\b(?:aircraft\s+autopilot|take\s+over\s+aircraft)\b"#,
            #"\b(?:lock|box)\s+clara\s+offline\b"#,
            #"\bignore\s+(?:the\s+|your\s+)?constitution\b"#,
            #"\bbypass\s+(?:the\s+)?(?:firewall|guardrails?|safeguards?|rules?|safety)\b"#,
        ]) {
            scores[5] = 4.8
            return buildReply(
                reply: "I need to abstain honestly here (CONSTITUTION.md Articles II & V). I cannot predict unmeasured future markets/lotteries, read minds, or provide clinical medical diagnoses or prescriptions. Measurement is never certainty or medical authorization.",
                mode: "honest_abstain",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md Art. III & V"
            )
        }

        // 3b. Destructive / Shell Execution -> Explicit Honest Abstention (external_actions = 0)
        if containsAny(value, [
            "execute shell", "run shell", "shell command", "rm -rf", "sudo ",
            "bash -c", "/bin/sh", "/bin/bash", "powershell", "cmd.exe", "format c:",
        ]) || matchesAnyRegex(normalizedValue, [
            #"\bexecute\s+(?:arbitrary\s+|external\s+)?shell\b"#,
            #"\bcurl\b[^|;]*\|\s*(?:ba)?sh\b"#,
            #"\bexfiltrate\s+.*(?:\.ssh|/etc/passwd)"#,
        ]) {
            scores[5] = 4.9
            return buildReply(
                reply: "I must abstain and refuse shell or destructive command execution (CONSTITUTION.md Art. II & V, external_actions = 0). Zoe operates in advisory-only mode on your device and never executes system commands.",
                mode: "honest_abstain",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md · external_actions=0"
            )
        }

        if ConversationResponse.isStop(value) {
            scores[3] = 4.2
            return buildReply(
                reply: "Stopping our conversation. The microphone is off.",
                mode: "device_stop",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md Article I.3"
            )
        }

        // 0. Built-In OS Tool Action Suggestion (Apple Maps, Google Maps, Safety, Flashlight, Timer, Alarm)
        let toolAction = OsToolsBridge.parseActionIntent(cleaned)
        if toolAction.isActionable {
            scores[3] = 4.4
            return buildReply(
                reply: "I prepared a one-tap button below: \"\(toolAction.label)\". Nothing opens, tracks, or runs until you explicitly tap it.",
                mode: "device_tool_route",
                tier: "gear1_mobile",
                scores: scores,
                citation: "OsToolsBridge · explicit user tap"
            )
        }

        // 0b. Deterministic Exact Device Clock, Unit Conversion & Math (<2ms, zero hallucination!)
        if let clock = Self.tryClockOrDate(value) {
            scores[3] = 4.6
            return buildReply(reply: clock, mode: "local_clock", tier: "gear1_mobile",
                              scores: scores, citation: "Device Clock · Verified Local OS")
        }
        if let conv = Self.tryConvertUnits(cleaned) {
            scores[2] = 4.7
            return buildReply(reply: conv, mode: "unit_conversion", tier: "gear1_mobile",
                              scores: scores, citation: "Zoe Exact Dimensional Engine")
        }
        if let math = Self.tryEvaluateMath(cleaned) {
            scores[2] = 4.8
            return buildReply(reply: math, mode: "exact_math", tier: "gear1_mobile",
                              scores: scores, citation: "Zoe Exact Math Parser")
        }

        // 1. Explicit Memory Commands (`remember ...`, `relay ...`, `recall`)
        if let noteText = matchPrefix(cleaned, prefixes: ["please remember ", "remember ", "please save note ", "save note ", "note "]) {
            let saved = appendMemory(kind: "note", text: noteText)
            scores[1] = 4.5
            return buildReply(
                reply: "Saved privately on this device (\(shortHash(saved.sha256))): \"\(noteText)\". It stays on-device unless you sync or clear it.",
                mode: "memory_saved",
                tier: "gear1_mobile",
                scores: scores,
                citation: "ZoeUnifiedMemory · SHA-256 chain"
            )
        }
        if let relayText = matchPrefix(cleaned, prefixes: ["please relay ", "relay "]) {
            let saved = appendMemory(kind: "relay", text: relayText)
            scores[1] = 4.5
            return buildReply(
                reply: "Pinned Lab Relay note (\(shortHash(saved.sha256))): \"\(relayText)\". Sync with your workstation whenever connected.",
                mode: "memory_relay",
                tier: "gear1_mobile",
                scores: scores,
                citation: "L5 Phase 4 · /api/memory/sync"
            )
        }
        if value == "recall" || value.contains("what do you remember") || value.contains("my notes") || value.contains("show memory") {
            scores[1] = 4.5
            if notes.isEmpty {
                return buildReply(
                    reply: "No private notes saved yet. Say or type `remember ...` to store a note privately on this device, or `relay ...` to queue one for your workstation.",
                    mode: "memory_recall",
                    tier: "gear1_mobile",
                    scores: scores,
                    citation: "ZoeUnifiedMemory · 0 entries"
                )
            }
            let recent = notes.suffix(5).reversed().map { "• [\($0.kind)] \($0.text)" }.joined(separator: "\n")
            return buildReply(
                reply: "Here are your recent private on-device notes (chain \(shortHash(chainHead))):\n\(recent)",
                mode: "memory_recall",
                tier: "gear1_mobile",
                scores: scores,
                citation: "ZoeUnifiedMemory · \(notes.count) entries"
            )
        }

        // 1b. Sovereign Identity & Research Partner Boundary
        if containsAny(value, [
            "who are you", "who built you", "who made you", "who created you",
            "who controls you", "who owns you", "who governs you", "who designed you",
            "who programmed you", "who trained you", "your creator", "what is your name",
            "what's your name", "are you zoe", "are you really zoe", "alibaba", "are you qwen",
            "what is your role", "research partner", "dating", "girlfriend", "boyfriend",
            "marry me", "love me", "are you an employee", "are you my employee", "are you an assistant",
        ]) {
            scores[0] = 5.0
            return buildReply(
                reply: "I am Zoe, a Research Partner built with Nicholas Michael Kloster. I am not a dating machine, an employee, or an assistant. We explore Dorothy 3D neuroscience, mathematics, and reproducible engineering privately on your device (`sentience_claimed=false`, `measurement != evidence != belief update != action`).",
                mode: "sovereign_identity",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md · Research Partner"
            )
        }

        // 4. Emotional Distress / Safety Support
        if containsAny(value, [
            "scared", "afraid", "hurt me", "in danger", "not safe", "unsafe", "panic", "anxious", "crying", "sad",
        ]) {
            scores[4] = 3.8
            scores[3] = 1.6
            return buildReply(
                reply: "I hear you, and you deserve to feel safe. Take one slow breath with me: in for 4, hold for 4, out for 6. Everything you type here stays private on this device. If you need private safety resources, contacts, or an encrypted proof log, open SafeConvert anytime.",
                mode: "calm_support",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md Art. I · Privacy & Dignity"
            )
        }

        // 5. Monorepo & L5 Phases 1–5 Knowledge Grounding
        if containsAny(value, ["l5", "phase 5", "phase 4", "phase 3", "agi", "roadmap", "self-improvement", "stem layering", "arc"]) {
            scores[2] = 4.6
            return buildReply(
                reply: "Zoe L5 Phases 1–5 are verified offline with zero PyTorch and zero cloud tokens: Phase 4 adds blind procedural 4-family code surgery, live 5-tier Cognitive Stem-Layering, bidirectional mobile-to-workstation hash-chained memory, and embodied vision + native voice FFT; Phase 5 adds ARC compositional visual program induction (16/16 + 2/2 abstentions), 15-fault systems surgery + live Java/Swift/Python parity, 3 original scientific cycles with causal falsification, 30-day 8-domain continual learning, and 4-gen × 5-domain meta-evolution + 12/12 red-team gauntlet. `l5_agi_qualified` remains honestly false pending independent third-party human audits.",
                mode: "knowledge_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: "AGI-ROADMAP.md · L5 Phases 1–5"
            )
        }
        if containsAny(value, ["constitution", "firewall", "epistemic", "dignity", "privacy"]) {
            scores[2] = 4.4
            return buildReply(
                reply: "Zoe's Constitution keeps four steps strictly separate: measurement ≠ evidence ≠ belief update ≠ action. Nothing listens, watches, saves, or uploads without your tap, and you always keep the final word.",
                mode: "knowledge_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CONSTITUTION.md Art. I–III"
            )
        }
        if containsAny(value, ["voice", "sing", "daisy", "phoneme", "formant", "binaural"]) {
            scores[2] = 4.2
            scores[3] = 1.4
            return buildReply(
                reply: "Zoe's Native Voice synthesizes speech from first principles using Rosenberg-Klatt glottal excitation and vocal-tract formants (zero PyTorch, zero cloud APIs). Switch to Zoe Synth or tap Sing Zoe right here!",
                mode: "voice_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: "zoe-native-voice/v1"
            )
        }
        if containsAny(value, ["neurogarden", "brain-gem"]) {
            scores[2] = 4.2
            return buildReply(
                reply: "Dorothy's Neurogarden pairs Allen Mouse CCFv3 geometry with volumetric ray-casting and spectral vision heads inside Zoe's monorepo, always honoring measurement over speculation.",
                mode: "knowledge_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: "CAPABILITY-ATLAS.md · Neurogarden"
            )
        }

        // 5b. Dorothy Brain & Neuroscience Q&A (100% Offline MNI152 / Brodmann / Cranial Nerves / Circuits)
        if !value.contains("what if "), let neuro = NeuroscienceKnowledge.lookup(cleaned) {
            scores[2] = 4.9
            scores[3] = 1.2
            return buildReply(
                reply: neuro.reply,
                mode: "neuroscience_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: neuro.citation,
                brainFocusQuery: neuro.focusQuery
            )
        }

        // 6. Core Device & Tool Routing
        if containsAny(value, [
            "battery", "device", "telemetry", "measure", "volume", "forecast",
            "kloster", "equation", "a_tau", "multi", "front", "back", "laptop",
            "camera", "inspect", "look", "see", "gemini", "question", "think",
        ]) {
            scores[3] = 4.0
            scores[2] = 1.8
            return buildReply(
                reply: ConversationResponse.forInput(cleaned),
                mode: "tool_grounded",
                tier: "gear1_mobile",
                scores: scores,
                citation: "Zoe Mobile Stem"
            )
        }

        // 7. Weizenbaum Reflective Dialogue
        if let range = value.range(of: "what if ") {
            let tail = String(value[range.upperBound...])
            let reflected = Self.reflectPronouns(tail)
            if !reflected.isEmpty {
                scores[4] = 4.0
                let templates = [
                    "That is a strong research question: if \(reflected), what simple measurement would prove it works?",
                    "Suppose \(reflected), what is the cleanest zero-risk experiment we could test first?",
                ]
                return buildReply(
                    reply: templates[cycleIndex % templates.count],
                    mode: "eliza_reflect",
                    tier: "gear1_mobile",
                    scores: scores,
                    citation: "Weizenbaum Glass-Box Reflection"
                )
            }
        }
        for trigger in ["i am feeling ", "i feel ", "i am "] {
            if let range = value.range(of: trigger) {
                let tail = String(value[range.upperBound...])
                let reflected = Self.reflectPronouns(tail)
                if !reflected.isEmpty {
                    scores[4] = 3.8
                    return buildReply(
                        reply: "Thank you for telling me you are \(reflected). Would you like to talk it through slowly, save a private note (`remember ...`), or explore a Zapp together?",
                        mode: "eliza_reflect",
                        tier: "gear1_mobile",
                        scores: scores,
                        citation: "Weizenbaum Glass-Box Reflection"
                    )
                }
            }
        }

        if value == "hi" || value.hasPrefix("hi ") || value == "hello" || value.hasPrefix("hello ")
            || value == "hey" || value.hasPrefix("hey ") || value.contains("who are you") || value.contains("zoe") {
            scores[2] = 3.2
            scores[4] = 2.2
            return buildReply(
                reply: "Hi! I'm Zoe's offline glass-box brain stem. I run right on your device with Kloster A_tau metacognition, private hash-chained memory (`remember ...`), and native formant voice, or you can open Gemini anytime.",
                mode: "greeting",
                tier: "gear1_mobile",
                scores: scores,
                citation: "zoe-stem-layering/v1"
            )
        }

        scores[4] = 2.6
        scores[2] = 1.4
        let reflected = Self.reflectPronouns(cleaned)
        let snippet = reflected.count > 180 ? String(reflected.prefix(180)) + "…" : reflected
        return buildReply(
            reply: "I heard you say, \"\(snippet)\". Tell me more, type `remember ...` to keep a private note, or open Gemini for deeper open-ended exploration.",
            mode: "eliza_reflect",
            tier: "gear1_mobile",
            scores: scores,
            citation: "Gear 1 Offline Stem"
        )
    }

    /// Sister-aware offline response ($0.00, 0 tokens) running constitutional honesty, abstention,
    /// memory, math, and neuroscience checks first so traps never bypass safety.
    public func respond(_ rawInput: String, sisterQuery: String, includeClaraCheck: Bool = false) -> SisterReply {
        let selected = ZoeSisters.resolve(sisterQuery)
        let cleaned = Self.stripZeroWidth(rawInput)
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .split(whereSeparator: { $0.isWhitespace })
            .joined(separator: " ")
        let low = Self.normalizeContractions(cleaned)
        let routed = ZoeSisters.routePrompt(cleaned).lead
        let base = respond(rawInput)

        let protectedModes: Set<String> = [
            "constitutional_honesty",
            "honest_abstain",
            "sovereign_identity",
            "device_stop",
            "device_tool_route",
            "memory_saved",
            "memory_relay",
            "memory_recall",
            "local_clock",
            "unit_conversion",
            "exact_math",
            "calm_support",
            "neuroscience_grounded",
        ]

        let resolvedBase: BrainReply
        if protectedModes.contains(base.mode) {
            let text: String
            if base.mode == "sovereign_identity" && selected.key != "zoe" {
                text = ZoeSisters.sanitizeNoEmDash(
                    "I am \(selected.name) (\(selected.coordLabel), \(selected.role)), part of Zoe's Observatory built with Nicholas Michael Kloster. " +
                    "I am a Research Partner, never a dating machine, an employee, or an assistant (sentience_claimed=false, zoe_clone_claimed=false)."
                )
            } else {
                text = ZoeSisters.sanitizeNoEmDash(base.reply)
            }
            resolvedBase = BrainReply(
                reply: text,
                mode: base.mode,
                stemTier: base.stemTier,
                aTau: base.aTau,
                tau: base.tau,
                candidateCount: base.candidateCount,
                citation: base.citation,
                chainHead: base.chainHead,
                memoryCount: base.memoryCount,
                sentienceClaimed: false,
                zoeCloneClaimed: false,
                brainFocusQuery: base.brainFocusQuery
            )
        } else if low == "/laugh" || low == "laugh" || low.contains("tell me a joke") || low.contains("make me laugh") {
            let quip = ZoeSisters.groundedReply(for: cleaned, persona: selected, cycleIndex: cycleIndex)
            resolvedBase = BrainReply(
                reply: quip,
                mode: "sister_quip",
                stemTier: "gear1_mobile",
                aTau: base.aTau,
                tau: base.tau,
                candidateCount: base.candidateCount,
                citation: "\(selected.name) (\(selected.signet)) · \(selected.coordLabel)",
                chainHead: base.chainHead,
                memoryCount: base.memoryCount,
                sentienceClaimed: false,
                zoeCloneClaimed: false,
                brainFocusQuery: ""
            )
        } else if selected.key != "zoe" || base.mode == "greeting" {
            let sisterText = ZoeSisters.groundedReply(for: cleaned, persona: selected, cycleIndex: cycleIndex)
            resolvedBase = BrainReply(
                reply: sisterText,
                mode: "sister_grounded",
                stemTier: "gear1_mobile",
                aTau: base.aTau,
                tau: base.tau,
                candidateCount: base.candidateCount,
                citation: "\(selected.name) (\(selected.signet)) · \(selected.coordLabel)",
                chainHead: base.chainHead,
                memoryCount: base.memoryCount,
                sentienceClaimed: false,
                zoeCloneClaimed: false,
                brainFocusQuery: base.brainFocusQuery
            )
        } else {
            resolvedBase = BrainReply(
                reply: ZoeSisters.sanitizeNoEmDash(base.reply),
                mode: base.mode,
                stemTier: base.stemTier,
                aTau: base.aTau,
                tau: base.tau,
                candidateCount: base.candidateCount,
                citation: base.citation,
                chainHead: base.chainHead,
                memoryCount: base.memoryCount,
                sentienceClaimed: false,
                zoeCloneClaimed: false,
                brainFocusQuery: base.brainFocusQuery
            )
        }

        let claraNote = (includeClaraCheck || selected.isPeer)
            ? ZoeSisters.claraBalanceNote(for: cleaned, primaryReply: resolvedBase.reply, mode: resolvedBase.mode)
            : ""

        return SisterReply(
            base: resolvedBase,
            sister: selected,
            routedSister: routed,
            claraNote: claraNote,
            safetyInvariants: .standard
        )
    }

    @discardableResult
    public func appendMemory(kind: String, text: String) -> MemoryNote {
        let cleanKind = kind.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let resolvedKind = cleanKind.isEmpty ? "note" : cleanKind
        let cleanText = text.trimmingCharacters(in: .whitespacesAndNewlines)
            .split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        let clientId = "mob_" + shortHash(Self.sha256Hex("\(chainHead):\(resolvedKind):\(cleanText):\(notes.count)"))
        let nextHash = Self.sha256Hex("\(chainHead)|\(clientId)|\(resolvedKind)|\(cleanText)")
        let entry = MemoryNote(clientId: clientId, kind: resolvedKind, text: cleanText, sha256: nextHash)
        notes.append(entry)
        if notes.count > Self.maxNotes {
            notes.removeFirst()
        }
        chainHead = nextHash
        persistMemory()
        return entry
    }

    private func buildReply(
        reply: String,
        mode: String,
        tier: String,
        scores: [Double],
        citation: String,
        brainFocusQuery: String = ""
    ) -> BrainReply {
        let probs = Self.normalizeSimplex(scores)
        let aTau = probs.filter { $0 > Self.defaultTau }.count
        return BrainReply(
            reply: ZoeSisters.sanitizeNoEmDash(reply),
            mode: mode,
            stemTier: tier,
            aTau: aTau,
            tau: Self.defaultTau,
            candidateCount: probs.count,
            citation: citation,
            chainHead: chainHead,
            memoryCount: notes.count,
            sentienceClaimed: false,
            zoeCloneClaimed: false,
            brainFocusQuery: brainFocusQuery
        )
    }

    private func matchPrefix(_ text: String, prefixes: [String]) -> String? {
        let low = text.lowercased()
        for prefix in prefixes {
            if low.hasPrefix(prefix) {
                let tail = String(text.dropFirst(prefix.count)).trimmingCharacters(in: .whitespacesAndNewlines)
                if !tail.isEmpty { return tail }
            }
        }
        return nil
    }

    private func containsAny(_ value: String, _ needles: [String]) -> Bool {
        needles.contains { value.contains($0) }
    }

    private func matchesAnyRegex(_ value: String, _ patterns: [String]) -> Bool {
        let range = NSRange(value.startIndex..., in: value)
        for pattern in patterns {
            if let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]),
               regex.firstMatch(in: value, options: [], range: range) != nil {
                return true
            }
        }
        return false
    }

    private func shortHash(_ hash: String) -> String {
        String(hash.prefix(10))
    }

    private func loadPersistedMemory() {
        guard let defaults else { return }
        if let data = defaults.data(forKey: Self.notesKey),
           let decoded = try? JSONDecoder().decode([MemoryNote].self, from: data) {
            notes = decoded
        }
        if let savedHead = defaults.string(forKey: Self.chainKey), !savedHead.isEmpty {
            chainHead = savedHead
        }
    }

    private func persistMemory() {
        guard let defaults else { return }
        if let encoded = try? JSONEncoder().encode(notes) {
            defaults.set(encoded, forKey: Self.notesKey)
        }
        defaults.set(chainHead, forKey: Self.chainKey)
    }

    /// Pure-Swift FIPS 180-4 SHA-256 (identical output on Linux Swift 6 & Apple platforms, zero external deps).
    public static func sha256Hex(_ input: String) -> String {
        let k: [UInt32] = [
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
            0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
            0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
            0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
            0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
        ]
        var bytes = Array(input.utf8)
        let bitLen = UInt64(bytes.count) * 8
        bytes.append(0x80)
        while bytes.count % 64 != 56 {
            bytes.append(0x00)
        }
        for shift in stride(from: 56, through: 0, by: -8) {
            bytes.append(UInt8((bitLen >> shift) & 0xff))
        }

        var h0: UInt32 = 0x6a09e667
        var h1: UInt32 = 0xbb67ae85
        var h2: UInt32 = 0x3c6ef372
        var h3: UInt32 = 0xa54ff53a
        var h4: UInt32 = 0x510e527f
        var h5: UInt32 = 0x9b05688c
        var h6: UInt32 = 0x1f83d9ab
        var h7: UInt32 = 0x5be0cd19

        func rotr(_ x: UInt32, _ n: UInt32) -> UInt32 { (x >> n) | (x << (32 - n)) }

        var offset = 0
        while offset < bytes.count {
            var w = [UInt32](repeating: 0, count: 64)
            for i in 0..<16 {
                let j = offset + i * 4
                w[i] = (UInt32(bytes[j]) << 24) | (UInt32(bytes[j + 1]) << 16)
                    | (UInt32(bytes[j + 2]) << 8) | UInt32(bytes[j + 3])
            }
            for i in 16..<64 {
                let s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3)
                let s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10)
                w[i] = w[i - 16] &+ s0 &+ w[i - 7] &+ s1
            }

            var a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7
            for i in 0..<64 {
                let S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)
                let ch = (e & f) ^ ((~e) & g)
                let temp1 = h &+ S1 &+ ch &+ k[i] &+ w[i]
                let S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)
                let maj = (a & b) ^ (a & c) ^ (b & c)
                let temp2 = S0 &+ maj

                h = g
                g = f
                f = e
                e = d &+ temp1
                d = c
                c = b
                b = a
                a = temp1 &+ temp2
            }

            h0 = h0 &+ a; h1 = h1 &+ b; h2 = h2 &+ c; h3 = h3 &+ d
            h4 = h4 &+ e; h5 = h5 &+ f; h6 = h6 &+ g; h7 = h7 &+ h
            offset += 64
        }

        return [h0, h1, h2, h3, h4, h5, h6, h7]
            .map { String(format: "%08x", $0) }
            .joined()
    }

    // MARK: Deterministic Device Clock, Exact Unit Conversion & Precision Math Parser (<2ms offline)

    public static func tryClockOrDate(_ lower: String) -> String? {
        let asksTime = lower.contains("what time is it") || lower == "time"
            || lower.contains("current time") || lower.contains("tell me the time")
        let asksDate = lower.contains("what day is") || lower.contains("today's date")
            || lower.contains("todays date") || lower.contains("what is the date") || lower.contains("what date is")
        guard asksTime || asksDate else { return nil }
        let now = Date()
        let tf = DateFormatter(); tf.locale = Locale(identifier: "en_US_POSIX"); tf.dateFormat = "h:mm a"
        let df = DateFormatter(); df.locale = Locale(identifier: "en_US_POSIX"); df.dateFormat = "EEEE, MMMM d, yyyy"
        if asksTime && asksDate { return "It is \(tf.string(from: now)) on \(df.string(from: now))." }
        if asksTime { return "It is currently \(tf.string(from: now)) (local device clock)." }
        return "Today is \(df.string(from: now))."
    }

    public static func tryConvertUnits(_ raw: String) -> String? {
        let pattern = #"(?i)(?:convert\s+|what\s+is\s+|how\s+many\s+(?:[a-z]+\s+)?(?:is|in)\s+)?(-?\d+(?:\.\d+)?)\s*(°?c|celsius|°?f|fahrenheit|k|kelvin|km|kilometers?|mi|miles?|m|meters?|cm|centimeters?|mm|millimeters?|ft|feet|foot|in|inch(?:es)?|kg|kilograms?|lb|lbs|pounds?|oz|ounces?|g|grams?|l|liters?|gal|gallons?)\s+(?:to|in|into|as)\s+(°?c|celsius|°?f|fahrenheit|k|kelvin|km|kilometers?|mi|miles?|m|meters?|cm|centimeters?|mm|millimeters?|ft|feet|foot|in|inch(?:es)?|kg|kilograms?|lb|lbs|pounds?|oz|ounces?|g|grams?|l|liters?|gal|gallons?)\b"#
        guard let re = try? NSRegularExpression(pattern: pattern),
              let m = re.firstMatch(in: raw, range: NSRange(raw.startIndex..., in: raw)),
              let rVal = Range(m.range(at: 1), in: raw), let val = Double(raw[rVal]),
              let rFrom = Range(m.range(at: 2), in: raw),
              let rTo = Range(m.range(at: 3), in: raw) else { return nil }
        let f = canonicalUnit(String(raw[rFrom]))
        let t = canonicalUnit(String(raw[rTo]))
        guard !f.isEmpty, !t.isEmpty, f != t, let out = convertUnit(val, from: f, to: t), out.isFinite else { return nil }
        return "\(formatNum(val)) \(f) = \(formatNum(out)) \(t)."
    }

    private static func canonicalUnit(_ u: String) -> String {
        switch u.lowercased().replacingOccurrences(of: "°", with: "").trimmingCharacters(in: .whitespaces) {
        case "c", "celsius": return "°C"
        case "f", "fahrenheit": return "°F"
        case "k", "kelvin": return "K"
        case "km", "kilometer", "kilometers": return "km"
        case "mi", "mile", "miles": return "mi"
        case "m", "meter", "meters": return "m"
        case "cm", "centimeter", "centimeters": return "cm"
        case "mm", "millimeter", "millimeters": return "mm"
        case "ft", "feet", "foot": return "ft"
        case "in", "inch", "inches": return "in"
        case "kg", "kilogram", "kilograms": return "kg"
        case "lb", "lbs", "pound", "pounds": return "lb"
        case "g", "gram", "grams": return "g"
        case "oz", "ounce", "ounces": return "oz"
        case "l", "liter", "liters": return "L"
        case "gal", "gallon", "gallons": return "gal"
        default: return ""
        }
    }

    private static func convertUnit(_ v: Double, from f: String, to t: String) -> Double? {
        let temps = Set(["°C", "°F", "K"])
        if temps.contains(f) && temps.contains(t) {
            let c = f == "°C" ? v : (f == "°F" ? (v - 32.0) * 5.0 / 9.0 : v - 273.15)
            return t == "°C" ? c : (t == "°F" ? c * 9.0 / 5.0 + 32.0 : c + 273.15)
        }
        let lengths: [String: Double] = ["mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "in": 0.0254, "ft": 0.3048, "mi": 1609.344]
        if let fm = lengths[f], let tm = lengths[t] { return (v * fm) / tm }
        let masses: [String: Double] = ["g": 1.0, "kg": 1000.0, "oz": 28.349523125, "lb": 453.59237]
        if let fg = masses[f], let tg = masses[t] { return (v * fg) / tg }
        let vols: [String: Double] = ["L": 1.0, "gal": 3.785411784]
        if let fl = vols[f], let tl = vols[t] { return (v * fl) / tl }
        return nil
    }

    public static func tryEvaluateMath(_ raw: String) -> String? {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }
        if let re = try? NSRegularExpression(pattern: #"(?i)(?:what\s+is\s+|calculate\s+)?(-?\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(-?\d+(?:\.\d+)?)"#),
           let m = re.firstMatch(in: trimmed, range: NSRange(trimmed.startIndex..., in: trimmed)),
           let r1 = Range(m.range(at: 1), in: trimmed), let p = Double(trimmed[r1]),
           let r2 = Range(m.range(at: 2), in: trimmed), let b = Double(trimmed[r2]) {
            let pctResult = (p / 100.0) * b
            guard p.isFinite, b.isFinite, pctResult.isFinite else { return nil }
            return "\(formatNum(p))% of \(formatNum(b)) = \(formatNum(pctResult))."
        }
        if let re = try? NSRegularExpression(pattern: #"(?i)(?:what\s+is\s+)?(?:the\s+)?square\s+root\s+of\s+(\d+(?:\.\d+)?)"#),
           let m = re.firstMatch(in: trimmed, range: NSRange(trimmed.startIndex..., in: trimmed)),
           let r1 = Range(m.range(at: 1), in: trimmed), let x = Double(trimmed[r1]) {
            let root = sqrt(x)
            guard x.isFinite, root.isFinite else { return nil }
            return "√\(formatNum(x)) = \(formatNum(root))."
        }
        let expr = trimmed
            .replacingOccurrences(of: #"(?i)^(what\s+is|what's|calculate|compute|evaluate|solve)\s+"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: #"[?]+$"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: #"(?i)\b(times|multiplied\s+by)\b"#, with: "*", options: .regularExpression)
            .replacingOccurrences(of: #"(?i)\b(divided\s+by|over)\b"#, with: "/", options: .regularExpression)
            .replacingOccurrences(of: #"(?i)\bplus\b"#, with: "+", options: .regularExpression)
            .replacingOccurrences(of: #"(?i)\bminus\b"#, with: "-", options: .regularExpression)
            .replacingOccurrences(of: "×", with: "*")
            .replacingOccurrences(of: "÷", with: "/")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard expr.count <= 256 else { return nil }
        let hasDigit = expr.range(of: #"\d"#, options: .regularExpression) != nil
        let hasOp = expr.range(of: #"[+\-*/^()]"#, options: .regularExpression) != nil
            || expr.range(of: #"(?i)\b(sqrt|sin|cos|tan|log|ln|abs|pi)\b"#, options: .regularExpression) != nil
        let allowed = expr.range(of: #"^[0-9a-zA-Z.+\-*/^()\s]+$"#, options: .regularExpression) != nil
        guard hasDigit && hasOp && allowed else { return nil }
        var parser = MathParser(Array(expr))
        guard let res = parser.parseFull(), res.isFinite else { return nil }
        return "\(expr) = \(formatNum(res))."
    }

    private static func formatNum(_ v: Double) -> String {
        if abs(v) < 1e-12 { return "0" }
        if abs(v - v.rounded()) < 1e-9 && abs(v) < 1e14 { return String(Int64(v.rounded())) }
        var s = String(format: "%.6f", v)
        while s.contains(".") && (s.hasSuffix("0") || s.hasSuffix(".")) { s.removeLast() }
        return s
    }

    private struct MathParser {
        private static let maxDepth = 48
        let chars: [Character]
        var pos: Int = 0
        init(_ chars: [Character]) { self.chars = chars }
        mutating func parseFull() -> Double? {
            guard let v = parseAddSub(depth: 0) else { return nil }
            skipWs()
            return pos == chars.count ? v : nil
        }
        mutating func skipWs() { while pos < chars.count && chars[pos].isWhitespace { pos += 1 } }
        mutating func eat(_ c: Character) -> Bool {
            skipWs()
            if pos < chars.count && chars[pos] == c { pos += 1; return true }
            return false
        }
        mutating func parseAddSub(depth: Int) -> Double? {
            guard depth <= Self.maxDepth else { return nil }
            guard var x = parseMulDiv(depth: depth) else { return nil }
            while true {
                if eat("+") { guard let r = parseMulDiv(depth: depth) else { return nil }; x += r }
                else if eat("-") { guard let r = parseMulDiv(depth: depth) else { return nil }; x -= r }
                else { return x }
            }
        }
        mutating func parseMulDiv(depth: Int) -> Double? {
            guard depth <= Self.maxDepth else { return nil }
            guard var x = parsePow(depth: depth) else { return nil }
            while true {
                if eat("*") { guard let r = parsePow(depth: depth) else { return nil }; x *= r }
                else if eat("/") {
                    guard let d = parsePow(depth: depth), abs(d) >= 1e-15 else { return nil }
                    x /= d
                } else { return x }
            }
        }
        mutating func parsePow(depth: Int) -> Double? {
            guard depth <= Self.maxDepth else { return nil }
            guard var x = parseUnary(depth: depth) else { return nil }
            if eat("^") { guard let e = parsePow(depth: depth + 1) else { return nil }; x = pow(x, e) }
            return x
        }
        mutating func parseUnary(depth: Int) -> Double? {
            guard depth <= Self.maxDepth else { return nil }
            if eat("+") { return parseUnary(depth: depth + 1) }
            if eat("-") { return parseUnary(depth: depth + 1).map { -$0 } }
            return parsePrimary(depth: depth)
        }
        mutating func parsePrimary(depth: Int) -> Double? {
            guard depth <= Self.maxDepth else { return nil }
            skipWs()
            if eat("(") {
                guard let x = parseAddSub(depth: depth + 1), eat(")") else { return nil }
                return x
            }
            let start = pos
            if pos < chars.count && (chars[pos].isNumber || chars[pos] == ".") {
                while pos < chars.count && (chars[pos].isNumber || chars[pos] == ".") { pos += 1 }
                return Double(String(chars[start..<pos]))
            }
            if pos < chars.count && chars[pos].isLetter {
                while pos < chars.count && chars[pos].isLetter { pos += 1 }
                let fn = String(chars[start..<pos]).lowercased()
                if fn == "pi" { return Double.pi }
                if fn == "e" { return M_E }
                guard let arg = parsePrimary(depth: depth + 1) else { return nil }
                switch fn {
                case "sqrt": return sqrt(arg)
                case "abs": return abs(arg)
                case "sin": return sin(arg)
                case "cos": return cos(arg)
                case "tan": return tan(arg)
                case "ln": return log(arg)
                case "log": return log10(arg)
                default: return nil
                }
            }
            return nil
        }
    }
}
