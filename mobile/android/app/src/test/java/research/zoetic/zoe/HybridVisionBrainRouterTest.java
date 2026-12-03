package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.List;

public final class HybridVisionBrainRouterTest {

    @Test
    public void fastLocalOcrColorBrightnessAndPriorQueriesStayOnDevice() {
        HybridVisionBrainRouter.HybridInput ocrHit = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setHasOcrText(true)
                .setMlKitVisualGrounded(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setHasActiveCloudKey(true)
                .setWorkstationReachable(true)
                .setPrimaryLabel("Room")
                .setUserPrompt("Read the label")
                .build();

        HybridVisionBrainRouter.HybridDecision ocrDecision = HybridVisionBrainRouter.decide(ocrHit);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, ocrDecision.primaryLane);
        assertEquals(ocrDecision.primaryLane, ocrDecision.fallbackOrder.get(0));
        assertEquals(1, ocrDecision.fallbackOrder.size());
        assertFalse(ocrDecision.shouldEscalateToGemini);
        assertEquals("local_fast_ocr", ocrDecision.escalationReason);
        assertEquals("HYBRID_LOCAL_MLKIT", HybridVisionBrainRouter.telemetryLabel(ocrDecision.primaryLane));
        assertFalse(ocrDecision.fallbackOrder.isEmpty());
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                ocrDecision.fallbackOrder.get(ocrDecision.fallbackOrder.size() - 1));

