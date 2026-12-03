package research.zoetic.zoe;

import android.app.ActivityManager;
import android.content.ContentResolver;
import android.content.Context;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.media.audiofx.AcousticEchoCanceler;
import android.media.audiofx.NoiseSuppressor;
import android.os.Build;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.view.accessibility.AccessibilityManager;
import android.view.accessibility.CaptioningManager;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/**
 * Native-First Adaptive Hardware & OS Accessibility Profiler for Zoe Creative Intelligence.
 *
 * Pure, deterministic policy layer + safe Android runtime probes so Zoe adapts cleanly to any
 * Android handset (from entry-level 2-3 GB Go devices to flagship 12-16 GB NPU phones) while
 * honoring OS-level accessibility signals automatically without forcing manual toggles:
 *   - Hardware: RAM tier, CPU cores, API level, DSP hardware AEC/NS, AICore/NPU service, camera, DPI.
 *   - OS Accessibility: TalkBack / touch exploration, CaptioningManager enabled & scale,
 *     Configuration.fontScale, ANIMATOR_DURATION_SCALE Reduce Motion, and hearing-aid audio routes.
 *   - Output: Recommended model tier, 3-tier native Guided Vision pipeline, adaptive vision frame
 *     interval, JPEG quality, motion reduction, and caption defaults.
 */
final class HardwareCapabilityProfile {

    enum RamTier {
        LOW_UNDER_4GB,
        MID_4_TO_6GB,
        HIGH_8_TO_12GB,
        ULTRA_12GB_PLUS
    }

    enum ModelTier {
        GEAR1_DETERMINISTIC,
        LOCAL_QWEN_COMPACT,
        AICORE_GEMINI_NANO,
        WORKSTATION_OR_BYOK
    }

    enum VisionTier {
        ON_DEVICE_OCR,
        AICORE_GEMINI_NANO,
        WORKSTATION_OR_BYOK_GEMINI_ERGO
    }

    /** Pure immutable hardware & OS accessibility snapshot for deterministic JVM testing. */
    static final class Snapshot {
        final long totalRamMb;
        final long availRamMb;
        final boolean lowRamDevice;
        final int cpuCores;
        final int apiLevel;
        final boolean hardwareAecAvailable;
        final boolean hardwareNsAvailable;
        final boolean aiCoreAvailable;
        final boolean aiCoreReady;
        final DeviceAiController.AiCoreStatus aiCoreStatus;
        final DeviceAiController.LocalBrainTier localBrainTier;
        final String aiCoreDiagnosticSummary;
        final boolean cameraAvailable;
        final int screenDpi;
        final boolean accessibilityEnabled;
        final boolean touchExplorationEnabled;
        final boolean systemCaptionsEnabled;
        final float systemCaptionFontScale;
        final float configFontScale;
        final float animatorDurationScale;
        final boolean hearingAidAudioActive;

        Snapshot(Builder b) {
            this.totalRamMb = Math.max(0L, b.totalRamMb);
            this.availRamMb = Math.max(0L, b.availRamMb);
            this.lowRamDevice = b.lowRamDevice;
            this.cpuCores = Math.max(1, b.cpuCores);
            this.apiLevel = Math.max(1, b.apiLevel);
            this.hardwareAecAvailable = b.hardwareAecAvailable;
            this.hardwareNsAvailable = b.hardwareNsAvailable;
            this.aiCoreAvailable = b.aiCoreAvailable;
            this.aiCoreReady = b.aiCoreReady;
            if (b.aiCoreStatus != null) {
                this.aiCoreStatus = b.aiCoreStatus;
            } else if (b.aiCoreAvailable && b.aiCoreReady) {
                this.aiCoreStatus = DeviceAiController.AiCoreStatus.READY;
            } else if (b.aiCoreAvailable) {
                this.aiCoreStatus = DeviceAiController.AiCoreStatus.SERVICE_UNAVAILABLE;
            } else {
                this.aiCoreStatus = DeviceAiController.AiCoreStatus.PACKAGE_MISSING;
            }
            if (b.localBrainTier != null) {
                this.localBrainTier = b.localBrainTier;
            } else if (b.aiCoreAvailable && b.aiCoreReady) {
                this.localBrainTier = DeviceAiController.LocalBrainTier.AICORE_GEMINI_NANO;
            } else {
                this.localBrainTier = DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM;
            }
            this.aiCoreDiagnosticSummary = b.aiCoreDiagnosticSummary == null ? "" : b.aiCoreDiagnosticSummary;
            this.cameraAvailable = b.cameraAvailable;
            this.screenDpi = Math.max(120, b.screenDpi);
            this.accessibilityEnabled = b.accessibilityEnabled;
            this.touchExplorationEnabled = b.touchExplorationEnabled;
            this.systemCaptionsEnabled = b.systemCaptionsEnabled;
            this.systemCaptionFontScale = clampScale(b.systemCaptionFontScale);
            this.configFontScale = clampScale(b.configFontScale);
            this.animatorDurationScale = Float.isFinite(b.animatorDurationScale)
                    ? Math.max(0f, b.animatorDurationScale) : 1.0f;
            this.hearingAidAudioActive = b.hearingAidAudioActive;
        }

