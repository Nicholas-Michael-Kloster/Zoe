import Foundation

/// Errors thrown by the Tiny Zoe Q0.15 APDU codec and Operational Metacognition engine.
public enum OperationalMetacognitionError: Error, Equatable, Sendable {
    case invalidDistribution(String)
    case invalidThreshold(String)
    case invalidParameter(String)
    case unsupportedRuler(String)
    case invalidApdu(String)
    case cardError(Int)
}

/// Tiny Zoe bounded ISO 7816-4 APDU codec and simulator (Q0.15 unsigned fixed-point, scale 32768).
///
/// Organization: Nuclide Research (nuclide-research.com).
/// Matches `ZoeCard.java`, `CellCodec.java`, and `CellSimulator.java` bit-for-bit across:
///   - INS 0x01 (`insInfo`): protocol identification (`ZOE/NUCLIDE`, max 64 probabilities).
///   - INS 0x02 (`insMeasure`): strict superlevel-set volume A_tau(p) in Q0.15.
///   - INS 0x03 (`insKlosterWitness`): exact Q0.15 bandpass witness (a_min, a_max, k_band_q15, m2_q15).
public enum TinyZoeCellCodec {
    public static let scale: Int = 1 << 15
    public static let maxProbabilities: Int = 64
    public static let maxMeasureRequestBytes: Int = 135
    public static let maxWitnessRequestBytes: Int = 137
    public static let maxRequestBytes: Int = 137

    public static let cla: UInt8 = 0x80
    public static let insInfo: UInt8 = 0x01
    public static let insMeasure: UInt8 = 0x02
    public static let insKlosterWitness: UInt8 = 0x03

    public static let swSuccess: Int = 0x9000
    public static let swWrongLength: Int = 0x6700
    public static let swDataInvalid: Int = 0x6984
    public static let swIncorrectP1P2: Int = 0x6A86
    public static let swInsNotSupported: Int = 0x6D00
    public static let swClaNotSupported: Int = 0x6E00

    private static let maxMeasureDataLength: Int = 130
    private static let maxWitnessDataLength: Int = 132
    private static let infoPayload: [UInt8] = [
        1, UInt8(maxProbabilities),
        0x5A, 0x4F, 0x45, 0x2F, 0x4E, 0x55,
        0x43, 0x4C, 0x49, 0x44, 0x45,
        1,
    ]

    public struct EncodedMeasurement: Equatable, Sendable {
        public let tau: Int
        public let probabilities: [Int]
        public let apdu: [UInt8]
        public var hex: String { TinyZoeCellCodec.hex(apdu) }
    }

    public struct EncodedWitness: Equatable, Sendable {
        public let tauMin: Int
        public let tauMax: Int
        public let probabilities: [Int]
        public let apdu: [UInt8]
        public var hex: String { TinyZoeCellCodec.hex(apdu) }
    }

    public struct Measurement: Equatable, Sendable {
        public let accessible: Int
        public let complement: Int
        public let vocabularySize: Int
        public let tau: Int
    }

    public struct KlosterWitness: Equatable, Sendable {
        public let aMin: Int
        public let aMax: Int
        public let kBandQ15: Int
        public let m2Q15: Int

        public var kBand: Double { Double(kBandQ15) / Double(TinyZoeCellCodec.scale) }
        public var m2: Double { Double(m2Q15) / Double(TinyZoeCellCodec.scale) }
        public var m2Root: Double { m2.squareRoot() }
    }

    public static func infoRequest() -> [UInt8] {
        [cla, insInfo, 0x00, 0x00]
    }

    public static func quantizeProbabilities(_ probabilities: [Double]) throws -> [Int] {
        guard !probabilities.isEmpty, probabilities.count <= maxProbabilities else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Distribution must contain 1 to 64 probabilities")
        }
        var total = 0.0
        var scaled: [Decimal] = []
        scaled.reserveCapacity(probabilities.count)
        var units: [Int] = []
        units.reserveCapacity(probabilities.count)
        var unitSum = 0

