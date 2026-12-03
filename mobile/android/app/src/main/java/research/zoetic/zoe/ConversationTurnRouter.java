package research.zoetic.zoe;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/**
 * Deterministic Conversation & Live-Vision Turn Router for Zoe (v1.0.0).
 *
 * Enforces strict separation between multimodal image/camera turns and text-only turns:
 *   1. Visual turns (camera active + snapshot, observation crop, or attached photo/video frame)
 *      route strictly through:
 *      {@code GEMINI_LIVE} -> {@code CLOUD_VISION} -> {@code WORKSTATION_VISION_CHAT}
 *      ({@code POST /api/vision-chat} on {@code :8765} / {@code :8767}) ->
 *      {@code ON_DEVICE_OFFLINE_VISION} ($0.00 ML Kit + rolling 45s memory + local stem).
 *      Visual turns NEVER divert to text-only Rome {@code :8774} and NEVER send
 *      invalid {@code gear="gear3"} to {@code /api/chat}.
 *   2. Text-only turns route cleanly across configured cloud keys, Rome {@code :8774},
 *      Eliza-GEM Studio {@code :8765/api/chat} (always normalized via
 *      {@link ElizaGemClient#normalizeChatGear(String)}), on-device MediaPipe LLM, or
 *      the 0-token {@link ZoeBrainEngine} offline stem.
 *
 * Pure-Java design (zero {@code R.*}, zero {@code Activity}/{@code View} references).
 */
public final class ConversationTurnRouter {

    public static final int LIVE_STREAM_READ_TIMEOUT_MS = 2_500;

    public enum PreferredMode {
        AUTO,
        STEM_ONLY,
        LOCAL_LLM_ONLY,
        WORKSTATION_STUDIO,
        CLOUD_AI,
        HYBRID_LOCAL_FIRST
    }

    public enum RouteTarget {
        GEMINI_LIVE,
        CLOUD_VISION,
        WORKSTATION_VISION_CHAT,
        ON_DEVICE_OFFLINE_VISION,
        CLOUD_AI,
        ROME_SISTER_CHAT,
        ELIZA_STUDIO_CHAT,
        ON_DEVICE_LLM,
        ON_DEVICE_STEM
    }

    public static final class RouteInput {
        public final boolean hasVisualInput;
        public final boolean geminiLiveReady;
        public final boolean hasGeminiApiKey;
        public final boolean hasActiveCloudKey;
        public final boolean workstationReachable;
        public final boolean talkBridgeReachable;
        public final boolean romeReachable;
        public final boolean preferRomeForText;
        public final boolean onDeviceLlmInstalled;
        public final boolean onDeviceVisionLlmInstalled;
        public final boolean aiCoreReady;
        public final boolean preferLocalFirst;
        public final boolean allowCloud;
        public final PreferredMode preferredMode;

        private RouteInput(Builder b) {
            this.hasVisualInput = b.hasVisualInput;
            this.geminiLiveReady = b.geminiLiveReady;
            this.hasGeminiApiKey = b.hasGeminiApiKey;
            this.hasActiveCloudKey = b.hasActiveCloudKey;
            this.workstationReachable = b.workstationReachable;
            this.talkBridgeReachable = b.talkBridgeReachable;
            this.romeReachable = b.romeReachable;
            this.preferRomeForText = b.preferRomeForText;
            this.onDeviceLlmInstalled = b.onDeviceLlmInstalled;
            this.onDeviceVisionLlmInstalled = b.onDeviceVisionLlmInstalled;
            this.aiCoreReady = b.aiCoreReady;
            this.preferLocalFirst = b.preferLocalFirst;
            this.allowCloud = b.allowCloud;
            this.preferredMode = b.preferredMode == null ? PreferredMode.AUTO : b.preferredMode;
        }

        public static final class Builder {
            private boolean hasVisualInput;
            private boolean geminiLiveReady;
            private boolean hasGeminiApiKey;
            private boolean hasActiveCloudKey;
            private boolean workstationReachable;
            private boolean talkBridgeReachable;
            private boolean romeReachable;
            private boolean preferRomeForText = true;
            private boolean onDeviceLlmInstalled;
            private boolean onDeviceVisionLlmInstalled;
            private boolean aiCoreReady;
            private boolean preferLocalFirst;
            private boolean allowCloud = true;
            private PreferredMode preferredMode = PreferredMode.AUTO;

