package research.zoetic.zoe;

import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.os.Looper;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/**
 * Zoe & 9 Sisters (+ Clara) First-Principles On-Device Native Voice Synthesizer
 * (zero PyTorch, zero cloud APIs).
 *
 * Ports Rosenberg-Klatt glottal excitation + 3-formant vocal tract resonator cascade
 * with per-persona F0, pitch contour, speaking rate, formant scaling, bandwidths, EQ curves,
 * and FX presets straight to Android `AudioTrack` at 44.1 kHz PCM.
 */
final class ZoeNativeVoice {
    static final int SAMPLE_RATE = 44_100;

    static final class SisterVoiceProfile {
        final String key;
        final int baseF0;
        final int pitchHz;
        final int ratePct;
        final double f1Scale;
        final double f2Scale;
        final double bwScale;
        final double openQuotient;
        final double breathiness;
        final double vibratoHz;
        final String eqCurve;
        final String fxPreset;

        SisterVoiceProfile(
                String key,
                int baseF0,
                int pitchHz,
                int ratePct,
                double f1Scale,
                double f2Scale,
                double bwScale,
                double openQuotient,
                double breathiness,
                double vibratoHz,
                String eqCurve,
                String fxPreset) {
            this.key = key == null || key.isEmpty() ? "zoe" : key;
            this.baseF0 = baseF0;
            this.pitchHz = pitchHz;
            this.ratePct = ratePct;
            this.f1Scale = f1Scale;
            this.f2Scale = f2Scale;
            this.bwScale = bwScale;
            this.openQuotient = openQuotient;
            this.breathiness = breathiness;
            this.vibratoHz = vibratoHz;
            this.eqCurve = eqCurve == null ? "velvet_studio" : eqCurve;
            this.fxPreset = fxPreset == null ? "zoe_3d_master" : fxPreset;
        }
    }

    private static final class FormantFrame {
        final double f1;
        final double f2;
        final double f3;
        final double durSec;
        final double pitchHz;
        final boolean voiced;
        final boolean fricative;

        FormantFrame(double f1, double f2, double f3, double durSec, double pitchHz, boolean voiced, boolean fricative) {
            this.f1 = f1;
            this.f2 = f2;
            this.f3 = f3;
            this.durSec = durSec;
            this.pitchHz = pitchHz;
            this.voiced = voiced;
            this.fricative = fricative;
        }
    }

    static final int MAX_SPEECH_CHUNK_CHARS = 110;