        static final class Builder {
            long totalRamMb = 6144L;
            long availRamMb = 2560L;
            boolean lowRamDevice;
            int cpuCores = 8;
            int apiLevel = 34;
            boolean hardwareAecAvailable = true;
            boolean hardwareNsAvailable = true;
            boolean aiCoreAvailable;
            boolean aiCoreReady;
            DeviceAiController.AiCoreStatus aiCoreStatus;
            DeviceAiController.LocalBrainTier localBrainTier;
            String aiCoreDiagnosticSummary = "";
            boolean cameraAvailable = true;
            int screenDpi = 420;
            boolean accessibilityEnabled;
            boolean touchExplorationEnabled;
            boolean systemCaptionsEnabled;
            float systemCaptionFontScale = 1.0f;
            float configFontScale = 1.0f;
            float animatorDurationScale = 1.0f;
            boolean hearingAidAudioActive;

            Builder setTotalRamMb(long mb) { this.totalRamMb = mb; return this; }
            Builder setAvailRamMb(long mb) { this.availRamMb = mb; return this; }
            Builder setLowRamDevice(boolean v) { this.lowRamDevice = v; return this; }
            Builder setCpuCores(int c) { this.cpuCores = c; return this; }
            Builder setApiLevel(int api) { this.apiLevel = api; return this; }
            Builder setHardwareAecAvailable(boolean v) { this.hardwareAecAvailable = v; return this; }
            Builder setHardwareNsAvailable(boolean v) { this.hardwareNsAvailable = v; return this; }
            Builder setAiCoreAvailable(boolean v) { this.aiCoreAvailable = v; return this; }
            Builder setAiCoreReady(boolean v) { this.aiCoreReady = v; return this; }
            Builder setAiCoreStatus(DeviceAiController.AiCoreStatus s) { this.aiCoreStatus = s; return this; }
            Builder setLocalBrainTier(DeviceAiController.LocalBrainTier t) { this.localBrainTier = t; return this; }
            Builder setAiCoreDiagnosticSummary(String summary) { this.aiCoreDiagnosticSummary = summary; return this; }
            Builder setCameraAvailable(boolean v) { this.cameraAvailable = v; return this; }
            Builder setScreenDpi(int dpi) { this.screenDpi = dpi; return this; }
            Builder setAccessibilityEnabled(boolean v) { this.accessibilityEnabled = v; return this; }
            Builder setTouchExplorationEnabled(boolean v) { this.touchExplorationEnabled = v; return this; }
            Builder setSystemCaptionsEnabled(boolean v) { this.systemCaptionsEnabled = v; return this; }
            Builder setSystemCaptionFontScale(float s) { this.systemCaptionFontScale = s; return this; }
            Builder setConfigFontScale(float s) { this.configFontScale = s; return this; }
            Builder setAnimatorDurationScale(float s) { this.animatorDurationScale = s; return this; }
            Builder setHearingAidAudioActive(boolean v) { this.hearingAidAudioActive = v; return this; }