            public Builder setHasVisualInput(boolean hasVisualInput) {
                this.hasVisualInput = hasVisualInput;
                return this;
            }

            public Builder setGeminiLiveReady(boolean geminiLiveReady) {
                this.geminiLiveReady = geminiLiveReady;
                return this;
            }

            public Builder setHasGeminiApiKey(boolean hasGeminiApiKey) {
                this.hasGeminiApiKey = hasGeminiApiKey;
                return this;
            }

            public Builder setHasActiveCloudKey(boolean hasActiveCloudKey) {
                this.hasActiveCloudKey = hasActiveCloudKey;
                return this;
            }

            public Builder setWorkstationReachable(boolean workstationReachable) {
                this.workstationReachable = workstationReachable;
                return this;
            }

            public Builder setTalkBridgeReachable(boolean talkBridgeReachable) {
                this.talkBridgeReachable = talkBridgeReachable;
                return this;
            }

            public Builder setRomeReachable(boolean romeReachable) {
                this.romeReachable = romeReachable;
                return this;
            }

            public Builder setPreferRomeForText(boolean preferRomeForText) {
                this.preferRomeForText = preferRomeForText;
                return this;
            }

            public Builder setOnDeviceLlmInstalled(boolean onDeviceLlmInstalled) {
                this.onDeviceLlmInstalled = onDeviceLlmInstalled;
                return this;
            }

            public Builder setOnDeviceVisionLlmInstalled(boolean onDeviceVisionLlmInstalled) {
                this.onDeviceVisionLlmInstalled = onDeviceVisionLlmInstalled;
                return this;
            }

            public Builder setAiCoreReady(boolean aiCoreReady) {
                this.aiCoreReady = aiCoreReady;
                return this;
            }

            public Builder setPreferLocalFirst(boolean preferLocalFirst) {
                this.preferLocalFirst = preferLocalFirst;
                return this;
            }

            public Builder setAllowCloud(boolean allowCloud) {
                this.allowCloud = allowCloud;
                return this;
            }

            public Builder setPreferredMode(PreferredMode preferredMode) {
                this.preferredMode = preferredMode;
                return this;
            }

            public RouteInput build() {
                return new RouteInput(this);
            }
        }
    }

    public static final class RouteDecision {
        public final RouteTarget primaryTarget;
        public final List<RouteTarget> fallbackChain;
        public final boolean isVisualTurn;
        public final boolean romePermitted;
        public final String normalizedChatGear;
        public final String rationale;

        RouteDecision(
                RouteTarget primaryTarget,
                List<RouteTarget> fallbackChain,
                boolean isVisualTurn,
                boolean romePermitted,
                String normalizedChatGear,
                String rationale) {
            this.primaryTarget = primaryTarget;
            this.fallbackChain = Collections.unmodifiableList(new ArrayList<>(fallbackChain));
            this.isVisualTurn = isVisualTurn;
            this.romePermitted = romePermitted;
            this.normalizedChatGear = normalizedChatGear;
            this.rationale = rationale;
        }
    }

    public static final class TurnRequest {
        public final String prompt;
        public final byte[] imageBytes;
        public final String mimeType;
        public final String sceneContext;
        public final String sisterKey;
        public final boolean includeClaraCheck;
        public final boolean streamVision;
        public final String requestedGear;
        public final String studioEndpoint;
        public final String romeEndpoint;
        public final List<ChatHistoryStore.ChatMessage> history;
        public final RouteInput routeInput;

        private TurnRequest(Builder b) {
            this.prompt = b.prompt == null ? "" : b.prompt.trim();
            this.imageBytes = b.imageBytes;
            this.mimeType = VisionChatClient.normalizeMimeType(b.mimeType);
            this.sceneContext = b.sceneContext == null ? "" : b.sceneContext.trim();
            this.sisterKey = SisterRegistry.resolveOrDefault(b.sisterKey).key;
            this.includeClaraCheck = b.includeClaraCheck;
            this.streamVision = b.streamVision;
            this.requestedGear = ElizaGemClient.normalizeChatGear(b.requestedGear);
            this.studioEndpoint = (b.studioEndpoint == null || b.studioEndpoint.trim().isEmpty())
                    ? ElizaGemClient.DEFAULT_ENDPOINT
                    : b.studioEndpoint.trim();
            this.romeEndpoint = (b.romeEndpoint == null || b.romeEndpoint.trim().isEmpty())
                    ? ElizaGemClient.DEFAULT_ROME_ENDPOINT
                    : b.romeEndpoint.trim();
            this.history = b.history == null ? Collections.emptyList() : new ArrayList<>(b.history);
            this.routeInput = b.routeInput;
        }

