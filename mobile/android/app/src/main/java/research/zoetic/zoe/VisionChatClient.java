package research.zoetic.zoe;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Clean-Room Multimodal Vision-Chat Client for {@code POST /api/vision-chat}.
 *
 * Targets the workstation USB-linked primary bridge ({@code :8765/api/vision-chat}) with
 * automatic fallback to the voice talk-bridge mirror ({@code :8767/api/vision-chat}).
 * Supports both single-shot JSON and SSE ({@code start}, {@code delta}, {@code sentence},
 * {@code done}) streaming, canonical 10-persona Kokoro-82M voice mapping, constitutional
 * non-clinical invariants, and an injectable HTTP {@link Transport} for JVM unit tests.
 */
public final class VisionChatClient {
    public static final String DEFAULT_PRIMARY_ENDPOINT = ElizaGemClient.DEFAULT_ENDPOINT;
    public static final String DEFAULT_MIRROR_ENDPOINT = ElizaGemClient.DEFAULT_TALK_BRIDGE_ENDPOINT;
    public static final String VISION_CHAT_PATH = "/api/vision-chat";
    public static final String DEFAULT_MODEL = "gemini-4-hydrogen";
    public static final int MAX_IMAGE_BYTES = 2_621_440; // 2.5 MiB per server contract
    public static final int MAX_RESPONSE_BYTES = 1_048_576;
    public static final int DEFAULT_CONNECT_TIMEOUT_MS = 2_500;
    public static final int DEFAULT_READ_TIMEOUT_MS = 45_000;

    private static final Set<String> SUPPORTED_MIMES = Collections.unmodifiableSet(
            new LinkedHashSet<>(Arrays.asList("image/jpeg", "image/png", "image/webp", "image/bmp")));

    private static final Map<String, String> CANONICAL_KOKORO_VOICES;
    static {
        Map<String, String> map = new LinkedHashMap<>();
        map.put("zoe", "zoe");
        map.put("gemma", "stock:af_bella");
        map.put("tosi", "stock:bf_emma");
        map.put("mono", "stock:af_nicole");
        map.put("tetra", "stock:af_nova");
        map.put("eliza", "zoe-native");
        map.put("sage", "stock:bf_isabella");
        map.put("flora", "stock:af_sky");
        map.put("lumen", "stock:bf_lily");
        map.put("clara", "stock:af_sarah");
        CANONICAL_KOKORO_VOICES = Collections.unmodifiableMap(map);
    }

    /**
     * Injectable HTTP transport abstraction enabling deterministic JVM unit testing
     * without live loopback sockets.
     */
    public interface Transport {
        TransportResponse execute(
                String url,
                String jsonBody,
                String acceptHeader,
                int connectTimeoutMs,
                int readTimeoutMs) throws IOException;
    }

    public static final class TransportResponse implements AutoCloseable {
        public final int statusCode;
        public final String body;
        public final InputStream stream;
        private final AutoCloseable closer;

        public TransportResponse(int statusCode, String body) {
            this(statusCode, body, null, null);
        }

        public TransportResponse(int statusCode, String body, InputStream stream, AutoCloseable closer) {
            this.statusCode = statusCode;
            this.body = body == null ? "" : body;
            this.stream = stream;
            this.closer = closer;
        }

        @Override
        public void close() {
            if (stream != null) {
                try {
                    stream.close();
                } catch (IOException ignored) {
                }
            }
            if (closer != null) {
                try {
                    closer.close();
                } catch (Exception ignored) {
                }
            }
        }
    }

    public interface StreamListener {
        default void onStart(String sisterKey, String provider, String model) {
        }

        default void onDelta(String deltaText, String accumulatedText) {
        }

        default void onSentence(String sentence, int index, String kokoroVoice) {
        }

        default void onDone(VisionChatResult result) {
        }

        default void onError(String message) {
        }
    }

