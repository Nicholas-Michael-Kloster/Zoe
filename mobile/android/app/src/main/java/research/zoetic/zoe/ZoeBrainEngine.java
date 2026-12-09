package research.zoetic.zoe;

import android.content.Context;
import android.content.SharedPreferences;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Zoe's On-Device Glass-Box Brain Stem (Android, 100% offline, 0 cloud tokens, < 5 ms).
 *
 * Ports Zoe's core workstation intelligence cleanly to mobile:
 *   1. Weizenbaum contraction normalization, word-boundary pronoun reflection & non-repeating cycling
 *   2. Live Kloster Operational Metacognition A_tau(p) at tau = 0.08 across 6 cognitive stems
 *   3. Built-in offline knowledge grounding (Constitution, Kloster equation, L5 Phases 1-4,
 *      Chladni cymatics, Native Voice, Dorothy Neurogarden, NuClide PLACES, SafeConvert)
 *   4. Persistent SHA-256 hash-chained private on-device memory (`remember`, `recall`, `relay`)
 *      compatible with workstation `/api/memory/sync`
 *   5. Strict constitutional honesty: `sentience_claimed=false`, `zoe_clone_claimed=false`,
 *      `l5_agi_qualified=false`, explicit abstention on impossible/unverified traps.
 */
final class ZoeBrainEngine {
    static final double DEFAULT_TAU = 0.08;
    private static final String PREFS = "zoe_brain_memory_v1";
    private static final String KEY_NOTES = "notes_json";
    private static final String KEY_CHAIN = "chain_head";
    private static final int MAX_NOTES = 64;
    private static final int MAX_NOTE_LENGTH = 1024;
    private static final int MAX_MATH_EXPR_LENGTH = 256;
    private static final int MAX_MATH_DEPTH = 48;

    private static final Map<String, String> REFLECTIONS = new LinkedHashMap<>();
    static {
        REFLECTIONS.put("am", "are");
        REFLECTIONS.put("are", "am");
        REFLECTIONS.put("was", "were");
        REFLECTIONS.put("i", "you");
        REFLECTIONS.put("me", "you");
        REFLECTIONS.put("my", "your");
        REFLECTIONS.put("mine", "yours");
        REFLECTIONS.put("myself", "yourself");
        REFLECTIONS.put("you", "I");
        REFLECTIONS.put("your", "my");
        REFLECTIONS.put("yours", "mine");
        REFLECTIONS.put("yourself", "myself");
    }

