package research.zoetic.zoe;

import java.util.Locale;

/**
 * Pure-Java Living Presence state container and JSON serializer matching the shared
 * {@code window.ZoeBodyBridge.setPresenceState(...)} contract across Web, Android, and Apple.
 *
 * Zero Android framework dependencies so 100% deterministic JVM unit-testable.
 *
 * Constitutional invariants:
 *   advisory_only=true, clinical_action_authorized=false, cure_claim=false,
 *   wet_lab_validation_required=true, sentience_claimed=false,
 *   zoe_clone_claimed=false, l5_agi_qualified=false.
 */
final class ZoePresenceState {
    static final boolean ADVISORY_ONLY = true;
    static final boolean CLINICAL_ACTION_AUTHORIZED = false;
    static final boolean CURE_CLAIM = false;
    static final boolean WET_LAB_VALIDATION_REQUIRED = true;
    static final boolean SENTIENCE_CLAIMED = false;
    static final boolean ZOE_CLONE_CLAIMED = false;
    static final boolean L5_AGI_QUALIFIED = false;

    static final String EMOTION_CALM = "calm";
    static final String EMOTION_CURIOUS = "curious";
    static final String EMOTION_WARM = "warm";
    static final String EMOTION_ATTENTIVE = "attentive";
    static final String EMOTION_CAUTION = "caution";

    static final String BACKDROP_STUDIO = "studio";
    static final String BACKDROP_VELLUM = "vellum";
    static final String BACKDROP_TRANSPARENT = "transparent";

    static final int FOCAL_FULL_MM = 50;
    static final int FOCAL_FACE_MM = 85;

    final float gazeX;
    final float gazeY;
    final float headYawDeg;
    final float headPitchDeg;
    final float headRollDeg;
    final String emotion;
    final float smileWeight;
    final float browRaise;
    final float blinkOverride;
    final float voiceEnergy;
    final float breathRateHz;
    final float roiCx;
    final float roiCy;
    final float roiW;
    final float roiH;
    final boolean hazardAlertActive;
    final String activeSisterKey;
    final boolean horizonLevel;
    final float stabilityScore;
    final String backdropMode;
    final int focalLengthMm;
    final boolean presenceMode;

    private ZoePresenceState(Builder b) {
        this.gazeX = clamp(b.gazeX, -1.0f, 1.0f);
        this.gazeY = clamp(b.gazeY, -1.0f, 1.0f);
        this.headYawDeg = clamp(b.headYawDeg, -22.0f, 22.0f);
        this.headPitchDeg = clamp(b.headPitchDeg, -16.0f, 16.0f);
        this.headRollDeg = clamp(b.headRollDeg, -18.0f, 18.0f);
        this.emotion = sanitizeEmotion(b.emotion);
        this.smileWeight = clamp(b.smileWeight, 0.0f, 1.0f);
        this.browRaise = clamp(b.browRaise, -0.5f, 1.0f);
        this.blinkOverride = sanitizeBlinkOverride(b.blinkOverride);
        this.voiceEnergy = clamp(b.voiceEnergy, 0.0f, 1.0f);
        this.breathRateHz = clamp(b.breathRateHz, 0.12f, 0.45f);
        this.roiCx = clamp(b.roiCx, 0.0f, 1.0f);
        this.roiCy = clamp(b.roiCy, 0.0f, 1.0f);
        this.roiW = clamp(b.roiW, 0.05f, 1.0f);
        this.roiH = clamp(b.roiH, 0.05f, 1.0f);
        this.hazardAlertActive = b.hazardAlertActive;
        this.activeSisterKey = sanitizeSisterKey(b.activeSisterKey);
        this.horizonLevel = b.horizonLevel;
        this.stabilityScore = clamp(b.stabilityScore, 0.0f, 1.0f);
        this.backdropMode = sanitizeBackdropMode(b.backdropMode);
        this.focalLengthMm = sanitizeFocalLengthMm(b.focalLengthMm);
        this.presenceMode = b.presenceMode;
    }

    static ZoePresenceState neutral() {
        return new Builder().build();
    }

