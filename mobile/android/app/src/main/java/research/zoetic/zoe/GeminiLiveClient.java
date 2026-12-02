package research.zoetic.zoe;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

/**
 * Clean-Room Client for the Official Public Google AI Developer Gemini Live WebSocket API
 * (`BidiGenerateContent`).
 *
 * Zero external dependencies: implements RFC 6455 WebSocket framing directly over JDK TLS
 * (`SSLSocketFactory`) pinned strictly to `generativelanguage.googleapis.com:443`.
 * Activated ONLY when the user opts in by saving their own Gemini API key; when offline or
 * unconfigured, Zoe Live Guided Vision runs 100% locally ($0.00).
 */
final class GeminiLiveClient {
    static final String OFFICIAL_HOST = "generativelanguage.googleapis.com";
    static final int OFFICIAL_PORT = 443;
    static final String OFFICIAL_WS_PATH =
            "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent";
    static final String DEFAULT_LIVE_MODEL = "models/gemini-2.0-flash-live-001";
    static final String WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
    static final int MAX_FRAME_BYTES = 2 * 1024 * 1024;
    static final int MAX_JPEG_BYTES = 512 * 1024;

    static final int OPCODE_CONTINUATION = 0x0;
    static final int OPCODE_TEXT = 0x1;
    static final int OPCODE_BINARY = 0x2;
    static final int OPCODE_CLOSE = 0x8;
    static final int OPCODE_PING = 0x9;
    static final int OPCODE_PONG = 0xA;

    interface Listener {
        void onSetupComplete();

        void onTextDelta(String delta);

        void onTurnComplete();

        void onInterrupted();

        void onClosed(String reason);
    }

    static final class ServerEvent {
        final boolean setupComplete;
        final String textDelta;
        final boolean turnComplete;
        final boolean interrupted;

        ServerEvent(boolean setupComplete, String textDelta, boolean turnComplete, boolean interrupted) {
            this.setupComplete = setupComplete;
            this.textDelta = textDelta == null ? "" : textDelta;
            this.turnComplete = turnComplete;
            this.interrupted = interrupted;
        }
    }

    static final class WsFrame {
        final boolean fin;
        final int opcode;
        final byte[] payload;

        WsFrame(boolean fin, int opcode, byte[] payload) {
            this.fin = fin;
            this.opcode = opcode;
            this.payload = payload == null ? new byte[0] : payload;
        }
    }

    static final double LIVE_TEMPERATURE = 0.55;
    static final int LIVE_MAX_OUTPUT_TOKENS = 220;
    private static final int MAX_CONTROL_PAYLOAD_BYTES = 125;

    private final Object writeLock = new Object();
    private final AtomicBoolean connected = new AtomicBoolean(false);
    private final AtomicBoolean setupReady = new AtomicBoolean(false);
    private final AtomicBoolean pendingTurnActive = new AtomicBoolean(false);
    private final AtomicBoolean awaitingFirstDelta = new AtomicBoolean(false);
    private final AtomicLong lastConnectMs = new AtomicLong(-1L);
    private final AtomicLong lastTurnSentMs = new AtomicLong(0L);
    private final AtomicLong lastTurnTtftMs = new AtomicLong(-1L);
    private final AtomicLong lastPongReceivedMs = new AtomicLong(0L);
    private final SecureRandom rng = new SecureRandom();
    private SSLSocket socket;
    private OutputStream outputStream;
    private Thread readerThread;

    boolean isConnected() {
        return connected.get();
    }

    boolean isSetupReady() {
        return connected.get() && setupReady.get();
    }

    boolean hasPendingTurn() {
        return pendingTurnActive.get();
    }

    long getLastConnectMs() {
        return lastConnectMs.get();
    }

    long getLastTurnTtftMs() {
        return lastTurnTtftMs.get();
    }

    long getLastPongReceivedMs() {
        return lastPongReceivedMs.get();
    }

    /**
     * Normalizes and validates an official Gemini Live model resource name.
     */
    static String validateLiveModel(String rawModel) {
        if (rawModel == null || rawModel.trim().isEmpty()) {
            return DEFAULT_LIVE_MODEL;
        }
        String trimmed = rawModel.trim();
        if (!trimmed.startsWith("models/")) {
            trimmed = "models/" + trimmed;
        }
        if (!trimmed.matches("^models/[A-Za-z0-9._-]{3,64}$")) {
            throw new IllegalArgumentException("Unsupported Gemini Live model identifier");
        }
        return trimmed;
    }

