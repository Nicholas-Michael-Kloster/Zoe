package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Pattern;

/**
 * Pure-JVM unit tests for {@link ZoePresenceState} and {@link ZoeBodyPresenceWebView}
 * sandbox/origin pinning, ROI-to-gaze mapping, gyroscope counter-tilt, emotion/voice mapping,
 * JSON escaping, and constitutional invariants.
 */
public final class ZoePresenceStateTest {

    @Test
    public void constitutionalInvariantsAreStrictlyEnforced() {
        assertTrue(ZoePresenceState.ADVISORY_ONLY);
        assertFalse(ZoePresenceState.CLINICAL_ACTION_AUTHORIZED);
        assertFalse(ZoePresenceState.CURE_CLAIM);
        assertTrue(ZoePresenceState.WET_LAB_VALIDATION_REQUIRED);
        assertFalse(ZoePresenceState.SENTIENCE_CLAIMED);
        assertFalse(ZoePresenceState.ZOE_CLONE_CLAIMED);
        assertFalse(ZoePresenceState.L5_AGI_QUALIFIED);
    }

    @Test
    public void clampsAndSanitizesOutOfBoundsAndNonFiniteInputs() {
        ZoePresenceState state = new ZoePresenceState.Builder()
                .setGaze(9.0f, -4.5f)
                .setHeadPoseDeg(99.0f, -80.0f, 45.0f)
                .setEmotion("EXCITED_INVALID")
                .setSmileWeight(2.5f)
                .setBrowRaise(-3.0f)
                .setBlinkOverride(1.8f)
                .setVoiceEnergy(Float.NaN)
                .setBreathRateHz(0.99f)
                .setRoi(1.5f, -0.4f, 0.001f, 3.0f)
                .setActiveSisterKey("Lumen!@#")
                .setStabilityScore(Float.POSITIVE_INFINITY)
                .setBackdropMode("neon_invalid")
                .setFocalLengthMm(200)
                .setPresenceMode(true)
                .build();

        assertEquals(1.0f, state.gazeX, 1e-5f);
        assertEquals(-1.0f, state.gazeY, 1e-5f);
        assertEquals(22.0f, state.headYawDeg, 1e-5f);
        assertEquals(-16.0f, state.headPitchDeg, 1e-5f);
        assertEquals(18.0f, state.headRollDeg, 1e-5f);
        assertEquals(ZoePresenceState.EMOTION_CALM, state.emotion);
        assertEquals(1.0f, state.smileWeight, 1e-5f);
        assertEquals(-0.5f, state.browRaise, 1e-5f);
        assertEquals(1.0f, state.blinkOverride, 1e-5f);
        assertEquals(0.0f, state.voiceEnergy, 1e-5f);
        assertEquals(0.45f, state.breathRateHz, 1e-5f);
        assertEquals(1.0f, state.roiCx, 1e-5f);
        assertEquals(0.0f, state.roiCy, 1e-5f);
        assertEquals(0.05f, state.roiW, 1e-5f);
        assertEquals(1.0f, state.roiH, 1e-5f);
        assertEquals("lumen", state.activeSisterKey);
        assertEquals(0.0f, state.stabilityScore, 1e-5f);
        assertEquals(ZoePresenceState.BACKDROP_STUDIO, state.backdropMode);
        assertEquals(ZoePresenceState.FOCAL_FACE_MM, state.focalLengthMm);
        assertTrue(state.presenceMode);

        // Negative blinkOverride collapses cleanly to -1.0 auto blink
        ZoePresenceState autoBlink = new ZoePresenceState.Builder().setBlinkOverride(-0.3f).build();
        assertEquals(-1.0f, autoBlink.blinkOverride, 1e-5f);
    }

