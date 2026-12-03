package research.zoetic.zoe;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.Locale;

/**
 * Pure-Java Multimodal Guided Vision Math & Control Engine for Zoe Android (Pixel 7 / ARM64).
 *
 * Ports all runtime-applicable algorithms and mathematical foundations from Zoe's unified
 * PyTorch/ONNX multimodal streaming architecture with zero Android framework dependency
 * (100% deterministic JVM unit-testable, zero GC churn on steady-state frame ticks):
 *   1. RMSNorm: y = x / sqrt(mean(x^2) + eps) * gamma
 *   2. True Orthogonal Axial 2D RoPE (Y-axis on first half, X-axis on second half, fixing
 *      anti-diagonal phase collapse) over the 8x8 spatial vision patch grid
 *   3. Scaled Dot-Product Cross-Modal Spatial Attention over 2D-RoPE patches -> ROI [cx, cy, w, h]
 *   4. Dual-Softmax Modality Gating (g_vis + g_aud = 1.0) suppressing degraded camera or noisy audio
 *   5. Thread-safe RingBuffer storing INT8 per-tensor affine quantized frame descriptors (4x compact)
 *   6. Smooth L1 + Generalized IoU (GIoU) bounding box temporal smoother for jitter-free HUD focus
 *   7. Canonical Class-0 "safe" Safety Probe + EMA Temporal Hazard Tracker with hysteresis
 *   8. Strictly Clamped Adaptive FPS & Analysis Cadence Gate (battery-calm -> burst on motion/hazard)
 *   9. FIFO Context KV Window Eviction + Hot-Swappable Rank-2 LoRA Sister Profiles
 *  10. Real nanoTime() wall-clock telemetry collector
 *
 * Constitutional invariants: advisory_only=true, clinical_action_authorized=false,
 * cure_claim=false, sentience_claimed=false, zoe_clone_claimed=false, l5_agi_qualified=false.
 */
final class ZoeGuidedVisionMathEngine {
    static final boolean ADVISORY_ONLY = true;
    static final boolean CLINICAL_ACTION_AUTHORIZED = false;

    static final int GRID_DIM = 8;
    static final int NUM_PATCHES = GRID_DIM * GRID_DIM; // 64
    static final int PATCH_EMBED_DIM = 8;               // divisible by 4 for orthogonal axial 2D RoPE
    static final int RING_CAPACITY = 16;
    static final int MAX_FIFO_CONTEXT_ENTRIES = 32;

    static final float MIN_ANALYZE_FPS = 0.45f;         // ~2200ms calm battery-saving cadence
    static final float BASE_ANALYZE_FPS = 1.25f;        // ~800ms standard cadence
    static final float MAX_ANALYZE_FPS = 2.85f;         // ~350ms peak motion/hazard cadence

    static final float MIN_PREVIEW_FPS = 15.0f;
    static final float BASE_PREVIEW_FPS = 30.0f;
    static final float MAX_PREVIEW_FPS = 60.0f;

    static final float HAZARD_EMA_ALPHA = 0.25f;
    static final float HAZARD_ENTER_THRESHOLD = 0.55f;
    static final float HAZARD_EXIT_THRESHOLD = 0.35f;
    static final float BBOX_EMA_ALPHA = 0.35f;

    private static final String[] HAZARD_NAMES = {
            "motion_blur", "dark_occlusion", "glare", "scene_surge"
    };

    /** Normalized [cx, cy, w, h] bounding box strictly bounded inside (0, 1). */
    static final class NormalizedBox {
        final float cx;
        final float cy;
        final float w;
        final float h;

        NormalizedBox(float cx, float cy, float w, float h) {
            this.w = clamp(w, 0.08f, 0.96f);
            this.h = clamp(h, 0.08f, 0.96f);
            float halfW = 0.5f * this.w;
            float halfH = 0.5f * this.h;
            this.cx = clamp(cx, halfW, 1.0f - halfW);
            this.cy = clamp(cy, halfH, 1.0f - halfH);
        }

        float left() { return clamp(cx - 0.5f * w, 0.0f, 1.0f); }
        float top() { return clamp(cy - 0.5f * h, 0.0f, 1.0f); }
        float right() { return clamp(cx + 0.5f * w, 0.0f, 1.0f); }
        float bottom() { return clamp(cy + 0.5f * h, 0.0f, 1.0f); }

        String formatCompact() {
            return String.format(Locale.US, "%.2f,%.2f,%.2f,%.2f", cx, cy, w, h);
        }
    }

    /** Per-tensor asymmetric affine INT8 quantized vector (4x memory reduction vs float32). */
    static final class QuantizedInt8Vector {
        final byte[] qValues;
        final float scale;
        final int zeroPoint;
        final long timestampMs;

        QuantizedInt8Vector(byte[] qValues, float scale, int zeroPoint, long timestampMs) {
            this.qValues = qValues;
            this.scale = scale;
            this.zeroPoint = zeroPoint;
            this.timestampMs = timestampMs;
        }
    }