    /**
     * RFC 6455 Sec-WebSocket-Accept derivation (SHA-1 + Base64).
     */
    static String computeAcceptKey(String clientKey) {
        if (clientKey == null || clientKey.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing WebSocket client key");
        }
        try {
            MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
            byte[] digest = sha1.digest((clientKey.trim() + WS_GUID).getBytes(StandardCharsets.US_ASCII));
            return Base64.getEncoder().encodeToString(digest);
        } catch (NoSuchAlgorithmException err) {
            throw new IllegalStateException("SHA-1 unavailable", err);
        }
    }

    /**
     * Builds the initial BidiGenerateContent `setup` JSON message with constitutional framing.
     */
    static String buildSetupMessage(String model, String sisterSystemPrompt) {
        String safeModel = validateLiveModel(model);
        String basePrompt = (sisterSystemPrompt == null || sisterSystemPrompt.trim().isEmpty())
                ? "You are Zoe, a live camera and voice research partner."
                : sisterSystemPrompt.trim();
        String framedPrompt = basePrompt
                + "\nLive Guided Vision rules: reply concisely in 1-2 natural spoken sentences directly "
                + "grounded in the live camera frames and conversation. Preserve strict non-clinical "
                + "advisory framing (advisory_only=true, clinical_action_authorized=false, "
                + "sentience_claimed=false, zoe_clone_claimed=false). Avoid em dashes.";

        Map<String, Object> part = new LinkedHashMap<>();
        part.put("text", framedPrompt);
        List<Object> parts = new ArrayList<>();
        parts.add(part);
        Map<String, Object> sysInstr = new LinkedHashMap<>();
        sysInstr.put("parts", parts);

        List<Object> modalities = new ArrayList<>();
        modalities.add("TEXT");
        Map<String, Object> genCfg = new LinkedHashMap<>();
        genCfg.put("responseModalities", modalities);
        genCfg.put("temperature", LIVE_TEMPERATURE);
        genCfg.put("maxOutputTokens", LIVE_MAX_OUTPUT_TOKENS);

        Map<String, Object> setup = new LinkedHashMap<>();
        setup.put("model", safeModel);
        setup.put("generationConfig", genCfg);
        setup.put("systemInstruction", sysInstr);

        Map<String, Object> root = new LinkedHashMap<>();
        root.put("setup", setup);
        return MiniJson.stringify(root);
    }

    /**
     * Builds an official `realtimeInput.mediaChunks` JPEG video frame message (1-2 FPS stream).
     */
    static String buildVideoFrameMessage(byte[] jpegBytes) {
        if (jpegBytes == null || jpegBytes.length == 0) {
            throw new IllegalArgumentException("Empty JPEG frame");
        }
        if (jpegBytes.length > MAX_JPEG_BYTES) {
            throw new IllegalArgumentException("JPEG frame exceeds 512 KiB live streaming cap");
        }
        Map<String, Object> chunk = new LinkedHashMap<>();
        chunk.put("mimeType", "image/jpeg");
        chunk.put("data", Base64.getEncoder().encodeToString(jpegBytes));
        List<Object> chunks = new ArrayList<>();
        chunks.add(chunk);

        Map<String, Object> realtimeInput = new LinkedHashMap<>();
        realtimeInput.put("mediaChunks", chunks);

        Map<String, Object> root = new LinkedHashMap<>();
        root.put("realtimeInput", realtimeInput);
        return MiniJson.stringify(root);
    }

    /**
     * Builds an official `clientContent` user turn message (with optional inline JPEG frame).
     */
    static String buildUserTurnMessage(String userText, byte[] optionalJpegBytes) {
        String clean = userText == null ? "" : userText.trim();
        if (clean.isEmpty()) {
            throw new IllegalArgumentException("Empty user turn text");
        }
        List<Object> parts = new ArrayList<>();
        Map<String, Object> textPart = new LinkedHashMap<>();
        textPart.put("text", clean);
        parts.add(textPart);

        if (optionalJpegBytes != null && optionalJpegBytes.length > 0 && optionalJpegBytes.length <= MAX_JPEG_BYTES) {
            Map<String, Object> inlineData = new LinkedHashMap<>();
            inlineData.put("mimeType", "image/jpeg");
            inlineData.put("data", Base64.getEncoder().encodeToString(optionalJpegBytes));
            Map<String, Object> imgPart = new LinkedHashMap<>();
            imgPart.put("inlineData", inlineData);
            parts.add(imgPart);
        }

        Map<String, Object> turn = new LinkedHashMap<>();
        turn.put("role", "user");
        turn.put("parts", parts);
        List<Object> turns = new ArrayList<>();
        turns.add(turn);

        Map<String, Object> clientContent = new LinkedHashMap<>();
        clientContent.put("turns", turns);
        clientContent.put("turnComplete", true);

        Map<String, Object> root = new LinkedHashMap<>();
        root.put("clientContent", clientContent);
        return MiniJson.stringify(root);
    }

