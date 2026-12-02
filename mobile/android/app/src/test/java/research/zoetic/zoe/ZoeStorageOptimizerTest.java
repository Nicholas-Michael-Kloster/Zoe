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
 * Deterministic JVM unit tests for ZoeStorageOptimizer & SHA-256 verified ZOEZ1 bit-packing.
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
    public void bitPackedArchiveCompressesLosslesslyWithSignificantSavings() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 120; i++) {
            sb.append("{\"sister\":\"zoe\",\"coords\":[0,0],\"mode\":\"offline_local\",\"turn\":")
              .append(i)
              .append(",\"status\":\"verified_ok\"}\n");
        }
        byte[] raw = sb.toString().getBytes(StandardCharsets.UTF_8);
        byte[] packed = ZoeStorageOptimizer.BitPackedArchive.compressVerified(raw);
        assertTrue("Expected >50% compression savings on JSONL archive", packed.length < raw.length / 2);

        byte[] restored = ZoeStorageOptimizer.BitPackedArchive.decompressVerified(packed);
        assertArrayEquals(raw, restored);
    }

    @Test
    public void singleFlippedBitIsDetectedAndRejected() {
        byte[] raw = ("Zoe deterministic integrity check payload repeated ".repeat(20))
                .getBytes(StandardCharsets.UTF_8);
        byte[] packed = ZoeStorageOptimizer.BitPackedArchive.compressVerified(raw);

        // Flip a single bit inside the compressed bitstream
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
    public void compactsColdJsonLogsIntoVerifiedZoezContainers() throws Exception {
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
}
