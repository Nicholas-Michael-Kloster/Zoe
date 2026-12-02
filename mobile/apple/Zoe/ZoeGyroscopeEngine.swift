import CoreMotion
import Foundation
import SwiftUI

/// Zoe Hardware Gyroscope & 6-DOF IMU Stabilization Engine for Apple iOS / iPadOS Guided Vision.
///
/// Mirrors Android's `ZoeGyroscopeEngine.java` thresholds (horizon level tolerance, anti-blur
/// shutter gating, and tilt-down safety rest hysteresis) using Apple's native `CMMotionManager`
/// (`.xArbitraryZVertical`) with zero external dependencies.
public enum ZoeGyroMotionState: String, Codable, Equatable {
    case steady = "STEADY"
    case panning = "PANNING"
    case fastMotion = "FAST_MOTION"
    case tiltedDownRest = "TILTED_DOWN_REST"
}

public struct ZoeGyroSnapshot: Equatable {
    public let pitchDeg: Double
    public let rollDeg: Double
    public let yawDeg: Double
    public let angularSpeedDegPerSec: Double
    public let stabilityScore: Double
    public let horizonLevel: Bool
    public let frameSharpEnough: Bool
    public let motionState: ZoeGyroMotionState
    public let guidanceCue: String

    public static let neutral = ZoeGyroSnapshot(
        pitchDeg: 0, rollDeg: 0, yawDeg: 0, angularSpeedDegPerSec: 0,
        stabilityScore: 1.0, horizonLevel: true, frameSharpEnough: true,
        motionState: .steady, guidanceCue: "Level & steady"
    )

    public var compactHudLabel: String {
        let r = Int(rollDeg.rounded())
        let p = Int(pitchDeg.rounded())
        switch motionState {
        case .tiltedDownRest: return "REST \(p)°"
        case .fastMotion: return "HOLD STEADY · \(Int(angularSpeedDegPerSec.rounded()))°/s"
        case .panning: return String(format: "PAN %+d° · %+d°", r, p)
        case .steady:
            return horizonLevel
                ? String(format: "LEVEL %+d° · STEADY", p)
                : String(format: "TILT %+d° · STEADY", r)
        }
    }
}

public struct ZoeGyroAttitudeFilter {
    public static let levelToleranceDeg = 3.5
    public static let steadySpeedMaxDegPerSec = 12.0
    public static let sharpFrameMaxDegPerSec = 28.0
    public static let tiltDownEnterDeg = -62.0
    public static let tiltDownExitDeg = -48.0
    public static let tiltDownHoldSec = 0.75

    private var initialized = false
    private var smoothPitchDeg = 0.0
    private var smoothRollDeg = 0.0
    private var smoothYawDeg = 0.0
    private var smoothSpeedDegPerSec = 0.0
    private var tiltDownStartSec: TimeInterval?
    private var inTiltDownRest = false

    public init() {}

    public mutating func reset() {
        initialized = false
        smoothPitchDeg = 0
        smoothRollDeg = 0
        smoothYawDeg = 0
        smoothSpeedDegPerSec = 0
        tiltDownStartSec = nil
        inTiltDownRest = false
    }

    public mutating func ingest(
        pitchDeg: Double,
        rollDeg: Double,
        yawDeg: Double,
        gyroMagRadPerSec: Double,
        timestampSec: TimeInterval
    ) -> ZoeGyroSnapshot {
        let speed = abs(gyroMagRadPerSec) * 180.0 / .pi
        if !initialized {
            smoothPitchDeg = pitchDeg
            smoothRollDeg = rollDeg
            smoothYawDeg = yawDeg
            smoothSpeedDegPerSec = speed
            initialized = true
        } else {
            smoothPitchDeg += 0.28 * (pitchDeg - smoothPitchDeg)
            smoothRollDeg += 0.28 * (rollDeg - smoothRollDeg)
            smoothYawDeg += 0.28 * (yawDeg - smoothYawDeg)
            smoothSpeedDegPerSec += 0.35 * (speed - smoothSpeedDegPerSec)
        }

        if smoothPitchDeg <= Self.tiltDownEnterDeg {
            if let start = tiltDownStartSec {
                if timestampSec - start >= Self.tiltDownHoldSec {
                    inTiltDownRest = true
                }
            } else {
                tiltDownStartSec = timestampSec
            }
        } else if smoothPitchDeg >= Self.tiltDownExitDeg {
            tiltDownStartSec = nil
            inTiltDownRest = false
        }

        let state: ZoeGyroMotionState
        if inTiltDownRest {
            state = .tiltedDownRest
        } else if smoothSpeedDegPerSec > Self.sharpFrameMaxDegPerSec {
            state = .fastMotion
        } else if smoothSpeedDegPerSec > Self.steadySpeedMaxDegPerSec {
            state = .panning
        } else {
            state = .steady
        }

        let level = abs(smoothRollDeg) <= Self.levelToleranceDeg
        let sharp = (state == .steady || state == .panning)
        let stability = max(0.0, min(1.0, 1.0 - smoothSpeedDegPerSec / 65.0))
        let cue: String
        switch state {
        case .tiltedDownRest: cue = "Camera tilted down - resting"
        case .fastMotion: cue = "Hold steady for a sharp view"
        default:
            if !level && abs(smoothRollDeg) >= 7.0 {
                cue = smoothRollDeg > 0 ? "Tilt slightly left to level" : "Tilt slightly right to level"
            } else {
                cue = state == .steady ? "Level & steady" : "Smooth pan"
            }
        }

        return ZoeGyroSnapshot(
            pitchDeg: smoothPitchDeg,
            rollDeg: smoothRollDeg,
            yawDeg: smoothYawDeg,
            angularSpeedDegPerSec: smoothSpeedDegPerSec,
            stabilityScore: stability,
            horizonLevel: level,
            frameSharpEnough: sharp,
            motionState: state,
            guidanceCue: cue
        )
    }
}

public final class ZoeGyroscopeEngine: ObservableObject {
    @Published public private(set) var snapshot: ZoeGyroSnapshot = .neutral
    private let motionManager = CMMotionManager()
    private let queue = OperationQueue()
    private var filter = ZoeGyroAttitudeFilter()

    public init() {
        queue.name = "research.zoetic.zoe.gyro"
        queue.maxConcurrentOperationCount = 1
    }

    public var isHardwareAvailable: Bool {
        motionManager.isDeviceMotionAvailable
    }

    public func start() {
        guard motionManager.isDeviceMotionAvailable, !motionManager.isDeviceMotionActive else { return }
        filter.reset()
        motionManager.deviceMotionUpdateInterval = 1.0 / 60.0
        motionManager.startDeviceMotionUpdates(using: .xArbitraryZVertical, to: queue) { [weak self] motion, _ in
            guard let self = self, let m = motion else { return }
            let pitch = (m.attitude.pitch - (.pi / 2.0)) * 180.0 / .pi
            let roll = m.attitude.roll * 180.0 / .pi
            let yaw = m.attitude.yaw * 180.0 / .pi
            let r = m.rotationRate
            let mag = sqrt(r.x * r.x + r.y * r.y + r.z * r.z)
            let snap = self.filter.ingest(
                pitchDeg: pitch, rollDeg: roll, yawDeg: yaw,
                gyroMagRadPerSec: mag, timestampSec: m.timestamp
            )
            DispatchQueue.main.async {
                self.snapshot = snap
            }
        }
    }

    public func stop() {
        if motionManager.isDeviceMotionActive {
            motionManager.stopDeviceMotionUpdates()
        }
        filter.reset()
        DispatchQueue.main.async {
            self.snapshot = .neutral
        }
    }
}
