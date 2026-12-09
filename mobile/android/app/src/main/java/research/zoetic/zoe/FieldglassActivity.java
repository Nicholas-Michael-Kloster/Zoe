package research.zoetic.zoe;

import android.content.ClipData;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.content.IntentCompat;
import androidx.core.view.ViewCompat;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Zoe Fieldglass Video Upload & Analysis Studio for Android (Pixel 7 / targetSdk 36).
 *
 * Connects directly to the workstation Fieldglass pipeline (:8765/api/fieldglass/upload)
 * over USB ADB reverse or HTTPS, while always providing instant 100% offline multi-frame
 * sharpness + Kloster A_0.08 + ML Kit preview even when disconnected.
 */
public final class FieldglassActivity extends ComponentActivity {
    private static final String DEFAULT_PROMPT =
            "Analyze this video with Fieldglass and summarize key visual details.";

    private final ExecutorService executor = Executors.newFixedThreadPool(2, r -> {
        Thread t = new Thread(r, "zoe-fieldglass-worker");
        t.setDaemon(true);
        return t;
    });
    private final FieldglassClient client = new FieldglassClient();
    private final List<SisterRegistry.SisterSpec> sisterSpecs = new ArrayList<>();

    private ZoeBrainEngine brain;
    private View bridgeDot;
    private TextView bridgeBadge;
    private ImageView previewThumb;
    private TextView previewMeta;
    private TextView previewReport;
    private EditText promptInput;
    private Spinner sisterSpinner;
    private CheckBox allowCloudBox;
    private Button uploadBtn;
    private Button cancelBtn;
    private ProgressBar progressBar;
    private TextView progressText;
    private TextView resultText;
    private Button askTalkBtn;
    private LinearLayout recentList;

    private volatile Uri selectedVideoUri;
    private volatile MediaChatHelper.MediaAttachment selectedAttachment;
    private volatile FieldglassClient.UploadResult lastUploadResult;
    private volatile boolean workstationReachable;
    private volatile Uri pendingCaptureUri;
    private volatile Future<?> activeUploadFuture;

    private final ActivityResultLauncher<String[]> pickVideoLauncher = registerForActivityResult(
            new ActivityResultContracts.OpenDocument(), uri -> {
                if (uri != null) {
                    handleSelectedVideoUri(uri, false);
                }
            });

