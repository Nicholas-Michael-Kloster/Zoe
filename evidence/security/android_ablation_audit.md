# Zoe Android (`research.zoetic.zoe`) Ablation Defensive Security Audit

- **Timestamp (UTC):** `2026-12-02T17:11:15Z`
- **APK:** `mobile/android/app/build/outputs/apk/debug/app-debug.apk` (`sha256: 5f265d99cb7561459fe03f9976c25e4d06ebdbaf2d4aae16417a8665b2cdd6d2`)
- **Council:** Lead `zoe (0,0)` | Support `mono (2,-1)` | Verifier `sage (-1,1)`
- **Analyzer:** `zoe-monorepo/components/ablation` (`DexAnalyzer`, `SourceSinkScanner`, `APKJNIMapper`)
- **Gradle Verification:** `testDebugUnitTest assembleDebug` PASS (`104/104` tests passed, including `SecurityAuditRegressionTest` `6/6`)
- **Unwaived First-Party CRITICAL/HIGH Defects:** `0`

## 1. Pre-Fix Baseline vs. Post-Fix Scan Summary

| Metric | Pre-Fix Baseline | Post-Fix Verified | Notes |
| :--- | :---: | :---: | :--- |
| `SourceSinkScanner` (`app/src/main`) | `0` | `0` | Zero dangerous source-sink patterns in first-party Java/XML |
| `DexAnalyzer` Total | `478` | `479` | Includes bundled AndroidX, Kotlin, OkHttp3, Guava, ARCore/MLKit |
| `DexAnalyzer` `CRITICAL` | `2` | `2` | `1` third-party OkHttp3 `SSLv3` enum; `1` controlled `ZoeNativeBridge` |
| `DexAnalyzer` `HIGH` | `8` | `8` | `0` unwaived first-party defects (see triage table) |
| `DexAnalyzer` `MEDIUM` | `440` | `441` | Primarily Kotlin/AndroidX `Function*.invoke()` false positives |
| `DexAnalyzer` `LOW` | `11` | `11` | Localhost `127.0.0.1` ports, `AES/GCM/NoPadding`, RFC6455 `SHA-1` |
| `DexAnalyzer` `INFO` | `17` | `17` | Standard permissions and crypto/network API references |
| `APKJNIMapper` First-Party Native | `0` | `0` | Multi-DEX (`4` DEX files); `0` native methods in `research.zoetic.zoe.*` |

## 2. Remediated First-Party Vulnerabilities