    /**
     * Synthesizes a Living Presence state from live Guided Vision math, hardware gyroscope attitude,
     * voice activity, and active sister persona.
     */
    static ZoePresenceState fromVisionAndGyro(
            ZoeGuidedVisionMathEngine.FrameStepSnapshot visionSnap,
            ZoeGyroscopeEngine.Snapshot gyroSnap,
            String orbStateName,
            float voiceEnergy,
            String activeSisterKey,
            String backdropMode,
            int focalLengthMm,
            boolean presenceMode) {
        Builder b = new Builder()
                .setActiveSisterKey(activeSisterKey)
                .setBackdropMode(backdropMode)
                .setFocalLengthMm(focalLengthMm)
                .setPresenceMode(presenceMode);

        float roiCx = 0.5f;
        float roiCy = 0.5f;
        float roiW = 0.35f;
        float roiH = 0.35f;
        boolean hazard = false;
        if (visionSnap != null) {
            hazard = visionSnap.hazardAlertActive;
            if (visionSnap.smoothedRoi != null) {
                roiCx = clamp(visionSnap.smoothedRoi.cx, 0.0f, 1.0f);
                roiCy = clamp(visionSnap.smoothedRoi.cy, 0.0f, 1.0f);
                roiW = clamp(visionSnap.smoothedRoi.w, 0.05f, 1.0f);
                roiH = clamp(visionSnap.smoothedRoi.h, 0.05f, 1.0f);
            }
        }
        b.setRoi(roiCx, roiCy, roiW, roiH);
        b.setHazardAlertActive(hazard);

        // Gaze tracks detected visual saliency ROI in [-1, 1]
        float gx = clamp(2.0f * (roiCx - 0.5f), -1.0f, 1.0f);
        float gy = clamp(2.0f * (0.5f - roiCy), -1.0f, 1.0f);
        b.setGaze(gx, gy);

        // Head gently follows ROI horizontally and counter-tilts against device roll/pitch
        float yawDeg = gx * 12.0f;
        float pitchDeg = gy * 6.5f;
        float rollDeg = 0.0f;
        boolean horizonLevel = true;
        float stability = 1.0f;
        if (gyroSnap != null) {
            horizonLevel = gyroSnap.horizonLevel;
            stability = clamp(gyroSnap.stabilityScore, 0.0f, 1.0f);
            // Gentle horizon counter-tilt so Zoe keeps natural upright poise as phone moves
            rollDeg = clamp(-gyroSnap.rollDeg * 0.42f, -18.0f, 18.0f);
            pitchDeg = clamp(pitchDeg - gyroSnap.pitchDeg * 0.18f, -16.0f, 16.0f);
        }
        b.setHeadPoseDeg(yawDeg, pitchDeg, rollDeg);
        b.setHorizonLevel(horizonLevel);
        b.setStabilityScore(stability);

        float vEnergy = clamp(voiceEnergy, 0.0f, 1.0f);
        b.setVoiceEnergy(vEnergy);

        String state = orbStateName == null ? "IDLE" : orbStateName.trim().toUpperCase(Locale.US);
        String emotion;
        float smile;
        float brow;
        float breathHz;
        if (hazard) {
            emotion = EMOTION_CAUTION;
            smile = 0.08f;
            brow = 0.35f;
            breathHz = 0.28f;
        } else if ("SPEAKING".equals(state)) {
            emotion = EMOTION_WARM;
            smile = clamp(0.32f + 0.28f * vEnergy, 0.0f, 1.0f);
            brow = clamp(0.14f + 0.22f * vEnergy, -0.5f, 1.0f);
            breathHz = 0.26f;
        } else if ("LISTENING".equals(state)) {
            emotion = EMOTION_ATTENTIVE;
            smile = 0.28f;
            brow = 0.18f;
            breathHz = 0.22f;
        } else if ("THINKING".equals(state)) {
            emotion = EMOTION_CURIOUS;
            smile = 0.16f;
            brow = 0.26f;
            breathHz = 0.24f;
        } else {
            emotion = EMOTION_CALM;
            smile = 0.25f;
            brow = 0.02f;
            breathHz = 0.23f;
        }
        b.setEmotion(emotion);
        b.setSmileWeight(smile);
        b.setBrowRaise(brow);
        b.setBreathRateHz(breathHz);
        return b.build();
    }

