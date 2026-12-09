import XCTest
@testable import ZoeCore

final class OperationalMetacognitionTests: XCTestCase {
    private let example: [Double] = [0.70, 0.20, 0.08, 0.02]

    func testTinyZoeInfoMeasureAndKlosterWitnessBitForBitParity() throws {
        let infoResp = TinyZoeCellCodec.transmit(TinyZoeCellCodec.infoRequest())
        XCTAssertEqual(infoResp.count, 16)
        XCTAssertEqual(try TinyZoeCellCodec.status(infoResp), TinyZoeCellCodec.swSuccess)
        XCTAssertTrue(try TinyZoeCellCodec.decodeInfo(infoResp).hasPrefix("ZOE/NUCLIDE"))

        let encodedMeasure = try TinyZoeCellCodec.encode(probabilities: example, tau: 0.05)
        XCTAssertEqual(encodedMeasure.hex, "800200000A0666599A199A0A3D028F")
        let measureResp = TinyZoeCellCodec.transmit(encodedMeasure.apdu)
        XCTAssertEqual(TinyZoeCellCodec.hex(measureResp), "00030001000406669000")
        let m = try TinyZoeCellCodec.decodeMeasurement(measureResp)
        XCTAssertEqual(m.accessible, 3)
        XCTAssertEqual(m.complement, 1)
        XCTAssertEqual(m.vocabularySize, 4)
        XCTAssertEqual(m.tau, 1638)

        let encodedWitness = try TinyZoeCellCodec.encodeWitness(
            probabilities: example, tauMin: 0.05, tauMax: 0.20)
        XCTAssertEqual(encodedWitness.hex, "800300000C0666199A599A199A0A3D028F")
        let witnessResp = TinyZoeCellCodec.transmit(encodedWitness.apdu)
        XCTAssertEqual(TinyZoeCellCodec.hex(witnessResp), "000300012A3F44B49000")
        let w = try TinyZoeCellCodec.decodeWitness(witnessResp)
        XCTAssertEqual(w.aMin, 3)
        XCTAssertEqual(w.aMax, 1)
        XCTAssertEqual(w.kBandQ15, 10815)
        XCTAssertEqual(w.m2Q15, 17588)
        XCTAssertEqual(w.kBand, 10815.0 / 32768.0, accuracy: 1e-15)
        XCTAssertEqual(w.m2, 17588.0 / 32768.0, accuracy: 1e-15)
    }

    func testTinyZoeQ15SquareAndMax64Probabilities() throws {
        for p in 0...TinyZoeCellCodec.scale {
            let expected = (p * p) >> 15
            XCTAssertEqual(TinyZoeCellCodec.q15Square(p), expected, "Mismatch at p=\(p)")
        }

        let uniform64 = Array(repeating: 1.0 / 64.0, count: 64)
        let encWitness = try TinyZoeCellCodec.encodeWitness(
            probabilities: uniform64, tauMin: 0.0, tauMax: 1.0)
        XCTAssertEqual(encWitness.apdu.count, TinyZoeCellCodec.maxWitnessRequestBytes)
        let w64 = try TinyZoeCellCodec.decodeWitness(TinyZoeCellCodec.transmit(encWitness.apdu))
        XCTAssertEqual(w64.aMin, 64)
        XCTAssertEqual(w64.aMax, 0)
        XCTAssertEqual(w64.kBandQ15, 32768)
        XCTAssertEqual(w64.m2Q15, 512)

        // ISO error statuses.
        XCTAssertEqual(try TinyZoeCellCodec.status(TinyZoeCellCodec.transmit([0x00])), 0x6700)
        XCTAssertEqual(try TinyZoeCellCodec.status(TinyZoeCellCodec.transmit([0x00, 0x01, 0x00, 0x00])), 0x6E00)
        XCTAssertEqual(try TinyZoeCellCodec.status(TinyZoeCellCodec.transmit([0x80, 0x7F, 0x00, 0x00])), 0x6D00)
        XCTAssertEqual(try TinyZoeCellCodec.status(TinyZoeCellCodec.transmit([0x80, 0x03, 0x01, 0x00])), 0x6A86)
    }

