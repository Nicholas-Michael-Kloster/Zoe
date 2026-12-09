package research.zoetic.zoe;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.Collections;
import org.junit.Test;

/**
 * Comprehensive JUnit 4 verification suite for:
 *   - Tiny Zoe Q0.15 APDU protocol (`CellCodec`, `CellSimulator`, `CellSession`) across
 *     INS 0x01 (info), INS 0x02 (measure), and INS 0x03 (Kloster bandpass + M2 witness)
 *   - Unified `OperationalMetacognition` engine (EQ-01..03, EQ-06, EQ-09, EQ-12, THM-11..12)
 *   - Additive `ZoeBrainEngine.evaluateOperationalMetacognition` offline bridge
 */
public final class OperationalMetacognitionTest {
    private static final double[] EXAMPLE = {0.70, 0.20, 0.08, 0.02};

    @Test
    public void tinyZoeInfoAndMeasureMatchHistoricalProtocolByteForByte() {
        CellSimulator simulator = new CellSimulator();

        byte[] infoResp = simulator.transmit(CellCodec.infoRequest());
        assertEquals(16, infoResp.length);
        assertEquals(0x9000, CellCodec.status(infoResp));
        assertTrue(CellCodec.decodeInfo(infoResp).startsWith("ZOE/NUCLIDE"));

        CellCodec.EncodedMeasurement encoded = CellCodec.encode(EXAMPLE, 0.05);
        assertEquals("800200000A0666599A199A0A3D028F", CellCodec.hex(encoded.apdu));

        byte[] resp = simulator.transmit(encoded.apdu);
        assertEquals("00030001000406669000", CellCodec.hex(resp));
        CellCodec.Measurement m = CellCodec.decodeMeasurement(resp);
        assertEquals(3, m.accessible);
        assertEquals(1, m.complement);
        assertEquals(4, m.vocabularySize);
        assertEquals(1638, m.tau);

        // Strict inequality excludes equality: p_1 = 0.20 == tau = 0.20 -> only p_0 = 0.70 > 0.20.
        CellCodec.Measurement strictEq = CellCodec.decodeMeasurement(
                simulator.transmit(CellCodec.encode(EXAMPLE, 0.20).apdu));
        assertEquals(1, strictEq.accessible);
        assertEquals(3, strictEq.complement);

        // Shared boundary fixtures matching ZoeCardTest.java.
        assertEquals(4, CellCodec.decodeMeasurement(
                simulator.transmit(CellCodec.encode(new double[]{0.25, 0.25, 0.25, 0.25}, 0.0).apdu)).accessible);
        assertEquals(0, CellCodec.decodeMeasurement(
                simulator.transmit(CellCodec.encode(new double[]{0.25, 0.25, 0.25, 0.25}, 1.0).apdu)).accessible);
        assertEquals(1, CellCodec.decodeMeasurement(
                simulator.transmit(CellCodec.encode(new double[]{1.0, 0.0, 0.0}, 0.0).apdu)).accessible);
    }

    @Test
    public void tinyZoeKlosterWitnessIns03MatchesExactQ15Vector() {
        CellSimulator simulator = new CellSimulator();
        CellCodec.EncodedWitness encoded = CellCodec.encodeWitness(EXAMPLE, 0.05, 0.20);
        assertEquals(1638, encoded.tauMin);
        assertEquals(6554, encoded.tauMax);
        assertEquals("800300000C0666199A599A199A0A3D028F", CellCodec.hex(encoded.apdu));

        byte[] resp = simulator.transmit(encoded.apdu);
        assertEquals("000300012A3F44B49000", CellCodec.hex(resp));
        CellCodec.KlosterWitness w = CellCodec.decodeWitness(resp);
        assertEquals(3, w.aMin);
        assertEquals(1, w.aMax);
        assertEquals(10815, w.kBandQ15);
        assertEquals(17588, w.m2Q15);
        assertEquals(10815.0 / 32768.0, w.kBand(), 1e-15);
        assertEquals(17588.0 / 32768.0, w.m2(), 1e-15);

        // Repeatability check.
        assertArrayEquals(resp, simulator.transmit(encoded.apdu));

        // Point mass [1, 0, 0] with [0, 1]: aMin=1, aMax=0, kBandQ15=32768, m2Q15=32768.
        CellCodec.KlosterWitness point = CellCodec.decodeWitness(
                simulator.transmit(CellCodec.encodeWitness(new double[]{1.0, 0.0, 0.0}, 0.0, 1.0).apdu));
        assertEquals(1, point.aMin);
        assertEquals(0, point.aMax);
        assertEquals(32768, point.kBandQ15);
        assertEquals(32768, point.m2Q15);
    }