    String toJson() {
        StringBuilder sb = new StringBuilder(384);
        sb.append('{');
        sb.append("\"gazeX\":").append(fmt(gazeX)).append(',');
        sb.append("\"gazeY\":").append(fmt(gazeY)).append(',');
        sb.append("\"headYawDeg\":").append(fmt(headYawDeg)).append(',');
        sb.append("\"headPitchDeg\":").append(fmt(headPitchDeg)).append(',');
        sb.append("\"headRollDeg\":").append(fmt(headRollDeg)).append(',');
        sb.append("\"emotion\":\"").append(escapeJson(emotion)).append("\",");
        sb.append("\"smileWeight\":").append(fmt(smileWeight)).append(',');
        sb.append("\"browRaise\":").append(fmt(browRaise)).append(',');
        sb.append("\"blinkOverride\":").append(fmt(blinkOverride)).append(',');
        sb.append("\"voiceEnergy\":").append(fmt(voiceEnergy)).append(',');
        sb.append("\"breathRateHz\":").append(fmt(breathRateHz)).append(',');
        sb.append("\"roi\":{")
                .append("\"cx\":").append(fmt(roiCx)).append(',')
                .append("\"cy\":").append(fmt(roiCy)).append(',')
                .append("\"w\":").append(fmt(roiW)).append(',')
                .append("\"h\":").append(fmt(roiH))
                .append("},");
        sb.append("\"hazardAlertActive\":").append(hazardAlertActive).append(',');
        sb.append("\"activeSisterKey\":\"").append(escapeJson(activeSisterKey)).append("\",");
        sb.append("\"horizonLevel\":").append(horizonLevel).append(',');
        sb.append("\"stabilityScore\":").append(fmt(stabilityScore)).append(',');
        sb.append("\"backdropMode\":\"").append(escapeJson(backdropMode)).append("\",");
        sb.append("\"focalLengthMm\":").append(focalLengthMm).append(',');
        sb.append("\"presenceMode\":").append(presenceMode);
        sb.append('}');
        return sb.toString();
    }

    static String sanitizeEmotion(String raw) {
        if (raw == null) return EMOTION_CALM;
        String clean = raw.trim().toLowerCase(Locale.US);
        return switch (clean) {
            case EMOTION_CURIOUS, EMOTION_WARM, EMOTION_ATTENTIVE, EMOTION_CAUTION -> clean;
            default -> EMOTION_CALM;
        };
    }

    static String sanitizeBackdropMode(String raw) {
        if (raw == null) return BACKDROP_STUDIO;
        String clean = raw.trim().toLowerCase(Locale.US);
        return switch (clean) {
            case BACKDROP_VELLUM, BACKDROP_TRANSPARENT -> clean;
            default -> BACKDROP_STUDIO;
        };
    }

    static int sanitizeFocalLengthMm(int mm) {
        return mm == FOCAL_FULL_MM ? FOCAL_FULL_MM : FOCAL_FACE_MM;
    }

