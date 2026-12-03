package research.zoetic.zoe;

import android.content.Context;
import android.content.SharedPreferences;

import org.junit.Test;

import java.io.InputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

public final class LiveTransportAndGroundingTest {

    private static final class InMemoryPrefs implements SharedPreferences {
        private final Map<String, Object> store = new HashMap<>();

        @Override public Map<String, ?> getAll() { return new HashMap<>(store); }
        @Override public String getString(String key, String defValue) {
            Object v = store.get(key);
            return v instanceof String ? (String) v : defValue;
        }
        @Override @SuppressWarnings("unchecked")
        public Set<String> getStringSet(String key, Set<String> defValues) {
            Object v = store.get(key);
            return v instanceof Set ? new HashSet<>((Set<String>) v) : defValues;
        }
        @Override public int getInt(String key, int defValue) {
            Object v = store.get(key);
            return v instanceof Integer ? (Integer) v : defValue;
        }
        @Override public long getLong(String key, long defValue) {
            Object v = store.get(key);
            return v instanceof Long ? (Long) v : defValue;
        }
        @Override public float getFloat(String key, float defValue) {
            Object v = store.get(key);
            return v instanceof Float ? (Float) v : defValue;
        }
        @Override public boolean getBoolean(String key, boolean defValue) {
            Object v = store.get(key);
            return v instanceof Boolean ? (Boolean) v : defValue;
        }
        @Override public boolean contains(String key) { return store.containsKey(key); }
        @Override public Editor edit() {
            return new Editor() {
                private final Map<String, Object> pending = new HashMap<>();
                private final Set<String> removals = new HashSet<>();
                private boolean clearAll = false;

                @Override public Editor putString(String key, String value) { pending.put(key, value); return this; }
                @Override public Editor putStringSet(String key, Set<String> values) {
                    pending.put(key, values == null ? null : new HashSet<>(values));
                    return this;
                }
                @Override public Editor putInt(String key, int value) { pending.put(key, value); return this; }
                @Override public Editor putLong(String key, long value) { pending.put(key, value); return this; }
                @Override public Editor putFloat(String key, float value) { pending.put(key, value); return this; }
                @Override public Editor putBoolean(String key, boolean value) { pending.put(key, value); return this; }
                @Override public Editor remove(String key) { removals.add(key); return this; }
                @Override public Editor clear() { clearAll = true; return this; }
                @Override public boolean commit() { apply(); return true; }
                @Override public void apply() {
                    if (clearAll) store.clear();
                    for (String k : removals) store.remove(k);
                    store.putAll(pending);
                }
            };
        }
        @Override public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener listener) {}
        @Override public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener listener) {}
    }

    private static byte[] buildUnmaskedServerFrame(boolean fin, int opcode, byte[] payload) {
        byte[] data = payload == null ? new byte[0] : payload;
        ByteArrayOutputStream out = new ByteArrayOutputStream(data.length + 10);
        out.write((fin ? 0x80 : 0x00) | (opcode & 0x0F));
        if (data.length <= 125) {
            out.write(data.length);
        } else {
            out.write(126);
            out.write((data.length >> 8) & 0xFF);
            out.write(data.length & 0xFF);
        }
        out.write(data, 0, data.length);
        return out.toByteArray();
    }

    @Test
    public void geminiLiveSetupIncludesGenerationConfigAndConstitutionalFraming() {
        String setupJson = GeminiLiveClient.buildSetupMessage("gemini-2.0-flash-live-001", "You are Lumen.");
        assertFalse(setupJson.contains("\u2014"));
        Map<String, Object> root = MiniJson.parseObject(setupJson);
        Map<String, Object> setup = MiniJson.asObject(root.get("setup"));
        assertNotNull(setup);
        assertEquals("models/gemini-2.0-flash-live-001", setup.get("model"));
        Map<String, Object> genCfg = MiniJson.asObject(setup.get("generationConfig"));
        assertNotNull(genCfg);
        assertEquals(0.55, MiniJson.asDouble(genCfg, "temperature", -1.0), 1e-6);
        assertEquals(220, MiniJson.asInt(genCfg, "maxOutputTokens", -1));
        List<Object> modalities = MiniJson.asArray(genCfg.get("responseModalities"));
        assertEquals(Collections.singletonList("TEXT"), modalities);
        assertTrue(setupJson.contains("advisory_only=true"));
        assertTrue(setupJson.contains("clinical_action_authorized=false"));
    }

    @Test
    public void geminiLiveCloseReasonParsingPingPongFragmentationAndLocalInterrupt() throws Exception {
        assertEquals("server_close", GeminiLiveClient.parseCloseReason(new byte[0]));
        assertEquals("close_1000", GeminiLiveClient.parseCloseReason(new byte[]{0x03, (byte) 0xE8}));
        assertEquals("close_1007: Invalid root key", GeminiLiveClient.parseCloseReason(
                new byte[]{0x03, (byte) 0xEF, 'I', 'n', 'v', 'a', 'l', 'i', 'd', ' ', 'r', 'o', 'o', 't', ' ', 'k', 'e', 'y'}));

        ByteArrayOutputStream serverStream = new ByteArrayOutputStream();
        serverStream.write(buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_TEXT,
                "{\"setupComplete\":{}}".getBytes(StandardCharsets.UTF_8)));
        serverStream.write(buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_PING,
                "hb".getBytes(StandardCharsets.UTF_8)));
        String frag1 = "{\"serverContent\":{\"modelTurn\":{\"parts\":[{\"text\":\"Hello \"";
        String frag2 = "}]}}}";
        serverStream.write(buildUnmaskedServerFrame(false, GeminiLiveClient.OPCODE_TEXT,
                frag1.getBytes(StandardCharsets.UTF_8)));
        serverStream.write(buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_CONTINUATION,
                frag2.getBytes(StandardCharsets.UTF_8)));
        serverStream.write(buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_PONG,
                "ack".getBytes(StandardCharsets.UTF_8)));
        byte[] closePayload = new byte[]{0x03, (byte) 0xEF, 'B', 'a', 'd', ' ', 'k', 'e', 'y'};
        serverStream.write(buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_CLOSE, closePayload));

        ByteArrayOutputStream clientOut = new ByteArrayOutputStream();
        List<String> events = new ArrayList<>();
        GeminiLiveClient client = new GeminiLiveClient();
        client.pumpFramesForTest(new ByteArrayInputStream(serverStream.toByteArray()), clientOut,
                new GeminiLiveClient.Listener() {
                    @Override public void onSetupComplete() { events.add("setup"); }
                    @Override public void onTextDelta(String delta) { events.add("delta:" + delta); }
                    @Override public void onTurnComplete() { events.add("done"); }
                    @Override public void onInterrupted() { events.add("interrupted"); }
                    @Override public void onClosed(String reason) { events.add("closed:" + reason); }
                });

        assertTrue(events.contains("setup"));
        assertTrue(events.contains("delta:Hello "));
        assertTrue(events.contains("closed:close_1007: Bad key"));
        assertTrue(client.getLastPongReceivedMs() > 0L);

        // Verify PONG was written back for the server PING, and sendInterrupt writes ZERO frames.
        ByteArrayInputStream outFrames = new ByteArrayInputStream(clientOut.toByteArray());
        GeminiLiveClient.WsFrame pongFrame = GeminiLiveClient.decodeServerFrame(outFrames);
        assertEquals(GeminiLiveClient.OPCODE_PONG, pongFrame.opcode);
        assertEquals("hb", new String(pongFrame.payload, StandardCharsets.UTF_8));

        int bytesBeforeInterrupt = clientOut.size();
        client.sendInterrupt();
        assertEquals(bytesBeforeInterrupt, clientOut.size());
        assertFalse(client.hasPendingTurn());
    }

    @Test
    public void cloudVisionResolvesFastModelAndAppliesThinkingBudgetOnlyToFlash25() {
        assertEquals("gemini-2.5-flash", CloudVisionClient.resolveFastVisionModel((Context) null));
        assertEquals("gemini-2.5-flash", MultiAiClient.savedLiveVisionModel((Context) null));

        SharedPreferences prefs = new InMemoryPrefs();
        assertEquals("gemini-2.5-pro", MultiAiClient.savedModel(prefs, MultiAiClient.Provider.GEMINI));
        assertEquals("gemini-2.5-flash", MultiAiClient.savedLiveVisionModel(prefs));
        assertEquals("gemini-2.5-flash", CloudVisionClient.resolveFastVisionModel(prefs));

        MultiAiClient.saveLiveVisionModel(prefs, "gemini-2.5-flash-lite");
        assertEquals("gemini-2.5-flash-lite", CloudVisionClient.resolveFastVisionModel(prefs));

        // Even if someone tries to store Pro as the live vision model, resolver clamps to Flash.
        MultiAiClient.saveLiveVisionModel(prefs, "gemini-2.5-pro");
        assertEquals("gemini-2.5-flash", CloudVisionClient.resolveFastVisionModel(prefs));
        assertEquals("gemini-2.5-pro", MultiAiClient.savedModel(prefs, MultiAiClient.Provider.GEMINI));

        List<ChatHistoryStore.ChatMessage> history = Arrays.asList(
                new ChatHistoryStore.ChatMessage("user", "What is on the left?", "YOU", "", 0),
                new ChatHistoryStore.ChatMessage("zoe", "A red ceramic mug.", "ZOE", "", 120));

        String flashJson = CloudVisionClient.buildRequestJson(
                "gemini-2.5-flash",
                "You are Zoe.",
                "What about on the right?",
                history,
                "AQID");
        Map<String, Object> flashRoot = MiniJson.parseObject(flashJson);
        assertTrue(flashRoot.containsKey("systemInstruction"));
        List<Object> contents = MiniJson.asArray(flashRoot.get("contents"));
        assertEquals(3, contents.size());
        Map<String, Object> flashGenCfg = MiniJson.asObject(flashRoot.get("generationConfig"));
        assertEquals(0.55, MiniJson.asDouble(flashGenCfg, "temperature", -1.0), 1e-6);
        assertEquals(220, MiniJson.asInt(flashGenCfg, "maxOutputTokens", -1));
        Map<String, Object> thinkingCfg = MiniJson.asObject(flashGenCfg.get("thinkingConfig"));
        assertNotNull(thinkingCfg);
        assertEquals(0, MiniJson.asInt(thinkingCfg, "thinkingBudget", -1));

        // Pro and 2.0-flash must NEVER receive thinkingConfig.thinkingBudget=0
        String proJson = CloudVisionClient.buildRequestJson(
                "gemini-2.5-pro", "You are Zoe.", "Describe this.", null, "AQID");
        Map<String, Object> proGenCfg = MiniJson.asObject(MiniJson.parseObject(proJson).get("generationConfig"));
        assertFalse(proGenCfg.containsKey("thinkingConfig"));

        String v20Json = CloudVisionClient.buildRequestJson(
                "gemini-2.0-flash", "You are Zoe.", "Describe this.", null, "AQID");
        Map<String, Object> v20GenCfg = MiniJson.asObject(MiniJson.parseObject(v20Json).get("generationConfig"));
        assertFalse(v20GenCfg.containsKey("thinkingConfig"));
    }

    @Test
    public void sseParsersIgnoreThoughtOnlyPartsWithoutDroppingValidTextDeltas() throws IOException {
        String thoughtOnly = "{\"candidates\":[{\"content\":{\"parts\":[{\"thought\":true,\"text\":\"Hidden reasoning\"}]}}]}";
        String mixedChunk = "{\"candidates\":[{\"content\":{\"parts\":[{\"thought\":true,\"text\":\"secret\"},{\"text\":\"I see a notebook.\"}]}}]}";

        assertEquals("", CloudVisionClient.parseSseDataLine("data: " + thoughtOnly));
        assertEquals("I see a notebook.", CloudVisionClient.parseSseDataLine("data: " + mixedChunk));
        assertEquals("", MultiAiClient.parseGeminiSseDelta(thoughtOnly));
        assertEquals("I see a notebook.", MultiAiClient.parseGeminiSseDelta(mixedChunk));

        String sseStream = ""
                + "data: " + thoughtOnly + "\n\n"
                + "data: {\"candidates\":[{\"content\":{\"parts\":[{\"text\":\"I see \"}]}}]}\n\n"
                + "data: {\"candidates\":[{\"content\":{\"parts\":[{\"thought\":true,\"text\":\"more thoughts\"},{\"text\":\"a blue pen.\"}]}}]}\n\n"
                + "data: [DONE]\n\n";
        List<String> partials = new ArrayList<>();
        String finalText = CloudVisionClient.consumeSseStream(
                new ByteArrayInputStream(sseStream.getBytes(StandardCharsets.UTF_8)),
                partials::add);
        assertEquals("I see a blue pen.", finalText);
        assertEquals(Arrays.asList("I see ", "I see a blue pen."), partials);
    }

    @Test
    public void conversationTurnRouterHonorsTalkBridgeReachableAndPropagatesLatencyMetadata() {
        ConversationTurnRouter.RouteInput unreachable = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setHasGeminiApiKey(false)
                .setWorkstationReachable(false)
                .setTalkBridgeReachable(false)
                .build();
        ConversationTurnRouter.RouteDecision offlineDecision = ConversationTurnRouter.decideRoute(unreachable);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, offlineDecision.primaryTarget);
        assertFalse(offlineDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT));

        ConversationTurnRouter.RouteInput bridgeOnly = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setHasGeminiApiKey(false)
                .setWorkstationReachable(false)
                .setTalkBridgeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision bridgeDecision = ConversationTurnRouter.decideRoute(bridgeOnly);
        assertEquals(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT, bridgeDecision.primaryTarget);

        // When routeInput explicitly marks workstation + talk bridge unreachable, router skips loopback probes.
        AtomicBoolean transportCalled = new AtomicBoolean(false);
        VisionChatClient probeTrapClient = new VisionChatClient((url, body, accept, cMs, rMs) -> {
            transportCalled.set(true);
            throw new IOException("Should not have probed");
        });
        ConversationTurnRouter router = new ConversationTurnRouter(
                probeTrapClient, new ElizaGemClient(), new ZoeBrainEngine(null));
        ConversationTurnRouter.TurnResult skipResult = router.executeWorkstationVisionTurn(
                new ConversationTurnRouter.TurnRequest.Builder()
                        .setPrompt("What is this?")
                        .setImageBytes(new byte[]{1, 2, 3, 4})
                        .setSceneContext("Visible text: \"ZOE\".")
                        .setRouteInput(unreachable)
                        .build(),
                null);
        assertFalse(transportCalled.get());
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, skipResult.routeUsed);
        assertTrue(skipResult.offlineFallback);
        assertEquals(-1, skipResult.firstTokenMs);

        // Streaming vision turn records firstTokenMs >= 0 and modelId while keeping legacy constructor compatible.
        String sseBody = ""
                + "event: delta\n"
                + "data: {\"text\":\"Green PCB.\",\"index\":0}\n\n"
                + "event: done\n"
                + "data: {\"ok\":true,\"reply\":\"Green PCB.\",\"sister\":\"lumen\",\"sister_name\":\"Lumen\",\"gear_used\":\"gear3_vision\",\"provider\":\"antigravity_vision\",\"model\":\"gemini-4-hydrogen\",\"offline_fallback\":false,\"latency_ms\":180}\n\n";
        VisionChatClient streamClient = new VisionChatClient((url, body, accept, cMs, rMs) ->
                new VisionChatClient.TransportResponse(
                        200, "", new ByteArrayInputStream(sseBody.getBytes(StandardCharsets.UTF_8)), null));
        ConversationTurnRouter streamRouter = new ConversationTurnRouter(
                streamClient, new ElizaGemClient(), new ZoeBrainEngine(null));
        ConversationTurnRouter.TurnResult streamRes = streamRouter.executeWorkstationVisionTurn(
                new ConversationTurnRouter.TurnRequest.Builder()
                        .setPrompt("Describe board")
                        .setImageBytes(new byte[]{1, 2, 3, 4})
                        .setSisterKey("lumen")
                        .setStreamVision(true)
                        .setRouteInput(bridgeOnly)
                        .build(),
                null);
        assertEquals(ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT, streamRes.routeUsed);
        assertTrue(streamRes.firstTokenMs >= 0);
        assertEquals("gemini-4-hydrogen", streamRes.modelId);
        assertEquals(180, streamRes.latencyMs);
    }

    @Test
    public void liveSessionLogicExtractsReadyClausesBuildsCleanVlmPromptAndSkipsFreshInlineJpeg() {
        // Trailing sentence >= 12 chars flushes immediately at buffer end without waiting for sentence 2.
        LiveSessionLogic.SentenceBatch trailing = LiveSessionLogic.extractReadyClauses("I see a coffee mug.", 0);
        assertEquals(1, trailing.sentences.size());
        assertEquals("I see a coffee mug.", trailing.sentences.get(0));

        // First clause splits at comma once >= 42 chars are ready.
        String clause1 = "I see a red ceramic coffee mug on your wooden desk, and a notebook";
        LiveSessionLogic.SentenceBatch firstClause = LiveSessionLogic.extractReadyClauses(clause1, 0);
        assertEquals(1, firstClause.sentences.size());
        assertEquals("I see a red ceramic coffee mug on your wooden desk,", firstClause.sentences.get(0));
        assertEquals("and a notebook", LiveSessionLogic.extractRemainder(clause1, firstClause.nextOffset));

        // Decimal, numeric comma, and abbreviation guards hold even at buffer end.
        assertEquals(0, LiveSessionLogic.extractReadyClauses("Please check with Dr.", 0).sentences.size());
        assertEquals(0, LiveSessionLogic.extractReadyClauses("The reading shows 3.", 0).sentences.size());
        assertEquals(0, LiveSessionLogic.extractReadyClauses(
                "The big total count across all tables is 123,", 0).sentences.size());
        assertEquals(0, LiveSessionLogic.extractReadyClauses("Meeting starts at 12:30 today", 0).sentences.size());

        // Existing extractReadySentences still requires trailing whitespace for backward compatibility.
        assertEquals(0, LiveSessionLogic.extractReadySentences("I see a coffee mug.", 0).sentences.size());

        String vlmPrompt = LiveSessionLogic.buildLiveVlmTurnPrompt(
                "Read the label",
                "ZOE LAB 42",
                "User's silver multimeter",
                "pitch=-18deg",
                false);
        assertFalse(vlmPrompt.contains("Labels:"));
        assertFalse(vlmPrompt.contains("\u2014"));
        assertTrue(vlmPrompt.contains("Visible text in frame: ZOE LAB 42"));
        assertTrue(vlmPrompt.contains("Recognized user memory: User's silver multimeter"));
        assertTrue(vlmPrompt.contains("Spatial attitude: pitch=-18deg"));
        assertTrue(vlmPrompt.contains("User said: Read the label"));

        assertTrue(LiveSessionLogic.shouldSkipInlineJpegWhenStreaming(10_000L, 10_200L));
        assertFalse(LiveSessionLogic.shouldSkipInlineJpegWhenStreaming(10_000L, 10_350L));
        assertFalse(LiveSessionLogic.shouldSkipInlineJpegWhenStreaming(0L, 10_200L));
        assertFalse(LiveSessionLogic.shouldSkipInlineJpegWhenStreaming(10_500L, 10_200L));
    }

    @Test
    public void visionChatClientAbortsStalledStreamWithoutMirrorRetryAndRouterFallsBackCleanly() throws Exception {
        // 1. Primary :8765 emits event: start then throws SocketTimeoutException/IOException -> MUST NOT retry :8767
        List<String> calledUrls = new ArrayList<>();
        List<Integer> observedReadTimeouts = new ArrayList<>();
        byte[] startChunk = "event: start\ndata: {\"sister\":\"zoe\",\"provider\":\"antigravity_vision\",\"model\":\"gemini-4-hydrogen\"}\n\n"
                .getBytes(StandardCharsets.UTF_8);
        VisionChatClient.Transport startThenTimeoutTransport = (url, body, accept, connectMs, readMs) -> {
            calledUrls.add(url);
            observedReadTimeouts.add(readMs);
            InputStream failAfterStart = new InputStream() {
                private int pos = 0;

                @Override
                public int read() throws IOException {
                    if (pos < startChunk.length) {
                        return startChunk[pos++] & 0xFF;
                    }
                    throw new java.net.SocketTimeoutException("Read timed out");
                }
            };
            return new VisionChatClient.TransportResponse(200, "", failAfterStart, null);
        };
        VisionChatClient stalledClient = new VisionChatClient(startThenTimeoutTransport);
        List<String> errors = new ArrayList<>();
        ConversationTurnRouter router = new ConversationTurnRouter(
                stalledClient, new ElizaGemClient(), new ZoeBrainEngine(null));
        ConversationTurnRouter.RouteInput bridgeReachable = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setTalkBridgeReachable(true)
                .build();

        ConversationTurnRouter.TurnResult fallbackRes = router.executeWorkstationVisionTurn(
                new ConversationTurnRouter.TurnRequest.Builder()
                        .setPrompt("What is on my desk?")
                        .setImageBytes(new byte[]{1, 2, 3, 4})
                        .setSceneContext("Visible text: \"OSCILLOSCOPE\".")
                        .setStreamVision(true)
                        .setRouteInput(bridgeReachable)
                        .build(),
                new VisionChatClient.StreamListener() {
                    @Override
                    public void onError(String message) {
                        errors.add(message);
                    }
                });

        assertEquals(1, calledUrls.size());
        assertTrue(calledUrls.get(0).contains(":8765"));
        assertEquals(Integer.valueOf(ConversationTurnRouter.LIVE_STREAM_READ_TIMEOUT_MS), observedReadTimeouts.get(0));
        assertEquals(1, errors.size());
        assertTrue(errors.get(0).contains("stalled before first token"));
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, fallbackRes.routeUsed);
        assertTrue(fallbackRes.offlineFallback);
        assertEquals(-1, fallbackRes.firstTokenMs);
        assertEquals("on-device-offline-vision", fallbackRes.modelId);

        // 2. Primary :8765 emits event: start then EOF with zero text -> throws stalled IOException without mirror retry
        calledUrls.clear();
        VisionChatClient emptyAfterStartClient = new VisionChatClient((url, body, accept, cMs, rMs) -> {
            calledUrls.add(url);
            return new VisionChatClient.TransportResponse(
                    200, "", new ByteArrayInputStream(startChunk), null);
        });
        boolean threwStall = false;
        try {
            emptyAfterStartClient.chatVisionStreaming(
                    new VisionChatClient.VisionChatRequest.Builder()
                            .setPrompt("Look here")
                            .setImageBytes(new byte[]{1, 2, 3, 4})
                            .setStream(true)
                            .setReadTimeoutMs(2_500)
                            .build(),
                    null);
        } catch (IOException expected) {
            threwStall = expected.getMessage().contains("stalled before first token");
        }
        assertTrue(threwStall);
        assertEquals(1, calledUrls.size());
    }

    @Test
    public void liveSessionLogicProtectsSingleLetterInitialismsAndSanitizesVlmPromptFields() {
        assertEquals(0, LiveSessionLogic.extractReadyClauses("Look at the U.", 0).sentences.size());
        assertEquals(0, LiveSessionLogic.extractReadyClauses("Try another tool, e.", 0).sentences.size());

        LiveSessionLogic.SentenceBatch initialism = LiveSessionLogic.extractReadyClauses(
                "This is A. I. research on Pixel.", 0);
        assertEquals(1, initialism.sentences.size());
        assertEquals("This is A. I. research on Pixel.", initialism.sentences.get(0));

        String sanitizedPrompt = LiveSessionLogic.buildLiveVlmTurnPrompt(
                "What does this say?",
                "Line 1 \u2014 header\r\nLine 2",
                "Old label \u2014 desk\nitem",
                "pitch=0deg",
                false);
        assertFalse(sanitizedPrompt.contains("\u2014"));
        assertTrue(sanitizedPrompt.contains("Visible text in frame: Line 1  -  header  Line 2")
                || sanitizedPrompt.contains("Visible text in frame: Line 1 - header Line 2")
                || (!sanitizedPrompt.contains("header\nLine 2") && sanitizedPrompt.contains("Line 1")));
        // Ensure no newlines inside embedded field values
        for (String line : sanitizedPrompt.split("\n")) {
            if (line.startsWith("Visible text in frame: ")) {
                assertFalse(line.contains("\r"));
                assertTrue(line.contains("Line 1") && line.contains("Line 2") && line.contains(" - "));
            }
            if (line.startsWith("Recognized user memory: ")) {
                assertFalse(line.contains("\r"));
                assertTrue(line.contains("Old label") && line.contains("item") && line.contains(" - "));
            }
        }
    }

    @Test
    public void conversationTurnRouterHybridLocalFirstPreservesCloudFirstDefaultAndHonorsFallbacks() {
        // 1. Default AUTO mode without preferLocalFirst stays cloud-first for visual turns
        ConversationTurnRouter.RouteInput defaultVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setAiCoreReady(true)
                .setOnDeviceVisionLlmInstalled(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision defaultDecision = ConversationTurnRouter.decideRoute(defaultVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.GEMINI_LIVE, defaultDecision.primaryTarget);
        assertFalse(defaultDecision.romePermitted);
        assertFalse(defaultDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));

        // 2. HYBRID_LOCAL_FIRST visual with aiCoreReady=true puts ON_DEVICE_OFFLINE_VISION first + escalation chain
        ConversationTurnRouter.RouteInput hybridAiCoreVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setAiCoreReady(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision aiCoreDecision = ConversationTurnRouter.decideRoute(hybridAiCoreVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, aiCoreDecision.primaryTarget);
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION,
                ConversationTurnRouter.RouteTarget.GEMINI_LIVE,
                ConversationTurnRouter.RouteTarget.CLOUD_VISION,
                ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT), aiCoreDecision.fallbackChain);
        assertFalse(aiCoreDecision.romePermitted);
        assertFalse(aiCoreDecision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));

        // 3. HYBRID_LOCAL_FIRST visual with onDeviceVisionLlmInstalled=true (even when aiCoreReady=false) stays local-first
        ConversationTurnRouter.RouteInput hybridVlmVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(true)
                .setGeminiLiveReady(false)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision vlmDecision = ConversationTurnRouter.decideRoute(hybridVlmVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION, vlmDecision.primaryTarget);
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION,
                ConversationTurnRouter.RouteTarget.CLOUD_VISION,
                ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT), vlmDecision.fallbackChain);

        // 4. Pixel 7 stub fallback without aiCoreReady or VLM escalates to Gemini/workstation first, ending local
        ConversationTurnRouter.RouteInput pixel7StubVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setAiCoreReady(false)
                .setOnDeviceVisionLlmInstalled(false)
                .setOnDeviceLlmInstalled(true)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setTalkBridgeReachable(true)
                .setRomeReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision pixel7Decision = ConversationTurnRouter.decideRoute(pixel7StubVisual);
        assertEquals(ConversationTurnRouter.RouteTarget.GEMINI_LIVE, pixel7Decision.primaryTarget);
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.GEMINI_LIVE,
                ConversationTurnRouter.RouteTarget.CLOUD_VISION,
                ConversationTurnRouter.RouteTarget.WORKSTATION_VISION_CHAT,
                ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION), pixel7Decision.fallbackChain);
        assertFalse(pixel7Decision.fallbackChain.contains(ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT));

        // 5. Offline invariant: allowCloud=false suppresses GEMINI_LIVE and CLOUD_VISION even when keys exist
        ConversationTurnRouter.RouteInput offlineVisual = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(true)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setAiCoreReady(false)
                .setAllowCloud(false)
                .setGeminiLiveReady(true)
                .setHasGeminiApiKey(true)
                .setWorkstationReachable(false)
                .setTalkBridgeReachable(false)
                .build();
        ConversationTurnRouter.RouteDecision offlineDecision = ConversationTurnRouter.decideRoute(offlineVisual);
        assertEquals(Collections.singletonList(ConversationTurnRouter.RouteTarget.ON_DEVICE_OFFLINE_VISION),
                offlineDecision.fallbackChain);

        // 6. HYBRID_LOCAL_FIRST text turns: onDeviceLlmInstalled=true puts ON_DEVICE_LLM before cloud/workstation/stem
        ConversationTurnRouter.RouteInput hybridLocalText = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(false)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setOnDeviceLlmInstalled(true)
                .setAllowCloud(true)
                .setHasActiveCloudKey(true)
                .setRomeReachable(true)
                .setWorkstationReachable(true)
                .build();
        ConversationTurnRouter.RouteDecision localTextDecision = ConversationTurnRouter.decideRoute(hybridLocalText);
        assertEquals(ConversationTurnRouter.RouteTarget.ON_DEVICE_LLM, localTextDecision.primaryTarget);
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.ON_DEVICE_LLM,
                ConversationTurnRouter.RouteTarget.CLOUD_AI,
                ConversationTurnRouter.RouteTarget.ROME_SISTER_CHAT,
                ConversationTurnRouter.RouteTarget.ELIZA_STUDIO_CHAT,
                ConversationTurnRouter.RouteTarget.ON_DEVICE_STEM), localTextDecision.fallbackChain);

        // 7. HYBRID_LOCAL_FIRST text without local LLM falls back to cloud -> workstation -> stem; offline ends at stem
        ConversationTurnRouter.RouteInput hybridNoLocalText = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(false)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setOnDeviceLlmInstalled(false)
                .setAllowCloud(true)
                .setHasActiveCloudKey(true)
                .setRomeReachable(false)
                .setWorkstationReachable(true)
                .build();
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.CLOUD_AI,
                ConversationTurnRouter.RouteTarget.ELIZA_STUDIO_CHAT,
                ConversationTurnRouter.RouteTarget.ON_DEVICE_STEM),
                ConversationTurnRouter.buildOrderedFallbackChain(hybridNoLocalText));

        ConversationTurnRouter.RouteInput offlineText = new ConversationTurnRouter.RouteInput.Builder()
                .setHasVisualInput(false)
                .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                .setOnDeviceLlmInstalled(true)
                .setAllowCloud(false)
                .setHasActiveCloudKey(true)
                .setRomeReachable(false)
                .setWorkstationReachable(false)
                .build();
        assertEquals(Arrays.asList(
                ConversationTurnRouter.RouteTarget.ON_DEVICE_LLM,
                ConversationTurnRouter.RouteTarget.ON_DEVICE_STEM),
                ConversationTurnRouter.buildOrderedFallbackChain(offlineText));
    }

    @Test
    public void liveHudBridgeStateBadgeSupportsHybridLocalGeminiWsAndOfflineBadges() throws Exception {
        LiveHudOverlayView.BridgeState bridge = new LiveHudOverlayView.BridgeState();
        HardwareCapabilityProfile offlineProfile = HardwareCapabilityProfile.fromSnapshot(
                new HardwareCapabilityProfile.Snapshot.Builder()
                        .setAiCoreAvailable(false)
                        .setAiCoreReady(false)
                        .setAiCoreStatus(DeviceAiController.AiCoreStatus.STUB_PREBUILT)
                        .setLocalBrainTier(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM)
                        .build());
        HardwareCapabilityProfile hybridAiCoreProfile = HardwareCapabilityProfile.fromSnapshot(
                new HardwareCapabilityProfile.Snapshot.Builder()
                        .setAiCoreAvailable(true)
                        .setAiCoreReady(true)
                        .setAiCoreStatus(DeviceAiController.AiCoreStatus.READY)
                        .setLocalBrainTier(DeviceAiController.LocalBrainTier.AICORE_GEMINI_NANO)
                        .build());
        HardwareCapabilityProfile hybridMediaPipeProfile = HardwareCapabilityProfile.fromSnapshot(
                new HardwareCapabilityProfile.Snapshot.Builder()
                        .setAiCoreAvailable(false)
                        .setAiCoreReady(false)
                        .setAiCoreStatus(DeviceAiController.AiCoreStatus.STUB_PREBUILT)
                        .setLocalBrainTier(DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_VLM)
                        .build());

        // Offline / ML Kit-only baseline in both 2-arg and 4-arg forms
        assertEquals("LIVE · OFFLINE", bridge.badge(null, false));
        assertEquals("LIVE · OFFLINE", bridge.badge(null, false, null, offlineProfile));

        // 2-arg spatial field and workstation/local badges preserved
        assertEquals("LIVE · FIELD", bridge.badge(null, true));
        assertEquals("LIVE · HYBRID LOCAL", bridge.badge(null, false, null, hybridAiCoreProfile));
        assertEquals("LIVE · HYBRID LOCAL", bridge.badge(null, false, null, hybridMediaPipeProfile));

        // Active Gemini Live WebSocket takes top precedence in both 2-arg and 4-arg badges
        byte[] setupStream = buildUnmaskedServerFrame(true, GeminiLiveClient.OPCODE_TEXT,
                "{\"setupComplete\":{}}".getBytes(StandardCharsets.UTF_8));
        GeminiLiveClient geminiClient = new GeminiLiveClient();
        List<String> wsBadges = new ArrayList<>();
        geminiClient.pumpFramesForTest(new ByteArrayInputStream(setupStream), new ByteArrayOutputStream(),
                new GeminiLiveClient.Listener() {
                    @Override public void onSetupComplete() {
                        bridge.geminiLiveActive = true;
                        wsBadges.add(bridge.badge(geminiClient, false));
                        wsBadges.add(bridge.badge(geminiClient, false, null, hybridAiCoreProfile));
                    }
                    @Override public void onTextDelta(String delta) {}
                    @Override public void onTurnComplete() {}
                    @Override public void onInterrupted() {}
                    @Override public void onClosed(String reason) {}
                });
        assertEquals(Arrays.asList("LIVE · GEMINI WS", "LIVE · GEMINI WS"), wsBadges);
        bridge.geminiLiveActive = false;

        // Workstation and llama-server flags take expected precedence over hybrid local
        bridge.llamaServerReachable = true;
        assertEquals("LIVE · LOCAL :8080", bridge.badge(null, false));
        assertEquals("LIVE · LOCAL :8080", bridge.badge(null, false, null, hybridAiCoreProfile));

        bridge.workstationReachable = true;
        assertEquals("LIVE · VISION", bridge.badge(null, false));
        assertEquals("LIVE · VISION", bridge.badge(null, false, null, hybridAiCoreProfile));

        bridge.kokoroReachable = true;
        assertEquals("LIVE · KOKORO :8766", bridge.badge(null, false));
        assertEquals("LIVE · KOKORO :8766", bridge.badge(null, false, null, hybridAiCoreProfile));
    }
}
