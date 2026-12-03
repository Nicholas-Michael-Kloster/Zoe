package research.zoetic.zoe;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import org.junit.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Black-box acceptance & hygiene tests for Zoe's Illuminated Fine-Press Folio
 * design tokens (Archival Vellum / Nocturnal Velvet), LiveViewErgonomics &
 * ZoeCrestView invariants, zero U+2014 em dashes, zero "AI" labels on Zoe,
 * and zero personal-name PII in user-facing M1 Android sources.
 */
public final class FolioCraftAndHygieneTest {

    private static final Pattern DISALLOWED_ZOE_AI_LABEL = Pattern.compile(
            "(?i)\\b(?:zoe\\s+ai|ask\\s+ai|device\\s+ai|ai\\s+assistant|ai\\s+companion|cloud\\s+ai)\\b"
                    + "|(?i)chat,\\s*voice\\s*&\\s*ai"
    );

    private static final Pattern CANONICAL_GITHUB_URL = Pattern.compile(
            "https://github\\.com/(?:sponsors/)?Nicholas-Michael-Kloster[^\\s\"'<>]*"
    );

    private static final Pattern PERSONAL_NAME_PII = Pattern.compile(
            "(?i)\\b(?:nicholas|nick)\\b"
    );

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
        assertTrue("Expected file to exist: " + path, Files.isRegularFile(path));
        return new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
    }

    private static boolean containsRgbColor(String src, int r, int g, int b) {
        String hex = String.format(Locale.US, "%02X%02X%02X", r, g, b);
        Pattern hexPattern = Pattern.compile("(?i)(?:0x(?:ff|00)?|#)" + hex + "\\b");
        if (hexPattern.matcher(src).find()) {
            return true;
        }
        Pattern rgbCallPattern = Pattern.compile(
                "Color\\.rgb\\(\\s*" + r + "\\s*,\\s*" + g + "\\s*,\\s*" + b + "\\s*\\)"
        );
        return rgbCallPattern.matcher(src).find();
    }

    @Test
    public void uiDefinesArchivalVellumAndNocturnalVelvetTokensAndPreservesToggleAndApi() throws IOException {
        Path mainDir = resolveMainDir();
        Path javaPkgDir = mainDir.resolve(Paths.get("java", "research", "zoetic", "zoe"));
        String uiSrc = readUtf8(javaPkgDir.resolve("Ui.java"));

        // Archival Vellum (Light) tokens: #F6EFE2, #FBF7EF, #A61C3C, #15616D, #B88A2E
        assertTrue("Ui.java missing Archival Vellum canvas #F6EFE2", containsRgbColor(uiSrc, 0xF6, 0xEF, 0xE2));
        assertTrue("Ui.java missing Archival Vellum card #FBF7EF", containsRgbColor(uiSrc, 0xFB, 0xF7, 0xEF));
        assertTrue("Ui.java missing Living Ruby light #A61C3C", containsRgbColor(uiSrc, 0xA6, 0x1C, 0x3C));
        assertTrue("Ui.java missing Peacock Teal light #15616D", containsRgbColor(uiSrc, 0x15, 0x61, 0x6D));
        assertTrue("Ui.java missing Burnished Gold light #B88A2E", containsRgbColor(uiSrc, 0xB8, 0x8A, 0x2E));

        // Nocturnal Velvet (Dark) tokens: #11070E, #1C0E18, #F43F5E, #2BC4CC, #E8C059
        assertTrue("Ui.java missing Nocturnal Velvet canvas #11070E", containsRgbColor(uiSrc, 0x11, 0x07, 0x0E));
        assertTrue("Ui.java missing Nocturnal Velvet card #1C0E18", containsRgbColor(uiSrc, 0x1C, 0x0E, 0x18));
        assertTrue("Ui.java missing Living Ruby dark #F43F5E", containsRgbColor(uiSrc, 0xF4, 0x3F, 0x5E));
        assertTrue("Ui.java missing Peacock Teal dark #2BC4CC", containsRgbColor(uiSrc, 0x2B, 0xC4, 0xCC));
        assertTrue("Ui.java missing Burnished Gold dark #E8C059", containsRgbColor(uiSrc, 0xE8, 0xC0, 0x59));

        // Signature-frozen token constants & theme toggle helpers preserved
        List<String> frozenTokensAndApis = Arrays.asList(
                "static final int BACKGROUND",
                "static final int PANEL",
                "static final int PANEL_HI",
                "static final int BORDER",
                "static final int CYAN",
                "static final int RUBY",
                "static final int GOLD",
                "static final int YELLOW",
                "static final int PINK",
                "static final int GREEN",
                "static final int TEXT",
                "static final int MUTED",
                "static final int COBALT",
                "static final Typeface SANS_REGULAR",
                "static final Typeface SANS_MEDIUM",
                "static final Typeface SANS_BOLD",
                "static int resolveColor(",
                "static boolean isDark(",
                "static void toggleDark(",
                "static String themeLabel(",
                "KEY_THEME_OVERRIDE"
        );
        for (String symbol : frozenTokensAndApis) {
            assertTrue("Ui.java missing frozen contract symbol: " + symbol, uiSrc.contains(symbol));
        }

        // Light & night splash color resources align with Vellum & Velvet
        String lightColors = readUtf8(mainDir.resolve(Paths.get("res", "values", "colors.xml")));
        String nightColors = readUtf8(mainDir.resolve(Paths.get("res", "values-night", "colors.xml")));
        assertTrue("res/values/colors.xml should use Archival Vellum #F6EFE2",
                lightColors.toUpperCase(Locale.US).contains("#F6EFE2"));
        assertTrue("res/values-night/colors.xml should use Nocturnal Velvet #11070E",
                nightColors.toUpperCase(Locale.US).contains("#11070E"));
    }

    @Test
    public void liveViewErgonomicsAndZoeCrestViewInvariantsPreserved() throws IOException {
        // Hallucination & safety invariants in LiveViewErgonomics
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "I'm sorry, I cannot see your camera right now.", "what is in front of me?", true));
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "As a text-only AI, I do not have visual input.", "look at this", true));
        assertTrue(LiveViewErgonomics.isBlindOrGenericHallucination(
                "Hello! I'm an AI assistant. How can I assist you today?", "what do you see?", true));
        assertFalse(LiveViewErgonomics.isBlindOrGenericHallucination(
                "That looks like a ceramic mug on a wooden desk.", "what do you see?", true));
        assertFalse(LiveViewErgonomics.isBlindOrGenericHallucination(
                "I cannot see your camera.", "what do you see?", false));

        // Tilt-down Safety Rest hysteresis (-58 enter, -44 exit)
        assertEquals(LiveViewErgonomics.Posture.SAFETY_REST,
                LiveViewErgonomics.nextPosture(LiveViewErgonomics.Posture.ACTIVE_AR, -60f));
        assertEquals(LiveViewErgonomics.Posture.SAFETY_REST,
                LiveViewErgonomics.nextPosture(LiveViewErgonomics.Posture.SAFETY_REST, -50f));
        assertEquals(LiveViewErgonomics.Posture.ACTIVE_AR,
                LiveViewErgonomics.nextPosture(LiveViewErgonomics.Posture.SAFETY_REST, -35f));

        // Grounded visual answer preserves clean non-em-dash speech
        String visualAnswer = LiveViewErgonomics.buildGroundedVisualAnswer(
                "Labels: Notebook (81%). Colors: warm ivory (60%), ruby.", 1.0f, 0f, false);
        assertTrue(visualAnswer.contains("notebook"));
        assertFalse(visualAnswer.contains("\u2014"));

        // ZoeCrestView uses official portrait with async/downsampled decode (no UI-thread full decode)
        Path javaPkgDir = resolveMainDir().resolve(Paths.get("java", "research", "zoetic", "zoe"));
        String crestSrc = readUtf8(javaPkgDir.resolve("ZoeCrestView.java"));
        assertTrue("ZoeCrestView must render R.drawable.zoe_official_portrait",
                crestSrc.contains("R.drawable.zoe_official_portrait"));
        assertFalse("ZoeCrestView must not reference zoe_eye", crestSrc.contains("zoe_eye"));
        assertTrue("ZoeCrestView should downsample portrait bitmap with inSampleSize",
                crestSrc.contains("inSampleSize") && crestSrc.contains("inJustDecodeBounds"));
        assertTrue("ZoeCrestView should support asynchronous preload",
                crestSrc.contains("preloadAsync") || crestSrc.contains("Executor") || crestSrc.contains("postInvalidate"));
    }

    @Test
    public void m1OwnedSourcesHaveZeroEmDashesZeroAiLabelsAndZeroPersonalPii() throws IOException {
        Path mainDir = resolveMainDir();

        List<String> m1OwnedPaths = Arrays.asList(
                "java/research/zoetic/zoe/Ui.java",
                "java/research/zoetic/zoe/ZoeCrestView.java",
                "java/research/zoetic/zoe/HomeHeroView.java",
                "java/research/zoetic/zoe/HomeView.java",
                "java/research/zoetic/zoe/MainActivity.java",
                "java/research/zoetic/zoe/ConversationHeaderView.java",
                "java/research/zoetic/zoe/ConversationActivity.java",
                "java/research/zoetic/zoe/ZoeNavDrawerView.java",
                "java/research/zoetic/zoe/ZoeSisterPickerSheet.java",
                "java/research/zoetic/zoe/GuidedVisionView.java",
                "java/research/zoetic/zoe/GuidedVisionControlsView.java",
                "java/research/zoetic/zoe/BrainObservatoryActivity.java",
                "java/research/zoetic/zoe/TripJournalStore.java",
                "java/research/zoetic/zoe/ConversationResponse.java",
                "res/values/strings.xml",
                "res/values/colors.xml",
                "res/values-night/colors.xml",
                "assets/dorothy_brain_observatory/assets/observatory.js",
                "assets/dorothy_brain_observatory/assets/zoe_neuro_qa.js"
        );

        for (String rel : m1OwnedPaths) {
            Path p = mainDir.resolve(rel);
            String content = readUtf8(p);

            assertFalse("Forbidden U+2014 em dash found in " + rel, content.contains("\u2014"));

            Matcher aiMatcher = DISALLOWED_ZOE_AI_LABEL.matcher(content);
            if (aiMatcher.find()) {
                fail("Forbidden AI label '" + aiMatcher.group() + "' found in " + rel);
            }
        }

        // Also ensure LiveViewErgonomics.java contains zero U+2014 em dashes (while keeping its negative-filter strings)
        String lveSrc = readUtf8(mainDir.resolve("java/research/zoetic/zoe/LiveViewErgonomics.java"));
        assertFalse("Forbidden U+2014 em dash found in LiveViewErgonomics.java", lveSrc.contains("\u2014"));

        // Zero personal-name PII in user-facing strings.xml, HomeView.java, and zoe_neuro_qa.js
        List<String> piiCheckedPaths = Arrays.asList(
                "res/values/strings.xml",
                "java/research/zoetic/zoe/HomeView.java",
                "assets/dorothy_brain_observatory/assets/zoe_neuro_qa.js"
        );
        for (String rel : piiCheckedPaths) {
            String content = readUtf8(mainDir.resolve(rel));
            String withoutCanonicalUrls = CANONICAL_GITHUB_URL.matcher(content).replaceAll("");
            Matcher piiMatcher = PERSONAL_NAME_PII.matcher(withoutCanonicalUrls);
            if (piiMatcher.find()) {
                fail("Personal-name PII '" + piiMatcher.group() + "' found in " + rel);
            }
        }

        // ConversationResponse user-facing Kloster reply preserves "Kloster" without personal first name
        String klosterReply = ConversationResponse.forInput("kloster equation");
        assertTrue(klosterReply.contains("Kloster"));
        assertFalse("ConversationResponse Kloster reply should not leak personal first name",
                klosterReply.toLowerCase(Locale.US).contains("nicholas"));
    }
}