    public static final class VisionChatRequest {
        public final String prompt;
        public final byte[] imageBytes;
        public final String mimeType;
        public final String sisterKey;
        public final boolean stream;
        public final String model;
        public final String sceneContext;
        public final List<ChatHistoryStore.ChatMessage> history;
        public final boolean speak;
        public final int maxSentences;
        public final boolean allowCloud;
        public final int readTimeoutMs;

        private VisionChatRequest(Builder b) {
            this.prompt = b.prompt == null ? "" : b.prompt.trim();
            this.imageBytes = b.imageBytes;
            this.mimeType = normalizeMimeType(b.mimeType);
            this.sisterKey = SisterRegistry.resolveOrDefault(b.sisterKey).key;
            this.stream = b.stream;
            this.model = (b.model == null || b.model.trim().isEmpty()) ? DEFAULT_MODEL : b.model.trim();
            this.sceneContext = b.sceneContext == null ? "" : b.sceneContext.trim();
            this.history = b.history == null ? Collections.emptyList() : Collections.unmodifiableList(new ArrayList<>(b.history));
            this.speak = b.speak;
            this.maxSentences = Math.max(1, Math.min(8, b.maxSentences));
            this.allowCloud = b.allowCloud;
            this.readTimeoutMs = b.readTimeoutMs > 0 ? Math.max(500, b.readTimeoutMs) : DEFAULT_READ_TIMEOUT_MS;
        }

        public static final class Builder {
            private String prompt = "";
            private byte[] imageBytes;
            private String mimeType = "image/jpeg";
            private String sisterKey = "zoe";
            private boolean stream = false;
            private String model = DEFAULT_MODEL;
            private String sceneContext = "";
            private List<ChatHistoryStore.ChatMessage> history;
            private boolean speak = false;
            private int maxSentences = 3;
            private boolean allowCloud = true;
            private int readTimeoutMs = DEFAULT_READ_TIMEOUT_MS;

            public Builder setPrompt(String prompt) {
                this.prompt = prompt;
                return this;
            }

            public Builder setImageBytes(byte[] imageBytes) {
                this.imageBytes = imageBytes;
                return this;
            }

            public Builder setMimeType(String mimeType) {
                this.mimeType = mimeType;
                return this;
            }

            public Builder setSisterKey(String sisterKey) {
                this.sisterKey = sisterKey;
                return this;
            }

            public Builder setStream(boolean stream) {
                this.stream = stream;
                return this;
            }

            public Builder setModel(String model) {
                this.model = model;
                return this;
            }

            public Builder setSceneContext(String sceneContext) {
                this.sceneContext = sceneContext;
                return this;
            }

            public Builder setHistory(List<ChatHistoryStore.ChatMessage> history) {
                this.history = history;
                return this;
            }

            public Builder setSpeak(boolean speak) {
                this.speak = speak;
                return this;
            }

            public Builder setMaxSentences(int maxSentences) {
                this.maxSentences = maxSentences;
                return this;
            }

            public Builder setAllowCloud(boolean allowCloud) {
                this.allowCloud = allowCloud;
                return this;
            }

            public Builder setReadTimeoutMs(int readTimeoutMs) {
                this.readTimeoutMs = readTimeoutMs;
                return this;
            }

            public VisionChatRequest build() {
                return new VisionChatRequest(this);
            }
        }
    }

    public static final class VisionChatResult {
        public final boolean ok;
        public final String reply;
        public final String sisterKey;
        public final String sisterName;
        public final String gearUsed;
        public final String provider;
        public final String model;
        public final boolean offlineFallback;
        public final double costUsd;
        public final int latencyMs;
        public final List<String> sentences;
        public final String kokoroVoice;
        public final String audioUrl;
        public final String audioB64;
        public final boolean advisoryOnly;
        public final boolean clinicalActionAuthorized;
        public final boolean sentienceClaimed;
        public final boolean zoeCloneClaimed;