    @Test
    public void mapsRoiAndGyroCounterTiltAccurately() {
        ZoeGuidedVisionMathEngine.NormalizedBox roi =
                new ZoeGuidedVisionMathEngine.NormalizedBox(0.80f, 0.25f, 0.30f, 0.28f);
        ZoeGuidedVisionMathEngine.FrameStepSnapshot vision =
                new ZoeGuidedVisionMathEngine.FrameStepSnapshot(
                        1_000L, 0.72f, 0.28f, 0.96f, 0.04f, 0.04f, false, "safe",
                        1.25f, 800L, 30.0f, roi, 0.92f, 0.02f, 4, 0.1f, 50L, "tetra");
        ZoeGyroscopeEngine.Snapshot gyro = new ZoeGyroscopeEngine.Snapshot(
                10.0f, 20.0f, 45.0f, 3.0f, 0.91f, false, true, false,
                ZoeGyroscopeEngine.MotionState.STEADY, "Tilt slightly left", "game_rotation_vector", 1_000L);

        ZoePresenceState state = ZoePresenceState.fromVisionAndGyro(
                vision, gyro, "SPEAKING", 0.65f, "tetra",
                ZoePresenceState.BACKDROP_TRANSPARENT, ZoePresenceState.FOCAL_FULL_MM, true);

        // gazeX = 2 * (0.80 - 0.50) = +0.60, gazeY = 2 * (0.50 - 0.25) = +0.50
        assertEquals(0.60f, state.gazeX, 1e-3f);
        assertEquals(0.50f, state.gazeY, 1e-3f);
        assertTrue("Head yaw should follow right-side ROI", state.headYawDeg > 5.0f);
        assertTrue("Head roll should counter-tilt against +20 deg device roll", state.headRollDeg < -5.0f);
        assertFalse(state.horizonLevel);
        assertEquals(0.91f, state.stabilityScore, 1e-4f);
        assertEquals(ZoePresenceState.EMOTION_WARM, state.emotion);
        assertTrue(state.smileWeight > 0.4f);
        assertEquals(0.65f, state.voiceEnergy, 1e-4f);
        assertEquals("tetra", state.activeSisterKey);
        assertEquals(ZoePresenceState.BACKDROP_TRANSPARENT, state.backdropMode);
        assertEquals(ZoePresenceState.FOCAL_FULL_MM, state.focalLengthMm);
        assertTrue(state.presenceMode);
    }

    @Test
    public void mapsOrbStatesAndHazardAlertToExpectedEmotions() {
        ZoeGyroscopeEngine.Snapshot levelGyro = ZoeGyroscopeEngine.Snapshot.neutral();

        ZoePresenceState listening = ZoePresenceState.fromVisionAndGyro(
                null, levelGyro, "LISTENING", 0.1f, "zoe", "studio", 85, true);
        assertEquals(ZoePresenceState.EMOTION_ATTENTIVE, listening.emotion);

        ZoePresenceState thinking = ZoePresenceState.fromVisionAndGyro(
                null, levelGyro, "THINKING", 0.0f, "sage", "vellum", 85, true);
        assertEquals(ZoePresenceState.EMOTION_CURIOUS, thinking.emotion);
        assertEquals(ZoePresenceState.BACKDROP_VELLUM, thinking.backdropMode);

        ZoeGuidedVisionMathEngine.FrameStepSnapshot hazardVision =
                new ZoeGuidedVisionMathEngine.FrameStepSnapshot(
                        2_000L, 0.30f, 0.70f, 0.22f, 0.78f, 0.65f, true, "motion_blur",
                        2.5f, 400L, 45.0f, new ZoeGuidedVisionMathEngine.NormalizedBox(0.5f, 0.5f, 0.4f, 0.4f),
                        0.5f, 0.4f, 6, 0.2f, 70L, "mono");
        ZoePresenceState caution = ZoePresenceState.fromVisionAndGyro(
                hazardVision, levelGyro, "SPEAKING", 0.4f, "mono", "transparent", 50, true);
        assertEquals(ZoePresenceState.EMOTION_CAUTION, caution.emotion);
        assertTrue(caution.hazardAlertActive);
    }

    @Test
    public void jsonSerializationEscapesStringsAndMatchesContractKeys() {
        ZoePresenceState state = ZoePresenceState.neutral();
        String json = state.toJson();

        List<String> requiredKeys = Arrays.asList(
                "\"gazeX\":", "\"gazeY\":",
                "\"headYawDeg\":", "\"headPitchDeg\":", "\"headRollDeg\":",
                "\"emotion\":", "\"smileWeight\":", "\"browRaise\":", "\"blinkOverride\":",
                "\"voiceEnergy\":", "\"breathRateHz\":",
                "\"roi\":{", "\"cx\":", "\"cy\":", "\"w\":", "\"h\":",
                "\"hazardAlertActive\":", "\"activeSisterKey\":",
                "\"horizonLevel\":", "\"stabilityScore\":",
                "\"backdropMode\":", "\"focalLengthMm\":", "\"presenceMode\":"
        );
        for (String k : requiredKeys) {
            assertTrue("Missing JSON key " + k + " in " + json, json.contains(k));
        }
        assertFalse("JSON must never contain U+2014 em dash", json.contains("\u2014"));

        String escaped = ZoePresenceState.escapeJson("a\"b\\c<script>\n\u2028");
        assertFalse(escaped.replace("\\\"", "").contains("\""));
        assertFalse(escaped.contains("<"));
        assertFalse(escaped.contains("\n"));
        assertFalse(escaped.contains("\u2028"));
        assertTrue(escaped.contains("\\u003C"));
        assertTrue(escaped.contains("\\n"));
    }

