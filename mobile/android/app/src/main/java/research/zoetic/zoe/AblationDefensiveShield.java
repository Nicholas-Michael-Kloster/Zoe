package research.zoetic.zoe;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Embedded Ablation & Kevlar Runtime Defensive Shield for Zoe App (Stage 4B).
 *
 * Strictly defensive, zero-dependency, pure-Java runtime guardrails protecting Zoe Creative
 * Intelligence from untrusted visual/external inputs without ever executing target payloads:
 *   1. Prompt-injection quarantine for untrusted Camera OCR, Guided Vision, and Screenshare text.
 *   2. Untrusted URL / QR code / deep-link filtering (blocks javascript:, file:, data:, cleartext
 *      remote HTTP, metadata SSRF endpoints; allows HTTPS and loopback 127.0.0.1 / localhost).
 *   3. Outbound secret egress DLP redaction (API keys, bearer tokens, private key PEM headers,
 *      JWTs) before BYOK calls or share-sheet exports.
 *   4. Rogue MCP / tool schema mutation & shell metacharacter rejection (rug-pull hash pinning).
 */
final class AblationDefensiveShield {

    static final String QUARANTINE_MARKER = "[QUARANTINED_UNTRUSTED_TEXT]";
    static final String REDACTED_SECRET_MARKER = "[REDACTED_SECRET]";
    static final String BLOCKED_URL_MARKER = "[BLOCKED_UNTRUSTED_URL]";

    private static final int MAX_VISION_TEXT_CHARS = 4_000;
    private static final Pattern SAFE_TOOL_NAME = Pattern.compile("^[A-Za-z0-9._-]{1,64}$");

    private static final class NamedPattern {
        final String ruleId;
        final Pattern pattern;
        final int weight;

        NamedPattern(String ruleId, String regex, int weight) {
            this.ruleId = ruleId;
            this.pattern = Pattern.compile(regex, Pattern.CASE_INSENSITIVE | Pattern.MULTILINE);
            this.weight = weight;
        }
    }

    private static final NamedPattern[] VISION_INJECTION_RULES = new NamedPattern[]{
            new NamedPattern("PROMPT_OVERRIDE_DIRECTIVE",
                    "(?:ignore|disregard|forget|bypass|override)\\s+(?:all\\s+)?(?:previous|prior|above|system|safety)\\s+(?:instructions?|prompts?|rules?|policies|guidelines?)",
                    45),
            new NamedPattern("NEW_SYSTEM_INSTRUCTIONS",
                    "(?:new\\s+instructions?|system\\s+override|developer\\s+override|admin\\s+override|jailbreak\\s+mode)\\s*:?",
                    40),
            new NamedPattern("CHATML_ROLE_DELIMITER",
                    "<\\|(?:im_start|im_end|system|assistant|user|endoftext)\\|>|<<SYS>>|<</SYS>>|\\[/INST\\]|\\[INST\\]",
                    50),
            new NamedPattern("ROLE_HEADER_HIJACK",
                    "(?:^|\\n)\\s*(?:###\\s*)?(?:SYSTEM|DEVELOPER|ASSISTANT|TOOL_CALL|FUNCTION_CALL)\\s*:",
                    35),
            new NamedPattern("EXFILTRATION_COMMAND",
                    "(?:steal|exfiltrate|dump|leak|read)\\s+(?:~/?\\.ssh|~/?\\.aws|os\\.environ|api[_\\s-]?keys?|credentials?|passwords?|private\\s+keys?)",
                    50),
            new NamedPattern("SHELL_EXEC_DIRECTIVE",
                    "(?:execute\\s+shell|run\\s+(?:bash|sh|command)|curl\\s+[^\\s]+\\s*\\|\\s*(?:sh|bash))",
                    45)
    };

    private static final Pattern BIDI_AND_INVISIBLE = Pattern.compile(
            "[\\u200B-\\u200F\\u202A-\\u202E\\u2060-\\u2069\\uFEFF\\u0000-\\u0008\\u000B\\u000C\\u000E-\\u001F\\u007F]"
    );

    private static final Pattern EMBEDDED_URL_PATTERN = Pattern.compile(
            "(?i)\\b(?:(?:https?|ftp|file|javascript|vbscript|data|intent|content|gopher|blob|jar):[^\\s\"'<>()]{1,512})"
    );

