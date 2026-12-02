package research.zoetic.zoe;

import org.junit.Test;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

/**
 * Deterministic JVM unit tests for ZoeStorageOptimizer, ZOEZ2 CNSA 2.0 SHA-384/SHA-512
 * bit-packed archives, legacy ZOEZ1 backwards compatibility, and 64-bit crypto benchmark.
 */
public final class ZoeStorageOptimizerTest {

    @Test
    public void classifiesStoragePressureTiersAndFormatsBytes() {
        ZoeStorageOptimizer.StorageMetrics healthy =
                new ZoeStorageOptimizer.StorageMetrics(110_000_000_000L, 82_000_000_000L, 12_500_000L, 4_096L, 2);
        assertEquals(ZoeStorageOptimizer.StorageTier.HEALTHY, healthy.tier);
        assertEquals(25, healthy.usedPercent);
        assertTrue(healthy.buildHeadline().contains("82.0 GB free"));

        ZoeStorageOptimizer.StorageMetrics low =
                new ZoeStorageOptimizer.StorageMetrics(110_000_000_000L, 11_000_000_000L, 0L, 0L, 0);
        assertEquals(ZoeStorageOptimizer.StorageTier.LOW, low.tier);
        assertEquals(90, low.usedPercent);

        ZoeStorageOptimizer.StorageMetrics critical =
                new ZoeStorageOptimizer.StorageMetrics(100_000_000_000L, 4_000_000_000L, 0L, 0L, 0);
        assertEquals(ZoeStorageOptimizer.StorageTier.CRITICAL, critical.tier);
        assertEquals("512.0 KB", ZoeStorageOptimizer.formatBytes(512_000L));
    }