            Snapshot build() {
                return new Snapshot(this);
            }
        }
    }

    /** 3-tier native Guided Vision routing decision. */
    static final class GuidedVisionPlan {
        final VisionTier activeTier;
        final List<VisionTier> fallbackOrder;
        final long targetFrameIntervalMs;
        final int targetJpegQuality;
        final int maxFrameDimPx;
        final boolean cameraAvailable;

        GuidedVisionPlan(VisionTier activeTier, List<VisionTier> fallbackOrder,
                         long targetFrameIntervalMs, int targetJpegQuality,
                         int maxFrameDimPx, boolean cameraAvailable) {
            this.activeTier = activeTier;
            this.fallbackOrder = Collections.unmodifiableList(new ArrayList<>(fallbackOrder));
            this.targetFrameIntervalMs = targetFrameIntervalMs;
            this.targetJpegQuality = targetJpegQuality;
            this.maxFrameDimPx = maxFrameDimPx;
            this.cameraAvailable = cameraAvailable;
        }
    }

    final Snapshot snapshot;
    final RamTier ramTier;
    final ModelTier recommendedModelTier;
    final long targetVisionFrameIntervalMs;
    final int targetVisionJpegQuality;
    final int recommendedMaxFrameDimPx;
    final boolean recommendReduceMotion;
    final boolean recommendLargeCaptions;
    final float effectiveCaptionFontScale;
    final boolean recommendBlindAudioFirst;
    final boolean recommendDeafHohProfile;
    final boolean recommendHardwareAecBargeIn;

    private HardwareCapabilityProfile(
            Snapshot snapshot,
            RamTier ramTier,
            ModelTier recommendedModelTier,
            long targetVisionFrameIntervalMs,
            int targetVisionJpegQuality,
            int recommendedMaxFrameDimPx,
            boolean recommendReduceMotion,
            boolean recommendLargeCaptions,
            float effectiveCaptionFontScale,
            boolean recommendBlindAudioFirst,
            boolean recommendDeafHohProfile,
            boolean recommendHardwareAecBargeIn) {
        this.snapshot = snapshot;
        this.ramTier = ramTier;
        this.recommendedModelTier = recommendedModelTier;
        this.targetVisionFrameIntervalMs = targetVisionFrameIntervalMs;
        this.targetVisionJpegQuality = targetVisionJpegQuality;
        this.recommendedMaxFrameDimPx = recommendedMaxFrameDimPx;
        this.recommendReduceMotion = recommendReduceMotion;
        this.recommendLargeCaptions = recommendLargeCaptions;
        this.effectiveCaptionFontScale = effectiveCaptionFontScale;
        this.recommendBlindAudioFirst = recommendBlindAudioFirst;
        this.recommendDeafHohProfile = recommendDeafHohProfile;
        this.recommendHardwareAecBargeIn = recommendHardwareAecBargeIn;
    }

    static RamTier classifyRamTier(long totalRamMb, boolean lowRamDevice) {
        if (lowRamDevice || totalRamMb < 4096L) {
            return RamTier.LOW_UNDER_4GB;
        }
        if (totalRamMb < 7680L) {
            return RamTier.MID_4_TO_6GB;
        }
        if (totalRamMb < 11776L) {
            return RamTier.HIGH_8_TO_12GB;
        }
        return RamTier.ULTRA_12GB_PLUS;
    }