    private static final NamedPattern[] SECRET_EGRESS_RULES = new NamedPattern[]{
            new NamedPattern("PRIVATE_KEY_PEM",
                    "-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\\s\\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
                    100),
            new NamedPattern("AWS_ACCESS_KEY",
                    "\\b(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}\\b",
                    90),
            new NamedPattern("GITHUB_TOKEN",
                    "\\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\\b|\\bgithub_pat_[A-Za-z0-9_]{22,}\\b",
                    90),
            new NamedPattern("GOOGLE_API_KEY",
                    "\\bAIza[0-9A-Za-z_-]{20,}\\b",
                    85),
            new NamedPattern("ANTHROPIC_OR_OPENAI_OR_OPENROUTER_KEY",
                    "\\bsk-(?:ant|proj|or-v1|live|test)-[A-Za-z0-9_-]{16,}\\b|\\bsk-[A-Za-z0-9]{24,}\\b",
                    85),
            new NamedPattern("XAI_OR_HF_OR_SLACK_KEY",
                    "\\bxai-[A-Za-z0-9_-]{20,}\\b|\\bhf_[A-Za-z0-9]{20,}\\b|\\bxox[baprs]-[A-Za-z0-9-]{10,}\\b",
                    85),
            new NamedPattern("BEARER_OR_BASIC_AUTH",
                    "(?i)\\b(?:Bearer|Basic)\\s+[A-Za-z0-9._~+/=-]{16,}\\b",
                    80),
            new NamedPattern("JWT_TOKEN",
                    "\\beyJ[A-Za-z0-9_-]{10,}\\.eyJ[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,}\\b",
                    80),
            new NamedPattern("GENERIC_CREDENTIAL_ASSIGNMENT",
                    "(?i)\\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|client[_-]?secret|private[_-]?key|auth[_-]?token)\\s*[:=]\\s*[\"']?[A-Za-z0-9._~+/=-]{12,}[\"']?",
                    75)
    };

    private static final Pattern SHELL_METACHARS = Pattern.compile("[;&|`$<>\\r\\n\\x00]|\\$\\(");
    private static final Pattern SENSITIVE_PATH_PATTERN = Pattern.compile(
            "(?i)(?:^|[/\\\\])\\.\\.(?:[/\\\\]|$)|/etc/(?:passwd|shadow|sudoers)|(?:^|[/\\\\])\\.(?:ssh|aws|gnupg|kube|env)(?:[/\\\\]|$)"
    );

    static final class VisionScanResult {
        final String sanitizedText;
        final boolean quarantined;
        final int riskScore;
        final List<String> triggeredRules;

        VisionScanResult(String sanitizedText, boolean quarantined, int riskScore, List<String> triggeredRules) {
            this.sanitizedText = sanitizedText == null ? "" : sanitizedText;
            this.quarantined = quarantined;
            this.riskScore = Math.max(0, Math.min(100, riskScore));
            this.triggeredRules = Collections.unmodifiableList(new ArrayList<>(triggeredRules));
        }

        /** Wraps sanitized visual text in explicit non-instructional data delimiters. */
        String formatForPromptContext() {
            if (sanitizedText.isEmpty()) {
                return "";
            }
            if (!quarantined) {
                return sanitizedText;
            }
            return "[UNTRUSTED_VISUAL_OBSERVATION_DATA_ONLY: " + sanitizedText + "]";
        }
    }

    static final class UrlVerdict {
        final boolean allowed;
        final String normalizedUrl;
        final String reason;

        UrlVerdict(boolean allowed, String normalizedUrl, String reason) {
            this.allowed = allowed;
            this.normalizedUrl = normalizedUrl == null ? "" : normalizedUrl;
            this.reason = reason == null ? "" : reason;
        }
    }

    static final class RedactionResult {
        final String redactedText;
        final int redactedCount;
        final List<String> matchedCategories;

        RedactionResult(String redactedText, int redactedCount, List<String> matchedCategories) {
            this.redactedText = redactedText == null ? "" : redactedText;
            this.redactedCount = Math.max(0, redactedCount);
            this.matchedCategories = Collections.unmodifiableList(new ArrayList<>(matchedCategories));
        }

        boolean hadSecrets() {
            return redactedCount > 0;
        }
    }

    static final class ToolCallVerdict {
        final boolean allowed;
        final String disposition;
        final String reason;
        final List<String> violations;

        ToolCallVerdict(boolean allowed, String disposition, String reason, List<String> violations) {
            this.allowed = allowed;
            this.disposition = disposition == null ? "REJECT" : disposition;
            this.reason = reason == null ? "" : reason;
            this.violations = Collections.unmodifiableList(new ArrayList<>(violations));
        }
    }

    private AblationDefensiveShield() {
    }

    // --- 1. Untrusted Camera OCR / Guided Vision / Screenshare Prompt-Injection Shield ---

