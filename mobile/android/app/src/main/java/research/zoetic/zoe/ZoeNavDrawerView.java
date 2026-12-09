package research.zoetic.zoe;

import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.List;

/**
 * ChatGPT / Gemini style slide-over navigation drawer for Zoe (v1.0.0).
 * Keeps the main chat canvas completely serene while giving 1-tap access to:
 *   - New chat
 *   - Zoe's capabilities (Live Guided Vision, Zoe Live Voice, 9 Sisters Council,
 *     Dorothy 3D Brain Observatory, Kloster A_tau(p) Lab, Teach Zoe)
 *   - Saved recent conversations (backed by ChatHistoryStore)
 *   - Live brain/bridge status and Settings & Accessibility
 */
final class ZoeNavDrawerView extends FrameLayout {

    interface Listener {
        void onNewChat();
        void onOpenLiveVision();
        void onOpenLiveVoice();
        void onOpenSisterPicker();
        void onOpenBrainObservatory();
        default void onOpenBodyPresence() {}
        default void onOpenAblation() {}
        default void onOpenFieldglass() {}
        void onRunKlosterLab();
        default void onOpenTinyZoe(Context context) {
            Intent intent = new Intent(context, CellActivity.class);
            if (!(context instanceof android.app.Activity)) {
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            }
            context.startActivity(intent);
        }
        void onOpenTeachZoe();
        default void onOpenHomeShell() {}
        void onSelectThread(ChatHistoryStore.ChatThread thread);
        void onDeleteThread(ChatHistoryStore.ChatThread thread);
        void onClearAllChats();
        void onOpenSettings();
        void onDrawerClosed();
    }

    private final Context ctx;
    private final Listener listener;
    private final View scrim;
    private final LinearLayout panel;
    private final LinearLayout threadList;
    private final TextView footerStatusLabel;
    private final View footerStatusDot;
    private final int drawerWidthPx;
    private boolean open;
    private String lastThreadSignature;

    ZoeNavDrawerView(Context context, Listener listener) {
        super(context);
        this.ctx = context;
        this.listener = listener;
        this.drawerWidthPx = Ui.dp(context, 304);
        boolean dark = Ui.isDark(context);
        int panelBg = Ui.bgColor(context);
        int cardFill = Ui.panelColor(context);
        int tonalWell = Ui.tonalWellColor(context);
        int inkPrimary = Ui.textColor(context);
        int inkMuted = Ui.mutedColor(context);
        int rubyAccent = Ui.resolveColor(context, Ui.RUBY);
        int tealAccent = Ui.resolveColor(context, Ui.CYAN);
        int goldAccent = Ui.resolveColor(context, Ui.GOLD);
        int emeraldAccent = Ui.resolveColor(context, Ui.GREEN);
        int goldHairline = Ui.withAlpha(goldAccent, dark ? 76 : 96);

        setVisibility(GONE);
        setClickable(false);

        scrim = new View(context);
        scrim.setBackgroundColor(Color.parseColor("#99000000"));
        scrim.setAlpha(0f);
        scrim.setOnClickListener(v -> close());
        addView(scrim, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));

        panel = new LinearLayout(context);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackgroundColor(panelBg);
        panel.setElevation(Ui.dp(context, 16));
        panel.setClickable(true);
        panel.setTranslationX(-drawerWidthPx);
        LayoutParams panelLp = new LayoutParams(drawerWidthPx, LayoutParams.MATCH_PARENT);
        panelLp.gravity = Gravity.START;
        addView(panel, panelLp);

        // Top Header: Zoe crest + brand + version + close
        LinearLayout topBar = new LinearLayout(context);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(Ui.dp(context, 18), Ui.dp(context, 48), Ui.dp(context, 12), Ui.dp(context, 12));

        ZoeCrestView crest = new ZoeCrestView(context);
        topBar.addView(crest, new LinearLayout.LayoutParams(Ui.dp(context, 32), Ui.dp(context, 32)));

