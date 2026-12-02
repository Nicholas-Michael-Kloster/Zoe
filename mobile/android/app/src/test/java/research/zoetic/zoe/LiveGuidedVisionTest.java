package research.zoetic.zoe;

import org.junit.Test;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Map;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public final class LiveGuidedVisionTest {

    private static int[] solidPixels(int w, int h, int rgb) {
        int[] px = new int[w * h];
        Arrays.fill(px, 0xFF000000 | (rgb & 0x00FFFFFF));
        return px;
    }

    @Test
    public void lumaFingerprintAndFrameDeltaBehaveDeterministically() {
        byte[] dark = LiveVisionStreamEngine.computeLumaFingerprint8x8(solidPixels(64, 48, 0x000000), 64, 48);
        byte[] bright = LiveVisionStreamEngine.computeLumaFingerprint8x8(solidPixels(64, 48, 0xFFFFFF), 64, 48);
        assertEquals(LiveVisionStreamEngine.THUMB_BYTES, dark.length);
        assertEquals(0.0, LiveVisionStreamEngine.frameDelta(dark, dark), 1e-6);
        assertTrue(LiveVisionStreamEngine.frameDelta(dark, bright) > 0.95);
        assertEquals(1.0, LiveVisionStreamEngine.frameDelta(null, bright), 1e-6);
    }

    @Test
    public void adaptiveAnalyzeAndStreamGatesThrottleMotionAndPause() {
        LiveVisionStreamEngine engine = new LiveVisionStreamEngine();
        byte[] frameA = LiveVisionStreamEngine.computeLumaFingerprint8x8(solidPixels(32, 32, 0x202020), 32, 32);
        byte[] frameB = LiveVisionStreamEngine.computeLumaFingerprint8x8(solidPixels(32, 32, 0xD8D8D8), 32, 32);

        long t0 = 10_000L;
        assertTrue(engine.evaluateAnalyzeGate(frameA, t0).shouldEmit);
        assertFalse(engine.evaluateAnalyzeGate(frameB, t0 + 200L).shouldEmit); // throttled <550ms
        assertFalse(engine.evaluateAnalyzeGate(frameA, t0 + 900L).shouldEmit); // steady view skipped
        assertTrue(engine.evaluateAnalyzeGate(frameB, t0 + 900L).shouldEmit);  // scene motion emits
        assertTrue(engine.evaluateAnalyzeGate(frameB, t0 + 4_600L).shouldEmit); // heartbeat emits

        assertTrue(engine.evaluateLiveApiStreamGate(frameA, t0).shouldEmit);
        assertFalse(engine.evaluateLiveApiStreamGate(frameB, t0 + 300L).shouldEmit);
        assertTrue(engine.evaluateLiveApiStreamGate(frameB, t0 + 800L).shouldEmit);

        engine.setPaused(true);
        assertFalse(engine.evaluateAnalyzeGate(frameA, t0 + 10_000L).shouldEmit);
        assertFalse(engine.evaluateLiveApiStreamGate(frameA, t0 + 10_000L).shouldEmit);
    }

    @Test
    public void rollingVisualContextTracksTransitionsBoundsAndExpiry() {
        LiveVisionStreamEngine engine = new LiveVisionStreamEngine();
        long t0 = 100_000L;
        engine.recordObservation(t0, "desk lamp", "", "warm", "", 1.0);
        engine.recordObservation(t0 + 2_000L, "desk lamp", "", "warm", "", 0.01); // steady dedup
        assertEquals(1, engine.keyframeCount(t0 + 2_000L));

        engine.recordObservation(t0 + 6_000L, "notebook", "Theorem 4", "bright", "", 0.25);
        engine.recordObservation(t0 + 11_000L, "circuit board", "5V GND", "cool", "Pixel board", 0.31);
        assertEquals(3, engine.keyframeCount(t0 + 11_000L));

        String ctx = engine.buildRollingVisualContext(t0 + 12_000L, 600);
        assertTrue(ctx.contains("Rolling live sight timeline"));
        assertTrue(ctx.contains("desk lamp"));
        assertTrue(ctx.contains("Theorem 4"));
        assertTrue(ctx.contains("Pixel board"));
        assertFalse(ctx.contains("\u2014"));

        String hud = engine.buildLiveHudSummary("LIVE · LINKED", "Zoe", t0 + 12_000L);
        assertTrue(hud.contains("LIVE · LINKED"));
        assertTrue(hud.contains("circuit board"));

        // Entries older than 45s expire cleanly
        assertEquals(0, engine.keyframeCount(t0 + 70_000L));
    }

    @Test
    public void bargeInDetectorGuardsStartupAndRequiresSustainedSpeech() {
        assertEquals(220L, LiveBargeInMonitor.BargeInDetector.STARTUP_GUARD_MS);
        assertEquals(3, LiveBargeInMonitor.BargeInDetector.REQUIRED_CONSECUTIVE_FRAMES);
        assertEquals(0.048, LiveBargeInMonitor.BargeInDetector.MIN_SPEECH_RMS, 1e-6);

        long t0 = 5_000L;
        LiveBargeInMonitor.BargeInDetector det = new LiveBargeInMonitor.BargeInDetector(t0);
        // Loud spike during 220 ms startup guard must NOT trigger
        for (int i = 0; i < 6; i++) {
            assertFalse(det.feedFrameRms(0.25, t0 + 35L * i));
        }
        // 2 frames of loud click noise (40 ms < 60 ms onset) after guard must NOT trigger
        assertFalse(det.feedFrameRms(0.24, t0 + 400L));
        assertFalse(det.feedFrameRms(0.24, t0 + 420L));
        assertFalse(det.feedFrameRms(0.01, t0 + 440L)); // resets streak

        // 3 consecutive speech frames (60 ms onset) above adaptive threshold DO trigger barge-in cleanly
        assertFalse(det.feedFrameRms(0.22, t0 + 500L));
        assertFalse(det.feedFrameRms(0.23, t0 + 520L));
        assertTrue(det.feedFrameRms(0.24, t0 + 540L));
        assertTrue(det.isTriggered());

        // Separate quiet-room detector verifies tuned MIN_SPEECH_RMS = 0.048 threshold
        LiveBargeInMonitor.BargeInDetector quietDet = new LiveBargeInMonitor.BargeInDetector(t0);
        for (int i = 0; i < 6; i++) {
            assertFalse(quietDet.feedFrameRms(0.010, t0 + 35L * i));
        }
        assertFalse(quietDet.feedFrameRms(0.047, t0 + 300L));
        assertFalse(quietDet.feedFrameRms(0.047, t0 + 320L));
        assertFalse(quietDet.feedFrameRms(0.047, t0 + 340L));
        assertFalse(quietDet.feedFrameRms(0.052, t0 + 400L));
        assertFalse(quietDet.feedFrameRms(0.055, t0 + 420L));
        assertTrue(quietDet.feedFrameRms(0.060, t0 + 440L));
        assertTrue(quietDet.isTriggered());

        // Hardware AEC verification must fail closed whenever unavailable, uncreated, or disabled
        assertFalse(LiveBargeInMonitor.isAecReady(false, true, true));
        assertFalse(LiveBargeInMonitor.isAecReady(true, false, true));
        assertFalse(LiveBargeInMonitor.isAecReady(true, true, false));
        assertTrue(LiveBargeInMonitor.isAecReady(true, true, true));

        LiveBargeInMonitor monitor = new LiveBargeInMonitor(null);
        assertFalse(monitor.isHardwareAecVerified());
        monitor.start(() -> {});
        assertFalse(monitor.isHardwareAecVerified());
        monitor.stopAsync();
        monitor.stop();

        short[] silence = new short[320];
        short[] loud = new short[320];
        Arrays.fill(loud, (short) 16384);
        assertEquals(0.0, LiveBargeInMonitor.BargeInDetector.computeNormalizedRms(silence, silence.length), 1e-6);
        assertEquals(0.5, LiveBargeInMonitor.BargeInDetector.computeNormalizedRms(loud, loud.length), 1e-3);
    }

    @Test
    public void bargeInDetectorRecoversFromStartupTtsClickForModerateSpeech() {
        long t0 = 20_000L;
        LiveBargeInMonitor.BargeInDetector det = new LiveBargeInMonitor.BargeInDetector(t0);
        for (int ms = 0; ms < 220; ms += 20) {
            assertFalse(det.feedFrameRms(0.25, t0 + ms));
        }
        for (int ms = 220; ms < 720; ms += 20) {
            assertFalse(det.feedFrameRms(0.025, t0 + ms));
        }
        assertFalse(det.feedFrameRms(0.08, t0 + 720L));
        assertFalse(det.feedFrameRms(0.08, t0 + 740L));
        assertTrue(det.feedFrameRms(0.08, t0 + 760L));
        assertTrue(det.isTriggered());

        // Immediate moderate 0.08 RMS speech right after 220 ms startup click guard also triggers cleanly
        LiveBargeInMonitor.BargeInDetector immediateDet = new LiveBargeInMonitor.BargeInDetector(t0);
        for (int ms = 0; ms < 220; ms += 20) {
            assertFalse(immediateDet.feedFrameRms(0.25, t0 + ms));
        }
        assertFalse(immediateDet.feedFrameRms(0.08, t0 + 220L));
        assertFalse(immediateDet.feedFrameRms(0.08, t0 + 240L));
        assertTrue(immediateDet.feedFrameRms(0.08, t0 + 260L));
        assertTrue(immediateDet.isTriggered());
    }

    @Test
    public void geminiLiveRfc6455AcceptKeyAndFrameRoundTrip() throws Exception {
        // Official RFC 6455 Section 1.3 handshake vector
        assertEquals("s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
                GeminiLiveClient.computeAcceptKey("dGhlIHNhbXBsZSBub25jZQ=="));

        byte[] mask = new byte[]{0x37, (byte) 0xFA, 0x21, 0x3D};
        for (int size : new int[]{12, 300, 70_000}) {
            byte[] payload = new byte[size];
            for (int i = 0; i < size; i++) {
                payload[i] = (byte) ('A' + (i % 26));
            }
            byte[] wire = GeminiLiveClient.encodeClientFrame(GeminiLiveClient.OPCODE_TEXT, payload, mask);
            GeminiLiveClient.WsFrame decoded = GeminiLiveClient.decodeServerFrame(new ByteArrayInputStream(wire));
            assertTrue(decoded.fin);
            assertEquals(GeminiLiveClient.OPCODE_TEXT, decoded.opcode);
            assertArrayEquals(payload, decoded.payload);
        }
    }

    @Test
    public void geminiLiveProtocolBuildersParsersAndValidation() {
        assertEquals("models/gemini-2.0-flash-live-001", GeminiLiveClient.validateLiveModel(""));
        assertEquals("models/gemini-2.5-flash", GeminiLiveClient.validateLiveModel("gemini-2.5-flash"));
        try {
            GeminiLiveClient.validateLiveModel("../evil?x=1");
            fail("Expected invalid model rejection");
        } catch (IllegalArgumentException expected) {
            // expected
        }

        String setup = GeminiLiveClient.buildSetupMessage("gemini-2.0-flash-live-001", "You are Zoe.");
        assertTrue(setup.contains("advisory_only=true"));
        assertTrue(setup.contains("clinical_action_authorized=false"));
        assertTrue(setup.contains("sentience_claimed=false"));
        assertTrue(setup.contains("zoe_clone_claimed=false"));
        assertFalse(setup.contains("\u2014"));

        String frameMsg = GeminiLiveClient.buildVideoFrameMessage(new byte[]{(byte) 0xFF, (byte) 0xD8, 1, 2});
        Map<String, Object> parsedFrame = MiniJson.parseObject(frameMsg);
        assertTrue(parsedFrame.containsKey("realtimeInput"));

        String turnMsg = GeminiLiveClient.buildUserTurnMessage("What is to the left?", new byte[]{1, 2, 3});
        Map<String, Object> parsedTurn = MiniJson.parseObject(turnMsg);
        assertTrue(parsedTurn.containsKey("clientContent"));

        GeminiLiveClient.ServerEvent setupEv = GeminiLiveClient.parseServerEvent("{\"setupComplete\":{}}");
        assertTrue(setupEv.setupComplete);

        GeminiLiveClient.ServerEvent deltaEv = GeminiLiveClient.parseServerEvent(
                "{\"serverContent\":{\"modelTurn\":{\"parts\":[{\"text\":\"I see a notebook.\"}]},\"turnComplete\":true,\"interrupted\":false}}");
        assertEquals("I see a notebook.", deltaEv.textDelta);
        assertTrue(deltaEv.turnComplete);
        assertFalse(deltaEv.interrupted);

        GeminiLiveClient.ServerEvent bargeEv = GeminiLiveClient.parseServerEvent(
                "{\"serverContent\":{\"interrupted\":true}}");
        assertTrue(bargeEv.interrupted);
    }

    @Test
    public void cloudVisionSseDataLineParserHandlesChunksAndDone() {
        String sse = "data: {\"candidates\":[{\"content\":{\"parts\":[{\"text\":\"Hello live!\"}]}}]}";
        assertEquals("Hello live!", CloudVisionClient.parseSseDataLine(sse));
        assertEquals("", CloudVisionClient.parseSseDataLine("data: [DONE]"));
        assertEquals("", CloudVisionClient.parseSseDataLine("event: ping"));
        assertEquals("", CloudVisionClient.parseSseDataLine(""));
    }

    @Test
    public void rgbaRowStrideStrippingProducesCleanArgbPixelsAndLumaThumb() {
        // 4x2 RGBA image with rowStride=24 (8 bytes padding per row: 4*4=16 + 8=24)
        int w = 4;
        int h = 2;
        int rowStride = 24;
        int pixelStride = 4;
        byte[] rgba = new byte[rowStride * h];
        // Row 0: pure red pixels
        for (int x = 0; x < w; x++) {
            int off = x * pixelStride;
            rgba[off] = (byte) 0xFF;     // R
            rgba[off + 1] = 0;           // G
            rgba[off + 2] = 0;           // B
            rgba[off + 3] = (byte) 0xFF; // A
        }
        // Padding bytes at row 0 (bytes 16..23) filled with garbage
        Arrays.fill(rgba, 16, 24, (byte) 0xAA);
        // Row 1: pure blue pixels
        for (int x = 0; x < w; x++) {
            int off = rowStride + x * pixelStride;
            rgba[off] = 0;               // R
            rgba[off + 1] = 0;           // G
            rgba[off + 2] = (byte) 0xFF; // B
            rgba[off + 3] = (byte) 0xFF; // A
        }
        CameraFrameBufferPool pool = new CameraFrameBufferPool(512);
        CameraFrameBufferPool.ProcessedFrame pf = pool.convertRgbaBytesToArgb(rgba, w, h, rowStride, pixelStride);
        assertEquals(w, pf.width);
        assertEquals(h, pf.height);
        assertEquals(0xFFFF0000, pf.argbPixels[0]);
        assertEquals(0xFFFF0000, pf.argbPixels[w - 1]);
        assertEquals(0xFF0000FF, pf.argbPixels[w]);
        assertEquals(0xFF0000FF, pf.argbPixels[w * h - 1]);
        assertEquals(LiveVisionStreamEngine.THUMB_BYTES, pf.lumaThumb8x8.length);
    }

    @Test
    public void continuousVoiceErrorClassificationPreservesListeningOnSilence() {
        LiveSessionLogic.ErrorPolicy noMatch = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_NO_MATCH);
        LiveSessionLogic.ErrorPolicy timeout = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_SPEECH_TIMEOUT);
        assertEquals(LiveSessionLogic.RecoveryAction.SILENT_REARM, noMatch.action);
        assertEquals(LiveSessionLogic.RecoveryAction.SILENT_REARM, timeout.action);
        assertEquals("", noMatch.userMessage);
        assertEquals("", timeout.userMessage);

        LiveSessionLogic.ErrorPolicy perm = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_INSUFFICIENT_PERMISSIONS);
        assertEquals(LiveSessionLogic.RecoveryAction.FATAL_PERMISSION, perm.action);
    }
}