    func testAccessibleVolumeMarkovCapSmoothAndKnotQuadrature() throws {
        XCTAssertEqual(try OperationalMetacognition.accessibleVolume(example, tau: 0.05), 3)
        XCTAssertEqual(try OperationalMetacognition.accessibleVolume(example, tau: 0.20), 1)
        XCTAssertEqual(try OperationalMetacognition.tightStrictUpperBound(tau: 0.02), 49)
        XCTAssertEqual(try OperationalMetacognition.tightStrictUpperBound(tau: 1.0 / 49.0), 48)
        XCTAssertEqual(try OperationalMetacognition.tightStrictUpperBound(tau: 1.0), 0)

        let smooth = try OperationalMetacognition.smoothAutonomy(example, tau: 0.05, temperature: 1e-4)
        XCTAssertEqual(smooth, 3.0, accuracy: 1e-9)

        let dist = [0.42, 0.23, 0.15, 0.09, 0.06, 0.03, 0.02, 0.0]
        let expectedShannon = dist.filter { $0 > 0.0 }.reduce(0.0) { $0 - $1 * log($1) }
        let expectedM2 = dist.reduce(0.0) { $0 + $1 * $1 }
        let expectedGini = 1.0 - expectedM2
        let expectedSqrt = dist.reduce(0.0) { $0 + $1.squareRoot() }
        let expectedM4 = dist.reduce(0.0) { $0 + pow($1, 4.0) }

        XCTAssertEqual(try OperationalMetacognition.klosterKnotFunctional(dist, ruler: "uniform"), 1.0, accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.klosterKnotFunctional(dist, ruler: "shannon"), expectedShannon, accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.klosterKnotFunctional(dist, ruler: "gini"), expectedGini, accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.klosterKnotFunctional(dist, ruler: "sqrt"), expectedSqrt, accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.klosterKnotFunctional(dist, ruler: "m4"), expectedM4, accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.m2CollisionNorm(dist), expectedM2.squareRoot(), accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.m4LipschitzNorm(dist), pow(expectedM4, 0.25), accuracy: 1e-14)
        XCTAssertEqual(try OperationalMetacognition.klosterBandpass(example, tauMin: 0.05, tauMax: 0.20), 0.33, accuracy: 1e-15)
    }

    func testBandpassKktSolverAndGam1SafetyVeto() throws {
        let scores = [2.5, 2.1, 1.4, 0.9, -0.5, -2.0, -4.0]
        let kkt = try OperationalMetacognition.solveBandpassKkt(
            scores: scores, alpha: 1.5, lam: 0.8, tauMax: 0.35)
        XCTAssertEqual(OperationalMetacognition.fsum(kkt.probabilities), 1.0, accuracy: 1e-12)
        for pv in kkt.probabilities {
            XCTAssertGreaterThanOrEqual(pv, 0.0)
            XCTAssertLessThanOrEqual(pv, kkt.effectiveTauMax + 1e-12)
        }
        XCTAssertLessThan(kkt.kktResidual, 1e-10)
        XCTAssertEqual(kkt.tailMassBelowMu, 0.0)

        let expectedGeo = pow(0.80 * 0.90 * 0.85 * 0.95 * 0.75, 0.2)
        XCTAssertEqual(
            try OperationalMetacognition.gam1SafetyScore(
                sGeo: 0.80, sTopo: 0.90, sSem: 0.85, sSpec: 0.95, sTemp: 0.75),
            expectedGeo,
            accuracy: 1e-14
        )
        XCTAssertEqual(
            try OperationalMetacognition.gam1SafetyScore(
                sGeo: 0.0, sTopo: 1.0, sSem: 1.0, sSpec: 1.0, sTemp: 1.0),
            0.0
        )
        XCTAssertEqual(
            try OperationalMetacognition.gam1SafetyScore(
                sGeo: 1.0, sTopo: 1.0, sSem: 1.0, sSpec: 1.0, sTemp: 0.0),
            0.0
        )
    }

    func testMeasureWithTinyZoeWitnessPreservesAllConstitutionalInvariants() throws {
        let snap = try OperationalMetacognition.measureWithTinyZoeWitness(
            example, tauMin: 0.05, tauMax: 0.20)
        XCTAssertEqual(snap.accessibleMin, 3)
        XCTAssertEqual(snap.accessibleMax, 1)
        XCTAssertEqual(snap.semanticRegime, "polysemy")
        XCTAssertEqual(snap.tinyMeasureRequestHex, "800200000A0666599A199A0A3D028F")
        XCTAssertEqual(snap.tinyMeasureResponseHex, "00030001000406669000")
        XCTAssertEqual(snap.tinyWitnessRequestHex, "800300000C0666199A599A199A0A3D028F")
        XCTAssertEqual(snap.tinyWitnessResponseHex, "000300012A3F44B49000")
        XCTAssertEqual(snap.tinyWitnessKBandQ15, 10815)
        XCTAssertEqual(snap.tinyWitnessM2Q15, 17588)
        XCTAssertFalse(snap.quantizationShifted)

        XCTAssertEqual(snap.organization, "Nuclide Research")
        XCTAssertEqual(snap.epistemicFirewall, "measurement != evidence != belief update != action")
        XCTAssertTrue(snap.operationalMetacognitionVerified)
        XCTAssertTrue(snap.advisoryOnly)
        XCTAssertFalse(snap.clinicalActionAuthorized)
        XCTAssertFalse(snap.cureClaim)
        XCTAssertTrue(snap.wetLabValidationRequired)
        XCTAssertFalse(snap.sentienceClaimed)
        XCTAssertFalse(snap.zoeCloneClaimed)
        XCTAssertFalse(snap.l5AgiQualified)
    }
}
