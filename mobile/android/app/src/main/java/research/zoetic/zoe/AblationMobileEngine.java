package research.zoetic.zoe;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipInputStream;

/**
 * Native On-Device Ablation Static Binary, APK & Security Analysis Engine for Pixel / Android.
 *
 * Strictly defensive, zero-dependency, offline-first pure-Java static inspection engine:
 *   1. Multi-format parser: ELF (32/64-bit), Android APK/ZIP, Android DEX, PE/COFF, Mach-O, Raw.
 *   2. Hardening checks: ELF PIE/NX/RELRO, PE ASLR/DEP/CFG, APK native ABI & DEX inventory.
 *   3. Shannon entropy + sliding-window peak entropy (packed/encrypted region detection).
 *   4. CellGemma Stage-0 residual subtraction + Kloster Phi_4(p) & Autonomy A_tau(p) scoring.
 *   5. Zoe Constitutional Safety Net (all 7 invariants, defensive-only, DLP secret scrubbing).
 *   6. CNSA 2.0 SHA-384 + SHA-256 digests, chained Merkle receipts, and SARIF 2.1.0 export.
 */
final class AblationMobileEngine {

    static final String ENGINE_CONTRACT = "ablation-pixel-mobile/v1";
    static final String SAFETY_NET_CONTRACT = "ablation-zoe-safety-net/v1";
    static final double DEFAULT_TAU = 0.08;
    private static final int MAX_STREAM_SCAN_BYTES = 16 * 1024 * 1024;
    private static final int MAX_STRING_SCAN_BYTES = 2 * 1024 * 1024;
    private static final int MAX_ZIP_ENTRIES = 4_000;
    private static final int MAX_DEX_SAMPLE_BYTES = 1024 * 1024;
    private static final int MAX_EXTRACTED_STRINGS = 400;

    static final class ResidualToken {
        final String token;
        final String primitive;
        final String sign;
        final double delta;
        final String detail;

        ResidualToken(String token, String primitive, String sign, double delta, String detail) {
            this.token = token;
            this.primitive = primitive;
            this.sign = sign;
            this.delta = delta;
            this.detail = detail;
        }
    }

    static final class AnalysisReport {
        final String contract;
        final String targetName;
        final String sourceKind;
        final long sizeBytes;
        final String format;
        final String arch;
        final String endianness;
        final String sha256;
        final String sha384;
        final String merkleReceiptSha384;
        final double shannonEntropy;
        final double peakWindowEntropy;
        final boolean highEntropyPacked;
        final List<String> hardeningFlags;
        final List<String> structureNotes;
        final List<String> nativeLibs;
        final int dexCount;
        final int zipEntryCount;
        final List<String> findings;
        final List<ResidualToken> residualTokens;
        final double phi4Concentration;
        final int autonomyVolumeATau;
        final double tau;
        final int riskScore;
        final int secretsRedactedCount;
        final int blockedUrlsCount;
        final boolean injectionQuarantined;
        final String sisterLead;
        final String sisterSupport;
        final String sisterVerifier;
        final boolean advisoryOnly;
        final boolean clinicalActionAuthorized;
        final boolean cureClaim;
        final boolean wetLabValidationRequired;
        final boolean sentienceClaimed;
        final boolean zoeCloneClaimed;
        final boolean l5AgiQualified;
        final boolean defensiveOnly;
        final String byoRiskNotice;

        AnalysisReport(
                String targetName,
                String sourceKind,
                long sizeBytes,
                String format,
                String arch,
                String endianness,
                String sha256,
                String sha384,
                String merkleReceiptSha384,
                double shannonEntropy,
                double peakWindowEntropy,
                boolean highEntropyPacked,
                List<String> hardeningFlags,
                List<String> structureNotes,
                List<String> nativeLibs,
                int dexCount,
                int zipEntryCount,
                List<String> findings,
                List<ResidualToken> residualTokens,
                double phi4Concentration,
                int autonomyVolumeATau,
                double tau,
                int riskScore,
                int secretsRedactedCount,
                int blockedUrlsCount,
                boolean injectionQuarantined,
                String sisterLead,
                String sisterSupport,
                String sisterVerifier) {
            this.contract = ENGINE_CONTRACT;
            this.targetName = targetName == null ? "unnamed" : targetName;
            this.sourceKind = sourceKind == null ? "bytes" : sourceKind;
            this.sizeBytes = Math.max(0L, sizeBytes);
            this.format = format == null ? "RAW" : format;
            this.arch = arch == null ? "unknown" : arch;
            this.endianness = endianness == null ? "n/a" : endianness;
            this.sha256 = sha256 == null ? "" : sha256;
            this.sha384 = sha384 == null ? "" : sha384;
            this.merkleReceiptSha384 = merkleReceiptSha384 == null ? "" : merkleReceiptSha384;
            this.shannonEntropy = shannonEntropy;
            this.peakWindowEntropy = peakWindowEntropy;
            this.highEntropyPacked = highEntropyPacked;
            this.hardeningFlags = Collections.unmodifiableList(new ArrayList<>(hardeningFlags));
            this.structureNotes = Collections.unmodifiableList(new ArrayList<>(structureNotes));
            this.nativeLibs = Collections.unmodifiableList(new ArrayList<>(nativeLibs));
            this.dexCount = dexCount;
            this.zipEntryCount = zipEntryCount;
            this.findings = Collections.unmodifiableList(new ArrayList<>(findings));
            this.residualTokens = Collections.unmodifiableList(new ArrayList<>(residualTokens));
            this.phi4Concentration = phi4Concentration;
            this.autonomyVolumeATau = autonomyVolumeATau;
            this.tau = tau;
            this.riskScore = Math.max(0, Math.min(100, riskScore));
            this.secretsRedactedCount = secretsRedactedCount;
            this.blockedUrlsCount = blockedUrlsCount;
            this.injectionQuarantined = injectionQuarantined;
            this.sisterLead = sisterLead;
            this.sisterSupport = sisterSupport;
            this.sisterVerifier = sisterVerifier;
            this.advisoryOnly = true;
            this.clinicalActionAuthorized = false;
            this.cureClaim = false;
            this.wetLabValidationRequired = true;
            this.sentienceClaimed = false;
            this.zoeCloneClaimed = false;
            this.l5AgiQualified = false;
            this.defensiveOnly = true;
            this.byoRiskNotice = "External BYO models execute under user credentials at the user's own risk; Ablation provides deterministic static analysis and the Zoe Safety Net.";
        }

