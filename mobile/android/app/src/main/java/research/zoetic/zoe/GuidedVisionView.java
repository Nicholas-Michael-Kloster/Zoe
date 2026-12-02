package research.zoetic.zoe;

import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.net.Uri;
import android.widget.ScrollView;

import java.io.IOException;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Zoe Guided Vision (v1.0.0): modular native camera / gallery inspection view.
 *
 * Delegates layout, 2x2 observation cards, and dialogs to {@link GuidedVisionControlsView}
 * and routes multimodal frame inspection through {@link VisionChatClient} ({@code POST /api/vision-chat})
 * with {@code $0.00} offline grounding fallback (zero {@code gear="gear3"} calls to {@code /api/chat}).
 */
final class GuidedVisionView extends ScrollView implements GuidedVisionControlsView.Actions {
    private final MainActivity activity;
    private final ElizaGemClient studioClient = new ElizaGemClient();
    private final VisionChatClient visionChatClient = new VisionChatClient();
    private final GuidedVisionControlsView ui;
    private final ExecutorService analysisExecutor = Executors.newSingleThreadExecutor();

    private DeviceAiController deviceAi;
    private boolean autoSpeak;
    private String lastOcr = "";
    private String lastLabels = "";
    private String lastJudgeReport = "";
    private String lastPaletteSummary = "";
    private FramePalette.Analysis lastPaletteAnalysis;
    private String lastDeviceAi = "";
    private String lastCloud = "";
    private String lastStructuralNote = "";
    private PatentReverseImageEngine.VisualSignature lastVisualSignature;
    private VisionPriorStore.MatchResult lastPriorMatch;
    private byte[] lastFrameJpeg;
    private String spoken = "no photo yet. tap take photo, record video, or gallery";
    private String shared = spoken;

    GuidedVisionView(MainActivity activity) {
        super(activity);
        this.activity = activity;
        setFillViewport(true);
        setBackgroundColor(Color.TRANSPARENT);

        ui = new GuidedVisionControlsView(activity, this);
        addView(ui);

        analysisExecutor.execute(() -> {
            MediaChatHelper.warmUp();
            VisionPriorStore.loadAll(activity);
            VisionPriorStore.loadBaselineAtlas(activity);
        });
        if (DeviceAiController.hasRealAiCoreService(activity)) {
            ensureDeviceAi().autoPrepareQuietly();
        }
    }

    @Override public void onStartLiveGuidedVision() { activity.openLiveGuidedVision(); }
    @Override public void onStartLiveScreenshare() {
        activity.startActivity(new Intent(activity, ZoeLiveActivity.class)
                .putExtra(ZoeLiveActivity.EXTRA_START_SCREENSHARE, true));
    }
    @Override public void onTakePhoto() { activity.launchSystemCameraPhoto(); }
    @Override public void onRecordVideo() { activity.launchSystemCameraVideo(); }
    @Override public void onPickGallery() { activity.pickVisionMedia(); }
    @Override public void onStartListening() { activity.startListening(); }
    @Override public void onRepeatCurrent() { activity.repeatCurrent(); }
    @Override public void onStopAll() { activity.stopAllOutput(); }
    @Override public void onOpenChatWithObservation() { openChatWithObservation(); }
    @Override public void onDigestToZoe() { digestCurrentFrameToZoe(false); }
    @Override public void onSaveToDevice() { saveCurrentFrameToDeviceLearn(false); }
    @Override public void onSaveToDrive() { saveCurrentFrameToDriveLearn(false); }
    @Override public void onTeachObject() { promptTeachObject(); }
    @Override public void onRunPatentPrior() { runSilentPatentPrior(); }
    @Override public void onShowLearnedMemory() { showLearnedMemoryDialog(); }
    @Override public void onToggleAutoSpeak() { toggleAutoSpeak(); }
    @Override public void onCycleAutoLearn() { cycleAutoLearn(); }
    @Override public void onPickDriveFolder() { activity.pickZoeLearnDriveFolder(); }
    @Override public void onPromptSaveJournal() { promptSaveToJournal(); }
    @Override public void onSharePhoto() { sharePhotoWithApps(); }
    @Override public void onAskCloudVision() { askCloudVision(); }
    @Override public void onShareText() { activity.shareCurrent(); }
    @Override public void onOpenLiveExplore() { activity.openLiveExplore(); }
    @Override public void onCheckDeviceAi() { ensureDeviceAi().check(); }
    @Override public void onEnableDeviceAi() { ensureDeviceAi().enable(); }