    private final ActivityResultLauncher<Uri> recordVideoLauncher = registerForActivityResult(
            new ActivityResultContracts.CaptureVideo(), ok -> {
                Uri captured = pendingCaptureUri;
                pendingCaptureUri = null;
                if (Boolean.TRUE.equals(ok) && captured != null) {
                    handleSelectedVideoUri(captured, false);
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        brain = new ZoeBrainEngine(this);
        sisterSpecs.clear();
        sisterSpecs.addAll(SisterRegistry.allPersonas());

        boolean dark = Ui.isDark(this);
        int bgColor = Ui.bgColor(this);
        int cardBg = Ui.panelColor(this);
        int tonalWell = Ui.tonalWellColor(this);
        int inkPrimary = Ui.textColor(this);
        int inkMuted = Ui.mutedColor(this);
        int ruby = Ui.resolveColor(this, Ui.RUBY);
        int teal = Ui.resolveColor(this, Ui.CYAN);
        int gold = Ui.resolveColor(this, Ui.GOLD);
        int emerald = Ui.resolveColor(this, Ui.GREEN);
        int borderCol = Ui.withAlpha(gold, dark ? 86 : 112);

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(Ui.dp(this, 16), Ui.dp(this, 14), Ui.dp(this, 16), Ui.dp(this, 28));
        scroll.addView(root, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 1. Top Bar
        LinearLayout topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(0, Ui.dp(this, 4), 0, Ui.dp(this, 12));

        Button backBtn = buildSquareIconBtn("←", "Back to Zoe", tonalWell, inkPrimary, v -> finish());
        topBar.addView(backBtn, new LinearLayout.LayoutParams(Ui.dp(this, 48), Ui.dp(this, 48)));

        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        titleCol.setPadding(Ui.dp(this, 12), 0, Ui.dp(this, 10), 0);
        TextView title = Ui.text(this, "Fieldglass", 23f, inkPrimary);
        title.setTypeface(Ui.SERIF_DISPLAY);
        title.setPadding(0, 0, 0, 0);
        ViewCompat.setAccessibilityHeading(title, true);
        titleCol.addView(title);

        TextView subtitle = Ui.text(this, "Video Upload, Sharpness & Zoe Talk Bridge", 12f, inkMuted);
        subtitle.setPadding(0, Ui.dp(this, 1), 0, 0);
        titleCol.addView(subtitle);
        topBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        Button themeBtn = buildSquareIconBtn(dark ? "☼" : "◐",
                dark ? "Switch to Archival Vellum Light" : "Switch to Nocturnal Velvet Dark",
                tonalWell, inkPrimary, v -> {
                    Ui.toggleDark(this);
                    recreate();
                });
        topBar.addView(themeBtn, new LinearLayout.LayoutParams(Ui.dp(this, 48), Ui.dp(this, 48)));
        root.addView(topBar);

        // 2. Workstation Bridge Status Card
        LinearLayout statusCard = buildCard(cardBg, borderCol);
        LinearLayout statusRow = new LinearLayout(this);
        statusRow.setOrientation(LinearLayout.HORIZONTAL);
        statusRow.setGravity(Gravity.CENTER_VERTICAL);

        bridgeDot = new View(this);
        setDotColor(bridgeDot, teal);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(Ui.dp(this, 10), Ui.dp(this, 10));
        dotLp.setMargins(0, 0, Ui.dp(this, 8), 0);
        statusRow.addView(bridgeDot, dotLp);

        bridgeBadge = Ui.text(this, "Probing Workstation Fieldglass (:8765)...", 12.5f, inkPrimary);
        bridgeBadge.setId(R.id.fieldglass_status_badge);
        bridgeBadge.setTypeface(Ui.SANS_MEDIUM);
        bridgeBadge.setPadding(0, 0, Ui.dp(this, 8), 0);
        statusRow.addView(bridgeBadge, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        Button refreshBtn = buildPill("Refresh", tonalWell, inkPrimary, v -> probeAndLoadRecentAsync());
        refreshBtn.setMinimumHeight(Ui.dp(this, 44));
        statusRow.addView(refreshBtn);
        statusCard.addView(statusRow);
        addCardWithMargin(root, statusCard, 12);

        // 3. Video Source & Instant On-Device Preview Card
        LinearLayout sourceCard = buildCard(cardBg, borderCol);
        sourceCard.addView(sectionLabel("1. SELECT OR RECORD VIDEO (UP TO 512 MiB)", gold));

        LinearLayout pickRow = new LinearLayout(this);
        pickRow.setOrientation(LinearLayout.HORIZONTAL);

        Button pickBtn = buildPill("Pick Video", ruby, Color.WHITE,
                v -> pickVideoLauncher.launch(new String[]{"video/*"}));
        pickBtn.setId(R.id.fieldglass_pick_video_btn);

        Button recordBtn = buildPill("Record Video", teal, Color.WHITE,
                v -> launchVideoCapture());
        recordBtn.setId(R.id.fieldglass_record_video_btn);

        addWeighted(pickRow, pickBtn, 6);
        addWeighted(pickRow, recordBtn, 0);
        sourceCard.addView(pickRow);

        LinearLayout previewRow = new LinearLayout(this);
        previewRow.setOrientation(LinearLayout.HORIZONTAL);
        previewRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams prevLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        prevLp.setMargins(0, Ui.dp(this, 12), 0, 0);

        previewThumb = new ImageView(this);
        previewThumb.setScaleType(ImageView.ScaleType.CENTER_CROP);
        previewThumb.setBackgroundColor(tonalWell);
        previewThumb.setContentDescription("Selected video sharpest keyframe thumbnail");
        LinearLayout.LayoutParams thumbLp = new LinearLayout.LayoutParams(Ui.dp(this, 76), Ui.dp(this, 76));
        thumbLp.setMargins(0, 0, Ui.dp(this, 12), 0);
        previewRow.addView(previewThumb, thumbLp);

        LinearLayout prevMetaCol = new LinearLayout(this);
        prevMetaCol.setOrientation(LinearLayout.VERTICAL);
        previewMeta = Ui.text(this, "No video selected yet", 13.5f, inkPrimary);
        previewMeta.setTypeface(Ui.SANS_MEDIUM);
        previewMeta.setPadding(0, 0, 0, Ui.dp(this, 2));
        prevMetaCol.addView(previewMeta);

        previewReport = Ui.text(this,
                "Pick or record a video, or share from Pixel Camera/Photos. On-device 5-keyframe sharpness + Kloster A_0.08 + ML Kit preview runs offline immediately.",
                12f, inkMuted);
        previewReport.setPadding(0, 0, 0, 0);
        prevMetaCol.addView(previewReport);
        previewRow.addView(prevMetaCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        sourceCard.addView(previewRow, prevLp);
        addCardWithMargin(root, sourceCard, 12);

        // 4. Prompt, Sister & Explicit Opt-In Upload Card
        LinearLayout uploadCard = buildCard(cardBg, borderCol);
        uploadCard.addView(sectionLabel("2. PROMPT, SISTER & WORKSTATION UPLOAD", gold));

        promptInput = new EditText(this);
        promptInput.setId(R.id.fieldglass_prompt_input);
        promptInput.setText(DEFAULT_PROMPT);
        promptInput.setHint("Question or instruction for Zoe Fieldglass...");
        promptInput.setTextColor(inkPrimary);
        promptInput.setHintTextColor(inkMuted);
        promptInput.setTextSize(13.5f);
        promptInput.setMinLines(2);
        promptInput.setMaxLines(4);
        promptInput.setPadding(Ui.dp(this, 12), Ui.dp(this, 10), Ui.dp(this, 12), Ui.dp(this, 10));
        GradientDrawable inBg = new GradientDrawable();
        inBg.setColor(tonalWell);
        inBg.setStroke(Ui.strokePx(this, 1f), borderCol);
        inBg.setCornerRadius(Ui.dp(this, 12));
        promptInput.setBackground(inBg);
        uploadCard.addView(promptInput, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout optsRow = new LinearLayout(this);
        optsRow.setOrientation(LinearLayout.HORIZONTAL);
        optsRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams optLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        optLp.setMargins(0, Ui.dp(this, 8), 0, Ui.dp(this, 8));

        sisterSpinner = new Spinner(this);
        sisterSpinner.setId(R.id.fieldglass_sister_spinner);
        List<String> sisterLabels = new ArrayList<>();
        int selectedIdx = 0;
        String activeKey = brain.getSelectedSisterKey();
        for (int i = 0; i < sisterSpecs.size(); i++) {
            SisterRegistry.SisterSpec sp = sisterSpecs.get(i);
            sisterLabels.add(sp.name + " " + sp.coord);
            if (sp.key.equalsIgnoreCase(activeKey)) {
                selectedIdx = i;
            }
        }
        sisterSpinner.setAdapter(Ui.spinnerAdapter(this, sisterLabels));
        sisterSpinner.setSelection(selectedIdx);
        optsRow.addView(sisterSpinner, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        allowCloudBox = new CheckBox(this);
        allowCloudBox.setText("Cloud Vision");
        allowCloudBox.setTextColor(inkMuted);
        allowCloudBox.setTextSize(12.5f);
        allowCloudBox.setChecked(false);
        optsRow.addView(allowCloudBox);
        uploadCard.addView(optsRow, optLp);

        LinearLayout uploadBtnRow = new LinearLayout(this);
        uploadBtnRow.setOrientation(LinearLayout.HORIZONTAL);
        uploadBtn = buildPill("Upload Video to Zoe Workstation", ruby, Color.WHITE, v -> startUpload());
        uploadBtn.setId(R.id.fieldglass_upload_btn);

        cancelBtn = buildPill("Cancel", tonalWell, inkPrimary, v -> cancelActiveUpload());
        cancelBtn.setId(R.id.fieldglass_cancel_btn);
        cancelBtn.setEnabled(false);
        cancelBtn.setAlpha(0.55f);

        LinearLayout.LayoutParams upLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        upLp.setMargins(0, 0, Ui.dp(this, 6), 0);
        uploadBtnRow.addView(uploadBtn, upLp);
        uploadBtnRow.addView(cancelBtn, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        uploadCard.addView(uploadBtnRow);

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setId(R.id.fieldglass_progress_bar);
        progressBar.setMax(100);
        progressBar.setProgress(0);
        progressBar.setVisibility(View.GONE);
        LinearLayout.LayoutParams pbLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        pbLp.setMargins(0, Ui.dp(this, 10), 0, Ui.dp(this, 2));
        uploadCard.addView(progressBar, pbLp);

        progressText = Ui.text(this, "Ready to stream video to workstation (:8765)", 11.5f, inkMuted);
        progressText.setId(R.id.fieldglass_progress_text);
        progressText.setPadding(0, Ui.dp(this, 6), 0, 0);
        uploadCard.addView(progressText);
        addCardWithMargin(root, uploadCard, 12);

        // 5. Artifact Summary & Ask Zoe in Talk Card
        LinearLayout resultCard = buildCard(cardBg, borderCol);
        resultCard.addView(sectionLabel("3. FIELDGLASS ANALYSIS & TALK HANDOFF", gold));

        resultText = Ui.text(this,
                "Upload a video (or tap a recent Fieldglass job below) to view sharpest keyframe, Kloster A_0.08 telemetry, 2x4 Braille, and Zoe's analysis.",
                12.5f, inkPrimary);
        resultText.setId(R.id.fieldglass_result_text);
        resultText.setTypeface(Typeface.MONOSPACE);
        resultText.setTextIsSelectable(true);
        resultText.setPadding(Ui.dp(this, 10), Ui.dp(this, 10), Ui.dp(this, 10), Ui.dp(this, 10));
        GradientDrawable repBg = new GradientDrawable();
        repBg.setColor(tonalWell);
        repBg.setCornerRadius(Ui.dp(this, 12));
        resultText.setBackground(repBg);
        resultCard.addView(resultText, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        askTalkBtn = buildPill("Ask Zoe in Talk", emerald, dark ? Color.parseColor("#0B1014") : Color.WHITE,
                v -> openInTalk());
        askTalkBtn.setId(R.id.fieldglass_ask_talk_btn);
        LinearLayout.LayoutParams talkLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(this, 48));
        talkLp.setMargins(0, Ui.dp(this, 10), 0, 0);
        resultCard.addView(askTalkBtn, talkLp);
        addCardWithMargin(root, resultCard, 12);

        // 6. Recent Uploaded Fieldglass Videos Card
        LinearLayout recentCard = buildCard(cardBg, borderCol);
        recentCard.addView(sectionLabel("RECENT UPLOADED FIELDGLASS VIDEOS", gold));
        recentList = new LinearLayout(this);
        recentList.setId(R.id.fieldglass_recent_list);
        recentList.setOrientation(LinearLayout.VERTICAL);
        recentList.addView(Ui.text(this, "Checking workstation for recent Fieldglass uploads...", 12f, inkMuted));
        recentCard.addView(recentList);
        addCardWithMargin(root, recentCard, 12);

        // 7. Constitutional Non-Clinical Research Notice
        LinearLayout constCard = buildCard(cardBg, borderCol);
        constCard.addView(sectionLabel("NON-CLINICAL RESEARCH NOTICE", ruby));
        TextView constBody = Ui.text(this,
                "Computational research and observational analysis only. Wet-lab validation required before clinical or diagnostic decisions.\n"
                        + "Invariants: advisory_only=true · clinical_action_authorized=false · cure_claim=false · wet_lab_validation_required=true · sentience_claimed=false · zoe_clone_claimed=false · l5_agi_qualified=false.",
                11.8f, inkMuted);
        constBody.setPadding(0, 0, 0, 0);
        constCard.addView(constBody);
        root.addView(constCard);

        setContentView(scroll);
        Ui.configureEdgeToEdge(this, root);
        probeAndLoadRecentAsync();
        handleIncomingIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncomingIntent(intent);
    }

    @Override
    protected void onDestroy() {
        cancelActiveUpload();
        executor.shutdownNow();
        super.onDestroy();
    }

    private void handleIncomingIntent(Intent intent) {
        Uri shared = extractIncomingVideoUri(intent);
        if (shared != null) {
            handleSelectedVideoUri(shared, true);
        }
    }

    static Uri extractIncomingVideoUri(Intent intent) {
        if (intent == null) {
            return null;
        }
        String action = intent.getAction();
        if (Intent.ACTION_SEND.equals(action) || Intent.ACTION_VIEW.equals(action)) {
            Uri stream = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri.class);
            if (stream != null) {
                return stream;
            }
            ClipData clip = intent.getClipData();
            if (clip != null && clip.getItemCount() > 0 && clip.getItemAt(0) != null) {
                Uri clipUri = clip.getItemAt(0).getUri();
                if (clipUri != null) {
                    return clipUri;
                }
            }
            if (intent.getData() != null) {
                return intent.getData();
            }
        }
        return null;
    }

    private void launchVideoCapture() {
        try {
            pendingCaptureUri = ZoeLearnQueue.createTempCaptureUri(this, "fg_vid", "mp4");
            recordVideoLauncher.launch(pendingCaptureUri);
        } catch (Exception err) {
            progressText.setText("Video capture unavailable: " + err.getMessage());
        }
    }

    private void handleSelectedVideoUri(Uri uri, boolean fromShareIntent) {
        selectedVideoUri = uri;
        FieldglassClient.VideoMetadata meta = FieldglassClient.queryVideoMetadata(this, uri);
        String sizeLabel = meta.sizeBytes > 0L ? FieldglassClient.formatMegabytes(meta.sizeBytes) : "size unknown";
        previewMeta.setText(meta.displayName + " (" + sizeLabel + ")");
        previewReport.setText("Inspecting up to 5 keyframes offline (sharpness + Kloster A_0.08 + ML Kit)...");
        if (meta.sizeBytes > FieldglassClient.MAX_UPLOAD_BYTES) {
            progressText.setText("Warning: File exceeds 512 MiB upload limit; offline preview remains available.");
        } else if (fromShareIntent) {
            progressText.setText("Shared video ready. Tap Upload Video to Zoe Workstation.");
        }

        executor.execute(() -> {
            try {
                MediaChatHelper.MediaAttachment att = MediaChatHelper.analyzeVideoUri(this, uri);
                selectedAttachment = att;
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (att.thumbnail != null) {
                        previewThumb.setImageBitmap(att.thumbnail);
                    }
                    previewMeta.setText(meta.displayName + " · " + att.label);
                    previewReport.setText(String.format(Locale.US,
                            "Offline sharpness %.1f · Kloster A_0.08=%d\n%s",
                            att.sharpnessScore, att.klosterATau, att.offlineReport));
                });
            } catch (Exception err) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    previewReport.setText("Offline preview could not decode frames (" + err.getMessage()
                            + "), but streaming upload can still proceed.");
                });
            }
        });
    }

    private void startUpload() {
        Uri uri = selectedVideoUri;
        if (uri == null) {
            progressText.setText("Select or record a video first.");
            return;
        }
        FieldglassClient.VideoMetadata meta = FieldglassClient.queryVideoMetadata(this, uri);
        if (meta.sizeBytes > FieldglassClient.MAX_UPLOAD_BYTES) {
            progressText.setText("Blocked: " + meta.displayName + " ("
                    + FieldglassClient.formatMegabytes(meta.sizeBytes) + ") exceeds 512 MiB cap.");
            return;
        }
        String rawPrompt = promptInput.getText() == null ? "" : promptInput.getText().toString().trim();
        String prompt = rawPrompt.isEmpty() ? DEFAULT_PROMPT : rawPrompt;
        String sisterKey = selectedSisterKey();
        boolean allowCloud = allowCloudBox.isChecked();
        String endpoint = ElizaGemClient.savedEndpoint(this);

        cancelActiveUpload();
        uploadBtn.setEnabled(false);
        cancelBtn.setEnabled(true);
        cancelBtn.setAlpha(1.0f);
        progressBar.setVisibility(View.VISIBLE);
        progressBar.setIndeterminate(meta.sizeBytes <= 0L);
        progressBar.setProgress(0);
        progressText.setText("Streaming " + meta.displayName + " to " + endpoint + "...");

        activeUploadFuture = executor.submit(() -> {
            FieldglassClient.UploadResult res = client.uploadVideo(
                    this,
                    endpoint,
                    uri,
                    meta.displayName,
                    prompt,
                    sisterKey,
                    allowCloud,
                    (sent, total) -> runOnUiThread(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        if (total > 0L) {
                            progressBar.setIndeterminate(false);
                            int pct = (int) Math.max(0L, Math.min(100L, (sent * 100L) / total));
                            progressBar.setProgress(pct);
                            progressText.setText(String.format(Locale.US,
                                    "Uploading %d%% (%s / %s)",
                                    pct,
                                    FieldglassClient.formatMegabytes(sent),
                                    FieldglassClient.formatMegabytes(total)));
                        } else {
                            progressBar.setIndeterminate(true);
                            progressText.setText("Uploading " + FieldglassClient.formatMegabytes(sent) + "...");
                        }
                    }));

            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                uploadBtn.setEnabled(true);
                cancelBtn.setEnabled(false);
                cancelBtn.setAlpha(0.55f);
                progressBar.setIndeterminate(false);
                if (res.ok) {
                    lastUploadResult = res;
                    progressBar.setProgress(100);
                    progressText.setText("Uploaded & analyzed: " + res.jobId);
                    resultText.setText(res.buildSummaryText());
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.GREEN));
                    bridgeBadge.setText("Workstation Fieldglass Linked · Job " + res.jobId);
                    probeAndLoadRecentAsync();
                } else {
                    progressBar.setProgress(0);
                    progressText.setText(res.error.isEmpty() ? "Upload failed" : res.error);
                    resultText.setText(res.buildSummaryText());
                }
            });
        });
    }

    private void cancelActiveUpload() {
        Future<?> fut = activeUploadFuture;
        activeUploadFuture = null;
        if (fut != null && !fut.isDone()) {
            fut.cancel(true);
            uploadBtn.setEnabled(true);
            cancelBtn.setEnabled(false);
            cancelBtn.setAlpha(0.55f);
            progressBar.setIndeterminate(false);
            progressBar.setProgress(0);
            progressText.setText("Upload cancelled.");
        }
    }

    private void openInTalk() {
        String sisterKey = selectedSisterKey();
        String seedPrompt;
        if (lastUploadResult != null && lastUploadResult.ok) {
            seedPrompt = FieldglassClient.buildTalkSeedPrompt(lastUploadResult);
            sisterKey = lastUploadResult.sister;
        } else if (selectedAttachment != null) {
            seedPrompt = "Discuss this offline video (" + selectedAttachment.displayName + "): "
                    + selectedAttachment.offlineReport;
        } else {
            seedPrompt = "Tell me how Fieldglass analyzes videos with sharpest-frame extraction and Kloster A_0.08.";
        }
        Intent talk = new Intent(this, ConversationActivity.class)
                .putExtra(ConversationActivity.EXTRA_INITIAL_PROMPT, seedPrompt)
                .putExtra(ConversationActivity.EXTRA_SISTER_ID, sisterKey);
        startActivity(talk);
    }

    private String selectedSisterKey() {
        int pos = sisterSpinner == null ? 0 : sisterSpinner.getSelectedItemPosition();
        if (pos >= 0 && pos < sisterSpecs.size()) {
            return sisterSpecs.get(pos).key;
        }
        return "zoe";
    }

    private void probeAndLoadRecentAsync() {
        String endpoint = ElizaGemClient.savedEndpoint(this);
        executor.execute(() -> {
            boolean ready = client.probeReady(endpoint);
            workstationReachable = ready;
            List<FieldglassClient.UploadResult> jobs = new ArrayList<>();
            if (ready) {
                try {
                    jobs.addAll(client.listVideos(endpoint));
                } catch (Exception ignored) {
                }
            }
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (ready) {
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.GREEN));
                    bridgeBadge.setText("Workstation Fieldglass Ready (" + endpoint + ")");
                } else {
                    setDotColor(bridgeDot, Ui.resolveColor(this, Ui.CYAN));
                    bridgeBadge.setText("Offline Mode · Run scripts/zoe-fieldglass-pixel or adb reverse tcp:8765 tcp:8765");
                }
                renderRecentJobs(jobs, ready);
            });
        });
    }

    private void renderRecentJobs(List<FieldglassClient.UploadResult> jobs, boolean reachable) {
        recentList.removeAllViews();
        int inkPrimary = Ui.textColor(this);
        int inkMuted = Ui.mutedColor(this);
        int tonalWell = Ui.tonalWellColor(this);
        if (!reachable) {
            recentList.addView(Ui.text(this,
                    "Workstation unreachable. Connect USB ADB (`adb reverse tcp:8765 tcp:8765`) and refresh.",
                    12f, inkMuted));
            return;
        }
        if (jobs == null || jobs.isEmpty()) {
            recentList.addView(Ui.text(this, "No Fieldglass videos uploaded yet.", 12f, inkMuted));
            return;
        }
        int limit = Math.min(jobs.size(), 15);
        for (int i = 0; i < limit; i++) {
            FieldglassClient.UploadResult job = jobs.get(i);
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.VERTICAL);
            row.setPadding(Ui.dp(this, 10), Ui.dp(this, 8), Ui.dp(this, 10), Ui.dp(this, 8));
            GradientDrawable bg = new GradientDrawable();
            bg.setColor(tonalWell);
            bg.setCornerRadius(Ui.dp(this, 12));
            row.setBackground(bg);

            TextView title = Ui.text(this,
                    job.filename + " (" + FieldglassClient.formatMegabytes(job.sizeBytes) + ")",
                    13.5f, inkPrimary);
            title.setTypeface(Ui.SANS_MEDIUM);
            title.setSingleLine(true);
            title.setEllipsize(TextUtils.TruncateAt.END);
            title.setPadding(0, 0, 0, 0);
            row.addView(title);

            TextView sub = Ui.text(this,
                    String.format(Locale.US, "%s · %.1fs · sharp=%.1f · A_%.2f=%d · %s",
                            job.jobId, job.durationSec, job.laplacianSharpness,
                            job.tau, job.klosterATau, job.sister),
                    11.5f, inkMuted);
            sub.setPadding(0, Ui.dp(this, 2), 0, 0);
            row.addView(sub);

            row.setOnClickListener(Ui.withHaptic(v -> {
                lastUploadResult = job;
                resultText.setText(job.buildSummaryText());
                progressText.setText("Loaded job " + job.jobId + ". Tap Ask Zoe in Talk to discuss.");
            }));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.setMargins(0, 0, 0, Ui.dp(this, 6));
            recentList.addView(row, lp);
        }
    }

    private TextView sectionLabel(String text, int color) {
        TextView tv = Ui.text(this, text, 11f, color);
        tv.setTypeface(Ui.SANS_BOLD);
        tv.setLetterSpacing(0.08f);
        tv.setPadding(0, 0, 0, Ui.dp(this, 8));
        return tv;
    }

    private LinearLayout buildCard(int bgColor, int borderColor) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(Ui.dp(this, 14), Ui.dp(this, 14), Ui.dp(this, 14), Ui.dp(this, 14));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setStroke(Ui.strokePx(this, 1f), borderColor);
        bg.setCornerRadius(Ui.dp(this, 18));
        card.setBackground(bg);
        return card;
    }

    private void addCardWithMargin(LinearLayout parent, View card, int bottomDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, Ui.dp(this, bottomDp));
        parent.addView(card, lp);
    }

    private Button buildSquareIconBtn(String glyph, String desc, int bgColor, int textColor, View.OnClickListener onClick) {
        Button b = new Button(this);
        b.setText(glyph);
        b.setTextSize(18f);
        b.setTextColor(textColor);
        b.setAllCaps(false);
        b.setContentDescription(desc);
        b.setMinWidth(Ui.dp(this, 48));
        b.setMinHeight(Ui.dp(this, 48));
        b.setPadding(0, 0, 0, 0);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 24));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        b.setOnClickListener(Ui.withHaptic(onClick));
        return b;
    }

    private Button buildPill(String label, int bgColor, int textColor, View.OnClickListener onClick) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(13f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setTextColor(textColor);
        b.setAllCaps(false);
        b.setSingleLine(true);
        b.setEllipsize(TextUtils.TruncateAt.END);
        b.setMinHeight(Ui.dp(this, 48));
        b.setMinimumHeight(Ui.dp(this, 48));
        b.setPadding(Ui.dp(this, 12), 0, Ui.dp(this, 12), 0);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(bgColor);
        bg.setCornerRadius(Ui.dp(this, 14));
        b.setBackground(bg);
        b.setStateListAnimator(null);
        Ui.attachPressSpring(b);
        b.setOnClickListener(Ui.withHaptic(onClick));
        return b;
    }

    private void addWeighted(LinearLayout row, View child, int marginEndDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(0, 0, Ui.dp(this, marginEndDp), 0);
        row.addView(child, lp);
    }

    private static void setDotColor(View dot, int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(color);
        dot.setBackground(bg);
    }
}
