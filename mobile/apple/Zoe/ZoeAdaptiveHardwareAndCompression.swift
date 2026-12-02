import Foundation
#if canImport(Compression)
import Compression
#endif
#if canImport(CryptoKit)
import CryptoKit
#endif
#if canImport(CommonCrypto)
import CommonCrypto
#endif
#if canImport(Security)
import Security
#endif
#if canImport(UIKit)
import UIKit
#endif

/// Native-First Apple Adaptive Hardware Profiler, Native LZFSE/LZ4/ZLIB Compression,
/// iOS Accessibility Detector, and `nuclide-seal/v1` CryptoKit/CommonCrypto Helper (Stage 4A).
///
/// Constitutional & Privacy Invariants:
///   - Creative Intelligence branding only (advisory_only=true, clinical_action_authorized=false,
///     cure_claim=false, sentience_claimed=false, zoe_clone_claimed=false, l5_agi_qualified=false).
///   - Standard vetted Apple platform frameworks only: `Compression` (LZFSE/LZ4/ZLIB),
///     `CommonCrypto` (`PBKDF2-HMAC-SHA-384`), `CryptoKit` (`AES-256-GCM`), and `Security` Keychain.
///   - Exact `nuclide-seal/v1` wire-format interop with `/vault/` and Zoe Python self-audit receipts.

// MARK: - 1. Native Apple Lossless Compression (LZFSE / LZ4 / ZLIB)

public enum ZoeCompressionAlgorithm: String, Sendable, CaseIterable {
    case lzfse
    case lz4
    case zlib

    #if canImport(Compression)
    var appleAlgorithm: compression_algorithm {
        switch self {
        case .lzfse: return COMPRESSION_LZFSE
        case .lz4: return COMPRESSION_LZ4
        case .zlib: return COMPRESSION_ZLIB
        }
    }
    #endif
}

public enum ZoeCompressionError: Error, LocalizedError, Equatable {
    case platformCompressionUnavailable
    case streamInitializationFailed
    case codecError
    case decompressedSizeLimitExceeded(maxBytes: Int)

    public var errorDescription: String? {
        switch self {
        case .platformCompressionUnavailable:
            return "Apple Compression framework is unavailable on this platform."
        case .streamInitializationFailed:
            return "Failed to initialize native Apple compression stream."
        case .codecError:
            return "Native Apple compression codec returned an error."
        case .decompressedSizeLimitExceeded(let maxBytes):
            return "Decompressed payload exceeded safety bound of \(maxBytes) bytes."
        }
    }
}

public enum ZoeNativeCompression {
    /// Default defensive decompressed payload ceiling (32 MiB) to mitigate zip-bomb inputs.
    public static let defaultMaxDecompressedBytes: Int = 32 * 1024 * 1024

    /// Compresses `data` losslessly using Apple's native Compression framework (LZFSE default).
    public static func compress(
        _ data: Data,
        algorithm: ZoeCompressionAlgorithm = .lzfse
    ) throws -> Data {
        if data.isEmpty {
            return Data()
        }
        #if canImport(Compression)
        return try runStream(
            operation: COMPRESSION_STREAM_ENCODE,
            algorithm: algorithm.appleAlgorithm,
            input: data,
            maxOutputBytes: max(data.count * 2 + 4096, 65_536)
        )
        #else
        throw ZoeCompressionError.platformCompressionUnavailable
        #endif
    }

    /// Decompresses `data` losslessly using Apple's native Compression framework with an upper bound.
    public static func decompress(
        _ data: Data,
        algorithm: ZoeCompressionAlgorithm = .lzfse,
        maxDecompressedBytes: Int = defaultMaxDecompressedBytes
    ) throws -> Data {
        if data.isEmpty {
            return Data()
        }
        #if canImport(Compression)
        return try runStream(
            operation: COMPRESSION_STREAM_DECODE,
            algorithm: algorithm.appleAlgorithm,
            input: data,
            maxOutputBytes: max(1, maxDecompressedBytes)
        )
        #else
        throw ZoeCompressionError.platformCompressionUnavailable
        #endif
    }

