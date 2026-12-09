package research.zoetic.zoe;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.media.audiofx.AcousticEchoCanceler;
import android.os.Handler;
import android.os.Looper;

import androidx.core.content.ContextCompat;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/**
 * Full-Duplex Voice Barge-In Monitor for Zoe Live Guided Vision.
 *
 * Uses hardware AcousticEchoCanceler (AEC) on VOICE_COMMUNICATION capture while Zoe is speaking
 * so the user can naturally interrupt Zoe mid-sentence without tapping the screen. Automatically
 * releases AudioRecord the instant speaking finishes or barge-in triggers so SpeechRecognizer
 * never contends for the microphone.
 */
final class LiveBargeInMonitor {
    static final int SAMPLE_RATE = 16_000;
    static final int FRAME_SAMPLES = 320; // 20 ms at 16 kHz

    /**
     * Pure-Java adaptive speech-onset detector for barge-in (unit-testable on JVM).
     */
    static final class BargeInDetector {
        static final long STARTUP_GUARD_MS = 220L;
        static final int REQUIRED_CONSECUTIVE_FRAMES = 3; // 60 ms sustained voice onset
        static final double MIN_SPEECH_RMS = 0.048;       // normalized [0.0..1.0]
        static final double NOISE_MULTIPLIER = 2.6;

        private final long startedAtMs;
        private double noiseFloor = 0.015;
        private int consecutiveSpeechFrames;
        private boolean triggered;

        BargeInDetector(long startedAtMs) {
            this.startedAtMs = startedAtMs;
        }

        boolean feedFrameRms(double normalizedRms, long nowMs) {
            if (triggered || !Double.isFinite(normalizedRms) || normalizedRms < 0.0) {
                return false;
            }
            double rms = Math.min(1.0, normalizedRms);
            if ((nowMs - startedAtMs) < STARTUP_GUARD_MS) {
                // Calibrate initial speaker/room floor during startup guard while capping transient TTS clicks
                noiseFloor = 0.80 * noiseFloor + 0.20 * Math.min(rms, 0.030);
                consecutiveSpeechFrames = 0;
                return false;
            }
            double threshold = Math.max(MIN_SPEECH_RMS, noiseFloor * NOISE_MULTIPLIER);
            if (rms >= threshold) {
                consecutiveSpeechFrames++;
                if (consecutiveSpeechFrames >= REQUIRED_CONSECUTIVE_FRAMES) {
                    triggered = true;
                    return true;
                }
            } else {
                consecutiveSpeechFrames = 0;
                noiseFloor = 0.92 * noiseFloor + 0.08 * Math.min(rms, 0.038);
            }
            return false;
        }

        boolean isTriggered() {
            return triggered;
        }

        double getNoiseFloor() {
            return noiseFloor;
        }

        static double computeNormalizedRms(short[] pcm, int count) {
            if (pcm == null || count <= 0) {
                return 0.0;
            }
            int n = Math.min(pcm.length, count);
            double sumSq = 0.0;
            for (int i = 0; i < n; i++) {
                double norm = pcm[i] / 32768.0;
                sumSq += norm * norm;
            }
            return Math.sqrt(sumSq / n);
        }
    }

