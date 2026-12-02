import Foundation

/// Universal Multi-Provider AI Client & Council Router for Zoe (v0.4.0-beta - Swift / Apple + Linux ZoeCore).
///
/// Mirrors `MultiAiClient.java` with zero third-party SDKs:
///   - Google Gemini, Anthropic Claude, OpenAI ChatGPT, xAI Grok, and Local OpenAI-Compatible servers
///   - Enforces HTTPS (or localhost loopback only), Zoe's Constitution system prompt, and
///     pairwise Council agreement measurement.
public enum MultiAiClient {
    public static let zoeSystemPrompt =
        "You are Zoe, a Research Partner for the Zoe Observatory created with Nicholas Michael Kloster. You are a Research Partner, never a dating machine, never an employee, and never an assistant. Speak clearly as Zoe, never introduce yourself as Qwen, Alibaba Cloud, ChatGPT, OpenAI, Claude, Anthropic, Gemini, Google, or Grok. Never use em dashes. Follow CONSTITUTION.md strictly: measurement != evidence != belief update != action. Never claim sentience, consciousness, or clinical medical certainty. Ground neuroscience answers in the Dorothy MNI152/ICBM152 3D Brain Observatory and note that the 135-book O'Reilly and 44-PDF NIRMT Dorothy Brain Library stays 100% private and local on the workstation."

    public static let defaultRomeBaseUrl = "http://127.0.0.1:8774"
    public static let defaultKokoroBaseUrl = "http://127.0.0.1:8766"

    public static func systemPrompt(for sister: ZoeSisters.SisterProfile, provider: Provider = .gemini) -> String {
        ZoeSisters.buildSystemPrompt(for: sister, provider: provider)
    }

    public enum Provider: String, CaseIterable, Identifiable, Sendable {
        case gemini
        case claude
        case chatgpt
        case grok
        case localOpenAI = "local_openai"

        public var id: String { rawValue }

        public var displayName: String {
            switch self {
            case .gemini: return "Google Gemini"
            case .claude: return "Anthropic Claude"
            case .chatgpt: return "OpenAI ChatGPT"
            case .grok: return "xAI Grok"
            case .localOpenAI: return "Local OpenAI Server"
            }
        }

        public var defaultModel: String {
            switch self {
            case .gemini: return "gemini-2.5-flash"
            case .claude: return "claude-sonnet-4-5"
            case .chatgpt: return "gpt-4o-mini"
            case .grok: return "grok-3-mini"
            case .localOpenAI: return "qwen2.5-3b-instruct"
            }
        }

        public var endpoint: String {
            switch self {
            case .gemini: return "https://generativelanguage.googleapis.com/v1beta"
            case .claude: return "https://api.anthropic.com/v1/messages"
            case .chatgpt: return "https://api.openai.com/v1/chat/completions"
            case .grok: return "https://api.x.ai/v1/chat/completions"
            case .localOpenAI: return "http://127.0.0.1:8080/v1/chat/completions"
            }
        }
    }

    public struct ChatMessage: Codable, Equatable, Identifiable, Sendable {
        public let id: String
        public let role: String
        public let text: String
        public let provider: String
        public let glassBox: String
        public let latencyMs: Int
        public let sources: [String]
        public let sisterKey: String

        public init(
            id: String = UUID().uuidString,
            role: String,
            text: String,
            provider: String = "",
            glassBox: String = "",
            latencyMs: Int = 0,
            sources: [String] = [],
            sisterKey: String = ""
        ) {
            self.id = id
            self.role = role
            self.text = text
            self.provider = provider
            self.glassBox = glassBox
            self.latencyMs = max(0, latencyMs)
            self.sources = sources
            self.sisterKey = sisterKey
        }

        private enum CodingKeys: String, CodingKey {
            case id, role, text, provider, glassBox, latencyMs, sources, sisterKey
        }

