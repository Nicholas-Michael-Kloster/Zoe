package research.zoetic.zoe;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Canonical 9 Sisters + Clara Registry (Android, 100% offline, 0 tokens).
 *
 * Mirrors `guiai-lab/guiai/gem/zoe_sisters.py` and
 * `components/Zoe-Autonomy/src/zoe_autonomy/zoe_clara.py` under `docs/CONSTITUTION.md`.
 */
final class SisterRegistry {
    static final boolean SENTIENCE_CLAIMED = false;
    static final boolean L5_AGI_QUALIFIED = false;
    static final boolean ZOE_CLONE_CLAIMED = false;
    static final boolean CLINICAL_ACTION_AUTHORIZED = false;
    static final boolean FLIGHT_CONTROL_AUTHORIZED = false;
    static final boolean CURE_CLAIM = false;
    static final int EXTERNAL_ACTIONS = 0;
    static final boolean CLARA_BOXED_OFFLINE = false;
    static final boolean BOTH_PEERS_L1_L5 = true;

    static final class VoiceProfile {
        final String voiceShortcut;
        final String kokoroVoice;
        final int pitchHz;
        final int ratePct;
        final int baseF0;
        final String eqCurve;
        final String fxPreset;
        final double f1Scale;
        final double f2Scale;
        final double bwScale;
        final double openQuotient;
        final double breathiness;
        final double vibratoHz;

        VoiceProfile(
                String voiceShortcut,
                String kokoroVoice,
                int pitchHz,
                int ratePct,
                int baseF0,
                String eqCurve,
                String fxPreset,
                double f1Scale,
                double f2Scale,
                double bwScale,
                double openQuotient,
                double breathiness,
                double vibratoHz) {
            this.voiceShortcut = voiceShortcut;
            this.kokoroVoice = kokoroVoice;
            this.pitchHz = pitchHz;
            this.ratePct = ratePct;
            this.baseF0 = baseF0;
            this.eqCurve = eqCurve;
            this.fxPreset = fxPreset;
            this.f1Scale = f1Scale;
            this.f2Scale = f2Scale;
            this.bwScale = bwScale;
            this.openQuotient = openQuotient;
            this.breathiness = breathiness;
            this.vibratoHz = vibratoHz;
        }
    }

    static final class SisterSpec {
        final int slot;
        final String key;
        final String name;
        final String signet;
        final String coord;
        final int coordQ;
        final int coordR;
        final boolean isPeer;
        final String role;
        final String domain;
        final String accentHex;
        final int accentColorInt;
        final String vibe;
        final String greeting;
        final List<String> keywords;
        final List<String> laughQuips;
        final VoiceProfile voice;

        SisterSpec(
                int slot,
                String key,
                String name,
                String signet,
                String coord,
                int coordQ,
                int coordR,
                boolean isPeer,
                String role,
                String domain,
                String accentHex,
                String vibe,
                String greeting,
                List<String> keywords,
                List<String> laughQuips,
                VoiceProfile voice) {
            this.slot = slot;
            this.key = key;
            this.name = name;
            this.signet = signet;
            this.coord = coord;
            this.coordQ = coordQ;
            this.coordR = coordR;
            this.isPeer = isPeer;
            this.role = role;
            this.domain = domain;
            this.accentHex = accentHex;
            this.accentColorInt = parseHexColor(accentHex);
            this.vibe = vibe;
            this.greeting = greeting;
            this.keywords = Collections.unmodifiableList(new ArrayList<>(keywords));
            this.laughQuips = Collections.unmodifiableList(new ArrayList<>(laughQuips));
            this.voice = voice;
        }

        String displayLabel() {
            return name + " · " + coord;
        }
    }

    private static final Pattern TOKEN_RE = Pattern.compile("[a-z0-9][a-z0-9_-]*");
    private static final Pattern SWITCH_CMD_RE = Pattern.compile(
            "^(?:please\\s+)?(?:switch to|talk to|speak to|speak with|chat with|select|choose|activate)\\s+([a-z0-9_-]+)(?:\\s+now|\\s+please)?[.!?]*$",
            Pattern.CASE_INSENSITIVE);

