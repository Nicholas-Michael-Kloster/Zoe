import CryptoKit
import Foundation

/// Zoe On-Demand Storage & Lossless Bit-Packed Archive Optimizer for Apple iOS / iPadOS.
///
/// Mirrors Android's `ZoeStorageOptimizer.java` (`ZOEZ1` magic + length + SHA-256 + lossless
/// compressed bitstream) using native Apple `NSData.CompressionAlgorithm.zlib` / `.lzfse`
/// and `CryptoKit.SHA256` with zero external dependencies.
public enum ZoeStorageTier: String, Codable, Equatable {
    case healthy = "HEALTHY"
    case moderate = "MODERATE"
    case low = "LOW"
    case critical = "CRITICAL"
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
    case integrityMismatch
}

public enum ZoeBitPackedArchive {
    private static let magic = Data("ZOEZ1".utf8)
    private static let headerBytes = 5 + 4 + 32

    public static func compressVerified(_ raw: Data) throws -> Data {
        let digest = Data(SHA256.hash(data: raw))
        let compressed = try (raw as NSData).compressed(using: .zlib) as Data
        var lenBE = UInt32(raw.count).bigEndian
        var out = Data(capacity: headerBytes + compressed.count)
        out.append(magic)
        withUnsafeBytes(of: &lenBE) { out.append(contentsOf: $0) }
        out.append(digest)
        out.append(compressed)
        return out
    }

    public static func decompressVerified(_ envelope: Data) throws -> Data {
        guard envelope.count >= headerBytes else { throw ZoeArchiveError.truncated }
        guard envelope.prefix(5) == magic else { throw ZoeArchiveError.invalidMagic }
        let lenData = envelope.subdata(in: 5..<9)
        let expectedLen = Int(lenData.withUnsafeBytes { $0.load(as: UInt32.self).bigEndian })
        let expectedSha = envelope.subdata(in: 9..<41)
        let body = envelope.subdata(in: 41..<envelope.count)
        let restored = try (body as NSData).decompressed(using: .zlib) as Data
        let actualSha = Data(SHA256.hash(data: restored))
        guard restored.count == expectedLen, actualSha == expectedSha else {
            throw ZoeArchiveError.integrityMismatch
        }
        return restored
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
