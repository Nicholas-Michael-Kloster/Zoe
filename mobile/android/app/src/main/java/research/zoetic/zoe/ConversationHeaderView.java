package research.zoetic.zoe;

import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/**
 * Symmetrical Illuminated Fine-Press Folio conversational shell for Zoe (v1.0.0).
 *   - Minimal 3-element top bar: Drawer (☰, 48dp) | Interactive Sister Pill (Zoe ▾) | New Chat (✎, 48dp)
 *   - Archival Vellum & Nocturnal Velvet atelier backdrop with Zoe's gilded portrait crest + 2x2 Capability Grid
 *   - Borderless editorial sister replies + right-aligned vellum/velvet user pills
 *   - Floating rounded pill composer with >= 48dp touch targets
 *   - Slide-over left navigation drawer (ZoeNavDrawerView) with Capabilities, Recent Chats & Settings
 */
final class ConversationHeaderView extends FrameLayout {

    interface Actions {
        void onBack();
        void onNewThread();
        void onClearChats();
        void onShowThreads();
        void onShowSettings();
        void onOpenSisterPicker();
        void onSelectSister(String sisterKey);
        void onToggleClara();
        void onOpenLiveVision();
        void onOpenLiveVoice();
        void onOpenBrainObservatory();
        default void onOpenBodyPresence() {}
        default void onOpenAblation() {}
        default void onOpenFieldglass() {}
        default void onRecordVideo() {}
        void onRunKlosterLab();
        default void onOpenHomeShell() {}
        void onSelectThread(ChatHistoryStore.ChatThread thread);
        void onDeleteThread(ChatHistoryStore.ChatThread thread);
        void onShowAttachMenu();
        void onAttachCamera();
        void onAttachGallery();
        void onTeachAttachment();
        void onClearAttachment();
        void onSendTyped();
        void onStartVoice();
        void onStopVoice();
        void onExecutePlanStep(OsToolsBridge.ActionSuggestion step);
        void onDismissPlan();
        void onStarterSelected(String starter);
        void onSpeakReply(String text, String sisterKey);
        void onCopyReply(String text);
        void onOpenBrainFocus(String focusQuery);
        void onOpenBrowserUrl(String url);
    }

    interface SettingsCallbacks {
        void onSelectMode(int modeIdx);
        void onToggleWeb();
        void onToggleCaptions();
        void onToggleAutoSpeak();
        void onToggleTheme();
        void onSelectVoiceIndex(int index);
        void onSaveCloud(MultiAiClient.Provider provider, String apiKey, String model);
        boolean onToggleNativeVoice();
        void onSingZoe();
    }

    final TextView chatTitle;
    final View statusDot;
    final TextView status;
    final ScrollView chatScroll;
    final LinearLayout chatFeed;
    final LinearLayout osActionBar;
    final Button osActionBtn;
    final LinearLayout extraPlanSteps;
    final LinearLayout attachmentBanner;
    final ImageView attachmentThumb;
    final TextView attachmentLabel;
    final EditText typedInput;
    final TextView voiceMicBtn;
    final TextView voiceStopBtn;
    final TextView sendBtn;
    final TextView liveBtn;
    final ZoeNavDrawerView drawer;

    // Settings dialog views (populated when settings sheet opens)
    Button modeAutoBtn;
    Button modeStemBtn;
    Button modeLocalLlmBtn;
    Button modeLabBtn;
    Button modeCloudBtn;
    Button webToggleBtn;
    Button captionToggle;
    Spinner voicePicker;

    private final ConversationActivity activity;
    private final Actions actions;
    private boolean hasAttachment;
    private boolean voiceRecording;
    private View thinkingRow;

    ConversationHeaderView(ConversationActivity activity, Actions actions) {
        super(activity);
        this.activity = activity;
        this.actions = actions;

        boolean dark = Ui.isDark(activity);
        int bgCanvas = Ui.bgColor(activity);
        int surfaceColor = Ui.panelColor(activity);
        int tonalWell = Ui.tonalWellColor(activity);
        int rubyAccent = Ui.resolveColor(activity, Ui.RUBY);
        int tealAccent = Ui.resolveColor(activity, Ui.CYAN);
        int goldAccent = Ui.resolveColor(activity, Ui.GOLD);
        int borderColor = Ui.withAlpha(goldAccent, dark ? 76 : 96);
        int inkPrimary = Ui.textColor(activity);
        int inkMuted = Ui.mutedColor(activity);

        setBackgroundColor(bgCanvas);
        addView(new ZoeBackdropView(activity), new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));