    #if canImport(Compression)
    private static func runStream(
        operation: compression_stream_operation,
        algorithm: compression_algorithm,
        input: Data,
        maxOutputBytes: Int
    ) throws -> Data {
        let dummyDst = UnsafeMutablePointer<UInt8>.allocate(capacity: 1)
        let dummySrc = UnsafeMutablePointer<UInt8>.allocate(capacity: 1)
        defer {
            dummyDst.deallocate()
            dummySrc.deallocate()
        }
        var stream = compression_stream(
            dst_ptr: dummyDst,
            dst_size: 0,
            src_ptr: UnsafePointer(dummySrc),
            src_size: 0,
            state: nil
        )
        guard compression_stream_init(&stream, operation, algorithm) == COMPRESSION_STATUS_OK else {
            throw ZoeCompressionError.streamInitializationFailed
        }
        defer {
            compression_stream_destroy(&stream)
        }

        let chunkCapacity = 65_536
        let dstBuffer = UnsafeMutablePointer<UInt8>.allocate(capacity: chunkCapacity)
        defer { dstBuffer.deallocate() }

        var output = Data()
        try input.withUnsafeBytes { rawInput in
            guard let srcBase = rawInput.bindMemory(to: UInt8.self).baseAddress else {
                return
            }
            stream.src_ptr = srcBase
            stream.src_size = input.count

            let flags = Int32(COMPRESSION_STREAM_FINALIZE.rawValue)
            while true {
                stream.dst_ptr = dstBuffer
                stream.dst_size = chunkCapacity
                let status = compression_stream_process(&stream, flags)
                let produced = chunkCapacity - stream.dst_size
                if produced > 0 {
                    if output.count + produced > maxOutputBytes {
                        throw ZoeCompressionError.decompressedSizeLimitExceeded(maxBytes: maxOutputBytes)
                    }
                    output.append(dstBuffer, count: produced)
                }
                if status == COMPRESSION_STATUS_END {
                    break
                }
                if status != COMPRESSION_STATUS_OK {
                    throw ZoeCompressionError.codecError
                }
            }
        }
        return output
    }
    #endif
}

// MARK: - 2. `nuclide-seal/v1` Wire-Format Helper (PBKDF2-HMAC-SHA-384 + AES-256-GCM + Canonical AAD)

public struct NuclideSealHeader: Codable, Equatable, Sendable {
    public let cipher: String
    public let contract: String
    public let filename: String
    public let iterations: Int
    public let kdf: String
    public let mime: String
    public let nonce_b64: String
    public let payload_bytes: Int
    public let salt_b64: String
    public let sealed_at: String

    public init(
        cipher: String = NuclideSealV1.cipherName,
        contract: String = NuclideSealV1.contractName,
        filename: String,
        iterations: Int = NuclideSealV1.defaultIterations,
        kdf: String = NuclideSealV1.kdfName,
        mime: String = "application/octet-stream",
        nonce_b64: String,
        payload_bytes: Int,
        salt_b64: String,
        sealed_at: String
    ) {
        self.cipher = cipher
        self.contract = contract
        self.filename = filename
        self.iterations = iterations
        self.kdf = kdf
        self.mime = mime
        self.nonce_b64 = nonce_b64
        self.payload_bytes = payload_bytes
        self.salt_b64 = salt_b64
        self.sealed_at = sealed_at
    }
}

public struct NuclideSealEnvelope: Codable, Equatable, Sendable {
    public let header: NuclideSealHeader
    public let ciphertext_b64: String

    public init(header: NuclideSealHeader, ciphertext_b64: String) {
        self.header = header
        self.ciphertext_b64 = ciphertext_b64
    }
}

public enum NuclideSealError: Error, LocalizedError, Equatable {
    case cryptoUnavailable
    case passphraseTooShort(minimum: Int)
    case unsafeFilename
    case invalidMime
    case invalidIterations(Int)
    case policyViolation(String)
    case randomGenerationFailed
    case keyDerivationFailed
    case authenticationFailed

    public var errorDescription: String? {
        switch self {
        case .cryptoUnavailable:
            return "Apple CryptoKit/CommonCrypto unavailable on this platform."
        case .passphraseTooShort(let min):
            return "Passphrase must be at least \(min) characters."
        case .unsafeFilename:
            return "Filename must be a safe basename without path separators or control characters."
        case .invalidMime:
            return "MIME type must be 1..255 characters without control characters."
        case .invalidIterations(let count):
            return "PBKDF2 iterations (\(count)) out of policy bounds [600000, 10000000]."
        case .policyViolation(let detail):
            return "nuclide-seal/v1 policy violation: \(detail)"
        case .randomGenerationFailed:
            return "SecRandomCopyBytes failed to generate cryptographic randomness."
        case .keyDerivationFailed:
            return "PBKDF2-HMAC-SHA-384 key derivation failed."
        case .authenticationFailed:
            return "AES-256-GCM authentication failed (wrong passphrase or tampered envelope)."
        }
    }
}