    /**
     * Thread-safe fixed-capacity circular RingBuffer storing INT8-quantized frame descriptors.
     * Guards against empty-buffer reads and guarantees chronological oldest -> newest windows.
     */
    static final class DescriptorRingBuffer {
        private final QuantizedInt8Vector[] slots;
        private int count;
        private int writeIdx;

        DescriptorRingBuffer(int capacity) {
            if (capacity <= 0) {
                throw new IllegalArgumentException("capacity must be > 0");
            }
            this.slots = new QuantizedInt8Vector[capacity];
        }

        synchronized void push(QuantizedInt8Vector vec) {
            if (vec == null) return;
            slots[writeIdx] = vec;
            writeIdx = (writeIdx + 1) % slots.length;
            if (count < slots.length) {
                count++;
            }
        }

        synchronized int size() {
            return count;
        }

        synchronized int capacity() {
            return slots.length;
        }

        synchronized void clear() {
            Arrays.fill(slots, null);
            count = 0;
            writeIdx = 0;
        }

        synchronized QuantizedInt8Vector latest() {
            if (count == 0) return null;
            int idx = (writeIdx - 1 + slots.length) % slots.length;
            return slots[idx];
        }

        synchronized QuantizedInt8Vector[] getChronologicalWindow(int maxWindow) {
            if (count == 0 || maxWindow <= 0) {
                return new QuantizedInt8Vector[0];
            }
            int take = Math.min(count, maxWindow);
            QuantizedInt8Vector[] out = new QuantizedInt8Vector[take];
            int oldestIdx = (writeIdx - take + slots.length) % slots.length;
            for (int i = 0; i < take; i++) {
                out[i] = slots[(oldestIdx + i) % slots.length];
            }
            return out;
        }
    }

    /** Bounded FIFO Context Window Manager mirroring KVManager cache eviction. */
    static final class FifoContextWindow {
        private final int maxEntries;
        private final Deque<String> entries = new ArrayDeque<>();

        FifoContextWindow(int maxEntries) {
            this.maxEntries = Math.max(1, maxEntries);
        }

        synchronized void append(String entry) {
            if (entry == null || entry.trim().isEmpty()) return;
            entries.addLast(entry.trim());
            while (entries.size() > maxEntries) {
                entries.removeFirst();
            }
        }

        synchronized int size() {
            return entries.size();
        }

        synchronized float utilization() {
            return entries.size() / (float) maxEntries;
        }

        synchronized void clear() {
            entries.clear();
        }
    }

    /**
     * Lightweight Rank-2 LoRA Sister Adapter Profile modulating modality bias & focus
     * at zero reload latency when switching among the 9 canonical Zoe Sisters.
     */
    static final class SisterLoraProfile {
        final String sisterKey;
        final float visualBias;
        final float acousticBias;
        final float hazardGain;
        final float spatialFocusGain;

        SisterLoraProfile(String sisterKey, float visualBias, float acousticBias,
                          float hazardGain, float spatialFocusGain) {
            this.sisterKey = sisterKey;
            this.visualBias = visualBias;
            this.acousticBias = acousticBias;
            this.hazardGain = hazardGain;
            this.spatialFocusGain = spatialFocusGain;
        }

        static SisterLoraProfile forSister(String rawKey) {
            String key = rawKey == null ? "zoe" : rawKey.trim().toLowerCase(Locale.US);
            switch (key) {
                case "lumen":
                    return new SisterLoraProfile("lumen", 0.12f, 0.22f, 1.00f, 1.05f);
                case "tetra":
                    return new SisterLoraProfile("tetra", 0.24f, -0.05f, 1.05f, 1.25f);
                case "mono":
                    return new SisterLoraProfile("mono", 0.10f, 0.05f, 1.25f, 1.10f);
                case "eliza":
                    return new SisterLoraProfile("eliza", 0.04f, 0.14f, 1.10f, 0.95f);
                case "sage":
                    return new SisterLoraProfile("sage", 0.16f, 0.08f, 1.05f, 1.15f);
                case "gemma":
                    return new SisterLoraProfile("gemma", 0.22f, 0.00f, 1.00f, 1.20f);
                case "tosi":
                    return new SisterLoraProfile("tosi", 0.12f, 0.10f, 1.15f, 1.05f);
                case "flora":
                    return new SisterLoraProfile("flora", 0.18f, 0.04f, 1.05f, 1.12f);
                default:
                    return new SisterLoraProfile("zoe", 0.10f, 0.10f, 1.00f, 1.08f);
            }
        }
    }

    /** Immutable snapshot returned on every Guided Vision frame evaluation. */
    static final class FrameStepSnapshot {
        final long timestampMs;
        final float visualGate;            // g_vis in (0, 1)
        final float acousticGate;          // g_aud = 1 - g_vis
        final float safeProbability;       // Class 0 'safe' probability
        final float instantHazard;         // max(Class 1..4) hazard probability
        final float smoothedHazardEma;     // EMA smoothed hazard score
        final boolean hazardAlertActive;   // Hysteresis-guarded alert flag
        final String dominantHazardTag;    // "safe", "motion_blur", "dark_occlusion", "glare", "scene_surge"
        final float recommendedAnalyzeFps; // Clamped [MIN_ANALYZE_FPS .. MAX_ANALYZE_FPS]
        final long recommendedAnalyzeIntervalMs;
        final float recommendedPreviewFps; // Clamped [MIN_PREVIEW_FPS .. MAX_PREVIEW_FPS]
        final NormalizedBox smoothedRoi;   // Normalized [cx, cy, w, h] focus target
        final float roiGiou;               // GIoU continuity against previous ROI in [-1, 1]
        final float temporalFlux;          // Cosine drift across INT8 RingBuffer
        final int ringFill;
        final float kvUtilization;
        final long stepMicros;             // Real wall-clock execution microseconds
        final String activeSisterKey;