    @Test
    public void webViewOriginAndPathPinningRejectsExternalAndTraversalUrls() {
        assertTrue(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://zoe.local/body/index.html"));
        assertTrue(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://zoe.local/body/assets/zoe_anatomia_v4.bin"));
        assertEquals("index.html",
                ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/index.html"));

        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("http://zoe.local/body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://evil.example/body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://zoe.local.evil.com/body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://attacker@zoe.local/body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://zoe.local:8443/body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("https://zoe.local/brain/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("file:///android_asset/zoe_body/index.html"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl("javascript:alert(1)"));
        assertFalse(ZoeBodyPresenceWebView.isAllowedBodyUrl(null));

        assertNull(ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/../secret"));
        assertNull(ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/%2e%2e/secret"));
        assertNull(ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/assets\\evil.js"));
        assertNull(ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/index.html%00.png"));
        assertNull(ZoeBodyPresenceWebView.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/body/"));

        assertEquals("ecorche", ZoeBodyPresenceWebView.sanitizeMode(" ECORCHE "));
        assertEquals("living", ZoeBodyPresenceWebView.sanitizeMode("unknown_mode"));
        assertEquals("full", ZoeBodyPresenceWebView.sanitizeCam("FULL"));
        assertEquals("portrait", ZoeBodyPresenceWebView.sanitizeCam("bad_cam"));
    }

    @Test
    public void presenceSourcesMaintainZeroEmDashesAndZeroBannedSubstrings() throws Exception {
        Path mainDir = Files.isDirectory(Paths.get("src", "main"))
                ? Paths.get("src", "main")
                : Paths.get("app", "src", "main");
        Path javaPkgDir = mainDir.resolve(Paths.get("java", "research", "zoetic", "zoe"));
        String webViewSrc = new String(
                Files.readAllBytes(javaPkgDir.resolve("ZoeBodyPresenceWebView.java")), StandardCharsets.UTF_8);
        assertTrue("ZoeBodyPresenceWebView must override dispatchTouchEvent for passThroughTouch",
                webViewSrc.contains("public boolean dispatchTouchEvent(MotionEvent ev)")
                        && webViewSrc.contains("if (passThroughTouch)"));

        Pattern nonZeroDollarPrice = Pattern.compile("\\$[0-9]");
        Pattern disallowedAtelierCopy = Pattern.compile(
                "(?i)\\(\\s*free\\s*\\)|\\b100%\\s*free\\b|\\bfree\\s*&\\s*first-come|\\bopen\\s+edition\\b|\\batelier\\s+archive\\b|\\bopen\\s+core\\b");
        for (String name : Arrays.asList(
                "ZoePresenceState.java",
                "ZoeBodyPresenceWebView.java",
                "ZoeBodyPresenceActivity.java",
                "ConversationHeaderView.java",
                "ConversationActivity.java",
                "HomeHeroView.java",
                "HomeView.java",
                "ZoeHomeShellActivity.java",
                "ZoeNavDrawerView.java",
                "LiveHudOverlayView.java",
                "ZoeLiveActivity.java")) {
            String src = new String(Files.readAllBytes(javaPkgDir.resolve(name)), StandardCharsets.UTF_8);
            assertFalse("U+2014 em dash found in " + name, src.contains("\u2014"));
            assertFalse("Forbidden zoe_eye substring found in " + name, src.contains("zoe_eye"));
            assertFalse("Dollar price token found in " + name, nonZeroDollarPrice.matcher(src).find());
            assertFalse("Disallowed non-commercial/promo copy found in " + name, disallowedAtelierCopy.matcher(src).find());
        }
    }
}
