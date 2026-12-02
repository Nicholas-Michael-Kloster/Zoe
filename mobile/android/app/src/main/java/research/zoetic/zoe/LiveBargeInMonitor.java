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

import java.util.concurrent.atomic.AtomicBoolean;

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
        static final long STARTUP_GUARD_MS = 320L;
        static final int REQUIRED_CONSECUTIVE_FRAMES = 4; // 80 ms sustained voice onset
        static final double MIN_SPEECH_RMS = 0.055;       // normalized [0.0..1.0]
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
                // Calibrate initial speaker/room floor during startup guard
                noiseFloor = 0.80 * noiseFloor + 0.20 * Math.min(rms, 0.10);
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
                noiseFloor = 0.92 * noiseFloor + 0.08 * Math.min(rms, 0.09);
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
    private Thread monitorThread;

    LiveBargeInMonitor(Context context) {
        this.appContext = context.getApplicationContext();
    }

    /**
     * Starts echo-cancelled speech-onset monitoring while Zoe is speaking.
     * Gracefully no-ops if RECORD_AUDIO is not granted or hardware AEC is unavailable.
     */
    synchronized void start(Runnable onUserBargeIn) {
        stop();
        if (onUserBargeIn == null) {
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
        active.set(true);
        monitorThread = new Thread(() -> runLoop(onUserBargeIn), "zoe-barge-in");
        monitorThread.setDaemon(true);
        monitorThread.start();
    }

    synchronized void stop() {
        active.set(false);
        Thread t = monitorThread;
        monitorThread = null;
        if (t != null) {
            t.interrupt();
            if (Thread.currentThread() != t) {
                try {
                    t.join(350L);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                }
            }
        }
    }

    private void runLoop(Runnable onUserBargeIn) {
        AudioRecord record = null;
        AcousticEchoCanceler aec = null;
        try {
            int minBuf = AudioRecord.getMinBufferSize(
                    SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            if (minBuf <= 0) {
                return;
            }
            int bufSize = Math.max(minBuf * 2, FRAME_SAMPLES * 4);
            record = new AudioRecord(
                    MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                    SAMPLE_RATE,
                    AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    bufSize);
            if (record.getState() != AudioRecord.STATE_INITIALIZED) {
                return;
            }
            try {
                aec = AcousticEchoCanceler.create(record.getAudioSessionId());
                if (aec != null) {
                    aec.setEnabled(true);
                }
            } catch (Throwable ignored) {
                // If AEC attachment fails, exit cleanly rather than risking speaker self-trigger
                return;
            }
            record.startRecording();
            short[] frame = new short[FRAME_SAMPLES];
            BargeInDetector detector = new BargeInDetector(System.currentTimeMillis());
            while (active.get() && !Thread.currentThread().isInterrupted()) {
                int read = record.read(frame, 0, frame.length);
                if (read <= 0) {
                    continue;
                }
                double rms = BargeInDetector.computeNormalizedRms(frame, read);
                if (detector.feedFrameRms(rms, System.currentTimeMillis())) {
                    active.set(false);
                    mainHandler.post(onUserBargeIn);
                    break;
                }
            }
        } catch (Throwable ignored) {
            // Mic busy or revoked: fail quietly; user can still interrupt by tapping Talk/Orb.
        } finally {
            if (aec != null) {
                try {
                    aec.setEnabled(false);
                    aec.release();
                } catch (Throwable ignored) {
                }
            }
            if (record != null) {
                try {
                    if (record.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) {
                        record.stop();
                    }
                } catch (Throwable ignored) {
                }
                try {
                    record.release();
                } catch (Throwable ignored) {
                }
            }
        }
    }
}