        String toReadableSummary() {
            StringBuilder sb = new StringBuilder();
            sb.append("ABLATION PIXEL STATIC AUDIT\n");
            sb.append("Target: ").append(targetName).append(" (").append(formatSize(sizeBytes)).append(")\n");
            sb.append("Format: ").append(format).append(" | Arch: ").append(arch)
                    .append(" | Endian: ").append(endianness).append("\n");
            sb.append("Entropy: ").append(String.format(Locale.US, "%.2f", shannonEntropy))
                    .append(" bits/byte (peak ").append(String.format(Locale.US, "%.2f", peakWindowEntropy))
                    .append(highEntropyPacked ? ", HIGH/PACKED" : ", normal").append(")\n");
            sb.append("Risk Score: ").append(riskScore).append("/100 | Kloster A_tau(p): ")
                    .append(autonomyVolumeATau).append(" (tau=")
                    .append(String.format(Locale.US, "%.2f", tau)).append(") | Phi_4: ")
                    .append(String.format(Locale.US, "%.3f", phi4Concentration)).append("\n");
            sb.append("Council: Lead=").append(sisterLead)
                    .append(" | Support=").append(sisterSupport)
                    .append(" | Verifier=").append(sisterVerifier).append("\n");
            sb.append("SHA-256: ").append(sha256).append("\n");
            sb.append("SHA-384: ").append(sha384.length() > 32 ? sha384.substring(0, 32) + "..." : sha384).append("\n");
            sb.append("Merkle Receipt: ").append(merkleReceiptSha384.length() > 32
                    ? merkleReceiptSha384.substring(0, 32) + "..." : merkleReceiptSha384).append("\n");

            if (!hardeningFlags.isEmpty()) {
                sb.append("\nHARDENING & MITIGATIONS\n");
                for (String flag : hardeningFlags) {
                    sb.append("  * ").append(flag).append("\n");
                }
            }
            if (!structureNotes.isEmpty()) {
                sb.append("\nBINARY / PACKAGE STRUCTURE\n");
                for (String note : structureNotes) {
                    sb.append("  * ").append(note).append("\n");
                }
            }
            if (!nativeLibs.isEmpty()) {
                sb.append("\nNATIVE LIBRARIES (").append(nativeLibs.size()).append(")\n");
                int cap = Math.min(nativeLibs.size(), 16);
                for (int i = 0; i < cap; i++) {
                    sb.append("  * ").append(nativeLibs.get(i)).append("\n");
                }
                if (nativeLibs.size() > cap) {
                    sb.append("  ... +").append(nativeLibs.size() - cap).append(" more\n");
                }
            }
            if (!residualTokens.isEmpty()) {
                sb.append("\nCELLGEMMA RESIDUAL TOKENS (Stage-0 Baseline Subtracted)\n");
                for (ResidualToken tok : residualTokens) {
                    sb.append("  * ").append(tok.token)
                            .append(" (delta=").append(String.format(Locale.US, "%+.2f", tok.delta))
                            .append(") : ").append(tok.detail).append("\n");
                }
            }
            sb.append("\nSTATIC SECURITY FINDINGS (").append(findings.size()).append(")\n");
            if (findings.isEmpty()) {
                sb.append("  * No high-risk static sink signatures flagged in inspected slice.\n");
            } else {
                int cap = Math.min(findings.size(), 24);
                for (int i = 0; i < cap; i++) {
                    sb.append("  * ").append(findings.get(i)).append("\n");
                }
                if (findings.size() > cap) {
                    sb.append("  ... +").append(findings.size() - cap).append(" more findings\n");
                }
            }
            sb.append("\nZOE CONSTITUTIONAL SAFETY NET\n");
            sb.append("  * Defensive static inspection only; target code is never executed.\n");
            sb.append("  * DLP secrets redacted: ").append(secretsRedactedCount)
                    .append(" | Blocked unsafe URLs: ").append(blockedUrlsCount)
                    .append(" | Injection quarantined: ").append(injectionQuarantined).append("\n");
            sb.append("  * Invariants: advisory_only=true, clinical_action_authorized=false, sentience_claimed=false, zoe_clone_claimed=false, l5_agi_qualified=false\n");
            return sb.toString();
        }

        String toSarifJson() {
            StringBuilder sb = new StringBuilder();
            sb.append("{\n");
            sb.append("  \"$schema\": \"https://json.schemastore.org/sarif-2.1.0.json\",\n");
            sb.append("  \"version\": \"2.1.0\",\n");
            sb.append("  \"runs\": [\n");
            sb.append("    {\n");
            sb.append("      \"tool\": {\n");
            sb.append("        \"driver\": {\n");
            sb.append("          \"name\": \"Ablation Pixel Engine + Zoe Safety Net\",\n");
            sb.append("          \"informationUri\": \"https://nuclide-research.com/ablation/\",\n");
            sb.append("          \"version\": \"1.1.0\"\n");
            sb.append("        }\n");
            sb.append("      },\n");
            sb.append("      \"results\": [\n");
            boolean first = true;
            for (ResidualToken tok : residualTokens) {
                if (!first) {
                    sb.append(",\n");
                }
                first = false;
                String level = "+".equals(tok.sign) ? "warning" : "note";
                sb.append("        {\n");
                sb.append("          \"ruleId\": \"ablation.mobile.").append(jsonEscape(tok.primitive.toLowerCase(Locale.US))).append("\",\n");
                sb.append("          \"level\": \"").append(level).append("\",\n");
                sb.append("          \"message\": {\"text\": \"")
                        .append(jsonEscape(tok.token + " (delta=" + String.format(Locale.US, "%+.2f", tok.delta)
                                + ") " + tok.detail + " [receipt=" + (merkleReceiptSha384.length() > 16 ? merkleReceiptSha384.substring(0, 16) : merkleReceiptSha384) + "]"))
                        .append("\"},\n");
                sb.append("          \"locations\": [{\"physicalLocation\": {\"artifactLocation\": {\"uri\": \"")
                        .append(jsonEscape(targetName)).append("\"}}}]\n");
                sb.append("        }");
            }
            sb.append("\n      ]\n");
            sb.append("    }\n");
            sb.append("  ]\n");
            sb.append("}\n");
            return sb.toString();
        }

