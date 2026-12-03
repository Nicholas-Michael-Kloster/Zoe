package research.zoetic.zoe;

import org.junit.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/**
 * JVM unit tests for {@link LiveTelemetryLogger} structured {@code ZOE_GV_METRIC} emission.
 */
public final class LiveTelemetryLoggerTest {

    @Test
    public void formatLineIncludesAllTwelveRequiredMetricKeysOnSingleLine() {
        LiveTelemetryLogger.TurnMetrics metrics = new LiveTelemetryLogger.TurnMetrics.Builder()
                .setTurnId(7L)
                .setRoute("GEMINI_LIVE")
                .setModel("models/gemini-2.0-flash-live-001")
                .setSpeechEndToDispatchMs(14L)
                .setTtftMs(312L)
                .setFirstAudioMs(480L)
                .setE2eTurnMs(1240L)
                .setBargeInCutMs(45L)
                .setBargeInFalseCount(0)
                .setFrameEncodeMs(9L)
                .setLiveFps(1.45)
                .setBlurHoldCount(1)
                .build();

        String line = LiveTelemetryLogger.formatLine(metrics);
        assertFalse(line.contains("\n"));
        assertFalse(line.contains("\r"));
        assertFalse(line.contains("\u2014"));

        String[] requiredKeys = {
                "turn_id=7",
                "route=GEMINI_LIVE",
                "model=models/gemini-2.0-flash-live-001",
                "speech_end_to_dispatch_ms=14",
                "ttft_ms=312",
                "first_audio_ms=480",
                "e2e_turn_ms=1240",
                "barge_in_cut_ms=45",
                "barge_in_false_count=0",
                "frame_encode_ms=9",
                "live_fps=1.45",
                "blur_hold_count=1"
        };
        for (String expected : requiredKeys) {
            assertTrue("Missing key " + expected + " in: " + line, line.contains(expected));
        }
    }

    @Test
    public void sanitizeTokenStripsWhitespaceNewlinesAndEmDashes() {
        LiveTelemetryLogger.TurnMetrics metrics = new LiveTelemetryLogger.TurnMetrics.Builder()
                .setTurnId(3L)
                .setRoute("CLOUD VISION\n\u2014FALLBACK")
                .setModel("gemini-2.5-flash \u2014 fast")
                .build();

        String line = LiveTelemetryLogger.formatLine(metrics);
        assertFalse(line.contains("\n"));
        assertFalse(line.contains("\u2014"));
        assertTrue(line.contains("route=CLOUD_VISION_-FALLBACK"));
        assertTrue(line.contains("model=gemini-2.5-flash_-_fast"));
        assertTrue(line.contains("ttft_ms=-1"));
        assertTrue(line.contains("first_audio_ms=-1"));
    }

    @Test
    public void sessionCountersAndSinkEmitStructuredTurnTelemetry() {
        List<String> emittedTags = new ArrayList<>();
        List<String> emittedLines = new ArrayList<>();
        LiveTelemetryLogger logger = new LiveTelemetryLogger((tag, line) -> {
            emittedTags.add(tag);
            emittedLines.add(line);
        });

        logger.recordBlurHold();
        logger.recordBlurHold();
        logger.recordBargeInFalse();
        logger.recordFrameEncodeMs(12L);
        logger.recordBargeInCutMs(62L);

        assertEquals(2, logger.getBlurHoldCount());
        assertEquals(1, logger.getBargeInFalseCount());
        assertEquals(12L, logger.getLastFrameEncodeMs());
        assertEquals(62L, logger.getLastBargeInCutMs());

        String out = logger.logTurn(11L, "CLOUD_VISION", "gemini-2.5-flash", 18L, 420L, 610L, 1450L, 1.33);
        assertEquals(1, emittedTags.size());
        assertEquals(LiveTelemetryLogger.TAG, emittedTags.get(0));
        assertEquals(out, emittedLines.get(0));
        assertTrue(out.contains("blur_hold_count=2"));
        assertTrue(out.contains("barge_in_false_count=1"));
        assertTrue(out.contains("frame_encode_ms=12"));
        assertTrue(out.contains("barge_in_cut_ms=62"));

        logger.resetCounters();
        assertEquals(0, logger.getBlurHoldCount());
        assertEquals(0, logger.getBargeInFalseCount());
        assertEquals(-1L, logger.getLastFrameEncodeMs());
        assertEquals(-1L, logger.getLastBargeInCutMs());
    }

    @Test
    public void defaultConstructorSafelyHandlesJvmLogAbsence() {
        LiveTelemetryLogger logger = new LiveTelemetryLogger();
        String line = logger.logTurn(1L, "ON_DEVICE_STEM", "zoe-stem", 5L, 0L, 40L, 90L, 0.0);
        assertTrue(line.contains("turn_id=1"));
        assertTrue(line.contains("route=ON_DEVICE_STEM"));
    }

    @Test
    public void formatAndLogMathSnapshotEmitsUnderMathTagSafely() {
        List<String> tags = new ArrayList<>();
        List<String> lines = new ArrayList<>();
        LiveTelemetryLogger logger = new LiveTelemetryLogger((tag, line) -> {
            tags.add(tag);
            lines.add(line);
        });

        String nullLine = logger.logMathSnapshot(0L, null);
        assertEquals(LiveTelemetryLogger.MATH_TAG, tags.get(0));
        assertEquals(nullLine, lines.get(0));
        assertTrue(nullLine.contains("step=0"));
        assertTrue(nullLine.contains("sister=zoe"));
        assertFalse(nullLine.contains("\u2014"));

        ZoeGuidedVisionMathEngine.FrameStepSnapshot snap = new ZoeGuidedVisionMathEngine.FrameStepSnapshot(
                5000L, 0.72f, 0.28f, 0.94f, 0.06f, 0.12f, false, "safe",
                1.40f, 714L, 32.0f,
                new ZoeGuidedVisionMathEngine.NormalizedBox(0.45f, 0.52f, 0.30f, 0.25f),
                0.85f, 0.04f, 5, 0.25f, 42L, "mono\n\u2014audit");
        String out = logger.logMathSnapshot(15L, snap);
        assertEquals(2, tags.size());
        assertEquals(LiveTelemetryLogger.MATH_TAG, tags.get(1));
        assertTrue(out.contains("step=15"));
        assertTrue(out.contains("sister=mono_-audit"));
        assertTrue(out.contains("vis=0.720"));
        assertTrue(out.contains("aud=0.280"));
        assertTrue(out.contains("analyze_ms=714"));
        assertTrue(out.contains("step_us=42"));
        assertFalse(out.contains("\n"));
        assertFalse(out.contains("\u2014"));
    }
}