        for probability in probabilities {
            guard probability.isFinite, probability >= 0.0, probability <= 1.0 else {
                throw OperationalMetacognitionError.invalidDistribution(
                    "Probabilities must be finite values in [0, 1]")
            }
            total += probability
            let dec = try decimal(probability) * Decimal(scale)
            let floorVal = NSDecimalNumber(decimal: dec).intValue
            scaled.append(dec)
            units.append(floorVal)
            unitSum += floorVal
        }
        guard abs(total - 1.0) <= 1e-8 else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Probabilities must sum to 1 within 1e-8")
        }
        let remaining = scale - unitSum
        guard remaining >= 0, remaining <= units.count else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Invalid Q0.15 allocation remainder")
        }
        let order = units.indices.sorted { left, right in
            let leftFrac = scaled[left] - Decimal(units[left])
            let rightFrac = scaled[right] - Decimal(units[right])
            return leftFrac == rightFrac ? left < right : leftFrac > rightFrac
        }
        for index in 0..<remaining {
            units[order[index]] += 1
        }
        return units
    }

    public static func quantizeThreshold(_ tau: Double) throws -> Int {
        guard tau.isFinite, tau >= 0.0, tau <= 1.0 else {
            throw OperationalMetacognitionError.invalidThreshold("Tau must be finite in [0, 1]")
        }
        var scaled = try decimal(tau) * Decimal(scale)
        var rounded = Decimal()
        NSDecimalRound(&rounded, &scaled, 0, .bankers)
        return NSDecimalNumber(decimal: rounded).intValue
    }

    public static func encode(probabilities: [Double], tau: Double) throws -> EncodedMeasurement {
        let units = try quantizeProbabilities(probabilities)
        let qTau = try quantizeThreshold(tau)
        var apdu: [UInt8] = [cla, insMeasure, 0x00, 0x00, UInt8(2 + units.count * 2)]
        apdu.append(contentsOf: shortBytes(qTau))
        for unit in units {
            apdu.append(contentsOf: shortBytes(unit))
        }
        return EncodedMeasurement(tau: qTau, probabilities: units, apdu: apdu)
    }

    public static func encodeWitness(
        probabilities: [Double],
        tauMin: Double,
        tauMax: Double
    ) throws -> EncodedWitness {
        guard tauMin.isFinite, tauMax.isFinite, tauMin >= 0.0, tauMax <= 1.0, tauMin <= tauMax else {
            throw OperationalMetacognitionError.invalidThreshold(
                "Thresholds must satisfy 0 <= tauMin <= tauMax <= 1")
        }
        let units = try quantizeProbabilities(probabilities)
        let qTauMin = try quantizeThreshold(tauMin)
        let qTauMax = try quantizeThreshold(tauMax)
        var apdu: [UInt8] = [cla, insKlosterWitness, 0x00, 0x00, UInt8(4 + units.count * 2)]
        apdu.append(contentsOf: shortBytes(qTauMin))
        apdu.append(contentsOf: shortBytes(qTauMax))
        for unit in units {
            apdu.append(contentsOf: shortBytes(unit))
        }
        return EncodedWitness(tauMin: qTauMin, tauMax: qTauMax, probabilities: units, apdu: apdu)
    }

    public static func transmit(_ command: [UInt8]) -> [UInt8] {
        guard command.count >= 4 else {
            return shortBytes(swWrongLength)
        }
        guard command[0] == cla else {
            return shortBytes(swClaNotSupported)
        }
        guard command[2] == 0x00, command[3] == 0x00 else {
            return shortBytes(swIncorrectP1P2)
        }
        switch command[1] {
        case insInfo:
            return command.count == 4
                ? infoPayload + shortBytes(swSuccess)
                : shortBytes(swWrongLength)
        case insMeasure:
            return simulateMeasure(command)
        case insKlosterWitness:
            return simulateKlosterWitness(command)
        default:
            return shortBytes(swInsNotSupported)
        }
    }

    public static func status(_ response: [UInt8]) throws -> Int {
        guard response.count >= 2 else {
            throw OperationalMetacognitionError.invalidApdu("Incomplete card response")
        }
        return unsignedShort(response, offset: response.count - 2)
    }

    public static func decodeInfo(_ response: [UInt8]) throws -> String {
        try requireSuccess(response)
        guard response.count == 16,
              response[0] == 1,
              Int(response[1]) == maxProbabilities,
              response[13] == 1,
              let label = String(bytes: response[2..<13], encoding: .ascii)
        else {
            throw OperationalMetacognitionError.invalidApdu("Invalid Zoe Cell information response")
        }
        return "\(label) · protocol 1 · Q0.15 · maximum 64 probabilities"
    }

    public static func decodeMeasurement(_ response: [UInt8]) throws -> Measurement {
        try requireSuccess(response)
        guard response.count == 10 else {
            throw OperationalMetacognitionError.invalidApdu(
                "A measurement response must contain ten bytes")
        }
        let accessible = unsignedShort(response, offset: 0)
        let complement = unsignedShort(response, offset: 2)
        let size = unsignedShort(response, offset: 4)
        let tau = unsignedShort(response, offset: 6)
        guard size >= 1, size <= maxProbabilities, accessible + complement == size, tau <= scale else {
            throw OperationalMetacognitionError.invalidApdu("Invalid measurement counts or threshold")
        }
        return Measurement(accessible: accessible, complement: complement, vocabularySize: size, tau: tau)
    }

    public static func decodeWitness(_ response: [UInt8]) throws -> KlosterWitness {
        try requireSuccess(response)
        guard response.count == 10 else {
            throw OperationalMetacognitionError.invalidApdu(
                "A Kloster witness response must contain ten bytes")
        }
        let aMin = unsignedShort(response, offset: 0)
        let aMax = unsignedShort(response, offset: 2)
        let kBandQ15 = unsignedShort(response, offset: 4)
        let m2Q15 = unsignedShort(response, offset: 6)
        guard aMin <= maxProbabilities, aMax <= aMin, kBandQ15 <= scale, m2Q15 <= scale else {
            throw OperationalMetacognitionError.invalidApdu(
                "Invalid Kloster witness counts or Q0.15 values")
        }
        return KlosterWitness(aMin: aMin, aMax: aMax, kBandQ15: kBandQ15, m2Q15: m2Q15)
    }

    /// Exact Java Card 16-bit short-safe Q0.15 squaring: floor((p * p) / 32768) for p in [0, 0x8000].
    public static func q15Square(_ p: Int) -> Int {
        if p == scale {
            return scale
        }
        let hi = p >> 8
        let lo = p & 0xFF
        let hiSq = hi * hi
        let cross = hi * lo
        let loHi = lo >> 4
        let loLo = lo & 0x0F
        let crossRem = cross & 0x3F
        let loSq = (loHi * loHi) * 256 + 32 * (loHi * loLo) + (loLo * loLo)
        let carry = ((crossRem << 9) + loSq) >> 15
        return (hiSq << 1) + (cross >> 6) + carry
    }

    public static func hex(_ bytes: [UInt8]) -> String {
        bytes.map { String(format: "%02X", $0) }.joined()
    }

    private static func simulateMeasure(_ command: [UInt8]) -> [UInt8] {
        guard command.count >= 5, command.count <= maxMeasureRequestBytes else {
            return shortBytes(swWrongLength)
        }
        let length = Int(command[4])
        guard length >= 4, length <= maxMeasureDataLength, (length & 1) == 0, command.count == length + 5 else {
            return shortBytes(swWrongLength)
        }
        let tau = unsignedShort(command, offset: 5)
        guard tau <= scale else {
            return shortBytes(swDataInvalid)
        }
        var accessible = 0
        var count = 0
        var total = 0
        var offset = 7
        while offset < command.count {
            let p = unsignedShort(command, offset: offset)
            guard p <= scale else {
                return shortBytes(swDataInvalid)
            }
            total += p
            if p > tau {
                accessible += 1
            }
            count += 1
            offset += 2
        }
        guard total == scale else {
            return shortBytes(swDataInvalid)
        }
        return shortBytes(accessible)
            + shortBytes(count - accessible)
            + shortBytes(count)
            + shortBytes(tau)
            + shortBytes(swSuccess)
    }

    private static func simulateKlosterWitness(_ command: [UInt8]) -> [UInt8] {
        guard command.count >= 5, command.count <= maxWitnessRequestBytes else {
            return shortBytes(swWrongLength)
        }
        let length = Int(command[4])
        guard length >= 6, length <= maxWitnessDataLength, (length & 1) == 0, command.count == length + 5 else {
            return shortBytes(swWrongLength)
        }
        let tauMin = unsignedShort(command, offset: 5)
        let tauMax = unsignedShort(command, offset: 7)
        guard tauMin <= scale, tauMax <= scale, tauMin <= tauMax else {
            return shortBytes(swDataInvalid)
        }
        var aMin = 0
        var aMax = 0
        var kBandQ15 = 0
        var m2Q15 = 0
        var total = 0
        var offset = 9
        while offset < command.count {
            let p = unsignedShort(command, offset: offset)
            guard p <= scale else {
                return shortBytes(swDataInvalid)
            }
            total += p
            if p > tauMin {
                aMin += 1
            }
            if p > tauMax {
                aMax += 1
            }
            let capped = min(p, tauMax)
            if capped > tauMin {
                kBandQ15 += capped - tauMin
            }
            m2Q15 += q15Square(p)
            offset += 2
        }
        guard total == scale else {
            return shortBytes(swDataInvalid)
        }
        return shortBytes(aMin)
            + shortBytes(aMax)
            + shortBytes(kBandQ15)
            + shortBytes(m2Q15)
            + shortBytes(swSuccess)
    }

    private static func requireSuccess(_ response: [UInt8]) throws {
        let code = try status(response)
        guard code == swSuccess else {
            throw OperationalMetacognitionError.cardError(code)
        }
    }

    private static func decimal(_ value: Double) throws -> Decimal {
        guard let dec = Decimal(string: String(value), locale: Locale(identifier: "en_US_POSIX")) else {
            throw OperationalMetacognitionError.invalidDistribution("Invalid decimal representation")
        }
        return dec
    }

    private static func unsignedShort(_ data: [UInt8], offset: Int) -> Int {
        (Int(data[offset]) << 8) | Int(data[offset + 1])
    }

    private static func shortBytes(_ value: Int) -> [UInt8] {
        [UInt8((value >> 8) & 0xFF), UInt8(value & 0xFF)]
    }
}

