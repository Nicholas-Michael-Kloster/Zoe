package research.zoetic.zoe;

import android.view.Surface;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/**
 * Pure-JVM unit tests for {@link ZoeGyroscopeEngine.AttitudeFilter} and its anti-blur
 * {@link LiveVisionStreamEngine} Guided Vision integration.
 */
public final class ZoeGyroscopeEngineTest {

    @Test
    public void uprightLevelQuaternionReportsZeroRollZeroPitchSteady() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        // Phone held vertically upright in portrait (rotated +90 deg around X axis from flat table):
        // q = (sin(45°), 0, 0, cos(45°)) -> camera forward (-Z) horizontal, device +Y straight up
        float s = (float) Math.sin(Math.PI / 4.0);
        float c = (float) Math.cos(Math.PI / 4.0);
        ZoeGyroscopeEngine.Snapshot snap = filter.ingestQuaternion(s, 0f, 0f, c, 1000L, "game_rotation_vector");

        assertEquals(0f, snap.pitchDeg, 0.8f);
        assertEquals(0f, snap.rollDeg, 0.8f);
        assertTrue(snap.horizonLevel);
        assertTrue(snap.frameSharpEnough);
        assertEquals(ZoeGyroscopeEngine.MotionState.STEADY, snap.motionState);
        assertTrue(snap.justLeveled);
        assertTrue(snap.formatVisionAttitudeTag().contains("level and steady"));
    }

    @Test
    public void fastGyroAngularVelocityTriggersAntiBlurGateAndRecoversWhenSteady() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        // Seed steady attitude
        filter.updateFromEuler(2f, 1f, 90f, 1000L, "game_rotation_vector");

        // Feed fast hand shake (1.2 rad/s ~= 68.7 deg/s)
        for (int i = 0; i < 6; i++) {
            filter.ingestGyroRadPerSec(0.9f, 0.8f, 0.0f);
        }
        ZoeGyroscopeEngine.Snapshot shaking = filter.updateFromEuler(4f, 12f, 105f, 1060L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.FAST_MOTION, shaking.motionState);
        assertFalse(shaking.frameSharpEnough);
        assertTrue(shaking.compactHudLabel().contains("HOLD STEADY"));

        // Verify LiveVisionStreamEngine skips blurry frames while gyro fast motion is active
        LiveVisionStreamEngine stream = new LiveVisionStreamEngine();
        byte[] thumb1 = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        byte[] thumb2 = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        for (int i = 0; i < thumb2.length; i++) thumb2[i] = (byte) 180;

        assertTrue(stream.evaluateAnalyzeGate(thumb1, 1000L).shouldEmit); // first_frame always allowed
        stream.setGyroMotionFast(true);
        LiveVisionStreamEngine.GateDecision blocked = stream.evaluateAnalyzeGate(thumb2, 1800L);
        assertFalse(blocked.shouldEmit);
        assertEquals("gyro_blur_hold", blocked.reason);

        // Once steady again, sharp frame immediately emits
        stream.setGyroMotionFast(false);
        LiveVisionStreamEngine.GateDecision resumed = stream.evaluateAnalyzeGate(thumb2, 1900L);
        assertTrue(resumed.shouldEmit);
    }

    @Test
    public void tiltDownSafetyRestRequiresSustainedHoldAndExitsWithHysteresis() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        // Seed straight-down orientation (-72 deg)
        ZoeGyroscopeEngine.Snapshot s0 = filter.updateFromEuler(-72f, 0f, 0f, 1000L, "game_rotation_vector");
        assertFalse(s0.motionState == ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST);

        // Brief 400ms dip must NOT falsely enter rest
        ZoeGyroscopeEngine.Snapshot s1 = filter.updateFromEuler(-72f, 0f, 0f, 1400L, "game_rotation_vector");
        assertFalse(s1.motionState == ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST);

        // Sustained >= 750ms enters TILTED_DOWN_REST
        ZoeGyroscopeEngine.Snapshot s2 = filter.updateFromEuler(-72f, 0f, 0f, 1850L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST, s2.motionState);
        assertFalse(s2.frameSharpEnough);

        // Slight lift to -55 deg stays in rest due to hysteresis
        ZoeGyroscopeEngine.Snapshot s3 = filter.updateFromEuler(-55f, 0f, 0f, 2000L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST, s3.motionState);

        // Raising back to horizontal (0 deg) exits rest cleanly
        ZoeGyroscopeEngine.Snapshot s4 = s3;
        for (int i = 0; i < 12; i++) {
            s4 = filter.updateFromEuler(0f, 0f, 0f, 2100L + i * 40L, "game_rotation_vector");
        }
        assertFalse(s4.motionState == ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST);
    }

    @Test
    public void gravityFallbackAndDisplayRotationRemappingWorkCleanly() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        // Portrait upright: gravity along +Y (0, +9.81, 0) -> level pitch 0, roll 0
        ZoeGyroscopeEngine.Snapshot portrait = filter.ingestGravityVector(0f, 9.81f, 0f, 1000L, "gravity_complementary");
        assertEquals(0f, portrait.pitchDeg, 1.0f);
        assertEquals(0f, portrait.rollDeg, 1.0f);
        assertTrue(portrait.horizonLevel);

        // Landscape ROTATION_90: gravity along +X (+9.81, 0, 0) -> level pitch 0, roll 0
        filter.reset();
        filter.setDisplayRotation(Surface.ROTATION_90);
        ZoeGyroscopeEngine.Snapshot landscape = filter.ingestGravityVector(9.81f, 0f, 0f, 2000L, "gravity_complementary");
        assertEquals(0f, landscape.pitchDeg, 1.0f);
        assertEquals(0f, landscape.rollDeg, 1.0f);
        assertTrue(landscape.horizonLevel);
    }

    @Test
    public void rollGuidanceProvidesAccessibleDirectionalCue() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        ZoeGyroscopeEngine.Snapshot tiltedRight = filter.updateFromEuler(0f, 14f, 0f, 1000L, "game_rotation_vector");
        assertFalse(tiltedRight.horizonLevel);
        assertTrue(tiltedRight.guidanceCue.toLowerCase().contains("left"));

        filter.reset();
        ZoeGyroscopeEngine.Snapshot tiltedLeft = filter.updateFromEuler(0f, -14f, 0f, 2000L, "game_rotation_vector");
        assertFalse(tiltedLeft.horizonLevel);
        assertTrue(tiltedLeft.guidanceCue.toLowerCase().contains("right"));
    }

    @Test
    public void flatOnDeskGimbalPoleHoldsRollSteady() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        // Flat face-up on a desk with tiny x/y sensor noise near the -90 deg nadir pole
        ZoeGyroscopeEngine.Snapshot flat = filter.ingestGravityVector(0.18f, 0.21f, 9.80f, 1000L, "gravity_complementary");
        assertTrue("Expected steep downward pitch", flat.pitchDeg < -85f);
        assertEquals("Roll should stay stabilized at 0 deg near gimbal pole", 0f, flat.rollDeg, 0.5f);
    }

    @Test
    public void motionBlurRiskDistinguishesFastMotionFromTiltedDownRest() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        ZoeGyroscopeEngine.Snapshot steady = filter.updateFromEuler(0f, 0f, 0f, 1000L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.STEADY, steady.motionState);
        assertTrue(steady.frameSharpEnough);
        assertFalse(steady.motionBlurRisk);

        // Sustained downward desk tilt enters TILTED_DOWN_REST:
        // frameSharpEnough stays false (compat), while motionBlurRisk MUST be false
        filter.reset();
        filter.updateFromEuler(-70f, 0f, 0f, 1200L, "game_rotation_vector");
        ZoeGyroscopeEngine.Snapshot deskTilt = filter.updateFromEuler(-70f, 0f, 0f, 2100L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST, deskTilt.motionState);
        assertFalse(deskTilt.frameSharpEnough);
        assertFalse(deskTilt.motionBlurRisk);

        // Fast shake when upright triggers both !frameSharpEnough and motionBlurRisk
        filter.reset();
        filter.updateFromEuler(0f, 0f, 0f, 3000L, "game_rotation_vector");
        for (int i = 0; i < 6; i++) {
            filter.ingestGyroRadPerSec(1.1f, 0.9f, 0.0f);
        }
        ZoeGyroscopeEngine.Snapshot shaking = filter.updateFromEuler(2f, 10f, 20f, 3060L, "game_rotation_vector");
        assertEquals(ZoeGyroscopeEngine.MotionState.FAST_MOTION, shaking.motionState);
        assertFalse(shaking.frameSharpEnough);
        assertTrue(shaking.motionBlurRisk);
    }

    @Test
    public void liveVisionStreamCapsBlurHoldForLiveStreamingAndAnalysis() {
        assertEquals(850L, LiveVisionStreamEngine.MAX_BLUR_HOLD_MS);
        assertEquals(1_200L, LiveVisionStreamEngine.MAX_ANALYZE_BLUR_HOLD_MS);

        LiveVisionStreamEngine stream = new LiveVisionStreamEngine();
        byte[] thumb1 = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        byte[] thumb2 = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        for (int i = 0; i < thumb2.length; i++) thumb2[i] = (byte) 190;

        long t0 = 10_000L;
        assertTrue(stream.evaluateLiveApiStreamGate(thumb1, t0).shouldEmit);
        assertTrue(stream.evaluateAnalyzeGate(thumb1, t0).shouldEmit);

        // Even while continuous fast panning is active, holds are capped cleanly
        stream.setGyroMotionFast(true);

        LiveVisionStreamEngine.GateDecision holdLive = stream.evaluateLiveApiStreamGate(thumb2, t0 + 700L);
        assertFalse(holdLive.shouldEmit);
        assertEquals("gyro_blur_hold", holdLive.reason);

        LiveVisionStreamEngine.GateDecision emitLive = stream.evaluateLiveApiStreamGate(thumb2, t0 + 850L);
        assertTrue(emitLive.shouldEmit);
        assertEquals("motion_stream", emitLive.reason);

        LiveVisionStreamEngine.GateDecision holdAnalyze = stream.evaluateAnalyzeGate(thumb2, t0 + 950L);
        assertFalse(holdAnalyze.shouldEmit);
        assertEquals("gyro_blur_hold", holdAnalyze.reason);

        LiveVisionStreamEngine.GateDecision emitAnalyze = stream.evaluateAnalyzeGate(thumb2, t0 + 1_200L);
        assertTrue(emitAnalyze.shouldEmit);
        assertEquals("scene_motion", emitAnalyze.reason);
    }

    @Test
    public void estimatedLiveFpsTracksAdaptiveAndStreamRatesAccurately() {
        LiveVisionStreamEngine stream = new LiveVisionStreamEngine();
        byte[] thumbA = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        byte[] thumbB = new byte[LiveVisionStreamEngine.THUMB_BYTES];
        for (int i = 0; i < thumbB.length; i++) thumbB[i] = (byte) 200;

        long t0 = 50_000L;
        assertTrue(stream.evaluateLiveApiStreamGate(thumbA, t0).shouldEmit);
        assertTrue(stream.evaluateLiveApiStreamGate(thumbB, t0 + 700L).shouldEmit);
        assertTrue(stream.evaluateLiveApiStreamGate(thumbA, t0 + 1_400L).shouldEmit);
        assertTrue(stream.evaluateLiveApiStreamGate(thumbB, t0 + 2_100L).shouldEmit);

        double streamOnlyFps = stream.estimatedLiveFps(t0 + 2_100L);
        assertEquals(1.4, streamOnlyFps, 0.2);

        // Adaptive interval 400ms -> ~2.5 FPS without artificial 2.0 FPS ceiling
        stream.reset();
        stream.configureAdaptiveInterval(400L);
        assertTrue(stream.evaluateAnalyzeGate(thumbA, t0).shouldEmit);
        assertTrue(stream.evaluateAnalyzeGate(thumbB, t0 + 400L).shouldEmit);
        assertTrue(stream.evaluateAnalyzeGate(thumbA, t0 + 800L).shouldEmit);
        assertTrue(stream.evaluateAnalyzeGate(thumbB, t0 + 1_200L).shouldEmit);
        assertEquals(2.5, stream.estimatedLiveFps(t0 + 1_200L), 0.15);
    }

    @Test
    public void attitudeFilterStoresRemappedRotationMatrixAndHorizonViewSkipsSmallDeltas() {
        ZoeGyroscopeEngine.AttitudeFilter filter = new ZoeGyroscopeEngine.AttitudeFilter();
        float[] mat = new float[9];
        assertFalse(filter.copyLatestRotationMatrix(mat));

        float s = (float) Math.sin(Math.PI / 4.0);
        float c = (float) Math.cos(Math.PI / 4.0);
        filter.ingestQuaternion(s, 0f, 0f, c, 1000L, "game_rotation_vector");
        assertTrue(filter.copyLatestRotationMatrix(mat));
        // Determinant / unit row norm check
        float row0NormSq = mat[0] * mat[0] + mat[1] * mat[1] + mat[2] * mat[2];
        assertEquals(1.0f, row0NormSq, 1e-4f);

        ZoeGyroscopeEngine.Snapshot base = new ZoeGyroscopeEngine.Snapshot(
                1.0f, 2.0f, 0f, 2.0f, 0.95f, true, true, false,
                ZoeGyroscopeEngine.MotionState.STEADY, "Level & steady", "game_rotation_vector", 1000L);
        ZoeGyroscopeEngine.Snapshot tiny = new ZoeGyroscopeEngine.Snapshot(
                1.08f, 2.10f, 0f, 2.0f, 0.95f, true, true, false,
                ZoeGyroscopeEngine.MotionState.STEADY, "Level & steady", "game_rotation_vector", 1033L);
        ZoeGyroscopeEngine.Snapshot moved = new ZoeGyroscopeEngine.Snapshot(
                1.08f, 2.25f, 0f, 2.0f, 0.95f, true, true, false,
                ZoeGyroscopeEngine.MotionState.STEADY, "Level & steady", "game_rotation_vector", 1066L);
        ZoeGyroscopeEngine.Snapshot stateChanged = new ZoeGyroscopeEngine.Snapshot(
                1.08f, 2.10f, 0f, 35.0f, 0.45f, true, false, false,
                ZoeGyroscopeEngine.MotionState.FAST_MOTION, "Hold steady", "game_rotation_vector", 1100L);

        assertTrue(ZoeGyroscopeHorizonView.shouldRedraw(null, 0f, 0f, false, base));
        assertFalse(ZoeGyroscopeHorizonView.shouldRedraw(base, 2.0f, 1.0f, true, tiny));
        assertTrue(ZoeGyroscopeHorizonView.shouldRedraw(base, 2.0f, 1.0f, true, moved));
        assertTrue(ZoeGyroscopeHorizonView.shouldRedraw(base, 2.0f, 1.0f, true, stateChanged));
    }
}
