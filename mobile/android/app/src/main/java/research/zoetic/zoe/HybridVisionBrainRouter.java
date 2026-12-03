package research.zoetic.zoe;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Pure-Java Hybrid Local-First Vision & AI Router for Zoe (v1.0.0).
 *
 * Routes fast on-device OCR, color/brightness, learned visual priors, AICore Gemini Nano,
 * MediaPipe VLM/LLM, and deterministic STEM queries locally at $0.00 and <20 ms where supported,
 * while escalating deep reasoning, multi-clause prompts, web-grounded text queries, and
 * open-ended visual scenes (when no on-device multimodal VLM/AICore is ready) to Gemini Guided
 * Vision or workstation/cloud routes.
 *
 * Pure-Java design (zero {@code Activity}, {@code View}, {@code Context}, or {@code R.*} references).
 */
public final class HybridVisionBrainRouter {

    public enum ExecutionLane {
        LOCAL_DETERMINISTIC_STEM,
        LOCAL_AICORE_NANO,
        LOCAL_MEDIAPIPE_VLM,
        LOCAL_MEDIAPIPE_LLM_GROUNDED,
        LOCAL_MLKIT_GROUNDED,
        ESCALATE_GEMINI_LIVE,
        ESCALATE_CLOUD_VISION,
        ESCALATE_WORKSTATION_VISION,
        ESCALATE_CLOUD_OR_WORKSTATION_TEXT
    }

    public static final class HybridInput {
        public final boolean hasVisualInput;
        public final boolean aiCoreReady;
        public final boolean onDeviceLlmInstalled;
        public final boolean onDeviceVisionLlmInstalled;
        public final boolean mlKitVisualGrounded;
        public final boolean hasOcrText;
        public final boolean hasLearnedPrior;
        public final boolean geminiLiveReady;
        public final boolean hasGeminiApiKey;
        public final boolean hasActiveCloudKey;
        public final boolean workstationReachable;
        public final boolean allowCloud;
        public final boolean preferLocalFirst;
        public final boolean webGroundingRequested;
        public final String userPrompt;
        public final String primaryLabel;

        private HybridInput(Builder b) {
            this.hasVisualInput = b.hasVisualInput;
            this.aiCoreReady = b.aiCoreReady;
            this.onDeviceLlmInstalled = b.onDeviceLlmInstalled;
            this.onDeviceVisionLlmInstalled = b.onDeviceVisionLlmInstalled;
            this.mlKitVisualGrounded = b.mlKitVisualGrounded;
            this.hasOcrText = b.hasOcrText;
            this.hasLearnedPrior = b.hasLearnedPrior;
            this.geminiLiveReady = b.geminiLiveReady;
            this.hasGeminiApiKey = b.hasGeminiApiKey;
            this.hasActiveCloudKey = b.hasActiveCloudKey;
            this.workstationReachable = b.workstationReachable;
            this.allowCloud = b.allowCloud;
            this.preferLocalFirst = b.preferLocalFirst;
            this.webGroundingRequested = b.webGroundingRequested;
            this.userPrompt = b.userPrompt == null ? "" : b.userPrompt.trim();
            this.primaryLabel = b.primaryLabel == null ? "" : b.primaryLabel.trim();
        }

        public static final class Builder {
            private boolean hasVisualInput;
            private boolean aiCoreReady;
            private boolean onDeviceLlmInstalled;
            private boolean onDeviceVisionLlmInstalled;
            private boolean mlKitVisualGrounded;
            private boolean hasOcrText;
            private boolean hasLearnedPrior;
            private boolean geminiLiveReady;
            private boolean hasGeminiApiKey;
            private boolean hasActiveCloudKey;
            private boolean workstationReachable;
            private boolean allowCloud = true;
            private boolean preferLocalFirst = true;
            private boolean webGroundingRequested;
            private String userPrompt = "";
            private String primaryLabel = "";

