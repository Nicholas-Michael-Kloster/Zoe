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
import java.nio.ByteBuffer;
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

    @Test
    public void cameraFrameBufferPoolScalesRationallyWithBilinearSamplingAndPreservesDefaultEdge() {
        assertEquals(512, CameraFrameBufferPool.DEFAULT_MAX_LONG_EDGE);
        CameraFrameBufferPool pool = new CameraFrameBufferPool(768);

        // 960x720 with maxLongEdge=768 must rationally scale to 768x576 (never step==1 -> 960x720)
        Yuv420Fixture f960 = new Yuv420Fixture(960, 720);
        CameraFrameBufferPool.ProcessedFrame scaled0 = pool.convertYuvPlanesToArgb(
                f960.y, f960.w, 1, f960.u, f960.w / 2, 1, f960.v, f960.w / 2, 1, f960.w, f960.h, 0);
        assertNotNull(scaled0);
        assertEquals(768, scaled0.width);
        assertEquals(576, scaled0.height);
        assertEquals(30, redChannel(scaled0.argbPixels[0]), 2);
        assertEquals(100, redChannel(scaled0.argbPixels[scaled0.width - 1]), 2);
        assertEquals(175, redChannel(scaled0.argbPixels[(scaled0.height - 1) * scaled0.width]), 2);
        assertEquals(240, redChannel(scaled0.argbPixels[scaled0.height * scaled0.width - 1]), 2);

        // 90 deg rotation swaps output axes cleanly to 576x768
        CameraFrameBufferPool.ProcessedFrame scaled90 = pool.convertYuvPlanesToArgb(
                f960.y, f960.w, 1, f960.u, f960.w / 2, 1, f960.v, f960.w / 2, 1, f960.w, f960.h, 90);
        assertNotNull(scaled90);
        assertEquals(576, scaled90.width);
        assertEquals(768, scaled90.height);
        assertEquals(175, redChannel(scaled90.argbPixels[0]), 2);
        assertEquals(30, redChannel(scaled90.argbPixels[scaled90.width - 1]), 2);

        // 1280x720 with maxLongEdge=768 scales cleanly to 768x432
        Yuv420Fixture f1280 = new Yuv420Fixture(1280, 720);
        CameraFrameBufferPool.ProcessedFrame hd = pool.convertYuvPlanesToArgb(
                f1280.y, f1280.w, 1, f1280.u, f1280.w / 2, 1, f1280.v, f1280.w / 2, 1, f1280.w, f1280.h, 0);
        assertNotNull(hd);
        assertEquals(768, hd.width);
        assertEquals(432, hd.height);
    }

    @Test
    public void cameraFrameBufferPoolDirectByteBufferBulkCopyHandlesYuvAndRgbaPadding() {
        CameraFrameBufferPool pool = new CameraFrameBufferPool(768);
        int w = 960;
        int h = 720;
        int yRowStride = w + 32;
        int uvRowStride = (w / 2) + 16;

        ByteBuffer yDirect = ByteBuffer.allocateDirect(yRowStride * h);
        ByteBuffer uDirect = ByteBuffer.allocateDirect(uvRowStride * (h / 2));
        ByteBuffer vDirect = ByteBuffer.allocateDirect(uvRowStride * (h / 2));

        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                int luma = (r < h / 2) ? (c < w / 2 ? 30 : 100) : (c < w / 2 ? 175 : 240);
                yDirect.put(r * yRowStride + c, (byte) luma);
            }
        }
        for (int r = 0; r < h / 2; r++) {
            for (int c = 0; c < w / 2; c++) {
                uDirect.put(r * uvRowStride + c, (byte) 128);
                vDirect.put(r * uvRowStride + c, (byte) 128);
            }
        }
        yDirect.position(17); // ensure caller position/limit are preserved untouched
        int origYLimit = yDirect.limit();

        CameraFrameBufferPool.ProcessedFrame pf1 = pool.convertYuvBuffersToArgb(
                yDirect, yRowStride, 1, uDirect, uvRowStride, 1, vDirect, uvRowStride, 1, w, h, 0);
        assertNotNull(pf1);
        assertEquals(768, pf1.width);
        assertEquals(576, pf1.height);
        assertEquals(17, yDirect.position());
        assertEquals(origYLimit, yDirect.limit());
        assertEquals(30, redChannel(pf1.argbPixels[0]), 2);
        assertEquals(240, redChannel(pf1.argbPixels[pf1.width * pf1.height - 1]), 2);

        // Consecutive direct-buffer call reuses argbPixels & lumaThumb8x8
        CameraFrameBufferPool.ProcessedFrame pf2 = pool.convertYuvBuffersToArgb(
                yDirect, yRowStride, 1, uDirect, uvRowStride, 1, vDirect, uvRowStride, 1, w, h, 0);
        assertSame(pf1.argbPixels, pf2.argbPixels);
        assertSame(pf1.lumaThumb8x8, pf2.lumaThumb8x8);

        // Direct ByteBuffer RGBA rational scaling with rowStride padding
        CameraFrameBufferPool rgbaPool = new CameraFrameBufferPool(512);
        int rw = 1000;
        int rh = 500;
        int rStride = rw * 4 + 32;
        ByteBuffer rgbaDirect = ByteBuffer.allocateDirect(rStride * rh);
        for (int r = 0; r < rh; r++) {
            for (int c = 0; c < rw; c++) {
                int off = r * rStride + c * 4;
                rgbaDirect.put(off, (byte) (r < rh / 2 ? 0xEE : 0x10));
                rgbaDirect.put(off + 1, (byte) 0x20);
                rgbaDirect.put(off + 2, (byte) (r < rh / 2 ? 0x10 : 0xEE));
                rgbaDirect.put(off + 3, (byte) 0xFF);
            }
        }
        CameraFrameBufferPool.ProcessedFrame rgbaScaled = rgbaPool.processRgbaBuffer(
                rgbaDirect, rw, rh, rStride, 4);
        assertNotNull(rgbaScaled);
        assertEquals(512, rgbaScaled.width);
        assertEquals(256, rgbaScaled.height);
        assertEquals(0xEE, redChannel(rgbaScaled.argbPixels[0]), 2);
        assertEquals(0xEE, rgbaScaled.argbPixels[rgbaScaled.width * rgbaScaled.height - 1] & 0xFF, 2);
    }

    @Test
    public void cameraFrameBufferPoolConcurrentConvertAndEncodeNeverDeadlock() throws Exception {
        CameraFrameBufferPool pool = new CameraFrameBufferPool(768);
        Yuv420Fixture fixture = new Yuv420Fixture(960, 720);
        CountDownLatch startLatch = new CountDownLatch(1);
        CountDownLatch doneLatch = new CountDownLatch(2);
        AtomicBoolean failed = new AtomicBoolean(false);

        Thread converter = new Thread(() -> {
            try {
                startLatch.await(2, TimeUnit.SECONDS);
                for (int i = 0; i < 120; i++) {
                    CameraFrameBufferPool.ProcessedFrame pf = pool.convertYuvPlanesToArgb(
                            fixture.y, fixture.w, 1,
                            fixture.u, fixture.w / 2, 1,
                            fixture.v, fixture.w / 2, 1,
                            fixture.w, fixture.h, 0);
                    if (pf == null || pf.width != 768 || pf.height != 576) {
                        failed.set(true);
                    }
                }
            } catch (Throwable t) {
                failed.set(true);
            } finally {
                doneLatch.countDown();
            }
        });

        Thread encoder = new Thread(() -> {
            try {
                startLatch.await(2, TimeUnit.SECONDS);
                for (int i = 0; i < 120; i++) {
                    // On pure JVM (Bitmap.createBitmap returns null), encodeLatestJpeg returns null safely without stalling converter
                    pool.encodeLatestJpeg(80);
                }
            } catch (Throwable t) {
                failed.set(true);
            } finally {
                doneLatch.countDown();
            }
        });

        converter.start();
        encoder.start();
        startLatch.countDown();
        assertTrue("Concurrent frame conversion and JPEG encoding timed out", doneLatch.await(5, TimeUnit.SECONDS));
        assertFalse("Unexpected failure during concurrent conversion/encoding", failed.get());
        pool.release();
        assertNull(pool.getArgbBufferForTest());
    }
}
