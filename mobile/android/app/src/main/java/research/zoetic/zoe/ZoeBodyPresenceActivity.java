package research.zoetic.zoe;

import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.annotation.Nullable;

import java.util.ArrayList;
import java.util.List;

/**
 * Dedicated Offline Zoe v4 Living Presence Atelier Activity.
 *
 * Styled with restrained Paris/Florence editorial elegance (Nocturnal Velvet / Archival Vellum,
 * burnished champagne-gold hairlines, 85 mm Face / 50 mm Full optics presets, 6 anatomical/couture
 * stratum modes, 1-tap Live Vision handoff, and non-clinical constitutional framing).
 */
public final class ZoeBodyPresenceActivity extends ComponentActivity {
    static final String EXTRA_START_MODE = "zoe_body_start_mode";
    static final String EXTRA_START_CAM = "zoe_body_start_cam";
    static final String EXTRA_START_FOCAL = "zoe_body_start_focal";
    static final String EXTRA_START_BACKDROP = "zoe_body_start_backdrop";

    private static final String[][] STRATUM_MODES = {
            {"living", "Living"},
            {"marble", "Marble"},
            {"split", "Da Vinci Split"},
            {"ecorche", "Ecorche"},
            {"skeleton", "Osteology"},
            {"bronze", "Bronze"}
    };

    private ZoeBodyPresenceWebView presenceView;
    private LinearLayout rootLayout;
    private LinearLayout topBar;
    private LinearLayout bottomDeck;
    private View hairlineDivider;
    private TextView titleView;
    private TextView subtitleView;
    private TextView footerView;
    private Button backdropBtn;
    private Button liveBtn;
    private Button focal85Btn;
    private Button focal50Btn;
    private final List<Button> modeButtons = new ArrayList<>();

    private String currentMode = "living";
    private String currentCam = "portrait";
    private int currentFocalMm = ZoePresenceState.FOCAL_FACE_MM;
    private String currentBackdrop = ZoePresenceState.BACKDROP_STUDIO;
    private String activeSisterKey = "zoe";