    /**
     * Parses a BidiGenerateContent JSON server message into a typed ServerEvent.
     */
    static ServerEvent parseServerEvent(String json) {
        if (json == null || json.trim().isEmpty()) {
            return new ServerEvent(false, "", false, false);
        }
        Map<String, Object> root = MiniJson.parseObject(json);
        boolean setupDone = root.containsKey("setupComplete");
        boolean turnComplete = false;
        boolean interrupted = false;
        StringBuilder delta = new StringBuilder();

        Map<String, Object> serverContent = MiniJson.asObject(root.get("serverContent"));
        if (serverContent != null) {
            turnComplete = Boolean.TRUE.equals(serverContent.get("turnComplete"));
            interrupted = Boolean.TRUE.equals(serverContent.get("interrupted"));
            Map<String, Object> modelTurn = MiniJson.asObject(serverContent.get("modelTurn"));
            if (modelTurn != null) {
                List<Object> parts = MiniJson.asArray(modelTurn.get("parts"));
                if (parts != null) {
                    for (Object p : parts) {
                        Map<String, Object> pm = MiniJson.asObject(p);
                        if (pm != null) {
                            String txt = MiniJson.asString(pm, "text", "");
                            if (!txt.isEmpty()) {
                                delta.append(txt);
                            }
                        }
                    }
                }
            }
        }
        return new ServerEvent(setupDone, delta.toString(), turnComplete, interrupted);
    }