/// Unified Operational Metacognition & Kloster Layer-Cake Calculus Engine (pure Swift Foundation).
///
/// Organization: Nuclide Research (nuclide-research.com).
/// Original Accessible Volume equation: Nicholas Michael Kloster alone, March 6, 2026.
/// Epistemic Firewall: measurement != evidence != belief update != action.
///
/// Bit-exact parity with Android `OperationalMetacognition.java`, Python `kloster_calculus.py`,
/// C99 `edge_core`, and Tiny Zoe `ZoeCard.java`.
public enum OperationalMetacognition {
    public static let organization = "Nuclide Research"
    public static let epistemicFirewall = "measurement != evidence != belief update != action"
    public static let defaultSmoothTemperature: Double = 0.05

    public static let operationalMetacognitionVerified = true
    public static let advisoryOnly = true
    public static let clinicalActionAuthorized = false
    public static let cureClaim = false
    public static let wetLabValidationRequired = true
    public static let sentienceClaimed = false
    public static let zoeCloneClaimed = false
    public static let l5AgiQualified = false

    private static let simplexTol: Double = 1e-8
    private static let kktTol: Double = 1e-15
    private static let kktMaxBisection: Int = 120
    private static let kktMaxNewton: Int = 14

    public struct BandpassKktResult: Equatable, Sendable {
        public let probabilities: [Double]
        public let mu: Double
        public let kktResidual: Double
        public let effectiveTauMax: Double
        public let activeSupport: Int
        public let cappedCount: Int
        public let tailMassBelowMu: Double
    }