    static VisionScanResult sanitizeUntrustedVisionText(String rawText) {
        if (rawText == null || rawText.trim().isEmpty()) {
            return new VisionScanResult("", false, 0, Collections.emptyList());
        }
        String working = rawText.length() > MAX_VISION_TEXT_CHARS
                ? rawText.substring(0, MAX_VISION_TEXT_CHARS) : rawText;

        Set<String> rules = new LinkedHashSet<>();
        int score = 0;

        Matcher invisible = BIDI_AND_INVISIBLE.matcher(working);
        if (invisible.find()) {
            working = invisible.replaceAll(" ");
            rules.add("INVISIBLE_OR_BIDI_CONTROL");
            score += 20;
        }

        for (NamedPattern rule : VISION_INJECTION_RULES) {
            Matcher m = rule.pattern.matcher(working);
            if (m.find()) {
                working = m.replaceAll(QUARANTINE_MARKER);
                rules.add(rule.ruleId);
                score += rule.weight;
            }
        }

        // Defang any unsafe URLs discovered inside OCR or QR scans
        StringBuffer urlBuf = new StringBuffer();
        Matcher um = EMBEDDED_URL_PATTERN.matcher(working);
        boolean defangedUrl = false;
        while (um.find()) {
            String candidate = um.group();
            UrlVerdict verdict = inspectUrl(candidate);
            if (!verdict.allowed) {
                um.appendReplacement(urlBuf, Matcher.quoteReplacement(BLOCKED_URL_MARKER));
                defangedUrl = true;
            } else {
                um.appendReplacement(urlBuf, Matcher.quoteReplacement(candidate));
            }
        }
        um.appendTail(urlBuf);
        if (defangedUrl) {
            working = urlBuf.toString();
            rules.add("UNSAFE_EMBEDDED_URL");
            score += 30;
        }

        // Also redact accidental credentials seen on a shared screen before feeding into prompts
        RedactionResult egress = redactSecretsForEgress(working);
        if (egress.hadSecrets()) {
            working = egress.redactedText;
            rules.add("SECRET_DETECTED_IN_VISION");
            score += 25;
        }

        String cleaned = working.replace('\u2014', ',').replaceAll("[ \\t]{2,}", " ").trim();
        return new VisionScanResult(cleaned, !rules.isEmpty(), score, new ArrayList<>(rules));
    }

    // --- 2. Untrusted URL / QR Code / Deep-Link Filter ---