    void startCamera() { activity.launchSystemCameraPhoto(); }
    void requestInspection() { activity.launchSystemCameraPhoto(); }

    private boolean isHostAlive() { return !activity.isFinishing() && !activity.isDestroyed(); }

    private void toggleAutoSpeak() {
        autoSpeak = !autoSpeak;
        ui.autoSpeakButton.setText(autoSpeak ? "Auto-Speak: On" : "Auto-Speak: Off");
        setStatus(autoSpeak ? "auto-speak enabled for inspections" : "auto-speak turned off");
    }

    private DeviceAiController ensureDeviceAi() {
        if (deviceAi == null) deviceAi = new DeviceAiController(activity, this::setStatus);
        return deviceAi;
    }

    void inspectPickedMedia(Uri uri, boolean isVideo) {
        if (uri == null) return;
        setStatus(isVideo ? "analyzing video keyframes offline…" : "analyzing photo offline…");
        analysisExecutor.execute(() -> {
            try {
                MediaChatHelper.MediaAttachment att = isVideo
                        ? MediaChatHelper.analyzeVideoUri(activity, uri)
                        : MediaChatHelper.analyzePhotoUri(activity, uri);
                Bitmap bmp = (att.jpegBytes != null && att.jpegBytes.length > 0)
                        ? BitmapFactory.decodeByteArray(att.jpegBytes, 0, att.jpegBytes.length)
                        : att.thumbnail;
                FramePalette.Analysis palette = bmp != null ? FramePalette.analyzeBitmap(bmp) : null;
                PatentReverseImageEngine.VisualSignature sig = bmp != null
                        ? PatentReverseImageEngine.extractFromBitmap(bmp, true) : null;
                VisionPriorStore.MatchResult priorMatch = sig != null
                        ? VisionPriorStore.matchSignature(activity, sig, VisionPriorStore.DEFAULT_MIN_SCORE) : null;
                byte[] jpegBytes = (att.jpegBytes != null && att.jpegBytes.length > 0)
                        ? att.jpegBytes
                        : (bmp != null ? GuidedVisionControlsView.compressBoundedJpeg(bmp) : new byte[0]);
                if (bmp != null && bmp != att.thumbnail && !bmp.isRecycled()) bmp.recycle();

                post(() -> applyInspectedResult(att, jpegBytes, sig, priorMatch, palette));
            } catch (Exception err) {
                post(() -> {
                    if (isHostAlive()) setStatus("could not inspect media: " + err.getMessage());
                });
            }
        });
    }