    /**
     * Pure deterministic profiler factory (zero Android runtime dependency).
     */
    static HardwareCapabilityProfile fromSnapshot(
            Snapshot s,
            boolean localQwenInstalled,
            boolean workstationOrByokConfigured) {
        Snapshot safe = s == null ? new Snapshot.Builder().build() : s;
        RamTier ramTier = classifyRamTier(safe.totalRamMb, safe.lowRamDevice);

        ModelTier modelTier = recommendModelTier(
                safe, ramTier, localQwenInstalled, workstationOrByokConfigured);

        long frameIntervalMs;
        int jpegQuality;
        int maxFrameDim;
        if (ramTier == RamTier.LOW_UNDER_4GB || safe.cpuCores <= 4) {
            frameIntervalMs = 1_350L;
            jpegQuality = 64;
            maxFrameDim = 320;
        } else if (ramTier == RamTier.MID_4_TO_6GB) {
            frameIntervalMs = 820L;
            jpegQuality = 74;
            maxFrameDim = 416;
        } else if (ramTier == RamTier.HIGH_8_TO_12GB) {
            frameIntervalMs = 550L;
            jpegQuality = 80;
            maxFrameDim = 512;
        } else {
            frameIntervalMs = 480L;
            jpegQuality = 84;
            maxFrameDim = 640;
        }

        // Slightly bump JPEG clarity on ultra-high DPI displays when memory permits
        if (safe.screenDpi >= 520 && ramTier != RamTier.LOW_UNDER_4GB) {
            jpegQuality = Math.min(86, jpegQuality + 2);
        }

        boolean reduceMotion = safe.animatorDurationScale <= 0.05f;
        float captionScale = Math.max(safe.configFontScale,
                safe.systemCaptionsEnabled ? safe.systemCaptionFontScale : 1.0f);
        boolean largeCaptions = safe.systemCaptionsEnabled
                || captionScale >= 1.25f
                || safe.hearingAidAudioActive
                || safe.touchExplorationEnabled;
        boolean blindAudioFirst = safe.touchExplorationEnabled;
        boolean deafHoh = (safe.systemCaptionsEnabled || safe.hearingAidAudioActive) && !blindAudioFirst;
        boolean hwAecBargeIn = safe.hardwareAecAvailable && safe.hardwareNsAvailable
                && !safe.hearingAidAudioActive;

        return new HardwareCapabilityProfile(
                safe,
                ramTier,
                modelTier,
                frameIntervalMs,
                jpegQuality,
                maxFrameDim,
                reduceMotion,
                largeCaptions,
                captionScale,
                blindAudioFirst,
                deafHoh,
                hwAecBargeIn
        );
    }

    static HardwareCapabilityProfile fromSnapshot(Snapshot s) {
        return fromSnapshot(s, false, false);
    }

    private static ModelTier recommendModelTier(
            Snapshot s,
            RamTier ramTier,
            boolean localQwenInstalled,
            boolean workstationOrByokConfigured) {
        if (workstationOrByokConfigured) {
            return ModelTier.WORKSTATION_OR_BYOK;
        }
        if (s.aiCoreAvailable && s.aiCoreReady && s.apiLevel >= 34 && ramTier != RamTier.LOW_UNDER_4GB) {
            return ModelTier.AICORE_GEMINI_NANO;
        }
        if (localQwenInstalled
                && !s.lowRamDevice
                && s.totalRamMb >= 4096L
                && s.availRamMb >= 1200L
                && s.cpuCores >= 6) {
            return ModelTier.LOCAL_QWEN_COMPACT;
        }
        if (s.aiCoreAvailable && s.apiLevel >= 34 && ramTier != RamTier.LOW_UNDER_4GB) {
            return ModelTier.AICORE_GEMINI_NANO;
        }
        if (!s.lowRamDevice && s.totalRamMb >= 6144L && s.cpuCores >= 6) {
            return ModelTier.LOCAL_QWEN_COMPACT;
        }
        return ModelTier.GEAR1_DETERMINISTIC;
    }