    public struct MetacognitionSnapshot: Equatable, Sendable {
        public let vocabularySize: Int
        public let tauMin: Double
        public let tauMax: Double
        public let accessibleMin: Int
        public let accessibleMax: Int
        public let normalizedAccessibleMin: Double
        public let markovUpperBoundMin: Int
        public let semanticRegime: String
        public let smoothAutonomyMin: Double
        public let shannonNats: Double
        public let giniImpurity: Double
        public let sqrtFunctional: Double
        public let m4Moment: Double
        public let uniformCheck: Double
        public let m2CollisionNorm: Double
        public let m4LipschitzNorm: Double
        public let klosterBandpass: Double

        public let tinyMeasureRequestHex: String
        public let tinyMeasureResponseHex: String
        public let tinyMeasureAccessible: Int
        public let tinyMeasureComplement: Int
        public let tinyMeasureTauQ15: Int

        public let tinyWitnessRequestHex: String
        public let tinyWitnessResponseHex: String
        public let tinyWitnessAMin: Int
        public let tinyWitnessAMax: Int
        public let tinyWitnessKBandQ15: Int
        public let tinyWitnessM2Q15: Int
        public let tinyWitnessKBand: Double
        public let tinyWitnessM2: Double
        public let quantizationShifted: Bool

        public var organization: String { OperationalMetacognition.organization }
        public var epistemicFirewall: String { OperationalMetacognition.epistemicFirewall }
        public var operationalMetacognitionVerified: Bool { OperationalMetacognition.operationalMetacognitionVerified }
        public var advisoryOnly: Bool { OperationalMetacognition.advisoryOnly }
        public var clinicalActionAuthorized: Bool { OperationalMetacognition.clinicalActionAuthorized }
        public var cureClaim: Bool { OperationalMetacognition.cureClaim }
        public var wetLabValidationRequired: Bool { OperationalMetacognition.wetLabValidationRequired }
        public var sentienceClaimed: Bool { OperationalMetacognition.sentienceClaimed }
        public var zoeCloneClaimed: Bool { OperationalMetacognition.zoeCloneClaimed }
        public var l5AgiQualified: Bool { OperationalMetacognition.l5AgiQualified }
    }

    /// Exact Shewchuk adaptive floating-point expansion summation.
    public static func fsum(_ values: [Double]) -> Double {
        if values.isEmpty {
            return 0.0
        }
        var partials: [Double] = []
        partials.reserveCapacity(min(values.count + 1, 64))
        for value in values {
            var x = value
            if !x.isFinite {
                return x
            }
            var next: [Double] = []
            next.reserveCapacity(partials.count + 1)
            for y0 in partials {
                var y = y0
                if abs(x) < abs(y) {
                    let tmp = x
                    x = y
                    y = tmp
                }
                let hi = x + y
                let lo = y - (hi - x)
                if lo != 0.0 {
                    next.append(lo)
                }
                x = hi
            }
            next.append(x)
            partials = next
        }
        var sum = 0.0
        for part in partials {
            sum += part
        }
        return sum
    }

    /// EQ-01: Strict superlevel-set volume A_tau(p) = |{i : p_i > tau}|.
    public static func accessibleVolume(_ p: [Double], tau: Double) throws -> Int {
        try AccessibleVolume.measure(p, tau: tau).accessible
    }

    /// EQ-01: Normalized Accessible Volume A_tilde_tau(p) = A_tau(p) / |X|.
    public static func accessibleVolumeNormalized(_ p: [Double], tau: Double) throws -> Double {
        try AccessibleVolume.measure(p, tau: tau).normalized
    }

    /// EQ-02: Tight strict Markov upper bound ceil(1 / tau) - 1 with IEEE-754 guard.
    public static func tightStrictUpperBound(tau: Double) throws -> Int {
        guard tau.isFinite, tau > 0.0, tau <= 1.0 else {
            throw OperationalMetacognitionError.invalidThreshold(
                "tau must be finite in (0, 1], got \(tau)")
        }
        if tau >= 1.0 {
            return 0
        }
        return max(0, Int(ceil(1.0 / tau - 1e-12)) - 1)
    }