        LinearLayout mainColumn = new LinearLayout(activity);
        mainColumn.setOrientation(LinearLayout.VERTICAL);
        mainColumn.setBackgroundColor(Color.TRANSPARENT);
        addView(mainColumn, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));

        // 1. Minimal 3-Element Fine-Press Folio Top Bar (>= 48dp touch targets)
        LinearLayout topBar = new LinearLayout(activity);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 6), Ui.dp(activity, 10), Ui.dp(activity, 6));

        TextView menuBtn = headerIconButton(activity, "☰", "Open navigation menu", inkPrimary, v -> actions.onShowThreads());
        menuBtn.setId(R.id.conversation_threads_btn);
        topBar.addView(menuBtn, new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48)));

        // Centered clickable Sister Pill ("Zoe ▾")
        LinearLayout pillHost = new LinearLayout(activity);
        pillHost.setOrientation(LinearLayout.HORIZONTAL);
        pillHost.setGravity(Gravity.CENTER);

        LinearLayout modelPill = new LinearLayout(activity);
        modelPill.setOrientation(LinearLayout.HORIZONTAL);
        modelPill.setGravity(Gravity.CENTER_VERTICAL);
        modelPill.setMinimumHeight(Ui.dp(activity, 48));
        modelPill.setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 14), Ui.dp(activity, 8));
        modelPill.setBackground(Ui.outlinedPillDrawable(
                activity, surfaceColor, borderColor, Ui.withAlpha(rubyAccent, 44), 24));
        modelPill.setContentDescription("Switch Zoe or one of the 9 Sisters");
        Ui.attachPressSpring(modelPill);
        modelPill.setOnClickListener(Ui.withHaptic(v -> actions.onOpenSisterPicker()));

        ZoeCrestView miniCrest = new ZoeCrestView(activity);
        modelPill.addView(miniCrest, new LinearLayout.LayoutParams(Ui.dp(activity, 24), Ui.dp(activity, 24)));

        chatTitle = Ui.text(activity, "Zoe", 16f, inkPrimary);
        chatTitle.setTypeface(Ui.SERIF_DISPLAY);
        chatTitle.setPadding(Ui.dp(activity, 8), 0, Ui.dp(activity, 6), 0);
        modelPill.addView(chatTitle);

        statusDot = new View(activity);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(tealAccent);
        statusDot.setBackground(dotBg);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(Ui.dp(activity, 7), Ui.dp(activity, 7));
        dotLp.setMargins(0, 0, Ui.dp(activity, 5), 0);
        modelPill.addView(statusDot, dotLp);

        TextView chevron = Ui.text(activity, "▾", 12f, inkMuted);
        chevron.setPadding(0, 0, 0, 0);
        modelPill.addView(chevron);

        pillHost.addView(modelPill);
        topBar.addView(pillHost, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView newChatBtn = headerIconButton(activity, "✎", "Start new chat", inkPrimary, v -> actions.onNewThread());
        newChatBtn.setId(R.id.conversation_new_chat_btn);
        topBar.addView(newChatBtn, new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48)));

        mainColumn.addView(topBar);

        // Compact ephemeral status banner (only visible when active/status message set)
        status = Ui.text(activity, "", 11.5f, inkMuted);
        status.setId(R.id.conversation_status);
        status.setGravity(Gravity.CENTER);
        status.setPadding(Ui.dp(activity, 16), Ui.dp(activity, 2), Ui.dp(activity, 16), Ui.dp(activity, 4));
        status.setVisibility(View.GONE);
        mainColumn.addView(status);

        // 2. Main Chat Feed ScrollView
        chatScroll = new ScrollView(activity);
        chatScroll.setFillViewport(true);
        chatScroll.setVerticalScrollBarEnabled(false);

        chatFeed = new LinearLayout(activity);
        chatFeed.setId(R.id.conversation_chat_feed);
        chatFeed.setOrientation(LinearLayout.VERTICAL);
        chatFeed.setPadding(Ui.dp(activity, 16), Ui.dp(activity, 8), Ui.dp(activity, 16), Ui.dp(activity, 20));
        chatScroll.addView(chatFeed);
        mainColumn.addView(chatScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // 3. Inline OS Action Plan Bar (hidden until actionable)
        osActionBar = new LinearLayout(activity);
        osActionBar.setId(R.id.conversation_action_bar);
        osActionBar.setOrientation(LinearLayout.VERTICAL);
        osActionBar.setPadding(Ui.dp(activity, 14), Ui.dp(activity, 10), Ui.dp(activity, 14), Ui.dp(activity, 10));
        osActionBar.setBackground(Ui.panelBackground(activity, surfaceColor, borderColor, 16));
        osActionBar.setVisibility(View.GONE);

        LinearLayout actionHead = new LinearLayout(activity);
        actionHead.setOrientation(LinearLayout.HORIZONTAL);
        actionHead.setGravity(Gravity.CENTER_VERTICAL);
        TextView actionTitle = Ui.text(activity, "Quick Action", 12f, tealAccent);
        actionTitle.setTypeface(Ui.SANS_MEDIUM);
        actionHead.addView(actionTitle, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        TextView dismissAction = Ui.text(activity, "Dismiss", 11.5f, inkMuted);
        dismissAction.setPadding(Ui.dp(activity, 8), Ui.dp(activity, 4), Ui.dp(activity, 4), Ui.dp(activity, 4));
        dismissAction.setOnClickListener(Ui.withHaptic(v -> actions.onDismissPlan()));
        actionHead.addView(dismissAction);
        osActionBar.addView(actionHead);

        osActionBtn = Ui.primaryButton(activity, "Open", rubyAccent, v -> {
            Object tag = v.getTag();
            if (tag instanceof OsToolsBridge.ActionSuggestion) {
                actions.onExecutePlanStep((OsToolsBridge.ActionSuggestion) tag);
            }
        });
        osActionBtn.setId(R.id.conversation_action_btn);
        osActionBar.addView(osActionBtn);

        extraPlanSteps = new LinearLayout(activity);
        extraPlanSteps.setOrientation(LinearLayout.VERTICAL);
        osActionBar.addView(extraPlanSteps);

        LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        barLp.setMargins(Ui.dp(activity, 14), Ui.dp(activity, 4), Ui.dp(activity, 14), Ui.dp(activity, 6));
        mainColumn.addView(osActionBar, barLp);

        // 4. Floating ChatGPT / Gemini Pill Composer Dock
        LinearLayout dockWrap = new LinearLayout(activity);
        dockWrap.setOrientation(LinearLayout.VERTICAL);
        dockWrap.setPadding(Ui.dp(activity, 12), Ui.dp(activity, 4), Ui.dp(activity, 12), Ui.dp(activity, 12));

        // Attachment Preview Chip (hidden until user attaches photo/video)
        attachmentBanner = new LinearLayout(activity);
        attachmentBanner.setOrientation(LinearLayout.HORIZONTAL);
        attachmentBanner.setGravity(Gravity.CENTER_VERTICAL);
        attachmentBanner.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 8), Ui.dp(activity, 10), Ui.dp(activity, 8));
        attachmentBanner.setBackground(Ui.panelBackground(activity, surfaceColor, borderColor, 16));
        attachmentBanner.setVisibility(View.GONE);

        attachmentThumb = new ImageView(activity);
        attachmentThumb.setScaleType(ImageView.ScaleType.CENTER_CROP);
        LinearLayout.LayoutParams thumbLp = new LinearLayout.LayoutParams(Ui.dp(activity, 42), Ui.dp(activity, 42));
        thumbLp.setMargins(0, 0, Ui.dp(activity, 10), 0);
        attachmentBanner.addView(attachmentThumb, thumbLp);

        attachmentLabel = Ui.text(activity, "Photo attached", 12.5f, inkPrimary);
        attachmentLabel.setSingleLine(true);
        attachmentLabel.setEllipsize(TextUtils.TruncateAt.END);
        attachmentBanner.addView(attachmentLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        TextView teachMini = Ui.text(activity, "Teach", 12f, tealAccent);
        teachMini.setId(R.id.conversation_teach_btn);
        teachMini.setTypeface(Ui.SANS_MEDIUM);
        teachMini.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 8), Ui.dp(activity, 10), Ui.dp(activity, 8));
        teachMini.setOnClickListener(Ui.withHaptic(v -> actions.onTeachAttachment()));
        attachmentBanner.addView(teachMini);

        TextView removeAtt = Ui.text(activity, "✕", 14f, inkMuted);
        removeAtt.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 8), Ui.dp(activity, 8), Ui.dp(activity, 8));
        removeAtt.setOnClickListener(Ui.withHaptic(v -> actions.onClearAttachment()));
        attachmentBanner.addView(removeAtt);

        LinearLayout.LayoutParams attLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        attLp.setMargins(Ui.dp(activity, 4), 0, Ui.dp(activity, 4), Ui.dp(activity, 8));
        dockWrap.addView(attachmentBanner, attLp);

        // Main Floating Rounded Pill Capsule (>= 48dp hit targets)
        LinearLayout pillCapsule = new LinearLayout(activity);
        pillCapsule.setOrientation(LinearLayout.HORIZONTAL);
        pillCapsule.setGravity(Gravity.CENTER_VERTICAL);
        pillCapsule.setPadding(Ui.dp(activity, 5), Ui.dp(activity, 5), Ui.dp(activity, 5), Ui.dp(activity, 5));
        GradientDrawable pillBg = new GradientDrawable();
        pillBg.setColor(surfaceColor);
        pillBg.setStroke(Ui.strokePx(activity, 1f), borderColor);
        pillBg.setCornerRadius(Ui.dp(activity, 30));
        pillCapsule.setBackground(pillBg);
        pillCapsule.setElevation(Ui.dp(activity, 3));

        TextView plusBtn = circleActionButton(
                activity, "+", "Attach photo or open capabilities",
                tonalWell, inkPrimary, 20f, v -> actions.onShowAttachMenu());
        plusBtn.setId(R.id.conversation_attach_btn);
        pillCapsule.addView(plusBtn, new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48)));

        typedInput = new EditText(activity);
        typedInput.setId(R.id.conversation_input);
        typedInput.setHint("Message Zoe...");
        typedInput.setHintTextColor(inkMuted);
        typedInput.setTextColor(inkPrimary);
        typedInput.setTextSize(15.5f);
        typedInput.setMinHeight(Ui.dp(activity, 48));
        typedInput.setBackground(null);
        typedInput.setMaxLines(5);
        typedInput.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 8), Ui.dp(activity, 6), Ui.dp(activity, 8));
        typedInput.setImeOptions(EditorInfo.IME_ACTION_SEND);
        typedInput.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEND
                    || (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER && event.getAction() == KeyEvent.ACTION_DOWN)) {
                actions.onSendTyped();
                return true;
            }
            return false;
        });
        typedInput.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) { updateComposerButtons(); }
            @Override public void afterTextChanged(Editable s) {}
        });
        pillCapsule.addView(typedInput, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        voiceMicBtn = circleActionButton(
                activity, "🎙", "Dictate with microphone",
                Color.TRANSPARENT, inkMuted, 17f, v -> actions.onStartVoice());
        voiceMicBtn.setId(R.id.conversation_start);
        pillCapsule.addView(voiceMicBtn, new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48)));

        voiceStopBtn = circleActionButton(
                activity, "■", "Stop listening",
                rubyAccent, dark ? Color.rgb(17, 7, 14) : Color.WHITE, 14f, v -> actions.onStopVoice());
        voiceStopBtn.setId(R.id.conversation_stop);
        voiceStopBtn.setVisibility(View.GONE);
        pillCapsule.addView(voiceStopBtn, new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48)));

        // Dynamic Right Primary Action: Living Ruby-Gold-Teal Live Button vs Send Button (48dp)
        liveBtn = new TextView(activity);
        liveBtn.setId(R.id.conversation_live_btn);
        liveBtn.setText("◉");
        liveBtn.setTextSize(18f);
        liveBtn.setTextColor(Color.WHITE);
        liveBtn.setGravity(Gravity.CENTER);
        liveBtn.setMinWidth(Ui.dp(activity, 48));
        liveBtn.setMinimumWidth(Ui.dp(activity, 48));
        liveBtn.setMinHeight(Ui.dp(activity, 48));
        liveBtn.setMinimumHeight(Ui.dp(activity, 48));
        liveBtn.setContentDescription("Start Zoe Live voice and vision");
        GradientDrawable liveBg = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{rubyAccent, goldAccent, tealAccent});
        liveBg.setShape(GradientDrawable.OVAL);
        liveBtn.setBackground(liveBg);
        Ui.attachPressSpring(liveBtn);
        liveBtn.setOnClickListener(Ui.withHaptic(v -> actions.onOpenLiveVoice()));
        LinearLayout.LayoutParams primaryActionLp = new LinearLayout.LayoutParams(Ui.dp(activity, 48), Ui.dp(activity, 48));
        primaryActionLp.setMargins(Ui.dp(activity, 4), 0, 0, 0);
        pillCapsule.addView(liveBtn, primaryActionLp);

        sendBtn = circleActionButton(
                activity, "↑", "Send message",
                rubyAccent,
                dark ? Color.rgb(17, 7, 14) : Color.WHITE,
                19f, v -> actions.onSendTyped());
        sendBtn.setId(R.id.conversation_send);
        sendBtn.setTypeface(Ui.SANS_MEDIUM);
        sendBtn.setVisibility(View.GONE);
        pillCapsule.addView(sendBtn, primaryActionLp);

        dockWrap.addView(pillCapsule);
        mainColumn.addView(dockWrap);

        // 5. Slide-Over Navigation Drawer Overlay
        drawer = new ZoeNavDrawerView(activity, new ZoeNavDrawerView.Listener() {
            @Override public void onNewChat() { actions.onNewThread(); }
            @Override public void onOpenLiveVision() { actions.onOpenLiveVision(); }
            @Override public void onOpenLiveVoice() { actions.onOpenLiveVoice(); }
            @Override public void onOpenSisterPicker() { actions.onOpenSisterPicker(); }
            @Override public void onOpenBrainObservatory() { actions.onOpenBrainObservatory(); }
            @Override public void onOpenBodyPresence() { actions.onOpenBodyPresence(); }
            @Override public void onOpenAblation() { actions.onOpenAblation(); }
            @Override public void onOpenFieldglass() { actions.onOpenFieldglass(); }
            @Override public void onRunKlosterLab() { actions.onRunKlosterLab(); }
            @Override public void onOpenTeachZoe() { actions.onTeachAttachment(); }
            @Override public void onOpenHomeShell() { actions.onOpenHomeShell(); }
            @Override public void onSelectThread(ChatHistoryStore.ChatThread thread) { actions.onSelectThread(thread); }
            @Override public void onDeleteThread(ChatHistoryStore.ChatThread thread) { actions.onDeleteThread(thread); }
            @Override public void onClearAllChats() { actions.onClearChats(); }
            @Override public void onOpenSettings() { actions.onShowSettings(); }
            @Override public void onDrawerClosed() {}
        });
        addView(drawer, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
    }

    void setStatusBanner(String text) {
        if (text == null || text.trim().isEmpty()) {
            status.setText("");
            status.setVisibility(View.GONE);
        } else {
            status.setText(text.trim());
            status.setVisibility(View.VISIBLE);
        }
    }

    void setVoiceRecording(boolean recording) {
        this.voiceRecording = recording;
        voiceMicBtn.setVisibility(recording ? View.GONE : View.VISIBLE);
        voiceStopBtn.setVisibility(recording ? View.VISIBLE : View.GONE);
    }

    void setAttachmentVisible(boolean visible) {
        this.hasAttachment = visible;
        attachmentBanner.setVisibility(visible ? View.VISIBLE : View.GONE);
        updateComposerButtons();
    }

    void updateConnectionIndicator(String summary, int dotColor) {
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(dotColor);
        statusDot.setBackground(dotBg);
        drawer.updateStatus(summary, dotColor);
    }

    void showThinkingIndicator(String sisterKey) {
        hideThinkingIndicator();
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        int accent = SisterRegistry.parseHexColor(spec.accentHex);

        LinearLayout row = new LinearLayout(activity);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(Ui.dp(activity, 4), Ui.dp(activity, 10), Ui.dp(activity, 4), Ui.dp(activity, 12));

        View dot = new View(activity);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(accent);
        dot.setBackground(dotBg);
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(Ui.dp(activity, 8), Ui.dp(activity, 8));
        dlp.setMargins(0, 0, Ui.dp(activity, 8), 0);
        row.addView(dot, dlp);

        TextView label = Ui.text(activity, spec.name + " is gathering her thoughts...", 13.5f, Ui.mutedColor(activity));
        label.setTypeface(Ui.SERIF_DISPLAY);
        label.setPadding(0, 0, 0, 0);
        row.addView(label);

        thinkingRow = row;
        chatFeed.addView(row);
    }

    void hideThinkingIndicator() {
        if (thinkingRow != null) {
            chatFeed.removeView(thinkingRow);
            thinkingRow = null;
        }
    }

    private void updateComposerButtons() {
        String typed = typedInput.getText() == null ? "" : typedInput.getText().toString().trim();
        boolean canSend = !typed.isEmpty() || hasAttachment;
        sendBtn.setVisibility(canSend ? View.VISIBLE : View.GONE);
        liveBtn.setVisibility(canSend ? View.GONE : View.VISIBLE);
    }

    LinearLayout buildWelcomeCanvas(String activeSisterKey) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(activeSisterKey);
        boolean dark = Ui.isDark(activity);
        int accent = SisterRegistry.parseHexColor(spec.accentHex);
        int inkPrimary = Ui.textColor(activity);
        int inkMuted = Ui.mutedColor(activity);
        int cardFill = Ui.panelColor(activity);
        int goldColor = Ui.resolveColor(activity, Ui.GOLD);
        int rubyColor = Ui.resolveColor(activity, Ui.RUBY);
        int tealColor = Ui.resolveColor(activity, Ui.CYAN);
        int emeraldColor = Ui.resolveColor(activity, Ui.GREEN);
        int cardBorder = Ui.withAlpha(goldColor, dark ? 76 : 96);

        LinearLayout wrap = new LinearLayout(activity);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setGravity(Gravity.CENTER_HORIZONTAL);
        wrap.setPadding(Ui.dp(activity, 4), Ui.dp(activity, 28), Ui.dp(activity, 4), Ui.dp(activity, 12));

        ZoeCrestView crest = new ZoeCrestView(activity);
        crest.setId(R.id.home_crest_view);
        LinearLayout.LayoutParams crestLp = new LinearLayout.LayoutParams(Ui.dp(activity, 88), Ui.dp(activity, 88));
        crestLp.setMargins(0, 0, 0, Ui.dp(activity, 16));
        wrap.addView(crest, crestLp);

        TextView headline = Ui.text(activity, "Hi, I'm " + spec.name, 29f, inkPrimary);
        headline.setTypeface(Ui.SERIF_DISPLAY);
        headline.setLetterSpacing(-0.015f);
        headline.setGravity(Gravity.CENTER);
        headline.setPadding(0, 0, 0, Ui.dp(activity, 6));
        if ("zoe".equals(spec.key)) {
            Ui.applyGeminiGreetingShader(headline);
        }
        wrap.addView(headline);

        String subline = "zoe".equals(spec.key)
                ? "Ready at your side, completely offline.\nWhat shall we explore or build together today?"
                : spec.role;
        TextView sub = Ui.text(activity, subline, 14f, inkMuted);
        sub.setGravity(Gravity.CENTER);
        sub.setPadding(Ui.dp(activity, 14), 0, Ui.dp(activity, 14), Ui.dp(activity, 24));
        wrap.addView(sub);

        // 2x2 Symmetrical Illuminated Folio Capability Showcase Grid
        LinearLayout grid = new LinearLayout(activity);
        grid.setId(R.id.home_quick_cards);
        grid.setOrientation(LinearLayout.VERTICAL);

        LinearLayout row1 = new LinearLayout(activity);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        row1.addView(capabilityCard(
                "◎", tealColor, "Live Vision", "Show Zoe your camera",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenLiveVision()),
                gridCardLp(true));
        row1.addView(capabilityCard(
                "◉", rubyColor, "Talk Live", "Hands-free voice orb",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenLiveVoice()),
                gridCardLp(false));
        grid.addView(row1);

        LinearLayout row2 = new LinearLayout(activity);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams row2Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        row2Lp.setMargins(0, Ui.dp(activity, 10), 0, 0);
        row2.addView(capabilityCard(
                "✿", goldColor, "9 Sisters", "Switch across the council",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenSisterPicker()),
                gridCardLp(true));
        row2.addView(capabilityCard(
                "◈", emeraldColor, "3D Brain", "Dorothy 3D showcase",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenBrainObservatory()),
                gridCardLp(false));
        grid.addView(row2, row2Lp);

        LinearLayout row3 = new LinearLayout(activity);
        row3.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams row3Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        row3Lp.setMargins(0, Ui.dp(activity, 10), 0, 0);
        LinearLayout ablationCard = capabilityCard(
                "◆", rubyColor, "Ablation RE", "Offline binary & APK lab",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenAblation());
        ablationCard.setId(R.id.home_open_ablation_btn);
        row3.addView(ablationCard, gridCardLp(true));
        row3.addView(capabilityCard(
                "⌂", tealColor, "Zoe OS Shell", "Control deck & storage",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenHomeShell()),
                gridCardLp(false));
        grid.addView(row3, row3Lp);

        LinearLayout row4 = new LinearLayout(activity);
        row4.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams row4Lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        row4Lp.setMargins(0, Ui.dp(activity, 10), 0, 0);
        row4.addView(capabilityCard(
                "▶", tealColor, "Fieldglass Video", "Upload video to Zoe & Talk",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenFieldglass()),
                gridCardLp(true));
        row4.addView(capabilityCard(
                "◇", goldColor, "Zoe 3D Presence", "Living Presence atelier",
                cardFill, cardBorder, inkPrimary, inkMuted, () -> actions.onOpenBodyPresence()),
                gridCardLp(false));
        grid.addView(row4, row4Lp);

        LinearLayout.LayoutParams gridLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        gridLp.setMargins(0, 0, 0, Ui.dp(activity, 18));
        wrap.addView(grid, gridLp);

        // Scrollable warm starter prompt chips (>= 48dp tap height)
        HorizontalScrollView promptScroll = new HorizontalScrollView(activity);
        promptScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout promptRow = new LinearLayout(activity);
        promptRow.setOrientation(LinearLayout.HORIZONTAL);
        String[] prompts = {
                "Help me think through a hard idea",
                "Show me the 9 Sisters",
                "Explain Kloster A_tau(p)",
                "What can you do offline?"
        };
        for (String p : prompts) {
            TextView chip = Ui.text(activity, p, 13f, inkPrimary);
            chip.setTypeface(Ui.SANS_MEDIUM);
            chip.setGravity(Gravity.CENTER_VERTICAL);
            chip.setMinHeight(Ui.dp(activity, 48));
            chip.setMinimumHeight(Ui.dp(activity, 48));
            chip.setPadding(Ui.dp(activity, 16), Ui.dp(activity, 10), Ui.dp(activity, 16), Ui.dp(activity, 10));
            chip.setBackground(Ui.outlinedPillDrawable(activity, cardFill, cardBorder, Ui.withAlpha(accent, 48), 24));
            Ui.attachPressSpring(chip);
            chip.setOnClickListener(Ui.withHaptic(v -> actions.onStarterSelected(p)));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.setMargins(0, 0, Ui.dp(activity, 8), 0);
            promptRow.addView(chip, clp);
        }
        promptScroll.addView(promptRow);
        wrap.addView(promptScroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        return wrap;
    }

    private LinearLayout.LayoutParams gridCardLp(boolean isLeft) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(isLeft ? 0 : Ui.dp(activity, 5), 0, isLeft ? Ui.dp(activity, 5) : 0, 0);
        return lp;
    }

    private LinearLayout capabilityCard(
            String glyph,
            int accent,
            String title,
            String subtitle,
            int fill,
            int border,
            int inkPrimary,
            int inkMuted,
            Runnable onClick) {
        LinearLayout card = new LinearLayout(activity);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(Ui.dp(activity, 14), Ui.dp(activity, 14), Ui.dp(activity, 14), Ui.dp(activity, 14));
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setColor(fill);
        cardBg.setStroke(Ui.strokePx(activity, 0.9f), border);
        cardBg.setCornerRadius(Ui.dp(activity, 18));
        GradientDrawable mask = new GradientDrawable();
        mask.setColor(Color.WHITE);
        mask.setCornerRadius(Ui.dp(activity, 18));
        card.setBackground(new android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(Ui.withAlpha(accent, 44)), cardBg, mask));
        card.setClickable(true);
        card.setFocusable(true);
        Ui.attachPressSpring(card);

        TextView icon = new TextView(activity);
        icon.setText(glyph);
        icon.setTextSize(15f);
        icon.setTextColor(accent);
        icon.setGravity(Gravity.CENTER);
        GradientDrawable badge = new GradientDrawable();
        badge.setShape(GradientDrawable.OVAL);
        badge.setColor(Ui.withAlpha(accent, 34));
        icon.setBackground(badge);
        LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(Ui.dp(activity, 32), Ui.dp(activity, 32));
        ilp.setMargins(0, 0, 0, Ui.dp(activity, 10));
        card.addView(icon, ilp);

        TextView t = Ui.text(activity, title, 14.5f, inkPrimary);
        t.setTypeface(Ui.SANS_MEDIUM);
        t.setPadding(0, 0, 0, Ui.dp(activity, 2));
        card.addView(t);

        TextView s = Ui.text(activity, subtitle, 12f, inkMuted);
        s.setSingleLine(true);
        s.setEllipsize(TextUtils.TruncateAt.END);
        s.setPadding(0, 0, 0, 0);
        card.addView(s);

        card.setOnClickListener(Ui.withHaptic(v -> onClick.run()));
        return card;
    }

    LinearLayout buildMessageView(ChatHistoryStore.ChatMessage msg) {
        boolean isUser = "user".equals(msg.role);
        boolean dark = Ui.isDark(activity);
        int inkPrimary = Ui.textColor(activity);
        int inkMuted = Ui.mutedColor(activity);
        int tealAccent = Ui.resolveColor(activity, Ui.CYAN);
        int goldAccent = Ui.resolveColor(activity, Ui.GOLD);

        LinearLayout row = new LinearLayout(activity);
        row.setOrientation(LinearLayout.VERTICAL);
        row.setPadding(0, Ui.dp(activity, 6), 0, Ui.dp(activity, 10));

        if (isUser) {
            row.setGravity(Gravity.END);
            TextView bubble = new TextView(activity);
            bubble.setText(msg.text);
            bubble.setTextSize(15.5f);
            bubble.setLineSpacing(Ui.dp(activity, 3), 1.0f);
            bubble.setTextColor(inkPrimary);
            bubble.setTextIsSelectable(true);
            bubble.setPadding(Ui.dp(activity, 16), Ui.dp(activity, 11), Ui.dp(activity, 16), Ui.dp(activity, 11));
            GradientDrawable bg = new GradientDrawable();
            bg.setColor(Ui.tonalWellColor(activity));
            bg.setStroke(Ui.strokePx(activity, 0.8f), Ui.withAlpha(goldAccent, dark ? 64 : 84));
            bg.setCornerRadius(Ui.dp(activity, 20));
            bubble.setBackground(bg);

            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMargins(Ui.dp(activity, 48), 0, 0, 0);
            row.addView(bubble, lp);
            return row;
        }

        // Sister reply: clean borderless fine-press editorial layout
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(msg.sisterId);
        int accent = SisterRegistry.parseHexColor(spec.accentHex);

        LinearLayout metaRow = new LinearLayout(activity);
        metaRow.setOrientation(LinearLayout.HORIZONTAL);
        metaRow.setGravity(Gravity.CENTER_VERTICAL);
        metaRow.setPadding(0, 0, 0, Ui.dp(activity, 4));

        View dot = new View(activity);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(accent);
        dot.setBackground(dotBg);
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(Ui.dp(activity, 8), Ui.dp(activity, 8));
        dlp.setMargins(0, 0, Ui.dp(activity, 7), 0);
        metaRow.addView(dot, dlp);

        String metaText = spec.name;
        if (msg.provider != null && !msg.provider.trim().isEmpty() && !msg.provider.equalsIgnoreCase(spec.name)) {
            metaText = msg.provider;
        }
        if (msg.latencyMs > 0) {
            metaText += " · " + msg.latencyMs + "ms";
        }
        TextView metaLbl = Ui.text(activity, metaText, 12f, inkMuted);
        metaLbl.setTypeface(Ui.SANS_MEDIUM);
        metaLbl.setPadding(0, 0, 0, 0);
        metaRow.addView(metaLbl);
        row.addView(metaRow);

        TextView body = new TextView(activity);
        body.setText(Ui.formatRichText(activity, msg.text));
        body.setTextSize(15.5f);
        body.setLineSpacing(Ui.dp(activity, 4), 1.0f);
        body.setTextColor(inkPrimary);
        body.setTextIsSelectable(true);
        body.setPadding(Ui.dp(activity, 2), Ui.dp(activity, 2), Ui.dp(activity, 4), Ui.dp(activity, 6));
        row.addView(body);

        if (msg.claraNote != null && !msg.claraNote.trim().isEmpty()) {
            TextView claraTv = Ui.text(activity, "Clara Check: " + msg.claraNote.trim(), 12f, tealAccent);
            claraTv.setPadding(Ui.dp(activity, 12), Ui.dp(activity, 8), Ui.dp(activity, 12), Ui.dp(activity, 8));
            GradientDrawable cbg = new GradientDrawable();
            cbg.setColor(Ui.withAlpha(tealAccent, dark ? 26 : 16));
            cbg.setStroke(Ui.strokePx(activity, 0.8f), Ui.withAlpha(tealAccent, 90));
            cbg.setCornerRadius(Ui.dp(activity, 12));
            claraTv.setBackground(cbg);
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.setMargins(0, Ui.dp(activity, 2), 0, Ui.dp(activity, 6));
            row.addView(claraTv, clp);
        }

        // Quiet action row below each reply
        LinearLayout actionsRow = new LinearLayout(activity);
        actionsRow.setOrientation(LinearLayout.HORIZONTAL);
        actionsRow.setGravity(Gravity.CENTER_VERTICAL);

        actionsRow.addView(subtleActionPill("🔊 Listen", inkMuted, () -> actions.onSpeakReply(msg.text, spec.key)));
        actionsRow.addView(subtleActionPill("📋 Copy", inkMuted, () -> actions.onCopyReply(msg.text)));
        if (msg.provider != null && msg.provider.contains("Dorothy")) {
            actionsRow.addView(subtleActionPill("◈ Open 3D Brain", goldAccent,
                    () -> actions.onOpenBrainFocus(msg.text)));
        }
        row.addView(actionsRow);

        return row;
    }

    private TextView subtleActionPill(String label, int color, Runnable onClick) {
        TextView tv = Ui.text(activity, label, 12f, color);
        tv.setMinHeight(Ui.dp(activity, 40));
        tv.setGravity(Gravity.CENTER_VERTICAL);
        tv.setPadding(Ui.dp(activity, 10), Ui.dp(activity, 6), Ui.dp(activity, 12), Ui.dp(activity, 6));
        tv.setOnClickListener(Ui.withHaptic(v -> onClick.run()));
        return tv;
    }

    void styleBrainModeStrip(int modeOrdinal, boolean webOn, boolean workstationReachable, boolean frontierReady) {
        boolean dark = Ui.isDark(activity);
        int ruby = Ui.resolveColor(activity, Ui.RUBY);
        int teal = Ui.resolveColor(activity, Ui.CYAN);
        int gold = Ui.resolveColor(activity, Ui.GOLD);
        int emerald = Ui.resolveColor(activity, Ui.GREEN);
        if (modeAutoBtn != null) {
            Button[] modes = {modeAutoBtn, modeStemBtn, modeLocalLlmBtn, modeLabBtn, modeCloudBtn};
            for (int i = 0; i < modes.length; i++) {
                if (modes[i] == null) continue;
                boolean active = i == modeOrdinal;
                modes[i].setBackground(Ui.outlinedPillDrawable(
                        activity,
                        active ? ruby : Ui.tonalWellColor(activity),
                        active ? ruby : Ui.dividerColor(activity),
                        Ui.withAlpha(ruby, 44),
                        16));
                modes[i].setTextColor(active ? (dark ? Color.rgb(17, 7, 14) : Color.WHITE) : Ui.textColor(activity));
            }
        }
        if (webToggleBtn != null) {
            webToggleBtn.setText(webOn ? "Web: On" : "Web: Off");
        }
        int dotColor = frontierReady ? emerald : (workstationReachable ? teal : gold);
        String label = frontierReady
                ? "Workstation Pro Vision Linked"
                : (workstationReachable ? "Workstation Lab Linked" : "On-Device Ready · Offline Atelier");
        updateConnectionIndicator(label, dotColor);
    }

    void showAttachSheet(
            Runnable onTakePhoto,
            Runnable onPickPhoto,
            Runnable onPickVideo,
            Runnable onOpenLiveVision,
            Runnable onTeachObject,
            Runnable onOpenBrain,
            Runnable onSwitchSister,
            Runnable onOpenSettings) {
        int bg = Ui.panelColor(activity);
        int ink = Ui.textColor(activity);
        int muted = Ui.mutedColor(activity);
        int ruby = Ui.resolveColor(activity, Ui.RUBY);
        int teal = Ui.resolveColor(activity, Ui.CYAN);
        int gold = Ui.resolveColor(activity, Ui.GOLD);
        int emerald = Ui.resolveColor(activity, Ui.GREEN);

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        root.setPadding(Ui.dp(activity, 18), Ui.dp(activity, 18), Ui.dp(activity, 18), Ui.dp(activity, 14));

        TextView head = Ui.text(activity, "Add to chat or open capability", 16.5f, ink);
        head.setTypeface(Ui.SERIF_DISPLAY);
        head.setPadding(Ui.dp(activity, 4), 0, 0, Ui.dp(activity, 12));
        root.addView(head);

        AlertDialog dialog = new AlertDialog.Builder(activity).setView(root).create();

        root.addView(sheetRow("📷", teal, "Take Photo", "Snap a photo to analyze pixels", ink, muted, () -> { dialog.dismiss(); onTakePhoto.run(); }));
        root.addView(sheetRow("🖼", teal, "Photo Gallery", "Ask Zoe about a saved photo", ink, muted, () -> { dialog.dismiss(); onPickPhoto.run(); }));
        root.addView(sheetRow("🎥", ruby, "Record Video", "Capture video for Talk or Fieldglass", ink, muted, () -> { dialog.dismiss(); actions.onRecordVideo(); }));
        root.addView(sheetRow("🎞", gold, "Video Clip", "Inspect keyframes & stream <=128 MiB", ink, muted, () -> { dialog.dismiss(); onPickVideo.run(); }));
        root.addView(sheetRow("▶", teal, "Fieldglass Video Upload", "Upload up to 512 MiB & inspect artifacts", ink, muted, () -> { dialog.dismiss(); actions.onOpenFieldglass(); }));
        root.addView(sheetRow("◎", ruby, "Live Guided Vision", "Full-bleed real-time camera & voice", ink, muted, () -> { dialog.dismiss(); onOpenLiveVision.run(); }));
        root.addView(sheetRow("✦", emerald, "Teach Zoe Object", "Save attached photo to visual memory", ink, muted, () -> { dialog.dismiss(); onTeachObject.run(); }));
        root.addView(sheetRow("◈", gold, "Dorothy 3D Brain", "Interactive 3D MNI152 observatory", ink, muted, () -> { dialog.dismiss(); onOpenBrain.run(); }));
        root.addView(sheetRow("◇", gold, "Zoe 3D Presence", "Offline Living Presence atelier", ink, muted, () -> { dialog.dismiss(); actions.onOpenBodyPresence(); }));
        root.addView(sheetRow("✿", ruby, "Switch Sister", "Choose among Zoe, 9 Sisters & Clara", ink, muted, () -> { dialog.dismiss(); onSwitchSister.run(); }));
        root.addView(sheetRow("⚙", muted, "Settings & Modes", "Brain routing, accessibility & theme", ink, muted, () -> { dialog.dismiss(); onOpenSettings.run(); }));

        if (dialog.getWindow() != null) {
            GradientDrawable win = new GradientDrawable();
            win.setColor(bg);
            win.setStroke(Ui.strokePx(activity, 0.9f), Ui.withAlpha(gold, 90));
            win.setCornerRadius(Ui.dp(activity, 22));
            dialog.getWindow().setBackgroundDrawable(win);
        }
        dialog.show();
    }

    private LinearLayout sheetRow(String glyph, int accent, String title, String sub, int ink, int muted, Runnable onClick) {
        LinearLayout row = new LinearLayout(activity);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(Ui.dp(activity, 8), Ui.dp(activity, 9), Ui.dp(activity, 8), Ui.dp(activity, 9));
        row.setBackground(Ui.tonalPillDrawable(activity, Color.TRANSPARENT, Ui.withAlpha(accent, 42), 12));

        TextView icon = new TextView(activity);
        icon.setText(glyph);
        icon.setTextSize(15f);
        icon.setTextColor(accent);
        icon.setGravity(Gravity.CENTER);
        GradientDrawable badge = new GradientDrawable();
        badge.setShape(GradientDrawable.OVAL);
        badge.setColor(Ui.withAlpha(accent, 34));
        icon.setBackground(badge);
        LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(Ui.dp(activity, 34), Ui.dp(activity, 34));
        ilp.setMargins(0, 0, Ui.dp(activity, 12), 0);
        row.addView(icon, ilp);

        LinearLayout col = new LinearLayout(activity);
        col.setOrientation(LinearLayout.VERTICAL);
        TextView t = Ui.text(activity, title, 14f, ink);
        t.setTypeface(Ui.SANS_MEDIUM);
        t.setPadding(0, 0, 0, 0);
        col.addView(t);
        TextView s = Ui.text(activity, sub, 11.5f, muted);
        s.setPadding(0, 0, 0, 0);
        col.addView(s);
        row.addView(col, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row.setOnClickListener(v -> onClick.run());
        return row;
    }

    void showTeachAttachmentDialog(String suggestedLabel, java.util.function.Consumer<String> onConfirm) {
        EditText input = Ui.input(activity, suggestedLabel == null ? "" : suggestedLabel, "Object name (e.g. my coffee mug)");
        new AlertDialog.Builder(activity)
                .setTitle("Teach Zoe this object")
                .setMessage("Zoe saves a compact offline visual signature on this phone.")
                .setView(input)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Save", (d, w) -> onConfirm.accept(input.getText() == null ? "" : input.getText().toString()))
                .show();
    }

    void showSettingsSheet(
            int modeOrdinal,
            boolean webOn,
            boolean workstationReachable,
            boolean frontierReady,
            boolean captionMode,
            boolean autoSpeakTyped,
            boolean useNativeVoice,
            List<String> voiceLabels,
            int selectedVoiceIndex,
            SettingsCallbacks cb) {
        int bg = Ui.panelColor(activity);
        ScrollView sv = new ScrollView(activity);
        LinearLayout box = Ui.vertical(activity);
        box.setBackground(Ui.cardBackground(activity, 22));
        box.setPadding(Ui.dp(activity, 18), Ui.dp(activity, 18), Ui.dp(activity, 18), Ui.dp(activity, 18));

        TextView head = Ui.text(activity, "Zoe Settings & Brain Routing", 18f, Ui.textColor(activity));
        head.setTypeface(Ui.SERIF_DISPLAY);
        box.addView(head);

        box.addView(Ui.section(activity, "Brain Mode"));
        modeAutoBtn = Ui.button(activity, "Auto", v -> cb.onSelectMode(0));
        modeAutoBtn.setId(R.id.conversation_mode_auto);
        modeStemBtn = Ui.button(activity, "Offline Safe", v -> cb.onSelectMode(1));
        modeStemBtn.setId(R.id.conversation_mode_stem);
        modeLocalLlmBtn = Ui.button(activity, "Qwen 1.5B", v -> cb.onSelectMode(2));
        modeLocalLlmBtn.setId(R.id.conversation_mode_local_llm);
        modeLabBtn = Ui.button(activity, "Workstation", v -> cb.onSelectMode(3));
        modeLabBtn.setId(R.id.conversation_mode_lab);
        modeCloudBtn = Ui.button(activity, "Cloud API", v -> cb.onSelectMode(4));
        modeCloudBtn.setId(R.id.conversation_mode_cloud);
        box.addView(Ui.buttonRow(activity, modeAutoBtn, modeStemBtn, modeLocalLlmBtn));
        box.addView(Ui.buttonRow(activity, modeLabBtn, modeCloudBtn));

        box.addView(Ui.section(activity, "Capabilities & Accessibility"));
        webToggleBtn = Ui.button(activity, webOn ? "Web: On" : "Web: Off", v -> cb.onToggleWeb());
        webToggleBtn.setId(R.id.conversation_web_toggle);
        captionToggle = Ui.button(activity, captionMode ? "Caption Mode: On" : "Caption Mode: Off", v -> cb.onToggleCaptions());
        captionToggle.setId(R.id.conversation_captions);
        box.addView(Ui.buttonRow(activity, webToggleBtn, captionToggle));

        Button autoSpeakBtn = Ui.button(activity, autoSpeakTyped ? "Auto-Speak Typed: On" : "Auto-Speak Typed: Off", v -> {
            cb.onToggleAutoSpeak();
            ((Button) v).setText(((Button) v).getText().toString().endsWith("On") ? "Auto-Speak Typed: Off" : "Auto-Speak Typed: On");
        });
        Button themeBtn = Ui.button(activity, "Theme: " + Ui.themeLabel(activity), v -> cb.onToggleTheme());
        box.addView(Ui.buttonRow(activity, autoSpeakBtn, themeBtn));

        box.addView(Ui.section(activity, "Voice Engine"));
        voicePicker = new Spinner(activity);
        voicePicker.setId(R.id.conversation_voice);
        voicePicker.setAdapter(Ui.spinnerAdapter(activity, voiceLabels));
        if (selectedVoiceIndex >= 0 && selectedVoiceIndex < voiceLabels.size()) {
            voicePicker.setSelection(selectedVoiceIndex);
        }
        voicePicker.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, View view, int pos, long id) { cb.onSelectVoiceIndex(pos); }
            @Override public void onNothingSelected(AdapterView<?> parent) {}
        });
        box.addView(voicePicker);

        Button voiceToggle = Ui.button(activity, useNativeVoice ? "Voice: Zoe Synth" : "Voice: OS TTS", Ui.COBALT, v -> {
            boolean next = cb.onToggleNativeVoice();
            ((Button) v).setText(next ? "Voice: Zoe Synth" : "Voice: OS TTS");
        });
        Button singBtn = Ui.button(activity, "Sing Zoe", Ui.RUBY, v -> cb.onSingZoe());
        box.addView(Ui.buttonRow(activity, voiceToggle, singBtn));

        box.addView(Ui.section(activity, "Optional Cloud / Gemini Live Key"));
        MultiAiClient.Provider[] allProviders = MultiAiClient.Provider.values();
        List<String> providerNames = new ArrayList<>();
        MultiAiClient.Provider currentProv = MultiAiClient.activeProvider(activity);
        int selectedProvIdx = 0;
        for (int i = 0; i < allProviders.length; i++) {
            providerNames.add(allProviders[i].displayName);
            if (allProviders[i] == currentProv) selectedProvIdx = i;
        }
        Spinner providerSpinner = new Spinner(activity);
        providerSpinner.setAdapter(Ui.spinnerAdapter(activity, providerNames));
        providerSpinner.setSelection(selectedProvIdx);
        box.addView(providerSpinner);

        EditText keyField = Ui.input(activity, MultiAiClient.savedKey(activity, currentProv), "Optional API Key (stays private on device)");
        EditText modelField = Ui.input(activity, MultiAiClient.savedModel(activity, currentProv), "Model ID");
        box.addView(keyField);
        box.addView(modelField);
        box.addView(Ui.primaryButton(activity, "Save & Activate", Ui.COBALT, v -> cb.onSaveCloud(
                allProviders[providerSpinner.getSelectedItemPosition()],
                keyField.getText().toString(),
                modelField.getText().toString())));

        box.addView(Ui.section(activity, "NuClide Atelier · Creative Intelligence"));
        TextView pricingNote = Ui.text(
                activity,
                "Commercial Atelier & Studio Licensing: on-device 1.5B, 9 Sisters Council, Dorothy 3D Brain, Zoe Living Presence, accessibility, and optional BYOK. "
                        + "Atelier hardware kits & commercial licenses at nuclide-research.com/shop/.",
                12f,
                Ui.mutedColor(activity));
        box.addView(pricingNote);
        Button sitePricingBtn = Ui.button(activity, "nuclide-research.com/shop/", Ui.resolveColor(activity, Ui.CYAN),
                v -> actions.onOpenBrowserUrl("https://nuclide-research.com/shop/"));
        Button sponsorBtn = Ui.button(activity, "Sponsor (0% Fee)", Ui.resolveColor(activity, Ui.RUBY),
                v -> actions.onOpenBrowserUrl("https://github.com/sponsors/Nicholas-Michael-Kloster"));
        box.addView(Ui.buttonRow(activity, sitePricingBtn, sponsorBtn));

        styleBrainModeStrip(modeOrdinal, webOn, workstationReachable, frontierReady);

        final AlertDialog dialog = new AlertDialog.Builder(activity).setView(sv).create();
        box.addView(Ui.button(activity, "Done", Ui.MUTED, v -> dialog.dismiss()));
        sv.addView(box);
        dialog.show();
        if (dialog.getWindow() != null) {
            dialog.getWindow().setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        }
    }

    private static TextView headerIconButton(Context ctx, String glyph, String desc, int color, OnClickListener listener) {
        TextView tv = new TextView(ctx);
        tv.setText(glyph);
        tv.setTextSize(20f);
        tv.setTextColor(color);
        tv.setGravity(Gravity.CENTER);
        tv.setMinWidth(Ui.dp(ctx, 48));
        tv.setMinimumWidth(Ui.dp(ctx, 48));
        tv.setMinHeight(Ui.dp(ctx, 48));
        tv.setMinimumHeight(Ui.dp(ctx, 48));
        tv.setContentDescription(desc);
        tv.setBackground(Ui.tonalPillDrawable(ctx, Color.TRANSPARENT, Ui.withAlpha(color, 34), 24));
        Ui.attachPressSpring(tv);
        tv.setOnClickListener(Ui.withHaptic(listener));
        return tv;
    }

    private static TextView circleActionButton(
            Context ctx, String glyph, String desc, int fillColor, int textColor, float textSp, OnClickListener listener) {
        TextView tv = new TextView(ctx);
        tv.setText(glyph);
        tv.setTextSize(textSp);
        tv.setTextColor(textColor);
        tv.setGravity(Gravity.CENTER);
        tv.setMinWidth(Ui.dp(ctx, 48));
        tv.setMinimumWidth(Ui.dp(ctx, 48));
        tv.setMinHeight(Ui.dp(ctx, 48));
        tv.setMinimumHeight(Ui.dp(ctx, 48));
        tv.setContentDescription(desc);
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(fillColor);
        tv.setBackground(bg);
        Ui.attachPressSpring(tv);
        tv.setOnClickListener(Ui.withHaptic(listener));
        return tv;
    }

    static void executeOsAction(ConversationActivity act, OsToolsBridge.ActionSuggestion action, Runnable onToggleTorch, TextView status) {
        if (action == null || !action.isActionable()) return;
        try {
            switch (action.kind) {
                case NAVIGATE -> {
                    Intent nav = new Intent(Intent.ACTION_VIEW, Uri.parse(OsToolsBridge.androidNavigationUri(action.query)))
                            .setPackage(OsToolsBridge.GOOGLE_MAPS_PACKAGE);
                    try { act.startActivity(nav); } catch (ActivityNotFoundException f) {
                        act.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(OsToolsBridge.googleMapsSearchUrl(action.query))));
                    }
                }
                case MAP_SEARCH -> act.startActivity(new Intent(Intent.ACTION_VIEW,
                        Uri.parse(OsToolsBridge.androidGeoSearchUri(action.query, 0, 0, false))));
                case OPEN_LOCATION -> act.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0")));
                case OPEN_SAFETY -> {
                    Intent hub = act.getPackageManager().getLaunchIntentForPackage(OsToolsBridge.PIXEL_SAFETY_PACKAGE);
                    act.startActivity(hub != null ? hub : new Intent(Intent.ACTION_DIAL, Uri.parse("tel:911")));
                }
                case TOGGLE_TORCH -> onToggleTorch.run();
                case SET_TIMER -> act.startActivity(new Intent(android.provider.AlarmClock.ACTION_SET_TIMER)
                        .putExtra(android.provider.AlarmClock.EXTRA_LENGTH, action.seconds)
                        .putExtra(android.provider.AlarmClock.EXTRA_MESSAGE, "Zoe timer"));
                case SET_ALARM -> act.startActivity(new Intent(android.provider.AlarmClock.ACTION_SET_ALARM)
                        .putExtra(android.provider.AlarmClock.EXTRA_HOUR, action.hour)
                        .putExtra(android.provider.AlarmClock.EXTRA_MINUTES, action.minute));
                default -> { }
            }
        } catch (ActivityNotFoundException error) {
            status.setText("No built-in app was available for that action on this device.");
            status.setVisibility(View.VISIBLE);
        }
    }

    static boolean toggleFlashlight(Context ctx, boolean currentOn, TextView status) {
        android.hardware.camera2.CameraManager cm =
                (android.hardware.camera2.CameraManager) ctx.getSystemService(Context.CAMERA_SERVICE);
        if (cm == null) return currentOn;
        try {
            for (String id : cm.getCameraIdList()) {
                if (Boolean.TRUE.equals(cm.getCameraCharacteristics(id)
                        .get(android.hardware.camera2.CameraCharacteristics.FLASH_INFO_AVAILABLE))) {
                    boolean next = !currentOn;
                    cm.setTorchMode(id, next);
                    status.setText(next ? "Flashlight turned on." : "Flashlight turned off.");
                    status.setVisibility(View.VISIBLE);
                    return next;
                }
            }
        } catch (Exception ignored) {}
        return currentOn;
    }

    static List<android.speech.tts.Voice> loadEnglishOfflineVoices(android.speech.tts.TextToSpeech tts) {
        List<android.speech.tts.Voice> out = new ArrayList<>();
        if (tts == null) return out;
        java.util.Set<android.speech.tts.Voice> avail = tts.getVoices();
        if (avail != null) {
            for (android.speech.tts.Voice v : avail) {
                if (v != null && v.getLocale() != null && "en".equalsIgnoreCase(v.getLocale().getLanguage())
                        && !v.isNetworkConnectionRequired()) out.add(v);
            }
        }
        return out;
    }

    void confirmClearAllChats(int count, Runnable onConfirm) {
        new AlertDialog.Builder(activity)
                .setTitle("Clear all chats?")
                .setMessage("This deletes all " + count + " saved conversations on this device.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Clear all", (d, w) -> onConfirm.run())
                .show();
    }

    void updatePlanView(
            List<OsToolsBridge.ActionSuggestion> plan,
            List<OsToolsBridge.ActionSuggestion> pendingPlan,
            java.util.function.Consumer<OsToolsBridge.ActionSuggestion> onExec,
            Runnable onScrollBottom) {
        if (plan.isEmpty()) return;
        pendingPlan.clear();
        pendingPlan.addAll(plan);
        extraPlanSteps.removeAllViews();
        OsToolsBridge.ActionSuggestion first = plan.get(0);
        osActionBtn.setText(plan.size() > 1 ? "Step 1: " + first.label : first.label);
        osActionBtn.setTag(first);
        for (int i = 1; i < plan.size(); i++) {
            OsToolsBridge.ActionSuggestion step = plan.get(i);
            extraPlanSteps.addView(Ui.button(activity, "Step " + (i + 1) + ": " + step.label, Ui.GREEN, v -> onExec.accept(step)));
        }
        osActionBar.setVisibility(View.VISIBLE);
        onScrollBottom.run();
    }

    interface ReplySink {
        void deliver(String reply, String badge, String glassBox, long latencyMs,
                     String statusNote, boolean voiceTurn, List<String> sources, String sisterKey, String claraNote);
        void fallbackStem(String prompt, String note, boolean voiceTurn);
    }

    static void runMediaVisionTurn(
            ConversationActivity act,
            ConversationTurnRouter turnRouter,
            OnDeviceLlmEngine localLlm,
            MediaChatHelper.MediaAttachment att,
            String prompt,
            String sisterKey,
            boolean clara,
            boolean workstationReachable,
            boolean romeReachable,
            List<ChatHistoryStore.ChatMessage> hist,
            String memorySummary,
            boolean voiceTurn,
            ReplySink sink) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        long t0 = System.currentTimeMillis();
        String safeOfflineReport = AblationDefensiveShield.sanitizeUntrustedVisionText(att.offlineReport)
                .formatForPromptContext();
        String safePromptForByok = AblationDefensiveShield.redactSecretsForEgress(prompt).redactedText;
        String geminiKey = MultiAiClient.savedKey(act, MultiAiClient.Provider.GEMINI);
        String videoCapNote = "";
        if ("video".equals(att.kind) && att.sourceUri != null && workstationReachable) {
            if (att.sizeBytes <= 0L || att.sizeBytes <= FieldglassClient.AUTO_TALK_UPLOAD_CAP_BYTES) {
                FieldglassClient fgClient = new FieldglassClient();
                String endpoint = ElizaGemClient.savedEndpoint(act);
                String fgPrompt = safePromptForByok.isEmpty()
                        ? "Analyze this video with Fieldglass and summarize key visual details."
                        : safePromptForByok;
                FieldglassClient.UploadResult fgRes = fgClient.uploadVideo(
                        act,
                        endpoint,
                        att.sourceUri,
                        att.displayName,
                        fgPrompt,
                        sisterKey,
                        !geminiKey.isEmpty(),
                        null);
                if (fgRes.ok) {
                    String replyText = fgRes.zoeReply.isEmpty() ? fgRes.buildSummaryText() : fgRes.zoeReply;
                    String glass = String.format(java.util.Locale.US,
                            "Fieldglass %s · sharp=%.1f · A_%.2f=%d · %d frames",
                            fgRes.jobId, fgRes.laplacianSharpness, fgRes.tau,
                            fgRes.klosterATau, fgRes.frameCountSampled);
                    long dt = System.currentTimeMillis() - t0;
                    String claraNote = (clara || spec.isPeer)
                            ? ZoeBrainEngine.buildClaraEpistemicNote(spec, prompt, null)
                            : "";
                    act.runOnUiThread(() -> {
                        if (!act.isFinishing() && !act.isDestroyed()) {
                            sink.deliver(
                                    OnDeviceLlmEngine.enforceZoeSovereignty(replyText),
                                    spec.name + " · Fieldglass",
                                    glass,
                                    dt,
                                    fgRes.jobId.isEmpty() ? "" : ("Fieldglass job " + fgRes.jobId),
                                    voiceTurn,
                                    null,
                                    fgRes.sister,
                                    claraNote);
                        }
                    });
                    return;
                }
            } else {
                videoCapNote = "Video (" + FieldglassClient.formatMegabytes(att.sizeBytes)
                        + ") exceeds 128 MiB Talk cap; open Fieldglass Video Lab for up to 512 MiB.";
            }
        }
        final String statusNote = videoCapNote;
        java.io.File localModel = OnDeviceLlmEngine.findInstalledModelFile(act, OnDeviceLlmEngine.selectedModel(act));
        if (!geminiKey.isEmpty() && att.jpegBytes != null && att.jpegBytes.length > 0) {
            try {
                String r = CloudVisionClient.askVision(geminiKey, MultiAiClient.savedModel(act, MultiAiClient.Provider.GEMINI),
                        ZoeBrainEngine.buildSisterSystemPrompt(sisterKey) + "\nUser asked: " + safePromptForByok + "\nOffline:\n" + safeOfflineReport, att.jpegBytes);
                long dt = System.currentTimeMillis() - t0;
                act.runOnUiThread(() -> {
                    if (!act.isFinishing() && !act.isDestroyed()) {
                        sink.deliver(OnDeviceLlmEngine.enforceZoeSovereignty(r), spec.name + " · Gemini Vision", "Cloud Vision", dt, statusNote, voiceTurn, null, sisterKey, "");
                    }
                });
                return;
            } catch (Exception ignored) {}
        }
        if (att.jpegBytes != null && att.jpegBytes.length > 0) {
            ConversationTurnRouter.RouteInput rIn = new ConversationTurnRouter.RouteInput.Builder()
                    .setHasVisualInput(true).setWorkstationReachable(workstationReachable)
                    .setTalkBridgeReachable(true).setRomeReachable(romeReachable).build();
            ConversationTurnRouter.TurnResult vRes = turnRouter.executeWorkstationVisionTurn(
                    new ConversationTurnRouter.TurnRequest.Builder()
                            .setPrompt(prompt).setImageBytes(att.jpegBytes).setSceneContext(safeOfflineReport)
                            .setSisterKey(sisterKey).setIncludeClaraCheck(clara).setStreamVision(false)
                            .setHistory(hist).setRouteInput(rIn).build(), null);
            if (!vRes.offlineFallback && !vRes.reply.trim().isEmpty()) {
                long dt = System.currentTimeMillis() - t0;
                act.runOnUiThread(() -> {
                    if (!act.isFinishing() && !act.isDestroyed()) {
                        sink.deliver(vRes.reply, vRes.providerBadge, vRes.glassBoxSummary, dt, statusNote, voiceTurn, null, vRes.sisterKey, vRes.claraNote);
                    }
                });
                return;
            }
        }
        if (localModel != null) {
            try {
                String lbl = OnDeviceLlmEngine.modelLabelForFile(localModel);
                String mlPrompt = OnDeviceLlmEngine.buildChatMlPrompt(prompt + "\n\nVisual:\n" + safeOfflineReport,
                        hist, memorySummary, "", ZoeBrainEngine.buildSisterSystemPrompt(sisterKey));
                String r = localLlm.generateStreaming(localModel, mlPrompt, null);
                long dt = System.currentTimeMillis() - t0;
                act.runOnUiThread(() -> {
                    if (!act.isFinishing() && !act.isDestroyed()) {
                        sink.deliver(r, spec.name + " · " + lbl, "ML Kit + " + lbl, dt, statusNote, voiceTurn, null, sisterKey, "");
                    }
                });
                return;
            } catch (Exception ignored) {}
        }
        long dt = System.currentTimeMillis() - t0;
        act.runOnUiThread(() -> {
            if (!act.isFinishing() && !act.isDestroyed()) {
                sink.deliver("Offline visual inspection:\n\n" + safeOfflineReport, spec.name + " · Offline Vision", "Bundled ML Kit", dt, statusNote, voiceTurn, null, sisterKey, "");
            }
        });
    }

    static void runCloudOrLocalTurn(
            ConversationActivity act,
            OnDeviceLlmEngine localLlm,
            MultiAiClient.Provider provider,
            java.io.File localModel,
            String prompt,
            String sisterKey,
            boolean clara,
            boolean autoRouted,
            boolean useWeb,
            List<ChatHistoryStore.ChatMessage> hist,
            String memorySummary,
            boolean voiceTurn,
            ReplySink sink) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        long t0 = System.currentTimeMillis();
        WebSearchClient.SearchResult wr = useWeb ? WebSearchClient.search(prompt) : null;
        String webCtx = (wr != null && wr.hasSources()) ? wr.formatContextForPrompt(provider != null ? 1200 : 700) : "";
        List<String> badges = (wr != null && wr.hasSources()) ? wr.toSourceBadges() : null;
        if (provider != null) {
            String model = MultiAiClient.savedModel(act, provider);
            try {
                String safePrompt = AblationDefensiveShield.redactSecretsForEgress(prompt).redactedText;
                String safeMem = AblationDefensiveShield.redactSecretsForEgress(memorySummary).redactedText;
                String r = MultiAiClient.askStreaming(act, provider, safePrompt, hist, safeMem, webCtx, useWeb, ZoeBrainEngine.buildSisterSystemPrompt(sisterKey), null);
                long dt = System.currentTimeMillis() - t0;
                act.runOnUiThread(() -> {
                    if (!act.isFinishing() && !act.isDestroyed()) {
                        String cn = (clara || spec.isPeer) ? ZoeBrainEngine.buildClaraEpistemicNote(spec, prompt, null) : "";
                        sink.deliver(r, spec.name + " · " + provider.displayName, (autoRouted ? "Auto -> " : "") + model, dt, "", voiceTurn, badges, sisterKey, cn);
                    }
                });
            } catch (Exception err) {
                act.runOnUiThread(() -> { if (!act.isFinishing() && !act.isDestroyed()) sink.fallbackStem(prompt, provider.displayName + " unavailable; replied offline", voiceTurn); });
            }
            return;
        }
        String label = OnDeviceLlmEngine.modelLabelForFile(localModel);
        String fmt = OnDeviceLlmEngine.buildChatMlPrompt(prompt, hist, memorySummary, webCtx, ZoeBrainEngine.buildSisterSystemPrompt(sisterKey));
        try {
            String r = localLlm.generateStreamingWithOptionalImage(localModel, fmt, null, null);
            long dt = System.currentTimeMillis() - t0;
            act.runOnUiThread(() -> {
                if (!act.isFinishing() && !act.isDestroyed()) {
                    String cn = (clara || spec.isPeer) ? ZoeBrainEngine.buildClaraEpistemicNote(spec, prompt, null) : "";
                    sink.deliver(r.isEmpty() ? "(No output generated.)" : r, spec.name + " · " + label,
                            (autoRouted ? "Auto -> " : "") + spec.displayLabel(), dt, "", voiceTurn, badges, sisterKey, cn);
                }
            });
        } catch (Exception err) {
            act.runOnUiThread(() -> { if (!act.isFinishing() && !act.isDestroyed()) sink.fallbackStem(prompt, "", voiceTurn); });
        }
    }

    static String speechErrorLabel(int error) {
        return switch (error) {
            case android.speech.SpeechRecognizer.ERROR_AUDIO -> "Audio recording error (code 3). No command was executed.";
            case android.speech.SpeechRecognizer.ERROR_CLIENT -> "Speech client stopped (code 5). No command was executed.";
            case android.speech.SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> "Microphone permission is required (code 9).";
            case android.speech.SpeechRecognizer.ERROR_NETWORK, android.speech.SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                    "Speech service network error (code " + error + "). Type below anytime.";
            case android.speech.SpeechRecognizer.ERROR_NO_MATCH -> "No speech match (code 7). Tap mic to try again.";
            case android.speech.SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> "Speech recognizer is busy (code 8). Try again shortly.";
            case android.speech.SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "No speech heard (code 6). Tap mic when ready.";
            default -> "Speech recognition ended (code " + error + ").";
        };
    }

    static void teachPhotoAsync(
            ConversationActivity act,
            java.util.concurrent.ExecutorService executor,
            MediaChatHelper.MediaAttachment att,
            String rawName,
            java.util.function.Consumer<String> onStatus) {
        String name = VisionPriorStore.cleanLabel(rawName).toLowerCase(java.util.Locale.US);
        if (name.isEmpty()) return;
        executor.execute(() -> {
            android.graphics.Bitmap bmp = android.graphics.BitmapFactory.decodeByteArray(att.jpegBytes, 0, att.jpegBytes.length);
            if (bmp != null) {
                VisionPriorStore.teach(act, name, PatentReverseImageEngine.extractFromBitmap(bmp, true), "chat_teach", "", "");
                bmp.recycle();
            }
            act.runOnUiThread(() -> {
                if (!act.isFinishing() && !act.isDestroyed()) onStatus.accept("Learned \"" + name + "\" offline");
            });
        });
    }
}