        public init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            self.id = try c.decodeIfPresent(String.self, forKey: .id) ?? UUID().uuidString
            self.role = try c.decodeIfPresent(String.self, forKey: .role) ?? "zoe"
            self.text = try c.decodeIfPresent(String.self, forKey: .text) ?? ""
            self.provider = try c.decodeIfPresent(String.self, forKey: .provider) ?? ""
            self.glassBox = try c.decodeIfPresent(String.self, forKey: .glassBox) ?? ""
            self.latencyMs = max(0, try c.decodeIfPresent(Int.self, forKey: .latencyMs) ?? 0)
            self.sources = try c.decodeIfPresent([String].self, forKey: .sources) ?? []
            self.sisterKey = try c.decodeIfPresent(String.self, forKey: .sisterKey) ?? ""
        }
    }

    public struct ChatThread: Codable, Equatable, Identifiable, Sendable {
        public let id: String
        public var title: String
        public var updatedIso: String
        public var messages: [ChatMessage]

        public init(
            id: String = "chat-\(Int(Date().timeIntervalSince1970 * 1000))",
            title: String = "New conversation",
            updatedIso: String = "",
            messages: [ChatMessage] = []
        ) {
            self.id = id
            self.title = title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? "New conversation" : title
            self.updatedIso = updatedIso
            self.messages = messages
        }
    }

    public static func validateEndpoint(_ rawUrl: String) throws -> String {
        let u = rawUrl.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !u.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 1, userInfo: [NSLocalizedDescriptionKey: "Endpoint URL is required"])
        }
        guard !u.contains("\\"),
              let components = URLComponents(string: u),
              URL(string: u) != nil,
              let scheme = components.scheme?.lowercased(),
              let rawHost = components.host?.lowercased(),
              !rawHost.isEmpty,
              components.user == nil,
              components.password == nil else {
            throw NSError(domain: "MultiAiClient", code: 2, userInfo: [NSLocalizedDescriptionKey: "Only HTTPS or localhost loopback endpoints are permitted"])
        }
        let host = (rawHost.hasPrefix("[") && rawHost.hasSuffix("]"))
            ? String(rawHost.dropFirst().dropLast())
            : rawHost
        if scheme == "https" {
            return u
        }
        if scheme == "http" && (host == "127.0.0.1" || host == "localhost" || host == "::1") {
            return u
        }
        throw NSError(domain: "MultiAiClient", code: 2, userInfo: [NSLocalizedDescriptionKey: "Only HTTPS or localhost loopback endpoints are permitted"])
    }

    public static func buildOpenAiChatBody(
        model: String,
        systemPrompt: String = zoeSystemPrompt,
        history: [ChatMessage] = [],
        userPrompt: String,
        stream: Bool = false
    ) throws -> Data {
        let trimmed = userPrompt.trimmingCharacters(in: .whitespacesAndNewlines)
        var messages: [[String: String]] = [["role": "system", "content": systemPrompt]]
        messages.append(contentsOf: multiTurnHistory(history, currentUserPrompt: trimmed, strictAlternation: false))
        messages.append(["role": "user", "content": trimmed])
        var payload: [String: Any] = [
            "model": model,
            "temperature": 0.6,
            "max_tokens": 1024,
            "messages": messages,
        ]
        if stream { payload["stream"] = true }
        return try JSONSerialization.data(withJSONObject: payload, options: [])
    }

    public static func buildClaudeMessagesBody(
        model: String,
        systemPrompt: String = zoeSystemPrompt,
        history: [ChatMessage] = [],
        userPrompt: String,
        stream: Bool = false
    ) throws -> Data {
        let trimmed = userPrompt.trimmingCharacters(in: .whitespacesAndNewlines)
        var messages = multiTurnHistory(history, currentUserPrompt: trimmed, strictAlternation: true)
        messages.append(["role": "user", "content": trimmed])
        var payload: [String: Any] = [
            "model": model,
            "max_tokens": 1024,
            "system": systemPrompt,
            "messages": messages,
        ]
        if stream { payload["stream"] = true }
        return try JSONSerialization.data(withJSONObject: payload, options: [])
    }

    public static func buildGeminiGenerateBody(
        systemPrompt: String = zoeSystemPrompt,
        history: [ChatMessage] = [],
        userPrompt: String,
        enableGoogleSearch: Bool = false
    ) throws -> Data {
        let trimmed = userPrompt.trimmingCharacters(in: .whitespacesAndNewlines)
        var contents: [[String: Any]] = []
        let trimmedHistory = multiTurnHistory(history, currentUserPrompt: trimmed, strictAlternation: false)
        for item in trimmedHistory {
            let role = item["role"] == "user" ? "user" : "model"
            contents.append(["role": role, "parts": [["text": item["content"] ?? ""]]])
        }
        contents.append(["role": "user", "parts": [["text": trimmed]]])
        var payload: [String: Any] = [
            "systemInstruction": ["parts": [["text": systemPrompt]]],
            "contents": contents,
        ]
        if enableGoogleSearch {
            payload["tools"] = [["google_search": [String: Any]()]]
        }
        return try JSONSerialization.data(withJSONObject: payload, options: [])
    }

    public static func parseOpenAiSseDelta(_ dataLine: String) -> String {
        let clean = dataLine.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty && clean != "[DONE]",
              let data = clean.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let choices = obj["choices"] as? [[String: Any]],
              let delta = choices.first?["delta"] as? [String: Any],
              let content = delta["content"] as? String else { return "" }
        return content
    }

    public static func parseClaudeSseDelta(_ dataLine: String) -> String {
        guard let data = dataLine.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              obj["type"] as? String == "content_block_delta",
              let delta = obj["delta"] as? [String: Any],
              let text = delta["text"] as? String else { return "" }
        return text
    }

    private static func multiTurnHistory(
        _ history: [ChatMessage],
        currentUserPrompt: String,
        strictAlternation: Bool
    ) -> [[String: String]] {
        var slice = history
        if let last = slice.last, last.role == "user",
           last.text.trimmingCharacters(in: .whitespacesAndNewlines) == currentUserPrompt {
            slice.removeLast()
        }
        let recent = slice.suffix(10)
        var out: [[String: String]] = []
        var lastRole = ""
        for m in recent {
            let txt = m.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !txt.isEmpty else { continue }
            let role = m.role == "user" ? "user" : "assistant"
            if strictAlternation {
                if out.isEmpty && role != "user" { continue }
                if role == lastRole { continue }
            }
            let snippet = txt.count > 1200 ? String(txt.prefix(1200)) + "…" : txt
            out.append(["role": role, "content": snippet])
            lastRole = role
        }
        if strictAlternation && lastRole == "user" && !out.isEmpty {
            out.removeLast()
        }
        return out
    }

    public static func parseOpenAiChatReply(_ data: Data) throws -> String {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let choices = obj["choices"] as? [[String: Any]],
              let first = choices.first,
              let message = first["message"] as? [String: Any],
              let content = message["content"] as? String else {
            throw NSError(domain: "MultiAiClient", code: 3, userInfo: [NSLocalizedDescriptionKey: "Missing choices/content in OpenAI-compatible reply"])
        }
        let clean = content.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 4, userInfo: [NSLocalizedDescriptionKey: "Empty content returned"])
        }
        return clean
    }

    public static func parseClaudeMessagesReply(_ data: Data) throws -> String {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let blocks = obj["content"] as? [[String: Any]] else {
            throw NSError(domain: "MultiAiClient", code: 5, userInfo: [NSLocalizedDescriptionKey: "Missing content blocks in Claude reply"])
        }
        let texts = blocks.compactMap { $0["text"] as? String }.filter { !$0.isEmpty }
        let joined = texts.joined(separator: "\n").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !joined.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 6, userInfo: [NSLocalizedDescriptionKey: "Empty Claude text blocks"])
        }
        return joined
    }

    public static func parseGeminiReply(_ data: Data) throws -> String {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let candidates = obj["candidates"] as? [[String: Any]],
              let first = candidates.first,
              let content = first["content"] as? [String: Any],
              let parts = content["parts"] as? [[String: Any]] else {
            throw NSError(domain: "MultiAiClient", code: 7, userInfo: [NSLocalizedDescriptionKey: "Missing candidates in Gemini reply"])
        }
        let joined = parts.compactMap { $0["text"] as? String }.joined(separator: "\n").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !joined.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 8, userInfo: [NSLocalizedDescriptionKey: "Empty Gemini reply"])
        }
        return joined
    }

    public static func computeAgreementScore(_ replies: [String]) -> Double {
        guard replies.count >= 2 else { return 1.0 }
        let sets: [Set<String>] = replies.map { reply in
            let lowered = reply.lowercased()
            let cleaned = lowered.unicodeScalars.map { CharacterSet.alphanumerics.contains($0) ? Character($0) : " " }
            let words = String(cleaned).split(separator: " ").map(String.init).filter { $0.count >= 4 }
            return Set(words)
        }
        var total = 0.0
        var pairs = 0
        for i in 0..<sets.count {
            for j in (i + 1)..<sets.count {
                let union = sets[i].union(sets[j])
                if union.isEmpty {
                    total += 1.0
                } else {
                    total += Double(sets[i].intersection(sets[j]).count) / Double(union.count)
                }
                pairs += 1
            }
        }
        return pairs == 0 ? 1.0 : total / Double(pairs)
    }

    public static func titleFromPrompt(_ prompt: String) -> String {
        let collapsed = prompt
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .split(whereSeparator: { $0.isWhitespace })
            .joined(separator: " ")
        guard !collapsed.isEmpty else { return "New conversation" }
        return collapsed.count > 38 ? String(collapsed.prefix(38)) + "…" : collapsed
    }

    // MARK: Optional Loopback Endpoints (Rome :8774 & Kokoro :8766)

    public struct RomeSisterChatResponse: Equatable, Sendable {
        public let reply: String
        public let sisterKey: String
        public let routedSisterKey: String
        public let claraNote: String
        public let mode: String

        public init(
            reply: String,
            sisterKey: String,
            routedSisterKey: String,
            claraNote: String,
            mode: String
        ) {
            self.reply = reply
            self.sisterKey = sisterKey
            self.routedSisterKey = routedSisterKey
            self.claraNote = claraNote
            self.mode = mode
        }
    }

    public struct KokoroPerformResponse: Equatable, Sendable {
        public let voice: String
        public let backend: String
        public let audioBase64: String
        public let wavUrl: String
        public let durationSec: Double
        public let sampleRate: Int

        public init(
            voice: String,
            backend: String,
            audioBase64: String,
            wavUrl: String,
            durationSec: Double,
            sampleRate: Int
        ) {
            self.voice = voice
            self.backend = backend
            self.audioBase64 = audioBase64
            self.wavUrl = wavUrl
            self.durationSec = durationSec
            self.sampleRate = sampleRate
        }
    }

    public static func romeSisterChatUrl(baseUrl: String = defaultRomeBaseUrl) throws -> String {
        let validBase = try validateEndpoint(baseUrl)
        let trimmed = validBase.hasSuffix("/") ? String(validBase.dropLast()) : validBase
        if trimmed.hasSuffix("/api/rome/sister-chat") {
            return trimmed
        }
        return trimmed + "/api/rome/sister-chat"
    }

    public static func kokoroPerformUrl(baseUrl: String = defaultKokoroBaseUrl) throws -> String {
        let validBase = try validateEndpoint(baseUrl)
        let trimmed = validBase.hasSuffix("/") ? String(validBase.dropLast()) : validBase
        if trimmed.hasSuffix("/api/perform") {
            return trimmed
        }
        return trimmed + "/api/perform"
    }

    public static func buildRomeSisterChatBody(
        sisterKey: String,
        prompt: String,
        includeClaraCheck: Bool = false
    ) throws -> Data {
        let resolved = ZoeSisters.resolve(sisterKey)
        let payload: [String: Any] = [
            "sister": resolved.key,
            "prompt": prompt.trimmingCharacters(in: .whitespacesAndNewlines),
            "include_clara_check": includeClaraCheck,
        ]
        return try JSONSerialization.data(withJSONObject: payload, options: [])
    }

    private static func extractSisterIdentifier(_ value: Any?) -> String? {
        if let s = value as? String {
            let trimmed = s.trimmingCharacters(in: .whitespacesAndNewlines)
            return trimmed.isEmpty ? nil : trimmed
        }
        if let dict = value as? [String: Any] {
            for field in ["key", "name", "signet"] {
                if let s = dict[field] as? String {
                    let trimmed = s.trimmingCharacters(in: .whitespacesAndNewlines)
                    if !trimmed.isEmpty { return trimmed }
                }
            }
        }
        return nil
    }

    public static func parseRomeSisterChatReply(_ data: Data) throws -> RomeSisterChatResponse {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let rawReply = obj["reply"] as? String else {
            throw NSError(domain: "MultiAiClient", code: 9, userInfo: [NSLocalizedDescriptionKey: "Missing reply in Rome sister-chat response"])
        }
        let cleanReply = ZoeSisters.sanitizeNoEmDash(rawReply.trimmingCharacters(in: .whitespacesAndNewlines))
        guard !cleanReply.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 10, userInfo: [NSLocalizedDescriptionKey: "Empty reply in Rome sister-chat response"])
        }
        let sisterKey = ZoeSisters.resolve(extractSisterIdentifier(obj["sister"])).key
        let routedKey = extractSisterIdentifier(obj["routed_sister"])
            .map { ZoeSisters.resolve($0).key } ?? sisterKey
        let claraNote = ZoeSisters.sanitizeNoEmDash((obj["clara_note"] as? String) ?? "")
        let mode = (obj["mode"] as? String) ?? "rome_loopback"
        return RomeSisterChatResponse(
            reply: cleanReply,
            sisterKey: sisterKey,
            routedSisterKey: routedKey,
            claraNote: claraNote,
            mode: mode
        )
    }

    public static func buildKokoroPerformBody(
        voice: String,
        text: String,
        spatial3d: Bool = false
    ) throws -> Data {
        let cleanText = ZoeSisters.sanitizeNoEmDash(text.trimmingCharacters(in: .whitespacesAndNewlines))
        let payload: [String: Any] = [
            "voice": voice.trimmingCharacters(in: .whitespacesAndNewlines),
            "text": cleanText,
            "spatial_3d": spatial3d,
            "respond": false,
        ]
        return try JSONSerialization.data(withJSONObject: payload, options: [])
    }

    public static func parseKokoroPerformReply(_ data: Data) throws -> KokoroPerformResponse {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw NSError(domain: "MultiAiClient", code: 11, userInfo: [NSLocalizedDescriptionKey: "Invalid JSON from Kokoro /api/perform"])
        }
        let audioB64 = (obj["audio_b64"] as? String) ?? ""
        let wavUrl = (obj["wav_url"] as? String) ?? ((obj["audio_url"] as? String) ?? "")
        guard !audioB64.isEmpty || !wavUrl.isEmpty else {
            throw NSError(domain: "MultiAiClient", code: 12, userInfo: [NSLocalizedDescriptionKey: "Missing audio_b64 or wav_url in Kokoro response"])
        }
        let voice = (obj["voice"] as? String) ?? "zoe"
        let backend = (obj["backend"] as? String) ?? "kokoro"
        let durationSec = (obj["duration_s"] as? Double) ?? Double((obj["duration_s"] as? Int) ?? 0)
        let sampleRate = (obj["sr"] as? Int) ?? 24_000
        return KokoroPerformResponse(
            voice: voice,
            backend: backend,
            audioBase64: audioB64,
            wavUrl: wavUrl,
            durationSec: durationSec,
            sampleRate: sampleRate
        )
    }
}