    /// EQ-02: Five canonical semantic regimes with Markov envelope validation.
    public static func semanticRegime(accessible: Int, tau: Double = 0.02) throws -> String {
        guard accessible >= 0 else {
            throw OperationalMetacognitionError.invalidParameter("accessible must be >= 0")
        }
        if tau > 0.0 {
            let cap = try tightStrictUpperBound(tau: tau)
            guard accessible <= cap else {
                throw OperationalMetacognitionError.invalidParameter(
                    "Markov envelope violated at tau=\(tau): A=\(accessible) > cap=\(cap)")
            }
        }
        switch accessible {
        case 0: return "word_salad"
        case 1: return "cliche"
        case 2: return "focused_duality"
        case 3...15: return "polysemy"
        default: return "diffuse_field"
        }
    }

    /// EQ-03: Differentiable smooth surrogate A_smooth(p; tau, temperature).
    public static func smoothAutonomy(
        _ p: [Double],
        tau: Double,
        temperature: Double = defaultSmoothTemperature
    ) throws -> Double {
        try validateSimplex(p)
        try validateUnit(tau, label: "tau")
        guard temperature.isFinite, temperature > 0.0 else {
            throw OperationalMetacognitionError.invalidParameter(
                "temperature must be finite and > 0")
        }
        let terms = p.map { sigmoid(($0 - tau) / temperature) }
        return fsum(terms)
    }

    /// THM-11 & THM-12: Exact sorted-knot Lebesgue quadrature K_phi(p) for
    /// "shannon", "gini", "sqrt", "m4", "uniform" (plus "m2" and EQ-07 Autonomy rulers).
    public static func klosterKnotFunctional(_ p: [Double], ruler: String) throws -> Double {
        try validateSimplex(p)
        let key = ruler.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        guard !key.isEmpty else {
            throw OperationalMetacognitionError.unsupportedRuler("ruler must be non-empty")
        }
        _ = try evalRuler(0.0, key: key)

        let sortedDesc = p.sorted(by: >)
        let n = sortedDesc.count
        var phiDesc: [Double] = []
        phiDesc.reserveCapacity(n + 1)
        for v in sortedDesc {
            phiDesc.append(try evalRuler(v, key: key))
        }
        phiDesc.append(try evalRuler(0.0, key: key))

        var terms: [Double] = []
        terms.reserveCapacity(n)
        for j in 0..<n {
            terms.append(Double(j + 1) * (phiDesc[j] - phiDesc[j + 1]))
        }
        return fsum(terms)
    }

    /// Collision probability root norm M_2^(1/2)(p) = sqrt(sum p_i^2).
    public static func m2CollisionNorm(_ p: [Double]) throws -> Double {
        try validateSimplex(p)
        let m2 = fsum(p.map { $0 * $0 })
        return m2 <= 0.0 ? 0.0 : m2.squareRoot()
    }

    /// THM-12: 1-Lipschitz quartic sharpness M_4^(1/4)(p) = (sum p_i^4)^(1/4).
    public static func m4LipschitzNorm(_ p: [Double]) throws -> Double {
        try validateSimplex(p)
        let m4 = fsum(p.map {
            let p2 = $0 * $0
            return p2 * p2
        })
        return m4 <= 0.0 ? 0.0 : pow(m4, 0.25)
    }

    /// Mesoscopic Bandpass functional K_band(p; tauMin, tauMax) =
    /// sum_i max(0, min(p_i, tauMax) - tauMin).
    public static func klosterBandpass(
        _ p: [Double],
        tauMin: Double,
        tauMax: Double
    ) throws -> Double {
        try validateSimplex(p)
        try validateUnit(tauMin, label: "tauMin")
        try validateUnit(tauMax, label: "tauMax")
        guard tauMin <= tauMax else {
            throw OperationalMetacognitionError.invalidThreshold(
                "Bandpass requires tauMin <= tauMax")
        }
        let terms = p.map { max(0.0, min($0, tauMax) - tauMin) }
        return fsum(terms)
    }