        HybridVisionBrainRouter.HybridInput colorHit = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What color is that mug?")
                .build();
        HybridVisionBrainRouter.HybridDecision colorDecision = HybridVisionBrainRouter.decide(colorHit);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, colorDecision.primaryLane);
        assertEquals(colorDecision.primaryLane, colorDecision.fallbackOrder.get(0));
        assertEquals(1, colorDecision.fallbackOrder.size());
        assertFalse(colorDecision.shouldEscalateToGemini);
        assertEquals("local_fast_mlkit_color", colorDecision.escalationReason);

        HybridVisionBrainRouter.HybridInput brightnessHit = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("Is it bright or dark here?")
                .build();
        HybridVisionBrainRouter.HybridDecision brightnessDecision = HybridVisionBrainRouter.decide(brightnessHit);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, brightnessDecision.primaryLane);
        assertEquals(brightnessDecision.primaryLane, brightnessDecision.fallbackOrder.get(0));
        assertEquals(1, brightnessDecision.fallbackOrder.size());
        assertFalse(brightnessDecision.shouldEscalateToGemini);

        HybridVisionBrainRouter.HybridInput priorHit = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setHasLearnedPrior(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What is this?")
                .build();
        HybridVisionBrainRouter.HybridDecision priorDecision = HybridVisionBrainRouter.decide(priorHit);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, priorDecision.primaryLane);
        assertEquals(priorDecision.primaryLane, priorDecision.fallbackOrder.get(0));
        assertEquals(1, priorDecision.fallbackOrder.size());
        assertFalse(priorDecision.shouldEscalateToGemini);
        assertEquals("local_fast_mlkit_prior", priorDecision.escalationReason);
    }

    @Test
    public void ocrQueryWithoutDetectedOcrTextEscalatesWhenNoOnDeviceVlmReady() {
        HybridVisionBrainRouter.HybridInput ocrMissOnPixel7 = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setHasOcrText(false)
                .setHasLearnedPrior(false)
                .setMlKitVisualGrounded(true)
                .setPrimaryLabel("Room")
                .setHasGeminiApiKey(true)
                .setUserPrompt("Read that sign")
                .build();

        HybridVisionBrainRouter.HybridDecision decision = HybridVisionBrainRouter.decide(ocrMissOnPixel7);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION, decision.primaryLane);
        assertTrue(decision.shouldEscalateToGemini);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                decision.fallbackOrder.get(decision.fallbackOrder.size() - 1));
    }

    @Test
    public void simpleVisualQueriesUseAiCoreOrMediaPipeVlmFirstWithGeminiFallback() {
        HybridVisionBrainRouter.HybridInput aiCoreInput = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What is on my desk?")
                .build();

        HybridVisionBrainRouter.HybridDecision aiCoreDecision = HybridVisionBrainRouter.decide(aiCoreInput);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_AICORE_NANO, aiCoreDecision.primaryLane);
        assertEquals(aiCoreDecision.primaryLane, aiCoreDecision.fallbackOrder.get(0));
        assertFalse(aiCoreDecision.shouldEscalateToGemini);
        assertEquals("local_fast_aicore", aiCoreDecision.escalationReason);
        assertEquals("HYBRID_LOCAL_AICORE", HybridVisionBrainRouter.telemetryLabel(aiCoreDecision.primaryLane));
        assertTrue(aiCoreDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION));
        assertTrue(aiCoreDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_WORKSTATION_VISION));
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                aiCoreDecision.fallbackOrder.get(aiCoreDecision.fallbackOrder.size() - 1));

        HybridVisionBrainRouter.HybridInput vlmInput = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceLlmInstalled(true)
                .setOnDeviceVisionLlmInstalled(true)
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("Describe this object")
                .build();

        HybridVisionBrainRouter.HybridDecision vlmDecision = HybridVisionBrainRouter.decide(vlmInput);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_VLM, vlmDecision.primaryLane);
        assertEquals(vlmDecision.primaryLane, vlmDecision.fallbackOrder.get(0));
        assertFalse(vlmDecision.shouldEscalateToGemini);
        assertEquals("local_fast_mediapipe_vlm", vlmDecision.escalationReason);
        assertEquals("HYBRID_LOCAL_VLM", HybridVisionBrainRouter.telemetryLabel(vlmDecision.primaryLane));
        assertTrue(vlmDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION));
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                vlmDecision.fallbackOrder.get(vlmDecision.fallbackOrder.size() - 1));
    }

    @Test
    public void pixel7StubOpenEndedVisualScenesEscalateToGeminiGuidedVision() {
        // Pixel 7 (aiCoreReady=false, no VLM) with generic "Room" label must escalate when WS ready
        HybridVisionBrainRouter.HybridInput wsReady = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setMlKitVisualGrounded(true)
                .setPrimaryLabel("Room")
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What do you see?")
                .build();

        HybridVisionBrainRouter.HybridDecision wsDecision = HybridVisionBrainRouter.decide(wsReady);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE, wsDecision.primaryLane);
        assertTrue(wsDecision.shouldEscalateToGemini);
        assertEquals("live_interactive_ws_session", wsDecision.escalationReason);
        assertEquals("GEMINI_LIVE_ESCALATED", HybridVisionBrainRouter.telemetryLabel(wsDecision.primaryLane));
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                wsDecision.fallbackOrder.get(wsDecision.fallbackOrder.size() - 1));

        // Same Pixel 7 scene without live WS falls back to Cloud Vision (or Workstation Vision)
        HybridVisionBrainRouter.HybridInput cloudOnly = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setMlKitVisualGrounded(true)
                .setPrimaryLabel("Desk")
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What is on my desk?")
                .build();

        HybridVisionBrainRouter.HybridDecision cloudDecision = HybridVisionBrainRouter.decide(cloudOnly);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION, cloudDecision.primaryLane);
        assertTrue(cloudDecision.shouldEscalateToGemini);
        assertEquals("low_local_visual_confidence", cloudDecision.escalationReason);

        HybridVisionBrainRouter.HybridInput workstationOnly = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setMlKitVisualGrounded(true)
                .setPrimaryLabel("low-confidence scene")
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(false)
                .setWorkstationReachable(true)
                .setUserPrompt("What do you see?")
                .build();

        HybridVisionBrainRouter.HybridDecision workstationDecision = HybridVisionBrainRouter.decide(workstationOnly);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_WORKSTATION_VISION, workstationDecision.primaryLane);
        assertTrue(workstationDecision.shouldEscalateToGemini);
    }

    @Test
    public void explicitDeepReasoningMultiClauseAndWebGroundingEscalateEvenWithAiCore() {
        HybridVisionBrainRouter.HybridInput askGemini = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setHasOcrText(true)
                .setHasGeminiApiKey(true)
                .setUserPrompt("Ask Gemini to explain this circuit board")
                .build();
        HybridVisionBrainRouter.HybridDecision askDecision = HybridVisionBrainRouter.decide(askGemini);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION, askDecision.primaryLane);
        assertTrue(askDecision.shouldEscalateToGemini);
        assertEquals("user_requested_deep_vision", askDecision.escalationReason);

        HybridVisionBrainRouter.HybridInput longQuery = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setOnDeviceVisionLlmInstalled(true)
                .setHasGeminiApiKey(true)
                .setUserPrompt("Tell me every part on this bench and how they connect together")
                .build();
        HybridVisionBrainRouter.HybridDecision longDecision = HybridVisionBrainRouter.decide(longQuery);
        assertTrue(longDecision.shouldEscalateToGemini);
        assertEquals("complex_reasoning_query", longDecision.escalationReason);

        HybridVisionBrainRouter.HybridInput reasoningText = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(false)
                .setOnDeviceLlmInstalled(true)
                .setHasActiveCloudKey(true)
                .setUserPrompt("Show step by step how this works")
                .build();
        HybridVisionBrainRouter.HybridDecision reasoningDecision = HybridVisionBrainRouter.decide(reasoningText);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT,
                reasoningDecision.primaryLane);
        assertTrue(reasoningDecision.shouldEscalateToGemini);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM,
                reasoningDecision.fallbackOrder.get(reasoningDecision.fallbackOrder.size() - 1));

        HybridVisionBrainRouter.HybridInput webText = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(false)
                .setOnDeviceLlmInstalled(true)
                .setHasActiveCloudKey(true)
                .setWebGroundingRequested(true)
                .setUserPrompt("Latest weather")
                .build();
        HybridVisionBrainRouter.HybridDecision webDecision = HybridVisionBrainRouter.decide(webText);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT, webDecision.primaryLane);
        assertTrue(webDecision.shouldEscalateToGemini);
        assertEquals("web_grounding_requested", webDecision.escalationReason);
    }

    @Test
    public void simpleTextTurnWithLocalLlmStaysLocalAndFallsBackToStem() {
        HybridVisionBrainRouter.HybridInput simpleText = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(false)
                .setOnDeviceLlmInstalled(true)
                .setHasActiveCloudKey(true)
                .setWebGroundingRequested(false)
                .setUserPrompt("Hello Zoe")
                .build();

        HybridVisionBrainRouter.HybridDecision decision = HybridVisionBrainRouter.decide(simpleText);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED, decision.primaryLane);
        assertEquals(decision.primaryLane, decision.fallbackOrder.get(0));
        assertFalse(decision.shouldEscalateToGemini);
        assertEquals("local_fast_text_llm", decision.escalationReason);
        assertTrue(decision.fallbackOrder.contains(
                HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT));
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM,
                decision.fallbackOrder.get(decision.fallbackOrder.size() - 1));
    }

    @Test
    public void ocrSummarizeWithLocalLlmAndWordBoundaryHowDoRegressionsAreFixed() {
        // Bug 2 regression: OCR + local LLM summarize query stays on LOCAL_MEDIAPIPE_LLM_GROUNDED
        HybridVisionBrainRouter.HybridInput ocrSummarize = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setHasOcrText(true)
                .setOnDeviceLlmInstalled(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("Read and summarize this label")
                .build();
        HybridVisionBrainRouter.HybridDecision summarizeDecision = HybridVisionBrainRouter.decide(ocrSummarize);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED,
                summarizeDecision.primaryLane);
        assertEquals(summarizeDecision.primaryLane, summarizeDecision.fallbackOrder.get(0));
        assertFalse(summarizeDecision.shouldEscalateToGemini);
        assertEquals("local_fast_ocr", summarizeDecision.escalationReason);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED,
                summarizeDecision.fallbackOrder.get(summarizeDecision.fallbackOrder.size() - 1));

        // Explicit "Ask Gemini" override still escalates even when OCR + local LLM are ready
        HybridVisionBrainRouter.HybridInput askGeminiSummarize = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setHasOcrText(true)
                .setOnDeviceLlmInstalled(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setUserPrompt("Ask Gemini to read and summarize this label")
                .build();
        HybridVisionBrainRouter.HybridDecision askDecision = HybridVisionBrainRouter.decide(askGeminiSummarize);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE, askDecision.primaryLane);
        assertTrue(askDecision.shouldEscalateToGemini);

        // Bug 3 regression: "show dog" must not match "how do" substring and falsely escalate
        HybridVisionBrainRouter.HybridInput showDogPrior = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setHasLearnedPrior(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("What is that show dog?")
                .build();
        HybridVisionBrainRouter.HybridDecision showDogDecision = HybridVisionBrainRouter.decide(showDogPrior);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, showDogDecision.primaryLane);
        assertEquals(showDogDecision.primaryLane, showDogDecision.fallbackOrder.get(0));
        assertFalse(showDogDecision.shouldEscalateToGemini);
        assertEquals("local_fast_mlkit_prior", showDogDecision.escalationReason);

        // Genuine "how do" / "how does" queries still escalate properly
        HybridVisionBrainRouter.HybridInput howDoes = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setHasLearnedPrior(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setUserPrompt("How does this work?")
                .build();
        HybridVisionBrainRouter.HybridDecision howDoesDecision = HybridVisionBrainRouter.decide(howDoes);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE, howDoesDecision.primaryLane);
        assertTrue(howDoesDecision.shouldEscalateToGemini);
        assertEquals("user_requested_deep_vision", howDoesDecision.escalationReason);
    }

    @Test
    public void unconfiguredAndOfflineInvariantsNeverEscalateAndAlwaysEndLocal() {
        HybridVisionBrainRouter.HybridInput noKeysVisual = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setAllowCloud(true)
                .setHasGeminiApiKey(false)
                .setHasActiveCloudKey(false)
                .setWorkstationReachable(false)
                .setUserPrompt("Ask Gemini what this is in detail")
                .build();

        HybridVisionBrainRouter.HybridDecision noKeysDecision = HybridVisionBrainRouter.decide(noKeysVisual);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED, noKeysDecision.primaryLane);
        assertFalse(noKeysDecision.shouldEscalateToGemini);
        assertEquals("offline_unconfigured_local_fallback", noKeysDecision.escalationReason);
        assertFalse(noKeysDecision.fallbackOrder.isEmpty());
        assertFalse(noKeysDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE));
        assertFalse(noKeysDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION));

        HybridVisionBrainRouter.HybridInput cloudDisabled = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setAllowCloud(false)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setUserPrompt("Explain everything in detail")
                .build();

        HybridVisionBrainRouter.HybridDecision disabledDecision = HybridVisionBrainRouter.decide(cloudDisabled);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_AICORE_NANO, disabledDecision.primaryLane);
        assertFalse(disabledDecision.shouldEscalateToGemini);
        assertEquals("offline_unconfigured_local_fallback", disabledDecision.escalationReason);
        assertFalse(disabledDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE));
        assertFalse(disabledDecision.fallbackOrder.contains(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION));
        assertFalse(disabledDecision.fallbackOrder.contains(
                HybridVisionBrainRouter.ExecutionLane.ESCALATE_WORKSTATION_VISION));

        HybridVisionBrainRouter.HybridInput offlineText = new HybridVisionBrainRouter.HybridInput.Builder()
                .setHasVisualInput(false)
                .setAllowCloud(false)
                .setOnDeviceLlmInstalled(false)
                .setUserPrompt("Explain quantum tunneling")
                .build();

        HybridVisionBrainRouter.HybridDecision offlineTextDecision = HybridVisionBrainRouter.decide(offlineText);
        assertEquals(HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM, offlineTextDecision.primaryLane);
        assertFalse(offlineTextDecision.shouldEscalateToGemini);
        assertEquals("offline_unconfigured_local_fallback", offlineTextDecision.escalationReason);
        assertEquals(1, offlineTextDecision.fallbackOrder.size());
    }

    @Test
    public void pureLocalFastCueAndTelemetryLabelsAreConsistent() {
        assertTrue(HybridVisionBrainRouter.isPureLocalFastCue("Read that sign"));
        assertTrue(HybridVisionBrainRouter.isPureLocalFastCue("What color is my jacket?"));
        assertTrue(HybridVisionBrainRouter.isPureLocalFastCue("How bright is the room?"));
        assertFalse(HybridVisionBrainRouter.isPureLocalFastCue("What do you see?"));
        assertFalse(HybridVisionBrainRouter.isPureLocalFastCue("Ask Gemini to read that sign"));
        assertFalse(HybridVisionBrainRouter.isPureLocalFastCue("Explain what this sign means in detail"));
        assertFalse(HybridVisionBrainRouter.isPureLocalFastCue("Already done with work"));
        assertFalse(HybridVisionBrainRouter.isPureLocalFastCue(null));

        assertEquals("HYBRID_LOCAL_AICORE",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_AICORE_NANO));
        assertEquals("HYBRID_LOCAL_VLM",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_VLM));
        assertEquals("HYBRID_LOCAL_LLM",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED));
        assertEquals("HYBRID_LOCAL_MLKIT",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED));
        assertEquals("GEMINI_LIVE_ESCALATED",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE));
        assertEquals("CLOUD_VISION_ESCALATED",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION));
        assertEquals("WORKSTATION_VISION_ESCALATED",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.ESCALATE_WORKSTATION_VISION));
        assertEquals("CLOUD_TEXT_ESCALATED",
                HybridVisionBrainRouter.telemetryLabel(
                        HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT));
        assertEquals("ON_DEVICE_STEM",
                HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM));
    }

    @Test
    public void conversationTurnRouterHybridLocalFirstModePreservesDefaultsAndOrdersLocalFirst() {
        // Default AUTO with preferLocalFirst=false remains cloud-first
        ConversationTurnRouter.RouteInput defaultVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision defaultDecision = ConversationTurnRouter.decideRoute(defaultVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.GEMINI_LIVE, defaultDecision.primaryTarget);
        assertFalse(defaultDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));

        // HYBRID_LOCAL_FIRST visual with aiCoreReady puts ON_DEVICE_OFFLINE_VISION first + escalation fallbacks
        ConversationTurnRouter.RouteInput hybridAiCoreVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision hybridVisualDecision = ConversationTurnRouter.decideRoute(hybridAiCoreVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, hybridVisualDecision.primaryTarget);
        assertFalse(hybridVisualDecision.romePermitted);
        assertFalse(hybridVisualDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));
        assertEquals(ConversationTurnRouter.RouteTarget.GEMINI_LIVE, hybridVisualDecision.fallbackChain.get(1));
        assertEquals(ConversationTurnRouter.RouteTarget.CLOUD_VISION, hybridVisualDecision.fallbackChain.get(2));
        assertEquals(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT,
                hybridVisualDecision.fallbackChain.get(3));

        // HYBRID_LOCAL_FIRST visual without AICore/VLM escalates first and ends at ON_DEVICE_OFFLINE_VISION
        ConversationTurnRouter.RouteInput hybridPixel7Visual = new ConversationTurnRouter.RouteInput.Builder()
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setHasVisualInput(true)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision pixel7Decision = ConversationTurnRouter.decideRoute(hybridPixel7Visual);
        assertEquals(ConversationTurnRouter.RouteTarget.CLOUD_VISION, pixel7Decision.primaryTarget);
        assertFalse(pixel7Decision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION,
                pixel7Decision.fallbackChain.get(pixel7Decision.fallbackChain.size() - 1));

        // HYBRID_LOCAL_FIRST text with local LLM installed puts ON_DEVICE_LLM first, then CLOUD_AI, workstation, STEM
        ConversationTurnRouter.RouteInput hybridText = new ConversationTurnRouter.RouteInput.Builder()
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setHasVisualInput(false)
                .setOnDeviceLlmInstalled(true)
                .setHasActiveCloudKey(true)
                .setRomeReachable(true)
                .setWorkstationReachable(true)
                .build();
        List<ConversationTurnRouter.RouteTarget> textChain =
                ConversationTurnRouter.buildOrderedFallbackChain(hybridText);
        assertNotNull(textChain);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_LLM, textChain.get(0));
        assertEquals(ConversationTurnRouter.RouteTarget.CLOUD_AI, textChain.get(1));
        assertEquals(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT, textChain.get(2));
        assertEquals(ConversationTurnRouter.RouteTarget.ELIZA_STUDIO_CHAT, textChain.get(3));
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_STEM, textChain.get(textChain.size() - 1));

        // preferLocalFirst=true with AUTO also activates hybrid local-first routing
        ConversationTurnRouter.RouteInput autoPreferLocal = new ConversationTurnRouter.RouteInput.Builder()
                .setPreferredMode(ConversationTurnRouter.PreferredMode.AUTO)
                .setPreferLocalFirst(true)
                .setHasVisualInput(true)
                .setOnDeviceVisionLlmInstalled(true)
                .setHasGeminiApiKey(true)
                .build();
        ConversationTurnRouter.RouteDecision autoLocalDecision = ConversationTurnRouter.decideRoute(autoPreferLocal);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, autoLocalDecision.primaryTarget);
    }
}
