package research.zoetic.zoe;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/**
 * Deterministic JVM unit tests for ZoeUnifiedSettings presets, overrides, and cross-screen consistency.
 */
public final class ZoeUnifiedSettingsTest {

    @Test
    public void creativePresetsCombineCoordinatedSettings() {
        ZoeUnifiedSettings.Config saver = ZoeUnifiedSettings.Config.forPreset(ZoeUnifiedSettings.Preset.ULTRA_OFFLINE_SAVER);
        assertTrue(saver.reduceMotion);
        assertTrue(saver.useNativeVoice);
        assertFalse(saver.webGroundingEnabled);
        assertTrue(saver.autoBitPackArchives);
        assertEquals(1_200L, saver.resolveVisionIntervalMs(650L));
        assertEquals("Saver", saver.visionSpeedLabel());

        ZoeUnifiedSettings.Config cinema = ZoeUnifiedSettings.Config.forPreset(ZoeUnifiedSettings.Preset.CINEMA_GUIDED_VISION);
        assertFalse(cinema.reduceMotion);
        assertTrue(cinema.gyroHorizonVisible);
        assertTrue(cinema.gyroAntiBlurEnabled);
        assertTrue(cinema.gyroLevelHapticsEnabled);
        assertEquals(550L, cinema.resolveVisionIntervalMs(900L));
        assertEquals("Fast", cinema.visionSpeedLabel());

        ZoeUnifiedSettings.Config calm = ZoeUnifiedSettings.Config.forPreset(ZoeUnifiedSettings.Preset.SENSORY_CALM);
        assertTrue(calm.reduceMotion);
        assertFalse(calm.gyroHorizonVisible);
        assertTrue(calm.gyroAntiBlurEnabled);
    }

    @Test
    public void balancedPresetDelegatesToHardwareProfileAndCyclesCleanly() {
        ZoeUnifiedSettings.Config balanced = ZoeUnifiedSettings.Config.forPreset(ZoeUnifiedSettings.Preset.STUDIO_BALANCED);
        assertEquals("Auto", balanced.visionSpeedLabel());
        assertEquals(720L, balanced.resolveVisionIntervalMs(720L));

        ZoeUnifiedSettings.Config fast = balanced.cycleVisionIntervalOverride();
        assertEquals(ZoeUnifiedSettings.Preset.CUSTOM, fast.preset);
        assertEquals("Fast", fast.visionSpeedLabel());
        assertEquals(550L, fast.resolveVisionIntervalMs(950L));

        ZoeUnifiedSettings.Config saver = fast.cycleVisionIntervalOverride();
        assertEquals("Saver", saver.visionSpeedLabel());
        assertEquals(1_200L, saver.resolveVisionIntervalMs(500L));

        ZoeUnifiedSettings.Config backToAuto = saver.cycleVisionIntervalOverride();
        assertEquals("Auto", backToAuto.visionSpeedLabel());
        assertEquals(800L, backToAuto.resolveVisionIntervalMs(800L));
    }

    @Test
    public void individualTogglesMarkCustomWithoutDroppingOtherFlags() {
        ZoeUnifiedSettings.Config base = ZoeUnifiedSettings.Config.forPreset(ZoeUnifiedSettings.Preset.CINEMA_GUIDED_VISION);
        ZoeUnifiedSettings.Config updated = base
                .withGyroHorizonVisible(false)
                .withWebGroundingEnabled(true)
                .withClaraSafetyEnabled(false);

        assertEquals(ZoeUnifiedSettings.Preset.CUSTOM, updated.preset);
        assertFalse(updated.gyroHorizonVisible);
        assertTrue(updated.gyroAntiBlurEnabled);
        assertTrue(updated.webGroundingEnabled);
        assertFalse(updated.claraSafetyEnabled);
        assertEquals(550L, updated.visionIntervalOverrideMs);
    }
}