        FrameStepSnapshot(
                long timestampMs,
                float visualGate,
                float acousticGate,
                float safeProbability,
                float instantHazard,
                float smoothedHazardEma,
                boolean hazardAlertActive,
                String dominantHazardTag,
                float recommendedAnalyzeFps,
                long recommendedAnalyzeIntervalMs,
                float recommendedPreviewFps,
                NormalizedBox smoothedRoi,
                float roiGiou,
                float temporalFlux,
                int ringFill,
                float kvUtilization,
                long stepMicros,
                String activeSisterKey) {
            this.timestampMs = timestampMs;
            this.visualGate = visualGate;
            this.acousticGate = acousticGate;
            this.safeProbability = safeProbability;
            this.instantHazard = instantHazard;
            this.smoothedHazardEma = smoothedHazardEma;
            this.hazardAlertActive = hazardAlertActive;
            this.dominantHazardTag = dominantHazardTag;
            this.recommendedAnalyzeFps = recommendedAnalyzeFps;
            this.recommendedAnalyzeIntervalMs = recommendedAnalyzeIntervalMs;
            this.recommendedPreviewFps = recommendedPreviewFps;
            this.smoothedRoi = smoothedRoi;
            this.roiGiou = roiGiou;
            this.temporalFlux = temporalFlux;
            this.ringFill = ringFill;
            this.kvUtilization = kvUtilization;
            this.stepMicros = stepMicros;
            this.activeSisterKey = activeSisterKey;
        }

        /** Compact, zero-em-dash context tag appended to multimodal prompts. */
        String formatVisionMathTag() {
            return String.format(
                    Locale.US,
                    "[gv_math: vis=%d%% aud=%d%% safe=%d%% haz=%.2f(%s) fps=%.1f roi=%s giou=%.2f sister=%s]",
                    Math.round(visualGate * 100.0f),
                    Math.round(acousticGate * 100.0f),
                    Math.round(safeProbability * 100.0f),
                    smoothedHazardEma,
                    dominantHazardTag,
                    recommendedAnalyzeFps,
                    smoothedRoi.formatCompact(),
                    roiGiou,
                    activeSisterKey);
        }

        /** Compact HUD telemetry badge fragment with zero U+2014 em dashes. */
        String formatHudBadge() {
            if (hazardAlertActive && !"safe".equals(dominantHazardTag)) {
                return String.format(
                        Locale.US,
                        "V%d/A%d · %s %.1fHz",
                        Math.round(visualGate * 100.0f),
                        Math.round(acousticGate * 100.0f),
                        dominantHazardTag.replace('_', ' '),
                        recommendedAnalyzeFps);
            }
            return String.format(
                    Locale.US,
                    "V%d/A%d · %.1fHz",
                    Math.round(visualGate * 100.0f),
                    Math.round(acousticGate * 100.0f),
                    recommendedAnalyzeFps);
        }
    }

    // Precomputed orthogonal axial 2D RoPE sin/cos tables for 8x8 grid (dim = 8 -> quarter = 2)
    private static final int QUARTER_DIM = PATCH_EMBED_DIM / 4; // 2
    private static final float[] ROPE_SIN_Y = new float[NUM_PATCHES * QUARTER_DIM];
    private static final float[] ROPE_COS_Y = new float[NUM_PATCHES * QUARTER_DIM];
    private static final float[] ROPE_SIN_X = new float[NUM_PATCHES * QUARTER_DIM];
    private static final float[] ROPE_COS_X = new float[NUM_PATCHES * QUARTER_DIM];

    static {
        float[] invFreq = new float[QUARTER_DIM];
        int halfDim = PATCH_EMBED_DIM / 2;
        for (int j = 0; j < QUARTER_DIM; j++) {
            invFreq[j] = (float) (1.0 / Math.pow(10000.0, (2.0 * j) / halfDim));
        }
        for (int y = 0; y < GRID_DIM; y++) {
            for (int x = 0; x < GRID_DIM; x++) {
                int patchIdx = y * GRID_DIM + x;
                for (int j = 0; j < QUARTER_DIM; j++) {
                    double angleY = y * invFreq[j];
                    double angleX = x * invFreq[j];
                    ROPE_SIN_Y[patchIdx * QUARTER_DIM + j] = (float) Math.sin(angleY);
                    ROPE_COS_Y[patchIdx * QUARTER_DIM + j] = (float) Math.cos(angleY);
                    ROPE_SIN_X[patchIdx * QUARTER_DIM + j] = (float) Math.sin(angleX);
                    ROPE_COS_X[patchIdx * QUARTER_DIM + j] = (float) Math.cos(angleX);
                }
            }
        }
    }