        public static final class Builder {
            private String prompt = "";
            private byte[] imageBytes;
            private String mimeType = "image/jpeg";
            private String sceneContext = "";
            private String sisterKey = "zoe";
            private boolean includeClaraCheck = false;
            private boolean streamVision = true;
            private String requestedGear = "gear2";
            private String studioEndpoint = ElizaGemClient.DEFAULT_ENDPOINT;
            private String romeEndpoint = ElizaGemClient.DEFAULT_ROME_ENDPOINT;
            private List<ChatHistoryStore.ChatMessage> history;
            private RouteInput routeInput;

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

            public Builder setSceneContext(String sceneContext) {
                this.sceneContext = sceneContext;
                return this;
            }

            public Builder setSisterKey(String sisterKey) {
                this.sisterKey = sisterKey;
                return this;
            }

            public Builder setIncludeClaraCheck(boolean includeClaraCheck) {
                this.includeClaraCheck = includeClaraCheck;
                return this;
            }

            public Builder setStreamVision(boolean streamVision) {
                this.streamVision = streamVision;
                return this;
            }

            public Builder setRequestedGear(String requestedGear) {
                this.requestedGear = requestedGear;
                return this;
            }

            public Builder setStudioEndpoint(String studioEndpoint) {
                this.studioEndpoint = studioEndpoint;
                return this;
            }

            public Builder setRomeEndpoint(String romeEndpoint) {
                this.romeEndpoint = romeEndpoint;
                return this;
            }

            public Builder setHistory(List<ChatHistoryStore.ChatMessage> history) {
                this.history = history;
                return this;
            }

            public Builder setRouteInput(RouteInput routeInput) {
                this.routeInput = routeInput;
                return this;
            }

            public TurnRequest build() {
                return new TurnRequest(this);
            }
        }
    }

    public static final class TurnResult {
        public final RouteTarget routeUsed;
        public final String reply;
        public final String providerBadge;
        public final String glassBoxSummary;
        public final String sisterKey;
        public final String sisterName;
        public final String claraNote;
        public final String kokoroVoice;
        public final boolean offlineFallback;
        public final int latencyMs;
        public final int firstTokenMs;
        public final String modelId;
        public final boolean advisoryOnly;
        public final boolean clinicalActionAuthorized;
        public final boolean sentienceClaimed;
        public final boolean zoeCloneClaimed;

        public TurnResult(
                RouteTarget routeUsed,
                String reply,
                String providerBadge,
                String glassBoxSummary,
                String sisterKey,
                String sisterName,
                String claraNote,
                boolean offlineFallback,
                int latencyMs) {
            this(routeUsed, reply, providerBadge, glassBoxSummary, sisterKey, sisterName,
                    claraNote, offlineFallback, latencyMs, -1, "");
        }

        public TurnResult(
                RouteTarget routeUsed,
                String reply,
                String providerBadge,
                String glassBoxSummary,
                String sisterKey,
                String sisterName,
                String claraNote,
                boolean offlineFallback,
                int latencyMs,
                int firstTokenMs,
                String modelId) {
            SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
            this.routeUsed = routeUsed;
            this.reply = VisionChatClient.sanitizeText(reply);
            this.providerBadge = providerBadge == null ? "" : providerBadge;
            this.glassBoxSummary = glassBoxSummary == null ? "" : glassBoxSummary;
            this.sisterKey = spec.key;
            this.sisterName = (sisterName == null || sisterName.trim().isEmpty()) ? spec.name : sisterName.trim();
            this.claraNote = claraNote == null ? "" : claraNote;
            this.kokoroVoice = VisionChatClient.kokoroVoiceForSister(spec.key);
            this.offlineFallback = offlineFallback;
            this.latencyMs = Math.max(0, latencyMs);
            this.firstTokenMs = firstTokenMs < 0 ? -1 : firstTokenMs;
            this.modelId = modelId == null ? "" : modelId;
            this.advisoryOnly = true;
            this.clinicalActionAuthorized = false;
            this.sentienceClaimed = false;
            this.zoeCloneClaimed = false;
        }
    }