    /**
     * Resolves the 3-tier native Guided Vision pipeline:
     *   Tier 1: ON_DEVICE_OCR (always-ready $0.00 offline baseline)
     *   Tier 2: AICORE_GEMINI_NANO (on-device NPU image description when AICore is shipped)
     *   Tier 3: WORKSTATION_OR_BYOK_GEMINI_ERGO (explicitly opted-in workstation bridge or BYOK Gemini/Ergo)
     */
    GuidedVisionPlan resolveGuidedVisionPipeline(boolean workstationOrByokReady, boolean aiCoreReadyNow) {
        List<VisionTier> pipeline = new ArrayList<>();
        pipeline.add(VisionTier.ON_DEVICE_OCR);
        boolean nanoUsable = snapshot.aiCoreAvailable && (snapshot.aiCoreReady || aiCoreReadyNow);
        if (snapshot.aiCoreAvailable) {
            pipeline.add(VisionTier.AICORE_GEMINI_NANO);
        }
        if (workstationOrByokReady) {
            pipeline.add(VisionTier.WORKSTATION_OR_BYOK_GEMINI_ERGO);
        }

        VisionTier active;
        if (workstationOrByokReady) {
            active = VisionTier.WORKSTATION_OR_BYOK_GEMINI_ERGO;
        } else if (nanoUsable) {
            active = VisionTier.AICORE_GEMINI_NANO;
        } else {
            active = VisionTier.ON_DEVICE_OCR;
        }
        return new GuidedVisionPlan(
                active,
                pipeline,
                targetVisionFrameIntervalMs,
                targetVisionJpegQuality,
                recommendedMaxFrameDimPx,
                snapshot.cameraAvailable
        );
    }

    ExploreAccessibility.Profile recommendedAccessibilityProfile() {
        if (recommendBlindAudioFirst) {
            return ExploreAccessibility.Profile.BLIND_LOW_VISION;
        }
        if (recommendDeafHohProfile) {
            return ExploreAccessibility.Profile.DEAF_HOH;
        }
        return ExploreAccessibility.Profile.STANDARD;
    }

    String compactSummary() {
        return String.format(
                Locale.US,
                "RAM %dMB (%s) | %d cores | API %d | Tier %s | Vision %dms Q%d | Motion %s | Captions %.2fx",
                snapshot.totalRamMb,
                ramTier.name(),
                snapshot.cpuCores,
                snapshot.apiLevel,
                recommendedModelTier.name(),
                targetVisionFrameIntervalMs,
                targetVisionJpegQuality,
                recommendReduceMotion ? "reduced" : "normal",
                effectiveCaptionFontScale
        );
    }

    /**
     * Probes live Android hardware and OS accessibility services defensively.
     * Safe to call on any API level or headless/unit-test context (falls back cleanly on null).
     */
    static HardwareCapabilityProfile detect(Context context) {
        if (context == null) {
            return fromSnapshot(new Snapshot.Builder().build());
        }
        Snapshot.Builder b = new Snapshot.Builder();
        b.setApiLevel(Build.VERSION.SDK_INT);
        b.setCpuCores(Runtime.getRuntime().availableProcessors());

        try {
            ActivityManager am = (ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE);
            if (am != null) {
                ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
                am.getMemoryInfo(mi);
                b.setTotalRamMb(mi.totalMem / (1024L * 1024L));
                b.setAvailRamMb(mi.availMem / (1024L * 1024L));
                b.setLowRamDevice(am.isLowRamDevice());
            }
        } catch (Throwable ignored) {}

        try {
            b.setHardwareAecAvailable(AcousticEchoCanceler.isAvailable());
        } catch (Throwable ignored) {
            b.setHardwareAecAvailable(false);
        }
        try {
            b.setHardwareNsAvailable(NoiseSuppressor.isAvailable());
        } catch (Throwable ignored) {
            b.setHardwareNsAvailable(false);
        }

        try {
            DeviceAiController.DiagnosticReport aiReport = DeviceAiController.inspectRuntime(context);
            boolean serviceReady = aiReport.aiCoreStatus == DeviceAiController.AiCoreStatus.READY;
            boolean serviceAvailable = aiReport.aiCoreStatus == DeviceAiController.AiCoreStatus.READY
                    || aiReport.aiCoreStatus == DeviceAiController.AiCoreStatus.DOWNLOADABLE
                    || aiReport.aiCoreStatus == DeviceAiController.AiCoreStatus.DOWNLOADING
                    || aiReport.aiCoreStatus == DeviceAiController.AiCoreStatus.SERVICE_UNAVAILABLE;
            b.setAiCoreAvailable(serviceAvailable);
            b.setAiCoreReady(serviceReady);
            b.setAiCoreStatus(aiReport.aiCoreStatus);
            b.setLocalBrainTier(aiReport.activeLocalBrainTier);
            b.setAiCoreDiagnosticSummary(aiReport.compactBadge());
        } catch (Throwable ignored) {
            b.setAiCoreAvailable(false);
            b.setAiCoreReady(false);
            b.setAiCoreStatus(DeviceAiController.AiCoreStatus.PACKAGE_MISSING);
            b.setLocalBrainTier(DeviceAiController.LocalBrainTier.LOCAL_MLKIT_VISION_STEM);
            b.setAiCoreDiagnosticSummary("AICore Absent · Local: ML Kit + Stem");
        }

        try {
            PackageManager pm = context.getPackageManager();
            if (pm != null) {
                b.setCameraAvailable(pm.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY));
            }
        } catch (Throwable ignored) {}