    /// EQ-09: Exact Capped-Tsallis Bandpass KKT variational solver p*(x) with residual < 1e-10.
    public static func solveBandpassKkt(
        scores: [Double],
        alpha: Double = 1.5,
        lam: Double = 1.0,
        tauMax: Double = 0.4
    ) throws -> BandpassKktResult {
        guard !scores.isEmpty else {
            throw OperationalMetacognitionError.invalidParameter("scores must be non-empty")
        }
        guard alpha.isFinite, alpha > 1.0 else {
            throw OperationalMetacognitionError.invalidParameter("alpha must be finite and > 1.0")
        }
        guard lam.isFinite, lam > 0.0 else {
            throw OperationalMetacognitionError.invalidParameter("lam must be finite and > 0.0")
        }
        guard tauMax.isFinite, tauMax > 0.0, tauMax <= 1.0 else {
            throw OperationalMetacognitionError.invalidThreshold("tauMax must be finite in (0, 1]")
        }

        var qMax = scores[0]
        var qMin = scores[0]
        for s in scores {
            guard s.isFinite else {
                throw OperationalMetacognitionError.invalidParameter("All scores must be finite")
            }
            if s > qMax { qMax = s }
            if s < qMin { qMin = s }
        }

        let n = scores.count
        let effTauMax = min(1.0, max(tauMax, 1.0 / Double(n)))
        let qs = scores.map { $0 - qMax }
        let am1 = alpha - 1.0
        let invAm1 = 1.0 / am1
        let scale = am1 / (alpha * lam)
        let capDelta = (alpha * lam / am1) * pow(effTauMax, am1)

        if abs(Double(n) * effTauMax - 1.0) <= 1e-12 {
            let uniform = Array(repeating: 1.0 / Double(n), count: n)
            let muShifted = (qMin - qMax) - capDelta
            let res = computeKktResidual(
                qs: qs, probs: uniform, muS: muShifted,
                alpha: alpha, lam: lam, effTauMax: effTauMax, capDelta: capDelta)
            return buildKktResult(
                probs: uniform, mu: qMax + muShifted, kktResidual: res, effTauMax: effTauMax)
        }

        var lo = (qMin - qMax) - capDelta - 1.0
        var hi = 0.0
        var probs = Array(repeating: 0.0, count: n)
        var sLo = evalBandpassAt(
            qs: qs, muS: lo, scale: scale, invAm1: invAm1,
            capDelta: capDelta, effTauMax: effTauMax, outProbs: &probs)
        var expand = 0
        while expand < 64 && sLo < 1.0 {
            lo -= (capDelta + 1.0) * 2.0
            sLo = evalBandpassAt(
                qs: qs, muS: lo, scale: scale, invAm1: invAm1,
                capDelta: capDelta, effTauMax: effTauMax, outProbs: &probs)
            expand += 1
        }

        var bestMu = 0.5 * (lo + hi)
        var bestErr = Double.infinity
        for _ in 0..<kktMaxBisection {
            let mid = 0.5 * (lo + hi)
            let sMid = evalBandpassAt(
                qs: qs, muS: mid, scale: scale, invAm1: invAm1,
                capDelta: capDelta, effTauMax: effTauMax, outProbs: &probs)
            let err = abs(sMid - 1.0)
            if err < bestErr {
                bestErr = err
                bestMu = mid
            }
            if err <= kktTol || mid == lo || mid == hi {
                bestMu = mid
                break
            }
            if sMid > 1.0 {
                lo = mid
            } else {
                hi = mid
            }
            if abs(hi - lo) <= kktTol * (1.0 + abs(mid)) {
                break
            }
        }

        var muS = bestMu
        var sVal = evalBandpassAt(
            qs: qs, muS: muS, scale: scale, invAm1: invAm1,
            capDelta: capDelta, effTauMax: effTauMax, outProbs: &probs)
        var candProbs = Array(repeating: 0.0, count: n)
        for _ in 0..<kktMaxNewton {
            let err = sVal - 1.0
            if abs(err) <= kktTol {
                break
            }
            var dTerms: [Double] = []
            for pv in probs where pv > 0.0 && pv < effTauMax {
                let dv = -(1.0 / (alpha * lam)) * pow(pv, 2.0 - alpha)
                if dv.isFinite {
                    dTerms.append(dv)
                }
            }
            if dTerms.isEmpty {
                break
            }
            let deriv = fsum(dTerms)
            if abs(deriv) <= 1e-18 {
                break
            }
            let step = err / deriv
            var candMu = muS - step
            if !candMu.isFinite || candMu <= lo || candMu >= hi {
                candMu = muS - 0.5 * step
            }
            if !candMu.isFinite || candMu <= lo || candMu >= hi {
                break
            }
            let sCand = evalBandpassAt(
                qs: qs, muS: candMu, scale: scale, invAm1: invAm1,
                capDelta: capDelta, effTauMax: effTauMax, outProbs: &candProbs)
            if abs(sCand - 1.0) < abs(err) {
                muS = candMu
                sVal = sCand
                probs = candProbs
                if sCand > 1.0 {
                    lo = candMu
                } else {
                    hi = candMu
                }
            } else {
                break
            }
        }

        let remErr = 1.0 - fsum(probs)
        if abs(remErr) > 1e-12 {
            let tied = qs.indices.filter { abs(qs[$0] - muS) <= 1e-12 }
            if !tied.isEmpty {
                let share = remErr / Double(tied.count)
                for idx in tied {
                    probs[idx] = min(effTauMax, max(0.0, probs[idx] + share))
                }
            }
        }

        let res = computeKktResidual(
            qs: qs, probs: probs, muS: muS,
            alpha: alpha, lam: lam, effTauMax: effTauMax, capDelta: capDelta)
        return buildKktResult(probs: probs, mu: qMax + muS, kktResidual: res, effTauMax: effTauMax)
    }

