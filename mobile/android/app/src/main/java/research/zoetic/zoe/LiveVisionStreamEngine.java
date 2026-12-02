package research.zoetic.zoe;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Locale;

/**
 * Clean-Room Adaptive Live Vision Stream Engine & Rolling Visual Context Window for Zoe.
 *
 * Pure-Java design (zero Android framework dependency) enabling full JVM unit testing:
 *   1. Computes compact 8x8 perceptual luminance fingerprints (64 bytes) from camera frames.
 *   2. Adaptively gates frame analysis (1-2 FPS peak on scene motion, calm heartbeat when static)
 *      and live WebSocket JPEG frame streaming (1.0-1.5 FPS) to minimize heat and bandwidth.
 *   3. Maintains a bounded rolling visual memory ring buffer (up to 8 keyframes / 45 seconds)
 *      so follow-up questions ("what was to the left?", "read that smaller line") stay grounded.
 */
final class LiveVisionStreamEngine {
    static final int THUMB_DIM = 8;
    static final int THUMB_BYTES = THUMB_DIM * THUMB_DIM;
    static final int MAX_KEYFRAMES = 8;
    static final long WINDOW_MS = 45_000L;

    static final long MIN_ANALYZE_INTERVAL_MS = 550L;      // ~1.8 FPS peak on motion
    static final long ANALYZE_HEARTBEAT_MS = 3_500L;       // steady-scene refresh
    static final long MAX_ANALYZE_BLUR_HOLD_MS = 1_200L;   // cap gyro_blur_hold on local analysis
    static final double ANALYZE_DELTA_THRESHOLD = 0.085;

    static final long MIN_STREAM_INTERVAL_MS = 680L;       // ~1.47 FPS peak for live API frames
    static final long STREAM_HEARTBEAT_MS = 2_200L;
    static final long MAX_BLUR_HOLD_MS = 850L;             // cap gyro_blur_hold so panning never starves VLM
    static final double STREAM_DELTA_THRESHOLD = 0.055;

    static final class SceneKeyframe {
        final long timestampMs;
        final String primaryLabel;
        final String ocrSnippet;
        final String paletteSummary;
        final String learnedPrior;
        final double sceneDelta;
        final String changeTag;

        SceneKeyframe(long timestampMs, String primaryLabel, String ocrSnippet,
                      String paletteSummary, String learnedPrior,
                      double sceneDelta, String changeTag) {
            this.timestampMs = timestampMs;
            this.primaryLabel = cleanField(primaryLabel, 72);
            this.ocrSnippet = cleanField(ocrSnippet, 96);
            this.paletteSummary = cleanField(paletteSummary, 64);
            this.learnedPrior = cleanField(learnedPrior, 64);
            this.sceneDelta = clamp01(sceneDelta);
            this.changeTag = cleanField(changeTag, 24);
        }

        String compactSignature() {
            return (primaryLabel + "|" + ocrSnippet + "|" + learnedPrior)
                    .toLowerCase(Locale.US).trim();
        }

        String formatEntry(long nowMs) {
            long ageSec = Math.max(0L, (nowMs - timestampMs) / 1000L);
            String when = ageSec <= 2L ? "Now" : (ageSec + "s ago");
            StringBuilder sb = new StringBuilder();
            sb.append(when);
            if (!changeTag.isEmpty() && !"steady view".equals(changeTag)) {
                sb.append(" (").append(changeTag).append(")");
            }
            sb.append(": ");
            boolean wrote = false;
            if (!learnedPrior.isEmpty()) {
                sb.append("known object ").append(learnedPrior);
                wrote = true;
            }
            if (!primaryLabel.isEmpty()) {
                if (wrote) sb.append(", ");
                sb.append(primaryLabel);
                wrote = true;
            }
            if (!ocrSnippet.isEmpty()) {
                if (wrote) sb.append(", ");
                sb.append("text \"").append(ocrSnippet).append("\"");
                wrote = true;
            }
            if (!paletteSummary.isEmpty() && !wrote) {
                sb.append(paletteSummary);
                wrote = true;
            }
            if (!wrote) {
                sb.append("camera view active");
            }
            return sb.toString();
        }
    }

    static final class GateDecision {
        final boolean shouldEmit;
        final double delta;
        final String reason;

        GateDecision(boolean shouldEmit, double delta, String reason) {
            this.shouldEmit = shouldEmit;
            this.delta = clamp01(delta);
            this.reason = reason == null ? "" : reason;
        }
    }

