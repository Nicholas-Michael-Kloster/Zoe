package research.zoetic.zoe;

import android.util.Log;

import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Deterministic structured telemetry logger for Zoe Guided Vision & Live Voice.
 *
 * Emits single-line logcat metrics under tag {@code ZOE_GV_METRIC} with all 12 benchmark keys
 * needed for side-by-side Pixel 7 evaluation against Gemini Guided Vision.
 * Pure-Java formatting core enables 100% deterministic JVM unit testing.
 */
final class LiveTelemetryLogger {
    static final String TAG = "ZOE_GV_METRIC";
    static final String MATH_TAG = "ZOE_GV_MATH";

    interface Sink {
        void emit(String tag, String line);
    }

    static final class TurnMetrics {
        final long turnId;
        final String route;
        final String model;
        final long speechEndToDispatchMs;
        final long ttftMs;
        final long firstAudioMs;
        final long e2eTurnMs;
        final long bargeInCutMs;
        final int bargeInFalseCount;
        final long frameEncodeMs;
        final double liveFps;
        final int blurHoldCount;

        private TurnMetrics(Builder b) {
            this.turnId = b.turnId;
            this.route = sanitizeToken(b.route, "unknown");
            this.model = sanitizeToken(b.model, "none");
            this.speechEndToDispatchMs = b.speechEndToDispatchMs;
            this.ttftMs = b.ttftMs;
            this.firstAudioMs = b.firstAudioMs;
            this.e2eTurnMs = b.e2eTurnMs;
            this.bargeInCutMs = b.bargeInCutMs;
            this.bargeInFalseCount = Math.max(0, b.bargeInFalseCount);
            this.frameEncodeMs = b.frameEncodeMs;
            this.liveFps = Double.isFinite(b.liveFps) ? Math.max(0.0, b.liveFps) : 0.0;
            this.blurHoldCount = Math.max(0, b.blurHoldCount);
        }

        static final class Builder {
            private long turnId;
            private String route = "unknown";
            private String model = "none";
            private long speechEndToDispatchMs = -1L;
            private long ttftMs = -1L;
            private long firstAudioMs = -1L;
            private long e2eTurnMs = -1L;
            private long bargeInCutMs = -1L;
            private int bargeInFalseCount;
            private long frameEncodeMs = -1L;
            private double liveFps;
            private int blurHoldCount;

            Builder setTurnId(long turnId) {
                this.turnId = turnId;
                return this;
            }

            Builder setRoute(String route) {
                this.route = route;
                return this;
            }

            Builder setModel(String model) {
                this.model = model;
                return this;
            }

            Builder setSpeechEndToDispatchMs(long ms) {
                this.speechEndToDispatchMs = ms;
                return this;
            }

            Builder setTtftMs(long ms) {
                this.ttftMs = ms;
                return this;
            }

            Builder setFirstAudioMs(long ms) {
                this.firstAudioMs = ms;
                return this;
            }

            Builder setE2eTurnMs(long ms) {
                this.e2eTurnMs = ms;
                return this;
            }

            Builder setBargeInCutMs(long ms) {
                this.bargeInCutMs = ms;
                return this;
            }

            Builder setBargeInFalseCount(int count) {
                this.bargeInFalseCount = count;
                return this;
            }

            Builder setFrameEncodeMs(long ms) {
                this.frameEncodeMs = ms;
                return this;
            }

            Builder setLiveFps(double fps) {
                this.liveFps = fps;
                return this;
            }

            Builder setBlurHoldCount(int count) {
                this.blurHoldCount = count;
                return this;
            }

            TurnMetrics build() {
                return new TurnMetrics(this);
            }
        }
    }

    private final Sink sink;
    private final AtomicInteger blurHoldCounter = new AtomicInteger(0);
    private final AtomicInteger bargeInFalseCounter = new AtomicInteger(0);
    private final AtomicLong lastFrameEncodeMs = new AtomicLong(-1L);
    private final AtomicLong lastBargeInCutMs = new AtomicLong(-1L);

    LiveTelemetryLogger() {
        this((tag, line) -> {
            try {
                Log.i(tag, line);
            } catch (RuntimeException ignored) {
                // Safe no-op under JVM unit tests without Android Log stubs
            }
        });
    }

    LiveTelemetryLogger(Sink sink) {
        this.sink = sink == null ? (t, l) -> {} : sink;
    }

    void recordBlurHold() {
        blurHoldCounter.incrementAndGet();
    }

    void recordBargeInFalse() {
        bargeInFalseCounter.incrementAndGet();
    }

    void recordFrameEncodeMs(long ms) {
        if (ms >= 0L) {
            lastFrameEncodeMs.set(ms);
        }
    }

    void recordBargeInCutMs(long ms) {
        if (ms >= 0L) {
            lastBargeInCutMs.set(ms);
        }
    }

    int getBlurHoldCount() {
        return blurHoldCounter.get();
    }

