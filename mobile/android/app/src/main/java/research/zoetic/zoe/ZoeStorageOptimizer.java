package research.zoetic.zoe;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.os.Environment;
import android.os.StatFs;
import android.os.storage.StorageManager;
import android.provider.Settings;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

/**
 * Zoe On-Demand Storage & Lossless Bit-Packed Archive Optimizer.
 *
 * Provides live device capacity diagnostics (StatFs), one-tap safe cache reclaim for Zoe's
 * disposable caches, and SHA-256 verified DEFLATE bit-level archive compaction ("ZOEZ1" envelope)
 * for cold logs and transcripts. Rejects any bit-flip corruption via mandatory SHA-256 checks.
 *
 * Pure-Java StorageMetrics and BitPackedArchive cores support 100% deterministic JVM unit testing.
 */
final class ZoeStorageOptimizer {
    static final String ARCHIVE_DIR_NAME = "zoe_archives";
    static final String ARCHIVE_EXT = ".zoez";

    enum StorageTier {
        HEALTHY,
        MODERATE,
        LOW,
        CRITICAL
    }

    static final class StorageMetrics {
        final long totalBytes;
        final long freeBytes;
        final long usedBytes;
        final int usedPercent;
        final long zoeCacheBytes;
        final long zoeArchiveBytes;
        final int compressedArchiveCount;
        final StorageTier tier;

        StorageMetrics(long totalBytes,
                       long freeBytes,
                       long zoeCacheBytes,
                       long zoeArchiveBytes,
                       int compressedArchiveCount) {
            this.totalBytes = Math.max(0L, totalBytes);
            this.freeBytes = Math.max(0L, Math.min(this.totalBytes, freeBytes));
            this.usedBytes = Math.max(0L, this.totalBytes - this.freeBytes);
            this.usedPercent = this.totalBytes > 0L
                    ? (int) Math.max(0L, Math.min(100L, Math.round((this.usedBytes * 100.0) / this.totalBytes)))
                    : 0;
            this.zoeCacheBytes = Math.max(0L, zoeCacheBytes);
            this.zoeArchiveBytes = Math.max(0L, zoeArchiveBytes);
            this.compressedArchiveCount = Math.max(0, compressedArchiveCount);
            this.tier = classifyTier(this.usedPercent);
        }

        static StorageTier classifyTier(int usedPercent) {
            if (usedPercent >= 93) return StorageTier.CRITICAL;
            if (usedPercent >= 85) return StorageTier.LOW;
            if (usedPercent >= 70) return StorageTier.MODERATE;
            return StorageTier.HEALTHY;
        }

        String buildHeadline() {
            return String.format(Locale.US, "%s free of %s (%d%% used)",
                    formatBytes(freeBytes), formatBytes(totalBytes), usedPercent);
        }

        String buildDetailLine() {
            return String.format(Locale.US, "Zoe cache: %s · Packed archives: %s (%d files) · %s",
                    formatBytes(zoeCacheBytes), formatBytes(zoeArchiveBytes), compressedArchiveCount, tier.name());
        }
    }

    static final class OptimizationReport {
        final long cacheFreedBytes;
        final int archivesCompressed;
        final long archiveBytesSaved;
        final StorageMetrics before;
        final StorageMetrics after;

        OptimizationReport(long cacheFreedBytes,
                           int archivesCompressed,
                           long archiveBytesSaved,
                           StorageMetrics before,
                           StorageMetrics after) {
            this.cacheFreedBytes = Math.max(0L, cacheFreedBytes);
            this.archivesCompressed = Math.max(0, archivesCompressed);
            this.archiveBytesSaved = Math.max(0L, archiveBytesSaved);
            this.before = before;
            this.after = after;
        }

        long totalReclaimedBytes() {
            return cacheFreedBytes + archiveBytesSaved;
        }

        String summaryLine() {
            if (totalReclaimedBytes() == 0L && archivesCompressed == 0) {
                return "Zoe storage is already clean and bit-packed (" + formatBytes(after.freeBytes) + " device free).";
            }
            return String.format(Locale.US,
                    "Reclaimed %s (cache: %s, %d archives packed: %s saved). Device free: %s.",
                    formatBytes(totalReclaimedBytes()),
                    formatBytes(cacheFreedBytes),
                    archivesCompressed,
                    formatBytes(archiveBytesSaved),
                    formatBytes(after.freeBytes));
        }
    }

    /**
     * Pure-Java lossless bit-level compression envelope ("ZOEZ1"):
     *   [0..4]   ASCII magic "ZOEZ1"
     *   [5..8]   Big-endian original uncompressed byte length (int32)
     *   [9..40]  SHA-256 digest of the original uncompressed payload (32 bytes)
     *   [41..N]  DEFLATE (BEST_COMPRESSION) bitstream
     *
     * Any single flipped bit in either header or bitstream triggers SecurityException on decode.
     */
    static final class BitPackedArchive {
        private static final byte[] MAGIC = new byte[]{'Z', 'O', 'E', 'Z', '1'};
        private static final int HEADER_BYTES = 5 + 4 + 32;