    @Test
    public void tinyZoeQ15SquareMatchesFullIntegerArithmeticForAll32769Values() {
        for (int p = 0; p <= CellCodec.SCALE; p++) {
            int expected = (int) (((long) p * (long) p) >>> 15);
            assertEquals("Mismatch at Q0.15 value p=" + p, expected, CellSimulator.q15Square(p));
        }
    }

    @Test
    public void tinyZoeMax64ProbabilitiesAndIsoErrorStatuses() {
        CellSimulator simulator = new CellSimulator();
        double[] uniform64 = new double[64];
        Arrays.fill(uniform64, 1.0 / 64.0);

        CellCodec.EncodedMeasurement encMeasure = CellCodec.encode(uniform64, 0.0);
        assertEquals(CellSimulator.MAX_MEASURE_REQUEST_BYTES, encMeasure.apdu.length);
        assertEquals(64, CellCodec.decodeMeasurement(simulator.transmit(encMeasure.apdu)).accessible);

        CellCodec.EncodedWitness encWitness = CellCodec.encodeWitness(uniform64, 0.0, 1.0);
        assertEquals(CellSimulator.MAX_WITNESS_REQUEST_BYTES, encWitness.apdu.length);
        CellCodec.KlosterWitness w64 = CellCodec.decodeWitness(simulator.transmit(encWitness.apdu));
        assertEquals(64, w64.aMin);
        assertEquals(0, w64.aMax);
        assertEquals(32768, w64.kBandQ15);
        // Each p_i = 512 => (512*512) >>> 15 = 8 => 64 * 8 = 512 (= 1/64 in Q0.15).
        assertEquals(512, w64.m2Q15);

        // ISO 7816 status checks.
        assertEquals(0x6700, CellCodec.status(simulator.transmit(new byte[]{0})));
        assertEquals(0x6E00, CellCodec.status(simulator.transmit(new byte[]{0, 1, 0, 0})));
        assertEquals(0x6D00, CellCodec.status(simulator.transmit(new byte[]{(byte) 0x80, 0x7F, 0, 0})));
        assertEquals(0x6A86, CellCodec.status(simulator.transmit(new byte[]{(byte) 0x80, 0x03, 1, 0})));
        assertEquals(0x6700, CellCodec.status(simulator.transmit(
                new byte[]{(byte) 0x80, 0x03, 0, 0, 4, 0, 0, 0, 0})));

        // tau_min > tau_max -> 0x6984 DATA_INVALID.
        byte[] badTauOrder = CellCodec.encodeWitness(new double[]{0.5, 0.5}, 0.25, 0.50).apdu;
        // Swap tauMin and tauMax bytes.
        byte t0 = badTauOrder[5];
        byte t1 = badTauOrder[6];
        badTauOrder[5] = badTauOrder[7];
        badTauOrder[6] = badTauOrder[8];
        badTauOrder[7] = t0;
        badTauOrder[8] = t1;
        assertEquals(0x6984, CellCodec.status(simulator.transmit(badTauOrder)));

        // Sum != 32768 -> 0x6984 DATA_INVALID.
        byte[] badSum = CellCodec.encodeWitness(new double[]{0.5, 0.5}, 0.1, 0.5).apdu;
        badSum[badSum.length - 1] = 1;
        assertEquals(0x6984, CellCodec.status(simulator.transmit(badSum)));
    }