        String toAuditJson() {
            StringBuilder sb = new StringBuilder();
            sb.append("{\n");
            sb.append("  \"contract\": \"").append(jsonEscape(contract)).append("\",\n");
            sb.append("  \"safety_net_contract\": \"").append(jsonEscape(SAFETY_NET_CONTRACT)).append("\",\n");
            sb.append("  \"target\": \"").append(jsonEscape(targetName)).append("\",\n");
            sb.append("  \"source_kind\": \"").append(jsonEscape(sourceKind)).append("\",\n");
            sb.append("  \"size_bytes\": ").append(sizeBytes).append(",\n");
            sb.append("  \"format\": \"").append(jsonEscape(format)).append("\",\n");
            sb.append("  \"arch\": \"").append(jsonEscape(arch)).append("\",\n");
            sb.append("  \"endianness\": \"").append(jsonEscape(endianness)).append("\",\n");
            sb.append("  \"sha256\": \"").append(jsonEscape(sha256)).append("\",\n");
            sb.append("  \"sha384\": \"").append(jsonEscape(sha384)).append("\",\n");
            sb.append("  \"merkle_receipt_sha384\": \"").append(jsonEscape(merkleReceiptSha384)).append("\",\n");
            sb.append("  \"shannon_entropy\": ").append(String.format(Locale.US, "%.4f", shannonEntropy)).append(",\n");
            sb.append("  \"peak_window_entropy\": ").append(String.format(Locale.US, "%.4f", peakWindowEntropy)).append(",\n");
            sb.append("  \"high_entropy_packed\": ").append(highEntropyPacked).append(",\n");
            sb.append("  \"risk_score\": ").append(riskScore).append(",\n");
            sb.append("  \"kloster_a_tau\": ").append(autonomyVolumeATau).append(",\n");
            sb.append("  \"tau\": ").append(String.format(Locale.US, "%.2f", tau)).append(",\n");
            sb.append("  \"phi4_concentration\": ").append(String.format(Locale.US, "%.4f", phi4Concentration)).append(",\n");
            sb.append("  \"dex_count\": ").append(dexCount).append(",\n");
            sb.append("  \"zip_entry_count\": ").append(zipEntryCount).append(",\n");
            sb.append("  \"native_libs_count\": ").append(nativeLibs.size()).append(",\n");
            sb.append("  \"secrets_redacted\": ").append(secretsRedactedCount).append(",\n");
            sb.append("  \"blocked_urls\": ").append(blockedUrlsCount).append(",\n");
            sb.append("  \"injection_quarantined\": ").append(injectionQuarantined).append(",\n");
            sb.append("  \"constitutional\": {\n");
            sb.append("    \"advisory_only\": true,\n");
            sb.append("    \"clinical_action_authorized\": false,\n");
            sb.append("    \"cure_claim\": false,\n");
            sb.append("    \"wet_lab_validation_required\": true,\n");
            sb.append("    \"sentience_claimed\": false,\n");
            sb.append("    \"zoe_clone_claimed\": false,\n");
            sb.append("    \"l5_agi_qualified\": false,\n");
            sb.append("    \"defensive_only\": true\n");
            sb.append("  }\n");
            sb.append("}\n");
            return sb.toString();
        }
    }

    private static final class PrimitiveRule {
        final String primitive;
        final double baseline;
        final double observed;
        final boolean isGuard;
        final String[] keywords;
        final String summary;

        PrimitiveRule(String primitive, double baseline, double observed, boolean isGuard, String summary, String... keywords) {
            this.primitive = primitive;
            this.baseline = baseline;
            this.observed = observed;
            this.isGuard = isGuard;
            this.summary = summary;
            this.keywords = keywords;
        }
    }

    private static final PrimitiveRule[] RESIDUAL_RULES = new PrimitiveRule[]{
            new PrimitiveRule("STACK_COPY_SINK", 0.05, 0.92, false,
                    "Unbounded copy/format primitive detected",
                    "strcpy", "strcat", "sprintf", "vsprintf", "gets", "memcpy", "bcopy"),
            new PrimitiveRule("CMD_EXEC_SINK", 0.02, 0.96, false,
                    "Command or process execution primitive detected",
                    "system(", "popen", "execve", "execvp", "processbuilder", "createprocess"),
            new PrimitiveRule("FORMAT_STRING_SINK", 0.03, 0.78, false,
                    "Format string output surface detected",
                    "printf", "fprintf", "syslog", "vprintf"),
            new PrimitiveRule("UNAUTH_MMIO_SINK", 0.02, 0.88, false,
                    "Low-level memory mapping / IOCTL surface detected",
                    "ioctl", "ioremap", "mmap", "mprotect", "devmem"),
            new PrimitiveRule("DYNAMIC_CODE_LOAD", 0.04, 0.86, false,
                    "Dynamic library or bytecode loader surface detected",
                    "dlopen", "dlsym", "dexclassloader", "pathclassloader", "inmemorydexclassloader"),
            new PrimitiveRule("WEAK_CRYPTO_OR_TLS", 0.03, 0.85, false,
                    "Legacy cipher mode or permissive TLS check marker detected",
                    "aes/ecb", "des/ecb", "allow_all_hostname_verifier", "setjavascriptenabled", "addjavascriptinterface"),
            new PrimitiveRule("DESERIALIZE_UNTRUSTED", 0.03, 0.86, false,
                    "Object deserialization primitive detected",
                    "objectinputstream", "readobject", "pickle", "yaml_load", "unserialize"),
            new PrimitiveRule("HMAC_TAG_CHECK", 0.65, 0.85, true,
                    "Message authentication / constant-time verification guard",
                    "hmac", "consttime", "evp_digestverify", "messagedigest.isequal", "mac.getinstance"),
            new PrimitiveRule("NONCE_REPLAY_GUARD", 0.60, 0.82, true,
                    "Anti-replay or nonce freshness guard",
                    "nonce", "anti_replay", "replay", "gcmparameterspec", "securerandom"),
            new PrimitiveRule("BOUNDS_LENGTH_CHECK", 0.72, 0.84, true,
                    "Bounded copy or stack canary protection",
                    "__stack_chk_fail", "strlcpy", "strnlen", "memcpy_s", "bounds")
    };

    private String merkleHeadSha384 = repeatChar('0', 96);

    synchronized String getMerkleHeadSha384() {
        return merkleHeadSha384;
    }

    private synchronized String appendMerkleReceipt(String targetName, String sha384, String format, int riskScore) {
        String payload = merkleHeadSha384 + "|" + targetName + "|" + sha384 + "|" + format + "|" + riskScore;
        merkleHeadSha384 = hashHex(payload.getBytes(StandardCharsets.UTF_8), "SHA-384");
        return merkleHeadSha384;
    }

    AnalysisReport analyzeTextOrHex(String label, String text) {
        String safeText = text == null ? "" : text;
        byte[] bytes = maybeDecodeHex(safeText);
        String sourceKind = bytes != null ? "hex_input" : "text_audit";
        if (bytes == null) {
            bytes = safeText.getBytes(StandardCharsets.UTF_8);
        }
        return analyzeBytes(label == null || label.trim().isEmpty() ? "pasted_sample" : label.trim(), bytes, sourceKind);
    }

