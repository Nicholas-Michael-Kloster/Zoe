package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import com.google.mlkit.genai.common.FeatureStatus;

import org.junit.Test;

public class DeviceAiControllerTest {
    @Test
    public void recognizesStubAiCoreVersionNames() {
        assertTrue(DeviceAiController.isStubVersionName("0.stub.aicore_20260703.00_RC01.955890832"));
        assertTrue(DeviceAiController.isStubVersionName("STUB"));
        assertFalse(DeviceAiController.isStubVersionName("0.5.12345"));
        assertFalse(DeviceAiController.isStubVersionName(null));
    }

    @Test
    public void mapsSpeechRecognizerErrorCodesWithReadableCodeTag() {
        String label = ConversationActivity.speechErrorLabel(7);
        assertTrue(label.contains("code 7"));
        assertTrue(label.contains("No speech match"));
    }

    @Test
    public void classifiesPixel7StubPrebuiltWithSanctionedFallback() {
        DeviceAiController.DiagnosticReport report = DeviceAiController.classifyDiagnostic(
                true,
                "0.stub.aicore_20260703.00_RC01.955890832",
                480268L,
                true,
                false,
                false,
                true,
                -1,
                false,
                false,
                "",
                "Pixel 7",
                37);

        assertEquals(DeviceAiController.AiCoreStatus.STUB_PREBUILT, report.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM, report.activeLocalBrainTier);
        assertTrue(report.stubPackageDetected);
        assertTrue(report.gmsOnboardedFeature);
        assertTrue(report.userReason.contains("0.stub.aicore"));
        assertTrue(report.userReason.contains("Pixel 7"));
        assertTrue(report.userReason.contains("OnDeviceIntelligenceService"));

        String badge = report.compactBadge();
        assertTrue(badge.contains("AICore Stub (Pixel 7)"));
        assertTrue(badge.contains("ML Kit + Stem"));
        assertFalse(badge.contains("\u2014"));

        String telemetry = report.toTelemetryLine();
        assertTrue(telemetry.contains("status=STUB_PREBUILT"));
        assertTrue(telemetry.contains("stub=true"));
        assertTrue(telemetry.contains("localTier=LOCAL_MLKIT_VISION_STEM"));
        assertFalse(telemetry.contains("\n"));
        assertFalse(telemetry.contains("\u2014"));
    }

    @Test
    public void classifiesPackageMissingDisabledAndServiceMissingStates() {
        DeviceAiController.DiagnosticReport missing = DeviceAiController.classifyDiagnostic(
                false, "", 0L, false, false, false, false,
                -1, false, false, "", "GenericPhone", 34);
        assertEquals(DeviceAiController.AiCoreStatus.PACKAGE_MISSING, missing.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM, missing.activeLocalBrainTier);
        assertTrue(missing.compactBadge().contains("AICore Absent"));
        assertFalse(missing.userReason.contains("\u2014"));

        DeviceAiController.DiagnosticReport disabled = DeviceAiController.classifyDiagnostic(
                true, "0.5.12345", 12345L, false, true, true, true,
                FeatureStatus.AVAILABLE, false, false, "", "Pixel 9", 36);
        assertEquals(DeviceAiController.AiCoreStatus.DISABLED, disabled.aiCoreStatus);
        assertTrue(disabled.compactBadge().contains("AICore Disabled"));

        DeviceAiController.DiagnosticReport serviceMissing = DeviceAiController.classifyDiagnostic(
                true, "0.5.12345", 12345L, true, false, false, true,
                -1, false, false, "", "Pixel 8a", 35);
        assertEquals(DeviceAiController.AiCoreStatus.SERVICE_MISSING, serviceMissing.aiCoreStatus);
        assertTrue(serviceMissing.compactBadge().contains("AICore No Service"));
    }