1. **`ZoeSignalCrypto.java` (Fail-Closed Vault Encryption):** Removed silent `return plaintext;` fallback in `encryptForVault()`; all encryption or key failures now throw `IllegalStateException`. Gated non-Keystore fallback strictly to `!isHardwareKeystoreActive()` so Android devices never silently downgrade `AndroidKeyStore` to `SharedPreferences` keys. Added `encryptForVaultWithKey` / `decryptFromVaultWithKey` fail-closed primitives and zeroized ephemeral ECDH/HKDF/ratchet secret buffers in `sealForPeer`/`openFromPeer`, and fixed `aesGcmDecrypt` minimum blob length (`< GCM_IV_BYTES + 16`) for empty plaintext round-trips.
2. **`BrainObservatoryActivity.java` (WebView & JS Bridge Hardening):** Preserved `https://zoe.local/brain/index.html` and `setBlockNetworkLoads(false)` so local intercepted assets render without `net::ERR_ACCESS_DENIED`, while enforcing `https` scheme + `zoe.local` host + no userinfo/custom port + strict path-traversal rejection (`..`, `%2e`, `%2f`, `%5c`, `%00`, `\`, control chars) in both `shouldInterceptRequest` (`403`) and `shouldOverrideUrlLoading`. Hardened `WebSettings` (`setAllowFileAccessFromFileURLs(false)`, `setAllowUniversalAccessFromFileURLs(false)`, `setGeolocationEnabled(false)`, `setMixedContentMode(MIXED_CONTENT_NEVER_ALLOW)`, `setSafeBrowsingEnabled(true)`), denied WebChromeClient permission/geolocation requests, added UI-thread origin checks + text bounds/control-char sanitization in `ZoeNeuroBridge`, and enforced tab allowlist + `escapeJs` on intent navigation.
3. **`network_security_config.xml` (Loopback-Scoped Cleartext Policy):** Enforced `cleartextTrafficPermitted="false"` globally with system `<trust-anchors>`, permitting cleartext strictly for `127.0.0.1`, `localhost`, and `10.0.2.2` (`includeSubdomains="false"`).
4. **`SecurityAuditRegressionTest.java`:** Added `6` JUnit regression tests covering fail-closed vault encryption, AEAD tamper rejection, Signal peer envelope confidentiality & safety numbers, BrainObservatory URL/origin/path-traversal pinning, and JS-bridge/intent injection sanitization.

## 3. CRITICAL & HIGH Finding Triage & Explicit Waivers

| Severity | Category | Caller / Component | Disposition | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| `CRITICAL` | `api/webview/js_bridge` | `research.zoetic.zoe.BrainObservatoryActivity` | `REMEDIATED_AND_WAIVED_WITH_CONTROLS` | WebView JS bridge ZoeNativeBridge is strictly confined to offline APK assets at https://zoe.local/brain/. shouldInterceptRequest returns 403 for all non-https, non-zoe.local, userinfo/custom-port, or traversal requests; shouldOverrideUrlLoading blocks external navigations; WebSettings disables file/content/universal-file access and geolocation, enforces MIXED_CONTENT_NEVER_ALLOW and SafeBrowsing; WebChromeClient denies permission/geolocation prompts; ZoeNeuroBridge verifies trusted origin on UI thread and sanitizes/bounds speak/openChat inputs. |
| `CRITICAL` | `crypto/tls/SSLv3` | `okhttp3.TlsVersion (classes4.dex)` | `WAIVED_THIRD_PARTY` | String literal 'SSLv3' resides in bundled OkHttp3 TlsVersion enum constants in classes4.dex. Zoe first-party networking does not configure SSLv3. |
| `HIGH` | `manifest/debug` | `AndroidManifest.xml (debug variant)` | `WAIVED_DEBUG_BUILD` | android:debuggable=true is injected automatically by the Gradle assembleDebug build variant for development and Pixel 7 ADB verification; release builds omit debuggable. |
| `HIGH` | `manifest/exported_activity` | `research.zoetic.zoe.MainActivity` | `WAIVED_MANIFEST_REQUIRED` | MainActivity is the required android.intent.action.MAIN / LAUNCHER entrypoint. Optional extras (zoe_start_view, initial_prompt, sister_id) only route to internal Zoe activities without exposing sensitive data or privileged actions. |
| `HIGH` | `manifest/exported_activity` | `research.zoetic.zoe.ZoeLiveActivity` | `WAIVED_MANIFEST_REQUIRED` | ZoeLiveActivity is the required android.intent.action.ASSIST entrypoint. EXTRA_START_SCREENSHARE only triggers startScreenShareFlow(), which still requires interactive user consent via MediaProjectionManager.createScreenCaptureIntent(). |
| `HIGH` | `api/webview/js_enabled` | `research.zoetic.zoe.BrainObservatoryActivity` | `REMEDIATED_AND_WAIVED_WITH_CONTROLS` | JavaScript is required by the offline Three.js WebGL2 3D Brain Observatory and offline Q&A UI. Isolated to https://zoe.local/brain/ local asset origin with all external origins blocked (403) and file/content URLs disabled. |
| `HIGH` | `api/webview/eval_js` | `research.zoetic.zoe.BrainObservatoryActivity` | `REMEDIATED_AND_WAIVED_WITH_CONTROLS` | evaluateJavascript only executes after committedOriginTrusted is verified; tab identifiers are validated against ^[a-zA-Z0-9_-]{1,40}$ (sanitizeTabName) and focus queries are bounded (<=200 chars) and escaped (escapeJs) against quote, HTML tag, control-char, and Unicode line-separator breakout. |
| `HIGH` | `crypto/tls/TLSv1.1` | `okhttp3.TlsVersion (classes4.dex)` | `WAIVED_THIRD_PARTY` | String literal 'TLSv1.1' resides in bundled OkHttp3 TlsVersion enum constants in classes4.dex. Zoe first-party networking uses platform default TLS 1.2/1.3. |
| `HIGH` | `api/dyn_load/DexClassLoader` | `com.google.vr.dynamite.client.DynamiteClient (classes4.dex)` | `WAIVED_THIRD_PARTY` | Bundled Google ARCore/VR Dynamite client library in classes4.dex. Zero DexClassLoader calls exist in research.zoetic.zoe.*. |
| `HIGH` | `api/exec/Runtime` | `com.google.common.util.concurrent.MoreExecutors$Application (classes4.dex)` | `WAIVED_THIRD_PARTY` | Bundled Guava executor shutdown hook registration (Runtime.addShutdownHook) in classes4.dex. Zero Runtime.exec or ProcessBuilder calls exist in research.zoetic.zoe.*. |

## 4. Third-Party & Multi-DEX JNI Notes

- `APKJNIMapper.from_path(apk).analyze()` raises `ValueError` on multi-DEX packages (`4` DEX files present: `classes.dex`..`classes4.dex`). Per-DEX inspection via `DEXDecompiler` confirmed **0** `native` methods declared in `research.zoetic.zoe.*`; all `489` native declarations and `16` bundled `.so` libraries belong to Google ARCore, MLKit, MediaPipe, and CameraX.
- `ZoeScreenCaptureService` (`M1`) uses `PendingIntent.FLAG_IMMUTABLE` on both notification intents and strips single-use `MediaProjection` consent extras immediately upon consumption.