    private final VisionChatClient visionChatClient;
    private final ElizaGemClient elizaGemClient;
    private final ZoeBrainEngine brainEngine;

    public ConversationTurnRouter() {
        this(new VisionChatClient(), new ElizaGemClient(), new ZoeBrainEngine(null));
    }

    public ConversationTurnRouter(
            VisionChatClient visionChatClient,
            ElizaGemClient elizaGemClient,
            ZoeBrainEngine brainEngine) {
        this.visionChatClient = visionChatClient == null ? new VisionChatClient() : visionChatClient;
        this.elizaGemClient = elizaGemClient == null ? new ElizaGemClient() : elizaGemClient;
        this.brainEngine = brainEngine == null ? new ZoeBrainEngine(null) : brainEngine;
    }

    /**
     * Pure deterministic routing policy. Separates image/camera turns from text-only turns
     * and guarantees Rome {@code :8774} is NEVER selected or included in fallback chains when
     * visual input is present.
     */
    public static RouteDecision decideRoute(RouteInput input) {
        RouteInput cfg = input == null ? new RouteInput.Builder().build() : input;
        List<RouteTarget> chain = buildOrderedFallbackChain(cfg);
        RouteTarget primary = chain.get(0);
        String gear = ElizaGemClient.normalizeChatGear(cfg.workstationReachable ? "gear2" : "gear1");
        boolean romeAllowed = !cfg.hasVisualInput && chain.contains(RouteTarget.ROME_SISTER_CHAT);

        String rationale;
        if (cfg.hasVisualInput) {
            rationale = "Visual turn routed via " + primary.name()
                    + " (Rome :8774 bypassed to prevent text-only docs hijack).";
        } else {
            rationale = "Text turn routed via " + primary.name()
                    + " (normalized chat gear=" + gear + ").";
        }
        return new RouteDecision(primary, chain, cfg.hasVisualInput, romeAllowed, gear, rationale);
    }

    public static List<RouteTarget> buildOrderedFallbackChain(RouteInput input) {
        RouteInput cfg = input == null ? new RouteInput.Builder().build() : input;
        List<RouteTarget> chain = new ArrayList<>();
        boolean hybridLocalFirst = cfg.preferredMode == PreferredMode.HYBRID_LOCAL_FIRST
                || (cfg.preferLocalFirst && cfg.preferredMode == PreferredMode.AUTO);

        if (cfg.hasVisualInput) {
            if (cfg.preferredMode == PreferredMode.STEM_ONLY) {
                chain.add(RouteTarget.ON_DEVICE_OFFLINE_VISION);
                return chain;
            }
            if (hybridLocalFirst) {
                boolean localVisionCapable = cfg.aiCoreReady || cfg.onDeviceVisionLlmInstalled;
                if (localVisionCapable) {
                    chain.add(RouteTarget.ON_DEVICE_OFFLINE_VISION);
                    appendVisualEscalationTargets(chain, cfg);
                } else {
                    appendVisualEscalationTargets(chain, cfg);
                    // Hard invariant: visual turns fall back strictly to $0.00 on-device vision, NEVER Rome :8774.
                    chain.add(RouteTarget.ON_DEVICE_OFFLINE_VISION);
                }
                return chain;
            }
            appendVisualEscalationTargets(chain, cfg);
            // Hard invariant: visual turns fall back strictly to $0.00 on-device vision, NEVER Rome :8774.
            chain.add(RouteTarget.ON_DEVICE_OFFLINE_VISION);
            return chain;
        }

        // Text-only routing
        if (hybridLocalFirst) {
            if (cfg.onDeviceLlmInstalled) {
                chain.add(RouteTarget.ON_DEVICE_LLM);
            }
            if (cfg.allowCloud && cfg.hasActiveCloudKey) {
                chain.add(RouteTarget.CLOUD_AI);
            }
            appendWorkstationTextRoutes(chain, cfg);
            chain.add(RouteTarget.ON_DEVICE_STEM);
            return chain;
        }

        switch (cfg.preferredMode) {
            case STEM_ONLY -> chain.add(RouteTarget.ON_DEVICE_STEM);
            case LOCAL_LLM_ONLY -> {
                if (cfg.onDeviceLlmInstalled) {
                    chain.add(RouteTarget.ON_DEVICE_LLM);
                }
                chain.add(RouteTarget.ON_DEVICE_STEM);
            }
            case CLOUD_AI -> {
                if (cfg.allowCloud && cfg.hasActiveCloudKey) {
                    chain.add(RouteTarget.CLOUD_AI);
                }
                appendWorkstationTextRoutes(chain, cfg);
                if (cfg.onDeviceLlmInstalled) {
                    chain.add(RouteTarget.ON_DEVICE_LLM);
                }
                chain.add(RouteTarget.ON_DEVICE_STEM);
            }
            case WORKSTATION_STUDIO -> {
                appendWorkstationTextRoutes(chain, cfg);
                if (cfg.onDeviceLlmInstalled) {
                    chain.add(RouteTarget.ON_DEVICE_LLM);
                }
                chain.add(RouteTarget.ON_DEVICE_STEM);
            }
            default -> {
                if (cfg.allowCloud && cfg.hasActiveCloudKey) {
                    chain.add(RouteTarget.CLOUD_AI);
                }
                appendWorkstationTextRoutes(chain, cfg);
                if (cfg.onDeviceLlmInstalled) {
                    chain.add(RouteTarget.ON_DEVICE_LLM);
                }
                chain.add(RouteTarget.ON_DEVICE_STEM);
            }
        }
        return chain;
    }

