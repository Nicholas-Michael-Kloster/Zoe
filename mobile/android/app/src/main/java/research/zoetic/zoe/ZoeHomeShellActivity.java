package research.zoetic.zoe;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Outline;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.provider.Settings;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.activity.ComponentActivity;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Zoe OS Home Shell & Unified Control Deck (Zero-Wipe Android Home Launcher).
 *
 * Combines every Zoe capability and system shortcut into one cohesive, creative control surface:
 *   - Live Zoe official portrait medallion, clock, and 9-Sister quick switcher (synced everywhere)
 *   - 4 One-Tap Creative Mode Presets (Balanced, Offline Saver, Cinema Vision, Sensory Calm)
 *   - Unified Live Toggle Deck (Theme, Reduce Motion, Gyro Horizon, Anti-Blur Gate, Level Haptics,
 *     Vision Speed, Voice Engine, Offline/Web, Clara Guard, Accessibility Profile, Auto Bit-Pack)
 *   - Live Hardware Telemetry + StatFs Storage Gauge + 1-Tap SHA-256 Verified ZOEZ1 Compaction
 *   - Direct 1-tap deep links to Android Storage/Trash, Display, Battery, Accessibility, Default Home
 *   - Instant searchable launch deck for all installed apps on the device
 */
public final class ZoeHomeShellActivity extends ComponentActivity {
    private static final class AppEntry {
        final String label;
        final String packageName;

        AppEntry(String label, String packageName) {
            this.label = label;
            this.packageName = packageName;
        }
    }

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final List<AppEntry> installedApps = new ArrayList<>();

    private ZoeBrainEngine brain;
    private HardwareCapabilityProfile hwProfile;
    private ZoeUnifiedSettings.Config unified;
    private ExploreAccessibility.Settings a11y;
    private String activeSisterKey = "zoe";

    private TextView clockView;
    private TextView dateView;
    private TextView hardwareLine;
    private TextView storageHeadline;
    private TextView storageDetails;
    private TextView optimizeFeedback;
    private View storageBarFill;
    private LinearLayout sisterRow;
    private LinearLayout presetRow;
    private LinearLayout controlDeckGrid;
    private LinearLayout appsContainer;
    private EditText appFilterInput;
    private Button optimizeBtn;
    private Button cryptoBenchBtn;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        brain = new ZoeBrainEngine(this);
        hwProfile = HardwareCapabilityProfile.detect(this);
        unified = ZoeUnifiedSettings.load(this);
        a11y = ExploreAccessibility.load(this);
        activeSisterKey = brain.getSelectedSisterKey();
        Ui.setComfortMotionReduced(unified.reduceMotion);

