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

/**
 * Zoe Home Hero & Crimson 4-Stroke Flower Crest (v1.0.0).
 *
 * Renders Zoe's crimson 4-stroke flower crest alongside {@code R.drawable.zoe_emblem},
 * the {@code "Hi, I'm Zoe"} greeting, the {@code "v1.0.0 · 9 Sisters"} badge, the interactive
 * Dorothy 3D Brain centerpiece card, and 1-tap launch cards for Live Guided Vision,
 * 9-Sister Voice Chat, and Look & Read.
 */
final class HomeHeroView extends LinearLayout {
    private static final int CRIMSON_STROKE = Color.rgb(230, 57, 86);
    private static final int CRIMSON_DEEP = Color.rgb(184, 29, 56);

    HomeHeroView(
            MainActivity host,
            Runnable onOpenChat,
            Runnable onOpenLiveVision,
            Runnable onOpenLookAndRead,
            Runnable onOpenBrain,
            Runnable onAskBrain,
            Runnable onOpenBrainMedia) {
        super(host);
        setOrientation(VERTICAL);
        setBackgroundColor(Color.TRANSPARENT);

        // 1. Greeting Header: Crimson 4-Stroke Flower Crest + R.drawable.zoe_emblem + "Hi, I'm Zoe" + v1.0.0 badge
        LinearLayout greetRow = new LinearLayout(host);
        greetRow.setOrientation(HORIZONTAL);
        greetRow.setGravity(Gravity.CENTER_VERTICAL);
        greetRow.setPadding(Ui.dp(host, 20), Ui.dp(host, 8), Ui.dp(host, 20), Ui.dp(host, 10));

        FrameLayout crestStack = new FrameLayout(host);
        crestStack.setId(R.id.home_crest_view);
        crestStack.setClickable(true);
        crestStack.setFocusable(true);
        crestStack.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        crestStack.setContentDescription("Zoe crimson flower crest");
        Ui.attachPressSpring(crestStack);
        crestStack.setOnClickListener(Ui.withHaptic(v -> {
            if (onOpenChat != null) {
                onOpenChat.run();
            }
        }));

        CrimsonFlowerCrestView crestBg = new CrimsonFlowerCrestView(host);
        crestStack.addView(crestBg, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        ImageView heroGem = Ui.zoeSparkIcon(host, 34);
        FrameLayout.LayoutParams gemCenterLp = new FrameLayout.LayoutParams(
                Ui.dp(host, 34), Ui.dp(host, 34), Gravity.CENTER);
        crestStack.addView(heroGem, gemCenterLp);

        LinearLayout.LayoutParams crestLp = new LinearLayout.LayoutParams(Ui.dp(host, 56), Ui.dp(host, 56));
        crestLp.setMargins(0, 0, Ui.dp(host, 12), 0);
        greetRow.addView(crestStack, crestLp);

        LinearLayout greetCol = Ui.vertical(host);
        greetCol.setBackgroundColor(Color.TRANSPARENT);

        TextView greeting = Ui.text(host, "Hi, I'm Zoe", 26f, Ui.TEXT);
        greeting.setTypeface(Ui.SANS_MEDIUM);
        greeting.setLetterSpacing(-0.02f);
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

        // 3. Clean 1-Tap Access Cards (Live Guided Vision · 9-Sister Voice Chat · Look & Read)
        LinearLayout quickCards = new LinearLayout(host);
        quickCards.setId(R.id.home_quick_cards);
        quickCards.setOrientation(HORIZONTAL);
        quickCards.setBaselineAligned(false);
        LinearLayout.LayoutParams qcLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qcLp.setMargins(Ui.dp(host, 16), 0, Ui.dp(host, 16), Ui.dp(host, 12));

        quickCards.addView(buildLaunchTile(host, "Live Vision", "Camera + AEC", Ui.RUBY,
                "Open Live Guided Vision call", onOpenLiveVision), tileLp(host, 0));
        quickCards.addView(buildLaunchTile(host, "9 Sisters", "Voice + Chat", Ui.CYAN,
                "Open 9-Sister Voice Chat", onOpenChat), tileLp(host, 1));
        quickCards.addView(buildLaunchTile(host, "Look & Read", "Photo + OCR", Ui.GOLD,
                "Look and read with Guided Vision", onOpenLookAndRead), tileLp(host, 2));
        addView(quickCards, qcLp);
    }

    private static LinearLayout.LayoutParams tileLp(Context ctx, int idx) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1.0f);
        lp.setMargins(idx == 0 ? 0 : Ui.dp(ctx, 4), 0, idx == 2 ? 0 : Ui.dp(ctx, 4), 0);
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
        int cardBgColor = Color.rgb(11, 17, 29);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setColor(cardBgColor);
        cardBg.setCornerRadius(Ui.dp(activity, 26));
        cardBg.setStroke(Ui.strokePx(activity, 1.1f), Color.argb(135, 245, 208, 120));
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
        mediaFrame.setBackgroundColor(Color.rgb(7, 11, 18));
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
        Bitmap bmp = loadAssetBitmap(activity, "dorothy_brain_observatory/previews/hero_brain_card.jpg");
        if (bmp == null) {
            bmp = loadAssetBitmap(activity, "dorothy_brain_observatory/previews/01_hero_tissue.jpg");
        }
        if (bmp != null) {
            heroImg.setImageBitmap(bmp);
        } else {
            heroImg.setImageResource(R.drawable.zoe_emblem);
            heroImg.setScaleType(ImageView.ScaleType.FIT_CENTER);
        }
        int heroHeightDp = activity.getResources().getConfiguration().screenWidthDp >= 600 ? 240 : 196;
        mediaFrame.addView(heroImg, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(activity, heroHeightDp)));

        View scrim = new View(activity);
        GradientDrawable scrimBg = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{Color.argb(0, 7, 11, 18), Color.argb(65, 7, 11, 18), Color.argb(242, 11, 17, 29)});
        scrim.setBackground(scrimBg);
        mediaFrame.addView(scrim, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(activity, heroHeightDp)));

        LinearLayout heroText = Ui.vertical(activity);
        heroText.setBackgroundColor(Color.TRANSPARENT);
        heroText.setPadding(Ui.dp(activity, 16), 0, Ui.dp(activity, 16), Ui.dp(activity, 10));
        TextView heroTitle = Ui.text(activity, "Dorothy 3D Brain", 22f, Ui.TEXT);
        heroTitle.setTextColor(Color.rgb(245, 208, 120));
        heroTitle.setTypeface(Ui.SANS_BOLD);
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
        openBrainBtn.setTextColor(Color.rgb(7, 11, 18));
        openBrainBtn.setMinHeight(Ui.dp(activity, 48));
        openBrainBtn.setMinimumHeight(Ui.dp(activity, 48));
        GradientDrawable goldBtnBg = new GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                new int[]{Color.rgb(245, 208, 120), Color.rgb(251, 191, 36)});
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

        Button askBrainBtn = darkCardButton(activity, "Ask Zoe: Brain", Color.rgb(56, 189, 248),
                v -> {
                    if (onAskBrain != null) {
                        onAskBrain.run();
                    }
                });
        askBrainBtn.setId(R.id.home_ask_brain_btn);
        LinearLayout.LayoutParams leftLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        leftLp.setMargins(0, 0, Ui.dp(activity, 4), 0);
        subRow.addView(askBrainBtn, leftLp);

        Button mediaBtn = darkCardButton(activity, "Videos & Gallery", Color.rgb(52, 211, 153),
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
        b.setMinHeight(Ui.dp(ctx, 44));
        b.setMinimumHeight(Ui.dp(ctx, 44));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.rgb(20, 29, 46));
        bg.setCornerRadius(Ui.dp(ctx, 22));
        bg.setStroke(Ui.strokePx(ctx, 0.9f), Ui.withAlpha(accentColor, 140));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        Ui.attachPressSpring(b);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private static Bitmap loadAssetBitmap(Context ctx, String assetPath) {
        try (InputStream in = ctx.getAssets().open(assetPath)) {
            return BitmapFactory.decodeStream(in);
        } catch (Exception ignored) {
            return null;
        }
    }

    /**
     * Crimson 4-stroke flower crest drawn cleanly via quadratic petal arcs around R.drawable.zoe_emblem.
     */
    private static final class CrimsonFlowerCrestView extends View {
        private final Paint outerStroke = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint innerStroke = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path petalPath = new Path();

        CrimsonFlowerCrestView(Context context) {
            super(context);
            outerStroke.setStyle(Paint.Style.STROKE);
            outerStroke.setStrokeWidth(Ui.strokePx(context, 1.8f));
            outerStroke.setStrokeCap(Paint.Cap.ROUND);
            outerStroke.setStrokeJoin(Paint.Join.ROUND);
            outerStroke.setColor(CRIMSON_STROKE);

            innerStroke.setStyle(Paint.Style.STROKE);
            innerStroke.setStrokeWidth(Ui.strokePx(context, 1.1f));
            innerStroke.setStrokeCap(Paint.Cap.ROUND);
            innerStroke.setColor(Ui.withAlpha(CRIMSON_DEEP, 185));
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        @Override
        protected void onDraw(Canvas canvas) {
            float cx = getWidth() / 2f;
            float cy = getHeight() / 2f;
            float r = Math.min(cx, cy) * 0.90f;
            if (r <= 2f) {
                return;
            }
            for (int strokeIdx = 0; strokeIdx < 4; strokeIdx++) {
                float angleDeg = strokeIdx * 90f;
                canvas.save();
                canvas.rotate(angleDeg, cx, cy);
                petalPath.reset();
                petalPath.moveTo(cx - r * 0.28f, cy - r * 0.28f);
                petalPath.quadTo(cx, cy - r * 1.08f, cx + r * 0.28f, cy - r * 0.28f);
                canvas.drawPath(petalPath, outerStroke);
                canvas.drawCircle(cx, cy - r * 0.72f, r * 0.06f, innerStroke);
                canvas.restore();
            }
            canvas.drawCircle(cx, cy, r * 0.68f, innerStroke);
        }
    }
}