    @Test
    public void cellSessionTracksIns01Ins02Ins03ReplayAndReset() {
        CellSession session = new CellSession();
        CellSession.Transaction t1 = session.transact(CellCodec.infoRequest());
        assertEquals(0x9000, t1.status());

        byte[] witnessCmd = CellCodec.parseCommand("80 03 00 00 0C 0666 199A 599A 199A 0A3D 028F");
        CellSession.Transaction t2 = session.transact(witnessCmd);
        assertEquals(0x9000, t2.status());
        assertEquals("000300012A3F44B49000", CellCodec.hex(t2.response()));
        assertTrue(t2.summary().contains("INS 03"));

        CellSession.Transaction t3 = session.replay();
        assertNotNull(t3);
        assertEquals(3, t3.ordinal());
        assertArrayEquals(t2.response(), t3.response());
        assertEquals(3, session.history().size());

        String exported = session.exportText();
        assertTrue(exported.contains("Nuclide Research"));
        assertTrue(exported.contains("INS 0x03"));
        assertFalse(exported.contains("\u2014"));

        session.reset();
        assertTrue(session.history().isEmpty());
    }

    @Test
    public void accessibleVolumeMarkovCapAndSmoothAutonomyMatchKlosterCalculus() {
        assertEquals(3, OperationalMetacognition.accessibleVolume(EXAMPLE, 0.05));
        assertEquals(1, OperationalMetacognition.accessibleVolume(EXAMPLE, 0.20));
        assertEquals(0.75, OperationalMetacognition.accessibleVolumeNormalized(EXAMPLE, 0.05), 1e-15);

        // IEEE-754 reciprocal guard: 1.0 / (1.0 / 49.0) == 49.00000000000001 must return 48.
        assertEquals(49, OperationalMetacognition.tightStrictUpperBound(0.02));
        assertEquals(48, OperationalMetacognition.tightStrictUpperBound(1.0 / 49.0));
        assertEquals(3, OperationalMetacognition.tightStrictUpperBound(0.25));
        assertEquals(0, OperationalMetacognition.tightStrictUpperBound(1.0));

        assertEquals("word_salad", OperationalMetacognition.semanticRegime(0, 0.02));
        assertEquals("cliche", OperationalMetacognition.semanticRegime(1, 0.02));
        assertEquals("focused_duality", OperationalMetacognition.semanticRegime(2, 0.02));
        assertEquals("polysemy", OperationalMetacognition.semanticRegime(7, 0.02));
        assertEquals("diffuse_field", OperationalMetacognition.semanticRegime(20, 0.02));

        // Smooth autonomy converges to exact A_tau(p) as temperature -> 0+.
        double smoothSharp = OperationalMetacognition.smoothAutonomy(EXAMPLE, 0.05, 1e-4);
        assertEquals(3.0, smoothSharp, 1e-9);
        double smoothMid = OperationalMetacognition.smoothAutonomy(EXAMPLE, 0.05, 0.05);
        assertTrue(smoothMid > 2.0 && smoothMid < 4.0);
    }

    @Test
    public void klosterKnotFunctionalMatchesDirectSumsToMachinePrecision() {
        double[] dist = {0.42, 0.23, 0.15, 0.09, 0.06, 0.03, 0.02, 0.0};

        double expectedUniform = 1.0;
        double expectedShannon = 0.0;
        double expectedM2 = 0.0;
        double expectedSqrt = 0.0;
        double expectedM4 = 0.0;
        for (double v : dist) {
            if (v > 0.0) {
                expectedShannon += -v * Math.log(v);
            }
            expectedM2 += v * v;
            expectedSqrt += Math.sqrt(v);
            expectedM4 += v * v * v * v;
        }
        double expectedGini = 1.0 - expectedM2;

        assertEquals(expectedUniform, OperationalMetacognition.klosterKnotFunctional(dist, "uniform"), 1e-14);
        assertEquals(expectedShannon, OperationalMetacognition.klosterKnotFunctional(dist, "shannon"), 1e-14);
        assertEquals(expectedGini, OperationalMetacognition.klosterKnotFunctional(dist, "gini"), 1e-14);
        assertEquals(expectedSqrt, OperationalMetacognition.klosterKnotFunctional(dist, "sqrt"), 1e-14);
        assertEquals(expectedM4, OperationalMetacognition.klosterKnotFunctional(dist, "m4"), 1e-14);

        assertEquals(Math.sqrt(expectedM2), OperationalMetacognition.m2CollisionNorm(dist), 1e-14);
        assertEquals(Math.pow(expectedM4, 0.25), OperationalMetacognition.m4LipschitzNorm(dist), 1e-14);

        // Bandpass functional exact equality.
        assertEquals(0.33, OperationalMetacognition.klosterBandpass(EXAMPLE, 0.05, 0.20), 1e-15);
        assertEquals(1.0, OperationalMetacognition.klosterBandpass(EXAMPLE, 0.0, 1.0), 1e-15);
        assertEquals(0.0, OperationalMetacognition.klosterBandpass(EXAMPLE, 0.8, 0.9), 1e-15);

        assertThrowsIllegal(() -> OperationalMetacognition.klosterKnotFunctional(dist, "unknown_ruler"));
    }