    private void applyInspectedResult(
            MediaChatHelper.MediaAttachment att,
            byte[] jpegBytes,
            PatentReverseImageEngine.VisualSignature sig,
            VisionPriorStore.MatchResult priorMatch,
            FramePalette.Analysis palette) {
        if (!isHostAlive()) return;
        lastFrameJpeg = jpegBytes;
        lastVisualSignature = sig;
        lastPriorMatch = priorMatch;
        lastPaletteAnalysis = palette;
        lastStructuralNote = "";
        lastCloud = "";
        lastDeviceAi = "";
        lastJudgeReport = AblationDefensiveShield.sanitizeUntrustedVisionText(
                att.offlineReport == null ? "" : att.offlineReport).sanitizedText;
        lastOcr = AblationDefensiveShield.sanitizeUntrustedVisionText(
                ArExploreBrain.extractOcrSnippet(lastJudgeReport)).sanitizedText;
        lastLabels = GuidedVisionControlsView.extractFormattedLabels(lastJudgeReport);
        lastPaletteSummary = palette != null ? palette.summary().toLowerCase(Locale.US) : "";

        if (jpegBytes != null && jpegBytes.length > 0) {
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inSampleSize = 2;
            Bitmap previewBmp = BitmapFactory.decodeByteArray(jpegBytes, 0, jpegBytes.length, opts);
            if (previewBmp != null) {
                ui.mediaPreview.setImageBitmap(previewBmp);
                ui.mediaPreview.setVisibility(VISIBLE);
                ui.emptyCameraPrompt.setVisibility(GONE);
                // Tier 2 native AICore Gemini Nano quiet enrichment when available on-device
                if (deviceAi != null && deviceAi.isReady()) {
                    deviceAi.describe(previewBmp, desc -> {
                        if (isHostAlive() && desc != null && !desc.trim().isEmpty()) {
                            lastDeviceAi = AblationDefensiveShield.sanitizeUntrustedVisionText(desc).sanitizedText;
                            if (lastCloud.isEmpty()) {
                                lastCloud = lastDeviceAi;
                                renderStructuredObservationCards();
                            }
                        }
                    });
                }
            }
        } else if (att.thumbnail != null) {
            ui.mediaPreview.setImageBitmap(att.thumbnail);
            ui.mediaPreview.setVisibility(VISIBLE);
            ui.emptyCameraPrompt.setVisibility(GONE);
        }

        boolean hasFrame = jpegBytes != null && jpegBytes.length > 0;
        ui.saveJournalButton.setEnabled(hasFrame);
        ui.sharePhotoButton.setEnabled(hasFrame);
        ui.cloudAskButton.setEnabled(hasFrame);
        ui.teachObjectButton.setEnabled(sig != null);
        ui.patentPriorButton.setEnabled(hasFrame && sig != null);
        ui.askZoeButton.setVisibility(VISIBLE);
        ui.learnBar.setVisibility(VISIBLE);
        refreshMemoryBadge();
        renderStructuredObservationCards();
        shared = GuidedVisionControlsView.buildPlainShareSummary(
                lastCloud, lastPriorMatch, lastOcr, lastLabels, lastPaletteSummary);
        spoken = lastJudgeReport.length() > 1100 ? lastJudgeReport.substring(0, 1100) : lastJudgeReport;
        setStatus(priorMatch != null
                ? "recognized \"" + priorMatch.prototype.label.toLowerCase(Locale.US) + "\" from visual memory"
                : "inspection complete · tap ask zoe, digest to zoe, or take another photo");
        ui.observationGrid.announceForAccessibility("Inspection complete");
        if (autoSpeak && !spoken.isEmpty()) activity.speak(spoken);
        if (hasFrame) {
            ZoeLearnQueue.Destination dest = ZoeLearnQueue.savedDestination(activity);
            if (dest == ZoeLearnQueue.Destination.INSTANT_DIGEST) digestCurrentFrameToZoe(true);
            else if (dest == ZoeLearnQueue.Destination.DEVICE_FOLDER) saveCurrentFrameToDeviceLearn(true);
            else if (dest == ZoeLearnQueue.Destination.GOOGLE_DRIVE) saveCurrentFrameToDriveLearn(true);
        }
    }

    private void renderStructuredObservationCards() {
        ui.renderCards(lastCloud, lastPriorMatch, lastStructuralNote, lastVisualSignature,
                lastOcr, lastLabels, lastPaletteAnalysis);
    }

    private void refreshMemoryBadge() {
        ui.memoryBadgeButton.setText("Memory: " + VisionPriorStore.learnedCount(activity));
    }

    private void promptTeachObject() {
        if (lastVisualSignature == null) {
            setStatus("take or pick a photo first before teaching zoe");
            return;
        }
        String defaultGuess = lastPriorMatch != null
                ? lastPriorMatch.prototype.label : ArExploreBrain.extractPrimaryLabel(lastJudgeReport);
        GuidedVisionControlsView.showTeachDialog(activity, defaultGuess, raw -> {
            String name = VisionPriorStore.cleanLabel(raw).toLowerCase(Locale.US);
            if (name.isEmpty()) {
                setStatus("enter a short object name so zoe can learn its shape");
                return;
            }
            PatentReverseImageEngine.VisualSignature sig = lastVisualSignature;
            VisionPriorStore.teach(activity, name, sig, "user_confirmed", "", "");
            lastPriorMatch = VisionPriorStore.matchSignature(activity, sig, 0.5f);
            lastStructuralNote = "saved \"" + name + "\"";
            refreshMemoryBadge();
            renderStructuredObservationCards();
            shared = GuidedVisionControlsView.buildPlainShareSummary(
                    lastCloud, lastPriorMatch, lastOcr, lastLabels, lastPaletteSummary);
            setStatus("learned \"" + name + "\" offline");
        });
    }