    private static void appendVisualEscalationTargets(List<RouteTarget> chain, RouteInput cfg) {
        if (cfg.allowCloud && cfg.geminiLiveReady && cfg.hasGeminiApiKey) {
            chain.add(RouteTarget.GEMINI_LIVE);
        }
        if (cfg.allowCloud && cfg.hasGeminiApiKey) {
            chain.add(RouteTarget.CLOUD_VISION);
        }
        if (cfg.workstationReachable || cfg.talkBridgeReachable) {
            chain.add(RouteTarget.WORKSTATION_VISION_CHAT);
        }
    }

    private static void appendWorkstationTextRoutes(List<RouteTarget> chain, RouteInput cfg) {
        if (cfg.romeReachable && cfg.preferRomeForText) {
            chain.add(RouteTarget.ROME_SISTER_CHAT);
        }
        if (cfg.workstationReachable) {
            chain.add(RouteTarget.ELIZA_STUDIO_CHAT);
        }
    }

    /**
     * Executes a multimodal vision turn through {@link VisionChatClient} ({@code /api/vision-chat})
     * with automatic fallback to {@code $0.00} on-device offline visual grounding. Never calls Rome {@code :8774}.
     */
    public TurnResult executeWorkstationVisionTurn(
            TurnRequest request,
            VisionChatClient.StreamListener streamListener) {
        long t0 = System.currentTimeMillis();
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(request.sisterKey);
        boolean hasImage = request.imageBytes != null && request.imageBytes.length > 0;
        if (!hasImage && request.sceneContext.isEmpty()) {
            return buildOfflineStemResult(spec, request.prompt, request.includeClaraCheck, t0,
                    "No image or scene context provided");
        }
        if (request.routeInput != null
                && (request.routeInput.preferredMode == PreferredMode.STEM_ONLY
                        || (!request.routeInput.workstationReachable && !request.routeInput.talkBridgeReachable))) {
            return buildOfflineVisionFallback(spec, request, t0, "Workstation bridge unreachable");
        }

        VisionChatClient.VisionChatRequest vReq = new VisionChatClient.VisionChatRequest.Builder()
                .setPrompt(request.prompt.isEmpty() ? "Describe clearly what you see right now." : request.prompt)
                .setImageBytes(request.imageBytes)
                .setMimeType(request.mimeType)
                .setSisterKey(spec.key)
                .setSceneContext(request.sceneContext)
                .setHistory(request.history)
                .setStream(request.streamVision)
                .setAllowCloud(request.routeInput == null || request.routeInput.allowCloud)
                .setReadTimeoutMs(request.streamVision
                        ? LIVE_STREAM_READ_TIMEOUT_MS
                        : VisionChatClient.DEFAULT_READ_TIMEOUT_MS)
                .build();

        final int[] firstTokenMs = {-1};
        VisionChatClient.StreamListener wrappedListener = (!request.streamVision && streamListener == null)
                ? null
                : new VisionChatClient.StreamListener() {
                    @Override
                    public void onStart(String sKey, String provider, String model) {
                        if (streamListener != null) {
                            streamListener.onStart(sKey, provider, model);
                        }
                    }

                    @Override
                    public void onDelta(String deltaText, String accumulatedText) {
                        if (firstTokenMs[0] < 0) {
                            firstTokenMs[0] = (int) Math.max(0L, System.currentTimeMillis() - t0);
                        }
                        if (streamListener != null) {
                            streamListener.onDelta(deltaText, accumulatedText);
                        }
                    }

                    @Override
                    public void onSentence(String sentence, int index, String kokoroVoice) {
                        if (firstTokenMs[0] < 0) {
                            firstTokenMs[0] = (int) Math.max(0L, System.currentTimeMillis() - t0);
                        }
                        if (streamListener != null) {
                            streamListener.onSentence(sentence, index, kokoroVoice);
                        }
                    }

                    @Override
                    public void onDone(VisionChatClient.VisionChatResult result) {
                        if (streamListener != null) {
                            streamListener.onDone(result);
                        }
                    }

                    @Override
                    public void onError(String message) {
                        if (streamListener != null) {
                            streamListener.onError(message);
                        }
                    }
                };

        try {
            VisionChatClient.VisionChatResult res = request.streamVision
                    ? visionChatClient.chatVisionStreaming(vReq, wrappedListener)
                    : visionChatClient.chatVision(vReq);
            int dt = res.latencyMs > 0 ? res.latencyMs : (int) Math.max(0L, System.currentTimeMillis() - t0);
            String badge = res.offlineFallback
                    ? (spec.name + " · Offline Vision")
                    : (spec.name + " · Vision (" + res.model + ")");
            String glass = String.format(Locale.US,
                    "/api/vision-chat · sister=%s · gear=%s · provider=%s · voice=%s · offline=%s",
                    res.sisterKey, res.gearUsed, res.provider, res.kokoroVoice, res.offlineFallback);
            String claraNote = (request.includeClaraCheck || spec.isPeer)
                    ? ZoeBrainEngine.buildClaraEpistemicNote(spec, request.prompt, null)
                    : "";
            return new TurnResult(
                    res.offlineFallback ? RouteTarget.ON_DEVICE_OFFLINE_VISION : RouteTarget.WORKSTATION_VISION_CHAT,
                    res.reply,
                    badge,
                    glass,
                    res.sisterKey,
                    res.sisterName,
                    claraNote,
                    res.offlineFallback,
                    dt,
                    firstTokenMs[0],
                    res.model);
        } catch (IOException fallback) {
            return buildOfflineVisionFallback(spec, request, t0, fallback.getMessage());
        }
    }