public enum NuclideSealV1 {
    public static let contractName = "nuclide-seal/v1"
    public static let kdfName = "PBKDF2-HMAC-SHA-384"
    public static let cipherName = "AES-256-GCM"
    public static let minPassphraseChars = 12
    public static let defaultIterations = 600_000
    public static let maxIterations = 10_000_000
    public static let saltByteCount = 16
    public static let nonceByteCount = 12
    public static let tagByteCount = 16

    /// Validates a filename strictly matching `/vault/` basename confinement rules.
    public static func isSafeBasename(_ name: String) -> Bool {
        guard !name.isEmpty, name.count <= 255, name != ".", name != ".." else {
            return false
        }
        for scalar in name.unicodeScalars {
            if scalar.value < 32 || scalar.value == 127 || scalar == "/" || scalar == "\\" {
                return false
            }
        }
        return true
    }

    public static func isValidMime(_ mime: String) -> Bool {
        guard !mime.isEmpty, mime.count <= 255 else {
            return false
        }
        for scalar in mime.unicodeScalars {
            if scalar.value < 32 || scalar.value == 127 {
                return false
            }
        }
        return true
    }

    /// Produces exact ASCII-sorted-key compact JSON bytes used as AES-256-GCM AAD,
    /// interoperable with `/vault/vault.js` and `guiai/gem/ablation_self_audit.py`.
    public static func canonicalHeaderAAD(_ header: NuclideSealHeader) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(header)
    }

    /// Validates all `nuclide-seal/v1` policy invariants fail-closed before key derivation.
    public static func validatePolicy(_ envelope: NuclideSealEnvelope) throws -> (salt: Data, nonce: Data, ctAndTag: Data, aad: Data) {
        let h = envelope.header
        guard h.contract == contractName else {
            throw NuclideSealError.policyViolation("contract must be \(contractName)")
        }
        guard h.kdf == kdfName else {
            throw NuclideSealError.policyViolation("kdf must be \(kdfName)")
        }
        guard h.cipher == cipherName else {
            throw NuclideSealError.policyViolation("cipher must be \(cipherName)")
        }
        guard h.iterations >= defaultIterations && h.iterations <= maxIterations else {
            throw NuclideSealError.invalidIterations(h.iterations)
        }
        guard h.payload_bytes >= 0 else {
            throw NuclideSealError.policyViolation("payload_bytes must be non-negative")
        }
        guard isSafeBasename(h.filename) else {
            throw NuclideSealError.unsafeFilename
        }
        guard isValidMime(h.mime) else {
            throw NuclideSealError.invalidMime
        }
        guard h.sealed_at.hasSuffix("Z"), h.sealed_at.count >= 20 else {
            throw NuclideSealError.policyViolation("sealed_at must be ISO-8601 UTC ending in Z")
        }
        guard let salt = Data(base64Encoded: h.salt_b64),
              salt.count == saltByteCount,
              salt.base64EncodedString() == h.salt_b64 else {
            throw NuclideSealError.policyViolation("salt_b64 must strictly encode 16 bytes")
        }
        guard let nonce = Data(base64Encoded: h.nonce_b64),
              nonce.count == nonceByteCount,
              nonce.base64EncodedString() == h.nonce_b64 else {
            throw NuclideSealError.policyViolation("nonce_b64 must strictly encode 12 bytes")
        }
        guard let ctAndTag = Data(base64Encoded: envelope.ciphertext_b64),
              ctAndTag.base64EncodedString() == envelope.ciphertext_b64,
              ctAndTag.count == h.payload_bytes + tagByteCount else {
            throw NuclideSealError.policyViolation("ciphertext_b64 length mismatch with payload_bytes + 16")
        }
        let aad = try canonicalHeaderAAD(h)
        return (salt, nonce, ctAndTag, aad)
    }

    #if canImport(CryptoKit) && canImport(CommonCrypto) && canImport(Security)
    /// Seals plaintext locally with PBKDF2-HMAC-SHA-384 + AES-256-GCM + canonical header AAD.
    public static func seal(
        plaintext: Data,
        passphrase: String,
        filename: String,
        mime: String = "application/octet-stream",
        iterations: Int = defaultIterations,
        sealedAt: Date = Date()
    ) throws -> NuclideSealEnvelope {
        guard passphrase.count >= minPassphraseChars else {
            throw NuclideSealError.passphraseTooShort(minimum: minPassphraseChars)
        }
        guard isSafeBasename(filename) else {
            throw NuclideSealError.unsafeFilename
        }
        guard isValidMime(mime) else {
            throw NuclideSealError.invalidMime
        }
        guard iterations >= defaultIterations && iterations <= maxIterations else {
            throw NuclideSealError.invalidIterations(iterations)
        }

        let salt = try secureRandomBytes(count: saltByteCount)
        let nonceData = try secureRandomBytes(count: nonceByteCount)
        let isoFormatter = ISO8601DateFormatter()
        isoFormatter.formatOptions = [.withInternetDateTime]
        isoFormatter.timeZone = TimeZone(secondsFromGMT: 0)
        let sealedAtStr = isoFormatter.string(from: sealedAt)

        let header = NuclideSealHeader(
            filename: filename,
            iterations: iterations,
            mime: mime,
            nonce_b64: nonceData.base64EncodedString(),
            payload_bytes: plaintext.count,
            salt_b64: salt.base64EncodedString(),
            sealed_at: sealedAtStr
        )
        let aad = try canonicalHeaderAAD(header)
        let key = try deriveKeyPBKDF2SHA384(passphrase: passphrase, salt: salt, iterations: iterations)
        let nonce = try AES.GCM.Nonce(data: nonceData)
        let sealedBox = try AES.GCM.seal(plaintext, using: key, nonce: nonce, authenticating: aad)
        var wireCiphertext = Data(capacity: sealedBox.ciphertext.count + sealedBox.tag.count)
        wireCiphertext.append(sealedBox.ciphertext)
        wireCiphertext.append(sealedBox.tag)
        return NuclideSealEnvelope(header: header, ciphertext_b64: wireCiphertext.base64EncodedString())
    }

    /// Verifies policy, derives key via PBKDF2-HMAC-SHA-384, and opens AES-256-GCM with canonical header AAD.
    public static func unseal(
        envelope: NuclideSealEnvelope,
        passphrase: String
    ) throws -> Data {
        let validated = try validatePolicy(envelope)
        let key = try deriveKeyPBKDF2SHA384(
            passphrase: passphrase,
            salt: validated.salt,
            iterations: envelope.header.iterations
        )
        let splitIdx = validated.ctAndTag.count - tagByteCount
        let ct = validated.ctAndTag.prefix(splitIdx)
        let tag = validated.ctAndTag.suffix(tagByteCount)
        do {
            let nonce = try AES.GCM.Nonce(data: validated.nonce)
            let box = try AES.GCM.SealedBox(nonce: nonce, ciphertext: ct, tag: tag)
            let plaintext = try AES.GCM.open(box, using: key, authenticating: validated.aad)
            guard plaintext.count == envelope.header.payload_bytes else {
                throw NuclideSealError.authenticationFailed
            }
            return plaintext
        } catch {
            throw NuclideSealError.authenticationFailed
        }
    }

    /// Computes a tamper-evident SHA-384 hex digest using Apple CryptoKit.
    public static func sha384Hex(_ data: Data) -> String {
        let digest = SHA384.hash(data: data)
        return digest.map { String(format: "%02x", $0) }.joined()
    }

    private static func deriveKeyPBKDF2SHA384(
        passphrase: String,
        salt: Data,
        iterations: Int
    ) throws -> SymmetricKey {
        let passData = Data(passphrase.utf8)
        var derived = Data(repeating: 0, count: 32)
        let status = derived.withUnsafeMutableBytes { derivedPtr in
            salt.withUnsafeBytes { saltPtr in
                passData.withUnsafeBytes { passPtr in
                    CCKeyDerivationPBKDF(
                        CCPBKDFAlgorithm(kCCPBKDF2),
                        passPtr.bindMemory(to: Int8.self).baseAddress,
                        passData.count,
                        saltPtr.bindMemory(to: UInt8.self).baseAddress,
                        salt.count,
                        CCPseudoRandomAlgorithm(kCCPRFHmacAlgSHA384),
                        UInt32(iterations),
                        derivedPtr.bindMemory(to: UInt8.self).baseAddress,
                        32
                    )
                }
            }
        }
        guard status == kCCSuccess else {
            throw NuclideSealError.keyDerivationFailed
        }
        return SymmetricKey(data: derived)
    }

    private static func secureRandomBytes(count: Int) throws -> Data {
        var bytes = Data(count: count)
        let status = bytes.withUnsafeMutableBytes { ptr in
            SecRandomCopyBytes(kSecRandomDefault, count, ptr.baseAddress!)
        }
        guard status == errSecSuccess else {
            throw NuclideSealError.randomGenerationFailed
        }
        return bytes
    }

    /// Stores an opaque local secret handle in Apple Keychain (`ThisDeviceOnly`, zero iCloud sync).
    @discardableResult
    public static func storeKeychainSecret(service: String, account: String, secret: Data) -> Bool {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
            kSecValueData as String: secret
        ]
        SecItemDelete(query as CFDictionary)
        return SecItemAdd(query as CFDictionary, nil) == errSecSuccess
    }
    #endif
}