    private final Deque<SceneKeyframe> ring = new ArrayDeque<>();
    private final Deque<Long> recentSampleTimesMs = new ArrayDeque<>();
    private final Deque<Long> recentStreamTimesMs = new ArrayDeque<>();
    private byte[] lastAnalyzedThumb;
    private long lastAnalyzedAtMs;
    private byte[] lastStreamedThumb;
    private long lastStreamedAtMs;
    private volatile long adaptiveAnalyzeIntervalMs = MIN_ANALYZE_INTERVAL_MS;
    private volatile boolean gyroMotionFast;
    private volatile boolean paused;

    synchronized void reset() {
        ring.clear();
        recentSampleTimesMs.clear();
        recentStreamTimesMs.clear();
        lastAnalyzedThumb = null;
        lastAnalyzedAtMs = 0L;
        lastStreamedThumb = null;
        lastStreamedAtMs = 0L;
        gyroMotionFast = false;
        paused = false;
    }

    void setGyroMotionFast(boolean fast) {
        this.gyroMotionFast = fast;
    }

    boolean isGyroMotionFast() {
        return gyroMotionFast;
    }

    void configureAdaptiveInterval(long minAnalyzeIntervalMs) {
        this.adaptiveAnalyzeIntervalMs = Math.max(350L, Math.min(2_500L, minAnalyzeIntervalMs));
    }

    long getAdaptiveAnalyzeIntervalMs() {
        return adaptiveAnalyzeIntervalMs;
    }

    void setPaused(boolean paused) {
        this.paused = paused;
    }

    boolean isPaused() {
        return paused;
    }

    /**
     * Downsamples an ARGB pixel array into a 64-byte (8x8) perceptual luminance grid.
     */
    static byte[] computeLumaFingerprint8x8(int[] argbPixels, int width, int height) {
        byte[] out = new byte[THUMB_BYTES];
        if (argbPixels == null || width <= 0 || height <= 0 || argbPixels.length < width * height) {
            return out;
        }
        for (int gy = 0; gy < THUMB_DIM; gy++) {
            int y0 = (gy * height) / THUMB_DIM;
            int y1 = Math.max(y0 + 1, ((gy + 1) * height) / THUMB_DIM);
            for (int gx = 0; gx < THUMB_DIM; gx++) {
                int x0 = (gx * width) / THUMB_DIM;
                int x1 = Math.max(x0 + 1, ((gx + 1) * width) / THUMB_DIM);
                long sum = 0L;
                int count = 0;
                int stepY = Math.max(1, (y1 - y0) / 4);
                int stepX = Math.max(1, (x1 - x0) / 4);
                for (int y = y0; y < y1; y += stepY) {
                    int rowOff = y * width;
                    for (int x = x0; x < x1; x += stepX) {
                        int px = argbPixels[rowOff + x];
                        int r = (px >> 16) & 0xFF;
                        int g = (px >> 8) & 0xFF;
                        int b = px & 0xFF;
                        int luma = (77 * r + 150 * g + 29 * b) >> 8;
                        sum += luma;
                        count++;
                    }
                }
                int avg = count > 0 ? (int) (sum / count) : 0;
                out[gy * THUMB_DIM + gx] = (byte) Math.max(0, Math.min(255, avg));
            }
        }
        return out;
    }

    /**
     * Mean absolute luminance delta in [0.0, 1.0] between two 8x8 fingerprints.
     */
    static double frameDelta(byte[] prev, byte[] curr) {
        if (prev == null || curr == null || prev.length != THUMB_BYTES || curr.length != THUMB_BYTES) {
            return 1.0;
        }
        long diff = 0L;
        for (int i = 0; i < THUMB_BYTES; i++) {
            int a = prev[i] & 0xFF;
            int b = curr[i] & 0xFF;
            diff += Math.abs(a - b);
        }
        return clamp01(diff / (THUMB_BYTES * 255.0));
    }

    /**
     * Adaptive 1-2 FPS gate for local ML Kit OCR/label/prior inspection.
     */
    synchronized GateDecision evaluateAnalyzeGate(byte[] thumb, long nowMs) {
        if (paused) {
            return new GateDecision(false, 0.0, "paused");
        }
        if (thumb == null || thumb.length != THUMB_BYTES) {
            return new GateDecision(false, 0.0, "invalid_thumb");
        }
        if (lastAnalyzedThumb == null || lastAnalyzedAtMs == 0L) {
            lastAnalyzedThumb = Arrays.copyOf(thumb, thumb.length);
            lastAnalyzedAtMs = nowMs;
            recordSampleTimestamp(nowMs);
            return new GateDecision(true, 1.0, "first_frame");
        }
        long elapsed = nowMs - lastAnalyzedAtMs;
        if (elapsed < adaptiveAnalyzeIntervalMs) {
            return new GateDecision(false, 0.0, "throttled");
        }
        if (gyroMotionFast && elapsed < MAX_ANALYZE_BLUR_HOLD_MS) {
            return new GateDecision(false, 0.0, "gyro_blur_hold");
        }
        double delta = frameDelta(lastAnalyzedThumb, thumb);
        if (delta >= ANALYZE_DELTA_THRESHOLD) {
            lastAnalyzedThumb = Arrays.copyOf(thumb, thumb.length);
            lastAnalyzedAtMs = nowMs;
            recordSampleTimestamp(nowMs);
            return new GateDecision(true, delta, "scene_motion");
        }
        if (elapsed >= ANALYZE_HEARTBEAT_MS) {
            lastAnalyzedThumb = Arrays.copyOf(thumb, thumb.length);
            lastAnalyzedAtMs = nowMs;
            recordSampleTimestamp(nowMs);
            return new GateDecision(true, delta, "heartbeat");
        }
        return new GateDecision(false, delta, "steady");
    }