    int getBargeInFalseCount() {
        return bargeInFalseCounter.get();
    }

    long getLastFrameEncodeMs() {
        return lastFrameEncodeMs.get();
    }

    long getLastBargeInCutMs() {
        return lastBargeInCutMs.get();
    }

    void resetCounters() {
        blurHoldCounter.set(0);
        bargeInFalseCounter.set(0);
        lastFrameEncodeMs.set(-1L);
        lastBargeInCutMs.set(-1L);
    }

    String logTurn(
            long turnId,
            String route,
            String model,
            long speechEndToDispatchMs,
            long ttftMs,
            long firstAudioMs,
            long e2eTurnMs,
            double liveFps) {
        TurnMetrics metrics = new TurnMetrics.Builder()
                .setTurnId(turnId)
                .setRoute(route)
                .setModel(model)
                .setSpeechEndToDispatchMs(speechEndToDispatchMs)
                .setTtftMs(ttftMs)
                .setFirstAudioMs(firstAudioMs)
                .setE2eTurnMs(e2eTurnMs)
                .setBargeInCutMs(lastBargeInCutMs.get())
                .setBargeInFalseCount(bargeInFalseCounter.get())
                .setFrameEncodeMs(lastFrameEncodeMs.get())
                .setLiveFps(liveFps)
                .setBlurHoldCount(blurHoldCounter.get())
                .build();
        return log(metrics);
    }

    String log(TurnMetrics metrics) {
        String line = formatLine(metrics);
        sink.emit(TAG, line);
        return line;
    }

    String logMathSnapshot(long stepIndex, ZoeGuidedVisionMathEngine.FrameStepSnapshot snap) {
        String line = formatMathLine(stepIndex, snap);
        sink.emit(MATH_TAG, line);
        return line;
    }

    static String formatMathLine(long stepIndex, ZoeGuidedVisionMathEngine.FrameStepSnapshot snap) {
        if (snap == null) {
            return String.format(
                    Locale.US,
                    "step=%d sister=zoe vis=0.000 aud=0.000 safe=1.000 haz_ema=0.000 alert=false "
                            + "tag=safe analyze_fps=0.00 analyze_ms=0 preview_fps=0.0 "
                            + "roi=0.50,0.50,0.42,0.36 giou=0.000 flux=0.000 ring_fill=0 kv_util=0.00 step_us=0",
                    Math.max(0L, stepIndex));
        }
        String sister = sanitizeToken(snap.activeSisterKey, "zoe");
        String hazardTag = sanitizeToken(snap.dominantHazardTag, "safe");
        String roi = snap.smoothedRoi == null
                ? "0.50,0.50,0.42,0.36"
                : sanitizeToken(snap.smoothedRoi.formatCompact(), "0.50,0.50,0.42,0.36");
        return String.format(
                Locale.US,
                "step=%d sister=%s vis=%.3f aud=%.3f safe=%.3f haz_ema=%.3f alert=%b "
                        + "tag=%s analyze_fps=%.2f analyze_ms=%d preview_fps=%.1f "
                        + "roi=%s giou=%.3f flux=%.3f ring_fill=%d kv_util=%.2f step_us=%d",
                Math.max(0L, stepIndex),
                sister,
                snap.visualGate,
                snap.acousticGate,
                snap.safeProbability,
                snap.smoothedHazardEma,
                snap.hazardAlertActive,
                hazardTag,
                snap.recommendedAnalyzeFps,
                snap.recommendedAnalyzeIntervalMs,
                snap.recommendedPreviewFps,
                roi,
                snap.roiGiou,
                snap.temporalFlux,
                snap.ringFill,
                snap.kvUtilization,
                snap.stepMicros);
    }

    static String formatLine(TurnMetrics metrics) {
        TurnMetrics m = metrics == null ? new TurnMetrics.Builder().build() : metrics;
        return String.format(
                Locale.US,
                "turn_id=%d route=%s model=%s speech_end_to_dispatch_ms=%d ttft_ms=%d "
                        + "first_audio_ms=%d e2e_turn_ms=%d barge_in_cut_ms=%d "
                        + "barge_in_false_count=%d frame_encode_ms=%d live_fps=%.2f blur_hold_count=%d",
                m.turnId,
                m.route,
                m.model,
                m.speechEndToDispatchMs,
                m.ttftMs,
                m.firstAudioMs,
                m.e2eTurnMs,
                m.bargeInCutMs,
                m.bargeInFalseCount,
                m.frameEncodeMs,
                m.liveFps,
                m.blurHoldCount);
    }

    static String sanitizeToken(String raw, String fallback) {
        if (raw == null) {
            return fallback;
        }
        String clean = raw.replace('\u2014', '-')
                .replace('\u2013', '-')
                .replaceAll("[\\r\\n\\t]+", "_")
                .replaceAll("\\s+", "_")
                .replaceAll("[^A-Za-z0-9._:/-]", "")
                .trim();
        return clean.isEmpty() ? fallback : clean;
    }
}