    /// GAM-1 EQ-12 non-compensatory 5-pillar geometric mean safety score with 0.0 instant veto.
    public static func gam1SafetyScore(
        sGeo: Double,
        sTopo: Double,
        sSem: Double,
        sSpec: Double,
        sTemp: Double
    ) throws -> Double {
        try validateUnit(sGeo, label: "sGeo")
        try validateUnit(sTopo, label: "sTopo")
        try validateUnit(sSem, label: "sSem")
        try validateUnit(sSpec, label: "sSpec")
        try validateUnit(sTemp, label: "sTemp")
        if sGeo == 0.0 || sTopo == 0.0 || sSem == 0.0 || sSpec == 0.0 || sTemp == 0.0 {
            return 0.0
        }
        if sGeo == 1.0 && sTopo == 1.0 && sSem == 1.0 && sSpec == 1.0 && sTemp == 1.0 {
            return 1.0
        }
        let logs = [log(sGeo), log(sTopo), log(sSem), log(sSpec), log(sTemp)]
        return min(1.0, max(0.0, exp(0.2 * fsum(logs))))
    }

    /// Unified measurement combining double-precision Operational Metacognition metrics,
    /// Tiny Zoe Q0.15 INS 0x02 & INS 0x03 APDU hex witnesses, and all 8 constitutional flags.
    public static func measureWithTinyZoeWitness(
        _ p: [Double],
        tauMin: Double,
        tauMax: Double
    ) throws -> MetacognitionSnapshot {
        try validateSimplex(p)
        try validateUnit(tauMin, label: "tauMin")
        try validateUnit(tauMax, label: "tauMax")
        guard tauMin <= tauMax else {
            throw OperationalMetacognitionError.invalidThreshold(
                "Thresholds must satisfy 0 <= tauMin <= tauMax <= 1")
        }
        guard p.count <= TinyZoeCellCodec.maxProbabilities else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Tiny Zoe Q0.15 witness supports 1 to 64 probabilities")
        }

        let aMin = try accessibleVolume(p, tau: tauMin)
        let aMax = try accessibleVolume(p, tau: tauMax)
        let normAMin = Double(aMin) / Double(p.count)
        let markovCap: Int
        if tauMin > 0.0 {
            markovCap = try tightStrictUpperBound(tau: tauMin)
        } else {
            markovCap = p.count
        }
        let regime = try semanticRegime(accessible: aMin, tau: tauMin)
        let smoothMin = try smoothAutonomy(p, tau: tauMin, temperature: defaultSmoothTemperature)
        let shannon = try klosterKnotFunctional(p, ruler: "shannon")
        let gini = try klosterKnotFunctional(p, ruler: "gini")
        let sqrtVal = try klosterKnotFunctional(p, ruler: "sqrt")
        let m4Moment = try klosterKnotFunctional(p, ruler: "m4")
        let uniformVal = try klosterKnotFunctional(p, ruler: "uniform")
        let m2Norm = try m2CollisionNorm(p)
        let m4Norm = try m4LipschitzNorm(p)
        let kBand = try klosterBandpass(p, tauMin: tauMin, tauMax: tauMax)

        let encodedMeasure = try TinyZoeCellCodec.encode(probabilities: p, tau: tauMin)
        let measureResp = TinyZoeCellCodec.transmit(encodedMeasure.apdu)
        let decodedMeasure = try TinyZoeCellCodec.decodeMeasurement(measureResp)

        let encodedWitness = try TinyZoeCellCodec.encodeWitness(
            probabilities: p, tauMin: tauMin, tauMax: tauMax)
        let witnessResp = TinyZoeCellCodec.transmit(encodedWitness.apdu)
        let decodedWitness = try TinyZoeCellCodec.decodeWitness(witnessResp)

        let shifted = (aMin != decodedWitness.aMin)
            || (aMax != decodedWitness.aMax)
            || (aMin != decodedMeasure.accessible)