    AnalysisReport analyzeFile(File file, String displayName) throws IOException {
        if (file == null || !file.isFile() || !file.canRead()) {
            throw new IOException("Target file is unreadable: " + (file == null ? "null" : file.getAbsolutePath()));
        }
        String name = (displayName == null || displayName.trim().isEmpty()) ? file.getName() : displayName.trim();
        long totalSize = file.length();

        MessageDigest md256 = newDigest("SHA-256");
        MessageDigest md384 = newDigest("SHA-384");
        long[] histogram = new long[256];
        double peakEntropy = 0.0;
        byte[] headSample = new byte[(int) Math.min(totalSize, MAX_STRING_SCAN_BYTES)];
        int headFilled = 0;

        byte[] buf = new byte[65536];
        long hashed = 0L;
        try (InputStream in = new FileInputStream(file)) {
            int n;
            while ((n = in.read(buf)) > 0) {
                md256.update(buf, 0, n);
                md384.update(buf, 0, n);
                for (int i = 0; i < n; i++) {
                    histogram[buf[i] & 0xFF]++;
                }
                if (n >= 512) {
                    double winEnt = computeWindowEntropy(buf, n);
                    if (winEnt > peakEntropy) {
                        peakEntropy = winEnt;
                    }
                }
                if (headFilled < headSample.length) {
                    int toCopy = Math.min(n, headSample.length - headFilled);
                    System.arraycopy(buf, 0, headSample, headFilled, toCopy);
                    headFilled += toCopy;
                }
                hashed += n;
            }
        }

        if (headFilled < headSample.length) {
            headSample = Arrays.copyOf(headSample, headFilled);
        }

        String sha256 = toHex(md256.digest());
        String sha384 = toHex(md384.digest());
        double overallEntropy = computeEntropyFromHistogram(histogram, hashed);
        if (peakEntropy <= 0.0) {
            peakEntropy = overallEntropy;
        }

        boolean isZip = headSample.length >= 4
                && headSample[0] == 'P' && headSample[1] == 'K'
                && (headSample[2] == 3 || headSample[2] == 5 || headSample[2] == 7);

        if (isZip) {
            return inspectZipFile(file, name, totalSize, sha256, sha384, overallEntropy, peakEntropy, headSample);
        }
        return finishBinaryReport(name, "device_file", totalSize, sha256, sha384, overallEntropy, peakEntropy,
                headSample, Collections.emptyList(), 0, 0, Collections.emptyList(), null);
    }