// MARK: - 3. Native iOS Accessibility Detection & Adaptive Device Hardware Tiering

public enum ZoeAppleRamTier: String, Sendable {
    case compactUnder4GB
    case mid4To6GB
    case high6To8GB
    case ultra12GBPlus
}

public enum ZoeAppleModelTier: String, Sendable {
    case gear1Deterministic
    case localQwenCompact
    case appleNeuralEngine
    case workstationOrByok
}

public enum ZoeAppleVisionTier: String, Sendable {
    case onDeviceVisionOCR
    case appleNeuralEngineDescribe
    case workstationOrByokGeminiErgo
}

public struct ZoeAppleAccessibilitySnapshot: Equatable, Sendable {
    public let isVoiceOverRunning: Bool
    public let isReduceMotionEnabled: Bool
    public let isDarkerSystemColorsEnabled: Bool
    public let isClosedCaptioningEnabled: Bool
    public let isAccessibilityContentSize: Bool
    public let contentSizeCategoryRaw: String

    public init(
        isVoiceOverRunning: Bool = false,
        isReduceMotionEnabled: Bool = false,
        isDarkerSystemColorsEnabled: Bool = false,
        isClosedCaptioningEnabled: Bool = false,
        isAccessibilityContentSize: Bool = false,
        contentSizeCategoryRaw: String = "UICTContentSizeCategoryL"
    ) {
        self.isVoiceOverRunning = isVoiceOverRunning
        self.isReduceMotionEnabled = isReduceMotionEnabled
        self.isDarkerSystemColorsEnabled = isDarkerSystemColorsEnabled
        self.isClosedCaptioningEnabled = isClosedCaptioningEnabled
        self.isAccessibilityContentSize = isAccessibilityContentSize
        self.contentSizeCategoryRaw = contentSizeCategoryRaw
    }