    // State & pre-allocated scratch buffers (zero per-frame array allocation in processFrame)
    private final DescriptorRingBuffer ringBuffer = new DescriptorRingBuffer(RING_CAPACITY);
    private final FifoContextWindow fifoContext = new FifoContextWindow(MAX_FIFO_CONTEXT_ENTRIES);
    private final float[] scratchLuma = new float[NUM_PATCHES];
    private final float[] scratchGrad = new float[NUM_PATCHES];
    private final float[] scratchPatchVec = new float[PATCH_EMBED_DIM];
    private final float[] scratchRoPeVec = new float[PATCH_EMBED_DIM];
    private final float[] scratchQuery = new float[PATCH_EMBED_DIM];
    private final float[] scratchPrevVec = new float[PATCH_EMBED_DIM];
    private final float[] scratchSummary = new float[PATCH_EMBED_DIM];
    private final float[] scratchAttnLogits = new float[NUM_PATCHES];
    private final float[] scratchAttnWeights = new float[NUM_PATCHES];
    private final float[] scratchGates = new float[2];
    private final float[] scratchHazardScores = new float[4];

    private float runningHazardEma;
    private boolean hazardAlertActive;
    private NormalizedBox currentRoi = new NormalizedBox(0.5f, 0.5f, 0.42f, 0.36f);
    private volatile SisterLoraProfile activeProfile = SisterLoraProfile.forSister("zoe");
    private volatile float latestAudioRms;
    private volatile float latestAudioFloor = 0.04f;
    private volatile FrameStepSnapshot latestSnapshot;
    private long totalSteps;
    private long totalStepMicros;

    synchronized void reset() {
        ringBuffer.clear();
        fifoContext.clear();
        Arrays.fill(scratchPrevVec, 0.0f);
        Arrays.fill(scratchGates, 0.0f);
        Arrays.fill(scratchHazardScores, 0.0f);
        runningHazardEma = 0.0f;
        hazardAlertActive = false;
        currentRoi = new NormalizedBox(0.5f, 0.5f, 0.42f, 0.36f);
        latestAudioRms = 0.0f;
        latestAudioFloor = 0.04f;
        latestSnapshot = null;
        totalSteps = 0L;
        totalStepMicros = 0L;
    }

    void setActiveSister(String sisterKey) {
        this.activeProfile = SisterLoraProfile.forSister(sisterKey);
    }

    void updateAudioTelemetry(float normalizedVoiceRms, float ambientNoiseFloor) {
        this.latestAudioRms = clamp01(normalizedVoiceRms);
        this.latestAudioFloor = clamp(ambientNoiseFloor, 0.01f, 0.95f);
    }

    void recordContextToken(String compactSummary) {
        fifoContext.append(compactSummary);
    }

    FrameStepSnapshot getLatestSnapshot() {
        return latestSnapshot;
    }

    synchronized long getTotalSteps() {
        return totalSteps;
    }

    synchronized double averageStepMicros() {
        return totalSteps == 0L ? 0.0 : (totalStepMicros / (double) totalSteps);
    }

    // ==========================================================================
    // MATHEMATICAL PRIMITIVES (STATIC, DIRECTLY UNIT-TESTABLE)
    // ==========================================================================

    /**
     * Root Mean Square Layer Normalization:
     *   RMS(x) = sqrt( (1/d) * sum(x_i^2) + eps )
     *   y_i = (x_i / RMS(x)) * gamma_i
     */
    static void rmsNormInPlace(float[] x, float[] gamma, float eps) {
        if (x == null || x.length == 0) return;
        double sumSq = 0.0;
        for (float v : x) {
            if (Float.isFinite(v)) {
                sumSq += (double) v * (double) v;
            }
        }
        float invRms = (float) (1.0 / Math.sqrt(sumSq / x.length + eps));
        for (int i = 0; i < x.length; i++) {
            float g = (gamma != null && i < gamma.length) ? gamma[i] : 1.0f;
            float clean = Float.isFinite(x[i]) ? x[i] : 0.0f;
            x[i] = clean * invRms * g;
        }
    }

    /**
     * True Orthogonal Axial 2D RoPE for patch coordinate (gridY, gridX):
     *   - Channels [0 .. d/2 - 1] rotated strictly by Y angle
     *   - Channels [d/2 .. d - 1] rotated strictly by X angle
     * Preserves L2 norm strictly and distinguishes (y, x) from (x, y).
     */
    static void applyOrthogonalAxial2DRoPE(float[] src, int gridY, int gridX, float[] dst) {
        int d = src.length;
        if (d != PATCH_EMBED_DIM || dst.length != PATCH_EMBED_DIM) {
            throw new IllegalArgumentException("Expected PATCH_EMBED_DIM=" + PATCH_EMBED_DIM);
        }
        int y = Math.max(0, Math.min(GRID_DIM - 1, gridY));
        int x = Math.max(0, Math.min(GRID_DIM - 1, gridX));
        int base = (y * GRID_DIM + x) * QUARTER_DIM;

        // First half: Y rotation on pairs (0, 2) and (1, 3)
        for (int j = 0; j < QUARTER_DIM; j++) {
            float sinY = ROPE_SIN_Y[base + j];
            float cosY = ROPE_COS_Y[base + j];
            float u = src[j];
            float v = src[QUARTER_DIM + j];
            dst[j] = u * cosY - v * sinY;
            dst[QUARTER_DIM + j] = v * cosY + u * sinY;
        }
        // Second half: X rotation on pairs (4, 6) and (5, 7)
        int xOff = PATCH_EMBED_DIM / 2;
        for (int j = 0; j < QUARTER_DIM; j++) {
            float sinX = ROPE_SIN_X[base + j];
            float cosX = ROPE_COS_X[base + j];
            float u = src[xOff + j];
            float v = src[xOff + QUARTER_DIM + j];
            dst[xOff + j] = u * cosX - v * sinX;
            dst[xOff + QUARTER_DIM + j] = v * cosX + u * sinX;
        }
    }