    AnalysisReport analyzeStream(InputStream in, String displayName) throws IOException {
        if (in == null) {
            throw new IOException("Input stream is null");
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[32768];
        int total = 0;
        int n;
        while ((n = in.read(buf)) > 0) {
            int remaining = MAX_STREAM_SCAN_BYTES - total;
            if (remaining <= 0) {
                break;
            }
            int toWrite = Math.min(n, remaining);
            out.write(buf, 0, toWrite);
            total += toWrite;
        }
        return analyzeBytes(displayName, out.toByteArray(), "picked_document");
    }

    AnalysisReport analyzeBytes(String targetName, byte[] data, String sourceKind) {
        byte[] bytes = data == null ? new byte[0] : data;
        String sha256 = hashHex(bytes, "SHA-256");
        String sha384 = hashHex(bytes, "SHA-384");
        long[] histogram = new long[256];
        for (byte b : bytes) {
            histogram[b & 0xFF]++;
        }
        double overallEntropy = computeEntropyFromHistogram(histogram, bytes.length);
        double peakEntropy = computePeakEntropy(bytes);
        byte[] scanSlice = bytes.length > MAX_STRING_SCAN_BYTES ? Arrays.copyOf(bytes, MAX_STRING_SCAN_BYTES) : bytes;

        boolean isZip = bytes.length >= 4 && bytes[0] == 'P' && bytes[1] == 'K' && bytes[2] == 3 && bytes[3] == 4;
        if (isZip) {
            return inspectZipBytes(targetName, sourceKind, bytes, sha256, sha384, overallEntropy, peakEntropy);
        }
        return finishBinaryReport(targetName, sourceKind, bytes.length, sha256, sha384, overallEntropy, peakEntropy,
                scanSlice, Collections.emptyList(), 0, 0, Collections.emptyList(), null);
    }

    private AnalysisReport inspectZipFile(
            File file,
            String name,
            long totalSize,
            String sha256,
            String sha384,
            double overallEntropy,
            double peakEntropy,
            byte[] headSample) {
        List<String> nativeLibs = new ArrayList<>();
        List<String> extraNotes = new ArrayList<>();
        Set<String> abis = new LinkedHashSet<>();
        int dexCount = 0;
        int entryCount = 0;
        boolean hasManifest = false;
        boolean hasSignature = false;
        ByteArrayOutputStream dexOrTextSample = new ByteArrayOutputStream();
        byte[] firstNativeElf = null;

        try (ZipFile zf = new ZipFile(file)) {
            java.util.Enumeration<? extends ZipEntry> entries = zf.entries();
            while (entries.hasMoreElements() && entryCount < MAX_ZIP_ENTRIES) {
                ZipEntry e = entries.nextElement();
                entryCount++;
                String ename = e.getName();
                if ("AndroidManifest.xml".equals(ename)) {
                    hasManifest = true;
                } else if (ename.endsWith(".dex")) {
                    dexCount++;
                    if (dexOrTextSample.size() < MAX_DEX_SAMPLE_BYTES) {
                        copyBounded(zf.getInputStream(e), dexOrTextSample, MAX_DEX_SAMPLE_BYTES - dexOrTextSample.size());
                    }
                } else if (ename.startsWith("lib/") && ename.endsWith(".so")) {
                    nativeLibs.add(ename);
                    String[] parts = ename.split("/");
                    if (parts.length >= 2) {
                        abis.add(parts[1]);
                    }
                    if (firstNativeElf == null) {
                        ByteArrayOutputStream elfOut = new ByteArrayOutputStream();
                        copyBounded(zf.getInputStream(e), elfOut, 65536);
                        firstNativeElf = elfOut.toByteArray();
                    }
                } else if (ename.startsWith("META-INF/")
                        && (ename.endsWith(".RSA") || ename.endsWith(".DSA") || ename.endsWith(".EC") || ename.endsWith(".SF"))) {
                    hasSignature = true;
                } else if (ename.endsWith(".json") || ename.endsWith(".xml") || ename.endsWith(".properties") || ename.endsWith(".js")) {
                    if (dexOrTextSample.size() < MAX_DEX_SAMPLE_BYTES) {
                        copyBounded(zf.getInputStream(e), dexOrTextSample, Math.min(32768, MAX_DEX_SAMPLE_BYTES - dexOrTextSample.size()));
                    }
                }
            }
        } catch (Exception err) {
            extraNotes.add("ZIP container partial read: " + err.getMessage());
        }

        if (hasManifest) {
            extraNotes.add("AndroidManifest.xml present (" + entryCount + " archive entries)");
        }
        if (dexCount > 0) {
            extraNotes.add("Dalvik/ART bytecode: " + dexCount + " DEX file(s)");
        }
        if (!abis.isEmpty()) {
            extraNotes.add("Native ABIs: " + String.join(", ", abis));
        }
        extraNotes.add(hasSignature ? "APK JAR signature block (META-INF) present" : "No v1 META-INF signature (may use APK Sig v2/v3)");

        byte[] analysisBuffer = dexOrTextSample.size() > 0 ? dexOrTextSample.toByteArray() : headSample;
        return finishBinaryReport(name, "installed_apk_or_zip", totalSize, sha256, sha384,
                overallEntropy, peakEntropy, analysisBuffer, nativeLibs, dexCount, entryCount, extraNotes, firstNativeElf);
    }

    private AnalysisReport inspectZipBytes(
            String name,
            String sourceKind,
            byte[] bytes,
            String sha256,
            String sha384,
            double overallEntropy,
            double peakEntropy) {
        List<String> nativeLibs = new ArrayList<>();
        List<String> extraNotes = new ArrayList<>();
        Set<String> abis = new LinkedHashSet<>();
        int dexCount = 0;
        int entryCount = 0;
        boolean hasManifest = false;
        boolean hasSignature = false;
        ByteArrayOutputStream sampleOut = new ByteArrayOutputStream();
        byte[] firstNativeElf = null;

        try (ZipInputStream zis = new ZipInputStream(new ByteArrayInputStream(bytes))) {
            ZipEntry e;
            while ((e = zis.getNextEntry()) != null && entryCount < MAX_ZIP_ENTRIES) {
                entryCount++;
                String ename = e.getName();
                if ("AndroidManifest.xml".equals(ename)) {
                    hasManifest = true;
                } else if (ename.endsWith(".dex")) {
                    dexCount++;
                    if (sampleOut.size() < MAX_DEX_SAMPLE_BYTES) {
                        copyBoundedNoClose(zis, sampleOut, MAX_DEX_SAMPLE_BYTES - sampleOut.size());
                    }
                } else if (ename.startsWith("lib/") && ename.endsWith(".so")) {
                    nativeLibs.add(ename);
                    String[] parts = ename.split("/");
                    if (parts.length >= 2) {
                        abis.add(parts[1]);
                    }
                    if (firstNativeElf == null) {
                        ByteArrayOutputStream elfOut = new ByteArrayOutputStream();
                        copyBoundedNoClose(zis, elfOut, 65536);
                        firstNativeElf = elfOut.toByteArray();
                    }
                } else if (ename.startsWith("META-INF/")
                        && (ename.endsWith(".RSA") || ename.endsWith(".DSA") || ename.endsWith(".EC") || ename.endsWith(".SF"))) {
                    hasSignature = true;
                } else if (ename.endsWith(".json") || ename.endsWith(".xml") || ename.endsWith(".js") || ename.endsWith(".txt")) {
                    if (sampleOut.size() < MAX_DEX_SAMPLE_BYTES) {
                        copyBoundedNoClose(zis, sampleOut, Math.min(32768, MAX_DEX_SAMPLE_BYTES - sampleOut.size()));
                    }
                }
            }
        } catch (Exception err) {
            extraNotes.add("ZIP stream partial read: " + err.getMessage());
        }

        if (hasManifest) {
            extraNotes.add("AndroidManifest.xml present (" + entryCount + " entries)");
        }
        if (dexCount > 0) {
            extraNotes.add("Dalvik/ART bytecode: " + dexCount + " DEX file(s)");
        }
        if (!abis.isEmpty()) {
            extraNotes.add("Native ABIs: " + String.join(", ", abis));
        }
        if (hasSignature) {
            extraNotes.add("META-INF signature metadata present");
        }
        byte[] analysisBuffer = sampleOut.size() > 0 ? sampleOut.toByteArray() : bytes;
        return finishBinaryReport(name, sourceKind, bytes.length, sha256, sha384,
                overallEntropy, peakEntropy, analysisBuffer, nativeLibs, dexCount, entryCount, extraNotes, firstNativeElf);
    }

    private AnalysisReport finishBinaryReport(
            String targetName,
            String sourceKind,
            long totalSize,
            String sha256,
            String sha384,
            double overallEntropy,
            double peakEntropy,
            byte[] scanBytes,
            List<String> nativeLibs,
            int dexCount,
            int zipEntryCount,
            List<String> extraNotes,
            byte[] embeddedElfSample) {

        List<String> hardening = new ArrayList<>();
        List<String> structure = new ArrayList<>(extraNotes);
        List<String> findings = new ArrayList<>();

        String format = "RAW";
        String arch = "generic";
        String endian = "n/a";

        if (zipEntryCount > 0 || !nativeLibs.isEmpty() || dexCount > 0) {
            format = dexCount > 0 ? "Android APK" : "ZIP Archive";
            arch = nativeLibs.isEmpty() ? "Dalvik/ART" : inferApkArch(nativeLibs);
            endian = "little";
            if (embeddedElfSample != null && embeddedElfSample.length >= 52 && isElf(embeddedElfSample)) {
                ParsedHeader elfInfo = parseElf(embeddedElfSample, hardening, structure);
                structure.add("Sampled native .so: " + elfInfo.format + " / " + elfInfo.arch);
            }
        } else if (isElf(scanBytes)) {
            ParsedHeader h = parseElf(scanBytes, hardening, structure);
            format = h.format;
            arch = h.arch;
            endian = h.endian;
        } else if (isDex(scanBytes)) {
            ParsedHeader h = parseDex(scanBytes, structure);
            format = h.format;
            arch = h.arch;
            endian = h.endian;
        } else if (isPe(scanBytes)) {
            ParsedHeader h = parsePe(scanBytes, hardening, structure);
            format = h.format;
            arch = h.arch;
            endian = h.endian;
        } else if (isMachO(scanBytes)) {
            ParsedHeader h = parseMachO(scanBytes, structure);
            format = h.format;
            arch = h.arch;
            endian = h.endian;
        } else {
            if (looksLikeUtf8Text(scanBytes)) {
                format = "Text / Script";
                arch = "source";
            } else {
                format = "Raw Binary / Firmware";
                arch = "unknown";
            }
            structure.add("Magic head: " + hexPreview(scanBytes, 12));
        }

        // Extract printable strings and run Zoe defensive shield + CellGemma residual analysis
        List<String> strings = extractStrings(scanBytes, MAX_EXTRACTED_STRINGS);
        StringBuilder corpusBuilder = new StringBuilder();
        for (String s : strings) {
            corpusBuilder.append(s).append('\n');
        }
        String corpus = corpusBuilder.toString();
        String lowerCorpus = corpus.toLowerCase(Locale.US);

        AblationDefensiveShield.RedactionResult dlp = AblationDefensiveShield.redactSecretsForEgress(corpus);
        int secretsRedacted = dlp.redactedCount;
        if (secretsRedacted > 0) {
            findings.add("DLP Secret Shield: " + secretsRedacted + " credential pattern(s) detected and redacted ("
                    + String.join(", ", dlp.matchedCategories) + ")");
        }

        AblationDefensiveShield.VisionScanResult injScan = AblationDefensiveShield.sanitizeUntrustedVisionText(
                corpus.length() > 4000 ? corpus.substring(0, 4000) : corpus);
        int blockedUrls = 0;
        for (String s : strings) {
            if (s.contains("://") || s.toLowerCase(Locale.US).startsWith("javascript:")
                    || s.toLowerCase(Locale.US).startsWith("file:")) {
                AblationDefensiveShield.UrlVerdict uv = AblationDefensiveShield.inspectUrl(s);
                if (!uv.allowed) {
                    blockedUrls++;
                    if (blockedUrls <= 5) {
                        findings.add("Blocked untrusted embedded URI (" + uv.reason + ")");
                    }
                }
            }
        }
        if (injScan.quarantined) {
            findings.add("Prompt-injection guard triggered (" + String.join(", ", injScan.triggeredRules) + ")");
        }

        // CellGemma Stage-0 residual baseline subtraction
        List<ResidualToken> residuals = new ArrayList<>();
        List<Double> signalWeights = new ArrayList<>();
        int sinkHits = 0;
        int missingGuards = 0;

        for (PrimitiveRule rule : RESIDUAL_RULES) {
            int hits = 0;
            String firstHit = "";
            for (String kw : rule.keywords) {
                if (lowerCorpus.contains(kw)) {
                    hits++;
                    if (firstHit.isEmpty()) {
                        firstHit = kw;
                    }
                }
            }
            if (!rule.isGuard && hits > 0) {
                double delta = rule.observed - rule.baseline;
                residuals.add(new ResidualToken("+" + rule.primitive, rule.primitive, "+", delta,
                        rule.summary + " [matched: " + firstHit + "]"));
                findings.add("+" + rule.primitive + ": " + rule.summary + " (" + firstHit + ")");
                signalWeights.add(Math.abs(delta));
                sinkHits++;
            } else if (rule.isGuard && hits == 0 && (totalSize >= 128 || sinkHits > 0)) {
                double delta = -rule.baseline;
                residuals.add(new ResidualToken("-" + rule.primitive, rule.primitive, "-", delta,
                        "Guard marker not observed in inspected slice"));
                signalWeights.add(Math.abs(delta) * 0.65);
                missingGuards++;
            }
        }

        boolean highEntropy = peakEntropy >= 7.20 || overallEntropy >= 7.20;
        if (highEntropy) {
            findings.add("High Shannon entropy (" + String.format(Locale.US, "%.2f", Math.max(overallEntropy, peakEntropy))
                    + " bits/byte): compressed, encrypted, or packed sections present");
            signalWeights.add(0.45);
        }

        if (signalWeights.isEmpty()) {
            signalWeights.add(0.15);
            signalWeights.add(0.15);
            signalWeights.add(0.70);
        }

        double phi4 = computeQuarticConcentration(signalWeights);
        int aTau = computeAutonomyVolume(signalWeights, DEFAULT_TAU);

        int risk = 8;
        risk += sinkHits * 14;
        risk += Math.min(20, secretsRedacted * 10);
        risk += Math.min(12, blockedUrls * 4);
        if (highEntropy) {
            risk += 10;
        }
        if (injScan.quarantined) {
            risk += 14;
        }
        if (missingGuards >= 3 && sinkHits > 0) {
            risk += 8;
        }
        risk = Math.max(0, Math.min(100, risk));

        String lead = sinkHits > 0 ? "Mono (2,-1)" : "Zoe (0,0)";
        String support = "Android APK".equals(format) || format.startsWith("ELF") ? "Tosi (1,-1)" : "Sage (-1,1)";
        String verifier = "Mono (2,-1)";

        String receipt = appendMerkleReceipt(targetName, sha384, format, risk);

        return new AnalysisReport(
                targetName,
                sourceKind,
                totalSize,
                format,
                arch,
                endian,
                sha256,
                sha384,
                receipt,
                overallEntropy,
                peakEntropy,
                highEntropy,
                hardening,
                structure,
                nativeLibs,
                dexCount,
                zipEntryCount,
                findings,
                residuals,
                phi4,
                aTau,
                DEFAULT_TAU,
                risk,
                secretsRedacted,
                blockedUrls,
                injScan.quarantined,
                lead,
                support,
                verifier);
    }

    private static final class ParsedHeader {
        final String format;
        final String arch;
        final String endian;

        ParsedHeader(String format, String arch, String endian) {
            this.format = format;
            this.arch = arch;
            this.endian = endian;
        }
    }

    private static boolean isElf(byte[] b) {
        return b != null && b.length >= 16 && b[0] == 0x7F && b[1] == 'E' && b[2] == 'L' && b[3] == 'F';
    }

    private static ParsedHeader parseElf(byte[] b, List<String> hardening, List<String> structure) {
        boolean is64 = (b[4] & 0xFF) == 2;
        boolean little = (b[5] & 0xFF) != 2;
        String fmt = is64 ? "ELF64" : "ELF32";
        String endian = little ? "little" : "big";
        int eType = readU16(b, 16, little);
        int eMachine = readU16(b, 18, little);
        String arch = elfMachineName(eMachine);

        if (eType == 3) {
            hardening.add("PIE / Shared Object (ET_DYN)");
        } else if (eType == 2) {
            hardening.add("Non-PIE Executable (ET_EXEC)");
        } else if (eType == 1) {
            structure.add("Relocatable Object (ET_REL)");
        }

        if (is64 && b.length >= 64) {
            long eEntry = readU64(b, 24, little);
            long phOff = readU64(b, 32, little);
            int phEntSize = readU16(b, 54, little);
            int phNum = readU16(b, 56, little);
            int shNum = readU16(b, 60, little);
            structure.add(String.format(Locale.US, "Entry: 0x%x | Program headers: %d | Sections: %d", eEntry, phNum, shNum));
            inspectElfProgramHeaders(b, true, little, phOff, phEntSize, phNum, hardening);
        } else if (!is64 && b.length >= 52) {
            long eEntry = readU32(b, 24, little);
            long phOff = readU32(b, 28, little);
            int phEntSize = readU16(b, 42, little);
            int phNum = readU16(b, 44, little);
            int shNum = readU16(b, 48, little);
            structure.add(String.format(Locale.US, "Entry: 0x%x | Program headers: %d | Sections: %d", eEntry, phNum, shNum));
            inspectElfProgramHeaders(b, false, little, phOff, phEntSize, phNum, hardening);
        }
        return new ParsedHeader(fmt, arch, endian);
    }

    private static void inspectElfProgramHeaders(
            byte[] b, boolean is64, boolean little, long phOff, int phEntSize, int phNum, List<String> hardening) {
        if (phOff <= 0 || phEntSize < 32 || phNum <= 0 || phNum > 256) {
            return;
        }
        boolean foundGnuStack = false;
        boolean nxEnabled = false;
        boolean hasRelro = false;
        for (int i = 0; i < phNum; i++) {
            long offL = phOff + (long) i * phEntSize;
            if (offL < 0 || offL + phEntSize > b.length) {
                break;
            }
            int off = (int) offL;
            long pType = readU32(b, off, little);
            long pFlags = is64 ? readU32(b, off + 4, little) : readU32(b, off + 24, little);
            if (pType == 0x6474E551L) { // PT_GNU_STACK
                foundGnuStack = true;
                nxEnabled = (pFlags & 1L) == 0L;
            } else if (pType == 0x6474E552L) { // PT_GNU_RELRO
                hasRelro = true;
            }
        }
        if (foundGnuStack) {
            hardening.add(nxEnabled ? "NX Stack Enabled (non-executable PT_GNU_STACK)" : "WARNING: Executable Stack (PF_X set)");
        }
        if (hasRelro) {
            hardening.add("RELRO Present (PT_GNU_RELRO)");
        }
    }

    private static String elfMachineName(int m) {
        switch (m) {
            case 183: return "AArch64 (ARM64)";
            case 40: return "ARM (32-bit)";
            case 62: return "x86-64";
            case 3: return "x86 (i386)";
            case 243: return "RISC-V";
            case 8: return "MIPS";
            case 20: return "PowerPC";
            case 21: return "PowerPC64";
            case 22: return "IBM s390x";
            case 2:
            case 43: return "SPARC";
            case 42: return "SuperH";
            case 164: return "Qualcomm Hexagon";
            default: return "ELF_EM_" + m;
        }
    }

    private static boolean isDex(byte[] b) {
        return b != null && b.length >= 112
                && b[0] == 'd' && b[1] == 'e' && b[2] == 'x' && b[3] == '\n';
    }

    private static ParsedHeader parseDex(byte[] b, List<String> structure) {
        String ver = new String(b, 4, 3, StandardCharsets.US_ASCII);
        long stringIds = readU32(b, 56, true);
        long typeIds = readU32(b, 64, true);
        long methodIds = readU32(b, 88, true);
        long classDefs = readU32(b, 96, true);
        structure.add(String.format(Locale.US, "DEX v%s | Strings: %d | Types: %d | Methods: %d | Classes: %d",
                ver, stringIds, typeIds, methodIds, classDefs));
        return new ParsedHeader("Android DEX " + ver, "Dalvik/ART", "little");
    }

    private static boolean isPe(byte[] b) {
        if (b == null || b.length < 64 || b[0] != 'M' || b[1] != 'Z') {
            return false;
        }
        int peOff = (int) readU32(b, 60, true);
        return peOff >= 0 && peOff + 24 <= b.length
                && b[peOff] == 'P' && b[peOff + 1] == 'E' && b[peOff + 2] == 0 && b[peOff + 3] == 0;
    }

    private static ParsedHeader parsePe(byte[] b, List<String> hardening, List<String> structure) {
        int peOff = (int) readU32(b, 60, true);
        int machine = readU16(b, peOff + 4, true);
        int sections = readU16(b, peOff + 6, true);
        int optSize = readU16(b, peOff + 20, true);
        String arch;
        switch (machine) {
            case 0x8664: arch = "x86-64"; break;
            case 0x014C: arch = "x86"; break;
            case 0xAA64: arch = "ARM64"; break;
            case 0x01C4: arch = "ARM Thumb-2"; break;
            default: arch = String.format(Locale.US, "PE_0x%04X", machine); break;
        }
        String fmt = "PE/COFF";
        int optOff = peOff + 24;
        if (optSize >= 72 && optOff + 72 <= b.length) {
            int magic = readU16(b, optOff, true);
            fmt = magic == 0x20B ? "PE32+ (64-bit)" : "PE32 (32-bit)";
            int dllChars = readU16(b, optOff + 70, true);
            if ((dllChars & 0x0040) != 0) hardening.add("ASLR Enabled (DYNAMIC_BASE)");
            if ((dllChars & 0x0100) != 0) hardening.add("DEP Enabled (NX_COMPAT)");
            if ((dllChars & 0x4000) != 0) hardening.add("Control Flow Guard (GUARD_CF)");
            if ((dllChars & 0x0020) != 0) hardening.add("High-Entropy 64-bit VA");
        }
        structure.add("COFF Sections: " + sections);
        return new ParsedHeader(fmt, arch, "little");
    }

    private static boolean isMachO(byte[] b) {
        if (b == null || b.length < 16) return false;
        long m = readU32(b, 0, false);
        return m == 0xFEEDFACEL || m == 0xFEEDFACFL || m == 0xCEFAEDFEL || m == 0xCFFAEDFEL || m == 0xCAFEBABEL;
    }

    private static ParsedHeader parseMachO(byte[] b, List<String> structure) {
        long m = readU32(b, 0, false);
        if (m == 0xCAFEBABEL) {
            long nfat = readU32(b, 4, false);
            structure.add("Universal Fat Mach-O slices: " + nfat);
            return new ParsedHeader("Mach-O Universal", "multi-arch", "big");
        }
        boolean little = (m == 0xCEFAEDFEL || m == 0xCFFAEDFEL);
        boolean is64 = (m == 0xFEEDFACFL || m == 0xCFFAEDFEL);
        int cpuType = (int) readU32(b, 4, little);
        String arch;
        if ((cpuType & 0xFF) == 12) arch = is64 ? "ARM64" : "ARM";
        else if ((cpuType & 0xFF) == 7) arch = is64 ? "x86-64" : "x86";
        else arch = "MachO_CPU_" + cpuType;
        return new ParsedHeader(is64 ? "Mach-O 64-bit" : "Mach-O 32-bit", arch, little ? "little" : "big");
    }

    private static String inferApkArch(List<String> nativeLibs) {
        Set<String> abis = new LinkedHashSet<>();
        for (String lib : nativeLibs) {
            String[] parts = lib.split("/");
            if (parts.length >= 2) {
                abis.add(parts[1]);
            }
        }
        return abis.isEmpty() ? "Dalvik/ART" : "ART + " + String.join("/", abis);
    }

    static double computeQuarticConcentration(List<Double> weights) {
        double sum = 0.0;
        for (double w : weights) {
            if (w > 0.0) {
                sum += w;
            }
        }
        if (sum <= 0.0) {
            return 0.0;
        }
        double sumP4 = 0.0;
        for (double w : weights) {
            if (w > 0.0) {
                double p = w / sum;
                double p2 = p * p;
                sumP4 += p2 * p2;
            }
        }
        return Math.pow(sumP4, 0.25);
    }

    static int computeAutonomyVolume(List<Double> weights, double tau) {
        double sum = 0.0;
        for (double w : weights) {
            if (w > 0.0) {
                sum += w;
            }
        }
        if (sum <= 0.0) {
            return 0;
        }
        int count = 0;
        for (double w : weights) {
            if (w > 0.0 && (w / sum) > tau) {
                count++;
            }
        }
        return count;
    }

    static double computeShannonEntropy(byte[] data) {
        if (data == null || data.length == 0) {
            return 0.0;
        }
        long[] hist = new long[256];
        for (byte b : data) {
            hist[b & 0xFF]++;
        }
        return computeEntropyFromHistogram(hist, data.length);
    }

    private static double computeEntropyFromHistogram(long[] hist, long total) {
        if (total <= 0) {
            return 0.0;
        }
        double ent = 0.0;
        double invLog2 = 1.0 / Math.log(2.0);
        for (long c : hist) {
            if (c > 0) {
                double p = (double) c / (double) total;
                ent -= p * Math.log(p) * invLog2;
            }
        }
        return ent;
    }

    private static double computeWindowEntropy(byte[] buf, int len) {
        long[] hist = new long[256];
        for (int i = 0; i < len; i++) {
            hist[buf[i] & 0xFF]++;
        }
        return computeEntropyFromHistogram(hist, len);
    }

    private static double computePeakEntropy(byte[] data) {
        if (data == null || data.length == 0) {
            return 0.0;
        }
        if (data.length <= 4096) {
            return computeShannonEntropy(data);
        }
        double peak = 0.0;
        int step = 4096;
        for (int off = 0; off < data.length; off += step) {
            int len = Math.min(step, data.length - off);
            if (len < 256) {
                break;
            }
            long[] hist = new long[256];
            for (int i = off; i < off + len; i++) {
                hist[data[i] & 0xFF]++;
            }
            double e = computeEntropyFromHistogram(hist, len);
            if (e > peak) {
                peak = e;
            }
        }
        return peak;
    }

    private static List<String> extractStrings(byte[] data, int maxCount) {
        List<String> result = new ArrayList<>();
        if (data == null || data.length == 0) {
            return result;
        }
        Set<String> seen = new LinkedHashSet<>();
        StringBuilder cur = new StringBuilder();
        for (int i = 0; i < data.length && seen.size() < maxCount; i++) {
            int b = data[i] & 0xFF;
            if ((b >= 0x20 && b <= 0x7E) || b == '\t') {
                if (cur.length() < 200) {
                    cur.append((char) b);
                }
            } else {
                if (cur.length() >= 5) {
                    String s = cur.toString().trim();
                    if (s.length() >= 5) {
                        seen.add(s);
                    }
                }
                cur.setLength(0);
            }
        }
        if (cur.length() >= 5 && seen.size() < maxCount) {
            String s = cur.toString().trim();
            if (s.length() >= 5) {
                seen.add(s);
            }
        }
        result.addAll(seen);
        return result;
    }

    private static byte[] maybeDecodeHex(String raw) {
        String stripped = raw.replaceAll("\\s+", "");
        if (stripped.length() < 8 || (stripped.length() % 2) != 0) {
            return null;
        }
        if (stripped.startsWith("0x") || stripped.startsWith("0X")) {
            stripped = stripped.substring(2);
        }
        if (stripped.length() < 8 || (stripped.length() % 2) != 0) {
            return null;
        }
        for (int i = 0; i < stripped.length(); i++) {
            if (Character.digit(stripped.charAt(i), 16) < 0) {
                return null;
            }
        }
        byte[] out = new byte[stripped.length() / 2];
        for (int i = 0; i < out.length; i++) {
            int hi = Character.digit(stripped.charAt(i * 2), 16);
            int lo = Character.digit(stripped.charAt(i * 2 + 1), 16);
            out[i] = (byte) ((hi << 4) | lo);
        }
        return out;
    }

    private static boolean looksLikeUtf8Text(byte[] data) {
        if (data == null || data.length == 0) {
            return true;
        }
        int check = Math.min(data.length, 512);
        int printable = 0;
        for (int i = 0; i < check; i++) {
            int b = data[i] & 0xFF;
            if (b == 0) return false;
            if ((b >= 0x20 && b <= 0x7E) || b == '\n' || b == '\r' || b == '\t') {
                printable++;
            }
        }
        return printable >= (check * 8) / 10;
    }

    private static void copyBounded(InputStream in, ByteArrayOutputStream out, int maxBytes) throws IOException {
        try (InputStream closeable = in) {
            copyBoundedNoClose(closeable, out, maxBytes);
        }
    }

    private static void copyBoundedNoClose(InputStream in, ByteArrayOutputStream out, int maxBytes) throws IOException {
        byte[] buf = new byte[8192];
        int remaining = maxBytes;
        while (remaining > 0) {
            int n = in.read(buf, 0, Math.min(buf.length, remaining));
            if (n <= 0) break;
            out.write(buf, 0, n);
            remaining -= n;
        }
    }

    private static int readU16(byte[] b, int off, boolean little) {
        if (off + 2 > b.length) return 0;
        int b0 = b[off] & 0xFF;
        int b1 = b[off + 1] & 0xFF;
        return little ? (b0 | (b1 << 8)) : ((b0 << 8) | b1);
    }

    private static long readU32(byte[] b, int off, boolean little) {
        if (off + 4 > b.length) return 0L;
        long b0 = b[off] & 0xFFL;
        long b1 = b[off + 1] & 0xFFL;
        long b2 = b[off + 2] & 0xFFL;
        long b3 = b[off + 3] & 0xFFL;
        return little ? (b0 | (b1 << 8) | (b2 << 16) | (b3 << 24))
                : ((b0 << 24) | (b1 << 16) | (b2 << 8) | b3);
    }

    private static long readU64(byte[] b, int off, boolean little) {
        if (off + 8 > b.length) return 0L;
        long lo = readU32(b, little ? off : off + 4, little);
        long hi = readU32(b, little ? off + 4 : off, little);
        return (hi << 32) | (lo & 0xFFFFFFFFL);
    }

    private static String hexPreview(byte[] b, int count) {
        if (b == null || b.length == 0) return "(empty)";
        int n = Math.min(b.length, count);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < n; i++) {
            if (i > 0) sb.append(' ');
            sb.append(String.format(Locale.US, "%02X", b[i] & 0xFF));
        }
        return sb.toString();
    }

    private static MessageDigest newDigest(String alg) {
        try {
            return MessageDigest.getInstance(alg);
        } catch (Exception err) {
            throw new IllegalStateException("Digest unavailable: " + alg, err);
        }
    }

    private static String hashHex(byte[] bytes, String alg) {
        return toHex(newDigest(alg).digest(bytes == null ? new byte[0] : bytes));
    }

    private static String toHex(byte[] digest) {
        StringBuilder sb = new StringBuilder(digest.length * 2);
        for (byte b : digest) {
            sb.append(String.format(Locale.US, "%02x", b & 0xFF));
        }
        return sb.toString();
    }

    private static String repeatChar(char c, int count) {
        char[] arr = new char[count];
        Arrays.fill(arr, c);
        return new String(arr);
    }

    static String formatSize(long bytes) {
        if (bytes < 1024L) return bytes + " B";
        if (bytes < 1024L * 1024L) return String.format(Locale.US, "%.1f KB", bytes / 1024.0);
        return String.format(Locale.US, "%.2f MB", bytes / (1024.0 * 1024.0));
    }

    private static String jsonEscape(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder(s.length() + 8);
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '"': sb.append("\\\""); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format(Locale.US, "\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.toString();
    }
}
