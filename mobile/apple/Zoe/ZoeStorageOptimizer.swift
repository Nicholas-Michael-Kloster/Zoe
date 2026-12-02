import CryptoKit
import Foundation

/// Zoe On-Demand Storage, ZOEZ2 CNSA 2.0 SHA-384/SHA-512 Archive Engine & Unified Control Deck for Apple.
///
/// Wire-compatible with Linux Zoe Frontier OS (`crypto_engine.py`) and Android (`ZoeStorageOptimizer.java`):
///   ZOEZ2: "ZOEZ2" (5B) + alg (0x38=SHA-384 / 0x52=SHA-512) + uint32 BE len + digest (48B/64B) + raw DEFLATE.
/// Also transparently decodes legacy ZOEZ1 (SHA-256) envelopes.
public enum ZoeStorageTier: String, Codable, Equatable {
    case healthy = "HEALTHY"
    case moderate = "MODERATE"
    case low = "LOW"
    case critical = "CRITICAL"
}

public enum ZoeDigestAlg: UInt8, Codable, Equatable {
    case sha384 = 0x38
    case sha512 = 0x52

    public var digestBytes: Int {
        switch self {
        case .sha384: return 48
        case .sha512: return 64
        }
    }
}

public struct ZoeStorageMetrics: Equatable {
    public let totalBytes: Int64
    public let freeBytes: Int64
    public let usedBytes: Int64
    public let usedPercent: Int
    public let zoeCacheBytes: Int64
    public let tier: ZoeStorageTier

    public init(totalBytes: Int64, freeBytes: Int64, zoeCacheBytes: Int64) {
        let clampedTotal = max(0, totalBytes)
        let clampedFree = max(0, min(clampedTotal, freeBytes))
        let used = max(0, clampedTotal - clampedFree)
        let pct = clampedTotal > 0 ? Int((Double(used) * 100.0 / Double(clampedTotal)).rounded()) : 0
        self.totalBytes = clampedTotal
        self.freeBytes = clampedFree
        self.usedBytes = used
        self.usedPercent = max(0, min(100, pct))
        self.zoeCacheBytes = max(0, zoeCacheBytes)
        if pct >= 93 {
            self.tier = .critical
        } else if pct >= 85 {
            self.tier = .low
        } else if pct >= 70 {
            self.tier = .moderate
        } else {
            self.tier = .healthy
        }
    }
}

public enum ZoeArchiveError: Error {
    case truncated
    case invalidMagic
    case unsupportedAlgorithm
    case integrityMismatch
}

public enum ZoeBitPackedArchive {
    private static let magicV1 = Data("ZOEZ1".utf8)
    private static let magicV2 = Data("ZOEZ2".utf8)

    public static func compressVerified(_ raw: Data, algorithm: ZoeDigestAlg = .sha384) throws -> Data {
        let digest: Data
        switch algorithm {
        case .sha384: digest = Data(SHA384.hash(data: raw))
        case .sha512: digest = Data(SHA512.hash(data: raw))
        }
        let compressed = try (raw as NSData).compressed(using: .zlib) as Data
        var lenBE = UInt32(raw.count).bigEndian
        var out = Data(capacity: 10 + algorithm.digestBytes + compressed.count)
        out.append(magicV2)
        out.append(algorithm.rawValue)
        withUnsafeBytes(of: &lenBE) { out.append(contentsOf: $0) }
        out.append(digest)
        out.append(compressed)
        return out
    }

    public static func decompressVerified(_ envelope: Data) throws -> Data {
        guard envelope.count >= 10 else { throw ZoeArchiveError.truncated }
        if envelope.prefix(5) == magicV2 {
            guard let alg = ZoeDigestAlg(rawValue: envelope[5]) else {
                throw ZoeArchiveError.unsupportedAlgorithm
            }
            let headerLen = 10 + alg.digestBytes
            guard envelope.count >= headerLen else { throw ZoeArchiveError.truncated }
            let expectedLen = Int(envelope.subdata(in: 6..<10).withUnsafeBytes { $0.load(as: UInt32.self).bigEndian })
            let expectedDigest = envelope.subdata(in: 10..<headerLen)
            let body = envelope.subdata(in: headerLen..<envelope.count)
            let restored = try (body as NSData).decompressed(using: .zlib) as Data
            let actualDigest: Data = (alg == .sha384)
                ? Data(SHA384.hash(data: restored))
                : Data(SHA512.hash(data: restored))
            guard restored.count == expectedLen, actualDigest == expectedDigest else {
                throw ZoeArchiveError.integrityMismatch
            }
            return restored
        }
        if envelope.prefix(5) == magicV1 {
            let headerLen = 5 + 4 + 32
            guard envelope.count >= headerLen else { throw ZoeArchiveError.truncated }
            let expectedLen = Int(envelope.subdata(in: 5..<9).withUnsafeBytes { $0.load(as: UInt32.self).bigEndian })
            let expectedSha = envelope.subdata(in: 9..<headerLen)
            let body = envelope.subdata(in: headerLen..<envelope.count)
            let restored = try (body as NSData).decompressed(using: .zlib) as Data
            let actualSha = Data(SHA256.hash(data: restored))
            guard restored.count == expectedLen, actualSha == expectedSha else {
                throw ZoeArchiveError.integrityMismatch
            }
            return restored
        }
        throw ZoeArchiveError.invalidMagic
    }
}

