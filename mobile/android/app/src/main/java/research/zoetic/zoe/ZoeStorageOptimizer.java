package research.zoetic.zoe;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.Environment;
import android.os.StatFs;
import android.os.storage.StorageManager;
import android.provider.Settings;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.FileReader;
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
 * Zoe On-Demand Storage, ZOEZ2 CNSA 2.0 SHA-384/SHA-512 Bit-Packed Archive Engine & Silicon Bench.
 *
 * Wire format ("ZOEZ2", 3-way interoperable across Linux Frontier OS, Android Pixel 7 & Apple iOS):
 *   [0..4]       ASCII magic "ZOEZ2"
 *   [5]          Digest algorithm byte: 0x38 = SHA-384 (48B, CNSA 2.0 default), 0x52 = SHA-512 (64B)
 *   [6..9]       Big-endian int32 original uncompressed length
 *   [10..10+D)   Full SHA-384 (48B) or SHA-512 (64B) digest of original payload
 *   [10+D..N)    RFC 1951 raw DEFLATE (BEST_COMPRESSION) bitstream
 *
 * Also transparently decodes legacy ZOEZ1 (SHA-256 + RFC 1950 zlib) archives and rejects any
 * single flipped bit via constant-time MessageDigest.isEqual verification.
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

    enum DigestAlg {
        SHA_384((byte) 0x38, "SHA-384", 48),
        SHA_512((byte) 0x52, "SHA-512", 64);

        final byte code;
        final String jcaName;
        final int digestBytes;

        DigestAlg(byte code, String jcaName, int digestBytes) {
            this.code = code;
            this.jcaName = jcaName;
            this.digestBytes = digestBytes;
        }

        static DigestAlg fromCode(byte code) {
            if (code == SHA_384.code) return SHA_384;
            if (code == SHA_512.code) return SHA_512;
            throw new SecurityException("Unknown ZOEZ2 digest algorithm byte: " + (code & 0xFF));
        }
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
            return String.format(Locale.US, "Zoe cache: %s · ZOEZ2 SHA-384 archives: %s (%d) · %s",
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
                return "Zoe storage is clean and ZOEZ2 SHA-384 ready (" + formatBytes(after.freeBytes) + " device free).";
            }
            return String.format(Locale.US,
                    "Reclaimed %s (cache: %s, %d ZOEZ2 SHA-384 archives: %s saved). Free: %s.",
                    formatBytes(totalReclaimedBytes()),
                    formatBytes(cacheFreedBytes),
                    archivesCompressed,
                    formatBytes(archiveBytesSaved),
                    formatBytes(after.freeBytes));
        }
    }

    static final class CryptoBenchResult {
        final String cpuArch;
        final String cryptoFlags;
        final int payloadMb;
        final double sha256MbPerSec;
        final double sha384MbPerSec;
        final double sha512MbPerSec;
        final String sha512PrefixHex;

        CryptoBenchResult(String cpuArch,
                          String cryptoFlags,
                          int payloadMb,
                          double sha256MbPerSec,
                          double sha384MbPerSec,
                          double sha512MbPerSec,
                          String sha512PrefixHex) {
            this.cpuArch = cpuArch == null ? "unknown" : cpuArch;
            this.cryptoFlags = cryptoFlags == null ? "" : cryptoFlags;
            this.payloadMb = payloadMb;
            this.sha256MbPerSec = sha256MbPerSec;
            this.sha384MbPerSec = sha384MbPerSec;
            this.sha512MbPerSec = sha512MbPerSec;
            this.sha512PrefixHex = sha512PrefixHex == null ? "" : sha512PrefixHex;
        }

        String formatSummary() {
            String flags = cryptoFlags.isEmpty() ? "64-bit native" : cryptoFlags;
            return String.format(Locale.US,
                    "64-bit Crypto Bench (%s · %s · %d MB): SHA-512 %.0f MB/s · SHA-384 %.0f MB/s · SHA-256 %.0f MB/s",
                    cpuArch, flags, payloadMb, sha512MbPerSec, sha384MbPerSec, sha256MbPerSec);
        }
    }

    /**
     * Pure-Java lossless bit-level compression envelope supporting ZOEZ2 (SHA-384/SHA-512 +
     * RFC 1951 raw DEFLATE, cross-platform wire compatible with Frontier OS & Apple Swift) and
     * backwards-compatible ZOEZ1 (SHA-256) decode.
     */
    static final class BitPackedArchive {
        private static final byte[] MAGIC_V1 = new byte[]{'Z', 'O', 'E', 'Z', '1'};
        private static final byte[] MAGIC_V2 = new byte[]{'Z', 'O', 'E', 'Z', '2'};
        private static final int HEADER_V1_BYTES = 5 + 4 + 32;
        private static final int HEADER_V2_FIXED = 5 + 1 + 4;

        /** Default CNSA 2.0 SHA-384 ZOEZ2 compression. */
        static byte[] compressVerified(byte[] raw) {
            return compressVerified(raw, DigestAlg.SHA_384);
        }

        static byte[] compressVerified(byte[] raw, DigestAlg alg) {
            DigestAlg chosen = alg == null ? DigestAlg.SHA_384 : alg;
            byte[] input = raw == null ? new byte[0] : raw;
            byte[] digest = hash(chosen.jcaName, input);

            // RFC 1951 raw DEFLATE (nowrap=true) for 3-way Linux/Android/Apple binary interop
            Deflater deflater = new Deflater(Deflater.BEST_COMPRESSION, true);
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
            ByteBuffer out = ByteBuffer.allocate(HEADER_V2_FIXED + chosen.digestBytes + body.length);
            out.put(MAGIC_V2);
            out.put(chosen.code);
            out.putInt(input.length);
            out.put(digest);
            out.put(body);
            return out.array();
        }

        /** Legacy ZOEZ1 encoder preserved exclusively for backwards-compatibility unit testing. */
        static byte[] compressLegacyV1(byte[] raw) {
            byte[] input = raw == null ? new byte[0] : raw;
            byte[] sha256 = hash("SHA-256", input);
            Deflater deflater = new Deflater(Deflater.BEST_COMPRESSION, false);
            ByteArrayOutputStream compressed = new ByteArrayOutputStream(Math.max(64, input.length / 2));
            try {
                deflater.setInput(input);
                deflater.finish();
                byte[] buf = new byte[4096];
                while (!deflater.finished()) {
                    int count = deflater.deflate(buf);
                    if (count > 0) compressed.write(buf, 0, count);
                    else if (deflater.needsInput()) break;
                }
            } finally {
                deflater.end();
            }
            byte[] body = compressed.toByteArray();
            ByteBuffer out = ByteBuffer.allocate(HEADER_V1_BYTES + body.length);
            out.put(MAGIC_V1);
            out.putInt(input.length);
            out.put(sha256);
            out.put(body);
            return out.array();
        }

        static byte[] decompressVerified(byte[] envelope) {
            if (envelope == null || envelope.length < 10) {
                throw new SecurityException("ZOEZ archive truncated or missing");
            }
            if (matchesMagic(envelope, MAGIC_V2)) {
                return decompressV2(envelope);
            }
            if (matchesMagic(envelope, MAGIC_V1)) {
                return decompressV1(envelope);
            }
            throw new SecurityException("Invalid ZOEZ magic header");
        }

        private static byte[] decompressV2(byte[] envelope) {
            DigestAlg alg = DigestAlg.fromCode(envelope[5]);
            int headerTotal = HEADER_V2_FIXED + alg.digestBytes;
            if (envelope.length < headerTotal) {
                throw new SecurityException("ZOEZ2 archive truncated");
            }
            ByteBuffer bb = ByteBuffer.wrap(envelope);
            bb.position(6);
            int expectedLen = bb.getInt();
            if (expectedLen < 0 || expectedLen > 64 * 1024 * 1024) {
                throw new SecurityException("Invalid ZOEZ2 payload length: " + expectedLen);
            }
            byte[] expectedDigest = new byte[alg.digestBytes];
            bb.get(expectedDigest);

            byte[] out = inflateBytes(envelope, headerTotal, envelope.length - headerTotal, expectedLen, true);
            byte[] actualDigest = hash(alg.jcaName, out);
            if (!MessageDigest.isEqual(expectedDigest, actualDigest)) {
                throw new SecurityException("ZOEZ2 " + alg.jcaName + " integrity mismatch (bit-flip detected)");
            }
            return out;
        }

        private static byte[] decompressV1(byte[] envelope) {
            if (envelope.length < HEADER_V1_BYTES) {
                throw new SecurityException("ZOEZ1 archive truncated");
            }
            ByteBuffer bb = ByteBuffer.wrap(envelope);
            bb.position(5);
            int expectedLen = bb.getInt();
            if (expectedLen < 0 || expectedLen > 64 * 1024 * 1024) {
                throw new SecurityException("Invalid ZOEZ1 payload length: " + expectedLen);
            }
            byte[] expectedSha = new byte[32];
            bb.get(expectedSha);

            byte[] out = inflateBytes(envelope, HEADER_V1_BYTES, envelope.length - HEADER_V1_BYTES, expectedLen, false);
            byte[] actualSha = hash("SHA-256", out);
            if (!MessageDigest.isEqual(expectedSha, actualSha)) {
                throw new SecurityException("ZOEZ1 SHA-256 integrity mismatch (bit-flip detected)");
            }
            return out;
        }

        private static byte[] inflateBytes(byte[] src, int offset, int len, int expectedLen, boolean nowrap) {
            Inflater inflater = new Inflater(nowrap);
            ByteArrayOutputStream restored = new ByteArrayOutputStream(Math.max(32, expectedLen));
            try {
                inflater.setInput(src, offset, len);
                byte[] buf = new byte[4096];
                while (!inflater.finished()) {
                    int count = inflater.inflate(buf);
                    if (count > 0) {
                        restored.write(buf, 0, count);
                        if (restored.size() > expectedLen) {
                            throw new SecurityException("ZOEZ payload exceeded declared length");
                        }
                    } else if (inflater.needsInput() || inflater.needsDictionary()) {
                        break;
                    }
                }
            } catch (DataFormatException err) {
                throw new SecurityException("ZOEZ bitstream corrupted (bit-flip detected)", err);
            } finally {
                inflater.end();
            }
            byte[] out = restored.toByteArray();
            if (out.length != expectedLen) {
                throw new SecurityException("ZOEZ length mismatch: expected " + expectedLen + ", got " + out.length);
            }
            return out;
        }

        private static boolean matchesMagic(byte[] data, byte[] magic) {
            if (data.length < magic.length) return false;
            for (int i = 0; i < magic.length; i++) {
                if (data[i] != magic[i]) return false;
            }
            return true;
        }

        private static byte[] hash(String jcaName, byte[] data) {
            try {
                return MessageDigest.getInstance(jcaName).digest(data);
            } catch (NoSuchAlgorithmException err) {
                throw new IllegalStateException(jcaName + " unavailable", err);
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

    /**
     * Benchmarks zero-syscall BoringSSL/JCA SHA-256, SHA-384, and SHA-512 throughput over
     * 128-byte aligned 1 MiB streaming buffers matching SHA-512's 1024-bit block boundary.
     */
    static CryptoBenchResult benchmark64BitCrypto(int megabytes) {
        int mb = Math.max(4, Math.min(64, megabytes));
        byte[] chunk = new byte[1024 * 1024]; // 1 MiB = 8,192 x 128-byte SHA-512 blocks
        Arrays.fill(chunk, (byte) 0x5A);

        double sha256Rate = measureDigestMbPerSec("SHA-256", chunk, mb, null);
        double sha384Rate = measureDigestMbPerSec("SHA-384", chunk, mb, null);
        StringBuilder sha512Prefix = new StringBuilder();
        double sha512Rate = measureDigestMbPerSec("SHA-512", chunk, mb, sha512Prefix);

        return new CryptoBenchResult(
                detectCpuArch(),
                detectCryptoFlags(),
                mb,
                sha256Rate,
                sha384Rate,
                sha512Rate,
                sha512Prefix.toString()
        );
    }

    private static double measureDigestMbPerSec(String alg, byte[] chunk, int iterations, StringBuilder prefixOut) {
        try {
            MessageDigest md = MessageDigest.getInstance(alg);
            long t0 = System.nanoTime();
            for (int i = 0; i < iterations; i++) {
                md.update(chunk, 0, chunk.length);
            }
            byte[] digest = md.digest();
            long elapsedNs = Math.max(1L, System.nanoTime() - t0);
            if (prefixOut != null && digest.length >= 8) {
                for (int i = 0; i < 8; i++) {
                    prefixOut.append(String.format(Locale.US, "%02x", digest[i] & 0xFF));
                }
            }
            return iterations / (elapsedNs / 1_000_000_000.0);
        } catch (NoSuchAlgorithmException err) {
            return 0.0;
        }
    }

    private static String detectCpuArch() {
        try {
            if (Build.SUPPORTED_ABIS != null && Build.SUPPORTED_ABIS.length > 0 && Build.SUPPORTED_ABIS[0] != null) {
                return Build.SUPPORTED_ABIS[0];
            }
        } catch (Throwable ignored) {
        }
        String arch = System.getProperty("os.arch");
        return arch == null ? "64-bit" : arch;
    }

    private static String detectCryptoFlags() {
        File cpuinfo = new File("/proc/cpuinfo");
        if (!cpuinfo.canRead()) {
            return "";
        }
        String[] interesting = {"sha512", "sha2", "sha_ni", "avx512f", "avx2", "aes", "asimd", "pmull"};
        StringBuilder found = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new FileReader(cpuinfo))) {
            String line;
            while ((line = br.readLine()) != null) {
                String lower = line.toLowerCase(Locale.US);
                if (lower.startsWith("features") || lower.startsWith("flags")) {
                    for (String flag : interesting) {
                        if (lower.contains(" " + flag) || lower.endsWith(flag)) {
                            if (found.length() > 0) found.append('/');
                            found.append(flag);
                        }
                    }
                    break;
                }
            }
        } catch (Throwable ignored) {
        }
        return found.toString();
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
     * into CNSA 2.0 SHA-384 ZOEZ2 containers, verifying full round-trip decode before replacing.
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
                byte[] packed = BitPackedArchive.compressVerified(raw, DigestAlg.SHA_384);
                if (packed.length >= raw.length) {
                    continue;
                }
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