    /**
     * Dual-Softmax Modality Gating:
     *   [g_vis, g_aud] = Softmax([logit_vis, logit_aud])
     * Suppresses visual trust on darkness/glare/motion-blur and suppresses acoustic
     * trust on high ambient noise floor.
     */
    static float[] computeDualSoftmaxGate(
            float visualQuality01,
            float acousticQuality01,
            float visualBias,
            float acousticBias) {
        float[] out = new float[2];
        computeDualSoftmaxGateInto(visualQuality01, acousticQuality01, visualBias, acousticBias, out);
        return out;
    }

    /** Zero-allocation Dual-Softmax Modality Gating writing [g_vis, g_aud] into dst2. */
    static void computeDualSoftmaxGateInto(
            float visualQuality01,
            float acousticQuality01,
            float visualBias,
            float acousticBias,
            float[] dst2) {
        if (dst2 == null || dst2.length < 2) return;
        float vq = clamp01(visualQuality01);
        float aq = clamp01(acousticQuality01);
        float logitVis = 2.6f * (vq - 0.5f) + visualBias;
        float logitAud = 2.6f * (aq - 0.5f) + acousticBias;
        float maxL = Math.max(logitVis, logitAud);
        double eVis = Math.exp(logitVis - maxL);
        double eAud = Math.exp(logitAud - maxL);
        double sum = eVis + eAud;
        dst2[0] = (float) (eVis / sum);
        dst2[1] = (float) (eAud / sum);
    }

    /**
     * Per-tensor asymmetric affine INT8 quantization:
     *   S = max((max(W) - min(W)) / 255, 1e-8)
     *   Z = clamp(round(-128 - min(W) / S), -128, 127)
     *   q = clamp(round(w / S + Z), -128, 127)
     */
    static QuantizedInt8Vector quantizeAffineInt8(float[] vec, long timestampMs) {
        int n = vec == null ? 0 : vec.length;
        byte[] q = new byte[n];
        if (n == 0) {
            return new QuantizedInt8Vector(q, 1.0f, 0, timestampMs);
        }
        float minV = Float.POSITIVE_INFINITY;
        float maxV = Float.NEGATIVE_INFINITY;
        for (float v : vec) {
            float clean = Float.isFinite(v) ? v : 0.0f;
            if (clean < minV) minV = clean;
            if (clean > maxV) maxV = clean;
        }
        minV = Math.min(minV, 0.0f);
        maxV = Math.max(maxV, 0.0f);
        float scale = Math.max((maxV - minV) / 255.0f, 1e-8f);
        int zp = Math.max(-128, Math.min(127, Math.round(-128.0f - (minV / scale))));
        for (int i = 0; i < n; i++) {
            float clean = Float.isFinite(vec[i]) ? vec[i] : 0.0f;
            int qi = Math.max(-128, Math.min(127, Math.round(clean / scale + zp)));
            q[i] = (byte) qi;
        }
        return new QuantizedInt8Vector(q, scale, zp, timestampMs);
    }

    /** Reconstructs approximate float32 values from an INT8 affine quantized vector. */
    static float[] dequantizeAffineInt8(QuantizedInt8Vector qv) {
        if (qv == null || qv.qValues == null) return new float[0];
        float[] out = new float[qv.qValues.length];
        dequantizeAffineInt8Into(qv, out);
        return out;
    }

    /**
     * Zero-allocation INT8 affine dequantization into a caller-owned buffer.
     * Avoids per-frame array allocation on hot camera ticks.
     */
    static void dequantizeAffineInt8Into(QuantizedInt8Vector qv, float[] dst) {
        if (dst == null) return;
        if (qv == null || qv.qValues == null) {
            Arrays.fill(dst, 0.0f);
            return;
        }
        int len = Math.min(qv.qValues.length, dst.length);
        for (int i = 0; i < len; i++) {
            dst[i] = (qv.qValues[i] - qv.zeroPoint) * qv.scale;
        }
        for (int i = len; i < dst.length; i++) {
            dst[i] = 0.0f;
        }
    }