public enum ZoeStorageOptimizer {
    public static func inspectDevice() -> ZoeStorageMetrics {
        let home = URL(fileURLWithPath: NSHomeDirectory())
        let vals = try? home.resourceValues(forKeys: [
            .volumeTotalCapacityKey,
            .volumeAvailableCapacityForImportantUsageKey
        ])
        let total = Int64(vals?.volumeTotalCapacity ?? 0)
        let free = vals?.volumeAvailableCapacityForImportantUsage ?? 0
        let cacheUrl = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first
        let cacheSize = cacheUrl.map(directorySizeBytes) ?? 0
        return ZoeStorageMetrics(totalBytes: total, freeBytes: free, zoeCacheBytes: cacheSize)
    }

    public static func clearZoeCaches() -> Int64 {
        guard let cacheUrl = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first else {
            return 0
        }
        let before = directorySizeBytes(cacheUrl)
        if let items = try? FileManager.default.contentsOfDirectory(at: cacheUrl, includingPropertiesForKeys: nil) {
            for item in items {
                try? FileManager.default.removeItem(at: item)
            }
        }
        let after = directorySizeBytes(cacheUrl)
        return max(0, before - after)
    }

    private static func directorySizeBytes(_ url: URL) -> Int64 {
        guard let enumerator = FileManager.default.enumerator(
            at: url, includingPropertiesForKeys: [.fileSizeKey], options: []
        ) else { return 0 }
        var total: Int64 = 0
        for case let fileUrl as URL in enumerator {
            if let sz = try? fileUrl.resourceValues(forKeys: [.fileSizeKey]).fileSize {
                total += Int64(sz)
            }
        }
        return total
    }
}

public enum ZoeUnifiedPreset: String, Codable, CaseIterable {
    case studioBalanced = "STUDIO_BALANCED"
    case ultraOfflineSaver = "ULTRA_OFFLINE_SAVER"
    case cinemaGuidedVision = "CINEMA_GUIDED_VISION"
    case sensoryCalm = "SENSORY_CALM"
    case custom = "CUSTOM"
}

public struct ZoeUnifiedControlConfig: Codable, Equatable {
    public var preset: ZoeUnifiedPreset
    public var gyroHorizonVisible: Bool
    public var gyroAntiBlurEnabled: Bool
    public var gyroLevelHapticsEnabled: Bool
    public var reduceMotion: Bool
    public var webGroundingEnabled: Bool
    public var useNativeVoice: Bool
    public var claraSafetyEnabled: Bool
    public var autoBitPackArchives: Bool
    public var visionIntervalOverrideMs: Int

    public static func forPreset(_ preset: ZoeUnifiedPreset) -> ZoeUnifiedControlConfig {
        switch preset {
        case .ultraOfflineSaver:
            return ZoeUnifiedControlConfig(
                preset: .ultraOfflineSaver, gyroHorizonVisible: true, gyroAntiBlurEnabled: true,
                gyroLevelHapticsEnabled: false, reduceMotion: true, webGroundingEnabled: false,
                useNativeVoice: true, claraSafetyEnabled: true, autoBitPackArchives: true,
                visionIntervalOverrideMs: 1200
            )
        case .cinemaGuidedVision:
            return ZoeUnifiedControlConfig(
                preset: .cinemaGuidedVision, gyroHorizonVisible: true, gyroAntiBlurEnabled: true,
                gyroLevelHapticsEnabled: true, reduceMotion: false, webGroundingEnabled: false,
                useNativeVoice: false, claraSafetyEnabled: true, autoBitPackArchives: true,
                visionIntervalOverrideMs: 550
            )
        case .sensoryCalm:
            return ZoeUnifiedControlConfig(
                preset: .sensoryCalm, gyroHorizonVisible: false, gyroAntiBlurEnabled: true,
                gyroLevelHapticsEnabled: true, reduceMotion: true, webGroundingEnabled: false,
                useNativeVoice: false, claraSafetyEnabled: true, autoBitPackArchives: true,
                visionIntervalOverrideMs: 900
            )
        default:
            return ZoeUnifiedControlConfig(
                preset: .studioBalanced, gyroHorizonVisible: true, gyroAntiBlurEnabled: true,
                gyroLevelHapticsEnabled: true, reduceMotion: false, webGroundingEnabled: false,
                useNativeVoice: false, claraSafetyEnabled: false, autoBitPackArchives: true,
                visionIntervalOverrideMs: 0
            )
        }
    }
}
