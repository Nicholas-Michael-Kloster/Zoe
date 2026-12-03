package research.zoetic.zoe;

import org.junit.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

/**
 * Deterministic JVM unit tests for ZoeGuidedVisionMathEngine covering every ported
 * mathematical formulation (RMSNorm, orthogonal axial 2D RoPE, Dual-Softmax gating,
 * INT8 affine quantization + zero-GC dequantizeAffineInt8Into, thread-safe RingBuffer,
 * GIoU, EMA hazard hysteresis, strictly clamped 0.70/0.30 Adaptive FPS, FIFO eviction,
 * all 9-Sister LoRA profiles, constitutional invariants, and ZOE_GV_MATH telemetry).
 */
public final class ZoeGuidedVisionMathEngineTest {

    @Test
    public void constitutionalInvariantsAreEnforced() {
        assertTrue(ZoeGuidedVisionMathEngine.ADVISORY_ONLY);
        assertFalse(ZoeGuidedVisionMathEngine.CLINICAL_ACTION_AUTHORIZED);
    }

    @Test
    public void rmsNormProducesUnitRmsAndHandlesNaN() {
        float[] vec = {3.0f, -4.0f, 5.0f, -2.0f, 1.0f, 6.0f, -3.0f, 2.0f};
        ZoeGuidedVisionMathEngine.rmsNormInPlace(vec, null, 1e-6f);
        double sumSq = 0.0;
        for (float v : vec) {
            sumSq += (double) v * v;
        }
        double rms = Math.sqrt(sumSq / vec.length);
        assertEquals(1.0, rms, 1e-3);

        float[] bad = {Float.NaN, Float.POSITIVE_INFINITY, 2.0f, -2.0f};
        ZoeGuidedVisionMathEngine.rmsNormInPlace(bad, null, 1e-5f);
        for (float v : bad) {
            assertTrue(Float.isFinite(v));
        }
    }

    @Test
    public void orthogonalAxial2DRoPEDistinguishesTransposedCoordinatesAndPreservesNorm() {
        float[] src = {0.2f, 0.5f, 0.8f, 1.1f, 0.3f, 0.6f, 0.9f, 1.2f};
        float[] rot02 = new float[8];
        float[] rot20 = new float[8];

        ZoeGuidedVisionMathEngine.applyOrthogonalAxial2DRoPE(src, 0, 2, rot02);
        ZoeGuidedVisionMathEngine.applyOrthogonalAxial2DRoPE(src, 2, 0, rot20);

        float maxDiff = 0.0f;
        for (int i = 0; i < 8; i++) {
            maxDiff = Math.max(maxDiff, Math.abs(rot02[i] - rot20[i]));
        }
        assertTrue("Axial 2D RoPE must distinguish (0,2) from (2,0), diff=" + maxDiff, maxDiff > 0.1f);

        assertEquals(l2Norm(src), l2Norm(rot02), 1e-4f);
        assertEquals(l2Norm(src), l2Norm(rot20), 1e-4f);
    }

    @Test
    public void dualSoftmaxModalityGatingSuppressesDegradedCameraOrNoisyAudio() {
        // Dark/blurred camera (visual=0.1) + clear speech (acoustic=0.9) -> audio dominates
        float[] darkScene = ZoeGuidedVisionMathEngine.computeDualSoftmaxGate(0.10f, 0.90f, 0.0f, 0.0f);
        assertEquals(1.0f, darkScene[0] + darkScene[1], 1e-5f);
        assertTrue("Audio gate should dominate in dark/blurry camera", darkScene[1] > 0.80f);

        // Crisp steady camera (visual=0.92) + noisy room (acoustic=0.15) -> vision dominates
        float[] noisyRoom = ZoeGuidedVisionMathEngine.computeDualSoftmaxGate(0.92f, 0.15f, 0.0f, 0.0f);
        assertEquals(1.0f, noisyRoom[0] + noisyRoom[1], 1e-5f);
        assertTrue("Visual gate should dominate in noisy room", noisyRoom[0] > 0.80f);
    }

