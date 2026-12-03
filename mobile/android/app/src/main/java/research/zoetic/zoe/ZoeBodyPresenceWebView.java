package research.zoetic.zoe;

import android.annotation.SuppressLint;
import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Sandboxed hardware-accelerated WebGL2 host for Zoe v4 Living Presence.
 *
 * Serves assets strictly from {@code assets/zoe_body/} under {@code https://zoe.local/body/},
 * rejects all external network hosts with HTTP 403, preserves WebGL2 alpha transparency over
 * live CameraX preview when {@code backdropMode="transparent"}, and bridges
 * {@link ZoePresenceState} updates to {@code window.ZoeBodyBridge}.
 */
final class ZoeBodyPresenceWebView extends FrameLayout {

    interface Listener {
        default void onPresencePageReady() {}
        default void onPresenceError(String message) {}
    }

    static final String ASSET_PREFIX = "zoe_body/";
    static final String LOCAL_SCHEME = "https";
    static final String LOCAL_HOST = "zoe.local";
    static final String LOCAL_PATH_PREFIX = "/body/";
    static final String ENTRY_URL = "https://zoe.local/body/index.html";

    private static final Pattern SAFE_TOKEN = Pattern.compile("^[a-zA-Z0-9_-]{1,32}$");

    private WebView webView;
    private volatile boolean committedOriginTrusted;
    private volatile boolean pageReady;
    private volatile boolean destroyed;
    private boolean transparentBackdrop;
    private boolean passThroughTouch;
    private ZoePresenceState pendingState;
    private String pendingMode;
    private String pendingCam;
    private boolean pendingCamSnap;
    private int pendingFocalMm = -1;
    private String pendingBackdrop;
    @Nullable
    private Listener listener;

    ZoeBodyPresenceWebView(@NonNull Context context) {
        this(context, false);
    }

    @SuppressLint("SetJavaScriptEnabled")
    ZoeBodyPresenceWebView(@NonNull Context context, boolean transparent) {
        super(context);
        this.transparentBackdrop = transparent;
        setLayerType(View.LAYER_TYPE_HARDWARE, null);
        setBackgroundColor(transparent ? Color.TRANSPARENT : Color.rgb(12, 9, 17));

        webView = new WebView(context);
        webView.setLayerType(View.LAYER_TYPE_HARDWARE, null);
        applyCanvasBackground(transparent);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setGeolocationEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSafeBrowsingEnabled(true);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        // Must remain false so WebView forwards https://zoe.local/body/* to shouldInterceptRequest;
        // every non-zoe.local request returns HTTP 403 offline.
        settings.setBlockNetworkLoads(false);

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(
                    String origin, GeolocationPermissions.Callback callback) {
                if (callback != null) {
                    callback.invoke(origin, false, false);
                }
            }

            @Override
            public void onPermissionRequest(PermissionRequest request) {
                if (request != null) {
                    request.deny();
                }
            }

            @Override
            public boolean onConsoleMessage(ConsoleMessage consoleMessage) {
                if (consoleMessage != null
                        && consoleMessage.messageLevel() == ConsoleMessage.MessageLevel.ERROR
                        && listener != null) {
                    listener.onPresenceError(consoleMessage.message());
                }
                return super.onConsoleMessage(consoleMessage);
            }
        });

        final AssetManager assets = context.getAssets();
        webView.setWebViewClient(new WebViewClient() {
            @Nullable
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri = request == null ? null : request.getUrl();
                Map<String, String> headers = request == null ? null : request.getRequestHeaders();
                return interceptLocalBodyAsset(assets, uri, headers);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request == null ? null : request.getUrl();
                return !isAllowedBodyUri(uri);
            }

            @Override
            @Deprecated
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !isAllowedBodyUrl(url);
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                committedOriginTrusted = isAllowedBodyUrl(url);
                pageReady = false;
                super.onPageStarted(view, url, favicon);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                committedOriginTrusted = isAllowedBodyUrl(url);
                pageReady = committedOriginTrusted;
                super.onPageFinished(view, url);
                if (committedOriginTrusted && !destroyed) {
                    flushPendingBridgeCalls();
                    if (listener != null) {
                        listener.onPresencePageReady();
                    }
                }
            }

            @Override
            public void onReceivedError(
                    WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request != null && request.isForMainFrame() && listener != null && error != null) {
                    listener.onPresenceError(String.valueOf(error.getDescription()));
                }
            }
        });

        addView(webView, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    void setListener(@Nullable Listener listener) {
        this.listener = listener;
    }

    void loadPresence(
            String mode,
            String cam,
            int focalLengthMm,
            String backdropMode,
            boolean presenceMode,
            boolean cleanMode) {
        if (destroyed || webView == null) return;
        String safeMode = sanitizeMode(mode);
        String safeCam = sanitizeCam(cam);
        int safeFocal = ZoePresenceState.sanitizeFocalLengthMm(focalLengthMm);
        String safeBackdrop = ZoePresenceState.sanitizeBackdropMode(backdropMode);
        applyCanvasBackground(ZoePresenceState.BACKDROP_TRANSPARENT.equals(safeBackdrop));

        StringBuilder url = new StringBuilder(ENTRY_URL)
                .append("?mode=").append(safeMode)
                .append("&cam=").append(safeCam)
                .append("&focal=").append(safeFocal)
                .append("&backdrop=").append(safeBackdrop)
                .append("&presence=").append(presenceMode ? "1" : "0")
                .append("&clean=").append(cleanMode ? "1" : "0")
                .append("&play=1");
        if (ZoePresenceState.BACKDROP_TRANSPARENT.equals(safeBackdrop)) {
            url.append("&transparent=1");
        }
        pageReady = false;
        webView.loadUrl(url.toString());
    }

    void pushPresenceState(@Nullable ZoePresenceState state) {
        if (destroyed || state == null) return;
        if (!isBridgeReady()) {
            pendingState = state;
            return;
        }
        pendingState = null;
        String json = state.toJson();
        evaluateBridge("window.ZoeBodyBridge&&window.ZoeBodyBridge.setPresenceState(" + json + ");");
    }

    void setBackdropMode(@Nullable String backdropMode) {
        if (destroyed) return;
        String safe = ZoePresenceState.sanitizeBackdropMode(backdropMode);
        applyCanvasBackground(ZoePresenceState.BACKDROP_TRANSPARENT.equals(safe));
        if (!isBridgeReady()) {
            pendingBackdrop = safe;
            return;
        }
        pendingBackdrop = null;
        evaluateBridge("window.ZoeBodyBridge&&window.ZoeBodyBridge.setBackdropMode('" + safe + "');");
    }

    void setFocalLengthMm(int focalLengthMm) {
        if (destroyed) return;
        int safe = ZoePresenceState.sanitizeFocalLengthMm(focalLengthMm);
        if (!isBridgeReady()) {
            pendingFocalMm = safe;
            return;
        }
        pendingFocalMm = -1;
        evaluateBridge("window.ZoeBodyBridge&&window.ZoeBodyBridge.setFocalLengthMm(" + safe + ");");
    }

    void setMode(@Nullable String mode) {
        if (destroyed) return;
        String safe = sanitizeMode(mode);
        if (!isBridgeReady()) {
            pendingMode = safe;
            return;
        }
        pendingMode = null;
        evaluateBridge("window.ZoeBodyBridge&&window.ZoeBodyBridge.setMode('" + safe + "');");
    }

    void setCameraPreset(@Nullable String cam, boolean snap) {
        if (destroyed) return;
        String safe = sanitizeCam(cam);
        if (!isBridgeReady()) {
            pendingCam = safe;
            pendingCamSnap = snap;
            return;
        }
        pendingCam = null;
        evaluateBridge("window.ZoeBodyBridge&&window.ZoeBodyBridge.setCameraPreset('" + safe + "'," + snap + ");");
    }

    void setPassThroughTouch(boolean passThrough) {
        this.passThroughTouch = passThrough;
        if (webView != null) {
            webView.setClickable(!passThrough);
            webView.setFocusable(!passThrough);
            webView.setFocusableInTouchMode(!passThrough);
            webView.setOnTouchListener(passThrough ? (v, ev) -> false : null);
        }
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent ev) {
        if (passThroughTouch) {
            return false;
        }
        return super.dispatchTouchEvent(ev);
    }

    void onHostResume() {
        if (webView != null && !destroyed) {
            webView.onResume();
            webView.resumeTimers();
        }
    }

    void onHostPause() {
        if (webView != null && !destroyed) {
            webView.onPause();
        }
    }

    void destroy() {
        if (destroyed) return;
        destroyed = true;
        pageReady = false;
        committedOriginTrusted = false;
        pendingState = null;
        listener = null;
        if (webView != null) {
            removeView(webView);
            webView.stopLoading();
            webView.loadUrl("about:blank");
            webView.clearHistory();
            webView.removeAllViews();
            webView.destroy();
            webView = null;
        }
    }

    private boolean isBridgeReady() {
        return !destroyed && webView != null && committedOriginTrusted && pageReady;
    }

    private void flushPendingBridgeCalls() {
        if (!isBridgeReady()) return;
        if (pendingBackdrop != null) {
            String b = pendingBackdrop;
            pendingBackdrop = null;
            setBackdropMode(b);
        }
        if (pendingMode != null) {
            String m = pendingMode;
            pendingMode = null;
            setMode(m);
        }
        if (pendingCam != null) {
            String c = pendingCam;
            boolean s = pendingCamSnap;
            pendingCam = null;
            setCameraPreset(c, s);
        }
        if (pendingFocalMm > 0) {
            int f = pendingFocalMm;
            pendingFocalMm = -1;
            setFocalLengthMm(f);
        }
        if (pendingState != null) {
            ZoePresenceState st = pendingState;
            pendingState = null;
            pushPresenceState(st);
        }
    }

    private void evaluateBridge(String script) {
        if (webView != null && committedOriginTrusted && !destroyed) {
            webView.evaluateJavascript(script, null);
        }
    }

    private void applyCanvasBackground(boolean transparent) {
        this.transparentBackdrop = transparent;
        int bg = transparent ? Color.TRANSPARENT : Color.rgb(12, 9, 17);
        setBackgroundColor(bg);
        if (webView != null) {
            webView.setBackgroundColor(bg);
        }
    }

    static String sanitizeMode(@Nullable String raw) {
        if (raw == null) return "living";
        String clean = raw.trim().toLowerCase(Locale.US);
        return switch (clean) {
            case "living", "marble", "split", "ecorche", "skeleton", "bronze" -> clean;
            default -> "living";
        };
    }

    static String sanitizeCam(@Nullable String raw) {
        if (raw == null) return "portrait";
        String clean = raw.trim().toLowerCase(Locale.US);
        return switch (clean) {
            case "full", "portrait", "profile", "torso", "back", "bust" -> clean;
            default -> "portrait";
        };
    }

    static boolean isAllowedBodyUri(@Nullable Uri uri) {
        if (uri == null) return false;
        return resolveLocalAssetRelPath(
                uri.getScheme(), uri.getHost(), uri.getUserInfo(), uri.getPort(), uri.getPath()) != null;
    }

    static boolean isAllowedBodyUrl(@Nullable String url) {
        if (url == null || url.trim().isEmpty()) return false;
        try {
            URI parsed = URI.create(url.trim());
            return resolveLocalAssetRelPath(
                    parsed.getScheme(),
                    parsed.getHost(),
                    parsed.getRawUserInfo(),
                    parsed.getPort(),
                    parsed.getRawPath()) != null;
        } catch (IllegalArgumentException err) {
            return false;
        }
    }

    @Nullable
    static String resolveLocalAssetRelPath(
            @Nullable String scheme,
            @Nullable String host,
            @Nullable String userInfo,
            int port,
            @Nullable String path) {
        if (scheme == null || !LOCAL_SCHEME.equalsIgnoreCase(scheme)) {
            return null;
        }
        if (host == null || !LOCAL_HOST.equalsIgnoreCase(host)) {
            return null;
        }
        if (userInfo != null && !userInfo.isEmpty()) {
            return null;
        }
        if (port != -1 && port != 443) {
            return null;
        }
        if (path == null || !path.startsWith(LOCAL_PATH_PREFIX)) {
            return null;
        }
        String rel = path.substring(LOCAL_PATH_PREFIX.length());
        if (rel.isEmpty() || rel.startsWith("/") || rel.contains("..") || rel.contains("\\")) {
            return null;
        }
        String low = rel.toLowerCase(Locale.US);
        if (low.contains("%2e") || low.contains("%2f") || low.contains("%5c") || low.contains("%00")) {
            return null;
        }
        for (int i = 0; i < rel.length(); i++) {
            char c = rel.charAt(i);
            if (c <= 0x1F || c == 0x7F) {
                return null;
            }
        }
        return rel;
    }

    @NonNull
    private static WebResourceResponse interceptLocalBodyAsset(
            AssetManager assets,
            @Nullable Uri uri,
            @Nullable Map<String, String> reqHeaders) {
        String rel = uri == null ? null : resolveLocalAssetRelPath(
                uri.getScheme(), uri.getHost(), uri.getUserInfo(), uri.getPort(), uri.getPath());
        if (rel == null) {
            return forbiddenResponse();
        }
        try {
            String mime = mimeTypeForPath(rel);
            String rangeHeader = findHeaderIgnoreCase(reqHeaders, "Range");
            if (rangeHeader != null && rangeHeader.startsWith("bytes=")) {
                byte[] all = readAssetBytes(assets, ASSET_PREFIX + rel);
                int total = all.length;
                if (total <= 0) {
                    Map<String, String> errHeaders = new HashMap<>();
                    errHeaders.put("Content-Range", "bytes */0");
                    return new WebResourceResponse("text/plain", "UTF-8", 416, "Range Not Satisfiable",
                            errHeaders, new ByteArrayInputStream(new byte[0]));
                }
                String spec = rangeHeader.substring("bytes=".length()).trim();
                int comma = spec.indexOf(',');
                if (comma >= 0) spec = spec.substring(0, comma).trim();
                int dash = spec.indexOf('-');
                int start = 0;
                int end = total - 1;
                if (dash >= 0) {
                    String sStart = spec.substring(0, dash).trim();
                    String sEnd = spec.substring(dash + 1).trim();
                    if (!sStart.isEmpty()) {
                        long parsedStart = Long.parseLong(sStart);
                        start = parsedStart > total ? total : (int) parsedStart;
                    }
                    if (!sEnd.isEmpty()) {
                        long parsedEnd = Long.parseLong(sEnd);
                        end = (int) Math.min((long) total - 1, parsedEnd);
                    }
                }
                if (start < 0 || start >= total || end < start) {
                    Map<String, String> errHeaders = new HashMap<>();
                    errHeaders.put("Content-Range", "bytes */" + total);
                    return new WebResourceResponse("text/plain", "UTF-8", 416, "Range Not Satisfiable",
                            errHeaders, new ByteArrayInputStream(new byte[0]));
                }
                int len = end - start + 1;
                Map<String, String> respHeaders = new HashMap<>();
                respHeaders.put("Accept-Ranges", "bytes");
                respHeaders.put("Content-Range", "bytes " + start + "-" + end + "/" + total);
                respHeaders.put("Content-Length", String.valueOf(len));
                return new WebResourceResponse(mime, null, 206, "Partial Content",
                        respHeaders, new ByteArrayInputStream(all, start, len));
            }

            InputStream in = assets.open(ASSET_PREFIX + rel);
            String encoding = mime.startsWith("text/") || mime.contains("javascript") || mime.contains("svg")
                    ? "UTF-8"
                    : null;
            Map<String, String> respHeaders = new HashMap<>();
            respHeaders.put("Accept-Ranges", "bytes");
            return new WebResourceResponse(mime, encoding, 200, "OK", respHeaders, in);
        } catch (IOException | NumberFormatException notFound) {
            return new WebResourceResponse("text/plain", "UTF-8", 404, "Not Found", null,
                    new ByteArrayInputStream("not found".getBytes(StandardCharsets.UTF_8)));
        }
    }

    private static byte[] readAssetBytes(AssetManager assets, String assetPath) throws IOException {
        try (InputStream in = assets.open(assetPath);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) >= 0) {
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        }
    }

    @Nullable
    private static String findHeaderIgnoreCase(@Nullable Map<String, String> headers, String key) {
        if (headers == null) return null;
        for (Map.Entry<String, String> e : headers.entrySet()) {
            if (e.getKey() != null && e.getKey().equalsIgnoreCase(key)) {
                return e.getValue();
            }
        }
        return null;
    }

    private static WebResourceResponse forbiddenResponse() {
        return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", null,
                new ByteArrayInputStream("offline local presence only".getBytes(StandardCharsets.UTF_8)));
    }

    private static String mimeTypeForPath(String relPath) {
        String low = relPath.toLowerCase(Locale.US);
        if (low.endsWith(".html")) return "text/html";
        if (low.endsWith(".js")) return "application/javascript";
        if (low.endsWith(".css")) return "text/css";
        if (low.endsWith(".json")) return "application/json";
        if (low.endsWith(".svg")) return "image/svg+xml";
        if (low.endsWith(".png")) return "image/png";
        if (low.endsWith(".jpg") || low.endsWith(".jpeg")) return "image/jpeg";
        if (low.endsWith(".webp")) return "image/webp";
        if (low.endsWith(".bin")) return "application/octet-stream";
        return "application/octet-stream";
    }
}