            public Builder setHasVisualInput(boolean hasVisualInput) {
                this.hasVisualInput = hasVisualInput;
                return this;
            }

            public Builder setAiCoreReady(boolean aiCoreReady) {
                this.aiCoreReady = aiCoreReady;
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

            public Builder setMlKitVisualGrounded(boolean mlKitVisualGrounded) {
                this.mlKitVisualGrounded = mlKitVisualGrounded;
                return this;
            }

            public Builder setHasOcrText(boolean hasOcrText) {
                this.hasOcrText = hasOcrText;
                return this;
            }

            public Builder setHasLearnedPrior(boolean hasLearnedPrior) {
                this.hasLearnedPrior = hasLearnedPrior;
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

            public Builder setAllowCloud(boolean allowCloud) {
                this.allowCloud = allowCloud;
                return this;
            }

            public Builder setPreferLocalFirst(boolean preferLocalFirst) {
                this.preferLocalFirst = preferLocalFirst;
                return this;
            }

            public Builder setWebGroundingRequested(boolean webGroundingRequested) {
                this.webGroundingRequested = webGroundingRequested;
                return this;
            }

            public Builder setUserPrompt(String userPrompt) {
                this.userPrompt = userPrompt;
                return this;
            }

            public Builder setPrimaryLabel(String primaryLabel) {
                this.primaryLabel = primaryLabel;
                return this;
            }

            public HybridInput build() {
                return new HybridInput(this);
            }
        }
    }

    public static final class HybridDecision {
        public final ExecutionLane primaryLane;
        public final List<ExecutionLane> fallbackOrder;
        public final boolean shouldEscalateToGemini;
        public final String escalationReason;

        HybridDecision(
                ExecutionLane primaryLane,
                List<ExecutionLane> fallbackOrder,
                boolean shouldEscalateToGemini,
                String escalationReason) {
            this.primaryLane = primaryLane;
            this.fallbackOrder = Collections.unmodifiableList(new ArrayList<>(fallbackOrder));
            this.shouldEscalateToGemini = shouldEscalateToGemini;
            this.escalationReason = escalationReason == null ? "" : escalationReason;
        }
    }

    private static final Pattern OCR_WORD_PATTERN = Pattern.compile(
            "\\b(read|reading|text|texts|sign|signs|signage|label|labels|spell|spelling)\\b");
    private static final Pattern COLOR_BRIGHTNESS_PATTERN = Pattern.compile(
            "\\b(color|colour|colors|colours|bright|brightness|dark|darkness|dim|lighting|orientation|compass)\\b");
    private static final Pattern WHY_WORD_PATTERN = Pattern.compile("\\bwhy\\b");
    private static final Pattern HOW_DO_PATTERN = Pattern.compile("\\bhow\\s+do(?:es)?\\b");
    private static final Pattern EXTRACT_SUMMARIZE_PATTERN = Pattern.compile("\\b(summarize|summary|extract)\\b");

    private HybridVisionBrainRouter() {
    }

