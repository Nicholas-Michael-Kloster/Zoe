package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import org.junit.Test;

import java.security.KeyPair;
import java.security.SecureRandom;
import java.util.Base64;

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
}
