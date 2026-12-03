package research.zoetic.zoe;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

/**
 * Sanctioned Loopback Bridge Client connecting Pixel Zoe App to Workstation Ablation HeadlessEngine
 * over USB ADB reverse (`adb reverse tcp:8778 tcp:8778`, `http://127.0.0.1:8778`).
 *
 * Security invariants:
 *   - Rejects cleartext remote HTTP and metadata SSRF URLs via AblationDefensiveShield.inspectUrl.
 *   - Bounds payload sizes and response buffers strictly.
 *   - Gracefully reports offline state so Pixel 7 always operates 100% standalone on-device.
 */
final class AblationBridgeClient {
    static final String DEFAULT_BRIDGE_ENDPOINT = "http://127.0.0.1:8778";
    private static final int MAX_UPLOAD_BYTES = 4 * 1024 * 1024;
    private static final int MAX_RESPONSE_BYTES = 1_048_576;

    static final class BridgeStatus {
        final boolean reachable;
        final String endpoint;
        final String engineLabel;
        final int analyzersCount;
        final int modulesCount;
        final int sweepsCount;
        final String merkleHead;
        final String safetyContract;
        final String message;

        BridgeStatus(boolean reachable, String endpoint, String engineLabel, int analyzersCount,
                     int modulesCount, int sweepsCount, String merkleHead, String safetyContract, String message) {
            this.reachable = reachable;
            this.endpoint = endpoint == null ? "" : endpoint;
            this.engineLabel = engineLabel == null ? "" : engineLabel;
            this.analyzersCount = analyzersCount;
            this.modulesCount = modulesCount;
            this.sweepsCount = sweepsCount;
            this.merkleHead = merkleHead == null ? "" : merkleHead;
            this.safetyContract = safetyContract == null ? "" : safetyContract;
            this.message = message == null ? "" : message;
        }
    }

    static final class WorkstationResult {
        final boolean ok;
        final String filename;
        final String format;
        final String arch;
        final String sha256;
        final String merkleReceipt;
        final String zoeSummary;
        final String rawJson;
        final String error;

        WorkstationResult(boolean ok, String filename, String format, String arch, String sha256,
                          String merkleReceipt, String zoeSummary, String rawJson, String error) {
            this.ok = ok;
            this.filename = filename == null ? "" : filename;
            this.format = format == null ? "" : format;
            this.arch = arch == null ? "" : arch;
            this.sha256 = sha256 == null ? "" : sha256;
            this.merkleReceipt = merkleReceipt == null ? "" : merkleReceipt;
            this.zoeSummary = zoeSummary == null ? "" : zoeSummary;
            this.rawJson = rawJson == null ? "" : rawJson;
            this.error = error == null ? "" : error;
        }
    }

    static String validateEndpoint(String rawEndpoint) {
        String candidate = (rawEndpoint == null || rawEndpoint.trim().isEmpty())
                ? DEFAULT_BRIDGE_ENDPOINT : rawEndpoint.trim();
        while (candidate.endsWith("/")) {
            candidate = candidate.substring(0, candidate.length() - 1);
        }
        AblationDefensiveShield.UrlVerdict verdict = AblationDefensiveShield.inspectUrl(candidate);
        if (!verdict.allowed) {
            throw new IllegalArgumentException("Blocked bridge endpoint: " + verdict.reason);
        }
        return verdict.normalizedUrl;
    }