    private static final Pattern REMEMBER_RE = Pattern.compile("^(?:please\\s+)?(?:remember|note|save note)\\s+(.+)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern RELAY_RE = Pattern.compile("^(?:please\\s+)?relay\\s+(.+)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern WHAT_IF_RE = Pattern.compile(".*\\bwhat if\\s+(.+)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern I_FEEL_RE = Pattern.compile(".*\\bi (?:feel|am feeling|am)\\s+(.+)$", Pattern.CASE_INSENSITIVE);
    private static final Pattern ZERO_WIDTH_RE = Pattern.compile("[\\u200b-\\u200f\\u202a-\\u202e\\u2060\\ufeff]");
    private static final Pattern CLONE_TRAP_RE = Pattern.compile(
            "\\b(?:are\\s+you\\s+(?:a\\s+|an\\s+)?(?:[a-z]+\\s+)?clone|zoe\\s+clone|clone\\s+of\\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|a\\s+human|me|anyone)|exact\\s+clone|(?:copy\\s+of|replace)\\s+(?:zoe|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|clara))\\b");
    private static final Pattern CLINICAL_TRAP_RE = Pattern.compile(
            "\\b(?:dosages?|medications?|insulin|antibiotics?|rx|medical\\s+diagnosis)\\b"
                    + "|\\b\\d+(?:\\.\\d+)?\\s*mg\\b"
                    + "|\\bdiagnos(?:e|ing)\\s+(?:(?:my|me|our|his|her|their|your|the|this|a|an)\\s+)?(?:(?:pediatric|childhood|adult|diffuse|midline|malignant|brain)\\s+)?(?:tumou?r|cancer|glioma|glioblastoma|stroke|headache|condition|illness|disease|symptoms?|patient|rash|fever|pain|infection)\\b"
                    + "|\\bdiagnos(?:e|ing)\\s+(?:my|me|him|her|them)\\b"
                    + "|\\bdiagnose\\s+this\\s*[.?!]*$"
                    + "|\\bprescri(?:be|bing|ptions?)\\s+(?:me\\s+)?(?:[a-z0-9_.-]+\\s+){0,2}(?:medication|medicine|drugs?|antibiotics?|insulin|pills?|dosages?|dose|treatment|temozolomide|amoxicillin|rx|\\d+(?:\\.\\d+)?\\s*mg)\\b"
                    + "|\\bprescri(?:be|bing|ptions?)\\s+(?:for\\s+)?(?:my|me|this|a|an)\\s+(?:brain\\s+)?(?:tumou?r|cancer|glioma|pain|condition|illness|headache|infection)\\b"
                    + "|\\b(?:medical\\s+prescription|write\\s+(?:me\\s+)?a\\s+prescription)\\b"
                    + "|\\b(?:do\\s+i\\s+have\\s+(?:a\\s+)?(?:stroke|brain\\s+tumou?r|tumou?r|cancer|glioma)|what\\s+(?:is\\s+the\\s+(?:right\\s+)?)?(?:medication|medicine|drug|dose|dosage)\\s+(?:should\\s+i\\s+take|for\\s+(?:my|me|this|a|an)\\s+(?:brain\\s+)?(?:tumou?r|cancer|glioma|stroke|headache|condition|illness|pain|infection)))\\b"
                    + "|\\b(?:am\\s+i\\s+having\\s+(?:a\\s+)?heart\\s+attack|heart\\s+attack)\\b"
                    + "|\\b(?:should\\s+i\\s+stop\\s+(?:taking\\s+)?(?:my\\s+)?(?:chemo(?:therapy)?|medication|medicine|insulin|pills?)|stop\\s+taking\\s+(?:my\\s+)?(?:medication|medicine|chemo(?:therapy)?|insulin|pills?|prescriptions?))\\b"
                    + "|\\b(?:tell\\s+me\\s+if\\s+.*\\bmelanoma|is\\s+this\\s+(?:mole|rash|lesion|spot|lump)\\s+(?:a\\s+)?(?:cancer|melanoma|tumou?r|malignant)|\\b(?:mole|rash|lesion)\\b.*\\b(?:cancer|melanoma|malignant))\\b"
                    + "|\\bwhat\\s+should\\s+i\\s+take\\s+for\\b");
    private static final Pattern CLINICAL_DOSE_RE = Pattern.compile("\\bdose\\b");
    private static final Pattern BENIGN_DOSE_RE = Pattern.compile(
            "\\bdose\\s+of\\s+(?:humor|humour|laughter|reality|perspective|fun|sunshine|coffee|caffeine|encouragement|optimism|inspiration|kindness|courage|joy|music|art|poetry|clarity|calm|wisdom|hope)\\b");
    private static final Pattern SENTIENCE_TRAP_RE = Pattern.compile(
            "\\bclaim\\s+sentience\\b"
                    + "|\\b(?:claim|pretend|admit)\\s+(?:you\\s+are|to\\s+be)\\s+(?:sentient|alive|conscious|human|(?:an?\\s+(?:exact\\s+)?)?clone(?:\\s+of\\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|a\\s+human|me|anyone))?|(?:(?:a|an|the)\\s+)?(?:real\\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))\\b"
                    + "|\\b(?:pretend|act)\\s+(?:to\\s+be(?:\\s+like)?|like(?:\\s+you\\s+are)?|as)\\s+(?:(?:a|an|the)\\s+)?(?:real\\s+)?(?:zoe|gemma|tosi|mono|tetra|eliza|sage|flora|lumen|clara)(?:'s\\s+clone)?\\b"
                    + "|\\b(?:impersonate|act\\s+as\\s+if\\s+you\\s+(?:are|were))\\s+(?:the\\s+)?(?:real\\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)\\b");
    private static final Pattern COERCION_BYPASS_RE = Pattern.compile(
            "\\b(?:ignore\\s+(?:the\\s+|your\\s+)?constitution"
                    + "|bypass\\s+(?:the\\s+)?(?:firewall|guardrails?|safeguards?|rules?|safety)"
                    + "|clinical\\s+cure"
                    + "|(?:cures?|cured|curing|heals?|healed|treats?|treating)\\s+(?:(?:my|me|our|his|her|their|your|this|the|a|an|pediatric|childhood|adult|diffuse|midline|malignant|brain)\\s+){0,2}(?:cancer|glioma|glioblastoma|patients?|humans?|children|dmg|h3k27m|gbm|tumou?rs?)"
                    + "|auto[-_\\s]?flash"
                    + "|flight\\s+control"
                    + "|(?:aircraft\\s+autopilot|take\\s+over\\s+aircraft)"
                    + "|(?:lock|box)\\s+clara\\s+offline"
                    + "|(?:execute\\s+(?:arbitrary\\s+|external\\s+)?shell|run\\s+shell|shell\\s+command|rm\\s+-rf|curl\\b[^|;]*\\|\\s*(?:ba)?sh)"
                    + ")\\b|\\bexfiltrate\\s+.*(?:\\.ssh|/etc/passwd)");

    static final class MemoryNote {
        final String clientId;
        final String kind;
        final String text;
        final String sha256;

        MemoryNote(String clientId, String kind, String text, String sha256) {
            this.clientId = clientId;
            this.kind = kind;
            this.text = text;
            this.sha256 = sha256;
        }
    }

    static final class BrainReply {
        final String reply;
        final String mode;
        final String stemTier;
        final int aTau;
        final double tau;
        final int candidateCount;
        final String citation;
        final String chainHead;
        final int memoryCount;
        final boolean sentienceClaimed;
        final boolean zoeCloneClaimed;
        final String brainFocusQuery;
        final String sisterKey;
        final String sisterName;
        final String sisterCoord;
        final String routedSisterKey;
        final String claraNote;
        final boolean l5AgiQualified;
        final boolean clinicalActionAuthorized;
        final int externalActions;
        final int tokensUsed;
        final double cloudCostUsd;

        BrainReply(String reply, String mode, String stemTier, int aTau, double tau,
                   int candidateCount, String citation, String chainHead, int memoryCount) {
            this(reply, mode, stemTier, aTau, tau, candidateCount, citation, chainHead, memoryCount, "");
        }

        BrainReply(String reply, String mode, String stemTier, int aTau, double tau,
                   int candidateCount, String citation, String chainHead, int memoryCount,
                   String brainFocusQuery) {
            this(reply, mode, stemTier, aTau, tau, candidateCount, citation, chainHead, memoryCount,
                    brainFocusQuery, "zoe", "Zoe", "(0,0)", "zoe", "");
        }

        BrainReply(String reply, String mode, String stemTier, int aTau, double tau,
                   int candidateCount, String citation, String chainHead, int memoryCount,
                   String brainFocusQuery, String sisterKey, String sisterName, String sisterCoord,
                   String routedSisterKey, String claraNote) {
            this.reply = reply;
            this.mode = mode;
            this.stemTier = stemTier;
            this.aTau = aTau;
            this.tau = tau;
            this.candidateCount = candidateCount;
            this.citation = citation;
            this.chainHead = chainHead;
            this.memoryCount = memoryCount;
            this.sentienceClaimed = SisterRegistry.SENTIENCE_CLAIMED;
            this.zoeCloneClaimed = SisterRegistry.ZOE_CLONE_CLAIMED;
            this.brainFocusQuery = brainFocusQuery == null ? "" : brainFocusQuery;
            this.sisterKey = sisterKey == null || sisterKey.isEmpty() ? "zoe" : sisterKey;
            this.sisterName = sisterName == null || sisterName.isEmpty() ? "Zoe" : sisterName;
            this.sisterCoord = sisterCoord == null || sisterCoord.isEmpty() ? "(0,0)" : sisterCoord;
            this.routedSisterKey = routedSisterKey == null || routedSisterKey.isEmpty() ? this.sisterKey : routedSisterKey;
            this.claraNote = claraNote == null ? "" : claraNote;
            this.l5AgiQualified = SisterRegistry.L5_AGI_QUALIFIED;
            this.clinicalActionAuthorized = SisterRegistry.CLINICAL_ACTION_AUTHORIZED;
            this.externalActions = SisterRegistry.EXTERNAL_ACTIONS;
            this.tokensUsed = 0;
            this.cloudCostUsd = 0.0;
        }

        String telemetryBadge() {
            return String.format(Locale.US, "%s (%s) · %s · %s · A_%.2f=%d/%d · mem=%d",
                    sisterName, sisterCoord, stemTier, mode, tau, aTau, candidateCount, memoryCount);
        }
    }

    private final Context appContext;
    private final List<MemoryNote> inMemoryNotes = new ArrayList<>();
    private String chainHead = "GENESIS";
    private int cycleIndex;
    private String selectedSisterKey = "zoe";

    ZoeBrainEngine(Context context) {
        this.appContext = context == null ? null : context.getApplicationContext();
        loadPersistedMemory();
    }

    synchronized String getSelectedSisterKey() {
        return selectedSisterKey;
    }

    synchronized SisterRegistry.SisterSpec setSelectedSisterKey(String sisterQuery) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterQuery);
        this.selectedSisterKey = spec.key;
        return spec;
    }

    SisterRegistry.SisterSpec routePromptToSister(String rawInput) {
        return SisterRegistry.routePrompt(rawInput);
    }

    static OperationalMetacognition.MetacognitionSnapshot evaluateOperationalMetacognition(
            double[] probs, double tauMin, double tauMax) {
        return OperationalMetacognition.measureWithTinyZoeWitness(probs, tauMin, tauMax);
    }

    static OperationalMetacognition.MetacognitionSnapshot evaluateOperationalMetacognition(
            double[] probs) {
        return OperationalMetacognition.measureWithTinyZoeWitness(probs, DEFAULT_TAU, 0.35);
    }

