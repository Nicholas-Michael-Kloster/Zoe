package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Zoe Home Hero & Gilded Medallion Crest (v1.0.0).
 *
 * Renders Zoe's gilded portrait medallion ({@code R.drawable.zoe_official_portrait}),
 * the {@code "Hi, I'm Zoe"} serif greeting, the {@code "v1.0.0 · 9 Sisters"} badge, the interactive
 * Dorothy 3D Brain centerpiece card (decoded asynchronously with bounded {@code inSampleSize}),
 * and 1-tap launch cards for Live Guided Vision, 9-Sister Voice Chat, and Look & Read.
 */
final class HomeHeroView extends LinearLayout {
    private static final int MAX_HERO_WIDTH_PX = 720;
    private static final ExecutorService HERO_DECODE_EXECUTOR = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "zoe-hero-decode");
        t.setDaemon(true);
        return t;
    });

    HomeHeroView(
            MainActivity host,
            Runnable onOpenChat,
            Runnable onOpenLiveVision,
            Runnable onOpenLookAndRead,
            Runnable onOpenBrain,
            Runnable onAskBrain,
            Runnable onOpenBrainMedia) {
        this(host, onOpenChat, onOpenLiveVision, onOpenLookAndRead, onOpenBrain, onAskBrain, onOpenBrainMedia, null);
    }

    HomeHeroView(
            MainActivity host,
            Runnable onOpenChat,
            Runnable onOpenLiveVision,
            Runnable onOpenLookAndRead,
            Runnable onOpenBrain,
            Runnable onAskBrain,
            Runnable onOpenBrainMedia,
            Runnable onOpenBodyPresence) {
        super(host);
        setOrientation(VERTICAL);
        setBackgroundColor(Color.TRANSPARENT);

        // 1. Greeting Header: Zoe Official Painting Medallion + "Hi, I'm Zoe" + v1.0.0 badge
        LinearLayout greetRow = new LinearLayout(host);
        greetRow.setOrientation(HORIZONTAL);
        greetRow.setGravity(Gravity.CENTER_VERTICAL);
        greetRow.setPadding(Ui.dp(host, 20), Ui.dp(host, 8), Ui.dp(host, 20), Ui.dp(host, 10));

        ZoeCrestView portraitMedallion = new ZoeCrestView(host);
        portraitMedallion.setId(R.id.home_crest_view);
        portraitMedallion.setClickable(true);
        portraitMedallion.setFocusable(true);
        portraitMedallion.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        portraitMedallion.setContentDescription("Official painting of Zoe");
        Ui.attachPressSpring(portraitMedallion);
        portraitMedallion.setOnClickListener(Ui.withHaptic(v -> {
            if (onOpenChat != null) {
                onOpenChat.run();
            }
        }));

        LinearLayout.LayoutParams crestLp = new LinearLayout.LayoutParams(Ui.dp(host, 60), Ui.dp(host, 60));
        crestLp.setMargins(0, 0, Ui.dp(host, 12), 0);
        greetRow.addView(portraitMedallion, crestLp);

        LinearLayout greetCol = Ui.vertical(host);
        greetCol.setBackgroundColor(Color.TRANSPARENT);

        TextView greeting = Ui.text(host, "Hi, I'm Zoe", 27f, Ui.TEXT);
        greeting.setTypeface(Ui.SERIF_DISPLAY);
        greeting.setLetterSpacing(-0.015f);
        greeting.setPadding(0, 0, 0, 0);
        greeting.setContentDescription("Hi, I'm Zoe");
        Ui.applyGeminiGreetingShader(greeting);
        greetCol.addView(greeting);

        TextView versionBadge = Ui.badge(host, "v1.0.0 · 9 Sisters", Ui.RUBY);
        versionBadge.setId(R.id.home_version_badge);
        LinearLayout.LayoutParams vbLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        vbLp.setMargins(0, Ui.dp(host, 4), 0, 0);
        greetCol.addView(versionBadge, vbLp);

        greetRow.addView(greetCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f));
        addView(greetRow);

        // 2. Centerpiece: Dorothy 3D Brain Observatory Card
        LinearLayout brainCard = buildDorothyCenterpieceCard(host, onOpenBrain, onAskBrain, onOpenBrainMedia);
        LinearLayout.LayoutParams cardLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cardLp.setMargins(Ui.dp(host, 16), Ui.dp(host, 2), Ui.dp(host, 16), Ui.dp(host, 10));
        addView(brainCard, cardLp);

        // 3. Clean 1-Tap Access Cards (Live Guided Vision · 9-Sister Voice Chat · Zoe 3D · Look & Read)
        LinearLayout quickCards = new LinearLayout(host);
        quickCards.setId(R.id.home_quick_cards);
        quickCards.setOrientation(HORIZONTAL);
        quickCards.setBaselineAligned(false);
        LinearLayout.LayoutParams qcLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qcLp.setMargins(Ui.dp(host, 16), 0, Ui.dp(host, 16), Ui.dp(host, 12));

        quickCards.addView(buildLaunchTile(host, "Live Vision", "Camera + AEC", Ui.RUBY,
                "Open Live Guided Vision call", onOpenLiveVision), tileLp(host, 0, 4));
        quickCards.addView(buildLaunchTile(host, "9 Sisters", "Voice + Chat", Ui.CYAN,
                "Open 9-Sister Voice Chat", onOpenChat), tileLp(host, 1, 4));
        LinearLayout bodyTile = buildLaunchTile(host, "Zoe 3D", "Living Atelier", Ui.GOLD,
                "Open Zoe 3D Living Presence", onOpenBodyPresence != null ? onOpenBodyPresence : host::openBodyPresence);
        bodyTile.setId(R.id.home_open_body_btn);
        quickCards.addView(bodyTile, tileLp(host, 2, 4));
        quickCards.addView(buildLaunchTile(host, "Look & Read", "Photo + OCR", Ui.GREEN,
                "Look and read with Guided Vision", onOpenLookAndRead), tileLp(host, 3, 4));
        addView(quickCards, qcLp);
    }

    private static LinearLayout.LayoutParams tileLp(Context ctx, int idx, int total) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1.0f);
        lp.setMargins(idx == 0 ? 0 : Ui.dp(ctx, 3), 0, idx == total - 1 ? 0 : Ui.dp(ctx, 3), 0);
        return lp;
    }

    private static LinearLayout buildLaunchTile(
            Context ctx,
            String title,
            String subtitle,
            int accentToken,
            String contentDesc,
            Runnable onClick) {
        int accent = Ui.resolveColor(ctx, accentToken);
        LinearLayout tile = Ui.vertical(ctx);
        tile.setPadding(Ui.dp(ctx, 12), Ui.dp(ctx, 12), Ui.dp(ctx, 12), Ui.dp(ctx, 12));
        tile.setMinimumHeight(Ui.dp(ctx, 68));
        tile.setBackground(Ui.outlinedPillDrawable(ctx, Ui.panelColor(ctx), Ui.withAlpha(accent, 145), accent, 18));
        tile.setClickable(true);
        tile.setFocusable(true);
        tile.setContentDescription(contentDesc);
        Ui.attachPressSpring(tile);
        tile.setOnClickListener(Ui.withHaptic(v -> {
            if (onClick != null) {
                onClick.run();
            }
        }));

        TextView titleTv = Ui.text(ctx, title, 14f, Ui.TEXT);
        titleTv.setTypeface(Ui.SANS_MEDIUM);
        titleTv.setTextColor(accent);
        titleTv.setMaxLines(1);
        titleTv.setEllipsize(TextUtils.TruncateAt.END);
        titleTv.setPadding(0, 0, 0, 0);
        tile.addView(titleTv);

        TextView subTv = Ui.text(ctx, subtitle, 11.5f, Ui.MUTED);
        subTv.setMaxLines(1);
        subTv.setEllipsize(TextUtils.TruncateAt.END);
        subTv.setPadding(0, Ui.dp(ctx, 2), 0, 0);
        tile.addView(subTv);
        return tile;
    }

    private static LinearLayout buildDorothyCenterpieceCard(
            MainActivity activity,
            Runnable onOpenBrain,
            Runnable onAskBrain,
            Runnable onOpenBrainMedia) {
        LinearLayout card = Ui.vertical(activity);
        card.setId(R.id.home_dorothy_centerpiece);
        boolean dark = Ui.isDark(activity);
        int cardBgColor = Ui.panelColor(activity);
        int goldColor = Ui.resolveColor(activity, Ui.GOLD);
        int tealColor = Ui.resolveColor(activity, Ui.CYAN);
        int emeraldColor = Ui.resolveColor(activity, Ui.GREEN);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setColor(cardBgColor);
        cardBg.setCornerRadius(Ui.dp(activity, 26));
        cardBg.setStroke(Ui.strokePx(activity, 1.1f), Ui.withAlpha(goldColor, dark ? 140 : 165));
        card.setBackground(cardBg);
        card.setElevation(Ui.dp(activity, 8));
        card.setClipToOutline(true);
        card.setOutlineProvider(new ViewOutlineProvider() {
            @Override
            public void getOutline(View view, Outline outline) {
                outline.setRoundRect(0, 0, view.getWidth(), view.getHeight(), Ui.dp(activity, 26));
            }
        });

        FrameLayout mediaFrame = new FrameLayout(activity);
        mediaFrame.setBackgroundColor(Color.rgb(17, 7, 14));
        mediaFrame.setClickable(true);
        mediaFrame.setFocusable(true);
        mediaFrame.setContentDescription("Open Dorothy 3D Brain Observatory");
        mediaFrame.setOnClickListener(Ui.withHaptic(v -> {
            if (onOpenBrain != null) {
                onOpenBrain.run();
            }
        }));

        ImageView heroImg = new ImageView(activity);
        heroImg.setScaleType(ImageView.ScaleType.CENTER_CROP);
        final Context appCtx = activity.getApplicationContext();
        HERO_DECODE_EXECUTOR.execute(() -> {
            Bitmap bmp = loadAssetBitmapBounded(appCtx, "dorothy_brain_observatory/previews/hero_brain_card.jpg", MAX_HERO_WIDTH_PX);
            if (bmp == null) {
                bmp = loadAssetBitmapBounded(appCtx, "dorothy_brain_observatory/previews/01_hero_tissue.jpg", MAX_HERO_WIDTH_PX);
            }
            final Bitmap finalBmp = bmp;
            heroImg.post(() -> {
                if (activity.isFinishing() || activity.isDestroyed()) {
                    return;
                }
                if (finalBmp != null) {
                    heroImg.setImageBitmap(finalBmp);
                } else {
                    heroImg.setImageResource(R.drawable.zoe_official_portrait);
                }
            });
        });
        int heroHeightDp = activity.getResources().getConfiguration().screenWidthDp >= 600 ? 240 : 196;
        mediaFrame.addView(heroImg, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(activity, heroHeightDp)));

        View scrim = new View(activity);
        GradientDrawable scrimBg = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{Color.argb(0, 17, 7, 14), Color.argb(65, 17, 7, 14), Color.argb(235, 17, 7, 14)});
        scrim.setBackground(scrimBg);
        mediaFrame.addView(scrim, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(activity, heroHeightDp)));

        LinearLayout heroText = Ui.vertical(activity);
        heroText.setBackgroundColor(Color.TRANSPARENT);
        heroText.setPadding(Ui.dp(activity, 16), 0, Ui.dp(activity, 16), Ui.dp(activity, 10));
        TextView heroTitle = Ui.text(activity, "Dorothy 3D Brain", 22f, Ui.TEXT);
        heroTitle.setTextColor(Color.rgb(232, 192, 89));
        heroTitle.setTypeface(Ui.SERIF_BOLD);
        heroTitle.setPadding(0, 0, 0, 0);
        heroText.addView(heroTitle);

        FrameLayout.LayoutParams htLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM);
        mediaFrame.addView(heroText, htLp);
        card.addView(mediaFrame);

        LinearLayout actions = Ui.vertical(activity);
        actions.setBackgroundColor(cardBgColor);
        actions.setPadding(Ui.dp(activity, 14), Ui.dp(activity, 10), Ui.dp(activity, 14), Ui.dp(activity, 14));

        Button openBrainBtn = new Button(activity);
        openBrainBtn.setId(R.id.home_open_brain_btn);
        openBrainBtn.setText("Explore Dorothy 3D Brain");
        openBrainBtn.setAllCaps(false);
        openBrainBtn.setTextSize(15.5f);
        openBrainBtn.setTypeface(Ui.SANS_BOLD);
        openBrainBtn.setTextColor(Color.rgb(29, 19, 24));
        openBrainBtn.setMinHeight(Ui.dp(activity, 48));
        openBrainBtn.setMinimumHeight(Ui.dp(activity, 48));
        GradientDrawable goldBtnBg = new GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                new int[]{Color.rgb(232, 192, 89), Color.rgb(212, 162, 58)});
        goldBtnBg.setCornerRadius(Ui.dp(activity, 24));
        openBrainBtn.setBackground(goldBtnBg);
        openBrainBtn.setStateListAnimator(null);
        Ui.attachPressSpring(openBrainBtn);
        openBrainBtn.setOnClickListener(Ui.withHaptic(v -> {
            if (onOpenBrain != null) {
                onOpenBrain.run();
            }
        }));
        actions.addView(openBrainBtn, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout subRow = new LinearLayout(activity);
        subRow.setOrientation(HORIZONTAL);
        LinearLayout.LayoutParams subRowLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        subRowLp.setMargins(0, Ui.dp(activity, 8), 0, 0);

        Button askBrainBtn = darkCardButton(activity, "Ask Zoe: Brain", tealColor,
                v -> {
                    if (onAskBrain != null) {
                        onAskBrain.run();
                    }
                });
        askBrainBtn.setId(R.id.home_ask_brain_btn);
        LinearLayout.LayoutParams leftLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        leftLp.setMargins(0, 0, Ui.dp(activity, 4), 0);
        subRow.addView(askBrainBtn, leftLp);

        Button mediaBtn = darkCardButton(activity, "Videos & Gallery", emeraldColor,
                v -> {
                    if (onOpenBrainMedia != null) {
                        onOpenBrainMedia.run();
                    }
                });
        mediaBtn.setId(R.id.home_brain_media_btn);
        LinearLayout.LayoutParams rightLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        rightLp.setMargins(Ui.dp(activity, 4), 0, 0, 0);
        subRow.addView(mediaBtn, rightLp);

        actions.addView(subRow, subRowLp);
        card.addView(actions);
        return card;
    }

    private static Button darkCardButton(Context ctx, String label, int accentColor, OnClickListener listener) {
        Button b = new Button(ctx);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(13.5f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setTextColor(accentColor);
        b.setMinHeight(Ui.dp(ctx, 48));
        b.setMinimumHeight(Ui.dp(ctx, 48));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Ui.tonalWellColor(ctx));
        bg.setCornerRadius(Ui.dp(ctx, 24));
        bg.setStroke(Ui.strokePx(ctx, 0.9f), Ui.withAlpha(accentColor, 140));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        Ui.attachPressSpring(b);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private static Bitmap loadAssetBitmapBounded(Context ctx, String assetPath, int maxWidthPx) {
        try {
            BitmapFactory.Options bounds = new BitmapFactory.Options();
            bounds.inJustDecodeBounds = true;
            try (InputStream in = ctx.getAssets().open(assetPath)) {
                BitmapFactory.decodeStream(in, null, bounds);
            }
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inSampleSize = ZoeCrestView.computeInSampleSize(bounds.outWidth, bounds.outHeight, maxWidthPx);
            opts.inPreferredConfig = Bitmap.Config.RGB_565;
            try (InputStream in = ctx.getAssets().open(assetPath)) {
                return BitmapFactory.decodeStream(in, null, opts);
            }
        } catch (Exception ignored) {
            return null;
        }
    }
}