    static String sanitizeSisterKey(String raw) {
        if (raw == null || raw.trim().isEmpty()) return "zoe";
        StringBuilder out = new StringBuilder(16);
        String trimmed = raw.trim().toLowerCase(Locale.US);
        for (int i = 0; i < trimmed.length() && out.length() < 24; i++) {
            char c = trimmed.charAt(i);
            if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-') {
                out.append(c);
            }
        }
        return out.length() == 0 ? "zoe" : out.toString();
    }

    static float sanitizeBlinkOverride(float raw) {
        if (!Float.isFinite(raw) || raw < 0.0f) {
            return -1.0f;
        }
        return clamp(raw, 0.0f, 1.0f);
    }

    static String escapeJson(String s) {
        if (s == null || s.isEmpty()) return "";
        StringBuilder out = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\' -> out.append("\\\\");
                case '"' -> out.append("\\\"");
                case '\b' -> out.append("\\b");
                case '\f' -> out.append("\\f");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                case '<' -> out.append("\\u003C");
                case '>' -> out.append("\\u003E");
                case '&' -> out.append("\\u0026");
                default -> {
                    if (c < 0x20 || c == 0x7F || c == '\u2028' || c == '\u2029') {
                        out.append(String.format(Locale.US, "\\u%04X", (int) c));
                    } else {
                        out.append(c);
                    }
                }
            }
        }
        return out.toString();
    }

    private static String fmt(float v) {
        float clean = Float.isFinite(v) ? v : 0.0f;
        if (Math.abs(clean) < 1e-5f) clean = 0.0f;
        return String.format(Locale.US, "%.4f", clean);
    }

    private static float clamp(float v, float lo, float hi) {
        if (!Float.isFinite(v)) return lo;
        return Math.max(lo, Math.min(hi, v));
    }

    static final class Builder {
        private float gazeX = 0.0f;
        private float gazeY = 0.0f;
        private float headYawDeg = 0.0f;
        private float headPitchDeg = 0.0f;
        private float headRollDeg = 0.0f;
        private String emotion = EMOTION_CALM;
        private float smileWeight = 0.25f;
        private float browRaise = 0.0f;
        private float blinkOverride = -1.0f;
        private float voiceEnergy = 0.0f;
        private float breathRateHz = 0.23f;
        private float roiCx = 0.5f;
        private float roiCy = 0.5f;
        private float roiW = 0.35f;
        private float roiH = 0.35f;
        private boolean hazardAlertActive = false;
        private String activeSisterKey = "zoe";
        private boolean horizonLevel = true;
        private float stabilityScore = 1.0f;
        private String backdropMode = BACKDROP_STUDIO;
        private int focalLengthMm = FOCAL_FACE_MM;
        private boolean presenceMode = false;

        Builder setGaze(float x, float y) {
            this.gazeX = x;
            this.gazeY = y;
            return this;
        }

        Builder setHeadPoseDeg(float yawDeg, float pitchDeg, float rollDeg) {
            this.headYawDeg = yawDeg;
            this.headPitchDeg = pitchDeg;
            this.headRollDeg = rollDeg;
            return this;
        }

        Builder setEmotion(String emotion) {
            this.emotion = emotion;
            return this;
        }

        Builder setSmileWeight(float smileWeight) {
            this.smileWeight = smileWeight;
            return this;
        }

        Builder setBrowRaise(float browRaise) {
            this.browRaise = browRaise;
            return this;
        }

        Builder setBlinkOverride(float blinkOverride) {
            this.blinkOverride = blinkOverride;
            return this;
        }

        Builder setVoiceEnergy(float voiceEnergy) {
            this.voiceEnergy = voiceEnergy;
            return this;
        }

        Builder setBreathRateHz(float breathRateHz) {
            this.breathRateHz = breathRateHz;
            return this;
        }

        Builder setRoi(float cx, float cy, float w, float h) {
            this.roiCx = cx;
            this.roiCy = cy;
            this.roiW = w;
            this.roiH = h;
            return this;
        }

        Builder setHazardAlertActive(boolean hazardAlertActive) {
            this.hazardAlertActive = hazardAlertActive;
            return this;
        }

        Builder setActiveSisterKey(String activeSisterKey) {
            this.activeSisterKey = activeSisterKey;
            return this;
        }

        Builder setHorizonLevel(boolean horizonLevel) {
            this.horizonLevel = horizonLevel;
            return this;
        }

        Builder setStabilityScore(float stabilityScore) {
            this.stabilityScore = stabilityScore;
            return this;
        }

        Builder setBackdropMode(String backdropMode) {
            this.backdropMode = backdropMode;
            return this;
        }

        Builder setFocalLengthMm(int focalLengthMm) {
            this.focalLengthMm = focalLengthMm;
            return this;
        }

        Builder setPresenceMode(boolean presenceMode) {
            this.presenceMode = presenceMode;
            return this;
        }

        ZoePresenceState build() {
            return new ZoePresenceState(this);
        }
    }
}