        LinearLayout titleCol = new LinearLayout(context);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        titleCol.setPadding(Ui.dp(context, 10), 0, 0, 0);

        TextView brand = Ui.text(context, "Zoe", 20f, inkPrimary);
        brand.setTypeface(Ui.SERIF_DISPLAY);
        brand.setPadding(0, 0, 0, 0);
        titleCol.addView(brand);

        TextView sub = Ui.text(context, "Creative Intelligence · v1.1.1", 11f, tealAccent);
        sub.setPadding(0, 0, 0, 0);
        titleCol.addView(sub);
        topBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView closeX = Ui.text(context, "✕", 17f, inkMuted);
        closeX.setGravity(Gravity.CENTER);
        closeX.setMinWidth(Ui.dp(context, 48));
        closeX.setMinimumWidth(Ui.dp(context, 48));
        closeX.setMinHeight(Ui.dp(context, 48));
        closeX.setMinimumHeight(Ui.dp(context, 48));
        closeX.setContentDescription("Close navigation menu");
        closeX.setBackground(Ui.tonalPillDrawable(context, Color.TRANSPARENT, Ui.withAlpha(inkMuted, 36), 24));
        closeX.setOnClickListener(Ui.withHaptic(v -> close()));
        topBar.addView(closeX, new LinearLayout.LayoutParams(Ui.dp(context, 48), Ui.dp(context, 48)));
        panel.addView(topBar);

        // Primary "+ New chat" CTA button
        LinearLayout newChatBtn = new LinearLayout(context);
        newChatBtn.setOrientation(LinearLayout.HORIZONTAL);
        newChatBtn.setGravity(Gravity.CENTER_VERTICAL);
        newChatBtn.setMinimumHeight(Ui.dp(context, 48));
        newChatBtn.setPadding(Ui.dp(context, 14), Ui.dp(context, 11), Ui.dp(context, 14), Ui.dp(context, 11));
        GradientDrawable newBg = new GradientDrawable();
        newBg.setColor(cardFill);
        newBg.setStroke(Ui.strokePx(context, 1f), goldHairline);
        newBg.setCornerRadius(Ui.dp(context, 16));
        newChatBtn.setBackground(newBg);
        TextView plusTxt = Ui.text(context, "+  New chat", 14.5f, inkPrimary);
        plusTxt.setTypeface(Ui.SANS_MEDIUM);
        plusTxt.setPadding(0, 0, 0, 0);
        newChatBtn.addView(plusTxt);
        Ui.attachPressSpring(newChatBtn);
        newChatBtn.setOnClickListener(Ui.withHaptic(v -> {
            close();
            listener.onNewChat();
        }));
        LinearLayout.LayoutParams newLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        newLp.setMargins(Ui.dp(context, 14), Ui.dp(context, 4), Ui.dp(context, 14), Ui.dp(context, 12));
        panel.addView(newChatBtn, newLp);

        // Scrollable Capabilities + Recent Chats body
        ScrollView bodyScroll = new ScrollView(context);
        bodyScroll.setFillViewport(true);
        bodyScroll.setVerticalScrollBarEnabled(false);

        LinearLayout body = new LinearLayout(context);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(Ui.dp(context, 12), 0, Ui.dp(context, 12), Ui.dp(context, 16));