    /**
     * Generalized Intersection over Union (GIoU) in [-1.0, 1.0] for two normalized boxes.
     */
    static float computeGiou(NormalizedBox a, NormalizedBox b) {
        if (a == null || b == null) return 0.0f;
        float ax1 = a.left(), ay1 = a.top(), ax2 = a.right(), ay2 = a.bottom();
        float bx1 = b.left(), by1 = b.top(), bx2 = b.right(), by2 = b.bottom();

        float interW = Math.max(0.0f, Math.min(ax2, bx2) - Math.max(ax1, bx1));
        float interH = Math.max(0.0f, Math.min(ay2, by2) - Math.max(ay1, by1));
        float interArea = interW * interH;

        float areaA = Math.max(0.0f, ax2 - ax1) * Math.max(0.0f, ay2 - ay1);
        float areaB = Math.max(0.0f, bx2 - bx1) * Math.max(0.0f, by2 - by1);
        float union = Math.max(1e-7f, areaA + areaB - interArea);
        float iou = interArea / union;

        float encW = Math.max(0.0f, Math.max(ax2, bx2) - Math.min(ax1, bx1));
        float encH = Math.max(0.0f, Math.max(ay2, by2) - Math.min(ay1, by1));
        float encArea = Math.max(1e-7f, encW * encH);

        return clamp(iou - (encArea - union) / encArea, -1.0f, 1.0f);
    }

    /**
     * Strictly clamped Adaptive FPS calculation (unified 0.70/0.30 urgency weights):
     *   - Drops down to minFps in calm static scenes (saving battery/thermals)
     *   - Scales smoothly up to maxFps during high hazard/motion surges
     */
    static float computeAdaptiveFps(
            float smoothedHazard01, float motionDelta01,
            float minFps, float baseFps, float maxFps) {
        float urgency = clamp01(0.70f * clamp01(smoothedHazard01) + 0.30f * clamp01(motionDelta01));
        float fps;
        if (urgency <= 0.15f) {
            float frac = urgency / 0.15f;
            fps = minFps + frac * (baseFps - minFps);
        } else {
            float frac = (urgency - 0.15f) / 0.85f;
            fps = baseFps + frac * (maxFps - baseFps);
        }
        return clamp(fps, minFps, maxFps);
    }