        boolean dark = Ui.isDark(this);
        int bgColor = dark ? Color.parseColor("#0B0A10") : Color.parseColor("#F6EFE2");
        int cardBg = dark ? Color.parseColor("#161420") : Color.parseColor("#FFFBF4");
        int borderCol = dark ? Color.parseColor("#2B263B") : Color.parseColor("#DFD3BD");
        int inkPrimary = dark ? Color.parseColor("#F7F3EB") : Color.parseColor("#1A171C");
        int inkMuted = dark ? Color.parseColor("#A79FB5") : Color.parseColor("#5B5360");
        int gold = Color.parseColor("#D4A74A");
        int ruby = Color.parseColor("#D62848");

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(Ui.dp(this, 18), Ui.dp(this, 22), Ui.dp(this, 18), Ui.dp(this, 28));
        scroll.addView(root, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 1. Header: Zoe Official Portrait Medallion + Live Clock + Chat Launch
        LinearLayout heroRow = new LinearLayout(this);
        heroRow.setOrientation(LinearLayout.HORIZONTAL);
        heroRow.setGravity(Gravity.CENTER_VERTICAL);
        heroRow.setPadding(0, Ui.dp(this, 6), 0, Ui.dp(this, 14));

        FrameLayout medallionFrame = new FrameLayout(this);
        int medSize = Ui.dp(this, 60);
        GradientDrawable goldRing = new GradientDrawable();
        goldRing.setShape(GradientDrawable.OVAL);
        goldRing.setColor(Color.TRANSPARENT);
        goldRing.setStroke(Ui.strokePx(this, 2.2f), gold);
        medallionFrame.setBackground(goldRing);
        int pad = Ui.dp(this, 3);
        medallionFrame.setPadding(pad, pad, pad, pad);

        ImageView portrait = new ImageView(this);
        portrait.setImageResource(R.drawable.zoe_official_portrait);
        portrait.setScaleType(ImageView.ScaleType.CENTER_CROP);
        portrait.setContentDescription("Zoe Official Portrait");
        portrait.setOutlineProvider(new ViewOutlineProvider() {
            @Override
            public void getOutline(View view, Outline outline) {
                outline.setOval(0, 0, view.getWidth(), view.getHeight());
            }
        });
        portrait.setClipToOutline(true);
        medallionFrame.addView(portrait, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        medallionFrame.setOnClickListener(v -> startActivity(new Intent(this, ConversationActivity.class)));
        heroRow.addView(medallionFrame, new LinearLayout.LayoutParams(medSize, medSize));

        LinearLayout clockCol = new LinearLayout(this);
        clockCol.setOrientation(LinearLayout.VERTICAL);
        clockCol.setPadding(Ui.dp(this, 14), 0, Ui.dp(this, 8), 0);

        clockView = Ui.text(this, "", 28f, inkPrimary);
        clockView.setTypeface(Ui.SANS_BOLD);
        clockView.setPadding(0, 0, 0, 0);
        clockCol.addView(clockView);

        dateView = Ui.text(this, "Zoe OS Shell · Creative Intelligence", 12.5f, inkMuted);
        dateView.setPadding(0, Ui.dp(this, 2), 0, 0);
        clockCol.addView(dateView);
        heroRow.addView(clockCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        Button chatBtn = buildPillButton("Chat", ruby, Color.WHITE,
                v -> startActivity(new Intent(this, ConversationActivity.class)));
        heroRow.addView(chatBtn, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 44)));
        root.addView(heroRow);

        // 2. 9-Sister Honeycomb Quick Switcher (Synced across Chat, Vision & Shell)
        HorizontalScrollView sisterScroll = new HorizontalScrollView(this);
        sisterScroll.setHorizontalScrollBarEnabled(false);
        sisterRow = new LinearLayout(this);
        sisterRow.setOrientation(LinearLayout.HORIZONTAL);
        sisterScroll.addView(sisterRow);
        LinearLayout.LayoutParams sLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sLp.setMargins(0, 0, 0, Ui.dp(this, 14));
        root.addView(sisterScroll, sLp);

        // 3. Zoe Core Surfaces Strip
        LinearLayout quickRow = new LinearLayout(this);
        quickRow.setOrientation(LinearLayout.HORIZONTAL);
        quickRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams qLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qLp.setMargins(0, 0, 0, Ui.dp(this, 14));

        Button visionBtn = buildPillButton("Guided Vision", Color.parseColor("#0F766E"), Color.WHITE, v ->
                startActivity(new Intent(this, ZoeLiveActivity.class)
                        .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)
                        .putExtra(ZoeLiveActivity.EXTRA_GUIDED_VISION_MODE, true)));
        Button voiceBtn = buildPillButton("Talk to Zoe", Color.parseColor("#3B2F63"), Color.WHITE, v ->
                startActivity(new Intent(this, ZoeLiveActivity.class)
                        .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)));
        Button bodyBtn = buildPillButton("Zoe 3D", Color.parseColor("#9A6F22"), Color.WHITE, v ->
                startActivity(new Intent(this, ZoeBodyPresenceActivity.class)));
        bodyBtn.setId(R.id.home_open_body_btn);
        Button brainBtn = buildPillButton("3D Brain", Color.parseColor("#6D28D9"), Color.WHITE, v ->
                startActivity(new Intent(this, BrainObservatoryActivity.class)));

        addWeighted(quickRow, visionBtn, 4);
        addWeighted(quickRow, voiceBtn, 4);
        addWeighted(quickRow, bodyBtn, 4);
        addWeighted(quickRow, brainBtn, 0);
        root.addView(quickRow, qLp);

        LinearLayout ablationRow = new LinearLayout(this);
        ablationRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams abLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        abLp.setMargins(0, 0, 0, Ui.dp(this, 14));
        Button ablationBtn = buildPillButton("Ablation RE Lab", ruby, Color.WHITE, v ->
                startActivity(new Intent(this, AblationActivity.class)));
        ablationBtn.setId(R.id.home_open_ablation_btn);
        Button fieldglassBtn = buildPillButton("Fieldglass Video", Color.parseColor("#0F766E"), Color.WHITE, v ->
                startActivity(new Intent(this, FieldglassActivity.class)));
        fieldglassBtn.setId(R.id.home_open_fieldglass_btn);
        addWeighted(ablationRow, ablationBtn, 6);
        addWeighted(ablationRow, fieldglassBtn, 0);
        root.addView(ablationRow, abLp);

        LinearLayout tinyZoeRow = new LinearLayout(this);
        tinyZoeRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams tzLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tzLp.setMargins(0, 0, 0, Ui.dp(this, 14));
        Button tinyZoeBtn = buildPillButton("Tiny Zoe · Metacognition", Color.parseColor("#15616D"), Color.WHITE, v ->
                startActivity(new Intent(this, CellActivity.class)));
        tinyZoeBtn.setContentDescription("Open Tiny Zoe Unified Metacognition");
        addWeighted(tinyZoeRow, tinyZoeBtn, 0);
        root.addView(tinyZoeRow, tzLp);

        // 4. Unified Control Deck Card (Presets + Every Setting Unified Across All Screens)
        LinearLayout deckCard = buildCard(cardBg, borderCol);
        TextView deckTitle = Ui.text(this, "UNIFIED CONTROL DECK · APPLIES EVERYWHERE", 11.5f, gold);
        deckTitle.setTypeface(Ui.SANS_BOLD);
        deckTitle.setLetterSpacing(0.08f);
        deckTitle.setPadding(0, 0, 0, Ui.dp(this, 8));
        deckCard.addView(deckTitle);

        HorizontalScrollView presetScroll = new HorizontalScrollView(this);
        presetScroll.setHorizontalScrollBarEnabled(false);
        presetRow = new LinearLayout(this);
        presetRow.setOrientation(LinearLayout.HORIZONTAL);
        presetScroll.addView(presetRow);
        LinearLayout.LayoutParams pLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        pLp.setMargins(0, 0, 0, Ui.dp(this, 10));
        deckCard.addView(presetScroll, pLp);

        controlDeckGrid = new LinearLayout(this);
        controlDeckGrid.setOrientation(LinearLayout.VERTICAL);
        deckCard.addView(controlDeckGrid);

        hardwareLine = Ui.text(this, buildHardwareSummary(), 11.5f, inkMuted);
        hardwareLine.setPadding(0, Ui.dp(this, 8), 0, 0);
        deckCard.addView(hardwareLine);

        LinearLayout.LayoutParams deckLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        deckLp.setMargins(0, 0, 0, Ui.dp(this, 14));
        root.addView(deckCard, deckLp);

        // 5. Storage & Bit-Packed Optimizer + 64-Bit Crypto Silicon Bench Card
        LinearLayout storageCard = buildCard(cardBg, borderCol);
        TextView cardTitle = Ui.text(this, "STORAGE & CNSA 2.0 SHA-384/512 ENGINE", 11.5f, gold);
        cardTitle.setTypeface(Ui.SANS_BOLD);
        cardTitle.setLetterSpacing(0.08f);
        cardTitle.setPadding(0, 0, 0, Ui.dp(this, 6));
        storageCard.addView(cardTitle);

        storageHeadline = Ui.text(this, "Inspecting storage...", 17f, inkPrimary);
        storageHeadline.setTypeface(Ui.SANS_MEDIUM);
        storageHeadline.setPadding(0, 0, 0, Ui.dp(this, 4));
        storageCard.addView(storageHeadline);

        storageDetails = Ui.text(this, "ZOEZ2 SHA-384/SHA-512 lossless bit-packing ready.", 12.5f, inkMuted);
        storageDetails.setPadding(0, 0, 0, Ui.dp(this, 10));
        storageCard.addView(storageDetails);

        FrameLayout track = new FrameLayout(this);
        GradientDrawable trackBg = new GradientDrawable();
        trackBg.setColor(dark ? Color.parseColor("#242033") : Color.parseColor("#E9DEC8"));
        trackBg.setCornerRadius(Ui.dp(this, 6));
        track.setBackground(trackBg);
        storageBarFill = new View(this);
        GradientDrawable fillBg = new GradientDrawable();
        fillBg.setColor(Color.parseColor("#10B981"));
        fillBg.setCornerRadius(Ui.dp(this, 6));
        storageBarFill.setBackground(fillBg);
        track.addView(storageBarFill, new FrameLayout.LayoutParams(Ui.dp(this, 12), ViewGroup.LayoutParams.MATCH_PARENT));
        LinearLayout.LayoutParams trackLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 10));
        trackLp.setMargins(0, 0, 0, Ui.dp(this, 12));
        storageCard.addView(track, trackLp);

        optimizeFeedback = Ui.text(this, "", 12f, Color.parseColor("#34D399"));
        optimizeFeedback.setVisibility(View.GONE);
        optimizeFeedback.setPadding(0, 0, 0, Ui.dp(this, 10));
        storageCard.addView(optimizeFeedback);

        int subtleBtnBg = dark ? Color.parseColor("#262236") : Color.parseColor("#EAE0CD");
        LinearLayout optActions1 = new LinearLayout(this);
        optActions1.setOrientation(LinearLayout.HORIZONTAL);
        optimizeBtn = buildPillButton("Optimize Zoe", Color.parseColor("#047857"), Color.WHITE, v -> runOptimization());
        Button sysStorageBtn = buildPillButton("System Trash", subtleBtnBg, inkPrimary,
                v -> ZoeStorageOptimizer.openSystemStorageSettings(this));
        Button defaultHomeBtn = buildPillButton("Home Shell", subtleBtnBg, inkPrimary,
                v -> ZoeStorageOptimizer.openDefaultHomeSettings(this));
        addWeighted(optActions1, optimizeBtn, 4);
        addWeighted(optActions1, sysStorageBtn, 4);
        addWeighted(optActions1, defaultHomeBtn, 0);
        storageCard.addView(optActions1);

        LinearLayout optActions2 = new LinearLayout(this);
        optActions2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams oa2Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        oa2Lp.setMargins(0, Ui.dp(this, 6), 0, 0);
        cryptoBenchBtn = buildPillButton("SHA-512 Bench", Color.parseColor("#1D4ED8"), Color.WHITE,
                v -> runCryptoSiliconBench());
        Button displayBtn = buildPillButton("Display Hz", subtleBtnBg, inkPrimary,
                v -> openSystemIntent(Settings.ACTION_DISPLAY_SETTINGS));
        Button batteryBtn = buildPillButton("Battery", subtleBtnBg, inkPrimary,
                v -> openSystemIntent(Intent.ACTION_POWER_USAGE_SUMMARY));
        Button a11yOsBtn = buildPillButton("OS Access", subtleBtnBg, inkPrimary,
                v -> openSystemIntent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
        addWeighted(optActions2, cryptoBenchBtn, 4);
        addWeighted(optActions2, displayBtn, 4);
        addWeighted(optActions2, batteryBtn, 4);
        addWeighted(optActions2, a11yOsBtn, 0);
        storageCard.addView(optActions2, oa2Lp);

        LinearLayout.LayoutParams cardLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cardLp.setMargins(0, 0, 0, Ui.dp(this, 14));
        root.addView(storageCard, cardLp);

        // 6. Installed Apps Quick-Launch Deck
        LinearLayout appsCard = buildCard(cardBg, borderCol);
        TextView appsTitle = Ui.text(this, "INSTALLED APPS", 11.5f, gold);
        appsTitle.setTypeface(Ui.SANS_BOLD);
        appsTitle.setLetterSpacing(0.08f);
        appsTitle.setPadding(0, 0, 0, Ui.dp(this, 8));
        appsCard.addView(appsTitle);

        appFilterInput = new EditText(this);
        appFilterInput.setHint("Filter apps...");
        appFilterInput.setTextColor(inkPrimary);
        appFilterInput.setHintTextColor(inkMuted);
        appFilterInput.setSingleLine(true);
        appFilterInput.setTextSize(14f);
        appFilterInput.setPadding(Ui.dp(this, 12), Ui.dp(this, 10), Ui.dp(this, 12), Ui.dp(this, 10));
        GradientDrawable inputBg = new GradientDrawable();
        inputBg.setColor(dark ? Color.parseColor("#100E18") : Color.parseColor("#F5EDE0"));
        inputBg.setStroke(Ui.strokePx(this, 1f), borderCol);
        inputBg.setCornerRadius(Ui.dp(this, 12));
        appFilterInput.setBackground(inputBg);
        appFilterInput.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                renderFilteredApps(s == null ? "" : s.toString());
            }
            @Override public void afterTextChanged(Editable s) {}
        });
        LinearLayout.LayoutParams filterLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        filterLp.setMargins(0, 0, 0, Ui.dp(this, 10));
        appsCard.addView(appFilterInput, filterLp);

        appsContainer = new LinearLayout(this);
        appsContainer.setOrientation(LinearLayout.VERTICAL);
        appsCard.addView(appsContainer);

        root.addView(appsCard, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        setContentView(scroll);
        Ui.configureEdgeToEdge(this, root);
        refreshClock();
        renderSisterBar();
        renderControlDeck();
        refreshStorageAsync();
        loadInstalledAppsAsync();
    }

    @Override
    protected void onResume() {
        super.onResume();
        hwProfile = HardwareCapabilityProfile.detect(this);
        unified = ZoeUnifiedSettings.load(this);
        a11y = ExploreAccessibility.load(this);
        activeSisterKey = brain.getSelectedSisterKey();
        refreshClock();
        renderSisterBar();
        renderControlDeck();
        refreshStorageAsync();
    }

    @Override
    protected void onDestroy() {
        executor.shutdownNow();
        super.onDestroy();
    }

    private void renderSisterBar() {
        sisterRow.removeAllViews();
        boolean dark = Ui.isDark(this);
        int idleBg = dark ? Color.parseColor("#1E1B2B") : Color.parseColor("#EFE5D2");
        int idleInk = dark ? Color.parseColor("#E3DCEB") : Color.parseColor("#2A2430");
        for (SisterRegistry.SisterSpec spec : SisterRegistry.canonicalNineSisters()) {
            boolean selected = spec.key.equalsIgnoreCase(activeSisterKey);
            Button chip = buildPillButton(
                    spec.name + " · " + spec.coord,
                    selected ? spec.accentColorInt : idleBg,
                    selected ? Color.WHITE : idleInk,
                    v -> {
                        activeSisterKey = brain.setSelectedSisterKey(spec.key).key;
                        renderSisterBar();
                    });
            chip.setMinimumHeight(Ui.dp(this, 40));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
            lp.setMargins(0, 0, Ui.dp(this, 6), 0);
            sisterRow.addView(chip, lp);
        }
    }

    private void renderControlDeck() {
        boolean dark = Ui.isDark(this);
        int offBg = dark ? Color.parseColor("#231F31") : Color.parseColor("#EDE3D1");
        int offInk = dark ? Color.parseColor("#D8D1E2") : Color.parseColor("#26212C");
        int onBg = Color.parseColor("#0F766E");
        int presetOnBg = Color.parseColor("#B45309");

        presetRow.removeAllViews();
        ZoeUnifiedSettings.Preset[] presets = new ZoeUnifiedSettings.Preset[]{
                ZoeUnifiedSettings.Preset.STUDIO_BALANCED,
                ZoeUnifiedSettings.Preset.ULTRA_OFFLINE_SAVER,
                ZoeUnifiedSettings.Preset.CINEMA_GUIDED_VISION,
                ZoeUnifiedSettings.Preset.SENSORY_CALM
        };
        for (ZoeUnifiedSettings.Preset p : presets) {
            boolean active = unified.preset == p;
            Button pb = buildPillButton(p.label, active ? presetOnBg : offBg, active ? Color.WHITE : offInk, v -> {
                unified = ZoeUnifiedSettings.applyPreset(this, p);
                a11y = ExploreAccessibility.load(this);
                renderControlDeck();
            });
            pb.setMinimumHeight(Ui.dp(this, 40));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
            lp.setMargins(0, 0, Ui.dp(this, 6), 0);
            presetRow.addView(pb, lp);
        }

        controlDeckGrid.removeAllViews();
        addTogglePair(
                "Theme: " + Ui.themeLabel(this), dark, onBg, offBg, offInk,
                v -> { Ui.toggleDark(this); recreate(); },
                "Motion: " + (unified.reduceMotion ? "Calm" : "Full"), unified.reduceMotion, onBg, offBg, offInk,
                v -> updateUnified(unified.withReduceMotion(!unified.reduceMotion))
        );
        addTogglePair(
                "Gyro Horizon: " + (unified.gyroHorizonVisible ? "ON" : "OFF"), unified.gyroHorizonVisible, onBg, offBg, offInk,
                v -> updateUnified(unified.withGyroHorizonVisible(!unified.gyroHorizonVisible)),
                "Anti-Blur Gate: " + (unified.gyroAntiBlurEnabled ? "ON" : "OFF"), unified.gyroAntiBlurEnabled, onBg, offBg, offInk,
                v -> updateUnified(unified.withGyroAntiBlurEnabled(!unified.gyroAntiBlurEnabled))
        );
        addTogglePair(
                "Level Haptics: " + (unified.gyroLevelHapticsEnabled ? "ON" : "OFF"), unified.gyroLevelHapticsEnabled, onBg, offBg, offInk,
                v -> updateUnified(unified.withGyroLevelHapticsEnabled(!unified.gyroLevelHapticsEnabled)),
                "Vision Speed: " + unified.visionSpeedLabel(), unified.visionIntervalOverrideMs > 0L, onBg, offBg, offInk,
                v -> updateUnified(unified.cycleVisionIntervalOverride())
        );
        addTogglePair(
                "Voice: " + (unified.useNativeVoice ? "Zoe 44.1k" : "Kokoro/OS"), unified.useNativeVoice, onBg, offBg, offInk,
                v -> updateUnified(unified.withUseNativeVoice(!unified.useNativeVoice)),
                "Net: " + (unified.webGroundingEnabled ? "Web ON" : "Offline"), unified.webGroundingEnabled, onBg, offBg, offInk,
                v -> updateUnified(unified.withWebGroundingEnabled(!unified.webGroundingEnabled))
        );
        addTogglePair(
                "Clara Guard: " + (unified.claraSafetyEnabled ? "ON" : "OFF"), unified.claraSafetyEnabled, onBg, offBg, offInk,
                v -> updateUnified(unified.withClaraSafetyEnabled(!unified.claraSafetyEnabled)),
                "Access: " + a11y.shortBadge(), a11y.profile != ExploreAccessibility.Profile.STANDARD, onBg, offBg, offInk,
                v -> cycleAccessibilityProfile()
        );
        hardwareLine.setText(buildHardwareSummary());
    }

    private void addTogglePair(String leftLabel, boolean leftOn, int onBg, int offBg, int offInk, View.OnClickListener leftClick,
                               String rightLabel, boolean rightOn, int onBg2, int offBg2, int offInk2, View.OnClickListener rightClick) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        Button lBtn = buildPillButton(leftLabel, leftOn ? onBg : offBg, leftOn ? Color.WHITE : offInk, leftClick);
        Button rBtn = buildPillButton(rightLabel, rightOn ? onBg2 : offBg2, rightOn ? Color.WHITE : offInk2, rightClick);
        addWeighted(row, lBtn, 6);
        addWeighted(row, rBtn, 0);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, Ui.dp(this, 6));
        controlDeckGrid.addView(row, lp);
    }

    private void updateUnified(ZoeUnifiedSettings.Config next) {
        unified = next;
        ZoeUnifiedSettings.save(this, unified);
        renderControlDeck();
    }

    private void cycleAccessibilityProfile() {
        ExploreAccessibility.Profile next = switch (a11y.profile) {
            case STANDARD -> ExploreAccessibility.Profile.DEAF_HOH;
            case DEAF_HOH -> ExploreAccessibility.Profile.BLIND_LOW_VISION;
            case BLIND_LOW_VISION -> ExploreAccessibility.Profile.STANDARD;
        };
        a11y = ExploreAccessibility.Settings.forProfile(next, a11y.kidFriendly);
        ExploreAccessibility.save(this, a11y);
        renderControlDeck();
    }

    private String buildHardwareSummary() {
        long interval = unified.resolveVisionIntervalMs(hwProfile.targetVisionFrameIntervalMs);
        String aiBadge = hwProfile.snapshot.aiCoreDiagnosticSummary;
        if (aiBadge == null || aiBadge.isEmpty()) {
            aiBadge = hwProfile.snapshot.aiCoreAvailable
                    ? "AICore Ready (Gemini Nano)"
                    : "AICore Offline · Local: ML Kit + Stem";
        }
        return String.format(Locale.US,
                "Device: %d cores · %d MB RAM · Vision %dms · JPEG %d%% · %s",
                hwProfile.snapshot.cpuCores,
                hwProfile.snapshot.totalRamMb,
                interval,
                hwProfile.targetVisionJpegQuality,
                aiBadge);
    }

    private void openSystemIntent(String action) {
        try {
            startActivity(new Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException ignored) {
            try {
                startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (Throwable ignored2) {
            }
        }
    }

    private void refreshClock() {
        Date now = new Date();
        clockView.setText(new SimpleDateFormat("h:mm a", Locale.US).format(now));
        dateView.setText(new SimpleDateFormat("EEEE, MMM d", Locale.US).format(now) + " · Zoe OS Shell");
    }

    private void refreshStorageAsync() {
        executor.execute(() -> {
            ZoeStorageOptimizer.StorageMetrics metrics = ZoeStorageOptimizer.inspectDevice(this);
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) {
                    bindStorageMetrics(metrics);
                }
            });
        });
    }

    private void runOptimization() {
        optimizeBtn.setEnabled(false);
        optimizeBtn.setText("Optimizing...");
        executor.execute(() -> {
            ZoeStorageOptimizer.OptimizationReport report = ZoeStorageOptimizer.optimizeZoeStorage(this);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                optimizeBtn.setEnabled(true);
                optimizeBtn.setText("Optimize Zoe");
                bindStorageMetrics(report.after);
                optimizeFeedback.setText(report.summaryLine());
                optimizeFeedback.setVisibility(View.VISIBLE);
            });
        });
    }

    private void runCryptoSiliconBench() {
        cryptoBenchBtn.setEnabled(false);
        cryptoBenchBtn.setText("Benching...");
        executor.execute(() -> {
            ZoeStorageOptimizer.CryptoBenchResult res = ZoeStorageOptimizer.benchmark64BitCrypto(16);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                cryptoBenchBtn.setEnabled(true);
                cryptoBenchBtn.setText("SHA-512 Bench");
                optimizeFeedback.setText(res.formatSummary());
                optimizeFeedback.setVisibility(View.VISIBLE);
            });
        });
    }

    private void bindStorageMetrics(ZoeStorageOptimizer.StorageMetrics m) {
        storageHeadline.setText(m.buildHeadline());
        storageDetails.setText(m.buildDetailLine());
        int fillColor = switch (m.tier) {
            case CRITICAL, LOW -> Color.parseColor("#F43F5E");
            case MODERATE -> Color.parseColor("#E5A93C");
            case HEALTHY -> Color.parseColor("#10B981");
        };
        GradientDrawable fillBg = new GradientDrawable();
        fillBg.setColor(fillColor);
        fillBg.setCornerRadius(Ui.dp(this, 6));
        storageBarFill.setBackground(fillBg);
        storageBarFill.post(() -> {
            View parent = (View) storageBarFill.getParent();
            if (parent != null && parent.getWidth() > 0) {
                int w = Math.max(Ui.dp(this, 8), (parent.getWidth() * m.usedPercent) / 100);
                ViewGroup.LayoutParams lp = storageBarFill.getLayoutParams();
                lp.width = w;
                storageBarFill.setLayoutParams(lp);
            }
        });
    }

    private void loadInstalledAppsAsync() {
        executor.execute(() -> {
            PackageManager pm = getPackageManager();
            Intent query = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> resolved = pm.queryIntentActivities(query, 0);
            List<AppEntry> loaded = new ArrayList<>();
            if (resolved != null) {
                for (ResolveInfo ri : resolved) {
                    if (ri.activityInfo == null) continue;
                    String pkg = ri.activityInfo.packageName;
                    if (getPackageName().equals(pkg)) continue;
                    CharSequence lbl = ri.loadLabel(pm);
                    String name = lbl == null ? pkg : lbl.toString().trim();
                    loaded.add(new AppEntry(name.isEmpty() ? pkg : name, pkg));
                }
            }
            Collections.sort(loaded, Comparator.comparing(a -> a.label.toLowerCase(Locale.US)));
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                installedApps.clear();
                installedApps.addAll(loaded);
                String q = appFilterInput.getText() == null ? "" : appFilterInput.getText().toString();
                renderFilteredApps(q);
            });
        });
    }

    private void renderFilteredApps(String query) {
        appsContainer.removeAllViews();
        String needle = query == null ? "" : query.trim().toLowerCase(Locale.US);
        boolean dark = Ui.isDark(this);
        int rowInk = dark ? Color.parseColor("#F1ECF7") : Color.parseColor("#1C1820");
        int rowSub = dark ? Color.parseColor("#8F87A1") : Color.parseColor("#6A6170");
        int shown = 0;

        for (AppEntry app : installedApps) {
            if (!needle.isEmpty()
                    && !app.label.toLowerCase(Locale.US).contains(needle)
                    && !app.packageName.toLowerCase(Locale.US).contains(needle)) {
                continue;
            }
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setMinimumHeight(Ui.dp(this, 48));
            row.setPadding(Ui.dp(this, 8), Ui.dp(this, 8), Ui.dp(this, 8), Ui.dp(this, 8));

            LinearLayout textCol = new LinearLayout(this);
            textCol.setOrientation(LinearLayout.VERTICAL);
            TextView title = Ui.text(this, app.label, 14.5f, rowInk);
            title.setTypeface(Ui.SANS_MEDIUM);
            title.setPadding(0, 0, 0, 0);
            textCol.addView(title);
            TextView pkg = Ui.text(this, app.packageName, 11f, rowSub);
            pkg.setPadding(0, 0, 0, 0);
            textCol.addView(pkg);
            row.addView(textCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

            TextView arrow = Ui.text(this, "›", 18f, rowSub);
            arrow.setPadding(Ui.dp(this, 8), 0, Ui.dp(this, 4), 0);
            row.addView(arrow);

            row.setOnClickListener(v -> launchApp(app));
            appsContainer.addView(row);

            if (++shown >= 40) {
                break;
            }
        }
        if (shown == 0) {
            TextView empty = Ui.text(this, "No matching apps found.", 13f, rowSub);
            empty.setPadding(Ui.dp(this, 4), Ui.dp(this, 8), Ui.dp(this, 4), Ui.dp(this, 8));
            appsContainer.addView(empty);
        }
    }

    private void launchApp(AppEntry app) {
        try {
            Intent launch = getPackageManager().getLaunchIntentForPackage(app.packageName);
            if (launch != null) {
                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(launch);
            }
        } catch (Throwable ignored) {
        }
    }

    private LinearLayout buildCard(int bgColor, int strokeColor) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), Ui.dp(this, 14));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setStroke(Ui.strokePx(this, 1f), strokeColor);
        bg.setCornerRadius(Ui.dp(this, 18));
        card.setBackground(bg);
        return card;
    }

    private Button buildPillButton(String label, int bgColor, int textColor, View.OnClickListener onClick) {
        Button btn = new Button(this);
        btn.setText(label);
        btn.setAllCaps(false);
        btn.setTextSize(12.2f);
        btn.setTextColor(textColor);
        btn.setTypeface(Ui.SANS_MEDIUM);
        btn.setMinimumHeight(Ui.dp(this, 46));
        btn.setPadding(Ui.dp(this, 10), Ui.dp(this, 6), Ui.dp(this, 10), Ui.dp(this, 6));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 20));
        btn.setBackground(bg);
        btn.setOnClickListener(onClick);
        return btn;
    }

    private void addWeighted(LinearLayout row, View child, int endMarginDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, Ui.dp(this, 46), 1f);
        if (endMarginDp > 0) {
            lp.setMargins(0, 0, Ui.dp(this, endMarginDp), 0);
        }
        row.addView(child, lp);
    }
}
