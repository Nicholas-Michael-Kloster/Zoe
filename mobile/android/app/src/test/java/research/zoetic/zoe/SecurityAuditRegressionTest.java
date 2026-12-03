package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import org.junit.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.KeyPair;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class SecurityAuditRegressionTest {

    private static SecretKey randomAes256Key() {
        byte[] raw = new byte[32];
        new SecureRandom().nextBytes(raw);
        return new SecretKeySpec(raw, "AES");
    }

    @Test
    public void vaultEncryptionRoundTripsAndFailsClosedOnBadOrMissingKey() {
        SecretKey key = randomAes256Key();
        String secret = "{\"threads\":[{\"title\":\"Private note\"}]}";

        String encrypted = ZoeSignalCrypto.encryptForVaultWithKey(key, secret);
        assertTrue(encrypted.startsWith(ZoeSignalCrypto.VAULT_PREFIX));
        assertFalse(encrypted.contains("Private note"));
        assertEquals(secret, ZoeSignalCrypto.decryptFromVaultWithKey(key, encrypted));

        // Fail closed when key is null (must never return plaintext)
        try {
            ZoeSignalCrypto.encryptForVaultWithKey(null, secret);
            fail("Expected IllegalStateException when vault key is null");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("fail-closed"));
        }

        // Fail closed when key is invalid/corrupted (must never return plaintext)
        SecretKey malformedKey = new SecretKeySpec(new byte[]{1, 2, 3}, "AES");
        try {
            ZoeSignalCrypto.encryptForVaultWithKey(malformedKey, secret);
            fail("Expected IllegalStateException when vault key is malformed");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("fail-closed"));
        }

        // Null context in host JUnit still encrypts with ephemeral 256-bit key (never plaintext)
        String ephemeralCipher = ZoeSignalCrypto.encryptForVault(null, secret);
        assertTrue(ephemeralCipher.startsWith(ZoeSignalCrypto.VAULT_PREFIX));
        assertNotEquals(secret, ephemeralCipher);
    }

    @Test
    public void vaultDecryptionRejectsTamperedCiphertextAndWrongKey() {
        SecretKey keyA = randomAes256Key();
        SecretKey keyB = randomAes256Key();
        String encrypted = ZoeSignalCrypto.encryptForVaultWithKey(keyA, "classified-entry");

        // Wrong key must fail AEAD authentication
        try {
            ZoeSignalCrypto.decryptFromVaultWithKey(keyB, encrypted);
            fail("Expected SecurityException for wrong vault key");
        } catch (SecurityException expected) {
            assertTrue(expected.getMessage().contains("fail-closed"));
        }

        // Tampered payload must fail AEAD authentication (flip actual decoded tag bit)
        byte[] decoded = Base64.getDecoder().decode(
                encrypted.substring(ZoeSignalCrypto.VAULT_PREFIX.length()));
        decoded[decoded.length - 1] ^= 0x01;
        String tampered = ZoeSignalCrypto.VAULT_PREFIX + Base64.getEncoder().encodeToString(decoded);
        try {
            ZoeSignalCrypto.decryptFromVaultWithKey(keyA, tampered);
            fail("Expected SecurityException for tampered vault ciphertext");
        } catch (SecurityException expected) {
            assertTrue(expected.getMessage().contains("fail-closed"));
        }

        // High-level decryptFromVault fails closed to empty string on tampered blob
        assertEquals("", ZoeSignalCrypto.decryptFromVault(null, tampered));
    }

    @Test
    public void peerSignalEnvelopeAndSafetyNumberBehaveSecurely() throws Exception {
        KeyPair alice = ZoeSignalCrypto.generateIdentityKeyPair();
        KeyPair bob = ZoeSignalCrypto.generateIdentityKeyPair();
        KeyPair mallory = ZoeSignalCrypto.generateIdentityKeyPair();

        String envelope = ZoeSignalCrypto.sealForPeer(bob.getPublic(), "meet at lab 4");
        assertTrue(envelope.startsWith(ZoeSignalCrypto.ENVELOPE_PREFIX));
        assertEquals("meet at lab 4", ZoeSignalCrypto.openFromPeer(bob.getPrivate(), envelope));

        try {
            ZoeSignalCrypto.openFromPeer(mallory.getPrivate(), envelope);
            fail("Mallory should not decrypt Bob's sealed envelope");
        } catch (Exception expected) {
            // AEADBadTagException expected
        }

        String fp1 = ZoeSignalCrypto.computeSafetyNumber(
                alice.getPublic().getEncoded(), bob.getPublic().getEncoded());
        String fp2 = ZoeSignalCrypto.computeSafetyNumber(
                bob.getPublic().getEncoded(), alice.getPublic().getEncoded());
        assertEquals(fp1, fp2);
        assertEquals(60, fp1.replaceAll("\\s+", "").length());

        try {
            ZoeSignalCrypto.computeSafetyNumber(null, bob.getPublic().getEncoded());
            fail("Expected IllegalArgumentException on null key");
        } catch (IllegalArgumentException expected) {
            // expected
        }
    }

    @Test
    public void brainObservatoryOriginAndPathPinningBlocksExternalAndTraversalUrls() {
        assertTrue(BrainObservatoryActivity.isAllowedObservatoryUrl("https://zoe.local/brain/index.html"));
        assertTrue(BrainObservatoryActivity.isAllowedObservatoryUrl("https://zoe.local/brain/assets/zoe_neuro_qa.js"));
        assertEquals("index.html",
                BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/index.html"));

        // Non-https, foreign hosts, userinfo, custom ports, and alternate schemes must be rejected
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("http://zoe.local/brain/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("https://evil.example/brain/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("https://zoe.local.evil.com/brain/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("https://attacker@zoe.local/brain/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("https://zoe.local:8443/brain/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("https://zoe.local/other/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("file:///android_asset/dorothy_brain_observatory/index.html"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("javascript:alert(1)"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl("data:text/html,<script>alert(1)</script>"));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl(null));
        assertFalse(BrainObservatoryActivity.isAllowedObservatoryUrl(""));

        // Path traversal variants must resolve to null
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/../secret"));
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/%2e%2e/secret"));
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/%2E%2E%2Fsecret"));
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/assets\\evil.js"));
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/index.html%00.png"));
        assertNull(BrainObservatoryActivity.resolveLocalAssetRelPath("https", "zoe.local", null, -1, "/brain/"));
    }

    @Test
    public void brainObservatoryJsBridgeAndIntentSanitizersPreventInjection() {
        assertEquals("brain3d", BrainObservatoryActivity.sanitizeTabName(" brain3d "));
        assertEquals("mri_slices-1", BrainObservatoryActivity.sanitizeTabName("mri_slices-1"));
        assertEquals("", BrainObservatoryActivity.sanitizeTabName("brain3d');alert(1);//"));
        assertEquals("", BrainObservatoryActivity.sanitizeTabName(null));

        String bounded = BrainObservatoryActivity.sanitizeBridgeText("  hello\nworld\u0000!  ", 10);
        assertEquals("hello worl", bounded);
        assertEquals("", BrainObservatoryActivity.sanitizeBridgeText("\u0000\u0007", 50));

        String escaped = BrainObservatoryActivity.escapeJs("x');alert(\"xss\");</script>\u2028");
        assertNotNull(escaped);
        assertFalse(escaped.replace("\\'", "").contains("'"));
        assertFalse(escaped.replace("\\\"", "").contains("\""));
        assertFalse(escaped.contains("<"));
        assertFalse(escaped.contains(">"));
        assertFalse(escaped.contains("\u2028"));
        assertTrue(escaped.contains("\\'"));
        assertTrue(escaped.contains("\\u003C"));
        assertTrue(escaped.contains("\\u003E"));
    }

    @Test
    public void vaultEncryptionRoundTripsEmptyPlaintext() {
        SecretKey key = randomAes256Key();
        String encrypted = ZoeSignalCrypto.encryptForVaultWithKey(key, "");
        assertTrue(encrypted.startsWith(ZoeSignalCrypto.VAULT_PREFIX));
        assertEquals("", ZoeSignalCrypto.decryptFromVaultWithKey(key, encrypted));
    }

    private static Path resolveMainDir() {
        Path direct = Paths.get("src", "main");
        if (Files.isDirectory(direct)) {
            return direct;
        }
        Path nested = Paths.get("app", "src", "main");
        if (Files.isDirectory(nested)) {
            return nested;
        }
        fail("Unable to locate mobile/android/app/src/main from working dir: " + Paths.get("").toAbsolutePath());
        return direct;
    }

    private static String readUtf8(Path path) throws IOException {
        return new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
    }

    private static List<Path> listJavaSources(Path javaPkgDir) throws IOException {
        assertTrue("Expected Java package directory: " + javaPkgDir, Files.isDirectory(javaPkgDir));
        try (Stream<Path> stream = Files.list(javaPkgDir)) {
            List<Path> files = stream
                    .filter(p -> p.getFileName().toString().endsWith(".java"))
                    .sorted()
                    .collect(Collectors.toList());
            assertFalse("Expected non-empty Java source list in " + javaPkgDir, files.isEmpty());
            return files;
        }
    }

    @Test
    public void sanctionedApisOnlyInJavaSourcesAndManifest() throws IOException {
        Path mainDir = resolveMainDir();
        Path javaPkgDir = mainDir.resolve(Paths.get("java", "research", "zoetic", "zoe"));
        Path manifestPath = mainDir.resolve("AndroidManifest.xml");
        assertTrue("AndroidManifest.xml must exist", Files.isRegularFile(manifestPath));

        List<Path> scanFiles = new java.util.ArrayList<>(listJavaSources(javaPkgDir));
        scanFiles.add(manifestPath);

        List<String> exactDisallowedTokens = Arrays.asList(
                "VoiceInteractionService",
                "VoiceInteractionSessionService",
                "BIND_VOICE_INTERACTION",
                "IAICoreService",
                "OnDeviceIntelligenceManager",
                "Runtime.getRuntime().exec",
                "device_config",
                "settings put",
                "/product/priv-app/",
                "/data/data/com.google.android"
        );
        Pattern buildModelMutation = Pattern.compile("\\bBuild\\.MODEL\\s*=[^=]");
        Pattern hookOrPtrace = Pattern.compile("\\b(frida|xposed|ptrace)\\b", Pattern.CASE_INSENSITIVE);

        for (Path file : scanFiles) {
            String content = readUtf8(file);
            String name = file.getFileName().toString();
            for (String token : exactDisallowedTokens) {
                assertFalse("Disallowed R3 API/token '" + token + "' found in " + name, content.contains(token));
            }
            assertFalse("Disallowed Build.MODEL mutation found in " + name,
                    buildModelMutation.matcher(content).find());
            assertFalse("Disallowed instrumentation/hooking token found in " + name,
                    hookOrPtrace.matcher(content).find());
        }

        // Verify passive ASSIST filter on ZoeLiveActivity & scoped AICore <queries> entry remain intact
        String manifest = readUtf8(manifestPath);
        assertTrue(manifest.contains("android.intent.action.ASSIST"));
        assertTrue(manifest.contains("<package android:name=\"com.google.android.aicore\" />"));
        assertFalse(manifest.toLowerCase(Locale.US).contains("bind_voice_interaction"));
    }

    @Test
    public void zeroEmDashesInHybridAiAndVisionSources() throws IOException {
        Path javaPkgDir = resolveMainDir().resolve(Paths.get("java", "research", "zoetic", "zoe"));
        List<String> targetFiles = Arrays.asList(
                "DeviceAiController.java",
                "HardwareCapabilityProfile.java",
                "ZoeHomeShellActivity.java",
                "HybridVisionBrainRouter.java",
                "ConversationTurnRouter.java",
                "LiveHudOverlayView.java",
                "ZoeLiveActivity.java"
        );

        for (String fileName : targetFiles) {
            Path p = javaPkgDir.resolve(fileName);
            assertTrue("Expected source file to exist: " + p, Files.isRegularFile(p));
            String content = readUtf8(p);
            assertFalse("Forbidden U+2014 em dash found in " + fileName, content.contains("\u2014"));
        }
    }

    @Test
    public void zoeOfficialPortraitRemainsSoleEmblemWithoutZoeEyeReference() throws IOException {
        Path mainDir = resolveMainDir();
        Path javaPkgDir = mainDir.resolve(Paths.get("java", "research", "zoetic", "zoe"));
        Path manifestPath = mainDir.resolve("AndroidManifest.xml");

        List<String> emblemHosts = Arrays.asList(
                "ZoeCrestView.java",
                "HomeHeroView.java",
                "ZoeHomeShellActivity.java",
                "ZoeSpatialOverlayView.java",
                "Ui.java"
        );
        for (String host : emblemHosts) {
            String src = readUtf8(javaPkgDir.resolve(host));
            assertTrue("Expected R.drawable.zoe_official_portrait in " + host,
                    src.contains("R.drawable.zoe_official_portrait"));
        }

        List<Path> allSources = new java.util.ArrayList<>(listJavaSources(javaPkgDir));
        allSources.add(manifestPath);
        for (Path p : allSources) {
            String content = readUtf8(p);
            String name = p.getFileName().toString();
            assertFalse("zoe_eye must not be referenced as Zoe's emblem in " + name,
                    content.contains("zoe_eye"));
        }
    }
}