    @Override
    protected void onCreate(@Nullable Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        ZoeBrainEngine brain = new ZoeBrainEngine(this);
        activeSisterKey = brain.getSelectedSisterKey();

        Intent launch = getIntent();
        boolean defaultDark = Ui.isDark(this);
        currentBackdrop = defaultDark ? ZoePresenceState.BACKDROP_STUDIO : ZoePresenceState.BACKDROP_VELLUM;
        if (launch != null) {
            String m = launch.getStringExtra(EXTRA_START_MODE);
            if (m != null && !m.trim().isEmpty()) {
                currentMode = ZoeBodyPresenceWebView.sanitizeMode(m);
            }
            String c = launch.getStringExtra(EXTRA_START_CAM);
            if (c != null && !c.trim().isEmpty()) {
                currentCam = ZoeBodyPresenceWebView.sanitizeCam(c);
            }
            int f = launch.getIntExtra(EXTRA_START_FOCAL, -1);
            if (f == ZoePresenceState.FOCAL_FULL_MM || f == ZoePresenceState.FOCAL_FACE_MM) {
                currentFocalMm = f;
            } else {
                currentFocalMm = ("full".equals(currentCam) || "torso".equals(currentCam) || "back".equals(currentCam))
                        ? ZoePresenceState.FOCAL_FULL_MM
                        : ZoePresenceState.FOCAL_FACE_MM;
            }
            String b = launch.getStringExtra(EXTRA_START_BACKDROP);
            if (b != null && !b.trim().isEmpty()) {
                String sanitized = ZoePresenceState.sanitizeBackdropMode(b);
                if (!ZoePresenceState.BACKDROP_TRANSPARENT.equals(sanitized)) {
                    currentBackdrop = sanitized;
                }
            }
        }

        rootLayout = Ui.vertical(this);

        // Top Atelier Bar
        topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(Ui.dp(this, 10), Ui.dp(this, 8), Ui.dp(this, 10), Ui.dp(this, 8));

        Button backBtn = Ui.tonalIconButton(this, "←", "Return to Zoe", v -> finish());
        LinearLayout.LayoutParams backLp = new LinearLayout.LayoutParams(Ui.dp(this, 48), Ui.dp(this, 48));
        backLp.setMargins(0, 0, Ui.dp(this, 8), 0);
        topBar.addView(backBtn, backLp);

        LinearLayout titleCol = Ui.vertical(this);
        titleView = Ui.text(this, "Zoe · Living Presence", 18f, Ui.TEXT);
        titleView.setTypeface(Ui.SERIF_DISPLAY);
        titleView.setMaxLines(1);
        titleView.setEllipsize(TextUtils.TruncateAt.END);
        titleView.setPadding(0, 0, 0, 0);
        titleCol.addView(titleView);

        subtitleView = Ui.text(this, "NuClide Atelier · Creative Intelligence", 11.5f, Ui.MUTED);
        subtitleView.setMaxLines(1);
        subtitleView.setEllipsize(TextUtils.TruncateAt.END);
        subtitleView.setPadding(0, 0, 0, 0);
        titleCol.addView(subtitleView);
        topBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        backdropBtn = atelierPill(this, "", v -> toggleBackdrop());
        LinearLayout.LayoutParams bdLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
        bdLp.setMargins(Ui.dp(this, 4), 0, Ui.dp(this, 6), 0);
        topBar.addView(backdropBtn, bdLp);

        liveBtn = atelierPill(this, "Live", v -> openShowHerTheWorldLive());
        liveBtn.setContentDescription("Open Live Guided Vision with Zoe 3D");
        LinearLayout.LayoutParams liveLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
        liveLp.setMargins(0, 0, Ui.dp(this, 4), 0);
        topBar.addView(liveBtn, liveLp);

        ImageView homeGem = Ui.gemHomeButton(this, 26, () -> Ui.goHome(this));
        topBar.addView(homeGem, new LinearLayout.LayoutParams(Ui.dp(this, 44), Ui.dp(this, 44)));
        rootLayout.addView(topBar);

        // Central WebGL2 Living Presence Stage
        presenceView = new ZoeBodyPresenceWebView(this, false);
        presenceView.setListener(new ZoeBodyPresenceWebView.Listener() {
            @Override
            public void onPresencePageReady() {
                pushCurrentPresenceState();
            }
        });
        rootLayout.addView(presenceView, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Subtle Champagne-Gold Hairline Divider
        hairlineDivider = new View(this);
        rootLayout.addView(hairlineDivider, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.strokePx(this, 0.8f)));

        // Bottom Editorial Control Deck
        bottomDeck = Ui.vertical(this);
        bottomDeck.setPadding(Ui.dp(this, 14), Ui.dp(this, 10), Ui.dp(this, 14), Ui.dp(this, 12));

        // Focal Optics Row: 85 mm Face | 50 mm Full
        LinearLayout focalRow = new LinearLayout(this);
        focalRow.setOrientation(LinearLayout.HORIZONTAL);
        focalRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams focalRowLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        focalRowLp.setMargins(0, 0, 0, Ui.dp(this, 8));

        focal85Btn = atelierPill(this, "85 mm · Face", v -> selectFocalPreset(ZoePresenceState.FOCAL_FACE_MM, "portrait"));
        focal50Btn = atelierPill(this, "50 mm · Full", v -> selectFocalPreset(ZoePresenceState.FOCAL_FULL_MM, "full"));
        LinearLayout.LayoutParams f85Lp = new LinearLayout.LayoutParams(0, Ui.dp(this, 42), 1f);
        f85Lp.setMargins(0, 0, Ui.dp(this, 6), 0);
        LinearLayout.LayoutParams f50Lp = new LinearLayout.LayoutParams(0, Ui.dp(this, 42), 1f);
        focalRow.addView(focal85Btn, f85Lp);
        focalRow.addView(focal50Btn, f50Lp);
        bottomDeck.addView(focalRow, focalRowLp);

        // Stratum Mode Rail
        HorizontalScrollView modeScroll = new HorizontalScrollView(this);
        modeScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout modeRow = new LinearLayout(this);
        modeRow.setOrientation(LinearLayout.HORIZONTAL);
        for (String[] entry : STRATUM_MODES) {
            final String modeKey = entry[0];
            Button btn = atelierPill(this, entry[1], v -> selectMode(modeKey));
            btn.setTag(modeKey);
            LinearLayout.LayoutParams mlp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(this, 40));
            mlp.setMargins(0, 0, Ui.dp(this, 6), 0);
            modeRow.addView(btn, mlp);
            modeButtons.add(btn);
        }
        modeScroll.addView(modeRow);
        LinearLayout.LayoutParams msLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        msLp.setMargins(0, 0, 0, Ui.dp(this, 8));
        bottomDeck.addView(modeScroll, msLp);

        footerView = Ui.text(
                this,
                "Commercial Atelier · T5/M3 Modular · Advisory Only",
                10.5f,
                Ui.MUTED);
        footerView.setGravity(Gravity.CENTER);
        footerView.setPadding(0, 0, 0, 0);
        bottomDeck.addView(footerView);

        rootLayout.addView(bottomDeck);
        setContentView(rootLayout);
        Ui.configureEdgeToEdge(this, rootLayout);

