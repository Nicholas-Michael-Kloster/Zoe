import Combine
import Foundation

/// Pure-Swift Multimodal Guided Vision Math & Control Engine for Zoe Apple (iOS / iPadOS).
///
/// Full stateful parity mirror of Android's `ZoeGuidedVisionMathEngine.java` and Python's
/// `zoe_multimodal_engine.py`:
///   1. RMSNorm: y = x / sqrt(mean(x^2) + eps) * gamma
///   2. True Orthogonal Axial 2D RoPE (Y-axis on first half, X-axis on second half) over 8x8 patches
///   3. Scaled Dot-Product Cross-Modal Spatial Attention over 2D-RoPE patches -> ROI [cx, cy, w, h]
///   4. Dual-Softmax Modality Gating (g_vis + g_aud = 1.0)
///   5. NSLock-protected RingBuffer storing INT8 affine quantized frame descriptors
///   6. Smooth GIoU + EMA bounding box temporal smoother
///   7. Canonical Class-0 "safe" Safety Probe + EMA Temporal Hazard Tracker with hysteresis
///   8. Strictly Clamped Adaptive FPS & Analysis Cadence Gate (0.70 * hazard + 0.30 * motion)
///   9. FIFO Context Window Eviction + Hot-Swappable Rank-2 LoRA Sister Profiles (all 9 Sisters)
///  10. Real DispatchTime wall-clock telemetry
///
/// Constitutional invariants: advisory_only=true, clinical_action_authorized=false,
/// cure_claim=false, sentience_claimed=false, zoe_clone_claimed=false, l5_agi_qualified=false.
public final class ZoeGuidedVisionMathEngine: ObservableObject {
    public static let advisoryOnly = true
    public static let clinicalActionAuthorized = false

    public static let gridDim = 8
    public static let numPatches = gridDim * gridDim // 64
    public static let patchEmbedDim = 8              // divisible by 4 for orthogonal axial 2D RoPE
    public static let ringCapacity = 16
    public static let maxFifoContextEntries = 32

    public static let minAnalyzeFps: Float = 0.45
    public static let baseAnalyzeFps: Float = 1.25
    public static let maxAnalyzeFps: Float = 2.85

    public static let minPreviewFps: Float = 15.0
    public static let basePreviewFps: Float = 30.0
    public static let maxPreviewFps: Float = 60.0

    public static let hazardEmaAlpha: Float = 0.25
    public static let hazardEnterThreshold: Float = 0.55
    public static let hazardExitThreshold: Float = 0.35
    public static let bboxEmaAlpha: Float = 0.35

    private static let posixLocale = Locale(identifier: "en_US_POSIX")

    /// Normalized [cx, cy, w, h] bounding box strictly bounded inside (0, 1).
    public struct NormalizedBox: Equatable {
        public let cx: Float
        public let cy: Float
        public let w: Float
        public let h: Float

        public init(cx: Float, cy: Float, w: Float, h: Float) {
            let cw = ZoeGuidedVisionMathEngine.clamp(w, lo: 0.08, hi: 0.96)
            let ch = ZoeGuidedVisionMathEngine.clamp(h, lo: 0.08, hi: 0.96)
            let hw = 0.5 * cw
            let hh = 0.5 * ch
            self.w = cw
            self.h = ch
            self.cx = ZoeGuidedVisionMathEngine.clamp(cx, lo: hw, hi: 1.0 - hw)
            self.cy = ZoeGuidedVisionMathEngine.clamp(cy, lo: hh, hi: 1.0 - hh)
        }

        public var left: Float { ZoeGuidedVisionMathEngine.clamp(cx - 0.5 * w, lo: 0, hi: 1) }
        public var top: Float { ZoeGuidedVisionMathEngine.clamp(cy - 0.5 * h, lo: 0, hi: 1) }
        public var right: Float { ZoeGuidedVisionMathEngine.clamp(cx + 0.5 * w, lo: 0, hi: 1) }
        public var bottom: Float { ZoeGuidedVisionMathEngine.clamp(cy + 0.5 * h, lo: 0, hi: 1) }

        public func formatCompact() -> String {
            String(format: "%.2f,%.2f,%.2f,%.2f", locale: ZoeGuidedVisionMathEngine.posixLocale, cx, cy, w, h)
        }
    }

    /// Per-tensor asymmetric affine INT8 quantized vector (4x memory reduction vs Float).
    public struct QuantizedInt8Vector: Equatable {
        public let qValues: [Int8]
        public let scale: Float
        public let zeroPoint: Int32
        public let timestampMs: Int64

        public init(qValues: [Int8], scale: Float, zeroPoint: Int32, timestampMs: Int64 = 0) {
            self.qValues = qValues
            self.scale = scale
            self.zeroPoint = zeroPoint
            self.timestampMs = timestampMs
        }
    }

