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
}