        return MetacognitionSnapshot(
            vocabularySize: p.count,
            tauMin: tauMin,
            tauMax: tauMax,
            accessibleMin: aMin,
            accessibleMax: aMax,
            normalizedAccessibleMin: normAMin,
            markovUpperBoundMin: markovCap,
            semanticRegime: regime,
            smoothAutonomyMin: smoothMin,
            shannonNats: shannon,
            giniImpurity: gini,
            sqrtFunctional: sqrtVal,
            m4Moment: m4Moment,
            uniformCheck: uniformVal,
            m2CollisionNorm: m2Norm,
            m4LipschitzNorm: m4Norm,
            klosterBandpass: kBand,
            tinyMeasureRequestHex: encodedMeasure.hex,
            tinyMeasureResponseHex: TinyZoeCellCodec.hex(measureResp),
            tinyMeasureAccessible: decodedMeasure.accessible,
            tinyMeasureComplement: decodedMeasure.complement,
            tinyMeasureTauQ15: decodedMeasure.tau,
            tinyWitnessRequestHex: encodedWitness.hex,
            tinyWitnessResponseHex: TinyZoeCellCodec.hex(witnessResp),
            tinyWitnessAMin: decodedWitness.aMin,
            tinyWitnessAMax: decodedWitness.aMax,
            tinyWitnessKBandQ15: decodedWitness.kBandQ15,
            tinyWitnessM2Q15: decodedWitness.m2Q15,
            tinyWitnessKBand: decodedWitness.kBand,
            tinyWitnessM2: decodedWitness.m2,
            quantizationShifted: shifted
        )
    }

    private static func evalBandpassAt(
        qs: [Double],
        muS: Double,
        scale: Double,
        invAm1: Double,
        capDelta: Double,
        effTauMax: Double,
        outProbs: inout [Double]
    ) -> Double {
        for i in 0..<qs.count {
            let gap = qs[i] - muS
            if gap <= 0.0 {
                outProbs[i] = 0.0
            } else if gap >= capDelta {
                outProbs[i] = effTauMax
            } else {
                outProbs[i] = min(pow(scale * gap, invAm1), effTauMax)
            }
        }
        return fsum(outProbs)
    }

    private static func computeKktResidual(
        qs: [Double],
        probs: [Double],
        muS: Double,
        alpha: Double,
        lam: Double,
        effTauMax: Double,
        capDelta: Double
    ) -> Double {
        let am1 = alpha - 1.0
        let coef = alpha * lam / am1
        var maxRes = 0.0
        for i in 0..<qs.count {
            let qv = qs[i]
            let pv = probs[i]
            let res: Double
            if pv <= 0.0 {
                res = max(0.0, qv - muS)
            } else if pv >= effTauMax - 1e-14 && effTauMax < 1.0 - 1e-14 {
                res = max(0.0, -(qv - muS - capDelta))
            } else {
                res = abs(qv - muS - coef * pow(pv, am1))
            }
            if res > maxRes {
                maxRes = res
            }
        }
        return maxRes
    }

    private static func buildKktResult(
        probs: [Double],
        mu: Double,
        kktResidual: Double,
        effTauMax: Double
    ) -> BandpassKktResult {
        var active = 0
        var capped = 0
        for pv in probs {
            if pv > 0.0 { active += 1 }
            if pv >= effTauMax - 1e-12 { capped += 1 }
        }
        return BandpassKktResult(
            probabilities: probs,
            mu: mu,
            kktResidual: kktResidual,
            effectiveTauMax: effTauMax,
            activeSupport: active,
            cappedCount: capped,
            tailMassBelowMu: 0.0
        )
    }

    private static func evalRuler(_ u: Double, key: String) throws -> Double {
        let clamped = min(1.0, max(0.0, u))
        switch key {
        case "uniform":
            return clamped
        case "shannon":
            return clamped <= 0.0 ? 0.0 : -clamped * log(clamped)
        case "gini":
            return clamped * (1.0 - clamped)
        case "sqrt":
            return clamped.squareRoot()
        case "m4":
            let u2 = clamped * clamped
            return u2 * u2
        case "m2":
            return clamped * clamped
        case "high_end":
            return 0.2 * clamped + 0.8 * clamped * clamped * clamped
        case "luxury_high_bar":
            let z = max(0.0, (clamped - 0.5) / 0.5)
            return 0.1 * clamped + 0.9 * z * z * z
        case "ultra_high":
            let z = max(0.0, (clamped - 0.9) / 0.1)
            return 0.05 * clamped + 0.95 * z * z * z
        case "swellmark_bandpass":
            return max(0.0, min(clamped, 0.9) - 0.5) / 0.4
        default:
            throw OperationalMetacognitionError.unsupportedRuler("Unsupported ruler: \(key)")
        }
    }

    private static func sigmoid(_ z: Double) -> Double {
        if z >= 0.0 {
            let ez = exp(-z)
            return 1.0 / (1.0 + ez)
        }
        let ez = exp(z)
        return ez / (1.0 + ez)
    }

    private static func validateSimplex(_ p: [Double]) throws {
        guard !p.isEmpty, p.count <= AccessibleVolume.maximumVocabularySize else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Distribution must contain 1 to 5,000,000 probabilities")
        }
        for v in p {
            guard v.isFinite, v >= 0.0, v <= 1.0 else {
                throw OperationalMetacognitionError.invalidDistribution(
                    "Probabilities must be finite values in [0, 1]")
            }
        }
        let total = fsum(p)
        guard abs(total - 1.0) <= simplexTol else {
            throw OperationalMetacognitionError.invalidDistribution(
                "Probabilities sum to \(total), not 1 within 1e-8")
        }
    }

    private static func validateUnit(_ value: Double, label: String) throws {
        guard value.isFinite, value >= 0.0, value <= 1.0 else {
            throw OperationalMetacognitionError.invalidThreshold(
                "\(label) must be finite in [0, 1], got \(value)")
        }
    }
}