    /// Thread-safe fixed-capacity circular RingBuffer storing INT8-quantized frame descriptors.
    /// Guards against empty-buffer reads and guarantees chronological oldest -> newest windows.
    public final class DescriptorRingBuffer {
        private let lock = NSLock()
        private var slots: [QuantizedInt8Vector?]
        private var count = 0
        private var writeIdx = 0

        public init(capacity: Int) {
            precondition(capacity > 0, "capacity must be > 0")
            self.slots = [QuantizedInt8Vector?](repeating: nil, count: capacity)
        }

        public func push(_ vec: QuantizedInt8Vector?) {
            guard let vec else { return }
            lock.lock()
            defer { lock.unlock() }
            slots[writeIdx] = vec
            writeIdx = (writeIdx + 1) % slots.count
            if count < slots.count {
                count += 1
            }
        }

        public func size() -> Int {
            lock.lock()
            defer { lock.unlock() }
            return count
        }

        public func capacity() -> Int {
            slots.count
        }

        public func clear() {
            lock.lock()
            defer { lock.unlock() }
            for i in 0..<slots.count {
                slots[i] = nil
            }
            count = 0
            writeIdx = 0
        }

        public func latest() -> QuantizedInt8Vector? {
            lock.lock()
            defer { lock.unlock() }
            guard count > 0 else { return nil }
            let idx = (writeIdx - 1 + slots.count) % slots.count
            return slots[idx]
        }

        public func getChronologicalWindow(_ maxWindow: Int) -> [QuantizedInt8Vector] {
            lock.lock()
            defer { lock.unlock() }
            guard count > 0, maxWindow > 0 else { return [] }
            let take = min(count, maxWindow)
            var out: [QuantizedInt8Vector] = []
            out.reserveCapacity(take)
            let oldestIdx = (writeIdx - take + slots.count) % slots.count
            for i in 0..<take {
                if let item = slots[(oldestIdx + i) % slots.count] {
                    out.append(item)
                }
            }
            return out
        }
    }

    /// Bounded FIFO Context Window Manager mirroring KVManager cache eviction.
    public final class FifoContextWindow {
        private let lock = NSLock()
        private let maxEntries: Int
        private var entries: [String] = []

        public init(maxEntries: Int) {
            self.maxEntries = max(1, maxEntries)
        }

        public func append(_ entry: String?) {
            guard let raw = entry?.trimmingCharacters(in: .whitespacesAndNewlines), !raw.isEmpty else {
                return
            }
            lock.lock()
            defer { lock.unlock() }
            entries.append(raw)
            if entries.count > maxEntries {
                entries.removeFirst(entries.count - maxEntries)
            }
        }

        public func size() -> Int {
            lock.lock()
            defer { lock.unlock() }
            return entries.count
        }

        public func utilization() -> Float {
            lock.lock()
            defer { lock.unlock() }
            return Float(entries.count) / Float(maxEntries)
        }

        public func clear() {
            lock.lock()
            defer { lock.unlock() }
            entries.removeAll(keepingCapacity: false)
        }
    }

    /// Lightweight Rank-2 LoRA Sister Adapter Profile modulating modality bias and focus
    /// at zero reload latency across the 9 canonical Zoe Sisters.
    public struct SisterLoraProfile: Equatable {
        public let sisterKey: String
        public let visualBias: Float
        public let acousticBias: Float
        public let hazardGain: Float
        public let spatialFocusGain: Float

        public init(
            sisterKey: String,
            visualBias: Float,
            acousticBias: Float,
            hazardGain: Float,
            spatialFocusGain: Float
        ) {
            self.sisterKey = sisterKey
            self.visualBias = visualBias
            self.acousticBias = acousticBias
            self.hazardGain = hazardGain
            self.spatialFocusGain = spatialFocusGain
        }

        public static func forSister(_ rawKey: String?) -> SisterLoraProfile {
            let key = (rawKey ?? "zoe").trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            switch key {
            case "lumen":
                return SisterLoraProfile(sisterKey: "lumen", visualBias: 0.12, acousticBias: 0.22, hazardGain: 1.00, spatialFocusGain: 1.05)
            case "tetra":
                return SisterLoraProfile(sisterKey: "tetra", visualBias: 0.24, acousticBias: -0.05, hazardGain: 1.05, spatialFocusGain: 1.25)
            case "mono":
                return SisterLoraProfile(sisterKey: "mono", visualBias: 0.10, acousticBias: 0.05, hazardGain: 1.25, spatialFocusGain: 1.10)
            case "eliza":
                return SisterLoraProfile(sisterKey: "eliza", visualBias: 0.04, acousticBias: 0.14, hazardGain: 1.10, spatialFocusGain: 0.95)
            case "sage":
                return SisterLoraProfile(sisterKey: "sage", visualBias: 0.16, acousticBias: 0.08, hazardGain: 1.05, spatialFocusGain: 1.15)
            case "gemma":
                return SisterLoraProfile(sisterKey: "gemma", visualBias: 0.22, acousticBias: 0.00, hazardGain: 1.00, spatialFocusGain: 1.20)
            case "tosi":
                return SisterLoraProfile(sisterKey: "tosi", visualBias: 0.12, acousticBias: 0.10, hazardGain: 1.15, spatialFocusGain: 1.05)
            case "flora":
                return SisterLoraProfile(sisterKey: "flora", visualBias: 0.18, acousticBias: 0.04, hazardGain: 1.05, spatialFocusGain: 1.12)
            default:
                return SisterLoraProfile(sisterKey: "zoe", visualBias: 0.10, acousticBias: 0.10, hazardGain: 1.00, spatialFocusGain: 1.08)
            }
        }
    }

