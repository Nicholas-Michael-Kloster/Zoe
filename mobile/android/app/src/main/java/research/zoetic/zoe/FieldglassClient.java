package research.zoetic.zoe;

import android.content.ContentResolver;
import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * Pure-Java / Android framework streaming client for Zoe Fieldglass Video Upload
 * ({@code POST /api/fieldglass/upload} and {@code GET /api/fieldglass/videos}).
 *
 * Security & memory invariants:
 *   - Validates all endpoints via {@link ElizaGemClient#validateEndpoint(String)}.
 *   - Pre-checks {@link OpenableColumns#SIZE} against {@link #MAX_UPLOAD_BYTES} (512 MiB)
 *     before opening any socket.
 *   - Streams directly from {@link ContentResolver#openInputStream(Uri)} using a 64 KiB
 *     buffer and {@link HttpURLConnection#setFixedLengthStreamingMode(long)} (explicit long
 *     overload) or {@link HttpURLConnection#setChunkedStreamingMode(int)} when size is unknown,
 *     with zero full-file {@code byte[]} buffering.
 *   - Redacts secrets from prompts via {@link AblationDefensiveShield#redactSecretsForEgress(String)}.
 *   - Zero {@code R.*}, {@code Activity}, or {@code View} imports so pure-Java subsets compile cleanly.
 */
public final class FieldglassClient {
    public static final String DEFAULT_ENDPOINT = ElizaGemClient.DEFAULT_ENDPOINT;
    public static final String UPLOAD_PATH = "/api/fieldglass/upload";
    public static final String VIDEOS_PATH = "/api/fieldglass/videos";
    public static final long MAX_UPLOAD_BYTES = 536_870_912L; // 512 MiB
    public static final long AUTO_TALK_UPLOAD_CAP_BYTES = 134_217_728L; // 128 MiB
    public static final int CONNECT_TIMEOUT_MS = 15_000;
    public static final int READ_TIMEOUT_MS = 180_000;
    public static final int PROBE_CONNECT_TIMEOUT_MS = 450;
    public static final int PROBE_READ_TIMEOUT_MS = 600;
    public static final int STREAM_BUFFER_BYTES = 65_536;
    private static final int MAX_RESPONSE_BYTES = 1_048_576;

    public interface ProgressListener {
        void onProgress(long bytesSent, long totalBytes);
    }

    public static final class VideoMetadata {
        public final String displayName;
        public final long sizeBytes;

        public VideoMetadata(String displayName, long sizeBytes) {
            this.displayName = sanitizeFilename(displayName);
            this.sizeBytes = sizeBytes;
        }
    }

    public static final class UploadResult {
        public final boolean ok;
        public final String contract;
        public final String jobId;
        public final String filename;
        public final long sizeBytes;
        public final String sha256;
        public final double durationSec;
        public final int width;
        public final int height;
        public final int frameCountSampled;
        public final double sharpestTimestampSec;
        public final double laplacianSharpness;
        public final int klosterATau;
        public final double tau;
        public final double shannonH1;
        public final double renyiH2;
        public final String presenceGlyph;
        public final String braillePreview;
        public final String zoeReply;
        public final String sister;
        public final String provider;
        public final boolean offlineFallback;
        public final boolean memoryRecorded;
        public final String videoUrl;
        public final String previewUrl;
        public final String plateUrl;
        public final String svgUrl;
        public final String chiasmSvgUrl;
        public final String brailleUrl;
        public final String reportUrl;
        public final boolean advisoryOnly;
        public final boolean clinicalActionAuthorized;
        public final boolean cureClaim;
        public final boolean wetLabValidationRequired;
        public final boolean sentienceClaimed;
        public final boolean zoeCloneClaimed;
        public final boolean l5AgiQualified;
        public final int tokensUsed;
        public final String error;

        public UploadResult(
                boolean ok,
                String contract,
                String jobId,
                String filename,
                long sizeBytes,
                String sha256,
                double durationSec,
                int width,
                int height,
                int frameCountSampled,
                double sharpestTimestampSec,
                double laplacianSharpness,
                int klosterATau,
                double tau,
                double shannonH1,
                double renyiH2,
                String presenceGlyph,
                String braillePreview,
                String zoeReply,
                String sister,
                String provider,
                boolean offlineFallback,
                boolean memoryRecorded,
                String videoUrl,
                String previewUrl,
                String plateUrl,
                String svgUrl,
                String chiasmSvgUrl,
                String brailleUrl,
                String reportUrl,
                int tokensUsed,
                String error) {
            this.ok = ok;
            this.contract = nonNull(contract, "zoe-fieldglass-upload/v1");
            this.jobId = nonNull(jobId, "");
            this.filename = nonNull(filename, "video.mp4");
            this.sizeBytes = Math.max(0L, sizeBytes);
            this.sha256 = nonNull(sha256, "");
            this.durationSec = Math.max(0.0, durationSec);
            this.width = Math.max(0, width);
            this.height = Math.max(0, height);
            this.frameCountSampled = Math.max(0, frameCountSampled);
            this.sharpestTimestampSec = Math.max(0.0, sharpestTimestampSec);
            this.laplacianSharpness = Math.max(0.0, laplacianSharpness);
            this.klosterATau = Math.max(0, klosterATau);
            this.tau = tau > 0.0 ? tau : 0.08;
            this.shannonH1 = Math.max(0.0, shannonH1);
            this.renyiH2 = Math.max(0.0, renyiH2);
            this.presenceGlyph = nonNull(presenceGlyph, "^_^");
            this.braillePreview = stripEmDash(nonNull(braillePreview, ""));
            this.zoeReply = stripEmDash(nonNull(zoeReply, ""));
            this.sister = SisterRegistry.resolveOrDefault(sister).key;
            this.provider = nonNull(provider, "eliza_offline_vision");
            this.offlineFallback = offlineFallback;
            this.memoryRecorded = memoryRecorded;
            this.videoUrl = nonNull(videoUrl, "");
            this.previewUrl = nonNull(previewUrl, "");
            this.plateUrl = nonNull(plateUrl, "");
            this.svgUrl = nonNull(svgUrl, "");
            this.chiasmSvgUrl = nonNull(chiasmSvgUrl, "");
            this.brailleUrl = nonNull(brailleUrl, "");
            this.reportUrl = nonNull(reportUrl, "");
            // Constitutional non-clinical invariants enforced on-device.
            this.advisoryOnly = true;
            this.clinicalActionAuthorized = false;
            this.cureClaim = false;
            this.wetLabValidationRequired = true;
            this.sentienceClaimed = false;
            this.zoeCloneClaimed = false;
            this.l5AgiQualified = false;
            this.tokensUsed = Math.max(0, tokensUsed);
            this.error = stripEmDash(nonNull(error, ""));
        }

        public static UploadResult failure(String filename, String errorMessage) {
            return new UploadResult(
                    false, "zoe-fieldglass-upload/v1", "", sanitizeFilename(filename),
                    0L, "", 0.0, 0, 0, 0, 0.0, 0.0, 0, 0.08, 0.0, 0.0,
                    "^_^", "", "", "zoe", "fieldglass_client", true, false,
                    "", "", "", "", "", "", "", 0, errorMessage);
        }

        public String buildSummaryText() {
            if (!ok) {
                return error.isEmpty() ? "Fieldglass upload failed." : error;
            }
            StringBuilder sb = new StringBuilder();
            sb.append("Job: ").append(jobId.isEmpty() ? "(pending)" : jobId).append("\n");
            sb.append("File: ").append(filename).append(" (").append(formatMegabytes(sizeBytes)).append(")\n");
            if (width > 0 && height > 0) {
                sb.append(String.format(Locale.US, "Video: %dx%d · %.1fs · %d frames sampled\n",
                        width, height, durationSec, frameCountSampled));
            } else {
                sb.append(String.format(Locale.US, "Video: %.1fs · %d frames sampled\n",
                        durationSec, frameCountSampled));
            }
            sb.append(String.format(Locale.US,
                    "Fieldglass Telemetry: sharpest @ %.2fs (Laplacian %.1f) · Kloster A_%.2f=%d · H1=%.2f · H2=%.2f\n",
                    sharpestTimestampSec, laplacianSharpness, tau, klosterATau, shannonH1, renyiH2));
            sb.append("Provider: ").append(provider).append(" · Sister: ").append(sister)
                    .append(" · Memory recorded: ").append(memoryRecorded ? "yes" : "no").append("\n");
            if (!zoeReply.isEmpty()) {
                sb.append("\nZoe Analysis:\n").append(zoeReply).append("\n");
            }
            if (!braillePreview.isEmpty()) {
                String excerpt = braillePreview.length() > 260
                        ? braillePreview.substring(0, 260) + "..."
                        : braillePreview;
                sb.append("\n2x4 Braille Preview:\n").append(excerpt).append("\n");
            }
            return sb.toString().trim();
        }
    }

    public static String validateEndpoint(String baseUrl) {
        String candidate = (baseUrl == null || baseUrl.trim().isEmpty()) ? DEFAULT_ENDPOINT : baseUrl.trim();
        return ElizaGemClient.validateEndpoint(candidate);
    }

    public static String sanitizeFilename(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return "video.mp4";
        }
        String name = raw.trim();
        int slash = Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\'));
        if (slash >= 0 && slash + 1 < name.length()) {
            name = name.substring(slash + 1);
        }
        StringBuilder cleaned = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char ch = name.charAt(i);
            if ((ch >= 'A' && ch <= 'Z')
                    || (ch >= 'a' && ch <= 'z')
                    || (ch >= '0' && ch <= '9')
                    || ch == '.' || ch == '_' || ch == '-') {
                cleaned.append(ch);
            } else {
                cleaned.append('_');
            }
        }
        String out = cleaned.toString().replaceAll("^\\.+", "");
        if (out.isEmpty() || ".".equals(out) || "..".equals(out)) {
            return "video.mp4";
        }
        if (out.length() > 96) {
            out = out.substring(out.length() - 96);
        }
        if (!out.contains(".")) {
            out = out + ".mp4";
        }
        return out;
    }

    public static String formatMegabytes(long bytes) {
        if (bytes <= 0L) {
            return "0.0 MB";
        }
        double mb = bytes / (1024.0 * 1024.0);
        return String.format(Locale.US, "%.1f MB", mb);
    }

    public static String buildTalkSeedPrompt(UploadResult result) {
        if (result == null) {
            return "Let's discuss the uploaded Fieldglass video.";
        }
        StringBuilder sb = new StringBuilder();
        sb.append("Discuss my uploaded Fieldglass video ");
        sb.append(result.filename);
        if (!result.jobId.isEmpty()) {
            sb.append(" (job_id ").append(result.jobId).append(")");
        }
        sb.append(String.format(Locale.US,
                ": %.1fs, sharpest frame at %.2fs (sharpness %.1f, Kloster A_%.2f=%d). ",
                result.durationSec, result.sharpestTimestampSec, result.laplacianSharpness,
                result.tau, result.klosterATau));
        if (!result.zoeReply.isEmpty()) {
            String clipped = result.zoeReply.length() > 360
                    ? result.zoeReply.substring(0, 360) + "..."
                    : result.zoeReply;
            sb.append("Summary: ").append(clipped);
        }
        return stripEmDash(sb.toString().trim());
    }

    public static VideoMetadata queryVideoMetadata(Context ctx, Uri videoUri) {
        if (ctx == null || videoUri == null) {
            return new VideoMetadata("video.mp4", -1L);
        }
        ContentResolver resolver = ctx.getContentResolver();
        String name = null;
        long size = -1L;
        try (Cursor cursor = resolver.query(
                videoUri,
                new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE},
                null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (nameIdx >= 0) {
                    name = cursor.getString(nameIdx);
                }
                int sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE);
                if (sizeIdx >= 0 && !cursor.isNull(sizeIdx)) {
                    size = cursor.getLong(sizeIdx);
                }
            }
        } catch (Exception ignored) {
        }
        if (size <= 0L) {
            try (AssetFileDescriptor afd = resolver.openAssetFileDescriptor(videoUri, "r")) {
                if (afd != null && afd.getLength() > 0L) {
                    size = afd.getLength();
                }
            } catch (Exception ignored) {
            }
        }
        if (name == null || name.trim().isEmpty()) {
            name = videoUri.getLastPathSegment();
        }
        return new VideoMetadata(name, size);
    }

    public static byte[] buildMultipartPreamble(
            String boundary,
            Map<String, String> fields,
            String fileFieldName,
            String filename,
            String contentType) {
        StringBuilder sb = new StringBuilder();
        if (fields != null) {
            for (Map.Entry<String, String> entry : fields.entrySet()) {
                String k = sanitizeHeaderToken(entry.getKey(), "field");
                String v = entry.getValue() == null ? "" : entry.getValue();
                sb.append("--").append(boundary).append("\r\n");
                sb.append("Content-Disposition: form-data; name=\"").append(k).append("\"\r\n");
                sb.append("Content-Type: text/plain; charset=utf-8\r\n\r\n");
                sb.append(v).append("\r\n");
            }
        }
        String safeField = sanitizeHeaderToken(fileFieldName, "video");
        String safeFile = sanitizeFilename(filename);
        String safeMime = (contentType == null || contentType.trim().isEmpty())
                ? inferVideoMime(safeFile)
                : contentType.trim();
        sb.append("--").append(boundary).append("\r\n");
        sb.append("Content-Disposition: form-data; name=\"").append(safeField)
                .append("\"; filename=\"").append(safeFile).append("\"\r\n");
        sb.append("Content-Type: ").append(safeMime).append("\r\n\r\n");
        return sb.toString().getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] buildMultipartEpilogue(String boundary) {
        String end = "\r\n--" + boundary + "--\r\n";
        return end.getBytes(StandardCharsets.UTF_8);
    }

    public static long computeMultipartContentLength(
            String boundary,
            Map<String, String> fields,
            String fileFieldName,
            String filename,
            String contentType,
            long fileBytes) {
        if (fileBytes < 0L) {
            return -1L;
        }
        byte[] preamble = buildMultipartPreamble(boundary, fields, fileFieldName, filename, contentType);
        byte[] epilogue = buildMultipartEpilogue(boundary);
        return (long) preamble.length + fileBytes + (long) epilogue.length;
    }

    public boolean probeReady(String baseUrl) {
        String base;
        try {
            base = validateEndpoint(baseUrl);
        } catch (IllegalArgumentException err) {
            return false;
        }
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(base + VIDEOS_PATH).openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(PROBE_CONNECT_TIMEOUT_MS);
            conn.setReadTimeout(PROBE_READ_TIMEOUT_MS);
            conn.setUseCaches(false);
            conn.setInstanceFollowRedirects(false);
            conn.setRequestProperty("Accept", "application/json");
            int code = conn.getResponseCode();
            return code >= 200 && code < 300;
        } catch (IOException | RuntimeException ignored) {
            return false;
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    public List<UploadResult> listVideos(String baseUrl) throws IOException {
        String base = validateEndpoint(baseUrl);
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(base + VIDEOS_PATH).openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(CONNECT_TIMEOUT_MS);
            conn.setReadTimeout(15_000);
            conn.setUseCaches(false);
            conn.setInstanceFollowRedirects(false);
            conn.setRequestProperty("Accept", "application/json");
            int code = conn.getResponseCode();
            InputStream stream = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
            String body = stream == null ? "" : readBounded(stream);
            if (code < 200 || code >= 300) {
                throw new IOException("GET " + VIDEOS_PATH + " returned HTTP " + code);
            }
            return parseVideosList(body);
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    public UploadResult uploadVideo(
            Context ctx,
            String baseUrl,
            Uri videoUri,
            String filename,
            String prompt,
            String sisterKey,
            boolean allowCloud,
            ProgressListener listener) {
        if (ctx == null || videoUri == null) {
            return UploadResult.failure(filename, "Video URI is required.");
        }
        String base;
        try {
            base = validateEndpoint(baseUrl);
        } catch (IllegalArgumentException err) {
            return UploadResult.failure(filename, err.getMessage());
        }

        VideoMetadata meta = queryVideoMetadata(ctx, videoUri);
        String resolvedName = (filename == null || filename.trim().isEmpty())
                ? meta.displayName
                : sanitizeFilename(filename);
        long knownSize = meta.sizeBytes;
        if (knownSize > MAX_UPLOAD_BYTES) {
            return UploadResult.failure(
                    resolvedName,
                    "Video exceeds 512 MiB upload limit (" + formatMegabytes(knownSize) + ").");
        }

        String rawPrompt = (prompt == null || prompt.trim().isEmpty())
                ? "Analyze this video with Fieldglass and summarize key visual details."
                : prompt.trim();
        if (rawPrompt.length() > 2000) {
            rawPrompt = rawPrompt.substring(0, 2000);
        }
        String safePrompt = AblationDefensiveShield.redactSecretsForEgress(rawPrompt).redactedText;
        String safeTitle = AblationDefensiveShield.redactSecretsForEgress(resolvedName).redactedText;
        if (safeTitle.length() > 120) {
            safeTitle = safeTitle.substring(0, 120);
        }
        String resolvedSister = SisterRegistry.resolveOrDefault(sisterKey).key;

        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("prompt", safePrompt);
        fields.put("title", safeTitle);
        fields.put("sister", resolvedSister);
        fields.put("analyze_vision", "true");
        fields.put("allow_cloud", allowCloud ? "true" : "false");

        String boundary = "ZoeFieldglass" + UUID.randomUUID().toString().replace("-", "");
        String mimeType = inferVideoMime(resolvedName);
        byte[] preamble = buildMultipartPreamble(boundary, fields, "video", resolvedName, mimeType);
        byte[] epilogue = buildMultipartEpilogue(boundary);
        long totalContentLength = knownSize > 0L
                ? ((long) preamble.length + knownSize + (long) epilogue.length)
                : -1L;

        HttpURLConnection conn = null;
        try (InputStream videoIn = ctx.getContentResolver().openInputStream(videoUri)) {
            if (videoIn == null) {
                return UploadResult.failure(resolvedName, "Could not open video stream on device.");
            }
            conn = (HttpURLConnection) new URL(base + UPLOAD_PATH).openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setUseCaches(false);
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(CONNECT_TIMEOUT_MS);
            conn.setReadTimeout(READ_TIMEOUT_MS);
            conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);
            conn.setRequestProperty("Accept", "application/json");
            if (totalContentLength > 0L) {
                conn.setFixedLengthStreamingMode(totalContentLength);
            } else {
                conn.setChunkedStreamingMode(STREAM_BUFFER_BYTES);
            }

            try (OutputStream out = conn.getOutputStream()) {
                out.write(preamble);
                byte[] buffer = new byte[STREAM_BUFFER_BYTES];
                long streamedFileBytes = 0L;
                int read;
                while ((read = videoIn.read(buffer)) != -1) {
                    if (Thread.currentThread().isInterrupted()) {
                        return UploadResult.failure(resolvedName, "Upload cancelled by user.");
                    }
                    streamedFileBytes += read;
                    if (streamedFileBytes > MAX_UPLOAD_BYTES) {
                        return UploadResult.failure(
                                resolvedName,
                                "Video exceeds 512 MiB upload limit during streaming.");
                    }
                    out.write(buffer, 0, read);
                    if (listener != null) {
                        listener.onProgress(streamedFileBytes, knownSize > 0L ? knownSize : streamedFileBytes);
                    }
                }
                out.write(epilogue);
                out.flush();
            }

            int code = conn.getResponseCode();
            InputStream respStream = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
            String respBody = respStream == null ? "" : readBounded(respStream);
            if (code < 200 || code >= 300) {
                String serverErr = extractServerError(respBody, "Workstation returned HTTP " + code);
                return UploadResult.failure(resolvedName, serverErr);
            }
            return parseUploadResult(respBody);
        } catch (IOException | RuntimeException err) {
            if (Thread.currentThread().isInterrupted()) {
                return UploadResult.failure(resolvedName, "Upload cancelled by user.");
            }
            return UploadResult.failure(resolvedName, "Fieldglass upload failed: " + err.getMessage());
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    public static UploadResult parseUploadResult(String json) {
        if (json == null || json.trim().isEmpty()) {
            return UploadResult.failure("video.mp4", "Empty Fieldglass response.");
        }
        try {
            Map<String, Object> root = MiniJson.parseObject(json);
            return parseUploadMap(root);
        } catch (IllegalArgumentException err) {
            return UploadResult.failure("video.mp4", "Invalid Fieldglass JSON response.");
        }
    }

    public static List<UploadResult> parseVideosList(String json) {
        if (json == null || json.trim().isEmpty()) {
            return Collections.emptyList();
        }
        Map<String, Object> root = MiniJson.parseObject(json);
        List<Object> rawJobs = MiniJson.asArray(root.get("jobs"));
        if (rawJobs == null || rawJobs.isEmpty()) {
            return Collections.emptyList();
        }
        List<UploadResult> results = new ArrayList<>();
        for (Object item : rawJobs) {
            Map<String, Object> row = MiniJson.asObject(item);
            if (row != null) {
                results.add(parseUploadMap(row));
            }
        }
        return results;
    }

    private static UploadResult parseUploadMap(Map<String, Object> root) {
        Map<String, Object> artifacts = MiniJson.asObject(root.get("artifacts"));
        boolean ok = MiniJson.asBoolean(root, "ok", !root.containsKey("error"));
        return new UploadResult(
                ok,
                MiniJson.asString(root, "contract", "zoe-fieldglass-upload/v1"),
                MiniJson.asString(root, "job_id", ""),
                MiniJson.asString(root, "filename", "video.mp4"),
                asLong(root, "size_bytes", 0L),
                MiniJson.asString(root, "sha256", ""),
                MiniJson.asDouble(root, "duration_sec", 0.0),
                MiniJson.asInt(root, "width", 0),
                MiniJson.asInt(root, "height", 0),
                MiniJson.asInt(root, "frame_count_sampled", 0),
                MiniJson.asDouble(root, "sharpest_timestamp_sec", 0.0),
                MiniJson.asDouble(root, "laplacian_sharpness", 0.0),
                MiniJson.asInt(root, "kloster_a_tau", 0),
                MiniJson.asDouble(root, "tau", 0.08),
                MiniJson.asDouble(root, "shannon_h1", 0.0),
                MiniJson.asDouble(root, "renyi_h2", 0.0),
                MiniJson.asString(root, "presence_glyph", "^_^"),
                MiniJson.asString(root, "braille_preview", ""),
                MiniJson.asString(root, "zoe_reply", ""),
                MiniJson.asString(root, "sister", "zoe"),
                MiniJson.asString(root, "provider", "eliza_offline_vision"),
                MiniJson.asBoolean(root, "offline_fallback", false),
                MiniJson.asBoolean(root, "memory_recorded", false),
                MiniJson.asString(artifacts, "video_url", MiniJson.asString(root, "video_url", "")),
                MiniJson.asString(artifacts, "preview_url", MiniJson.asString(root, "preview_url", "")),
                MiniJson.asString(artifacts, "plate_url", MiniJson.asString(root, "plate_url", "")),
                MiniJson.asString(artifacts, "svg_url", MiniJson.asString(root, "svg_url", "")),
                MiniJson.asString(artifacts, "chiasm_svg_url", MiniJson.asString(root, "chiasm_svg_url", "")),
                MiniJson.asString(artifacts, "braille_url", MiniJson.asString(root, "braille_url", "")),
                MiniJson.asString(artifacts, "report_url", MiniJson.asString(root, "report_url", "")),
                MiniJson.asInt(root, "tokens_used", 0),
                MiniJson.asString(root, "error", ""));
    }

    private static String inferVideoMime(String filename) {
        String low = filename == null ? "" : filename.toLowerCase(Locale.US);
        if (low.endsWith(".mov")) return "video/quicktime";
        if (low.endsWith(".webm")) return "video/webm";
        if (low.endsWith(".mkv")) return "video/x-matroska";
        if (low.endsWith(".avi")) return "video/x-msvideo";
        return "video/mp4";
    }

    private static String sanitizeHeaderToken(String raw, String fallback) {
        if (raw == null || raw.trim().isEmpty()) {
            return fallback;
        }
        String cleaned = raw.trim().replaceAll("[^A-Za-z0-9._-]", "_");
        return cleaned.isEmpty() ? fallback : cleaned;
    }

    private static String extractServerError(String body, String fallback) {
        if (body == null || body.trim().isEmpty()) {
            return fallback;
        }
        try {
            Map<String, Object> root = MiniJson.parseObject(body);
            String err = MiniJson.asString(root, "error", "");
            if (!err.isEmpty()) {
                return stripEmDash(err);
            }
        } catch (IllegalArgumentException ignored) {
        }
        return fallback;
    }

    private static String readBounded(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int total = 0;
        int n;
        while ((n = in.read(buf)) > 0) {
            int rem = MAX_RESPONSE_BYTES - total;
            if (rem <= 0) {
                break;
            }
            int w = Math.min(n, rem);
            out.write(buf, 0, w);
            total += w;
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    private static long asLong(Map<String, Object> map, String key, long fallback) {
        Object value = map == null ? null : map.get(key);
        if (value instanceof Number) {
            return ((Number) value).longValue();
        }
        if (value != null) {
            try {
                return Long.parseLong(String.valueOf(value).trim());
            } catch (NumberFormatException ignored) {
            }
        }
        return fallback;
    }

    private static String nonNull(String s, String fallback) {
        return s == null ? fallback : s;
    }

    private static String stripEmDash(String s) {
        if (s == null) {
            return "";
        }
        return s.replace(" \u2014 ", ", ").replace("\u2014", ", ");
    }
}