        applyAtelierTheme();
        presenceView.loadPresence(currentMode, currentCam, currentFocalMm, currentBackdrop, true, true);
        pushCurrentPresenceState();
    }

    private void toggleBackdrop() {
        currentBackdrop = ZoePresenceState.BACKDROP_VELLUM.equals(currentBackdrop)
                ? ZoePresenceState.BACKDROP_STUDIO
                : ZoePresenceState.BACKDROP_VELLUM;
        applyAtelierTheme();
        presenceView.setBackdropMode(currentBackdrop);
        pushCurrentPresenceState();
    }

    private void selectFocalPreset(int focalMm, String camPreset) {
        currentFocalMm = ZoePresenceState.sanitizeFocalLengthMm(focalMm);
        currentCam = ZoeBodyPresenceWebView.sanitizeCam(camPreset);
        applyAtelierTheme();
        presenceView.setFocalLengthMm(currentFocalMm);
        presenceView.setCameraPreset(currentCam, false);
        pushCurrentPresenceState();
    }

    private void selectMode(String modeKey) {
        currentMode = ZoeBodyPresenceWebView.sanitizeMode(modeKey);
        applyAtelierTheme();
        presenceView.setMode(currentMode);
    }

    private void openShowHerTheWorldLive() {
        Intent live = new Intent(this, ZoeLiveActivity.class)
                .putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)
                .putExtra(ZoeLiveActivity.EXTRA_GUIDED_VISION_MODE, true)
                .putExtra(ZoeLiveActivity.EXTRA_SHOW_WORLD_MODE, true);
        startActivity(live);
    }

    private void pushCurrentPresenceState() {
        if (presenceView == null) return;
        ZoePresenceState state = new ZoePresenceState.Builder()
                .setActiveSisterKey(activeSisterKey)
                .setBackdropMode(currentBackdrop)
                .setFocalLengthMm(currentFocalMm)
                .setPresenceMode(true)
                .setEmotion("calm")
                .setSmileWeight(0.25f)
                .setBreathRateHz(0.23f)
                .build();
        presenceView.pushPresenceState(state);
    }

    private void applyAtelierTheme() {
        boolean vellum = ZoePresenceState.BACKDROP_VELLUM.equals(currentBackdrop);
        int canvas = vellum ? Color.parseColor("#F6EFE2") : Color.parseColor("#0C0911");
        int deckBg = vellum ? Color.parseColor("#FBF7EF") : Color.parseColor("#140D16");
        int wellBg = vellum ? Color.parseColor("#EFE5D3") : Color.parseColor("#211626");
        int inkPrimary = vellum ? Color.parseColor("#1D1318") : Color.parseColor("#FAF3F5");
        int inkMuted = vellum ? Color.parseColor("#76626B") : Color.parseColor("#A48F98");
        int gold = vellum ? Color.parseColor("#B88A2E") : Color.parseColor("#E8C059");
        int activeFill = vellum ? Color.parseColor("#1D1318") : Color.parseColor("#E8C059");
        int activeInk = vellum ? Color.parseColor("#FBF7EF") : Color.parseColor("#11070E");
        int hairline = Ui.withAlpha(gold, vellum ? 115 : 85);

        rootLayout.setBackgroundColor(canvas);
        topBar.setBackgroundColor(deckBg);
        bottomDeck.setBackgroundColor(deckBg);
        hairlineDivider.setBackgroundColor(hairline);

        titleView.setTextColor(inkPrimary);
        subtitleView.setTextColor(inkMuted);
        footerView.setTextColor(inkMuted);

        backdropBtn.setText(vellum ? "Velvet" : "Vellum");
        stylePill(backdropBtn, false, wellBg, hairline, inkPrimary, activeFill, activeInk, gold);
        stylePill(liveBtn, false, wellBg, hairline, gold, activeFill, activeInk, gold);
        stylePill(focal85Btn, currentFocalMm == ZoePresenceState.FOCAL_FACE_MM,
                wellBg, hairline, inkPrimary, activeFill, activeInk, gold);
        stylePill(focal50Btn, currentFocalMm == ZoePresenceState.FOCAL_FULL_MM,
                wellBg, hairline, inkPrimary, activeFill, activeInk, gold);

        for (Button btn : modeButtons) {
            String key = String.valueOf(btn.getTag());
            boolean selected = key.equals(currentMode);
            stylePill(btn, selected, wellBg, hairline, inkPrimary, activeFill, activeInk, gold);
        }
    }

    private static Button atelierPill(
            ComponentActivity ctx, String label, View.OnClickListener listener) {
        Button b = new Button(ctx);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(12.5f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setMaxLines(1);
        b.setEllipsize(TextUtils.TruncateAt.END);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setMinHeight(0);
        b.setMinimumHeight(0);
        b.setPadding(Ui.dp(ctx, 13), Ui.dp(ctx, 6), Ui.dp(ctx, 13), Ui.dp(ctx, 6));
        b.setStateListAnimator(null);
        Ui.attachPressSpring(b);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private void stylePill(
            Button b, boolean selected, int idleFill, int hairline, int idleInk,
            int activeFill, int activeInk, int ripple) {
        b.setTextColor(selected ? activeInk : idleInk);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(selected ? activeFill : idleFill);
        bg.setStroke(Ui.strokePx(this, 0.9f), selected ? activeFill : hairline);
        bg.setCornerRadius(Ui.dp(this, 20));
        b.setBackground(bg);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (presenceView != null) {
            presenceView.onHostResume();
        }
    }

    @Override
    protected void onPause() {
        if (presenceView != null) {
            presenceView.onHostPause();
        }
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (presenceView != null) {
            presenceView.destroy();
            presenceView = null;
        }
        super.onDestroy();
    }
}