    /**
     * Adaptive 1.0-1.5 FPS gate for streaming live JPEG frames to Gemini Live WebSocket.
     */
    synchronized GateDecision evaluateLiveApiStreamGate(byte[] thumb, long nowMs) {
        if (paused) {
            return new GateDecision(false, 0.0, "paused");
        }
        if (thumb == null || thumb.length != THUMB_BYTES) {
            return new GateDecision(false, 0.0, "invalid_thumb");
        }
        if (lastStreamedThumb == null || lastStreamedAtMs == 0L) {
            lastStreamedThumb = Arrays.copyOf(thumb, thumb.length);
            lastStreamedAtMs = nowMs;
            recordStreamTimestamp(nowMs);
            return new GateDecision(true, 1.0, "first_frame");
        }
        long elapsed = nowMs - lastStreamedAtMs;
        if (elapsed < MIN_STREAM_INTERVAL_MS) {
            return new GateDecision(false, 0.0, "throttled");
        }
        if (gyroMotionFast && elapsed < MAX_BLUR_HOLD_MS) {
            return new GateDecision(false, 0.0, "gyro_blur_hold");
        }
        double delta = frameDelta(lastStreamedThumb, thumb);
        if (delta >= STREAM_DELTA_THRESHOLD) {
            lastStreamedThumb = Arrays.copyOf(thumb, thumb.length);
            lastStreamedAtMs = nowMs;
            recordStreamTimestamp(nowMs);
            return new GateDecision(true, delta, "motion_stream");
        }
        if (elapsed >= STREAM_HEARTBEAT_MS) {
            lastStreamedThumb = Arrays.copyOf(thumb, thumb.length);
            lastStreamedAtMs = nowMs;
            recordStreamTimestamp(nowMs);
            return new GateDecision(true, delta, "heartbeat_stream");
        }
        return new GateDecision(false, delta, "steady_skip");
    }

    /**
     * Records an analyzed scene keyframe into the bounded 45-second rolling memory ring.
     */
    synchronized SceneKeyframe recordObservation(long nowMs, String primaryLabel, String ocrSnippet,
                                                 String paletteSummary, String learnedPrior,
                                                 double sceneDelta) {
        pruneExpired(nowMs);
        String cleanLabel = cleanField(primaryLabel, 72);
        String cleanOcr = cleanField(ocrSnippet, 96);
        String cleanPalette = cleanField(paletteSummary, 64);
        String cleanPrior = cleanField(learnedPrior, 64);

        SceneKeyframe prev = ring.peekLast();
        String changeTag;
        if (prev == null) {
            changeTag = "initial view";
        } else if (!cleanOcr.isEmpty() && !cleanOcr.equalsIgnoreCase(prev.ocrSnippet)) {
            changeTag = "text changed";
        } else if (sceneDelta >= 0.14 || !cleanLabel.equalsIgnoreCase(prev.primaryLabel)) {
            changeTag = "scene shifted";
        } else {
            changeTag = "steady view";
        }

        SceneKeyframe next = new SceneKeyframe(
                nowMs, cleanLabel, cleanOcr, cleanPalette, cleanPrior, sceneDelta, changeTag);

        if (prev != null
                && prev.compactSignature().equals(next.compactSignature())
                && "steady view".equals(changeTag)) {
            // Refresh latest steady timestamp in-place so rolling memory stays rich with distinct views
            ring.removeLast();
        }
        ring.addLast(next);
        while (ring.size() > MAX_KEYFRAMES) {
            ring.removeFirst();
        }
        return next;
    }

    synchronized int keyframeCount(long nowMs) {
        pruneExpired(nowMs);
        return ring.size();
    }

    synchronized SceneKeyframe latestKeyframe(long nowMs) {
        pruneExpired(nowMs);
        return ring.peekLast();
    }