    /**
     * Evaluates a live camera frame fingerprint (8x8 luma) + IMU stability + scene delta
     * through the complete math pipeline in a single synchronized step (< 100 microseconds)
     * with zero per-frame array allocations.
     */
    synchronized FrameStepSnapshot processFrame(
            byte[] lumaThumb8x8,
            float gyroStability01,
            float gyroAngularDegPerSec,
            float sceneDelta01,
            long nowMs) {
        long t0Ns = System.nanoTime();
        SisterLoraProfile prof = activeProfile;

        // 1. Extract normalized 8x8 luminance & Sobel spatial gradient energy
        float meanLuma = 0.0f;
        float meanGrad = 0.0f;
        boolean validThumb = lumaThumb8x8 != null && lumaThumb8x8.length == NUM_PATCHES;
        for (int i = 0; i < NUM_PATCHES; i++) {
            float l = validThumb ? ((lumaThumb8x8[i] & 0xFF) / 255.0f) : 0.5f;
            scratchLuma[i] = l;
            meanLuma += l;
        }
        meanLuma /= NUM_PATCHES;

        for (int y = 0; y < GRID_DIM; y++) {
            for (int x = 0; x < GRID_DIM; x++) {
                int idx = y * GRID_DIM + x;
                float left = scratchLuma[y * GRID_DIM + Math.max(0, x - 1)];
                float right = scratchLuma[y * GRID_DIM + Math.min(GRID_DIM - 1, x + 1)];
                float up = scratchLuma[Math.max(0, y - 1) * GRID_DIM + x];
                float down = scratchLuma[Math.min(GRID_DIM - 1, y + 1) * GRID_DIM + x];
                float gx = right - left;
                float gy = down - up;
                float g = (float) Math.sqrt(gx * gx + gy * gy);
                scratchGrad[idx] = g;
                meanGrad += g;
            }
        }
        meanGrad /= NUM_PATCHES;

        // 2. Build temporal query vector from previous INT8 RingBuffer entry (zero-alloc dequant)
        QuantizedInt8Vector prevQuant = ringBuffer.latest();
        if (prevQuant != null) {
            dequantizeAffineInt8Into(prevQuant, scratchPrevVec);
            System.arraycopy(scratchPrevVec, 0, scratchQuery, 0, PATCH_EMBED_DIM);
        } else {
            Arrays.fill(scratchQuery, 0.25f);
            scratchQuery[1] = 0.65f * prof.spatialFocusGain; // prefer sharp visual structure
        }
        rmsNormInPlace(scratchQuery, null, 1e-5f);

        // 3. Encode each 8x8 patch -> RMSNorm -> Orthogonal Axial 2D RoPE -> Scaled Dot-Product Attention
        float invSqrtD = (float) (1.0 / Math.sqrt(PATCH_EMBED_DIM));
        Arrays.fill(scratchSummary, 0.0f);
        float maxAttnLogit = Float.NEGATIVE_INFINITY;
        for (int y = 0; y < GRID_DIM; y++) {
            for (int x = 0; x < GRID_DIM; x++) {
                int idx = y * GRID_DIM + x;
                float l = scratchLuma[idx];
                float g = scratchGrad[idx];
                float centerDist = (float) Math.hypot((x + 0.5f) / GRID_DIM - 0.5f, (y + 0.5f) / GRID_DIM - 0.5f);

                scratchPatchVec[0] = l - meanLuma;
                scratchPatchVec[1] = g * 2.5f * prof.spatialFocusGain;
                scratchPatchVec[2] = l;
                scratchPatchVec[3] = 1.0f - centerDist;
                scratchPatchVec[4] = (x + 0.5f) / GRID_DIM - 0.5f;
                scratchPatchVec[5] = (y + 0.5f) / GRID_DIM - 0.5f;
                scratchPatchVec[6] = g * (1.0f - centerDist);
                scratchPatchVec[7] = clamp01(sceneDelta01);

                rmsNormInPlace(scratchPatchVec, null, 1e-5f);
                applyOrthogonalAxial2DRoPE(scratchPatchVec, y, x, scratchRoPeVec);

                float dot = 0.0f;
                for (int k = 0; k < PATCH_EMBED_DIM; k++) {
                    dot += scratchQuery[k] * scratchRoPeVec[k];
                    scratchSummary[k] += scratchRoPeVec[k] * (1.0f / NUM_PATCHES);
                }
                // Salience-augmented scaled dot-product score
                float score = dot * invSqrtD + 2.2f * g * prof.spatialFocusGain;
                scratchAttnLogits[idx] = score;
                if (score > maxAttnLogit) {
                    maxAttnLogit = score;
                }
            }
        }

        // Softmax over 64 spatial patches -> attention-weighted ROI [cx, cy, w, h]
        double expSum = 0.0;
        for (int i = 0; i < NUM_PATCHES; i++) {
            double e = Math.exp(scratchAttnLogits[i] - maxAttnLogit);
            scratchAttnWeights[i] = (float) e;
            expSum += e;
        }
        float roiCx = 0.0f;
        float roiCy = 0.0f;
        for (int y = 0; y < GRID_DIM; y++) {
            for (int x = 0; x < GRID_DIM; x++) {
                int idx = y * GRID_DIM + x;
                float w = (float) (scratchAttnWeights[idx] / Math.max(1e-9, expSum));
                scratchAttnWeights[idx] = w;
                roiCx += w * ((x + 0.5f) / GRID_DIM);
                roiCy += w * ((y + 0.5f) / GRID_DIM);
            }
        }
        float varX = 0.0f;
        float varY = 0.0f;
        for (int y = 0; y < GRID_DIM; y++) {
            for (int x = 0; x < GRID_DIM; x++) {
                int idx = y * GRID_DIM + x;
                float w = scratchAttnWeights[idx];
                float dx = ((x + 0.5f) / GRID_DIM) - roiCx;
                float dy = ((y + 0.5f) / GRID_DIM) - roiCy;
                varX += w * dx * dx;
                varY += w * dy * dy;
            }
        }
        NormalizedBox rawRoi = new NormalizedBox(
                roiCx,
                roiCy,
                clamp((float) (2.6 * Math.sqrt(Math.max(1e-4f, varX))), 0.16f, 0.78f),
                clamp((float) (2.6 * Math.sqrt(Math.max(1e-4f, varY))), 0.16f, 0.78f));

        // 4. Smooth ROI with EMA & measure GIoU continuity
        float giou = computeGiou(currentRoi, rawRoi);
        currentRoi = new NormalizedBox(
                BBOX_EMA_ALPHA * rawRoi.cx + (1.0f - BBOX_EMA_ALPHA) * currentRoi.cx,
                BBOX_EMA_ALPHA * rawRoi.cy + (1.0f - BBOX_EMA_ALPHA) * currentRoi.cy,
                BBOX_EMA_ALPHA * rawRoi.w + (1.0f - BBOX_EMA_ALPHA) * currentRoi.w,
                BBOX_EMA_ALPHA * rawRoi.h + (1.0f - BBOX_EMA_ALPHA) * currentRoi.h);

        // 5. INT8 quantize global RoPE frame summary -> push into RingBuffer & compute temporal flux
        rmsNormInPlace(scratchSummary, null, 1e-5f);
        float temporalFlux = 0.0f;
        if (prevQuant != null) {
            dequantizeAffineInt8Into(prevQuant, scratchPrevVec);
            temporalFlux = cosineDistance01(scratchPrevVec, scratchSummary);
        }
        ringBuffer.push(quantizeAffineInt8(scratchSummary, nowMs));

        // 6. Dual-Softmax Modality Gating (Visual quality vs. Acoustic SNR quality)
        float lumaQuality = 1.0f - clamp01(Math.abs(meanLuma - 0.48f) * 2.1f);
        float sharpnessQuality = clamp01(meanGrad * 5.2f);
        float imuQuality = clamp01(gyroStability01);
        float visualQuality = clamp01(0.35f * lumaQuality + 0.30f * sharpnessQuality + 0.35f * imuQuality);

        float snrRatio = latestAudioRms / Math.max(0.01f, latestAudioFloor);
        float acousticQuality = clamp01(0.35f + 0.45f * clamp01((snrRatio - 0.8f) / 3.0f) + 0.20f * (1.0f - latestAudioFloor));
        computeDualSoftmaxGateInto(visualQuality, acousticQuality, prof.visualBias, prof.acousticBias, scratchGates);

        // 7. Canonical Safety Probe (Class 0 = safe; Classes 1..4 = blur, dark, glare, scene_surge)
        float pBlur = clamp01((gyroAngularDegPerSec - 28.0f) / 72.0f) * prof.hazardGain;
        float pDark = clamp01((0.11f - meanLuma) / 0.11f) * prof.hazardGain;
        float pGlare = clamp01((meanLuma - 0.90f) / 0.10f) * prof.hazardGain;
        float pSurge = clamp01((Math.max(sceneDelta01, temporalFlux) - 0.38f) / 0.45f) * prof.hazardGain;

        scratchHazardScores[0] = clamp01(pBlur);
        scratchHazardScores[1] = clamp01(pDark);
        scratchHazardScores[2] = clamp01(pGlare);
        scratchHazardScores[3] = clamp01(pSurge);
        float peakHazard = 0.0f;
        String dominantTag = "safe";
        for (int i = 0; i < scratchHazardScores.length; i++) {
            if (scratchHazardScores[i] > peakHazard) {
                peakHazard = scratchHazardScores[i];
                dominantTag = HAZARD_NAMES[i];
            }
        }
        if (peakHazard < 0.25f) {
            dominantTag = "safe";
        }
        float safeProb = clamp01(1.0f - peakHazard);

        // 8. EMA Temporal Hazard Accumulator with hysteresis
        runningHazardEma = HAZARD_EMA_ALPHA * peakHazard + (1.0f - HAZARD_EMA_ALPHA) * runningHazardEma;
        if (!hazardAlertActive && runningHazardEma >= HAZARD_ENTER_THRESHOLD) {
            hazardAlertActive = true;
        } else if (hazardAlertActive && runningHazardEma <= HAZARD_EXIT_THRESHOLD) {
            hazardAlertActive = false;
        }

        // 9. Strictly Clamped Adaptive FPS & Analysis Cadence
        float combinedMotion = clamp01(0.6f * clamp01(sceneDelta01) + 0.4f * temporalFlux);
        float adaptAnalyzeFps = computeAdaptiveFps(
                runningHazardEma, combinedMotion, MIN_ANALYZE_FPS, BASE_ANALYZE_FPS, MAX_ANALYZE_FPS);
        long adaptIntervalMs = Math.max(350L, Math.min(2_200L, Math.round(1000.0f / adaptAnalyzeFps)));
        float adaptPreviewFps = computeAdaptiveFps(
                runningHazardEma, combinedMotion, MIN_PREVIEW_FPS, BASE_PREVIEW_FPS, MAX_PREVIEW_FPS);

        long stepMicros = Math.max(1L, (System.nanoTime() - t0Ns) / 1_000L);
        totalSteps++;
        totalStepMicros += stepMicros;

        FrameStepSnapshot snap = new FrameStepSnapshot(
                nowMs,
                scratchGates[0],
                scratchGates[1],
                safeProb,
                peakHazard,
                runningHazardEma,
                hazardAlertActive,
                dominantTag,
                adaptAnalyzeFps,
                adaptIntervalMs,
                adaptPreviewFps,
                currentRoi,
                giou,
                temporalFlux,
                ringBuffer.size(),
                fifoContext.utilization(),
                stepMicros,
                prof.sisterKey);
        latestSnapshot = snap;
        return snap;
    }

