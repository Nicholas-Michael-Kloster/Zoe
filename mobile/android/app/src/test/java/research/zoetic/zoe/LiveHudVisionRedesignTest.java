package research.zoetic.zoe;

import android.media.AudioAttributes;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/**
 * JVM unit tests for the redesigned Zoe Live HUD state machine, Screenshare lifecycle,
 * AEC audio attribute selection, and Fill-Center coordinate mapping.
 */
public final class LiveHudVisionRedesignTest {

    @Test
    public void visionSourceStateMachineHandlesCameraArAndScreenshareTransitions() {
        assertEquals(LiveSessionLogic.VisionSource.NONE,
                LiveSessionLogic.resolveVisionSource(false, false, false, false));
        assertEquals(LiveSessionLogic.VisionSource.CAMERA_BACK,
                LiveSessionLogic.resolveVisionSource(true, false, false, false));
        assertEquals(LiveSessionLogic.VisionSource.CAMERA_FRONT,
                LiveSessionLogic.resolveVisionSource(true, true, false, false));
        assertEquals(LiveSessionLogic.VisionSource.FROZEN_AR,
                LiveSessionLogic.resolveVisionSource(true, false, false, true));
        assertEquals(LiveSessionLogic.VisionSource.SCREENSHARE,
                LiveSessionLogic.resolveVisionSource(true, false, true, true));

        assertTrue(LiveSessionLogic.isCameraXActive(LiveSessionLogic.VisionSource.CAMERA_BACK));
        assertTrue(LiveSessionLogic.isCameraXActive(LiveSessionLogic.VisionSource.CAMERA_FRONT));
        assertFalse(LiveSessionLogic.isCameraXActive(LiveSessionLogic.VisionSource.SCREENSHARE));
        assertTrue(LiveSessionLogic.isVisualSightActive(LiveSessionLogic.VisionSource.SCREENSHARE));

        // Cycling from AR or Screenshare returns cleanly to active camera
        assertEquals(LiveSessionLogic.VisionSource.CAMERA_BACK,
                LiveSessionLogic.nextCameraCycleSource(LiveSessionLogic.VisionSource.FROZEN_AR, false));
        assertEquals(LiveSessionLogic.VisionSource.CAMERA_FRONT,
                LiveSessionLogic.nextCameraCycleSource(LiveSessionLogic.VisionSource.SCREENSHARE, true));
        assertEquals(LiveSessionLogic.VisionSource.NONE,
                LiveSessionLogic.nextCameraCycleSource(LiveSessionLogic.VisionSource.CAMERA_BACK, false));

        // Stopping screenshare resumes camera when requested
        assertEquals(LiveSessionLogic.VisionSource.CAMERA_BACK,
                LiveSessionLogic.onScreenshareStopped(true, false));
        assertEquals(LiveSessionLogic.VisionSource.NONE,
                LiveSessionLogic.onScreenshareStopped(false, true));
    }

    @Test
    public void onStopPreservesScreenshareAndPendingExternalPickersUnlessFinishing() {
        assertTrue(LiveSessionLogic.shouldPreserveSessionOnStop(false, true, false));
        assertTrue(LiveSessionLogic.shouldPreserveSessionOnStop(false, false, true));
        assertFalse(LiveSessionLogic.shouldPreserveSessionOnStop(false, false, false));
        assertFalse(LiveSessionLogic.shouldPreserveSessionOnStop(true, true, true));
    }

    @Test
    public void nativeVoiceUsesVoiceCommunicationAttributesWhenInCommunicationMode() {
        assertEquals(AudioAttributes.USAGE_VOICE_COMMUNICATION, ZoeNativeVoice.audioUsageForMode(true));
        assertEquals(AudioAttributes.USAGE_ASSISTANT, ZoeNativeVoice.audioUsageForMode(false));
        assertTrue(LiveSessionLogic.shouldUseVoiceCommunicationAudio(true));
        assertFalse(LiveSessionLogic.shouldUseVoiceCommunicationAudio(false));
    }

    @Test
    public void fillCenterCoordinateMappingHandlesFrontMirrorAndAspectCrop() {
        // 4:3 frame (640x480 -> 480x640 upright) displayed on tall 9:20 viewport (1080x2400)
        float[] rearLeft = MediaChatHelper.mapFillCenterTapToFrame(0.0f, 0.5f, 1080, 2400, 480, 640, false);
        float[] frontLeft = MediaChatHelper.mapFillCenterTapToFrame(0.0f, 0.5f, 1080, 2400, 480, 640, true);
        // Rear left edge maps near left visible fraction; front left edge mirrors to right visible fraction
        assertTrue(rearLeft[0] > 0.1f && rearLeft[0] < 0.3f);
        assertTrue(frontLeft[0] > 0.7f && frontLeft[0] < 0.9f);
        assertEquals(1.0f, rearLeft[0] + frontLeft[0], 1e-4f);
        assertEquals(0.5f, rearLeft[1], 1e-4f);
    }

    @Test
    public void screensharePromptFormattingIncludesScreenContextAndAvoidsEmDashes() {
        String prompt = LiveSessionLogic.buildScreenshareVoicePrompt(
                "Which button should I tap?",
                "Visible text: \"Save Settings\".");
        assertTrue(prompt.contains("Shared screen currently shows"));
        assertTrue(prompt.contains("Save Settings"));
        assertTrue(prompt.contains("Which button should I tap?"));
        assertFalse(prompt.contains("\u2014"));
    }
}
