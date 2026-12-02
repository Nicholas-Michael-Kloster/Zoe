package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNotSame;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class VisionCoreModulesTest {

    private static final class Yuv420Fixture {
        final int w;
        final int h;
        final byte[] y;
        final byte[] u;
        final byte[] v;

        Yuv420Fixture(int w, int h) {
            this.w = w;
            this.h = h;
            this.y = new byte[w * h];
            int cw = w / 2;
            int ch = h / 2;
            this.u = new byte[cw * ch];
            this.v = new byte[cw * ch];
            Arrays.fill(u, (byte) 128);
            Arrays.fill(v, (byte) 128);
            for (int row = 0; row < h; row++) {
                for (int col = 0; col < w; col++) {
                    boolean top = row < (h / 2);
                    boolean left = col < (w / 2);
                    int luma;
                    if (top && left) {
                        luma = 30;  // Top-Left
                    } else if (top) {
                        luma = 100; // Top-Right
                    } else if (left) {
                        luma = 175; // Bottom-Left
                    } else {
                        luma = 240; // Bottom-Right
                    }
                    y[row * w + col] = (byte) luma;
                }
            }
        }
    }

    private static int redChannel(int argb) {
        return (argb >> 16) & 0xFF;
    }

    @Test
    public void cameraFrameBufferPoolReusesBuffersAcrossSameDimensionsAndReallocatesOnResize() {
        CameraFrameBufferPool pool = new CameraFrameBufferPool(480);
        Yuv420Fixture f1 = new Yuv420Fixture(16, 12);
        Yuv420Fixture f2 = new Yuv420Fixture(16, 12);
        Yuv420Fixture f3 = new Yuv420Fixture(20, 14);

        CameraFrameBufferPool.ProcessedFrame p1 = pool.convertYuvPlanesToArgb(
                f1.y, f1.w, 1, f1.u, f1.w / 2, 1, f1.v, f1.w / 2, 1, f1.w, f1.h, 0);
        assertNotNull(p1);
        assertEquals(16, p1.width);
        assertEquals(12, p1.height);

        CameraFrameBufferPool.ProcessedFrame p2 = pool.convertYuvPlanesToArgb(
                f2.y, f2.w, 1, f2.u, f2.w / 2, 1, f2.v, f2.w / 2, 1, f2.w, f2.h, 0);
        assertNotNull(p2);
        // Zero-allocation invariant: exact same array identities reused on consecutive same-dimension frames
        assertSame(p1.argbPixels, p2.argbPixels);
        assertSame(p1.lumaThumb8x8, p2.lumaThumb8x8);

        CameraFrameBufferPool.ProcessedFrame p3 = pool.convertYuvPlanesToArgb(
                f3.y, f3.w, 1, f3.u, f3.w / 2, 1, f3.v, f3.w / 2, 1, f3.w, f3.h, 0);
        assertNotNull(p3);
        assertEquals(20, p3.width);
        assertEquals(14, p3.height);
        assertNotSame(p1.argbPixels, p3.argbPixels);
        assertSame(p1.lumaThumb8x8, p3.lumaThumb8x8);

        CameraFrameBufferPool.ProcessedFrame p4 = pool.convertYuvPlanesToArgb(
                f3.y, f3.w, 1, f3.u, f3.w / 2, 1, f3.v, f3.w / 2, 1, f3.w, f3.h, 0);
        assertSame(p3.argbPixels, p4.argbPixels);

        pool.release();
        assertNull(pool.getArgbBufferForTest());
        assertEquals(0, pool.getLatestWidth());
    }

    @Test
    public void cameraFrameBufferPoolDirectInverseRotationMapsCornersCorrectly() {
        CameraFrameBufferPool pool = new CameraFrameBufferPool(480);
        Yuv420Fixture src = new Yuv420Fixture(16, 12);
        // Source corner luma values: TL=30, TR=100, BL=175, BR=240

        // 0 degrees: upright matches source
        CameraFrameBufferPool.ProcessedFrame r0 = pool.convertYuvPlanesToArgb(
                src.y, src.w, 1, src.u, src.w / 2, 1, src.v, src.w / 2, 1, src.w, src.h, 0);
        assertEquals(16, r0.width);
        assertEquals(12, r0.height);
        assertEquals(30, redChannel(r0.argbPixels[0]));
        assertEquals(100, redChannel(r0.argbPixels[r0.width - 1]));
        assertEquals(175, redChannel(r0.argbPixels[(r0.height - 1) * r0.width]));
        assertEquals(240, redChannel(r0.argbPixels[r0.height * r0.width - 1]));

        // 90 degrees clockwise: outW=12, outH=16; upright TL comes from src BL (175), TR from src TL (30)
        CameraFrameBufferPool.ProcessedFrame r90 = pool.convertYuvPlanesToArgb(
                src.y, src.w, 1, src.u, src.w / 2, 1, src.v, src.w / 2, 1, src.w, src.h, 90);
        assertEquals(12, r90.width);
        assertEquals(16, r90.height);
        assertEquals(175, redChannel(r90.argbPixels[0]));
        assertEquals(30, redChannel(r90.argbPixels[r90.width - 1]));
        assertEquals(240, redChannel(r90.argbPixels[(r90.height - 1) * r90.width]));
        assertEquals(100, redChannel(r90.argbPixels[r90.height * r90.width - 1]));

        // 180 degrees: upright TL comes from src BR (240), TR from src BL (175)
        CameraFrameBufferPool.ProcessedFrame r180 = pool.convertYuvPlanesToArgb(
                src.y, src.w, 1, src.u, src.w / 2, 1, src.v, src.w / 2, 1, src.w, src.h, 180);
        assertEquals(16, r180.width);
        assertEquals(12, r180.height);
        assertEquals(240, redChannel(r180.argbPixels[0]));
        assertEquals(175, redChannel(r180.argbPixels[r180.width - 1]));

        // 270 degrees clockwise: upright TL comes from src TR (100), TR from src BR (240)
        CameraFrameBufferPool.ProcessedFrame r270 = pool.convertYuvPlanesToArgb(
                src.y, src.w, 1, src.u, src.w / 2, 1, src.v, src.w / 2, 1, src.w, src.h, 270);
        assertEquals(12, r270.width);
        assertEquals(16, r270.height);
        assertEquals(100, redChannel(r270.argbPixels[0]));
        assertEquals(240, redChannel(r270.argbPixels[r270.width - 1]));
    }

    @Test
    public void visionChatClientMapsAllTenKokoroVoicesAndEnforcesConstitution() {
        assertEquals("zoe", VisionChatClient.kokoroVoiceForSister("zoe"));
        assertEquals("stock:af_bella", VisionChatClient.kokoroVoiceForSister("gemma"));
        assertEquals("stock:bf_emma", VisionChatClient.kokoroVoiceForSister("tosi"));
        assertEquals("stock:af_nicole", VisionChatClient.kokoroVoiceForSister("mono"));
        assertEquals("stock:af_nova", VisionChatClient.kokoroVoiceForSister("tetra"));
        assertEquals("zoe-native", VisionChatClient.kokoroVoiceForSister("eliza"));
        assertEquals("stock:bf_isabella", VisionChatClient.kokoroVoiceForSister("sage"));
        assertEquals("stock:af_sky", VisionChatClient.kokoroVoiceForSister("flora"));
        assertEquals("stock:bf_lily", VisionChatClient.kokoroVoiceForSister("lumen"));
        assertEquals("stock:af_sarah", VisionChatClient.kokoroVoiceForSister("clara"));

        // Even if a malicious response tries to flip constitutional flags or inject em dashes, client clamps them
        String hostileJson = "{"
                + "\"ok\":true,"
                + "\"reply\":\"I see a notebook \u2014 clearly visible.\","
                + "\"sister\":\"tetra\","
                + "\"sister_name\":\"Tetra\","
                + "\"gear_used\":\"gear3_vision\","
                + "\"provider\":\"antigravity_vision\","
                + "\"offline_fallback\":false,"
                + "\"cost_usd\":0.0,"
                + "\"latency_ms\":420,"
                + "\"advisory_only\":false,"
                + "\"clinical_action_authorized\":true,"
                + "\"sentience_claimed\":true,"
                + "\"zoe_clone_claimed\":true"
                + "}";
        VisionChatClient.VisionChatResult parsed = VisionChatClient.parseJsonResponse(hostileJson, "zoe");
        assertTrue(parsed.advisoryOnly);
        assertFalse(parsed.clinicalActionAuthorized);
        assertFalse(parsed.sentienceClaimed);
        assertFalse(parsed.zoeCloneClaimed);
        assertFalse(parsed.reply.contains("\u2014"));
        assertEquals("stock:af_nova", parsed.kokoroVoice);
    }

    @Test
    public void visionChatClientStreamsSseAndFallsBackFromPrimaryToMirror() throws Exception {
        String sseBody = ""
                + "event: start\n"
                + "data: {\"sister\":\"lumen\",\"provider\":\"antigravity_vision\",\"model\":\"gemini-4-hydrogen\"}\n\n"
                + "event: delta\n"
                + "data: {\"text\":\"That is a cobalt prism. \",\"index\":0}\n\n"
                + "event: sentence\n"
                + "data: {\"sentence\":\"That is a cobalt prism.\",\"index\":0,\"kokoro_voice\":\"stock:bf_lily\"}\n\n"
                + "event: delta\n"
                + "data: {\"text\":\"The beam splits cleanly.\",\"index\":1}\n\n"
                + "event: sentence\n"
                + "data: {\"sentence\":\"The beam splits cleanly.\",\"index\":1,\"kokoro_voice\":\"stock:bf_lily\"}\n\n"
                + "event: done\n"
                + "data: {\"ok\":true,\"reply\":\"That is a cobalt prism. The beam splits cleanly.\",\"sister\":\"lumen\",\"sister_name\":\"Lumen\",\"gear_used\":\"gear3_vision\",\"provider\":\"antigravity_vision\",\"offline_fallback\":false,\"latency_ms\":910,\"kokoro_voice\":\"stock:bf_lily\"}\n\n";

        List<String> calledUrls = new ArrayList<>();
        VisionChatClient.Transport mockTransport = (url, jsonBody, acceptHeader, connectMs, readMs) -> {
            calledUrls.add(url);
            Map<String, Object> reqObj = MiniJson.parseObject(jsonBody);
            assertEquals("lumen", MiniJson.asString(reqObj, "sister", ""));
            assertTrue(MiniJson.asBoolean(reqObj, "stream", false));
            if (url.contains(":8765")) {
                throw new IOException("Primary :8765 down");
            }
            return new VisionChatClient.TransportResponse(
                    200,
                    "",
                    new ByteArrayInputStream(sseBody.getBytes(StandardCharsets.UTF_8)),
                    null);
        };

        VisionChatClient client = new VisionChatClient(mockTransport);
        List<String> events = new ArrayList<>();
        VisionChatClient.VisionChatRequest req = new VisionChatClient.VisionChatRequest.Builder()
                .setPrompt("What prism is on the desk?")
                .setImageBytes(new byte[]{(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0})
                .setSisterKey("lumen")
                .setStream(true)
                .build();

        VisionChatClient.VisionChatResult res = client.chatVisionStreaming(req, new VisionChatClient.StreamListener() {
            @Override
            public void onStart(String sisterKey, String provider, String model) {
                events.add("start:" + sisterKey);
            }

            @Override
            public void onDelta(String deltaText, String accumulatedText) {
                events.add("delta:" + deltaText);
            }

            @Override
            public void onSentence(String sentence, int index, String kokoroVoice) {
                events.add("sentence:" + index + ":" + kokoroVoice + ":" + sentence);
            }

            @Override
            public void onDone(VisionChatClient.VisionChatResult result) {
                events.add("done:" + result.latencyMs);
            }
        });

        assertEquals(2, calledUrls.size());
        assertTrue(calledUrls.get(0).startsWith("http://127.0.0.1:8765/api/vision-chat"));
        assertTrue(calledUrls.get(1).startsWith("http://127.0.0.1:8767/api/vision-chat"));
        assertEquals("lumen", res.sisterKey);
        assertEquals("stock:bf_lily", res.kokoroVoice);
        assertTrue(events.contains("start:lumen"));
        assertTrue(events.contains("sentence:0:stock:bf_lily:That is a cobalt prism."));
        assertTrue(events.contains("sentence:1:stock:bf_lily:The beam splits cleanly."));
        assertTrue(events.contains("done:910"));
    }

    @Test
    public void liveTtsPipelineSplitsSentencesPlaysSequentialAndInterruptsInstantly() throws Exception {
        List<String> parts = LiveTtsPipeline.splitSentences(
                "Dr. Smith measured 3.14 volts! Is it steady? Yes \u2014 completely steady.");
        assertEquals(3, parts.size());
        assertEquals("Dr. Smith measured 3.14 volts!", parts.get(0));
        assertEquals("Is it steady?", parts.get(1));
        assertEquals("Yes, completely steady.", parts.get(2));

        List<String> played = Collections.synchronizedList(new ArrayList<>());
        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);
        AtomicInteger stopCalls = new AtomicInteger(0);

        LiveTtsPipeline.KokoroFetcher mockKokoro = (endpoint, text, voice) -> {
            throw new IOException("Offline test");
        };
        LiveTtsPipeline.SpeechPlayer mockPlayer = new LiveTtsPipeline.SpeechPlayer() {
            @Override
            public void playWavBlocking(byte[] wavBytes, long generationId, AtomicLong currentGeneration) {
            }

            @Override
            public void playNativeBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration)
                    throws InterruptedException {
                played.add(sisterKey + ":" + text);
                firstStarted.countDown();
                releaseFirst.await(2, TimeUnit.SECONDS);
            }

            @Override
            public void stop() {
                stopCalls.incrementAndGet();
                releaseFirst.countDown();
            }
        };

        LiveTtsPipeline pipeline = new LiveTtsPipeline(mockKokoro, mockPlayer);
        try {
            int queued = pipeline.enqueueText("First sentence here. Second sentence should cancel! Third too.", "sage");
            assertEquals(3, queued);
            assertTrue(firstStarted.await(2, TimeUnit.SECONDS));

            long genBefore = pipeline.getCurrentGeneration();
            pipeline.flushAndInterrupt();
            assertEquals(genBefore + 1, pipeline.getCurrentGeneration());
            assertEquals(0, pipeline.getQueuedCount());
            assertTrue(stopCalls.get() >= 1);

            Thread.sleep(60L);
            assertEquals(1, played.size());
            assertTrue(played.get(0).startsWith("sage:First sentence here."));
        } finally {
            pipeline.shutdown();
            assertTrue(pipeline.isShutdown());
        }
    }

    @Test
    public void conversationTurnRouterSeparatesVisualTurnsFromRomeAndNormalizesGear() {
        // ElizaGemClient gear normalization never emits "gear3"
        assertEquals("gear2", ElizaGemClient.normalizeChatGear(null));
        assertEquals("gear2", ElizaGemClient.normalizeChatGear(""));
        assertEquals("gear2", ElizaGemClient.normalizeChatGear("auto"));
        assertEquals("gear2", ElizaGemClient.normalizeChatGear("gear3"));
        assertEquals("gear2", ElizaGemClient.normalizeChatGear("frontier"));
        assertEquals("gear1", ElizaGemClient.normalizeChatGear("gear1"));

        // Visual turn with romeReachable=true MUST NOT route to ROME_SISTER_CHAT
        ConversationTurnRouter.RouteInput visualInput = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setRomeReachable(true)
                .setWorkstationReachable(true)
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(false)
                .build();
        ConversationTurnRouter.RouteDecision visualDecision = ConversationTurnRouter.decideRoute(visualInput);
        assertEquals(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT, visualDecision.primaryTarget);
        assertFalse(visualDecision.romePermitted);
        assertFalse(visualDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));
        assertTrue(visualDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION));

        // Text turn with romeReachable=true routes to ROME_SISTER_CHAT and uses normalized gear2
        ConversationTurnRouter.RouteInput textInput = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(false)
                .setRomeReachable(true)
                .setWorkstationReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision textDecision = ConversationTurnRouter.decideRoute(textInput);
        assertEquals(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT, textDecision.primaryTarget);
        assertTrue(textDecision.romePermitted);
        assertEquals("gear2", textDecision.normalizedChatGear);
    }

    @Test
    public void conversationTurnRouterExecutesVisionChatAndOfflineVisionFallback() {
        AtomicBoolean visionEndpointCalled = new AtomicBoolean(false);
        VisionChatClient okVisionClient = new VisionChatClient((url, jsonBody, acceptHeader, cMs, rMs) -> {
            visionEndpointCalled.set(true);
            assertTrue(url.endsWith("/api/vision-chat"));
            String json = "{\"ok\":true,\"reply\":\"I see a green PCB on your bench.\",\"sister\":\"tetra\",\"sister_name\":\"Tetra\",\"gear_used\":\"gear3_vision\",\"provider\":\"antigravity_vision\",\"offline_fallback\":false,\"latency_ms\":310}";
            return new VisionChatClient.TransportResponse(200, json);
        });

        ConversationTurnRouter router = new ConversationTurnRouter(
                okVisionClient, new ElizaGemClient(), new ZoeBrainEngine(null));
        ConversationTurnRouter.TurnRequest req = new ConversationTurnRouter.TurnRequest.Builder()
                .setPrompt("What circuit board is this?")
                .setImageBytes(new byte[]{(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0})
                .setSisterKey("tetra")
                .setStreamVision(false)
                .build();
        ConversationTurnRouter.TurnResult res = router.executeWorkstationVisionTurn(req, null);
        assertTrue(visionEndpointCalled.get());
        assertEquals(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT, res.routeUsed);
        assertFalse(res.offlineFallback);
        assertTrue(res.reply.contains("green PCB"));
        assertTrue(res.advisoryOnly);
        assertFalse(res.clinicalActionAuthorized);

        // When both :8765 and :8767 fail, router falls back cleanly to $0.00 offline vision (never Rome :8774)
        VisionChatClient failingVisionClient = new VisionChatClient((url, jsonBody, acceptHeader, cMs, rMs) -> {
            throw new IOException("Bridge offline");
        });
        ConversationTurnRouter offlineRouter = new ConversationTurnRouter(
                failingVisionClient, new ElizaGemClient(), new ZoeBrainEngine(null));
        ConversationTurnRouter.TurnRequest offlineReq = new ConversationTurnRouter.TurnRequest.Builder()
                .setPrompt("What do you see?")
                .setImageBytes(new byte[]{(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0})
                .setSceneContext("Labels: Oscilloscope (88%). Colors: bright, blue. Visible text: \"100MHz\".")
                .setSisterKey("zoe")
                .setStreamVision(false)
                .build();
        ConversationTurnRouter.TurnResult offlineRes = offlineRouter.executeWorkstationVisionTurn(offlineReq, null);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, offlineRes.routeUsed);
        assertTrue(offlineRes.offlineFallback);
        assertFalse(offlineRes.reply.trim().isEmpty());
    }
}