    private final Context appContext;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean active = new AtomicBoolean(false);
    private final AtomicLong sessionGen = new AtomicLong(0L);
    private final AtomicReference<AudioRecord> activeRecordRef = new AtomicReference<>();
    private final Object recordCloseLock = new Object();
    private final ExecutorService stopExecutor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "zoe-barge-in-stop");
        t.setDaemon(true);
        return t;
    });
    private volatile boolean hardwareAecVerified;
    private Thread monitorThread;

    LiveBargeInMonitor(Context context) {
        this.appContext = context == null ? null : context.getApplicationContext();
    }

    boolean isHardwareAecVerified() {
        return hardwareAecVerified;
    }

    static boolean isAecReady(boolean available, boolean created, boolean enabled) {
        return available && created && enabled;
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
     * Starts echo-cancelled speech-onset monitoring while Zoe is speaking.
     * Gracefully no-ops if RECORD_AUDIO is not granted or hardware AEC is unavailable.
     */
    synchronized void start(Runnable onUserBargeIn) {
        Thread previousThread = stopInternalLocked();
        if (onUserBargeIn == null || appContext == null) {
            return;
        }
        if (ContextCompat.checkSelfPermission(appContext, Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        // Only enable full-duplex mic monitoring during playback when hardware AEC is available
        // so speaker output never self-interrupts on devices without echo cancellation.
        boolean aecAvailable;
        try {
            aecAvailable = AcousticEchoCanceler.isAvailable();
        } catch (Throwable t) {
            aecAvailable = false;
        }
        if (!aecAvailable) {
            return;
        }
        long myGen = sessionGen.incrementAndGet();
        active.set(true);
        monitorThread = new Thread(() -> runLoop(onUserBargeIn, myGen, previousThread), "zoe-barge-in");
        monitorThread.setDaemon(true);
        monitorThread.start();
    }

    /**
     * Non-blocking stop for UI-thread callers: immediately disarms detection and releases
     * AudioRecord off the main thread without stalling on {@code Thread.join()}.
     */
    synchronized void stopAsync() {
        stopInternalLocked();
    }

    synchronized void stop() {
        Thread t = stopInternalLocked();
        if (t != null && Thread.currentThread() != t && !isMainThread()) {
            try {
                t.join(350L);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private Thread stopInternalLocked() {
        sessionGen.incrementAndGet();
        active.set(false);
        hardwareAecVerified = false;
        Thread t = monitorThread;
        monitorThread = null;
        if (t != null) {
            t.interrupt();
        }
        AudioRecord rec = activeRecordRef.get();
        if (rec != null) {
            try {
                stopExecutor.execute(() -> {
                    synchronized (recordCloseLock) {
                        if (activeRecordRef.get() == rec) {
                            try {
                                if (rec.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) {
                                    rec.stop();
                                }
                            } catch (Throwable ignored) {
                            }
                        }
                    }
                });
            } catch (Throwable ignored) {
            }
        }
        return t;
    }

    private void runLoop(Runnable onUserBargeIn, long myGen, Thread previousThread) {
        if (previousThread != null && previousThread != Thread.currentThread()) {
            try {
                previousThread.join(400L);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
                return;
            }
        }
        if (!active.get() || sessionGen.get() != myGen || Thread.currentThread().isInterrupted()) {
            return;
        }
        if (appContext == null
                || ContextCompat.checkSelfPermission(appContext, Manifest.permission.RECORD_AUDIO)
                        != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        AudioRecord record = null;
        AcousticEchoCanceler aec = null;
        try {
            int minBuf = AudioRecord.getMinBufferSize(
                    SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            if (minBuf <= 0) {
                return;
            }
            int bufSize = Math.max(minBuf * 2, FRAME_SAMPLES * 4);
            try {
                record = new AudioRecord(
                        MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                        SAMPLE_RATE,
                        AudioFormat.CHANNEL_IN_MONO,
                        AudioFormat.ENCODING_PCM_16BIT,
                        bufSize);
            } catch (SecurityException denied) {
                return;
            }
            if (record.getState() != AudioRecord.STATE_INITIALIZED) {
                return;
            }
            try {
                aec = AcousticEchoCanceler.create(record.getAudioSessionId());
                if (aec == null) {
                    return;
                }
                aec.setEnabled(true);
                if (!isAecReady(true, true, aec.getEnabled())) {
                    return;
                }
                hardwareAecVerified = true;
            } catch (Throwable ignored) {
                // Fail closed: if AEC attachment or enabling fails, exit cleanly rather than risking speaker self-trigger
                hardwareAecVerified = false;
                return;
            }
            if (!active.get() || sessionGen.get() != myGen || Thread.currentThread().isInterrupted()) {
                return;
            }
            activeRecordRef.set(record);
            record.startRecording();
            short[] frame = new short[FRAME_SAMPLES];
            BargeInDetector detector = new BargeInDetector(System.currentTimeMillis());
            while (active.get() && sessionGen.get() == myGen && !Thread.currentThread().isInterrupted()) {
                int read = record.read(frame, 0, frame.length);
                if (read <= 0) {
                    continue;
                }
                double rms = BargeInDetector.computeNormalizedRms(frame, read);
                if (detector.feedFrameRms(rms, System.currentTimeMillis())) {
                    active.set(false);
                    hardwareAecVerified = false;
                    mainHandler.post(onUserBargeIn);
                    break;
                }
            }
        } catch (Throwable ignored) {
            // Mic busy or revoked: fail quietly; user can still interrupt by tapping Talk/Orb.
        } finally {
            hardwareAecVerified = false;
            if (aec != null) {
                try {
                    aec.setEnabled(false);
                    aec.release();
                } catch (Throwable ignored) {
                }
            }
            if (record != null) {
                final AudioRecord recToRelease = record;
                synchronized (recordCloseLock) {
                    activeRecordRef.compareAndSet(recToRelease, null);
                    try {
                        if (recToRelease.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) {
                            recToRelease.stop();
                        }
                    } catch (Throwable ignored) {
                    }
                    try {
                        recToRelease.release();
                    } catch (Throwable ignored) {
                    }
                }
            }
        }
    }
}