    @Test
    public void solveBandpassKktSatisfiesSimplexCapZeroTailAndTightResidual() {
        double[][] cases = {
            {2.5, 2.1, 1.4, 0.9, -0.5, -2.0, -4.0},
            {0.0, -0.1, -0.2, -5.0, -5.0, -5.0},
            {10.0, 10.0, 10.0, 10.0, 0.0, 0.0},
            {5.0, 5.0, 5.0, 5.0},
            {100.0, 99.8, 99.5, 98.0, 90.0, 80.0}
        };
        double[] alphas = {1.15, 1.5, 2.0};
        double[] lambdas = {0.2, 0.8, 1.4};
        double[] caps = {0.25, 0.40, 1.0};

        for (double[] scores : cases) {
            for (double alpha : alphas) {
                for (double lam : lambdas) {
                    for (double cap : caps) {
                        OperationalMetacognition.BandpassKktResult res =
                                OperationalMetacognition.solveBandpassKkt(scores, alpha, lam, cap);
                        double[] p = res.probabilities();
                        double sum = OperationalMetacognition.fsum(p);
                        assertEquals("Simplex sum violated", 1.0, sum, 1e-12);
                        for (double pv : p) {
                            assertTrue("Negative probability", pv >= 0.0);
                            assertTrue("Exceeded cap", pv <= res.effectiveTauMax + 1e-12);
                        }
                        assertTrue("KKT residual >= 1e-10: " + res.kktResidual,
                                res.kktResidual < 1e-10);
                        assertEquals(0.0, res.tailMassBelowMu, 0.0);
                    }
                }
            }
        }

        // Shift invariance: adding constant +42.0 to scores leaves p* unchanged and shifts mu by +42.0.
        double[] base = {1.2, 0.7, 0.3, -1.5, -3.0};
        double[] shifted = {43.2, 42.7, 42.3, 40.5, 39.0};
        OperationalMetacognition.BandpassKktResult r1 =
                OperationalMetacognition.solveBandpassKkt(base, 1.5, 0.7, 0.35);
        OperationalMetacognition.BandpassKktResult r2 =
                OperationalMetacognition.solveBandpassKkt(shifted, 1.5, 0.7, 0.35);
        double[] p1 = r1.probabilities();
        double[] p2 = r2.probabilities();
        for (int i = 0; i < p1.length; i++) {
            assertEquals(p1[i], p2[i], 1e-12);
        }
        assertEquals(r1.mu + 42.0, r2.mu, 1e-12);
        // Exact sparse zero tail support on low-scoring items.
        assertEquals(0.0, p1[3], 0.0);
        assertEquals(0.0, p1[4], 0.0);
    }

    @Test
    public void gam1SafetyScoreEnforcesGeometricMeanAndNonCompensatoryZeroVeto() {
        double expected = Math.pow(0.80 * 0.90 * 0.85 * 0.95 * 0.75, 0.2);
        assertEquals(expected,
                OperationalMetacognition.gam1SafetyScore(0.80, 0.90, 0.85, 0.95, 0.75),
                1e-14);
        assertEquals(1.0, OperationalMetacognition.gam1SafetyScore(1.0, 1.0, 1.0, 1.0, 1.0), 0.0);
        assertEquals(0.5, OperationalMetacognition.gam1SafetyScore(0.5, 0.5, 0.5, 0.5, 0.5), 1e-15);

        // Non-compensatory instant 0.0 veto in every single pillar slot.
        assertEquals(0.0, OperationalMetacognition.gam1SafetyScore(0.0, 1.0, 1.0, 1.0, 1.0), 0.0);
        assertEquals(0.0, OperationalMetacognition.gam1SafetyScore(1.0, 0.0, 1.0, 1.0, 1.0), 0.0);
        assertEquals(0.0, OperationalMetacognition.gam1SafetyScore(1.0, 1.0, 0.0, 1.0, 1.0), 0.0);
        assertEquals(0.0, OperationalMetacognition.gam1SafetyScore(1.0, 1.0, 1.0, 0.0, 1.0), 0.0);
        assertEquals(0.0, OperationalMetacognition.gam1SafetyScore(1.0, 1.0, 1.0, 1.0, 0.0), 0.0);

        assertThrowsIllegal(() -> OperationalMetacognition.gam1SafetyScore(-0.1, 1, 1, 1, 1));
        assertThrowsIllegal(() -> OperationalMetacognition.gam1SafetyScore(1, 1.1, 1, 1, 1));
        assertThrowsIllegal(() -> OperationalMetacognition.gam1SafetyScore(Double.NaN, 1, 1, 1, 1));
    }

