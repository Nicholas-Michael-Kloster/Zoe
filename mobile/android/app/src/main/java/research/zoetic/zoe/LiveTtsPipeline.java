package research.zoetic.zoe;

import android.os.Looper;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Streaming Sentence-Chunked TTS Pipeline with Kokoro-82M ({@code :8766}),
 * {@link ZoeNativeVoice} / Android TTS fallback, and instant barge-in cancellation.
 *
 * Pure-Java + Android audio design (zero {@code R.*}, zero {@code Activity}/{@code View}
 * references) supporting deterministic JVM unit testing via injectable audio/HTTP hooks.
 */
public final class LiveTtsPipeline {

    public interface KokoroFetcher {
        byte[] fetchWav(String kokoroEndpoint, String text, String kokoroVoice) throws IOException;
    }

    public interface SpeechPlayer {
        void playWavBlocking(byte[] wavBytes, long generationId, AtomicLong currentGeneration) throws Exception;

        void playNativeBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration)
                throws Exception;

        void stop();

        default void setCommunicationMode(boolean enabled) {
        }

        default void shutdown() {
            stop();
        }
    }

    public interface FallbackSpeaker {
        /**
         * Optional platform fallback (e.g., Android TextToSpeech).
         * Returns {@code true} if handled, {@code false} to delegate to {@link ZoeNativeVoice}.
         */
        boolean speakBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration);

        void stop();
    }

    public interface Listener {
        default void onSpeakingStarted(String sisterKey) {
        }

        default void onSentenceStarted(String sentence, String sisterKey, int remainingInQueue) {
        }

        default void onSpeakingFinished() {
        }

        default void onError(String message) {
        }
    }

    private static final class QueuedUtterance {
        final String text;
        final String sisterKey;
        final long generationId;

        QueuedUtterance(String text, String sisterKey, long generationId) {
            this.text = text;
            this.sisterKey = sisterKey;
            this.generationId = generationId;
        }
    }

    private final KokoroFetcher kokoroFetcher;
    private final SpeechPlayer speechPlayer;
    private volatile FallbackSpeaker fallbackSpeaker;
    private volatile Listener listener;

    private final BlockingDeque<QueuedUtterance> queue = new LinkedBlockingDeque<>();
    private final AtomicLong generation = new AtomicLong(1L);
    private final AtomicBoolean speaking = new AtomicBoolean(false);
    private final AtomicBoolean isShutDown = new AtomicBoolean(false);
    private final ExecutorService worker;
    private final ExecutorService interruptExecutor;

    private volatile boolean kokoroEnabled = true;
    private volatile boolean kokoroReachableHint = true;
    private volatile boolean preferNativeOnly = false;
    private volatile String kokoroEndpoint = ElizaGemClient.DEFAULT_KOKORO_ENDPOINT;
    private volatile long kokoroBackoffUntilMs = 0L;
    private volatile long activePlayGen = 0L;

    public LiveTtsPipeline() {
        this(new DefaultKokoroFetcher(), new DefaultNativeSpeechPlayer());
    }

    public LiveTtsPipeline(KokoroFetcher kokoroFetcher, SpeechPlayer speechPlayer) {
        this.kokoroFetcher = kokoroFetcher == null ? new DefaultKokoroFetcher() : kokoroFetcher;
        this.speechPlayer = speechPlayer == null ? new DefaultNativeSpeechPlayer() : speechPlayer;
        this.interruptExecutor = Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r, "zoe-tts-interrupt");
            t.setDaemon(true);
            return t;
        });
        this.worker = Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r, "zoe-live-tts-pipeline");
            t.setDaemon(true);
            return t;
        });
        this.worker.execute(this::drainLoop);
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    public void setFallbackSpeaker(FallbackSpeaker fallbackSpeaker) {
        this.fallbackSpeaker = fallbackSpeaker;
    }

    public void setSharedNativeVoice(ZoeNativeVoice shared) {
        if (speechPlayer instanceof DefaultNativeSpeechPlayer) {
            ((DefaultNativeSpeechPlayer) speechPlayer).setSharedNativeVoice(shared);
        }
    }

    boolean hasSharedNativeVoice() {
        return speechPlayer instanceof DefaultNativeSpeechPlayer
                && ((DefaultNativeSpeechPlayer) speechPlayer).hasSharedVoice();
    }

    public void setKokoroEnabled(boolean enabled) {
        this.kokoroEnabled = enabled;
    }

    public boolean isKokoroEnabled() {
        return kokoroEnabled;
    }

    public void setKokoroReachable(boolean reachable) {
        this.kokoroReachableHint = reachable;
        if (reachable) {
            this.kokoroBackoffUntilMs = 0L;
        }
    }

    public boolean isKokoroReachableHint() {
        return kokoroReachableHint;
    }

    public void setPreferNativeOnly(boolean preferNativeOnly) {
        this.preferNativeOnly = preferNativeOnly;
    }

    public void setCommunicationMode(boolean enabled) {
        speechPlayer.setCommunicationMode(enabled);
    }

    public void setKokoroEndpoint(String endpoint) {
        if (endpoint == null || endpoint.trim().isEmpty()) {
            this.kokoroEndpoint = ElizaGemClient.DEFAULT_KOKORO_ENDPOINT;
        } else {
            this.kokoroEndpoint = ElizaGemClient.validateLoopbackEndpoint(endpoint);
        }
    }

    public void resetKokoroBackoff() {
        this.kokoroBackoffUntilMs = 0L;
    }

    public boolean isSpeaking() {
        return speaking.get();
    }

    public int getQueuedCount() {
        return queue.size();
    }

    public long getCurrentGeneration() {
        return generation.get();
    }

    public boolean isShutdown() {
        return isShutDown.get();
    }

    /**
     * Splits prose into clean spoken sentences at {@code .}, {@code !}, {@code ?}, or newline
     * boundaries while preserving abbreviations ({@code Dr.}, {@code U.S.}) and decimals ({@code 3.14}).
     */
    public static List<String> splitSentences(String rawText) {
        List<String> out = new ArrayList<>();
        if (rawText == null || rawText.trim().isEmpty()) {
            return out;
        }
        String sanitizedFull = rawText.replace(" \u2014 ", ", ").replace("\u2014", ", ");
        LiveSessionLogic.SentenceBatch batch = LiveSessionLogic.extractReadySentences(sanitizedFull, 0);
        for (String s : batch.sentences) {
            String clean = cleanForSpeech(s);
            if (!clean.isEmpty()) {
                out.add(clean);
            }
        }
        String tail = LiveSessionLogic.extractRemainder(sanitizedFull, batch.nextOffset);
        String cleanTail = cleanForSpeech(tail);
        if (!cleanTail.isEmpty()) {
            out.add(cleanTail);
        }
        return out;
    }

    /**
     * Splits {@code fullText} at sentence boundaries and enqueues every sentence sequentially
     * under the current generation token.
     */
    public int enqueueText(String fullText, String sisterKey) {
        if (isShutDown.get() || fullText == null || fullText.trim().isEmpty()) {
            return 0;
        }
        List<String> parts = splitSentences(fullText);
        int count = 0;
        for (String sentence : parts) {
            if (enqueueSentence(sentence, sisterKey)) {
                count++;
            }
        }
        return count;
    }

    /**
     * Incrementally extracts completed clauses/sentences from a streaming response buffer starting
     * at {@code consumedOffset[0]} and enqueues each ready segment immediately for low-latency TTFA.
     */
    public int enqueueStreamingDelta(String accumulatedText, int[] consumedOffset, String sisterKey) {
        if (isShutDown.get() || accumulatedText == null || accumulatedText.isEmpty()
                || consumedOffset == null || consumedOffset.length == 0) {
            return 0;
        }
        LiveSessionLogic.SentenceBatch batch =
                LiveSessionLogic.extractReadyClauses(accumulatedText, consumedOffset[0]);
        consumedOffset[0] = batch.nextOffset;
        int enqueued = 0;
        for (String sentence : batch.sentences) {
            if (enqueueSentence(sentence, sisterKey)) {
                enqueued++;
            }
        }
        return enqueued;
    }

    /**
     * Enqueues a single pre-chunked sentence (e.g., from SSE {@code event: sentence}).
     */
    public boolean enqueueSentence(String sentence, String sisterKey) {
        if (isShutDown.get()) {
            return false;
        }
        String clean = cleanForSpeech(sentence);
        if (clean.isEmpty()) {
            return false;
        }
        String canonicalSister = SisterRegistry.resolveOrDefault(sisterKey).key;
        long gen = generation.get();
        return queue.offer(new QueuedUtterance(clean, canonicalSister, gen));
    }

    private static boolean isMainThread() {
        try {
            Looper main = Looper.getMainLooper();
            return main != null && Looper.myLooper() == main;
        } catch (Throwable ignored) {
            return false;
        }
    }

    /**
     * Instant hardware AEC barge-in cancellation: bumps generation token, clears all queued
     * sentences, and stops active AudioTrack / TTS playback immediately without blocking UI callers.
     */
    public void flushAndInterrupt() {
        final long newGen = generation.incrementAndGet();
        queue.clear();
        if (speaking.compareAndSet(true, false)) {
            Listener l = listener;
            if (l != null) {
                l.onSpeakingFinished();
            }
        }
        if (isMainThread() && !isShutDown.get()) {
            try {
                interruptExecutor.execute(() -> {
                    long playingGen = activePlayGen;
                    if (playingGen == 0L || playingGen >= newGen) {
                        return;
                    }
                    stopPlayersQuietly();
                });
                return;
            } catch (RejectedExecutionException ignored) {
            }
        }
        stopPlayersQuietly();
    }

    private void stopPlayersQuietly() {
        try {
            speechPlayer.stop();
        } catch (Throwable ignored) {
        }
        FallbackSpeaker fb = fallbackSpeaker;
        if (fb != null) {
            try {
                fb.stop();
            } catch (Throwable ignored) {
            }
        }
    }

    /**
     * Stops active playback, clears pending sentences, and shuts down the worker executor.
     * Safe to invoke from {@code Activity.onDestroy()}.
     */
    public void shutdown() {
        if (isShutDown.compareAndSet(false, true)) {
            flushAndInterrupt();
            worker.shutdownNow();
            interruptExecutor.shutdown();
            try {
                speechPlayer.shutdown();
            } catch (Throwable ignored) {
            }
        }
    }

    private void drainLoop() {
        while (!isShutDown.get() && !Thread.currentThread().isInterrupted()) {
            QueuedUtterance item;
            try {
                item = queue.take();
            } catch (InterruptedException ignored) {
                if (isShutDown.get()) {
                    break;
                }
                continue;
            }
            if (isShutDown.get()) {
                break;
            }
            if (item.generationId != generation.get()) {
                continue;
            }

            boolean wasIdle = speaking.compareAndSet(false, true);
            Listener l = listener;
            if (wasIdle && l != null) {
                l.onSpeakingStarted(item.sisterKey);
            }
            if (l != null) {
                l.onSentenceStarted(item.text, item.sisterKey, queue.size());
            }

            try {
                playUtterance(item);
            } catch (Throwable err) {
                if (item.generationId == generation.get() && l != null) {
                    l.onError(err.getMessage() == null ? "TTS playback error" : err.getMessage());
                }
            }

            if (queue.isEmpty() || item.generationId != generation.get()) {
                if (speaking.compareAndSet(true, false) && l != null) {
                    l.onSpeakingFinished();
                }
            }
        }
        if (speaking.compareAndSet(true, false)) {
            Listener l = listener;
            if (l != null) {
                l.onSpeakingFinished();
            }
        }
    }

    private void playUtterance(QueuedUtterance item) throws Exception {
        if (item.generationId != generation.get() || isShutDown.get()) {
            return;
        }
        String kokoroVoice = VisionChatClient.kokoroVoiceForSister(item.sisterKey);
        boolean tryKokoro = kokoroEnabled
                && !preferNativeOnly
                && kokoroReachableHint
                && !"zoe-native".equals(kokoroVoice)
                && System.currentTimeMillis() >= kokoroBackoffUntilMs;

        activePlayGen = item.generationId;
        try {
            if (tryKokoro) {
                try {
                    byte[] wav = kokoroFetcher.fetchWav(kokoroEndpoint, item.text, kokoroVoice);
                    if (item.generationId != generation.get() || isShutDown.get()) {
                        return;
                    }
                    if (wav != null && wav.length >= 44) {
                        speechPlayer.playWavBlocking(wav, item.generationId, generation);
                        return;
                    }
                } catch (IOException ignored) {
                    kokoroBackoffUntilMs = System.currentTimeMillis() + 10_000L;
                }
            }

            if (item.generationId != generation.get() || isShutDown.get()) {
                return;
            }
            FallbackSpeaker fb = fallbackSpeaker;
            if (!preferNativeOnly && fb != null) {
                if (fb.speakBlocking(item.text, item.sisterKey, item.generationId, generation)) {
                    return;
                }
            }

            if (item.generationId != generation.get() || isShutDown.get()) {
                return;
            }
            speechPlayer.playNativeBlocking(item.text, item.sisterKey, item.generationId, generation);
        } finally {
            activePlayGen = 0L;
        }
    }

    private static String cleanForSpeech(String raw) {
        if (raw == null) {
            return "";
        }
        String s = LiveSessionLogic.sanitizeForSpeech(raw);
        return s.replace(" \u2014 ", ", ").replace("\u2014", ", ").trim();
    }

    private static final class DefaultKokoroFetcher implements KokoroFetcher {
        private final ElizaGemClient client = new ElizaGemClient();

        @Override
        public byte[] fetchWav(String kokoroEndpoint, String text, String kokoroVoice) throws IOException {
            return client.fetchKokoroPerformWav(kokoroEndpoint, text, kokoroVoice);
        }
    }

    private static final class DefaultNativeSpeechPlayer implements SpeechPlayer {
        private volatile ZoeNativeVoice sharedVoice;
        private ZoeNativeVoice ownedVoice;
        private volatile boolean communicationMode;
        private volatile CountDownLatch activeLatch;

        synchronized void setSharedNativeVoice(ZoeNativeVoice shared) {
            this.sharedVoice = shared;
            if (shared != null) {
                shared.setCommunicationMode(communicationMode);
                if (ownedVoice != null && ownedVoice != shared) {
                    ownedVoice.close();
                    ownedVoice = null;
                }
            }
        }

        boolean hasSharedVoice() {
            return sharedVoice != null;
        }

        private synchronized ZoeNativeVoice voiceOrCreate() {
            if (sharedVoice != null) {
                return sharedVoice;
            }
            if (ownedVoice == null) {
                ownedVoice = new ZoeNativeVoice();
                ownedVoice.setCommunicationMode(communicationMode);
            }
            return ownedVoice;
        }

        @Override
        public void playWavBlocking(byte[] wavBytes, long generationId, AtomicLong currentGeneration)
                throws InterruptedException {
            if (generationId != currentGeneration.get()) {
                return;
            }
            ZoeNativeVoice voice = voiceOrCreate();
            CountDownLatch latch = new CountDownLatch(1);
            activeLatch = latch;
            voice.playWavBytes(wavBytes, latch::countDown);
            awaitPlayback(voice, latch, generationId, currentGeneration);
        }

        @Override
        public void playNativeBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration)
                throws InterruptedException {
            if (generationId != currentGeneration.get()) {
                return;
            }
            ZoeNativeVoice voice = voiceOrCreate();
            CountDownLatch latch = new CountDownLatch(1);
            activeLatch = latch;
            voice.speak(text, sisterKey, latch::countDown);
            awaitPlayback(voice, latch, generationId, currentGeneration);
        }

        private void awaitPlayback(ZoeNativeVoice voice, CountDownLatch latch, long generationId,
                                   AtomicLong currentGeneration) throws InterruptedException {
            while (!latch.await(60L, TimeUnit.MILLISECONDS)) {
                if (generationId != currentGeneration.get()) {
                    voice.stop();
                    latch.countDown();
                    break;
                }
            }
        }

        @Override
        public void setCommunicationMode(boolean enabled) {
            this.communicationMode = enabled;
            ZoeNativeVoice shared = sharedVoice;
            if (shared != null) {
                shared.setCommunicationMode(enabled);
            }
            ZoeNativeVoice owned = ownedVoice;
            if (owned != null) {
                owned.setCommunicationMode(enabled);
            }
        }

        @Override
        public void stop() {
            ZoeNativeVoice shared = sharedVoice;
            if (shared != null) {
                shared.stop();
            }
            ZoeNativeVoice owned = ownedVoice;
            if (owned != null) {
                owned.stop();
            }
            CountDownLatch latch = activeLatch;
            if (latch != null) {
                latch.countDown();
            }
        }

        @Override
        public void shutdown() {
            stop();
            synchronized (this) {
                if (ownedVoice != null) {
                    ownedVoice.close();
                    ownedVoice = null;
                }
            }
        }
    }
}
