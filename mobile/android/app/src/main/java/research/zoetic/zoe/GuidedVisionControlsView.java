package research.zoetic.zoe;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.List;
import java.util.Locale;

/**
 * Modular UI controls, 2x2 color-coded observation cards, and Teach-Zoe / Journal dialogs
 * for {@link GuidedVisionView}.
 */
final class GuidedVisionControlsView extends LinearLayout {
    static final int ACCENT_MEMORY = Color.rgb(244, 114, 146);
    static final int ACCENT_TEXT = Color.rgb(124, 180, 255);
    static final int ACCENT_LABELS = Color.rgb(94, 234, 212);
    static final int ACCENT_LIGHT = Color.rgb(247, 201, 110);
    static final int ACCENT_DEEP = Color.rgb(92, 225, 230);

    interface Actions {
        void onStartLiveGuidedVision();
        void onStartLiveScreenshare();
        void onTakePhoto();
        void onRecordVideo();
        void onPickGallery();
        void onStartListening();
        void onRepeatCurrent();
        void onStopAll();
        void onOpenChatWithObservation();
        void onDigestToZoe();
        void onSaveToDevice();
        void onSaveToDrive();
        void onTeachObject();
        void onRunPatentPrior();
        void onShowLearnedMemory();
        void onToggleAutoSpeak();
        void onCycleAutoLearn();
        void onPickDriveFolder();
        void onPromptSaveJournal();
        void onSharePhoto();
        void onAskCloudVision();
        void onShareText();
        void onOpenLiveExplore();
        void onCheckDeviceAi();
        void onEnableDeviceAi();
    }

    final ImageView mediaPreview;
    final LinearLayout emptyCameraPrompt;
    final TextView status;
    final TextView emptyHintView;
    final LinearLayout deepInspectCard;
    final TextView deepInspectBody;
    final LinearLayout observationGrid;
    final TextView memoryCardBody;
    final TextView textCardBody;
    final TextView labelsCardBody;
    final TextView lightCardBody;
    final LinearLayout lightSwatchRow;
    final Button askZoeButton;
    final LinearLayout learnBar;
    final Button digestZoeButton;
    final Button saveLearnDeviceButton;
    final Button saveLearnDriveButton;
    final Button autoSpeakButton;
    final Button autoLearnButton;
    final Button pickDriveFolderButton;
    final Button teachObjectButton;
    final Button patentPriorButton;
    final Button memoryBadgeButton;
    final Button saveJournalButton;
    final Button sharePhotoButton;
    final Button cloudAskButton;
    final LinearLayout moreOptionsDrawer;
    final Button moreOptionsToggle;

    private final MainActivity activity;