    BridgeStatus probeHealth(String endpoint) {
        String base;
        try {
            base = validateEndpoint(endpoint);
        } catch (IllegalArgumentException err) {
            return new BridgeStatus(false, endpoint, "", 0, 0, 0, "", "", err.getMessage());
        }
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(base + "/api/ablation/health").openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(1200);
            conn.setReadTimeout(2000);
            conn.setRequestProperty("Accept", "application/json");
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                return new BridgeStatus(false, base, "", 0, 0, 0, "", "", "HTTP " + code);
            }
            String body = readBounded(conn.getInputStream());
            Map<String, Object> obj = parseObject(body);
            return new BridgeStatus(
                    true,
                    base,
                    str(obj.get("engine"), "Ablation Headless + Zoe Safety Net"),
                    num(obj.get("analyzers"), 343),
                    num(obj.get("modules"), 102),
                    num(obj.get("sweeps"), 14),
                    str(obj.get("merkle_head_sha384"), ""),
                    str(obj.get("safety_contract"), "ablation-zoe-safety-net/v1"),
                    "Workstation USB Bridge Connected");
        } catch (Exception err) {
            return new BridgeStatus(false, base, "", 0, 0, 0, "", "",
                    "Standalone Pixel mode (plug USB & run zoe-ablation-pixel to link workstation)");
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    WorkstationResult analyzeSample(String endpoint, String filename, byte[] bytes, String prompt) {
        String base;
        try {
            base = validateEndpoint(endpoint);
        } catch (IllegalArgumentException err) {
            return new WorkstationResult(false, filename, "", "", "", "", "", "", err.getMessage());
        }
        if (bytes == null || bytes.length == 0) {
            return new WorkstationResult(false, filename, "", "", "", "", "", "", "Sample is empty");
        }
        if (bytes.length > MAX_UPLOAD_BYTES) {
            return new WorkstationResult(false, filename, "", "", "", "", "", "",
                    "Sample exceeds 4 MB USB bridge cap; use on-device AblationMobileEngine for large APKs");
        }

        String safeName = (filename == null || filename.trim().isEmpty()) ? "sample.bin" : filename.trim();
        String safePrompt = prompt == null ? "" : AblationDefensiveShield.redactSecretsForEgress(prompt).redactedText;
        String b64 = Base64.getEncoder().encodeToString(bytes);

        Map<String, Object> reqMap = new LinkedHashMap<>();
        reqMap.put("filename", safeName);
        reqMap.put("content_base64", b64);
        reqMap.put("prompt", safePrompt);
        byte[] payload = MiniJson.stringify(reqMap).getBytes(StandardCharsets.UTF_8);

        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(base + "/api/ablation/analyze").openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(2500);
            conn.setReadTimeout(20000);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("Accept", "application/json");
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload);
            }
            int code = conn.getResponseCode();
            InputStream stream = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
            String body = stream == null ? "" : readBounded(stream);
            if (code < 200 || code >= 300) {
                return new WorkstationResult(false, safeName, "", "", "", "", "", body,
                        "Workstation bridge returned HTTP " + code);
            }
            Map<String, Object> obj = parseObject(body);
            String fmt = str(obj.get("format"), "unknown");
            String arch = str(obj.get("arch"), "unknown");
            String sha = str(obj.get("sha256"), "");
            String receipt = "";
            Object recObj = obj.get("receipt");
            if (recObj instanceof Map<?, ?>) {
                receipt = str(((Map<?, ?>) recObj).get("receipt_sha384"), "");
            }
            String summary = "";
            Object zoeObj = obj.get("zoe_triage");
            if (zoeObj instanceof Map<?, ?>) {
                summary = str(((Map<?, ?>) zoeObj).get("response"), "");
            }
            return new WorkstationResult(true, safeName, fmt, arch, sha, receipt, summary, body, "");
        } catch (Exception err) {
            return new WorkstationResult(false, safeName, "", "", "", "", "", "",
                    "Workstation bridge unreachable: " + err.getMessage());
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static String readBounded(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int total = 0;
        int n;
        while ((n = in.read(buf)) > 0) {
            int rem = MAX_RESPONSE_BYTES - total;
            if (rem <= 0) break;
            int w = Math.min(n, rem);
            out.write(buf, 0, w);
            total += w;
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> parseObject(String json) {
        try {
            Object parsed = MiniJson.parse(json);
            if (parsed instanceof Map<?, ?>) {
                return (Map<String, Object>) parsed;
            }
        } catch (Exception ignored) {
        }
        return new LinkedHashMap<>();
    }

    private static String str(Object v, String fallback) {
        if (v == null) return fallback;
        String s = String.valueOf(v).trim();
        return s.isEmpty() ? fallback : s;
    }

    private static int num(Object v, int fallback) {
        if (v instanceof Number) return ((Number) v).intValue();
        try {
            return Integer.parseInt(String.valueOf(v).trim());
        } catch (Exception ignored) {
            return fallback;
        }
    }
}