    @Test
    public void measureWithTinyZoeWitnessAndZoeBrainBridgePreserveConstitutionalInvariants() {
        OperationalMetacognition.MetacognitionSnapshot snap =
                ZoeBrainEngine.evaluateOperationalMetacognition(EXAMPLE, 0.05, 0.20);

        assertEquals(4, snap.vocabularySize);
        assertEquals(3, snap.accessibleMin);
        assertEquals(1, snap.accessibleMax);
        assertEquals("polysemy", snap.semanticRegime);
        assertEquals(0.33, snap.klosterBandpass, 1e-15);
        assertEquals(Math.sqrt(0.5368), snap.m2CollisionNorm, 1e-14);
        assertEquals("800200000A0666599A199A0A3D028F", snap.tinyMeasureRequestHex);
        assertEquals("00030001000406669000", snap.tinyMeasureResponseHex);
        assertEquals("800300000C0666199A599A199A0A3D028F", snap.tinyWitnessRequestHex);
        assertEquals("000300012A3F44B49000", snap.tinyWitnessResponseHex);
        assertEquals(10815, snap.tinyWitnessKBandQ15);
        assertEquals(17588, snap.tinyWitnessM2Q15);
        assertFalse(snap.quantizationShifted);

        // All 8 constitutional booleans + Epistemic Firewall + exact nomenclature.
        assertEquals("Nuclide Research", snap.organization);
        assertEquals("measurement != evidence != belief update != action", snap.epistemicFirewall);
        assertTrue(snap.operationalMetacognitionVerified);
        assertTrue(snap.advisoryOnly);
        assertFalse(snap.clinicalActionAuthorized);
        assertFalse(snap.cureClaim);
        assertTrue(snap.wetLabValidationRequired);
        assertFalse(snap.sentienceClaimed);
        assertFalse(snap.zoeCloneClaimed);
        assertFalse(snap.l5AgiQualified);

        String json = snap.toJson();
        assertTrue(json.contains("\"organization\":\"Nuclide Research\""));
        assertTrue(json.contains("\"operational_metacognition_verified\":true"));
        assertTrue(json.contains("\"clinical_action_authorized\":false"));
        assertFalse(json.contains("\u2014"));
        assertFalse(snap.summary().contains("\u2014"));

        // Default overload works seamlessly offline.
        OperationalMetacognition.MetacognitionSnapshot defSnap =
                ZoeBrainEngine.evaluateOperationalMetacognition(EXAMPLE);
        assertEquals(ZoeBrainEngine.DEFAULT_TAU, defSnap.tauMin, 1e-15);
        assertEquals(0.35, defSnap.tauMax, 1e-15);
    }