    @Test
    public void classifiesRealAiCoreFeatureStatusesCleanly() {
        DeviceAiController.DiagnosticReport ready = DeviceAiController.classifyDiagnostic(
                true, "0.6.999", 999L, true, true, true, true,
                FeatureStatus.AVAILABLE, false, false, "", "Pixel 9 Pro", 36);
        assertEquals(DeviceAiController.AiCoreStatus.READY, ready.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.AICORE_GEMINI_NANO, ready.activeLocalBrainTier);
        assertEquals("AICore Ready (Gemini Nano)", ready.compactBadge());

        DeviceAiController.DiagnosticReport downloadable = DeviceAiController.classifyDiagnostic(
                true, "0.6.999", 999L, true, true, true, true,
                FeatureStatus.DOWNLOADABLE, true, false, "Zoe 1.5B", "Pixel 9", 36);
        assertEquals(DeviceAiController.AiCoreStatus.DOWNLOADABLE, downloadable.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_LLM_HYBRID, downloadable.activeLocalBrainTier);
        assertTrue(downloadable.compactBadge().contains("AICore Downloadable"));
        assertTrue(downloadable.compactBadge().contains("Zoe 1.5B + ML Kit"));

        DeviceAiController.DiagnosticReport downloading = DeviceAiController.classifyDiagnostic(
                true, "0.6.999", 999L, true, true, false, true,
                FeatureStatus.DOWNLOADING, false, false, "", "Pixel 9", 36);
        assertEquals(DeviceAiController.AiCoreStatus.DOWNLOADING, downloading.aiCoreStatus);

        DeviceAiController.DiagnosticReport unavailable = DeviceAiController.classifyDiagnostic(
                true, "0.6.999", 999L, true, true, true, true,
                FeatureStatus.UNAVAILABLE, false, false, "", "Pixel 8", 35);
        assertEquals(DeviceAiController.AiCoreStatus.SERVICE_UNAVAILABLE, unavailable.aiCoreStatus);
        assertTrue(unavailable.compactBadge().contains("AICore Unavailable"));
    }

    @Test
    public void classifiesMediaPipeVlmAndLlmFallbackTiersWhenAiCoreStub() {
        DeviceAiController.DiagnosticReport vlmFallback = DeviceAiController.classifyDiagnostic(
                true,
                "0.stub.aicore_20260703.00_RC01.955890832",
                480268L,
                true,
                false,
                false,
                true,
                -1,
                true,
                true,
                "Gemma 3n",
                "Pixel 7",
                37);
        assertEquals(DeviceAiController.AiCoreStatus.STUB_PREBUILT, vlmFallback.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_VLM, vlmFallback.activeLocalBrainTier);
        assertTrue(vlmFallback.compactBadge().contains("Gemma 3n + ML Kit"));
        assertFalse(vlmFallback.userReason.contains("\u2014"));

        DeviceAiController.DiagnosticReport llmFallback = DeviceAiController.classifyDiagnostic(
                true,
                "0.stub.aicore_20260703.00_RC01.955890832",
                480268L,
                true,
                false,
                false,
                true,
                -1,
                true,
                false,
                "Zoe 1.5B",
                "Pixel 7",
                37);
        assertEquals(DeviceAiController.AiCoreStatus.STUB_PREBUILT, llmFallback.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_LLM_HYBRID, llmFallback.activeLocalBrainTier);
        assertTrue(llmFallback.compactBadge().contains("Zoe 1.5B + ML Kit"));
    }

    @Test
    public void inspectRuntimeNullContextReturnsSafeNonBlockingDefaults() {
        DeviceAiController.DiagnosticReport report = DeviceAiController.inspectRuntime(null);
        assertNotNull(report);
        assertEquals(DeviceAiController.AiCoreStatus.PACKAGE_MISSING, report.aiCoreStatus);
        assertEquals(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM, report.activeLocalBrainTier);
        assertFalse(report.toTelemetryLine().isEmpty());
        assertFalse(report.compactBadge().contains("\u2014"));
    }
}