    /**
     * Executes a text-only turn using normalized {@link ElizaGemClient#normalizeChatGear(String)}
     * (never {@code "gear3"}) or Rome {@code :8774}, falling back cleanly to {@link ZoeBrainEngine}.
     */
    public TurnResult executeWorkstationTextTurn(TurnRequest request) {
        long t0 = System.currentTimeMillis();
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(request.sisterKey);
        RouteInput input = request.routeInput != null
                ? request.routeInput
                : new RouteInput.Builder().setHasVisualInput(false).setWorkstationReachable(true).build();
        RouteDecision decision = decideRoute(input);

        for (RouteTarget target : decision.fallbackChain) {
            if (target == RouteTarget.ROME_SISTER_CHAT) {
                try {
                    ElizaGemClient.SisterChatReply romeRes = elizaGemClient.romeSisterChat(
                            request.romeEndpoint, spec.key, request.prompt, request.includeClaraCheck);
                    if (romeRes != null && !romeRes.reply.trim().isEmpty()) {
                        int dt = (int) Math.max(0L, System.currentTimeMillis() - t0);
                        String glass = "Rome :8774 · sister=" + romeRes.sisterKey
                                + " · routed=" + romeRes.routedSisterKey
                                + " · mode=" + romeRes.mode
                                + " · external_actions=" + romeRes.externalActions;
                        return new TurnResult(
                                RouteTarget.ROME_SISTER_CHAT,
                                romeRes.reply,
                                romeRes.sisterName + " · Rome",
                                glass,
                                romeRes.sisterKey,
                                romeRes.sisterName,
                                romeRes.claraNote,
                                false,
                                dt);
                    }
                } catch (Exception ignored) {
                }
            } else if (target == RouteTarget.ELIZA_STUDIO_CHAT) {
                try {
                    String safeGear = ElizaGemClient.normalizeChatGear(request.requestedGear);
                    String labPrompt = "zoe".equals(spec.key)
                            ? request.prompt
                            : ("[Respond as " + spec.name + " (" + spec.signet + ", " + spec.coord
                            + ") - " + spec.role + "] " + request.prompt);
                    ElizaGemClient.ChatReply chatRes = elizaGemClient.chat(
                            request.studioEndpoint, labPrompt, safeGear);
                    if (chatRes != null && chatRes.reply != null && !chatRes.reply.trim().isEmpty()) {
                        int dt = (int) Math.max(0L, System.currentTimeMillis() - t0);
                        String glass = "Eliza-GEM Studio · sister=" + spec.key
                                + " · gear=" + chatRes.gearUsed
                                + " · mode=" + chatRes.mode
                                + " · A_tau=" + chatRes.aTau + "/" + chatRes.candidateCount;
                        String claraNote = (request.includeClaraCheck || spec.isPeer)
                                ? ZoeBrainEngine.buildClaraEpistemicNote(spec, request.prompt, null)
                                : "";
                        return new TurnResult(
                                RouteTarget.ELIZA_STUDIO_CHAT,
                                chatRes.reply,
                                "Studio · " + chatRes.gearUsed,
                                glass,
                                spec.key,
                                spec.name,
                                claraNote,
                                false,
                                dt);
                    }
                } catch (Exception ignored) {
                }
            }
        }
        return buildOfflineStemResult(spec, request.prompt, request.includeClaraCheck, t0,
                "Workstation unreachable; answered offline");
    }