    @Test
    public void zoez2Sha384CompressesLosslesslyWithSignificantSavings() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 120; i++) {
            sb.append("{\"sister\":\"zoe\",\"coords\":[0,0],\"mode\":\"offline_local\",\"turn\":")
              .append(i)
              .append(",\"status\":\"verified_ok\"}\n");
        }
        byte[] raw = sb.toString().getBytes(StandardCharsets.UTF_8);
        byte[] packed = ZoeStorageOptimizer.BitPackedArchive.compressVerified(raw);
        assertEquals('Z', packed[0]);
        assertEquals('2', packed[4]);
        assertEquals((byte) 0x38, packed[5]); // SHA-384 CNSA 2.0 default
        assertTrue("Expected >50% compression savings on JSONL archive", packed.length < raw.length / 2);

        byte[] restored = ZoeStorageOptimizer.BitPackedArchive.decompressVerified(packed);
        assertArrayEquals(raw, restored);
    }

    @Test
    public void zoez2Sha512RoundTripAndBitFlipDetectionWork() {
        byte[] raw = ("Zoe 64-bit SHA-512 integrity payload repeated ".repeat(40))
                .getBytes(StandardCharsets.UTF_8);
        byte[] packed = ZoeStorageOptimizer.BitPackedArchive.compressVerified(
                raw, ZoeStorageOptimizer.DigestAlg.SHA_512);
        assertEquals((byte) 0x52, packed[5]);
        assertArrayEquals(raw, ZoeStorageOptimizer.BitPackedArchive.decompressVerified(packed));

        // Flip 1 bit inside the 64-byte SHA-512 digest header
        byte[] flippedDigest = packed.clone();
        flippedDigest[20] ^= 0x01;
        try {
            ZoeStorageOptimizer.BitPackedArchive.decompressVerified(flippedDigest);
            fail("Expected SecurityException on SHA-512 digest bit flip");
        } catch (SecurityException expected) {
            assertTrue(expected.getMessage().contains("SHA-512"));
        }
    }

    @Test
    public void legacyZoez1RemainsFullyReadable() {
        byte[] raw = ("Legacy ZOEZ1 SHA-256 archive compatibility payload ".repeat(15))
                .getBytes(StandardCharsets.UTF_8);
        byte[] v1 = ZoeStorageOptimizer.BitPackedArchive.compressLegacyV1(raw);
        assertEquals('1', v1[4]);
        assertArrayEquals(raw, ZoeStorageOptimizer.BitPackedArchive.decompressVerified(v1));
    }

    @Test
    public void singleFlippedBitInCompressedStreamIsRejected() {
        byte[] raw = ("Zoe deterministic integrity check payload repeated ".repeat(20))
                .getBytes(StandardCharsets.UTF_8);
        byte[] packed = ZoeStorageOptimizer.BitPackedArchive.compressVerified(raw);

        byte[] corrupted = packed.clone();
        corrupted[corrupted.length - 5] ^= 0x01;

        try {
            ZoeStorageOptimizer.BitPackedArchive.decompressVerified(corrupted);
            fail("Expected SecurityException on single bit flip");
        } catch (SecurityException expected) {
            assertTrue(expected.getMessage().toLowerCase().contains("bit-flip")
                    || expected.getMessage().toLowerCase().contains("mismatch")
                    || expected.getMessage().toLowerCase().contains("corrupted"));
        }
    }

    @Test
    public void compactsColdJsonLogsIntoVerifiedZoez2Sha384Containers() throws Exception {
        File dir = Files.createTempDirectory("zoe_storage_opt_test").toFile();
        try {
            File logFile = new File(dir, "session_2026_12_02.jsonl");
            byte[] original = ("{\"event\":\"guided_vision\",\"steady\":true,\"pitch\":0}\n".repeat(80))
                    .getBytes(StandardCharsets.UTF_8);
            try (FileOutputStream out = new FileOutputStream(logFile)) {
                out.write(original);
            }

            ZoeStorageOptimizer.CompactionStats stats = ZoeStorageOptimizer.compactUncompressedArchives(dir);
            assertEquals(1, stats.filesCompressed);
            assertTrue(stats.bytesSaved > 2000L);
            assertFalse(logFile.exists());

            File packedFile = new File(dir, "session_2026_12_02.jsonl.zoez");
            assertTrue(packedFile.exists());
            byte[] packedBytes = Files.readAllBytes(packedFile.toPath());
            assertEquals('2', packedBytes[4]);
            assertArrayEquals(original, ZoeStorageOptimizer.BitPackedArchive.decompressVerified(packedBytes));
        } finally {
            File[] children = dir.listFiles();
            if (children != null) {
                for (File c : children) c.delete();
            }
            dir.delete();
        }
    }

    @Test
    public void rejectsTruncatedOrForeignArchiveHeaders() {
        try {
            ZoeStorageOptimizer.BitPackedArchive.decompressVerified(new byte[]{'B', 'A', 'D'});
            fail("Expected SecurityException for truncated header");
        } catch (SecurityException expected) {
            assertTrue(expected.getMessage().toLowerCase().contains("truncated"));
        }

        byte[] emptyRoundTrip = ZoeStorageOptimizer.BitPackedArchive.decompressVerified(
                ZoeStorageOptimizer.BitPackedArchive.compressVerified(new byte[0]));
        assertEquals(0, emptyRoundTrip.length);
    }

    @Test
    public void cryptoBenchReportsPositiveThroughputAcrossSha256Sha384Sha512() {
        ZoeStorageOptimizer.CryptoBenchResult bench = ZoeStorageOptimizer.benchmark64BitCrypto(4);
        assertEquals(4, bench.payloadMb);
        assertTrue("Expected positive SHA-256 MB/s", bench.sha256MbPerSec > 0.0);
        assertTrue("Expected positive SHA-384 MB/s", bench.sha384MbPerSec > 0.0);
        assertTrue("Expected positive SHA-512 MB/s", bench.sha512MbPerSec > 0.0);
        assertEquals(16, bench.sha512PrefixHex.length());
        assertTrue(bench.formatSummary().contains("SHA-512"));
        assertTrue(bench.formatSummary().contains("SHA-384"));
    }
}