    GuidedVisionControlsView(MainActivity activity, Actions actions) {
        super(activity);
        this.activity = activity;
        setOrientation(VERTICAL);
        setBackgroundColor(Color.TRANSPARENT);
        setPadding(Ui.dp(activity, 16), Ui.dp(activity, 8), Ui.dp(activity, 16), Ui.dp(activity, 24));

        // 1. Live Guided Vision Hero Card
        FrameLayout previewFrame = new FrameLayout(activity);
        previewFrame.setBackground(Ui.cardBackground(activity, 24));
        previewFrame.setClipToOutline(true);
        previewFrame.setClickable(true);
        previewFrame.setFocusable(true);
        previewFrame.setContentDescription("Start Live Guided Vision with continuous camera and hands-free voice");
        previewFrame.setOnClickListener(Ui.withHaptic(v -> actions.onStartLiveGuidedVision()));

        mediaPreview = new ImageView(activity);
        mediaPreview.setScaleType(ImageView.ScaleType.CENTER_CROP);
        mediaPreview.setVisibility(GONE);
        mediaPreview.setContentDescription("Captured photo preview");
        previewFrame.addView(mediaPreview, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        emptyCameraPrompt = Ui.vertical(activity);
        emptyCameraPrompt.setBackgroundColor(Color.TRANSPARENT);
        emptyCameraPrompt.setGravity(Gravity.CENTER);
        emptyCameraPrompt.setPadding(Ui.dp(activity, 24), Ui.dp(activity, 20), Ui.dp(activity, 24), Ui.dp(activity, 20));
        ImageView gemIcon = Ui.zoeSparkIcon(activity, 56);
        LinearLayout.LayoutParams gemLp = new LinearLayout.LayoutParams(Ui.dp(activity, 58), Ui.dp(activity, 58));
        gemLp.setMargins(0, 0, 0, Ui.dp(activity, 12));
        emptyCameraPrompt.addView(gemIcon, gemLp);

        TextView heroPrompt = Ui.text(activity, "Tap for Live Guided Vision", 17f, Ui.TEXT);
        heroPrompt.setTypeface(Ui.SANS_MEDIUM);
        heroPrompt.setGravity(Gravity.CENTER);
        emptyCameraPrompt.addView(heroPrompt);

        TextView heroHint = Ui.text(activity,
                "Full-screen live camera, rolling visual memory, hands-free voice & barge-in",
                13f, Ui.MUTED);
        heroHint.setGravity(Gravity.CENTER);
        heroHint.setPadding(0, Ui.dp(activity, 6), 0, 0);
        emptyCameraPrompt.addView(heroHint);

        previewFrame.addView(emptyCameraPrompt, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        LayoutParams camLp = new LayoutParams(LayoutParams.MATCH_PARENT, Ui.dp(activity, 224));
        camLp.setMargins(0, 0, 0, Ui.dp(activity, 10));
        addView(previewFrame, camLp);

        Button liveGuidedBtn = Ui.primaryButton(activity, "Start Live Guided Vision", Ui.RUBY,
                v -> actions.onStartLiveGuidedVision());
        liveGuidedBtn.setContentDescription("Start continuous live camera and hands-free voice guidance");
        Button screenShareBtn = Ui.button(activity, "Share Screen", Ui.CYAN,
                v -> actions.onStartLiveScreenshare());
        screenShareBtn.setContentDescription("Share your screen live with Zoe");
        LinearLayout liveRow = Ui.buttonRow(activity, liveGuidedBtn, screenShareBtn);
        LayoutParams liveBtnLp = new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT);
        liveBtnLp.setMargins(0, 0, 0, Ui.dp(activity, 8));
        addView(liveRow, liveBtnLp);

        // 2. Native Camera & Gallery Actions (IDs preserved for MainActivityTest)
        Button takePhotoBtn = Ui.button(activity, "Take Photo", Ui.COBALT, v -> actions.onTakePhoto());
        takePhotoBtn.setId(R.id.start_camera);
        takePhotoBtn.setContentDescription("Take a photo using your phone's built-in camera");

        Button recordVideoBtn = Ui.button(activity, "Record Video", Ui.CYAN, v -> actions.onRecordVideo());
        recordVideoBtn.setId(R.id.inspect_button);
        recordVideoBtn.setContentDescription("Record a video using your phone's built-in camera");

        Button galleryBtn = Ui.button(activity, "Gallery", Ui.GOLD, v -> actions.onPickGallery());
        galleryBtn.setId(R.id.vision_gallery_button);
        galleryBtn.setContentDescription("Pick a photo or video from your gallery");

        addView(Ui.buttonRow(activity, takePhotoBtn, recordVideoBtn, galleryBtn));

        // 3. Voice & Accessibility Row
        Button listen = Ui.button(activity, "Voice", Ui.CYAN, v -> actions.onStartListening());
        listen.setId(R.id.listen_button);
        Button speak = Ui.button(activity, "Speak", Ui.PINK, v -> actions.onRepeatCurrent());
        speak.setId(R.id.speak_button);
        Button stop = Ui.button(activity, "Stop", Ui.RUBY, v -> actions.onStopAll());
        stop.setId(R.id.stop_button);
        addView(Ui.buttonRow(activity, listen, speak, stop));

        status = Ui.statusBanner(activity, "Ready · Tap Take Photo, Record Video, or Gallery", Ui.COBALT);
        status.setId(R.id.vision_status);
        addView(status);

        // 4. Empty State Hint + Deep Inspect Card
        emptyHintView = Ui.text(activity,
                "Take a photo, record a video, or pick from Gallery to see memory, text, labels, and light organized clearly",
                13.5f, Ui.MUTED);
        emptyHintView.setGravity(Gravity.CENTER);
        emptyHintView.setPadding(Ui.dp(activity, 14), Ui.dp(activity, 12), Ui.dp(activity, 14), Ui.dp(activity, 12));
        addView(emptyHintView);

        deepInspectCard = buildCategoryCard("Deep Inspect", ACCENT_DEEP);
        deepInspectBody = buildCategoryBody("");
        deepInspectCard.addView(deepInspectBody);
        deepInspectCard.setVisibility(GONE);
        LayoutParams deepLp = new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT);
        deepLp.setMargins(0, Ui.dp(activity, 6), 0, Ui.dp(activity, 8));
        addView(deepInspectCard, deepLp);

        // 5. Symmetrical 2x2 Color-Coded Category Grid
        observationGrid = Ui.vertical(activity);
        observationGrid.setId(R.id.vision_palette);
        observationGrid.setBackgroundColor(Color.TRANSPARENT);
        observationGrid.setVisibility(GONE);

        int gap = Ui.dp(activity, 8);
        LinearLayout row1 = new LinearLayout(activity);
        row1.setOrientation(HORIZONTAL);
        row1.setBaselineAligned(false);
        LinearLayout memoryCard = buildCategoryCard("Visual Memory", ACCENT_MEMORY);
        memoryCardBody = buildCategoryBody("No match yet");
        memoryCard.addView(memoryCardBody);
        LinearLayout textCard = buildCategoryCard("Text", ACCENT_TEXT);
        textCardBody = buildCategoryBody("None found");
        textCard.addView(textCardBody);
        LayoutParams leftLp1 = new LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
        leftLp1.setMargins(0, 0, gap / 2, 0);
        LayoutParams rightLp1 = new LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
        rightLp1.setMargins(gap / 2, 0, 0, 0);
        row1.addView(memoryCard, leftLp1);
        row1.addView(textCard, rightLp1);
        LayoutParams row1Lp = new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT);
        row1Lp.setMargins(0, Ui.dp(activity, 6), 0, gap);
        observationGrid.addView(row1, row1Lp);