    private TurnResult buildOfflineVisionFallback(
            SisterRegistry.SisterSpec spec,
            TurnRequest request,
            long startedMs,
            String reason) {
        int dt = (int) Math.max(0L, System.currentTimeMillis() - startedMs);
        String reply;
        if (!request.sceneContext.isEmpty()) {
            String grounded = LiveViewErgonomics.buildGroundedVisualAnswer(
                    request.sceneContext, Float.NaN, Float.NaN, false);
            reply = "zoe".equals(spec.key)
                    ? grounded
                    : (spec.name + " (" + spec.coord + "): " + grounded);
        } else {
            ZoeBrainEngine.BrainReply local = brainEngine.respondAsSister(
                    spec.key, request.prompt, request.includeClaraCheck);
            reply = local.reply;
        }
        String claraNote = (request.includeClaraCheck || spec.isPeer)
                ? ZoeBrainEngine.buildClaraEpistemicNote(spec, request.prompt, null)
                : "";
        return new TurnResult(
                RouteTarget.ON_DEVICE_OFFLINE_VISION,
                reply,
                spec.name + " · Offline Vision",
                "On-device $0.00 vision fallback (" + (reason == null ? "offline" : reason) + ")",
                spec.key,
                spec.name,
                claraNote,
                true,
                dt,
                -1,
                "on-device-offline-vision");
    }

    private TurnResult buildOfflineStemResult(
            SisterRegistry.SisterSpec spec,
            String prompt,
            boolean includeClaraCheck,
            long startedMs,
            String note) {
        ZoeBrainEngine.BrainReply local = brainEngine.respondAsSister(spec.key, prompt, includeClaraCheck);
        int dt = (int) Math.max(0L, System.currentTimeMillis() - startedMs);
        return new TurnResult(
                RouteTarget.ON_DEVICE_STEM,
                local.reply,
                local.sisterName + " · Stem",
                local.telemetryBadge() + " · " + note,
                local.sisterKey,
                local.sisterName,
                local.claraNote,
                true,
                dt);
    }
}