    #if canImport(UIKit)
    @MainActor
    public static func detectCurrent() -> ZoeAppleAccessibilitySnapshot {
        let category = UIApplication.shared.preferredContentSizeCategory
        return ZoeAppleAccessibilitySnapshot(
            isVoiceOverRunning: UIAccessibility.isVoiceOverRunning,
            isReduceMotionEnabled: UIAccessibility.isReduceMotionEnabled,
            isDarkerSystemColorsEnabled: UIAccessibility.isDarkerSystemColorsEnabled,
            isClosedCaptioningEnabled: UIAccessibility.isClosedCaptioningEnabled,
            isAccessibilityContentSize: category.isAccessibilityCategory,
            contentSizeCategoryRaw: category.rawValue
        )
    }
    #endif
}

public struct ZoeAppleHardwareProfile: Equatable, Sendable {
    public let physicalMemoryMB: UInt64
    public let activeProcessorCount: Int
    public let isLowPowerModeEnabled: Bool
    public let ramTier: ZoeAppleRamTier
    public let recommendedModelTier: ZoeAppleModelTier
    public let guidedVisionPipeline: [ZoeAppleVisionTier]
    public let targetVisionIntervalMs: Int
    public let targetJpegQuality: Double
    public let preferredCompression: ZoeCompressionAlgorithm
    public let accessibility: ZoeAppleAccessibilitySnapshot
    public let recommendLargeCaptions: Bool
    public let recommendAudioFirstNarration: Bool
    public let recommendHighContrastPalette: Bool
    public let recommendReducedMotion: Bool

