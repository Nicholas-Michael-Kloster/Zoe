package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public class LiveSessionLogicTest {
    @Test
    public void silenceAndNoMatchSilentlyRearmWithoutKillingLiveCall() {
        LiveSessionLogic.ErrorPolicy p7 = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_NO_MATCH);
        LiveSessionLogic.ErrorPolicy p6 = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_SPEECH_TIMEOUT);
        assertEquals(LiveSessionLogic.RecoveryAction.SILENT_REARM, p7.action);
        assertEquals(LiveSessionLogic.RecoveryAction.SILENT_REARM, p6.action);
        assertTrue(p7.delayMs >= 200L);
        assertEquals("", p7.userMessage);
    }

    @Test
    public void busyAndClientErrorsResetRecognizerCleanlyAndPermissionIsFatal() {
        assertEquals(LiveSessionLogic.RecoveryAction.RESET_AND_RETRY,
                LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_RECOGNIZER_BUSY).action);
        assertEquals(LiveSessionLogic.RecoveryAction.RESET_AND_RETRY,
                LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_CLIENT).action);
        assertEquals(LiveSessionLogic.RecoveryAction.FALLBACK_RECOGNIZER,
                LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_LANGUAGE_UNAVAILABLE).action);
        LiveSessionLogic.ErrorPolicy perm = LiveSessionLogic.classifySpeechError(LiveSessionLogic.ERR_INSUFFICIENT_PERMISSIONS);
        assertEquals(LiveSessionLogic.RecoveryAction.FATAL_PERMISSION, perm.action);
        assertTrue(perm.userMessage.contains("Microphone permission"));
    }

    @Test
    public void sanitizeForSpeechRemovesMarkdownAndUrlsCleanly() {
        String cleaned = LiveSessionLogic.sanitizeForSpeech(
                "## Hello!\n- **Zoe** sees `bright blue` sky — visit https://example.com/test now.");
        assertFalse(cleaned.contains("**"));
        assertFalse(cleaned.contains("`"));
        assertFalse(cleaned.contains("##"));
        assertFalse(cleaned.contains("https://"));
        assertTrue(cleaned.contains("Hello!"));
        assertTrue(cleaned.contains("Zoe sees bright blue sky"));
    }

    @Test
    public void sentenceStreamingExtractsCompletedSentencesIncrementally() {
        String s1 = "I see a coffee mug on your desk. It looks warm and ";
        LiveSessionLogic.SentenceBatch b1 = LiveSessionLogic.extractReadySentences(s1, 0);
        assertEquals(1, b1.sentences.size());
        assertEquals("I see a coffee mug on your desk.", b1.sentences.get(0));

        String s2 = s1 + "cozy! Want me to read the label?";
        LiveSessionLogic.SentenceBatch b2 = LiveSessionLogic.extractReadySentences(s2, b1.nextOffset);
        assertEquals(1, b2.sentences.size());
        assertEquals("It looks warm and cozy!", b2.sentences.get(0));

        String rem = LiveSessionLogic.extractRemainder(s2, b2.nextOffset);
        assertEquals("Want me to read the label?", rem);
    }

    @Test
    public void liveVoicePromptFusesSimultaneousCameraSight() {
        String prompt = LiveSessionLogic.buildLiveVoicePrompt(
                "What am I holding?",
                "Labels: Mug (92%), Coffee (84%). Visible text: \"ZOE LAB\".");
        assertTrue(prompt.contains("Live camera currently sees"));
        assertTrue(prompt.contains("ZOE LAB"));
        assertTrue(prompt.contains("What am I holding?"));
        assertTrue(LiveSessionLogic.isLikelyCameraQuestion("What am I holding?"));
    }

    @Test
    public void wakeWordHandlesZoeyAndDiacriticVariants() {
        assertTrue(WakeWordDetector.isHiZoeTrigger("Hi Zoë, what's on my desk?"));
        assertEquals("what's on my desk?", WakeWordDetector.stripWakePrefix("Hi Zoë, what's on my desk?"));
        assertTrue(WakeWordDetector.isHiZoeTrigger("Hey Zoey"));
        assertTrue(WakeWordDetector.isHiZoeTrigger("Zoe"));
        assertFalse(WakeWordDetector.isHiZoeTrigger("Let's check the weather"));
    }

    @Test
    public void sentenceStreamingProtectsAbbreviationsAndBrainEvaluatesExactMathAndUnits() {
        String s = "Dr. Haeckel drew Fig. 12 at 3.14 mm scale. Look closely now! ";
        LiveSessionLogic.SentenceBatch batch = LiveSessionLogic.extractReadySentences(s, 0);
        assertEquals(2, batch.sentences.size());
        assertEquals("Dr. Haeckel drew Fig. 12 at 3.14 mm scale.", batch.sentences.get(0));
        assertEquals("Look closely now!", batch.sentences.get(1));

        // Deterministic exact math, unit conversion & local device clock (<2ms offline!)
        ZoeBrainEngine brain = new ZoeBrainEngine(null);
        ZoeBrainEngine.BrainReply pct = brain.respond("What is 18% of 245?");
        assertEquals("exact_math", pct.mode);
        assertTrue(pct.reply.contains("44.1"));

        ZoeBrainEngine.BrainReply expr = brain.respond("2^10 + 512");
        assertEquals("exact_math", expr.mode);
        assertTrue(expr.reply.contains("1536"));

        ZoeBrainEngine.BrainReply sq = brain.respond("square root of 144");
        assertEquals("exact_math", sq.mode);
        assertTrue(sq.reply.contains("12"));

        ZoeBrainEngine.BrainReply temp = brain.respond("convert 72 F to C");
        assertEquals("unit_conversion", temp.mode);
        assertTrue(temp.reply.contains("22.222222"));

        ZoeBrainEngine.BrainReply dist = brain.respond("10 km to miles");
        assertEquals("unit_conversion", dist.mode);
        assertTrue(dist.reply.contains("6.213712"));

        ZoeBrainEngine.BrainReply clk = brain.respond("What time is it?");
        assertEquals("local_clock", clk.mode);
        assertTrue(clk.reply.contains("local device clock"));
    }

    @Test
    public void liveTtsPipelineStreamsClausesSkipsUnreachableKokoroAndSharesVoice() throws Exception {
        AtomicInteger kokoroCalls = new AtomicInteger(0);
        List<String> spoken = Collections.synchronizedList(new ArrayList<>());
        CountDownLatch twoSegments = new CountDownLatch(2);

        LiveTtsPipeline.KokoroFetcher countingKokoro = (endpoint, text, voice) -> {
            kokoroCalls.incrementAndGet();
            return null;
        };
        LiveTtsPipeline.SpeechPlayer recordingPlayer = new LiveTtsPipeline.SpeechPlayer() {
            @Override
            public void playWavBlocking(byte[] wavBytes, long generationId, AtomicLong currentGeneration) {
            }

            @Override
            public void playNativeBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration) {
                spoken.add(text);
                twoSegments.countDown();
            }

            @Override
            public void stop() {
            }
        };

        LiveTtsPipeline pipeline = new LiveTtsPipeline(countingKokoro, recordingPlayer);
        try {
            pipeline.setKokoroReachable(false);
            assertFalse(pipeline.isKokoroReachableHint());

            int[] offset = {0};
            String chunk1 = "I can see the cobalt mug on the left side of your desk,";
            int firstCount = pipeline.enqueueStreamingDelta(chunk1, offset, "lumen");
            assertEquals(1, firstCount);
            assertEquals(chunk1.length(), offset[0]);

            String chunk2 = chunk1 + " and your notebook is right beside it.";
            int secondCount = pipeline.enqueueStreamingDelta(chunk2, offset, "lumen");
            assertEquals(1, secondCount);
            assertEquals(chunk2.length(), offset[0]);

            assertTrue(twoSegments.await(2, TimeUnit.SECONDS));
            assertEquals(0, kokoroCalls.get());
            assertEquals("I can see the cobalt mug on the left side of your desk,", spoken.get(0));
            assertEquals("and your notebook is right beside it.", spoken.get(1));

            pipeline.setKokoroReachable(true);
            assertTrue(pipeline.isKokoroReachableHint());
        } finally {
            pipeline.shutdown();
        }

        LiveTtsPipeline defaultPipeline = new LiveTtsPipeline();
        ZoeNativeVoice shared = new ZoeNativeVoice();
        try {
            defaultPipeline.setSharedNativeVoice(shared);
            assertTrue(defaultPipeline.hasSharedNativeVoice());
            defaultPipeline.setCommunicationMode(true);
            assertTrue(shared.isCommunicationMode());
            defaultPipeline.flushAndInterrupt();
            assertEquals(0, defaultPipeline.getQueuedCount());
        } finally {
            defaultPipeline.shutdown();
            shared.close();
        }
    }

    @Test
    public void nativeVoiceChunksFullSentencesWithoutTruncationAndStopsCleanly() throws Exception {
        String longReply = "I see a bright blue ceramic mug on your wooden desk right next to the open notebook. "
                + "The printed heading at the top of the page says Optical Calibration Notes, "
                + "and there is a silver fountain pen resting parallel to the spine of the notebook.";
        assertTrue(longReply.length() > 220);

        List<String> chunks = ZoeNativeVoice.chunkTextForPlayback(longReply, ZoeNativeVoice.MAX_SPEECH_CHUNK_CHARS);
        assertTrue(chunks.size() >= 3);
        StringBuilder rejoined = new StringBuilder();
        for (String c : chunks) {
            assertFalse(c.isEmpty());
            assertTrue(c.length() <= ZoeNativeVoice.MAX_SPEECH_CHUNK_CHARS);
            if (rejoined.length() > 0) rejoined.append(' ');
            rejoined.append(c);
        }
        assertEquals(longReply, rejoined.toString());

        // Decimals stay intact when chunking
        List<String> decimalChunks = ZoeNativeVoice.chunkTextForPlayback(
                "Measured 3.14159 volts across the primary rail while holding steady on the bench.", 48);
        boolean foundDecimal = false;
        for (String c : decimalChunks) {
            if (c.contains("3.14159")) {
                foundDecimal = true;
            }
        }
        assertTrue(foundDecimal);

        ZoeNativeVoice voice = new ZoeNativeVoice();
        CountDownLatch done = new CountDownLatch(1);
        voice.speak(longReply, "zoe", done::countDown);
        voice.stop();
        assertTrue(done.await(3, TimeUnit.SECONDS));
        voice.close();
    }

    @Test
    public void liveViewErgonomicsRescuesExpandedPartialsAndCatchesBlindHallucinations() {
        // 2-word and >= 5-char utterances rescued up to 6,000 ms window
        assertTrue(LiveViewErgonomics.shouldRescuePartialTranscript("hi zoe", 1000L, 6500L));
        assertTrue(LiveViewErgonomics.shouldRescuePartialTranscript("read this", 1000L, 7000L));
        assertTrue(LiveViewErgonomics.shouldRescuePartialTranscript("hello", 1000L, 4000L));

        // Reject fillers, single short noise words, and > 6,000 ms stale partials
        assertFalse(LiveViewErgonomics.shouldRescuePartialTranscript("ummmm", 1000L, 2000L));
        assertFalse(LiveViewErgonomics.shouldRescuePartialTranscript("uh hmm", 1000L, 2000L));
        assertFalse(LiveViewErgonomics.shouldRescuePartialTranscript("the", 1000L, 2000L));
        assertFalse(LiveViewErgonomics.shouldRescuePartialTranscript("read this", 1000L, 7001L));

        // Tightened blind / generic hallucination detection
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "I am unable to view images right now.", "what is on the table?", true));
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "It looks like there is no image attached to your prompt.", "describe this", true));
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "As a text-only model, I have no camera input.", "read that", true));
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "Hello! How may I assist you today?", "identify this object", true));
        assertFalse(LiveViewErgonomics.isBlindOrGenericHallucination(
                "I see a silver pen next to your notebook.", "identify this object", true));
        assertFalse(LiveViewErgonomics.isBlindOrGenericHallucination(
                "I am unable to view images.", "what is on the table?", false));
    }
}