    @Test
    public void affineInt8QuantizationRoundTripsAndZeroGcIntoBufferMatches() {
        float[] vec = {-1.5f, -0.75f, -0.1f, 0.0f, 0.25f, 0.6f, 1.1f, 1.75f};
        ZoeGuidedVisionMathEngine.QuantizedInt8Vector qv =
                ZoeGuidedVisionMathEngine.quantizeAffineInt8(vec, 1000L);
        float[] recon = ZoeGuidedVisionMathEngine.dequantizeAffineInt8(qv);
        float maxStep = (1.75f - (-1.5f)) / 255.0f;
        for (int i = 0; i < vec.length; i++) {
            assertEquals(vec[i], recon[i], maxStep + 1e-4f);
        }

        float[] scratch = new float[10];
        scratch[8] = 99.0f;
        scratch[9] = -99.0f;
        ZoeGuidedVisionMathEngine.dequantizeAffineInt8Into(qv, scratch);
        for (int i = 0; i < vec.length; i++) {
            assertEquals(recon[i], scratch[i], 1e-6f);
        }
        assertEquals(0.0f, scratch[8], 1e-6f);
        assertEquals(0.0f, scratch[9], 1e-6f);

        ZoeGuidedVisionMathEngine.dequantizeAffineInt8Into(null, scratch);
        for (float v : scratch) {
            assertEquals(0.0f, v, 1e-6f);
        }

        // Constant non-zero vectors (positive and negative) must round-trip tightly
        float[] constPos = {5.0f, 5.0f, 5.0f, 5.0f, 5.0f, 5.0f, 5.0f, 5.0f};
        float[] reconPos = ZoeGuidedVisionMathEngine.dequantizeAffineInt8(
                ZoeGuidedVisionMathEngine.quantizeAffineInt8(constPos, 2000L));
        for (float v : reconPos) {
            assertEquals(5.0f, v, 1e-4f);
        }

        float[] constNeg = {-5.0f, -5.0f, -5.0f, -5.0f, -5.0f, -5.0f, -5.0f, -5.0f};
        float[] reconNeg = ZoeGuidedVisionMathEngine.dequantizeAffineInt8(
                ZoeGuidedVisionMathEngine.quantizeAffineInt8(constNeg, 3000L));
        for (float v : reconNeg) {
            assertEquals(-5.0f, v, 1e-4f);
        }
    }

    @Test
    public void ringBufferHandlesEmptyReadAndChronologicalWraparound() {
        ZoeGuidedVisionMathEngine.DescriptorRingBuffer rb =
                new ZoeGuidedVisionMathEngine.DescriptorRingBuffer(4);
        assertEquals(0, rb.getChronologicalWindow(4).length);

        for (int i = 1; i <= 6; i++) {
            rb.push(ZoeGuidedVisionMathEngine.quantizeAffineInt8(new float[]{i}, i * 100L));
        }
        assertEquals(4, rb.size());
        ZoeGuidedVisionMathEngine.QuantizedInt8Vector[] win = rb.getChronologicalWindow(4);
        assertEquals(4, win.length);
        assertEquals(300L, win[0].timestampMs);
        assertEquals(400L, win[1].timestampMs);
        assertEquals(500L, win[2].timestampMs);
        assertEquals(600L, win[3].timestampMs);
    }

    @Test
    public void giouMatchesExactIdentityAndDisjointBounds() {
        ZoeGuidedVisionMathEngine.NormalizedBox a =
                new ZoeGuidedVisionMathEngine.NormalizedBox(0.5f, 0.5f, 0.4f, 0.4f);
        assertEquals(1.0f, ZoeGuidedVisionMathEngine.computeGiou(a, a), 1e-5f);

        ZoeGuidedVisionMathEngine.NormalizedBox far =
                new ZoeGuidedVisionMathEngine.NormalizedBox(0.1f, 0.1f, 0.1f, 0.1f);
        float giou = ZoeGuidedVisionMathEngine.computeGiou(a, far);
        assertTrue("Disjoint boxes must have negative GIoU >= -1, got " + giou, giou >= -1.0f && giou < 0.0f);
    }

    @Test
    public void adaptiveFpsStrictlyRespectsMinAndMaxClampsAndMatches070_030Parity() {
        float calm = ZoeGuidedVisionMathEngine.computeAdaptiveFps(0.0f, 0.0f, 0.45f, 1.25f, 2.85f);
        float mid = ZoeGuidedVisionMathEngine.computeAdaptiveFps(0.15f, 0.15f, 0.45f, 1.25f, 2.85f);
        float peak = ZoeGuidedVisionMathEngine.computeAdaptiveFps(1.0f, 1.0f, 0.45f, 1.25f, 2.85f);
        float extreme = ZoeGuidedVisionMathEngine.computeAdaptiveFps(9.0f, 9.0f, 0.45f, 1.25f, 2.85f);

        assertEquals(0.45f, calm, 1e-4f);
        assertEquals(1.25f, mid, 1e-4f);
        assertTrue(calm < mid && mid < peak);
        assertEquals(2.85f, peak, 1e-4f);
        assertEquals(2.85f, extreme, 1e-4f);

        // Exact cross-layer parity check for 0.70 * hazard + 0.30 * motion
        float lowSlope = ZoeGuidedVisionMathEngine.computeAdaptiveFps(0.20f, 0.0f, 0.45f, 1.25f, 2.85f);
        float expectedLow = 0.45f + (0.14f / 0.15f) * (1.25f - 0.45f);
        assertEquals(expectedLow, lowSlope, 1e-5f);

        float highSlope = ZoeGuidedVisionMathEngine.computeAdaptiveFps(0.50f, 0.20f, 0.45f, 1.25f, 2.85f);
        float expectedHigh = 1.25f + ((0.41f - 0.15f) / 0.85f) * (2.85f - 1.25f);
        assertEquals(expectedHigh, highSlope, 1e-5f);
    }