    @Test
    public void deviceAiOfflineModelReadinessReportsScannedDirsAndDetectsTaskAndLitertlm() throws Exception {
        // 1. Safe null-context fallback: reports expected directories + 1-step adb push guidance.
        DeviceAiController.OfflineModelReadiness nullReadiness =
                DeviceAiController.inspectOfflineModelReadiness(null);
        assertNotNull(nullReadiness);
        assertFalse(nullReadiness.modelPresent);
        assertEquals("none", nullReadiness.modelFormat);
        assertFalse(nullReadiness.scannedDirectories.isEmpty());
        assertTrue(nullReadiness.adbPushCommand.contains("adb push"));
        assertTrue(nullReadiness.adbPushCommand.contains("/sdcard/Android/data/research.zoetic.zoe/files/zoe_models/"));
        assertTrue(nullReadiness.advisoryOnly);
        assertFalse(nullReadiness.clinicalActionAuthorized);
        assertFalse(nullReadiness.sentienceClaimed);
        String nullReport = nullReadiness.formatReport();
        assertTrue(nullReport.contains("NOT STAGED"));
        assertTrue(nullReport.contains("advisory_only=true"));
        assertTrue(nullReport.contains("sentience_claimed=false"));
        assertTrue(nullReport.contains("clinical_action_authorized=false"));
        assertFalse(nullReport.contains("\u2014"));

        // 2. Empty temporary directory -> honest absent state with exact scanned path.
        File tempRoot = Files.createTempDirectory("zoe_litert_test_").toFile();
        File emptyDir = new File(tempRoot, "zoe_models");
        assertTrue(emptyDir.mkdirs());
        try {
            DeviceAiController.OfflineModelReadiness emptyRes =
                    DeviceAiController.inspectOfflineModelReadiness(
                            Collections.singletonList(emptyDir), "research.zoetic.zoe");
            assertFalse(emptyRes.modelPresent);
            assertEquals(0, emptyRes.undersizedCandidateCount);
            assertTrue(emptyRes.scannedDirectories.contains(emptyDir.getAbsolutePath()));
            assertTrue(emptyRes.formatReport().contains(emptyDir.getAbsolutePath()));
            assertFalse(emptyRes.formatReport().contains("\u2014"));

            // 3. Undersized stub .task file (<= 1 MB) is skipped honestly rather than falsely marked ready.
            File stubTask = new File(emptyDir, "stub_incomplete.task");
            try (FileOutputStream out = new FileOutputStream(stubTask)) {
                out.write(new byte[256]);
            }
            DeviceAiController.OfflineModelReadiness stubRes =
                    DeviceAiController.inspectOfflineModelReadiness(
                            Collections.singletonList(emptyDir), "research.zoetic.zoe");
            assertFalse(stubRes.modelPresent);
            assertEquals(1, stubRes.undersizedCandidateCount);
            assertTrue(stubRes.summary.contains("<= 1 MB"));

            // 4. Valid > 1 MB .litertlm model file is discovered cleanly.
            File litertFile = new File(emptyDir, "gemma-3n-edge.litertlm");
            try (FileOutputStream out = new FileOutputStream(litertFile)) {
                out.write(new byte[(int) DeviceAiController.MIN_LITERT_MODEL_BYTES + 128]);
            }
            DeviceAiController.OfflineModelReadiness litertRes =
                    DeviceAiController.inspectOfflineModelReadiness(
                            Collections.singletonList(emptyDir), "research.zoetic.zoe");
            assertTrue(litertRes.modelPresent);
            assertEquals(".litertlm", litertRes.modelFormat);
            assertEquals("gemma-3n-edge.litertlm", litertRes.discoveredFileName);
            assertEquals(litertFile.getAbsolutePath(), litertRes.discoveredPath);
            assertTrue(litertRes.nativeVisionCapable);
            assertTrue(litertRes.formatReport().contains("STAGED (.litertlm)"));
            assertFalse(litertRes.formatReport().contains("\u2014"));

            // 5. Valid > 1 MB .task file in a separate directory is discovered cleanly as text engine.
            File taskDir = new File(tempRoot, "litert_models");
            assertTrue(taskDir.mkdirs());
            File taskFile = new File(taskDir, "Qwen2.5-0.5B-Instruct.task");
            try (FileOutputStream out = new FileOutputStream(taskFile)) {
                out.write(new byte[(int) DeviceAiController.MIN_LITERT_MODEL_BYTES + 64]);
            }
            DeviceAiController.OfflineModelReadiness taskRes =
                    DeviceAiController.inspectOfflineModelReadiness(
                            Collections.singletonList(taskDir), "research.zoetic.zoe");
            assertTrue(taskRes.modelPresent);
            assertEquals(".task", taskRes.modelFormat);
            assertFalse(taskRes.nativeVisionCapable);
            assertTrue(taskRes.formatReport().contains("STAGED (.task)"));
            assertFalse(taskRes.formatReport().contains("\u2014"));
        } finally {
            deleteRecursively(tempRoot);
        }
    }