        LinearLayout row2 = new LinearLayout(activity);
        row2.setOrientation(HORIZONTAL);
        row2.setBaselineAligned(false);
        LinearLayout labelsCard = buildCategoryCard("Labels", ACCENT_LABELS);
        labelsCardBody = buildCategoryBody("None found");
        labelsCard.addView(labelsCardBody);
        LinearLayout lightCard = buildCategoryCard("Light & Color", ACCENT_LIGHT);
        lightCardBody = buildCategoryBody("");
        lightCard.addView(lightCardBody);
        lightSwatchRow = new LinearLayout(activity);
        lightSwatchRow.setOrientation(HORIZONTAL);
        lightSwatchRow.setPadding(0, Ui.dp(activity, 8), 0, 0);
        lightCard.addView(lightSwatchRow);
        LayoutParams leftLp2 = new LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
        leftLp2.setMargins(0, 0, gap / 2, 0);
        LayoutParams rightLp2 = new LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
        rightLp2.setMargins(gap / 2, 0, 0, 0);
        row2.addView(labelsCard, leftLp2);
        row2.addView(lightCard, rightLp2);
        observationGrid.addView(row2, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT));

        TextView privacyFootNote = Ui.text(activity, "Observations only. Nothing is saved until you choose.", 12f, Ui.MUTED);
        privacyFootNote.setGravity(Gravity.CENTER);
        privacyFootNote.setPadding(0, Ui.dp(activity, 8), 0, Ui.dp(activity, 4));
        observationGrid.addView(privacyFootNote);
        addView(observationGrid);

        askZoeButton = Ui.primaryButton(activity, "Ask Zoe About This", Ui.COBALT, v -> actions.onOpenChatWithObservation());
        askZoeButton.setVisibility(GONE);
        addView(askZoeButton, Ui.margins(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT, activity, 4));

        // 6. Zoe Learn Destination Bar
        learnBar = Ui.vertical(activity);
        learnBar.setBackgroundColor(Color.TRANSPARENT);
        learnBar.setVisibility(GONE);
        digestZoeButton = Ui.button(activity, "Digest to Zoe", Ui.GREEN, v -> actions.onDigestToZoe());
        saveLearnDeviceButton = Ui.button(activity, "Save to Device", Ui.CYAN, v -> actions.onSaveToDevice());
        saveLearnDriveButton = Ui.button(activity, "Google Drive", Ui.GOLD, v -> actions.onSaveToDrive());
        learnBar.addView(Ui.buttonRow(activity, digestZoeButton, saveLearnDeviceButton, saveLearnDriveButton));
        addView(learnBar);

        // 7. Collapsible "More Options" Drawer
        moreOptionsDrawer = Ui.vertical(activity);
        moreOptionsDrawer.setBackgroundColor(Color.TRANSPARENT);
        moreOptionsDrawer.setVisibility(GONE);

        teachObjectButton = Ui.button(activity, "Teach Zoe", Ui.GREEN, v -> actions.onTeachObject());
        teachObjectButton.setId(R.id.vision_teach_button);
        teachObjectButton.setEnabled(false);

        patentPriorButton = Ui.button(activity, "Patent Prior", Ui.COBALT, v -> actions.onRunPatentPrior());
        patentPriorButton.setId(R.id.vision_patent_prior_button);
        patentPriorButton.setEnabled(false);

        memoryBadgeButton = Ui.button(activity, "Memory: " + VisionPriorStore.learnedCount(activity),
                Ui.GOLD, v -> actions.onShowLearnedMemory());
        memoryBadgeButton.setId(R.id.vision_memory_badge);
        moreOptionsDrawer.addView(Ui.buttonRow(activity, teachObjectButton, patentPriorButton, memoryBadgeButton));

        autoSpeakButton = Ui.button(activity, "Auto-Speak: Off", Ui.PINK, v -> actions.onToggleAutoSpeak());
        autoSpeakButton.setId(R.id.vision_autospeak);
        autoLearnButton = Ui.button(activity,
                ZoeLearnQueue.savedDestination(activity).shortLabel,
                Ui.GREEN, v -> actions.onCycleAutoLearn());
        pickDriveFolderButton = Ui.button(activity,
                ZoeLearnQueue.savedDriveTreeUri(activity) != null ? "Drive: Linked" : "Pick Drive Folder",
                Ui.COBALT, v -> actions.onPickDriveFolder());
        moreOptionsDrawer.addView(Ui.buttonRow(activity, autoSpeakButton, autoLearnButton, pickDriveFolderButton));

        saveJournalButton = Ui.button(activity, "Save Journal", Ui.GREEN, v -> actions.onPromptSaveJournal());
        saveJournalButton.setId(R.id.vision_save_journal);
        saveJournalButton.setEnabled(false);
        sharePhotoButton = Ui.button(activity, "Share Photo", Ui.GOLD, v -> actions.onSharePhoto());
        sharePhotoButton.setId(R.id.vision_share_photo);
        sharePhotoButton.setEnabled(false);
        cloudAskButton = Ui.button(activity, "Deep Inspect", Ui.CYAN, v -> actions.onAskCloudVision());
        cloudAskButton.setId(R.id.vision_cloud_ask);
        cloudAskButton.setEnabled(false);
        moreOptionsDrawer.addView(Ui.buttonRow(activity, saveJournalButton, sharePhotoButton, cloudAskButton));

        Button shareTextBtn = Ui.button(activity, "Share Text", Ui.PINK, v -> actions.onShareText());
        shareTextBtn.setId(R.id.share_button);
        Button liveExploreBtn = Ui.button(activity, "Zoe Explore", Ui.CYAN, v -> actions.onOpenLiveExplore());
        moreOptionsDrawer.addView(Ui.buttonRow(activity, shareTextBtn, liveExploreBtn));

        if (DeviceAiController.hasRealAiCoreService(activity)) {
            moreOptionsDrawer.addView(Ui.buttonRow(activity,
                    Ui.button(activity, "Check Device AI", Ui.CYAN, v -> actions.onCheckDeviceAi()),
                    Ui.button(activity, "Enable AI Model", Ui.CYAN, v -> actions.onEnableDeviceAi())));
        }

        moreOptionsToggle = Ui.disclosureButton(activity, "More Options ▾", null);
        moreOptionsToggle.setId(R.id.vision_improve_toggle);
        moreOptionsToggle.setOnClickListener(view -> {
            boolean open = moreOptionsDrawer.getVisibility() != VISIBLE;
            moreOptionsDrawer.setVisibility(open ? VISIBLE : GONE);
            moreOptionsToggle.setText(open ? "More Options ▴" : "More Options ▾");
        });
        addView(moreOptionsToggle);
        addView(moreOptionsDrawer);
    }

    private LinearLayout buildCategoryCard(String title, int accentColor) {
        boolean dark = Ui.isDark(activity);
        int fillColor = dark
                ? Color.argb(235,
                        Math.min(255, 20 + Color.red(accentColor) / 14),
                        Math.min(255, 22 + Color.green(accentColor) / 14),
                        Math.min(255, 28 + Color.blue(accentColor) / 14))
                : Color.argb(245,
                        Math.max(0, 248 - (255 - Color.red(accentColor)) / 18),
                        Math.max(0, 249 - (255 - Color.green(accentColor)) / 18),
                        Math.max(0, 252 - (255 - Color.blue(accentColor)) / 18));
        int strokeColor = Ui.withAlpha(accentColor, dark ? 105 : 145);

        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setColor(fillColor);
        cardBg.setCornerRadius(Ui.dp(activity, 18));
        cardBg.setStroke(Ui.strokePx(activity, 1.1f), strokeColor);

        LinearLayout card = Ui.vertical(activity);
        card.setBackground(cardBg);
        card.setPadding(Ui.dp(activity, 13), Ui.dp(activity, 12), Ui.dp(activity, 13), Ui.dp(activity, 12));

        LinearLayout header = new LinearLayout(activity);
        header.setOrientation(HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(0, 0, 0, Ui.dp(activity, 6));

        View dot = new View(activity);
        GradientDrawable dotBg = new GradientDrawable();
        dotBg.setShape(GradientDrawable.OVAL);
        dotBg.setColor(accentColor);
        dot.setBackground(dotBg);
        dot.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        LayoutParams dotLp = new LayoutParams(Ui.dp(activity, 8), Ui.dp(activity, 8));
        dotLp.setMargins(0, 0, Ui.dp(activity, 7), 0);
        header.addView(dot, dotLp);

        int labelColor = dark ? accentColor : darkenForLightMode(accentColor);
        TextView titleView = Ui.text(activity, title, 12.5f, labelColor);
        titleView.setTextColor(labelColor);
        titleView.setTypeface(Ui.SANS_MEDIUM);
        titleView.setLetterSpacing(0.02f);
        titleView.setPadding(0, 0, 0, 0);
        header.addView(titleView);

        card.addView(header);
        return card;
    }

    private static int darkenForLightMode(int color) {
        return Color.rgb(
                Math.max(0, (int) (Color.red(color) * 0.62f)),
                Math.max(0, (int) (Color.green(color) * 0.62f)),
                Math.max(0, (int) (Color.blue(color) * 0.62f)));
    }

    private TextView buildCategoryBody(String initialText) {
        TextView tv = Ui.text(activity, initialText, 13.5f, Ui.TEXT);
        tv.setLineSpacing(0f, 1.28f);
        tv.setTextIsSelectable(true);
        tv.setPadding(0, 0, 0, 0);
        return tv;
    }

    void renderCards(
            String lastCloud,
            VisionPriorStore.MatchResult priorMatch,
            String structuralNote,
            PatentReverseImageEngine.VisualSignature sig,
            String lastOcr,
            String lastLabels,
            FramePalette.Analysis palette) {
        emptyHintView.setVisibility(GONE);
        observationGrid.setVisibility(VISIBLE);

        if (lastCloud != null && !lastCloud.isEmpty()) {
            deepInspectBody.setText(lastCloud);
            deepInspectCard.setVisibility(VISIBLE);
        } else {
            deepInspectCard.setVisibility(GONE);
        }

        StringBuilder mem = new StringBuilder();
        if (priorMatch != null) {
            mem.append(priorMatch.formatGuidedSummary().toLowerCase(Locale.US));
        }
        if (structuralNote != null && !structuralNote.isEmpty()) {
            if (mem.length() > 0) mem.append("\n");
            mem.append(structuralNote.toLowerCase(Locale.US));
        }
        if (sig != null && sig.shapeSummary != null && !sig.shapeSummary.isEmpty()) {
            if (mem.length() > 0) mem.append("\n");
            mem.append(sig.shapeSummary.toLowerCase(Locale.US));
        }
        if (mem.length() == 0) {
            memoryCardBody.setText("None yet");
            memoryCardBody.setTextColor(Ui.mutedColor(activity));
        } else {
            memoryCardBody.setText(mem.toString());
            memoryCardBody.setTextColor(Ui.textColor(activity));
        }

        if (lastOcr == null || lastOcr.isEmpty()) {
            textCardBody.setText("No text found");
            textCardBody.setTextColor(Ui.mutedColor(activity));
        } else {
            textCardBody.setText(lastOcr);
            textCardBody.setTextColor(Ui.textColor(activity));
        }

        if (lastLabels == null || lastLabels.isEmpty()) {
            labelsCardBody.setText("None above 50%");
            labelsCardBody.setTextColor(Ui.mutedColor(activity));
        } else {
            labelsCardBody.setText(lastLabels);
            labelsCardBody.setTextColor(Ui.textColor(activity));
        }

        if (palette != null) {
            String summary = palette.summary().toLowerCase(Locale.US);
            int palIdx = summary.indexOf("palette:");
            String lightPart = palIdx > 0 ? summary.substring(0, palIdx).trim() : summary;
            lightCardBody.setText(lightPart.replace(" · ", "\n"));
            lightCardBody.setTextColor(Ui.textColor(activity));
            renderPaletteSwatches(palette);
        } else {
            lightCardBody.setText("Not measured");
            lightCardBody.setTextColor(Ui.mutedColor(activity));
            lightSwatchRow.removeAllViews();
        }
    }

    private void renderPaletteSwatches(FramePalette.Analysis palette) {
        lightSwatchRow.removeAllViews();
        for (int i = 0; i < palette.colors.length; i++) {
            View swatch = new View(activity);
            GradientDrawable bg = new GradientDrawable();
            bg.setColor(palette.colors[i]);
            bg.setCornerRadius(Ui.dp(activity, 8));
            bg.setStroke(Ui.strokePx(activity, 0.8f), Ui.withAlpha(Color.WHITE, 90));
            swatch.setBackground(bg);
            swatch.setContentDescription(palette.names[i] + " " + palette.hexCodes[i]);
            LayoutParams params = new LayoutParams(0, Ui.dp(activity, 20), 1.0f);
            params.setMargins(0, 0, i < palette.colors.length - 1 ? Ui.dp(activity, 5) : 0, 0);
            lightSwatchRow.addView(swatch, params);
        }
    }

    static void showTeachDialog(
            Context ctx,
            String defaultGuess,
            java.util.function.Consumer<String> onLearn) {
        EditText input = Ui.input(ctx, defaultGuess.toLowerCase(Locale.US), "object name");
        new AlertDialog.Builder(ctx)
                .setTitle("teach zoe this object")
                .setMessage("saves only compact contour geometry locally on-device (no photo uploaded) so zoe recognizes it offline")
                .setView(input)
                .setNegativeButton("cancel", null)
                .setPositiveButton("learn offline", (dialog, which) -> onLearn.accept(input.getText().toString()))
                .show();
    }

    static void showLearnedMemoryDialog(Context ctx, Runnable onCleared) {
        List<VisionPriorStore.Prototype> list = VisionPriorStore.loadAll(ctx);
        if (list.isEmpty()) {
            new AlertDialog.Builder(ctx)
                    .setTitle("visual memory")
                    .setMessage("no objects learned yet. take a photo and tap teach zoe or digest to zoe")
                    .setPositiveButton("done", null)
                    .show();
            return;
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < Math.min(20, list.size()); i++) {
            VisionPriorStore.Prototype p = list.get(i);
            sb.append("• ").append(p.label.toLowerCase(Locale.US))
                    .append(" (seen ").append(p.confirmCount).append("×)\n");
        }
        new AlertDialog.Builder(ctx)
                .setTitle("visual memory (" + list.size() + ")")
                .setMessage(sb.toString().trim())
                .setNegativeButton("close", null)
                .setNeutralButton("clear all", (d, w) -> {
                    VisionPriorStore.clearAll(ctx);
                    onCleared.run();
                })
                .show();
    }

    static void showSaveJournalDialog(
            Context ctx,
            byte[] frameJpeg,
            String ocr,
            String labels,
            String paletteSummary,
            String deviceAiText,
            String cloudText,
            Runnable onSaved) {
        EditText noteInput = Ui.input(ctx, "", "optional note");
        new AlertDialog.Builder(ctx)
                .setTitle("save to journal")
                .setMessage("saves this sighting locally on your phone")
                .setView(noteInput)
                .setNegativeButton("cancel", null)
                .setPositiveButton("save", (dialog, which) -> {
                    Bitmap thumb = frameJpeg == null ? null : BitmapFactory.decodeByteArray(frameJpeg, 0, frameJpeg.length);
                    TripJournalStore.Entry entry = new TripJournalStore.Entry(
                            TripJournalStore.newId(),
                            TripJournalStore.nowIso(),
                            noteInput.getText().toString().trim(),
                            ocr,
                            labels,
                            paletteSummary,
                            deviceAiText,
                            cloudText,
                            "",
                            false);
                    TripJournalStore.saveEntry(ctx, entry, thumb);
                    if (thumb != null) {
                        thumb.recycle();
                    }
                    onSaved.run();
                })
                .show();
    }

    static byte[] compressBoundedJpeg(Bitmap bitmap) {
        int maxDim = 1024;
        int w = bitmap.getWidth();
        int h = bitmap.getHeight();
        Bitmap resized = bitmap;
        if (w > maxDim || h > maxDim) {
            float scale = maxDim / (float) Math.max(w, h);
            resized = Bitmap.createScaledBitmap(bitmap, Math.max(1, Math.round(w * scale)),
                    Math.max(1, Math.round(h * scale)), true);
        }
        try (java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream()) {
            resized.compress(Bitmap.CompressFormat.JPEG, 84, out);
            return out.toByteArray();
        } catch (java.io.IOException error) {
            return new byte[0];
        } finally {
            if (resized != bitmap) resized.recycle();
        }
    }

    static String extractFormattedLabels(String judgeReport) {
        if (judgeReport == null || judgeReport.isEmpty()) return "";
        int idx = judgeReport.indexOf("Labels:");
        if (idx < 0) return "";
        String after = judgeReport.substring(idx + "Labels:".length()).trim();
        int period = after.indexOf('.');
        if (period > 0) after = after.substring(0, period).trim();
        if (after.toLowerCase(Locale.US).startsWith("none")) return "";
        StringBuilder out = new StringBuilder();
        int count = 0;
        for (String raw : after.split(",")) {
            String clean = raw.trim().replace("(", "").replace(")", "").toLowerCase(Locale.US);
            if (!clean.isEmpty() && count < 4) {
                if (out.length() > 0) out.append("\n");
                out.append(clean);
                count++;
            }
        }
        return out.toString();
    }

    static String buildPlainShareSummary(
            String lastCloud,
            VisionPriorStore.MatchResult priorMatch,
            String lastOcr,
            String lastLabels,
            String lastPaletteSummary) {
        StringBuilder sb = new StringBuilder();
        if (!lastCloud.isEmpty()) sb.append("deep inspect: ").append(lastCloud.toLowerCase(Locale.US)).append("\n");
        if (priorMatch != null) sb.append("visual memory: ").append(priorMatch.formatGuidedSummary().toLowerCase(Locale.US)).append("\n");
        if (!lastOcr.isEmpty()) sb.append("text: ").append(lastOcr.toLowerCase(Locale.US)).append("\n");
        if (!lastLabels.isEmpty()) sb.append("labels: ").append(lastLabels.replace("\n", ", ")).append("\n");
        if (!lastPaletteSummary.isEmpty()) sb.append("light & color: ").append(lastPaletteSummary).append("\n");
        return sb.toString().trim();
    }

    static boolean sharePhoto(MainActivity activity, byte[] frameJpeg, String shareText, java.util.function.Consumer<String> setStatus) {
        try {
            java.io.File dir = new java.io.File(activity.getCacheDir(), "trip_share");
            if (!dir.exists()) dir.mkdirs();
            java.io.File file = new java.io.File(dir, "snapshot.jpg");
            try (java.io.FileOutputStream fos = new java.io.FileOutputStream(file)) {
                fos.write(frameJpeg);
            }
            android.net.Uri uri = androidx.core.content.FileProvider.getUriForFile(
                    activity, activity.getPackageName() + ".fileprovider", file);
            android.content.Intent share = new android.content.Intent(android.content.Intent.ACTION_SEND)
                    .setType("image/jpeg")
                    .putExtra(android.content.Intent.EXTRA_STREAM, uri)
                    .putExtra(android.content.Intent.EXTRA_SUBJECT, "zoe sighting")
                    .putExtra(android.content.Intent.EXTRA_TEXT, shareText)
                    .addFlags(android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION);
            activity.startActivity(android.content.Intent.createChooser(share, "share photo"));
            setStatus.accept("opened photo share sheet");
            return true;
        } catch (java.io.IOException | android.content.ActivityNotFoundException error) {
            setStatus.accept("could not share photo: " + error.getMessage());
            return false;
        }
    }

    static void showDriveLinkDialog(
            MainActivity activity,
            byte[] frameJpeg,
            String label,
            String shared,
            java.util.function.Consumer<String> setStatus) {
        new AlertDialog.Builder(activity)
                .setTitle("google drive · zoe learn")
                .setMessage("link your google drive folder once for 1-tap saving, or send this photo directly now")
                .setPositiveButton("link folder", (d, w) -> activity.pickZoeLearnDriveFolder())
                .setNeutralButton("send now", (d, w) -> {
                    boolean ok = ZoeLearnQueue.shareToGoogleDrive(activity, frameJpeg, label, shared);
                    setStatus.accept(ok ? "opened google drive" : "could not open google drive");
                })
                .setNegativeButton("cancel", null)
                .show();
    }
}