    /**
     * Encodes a masked client-to-server RFC 6455 WebSocket frame.
     */
    static byte[] encodeClientFrame(int opcode, byte[] payload, byte[] maskKey4) {
        byte[] data = payload == null ? new byte[0] : payload;
        if (data.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException("WebSocket frame exceeds 2 MiB limit");
        }
        if (maskKey4 == null || maskKey4.length != 4) {
            throw new IllegalArgumentException("RFC 6455 requires a 4-byte mask key");
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream(data.length + 14);
        out.write(0x80 | (opcode & 0x0F));
        int len = data.length;
        if (len <= 125) {
            out.write(0x80 | len);
        } else if (len <= 65535) {
            out.write(0x80 | 126);
            out.write((len >> 8) & 0xFF);
            out.write(len & 0xFF);
        } else {
            out.write(0x80 | 127);
            for (int shift = 56; shift >= 0; shift -= 8) {
                out.write((int) (((long) len >>> shift) & 0xFFL));
            }
        }
        out.write(maskKey4, 0, 4);
        for (int i = 0; i < len; i++) {
            out.write((data[i] ^ maskKey4[i & 3]) & 0xFF);
        }
        return out.toByteArray();
    }

    /**
     * Decodes a single RFC 6455 WebSocket frame from an InputStream (supports masked or unmasked).
     */
    static WsFrame decodeServerFrame(InputStream in) throws IOException {
        int b0 = in.read();
        if (b0 < 0) {
            throw new EOFException("WebSocket stream closed");
        }
        int b1 = in.read();
        if (b1 < 0) {
            throw new EOFException("Truncated WebSocket frame header");
        }
        boolean fin = (b0 & 0x80) != 0;
        int opcode = b0 & 0x0F;
        boolean masked = (b1 & 0x80) != 0;
        long len = b1 & 0x7F;
        if (len == 126) {
            int hi = readByteOrEof(in);
            int lo = readByteOrEof(in);
            len = ((hi & 0xFF) << 8) | (lo & 0xFF);
        } else if (len == 127) {
            len = 0L;
            for (int i = 0; i < 8; i++) {
                len = (len << 8) | (readByteOrEof(in) & 0xFFL);
            }
        }
        if (len < 0 || len > MAX_FRAME_BYTES) {
            throw new IOException("WebSocket payload size out of bounds: " + len);
        }
        byte[] mask = null;
        if (masked) {
            mask = new byte[4];
            readFully(in, mask);
        }
        byte[] payload = new byte[(int) len];
        if (len > 0) {
            readFully(in, payload);
            if (mask != null) {
                for (int i = 0; i < payload.length; i++) {
                    payload[i] = (byte) (payload[i] ^ mask[i & 3]);
                }
            }
        }
        return new WsFrame(fin, opcode, payload);
    }

    /**
     * Parses RFC 6455 OPCODE_CLOSE payload (optional 2-byte big-endian status code + UTF-8 reason).
     */
    static String parseCloseReason(byte[] payload) {
        if (payload == null || payload.length == 0) {
            return "server_close";
        }
        if (payload.length == 1) {
            return "close_code_truncated";
        }
        int code = ((payload[0] & 0xFF) << 8) | (payload[1] & 0xFF);
        String detail = "";
        if (payload.length > 2) {
            detail = new String(payload, 2, payload.length - 2, StandardCharsets.UTF_8).trim();
        }
        return detail.isEmpty() ? ("close_" + code) : ("close_" + code + ": " + detail);
    }

    /**
     * Opens a TLS WebSocket session to the official Google AI Gemini Live endpoint and sends `setup`.
     */
    void connect(String apiKey, String model, String sisterSystemPrompt, Listener listener) throws IOException {
        close();
        if (apiKey == null || apiKey.trim().isEmpty()) {
            throw new IOException("Gemini API key is required for Gemini Live WebSocket");
        }
        long connectStart = System.currentTimeMillis();
        String safeModel = validateLiveModel(model);
        SSLSocketFactory factory = (SSLSocketFactory) SSLSocketFactory.getDefault();
        SSLSocket tls = (SSLSocket) factory.createSocket();
        try {
            SSLParameters params = tls.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            List<javax.net.ssl.SNIServerName> sni = new ArrayList<>();
            sni.add(new SNIHostName(OFFICIAL_HOST));
            params.setServerNames(sni);
            tls.setSSLParameters(params);
            tls.setTcpNoDelay(true);
            tls.setKeepAlive(true);
            tls.connect(new InetSocketAddress(OFFICIAL_HOST, OFFICIAL_PORT), 8_000);
            tls.setTcpNoDelay(true);
            tls.setSoTimeout(30_000);
            tls.startHandshake();

            byte[] nonce = new byte[16];
            rng.nextBytes(nonce);
            String wsKey = Base64.getEncoder().encodeToString(nonce);
            String expectedAccept = computeAcceptKey(wsKey);

            OutputStream out = tls.getOutputStream();
            BufferedInputStream in = new BufferedInputStream(tls.getInputStream(), 16_384);
            String req = "GET " + OFFICIAL_WS_PATH + " HTTP/1.1\r\n"
                    + "Host: " + OFFICIAL_HOST + "\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Key: " + wsKey + "\r\n"
                    + "Sec-WebSocket-Version: 13\r\n"
                    + "x-goog-api-key: " + apiKey.trim() + "\r\n"
                    + "\r\n";
            out.write(req.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            String statusLine = readHeaderLine(in);
            if (statusLine == null || !statusLine.contains("101")) {
                throw new IOException("Gemini Live WebSocket handshake rejected: " + statusLine);
            }
            boolean acceptMatched = false;
            String line;
            while ((line = readHeaderLine(in)) != null && !line.isEmpty()) {
                int colon = line.indexOf(':');
                if (colon > 0) {
                    String name = line.substring(0, colon).trim();
                    String val = line.substring(colon + 1).trim();
                    if ("Sec-WebSocket-Accept".equalsIgnoreCase(name) && expectedAccept.equals(val)) {
                        acceptMatched = true;
                    }
                }
            }
            if (!acceptMatched) {
                throw new IOException("WebSocket handshake missing valid Sec-WebSocket-Accept");
            }

            tls.setSoTimeout(0); // blocking reader thread until close
            synchronized (writeLock) {
                this.socket = tls;
                this.outputStream = out;
                this.connected.set(true);
                this.setupReady.set(false);
                this.pendingTurnActive.set(false);
                this.awaitingFirstDelta.set(false);
                this.lastTurnSentMs.set(0L);
                this.lastTurnTtftMs.set(-1L);
            }
            sendText(buildSetupMessage(safeModel, sisterSystemPrompt));
            lastConnectMs.set(Math.max(0L, System.currentTimeMillis() - connectStart));

            Thread t = new Thread(() -> runReadLoop(in, listener), "zoe-gemini-live-ws");
            t.setDaemon(true);
            readerThread = t;
            t.start();
        } catch (IOException err) {
            connected.set(false);
            setupReady.set(false);
            try {
                tls.close();
            } catch (IOException ignored) {
            }
            throw err;
        }
    }

    void sendVideoFrame(byte[] jpegBytes) throws IOException {
        if (!isSetupReady()) {
            return;
        }
        sendText(buildVideoFrameMessage(jpegBytes));
    }

    void sendUserTurn(String userText, byte[] optionalJpegBytes) throws IOException {
        if (!isSetupReady()) {
            throw new IOException("Gemini Live session is not ready");
        }
        String payload = buildUserTurnMessage(userText, optionalJpegBytes);
        lastTurnSentMs.set(System.currentTimeMillis());
        awaitingFirstDelta.set(true);
        pendingTurnActive.set(true);
        try {
            sendText(payload);
        } catch (IOException err) {
            pendingTurnActive.set(false);
            awaitingFirstDelta.set(false);
            throw err;
        }
    }

    /**
     * Resets ONLY local pending-turn state/buffers on barge-in.
     * Never emits undocumented JSON root keys onto the BidiGenerateContent WebSocket.
     */
    void sendInterrupt() {
        clearPendingTurn();
    }

    void clearPendingTurn() {
        pendingTurnActive.set(false);
        awaitingFirstDelta.set(false);
        lastTurnSentMs.set(0L);
    }

    void sendPing(byte[] payload) throws IOException {
        byte[] safe = payload == null ? new byte[0] : payload;
        if (safe.length > MAX_CONTROL_PAYLOAD_BYTES) {
            byte[] trimmed = new byte[MAX_CONTROL_PAYLOAD_BYTES];
            System.arraycopy(safe, 0, trimmed, 0, MAX_CONTROL_PAYLOAD_BYTES);
            safe = trimmed;
        }
        sendRawFrame(OPCODE_PING, safe);
    }

    void sendText(String json) throws IOException {
        byte[] payload = json.getBytes(StandardCharsets.UTF_8);
        sendRawFrame(OPCODE_TEXT, payload);
    }

    private void sendRawFrame(int opcode, byte[] payload) throws IOException {
        synchronized (writeLock) {
            if (!connected.get() || outputStream == null) {
                throw new IOException("WebSocket not connected");
            }
            byte[] mask = new byte[4];
            rng.nextBytes(mask);
            byte[] wire = encodeClientFrame(opcode, payload, mask);
            outputStream.write(wire);
            outputStream.flush();
        }
    }

    void close() {
        boolean wasConnected = connected.getAndSet(false);
        setupReady.set(false);
        clearPendingTurn();
        synchronized (writeLock) {
            if (wasConnected && outputStream != null) {
                try {
                    byte[] mask = new byte[4];
                    rng.nextBytes(mask);
                    outputStream.write(encodeClientFrame(OPCODE_CLOSE, new byte[0], mask));
                    outputStream.flush();
                } catch (IOException ignored) {
                }
            }
            if (socket != null) {
                try {
                    socket.close();
                } catch (IOException ignored) {
                }
                socket = null;
            }
            outputStream = null;
        }
        Thread t = readerThread;
        readerThread = null;
        if (t != null && t != Thread.currentThread()) {
            t.interrupt();
        }
    }

    void pumpFramesForTest(InputStream in, OutputStream out, Listener listener) {
        synchronized (writeLock) {
            this.outputStream = out;
            this.connected.set(true);
            this.setupReady.set(false);
        }
        runReadLoop(in, listener);
    }

    private void runReadLoop(InputStream in, Listener listener) {
        String closeReason = "closed";
        ByteArrayOutputStream fragmented = new ByteArrayOutputStream();
        int fragmentedOpcode = -1;
        try {
            while (connected.get()) {
                WsFrame frame = decodeServerFrame(in);
                if (frame.opcode == OPCODE_CLOSE) {
                    closeReason = parseCloseReason(frame.payload);
                    break;
                }
                if (frame.opcode == OPCODE_PING) {
                    byte[] pongPayload = frame.payload;
                    if (pongPayload.length > MAX_CONTROL_PAYLOAD_BYTES) {
                        byte[] trimmed = new byte[MAX_CONTROL_PAYLOAD_BYTES];
                        System.arraycopy(pongPayload, 0, trimmed, 0, MAX_CONTROL_PAYLOAD_BYTES);
                        pongPayload = trimmed;
                    }
                    try {
                        sendRawFrame(OPCODE_PONG, pongPayload);
                    } catch (IOException ignored) {
                    }
                    continue;
                }
                if (frame.opcode == OPCODE_PONG) {
                    lastPongReceivedMs.set(System.currentTimeMillis());
                    continue;
                }
                byte[] messageBytes;
                if (frame.opcode == OPCODE_TEXT || frame.opcode == OPCODE_BINARY) {
                    if (fragmentedOpcode != -1) {
                        fragmented.reset();
                        fragmentedOpcode = -1;
                    }
                    if (frame.fin) {
                        messageBytes = frame.payload;
                    } else {
                        fragmented.write(frame.payload);
                        fragmentedOpcode = frame.opcode;
                        continue;
                    }
                } else if (frame.opcode == OPCODE_CONTINUATION && fragmentedOpcode != -1) {
                    if (fragmented.size() + frame.payload.length > MAX_FRAME_BYTES) {
                        closeReason = "oversize_fragment";
                        break;
                    }
                    fragmented.write(frame.payload);
                    if (!frame.fin) {
                        continue;
                    }
                    messageBytes = fragmented.toByteArray();
                    fragmented.reset();
                    fragmentedOpcode = -1;
                } else {
                    continue;
                }

                String text = new String(messageBytes, StandardCharsets.UTF_8);
                try {
                    ServerEvent ev = parseServerEvent(text);
                    if (ev.setupComplete) {
                        setupReady.set(true);
                        if (listener != null) listener.onSetupComplete();
                    }
                    if (ev.interrupted) {
                        clearPendingTurn();
                        if (listener != null) {
                            listener.onInterrupted();
                        }
                    }
                    if (!ev.textDelta.isEmpty()) {
                        if (awaitingFirstDelta.compareAndSet(true, false)) {
                            long sent = lastTurnSentMs.get();
                            if (sent > 0L) {
                                lastTurnTtftMs.set(Math.max(0L, System.currentTimeMillis() - sent));
                            }
                        }
                        if (listener != null) {
                            listener.onTextDelta(ev.textDelta);
                        }
                    }
                    if (ev.turnComplete) {
                        pendingTurnActive.set(false);
                        awaitingFirstDelta.set(false);
                        if (listener != null) {
                            listener.onTurnComplete();
                        }
                    }
                } catch (IllegalArgumentException ignored) {
                }
            }
        } catch (IOException err) {
            closeReason = err.getMessage() == null ? "io_error" : err.getMessage();
        } finally {
            close();
            if (listener != null) {
                listener.onClosed(closeReason);
            }
        }
    }

    private static int readByteOrEof(InputStream in) throws IOException {
        int b = in.read();
        if (b < 0) {
            throw new EOFException("Unexpected EOF in WebSocket frame");
        }
        return b;
    }

    private static void readFully(InputStream in, byte[] dst) throws IOException {
        int off = 0;
        while (off < dst.length) {
            int n = in.read(dst, off, dst.length - off);
            if (n < 0) {
                throw new EOFException("Truncated WebSocket payload");
            }
            off += n;
        }
    }

    private static String readHeaderLine(InputStream in) throws IOException {
        ByteArrayOutputStream buf = new ByteArrayOutputStream(128);
        int prev = -1;
        int cur;
        while ((cur = in.read()) >= 0) {
            if (cur == '\n') {
                byte[] raw = buf.toByteArray();
                int len = (prev == '\r' && raw.length > 0) ? raw.length - 1 : raw.length;
                return new String(raw, 0, len, StandardCharsets.US_ASCII);
            }
            buf.write(cur);
            if (buf.size() > 8192) {
                throw new IOException("HTTP upgrade header line too long");
            }
            prev = cur;
        }
        return buf.size() == 0 ? null : buf.toString(StandardCharsets.US_ASCII.name());
    }
}