    private final ExecutorService executor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "zoe-native-voice");
        t.setDaemon(true);
        return t;
    });
    private final ExecutorService stopExecutor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "zoe-native-voice-stop");
        t.setDaemon(true);
        return t;
    });
    private final AtomicLong speechGen = new AtomicLong(0L);
    private final AtomicBoolean closed = new AtomicBoolean(false);
    private final AtomicReference<AudioTrack> activeTrackRef = new AtomicReference<>();
    private final AtomicReference<CountDownLatch> activeWaitLatchRef = new AtomicReference<>();
    private volatile boolean communicationMode;

    void setCommunicationMode(boolean enabled) {
        this.communicationMode = enabled;
    }

    boolean isCommunicationMode() {
        return communicationMode;
    }

    static int audioUsageForMode(boolean inCommunicationMode) {
        return inCommunicationMode
                ? AudioAttributes.USAGE_VOICE_COMMUNICATION
                : AudioAttributes.USAGE_ASSISTANT;
    }

    static SisterVoiceProfile fromSpec(SisterRegistry.SisterSpec spec) {
        SisterRegistry.SisterSpec resolved = spec == null ? SisterRegistry.defaultSister() : spec;
        SisterRegistry.VoiceProfile vp = resolved.voice;
        return new SisterVoiceProfile(
                resolved.key,
                vp.baseF0,
                vp.pitchHz,
                vp.ratePct,
                vp.f1Scale,
                vp.f2Scale,
                vp.bwScale,
                vp.openQuotient,
                vp.breathiness,
                vp.vibratoHz,
                vp.eqCurve,
                vp.fxPreset);
    }

    static SisterVoiceProfile profileFor(String sisterQuery) {
        return fromSpec(SisterRegistry.resolveOrDefault(sisterQuery));
    }

    static float androidTtsPitch(SisterRegistry.SisterSpec spec) {
        SisterRegistry.SisterSpec resolved = spec == null ? SisterRegistry.defaultSister() : spec;
        float raw = 1.02f + (resolved.voice.pitchHz * 0.035f) + ((resolved.voice.baseF0 - 205) / 240.0f);
        return Math.max(0.76f, Math.min(1.30f, raw));
    }

    static float androidTtsRate(SisterRegistry.SisterSpec spec) {
        SisterRegistry.SisterSpec resolved = spec == null ? SisterRegistry.defaultSister() : spec;
        float raw = 1.02f * (1.0f + (resolved.voice.ratePct / 100.0f));
        return Math.max(0.76f, Math.min(1.30f, raw));
    }

    void speak(String text, Runnable onDone) {
        speak(text, "zoe", onDone);
    }

    void speak(String text, String sisterKey, Runnable onDone) {
        speak(text, profileFor(sisterKey), onDone);
    }

    void speak(String text, SisterVoiceProfile profile, Runnable onDone) {
        final String clean = text == null ? "" : text.trim();
        if (clean.isEmpty() || closed.get()) {
            runOnDone(onDone);
            return;
        }
        final SisterVoiceProfile activeProfile = profile == null ? profileFor("zoe") : profile;
        final List<String> chunks = chunkTextForPlayback(clean, MAX_SPEECH_CHUNK_CHARS);
        if (chunks.isEmpty()) {
            runOnDone(onDone);
            return;
        }
        final long myGen = nextGeneration();
        try {
            executor.execute(() -> {
                try {
                    for (String chunk : chunks) {
                        if (closed.get() || myGen != speechGen.get() || Thread.currentThread().isInterrupted()) {
                            return;
                        }
                        short[] pcm = synthesizeSpeech(chunk, activeProfile);
                        if (closed.get() || myGen != speechGen.get() || Thread.currentThread().isInterrupted()) {
                            return;
                        }
                        playPcmChunk(pcm, SAMPLE_RATE, AudioFormat.CHANNEL_OUT_MONO, myGen);
                    }
                } finally {
                    runOnDone(onDone);
                }
            });
        } catch (RejectedExecutionException ignored) {
            runOnDone(onDone);
        }
    }

    static List<String> chunkTextForPlayback(String text, int maxChunkChars) {
        List<String> out = new ArrayList<>();
        if (text == null) {
            return out;
        }
        String clean = text.trim().replaceAll("\\s+", " ");
        if (clean.isEmpty()) {
            return out;
        }
        int limit = Math.max(24, maxChunkChars);
        int len = clean.length();
        int offset = 0;
        int minSplit = Math.min(20, limit / 3);
        while (offset < len) {
            while (offset < len && clean.charAt(offset) == ' ') {
                offset++;
            }
            if (offset >= len) {
                break;
            }
            int remaining = len - offset;
            if (remaining <= limit) {
                out.add(clean.substring(offset).trim());
                break;
            }
            int windowEnd = offset + limit;
            int splitAt = -1;
            // 1. Prefer sentence boundary
            for (int i = windowEnd - 1; i >= offset + minSplit; i--) {
                char c = clean.charAt(i);
                if (c == '.' || c == '!' || c == '?') {
                    boolean nextSpaceOrEnd = (i + 1 >= len) || Character.isWhitespace(clean.charAt(i + 1));
                    boolean decimal = c == '.' && i > offset && Character.isDigit(clean.charAt(i - 1))
                            && i + 1 < len && Character.isDigit(clean.charAt(i + 1));
                    if (nextSpaceOrEnd && !decimal) {
                        splitAt = i + 1;
                        break;
                    }
                }
            }
            // 2. Fallback to clause boundary
            if (splitAt < 0) {
                for (int i = windowEnd - 1; i >= offset + minSplit; i--) {
                    char c = clean.charAt(i);
                    if (c == ',' || c == ';' || c == ':') {
                        boolean numericComma = c == ',' && i > offset && Character.isDigit(clean.charAt(i - 1))
                                && i + 1 < len && Character.isDigit(clean.charAt(i + 1));
                        if (!numericComma) {
                            splitAt = i + 1;
                            break;
                        }
                    }
                }
            }
            // 3. Fallback to word boundary
            if (splitAt < 0) {
                for (int i = windowEnd; i > offset; i--) {
                    if (i < len && Character.isWhitespace(clean.charAt(i))) {
                        splitAt = i;
                        break;
                    }
                }
            }
            // 4. Hard cut only if a single word exceeds limit
            if (splitAt <= offset) {
                splitAt = windowEnd;
            }
            String piece = clean.substring(offset, splitAt).trim();
            if (!piece.isEmpty()) {
                out.add(piece);
            }
            offset = splitAt;
        }
        return out;
    }

    void singZoe(Runnable onDone) {
        if (closed.get()) {
            runOnDone(onDone);
            return;
        }
        final long myGen = nextGeneration();
        try {
            executor.execute(() -> {
                try {
                    if (closed.get() || myGen != speechGen.get()) {
                        return;
                    }
                    short[] pcm = synthesizeZoeSong();
                    if (closed.get() || myGen != speechGen.get()) {
                        return;
                    }
                    playPcmChunk(pcm, SAMPLE_RATE, AudioFormat.CHANNEL_OUT_MONO, myGen);
                } finally {
                    runOnDone(onDone);
                }
            });
        } catch (RejectedExecutionException ignored) {
            runOnDone(onDone);
        }
    }

    static final class DecodedWav {
        final short[] pcm;
        final int sampleRate;
        final int channels;

        DecodedWav(short[] pcm, int sampleRate, int channels) {
            this.pcm = pcm;
            this.sampleRate = sampleRate;
            this.channels = channels;
        }
    }

    static DecodedWav decodeWav(byte[] wavBytes) {
        if (wavBytes == null || wavBytes.length < 44) {
            return null;
        }
        if (wavBytes[0] != 'R' || wavBytes[1] != 'I' || wavBytes[2] != 'F' || wavBytes[3] != 'F') {
            return null;
        }
        if (wavBytes[8] != 'W' || wavBytes[9] != 'A' || wavBytes[10] != 'V' || wavBytes[11] != 'E') {
            return null;
        }
        int fmtOffset = findChunk(wavBytes, 'f', 'm', 't', ' ');
        if (fmtOffset < 12 || fmtOffset + 24 > wavBytes.length) {
            return null;
        }
        ByteBuffer bb = ByteBuffer.wrap(wavBytes).order(ByteOrder.LITTLE_ENDIAN);
        long fmtSize = bb.getInt(fmtOffset + 4) & 0xFFFFFFFFL;
        if (fmtSize < 16 || fmtOffset + 8L + fmtSize > wavBytes.length) {
            return null;
        }
        int audioFormat = bb.getShort(fmtOffset + 8) & 0xFFFF;
        int channels = bb.getShort(fmtOffset + 10) & 0xFFFF;
        int sampleRate = bb.getInt(fmtOffset + 12);
        int bitsPerSample = bb.getShort(fmtOffset + 22) & 0xFFFF;
        if (audioFormat != 1 || (channels != 1 && channels != 2)
                || bitsPerSample != 16 || sampleRate < 8000 || sampleRate > 96000) {
            return null;
        }
        int dataOffset = findDataChunk(wavBytes);
        if (dataOffset < 12 || dataOffset + 8 > wavBytes.length) {
            return null;
        }
        int rawDataLen = bb.getInt(dataOffset + 4);
        if (rawDataLen < 2) {
            return null;
        }
        int dataLen = Math.min(rawDataLen, wavBytes.length - (dataOffset + 8));
        if (dataLen < 2) {
            return null;
        }
        short[] pcm = new short[dataLen / 2];
        ByteBuffer.wrap(wavBytes, dataOffset + 8, pcm.length * 2)
                .order(ByteOrder.LITTLE_ENDIAN)
                .asShortBuffer()
                .get(pcm);
        return new DecodedWav(pcm, sampleRate, channels);
    }

    void playWavBytes(byte[] wavBytes, Runnable onDone) {
        if (wavBytes == null || wavBytes.length < 44 || closed.get()) {
            runOnDone(onDone);
            return;
        }
        final long myGen = nextGeneration();
        try {
            executor.execute(() -> {
                try {
                    if (closed.get() || myGen != speechGen.get()) {
                        return;
                    }
                    DecodedWav decoded = decodeWav(wavBytes);
                    if (decoded == null || closed.get() || myGen != speechGen.get()) {
                        return;
                    }
                    int mask = decoded.channels == 2
                            ? AudioFormat.CHANNEL_OUT_STEREO
                            : AudioFormat.CHANNEL_OUT_MONO;
                    playPcmChunk(decoded.pcm, decoded.sampleRate, mask, myGen);
                } catch (RuntimeException ignored) {
                } finally {
                    runOnDone(onDone);
                }
            });
        } catch (RejectedExecutionException ignored) {
            runOnDone(onDone);
        }
    }

    static short[] synthesizeSpeech(String text) {
        return synthesizeSpeech(text, "zoe");
    }

    static short[] synthesizeSpeech(String text, String sisterKey) {
        return synthesizeSpeech(text, profileFor(sisterKey));
    }

    static short[] synthesizeSpeech(String text, SisterVoiceProfile profile) {
        SisterVoiceProfile active = profile == null ? profileFor("zoe") : profile;
        List<FormantFrame> frames = textToFrames(text == null ? "" : text, active);
        return renderFrames(frames, false, active);
    }

    static short[] synthesizeZoeSong() {
        // Gentle soprano melody ("Zoe, clear light, always free") in C major pentatonic
        double[] notes = {261.63, 329.63, 392.00, 329.63, 440.00, 392.00, 329.63, 261.63};
        double[][] vowels = {
                {450, 880, 2500},  // OH ("Zo-")
                {290, 2350, 3050}, // IY ("-e")
                {290, 2350, 3050}, // IY ("clear")
                {730, 1180, 2550}, // AA ("light")
                {730, 1180, 2550}, // AA ("al-")
                {550, 1950, 2600}, // EH ("-ways")
                {290, 2350, 3050}, // IY ("free")
                {320, 920, 2400},  // UW (warm resolve)
        };
        List<FormantFrame> frames = new ArrayList<>();
        for (int i = 0; i < notes.length; i++) {
            frames.add(new FormantFrame(vowels[i][0], vowels[i][1], vowels[i][2], 0.28, notes[i], true, false));
        }
        return renderFrames(frames, true, profileFor("zoe"));
    }

    private static List<FormantFrame> textToFrames(String text, SisterVoiceProfile profile) {
        List<FormantFrame> out = new ArrayList<>();
        String low = text.toLowerCase(Locale.ROOT);
        int len = Math.min(low.length(), 1200);
        double f0Center = profile.baseF0 + profile.pitchHz * 2.5;
        double durScale = 1.0 / Math.max(0.70, Math.min(1.35, 1.0 + (profile.ratePct / 100.0)));
        double accDurSec = 0.0;
        for (int i = 0; i < len && accDurSec < 15.0; i++) {
            int prevSize = out.size();
            char c = low.charAt(i);
            double progress = len <= 1 ? 0.0 : (i / (double) (len - 1));
            double pitch = (f0Center * 1.15)
                    - (f0Center * 0.18) * progress
                    + (f0Center * 0.045) * Math.sin(progress * Math.PI * 2.0);
            if (c == 'a') {
                out.add(new FormantFrame(730 * profile.f1Scale, 1180 * profile.f2Scale, 2550, 0.085 * durScale, pitch, true, false));
            } else if (c == 'e') {
                out.add(new FormantFrame(530 * profile.f1Scale, 1880 * profile.f2Scale, 2580, 0.080 * durScale, pitch, true, false));
            } else if (c == 'i' || c == 'y') {
                out.add(new FormantFrame(280 * profile.f1Scale, 2350 * profile.f2Scale, 3050, 0.080 * durScale, pitch, true, false));
            } else if (c == 'o') {
                out.add(new FormantFrame(460 * profile.f1Scale, 880 * profile.f2Scale, 2480, 0.085 * durScale, pitch, true, false));
            } else if (c == 'u') {
                out.add(new FormantFrame(320 * profile.f1Scale, 920 * profile.f2Scale, 2350, 0.085 * durScale, pitch, true, false));
            } else if (c == 's' || c == 'z' || c == 'f' || c == 'h') {
                out.add(new FormantFrame(400 * profile.f1Scale, 1800 * profile.f2Scale, 3800, 0.042 * durScale, pitch, c == 'z', true));
            } else if (c == 'm' || c == 'n' || c == 'l' || c == 'r') {
                out.add(new FormantFrame(310 * profile.f1Scale, 1300 * profile.f2Scale, 2400, 0.052 * durScale, pitch * 0.96, true, false));
            } else if (c == ' ' || c == ',' || c == '.' || c == '?' || c == '!') {
                out.add(new FormantFrame(300, 1200, 2400, (c == ' ' ? 0.045 : 0.11) * durScale, pitch, false, false));
            }
            if (out.size() > prevSize) {
                accDurSec += out.get(out.size() - 1).durSec;
            }
        }
        if (out.isEmpty()) {
            out.add(new FormantFrame(460 * profile.f1Scale, 880 * profile.f2Scale, 2480, 0.14 * durScale, f0Center, true, false));
        }
        return out;
    }

    private static short[] renderFrames(List<FormantFrame> frames, boolean singing, SisterVoiceProfile profile) {
        int maxSamples = SAMPLE_RATE * 18;
        int totalSamples = 0;
        for (FormantFrame f : frames) {
            totalSamples += Math.max(1, (int) Math.round(f.durSec * SAMPLE_RATE));
            if (totalSamples >= maxSamples) {
                totalSamples = maxSamples;
                break;
            }
        }
        double[] buf = new double[totalSamples];
        double phase = 0.0;
        long noiseState = 20260401L ^ profile.key.hashCode();

        // Stateful 3-bandpass biquad resonator cascade (F1, F2, F3)
        double[] y1 = new double[3];
        double[] y2 = new double[3];
        int pos = 0;
        double bwScale = Math.max(0.65, Math.min(1.45, profile.bwScale));
        double open = Math.max(0.40, Math.min(0.80, profile.openQuotient));
        double breath = Math.max(0.004, Math.min(0.08, profile.breathiness));
        double vibHz = Math.max(3.5, Math.min(6.5, profile.vibratoHz));

        for (FormantFrame frame : frames) {
            if (pos >= totalSamples) {
                break;
            }
            int n = Math.max(1, (int) Math.round(frame.durSec * SAMPLE_RATE));
            double[] freqs = {frame.f1, frame.f2, frame.f3};
            double[] bws = {75.0 * bwScale, 110.0 * bwScale, 160.0 * bwScale};
            double[] gains = {1.0, 0.58, 0.28};

            double[] a1 = new double[3];
            double[] a2 = new double[3];
            double[] g0 = new double[3];
            for (int k = 0; k < 3; k++) {
                double r = Math.exp(-Math.PI * bws[k] / SAMPLE_RATE);
                double w = 2.0 * Math.PI * freqs[k] / SAMPLE_RATE;
                a1[k] = 2.0 * r * Math.cos(w);
                a2[k] = -(r * r);
                g0[k] = (1.0 - r) * gains[k];
            }

            for (int i = 0; i < n && pos < totalSamples; i++, pos++) {
                double tFrac = i / (double) n;
                double env = Math.min(1.0, Math.min(tFrac / 0.14, (1.0 - tFrac) / 0.14));
                double vibDepth = singing ? 0.014 : 0.0045;
                double vibrato = 1.0 + vibDepth * Math.sin(2.0 * Math.PI * vibHz * (pos / (double) SAMPLE_RATE));
                double f0 = frame.pitchHz * vibrato;
                phase += f0 / SAMPLE_RATE;
                if (phase >= 1.0) {
                    phase -= 1.0;
                }

                // Rosenberg-Klatt smooth glottal pulse tuned by per-sister open quotient
                double glottal = 0.0;
                if (frame.voiced) {
                    if (phase < open) {
                        double p = phase / open;
                        glottal = 0.5 * (1.0 - Math.cos(Math.PI * p)) - 0.15 * Math.sin(2.0 * Math.PI * p);
                    } else {
                        double p = (phase - open) / (1.0 - open);
                        glottal = -0.25 * (1.0 - p);
                    }
                }
                noiseState = (noiseState * 6364136223846793005L + 1442695040888963407L);
                double white = ((noiseState >> 33) / (double) Integer.MAX_VALUE) - 0.5;
                double exc = glottal + (frame.fricative ? (0.35 + breath) * white : breath * white);
                if (!frame.voiced && !frame.fricative) {
                    exc = 0.0;
                }

                double sample = 0.0;
                for (int k = 0; k < 3; k++) {
                    double y = g0[k] * exc + a1[k] * y1[k] + a2[k] * y2[k];
                    y2[k] = y1[k];
                    y1[k] = y;
                    sample += y;
                }
                buf[pos] = sample * env;
            }
        }

        applyEqAndFx(buf, profile.eqCurve, profile.fxPreset);

        double peak = 1e-6;
        for (double v : buf) {
            peak = Math.max(peak, Math.abs(v));
        }
        short[] pcm = new short[totalSamples];
        double scale = (Short.MAX_VALUE * 0.72) / peak;
        for (int i = 0; i < totalSamples; i++) {
            pcm[i] = (short) Math.max(Short.MIN_VALUE, Math.min(Short.MAX_VALUE, Math.round(buf[i] * scale)));
        }
        return pcm;
    }

    private static void applyEqAndFx(double[] buf, String eqCurve, String fxPreset) {
        if (buf.length < 4) {
            return;
        }
        double lpPrev = 0.0;
        double prev = 0.0;
        if ("deep_velvet".equals(eqCurve) || "fireside_warm".equals(eqCurve) || "velvet_studio".equals(eqCurve)) {
            double alpha = "deep_velvet".equals(eqCurve) ? 0.30 : ("fireside_warm".equals(eqCurve) ? 0.24 : 0.16);
            for (int i = 0; i < buf.length; i++) {
                lpPrev = lpPrev + (1.0 - alpha) * (buf[i] - lpPrev);
                buf[i] = lpPrev;
            }
        } else if ("crisp_broadcast".equals(eqCurve) || "airy_silk".equals(eqCurve)) {
            double pre = "airy_silk".equals(eqCurve) ? 0.22 : 0.16;
            for (int i = 0; i < buf.length; i++) {
                double cur = buf[i];
                buf[i] = cur - pre * prev;
                prev = cur;
            }
        } else if ("vintage_mid".equals(eqCurve)) {
            for (int i = 0; i < buf.length; i++) {
                lpPrev = 0.42 * buf[i] + 0.58 * lpPrev;
                buf[i] = Math.tanh(lpPrev * 1.15);
            }
        }

        int delaySamples = 0;
        double wet = 0.0;
        if ("cathedral".equals(fxPreset)) {
            delaySamples = (int) (SAMPLE_RATE * 0.024);
            wet = 0.11;
        } else if ("stage_chorus".equals(fxPreset) || "cyber_holo".equals(fxPreset)) {
            delaySamples = (int) (SAMPLE_RATE * 0.014);
            wet = 0.08;
        } else if ("zoe_3d_master".equals(fxPreset)) {
            delaySamples = (int) (SAMPLE_RATE * 0.009);
            wet = 0.05;
        }
        if (delaySamples > 0 && delaySamples < buf.length) {
            for (int i = buf.length - 1; i >= delaySamples; i--) {
                buf[i] += wet * buf[i - delaySamples];
            }
        }
    }

    private static int findDataChunk(byte[] wav) {
        return findChunk(wav, 'd', 'a', 't', 'a');
    }

    private static int findChunk(byte[] wav, char c0, char c1, char c2, char c3) {
        int pos = 12;
        while (pos + 8 <= wav.length) {
            if (wav[pos] == (byte) c0 && wav[pos + 1] == (byte) c1
                    && wav[pos + 2] == (byte) c2 && wav[pos + 3] == (byte) c3) {
                return pos;
            }
            int size = ByteBuffer.wrap(wav, pos + 4, 4).order(ByteOrder.LITTLE_ENDIAN).getInt();
            long chunkSize = size & 0xFFFFFFFFL;
            long next = (long) pos + 8L + chunkSize + (chunkSize & 1L);
            if (next <= pos || next > wav.length) {
                return -1;
            }
            pos = (int) next;
        }
        return -1;
    }

    private static boolean isMainThread() {
        try {
            Looper main = Looper.getMainLooper();
            return main != null && Looper.myLooper() == main;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private long nextGeneration() {
        long gen = speechGen.incrementAndGet();
        CountDownLatch wl = activeWaitLatchRef.getAndSet(null);
        if (wl != null) {
            wl.countDown();
        }
        AudioTrack old = activeTrackRef.getAndSet(null);
        if (old != null) {
            releaseTrackOffMainThread(old);
        }
        return gen;
    }

    private static void runOnDone(Runnable onDone) {
        if (onDone != null) {
            onDone.run();
        }
    }

    private void playPcmChunk(short[] samples, int sampleRate, int channelMask, long myGen) {
        if (samples == null || samples.length == 0 || closed.get() || myGen != speechGen.get()) {
            return;
        }
        AudioTrack track = null;
        boolean registered = false;
        final CountDownLatch waitLatch = new CountDownLatch(1);
        final int channels = channelMask == AudioFormat.CHANNEL_OUT_STEREO ? 2 : 1;
        final int frameCount = Math.max(1, samples.length / channels);
        final long expectedMs = Math.max(40L, (frameCount * 1000L) / Math.max(8000, sampleRate));

        try {
            track = new AudioTrack.Builder()
                    .setAudioAttributes(new AudioAttributes.Builder()
                            .setUsage(audioUsageForMode(communicationMode))
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                            .build())
                    .setAudioFormat(new AudioFormat.Builder()
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .setSampleRate(sampleRate)
                            .setChannelMask(channelMask)
                            .build())
                    .setTransferMode(AudioTrack.MODE_STATIC)
                    .setBufferSizeInBytes(samples.length * 2)
                    .build();
            track.write(samples, 0, samples.length);
            track.setNotificationMarkerPosition(frameCount);
            track.setPlaybackPositionUpdateListener(new AudioTrack.OnPlaybackPositionUpdateListener() {
                @Override
                public void onMarkerReached(AudioTrack t) {
                    waitLatch.countDown();
                }

                @Override
                public void onPeriodicNotification(AudioTrack t) {
                }
            });

            releaseTrack(activeTrackRef.getAndSet(null));
            if (closed.get() || myGen != speechGen.get()) {
                releaseTrack(track);
                return;
            }
            activeWaitLatchRef.set(waitLatch);
            activeTrackRef.set(track);
            registered = true;
            if (closed.get() || myGen != speechGen.get()) {
                activeWaitLatchRef.compareAndSet(waitLatch, null);
                if (activeTrackRef.compareAndSet(track, null)) {
                    releaseTrack(track);
                }
                return;
            }
            track.play();

            long deadline = System.currentTimeMillis() + expectedMs + 250L;
            while (waitLatch.getCount() > 0 && activeTrackRef.get() == track
                    && !closed.get() && myGen == speechGen.get()) {
                long remaining = deadline - System.currentTimeMillis();
                if (remaining <= 0L) {
                    break;
                }
                try {
                    if (track.getPlaybackHeadPosition() >= frameCount) {
                        break;
                    }
                } catch (RuntimeException ignored) {
                    break;
                }
                try {
                    waitLatch.await(Math.min(remaining, 60L), TimeUnit.MILLISECONDS);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        } catch (RuntimeException ignored) {
        } finally {
            activeWaitLatchRef.compareAndSet(waitLatch, null);
            if (track != null && (!registered || activeTrackRef.compareAndSet(track, null))) {
                releaseTrack(track);
            }
        }
    }

    /**
     * Stops any active synthesis/playback immediately without blocking the UI thread.
     */
    void stop() {
        speechGen.incrementAndGet();
        CountDownLatch wl = activeWaitLatchRef.getAndSet(null);
        if (wl != null) {
            wl.countDown();
        }
        AudioTrack old = activeTrackRef.getAndSet(null);
        if (old != null) {
            releaseTrackOffMainThread(old);
        }
    }

    private void releaseTrackOffMainThread(AudioTrack track) {
        if (track == null) {
            return;
        }
        if (!isMainThread() || closed.get()) {
            releaseTrack(track);
            return;
        }
        try {
            stopExecutor.execute(() -> releaseTrack(track));
        } catch (RejectedExecutionException ignored) {
            releaseTrack(track);
        }
    }

    private static void releaseTrack(AudioTrack track) {
        if (track == null) {
            return;
        }
        try {
            if (track.getPlayState() == AudioTrack.PLAYSTATE_PLAYING) {
                track.stop();
            }
        } catch (RuntimeException ignored) {
        }
        try {
            track.release();
        } catch (RuntimeException ignored) {
        }
    }

    void close() {
        closed.set(true);
        stop();
        executor.shutdownNow();
        stopExecutor.shutdown();
    }
}