        static byte[] compressVerified(byte[] raw) {
            byte[] input = raw == null ? new byte[0] : raw;
            byte[] sha = sha256(input);

            Deflater deflater = new Deflater(Deflater.BEST_COMPRESSION);
            ByteArrayOutputStream compressed = new ByteArrayOutputStream(Math.max(64, input.length / 2));
            try {
                deflater.setInput(input);
                deflater.finish();
                byte[] buf = new byte[4096];
                while (!deflater.finished()) {
                    int count = deflater.deflate(buf);
                    if (count > 0) {
                        compressed.write(buf, 0, count);
                    } else if (deflater.needsInput()) {
                        break;
                    }
                }
            } finally {
                deflater.end();
            }

            byte[] body = compressed.toByteArray();
            ByteBuffer out = ByteBuffer.allocate(HEADER_BYTES + body.length);
            out.put(MAGIC);
            out.putInt(input.length);
            out.put(sha);
            out.put(body);
            return out.array();
        }

        static byte[] decompressVerified(byte[] envelope) {
            if (envelope == null || envelope.length < HEADER_BYTES) {
                throw new SecurityException("ZOEZ1 archive truncated or missing");
            }
            for (int i = 0; i < MAGIC.length; i++) {
                if (envelope[i] != MAGIC[i]) {
                    throw new SecurityException("Invalid ZOEZ1 magic header");
                }
            }
            ByteBuffer bb = ByteBuffer.wrap(envelope);
            bb.position(MAGIC.length);
            int expectedLen = bb.getInt();
            if (expectedLen < 0 || expectedLen > 64 * 1024 * 1024) {
                throw new SecurityException("Invalid ZOEZ1 payload length: " + expectedLen);
            }
            byte[] expectedSha = new byte[32];
            bb.get(expectedSha);

            Inflater inflater = new Inflater();
            ByteArrayOutputStream restored = new ByteArrayOutputStream(Math.max(32, expectedLen));
            try {
                inflater.setInput(envelope, HEADER_BYTES, envelope.length - HEADER_BYTES);
                byte[] buf = new byte[4096];
                while (!inflater.finished()) {
                    int count = inflater.inflate(buf);
                    if (count > 0) {
                        restored.write(buf, 0, count);
                        if (restored.size() > expectedLen) {
                            throw new SecurityException("ZOEZ1 payload exceeded declared length");
                        }
                    } else if (inflater.needsInput() || inflater.needsDictionary()) {
                        break;
                    }
                }
            } catch (DataFormatException err) {
                throw new SecurityException("ZOEZ1 bitstream corrupted (bit-flip detected)", err);
            } finally {
                inflater.end();
            }

            byte[] out = restored.toByteArray();
            if (out.length != expectedLen) {
                throw new SecurityException("ZOEZ1 length mismatch: expected " + expectedLen + ", got " + out.length);
            }
            byte[] actualSha = sha256(out);
            if (!MessageDigest.isEqual(expectedSha, actualSha)) {
                throw new SecurityException("ZOEZ1 SHA-256 integrity mismatch (bit-flip detected)");
            }
            return out;
        }

        private static byte[] sha256(byte[] data) {
            try {
                return MessageDigest.getInstance("SHA-256").digest(data);
            } catch (NoSuchAlgorithmException err) {
                throw new IllegalStateException("SHA-256 unavailable", err);
            }
        }
    }

    static final class CompactionStats {
        final int filesCompressed;
        final long bytesSaved;

        CompactionStats(int filesCompressed, long bytesSaved) {
            this.filesCompressed = filesCompressed;
            this.bytesSaved = bytesSaved;
        }
    }

    private ZoeStorageOptimizer() {
    }

    static StorageMetrics inspectDevice(Context context) {
        long total = 0L;
        long free = 0L;
        try {
            StatFs stat = new StatFs(Environment.getDataDirectory().getPath());
            total = stat.getTotalBytes();
            free = stat.getAvailableBytes();
        } catch (Throwable ignored) {
        }

        long cacheBytes = 0L;
        long archiveBytes = 0L;
        int archiveCount = 0;
        if (context != null) {
            cacheBytes += directorySizeBytes(context.getCacheDir());
            cacheBytes += directorySizeBytes(context.getExternalCacheDir());
            File archiveDir = new File(context.getFilesDir(), ARCHIVE_DIR_NAME);
            if (archiveDir.isDirectory()) {
                File[] list = archiveDir.listFiles();
                if (list != null) {
                    for (File f : list) {
                        if (f.isFile()) {
                            archiveBytes += f.length();
                            if (f.getName().endsWith(ARCHIVE_EXT)) {
                                archiveCount++;
                            }
                        }
                    }
                }
            }
        }
        return new StorageMetrics(total, free, cacheBytes, archiveBytes, archiveCount);
    }

    static OptimizationReport optimizeZoeStorage(Context context) {
        StorageMetrics before = inspectDevice(context);
        long freedCache = 0L;
        CompactionStats stats = new CompactionStats(0, 0L);

        if (context != null) {
            freedCache += clearDirectoryContents(context.getCacheDir());
            freedCache += clearDirectoryContents(context.getExternalCacheDir());
            File archiveDir = new File(context.getFilesDir(), ARCHIVE_DIR_NAME);
            stats = compactUncompressedArchives(archiveDir);
        }

        StorageMetrics after = inspectDevice(context);
        return new OptimizationReport(freedCache, stats.filesCompressed, stats.bytesSaved, before, after);
    }

