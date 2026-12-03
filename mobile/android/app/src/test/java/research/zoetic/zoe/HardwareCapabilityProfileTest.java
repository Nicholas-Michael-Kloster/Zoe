package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public final class HardwareCapabilityProfileTest {

    @Test
    public void classifiesLowMidHighAndUltraHardwareTiersCleanly() {
        HardwareCapabilityProfile.Snapshot lowSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(3072L)
                .setAvailRamMb(700L)
                .setLowRamDevice(true)
                .setCpuCores(4)
                .setApiLevel(31)
                .setAiCoreAvailable(false)
                .setHardwareAecAvailable(false)
                .setHardwareNsAvailable(false)
                .build();
        HardwareCapabilityProfile low = HardwareCapabilityProfile.fromSnapshot(lowSnap, false, false);
        assertEquals(HardwareCapabilityProfile.RamTier.LOW_UNDER_4GB, low.ramTier);
        assertEquals(HardwareCapabilityProfile.ModelTier.GEAR1_DETERMINISTIC, low.recommendedModelTier);
        assertEquals(1_350L, low.targetVisionFrameIntervalMs);
        assertEquals(64, low.targetVisionJpegQuality);
        assertFalse(low.recommendHardwareAecBargeIn);
        assertFalse(low.compactSummary().contains("\u2014"));

        HardwareCapabilityProfile.Snapshot midSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(6144L)
                .setAvailRamMb(2400L)
                .setCpuCores(8)
                .setApiLevel(34)
                .setAiCoreAvailable(false)
                .build();
        HardwareCapabilityProfile mid = HardwareCapabilityProfile.fromSnapshot(midSnap, true, false);
        assertEquals(HardwareCapabilityProfile.RamTier.MID_4_TO_6GB, mid.ramTier);
        assertEquals(HardwareCapabilityProfile.ModelTier.LOCAL_QWEN_COMPACT, mid.recommendedModelTier);
        assertEquals(820L, mid.targetVisionFrameIntervalMs);
        assertEquals(74, mid.targetVisionJpegQuality);

        HardwareCapabilityProfile.Snapshot highAiCoreSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(8192L)
                .setAvailRamMb(3800L)
                .setCpuCores(8)
                .setApiLevel(35)
                .setAiCoreAvailable(true)
                .setAiCoreReady(true)
                .setScreenDpi(420)
                .build();
        HardwareCapabilityProfile high = HardwareCapabilityProfile.fromSnapshot(highAiCoreSnap, true, false);
        assertEquals(HardwareCapabilityProfile.RamTier.HIGH_8_TO_12GB, high.ramTier);
        assertEquals(HardwareCapabilityProfile.ModelTier.AICORE_GEMINI_NANO, high.recommendedModelTier);
        assertEquals(550L, high.targetVisionFrameIntervalMs);
        assertEquals(80, high.targetVisionJpegQuality);
        assertTrue(high.recommendHardwareAecBargeIn);

        HardwareCapabilityProfile.Snapshot ultraSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(16384L)
                .setAvailRamMb(8000L)
                .setCpuCores(8)
                .setApiLevel(36)
                .setAiCoreAvailable(true)
                .setScreenDpi(560)
                .build();
        HardwareCapabilityProfile ultra = HardwareCapabilityProfile.fromSnapshot(ultraSnap, true, true);
        assertEquals(HardwareCapabilityProfile.RamTier.ULTRA_12GB_PLUS, ultra.ramTier);
        assertEquals(HardwareCapabilityProfile.ModelTier.WORKSTATION_OR_BYOK, ultra.recommendedModelTier);
        assertEquals(480L, ultra.targetVisionFrameIntervalMs);
        assertEquals(86, ultra.targetVisionJpegQuality);
    }

    @Test
    public void honorsOsAccessibilitySignalsAndMergesWithoutClobberingExplicitChoice() {
        // TalkBack + Reduce Motion + large font
        HardwareCapabilityProfile.Snapshot talkBackSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setAccessibilityEnabled(true)
                .setTouchExplorationEnabled(true)
                .setAnimatorDurationScale(0.0f)
                .setConfigFontScale(1.4f)
                .build();
        HardwareCapabilityProfile tbProfile = HardwareCapabilityProfile.fromSnapshot(talkBackSnap);
        assertTrue(tbProfile.recommendReduceMotion);
        assertTrue(tbProfile.recommendBlindAudioFirst);
        assertTrue(tbProfile.recommendLargeCaptions);
        assertEquals(1.4f, tbProfile.effectiveCaptionFontScale, 1e-4f);
        assertEquals(ExploreAccessibility.Profile.BLIND_LOW_VISION, tbProfile.recommendedAccessibilityProfile());

        ExploreAccessibility.Settings mergedAuto = ExploreAccessibility.mergeWithOsProfile(
                ExploreAccessibility.Settings.standard(), tbProfile, false);
        assertEquals(ExploreAccessibility.Profile.BLIND_LOW_VISION, mergedAuto.profile);
        assertTrue(mergedAuto.audioFirstNarration);
        assertTrue(mergedAuto.largeCaptions);

        // Deaf / HoH via system captions + hearing aid
        HardwareCapabilityProfile.Snapshot deafSnap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setSystemCaptionsEnabled(true)
                .setSystemCaptionFontScale(1.5f)
                .setHearingAidAudioActive(true)
                .build();
        HardwareCapabilityProfile deafProfile = HardwareCapabilityProfile.fromSnapshot(deafSnap);
        assertTrue(deafProfile.recommendDeafHohProfile);
        assertFalse(deafProfile.recommendHardwareAecBargeIn);
        assertEquals(ExploreAccessibility.Profile.DEAF_HOH, deafProfile.recommendedAccessibilityProfile());

        ExploreAccessibility.Settings mergedDeaf = ExploreAccessibility.mergeWithOsProfile(
                ExploreAccessibility.Settings.standard(), deafProfile, false);
        assertEquals(ExploreAccessibility.Profile.DEAF_HOH, mergedDeaf.profile);
        assertTrue(mergedDeaf.visualSoundRadar);
        assertTrue(mergedDeaf.muteSpokenTts);

        // Explicit user choice is respected while still honoring large captions signal
        ExploreAccessibility.Settings explicitStd = ExploreAccessibility.Settings.standard();
        ExploreAccessibility.Settings mergedCustomized = ExploreAccessibility.mergeWithOsProfile(
                explicitStd, deafProfile, true);
        assertEquals(ExploreAccessibility.Profile.STANDARD, mergedCustomized.profile);
        assertTrue(mergedCustomized.largeCaptions);
    }

    @Test
    public void resolvesThreeTierGuidedVisionPipelineCleanly() {
        HardwareCapabilityProfile.Snapshot snap = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(8192L)
                .setAiCoreAvailable(true)
                .setAiCoreReady(false)
                .setCameraAvailable(true)
                .build();
        HardwareCapabilityProfile profile = HardwareCapabilityProfile.fromSnapshot(snap);

        HardwareCapabilityProfile.GuidedVisionPlan tier1 = profile.resolveGuidedVisionPipeline(false, false);
        assertEquals(HardwareCapabilityProfile.VisionTier.ON_DEVICE_OCR, tier1.activeTier);
        assertEquals(HardwareCapabilityProfile.VisionTier.ON_DEVICE_OCR, tier1.fallbackOrder.get(0));
        assertTrue(tier1.fallbackOrder.contains(HardwareCapabilityProfile.VisionTier.AICORE_GEMINI_NANO));

        HardwareCapabilityProfile.GuidedVisionPlan tier2 = profile.resolveGuidedVisionPipeline(false, true);
        assertEquals(HardwareCapabilityProfile.VisionTier.AICORE_GEMINI_NANO, tier2.activeTier);
        assertEquals(HardwareCapabilityProfile.VisionTier.AICORE_GEMINI_NANO,
                DeviceAiController.resolveGuidedVisionTier(true, false));

        HardwareCapabilityProfile.GuidedVisionPlan tier3 = profile.resolveGuidedVisionPipeline(true, true);
        assertEquals(HardwareCapabilityProfile.VisionTier.WORKSTATION_OR_BYOK_GEMINI_ERGO, tier3.activeTier);
        assertEquals(3, tier3.fallbackOrder.size());
        assertEquals(HardwareCapabilityProfile.VisionTier.WORKSTATION_OR_BYOK_GEMINI_ERGO,
                DeviceAiController.resolveGuidedVisionTier(true, true));
        assertEquals(HardwareCapabilityProfile.VisionTier.ON_DEVICE_OCR,
                DeviceAiController.resolveGuidedVisionTier(false, false));

        // Null context detect returns valid safe defaults
        HardwareCapabilityProfile fallback = HardwareCapabilityProfile.detect(null);
        assertNotNull(fallback);
        assertTrue(fallback.targetVisionFrameIntervalMs > 0L);

        // LiveVisionStreamEngine honors adaptive interval configuration
        LiveVisionStreamEngine stream = new LiveVisionStreamEngine();
        assertEquals(LiveVisionStreamEngine.MIN_ANALYZE_INTERVAL_MS, stream.getAdaptiveAnalyzeIntervalMs());
        stream.configureAdaptiveInterval(1_350L);
        assertEquals(1_350L, stream.getAdaptiveAnalyzeIntervalMs());
    }

    @Test
    public void preservesSnapshotDefaultsAndSupportsAiCoreDiagnosticFields() {
        HardwareCapabilityProfile.Snapshot legacyUnavailable = new HardwareCapabilityProfile.Snapshot.Builder()
                .setAiCoreAvailable(false)
                .setAiCoreReady(false)
                .build();
        assertEquals(DeviceAiController.AiCoreStatus.PACKAGE_MISSING, legacyUnavailable.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM, legacyUnavailable.localBrainTier);
        assertEquals("", legacyUnavailable.aiCoreDiagnosticSummary);

        HardwareCapabilityProfile.Snapshot legacyReady = new HardwareCapabilityProfile.Snapshot.Builder()
                .setAiCoreAvailable(true)
                .setAiCoreReady(true)
                .build();
        assertEquals(DeviceAiController.AiCoreStatus.READY, legacyReady.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.AICORE_GEMINI_NANO, legacyReady.localBrainTier);

        HardwareCapabilityProfile.Snapshot pixel7Stub = new HardwareCapabilityProfile.Snapshot.Builder()
                .setTotalRamMb(7647L)
                .setCpuCores(8)
                .setApiLevel(37)
                .setAiCoreAvailable(false)
                .setAiCoreReady(false)
                .setAiCoreStatus(DeviceAiController.AiCoreStatus.STUB_PREBUILT)
                .setLocalBrainTier(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_VLM)
                .setAiCoreDiagnosticSummary("AICore Stub (Pixel 7) · Local: Gemma 3n + ML Kit")
                .build();
        assertEquals(DeviceAiController.AiCoreStatus.STUB_PREBUILT, pixel7Stub.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_VLM, pixel7Stub.localBrainTier);
        assertTrue(pixel7Stub.aiCoreDiagnosticSummary.contains("AICore Stub (Pixel 7)"));
        assertFalse(pixel7Stub.aiCoreDiagnosticSummary.contains("\u2014"));

        HardwareCapabilityProfile nullDetect = HardwareCapabilityProfile.detect(null);
        assertEquals(DeviceAiController.AiCoreStatus.PACKAGE_MISSING, nullDetect.snapshot.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM, nullDetect.snapshot.localBrainTier);
    }
}