    @Test
    public void cellActivityUnifiedWitnessHelpersVerifyAllPresetsAndRejectInvalidInputs() {
        for (CellActivity.Preset preset : CellActivity.Preset.values()) {
            CellSession session = new CellSession();
            CellActivity.UnifiedWitnessResult res = CellActivity.executeUnifiedWitness(
                    session, preset.probabilities, preset.tauMin, preset.tauMax);

            assertEquals(3, session.history().size());
            assertEquals(0x9000, res.infoTransaction.status());
            assertEquals(0x9000, res.measureTransaction.status());
            assertEquals(0x9000, res.witnessTransaction.status());
            assertTrue(res.decodedInfo.startsWith("ZOE/NUCLIDE"));
            assertEquals(0.0, res.kktResult.tailMassBelowMu, 0.0);
            assertTrue(res.kktResult.kktResidual < 1e-10);
            assertTrue("GAM-1 score must be in (0, 1]", res.gam1SafetyScore > 0.0 && res.gam1SafetyScore <= 1.0);

            String leftCard = CellActivity.formatTinyZoeCard(res);
            String rightCard = CellActivity.formatMetacognitionCard(res);
            String fullReport = CellActivity.formatUnifiedReport(res);
            String singleIns03 = CellActivity.formatSingleTransaction(
                    res.witnessTransaction, res.encodedMeasure, res.encodedWitness);

            assertTrue(leftCard.contains("INS 0x01"));
            assertTrue(leftCard.contains("INS 0x02"));
            assertTrue(leftCard.contains("INS 0x03"));
            assertTrue(leftCard.contains("K_band_Q15"));
            assertTrue(leftCard.contains("M2_Q15"));
            assertTrue(rightCard.contains("K_phi shannon"));
            assertTrue(rightCard.contains("M_2^(1/2)"));
            assertTrue(rightCard.contains("M_4^(1/4)"));
            assertTrue(rightCard.contains("0.0% tail leak"));
            assertTrue(rightCard.contains("GAM-1 EQ-12"));
            assertTrue(fullReport.contains("measurement != evidence != belief update != action"));
            assertTrue(singleIns03.contains("INS 0x03 Kloster Witness"));
            assertFalse(leftCard.contains("\u2014"));
            assertFalse(rightCard.contains("\u2014"));
            assertFalse(fullReport.contains("\u2014"));
            assertFalse(singleIns03.contains("\u2014"));
        }

        // Exact Default preset APDU vector parity check.
        CellSession defaultSession = new CellSession();
        CellActivity.UnifiedWitnessResult def = CellActivity.executeUnifiedWitness(
                defaultSession,
                CellActivity.Preset.DEFAULT.probabilities,
                CellActivity.Preset.DEFAULT.tauMin,
                CellActivity.Preset.DEFAULT.tauMax);
        assertEquals("800200000A0666599A199A0A3D028F", def.snapshot.tinyMeasureRequestHex);
        assertEquals("00030001000406669000", def.snapshot.tinyMeasureResponseHex);
        assertEquals("800300000C0666199A599A199A0A3D028F", def.snapshot.tinyWitnessRequestHex);
        assertEquals("000300012A3F44B49000", def.snapshot.tinyWitnessResponseHex);

        // Input validation guards reject reversed thresholds, non-simplex sums, and null session.
        assertThrowsIllegal(() -> CellActivity.executeUnifiedWitness(
                new CellSession(), "0.5, 0.5", "0.40", "0.10"));
        assertThrowsIllegal(() -> CellActivity.executeUnifiedWitness(
                new CellSession(), "0.5, 0.2", "0.05", "0.20"));
        assertThrowsIllegal(() -> CellActivity.executeUnifiedWitness(
                null, "0.5, 0.5", "0.05", "0.20"));
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) {
            return;
        }
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) {
                deleteRecursively(child);
            }
        }
        //noinspection ResultOfMethodCallIgnored
        file.delete();
    }

    private static void assertThrowsIllegal(Runnable action) {
        try {
            action.run();
            fail("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // Expected.
        }
    }
}