    synchronized double estimatedLiveFps(long nowMs) {
        while (!recentSampleTimesMs.isEmpty() && (nowMs - recentSampleTimesMs.peekFirst()) > 6_000L) {
            recentSampleTimesMs.removeFirst();
        }
        while (!recentStreamTimesMs.isEmpty() && (nowMs - recentStreamTimesMs.peekFirst()) > 6_000L) {
            recentStreamTimesMs.removeFirst();
        }
        Deque<Long> active = !recentSampleTimesMs.isEmpty() ? recentSampleTimesMs : recentStreamTimesMs;
        return computeWindowFps(active, nowMs);
    }

    synchronized double estimatedStreamFps(long nowMs) {
        while (!recentStreamTimesMs.isEmpty() && (nowMs - recentStreamTimesMs.peekFirst()) > 6_000L) {
            recentStreamTimesMs.removeFirst();
        }
        return computeWindowFps(recentStreamTimesMs, nowMs);
    }

    private static double computeWindowFps(Deque<Long> times, long nowMs) {
        int n = times.size();
        if (n < 2) {
            return n == 1 ? 0.5 : 0.0;
        }
        long endMs = Math.max(times.peekLast(), nowMs);
        long spanMs = Math.max(500L, endMs - times.peekFirst());
        double fps = ((n - 1) * 1000.0) / spanMs;
        return Math.min(5.0, Math.round(fps * 10.0) / 10.0);
    }

    /**
     * Formats the rolling 45-second visual context window for multimodal prompts (offline or online).
     */
    synchronized String buildRollingVisualContext(long nowMs, int maxChars) {
        pruneExpired(nowMs);
        if (ring.isEmpty() || maxChars <= 0) {
            return "";
        }
        List<SceneKeyframe> snapshot = new ArrayList<>(ring);
        StringBuilder sb = new StringBuilder();
        sb.append("Rolling live sight timeline (last 45s): ");
        int count = snapshot.size();
        int start = Math.max(0, count - 6);
        for (int i = start; i < count; i++) {
            String piece = snapshot.get(i).formatEntry(nowMs);
            if (i > start) {
                sb.append(" | ");
            }
            if (sb.length() + piece.length() > maxChars) {
                int remain = maxChars - sb.length();
                if (remain > 12) {
                    sb.append(piece, 0, remain - 3).append("...");
                }
                break;
            }
            sb.append(piece);
        }
        return sb.toString().trim();
    }

    /**
     * Compact HUD status pill label with zero em dashes.
     */
    synchronized String buildLiveHudSummary(String tierBadge, String sisterName, long nowMs) {
        String tier = cleanField(tierBadge, 20);
        if (tier.isEmpty()) tier = "LIVE";
        String sister = cleanField(sisterName, 16);
        if (sister.isEmpty()) sister = "Zoe";
        if (paused) {
            return tier + " · " + sister + " · Sight Paused";
        }
        SceneKeyframe latest = latestKeyframe(nowMs);
        if (latest != null && !latest.primaryLabel.isEmpty()) {
            String shortLabel = latest.primaryLabel.length() > 22
                    ? latest.primaryLabel.substring(0, 19) + "..."
                    : latest.primaryLabel;
            return tier + " · " + sister + " · " + shortLabel;
        }
        return tier + " · " + sister + " · Watching";
    }

    private void recordSampleTimestamp(long nowMs) {
        recentSampleTimesMs.addLast(nowMs);
        while (recentSampleTimesMs.size() > 16) {
            recentSampleTimesMs.removeFirst();
        }
    }

    private void recordStreamTimestamp(long nowMs) {
        recentStreamTimesMs.addLast(nowMs);
        while (recentStreamTimesMs.size() > 16) {
            recentStreamTimesMs.removeFirst();
        }
    }

    private void pruneExpired(long nowMs) {
        while (!ring.isEmpty() && (nowMs - ring.peekFirst().timestampMs) > WINDOW_MS) {
            ring.removeFirst();
        }
    }

    private static double clamp01(double v) {
        if (!Double.isFinite(v)) {
            return 0.0;
        }
        return Math.max(0.0, Math.min(1.0, v));
    }

    private static String cleanField(String raw, int maxLen) {
        if (raw == null) {
            return "";
        }
        String s = raw.replace('\u2014', '-')
                .replace('\u2013', '-')
                .replaceAll("[\\r\\n\\t]+", " ")
                .replaceAll("\\s+", " ")
                .trim();
        if (s.length() > maxLen) {
            return s.substring(0, Math.max(1, maxLen - 3)).trim() + "...";
        }
        return s;
    }
}