        try {
            if (context.getResources() != null) {
                DisplayMetrics dm = context.getResources().getDisplayMetrics();
                if (dm != null && dm.densityDpi > 0) {
                    b.setScreenDpi(dm.densityDpi);
                }
                Configuration cfg = context.getResources().getConfiguration();
                if (cfg != null && cfg.fontScale > 0f) {
                    b.setConfigFontScale(cfg.fontScale);
                }
            }
        } catch (Throwable ignored) {}

        try {
            AccessibilityManager a11yMgr =
                    (AccessibilityManager) context.getSystemService(Context.ACCESSIBILITY_SERVICE);
            if (a11yMgr != null) {
                b.setAccessibilityEnabled(a11yMgr.isEnabled());
                b.setTouchExplorationEnabled(a11yMgr.isTouchExplorationEnabled());
            }
        } catch (Throwable ignored) {}

        try {
            CaptioningManager capMgr =
                    (CaptioningManager) context.getSystemService(Context.CAPTIONING_SERVICE);
            if (capMgr != null) {
                b.setSystemCaptionsEnabled(capMgr.isEnabled());
                b.setSystemCaptionFontScale(capMgr.getFontScale());
            }
        } catch (Throwable ignored) {}

        try {
            ContentResolver cr = context.getContentResolver();
            if (cr != null) {
                float animScale = Settings.Global.getFloat(
                        cr, Settings.Global.ANIMATOR_DURATION_SCALE, 1.0f);
                b.setAnimatorDurationScale(animScale);
            }
        } catch (Throwable ignored) {}

        try {
            AudioManager audioMgr = (AudioManager) context.getSystemService(Context.AUDIO_SERVICE);
            if (audioMgr != null) {
                b.setHearingAidAudioActive(detectHearingAidOutput(audioMgr));
            }
        } catch (Throwable ignored) {}

        boolean hasLocalQwen = false;
        try {
            hasLocalQwen = OnDeviceLlmEngine.findInstalledModelFile(
                    context, OnDeviceLlmEngine.selectedModel(context)) != null;
        } catch (Throwable ignored) {}

        boolean hasByok = false;
        try {
            hasByok = !MultiAiClient.savedKey(context, MultiAiClient.activeProvider(context)).isEmpty();
        } catch (Throwable ignored) {}

        return fromSnapshot(b.build(), hasLocalQwen, hasByok);
    }

    private static boolean detectHearingAidOutput(AudioManager audioMgr) {
        AudioDeviceInfo[] outputs = audioMgr.getDevices(AudioManager.GET_DEVICES_OUTPUTS);
        if (outputs == null) {
            return false;
        }
        for (AudioDeviceInfo dev : outputs) {
            if (dev == null) {
                continue;
            }
            int type = dev.getType();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P
                    && type == AudioDeviceInfo.TYPE_HEARING_AID) {
                return true;
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
                    && type == AudioDeviceInfo.TYPE_BLE_HEADSET) {
                CharSequence prod = dev.getProductName();
                if (prod != null && prod.toString().toLowerCase(Locale.US).contains("hearing")) {
                    return true;
                }
            }
        }
        return false;
    }

    private static float clampScale(float scale) {
        if (!Float.isFinite(scale) || scale <= 0f) {
            return 1.0f;
        }
        return Math.max(0.75f, Math.min(3.0f, scale));
    }
}