        public VisionChatResult(
                boolean ok,
                String reply,
                String sisterKey,
                String sisterName,
                String gearUsed,
                String provider,
                String model,
                boolean offlineFallback,
                double costUsd,
                int latencyMs,
                List<String> sentences,
                String kokoroVoice,
                String audioUrl,
                String audioB64) {
            SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
            this.ok = ok;
            this.reply = sanitizeText(reply);
            this.sisterKey = spec.key;
            this.sisterName = (sisterName == null || sisterName.trim().isEmpty()) ? spec.name : sisterName.trim();
            this.gearUsed = (gearUsed == null || gearUsed.trim().isEmpty())
                    ? (offlineFallback ? "gear1_offline_vision" : "gear3_vision")
                    : gearUsed.trim();
            this.provider = (provider == null || provider.trim().isEmpty())
                    ? (offlineFallback ? "eliza_offline_vision" : "antigravity_vision")
                    : provider.trim();
            this.model = (model == null || model.trim().isEmpty()) ? DEFAULT_MODEL : model.trim();
            this.offlineFallback = offlineFallback;
            this.costUsd = Math.max(0.0, costUsd);
            this.latencyMs = Math.max(0, latencyMs);
            List<String> cleanedSentences = new ArrayList<>();
            if (sentences != null) {
                for (String s : sentences) {
                    String cs = sanitizeText(s);
                    if (!cs.isEmpty()) {
                        cleanedSentences.add(cs);
                    }
                }
            }
            if (cleanedSentences.isEmpty() && !this.reply.isEmpty()) {
                cleanedSentences.addAll(LiveTtsPipeline.splitSentences(this.reply));
            }
            this.sentences = Collections.unmodifiableList(cleanedSentences);
            this.kokoroVoice = (kokoroVoice == null || kokoroVoice.trim().isEmpty())
                    ? kokoroVoiceForSister(spec.key)
                    : kokoroVoice.trim();
            this.audioUrl = audioUrl == null ? "" : audioUrl;
            this.audioB64 = audioB64 == null ? "" : audioB64;
            // Constitutional invariants (docs/CONSTITUTION.md): strictly enforced on-device.
            this.advisoryOnly = true;
            this.clinicalActionAuthorized = false;
            this.sentienceClaimed = false;
            this.zoeCloneClaimed = false;
        }
    }

    private final Transport transport;
    private final String primaryEndpoint;
    private final String mirrorEndpoint;

    public VisionChatClient() {
        this(new DefaultHttpTransport(), DEFAULT_PRIMARY_ENDPOINT, DEFAULT_MIRROR_ENDPOINT);
    }

    public VisionChatClient(Transport transport) {
        this(transport, DEFAULT_PRIMARY_ENDPOINT, DEFAULT_MIRROR_ENDPOINT);
    }

    public VisionChatClient(Transport transport, String primaryEndpoint, String mirrorEndpoint) {
        this.transport = transport == null ? new DefaultHttpTransport() : transport;
        this.primaryEndpoint = validateOptionalEndpoint(primaryEndpoint, DEFAULT_PRIMARY_ENDPOINT);
        this.mirrorEndpoint = validateOptionalEndpoint(mirrorEndpoint, DEFAULT_MIRROR_ENDPOINT);
    }

    public String getPrimaryEndpoint() {
        return primaryEndpoint;
    }

    public String getMirrorEndpoint() {
        return mirrorEndpoint;
    }