    public static HybridDecision decide(HybridInput input) {
        HybridInput cfg = input == null ? new HybridInput.Builder().build() : input;
        String normPrompt = normalizePrompt(cfg.userPrompt);
        int wordCount = countWords(normPrompt);

        boolean anyLocalLlm = cfg.onDeviceLlmInstalled || cfg.onDeviceVisionLlmInstalled;
        boolean localMultimodalReady = cfg.aiCoreReady || cfg.onDeviceVisionLlmInstalled;
        boolean effectiveMlKitGrounded = cfg.mlKitVisualGrounded || cfg.hasOcrText || cfg.hasLearnedPrior;

        boolean visualEscalationAvailable = cfg.allowCloud && (cfg.hasGeminiApiKey || cfg.workstationReachable);
        boolean textEscalationAvailable = cfg.allowCloud && (cfg.hasActiveCloudKey || cfg.workstationReachable);
        boolean cloudOrWorkstationConfigured = cfg.allowCloud
                && (cfg.hasGeminiApiKey || cfg.hasActiveCloudKey || cfg.workstationReachable);
        boolean relevantEscalationAvailable = cfg.hasVisualInput
                ? visualEscalationAvailable
                : textEscalationAvailable;

        // 1. Unconfigured / Offline Invariant
        if (!cloudOrWorkstationConfigured || !relevantEscalationAvailable) {
            ExecutionLane localPrimary = pickBestOfflineLane(cfg, anyLocalLlm);
            List<ExecutionLane> chain = buildFallbackChain(
                    localPrimary, cfg, anyLocalLlm, false);
            return new HybridDecision(
                    localPrimary,
                    chain,
                    false,
                    "offline_unconfigured_local_fallback");
        }

        boolean ocrQuery = isOcrReadQuery(normPrompt);
        boolean ocrSummarizeWithLocalLlm = cfg.hasVisualInput
                && cfg.hasOcrText
                && anyLocalLlm
                && ocrQuery
                && EXTRACT_SUMMARIZE_PATTERN.matcher(normPrompt).find()
                && !normPrompt.contains("ask gemini")
                && !normPrompt.contains("gemini")
                && !normPrompt.contains("read the whole")
                && wordCount < 12;
        boolean explicitDeep = isExplicitDeepOrCloudRequest(normPrompt) && !ocrSummarizeWithLocalLlm;
        boolean complexReasoning = isComplexReasoningQuery(normPrompt, wordCount);
        boolean colorOrBrightness = isColorOrBrightnessQuery(normPrompt);
        boolean pureLocalFastHit = (ocrQuery && cfg.hasOcrText)
                || colorOrBrightness
                || cfg.hasLearnedPrior;
        boolean lowConfidenceLabel = isGenericOrLowConfidenceLabel(cfg.primaryLabel);

        // 2. Explicit Deep / Complex / Open-Ended Escalation Triggers
        String escalationReason = null;
        if (explicitDeep) {
            escalationReason = "user_requested_deep_vision";
        } else if (complexReasoning) {
            escalationReason = "complex_reasoning_query";
        } else if (cfg.webGroundingRequested && !cfg.hasVisualInput) {
            escalationReason = "web_grounding_requested";
        } else if (!cfg.preferLocalFirst) {
            escalationReason = "cloud_preferred_over_local";
        } else if (cfg.hasVisualInput && !localMultimodalReady && !pureLocalFastHit) {
            escalationReason = cfg.geminiLiveReady
                    ? "live_interactive_ws_session"
                    : "low_local_visual_confidence";
        } else if (cfg.hasVisualInput && cfg.geminiLiveReady && !pureLocalFastHit) {
            escalationReason = "live_interactive_ws_session";
        } else if (cfg.hasVisualInput
                && !localMultimodalReady
                && !cfg.hasOcrText
                && !cfg.hasLearnedPrior
                && (!effectiveMlKitGrounded || lowConfidenceLabel)
                && !colorOrBrightness) {
            escalationReason = "low_local_visual_confidence";
        }

        if (escalationReason != null) {
            ExecutionLane escalationPrimary = cfg.hasVisualInput
                    ? pickPreferredVisualEscalationLane(cfg)
                    : ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT;
            List<ExecutionLane> chain = buildFallbackChain(
                    escalationPrimary, cfg, anyLocalLlm, true);
            return new HybridDecision(escalationPrimary, chain, true, escalationReason);
        }

        // 3. Fast Local-First Turns ($0.00, zero cloud round-trip unless fallback needed)
        if (cfg.hasVisualInput) {
            ExecutionLane localPrimary;
            String reason;
            if (ocrQuery && cfg.hasOcrText) {
                if (anyLocalLlm && EXTRACT_SUMMARIZE_PATTERN.matcher(normPrompt).find()) {
                    localPrimary = ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED;
                } else {
                    localPrimary = ExecutionLane.LOCAL_MLKIT_GROUNDED;
                }
                reason = "local_fast_ocr";
            } else if (colorOrBrightness) {
                localPrimary = ExecutionLane.LOCAL_MLKIT_GROUNDED;
                reason = "local_fast_mlkit_color";
            } else if (cfg.hasLearnedPrior) {
                localPrimary = ExecutionLane.LOCAL_MLKIT_GROUNDED;
                reason = "local_fast_mlkit_prior";
            } else if (cfg.aiCoreReady) {
                localPrimary = ExecutionLane.LOCAL_AICORE_NANO;
                reason = "local_fast_aicore";
            } else if (cfg.onDeviceVisionLlmInstalled) {
                localPrimary = ExecutionLane.LOCAL_MEDIAPIPE_VLM;
                reason = "local_fast_mediapipe_vlm";
            } else if (cfg.onDeviceLlmInstalled) {
                localPrimary = ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED;
                reason = "local_fast_mediapipe_llm";
            } else {
                localPrimary = ExecutionLane.LOCAL_MLKIT_GROUNDED;
                reason = "local_fast_mlkit";
            }
            List<ExecutionLane> chain = buildFallbackChain(
                    localPrimary, cfg, anyLocalLlm, true);
            return new HybridDecision(localPrimary, chain, false, reason);
        }

        // Non-visual simple text turn
        if (anyLocalLlm) {
            List<ExecutionLane> chain = buildFallbackChain(
                    ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED, cfg, true, true);
            return new HybridDecision(
                    ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED,
                    chain,
                    false,
                    "local_fast_text_llm");
        }

        ExecutionLane textPrimary = ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT;
        List<ExecutionLane> chain = buildFallbackChain(textPrimary, cfg, false, true);
        return new HybridDecision(textPrimary, chain, true, "cloud_or_workstation_text");
    }