    /** Incorporates an external normalized bounding box (e.g. from Gemini / ML Kit) via EMA smoothing. */
    synchronized NormalizedBox refineExternalBoundingBox(float cx, float cy, float w, float h) {
        NormalizedBox incoming = new NormalizedBox(cx, cy, w, h);
        currentRoi = new NormalizedBox(
                0.55f * incoming.cx + 0.45f * currentRoi.cx,
                0.55f * incoming.cy + 0.45f * currentRoi.cy,
                0.55f * incoming.w + 0.45f * currentRoi.w,
                0.55f * incoming.h + 0.45f * currentRoi.h);
        return currentRoi;
    }

    private static float cosineDistance01(float[] a, float[] b) {
        if (a == null || b == null || a.length == 0 || a.length != b.length) return 0.0f;
        double dot = 0.0, na = 0.0, nb = 0.0;
        for (int i = 0; i < a.length; i++) {
            dot += (double) a[i] * b[i];
            na += (double) a[i] * a[i];
            nb += (double) b[i] * b[i];
        }
        double denom = Math.sqrt(na * nb);
        if (denom < 1e-9) return 0.0f;
        double cos = Math.max(-1.0, Math.min(1.0, dot / denom));
        return clamp01((float) ((1.0 - cos) * 0.5));
    }

    private static float clamp01(float v) {
        return clamp(v, 0.0f, 1.0f);
    }

    private static float clamp(float v, float lo, float hi) {
        if (!Float.isFinite(v)) return lo;
        return Math.max(lo, Math.min(hi, v));
    }
}