    public static func classifyRamTier(physicalMemoryMB: UInt64) -> ZoeAppleRamTier {
        if physicalMemoryMB < 4_096 {
            return .compactUnder4GB
        } else if physicalMemoryMB < 6_144 {
            return .mid4To6GB
        } else if physicalMemoryMB < 11_776 {
            return .high6To8GB
        } else {
            return .ultra12GBPlus
        }
    }

    public static func evaluate(
        physicalMemoryMB: UInt64,
        activeProcessorCount: Int,
        isLowPowerModeEnabled: Bool,
        accessibility: ZoeAppleAccessibilitySnapshot,
        hasWorkstationOrByok: Bool = false,
        hasLocalCompactModel: Bool = false
    ) -> ZoeAppleHardwareProfile {
        let ramTier = classifyRamTier(physicalMemoryMB: physicalMemoryMB)
        let modelTier: ZoeAppleModelTier
        if hasWorkstationOrByok {
            modelTier = .workstationOrByok
        } else if ramTier == .ultra12GBPlus || (ramTier == .high6To8GB && activeProcessorCount >= 6 && !isLowPowerModeEnabled) {
            modelTier = .appleNeuralEngine
        } else if hasLocalCompactModel && ramTier != .compactUnder4GB && !isLowPowerModeEnabled {
            modelTier = .localQwenCompact
        } else {
            modelTier = .gear1Deterministic
        }

        let intervalMs: Int
        let jpegQuality: Double
        if isLowPowerModeEnabled || ramTier == .compactUnder4GB {
            intervalMs = 1_300
            jpegQuality = 0.64
        } else if ramTier == .mid4To6GB {
            intervalMs = 820
            jpegQuality = 0.74
        } else {
            intervalMs = 520
            jpegQuality = 0.82
        }

        var visionPipeline: [ZoeAppleVisionTier] = [.onDeviceVisionOCR]
        if ramTier == .high6To8GB || ramTier == .ultra12GBPlus {
            visionPipeline.append(.appleNeuralEngineDescribe)
        }
        if hasWorkstationOrByok {
            visionPipeline.append(.workstationOrByokGeminiErgo)
        }

        let compression: ZoeCompressionAlgorithm = isLowPowerModeEnabled ? .lz4 : .lzfse
        return ZoeAppleHardwareProfile(
            physicalMemoryMB: physicalMemoryMB,
            activeProcessorCount: max(1, activeProcessorCount),
            isLowPowerModeEnabled: isLowPowerModeEnabled,
            ramTier: ramTier,
            recommendedModelTier: modelTier,
            guidedVisionPipeline: visionPipeline,
            targetVisionIntervalMs: intervalMs,
            targetJpegQuality: jpegQuality,
            preferredCompression: compression,
            accessibility: accessibility,
            recommendLargeCaptions: accessibility.isClosedCaptioningEnabled || accessibility.isAccessibilityContentSize || accessibility.isVoiceOverRunning,
            recommendAudioFirstNarration: accessibility.isVoiceOverRunning,
            recommendHighContrastPalette: accessibility.isDarkerSystemColorsEnabled,
            recommendReducedMotion: accessibility.isReduceMotionEnabled
        )
    }

    #if canImport(UIKit)
    @MainActor
    public static func detectCurrent(
        hasWorkstationOrByok: Bool = false,
        hasLocalCompactModel: Bool = false
    ) -> ZoeAppleHardwareProfile {
        let info = ProcessInfo.processInfo
        let memMB = info.physicalMemory / (1024 * 1024)
        let a11y = ZoeAppleAccessibilitySnapshot.detectCurrent()
        return evaluate(
            physicalMemoryMB: memMB,
            activeProcessorCount: info.activeProcessorCount,
            isLowPowerModeEnabled: info.isLowPowerModeEnabled,
            accessibility: a11y,
            hasWorkstationOrByok: hasWorkstationOrByok,
            hasLocalCompactModel: hasLocalCompactModel
        )
    }
    #endif
}