    /**
     * Returns the canonical Kokoro-82M voice identifier matching {@link SisterRegistry}
     * for all 9 Sisters + Clara.
     */
    public static String kokoroVoiceForSister(String sisterKey) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        String mapped = CANONICAL_KOKORO_VOICES.get(spec.key);
        return mapped != null ? mapped : spec.voice.kokoroVoice;
    }

    public static String normalizeMimeType(String rawMime) {
        if (rawMime == null) {
            return "image/jpeg";
        }
        String norm = rawMime.trim().toLowerCase(Locale.US);
        return SUPPORTED_MIMES.contains(norm) ? norm : "image/jpeg";
    }

    public static String buildRequestJson(VisionChatRequest req) {
        if (req == null) {
            throw new IllegalArgumentException("VisionChatRequest is required");
        }
        if (req.prompt.isEmpty()) {
            throw new IllegalArgumentException("Prompt is required");
        }
        if ((req.imageBytes == null || req.imageBytes.length == 0) && req.sceneContext.isEmpty()) {
            throw new IllegalArgumentException("Either imageBytes or sceneContext is required");
        }
        if (req.imageBytes != null && req.imageBytes.length > MAX_IMAGE_BYTES) {
            throw new IllegalArgumentException("Image exceeds 2.5 MiB vision-chat cap");
        }

        Map<String, Object> root = new LinkedHashMap<>();
        root.put("prompt", req.prompt);
        if (req.imageBytes != null && req.imageBytes.length > 0) {
            root.put("image_b64", Base64.getEncoder().encodeToString(req.imageBytes));
            root.put("mime_type", req.mimeType);
        }
        root.put("sister", req.sisterKey);
        root.put("mode", req.stream ? "sse" : "json");
        root.put("stream", req.stream);
        root.put("model", req.model);
        if (!req.sceneContext.isEmpty()) {
            root.put("scene_context", req.sceneContext);
        }
        if (!req.history.isEmpty()) {
            List<Object> hist = new ArrayList<>();
            int start = Math.max(0, req.history.size() - 6);
            for (int i = start; i < req.history.size(); i++) {
                ChatHistoryStore.ChatMessage msg = req.history.get(i);
                if (msg == null || msg.text == null || msg.text.trim().isEmpty()) {
                    continue;
                }
                Map<String, Object> turn = new LinkedHashMap<>();
                turn.put("role", "user".equals(msg.role) ? "user" : "assistant");
                turn.put("text", sanitizeText(msg.text));
                hist.add(turn);
            }
            if (!hist.isEmpty()) {
                root.put("history", hist);
            }
        }
        root.put("speak", req.speak);
        root.put("max_sentences", req.maxSentences);
        root.put("allow_cloud", req.allowCloud);
        return MiniJson.stringify(root);
    }

    /**
     * Convenience JSON vision-chat call using {@link #primaryEndpoint} with automatic fallback
     * to {@link #mirrorEndpoint} if primary is unreachable.
     */
    public VisionChatResult chatVision(
            String prompt,
            byte[] jpegBytes,
            String sisterKey,
            String sceneContext) throws IOException {
        VisionChatRequest req = new VisionChatRequest.Builder()
                .setPrompt(prompt)
                .setImageBytes(jpegBytes)
                .setSisterKey(sisterKey)
                .setSceneContext(sceneContext)
                .setStream(false)
                .build();
        return chatVision(req);
    }

    public VisionChatResult chatVision(VisionChatRequest request) throws IOException {
        VisionChatRequest nonStreamReq = request.stream
                ? copyWithStream(request, false)
                : request;
        String payload = buildRequestJson(nonStreamReq);
        IOException primaryFailure = null;
        for (String endpoint : candidateEndpoints()) {
            try (TransportResponse resp = transport.execute(
                    endpoint + VISION_CHAT_PATH,
                    payload,
                    "application/json",
                    DEFAULT_CONNECT_TIMEOUT_MS,
                    DEFAULT_READ_TIMEOUT_MS)) {
                if (resp.statusCode == 200) {
                    return parseJsonResponse(resp.body, nonStreamReq.sisterKey);
                }
                String errMsg = extractErrorMessage(resp.body, "HTTP " + resp.statusCode);
                if (resp.statusCode >= 400 && resp.statusCode < 500 && resp.statusCode != 404) {
                    throw new IOException(errMsg);
                }
                primaryFailure = new IOException(errMsg);
            } catch (IOException err) {
                primaryFailure = err;
            }
        }
        throw primaryFailure != null ? primaryFailure : new IOException("Vision chat endpoint unreachable");
    }

    /**
     * Streaming SSE {@code POST /api/vision-chat} call emitting {@code start}, {@code delta},
     * {@code sentence}, and {@code done} callbacks in order. Falls back to {@link #mirrorEndpoint}
     * if the primary endpoint fails before emitting stream events.
     */
    public VisionChatResult chatVisionStreaming(VisionChatRequest request, StreamListener listener) throws IOException {
        VisionChatRequest streamReq = request.stream
                ? request
                : copyWithStream(request, true);
        int readTimeoutMs = Math.max(500, streamReq.readTimeoutMs);
        String payload = buildRequestJson(streamReq);
        IOException lastErr = null;
        for (String endpoint : candidateEndpoints()) {
            StreamTrackingListener tracker = null;
            try (TransportResponse resp = transport.execute(
                    endpoint + VISION_CHAT_PATH,
                    payload,
                    "text/event-stream",
                    DEFAULT_CONNECT_TIMEOUT_MS,
                    readTimeoutMs)) {
                if (resp.statusCode != 200) {
                    String errMsg = extractErrorMessage(resp.body, "HTTP " + resp.statusCode);
                    if (resp.statusCode >= 400 && resp.statusCode < 500 && resp.statusCode != 404) {
                        if (listener != null) {
                            listener.onError(errMsg);
                        }
                        throw new IOException(errMsg);
                    }
                    lastErr = new IOException(errMsg);
                    continue;
                }
                if (resp.stream != null) {
                    tracker = new StreamTrackingListener(listener);
                    VisionChatResult res = parseSseStream(resp.stream, streamReq.sisterKey, tracker);
                    if (!tracker.anyTextEmitted || res.reply.trim().isEmpty()) {
                        throw new IOException("Workstation vision stream stalled before first token");
                    }
                    return res;
                }
                // Server returned buffered JSON instead of an SSE stream
                VisionChatResult fallbackJson = parseJsonResponse(resp.body, streamReq.sisterKey);
                if (listener != null) {
                    listener.onStart(fallbackJson.sisterKey, fallbackJson.provider, fallbackJson.model);
                    int idx = 0;
                    for (String s : fallbackJson.sentences) {
                        listener.onSentence(s, idx++, fallbackJson.kokoroVoice);
                    }
                    listener.onDone(fallbackJson);
                }
                return fallbackJson;
            } catch (IOException err) {
                lastErr = err;
                boolean isStall = err.getMessage() != null
                        && err.getMessage().contains("stalled before first token");
                if ((tracker != null && tracker.startReceived && !tracker.anyTextEmitted) || isStall) {
                    IOException stallErr = isStall
                            ? err
                            : new IOException("Workstation vision stream stalled before first token", err);
                    if (listener != null) {
                        listener.onError(stallErr.getMessage());
                    }
                    throw stallErr;
                }
                if (tracker != null && tracker.anyTextEmitted) {
                    if (listener != null) {
                        listener.onError(err.getMessage() == null ? "Vision stream interrupted" : err.getMessage());
                    }
                    throw err;
                }
            }
        }
        IOException finalErr = lastErr != null ? lastErr : new IOException("Vision stream endpoint unreachable");
        if (listener != null) {
            listener.onError(finalErr.getMessage());
        }
        throw finalErr;
    }

    public static VisionChatResult parseJsonResponse(String json, String fallbackSister) {
        Map<String, Object> root = MiniJson.parseObject(json);
        String sisterKey = MiniJson.asString(root, "sister", fallbackSister);
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        String reply = MiniJson.asString(root, "reply", "");
        boolean offlineFallback = MiniJson.asBoolean(root, "offline_fallback", false);
        List<String> sentences = new ArrayList<>();
        List<Object> rawSentences = MiniJson.asArray(root.get("sentences"));
        if (rawSentences != null) {
            for (Object item : rawSentences) {
                if (item != null) {
                    String s = String.valueOf(item).trim();
                    if (!s.isEmpty()) {
                        sentences.add(s);
                    }
                }
            }
        }
        return new VisionChatResult(
                MiniJson.asBoolean(root, "ok", true),
                reply,
                spec.key,
                MiniJson.asString(root, "sister_name", spec.name),
                MiniJson.asString(root, "gear_used", offlineFallback ? "gear1_offline_vision" : "gear3_vision"),
                MiniJson.asString(root, "provider", offlineFallback ? "eliza_offline_vision" : "antigravity_vision"),
                MiniJson.asString(root, "model", DEFAULT_MODEL),
                offlineFallback,
                MiniJson.asDouble(root, "cost_usd", 0.0),
                MiniJson.asInt(root, "latency_ms", 0),
                sentences,
                MiniJson.asString(root, "kokoro_voice", kokoroVoiceForSister(spec.key)),
                MiniJson.asString(root, "audio_url", ""),
                MiniJson.asString(root, "audio_b64", ""));
    }

    public static VisionChatResult parseSseStream(
            InputStream stream,
            String fallbackSister,
            StreamListener listener) throws IOException {
        if (stream == null) {
            throw new IOException("Empty vision-chat SSE stream");
        }
        SisterRegistry.SisterSpec fallbackSpec = SisterRegistry.resolveOrDefault(fallbackSister);
        String activeSister = fallbackSpec.key;
        String activeProvider = "antigravity_vision";
        String activeModel = DEFAULT_MODEL;
        String activeVoice = kokoroVoiceForSister(activeSister);

        StringBuilder accumulated = new StringBuilder();
        List<String> collectedSentences = new ArrayList<>();
        VisionChatResult doneResult = null;

        String currentEvent = "message";
        StringBuilder dataBuf = new StringBuilder();

        try (BufferedReader reader = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isEmpty()) {
                    if (dataBuf.length() > 0) {
                        SseStateUpdate upd = dispatchSseEvent(
                                currentEvent,
                                dataBuf.toString(),
                                activeSister,
                                activeProvider,
                                activeModel,
                                activeVoice,
                                accumulated,
                                collectedSentences,
                                listener);
                        activeSister = upd.sisterKey;
                        activeProvider = upd.provider;
                        activeModel = upd.model;
                        activeVoice = upd.kokoroVoice;
                        if (upd.doneResult != null) {
                            doneResult = upd.doneResult;
                        }
                        dataBuf.setLength(0);
                    }
                    currentEvent = "message";
                    continue;
                }
                if (line.startsWith(":")) {
                    continue;
                }
                if (line.startsWith("event:")) {
                    currentEvent = line.substring(6).trim().toLowerCase(Locale.US);
                } else if (line.startsWith("data:")) {
                    if (dataBuf.length() > 0) {
                        dataBuf.append('\n');
                    }
                    dataBuf.append(line.substring(5).trim());
                }
            }
            if (dataBuf.length() > 0) {
                SseStateUpdate upd = dispatchSseEvent(
                        currentEvent,
                        dataBuf.toString(),
                        activeSister,
                        activeProvider,
                        activeModel,
                        activeVoice,
                        accumulated,
                        collectedSentences,
                        listener);
                activeSister = upd.sisterKey;
                activeProvider = upd.provider;
                activeModel = upd.model;
                activeVoice = upd.kokoroVoice;
                if (upd.doneResult != null) {
                    doneResult = upd.doneResult;
                }
            }
        }

        if (doneResult != null) {
            return doneResult;
        }
        String finalReply = sanitizeText(accumulated.toString());
        if (finalReply.isEmpty() && !collectedSentences.isEmpty()) {
            finalReply = String.join(" ", collectedSentences);
        }
        VisionChatResult synth = new VisionChatResult(
                !finalReply.isEmpty(),
                finalReply,
                activeSister,
                SisterRegistry.resolveOrDefault(activeSister).name,
                "gear3_vision",
                activeProvider,
                activeModel,
                false,
                0.0,
                0,
                collectedSentences,
                activeVoice,
                "",
                "");
        if (listener != null) {
            listener.onDone(synth);
        }
        return synth;
    }

    private static SseStateUpdate dispatchSseEvent(
            String eventName,
            String dataJson,
            String activeSister,
            String activeProvider,
            String activeModel,
            String activeVoice,
            StringBuilder accumulated,
            List<String> collectedSentences,
            StreamListener listener) {
        SseStateUpdate upd = new SseStateUpdate(activeSister, activeProvider, activeModel, activeVoice, null);
        if (dataJson == null || dataJson.trim().isEmpty() || "[DONE]".equals(dataJson.trim())) {
            return upd;
        }
        Map<String, Object> root;
        try {
            root = MiniJson.parseObject(dataJson);
        } catch (IllegalArgumentException ignored) {
            return upd;
        }
        if ("start".equals(eventName)) {
            upd.sisterKey = SisterRegistry.resolveOrDefault(MiniJson.asString(root, "sister", activeSister)).key;
            upd.provider = MiniJson.asString(root, "provider", activeProvider);
            upd.model = MiniJson.asString(root, "model", activeModel);
            upd.kokoroVoice = kokoroVoiceForSister(upd.sisterKey);
            if (listener != null) {
                listener.onStart(upd.sisterKey, upd.provider, upd.model);
            }
        } else if ("delta".equals(eventName)) {
            String delta = sanitizeTextRaw(MiniJson.asString(root, "text", ""));
            if (!delta.isEmpty()) {
                accumulated.append(delta);
                if (listener != null) {
                    listener.onDelta(delta, sanitizeText(accumulated.toString()));
                }
            }
        } else if ("sentence".equals(eventName)) {
            String sentence = sanitizeText(MiniJson.asString(root, "sentence", ""));
            int idx = MiniJson.asInt(root, "index", collectedSentences.size());
            String voice = MiniJson.asString(root, "kokoro_voice", upd.kokoroVoice);
            upd.kokoroVoice = voice;
            if (!sentence.isEmpty()) {
                collectedSentences.add(sentence);
                if (listener != null) {
                    listener.onSentence(sentence, idx, voice);
                }
            }
        } else if ("done".equals(eventName)) {
            VisionChatResult res = parseJsonResponse(dataJson, activeSister);
            upd.doneResult = res;
            if (listener != null) {
                listener.onDone(res);
            }
        }
        return upd;
    }

    private List<String> candidateEndpoints() {
        List<String> out = new ArrayList<>(2);
        out.add(primaryEndpoint);
        if (!mirrorEndpoint.equals(primaryEndpoint)) {
            out.add(mirrorEndpoint);
        }
        return out;
    }

    private static VisionChatRequest copyWithStream(VisionChatRequest src, boolean stream) {
        return new VisionChatRequest.Builder()
                .setPrompt(src.prompt)
                .setImageBytes(src.imageBytes)
                .setMimeType(src.mimeType)
                .setSisterKey(src.sisterKey)
                .setStream(stream)
                .setModel(src.model)
                .setSceneContext(src.sceneContext)
                .setHistory(src.history)
                .setSpeak(src.speak)
                .setMaxSentences(src.maxSentences)
                .setAllowCloud(src.allowCloud)
                .setReadTimeoutMs(src.readTimeoutMs)
                .build();
    }

    private static String validateOptionalEndpoint(String raw, String fallback) {
        String candidate = (raw == null || raw.trim().isEmpty()) ? fallback : raw.trim();
        return ElizaGemClient.validateEndpoint(candidate);
    }

    private static String extractErrorMessage(String body, String fallback) {
        if (body == null || body.trim().isEmpty()) {
            return fallback;
        }
        try {
            Map<String, Object> root = MiniJson.parseObject(body);
            String err = MiniJson.asString(root, "error", "");
            if (!err.isEmpty()) {
                return sanitizeText(err);
            }
        } catch (IllegalArgumentException ignored) {
        }
        return fallback;
    }

    static String sanitizeText(String raw) {
        String clean = sanitizeTextRaw(raw).trim();
        return clean.isEmpty() ? "" : OnDeviceLlmEngine.enforceZoeSovereignty(clean);
    }

    private static String sanitizeTextRaw(String raw) {
        if (raw == null) {
            return "";
        }
        return raw.replace(" \u2014 ", ", ").replace("\u2014", ", ").replace("\u2013", "-");
    }

    private static final class SseStateUpdate {
        String sisterKey;
        String provider;
        String model;
        String kokoroVoice;
        VisionChatResult doneResult;

        SseStateUpdate(String sisterKey, String provider, String model, String kokoroVoice, VisionChatResult doneResult) {
            this.sisterKey = sisterKey;
            this.provider = provider;
            this.model = model;
            this.kokoroVoice = kokoroVoice;
            this.doneResult = doneResult;
        }
    }

    private static final class StreamTrackingListener implements StreamListener {
        private final StreamListener delegate;
        boolean startReceived;
        boolean anyTextEmitted;

        StreamTrackingListener(StreamListener delegate) {
            this.delegate = delegate;
        }

        @Override
        public void onStart(String sisterKey, String provider, String model) {
            startReceived = true;
            if (delegate != null) {
                delegate.onStart(sisterKey, provider, model);
            }
        }

        @Override
        public void onDelta(String deltaText, String accumulatedText) {
            if ((deltaText != null && !deltaText.isEmpty())
                    || (accumulatedText != null && !accumulatedText.trim().isEmpty())) {
                anyTextEmitted = true;
            }
            if (delegate != null) {
                delegate.onDelta(deltaText, accumulatedText);
            }
        }

        @Override
        public void onSentence(String sentence, int index, String kokoroVoice) {
            if (sentence != null && !sentence.trim().isEmpty()) {
                anyTextEmitted = true;
            }
            if (delegate != null) {
                delegate.onSentence(sentence, index, kokoroVoice);
            }
        }

        @Override
        public void onDone(VisionChatResult result) {
            if (result != null && (!result.reply.trim().isEmpty() || !result.sentences.isEmpty())) {
                anyTextEmitted = true;
            }
            if (delegate != null) {
                delegate.onDone(result);
            }
        }

        @Override
        public void onError(String message) {
            if (delegate != null) {
                delegate.onError(message);
            }
        }
    }

    private static final class DefaultHttpTransport implements Transport {
        @Override
        public TransportResponse execute(
                String url,
                String jsonBody,
                String acceptHeader,
                int connectTimeoutMs,
                int readTimeoutMs) throws IOException {
            ElizaGemClient.validateEndpoint(url);
            HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(connectTimeoutMs);
            conn.setReadTimeout(readTimeoutMs);
            conn.setUseCaches(false);
            conn.setInstanceFollowRedirects(false);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("Accept", acceptHeader);
            byte[] payload = jsonBody.getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(payload.length);
            conn.getOutputStream().write(payload);
            conn.getOutputStream().flush();

            int code = conn.getResponseCode();
            if (code == 200 && "text/event-stream".equalsIgnoreCase(acceptHeader)) {
                String ctype = conn.getContentType();
                if (ctype != null && ctype.toLowerCase(Locale.US).contains("text/event-stream")) {
                    return new TransportResponse(code, "", conn.getInputStream(), conn::disconnect);
                }
            }
            InputStream stream = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
            String body = readBoundedString(stream);
            conn.disconnect();
            return new TransportResponse(code, body);
        }

        private static String readBoundedString(InputStream stream) throws IOException {
            if (stream == null) {
                return "";
            }
            try (InputStream in = stream; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buf = new byte[4096];
                int total = 0;
                int n;
                while ((n = in.read(buf)) >= 0) {
                    total += n;
                    if (total > MAX_RESPONSE_BYTES) {
                        throw new IOException("Vision response exceeded 1 MiB limit");
                    }
                    out.write(buf, 0, n);
                }
                return out.toString(StandardCharsets.UTF_8.name());
            }
        }
    }
}
