package research.zoetic.zoe;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * Single Unified Source of Truth for Zoe Preferences across Chat, Guided Vision, and Zoe OS Shell.
 *
 * Eliminates fragmented per-screen toggles so altering any capability (Gyroscope Horizon,
 * Anti-Blur Gate, Level Haptics, Reduce Motion, Native Voice, Web Grounding, Clara Guard,
 * Vision Frame Speed, Auto Bit-Pack, or Creative Mode Presets) takes effect everywhere immediately.
 *
 * Pure-Java Config + Preset state machine enables 100% deterministic JVM unit testing.
 */
final class ZoeUnifiedSettings {
    private static final String PREFS_NAME = "zoe_unified_settings_v1";

    private static final String KEY_PRESET = "preset";
    private static final String KEY_GYRO_HORIZON = "gyro_horizon_visible";
    private static final String KEY_GYRO_ANTI_BLUR = "gyro_anti_blur";
    private static final String KEY_GYRO_HAPTICS = "gyro_level_haptics";
    private static final String KEY_REDUCE_MOTION = "reduce_motion";
    private static final String KEY_WEB_GROUNDING = "web_grounding";
    private static final String KEY_NATIVE_VOICE = "native_voice";
    private static final String KEY_CLARA_GUARD = "clara_guard";
    private static final String KEY_AUTO_BIT_PACK = "auto_bit_pack";
    private static final String KEY_VISION_INTERVAL_MS = "vision_interval_override_ms";

    enum Preset {
        STUDIO_BALANCED("Balanced"),
        ULTRA_OFFLINE_SAVER("Offline Saver"),
        CINEMA_GUIDED_VISION("Cinema Vision"),
        SENSORY_CALM("Sensory Calm"),
        CUSTOM("Custom");

        final String label;

        Preset(String label) {
            this.label = label;
        }
    }

    static final class Config {
        final Preset preset;
        final boolean gyroHorizonVisible;
        final boolean gyroAntiBlurEnabled;
        final boolean gyroLevelHapticsEnabled;
        final boolean reduceMotion;
        final boolean webGroundingEnabled;
        final boolean useNativeVoice;
        final boolean claraSafetyEnabled;
        final boolean autoBitPackArchives;
        final long visionIntervalOverrideMs; // 0 = HardwareCapabilityProfile auto

        Config(Preset preset,
               boolean gyroHorizonVisible,
               boolean gyroAntiBlurEnabled,
               boolean gyroLevelHapticsEnabled,
               boolean reduceMotion,
               boolean webGroundingEnabled,
               boolean useNativeVoice,
               boolean claraSafetyEnabled,
               boolean autoBitPackArchives,
               long visionIntervalOverrideMs) {
            this.preset = preset == null ? Preset.STUDIO_BALANCED : preset;
            this.gyroHorizonVisible = gyroHorizonVisible;
            this.gyroAntiBlurEnabled = gyroAntiBlurEnabled;
            this.gyroLevelHapticsEnabled = gyroLevelHapticsEnabled;
            this.reduceMotion = reduceMotion;
            this.webGroundingEnabled = webGroundingEnabled;
            this.useNativeVoice = useNativeVoice;
            this.claraSafetyEnabled = claraSafetyEnabled;
            this.autoBitPackArchives = autoBitPackArchives;
            this.visionIntervalOverrideMs = clampInterval(visionIntervalOverrideMs);
        }

        static Config forPreset(Preset preset) {
            return switch (preset == null ? Preset.STUDIO_BALANCED : preset) {
                case ULTRA_OFFLINE_SAVER -> new Config(
                        Preset.ULTRA_OFFLINE_SAVER,
                        true,   // gyroHorizonVisible
                        true,   // gyroAntiBlurEnabled (saves wasted frames)
                        false,  // gyroLevelHapticsEnabled (saves haptic motor)
                        true,   // reduceMotion
                        false,  // webGroundingEnabled ($0 offline)
                        true,   // useNativeVoice (offline 44.1k)
                        true,   // claraSafetyEnabled
                        true,   // autoBitPackArchives
                        1_200L  // calm battery-saving vision interval
                );
                case CINEMA_GUIDED_VISION -> new Config(
                        Preset.CINEMA_GUIDED_VISION,
                        true,   // gyroHorizonVisible
                        true,   // gyroAntiBlurEnabled
                        true,   // gyroLevelHapticsEnabled
                        false,  // reduceMotion
                        false,  // webGroundingEnabled
                        false,  // useNativeVoice (Kokoro/OS voice)
                        true,   // claraSafetyEnabled
                        true,   // autoBitPackArchives
                        550L    // peak ~1.8 FPS responsiveness
                );
                case SENSORY_CALM -> new Config(
                        Preset.SENSORY_CALM,
                        false,  // gyroHorizonVisible (minimal uncluttered sight)
                        true,   // gyroAntiBlurEnabled
                        true,   // gyroLevelHapticsEnabled
                        true,   // reduceMotion
                        false,  // webGroundingEnabled
                        false,  // useNativeVoice
                        true,   // claraSafetyEnabled
                        true,   // autoBitPackArchives
                        900L    // gentle cadence
                );
                default -> new Config(
                        Preset.STUDIO_BALANCED,
                        true,   // gyroHorizonVisible
                        true,   // gyroAntiBlurEnabled
                        true,   // gyroLevelHapticsEnabled
                        false,  // reduceMotion
                        false,  // webGroundingEnabled
                        false,  // useNativeVoice
                        false,  // claraSafetyEnabled
                        true,   // autoBitPackArchives
                        0L      // HardwareCapabilityProfile adaptive auto
                );
            };
        }