    @Test
    public void allNineCanonicalSistersResolveDistinctLoraProfilesWithZoeFallback() {
        String[] sisters = {"zoe", "gemma", "tosi", "mono", "tetra", "eliza", "sage", "flora", "lumen"};
        for (String key : sisters) {
            ZoeGuidedVisionMathEngine.SisterLoraProfile p =
                    ZoeGuidedVisionMathEngine.SisterLoraProfile.forSister(" " + key.toUpperCase() + " ");
            assertEquals(key, p.sisterKey);
            assertTrue(p.hazardGain >= 1.0f);
            assertTrue(p.spatialFocusGain > 0.5f);
        }
        assertEquals("zoe", ZoeGuidedVisionMathEngine.SisterLoraProfile.forSister(null).sisterKey);
        assertEquals("zoe", ZoeGuidedVisionMathEngine.SisterLoraProfile.forSister("unknown").sisterKey);
    }

    @Test
    public void fullFramePipelineTracksHazardHysteresisRoiAndZeroEmDashTags() {
        ZoeGuidedVisionMathEngine engine = new ZoeGuidedVisionMathEngine();
        engine.setActiveSister("tetra");
        engine.updateAudioTelemetry(0.45f, 0.05f);

        // Structured bright-corner 8x8 frame -> steady & safe
        byte[] sharpThumb = new byte[64];
        for (int y = 0; y < 8; y++) {
            for (int x = 0; x < 8; x++) {
                int val = (x >= 4 && y >= 4) ? 210 : 95;
                sharpThumb[y * 8 + x] = (byte) val;
            }
        }
        ZoeGuidedVisionMathEngine.FrameStepSnapshot calm =
                engine.processFrame(sharpThumb, 0.95f, 3.0f, 0.02f, 1000L);
        assertNotNull(calm);
        assertFalse(calm.hazardAlertActive);
        assertEquals("safe", calm.dominantHazardTag);
        assertTrue(calm.safeProbability > 0.80f);
        assertTrue(calm.recommendedAnalyzeIntervalMs >= 350L && calm.recommendedAnalyzeIntervalMs <= 2200L);
        assertFalse("Tag must never contain U+2014 em dash", calm.formatVisionMathTag().contains("\u2014"));
        assertFalse("HUD badge must never contain U+2014 em dash", calm.formatHudBadge().contains("\u2014"));

        // Sustained fast pan blur -> EMA crosses enter threshold (0.55) cleanly without single-frame flicker
        ZoeGuidedVisionMathEngine.FrameStepSnapshot blurSnap = calm;
        for (int i = 1; i <= 6; i++) {
            blurSnap = engine.processFrame(sharpThumb, 0.15f, 120.0f, 0.55f, 1000L + i * 200L);
        }
        assertTrue("Sustained rapid pan should activate EMA hazard alert", blurSnap.hazardAlertActive);
        assertTrue("Adaptive FPS must accelerate under hazard", blurSnap.recommendedAnalyzeFps > calm.recommendedAnalyzeFps);

        // Recover smoothly back to calm -> hysteresis clears alert cleanly
        ZoeGuidedVisionMathEngine.FrameStepSnapshot recovered = blurSnap;
        for (int i = 1; i <= 8; i++) {
            recovered = engine.processFrame(sharpThumb, 0.96f, 2.0f, 0.01f, 3000L + i * 200L);
        }
        assertFalse("Steady recovery must clear hysteresis alert", recovered.hazardAlertActive);

        // FIFO context eviction stays strictly bounded
        for (int i = 0; i < 50; i++) {
            engine.recordContextToken("turn_" + i);
        }
        ZoeGuidedVisionMathEngine.FrameStepSnapshot bounded =
                engine.processFrame(sharpThumb, 0.96f, 2.0f, 0.01f, 6000L);
        assertEquals(1.0f, bounded.kvUtilization, 1e-5f);

        // Verify ZOE_GV_MATH telemetry emission and formatting
        List<String> tags = new ArrayList<>();
        List<String> lines = new ArrayList<>();
        LiveTelemetryLogger logger = new LiveTelemetryLogger((t, l) -> {
            tags.add(t);
            lines.add(l);
        });
        String mathLine = logger.logMathSnapshot(engine.getTotalSteps(), bounded);
        assertEquals(1, tags.size());
        assertEquals(LiveTelemetryLogger.MATH_TAG, tags.get(0));
        assertEquals(mathLine, lines.get(0));
        assertTrue(mathLine.contains("sister=tetra"));
        assertTrue(mathLine.contains("kv_util=1.00"));
        assertFalse(mathLine.contains("\n"));
        assertFalse(mathLine.contains("\u2014"));

        engine.reset();
        assertEquals(0L, engine.getTotalSteps());
    }

    private static float l2Norm(float[] v) {
        double s = 0.0;
        for (float x : v) s += (double) x * x;
        return (float) Math.sqrt(s);
    }
}