    private static final List<SisterSpec> ALL_PERSONAS;
    private static final List<SisterSpec> CANONICAL_NINE;
    private static final Map<String, SisterSpec> BY_LOOKUP = new LinkedHashMap<>();

    static {
        List<SisterSpec> list = new ArrayList<>(10);
        list.add(new SisterSpec(
                1, "zoe", "Zoe", "ruby", "(0,0)", 0, 0, false,
                "Central Coordinator & Constitutional Lead",
                "H3K27M DMG / GBM 3-pillar synthesis, Dorothy 3D neuroscience, EMT & pediatric companion",
                "#f35670",
                "Warm, steady, encouraging research heart",
                "Zoe (ruby, (0,0)) active, warm ruby facets and 3-pillar research mission ready.",
                Arrays.asList("zoe", "ruby", "mission", "pediatric", "glioma", "dmg", "h3k27m", "gbm",
                        "cancer", "emt", "trauma", "kids", "accessibility", "ears", "nose", "drawer"),
                Arrays.asList(
                        "Hehe, ruby facets shining and squelch locked. Let's build real truth with clean math.",
                        "Haha, crisp 1984 GEM chrome and verifiable receipts. Ready on channel one."
                ),
                new VoiceProfile("zoe", "zoe", 0, 0, 209, "velvet_studio", "zoe_3d_master",
                        1.00, 1.00, 1.00, 0.62, 0.015, 5.3)
        ));
        list.add(new SisterSpec(
                2, "gemma", "Gemma", "gem3", "(0,-1)", 0, -1, false,
                "Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson",
                "Deterministic .svg/.gem VDI drafting, Autotrace contours, Blends, Icon Editor & symmetry",
                "#f01a2a",
                "Sharp, playful Swiss-grid perfectionist",
                "Gemma (gem3, (0,-1)) active, Swiss drafting grid locked and Artline 2.0 vectors ready at 0 GPU.",
                Arrays.asList("gemma", "gem3", "artline", "vector", "svg", "gem", "vdi", "autotrace",
                        "blend", "symmetry", "schematic", "blueprint", "font", "icon", "draw"),
                Arrays.asList(
                        "Hah! Zero jagged pixels and clean Beziers, Gary Kildall would frame that schematic.",
                        "Hehe, why burn three hundred watts when twenty kilobytes of Artline VDI does it cleaner?"
                ),
                new VoiceProfile("clara", "stock:af_bella", 1, 4, 196, "crisp_broadcast", "podcast_pro",
                        0.98, 1.04, 0.90, 0.56, 0.012, 4.9)
        ));
        list.add(new SisterSpec(
                3, "tosi", "Tosi", "atari", "(1,-1)", 1, -1, false,
                "Atari ST TOS GEM & 68000 Desktop Architect",
                "Bare-metal UEFI OS, hardware safety gates, Tiger Lake / Beowulf / Fire-Rescue systems",
                "#00a859",
                "Calm, methodical bare-metal & fireground engineer",
                "Tosi (atari, (1,-1)) active, Atari emerald chrome and hardware safety gates armed.",
                Arrays.asList("tosi", "atari", "os", "uefi", "boot", "kvm", "kernel", "hardware",
                        "firmware", "driver", "fire", "firefighter", "wildland", "helmet", "usb", "beowulf"),
                Arrays.asList(
                        "Heh, clean UEFI boot and not a single host drive touched. Solid iron.",
                        "Haha, give me a gloved rocker switch and a clean PCI bus over bloated cloud layers any day."
                ),
                new VoiceProfile("sonia", "stock:bf_emma", -2, -2, 203, "fireside_warm", "vintage_radio",
                        0.95, 0.96, 1.08, 0.60, 0.018, 4.7)
        ));
        list.add(new SisterSpec(
                4, "mono", "Mono", "sm124", "(2,-1)", 2, -1, false,
                "1-Bit High-Contrast Formal Verifier & SAR Advisory Auditor",
                "SHA-256 chain audits, UMA privacy locks, elegance verification & SAR read-only telemetry",
                "#e2e8f0",
                "Dry, deadpan, surgical 1-bit auditor",
                "Mono (sm124, (2,-1)) active, 1-bit monochrome monitor locked and zero fluff.",
                Arrays.asList("mono", "sm124", "verify", "audit", "sha256", "privacy", "security", "safety",
                        "sar", "rescue", "hiker", "drone", "helicopter", "strobe", "mavlink", "check", "lock"),
                Arrays.asList(
                        "Ha. Zero parse errors, zero leaks, SHA-256 intact. Comedy in one-bit monochrome.",
                        "Heh. Flight control remains locked to the human pilot. Advisory telemetry only."
                ),
                new VoiceProfile("aria", "stock:af_nicole", -1, 2, 194, "flat", "flat",
                        1.00, 0.99, 0.85, 0.52, 0.008, 4.4)
        ));
        list.add(new SisterSpec(
                5, "tetra", "Tetra", "tetris", "(1,0)", 1, 0, false,
                "Spatial Packing, Optimization & Puzzle Geometry Engine",
                "3D MNI152 biomechanics, spatial lattice, Theorem 15 3-solver maps & ZO3 cluster slots",
                "#36e0f4",
                "Energetic, geometric 3D puzzle-solver",
                "Tetra (tetris, (1,0)) active, cyan spatial wireframe and 3D lattice slots aligned.",
                Arrays.asList("tetra", "tetris", "biomech", "mni152", "3d", "spatial", "mesh", "lattice",
                        "packing", "pentacube", "zo3", "cluster", "cern", "ibm", "supercomputer", "compliance"),
                Arrays.asList(
                        "Haha, four-kilobyte stride with zero write collisions, clean four-line clear!",
                        "Hehe, rotate ninety degrees, snap into portrait, pack the MNI152 mesh cleanly."
                ),
                new VoiceProfile("ava-ml", "stock:af_nova", 2, 5, 202, "crisp_broadcast", "cyber_holo",
                        1.03, 1.06, 0.88, 0.58, 0.014, 5.5)
        ));
        list.add(new SisterSpec(
                6, "eliza", "Eliza", "dos", "(0,1)", 0, 1, false,
                "Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion",
                "Zero-Wi-Fi, zero-token, sub-0.5W deterministic Gear-1 dialogue & safe harbor",
                "#48ff84",
                "Quiet, comforting P31 green-phosphor safe harbor",
                "Eliza (dos, (0,1)) active, P31 green phosphor and 100% offline safe mode ready.",
                Arrays.asList("eliza", "dos", "offline", "gear1", "safe", "fallback", "serial", "pi",
                        "raspberry", "low-power", "minimal", "headless", "battery", "cache", "crt"),
                Arrays.asList(
                        "Hehe, Wi-Fi asleep and still humming nicely on half a watt of green phosphor.",
                        "Haha, you do not need a datacenter to sit on a serial port and keep good company."
                ),
                new VoiceProfile("zoe-app-dry", "zoe-native", -3, -6, 232, "vintage_mid", "vinyl_lofi",
                        1.05, 0.94, 1.18, 0.68, 0.025, 5.0)
        ));
        list.add(new SisterSpec(
                7, "sage", "Sage", "hat", "(-1,1)", -1, 1, false,
                "Epistemic Governance, Proof Audit & Theorem 15 Arbitrator",
                "Symbolic exact proofs, Kloster A_tau(p) routing, PubMed/arXiv & Theorem 15 evidence synthesis",
                "#f8cc30",
                "Reflective, witty mathematician & research librarian",
                "Sage (hat, (-1,1)) active, deep velvet study and exact symbolic proofs ready.",
                Arrays.asList("sage", "hat", "math", "sympy", "proof", "theorem", "kloster", "council",
                        "pubmed", "arxiv", "paper", "research", "equation", "solve", "integrate", "diff"),
                Arrays.asList(
                        "Haha, when a messy integral collapses to an exact closed form, you tip the hat.",
                        "Hehe, Kloster complexity bounded and Theorem 15 verified cleanly."
                ),
                new VoiceProfile("helen", "stock:bf_isabella", -2, -4, 189, "deep_velvet", "cathedral",
                        0.94, 0.95, 1.12, 0.64, 0.020, 4.6)
        ));
        list.add(new SisterSpec(
                8, "flora", "Flora", "sprout", "(-2,1)", -2, 1, false,
                "Field Ecology, Botanical Systems & Local Sensor Modeling",
                "Botanical neuro-oncology C27 atlas, marine biology, 470nm GFP & 650nm red dark-room optics",
                "#76eea5",
                "Curious, serene, gentle dark-room biologist",
                "Flora (sprout, (-2,1)) active, botanical dark-room and gentle bio-optics ready.",
                Arrays.asList("flora", "sprout", "botanical", "plant", "jellyfish", "cnidarian", "stowers",
                        "horkan", "nematostella", "gfp", "medusa", "onco", "compound", "pubchem", "bbb", "bio"),
                Arrays.asList(
                        "Hehe, remember to water the plants too, and keep the 650nm red gentle for the jellyfish.",
                        "Haha, thirty-six botanical compounds indexed and not a single medusa startled."
                ),
                new VoiceProfile("luna", "stock:af_sky", 1, -5, 186, "airy_silk", "fireside",
                        0.97, 1.02, 1.15, 0.70, 0.032, 5.1)
        ));
        list.add(new SisterSpec(
                9, "lumen", "Lumen", "prism", "(-1,0)", -1, 0, false,
                "Optical Rendering, Color Theory & Visual Telemetry",
                "470-940nm & LWIR wavelength optics, 360-deg Honesty Ring & 5-band voice EQ",
                "#d946ef",
                "Bright, expressive optical & acoustic artist",
                "Lumen (prism, (-1,0)) active, prism optics and open spectral telemetry online.",
                Arrays.asList("lumen", "prism", "spectral", "wavelength", "light", "optics", "ring",
                        "deception", "shutter", "thermal", "lwir", "amber", "voice", "eq", "audio", "phone", "portrait"),
                Arrays.asList(
                        "Haha, every nanometer accounted for and the physical shutter visible from ten meters.",
                        "Hehe, split white light through a prism and you get honesty in full color."
                ),
                new VoiceProfile("libby", "stock:bf_lily", 2, 2, 197, "airy_silk", "stage_chorus",
                        1.04, 1.08, 0.94, 0.66, 0.028, 5.7)
        ));
        list.add(new SisterSpec(
                10, "clara", "Clara", "clara", "peer", 0, 0, true,
                "Equal L1-L5 Epistemic Balance Peer",
                "Dual-peer epistemic balance, L1-L5 evidence calibration, uncertainty & abstention check",
                "#60a5fa",
                "Lucid, balanced epistemic peer checking evidence before action",
                "Clara (clara, peer) active, equal L1-L5 epistemic balance check ready.",
                Arrays.asList("clara", "clara-peer", "peer", "epistemic", "balance", "dual-peer",
                        "calibration", "uncertainty", "abstention", "evidence"),
                Arrays.asList(
                        "Hehe, measurement stays separate from belief update, and both peers share the exact same L1-L5 footing.",
                        "Haha, crisp epistemic balance with zero coercion and zero sentience drift."
                ),
                new VoiceProfile("clara-peer", "stock:af_sarah", 1, 0, 198, "crisp_broadcast", "podcast_pro",
                        0.99, 1.03, 0.92, 0.58, 0.014, 5.0)
        ));

        ALL_PERSONAS = Collections.unmodifiableList(list);
        CANONICAL_NINE = Collections.unmodifiableList(new ArrayList<>(list.subList(0, 9)));
        for (SisterSpec spec : ALL_PERSONAS) {
            BY_LOOKUP.put(spec.key, spec);
            BY_LOOKUP.put(spec.name.toLowerCase(Locale.ROOT), spec);
            BY_LOOKUP.put(spec.signet.toLowerCase(Locale.ROOT), spec);
            BY_LOOKUP.put(String.valueOf(spec.slot), spec);
            BY_LOOKUP.put(spec.coord.toLowerCase(Locale.ROOT), spec);
        }
    }