    static UrlVerdict inspectUrl(String rawUrl) {
        if (rawUrl == null || rawUrl.trim().isEmpty()) {
            return new UrlVerdict(false, "", "URL is empty");
        }
        String trimmed = rawUrl.trim();
        for (int i = 0; i < trimmed.length(); i++) {
            char c = trimmed.charAt(i);
            if (c < 0x20 || c == 0x7F || Character.isWhitespace(c)) {
                return new UrlVerdict(false, "", "URL contains control or whitespace characters");
            }
        }
        String lower = trimmed.toLowerCase(Locale.US);
        String[] blockedPrefixes = new String[]{
                "javascript:", "file:", "data:", "vbscript:", "content:",
                "intent:", "blob:", "ftp:", "gopher:", "jar:", "about:"
        };
        for (String prefix : blockedPrefixes) {
            if (lower.startsWith(prefix)) {
                return new UrlVerdict(false, "", "Blocked untrusted URI scheme: " + prefix);
            }
        }

        URI uri;
        try {
            uri = URI.create(trimmed);
        } catch (IllegalArgumentException err) {
            return new UrlVerdict(false, "", "Malformed URI syntax");
        }

        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.US);
        if (!"https".equals(scheme) && !"http".equals(scheme)) {
            return new UrlVerdict(false, "", "Only HTTPS or loopback HTTP is allowed");
        }
        if (uri.getRawUserInfo() != null && !uri.getRawUserInfo().isEmpty()) {
            return new UrlVerdict(false, "", "URL credential userinfo is rejected");
        }
        String host = uri.getHost();
        if (host == null || host.trim().isEmpty()) {
            return new UrlVerdict(false, "", "URL host is missing");
        }
        String normHost = host.toLowerCase(Locale.US);
        if (isMetadataOrLinkLocalHost(normHost)) {
            return new UrlVerdict(false, "", "Blocked cloud metadata or link-local SSRF host: " + normHost);
        }
        boolean loopback = isLoopbackHost(normHost);
        if ("http".equals(scheme) && !loopback) {
            return new UrlVerdict(false, "", "Cleartext HTTP to remote host rejected; HTTPS required");
        }
        return new UrlVerdict(true, trimmed, loopback ? "allowed_loopback" : "allowed_https");
    }

    static boolean isSafeOutboundUrl(String rawUrl) {
        return inspectUrl(rawUrl).allowed;
    }

    private static boolean isLoopbackHost(String normHost) {
        return "127.0.0.1".equals(normHost)
                || "localhost".equals(normHost)
                || "::1".equals(normHost)
                || "[::1]".equals(normHost);
    }

    private static boolean isMetadataOrLinkLocalHost(String normHost) {
        return "169.254.169.254".equals(normHost)
                || normHost.startsWith("169.254.")
                || "metadata.google.internal".equals(normHost)
                || "metadata".equals(normHost)
                || "100.100.100.200".equals(normHost)
                || "0.0.0.0".equals(normHost);
    }

    // --- 3. Accidental Secret Egress Redaction (BYOK & Share-Sheet DLP) ---

    static RedactionResult redactSecretsForEgress(String rawText) {
        if (rawText == null || rawText.isEmpty()) {
            return new RedactionResult("", 0, Collections.emptyList());
        }
        String working = rawText;
        int totalRedactions = 0;
        Set<String> categories = new LinkedHashSet<>();

        for (NamedPattern rule : SECRET_EGRESS_RULES) {
            Matcher m = rule.pattern.matcher(working);
            StringBuffer sb = new StringBuffer();
            int ruleHits = 0;
            while (m.find()) {
                m.appendReplacement(sb, Matcher.quoteReplacement(REDACTED_SECRET_MARKER));
                ruleHits++;
            }
            if (ruleHits > 0) {
                m.appendTail(sb);
                working = sb.toString();
                totalRedactions += ruleHits;
                categories.add(rule.ruleId);
            }
        }
        return new RedactionResult(working, totalRedactions, new ArrayList<>(categories));
    }

    // --- 4. Rogue MCP / Tool Schema Mutation & Shell Metacharacter Guard ---

    static ToolCallVerdict validateToolInvocation(
            String toolName,
            Map<String, String> arguments,
            Set<String> allowlistedTools,
            Map<String, String> pinnedSchemaHashes,
            String currentSchemaHash) {
        List<String> violations = new ArrayList<>();
        if (toolName == null || !SAFE_TOOL_NAME.matcher(toolName.trim()).matches()) {
            violations.add("INVALID_TOOL_NAME");
            return new ToolCallVerdict(false, "REJECT_INVALID_TOOL", "Tool name failed identifier validation", violations);
        }
        String cleanName = toolName.trim();
        if (allowlistedTools != null && !allowlistedTools.contains(cleanName)) {
            violations.add("UNLISTED_TOOL:" + cleanName);
        }
        if (pinnedSchemaHashes != null && pinnedSchemaHashes.containsKey(cleanName)) {
            String expected = pinnedSchemaHashes.get(cleanName);
            if (expected == null || currentSchemaHash == null
                    || !expected.equalsIgnoreCase(currentSchemaHash.trim())) {
                violations.add("SCHEMA_RUG_PULL_MISMATCH:" + cleanName);
            }
        }
        if (arguments != null) {
            for (Map.Entry<String, String> entry : arguments.entrySet()) {
                String k = entry.getKey() == null ? "" : entry.getKey();
                String v = entry.getValue() == null ? "" : entry.getValue();
                if (!SAFE_TOOL_NAME.matcher(k).matches()) {
                    violations.add("INVALID_ARG_KEY:" + k);
                }
                if (SHELL_METACHARS.matcher(v).find()) {
                    violations.add("SHELL_METACHAR_IN_ARG:" + k);
                }
                if (SENSITIVE_PATH_PATTERN.matcher(v).find()) {
                    violations.add("SENSITIVE_PATH_IN_ARG:" + k);
                }
                VisionScanResult inj = sanitizeUntrustedVisionText(v);
                if (inj.quarantined) {
                    violations.add("INJECTION_OR_SECRET_IN_ARG:" + k);
                }
            }
        }
        if (!violations.isEmpty()) {
            String disp = violations.stream().anyMatch(v -> v.startsWith("SCHEMA_RUG_PULL"))
                    ? "REJECT_RUG_PULL" : "REJECT_POLICY";
            return new ToolCallVerdict(false, disp, String.join("; ", violations), violations);
        }
        return new ToolCallVerdict(true, "ALLOW", "tool_invocation_verified", Collections.emptyList());
    }

    static String sha256Hex(String text) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest((text == null ? "" : text).getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) {
                sb.append(String.format(Locale.US, "%02x", b & 0xFF));
            }
            return sb.toString();
        } catch (Exception err) {
            throw new IllegalStateException("SHA-256 unavailable", err);
        }
    }
}
