package research.zoetic.zoe;

import android.content.Context;
import android.content.SharedPreferences;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

final class CloudVisionClient {
    static final String DEFAULT_MODEL = "gemini-2.5-flash";
    static final String[] SUPPORTED_MODELS = {"gemini-2.5-flash", "gemini-2.5-pro"};
    static final double LIVE_TEMPERATURE = 0.55;
    static final int LIVE_MAX_OUTPUT_TOKENS = 220;
    private static final String PREFS = "zoe_cloud_prefs";
    private static final String KEY_API = "gemini_api_key";
    private static final String KEY_MODEL = "gemini_model";
    private static final int MAX_RESPONSE_BYTES = 1_048_576;

    private CloudVisionClient() {
    }

    static String savedApiKey(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_API, "").trim();
    }

    static void saveApiKey(Context context, String apiKey) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putString(KEY_API, apiKey == null ? "" : apiKey.trim()).apply();
    }

    static String savedModel(Context context) {
        String model = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_MODEL, DEFAULT_MODEL);
        for (String supported : SUPPORTED_MODELS) {
            if (supported.equals(model)) {
                return model;
            }
        }
        return DEFAULT_MODEL;
    }

    static void saveModel(Context context, String model) {
        String chosen = DEFAULT_MODEL;
        for (String supported : SUPPORTED_MODELS) {
            if (supported.equals(model)) {
                chosen = supported;
                break;
            }
        }
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putString(KEY_MODEL, chosen).apply();
    }

    static String validateModel(String model) {
        if (model == null || !model.matches("[a-zA-Z0-9._-]{3,64}")) {
            throw new IllegalArgumentException("Unsupported Gemini model identifier");
        }
        return model;
    }

    /**
     * Resolves a low-latency Flash model for live Guided Vision turns.
     * Never silently falls back to slow `gemini-2.5-pro` in real-time camera streaming.
     */
    static String resolveFastVisionModel(Context ctx) {
        if (ctx == null) {
            return DEFAULT_MODEL;
        }
        String live = MultiAiClient.savedLiveVisionModel(ctx);
        if (live != null && live.toLowerCase(Locale.US).contains("flash")) {
            return validateModel(live);
        }
        return DEFAULT_MODEL;
    }

    static String resolveFastVisionModel(SharedPreferences prefs) {
        if (prefs == null) {
            return DEFAULT_MODEL;
        }
        String live = MultiAiClient.savedLiveVisionModel(prefs);
        if (live != null && live.toLowerCase(Locale.US).contains("flash")) {
            return validateModel(live);
        }
        return DEFAULT_MODEL;
    }

    static String buildRequestJson(String prompt, String optionalBase64Jpeg) {
        if (prompt == null || prompt.isBlank()) {
            throw new IllegalArgumentException("Prompt is required");
        }
        List<Object> parts = new ArrayList<>();
        Map<String, Object> textPart = new LinkedHashMap<>();
        textPart.put("text", prompt.trim());
        parts.add(textPart);
        if (optionalBase64Jpeg != null && !optionalBase64Jpeg.isBlank()) {
            Map<String, Object> inlineData = new LinkedHashMap<>();
            inlineData.put("mime_type", "image/jpeg");
            inlineData.put("data", optionalBase64Jpeg);
            Map<String, Object> imagePart = new LinkedHashMap<>();
            imagePart.put("inline_data", inlineData);
            parts.add(imagePart);
        }
        Map<String, Object> content = new LinkedHashMap<>();
        content.put("parts", parts);
        List<Object> contents = new ArrayList<>();
        contents.add(content);
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("contents", contents);
        return MiniJson.stringify(root);
    }

    /**
     * Builds a low-latency multi-turn Gemini vision/text request payload with `systemInstruction`,
     * bounded `history`, `maxOutputTokens: 220`, `temperature: 0.55`, and `thinkingConfig.thinkingBudget: 0`
     * applied strictly when `safeModel.startsWith("gemini-2.5-flash")`.
     */
    static String buildRequestJson(
            String model,
            String systemInstruction,
            String prompt,
            List<ChatHistoryStore.ChatMessage> history,
            String optionalBase64Jpeg) {
        if (prompt == null || prompt.isBlank()) {
            throw new IllegalArgumentException("Prompt is required");
        }
        String safeModel = validateModel(
                model == null || model.trim().isEmpty() ? DEFAULT_MODEL : model.trim());
        String trimmedPrompt = prompt.trim();

        List<Object> contents = new ArrayList<>();
        if (history != null && !history.isEmpty()) {
            int end = history.size();
            ChatHistoryStore.ChatMessage tail = history.get(end - 1);
            if (tail != null && "user".equals(tail.role) && tail.text != null
                    && tail.text.trim().equals(trimmedPrompt)) {
                end--;
            }
            int start = Math.max(0, end - 10);
            for (int i = start; i < end; i++) {
                ChatHistoryStore.ChatMessage msg = history.get(i);
                if (msg == null || msg.text == null || msg.text.trim().isEmpty()) {
                    continue;
                }
                String clean = msg.text.trim();
                if (clean.length() > 1200) {
                    clean = clean.substring(0, 1200) + "...";
                }
                Map<String, Object> histPart = new LinkedHashMap<>();
                histPart.put("text", clean);
                Map<String, Object> histTurn = new LinkedHashMap<>();
                histTurn.put("role", "user".equals(msg.role) ? "user" : "model");
                histTurn.put("parts", Collections.singletonList(histPart));
                contents.add(histTurn);
            }
        }

        List<Object> parts = new ArrayList<>();
        Map<String, Object> textPart = new LinkedHashMap<>();
        textPart.put("text", trimmedPrompt);
        parts.add(textPart);
        if (optionalBase64Jpeg != null && !optionalBase64Jpeg.isBlank()) {
            Map<String, Object> inlineData = new LinkedHashMap<>();
            inlineData.put("mime_type", "image/jpeg");
            inlineData.put("data", optionalBase64Jpeg);
            Map<String, Object> imagePart = new LinkedHashMap<>();
            imagePart.put("inline_data", inlineData);
            parts.add(imagePart);
        }
        Map<String, Object> userTurn = new LinkedHashMap<>();
        userTurn.put("role", "user");
        userTurn.put("parts", parts);
        contents.add(userTurn);

        Map<String, Object> genCfg = new LinkedHashMap<>();
        genCfg.put("temperature", LIVE_TEMPERATURE);
        genCfg.put("maxOutputTokens", LIVE_MAX_OUTPUT_TOKENS);
        if (safeModel.startsWith("gemini-2.5-flash")) {
            Map<String, Object> thinkingCfg = new LinkedHashMap<>();
            thinkingCfg.put("thinkingBudget", 0);
            genCfg.put("thinkingConfig", thinkingCfg);
        }

        Map<String, Object> root = new LinkedHashMap<>();
        if (systemInstruction != null && !systemInstruction.trim().isEmpty()) {
            Map<String, Object> sysPart = new LinkedHashMap<>();
            sysPart.put("text", systemInstruction.trim());
            Map<String, Object> sysInstr = new LinkedHashMap<>();
            sysInstr.put("parts", Collections.singletonList(sysPart));
            root.put("systemInstruction", sysInstr);
        }
        root.put("contents", contents);
        root.put("generationConfig", genCfg);
        return MiniJson.stringify(root);
    }

    static String parseResponseText(String responseJson) {
        String extracted = extractCandidateText(responseJson, true);
        if (extracted.isEmpty()) {
            throw new IllegalArgumentException("Candidate contained no text");
        }
        return extracted;
    }

    private static String extractCandidateText(String responseJson, boolean strictAndTrim) {
        Map<String, Object> root = MiniJson.parseObject(responseJson);
        List<Object> candidates = MiniJson.asArray(root.get("candidates"));
        if (candidates == null || candidates.isEmpty()) {
            if (strictAndTrim) {
                throw new IllegalArgumentException("No candidates returned by Gemini API");
            }
            return "";
        }
        Map<String, Object> first = MiniJson.asObject(candidates.get(0));
        Map<String, Object> content = MiniJson.asObject(first == null ? null : first.get("content"));
        List<Object> parts = MiniJson.asArray(content == null ? null : content.get("parts"));
        if (parts == null || parts.isEmpty()) {
            if (strictAndTrim) {
                throw new IllegalArgumentException("Empty candidate response");
            }
            return "";
        }
        StringBuilder out = new StringBuilder();
        for (Object part : parts) {
            Map<String, Object> partMap = MiniJson.asObject(part);
            if (partMap == null || Boolean.TRUE.equals(partMap.get("thought"))) {
                continue;
            }
            String text = MiniJson.asString(partMap, "text", "");
            if (!text.isEmpty()) {
                if (strictAndTrim && out.length() > 0) {
                    out.append('\n');
                }
                out.append(text);
            }
        }
        return strictAndTrim ? out.toString().trim() : out.toString();
    }

    interface StreamListener {
        void onPartial(String accumulatedText);
    }

    static String parseSseDataLine(String line) {
        if (line == null) {
            return "";
        }
        String trimmed = line.trim();
        if (!trimmed.startsWith("data:")) {
            return "";
        }
        String json = trimmed.substring(5).trim();
        if (json.isEmpty() || "[DONE]".equals(json)) {
            return "";
        }
        try {
            return extractCandidateText(json, false);
        } catch (IllegalArgumentException ignored) {
            return "";
        }
    }

    static String askText(String apiKey, String model, String prompt) throws IOException {
        return invoke(apiKey, model, buildRequestJson(prompt, null));
    }

    static String askVision(String apiKey, String model, String prompt, byte[] jpegBytes) throws IOException {
        if (jpegBytes == null || jpegBytes.length == 0) {
            throw new IOException("No captured frame is ready to send");
        }
        String base64 = Base64.getEncoder().encodeToString(jpegBytes);
        return invoke(apiKey, model, buildRequestJson(prompt, base64));
    }

    static String askVisionStreaming(String apiKey, String model, String prompt,
                                     byte[] jpegBytes, StreamListener listener) throws IOException {
        return askVisionStreaming(apiKey, model, null, prompt, null, jpegBytes, listener);
    }

    static String askVisionStreaming(String apiKey, String model, String systemInstruction,
                                     String prompt, List<ChatHistoryStore.ChatMessage> history,
                                     byte[] jpegBytes, StreamListener listener) throws IOException {
        if (jpegBytes == null || jpegBytes.length == 0) {
            throw new IOException("No captured frame is ready to send");
        }
        if (apiKey == null || apiKey.trim().isEmpty()) {
            throw new IOException("No Gemini API key saved yet.");
        }
        String safeModel = validateModel(model == null || model.isEmpty() ? DEFAULT_MODEL : model);
        String base64 = Base64.getEncoder().encodeToString(jpegBytes);
        String jsonBody = buildRequestJson(safeModel, systemInstruction, prompt, history, base64);
        URL url = new URL("https://generativelanguage.googleapis.com/v1beta/models/"
                + safeModel + ":streamGenerateContent?alt=sse");
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(10_000);
            connection.setReadTimeout(25_000);
            connection.setUseCaches(false);
            connection.setInstanceFollowRedirects(false);
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "text/event-stream");
            connection.setRequestProperty("x-goog-api-key", apiKey.trim());
            byte[] payload = jsonBody.getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(payload.length);
            connection.getOutputStream().write(payload);

            int code = connection.getResponseCode();
            if (code != 200) {
                String response = readBounded(connection.getErrorStream());
                String message = "Cloud Gemini HTTP " + code;
                try {
                    Map<String, Object> errRoot = MiniJson.parseObject(response);
                    Map<String, Object> errObj = MiniJson.asObject(errRoot.get("error"));
                    if (errObj != null) {
                        message = MiniJson.asString(errObj, "message", message);
                    }
                } catch (IllegalArgumentException ignored) {
                }
                throw new IOException(message);
            }
            return consumeSseStream(connection.getInputStream(), listener);
        } finally {
            connection.disconnect();
        }
    }

    static String consumeSseStream(InputStream stream, StreamListener listener) throws IOException {
        if (stream == null) {
            throw new IOException("Empty streaming response from Cloud Gemini");
        }
        StringBuilder acc = new StringBuilder();
        try (java.io.BufferedReader reader = new java.io.BufferedReader(
                new java.io.InputStreamReader(stream, StandardCharsets.UTF_8))) {
            String line;
            int totalChars = 0;
            while ((line = reader.readLine()) != null) {
                totalChars += line.length();
                if (totalChars > MAX_RESPONSE_BYTES) {
                    break;
                }
                String delta = parseSseDataLine(line);
                if (!delta.isEmpty()) {
                    acc.append(delta);
                    if (listener != null) {
                        listener.onPartial(acc.toString());
                    }
                }
            }
        }
        String finalText = acc.toString().trim();
        if (finalText.isEmpty()) {
            throw new IOException("Empty streaming response from Cloud Gemini");
        }
        return finalText;
    }

    private static String invoke(String apiKey, String model, String jsonBody) throws IOException {
        if (apiKey == null || apiKey.trim().isEmpty()) {
            throw new IOException("No Gemini API key saved yet. Add yours in Eliza-GEM Studio or use Show Photo to Gemini.");
        }
        String safeModel = validateModel(model == null || model.isEmpty() ? DEFAULT_MODEL : model);
        URL url = new URL("https://generativelanguage.googleapis.com/v1beta/models/" + safeModel + ":generateContent");
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(10_000);
            connection.setReadTimeout(25_000);
            connection.setUseCaches(false);
            connection.setInstanceFollowRedirects(false);
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("x-goog-api-key", apiKey.trim());
            byte[] payload = jsonBody.getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(payload.length);
            connection.getOutputStream().write(payload);

            int code = connection.getResponseCode();
            InputStream stream = code == 200 ? connection.getInputStream() : connection.getErrorStream();
            String response = readBounded(stream);
            if (code != 200) {
                String message = "Cloud Gemini HTTP " + code;
                try {
                    Map<String, Object> errRoot = MiniJson.parseObject(response);
                    Map<String, Object> errObj = MiniJson.asObject(errRoot.get("error"));
                    if (errObj != null) {
                        message = MiniJson.asString(errObj, "message", message);
                    }
                } catch (IllegalArgumentException ignored) {
                }
                throw new IOException(message);
            }
            return parseResponseText(response);
        } catch (IllegalArgumentException error) {
            throw new IOException("Invalid Cloud Gemini JSON: " + error.getMessage(), error);
        } finally {
            connection.disconnect();
        }
    }

    private static String readBounded(InputStream stream) throws IOException {
        if (stream == null) {
            throw new IOException("Empty response from Cloud Gemini");
        }
        try (InputStream in = stream; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[4096];
            int total = 0;
            int n;
            while ((n = in.read(buf)) >= 0) {
                total += n;
                if (total > MAX_RESPONSE_BYTES) {
                    throw new IOException("Cloud response exceeded 1 MiB");
                }
                out.write(buf, 0, n);
            }
            return out.toString(StandardCharsets.UTF_8.name());
        }
    }
}