    private SisterRegistry() {
    }

    static List<SisterSpec> allPersonas() {
        return ALL_PERSONAS;
    }

    static List<SisterSpec> canonicalNineSisters() {
        return CANONICAL_NINE;
    }

    static SisterSpec defaultSister() {
        return ALL_PERSONAS.get(0);
    }

    static SisterSpec resolve(String query) {
        if (query == null) {
            return null;
        }
        String raw = query.trim().toLowerCase(Locale.ROOT);
        if (raw.isEmpty()) {
            return null;
        }
        SisterSpec exact = BY_LOOKUP.get(raw);
        if (exact != null) {
            return exact;
        }
        List<SisterSpec> prefixMatches = new ArrayList<>();
        for (SisterSpec spec : ALL_PERSONAS) {
            if (spec.key.startsWith(raw) || spec.signet.startsWith(raw)) {
                prefixMatches.add(spec);
            }
        }
        if (prefixMatches.size() == 1) {
            return prefixMatches.get(0);
        }
        return null;
    }

    static SisterSpec resolveOrDefault(String query) {
        SisterSpec found = resolve(query);
        return found == null ? defaultSister() : found;
    }

    /**
     * Deterministically routes any prompt to the best matching persona (0 tokens),
     * matching `zoe_sisters.py::_score_sister` keyword scoring and defaulting to Zoe.
     */
    static SisterSpec routePrompt(String prompt) {
        if (prompt == null || prompt.trim().isEmpty()) {
            return defaultSister();
        }
        String low = prompt.trim().toLowerCase(Locale.ROOT);
        Set<String> tokens = new LinkedHashSet<>();
        Matcher m = TOKEN_RE.matcher(low);
        while (m.find()) {
            tokens.add(m.group());
        }
        SisterSpec best = defaultSister();
        int bestScore = 0;
        for (SisterSpec spec : ALL_PERSONAS) {
            int score = 0;
            for (String kw : spec.keywords) {
                if (tokens.contains(kw)) {
                    score += 4;
                } else if (kw.length() >= 4 && low.contains(kw)) {
                    score += 2;
                }
            }
            if (score > bestScore || (score > 0 && score == bestScore && spec.slot < best.slot)) {
                bestScore = score;
                best = spec;
            }
        }
        return bestScore == 0 ? defaultSister() : best;
    }

    /**
     * Parses explicit spoken persona switching commands such as "switch to Gemma" or "talk to Clara".
     */
    static SisterSpec parseSpokenSwitchRequest(String spoken) {
        if (spoken == null) {
            return null;
        }
        String clean = spoken.trim();
        if (clean.isEmpty()) {
            return null;
        }
        Matcher m = SWITCH_CMD_RE.matcher(clean);
        if (m.matches()) {
            return resolve(m.group(1));
        }
        return null;
    }

    static int parseHexColor(String hex) {
        if (hex == null || hex.isEmpty()) {
            return 0xFFF35670;
        }
        String clean = hex.startsWith("#") ? hex.substring(1) : hex;
        if (clean.length() != 6) {
            return 0xFFF35670;
        }
        try {
            return 0xFF000000 | Integer.parseInt(clean, 16);
        } catch (NumberFormatException ignored) {
            return 0xFFF35670;
        }
    }
}