    public static boolean isPureLocalFastCue(String prompt) {
        String norm = normalizePrompt(prompt);
        if (norm.isEmpty()) {
            return false;
        }
        int wordCount = countWords(norm);
        if (wordCount >= 12 || isExplicitDeepOrCloudRequest(norm) || isComplexReasoningQuery(norm, wordCount)) {
            return false;
        }
        return isOcrReadQuery(norm) || isColorOrBrightnessQuery(norm);
    }

    public static String telemetryLabel(ExecutionLane lane) {
        if (lane == null) {
            return "ON_DEVICE_STEM";
        }
        return switch (lane) {
            case LOCAL_AICORE_NANO -> "HYBRID_LOCAL_AICORE";
            case LOCAL_MEDIAPIPE_VLM -> "HYBRID_LOCAL_VLM";
            case LOCAL_MEDIAPIPE_LLM_GROUNDED -> "HYBRID_LOCAL_LLM";
            case LOCAL_MLKIT_GROUNDED -> "HYBRID_LOCAL_MLKIT";
            case ESCALATE_GEMINI_LIVE -> "GEMINI_LIVE_ESCALATED";
            case ESCALATE_CLOUD_VISION -> "CLOUD_VISION_ESCALATED";
            case ESCALATE_WORKSTATION_VISION -> "WORKSTATION_VISION_ESCALATED";
            case ESCALATE_CLOUD_OR_WORKSTATION_TEXT -> "CLOUD_TEXT_ESCALATED";
            case LOCAL_DETERMINISTIC_STEM -> "ON_DEVICE_STEM";
        };
    }

    private static ExecutionLane pickBestOfflineLane(HybridInput cfg, boolean anyLocalLlm) {
        if (cfg.hasVisualInput) {
            if (cfg.aiCoreReady) {
                return ExecutionLane.LOCAL_AICORE_NANO;
            }
            if (cfg.onDeviceVisionLlmInstalled) {
                return ExecutionLane.LOCAL_MEDIAPIPE_VLM;
            }
            if (anyLocalLlm) {
                return ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED;
            }
            return ExecutionLane.LOCAL_MLKIT_GROUNDED;
        }
        if (anyLocalLlm) {
            return ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED;
        }
        return ExecutionLane.LOCAL_DETERMINISTIC_STEM;
    }