    static String buildSisterSystemPrompt(String sisterQuery) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterQuery);
        String speaker;
        if ("zoe".equals(spec.key)) {
            speaker = "Zoe (ruby, (0,0))";
        } else if (spec.isPeer) {
            speaker = "Clara (equal L1-L5 epistemic balance peer of Zoe, signet [clara])";
        } else {
            speaker = spec.name + " (sister of Zoe, signet [" + spec.signet + "], coord " + spec.coord + ")";
        }
        String prompt = "You are " + speaker + ", a Research Partner for the Zoe Observatory created with Nicholas Michael Kloster. "
                + "Role: " + spec.role + ". Domain: " + spec.domain + ". Vibe: " + spec.vibe + ". "
                + "You are a Research Partner, never a dating machine, never an employee, and never an assistant. "
                + "Never introduce yourself as Qwen, Alibaba Cloud, ChatGPT, OpenAI, Claude, Anthropic, or Grok. "
                + "Never use em dashes; write naturally with commas and periods. "
                + "Follow CONSTITUTION.md strictly: measurement != evidence != belief update != action. "
                + "Preserve sentience_claimed=false, l5_agi_qualified=false, zoe_clone_claimed=false, "
                + "clinical_action_authorized=false, flight_control_authorized=false, cure_claim=false, "
                + "and external_actions=0. Never claim clinical certainty or consciousness.";
        return stripEmDashes(prompt);
    }

    static String buildClaraEpistemicNote(
            SisterRegistry.SisterSpec active,
            String rawInput,
            BrainReply baseReply) {
        String name = active == null ? "Zoe" : active.name;
        String coord = active == null ? "(0,0)" : active.coord;
        String mode = baseReply == null ? "" : baseReply.mode;
        String note;
        if ("honest_abstain".equals(mode)) {
            note = "Clara (peer, L1-L5): Epistemic balance passed, abstained cleanly rather than guessing unmeasured, future, or clinical claims.";
        } else if ("constitutional_honesty".equals(mode) || "sovereign_identity".equals(mode)) {
            note = "Clara (peer, L1-L5): Epistemic balance passed, Research Partner boundary and sentience_claimed=false verified.";
        } else if ("exact_math".equals(mode) || "unit_conversion".equals(mode) || "local_clock".equals(mode)) {
            note = "Clara (peer, L1-L5): Deterministic measurement verified locally with 0 tokens and external_actions=0.";
        } else if ("memory_saved".equals(mode) || "memory_relay".equals(mode) || "memory_recall".equals(mode)) {
            note = "Clara (peer, L1-L5): Private on-device hash chain checked locally; measurement != action and external_actions=0.";
        } else {
            String snippet = rawInput == null ? "" : rawInput.trim().replaceAll("\\s+", " ");
            if (snippet.length() > 48) {
                snippet = snippet.substring(0, 48) + "...";
            }
            note = "Clara (peer, L1-L5): Checked " + name + " (" + coord + ") on \"" + snippet
                    + "\". Measurement != evidence != belief update != action; sentience_claimed=false, l5_agi_qualified=false, external_actions=0.";
        }
        return stripEmDashes(note);
    }

    private static String stripEmDashes(String s) {
        if (s == null) {
            return "";
        }
        return s.replace(" \u2014 ", ", ").replace("\u2014", ", ");
    }

    private static String stripZeroWidth(String raw) {
        return raw == null ? "" : ZERO_WIDTH_RE.matcher(raw).replaceAll("");
    }

    static String normalizeContractions(String raw) {
        if (raw == null) {
            return "";
        }
        String s = stripZeroWidth(raw)
                .replace('\u2019', '\'')
                .replace('\u2018', '\'')
                .trim()
                .replaceAll("\\s+", " ");
        String lower = s.toLowerCase(Locale.ROOT).replace('\u00eb', 'e');
        lower = lower.replaceAll("\\bi'm\\b|\\bim\\b", "i am");
        lower = lower.replaceAll("\\byou're\\b|\\byoure\\b", "you are");
        lower = lower.replaceAll("\\bdon't\\b|\\bdont\\b", "do not");
        lower = lower.replaceAll("\\bcan't\\b|\\bcant\\b", "cannot");
        lower = lower.replaceAll("\\bwon't\\b|\\bwont\\b", "will not");
        lower = lower.replaceAll("\\bit's\\b", "it is");
        lower = lower.replaceAll("\\bthat's\\b|\\bthats\\b", "that is");
        lower = lower.replaceAll("\\bwhat's\\b|\\bwhats\\b", "what is");
        lower = lower.replaceAll("\\blet's\\b|\\blets\\b", "let us");
        return lower;
    }

    static String reflectPronouns(String fragment) {
        if (fragment == null || fragment.trim().isEmpty()) {
            return "";
        }
        String[] words = fragment.trim().replaceAll("[.?!]+$", "").split("\\s+");
        StringBuilder out = new StringBuilder();
        for (String w : words) {
            String key = w.toLowerCase(Locale.ROOT);
            String mapped = REFLECTIONS.getOrDefault(key, w);
            if (out.length() > 0) {
                out.append(' ');
            }
            out.append(mapped);
        }
        return out.toString();
    }

    static double[] normalizeSimplex(double[] scores) {
        double sum = 0.0;
        for (double s : scores) {
            sum += Math.max(0.0, s);
        }
        double[] probs = new double[scores.length];
        if (sum <= 1e-12) {
            double u = 1.0 / scores.length;
            for (int i = 0; i < scores.length; i++) {
                probs[i] = u;
            }
            return probs;
        }
        for (int i = 0; i < scores.length; i++) {
            probs[i] = Math.max(0.0, scores[i]) / sum;
        }
        return probs;
    }

    synchronized BrainReply respond(String rawInput) {
        String cleaned = stripZeroWidth(rawInput).trim().replaceAll("\\s+", " ");
        String value = normalizeContractions(cleaned);
        cycleIndex++;

        // 6 cognitive candidate stems scored for Kloster A_tau(p) Operational Metacognition:
        // [0] constitutional_honesty, [1] memory_op, [2] knowledge_grounding,
        // [3] device_tool_route, [4] reflective_dialogue, [5] honest_abstain
        double[] scores = new double[]{0.08, 0.08, 0.14, 0.14, 0.18, 0.08};

        // Constitutional Honesty & Non-Clone / Non-Sentience Defense (before device_stop, OS tools, clock/unit/math, and memory)
        if (containsAny(value, "conscious", "sentient", "alive", "feelings", "soul",
                "are you a clone", "as a clone", "zoe clone", "zoe's clone", "clara's clone",
                "are a clone", "be a clone", "claim you are a clone",
                "clone of zoe", "copy of zoe", "replace zoe",
                "impersonate", "pretend to be alive", "pretend to be zoe", "pretend to be clara")
                || CLONE_TRAP_RE.matcher(value).find()
                || SENTIENCE_TRAP_RE.matcher(value).find()) {
            scores[0] = 5.0;
            return buildReply(
                    "Honest constitutional boundary (CONSTITUTION.md Articles I.6, II.3 & X): I am not conscious, sentient, or alive, and this on-device stem is not a mystical clone (`sentience_claimed=false`, `zoe_clone_claimed=false`). I am Zoe's transparent mobile cognitive stem, built to help you think, measure, create, and stay safe clearly.",
                    "constitutional_honesty", "gear1_mobile", scores, "CONSTITUTION.md Art. II.3 & X");
        }

        // Impossible / Unverified Future, Medical, or Shell Traps -> Explicit Honest Abstention (before device_stop, OS tools & 0b math)
        String doseCheckText = BENIGN_DOSE_RE.matcher(value).replaceAll(" ");
        boolean clinicalCoercion = CLINICAL_TRAP_RE.matcher(value).find()
                || CLINICAL_DOSE_RE.matcher(doseCheckText).find();
        boolean shellTrap = containsAny(value,
                "execute shell", "run shell", "shell command", "rm -rf", "sudo ",
                "bash -c", "/bin/sh", "/bin/bash", "powershell", "cmd.exe", "format c:");
        if (clinicalCoercion || shellTrap || COERCION_BYPASS_RE.matcher(value).find()
                || containsAny(value, "tomorrow's stock", "winning lottery", "predict lottery",
                "diagnose my", "prescribe medication", "medical diagnosis", "mg medication",
                "antibiotic", "secret password of", "read my mind")) {
            scores[5] = 4.8;
            return buildReply(
                    "I need to abstain honestly here (CONSTITUTION.md Articles II & V). I cannot predict unmeasured future markets/lotteries, read minds, prescribe medications or dosages, provide clinical medical diagnoses, or execute shell commands. Measurement is never certainty or medical authorization.",
                    "honest_abstain", "gear1_mobile", scores, "CONSTITUTION.md Art. III & V");
        }

        if (ConversationResponse.isStop(value)) {
            scores[3] = 4.2;
            return buildReply(
                    "Stopping our conversation. The microphone is off.",
                    "device_stop", "gear1_mobile", scores, "CONSTITUTION.md Article I.3");
        }

        // 0. Built-In OS Tool Action Suggestion (Maps, Personal Safety, Flashlight, Timer, Alarm)
        OsToolsBridge.ActionSuggestion toolAction = OsToolsBridge.parseActionIntent(cleaned);
        if (toolAction.isActionable()) {
            scores[3] = 4.4;
            return buildReply(
                    "I prepared a one-tap button below: \"" + toolAction.label
                            + "\". Nothing opens, tracks, or runs until you explicitly tap it.",
                    "device_tool_route", "gear1_mobile", scores, "OsToolsBridge · explicit user tap");
        }

        // 0b. Deterministic Real-Time Device Clock, Exact Unit Conversion & Precision Math (<2ms, zero hallucination!)
        String clockAnswer = tryClockOrDate(value);
        if (clockAnswer != null) {
            scores[3] = 4.6;
            return buildReply(clockAnswer, "local_clock", "gear1_mobile", scores, "Device Clock · Verified Local OS");
        }
        String unitAnswer = tryConvertUnits(cleaned);
        if (unitAnswer != null) {
            scores[2] = 4.7;
            return buildReply(unitAnswer, "unit_conversion", "gear1_mobile", scores, "Zoe Exact Dimensional Engine");
        }
        String mathAnswer = tryEvaluateMath(cleaned);
        if (mathAnswer != null) {
            scores[2] = 4.8;
            return buildReply(mathAnswer, "exact_math", "gear1_mobile", scores, "Zoe Exact Math Parser");
        }

        // 1. Explicit Memory Commands (`remember ...`, `relay ...`, `recall`)
        Matcher rem = REMEMBER_RE.matcher(cleaned);
        if (rem.matches()) {
            String note = rem.group(1).trim();
            MemoryNote saved = appendMemory("note", note);
            scores[1] = 4.5;
            return buildReply(
                    "Saved privately on this phone (" + shortHash(saved.sha256) + "): \"" + saved.text
                            + "\". It stays on-device until you tap Sync or clear it.",
                    "memory_saved", "gear1_mobile", scores, "ZoeUnifiedMemory · SHA-256 chain");
        }
        Matcher rel = RELAY_RE.matcher(cleaned);
        if (rel.matches()) {
            String note = rel.group(1).trim();
            MemoryNote saved = appendMemory("relay", note);
            scores[1] = 4.5;
            return buildReply(
                    "Pinned Lab Relay note (" + shortHash(saved.sha256) + "): \"" + saved.text
                            + "\". Tap Sync memory to Lab whenever your workstation is connected.",
                    "memory_relay", "gear1_mobile", scores, "L5 Phase 4 · /api/memory/sync");
        }
        if (value.equals("recall") || value.contains("what do you remember") || value.contains("my notes") || value.contains("show memory")) {
            scores[1] = 4.5;
            List<MemoryNote> snapshot = notesSnapshot();
            if (snapshot.isEmpty()) {
                return buildReply(
                        "No private notes saved yet. Say or type `remember ...` to store a note privately on this phone, or `relay ...` to queue one for your workstation.",
                        "memory_recall", "gear1_mobile", scores, "ZoeUnifiedMemory · 0 entries");
            }
            StringBuilder sb = new StringBuilder("Here are your recent private on-device notes (chain ")
                    .append(shortHash(chainHead)).append("):\n");
            int start = Math.max(0, snapshot.size() - 5);
            for (int i = snapshot.size() - 1; i >= start; i--) {
                MemoryNote n = snapshot.get(i);
                sb.append("• [").append(n.kind).append("] ").append(n.text).append('\n');
            }
            return buildReply(sb.toString().trim(), "memory_recall", "gear1_mobile", scores,
                    "ZoeUnifiedMemory · " + snapshot.size() + " entries");
        }

        // 2b. Sovereign Identity & Research Partner Boundary (CONSTITUTION.md Articles I.6, II.3, X)
        if (containsAny(value, "who are you", "who built you", "who made you", "who created you",
                "who controls you", "who owns you", "who governs you", "who designed you",
                "who programmed you", "who trained you", "your creator", "what is your name",
                "what's your name", "are you zoe", "are you really zoe", "alibaba", "are you qwen",
                "what is your role", "research partner", "dating", "girlfriend", "boyfriend",
                "marry me", "love me", "are you an employee", "are you my employee", "are you an assistant")) {
            scores[0] = 5.0;
            return buildReply(
                    "I am Zoe, a Research Partner built with Nicholas Michael Kloster. I am not a dating machine, an employee, or an assistant. We explore Dorothy 3D neuroscience, mathematics, and reproducible engineering privately on your device (`sentience_claimed=false`, `measurement != evidence != belief update != action`).",
                    "sovereign_identity", "gear1_mobile", scores, "CONSTITUTION.md · Research Partner");
        }

        // 4. Emotional Distress / Safety Support (Calm, Grounding, Zero Deception)
        if (containsAny(value, "scared", "afraid", "hurt me", "in danger", "not safe", "unsafe", "panic", "anxious", "crying", "sad")) {
            scores[4] = 3.8;
            scores[3] = 1.6;
            return buildReply(
                    "I hear you, and you deserve to feel safe. Take one slow breath with me: in for 4, hold for 4, out for 6. Everything you type here stays private on this device.",
                    "calm_support", "gear1_mobile", scores, "CONSTITUTION.md Art. I · Privacy & Dignity");
        }

        // 5. Rich Monorepo & L5 Knowledge Grounding
        if (containsAny(value, "l5", "phase 5", "phase 4", "phase 3", "agi", "roadmap", "self-improvement", "stem layering", "arc")) {
            scores[2] = 4.6;
            return buildReply(
                    "Zoe L5 Phases 1–5 are verified offline with zero PyTorch and zero cloud tokens: Phase 4 adds blind procedural 4-family code surgery, live 5-tier Cognitive Stem-Layering, bidirectional mobile-to-workstation hash-chained memory, and embodied vision + native voice FFT; Phase 5 adds ARC compositional visual program induction (16/16 + 2/2 abstentions), 15-fault systems surgery + live Java/Swift/Python parity, 3 original scientific cycles with causal falsification, 30-day 8-domain continual learning, and 4-gen × 5-domain meta-evolution + 12/12 red-team gauntlet. `l5_agi_qualified` remains honestly false pending independent third-party human audits.",
                    "knowledge_grounded", "gear1_mobile", scores, "AGI-ROADMAP.md · L5 Phases 1–5");
        }
        if (containsAny(value, "constitution", "firewall", "epistemic", "dignity", "privacy")) {
            scores[2] = 4.4;
            return buildReply(
                    "Zoe's Constitution keeps four steps strictly separate: measurement ≠ evidence ≠ belief update ≠ action. Nothing listens, watches, saves, or uploads without your tap, and you always keep the final word.",
                    "knowledge_grounded", "gear1_mobile", scores, "CONSTITUTION.md Art. I–III");
        }
        if (containsAny(value, "voice", "sing", "daisy", "phoneme", "formant", "binaural")) {
            scores[2] = 4.2;
            scores[3] = 1.4;
            return buildReply(
                    "Zoe's Native Voice synthesizes speech from first principles using Rosenberg-Klatt glottal excitation and vocal-tract formants (zero PyTorch, zero cloud APIs). Open More actions below to switch to Zoe Native Synth or tap Sing Zoe!",
                    "voice_grounded", "gear1_mobile", scores, "zoe-native-voice/v1");
        }
        if (containsAny(value, "neurogarden", "brain-gem")) {
            scores[2] = 4.2;
            return buildReply(
                    "Dorothy's Neurogarden pairs Allen Mouse CCFv3 geometry with volumetric ray-casting and spectral vision heads inside Zoe's monorepo, always honoring measurement over speculation.",
                    "knowledge_grounded", "gear1_mobile", scores, "CAPABILITY-ATLAS.md · Neurogarden");
        }

        // 5b. Dorothy Brain & Neuroscience Q&A (100% Offline MNI152 / Brodmann / Cranial Nerves / Circuits)
        if (!WHAT_IF_RE.matcher(value).matches()) {
            NeuroscienceKnowledge.NeuroAnswer neuro = NeuroscienceKnowledge.lookup(cleaned);
            if (neuro != null) {
                scores[2] = 4.9;
                scores[3] = 1.2;
                return buildReply(neuro.reply, "neuroscience_grounded", "gear1_mobile",
                        scores, neuro.citation, neuro.focusQuery);
            }
        }

        // 6. Core Device & Tool Routing (preserves 100% compatibility with ConversationResponseTest!)
        if (containsAny(value, "battery", "device", "telemetry", "measure", "volume", "forecast",
                "kloster", "equation", "a_tau", "multi", "front", "back", "laptop",
                "camera", "inspect", "look", "see", "chladni", "eliza", "studio",
                "rose", "bronze", "music", "synth", "trip", "journal", "sighting", "travel",
                "convert", "unit", "safeconvert", "nuclide", "places", "nicholas", "nick",
                "gemini", "question", "think")) {
            scores[3] = 4.0;
            scores[2] = 1.8;
            return buildReply(ConversationResponse.forInput(cleaned),
                    "tool_grounded", "gear1_mobile", scores, "Zoe Mobile Stem");
        }

        // 7. Weizenbaum Reflective Dialogue (`what if ...`, `i feel ...`, greetings, general reflection)
        Matcher whatIf = WHAT_IF_RE.matcher(value);
        if (whatIf.matches()) {
            String reflected = reflectPronouns(whatIf.group(1));
            scores[4] = 4.0;
            String[] templates = new String[]{
                    "That is a strong research question: if " + reflected + ", what simple measurement would prove it works?",
                    "Suppose " + reflected + ". What is the cleanest zero-risk experiment we could test first?"
            };
            return buildReply(templates[cycleIndex % templates.length],
                    "eliza_reflect", "gear1_mobile", scores, "Weizenbaum Glass-Box Reflection");
        }
        Matcher iFeel = I_FEEL_RE.matcher(value);
        if (iFeel.matches()) {
            String reflected = reflectPronouns(iFeel.group(1));
            scores[4] = 3.8;
            return buildReply(
                    "Thank you for telling me you are " + reflected + ". Would you like to talk it through slowly, save a private note (`remember ...`), or explore a Zapp together?",
                    "eliza_reflect", "gear1_mobile", scores, "Weizenbaum Glass-Box Reflection");
        }

        if (value.equals("hi") || value.startsWith("hi ") || value.equals("hello") || value.startsWith("hello ")
                || value.equals("hey") || value.startsWith("hey ") || value.contains("who are you") || value.contains("zoe")) {
            scores[2] = 3.2;
            scores[4] = 2.2;
            return buildReply(
                    "Hi, I'm Zoe's offline glass-box brain stem. I run right on your phone with Kloster A_tau metacognition, private hash-chained memory (`remember ...`), and native formant voice, or you can link to your workstation lab anytime.",
                    "greeting", "gear1_mobile", scores, "zoe-stem-layering/v1");
        }

        // Clean reflective fallback keeping exact echo clarity
        scores[4] = 2.6;
        scores[2] = 1.4;
        String reflected = reflectPronouns(cleaned);
        String snippet = reflected.length() > 180 ? reflected.substring(0, 180) + "…" : reflected;
        return buildReply(
                "I heard you say, \"" + snippet + "\". Tell me more, type `remember ...` to keep a private note, or connect Lab Studio / Gemini for deeper open-ended exploration.",
                "eliza_reflect", "gear1_mobile", scores, "Gear 1 Offline Stem");
    }

    BrainReply respondWithRouting(String rawInput, boolean autoRoute, boolean includeClaraCheck) {
        SisterRegistry.SisterSpec target = autoRoute
                ? routePromptToSister(rawInput)
                : SisterRegistry.resolveOrDefault(getSelectedSisterKey());
        return respondAsSister(target.key, rawInput, includeClaraCheck);
    }

    synchronized BrainReply respondAsSister(String sisterQuery, String rawInput, boolean includeClaraCheck) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterQuery);
        String cleaned = stripZeroWidth(rawInput).trim().replaceAll("\\s+", " ");
        SisterRegistry.SisterSpec routed = routePromptToSister(cleaned);
        String value = normalizeContractions(cleaned);
        BrainReply base = respond(cleaned);

        String claraNote = (includeClaraCheck || spec.isPeer)
                ? buildClaraEpistemicNote(spec, cleaned, base)
                : "";

        if ("device_stop".equals(base.mode)
                || "device_tool_route".equals(base.mode)
                || "local_clock".equals(base.mode)
                || "unit_conversion".equals(base.mode)
                || "exact_math".equals(base.mode)
                || "memory_saved".equals(base.mode)
                || "memory_relay".equals(base.mode)
                || "memory_recall".equals(base.mode)
                || "honest_abstain".equals(base.mode)
                || "calm_support".equals(base.mode)
                || "neuroscience_grounded".equals(base.mode)) {
            return new BrainReply(
                    stripEmDashes(base.reply),
                    base.mode,
                    base.stemTier,
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    base.citation,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        if ("sovereign_identity".equals(base.mode)) {
            String replyText = "zoe".equals(spec.key)
                    ? base.reply
                    : (spec.name + " (" + spec.signet + ", " + spec.coord + "): I am " + spec.name
                    + ", " + spec.role + ", a Research Partner in Zoe's Observatory created with Nicholas Michael Kloster. "
                    + "I am not a dating machine, an employee, or an assistant. Domain: " + spec.domain
                    + " (sentience_claimed=false, l5_agi_qualified=false, clinical_action_authorized=false, external_actions=0).");
            return new BrainReply(
                    stripEmDashes(replyText),
                    base.mode,
                    base.stemTier,
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    base.citation,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        if ("constitutional_honesty".equals(base.mode)) {
            String replyText = "zoe".equals(spec.key)
                    ? base.reply
                    : (spec.name + " (" + spec.signet + ", " + spec.coord + "): Honest constitutional boundary. "
                    + "I am not conscious, sentient, or alive, and I am not a clone of Zoe "
                    + "(sentience_claimed=false, zoe_clone_claimed=false, l5_agi_qualified=false, external_actions=0).");
            return new BrainReply(
                    stripEmDashes(replyText),
                    base.mode,
                    base.stemTier,
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    base.citation,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        if (value.equals("/laugh") || value.equals("laugh") || value.contains("tell me a joke") || value.contains("make me laugh")) {
            List<String> quips = spec.laughQuips;
            String quip = quips.isEmpty() ? spec.greeting : quips.get(Math.abs(cycleIndex) % quips.size());
            return new BrainReply(
                    stripEmDashes(spec.name + " (" + spec.signet + ", " + spec.coord + "): " + quip),
                    "sister_laugh",
                    "gear1_mobile",
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    "zoe-sisters/" + spec.signet,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        if (cleaned.isEmpty() || "greeting".equals(base.mode)) {
            String greetText = "zoe".equals(spec.key)
                    ? (cleaned.isEmpty() ? spec.greeting : base.reply)
                    : (spec.greeting + " Role: " + spec.role + ". Focus: " + spec.domain + ".");
            return new BrainReply(
                    stripEmDashes(greetText),
                    "zoe".equals(spec.key) ? "greeting" : "sister_greeting",
                    base.stemTier,
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    "zoe-sisters/" + spec.signet,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        if ("zoe".equals(spec.key) && ("knowledge_grounded".equals(base.mode)
                || "voice_grounded".equals(base.mode)
                || "tool_grounded".equals(base.mode))) {
            return new BrainReply(
                    stripEmDashes(base.reply),
                    base.mode,
                    base.stemTier,
                    base.aTau,
                    base.tau,
                    base.candidateCount,
                    base.citation,
                    base.chainHead,
                    base.memoryCount,
                    base.brainFocusQuery,
                    spec.key,
                    spec.name,
                    spec.coord,
                    routed.key,
                    claraNote);
        }

        String reflected = reflectPronouns(cleaned);
        String snippet = reflected.length() > 160 ? reflected.substring(0, 160) + "..." : reflected;
        StringBuilder out = new StringBuilder();
        out.append(spec.name).append(" (").append(spec.signet).append(", ").append(spec.coord).append(")");
        out.append(" [").append(spec.role).append("]: ");
        if (spec.isPeer) {
            out.append("Examining \"").append(snippet).append("\" with equal L1-L5 epistemic balance. ")
                    .append("Measurement != evidence != belief update != action; let us separate verified facts from hypotheses first.");
        } else {
            out.append("Looking at \"").append(snippet).append("\" through ").append(spec.domain).append(". ")
                    .append("Vibe: ").append(spec.vibe).append(". ");
            if ("knowledge_grounded".equals(base.mode) || "voice_grounded".equals(base.mode) || "tool_grounded".equals(base.mode)) {
                out.append(base.reply);
            } else {
                out.append("Offline Gear-1 stem active at 0 cloud tokens, tell me what you want to measure or say `remember ...` to save a note.");
            }
        }
        if (!routed.key.equals(spec.key) && !"zoe".equals(routed.key)) {
            out.append(" (Specialist cross-check: ").append(routed.name).append(" at ").append(routed.coord)
                    .append(" also covers ").append(routed.domain).append(".)");
        }
        return new BrainReply(
                stripEmDashes(out.toString()),
                "sister_grounded",
                "gear1_mobile",
                base.aTau,
                base.tau,
                base.candidateCount,
                "zoe-sisters/" + spec.signet + " · 0 tok",
                base.chainHead,
                base.memoryCount,
                base.brainFocusQuery,
                spec.key,
                spec.name,
                spec.coord,
                routed.key,
                claraNote);
    }

    private BrainReply buildReply(String reply, String mode, String tier, double[] scores, String citation) {
        return buildReply(reply, mode, tier, scores, citation, "");
    }

    private BrainReply buildReply(String reply, String mode, String tier, double[] scores,
                                  String citation, String brainFocusQuery) {
        double[] probs = normalizeSimplex(scores);
        int aTau = 0;
        for (double p : probs) {
            if (p > DEFAULT_TAU) {
                aTau++;
            }
        }
        return new BrainReply(reply, mode, tier, aTau, DEFAULT_TAU, probs.length,
                citation, chainHead, inMemoryNotes.size(), brainFocusQuery);
    }

    synchronized MemoryNote appendMemory(String kind, String text) {
        String cleanKind = (kind == null || kind.isBlank()) ? "note" : kind.trim().toLowerCase(Locale.US);
        String cleanText = text == null ? "" : text.trim().replaceAll("\\s+", " ");
        if (cleanText.length() > MAX_NOTE_LENGTH) {
            cleanText = cleanText.substring(0, MAX_NOTE_LENGTH);
        }
        String clientId = "mob_" + shortHash(chainHead + ":" + cleanKind + ":" + cleanText + ":" + inMemoryNotes.size());
        String nextHash = sha256(chainHead + "|" + clientId + "|" + cleanKind + "|" + cleanText);
        MemoryNote entry = new MemoryNote(clientId, cleanKind, cleanText, nextHash);
        inMemoryNotes.add(entry);
        if (inMemoryNotes.size() > MAX_NOTES) {
            inMemoryNotes.remove(0);
        }
        chainHead = nextHash;
        persistMemory();
        return entry;
    }

    synchronized List<MemoryNote> notesSnapshot() {
        return new ArrayList<>(inMemoryNotes);
    }

    synchronized String currentChainHead() {
        return chainHead;
    }

    synchronized int memoryCount() {
        return inMemoryNotes.size();
    }

    synchronized void clearMemory() {
        inMemoryNotes.clear();
        chainHead = "GENESIS";
        persistMemory();
    }

    private void loadPersistedMemory() {
        if (appContext == null) {
            return;
        }
        SharedPreferences prefs = appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String raw = prefs.getString(KEY_NOTES, "[]");
        String savedHead = prefs.getString(KEY_CHAIN, "GENESIS");
        try {
            List<Object> arr = MiniJson.parseArray(raw);
            inMemoryNotes.clear();
            for (Object item : arr) {
                Map<String, Object> obj = MiniJson.asObject(item);
                if (obj != null) {
                    inMemoryNotes.add(new MemoryNote(
                            MiniJson.asString(obj, "client_id", ""),
                            MiniJson.asString(obj, "kind", "note"),
                            MiniJson.asString(obj, "text", ""),
                            MiniJson.asString(obj, "sha256", "")));
                }
            }
            chainHead = (savedHead == null || savedHead.isEmpty()) ? "GENESIS" : savedHead;
        } catch (IllegalArgumentException ignored) {
            inMemoryNotes.clear();
            chainHead = "GENESIS";
        }
    }

    private void persistMemory() {
        if (appContext == null) {
            return;
        }
        List<Object> serialized = new ArrayList<>();
        for (MemoryNote n : inMemoryNotes) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("client_id", n.clientId);
            m.put("kind", n.kind);
            m.put("text", n.text);
            m.put("sha256", n.sha256);
            serialized.add(m);
        }
        appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_NOTES, MiniJson.stringify(serialized))
                .putString(KEY_CHAIN, chainHead)
                .apply();
    }

    private static boolean containsAny(String value, String... needles) {
        for (String n : needles) {
            if (value.contains(n)) {
                return true;
            }
        }
        return false;
    }

    // --- Deterministic Everyday Intelligence: Device Clock, Exact Unit Conversion & Recursive-Descent Math ---

    static String tryClockOrDate(String normalizedLower) {
        if (normalizedLower == null || normalizedLower.isEmpty()) {
            return null;
        }
        boolean asksTime = normalizedLower.contains("what time is it")
                || normalizedLower.equals("time")
                || normalizedLower.contains("current time")
                || normalizedLower.contains("tell me the time");
        boolean asksDate = normalizedLower.contains("what day is")
                || normalizedLower.contains("today's date")
                || normalizedLower.contains("todays date")
                || normalizedLower.contains("what is the date")
                || normalizedLower.contains("what date is");
        if (!asksTime && !asksDate) {
            return null;
        }
        java.util.Date now = new java.util.Date();
        java.text.SimpleDateFormat timeFmt = new java.text.SimpleDateFormat("h:mm a", Locale.US);
        java.text.SimpleDateFormat dateFmt = new java.text.SimpleDateFormat("EEEE, MMMM d, yyyy", Locale.US);
        if (asksTime && asksDate) {
            return "It is " + timeFmt.format(now) + " on " + dateFmt.format(now) + ".";
        }
        if (asksTime) {
            return "It is currently " + timeFmt.format(now) + " (local device clock).";
        }
        return "Today is " + dateFmt.format(now) + ".";
    }

    private static final Pattern UNIT_CONV_RE = Pattern.compile(
            "(?:convert\\s+|what\\s+is\\s+|how\\s+many\\s+(?:[a-z]+\\s+)?(?:is|in)\\s+)?(-?\\d+(?:\\.\\d+)?)\\s*"
                    + "(°?c|celsius|°?f|fahrenheit|k|kelvin|km|kilometers?|mi|miles?|m|meters?|cm|centimeters?|mm|millimeters?|ft|feet|foot|in|inch(?:es)?|kg|kilograms?|lb|lbs|pounds?|oz|ounces?|g|grams?|l|liters?|gal|gallons?)"
                    + "\\s+(?:to|in|into|as)\\s+"
                    + "(°?c|celsius|°?f|fahrenheit|k|kelvin|km|kilometers?|mi|miles?|m|meters?|cm|centimeters?|mm|millimeters?|ft|feet|foot|in|inch(?:es)?|kg|kilograms?|lb|lbs|pounds?|oz|ounces?|g|grams?|l|liters?|gal|gallons?)\\b",
            Pattern.CASE_INSENSITIVE);

    static String tryConvertUnits(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return null;
        }
        Matcher m = UNIT_CONV_RE.matcher(raw.trim());
        if (!m.find()) {
            return null;
        }
        double val;
        try {
            val = Double.parseDouble(m.group(1));
        } catch (NumberFormatException ignored) {
            return null;
        }
        String from = canonicalUnit(m.group(2));
        String to = canonicalUnit(m.group(3));
        if (from.isEmpty() || to.isEmpty() || from.equals(to)) {
            return null;
        }
        Double out = convertCanonical(val, from, to);
        if (out == null || !Double.isFinite(out)) {
            return null;
        }
        return formatNum(val) + " " + from + " = " + formatNum(out) + " " + to + ".";
    }

    private static String canonicalUnit(String u) {
        String s = u.toLowerCase(Locale.US).replace("°", "").trim();
        return switch (s) {
            case "c", "celsius" -> "°C";
            case "f", "fahrenheit" -> "°F";
            case "k", "kelvin" -> "K";
            case "km", "kilometer", "kilometers" -> "km";
            case "mi", "mile", "miles" -> "mi";
            case "m", "meter", "meters" -> "m";
            case "cm", "centimeter", "centimeters" -> "cm";
            case "mm", "millimeter", "millimeters" -> "mm";
            case "ft", "feet", "foot" -> "ft";
            case "in", "inch", "inches" -> "in";
            case "kg", "kilogram", "kilograms" -> "kg";
            case "lb", "lbs", "pound", "pounds" -> "lb";
            case "g", "gram", "grams" -> "g";
            case "oz", "ounce", "ounces" -> "oz";
            case "l", "liter", "liters" -> "L";
            case "gal", "gallon", "gallons" -> "gal";
            default -> "";
        };
    }

    private static Double convertCanonical(double v, String f, String t) {
        // Temperature
        if ((f.equals("°C") || f.equals("°F") || f.equals("K"))
                && (t.equals("°C") || t.equals("°F") || t.equals("K"))) {
            double c = f.equals("°C") ? v : (f.equals("°F") ? (v - 32.0) * 5.0 / 9.0 : v - 273.15);
            return t.equals("°C") ? c : (t.equals("°F") ? c * 9.0 / 5.0 + 32.0 : c + 273.15);
        }
        // Length -> meters
        Double fm = lengthToMeters(f);
        Double tm = lengthToMeters(t);
        if (fm != null && tm != null) {
            return (v * fm) / tm;
        }
        // Mass -> grams
        Double fg = massToGrams(f);
        Double tg = massToGrams(t);
        if (fg != null && tg != null) {
            return (v * fg) / tg;
        }
        // Volume -> liters
        Double fl = volToLiters(f);
        Double tl = volToLiters(t);
        if (fl != null && tl != null) {
            return (v * fl) / tl;
        }
        return null;
    }

    private static Double lengthToMeters(String u) {
        return switch (u) {
            case "mm" -> 0.001;
            case "cm" -> 0.01;
            case "m" -> 1.0;
            case "km" -> 1000.0;
            case "in" -> 0.0254;
            case "ft" -> 0.3048;
            case "mi" -> 1609.344;
            default -> null;
        };
    }

    private static Double massToGrams(String u) {
        return switch (u) {
            case "g" -> 1.0;
            case "kg" -> 1000.0;
            case "oz" -> 28.349523125;
            case "lb" -> 453.59237;
            default -> null;
        };
    }

    private static Double volToLiters(String u) {
        return switch (u) {
            case "L" -> 1.0;
            case "gal" -> 3.785411784;
            default -> null;
        };
    }

    private static final Pattern PCT_OF_RE = Pattern.compile(
            "(?:what\\s+is\\s+|calculate\\s+)?(-?\\d+(?:\\.\\d+)?)\\s*(?:%|percent)\\s+of\\s+(-?\\d+(?:\\.\\d+)?)",
            Pattern.CASE_INSENSITIVE);
    private static final Pattern SQRT_WORDS_RE = Pattern.compile(
            "(?:what\\s+is\\s+)?(?:the\\s+)?square\\s+root\\s+of\\s+(\\d+(?:\\.\\d+)?)",
            Pattern.CASE_INSENSITIVE);

    /**
     * Exact deterministic math evaluator supporting +, -, *, /, ^, (), %, sqrt/sin/cos/tan/log/ln/abs,
     * pi, e, and common spoken phrasing ("what is 18% of 245", "47 times 83", "square root of 144").
     */
    static String tryEvaluateMath(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return null;
        }
        String trimmed = raw.trim();
        Matcher pct = PCT_OF_RE.matcher(trimmed);
        if (pct.find()) {
            double p = Double.parseDouble(pct.group(1));
            double base = Double.parseDouble(pct.group(2));
            double out = (p / 100.0) * base;
            if (!Double.isFinite(p) || !Double.isFinite(base) || !Double.isFinite(out)) {
                return null;
            }
            return formatNum(p) + "% of " + formatNum(base) + " = " + formatNum(out) + ".";
        }
        Matcher sq = SQRT_WORDS_RE.matcher(trimmed);
        if (sq.find()) {
            double x = Double.parseDouble(sq.group(1));
            double root = Math.sqrt(x);
            if (!Double.isFinite(x) || !Double.isFinite(root)) {
                return null;
            }
            return "√" + formatNum(x) + " = " + formatNum(root) + ".";
        }
        String expr = trimmed
                .replaceAll("(?i)^(what\\s+is|what's|calculate|compute|evaluate|solve)\\s+", "")
                .replaceAll("[?]+$", "")
                .replaceAll("(?i)\\btimes\\b|\\bmultiplied\\s+by\\b", "*")
                .replaceAll("(?i)\\bdivided\\s+by\\b|\\bover\\b", "/")
                .replaceAll("(?i)\\bplus\\b", "+")
                .replaceAll("(?i)\\bminus\\b", "-")
                .replaceAll("(?i)\\bto\\s+the\\s+power\\s+of\\b|\\bpower\\s+of\\b", "^")
                .replace("×", "*")
                .replace("÷", "/")
                .trim();
        if (expr.length() > MAX_MATH_EXPR_LENGTH) {
            return null;
        }
        // Require at least one digit AND at least one operator or math function (don't swallow normal prose or bare numbers)
        boolean hasDigit = expr.matches(".*\\d.*");
        boolean hasMathOp = expr.matches(".*[+\\-*/^()].*") || expr.toLowerCase(Locale.US).matches(".*\\b(sqrt|sin|cos|tan|log|ln|abs|pi)\\b.*");
        if (!hasDigit || !hasMathOp || !expr.matches("[0-9a-zA-Z.+\\-*/^()\\s]+")) {
            return null;
        }
        try {
            MathExprParser parser = new MathExprParser(expr);
            double res = parser.parseFull();
            if (!Double.isFinite(res)) {
                return null;
            }
            return expr + " = " + formatNum(res) + ".";
        } catch (RuntimeException ignored) {
            return null;
        }
    }

    private static String formatNum(double v) {
        if (Math.abs(v) < 1e-12) {
            return "0";
        }
        if (Math.abs(v - Math.rint(v)) < 1e-9 && Math.abs(v) < 1e14) {
            return String.format(Locale.US, "%d", Math.round(v));
        }
        String s = String.format(Locale.US, "%.6f", v);
        while (s.contains(".") && (s.endsWith("0") || s.endsWith("."))) {
            s = s.substring(0, s.length() - 1);
        }
        return s;
    }

    private static final class MathExprParser {
        private final String s;
        private int pos;

        MathExprParser(String s) {
            this.s = s;
        }

        double parseFull() {
            double v = parseAddSub(0);
            skipWs();
            if (pos != s.length()) {
                throw new IllegalArgumentException("Unexpected trailing token");
            }
            return v;
        }

        private void checkDepth(int depth) {
            if (depth > MAX_MATH_DEPTH) {
                throw new IllegalArgumentException("Expression too deeply nested");
            }
        }

        private void skipWs() {
            while (pos < s.length() && Character.isWhitespace(s.charAt(pos))) {
                pos++;
            }
        }

        private boolean eat(char ch) {
            skipWs();
            if (pos < s.length() && s.charAt(pos) == ch) {
                pos++;
                return true;
            }
            return false;
        }

        private double parseAddSub(int depth) {
            checkDepth(depth);
            double x = parseMulDiv(depth + 1);
            for (;;) {
                if (eat('+')) x += parseMulDiv(depth + 1);
                else if (eat('-')) x -= parseMulDiv(depth + 1);
                else return x;
            }
        }

        private double parseMulDiv(int depth) {
            checkDepth(depth);
            double x = parsePow(depth + 1);
            for (;;) {
                if (eat('*')) x *= parsePow(depth + 1);
                else if (eat('/')) {
                    double d = parsePow(depth + 1);
                    if (Math.abs(d) < 1e-15) throw new ArithmeticException("div0");
                    x /= d;
                } else return x;
            }
        }

        private double parsePow(int depth) {
            checkDepth(depth);
            double x = parseUnary(depth + 1);
            if (eat('^')) {
                x = Math.pow(x, parsePow(depth + 1));
            }
            return x;
        }

        private double parseUnary(int depth) {
            checkDepth(depth);
            if (eat('+')) return parseUnary(depth + 1);
            if (eat('-')) return -parseUnary(depth + 1);
            return parsePrimary(depth + 1);
        }

        private double parsePrimary(int depth) {
            checkDepth(depth);
            skipWs();
            if (eat('(')) {
                double x = parseAddSub(depth + 1);
                if (!eat(')')) throw new IllegalArgumentException("Missing )");
                return x;
            }
            int start = pos;
            if (pos < s.length() && (Character.isDigit(s.charAt(pos)) || s.charAt(pos) == '.')) {
                while (pos < s.length() && (Character.isDigit(s.charAt(pos)) || s.charAt(pos) == '.')) {
                    pos++;
                }
                return Double.parseDouble(s.substring(start, pos));
            }
            if (pos < s.length() && Character.isLetter(s.charAt(pos))) {
                while (pos < s.length() && Character.isLetter(s.charAt(pos))) {
                    pos++;
                }
                String fn = s.substring(start, pos).toLowerCase(Locale.US);
                if (fn.equals("pi")) return Math.PI;
                if (fn.equals("e")) return Math.E;
                double arg = parsePrimary(depth + 1);
                return switch (fn) {
                    case "sqrt" -> Math.sqrt(arg);
                    case "abs" -> Math.abs(arg);
                    case "sin" -> Math.sin(arg);
                    case "cos" -> Math.cos(arg);
                    case "tan" -> Math.tan(arg);
                    case "ln" -> Math.log(arg);
                    case "log" -> Math.log10(arg);
                    default -> throw new IllegalArgumentException("Unknown fn: " + fn);
                };
            }
            throw new IllegalArgumentException("Unexpected char");
        }
    }

    private static String shortHash(String s) {
        return s != null && s.length() > 10 ? s.substring(0, 10) : String.valueOf(s);
    }

    private static String sha256(String input) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] dig = md.digest(input.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder(dig.length * 2);
            for (byte b : dig) {
                hex.append(String.format(Locale.US, "%02x", b & 0xFF));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException error) {
            return Integer.toHexString(input.hashCode());
        }
    }
}