        long resolveVisionIntervalMs(long hardwareRecommendedMs) {
            if (visionIntervalOverrideMs > 0L) {
                return visionIntervalOverrideMs;
            }
            return Math.max(350L, Math.min(2_500L, hardwareRecommendedMs));
        }

        String visionSpeedLabel() {
            if (visionIntervalOverrideMs <= 0L) return "Auto";
            if (visionIntervalOverrideMs <= 600L) return "Fast";
            return "Saver";
        }

        Config withGyroHorizonVisible(boolean v) {
            return new Config(Preset.CUSTOM, v, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withGyroAntiBlurEnabled(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, v, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withGyroLevelHapticsEnabled(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, v,
                    reduceMotion, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withReduceMotion(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    v, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withWebGroundingEnabled(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, v, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withUseNativeVoice(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, v, claraSafetyEnabled,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withClaraSafetyEnabled(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, useNativeVoice, v,
                    autoBitPackArchives, visionIntervalOverrideMs);
        }

        Config withAutoBitPackArchives(boolean v) {
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    v, visionIntervalOverrideMs);
        }

        Config cycleVisionIntervalOverride() {
            long next;
            if (visionIntervalOverrideMs <= 0L) {
                next = 550L;       // Auto -> Fast
            } else if (visionIntervalOverrideMs <= 600L) {
                next = 1_200L;     // Fast -> Saver
            } else {
                next = 0L;         // Saver -> Auto
            }
            return new Config(Preset.CUSTOM, gyroHorizonVisible, gyroAntiBlurEnabled, gyroLevelHapticsEnabled,
                    reduceMotion, webGroundingEnabled, useNativeVoice, claraSafetyEnabled,
                    autoBitPackArchives, next);
        }

        private static long clampInterval(long ms) {
            if (ms <= 0L) return 0L;
            return Math.max(350L, Math.min(2_500L, ms));
        }
    }

    private ZoeUnifiedSettings() {
    }

    static Config load(Context context) {
        if (context == null) {
            return Config.forPreset(Preset.STUDIO_BALANCED);
        }
        SharedPreferences sp = context.getApplicationContext()
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        Preset preset = parsePreset(sp.getString(KEY_PRESET, Preset.STUDIO_BALANCED.name()));
        Config def = Config.forPreset(Preset.STUDIO_BALANCED);
        return new Config(
                preset,
                sp.getBoolean(KEY_GYRO_HORIZON, def.gyroHorizonVisible),
                sp.getBoolean(KEY_GYRO_ANTI_BLUR, def.gyroAntiBlurEnabled),
                sp.getBoolean(KEY_GYRO_HAPTICS, def.gyroLevelHapticsEnabled),
                sp.getBoolean(KEY_REDUCE_MOTION, def.reduceMotion),
                sp.getBoolean(KEY_WEB_GROUNDING, def.webGroundingEnabled),
                sp.getBoolean(KEY_NATIVE_VOICE, def.useNativeVoice),
                sp.getBoolean(KEY_CLARA_GUARD, def.claraSafetyEnabled),
                sp.getBoolean(KEY_AUTO_BIT_PACK, def.autoBitPackArchives),
                sp.getLong(KEY_VISION_INTERVAL_MS, def.visionIntervalOverrideMs)
        );
    }

    static void save(Context context, Config cfg) {
        if (context == null || cfg == null) {
            return;
        }
        context.getApplicationContext()
                .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_PRESET, cfg.preset.name())
                .putBoolean(KEY_GYRO_HORIZON, cfg.gyroHorizonVisible)
                .putBoolean(KEY_GYRO_ANTI_BLUR, cfg.gyroAntiBlurEnabled)
                .putBoolean(KEY_GYRO_HAPTICS, cfg.gyroLevelHapticsEnabled)
                .putBoolean(KEY_REDUCE_MOTION, cfg.reduceMotion)
                .putBoolean(KEY_WEB_GROUNDING, cfg.webGroundingEnabled)
                .putBoolean(KEY_NATIVE_VOICE, cfg.useNativeVoice)
                .putBoolean(KEY_CLARA_GUARD, cfg.claraSafetyEnabled)
                .putBoolean(KEY_AUTO_BIT_PACK, cfg.autoBitPackArchives)
                .putLong(KEY_VISION_INTERVAL_MS, cfg.visionIntervalOverrideMs)
                .apply();
        ExploreAccessibility.setComfortMotionReduced(cfg.reduceMotion);
    }

    /**
     * Applies a creative mode preset atomically across unified settings AND ExploreAccessibility
     * (for example, Sensory Calm enables Large Captions + Visual Sound Radar + Muted TTS).
     */
    static Config applyPreset(Context context, Preset preset) {
        Config cfg = Config.forPreset(preset);
        save(context, cfg);
        if (context != null) {
            ExploreAccessibility.Settings currentA11y = ExploreAccessibility.load(context);
            if (preset == Preset.SENSORY_CALM) {
                ExploreAccessibility.save(context,
                        ExploreAccessibility.Settings.forProfile(ExploreAccessibility.Profile.DEAF_HOH, currentA11y.kidFriendly));
            } else if (preset == Preset.STUDIO_BALANCED || preset == Preset.CINEMA_GUIDED_VISION) {
                if (currentA11y.profile == ExploreAccessibility.Profile.DEAF_HOH) {
                    // Preserve user accessibility choices unless explicitly changed; only lift sensory calm motion flag
                    ExploreAccessibility.save(context, currentA11y);
                }
            }
        }
        return cfg;
    }

    private static Preset parsePreset(String name) {
        if (name == null) return Preset.STUDIO_BALANCED;
        try {
            return Preset.valueOf(name);
        } catch (IllegalArgumentException ignored) {
            return Preset.STUDIO_BALANCED;
        }
    }
}