    /// Immutable snapshot returned on every Guided Vision frame evaluation.
    public struct FrameStepSnapshot: Equatable {
        public let timestampMs: Int64
        public let visualGate: Float
        public let acousticGate: Float
        public let safeProbability: Float
        public let instantHazard: Float
        public let smoothedHazardEma: Float
        public let hazardAlertActive: Bool
        public let dominantHazardTag: String
        public let recommendedAnalyzeFps: Float
        public let recommendedAnalyzeIntervalMs: Int64
        public let recommendedPreviewFps: Float
        public let smoothedRoi: NormalizedBox
        public let roiGiou: Float
        public let temporalFlux: Float
        public let ringFill: Int
        public let kvUtilization: Float
        public let stepMicros: Int64
        public let activeSisterKey: String

        /// Compact, zero-em-dash context tag appended to multimodal prompts.
        public func formatVisionMathTag() -> String {
            String(
                format: "[gv_math: vis=%d%% aud=%d%% safe=%d%% haz=%.2f(%@) fps=%.1f roi=%@ giou=%.2f sister=%@]",
                locale: ZoeGuidedVisionMathEngine.posixLocale,
                Int((visualGate * 100.0).rounded()),
                Int((acousticGate * 100.0).rounded()),
                Int((safeProbability * 100.0).rounded()),
                smoothedHazardEma,
                dominantHazardTag,
                recommendedAnalyzeFps,
                smoothedRoi.formatCompact(),
                roiGiou,
                activeSisterKey
            )
        }

        /// Compact HUD telemetry badge fragment with zero U+2014 em dashes.
        public func formatHudBadge() -> String {
            let visPct = Int((visualGate * 100.0).rounded())
            let audPct = Int((acousticGate * 100.0).rounded())
            if hazardAlertActive && dominantHazardTag != "safe" {
                return String(
                    format: "V%d/A%d · %@ %.1fHz",
                    locale: ZoeGuidedVisionMathEngine.posixLocale,
                    visPct,
                    audPct,
                    dominantHazardTag.replacingOccurrences(of: "_", with: " "),
                    recommendedAnalyzeFps
                )
            }
            return String(
                format: "V%d/A%d · %.1fHz",
                locale: ZoeGuidedVisionMathEngine.posixLocale,
                visPct,
                audPct,
                recommendedAnalyzeFps
            )
        }
    }

    // Precomputed orthogonal axial 2D RoPE sin/cos tables for 8x8 grid (dim = 8 -> quarter = 2)
    private static let quarterDim = patchEmbedDim / 4
    private static let ropeTables: (sinY: [Float], cosY: [Float], sinX: [Float], cosX: [Float]) = {
        let count = numPatches * quarterDim
        var sinY = [Float](repeating: 0, count: count)
        var cosY = [Float](repeating: 0, count: count)
        var sinX = [Float](repeating: 0, count: count)
        var cosX = [Float](repeating: 0, count: count)
        let halfDim = patchEmbedDim / 2
        var invFreq = [Float](repeating: 0, count: quarterDim)
        for j in 0..<quarterDim {
            invFreq[j] = Float(1.0 / pow(10000.0, Double(2 * j) / Double(halfDim)))
        }
        for y in 0..<gridDim {
            for x in 0..<gridDim {
                let patchIdx = y * gridDim + x
                for j in 0..<quarterDim {
                    let angleY = Double(y) * Double(invFreq[j])
                    let angleX = Double(x) * Double(invFreq[j])
                    let offset = patchIdx * quarterDim + j
                    sinY[offset] = Float(sin(angleY))
                    cosY[offset] = Float(cos(angleY))
                    sinX[offset] = Float(sin(angleX))
                    cosX[offset] = Float(cos(angleX))
                }
            }
        }
        return (sinY, cosY, sinX, cosX)
    }()

    @Published public private(set) var latestSnapshot: FrameStepSnapshot?

    private let stateLock = NSLock()
    private let ringBuffer = DescriptorRingBuffer(capacity: ZoeGuidedVisionMathEngine.ringCapacity)
    private let fifoContext = FifoContextWindow(maxEntries: ZoeGuidedVisionMathEngine.maxFifoContextEntries)

