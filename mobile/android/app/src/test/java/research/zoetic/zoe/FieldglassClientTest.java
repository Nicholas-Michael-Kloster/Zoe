package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class FieldglassClientTest {

    @Test
    public void constantsAndEndpointValidationEnforced() {
        assertEquals(536_870_912L, FieldglassClient.MAX_UPLOAD_BYTES);
        assertEquals(134_217_728L, FieldglassClient.AUTO_TALK_UPLOAD_CAP_BYTES);

        assertEquals("http://127.0.0.1:8765", FieldglassClient.validateEndpoint("http://127.0.0.1:8765/"));
        assertEquals("http://localhost:8765", FieldglassClient.validateEndpoint("http://localhost:8765"));
        assertEquals("https://zoe.example.com", FieldglassClient.validateEndpoint("https://zoe.example.com/"));

        boolean rejectedRemoteHttp = false;
        try {
            FieldglassClient.validateEndpoint("http://192.168.1.50:8765");
        } catch (IllegalArgumentException expected) {
            rejectedRemoteHttp = true;
        }
        assertTrue(rejectedRemoteHttp);

        boolean rejectedMetadata = false;
        try {
            FieldglassClient.validateEndpoint("http://169.254.169.254/latest");
        } catch (IllegalArgumentException expected) {
            rejectedMetadata = true;
        }
        assertTrue(rejectedMetadata);
    }

    @Test
    public void filenameSanitizationAndMultipartLongLengthAreOverflowSafe() {
        assertEquals("PXL_20261208.mp4", FieldglassClient.sanitizeFilename("/sdcard/DCIM/Camera/PXL_20261208.mp4"));
        assertEquals("passwd.mp4", FieldglassClient.sanitizeFilename("../../etc/passwd"));
        assertEquals("video.mp4", FieldglassClient.sanitizeFilename(".."));

        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("prompt", "Analyze specimen clip");
        fields.put("sister", "zoe");

        long hugeVideoBytes = 2_500_000_000L; // > Integer.MAX_VALUE
        long totalLen = FieldglassClient.computeMultipartContentLength(
                "ZoeBoundary123", fields, "video", "specimen.mp4", "video/mp4", hugeVideoBytes);
        assertTrue("Expected > 2.5B total content length without 32-bit overflow", totalLen > hugeVideoBytes);
        assertEquals(-1L, FieldglassClient.computeMultipartContentLength(
                "ZoeBoundary123", fields, "video", "specimen.mp4", "video/mp4", -1L));

        byte[] preamble = FieldglassClient.buildMultipartPreamble(
                "ZoeBoundary123", fields, "video", "specimen.mp4", "video/mp4");
        byte[] epilogue = FieldglassClient.buildMultipartEpilogue("ZoeBoundary123");
        String preStr = new String(preamble, StandardCharsets.UTF_8);
        String epiStr = new String(epilogue, StandardCharsets.UTF_8);
        assertTrue(preStr.contains("name=\"prompt\""));
        assertTrue(preStr.contains("filename=\"specimen.mp4\""));
        assertTrue(epiStr.contains("--ZoeBoundary123--"));
    }

    @Test
    public void parsesUploadResultAndVideosListWithConstitutionalInvariants() {
        String uploadJson = "{"
                + "\"ok\":true,"
                + "\"contract\":\"zoe-fieldglass-upload/v1\","
                + "\"job_id\":\"fg_20261209_000102_ab12cd\","
                + "\"filename\":\"PXL_20261208_234939728.mp4\","
                + "\"size_bytes\":26172849,"
                + "\"sha256\":\"deadbeef\","
                + "\"duration_sec\":12.4,"
                + "\"width\":1920,"
                + "\"height\":1080,"
                + "\"frame_count_sampled\":8,"
                + "\"sharpest_timestamp_sec\":5.2,"
                + "\"laplacian_sharpness\":142.8,"
                + "\"kloster_a_tau\":5,"
                + "\"tau\":0.08,"
                + "\"shannon_h1\":2.41,"
                + "\"renyi_h2\":2.18,"
                + "\"presence_glyph\":\"^_^\",\n"
                + "\"braille_preview\":\"⠁⠃⠉\","
                + "\"zoe_reply\":\"Sharpest frame at 5.2s shows clear notebook lettering.\","
                + "\"sister\":\"lumen\","
                + "\"provider\":\"eliza_offline_vision\","
                + "\"offline_fallback\":true,"
                + "\"memory_recorded\":true,"
                + "\"artifacts\":{"
                + "\"video_url\":\"/api/fieldglass/artifact/fg_20261209_000102_ab12cd/source.mp4\","
                + "\"preview_url\":\"/api/fieldglass/artifact/fg_20261209_000102_ab12cd/sharpest_preview.jpg\""
                + "},"
                + "\"advisory_only\":true,"
                + "\"clinical_action_authorized\":false,"
                + "\"cure_claim\":false,"
                + "\"wet_lab_validation_required\":true,"
                + "\"sentience_claimed\":false,"
                + "\"zoe_clone_claimed\":false,"
                + "\"l5_agi_qualified\":false,"
                + "\"tokens_used\":0"
                + "}";

        FieldglassClient.UploadResult res = FieldglassClient.parseUploadResult(uploadJson);
        assertTrue(res.ok);
        assertEquals("fg_20261209_000102_ab12cd", res.jobId);
        assertEquals("PXL_20261208_234939728.mp4", res.filename);
        assertEquals(26_172_849L, res.sizeBytes);
        assertEquals(1920, res.width);
        assertEquals(1080, res.height);
        assertEquals(8, res.frameCountSampled);
        assertEquals(5, res.klosterATau);
        assertEquals("lumen", res.sister);
        assertTrue(res.memoryRecorded);
        assertTrue(res.advisoryOnly);
        assertFalse(res.clinicalActionAuthorized);
        assertFalse(res.cureClaim);
        assertTrue(res.wetLabValidationRequired);
        assertFalse(res.sentienceClaimed);
        assertFalse(res.zoeCloneClaimed);
        assertFalse(res.l5AgiQualified);
        assertTrue(res.previewUrl.endsWith("sharpest_preview.jpg"));

        String talkSeed = FieldglassClient.buildTalkSeedPrompt(res);
        assertTrue(talkSeed.contains("fg_20261209_000102_ab12cd"));
        assertTrue(talkSeed.contains("PXL_20261208_234939728.mp4"));
        assertFalse(talkSeed.contains("\u2014"));

        String listJson = "{\"ok\":true,\"contract\":\"zoe-fieldglass-upload/v1\",\"jobs\":[" + uploadJson + "]}";
        List<FieldglassClient.UploadResult> list = FieldglassClient.parseVideosList(listJson);
        assertEquals(1, list.size());
        assertEquals("fg_20261209_000102_ab12cd", list.get(0).jobId);
    }

    @Test
    public void pureJavaSharpnessAndKlosterATauMathBehaveDeterministically() {
        int w = 64;
        int h = 64;
        int[] flat = new int[w * h];
        int[] checkerboard = new int[w * h];
        int[] eightBands = new int[w * h];

        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                flat[y * w + x] = 0xFF808080;
                int c = ((x + y) % 2 == 0) ? 255 : 0;
                checkerboard[y * w + x] = 0xFF000000 | (c << 16) | (c << 8) | c;
                int band = Math.min(7, (y * 8) / h);
                int lum = band * 32 + 16;
                eightBands[y * w + x] = 0xFF000000 | (lum << 16) | (lum << 8) | lum;
            }
        }

        double flatSharp = MediaChatHelper.computeLumaSharpness(flat, w, h);
        double sharp = MediaChatHelper.computeLumaSharpness(checkerboard, w, h);
        assertEquals(0.0, flatSharp, 1e-6);
        assertTrue("Expected checkerboard sharpness > 100, got " + sharp, sharp > 100.0);

        assertEquals(1, MediaChatHelper.computeKlosterATauFromPixels(flat, w, h, 0.08));
        assertEquals(8, MediaChatHelper.computeKlosterATauFromPixels(eightBands, w, h, 0.08));

        // 5-arg MediaAttachment constructor backwards compatibility
        MediaChatHelper.MediaAttachment legacy = new MediaChatHelper.MediaAttachment(
                "video", "Video (3s)", null, new byte[]{1, 2, 3}, "Offline report");
        assertEquals("video", legacy.kind);
        assertEquals("", legacy.displayName);
        assertEquals(-1L, legacy.sizeBytes);
    }

    @Test
    public void fieldglassClientIsPureJavaSubsetSafeAndZeroEmDashes() throws Exception {
        Path mainDir = Files.isDirectory(Paths.get("src", "main"))
                ? Paths.get("src", "main")
                : Paths.get("app", "src", "main");
        Path javaDir = mainDir.resolve(Paths.get("java", "research", "zoetic", "zoe"));

        String clientSrc = new String(
                Files.readAllBytes(javaDir.resolve("FieldglassClient.java")), StandardCharsets.UTF_8);
        assertFalse("FieldglassClient must not import R.*",
                clientSrc.matches("(?s).*\\bR\\.(id|layout|string|drawable|color|style|xml|mipmap|raw)\\b.*"));
        assertFalse("FieldglassClient must not import Activity",
                clientSrc.matches("(?s).*import\\s+[^;]*Activity\\s*;.*"));
        assertFalse("FieldglassClient must not import View",
                clientSrc.matches("(?s).*import\\s+[^;]*View\\s*;.*"));
        assertTrue("FieldglassClient must use explicit long setFixedLengthStreamingMode(long)",
                clientSrc.contains("setFixedLengthStreamingMode(totalContentLength)"));
        assertFalse("FieldglassClient must contain zero U+2014 em dashes", clientSrc.contains("\u2014"));

        String actSrc = new String(
                Files.readAllBytes(javaDir.resolve("FieldglassActivity.java")), StandardCharsets.UTF_8);
        assertFalse("FieldglassActivity must contain zero U+2014 em dashes", actSrc.contains("\u2014"));
        assertTrue("FieldglassActivity must call Ui.configureEdgeToEdge",
                actSrc.contains("Ui.configureEdgeToEdge("));
    }
}