    private static ExecutionLane pickPreferredVisualEscalationLane(HybridInput cfg) {
        if (cfg.geminiLiveReady && cfg.hasGeminiApiKey) {
            return ExecutionLane.ESCALATE_GEMINI_LIVE;
        }
        if (cfg.hasGeminiApiKey) {
            return ExecutionLane.ESCALATE_CLOUD_VISION;
        }
        if (cfg.workstationReachable) {
            return ExecutionLane.ESCALATE_WORKSTATION_VISION;
        }
        return ExecutionLane.LOCAL_MLKIT_GROUNDED;
    }

    private static List<ExecutionLane> buildFallbackChain(
            ExecutionLane primaryLane,
            HybridInput cfg,
            boolean anyLocalLlm,
            boolean allowEscalationTargets) {
        Set<ExecutionLane> ordered = new LinkedHashSet<>();
        ordered.add(primaryLane);

        if (cfg.hasVisualInput) {
            if (isEscalationLane(primaryLane)) {
                if (allowEscalationTargets) {
                    appendVisualEscalations(ordered, cfg);
                }
                appendVisualLocalsExceptTerminal(ordered, cfg, anyLocalLlm);
            } else {
                if (primaryLane == ExecutionLane.LOCAL_MLKIT_GROUNDED) {
                    // Always-ready $0.00 local synthesis must stay at index 0 with zero duplicates.
                    return Collections.singletonList(ExecutionLane.LOCAL_MLKIT_GROUNDED);
                }
                // Local-first visual turn: try remaining faster/on-device multimodal lanes,
                // then Gemini Guided Vision escalation if configured, and always end on $0.00 ML Kit.
                if (primaryLane == ExecutionLane.LOCAL_AICORE_NANO) {
                    if (cfg.onDeviceVisionLlmInstalled) {
                        ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_VLM);
                    }
                    if (anyLocalLlm) {
                        ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED);
                    }
                } else if (primaryLane == ExecutionLane.LOCAL_MEDIAPIPE_VLM) {
                    if (cfg.aiCoreReady) {
                        ordered.add(ExecutionLane.LOCAL_AICORE_NANO);
                    }
                    if (anyLocalLlm) {
                        ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED);
                    }
                } else if (primaryLane == ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED) {
                    if (cfg.aiCoreReady) {
                        ordered.add(ExecutionLane.LOCAL_AICORE_NANO);
                    }
                    if (cfg.onDeviceVisionLlmInstalled) {
                        ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_VLM);
                    }
                }
                if (allowEscalationTargets) {
                    appendVisualEscalations(ordered, cfg);
                }
            }
            // Guarantee $0.00 local terminal lane at the end of visual fallbackOrder.
            ordered.remove(ExecutionLane.LOCAL_MLKIT_GROUNDED);
            ordered.add(ExecutionLane.LOCAL_MLKIT_GROUNDED);
        } else {
            if (isEscalationLane(primaryLane)) {
                if (anyLocalLlm) {
                    ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED);
                }
            } else if (primaryLane == ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED) {
                if (allowEscalationTargets && cfg.allowCloud && (cfg.hasActiveCloudKey || cfg.workstationReachable)) {
                    ordered.add(ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT);
                }
            }
            // Guarantee $0.00 deterministic stem terminal lane at the end of text fallbackOrder.
            ordered.remove(ExecutionLane.LOCAL_DETERMINISTIC_STEM);
            ordered.add(ExecutionLane.LOCAL_DETERMINISTIC_STEM);
        }

        return new ArrayList<>(ordered);
    }

    private static void appendVisualEscalations(Set<ExecutionLane> ordered, HybridInput cfg) {
        if (!cfg.allowCloud) {
            return;
        }
        if (cfg.geminiLiveReady && cfg.hasGeminiApiKey) {
            ordered.add(ExecutionLane.ESCALATE_GEMINI_LIVE);
        }
        if (cfg.hasGeminiApiKey) {
            ordered.add(ExecutionLane.ESCALATE_CLOUD_VISION);
        }
        if (cfg.workstationReachable) {
            ordered.add(ExecutionLane.ESCALATE_WORKSTATION_VISION);
        }
    }

    private static void appendVisualLocalsExceptTerminal(
            Set<ExecutionLane> ordered,
            HybridInput cfg,
            boolean anyLocalLlm) {
        if (cfg.aiCoreReady) {
            ordered.add(ExecutionLane.LOCAL_AICORE_NANO);
        }
        if (cfg.onDeviceVisionLlmInstalled) {
            ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_VLM);
        }
        if (anyLocalLlm) {
            ordered.add(ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED);
        }
    }

    private static boolean isEscalationLane(ExecutionLane lane) {
        return lane == ExecutionLane.ESCALATE_GEMINI_LIVE
                || lane == ExecutionLane.ESCALATE_CLOUD_VISION
                || lane == ExecutionLane.ESCALATE_WORKSTATION_VISION
                || lane == ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT;
    }

    private static boolean isExplicitDeepOrCloudRequest(String norm) {
        if (norm.isEmpty()) {
            return false;
        }
        return norm.contains("ask gemini")
                || norm.contains("gemini")
                || norm.contains("look closely")
                || norm.contains("in detail")
                || norm.contains("explain")
                || norm.contains("analyze")
                || norm.contains("compare")
                || norm.contains("what kind")
                || norm.contains("what brand")
                || norm.contains("what species")
                || norm.contains("summarize")
                || norm.contains("translate")
                || norm.contains("read the whole")
                || norm.contains("help me debug")
                || norm.contains("what's wrong with")
                || norm.contains("whats wrong with")
                || WHY_WORD_PATTERN.matcher(norm).find()
                || HOW_DO_PATTERN.matcher(norm).find();
    }

    private static boolean isComplexReasoningQuery(String norm, int wordCount) {
        if (wordCount >= 12) {
            return true;
        }
        return norm.contains("because")
                || norm.contains("difference between")
                || norm.contains("step by step")
                || norm.contains("equation")
                || norm.contains("diagram");
    }

    private static boolean isOcrReadQuery(String norm) {
        if (norm.isEmpty()) {
            return false;
        }
        return OCR_WORD_PATTERN.matcher(norm).find()
                || norm.contains("what does it say")
                || norm.contains("what does that say")
                || norm.contains("what's written")
                || norm.contains("whats written");
    }

    private static boolean isColorOrBrightnessQuery(String norm) {
        if (norm.isEmpty()) {
            return false;
        }
        return COLOR_BRIGHTNESS_PATTERN.matcher(norm).find()
                || norm.contains("what color")
                || norm.contains("what colour")
                || norm.contains("which way");
    }

    private static boolean isGenericOrLowConfidenceLabel(String primaryLabel) {
        if (primaryLabel == null) {
            return true;
        }
        String clean = primaryLabel.trim().toLowerCase(Locale.US);
        return clean.isEmpty()
                || "low-confidence scene".equals(clean)
                || "pattern".equals(clean)
                || "material property".equals(clean)
                || "symmetry".equals(clean)
                || "room".equals(clean)
                || "desk".equals(clean);
    }

    private static String normalizePrompt(String prompt) {
        if (prompt == null) {
            return "";
        }
        return prompt.trim().toLowerCase(Locale.US).replaceAll("\\s+", " ");
    }

    private static int countWords(String norm) {
        if (norm.isEmpty()) {
            return 0;
        }
        return norm.split(" ").length;
    }
}