    private var scratchLuma = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.numPatches)
    private var scratchGrad = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.numPatches)
    private var scratchPatchVec = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.patchEmbedDim)
    private var scratchRoPeVec = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.patchEmbedDim)
    private var scratchQuery = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.patchEmbedDim)
    private var scratchPrevVec = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.patchEmbedDim)
    private var scratchSummary = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.patchEmbedDim)
    private var scratchAttnLogits = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.numPatches)
    private var scratchAttnWeights = [Float](repeating: 0, count: ZoeGuidedVisionMathEngine.numPatches)

    private var runningHazardEma: Float = 0.0
    private var hazardAlertActive = false
    private var currentRoi = NormalizedBox(cx: 0.5, cy: 0.5, w: 0.42, h: 0.36)
    private var activeProfile = SisterLoraProfile.forSister("zoe")
    private var latestAudioRms: Float = 0.0
    private var latestAudioFloor: Float = 0.04
    private var internalLatestSnapshot: FrameStepSnapshot?
    private var totalSteps: Int64 = 0
    private var totalStepMicros: Int64 = 0

    public init() {}

    public func reset() {
        stateLock.lock()
        ringBuffer.clear()
        fifoContext.clear()
        runningHazardEma = 0.0
        hazardAlertActive = false
        currentRoi = NormalizedBox(cx: 0.5, cy: 0.5, w: 0.42, h: 0.36)
        latestAudioRms = 0.0
        latestAudioFloor = 0.04
        internalLatestSnapshot = nil
        totalSteps = 0
        totalStepMicros = 0
        stateLock.unlock()

        publishSnapshot(nil)
    }

    public func setActiveSister(_ sisterKey: String?) {
        let profile = SisterLoraProfile.forSister(sisterKey)
        stateLock.lock()
        activeProfile = profile
        stateLock.unlock()
    }

    public func updateAudioTelemetry(normalizedVoiceRms: Float, ambientNoiseFloor: Float) {
        let cleanRms = Self.clamp01(normalizedVoiceRms)
        let cleanFloor = Self.clamp(ambientNoiseFloor, lo: 0.01, hi: 0.95)
        stateLock.lock()
        latestAudioRms = cleanRms
        latestAudioFloor = cleanFloor
        stateLock.unlock()
    }

    public func recordContextToken(_ compactSummary: String?) {
        fifoContext.append(compactSummary)
    }

    public func getLatestSnapshot() -> FrameStepSnapshot? {
        stateLock.lock()
        defer { stateLock.unlock() }
        return internalLatestSnapshot
    }

    public func averageStepMicros() -> Double {
        stateLock.lock()
        defer { stateLock.unlock() }
        return totalSteps == 0 ? 0.0 : Double(totalStepMicros) / Double(totalSteps)
    }

    // ==========================================================================
    // MATHEMATICAL PRIMITIVES (STATIC, DIRECTLY UNIT-TESTABLE)
    // ==========================================================================

    public static func rmsNorm(_ x: [Float], gamma: [Float]? = nil, eps: Float = 1e-5) -> [Float] {
        guard !x.isEmpty else { return [] }
        var out = x
        rmsNormInPlace(&out, gamma: gamma, eps: eps)
        return out
    }

    public static func rmsNormInPlace(_ x: inout [Float], gamma: [Float]? = nil, eps: Float = 1e-5) {
        guard !x.isEmpty else { return }
        var sumSq = 0.0
        for v in x where v.isFinite {
            sumSq += Double(v) * Double(v)
        }
        let invRms = Float(1.0 / sqrt(sumSq / Double(x.count) + Double(eps)))
        for i in 0..<x.count {
            let g: Float = (gamma != nil && i < gamma!.count) ? gamma![i] : 1.0
            let clean: Float = x[i].isFinite ? x[i] : 0.0
            x[i] = clean * invRms * g
        }
    }

    public static func applyOrthogonalAxial2DRoPE(_ src: [Float], gridY: Int, gridX: Int) -> [Float] {
        var dst = [Float](repeating: 0, count: patchEmbedDim)
        applyOrthogonalAxial2DRoPE(src, gridY: gridY, gridX: gridX, into: &dst)
        return dst
    }

    public static func applyOrthogonalAxial2DRoPE(
        _ src: [Float],
        gridY: Int,
        gridX: Int,
        into dst: inout [Float]
    ) {
        precondition(src.count == patchEmbedDim && dst.count == patchEmbedDim, "Expected patchEmbedDim=\(patchEmbedDim)")
        let y = max(0, min(gridDim - 1, gridY))
        let x = max(0, min(gridDim - 1, gridX))
        let base = (y * gridDim + x) * quarterDim

        for j in 0..<quarterDim {
            let sY = ropeTables.sinY[base + j]
            let cY = ropeTables.cosY[base + j]
            let u = src[j]
            let v = src[quarterDim + j]
            dst[j] = u * cY - v * sY
            dst[quarterDim + j] = v * cY + u * sY
        }
        let xOff = patchEmbedDim / 2
        for j in 0..<quarterDim {
            let sX = ropeTables.sinX[base + j]
            let cX = ropeTables.cosX[base + j]
            let u = src[xOff + j]
            let v = src[xOff + quarterDim + j]
            dst[xOff + j] = u * cX - v * sX
            dst[xOff + quarterDim + j] = v * cX + u * sX
        }
    }

    public static func computeDualSoftmaxGate(
        visualQuality01: Float,
        acousticQuality01: Float,
        visualBias: Float = 0,
        acousticBias: Float = 0
    ) -> (visual: Float, acoustic: Float) {
        let vq = clamp01(visualQuality01)
        let aq = clamp01(acousticQuality01)
        let lv = 2.6 * (vq - 0.5) + visualBias
        let la = 2.6 * (aq - 0.5) + acousticBias
        let m = max(lv, la)
        let ev = exp(Double(lv - m))
        let ea = exp(Double(la - m))
        let s = ev + ea
        return (Float(ev / s), Float(ea / s))
    }

    public static func quantizeAffineInt8(_ vec: [Float], timestampMs: Int64 = 0) -> QuantizedInt8Vector {
        guard !vec.isEmpty else {
            return QuantizedInt8Vector(qValues: [], scale: 1.0, zeroPoint: 0, timestampMs: timestampMs)
        }
        var minV = Float.infinity
        var maxV = -Float.infinity
        for v in vec {
            let c: Float = v.isFinite ? v : 0.0
            if c < minV { minV = c }
            if c > maxV { maxV = c }
        }
        minV = min(minV, 0.0)
        maxV = max(maxV, 0.0)
        let scale = max((maxV - minV) / 255.0, 1e-8)
        let zp = Int32(max(-128, min(127, Int((-128.0 - minV / scale).rounded()))))
        let q: [Int8] = vec.map { v in
            let c: Float = v.isFinite ? v : 0.0
            let qi = max(-128, min(127, Int((c / scale + Float(zp)).rounded())))
            return Int8(qi)
        }
        return QuantizedInt8Vector(qValues: q, scale: scale, zeroPoint: zp, timestampMs: timestampMs)
    }

    public static func dequantizeAffineInt8(_ qv: QuantizedInt8Vector?) -> [Float] {
        guard let qv, !qv.qValues.isEmpty else { return [] }
        var out = [Float](repeating: 0, count: qv.qValues.count)
        dequantizeAffineInt8Into(qv, into: &out)
        return out
    }

    public static func dequantizeAffineInt8Into(_ qv: QuantizedInt8Vector?, into out: inout [Float]) {
        guard !out.isEmpty else { return }
        guard let qv else {
            for i in 0..<out.count {
                out[i] = 0.0
            }
            return
        }
        let len = min(qv.qValues.count, out.count)
        let zp = Float(qv.zeroPoint)
        for i in 0..<len {
            out[i] = (Float(qv.qValues[i]) - zp) * qv.scale
        }
        for i in len..<out.count {
            out[i] = 0.0
        }
    }

    public static func computeGiou(_ a: NormalizedBox, _ b: NormalizedBox) -> Float {
        let interW = max(0, min(a.right, b.right) - max(a.left, b.left))
        let interH = max(0, min(a.bottom, b.bottom) - max(a.top, b.top))
        let interArea = interW * interH
        let areaA = max(0, a.right - a.left) * max(0, a.bottom - a.top)
        let areaB = max(0, b.right - b.left) * max(0, b.bottom - b.top)
        let union = max(1e-7, areaA + areaB - interArea)
        let iou = interArea / union
        let encW = max(0, max(a.right, b.right) - min(a.left, b.left))
        let encH = max(0, max(a.bottom, b.bottom) - min(a.top, b.top))
        let encArea = max(1e-7, encW * encH)
        return clamp(iou - (encArea - union) / encArea, lo: -1, hi: 1)
    }

    public static func cosineDistance01(_ a: [Float], _ b: [Float]) -> Float {
        guard !a.isEmpty, a.count == b.count else { return 0.0 }
        var dot = 0.0
        var na = 0.0
        var nb = 0.0
        for i in 0..<a.count {
            let av = Double(a[i])
            let bv = Double(b[i])
            dot += av * bv
            na += av * av
            nb += bv * bv
        }
        let denom = sqrt(na * nb)
        if denom < 1e-9 { return 0.0 }
        let cosVal = max(-1.0, min(1.0, dot / denom))
        return clamp01(Float((1.0 - cosVal) * 0.5))
    }

    /// Strictly clamped Adaptive FPS calculation (unified 0.70 * hazard + 0.30 * motion urgency).
    public static func computeAdaptiveFps(
        smoothedHazard01: Float,
        motionDelta01: Float,
        minFps: Float = minAnalyzeFps,
        baseFps: Float = baseAnalyzeFps,
        maxFps: Float = maxAnalyzeFps
    ) -> Float {
        let urgency = clamp01(0.70 * clamp01(smoothedHazard01) + 0.30 * clamp01(motionDelta01))
        let fps: Float
        if urgency <= 0.15 {
            fps = minFps + (urgency / 0.15) * (baseFps - minFps)
        } else {
            fps = baseFps + ((urgency - 0.15) / 0.85) * (maxFps - baseFps)
        }
        return clamp(fps, lo: minFps, hi: maxFps)
    }

    // ==========================================================================
    // STATEFUL FRAME PIPELINE
    // ==========================================================================

    @discardableResult
    public func processFrame(
        lumaThumb8x8: [UInt8],
        gyroStability01: Float,
        gyroAngularDegPerSec: Float,
        sceneDelta01: Float,
        nowMs: Int64 = Int64(Date().timeIntervalSince1970 * 1000.0)
    ) -> FrameStepSnapshot {
        let t0Ns = DispatchTime.now().uptimeNanoseconds

        stateLock.lock()
        let prof = activeProfile

        // 1. Extract normalized 8x8 luminance & spatial gradient energy
        var meanLuma: Float = 0.0
        var meanGrad: Float = 0.0
        let validThumb = lumaThumb8x8.count == Self.numPatches
        for i in 0..<Self.numPatches {
            let l: Float = validThumb ? (Float(lumaThumb8x8[i]) / 255.0) : 0.5
            scratchLuma[i] = l
            meanLuma += l
        }
        meanLuma /= Float(Self.numPatches)

        for y in 0..<Self.gridDim {
            for x in 0..<Self.gridDim {
                let idx = y * Self.gridDim + x
                let left = scratchLuma[y * Self.gridDim + max(0, x - 1)]
                let right = scratchLuma[y * Self.gridDim + min(Self.gridDim - 1, x + 1)]
                let up = scratchLuma[max(0, y - 1) * Self.gridDim + x]
                let down = scratchLuma[min(Self.gridDim - 1, y + 1) * Self.gridDim + x]
                let gx = right - left
                let gy = down - up
                let g = sqrt(gx * gx + gy * gy)
                scratchGrad[idx] = g
                meanGrad += g
            }
        }
        meanGrad /= Float(Self.numPatches)

        // 2. Build temporal query vector from previous INT8 RingBuffer entry (or neutral prior)
        let prevQuant = ringBuffer.latest()
        if let prevQuant {
            Self.dequantizeAffineInt8Into(prevQuant, into: &scratchPrevVec)
            let copyCount = min(prevQuant.qValues.count, Self.patchEmbedDim)
            for k in 0..<copyCount {
                scratchQuery[k] = scratchPrevVec[k]
            }
        } else {
            for k in 0..<Self.patchEmbedDim {
                scratchQuery[k] = 0.25
            }
            scratchQuery[1] = 0.65 * prof.spatialFocusGain
        }
        Self.rmsNormInPlace(&scratchQuery, gamma: nil, eps: 1e-5)

        // 3. Encode each 8x8 patch -> RMSNorm -> Orthogonal Axial 2D RoPE -> Scaled Dot-Product Attention
        let invSqrtD = Float(1.0 / sqrt(Double(Self.patchEmbedDim)))
        for k in 0..<Self.patchEmbedDim {
            scratchSummary[k] = 0.0
        }
        var maxAttnLogit = -Float.infinity
        let cleanSceneDelta = Self.clamp01(sceneDelta01)

        for y in 0..<Self.gridDim {
            for x in 0..<Self.gridDim {
                let idx = y * Self.gridDim + x
                let l = scratchLuma[idx]
                let g = scratchGrad[idx]
                let nx = (Float(x) + 0.5) / Float(Self.gridDim) - 0.5
                let ny = (Float(y) + 0.5) / Float(Self.gridDim) - 0.5
                let centerDist = hypot(nx, ny)

                scratchPatchVec[0] = l - meanLuma
                scratchPatchVec[1] = g * 2.5 * prof.spatialFocusGain
                scratchPatchVec[2] = l
                scratchPatchVec[3] = 1.0 - centerDist
                scratchPatchVec[4] = nx
                scratchPatchVec[5] = ny
                scratchPatchVec[6] = g * (1.0 - centerDist)
                scratchPatchVec[7] = cleanSceneDelta

                Self.rmsNormInPlace(&scratchPatchVec, gamma: nil, eps: 1e-5)
                Self.applyOrthogonalAxial2DRoPE(scratchPatchVec, gridY: y, gridX: x, into: &scratchRoPeVec)

                var dot: Float = 0.0
                for k in 0..<Self.patchEmbedDim {
                    dot += scratchQuery[k] * scratchRoPeVec[k]
                    scratchSummary[k] += scratchRoPeVec[k] * (1.0 / Float(Self.numPatches))
                }
                let score = dot * invSqrtD + 2.2 * g * prof.spatialFocusGain
                scratchAttnLogits[idx] = score
                if score > maxAttnLogit {
                    maxAttnLogit = score
                }
            }
        }

        // Softmax over 64 spatial patches -> attention-weighted ROI [cx, cy, w, h]
        var expSum = 0.0
        for i in 0..<Self.numPatches {
            let e = exp(Double(scratchAttnLogits[i] - maxAttnLogit))
            scratchAttnWeights[i] = Float(e)
            expSum += e
        }
        let safeExpSum = max(1e-9, expSum)
        var roiCx: Float = 0.0
        var roiCy: Float = 0.0
        for y in 0..<Self.gridDim {
            for x in 0..<Self.gridDim {
                let idx = y * Self.gridDim + x
                let w = Float(Double(scratchAttnWeights[idx]) / safeExpSum)
                scratchAttnWeights[idx] = w
                roiCx += w * ((Float(x) + 0.5) / Float(Self.gridDim))
                roiCy += w * ((Float(y) + 0.5) / Float(Self.gridDim))
            }
        }
        var varX: Float = 0.0
        var varY: Float = 0.0
        for y in 0..<Self.gridDim {
            for x in 0..<Self.gridDim {
                let idx = y * Self.gridDim + x
                let w = scratchAttnWeights[idx]
                let dx = ((Float(x) + 0.5) / Float(Self.gridDim)) - roiCx
                let dy = ((Float(y) + 0.5) / Float(Self.gridDim)) - roiCy
                varX += w * dx * dx
                varY += w * dy * dy
            }
        }
        let rawRoi = NormalizedBox(
            cx: roiCx,
            cy: roiCy,
            w: Self.clamp(Float(2.6 * sqrt(Double(max(1e-4, varX)))), lo: 0.16, hi: 0.78),
            h: Self.clamp(Float(2.6 * sqrt(Double(max(1e-4, varY)))), lo: 0.16, hi: 0.78)
        )

        // 4. Smooth ROI with EMA & measure GIoU continuity
        let giou = Self.computeGiou(currentRoi, rawRoi)
        currentRoi = NormalizedBox(
            cx: Self.bboxEmaAlpha * rawRoi.cx + (1.0 - Self.bboxEmaAlpha) * currentRoi.cx,
            cy: Self.bboxEmaAlpha * rawRoi.cy + (1.0 - Self.bboxEmaAlpha) * currentRoi.cy,
            w: Self.bboxEmaAlpha * rawRoi.w + (1.0 - Self.bboxEmaAlpha) * currentRoi.w,
            h: Self.bboxEmaAlpha * rawRoi.h + (1.0 - Self.bboxEmaAlpha) * currentRoi.h
        )

        // 5. INT8 quantize global RoPE frame summary -> push into RingBuffer & compute temporal flux
        Self.rmsNormInPlace(&scratchSummary, gamma: nil, eps: 1e-5)
        var temporalFlux: Float = 0.0
        if prevQuant != nil {
            temporalFlux = Self.cosineDistance01(scratchPrevVec, scratchSummary)
        }
        ringBuffer.push(Self.quantizeAffineInt8(scratchSummary, timestampMs: nowMs))

        // 6. Dual-Softmax Modality Gating (0.35 / 0.30 / 0.35 Visual quality vs. Acoustic SNR quality)
        let lumaQuality = 1.0 - Self.clamp01(abs(meanLuma - 0.48) * 2.1)
        let sharpnessQuality = Self.clamp01(meanGrad * 5.2)
        let imuQuality = Self.clamp01(gyroStability01)
        let visualQuality = Self.clamp01(0.35 * lumaQuality + 0.30 * sharpnessQuality + 0.35 * imuQuality)

        let snrRatio = latestAudioRms / max(0.01, latestAudioFloor)
        let acousticQuality = Self.clamp01(
            0.35 + 0.45 * Self.clamp01((snrRatio - 0.8) / 3.0) + 0.20 * (1.0 - latestAudioFloor)
        )
        let gates = Self.computeDualSoftmaxGate(
            visualQuality01: visualQuality,
            acousticQuality01: acousticQuality,
            visualBias: prof.visualBias,
            acousticBias: prof.acousticBias
        )

        // 7. Canonical Safety Probe (Class 0 = safe; Classes 1..4 = blur, dark, glare, scene_surge)
        let pBlur = Self.clamp01((gyroAngularDegPerSec - 28.0) / 72.0) * prof.hazardGain
        let pDark = Self.clamp01((0.11 - meanLuma) / 0.11) * prof.hazardGain
        let pGlare = Self.clamp01((meanLuma - 0.90) / 0.10) * prof.hazardGain
        let pSurge = Self.clamp01((max(cleanSceneDelta, temporalFlux) - 0.38) / 0.45) * prof.hazardGain

        let rawHazardScores: [Float] = [
            Self.clamp01(pBlur),
            Self.clamp01(pDark),
            Self.clamp01(pGlare),
            Self.clamp01(pSurge),
        ]
        let hazardNames = ["motion_blur", "dark_occlusion", "glare", "scene_surge"]
        var peakHazard: Float = 0.0
        var dominantTag = "safe"
        for i in 0..<rawHazardScores.count {
            if rawHazardScores[i] > peakHazard {
                peakHazard = rawHazardScores[i]
                dominantTag = hazardNames[i]
            }
        }
        if peakHazard < 0.25 {
            dominantTag = "safe"
        }
        let safeProb = Self.clamp01(1.0 - peakHazard)

        // 8. EMA Temporal Hazard Accumulator with hysteresis
        runningHazardEma = Self.hazardEmaAlpha * peakHazard + (1.0 - Self.hazardEmaAlpha) * runningHazardEma
        if !hazardAlertActive && runningHazardEma >= Self.hazardEnterThreshold {
            hazardAlertActive = true
        } else if hazardAlertActive && runningHazardEma <= Self.hazardExitThreshold {
            hazardAlertActive = false
        }

        // 9. Strictly Clamped Adaptive FPS & Analysis Cadence
        let combinedMotion = Self.clamp01(0.6 * cleanSceneDelta + 0.4 * temporalFlux)
        let adaptAnalyzeFps = Self.computeAdaptiveFps(
            smoothedHazard01: runningHazardEma,
            motionDelta01: combinedMotion,
            minFps: Self.minAnalyzeFps,
            baseFps: Self.baseAnalyzeFps,
            maxFps: Self.maxAnalyzeFps
        )
        let adaptIntervalMs = max(Int64(350), min(Int64(2_200), Int64((1000.0 / adaptAnalyzeFps).rounded())))
        let adaptPreviewFps = Self.computeAdaptiveFps(
            smoothedHazard01: runningHazardEma,
            motionDelta01: combinedMotion,
            minFps: Self.minPreviewFps,
            baseFps: Self.basePreviewFps,
            maxFps: Self.maxPreviewFps
        )

        let elapsedNs = DispatchTime.now().uptimeNanoseconds &- t0Ns
        let stepMicros = max(Int64(1), Int64(elapsedNs / 1_000))
        totalSteps += 1
        totalStepMicros += stepMicros

        let snap = FrameStepSnapshot(
            timestampMs: nowMs,
            visualGate: gates.visual,
            acousticGate: gates.acoustic,
            safeProbability: safeProb,
            instantHazard: peakHazard,
            smoothedHazardEma: runningHazardEma,
            hazardAlertActive: hazardAlertActive,
            dominantHazardTag: dominantTag,
            recommendedAnalyzeFps: adaptAnalyzeFps,
            recommendedAnalyzeIntervalMs: adaptIntervalMs,
            recommendedPreviewFps: adaptPreviewFps,
            smoothedRoi: currentRoi,
            roiGiou: giou,
            temporalFlux: temporalFlux,
            ringFill: ringBuffer.size(),
            kvUtilization: fifoContext.utilization(),
            stepMicros: stepMicros,
            activeSisterKey: prof.sisterKey
        )
        internalLatestSnapshot = snap
        stateLock.unlock()

        publishSnapshot(snap)
        return snap
    }

    @discardableResult
    public func refineExternalBoundingBox(cx: Float, cy: Float, w: Float, h: Float) -> NormalizedBox {
        let incoming = NormalizedBox(cx: cx, cy: cy, w: w, h: h)
        stateLock.lock()
        currentRoi = NormalizedBox(
            cx: 0.55 * incoming.cx + 0.45 * currentRoi.cx,
            cy: 0.55 * incoming.cy + 0.45 * currentRoi.cy,
            w: 0.55 * incoming.w + 0.45 * currentRoi.w,
            h: 0.55 * incoming.h + 0.45 * currentRoi.h
        )
        let updated = currentRoi
        stateLock.unlock()
        return updated
    }

    private func publishSnapshot(_ snap: FrameStepSnapshot?) {
        if Thread.isMainThread {
            latestSnapshot = snap
        } else {
            DispatchQueue.main.async { [weak self] in
                self?.latestSnapshot = snap
            }
        }
    }

    private static func clamp01(_ v: Float) -> Float {
        clamp(v, lo: 0, hi: 1)
    }

    private static func clamp(_ v: Float, lo: Float, hi: Float) -> Float {
        guard v.isFinite else { return lo }
        return max(lo, min(hi, v))
    }
}