    private void runSilentPatentPrior() {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0 || lastVisualSignature == null) {
            setStatus("take or pick a photo first");
            return;
        }
        final byte[] snapshot = lastFrameJpeg;
        final String judge = lastJudgeReport;
        final PatentReverseImageEngine.VisualSignature sig = lastVisualSignature;
        ui.patentPriorButton.setEnabled(false);
        setStatus("checking physical patent contour priors…");
        analysisExecutor.execute(() -> {
            Bitmap bmp = BitmapFactory.decodeByteArray(snapshot, 0, snapshot.length);
            GooglePatentsClient.LookupResult res = GooglePatentsClient.silentResolveForVision(bmp, judge, "", 0f);
            if (bmp != null && !bmp.isRecycled()) bmp.recycle();
            post(() -> {
                if (!isHostAlive()) return;
                ui.patentPriorButton.setEnabled(lastFrameJpeg != null && lastFrameJpeg.length > 0);
                GooglePatentsClient.PatentMatch top = res.topMatch();
                if (top != null) {
                    String concept = GooglePatentsClient.cleanPhysicalConcept(top.title).toLowerCase(Locale.US);
                    VisionPriorStore.teach(activity, concept, sig, "patent_cpc", top.publicationNumber, top.dimensionsNote);
                    lastPriorMatch = VisionPriorStore.matchSignature(activity, sig, 0.5f);
                    lastStructuralNote = "patent prior: " + concept;
                    refreshMemoryBadge();
                    renderStructuredObservationCards();
                    shared = GuidedVisionControlsView.buildPlainShareSummary(
                            lastCloud, lastPriorMatch, lastOcr, lastLabels, lastPaletteSummary);
                    spoken = "structural prior identified " + concept;
                    setStatus("learned \"" + concept + "\" into offline memory");
                    if (autoSpeak) activity.speak(spoken);
                } else {
                    setStatus("no high-confidence patent contour match · tap teach zoe to train directly");
                }
            });
        });
    }

    private void showLearnedMemoryDialog() {
        GuidedVisionControlsView.showLearnedMemoryDialog(activity, () -> {
            lastPriorMatch = null;
            refreshMemoryBadge();
            renderStructuredObservationCards();
            setStatus("cleared local visual memory");
        });
    }

    private void promptSaveToJournal() {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0) {
            setStatus("take or pick a photo first");
            return;
        }
        GuidedVisionControlsView.showSaveJournalDialog(
                activity, lastFrameJpeg, lastOcr, lastLabels, lastPaletteSummary,
                lastDeviceAi, lastCloud, () -> setStatus("saved locally to journal"));
    }

    private void sharePhotoWithApps() {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0) {
            setStatus("take or pick a photo first");
            return;
        }
        String safeShared = AblationDefensiveShield.redactSecretsForEgress(shared).redactedText;
        GuidedVisionControlsView.sharePhoto(activity, lastFrameJpeg, safeShared, this::setStatus);
    }

    private void cycleAutoLearn() {
        ZoeLearnQueue.Destination next = ZoeLearnQueue.savedDestination(activity).next();
        ZoeLearnQueue.saveDestination(activity, next);
        ui.autoLearnButton.setText(next.shortLabel.toLowerCase(Locale.US));
        if (next == ZoeLearnQueue.Destination.GOOGLE_DRIVE && ZoeLearnQueue.savedDriveTreeUri(activity) == null) {
            setStatus("auto-learn set to google drive · tap pick drive folder to link");
        } else {
            setStatus(next.shortLabel.toLowerCase(Locale.US) + " (" + next.helper.toLowerCase(Locale.US) + ")");
        }
    }

    void onLearnFolderPicked(Uri uri) {
        ui.pickDriveFolderButton.setText("Drive: Linked");
        ui.autoLearnButton.setText(ZoeLearnQueue.savedDestination(activity).shortLabel.toLowerCase(Locale.US));
        setStatus("linked google drive folder for zoe learn");
        if (lastFrameJpeg != null && lastFrameJpeg.length > 0) saveCurrentFrameToDriveLearn(false);
    }

    private String bestGuessLabel() {
        if (lastPriorMatch != null && !lastPriorMatch.prototype.label.isEmpty()) return lastPriorMatch.prototype.label;
        String primary = ArExploreBrain.extractPrimaryLabel(lastJudgeReport);
        if (primary != null && !primary.isEmpty()) return primary;
        if (!lastOcr.isEmpty()) return lastOcr.length() > 24 ? lastOcr.substring(0, 24) : lastOcr;
        return "zoe_observation";
    }

    private void digestCurrentFrameToZoe(boolean autoTriggered) {
        if (lastVisualSignature == null) { setStatus("take or pick a photo first"); return; }
        final String label = VisionPriorStore.cleanLabel(bestGuessLabel()).toLowerCase(Locale.US);
        final PatentReverseImageEngine.VisualSignature sig = lastVisualSignature;
        ui.digestZoeButton.setEnabled(false);
        setStatus((autoTriggered ? "auto-learn: digesting " : "digesting ") + "\"" + label + "\" into zoe…");
        analysisExecutor.execute(() -> {
            VisionPriorStore.teach(activity, label, sig, "guided_learn", "", "");
            int totalDigested = ZoeLearnQueue.incrementDigestedCount(activity);
            String endpoint = ElizaGemClient.savedEndpoint(activity);
            boolean syncedWorkstation = false;
            int cycleNum = 0;
            try {
                MobileDigestionBundle.Summary bundle = MobileDigestionBundle.collect(activity, new ZoeBrainEngine(activity));
                ElizaGemClient.DigestResult res = studioClient.digestMobileBundle(endpoint, bundle.bundleJson);
                syncedWorkstation = res != null && res.available;
                cycleNum = res != null ? res.cycleNumber : 0;
            } catch (Exception ignored) {
            }
            final boolean synced = syncedWorkstation;
            final int cycle = cycleNum;
            post(() -> {
                if (!isHostAlive()) return;
                ui.digestZoeButton.setEnabled(true);
                refreshMemoryBadge();
                setStatus(synced
                        ? "zoe digested \"" + label + "\" live (workstation cycle #" + cycle + " · " + totalDigested + " total)"
                        : "zoe learned \"" + label + "\" offline (" + totalDigested + " total)");
            });
        });
    }

    private void saveCurrentFrameToDeviceLearn(boolean autoTriggered) {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0) { setStatus("take or pick a photo first"); return; }
        final byte[] bytes = lastFrameJpeg;
        final String label = bestGuessLabel();
        ui.saveLearnDeviceButton.setEnabled(false);
        analysisExecutor.execute(() -> {
            try {
                String path = ZoeLearnQueue.saveToDeviceZoeLearn(activity, bytes, label);
                int qCount = ZoeLearnQueue.queuedCount(activity);
                post(() -> {
                    if (!isHostAlive()) return;
                    ui.saveLearnDeviceButton.setEnabled(true);
                    setStatus((autoTriggered ? "auto-saved to " : "saved to ") + path.toLowerCase(Locale.US) + " (" + qCount + " saved)");
                });
            } catch (IOException err) {
                post(() -> {
                    if (!isHostAlive()) return;
                    ui.saveLearnDeviceButton.setEnabled(true);
                    setStatus("could not save to device: " + err.getMessage());
                });
            }
        });
    }

    private void saveCurrentFrameToDriveLearn(boolean autoTriggered) {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0) { setStatus("take or pick a photo first"); return; }
        Uri treeUri = ZoeLearnQueue.savedDriveTreeUri(activity);
        if (treeUri == null) {
            if (autoTriggered) saveCurrentFrameToDeviceLearn(true);
            else GuidedVisionControlsView.showDriveLinkDialog(activity, lastFrameJpeg, bestGuessLabel(), shared, this::setStatus);
            return;
        }
        final byte[] bytes = lastFrameJpeg;
        final String label = bestGuessLabel();
        ui.saveLearnDriveButton.setEnabled(false);
        analysisExecutor.execute(() -> {
            try {
                String fileName = ZoeLearnQueue.saveToPickedTreeFolder(activity, treeUri, bytes, label);
                post(() -> {
                    if (!isHostAlive()) return;
                    ui.saveLearnDriveButton.setEnabled(true);
                    setStatus((autoTriggered ? "auto-saved to drive: " : "saved to drive: ") + fileName.toLowerCase(Locale.US));
                });
            } catch (IOException err) {
                post(() -> {
                    if (!isHostAlive()) return;
                    ui.saveLearnDriveButton.setEnabled(true);
                    ZoeLearnQueue.shareToGoogleDrive(activity, bytes, label, shared);
                    setStatus("opened google drive share sheet");
                });
            }
        });
    }

    private void openChatWithObservation() {
        StringBuilder q = new StringBuilder("guided vision inspected a frame.\n");
        if (!lastOcr.isEmpty()) q.append("visible text: ").append(lastOcr).append("\n");
        if (!lastLabels.isEmpty()) q.append("labels: ").append(lastLabels.replace("\n", ", ")).append("\n");
        if (lastPriorMatch != null) q.append("learned match: ").append(lastPriorMatch.prototype.label).append("\n");
        if (!lastPaletteSummary.isEmpty()) q.append("light & color: ").append(lastPaletteSummary).append("\n");
        q.append("help me understand what i'm looking at");
        Intent chat = new Intent(activity, ConversationActivity.class)
                .putExtra(ConversationActivity.EXTRA_INITIAL_PROMPT, q.toString().trim());
        activity.startActivity(chat);
        if (!activity.isComfortMode()) activity.overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out);
    }

    private void askCloudVision() {
        if (lastFrameJpeg == null || lastFrameJpeg.length == 0) { setStatus("take or pick a photo first"); return; }
        final byte[] snapshot = lastFrameJpeg;
        final String safeJudge = AblationDefensiveShield.sanitizeUntrustedVisionText(lastJudgeReport)
                .formatForPromptContext();
        final String sceneCtx = (safeJudge + (lastPaletteSummary.isEmpty() ? "" : " Light & color: " + lastPaletteSummary)).trim();
        final String key = CloudVisionClient.savedApiKey(activity);
        ui.cloudAskButton.setEnabled(false);
        if (key.isEmpty()) {
            setStatus("inspecting frame via workstation vision…");
            String prompt = "Describe clearly what is in this image and summarize key visible details concisely.";
            analysisExecutor.execute(() -> {
                try {
                    VisionChatClient.VisionChatResult res = visionChatClient.chatVision(prompt, snapshot, "zoe", sceneCtx);
                    applyDeepInspectAnswer(res.reply, res.offlineFallback ? "offline vision grounding ready" : "workstation vision replied");
                } catch (Exception err) {
                    applyDeepInspectAnswer(LiveViewErgonomics.buildGroundedVisualAnswer(sceneCtx, Float.NaN, Float.NaN, false),
                            "offline vision summary · tap ask zoe about this");
                }
            });
            return;
        }
        String model = CloudVisionClient.savedModel(activity);
        setStatus("inspecting with " + model.toLowerCase(Locale.US) + "…");
        String safeOcr = AblationDefensiveShield.sanitizeUntrustedVisionText(lastOcr).formatForPromptContext();
        String prompt = AblationDefensiveShield.redactSecretsForEgress(
                "Describe clearly and honestly what is in this image without em dashes. "
                        + (safeOcr.isEmpty() ? "" : "On-device OCR read: " + safeOcr + ". ")).redactedText;
        analysisExecutor.execute(() -> {
            try {
                String answer = OnDeviceLlmEngine.enforceZoeSovereignty(CloudVisionClient.askVision(key, model, prompt, snapshot));
                applyDeepInspectAnswer(answer, "deep inspect complete");
            } catch (Exception error) {
                post(() -> {
                    if (!isHostAlive()) return;
                    ui.cloudAskButton.setEnabled(true);
                    setStatus("deep inspect failed: " + error.getMessage());
                });
            }
        });
    }

    private void applyDeepInspectAnswer(String answer, String statusMsg) {
        post(() -> {
            if (!isHostAlive()) return;
            ui.cloudAskButton.setEnabled(true);
            lastCloud = answer;
            renderStructuredObservationCards();
            shared = GuidedVisionControlsView.buildPlainShareSummary(
                    lastCloud, lastPriorMatch, lastOcr, lastLabels, lastPaletteSummary);
            spoken = answer.length() > 1100 ? answer.substring(0, 1100) : answer;
            setStatus(statusMsg);
            if (autoSpeak) activity.speak(spoken);
        });
    }

    void setStatus(String value) { ui.status.setText(value == null ? "" : value); }
    String spokenSummary() { return spoken; }
    String shareText() { return shared; }
    void pauseCamera() { }

    void close() {
        lastFrameJpeg = null;
        if (deviceAi != null) deviceAi.close();
        analysisExecutor.shutdownNow();
    }
}