        body.addView(sectionHeader(context, "CAPABILITIES", dark));
        body.addView(capabilityRow(context, "◆", rubyAccent, "Ablation RE Lab", "Offline binary, APK & safety audit", dark, () -> {
            close();
            listener.onOpenAblation();
        }));
        body.addView(capabilityRow(context, "▶", tealAccent, "Fieldglass Video", "Upload video to Zoe & Talk", dark, () -> {
            close();
            listener.onOpenFieldglass();
        }));
        body.addView(capabilityRow(context, "◎", tealAccent, "Live Guided Vision", "Show Zoe your camera live", dark, () -> {
            close();
            listener.onOpenLiveVision();
        }));
        body.addView(capabilityRow(context, "◉", rubyAccent, "Zoe Live Voice", "Hands-free voice orb call", dark, () -> {
            close();
            listener.onOpenLiveVoice();
        }));
        body.addView(capabilityRow(context, "✿", goldAccent, "9 Sisters Council", "Switch across 9 Sisters & Clara", dark, () -> {
            close();
            listener.onOpenSisterPicker();
        }));
        body.addView(capabilityRow(context, "◈", emeraldAccent, "Dorothy 3D Brain", "Interactive 3D MNI152 showcase", dark, () -> {
            close();
            listener.onOpenBrainObservatory();
        }));
        body.addView(capabilityRow(context, "◇", goldAccent, "Zoe 3D Presence", "Offline Living Presence atelier", dark, () -> {
            close();
            listener.onOpenBodyPresence();
        }));
        body.addView(capabilityRow(context, "∑", tealAccent, "Kloster A_tau(p) Lab", "Metacognition confidence gate", dark, () -> {
            close();
            listener.onRunKlosterLab();
        }));
        body.addView(capabilityRow(context, "⧗", goldAccent, "Tiny Zoe · Metacognition", "Q0.15 APDU witness & Kloster K_band", dark, () -> {
            close();
            listener.onOpenTinyZoe(context);
        }));
        body.addView(capabilityRow(context, "✦", emeraldAccent, "Teach Zoe Object", "Save custom visual prior", dark, () -> {
            close();
            listener.onOpenTeachZoe();
        }));
        body.addView(capabilityRow(context, "⌂", goldAccent, "Zoe OS Home & Storage", "Zero-wipe shell & bit-packed optimizer", dark, () -> {
            close();
            listener.onOpenHomeShell();
        }));