    /**
     * Losslessly compresses cold uncompressed .json / .log / .txt / .jsonl files inside archiveDir
     * into SHA-256-verified .zoez containers, verifying full round-trip decode before replacing.
     */
    static CompactionStats compactUncompressedArchives(File archiveDir) {
        if (archiveDir == null || !archiveDir.isDirectory()) {
            return new CompactionStats(0, 0L);
        }
        File[] files = archiveDir.listFiles();
        if (files == null) {
            return new CompactionStats(0, 0L);
        }
        int count = 0;
        long saved = 0L;
        for (File f : files) {
            if (!f.isFile()) continue;
            String name = f.getName().toLowerCase(Locale.US);
            if (!(name.endsWith(".json") || name.endsWith(".jsonl") || name.endsWith(".log") || name.endsWith(".txt"))) {
                continue;
            }
            if (f.length() < 256L || f.length() > 16L * 1024L * 1024L) {
                continue;
            }
            try {
                byte[] raw = readAllBytes(f);
                byte[] packed = BitPackedArchive.compressVerified(raw);
                if (packed.length >= raw.length) {
                    continue;
                }
                // Mandatory round-trip verification before touching original
                byte[] check = BitPackedArchive.decompressVerified(packed);
                if (!Arrays.equals(raw, check)) {
                    continue;
                }
                File target = new File(archiveDir, f.getName() + ARCHIVE_EXT);
                writeAllBytes(target, packed);
                if (target.exists() && target.length() == packed.length && f.delete()) {
                    count++;
                    saved += (raw.length - packed.length);
                }
            } catch (Throwable ignored) {
                // Keep original untouched on any I/O failure
            }
        }
        return new CompactionStats(count, saved);
    }

    static boolean openSystemStorageSettings(Context context) {
        if (context == null) return false;
        Intent[] candidates = new Intent[]{
                new Intent(StorageManager.ACTION_MANAGE_STORAGE),
                new Intent(Settings.ACTION_INTERNAL_STORAGE_SETTINGS),
                new Intent(Settings.ACTION_SETTINGS)
        };
        for (Intent intent : candidates) {
            try {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(intent);
                return true;
            } catch (ActivityNotFoundException ignored) {
            }
        }
        return false;
    }

    static boolean openDefaultHomeSettings(Context context) {
        if (context == null) return false;
        Intent[] candidates = new Intent[]{
                new Intent(Settings.ACTION_HOME_SETTINGS),
                new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS),
                new Intent(Settings.ACTION_SETTINGS)
        };
        for (Intent intent : candidates) {
            try {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(intent);
                return true;
            } catch (ActivityNotFoundException ignored) {
            }
        }
        return false;
    }

    static String formatBytes(long bytes) {
        long b = Math.max(0L, bytes);
        if (b >= 1_000_000_000L) {
            return String.format(Locale.US, "%.1f GB", b / 1_000_000_000.0);
        }
        if (b >= 1_000_000L) {
            return String.format(Locale.US, "%.1f MB", b / 1_000_000.0);
        }
        if (b >= 1_000L) {
            return String.format(Locale.US, "%.1f KB", b / 1_000.0);
        }
        return b + " B";
    }

    private static long directorySizeBytes(File dir) {
        if (dir == null || !dir.exists()) return 0L;
        if (dir.isFile()) return dir.length();
        long sum = 0L;
        File[] children = dir.listFiles();
        if (children != null) {
            for (File c : children) {
                sum += directorySizeBytes(c);
            }
        }
        return sum;
    }

    private static long clearDirectoryContents(File dir) {
        if (dir == null || !dir.isDirectory()) return 0L;
        long reclaimed = 0L;
        File[] children = dir.listFiles();
        if (children == null) return 0L;
        for (File c : children) {
            reclaimed += deleteRecursively(c);
        }
        return reclaimed;
    }

    private static long deleteRecursively(File target) {
        if (target == null || !target.exists()) return 0L;
        long freed = 0L;
        if (target.isDirectory()) {
            File[] children = target.listFiles();
            if (children != null) {
                for (File child : children) {
                    freed += deleteRecursively(child);
                }
            }
            target.delete();
        } else {
            long len = target.length();
            if (target.delete()) {
                freed += len;
            }
        }
        return freed;
    }

    private static byte[] readAllBytes(File file) throws IOException {
        try (FileInputStream in = new FileInputStream(file);
             ByteArrayOutputStream out = new ByteArrayOutputStream((int) Math.min(file.length(), 1024 * 1024))) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) >= 0) {
                if (n > 0) out.write(buf, 0, n);
            }
            return out.toByteArray();
        }
    }

    private static void writeAllBytes(File file, byte[] bytes) throws IOException {
        try (FileOutputStream out = new FileOutputStream(file)) {
            out.write(bytes);
            out.flush();
        }
    }
}