        LinearLayout recentsHead = new LinearLayout(context);
        recentsHead.setOrientation(LinearLayout.HORIZONTAL);
        recentsHead.setGravity(Gravity.CENTER_VERTICAL);
        recentsHead.setPadding(0, Ui.dp(context, 10), 0, 0);
        TextView recentsLbl = sectionHeader(context, "RECENT CHATS", dark);
        recentsHead.addView(recentsLbl, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        TextView clearLbl = Ui.text(context, "Clear", 12f, inkMuted);
        clearLbl.setId(R.id.conversation_clear_btn);
        clearLbl.setMinHeight(Ui.dp(context, 40));
        clearLbl.setGravity(Gravity.CENTER);
        clearLbl.setPadding(Ui.dp(context, 10), Ui.dp(context, 6), Ui.dp(context, 10), Ui.dp(context, 6));
        clearLbl.setOnClickListener(Ui.withHaptic(v -> {
            lastThreadSignature = null;
            close();
            listener.onClearAllChats();
        }));
        recentsHead.addView(clearLbl);
        body.addView(recentsHead);

        threadList = new LinearLayout(context);
        threadList.setOrientation(LinearLayout.VERTICAL);
        body.addView(threadList);

        bodyScroll.addView(body);
        panel.addView(bodyScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Pinned Footer: Live Bridge Status + Settings
        View divider = new View(context);
        divider.setBackgroundColor(goldHairline);
        panel.addView(divider, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, Ui.strokePx(context, 0.8f)));

        LinearLayout footer = new LinearLayout(context);
        footer.setOrientation(LinearLayout.HORIZONTAL);
        footer.setGravity(Gravity.CENTER_VERTICAL);
        footer.setMinimumHeight(Ui.dp(context, 56));
        footer.setPadding(Ui.dp(context, 16), Ui.dp(context, 12), Ui.dp(context, 14), Ui.dp(context, 28));
        footer.setOnClickListener(Ui.withHaptic(v -> {
            close();
            listener.onOpenSettings();
        }));

        footerStatusDot = new View(context);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(tealAccent);
        footerStatusDot.setBackground(dotBg);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(Ui.dp(context, 9), Ui.dp(context, 9));
        dotLp.setMargins(0, 0, Ui.dp(context, 10), 0);
        footer.addView(footerStatusDot, dotLp);

        LinearLayout footerCol = new LinearLayout(context);
        footerCol.setOrientation(LinearLayout.VERTICAL);
        TextView settingsTitle = Ui.text(context, "Settings & Accessibility", 13.5f, inkPrimary);
        settingsTitle.setTypeface(Ui.SANS_MEDIUM);
        settingsTitle.setPadding(0, 0, 0, 0);
        footerCol.addView(settingsTitle);

        footerStatusLabel = Ui.text(context, "On-Device Ready · Offline Atelier", 11f, inkMuted);
        footerStatusLabel.setPadding(0, 0, 0, 0);
        footerCol.addView(footerStatusLabel);
        footer.addView(footerCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView gear = Ui.text(context, "⚙", 18f, inkMuted);
        gear.setPadding(Ui.dp(context, 6), 0, 0, 0);
        footer.addView(gear);

        panel.addView(footer);
    }

    void open(List<ChatHistoryStore.ChatThread> threads, ChatHistoryStore.ChatThread current) {
        String sig = computeThreadSignature(threads, current);
        if (!sig.equals(lastThreadSignature)) {
            updateThreads(threads, current);
        }
        open = true;
        setVisibility(VISIBLE);
        setClickable(true);
        if (Ui.isComfortMotionReduced()) {
            scrim.setAlpha(1f);
            panel.setTranslationX(0f);
            return;
        }
        scrim.animate().alpha(1f).setDuration(200).start();
        panel.animate()
                .translationX(0f)
                .setDuration(220)
                .setInterpolator(new DecelerateInterpolator(2.0f))
                .start();
    }

    void close() {
        if (!open) {
            return;
        }
        open = false;
        setClickable(false);
        if (Ui.isComfortMotionReduced()) {
            scrim.setAlpha(0f);
            panel.setTranslationX(-drawerWidthPx);
            setVisibility(GONE);
            listener.onDrawerClosed();
            return;
        }
        scrim.animate().alpha(0f).setDuration(180).start();
        panel.animate()
                .translationX(-drawerWidthPx)
                .setDuration(190)
                .withEndAction(() -> {
                    if (!open) {
                        setVisibility(GONE);
                        listener.onDrawerClosed();
                    }
                })
                .start();
    }

    boolean isOpen() {
        return open;
    }

    void updateStatus(String label, int dotColor) {
        footerStatusLabel.setText(label);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(dotColor);
        footerStatusDot.setBackground(dotBg);
    }

    private static String computeThreadSignature(
            List<ChatHistoryStore.ChatThread> threads,
            ChatHistoryStore.ChatThread current) {
        int size = threads == null ? 0 : threads.size();
        String firstId = (threads != null && !threads.isEmpty() && threads.get(0) != null)
                ? String.valueOf(threads.get(0).id)
                : "";
        String firstTitle = (threads != null && !threads.isEmpty() && threads.get(0) != null)
                ? String.valueOf(threads.get(0).title)
                : "";
        String selectedId = current == null ? "" : String.valueOf(current.id);
        return size + "|" + firstId + "|" + firstTitle + "|" + selectedId;
    }

    void updateThreads(List<ChatHistoryStore.ChatThread> threads, ChatHistoryStore.ChatThread current) {
        lastThreadSignature = null;
        threadList.removeAllViews();
        boolean dark = Ui.isDark(ctx);
        if (threads == null || threads.isEmpty()) {
            TextView empty = Ui.text(ctx, "No saved chats yet", 12.5f, Color.parseColor("#8A8498"));
            empty.setPadding(Ui.dp(ctx, 10), Ui.dp(ctx, 8), Ui.dp(ctx, 10), Ui.dp(ctx, 8));
            threadList.addView(empty);
            lastThreadSignature = computeThreadSignature(threads, current);
            return;
        }
        int limit = Math.min(threads.size(), 25);
        for (int i = 0; i < limit; i++) {
            ChatHistoryStore.ChatThread t = threads.get(i);
            boolean selected = current != null && t.id.equals(current.id);
            LinearLayout row = new LinearLayout(ctx);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(Ui.dp(ctx, 10), Ui.dp(ctx, 9), Ui.dp(ctx, 8), Ui.dp(ctx, 9));
            if (selected) {
                GradientDrawable bg = new GradientDrawable();
                bg.setColor(Ui.tonalWellColor(ctx));
                bg.setStroke(Ui.strokePx(ctx, 0.8f), Ui.withAlpha(Ui.resolveColor(ctx, Ui.GOLD), dark ? 80 : 100));
                bg.setCornerRadius(Ui.dp(ctx, 10));
                row.setBackground(bg);
            }
            String title = (t.title == null || t.title.trim().isEmpty()) ? "New conversation" : t.title.trim();
            TextView tv = Ui.text(ctx, title, 13.5f,
                    selected ? Ui.textColor(ctx) : Ui.mutedColor(ctx));
            tv.setSingleLine(true);
            tv.setEllipsize(TextUtils.TruncateAt.END);
            tv.setPadding(0, 0, Ui.dp(ctx, 6), 0);
            row.addView(tv, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
            row.setOnClickListener(v -> {
                close();
                listener.onSelectThread(t);
            });
            row.setOnLongClickListener(v -> {
                lastThreadSignature = null;
                listener.onDeleteThread(t);
                return true;
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMargins(0, Ui.dp(ctx, 1), 0, Ui.dp(ctx, 1));
            threadList.addView(row, lp);
        }
        lastThreadSignature = computeThreadSignature(threads, current);
    }

    private static TextView sectionHeader(Context ctx, String title, boolean dark) {
        TextView tv = Ui.text(ctx, title, 10.5f, dark ? Color.parseColor("#8A839A") : Color.parseColor("#6E687D"));
        tv.setTypeface(Ui.SANS_MEDIUM);
        tv.setLetterSpacing(0.08f);
        tv.setPadding(Ui.dp(ctx, 8), Ui.dp(ctx, 10), Ui.dp(ctx, 8), Ui.dp(ctx, 4));
        return tv;
    }

    private static LinearLayout capabilityRow(
            Context ctx,
            String glyph,
            int accent,
            String title,
            String subtitle,
            boolean dark,
            Runnable onClick) {
        LinearLayout row = new LinearLayout(ctx);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(Ui.dp(ctx, 8), Ui.dp(ctx, 8), Ui.dp(ctx, 8), Ui.dp(ctx, 8));
        row.setBackground(Ui.tonalPillDrawable(ctx, Color.TRANSPARENT, Ui.withAlpha(accent, 42), 10));

        TextView icon = new TextView(ctx);
        icon.setText(glyph);
        icon.setTextSize(15f);
        icon.setTextColor(accent);
        icon.setGravity(Gravity.CENTER);
        GradientDrawable badge = new GradientDrawable();
        badge.setShape(GradientDrawable.OVAL);
        badge.setColor(Ui.withAlpha(accent, dark ? 34 : 26));
        icon.setBackground(badge);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(Ui.dp(ctx, 32), Ui.dp(ctx, 32));
        iconLp.setMargins(0, 0, Ui.dp(ctx, 10), 0);
        row.addView(icon, iconLp);

        LinearLayout textCol = new LinearLayout(ctx);
        textCol.setOrientation(LinearLayout.VERTICAL);
        TextView t = Ui.text(ctx, title, 13.5f, Ui.textColor(ctx));
        t.setTypeface(Ui.SANS_MEDIUM);
        t.setPadding(0, 0, 0, 0);
        textCol.addView(t);

        TextView s = Ui.text(ctx, subtitle, 11f, Ui.mutedColor(ctx));
        s.setSingleLine(true);
        s.setEllipsize(TextUtils.TruncateAt.END);
        s.setPadding(0, 0, 0, 0);
        textCol.addView(s);

        row.addView(textCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row.setOnClickListener(v -> onClick.run());
        return row;
    }
}
