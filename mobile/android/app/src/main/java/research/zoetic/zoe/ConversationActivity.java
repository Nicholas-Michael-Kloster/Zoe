package research.zoetic.zoe;

import android.Manifest;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.view.View;

import androidx.activity.ComponentActivity;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Primary ChatGPT / Gemini style Zoe Experience (v1.0.0):
 *   - Opens straight into serene conversational chat with Zoe & all 9 Canonical Sisters
 *   - Slide-over navigation drawer with Capabilities (Live Vision, Live Voice Orb,
 *     9 Sisters Council, Dorothy 3D Brain, Kloster A_tau(p) Lab), Recent Chats & Settings
 *   - Real pixel-seeing POST /api/vision-chat routing, normalized :8765 gear (zero "gear3" 400s),
 *     Kokoro-82M :8766 / ZoeNativeVoice / OS TTS, and offline Qwen 2.5 1.5B fallback
 */
public final class ConversationActivity extends ComponentActivity implements ConversationHeaderView.Actions {
    static final String EXTRA_INITIAL_PROMPT = "zoe_initial_prompt";
    static final String EXTRA_SISTER_ID = "zoe_sister_id";
    private static final int MICROPHONE_PERMISSION = 73;

    private enum BrainMode { AUTO, STEM, LOCAL_LLM, LAB_QWEN, CLOUD_AI }

    private final ExecutorService executor = Executors.newFixedThreadPool(3, r -> {
        Thread t = new Thread(r, "zoe-chat-worker");
        t.setDaemon(true);
        return t;
    });
    private final ElizaGemClient studioClient = new ElizaGemClient();
    private final VisionChatClient visionChatClient = new VisionChatClient();
    private volatile boolean workstationReachable, workstationFrontierReady, kokoroReachable, romeReachable;
    private volatile String workstationModelLabel = "";

    private ZoeBrainEngine brain;
    private ZoeNativeVoice nativeVoice;
    private OnDeviceLlmEngine localLlm;
    private ConversationTurnRouter turnRouter;
    private ConversationHeaderView ui;

    private final List<ChatHistoryStore.ChatThread> threads = new ArrayList<>();
    private ChatHistoryStore.ChatThread currentThread;
    private BrainMode brainMode = BrainMode.AUTO;
    private boolean webSearchEnabled, claraCheckEnabled, ttsReady, startWhenReady, captionMode, autoSpeakTyped, useNativeVoice, talkTorchOn;
    private volatile boolean active;
    private String activeSisterKey = "zoe";
    private MediaChatHelper.MediaAttachment pendingAttachment;
    private Uri pendingChatCaptureUri;

    private final ActivityResultLauncher<Uri> takeChatPhotoLauncher = registerForActivityResult(
            new ActivityResultContracts.TakePicture(), s -> {
                Uri u = pendingChatCaptureUri; pendingChatCaptureUri = null;
                if (Boolean.TRUE.equals(s) && u != null) attachMediaUri(u, false);
            });
    private final ActivityResultLauncher<Uri> takeChatVideoLauncher = registerForActivityResult(
            new ActivityResultContracts.CaptureVideo(), s -> {
                Uri u = pendingChatCaptureUri; pendingChatCaptureUri = null;
                if (Boolean.TRUE.equals(s) && u != null) attachMediaUri(u, true);
            });
    private final ActivityResultLauncher<String[]> pickPhotoLauncher = registerForActivityResult(
            new ActivityResultContracts.OpenDocument(), u -> { if (u != null) attachMediaUri(u, false); });
    private final ActivityResultLauncher<String[]> pickVideoLauncher = registerForActivityResult(
            new ActivityResultContracts.OpenDocument(), u -> { if (u != null) attachMediaUri(u, true); });

    private TextToSpeech textToSpeech;
    private SpeechRecognizer recognizer;
    private final List<Voice> voices = new ArrayList<>();
    private final List<OsToolsBridge.ActionSuggestion> pendingPlan = new ArrayList<>();
    private final AtomicLong speechTurnEpoch = new AtomicLong(0);
    private final AtomicLong listenEpoch = new AtomicLong(0);
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private int speechRetryCount;
    private boolean preferOnDeviceSpeech = true;
    private int selectedVoiceIndex;
    private String lastResponse = "Hi, I'm Zoe. Ready at your side, completely offline. What shall we explore or build together today?";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ZoeCrestView.preloadAsync(this);
        brain = new ZoeBrainEngine(this);
        nativeVoice = new ZoeNativeVoice();
        localLlm = new OnDeviceLlmEngine(this);
        turnRouter = new ConversationTurnRouter(visionChatClient, studioClient, brain);

        String extraSister = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_SISTER_ID);
        if (extraSister != null && !extraSister.trim().isEmpty()) {
            activeSisterKey = brain.setSelectedSisterKey(extraSister).key;
        } else {
            activeSisterKey = brain.getSelectedSisterKey();
        }
        ZoeUnifiedSettings.Config unified = ZoeUnifiedSettings.load(this);
        webSearchEnabled = unified.webGroundingEnabled;
        useNativeVoice = unified.useNativeVoice;
        claraCheckEnabled = unified.claraSafetyEnabled;
        Ui.setComfortMotionReduced(unified.reduceMotion);
        executor.execute(() -> {
            MediaChatHelper.warmUp();
            File localModel = OnDeviceLlmEngine.findInstalledModelFile(this, OnDeviceLlmEngine.selectedModel(this));
            if (localModel != null) localLlm.warmUp(localModel);
        });

        threads.addAll(ChatHistoryStore.load(this));
        if (threads.isEmpty() || !threads.get(0).messages.isEmpty()) {
            // Fresh serene chat on cold launch (ChatGPT / Gemini ergonomics); previous threads live in Drawer!
            currentThread = ChatHistoryStore.newThread();
            threads.add(0, currentThread);
        } else {
            currentThread = threads.get(0);
        }

        ui = new ConversationHeaderView(this, this);
        setContentView(ui);
        Ui.configureEdgeToEdge(this, ui);
        ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
        applyActiveSisterUi(false);
        renderChatFeed();
        probeWorkstationBridgeAsync();

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (ui != null && ui.drawer.isOpen()) {
                    ui.drawer.close();
                } else {
                    setEnabled(false);
                    getOnBackPressedDispatcher().onBackPressed();
                }
            }
        });

        String initialPrompt = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_INITIAL_PROMPT);
        if (initialPrompt != null && !initialPrompt.trim().isEmpty()) {
            String clean = initialPrompt.trim();
            ui.chatScroll.post(() -> { if (!isFinishing() && !isDestroyed()) processUserPrompt(clean, false); });
        }

        mainHandler.post(() -> {
            if (!isFinishing() && !isDestroyed()) {
                initTextToSpeech();
            }
        });
    }

    private void initTextToSpeech() {
        if (textToSpeech != null) {
            return;
        }
        textToSpeech = new TextToSpeech(this, res -> runOnUiThread(() -> {
            if (isFinishing() || isDestroyed()) return;
            ttsReady = res == TextToSpeech.SUCCESS;
            if (ttsReady && textToSpeech != null) {
                textToSpeech.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) {}
                    @Override public void onDone(String id) { onNativeSpeechFinished(id); }
                    @Override public void onError(String id) { onNativeSpeechFinished(id); }
                });
                voices.clear();
                voices.addAll(ConversationHeaderView.loadEnglishOfflineVoices(textToSpeech));
            } else {
                useNativeVoice = true;
            }
            if (startWhenReady) { startWhenReady = false; speakThenListen(lastResponse, activeSisterKey); }
        }));
    }

    @Override
    protected void onResume() {
        super.onResume();
        ZoeUnifiedSettings.Config unified = ZoeUnifiedSettings.load(this);
        webSearchEnabled = unified.webGroundingEnabled;
        useNativeVoice = unified.useNativeVoice;
        claraCheckEnabled = unified.claraSafetyEnabled;
        Ui.setComfortMotionReduced(unified.reduceMotion);
        String savedSister = brain.getSelectedSisterKey();
        if (!savedSister.equalsIgnoreCase(activeSisterKey)) {
            activeSisterKey = savedSister;
            applyActiveSisterUi(false);
        }
        if (ui != null) {
            ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
        }
        // Refresh saved threads in case a Live Voice/Vision call appended turns
        List<ChatHistoryStore.ChatThread> disk = ChatHistoryStore.load(this);
        if (!disk.isEmpty() && currentThread != null) {
            for (ChatHistoryStore.ChatThread t : disk) {
                if (t.id.equals(currentThread.id) && t.messages.size() != currentThread.messages.size()) {
                    threads.clear();
                    threads.addAll(disk);
                    currentThread = t;
                    renderChatFeed();
                    break;
                }
            }
        }
    }

    @Override public void onBack() { finish(); }
    @Override public void onNewThread() { startNewThread(); }
    @Override public void onClearChats() { clearCurrentOrAllChats(); }
    @Override public void onShowThreads() { ui.drawer.open(threads, currentThread); }
    @Override public void onShowSettings() { openSettingsSheet(); }
    @Override public void onSelectSister(String key) { selectSister(key, true); }
    @Override public void onOpenBrainObservatory() { startActivity(new Intent(this, BrainObservatoryActivity.class)); }
    @Override public void onOpenBodyPresence() { startActivity(new Intent(this, ZoeBodyPresenceActivity.class)); }
    @Override public void onOpenAblation() { startActivity(new Intent(this, AblationActivity.class)); }
    @Override public void onOpenFieldglass() { startActivity(new Intent(this, FieldglassActivity.class)); }
    @Override public void onRecordVideo() { launchSystemChatCapture(true); }
    @Override public void onOpenHomeShell() { startActivity(new Intent(this, ZoeHomeShellActivity.class)); }
    @Override public void onAttachCamera() { launchSystemChatCapture(false); }
    @Override public void onAttachGallery() { pickPhotoLauncher.launch(new String[]{"image/*"}); }
    @Override public void onTeachAttachment() { promptTeachAttachment(); }
    @Override public void onClearAttachment() { pendingAttachment = null; ui.setAttachmentVisible(false); }
    @Override public void onSendTyped() { sendTypedMessage(); }
    @Override public void onStartVoice() { startConversation(); }
    @Override public void onStopVoice() { stopConversation(); }
    @Override public void onDismissPlan() { clearPendingPlan(); }
    @Override public void onStarterSelected(String s) { ui.typedInput.setText(s); sendTypedMessage(); }
    @Override public void onSpeakReply(String t, String k) { speakReply(t, "zoe-repeat", k); }
    @Override public void onOpenBrainFocus(String q) { startActivity(new Intent(this, BrainObservatoryActivity.class).putExtra(BrainObservatoryActivity.EXTRA_FOCUS_QUERY, q)); }
    @Override public void onRunKlosterLab() { processUserPrompt("Explain Kloster operational metacognition A_tau(p) with default tau=0.08 and show how it prevents guessing under ambiguity.", false); }
    @Override public void onToggleClara() {
        claraCheckEnabled = !claraCheckEnabled;
        ZoeUnifiedSettings.save(this, ZoeUnifiedSettings.load(this).withClaraSafetyEnabled(claraCheckEnabled));
        ui.setStatusBanner(claraCheckEnabled ? "Clara epistemic check ON (synced everywhere)" : "Clara epistemic check OFF");
    }
    @Override public void onOpenLiveVision() { startActivity(new Intent(this, ZoeLiveActivity.class).putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true).putExtra(ZoeLiveActivity.EXTRA_GUIDED_VISION_MODE, true)); }
    @Override public void onOpenLiveVoice() { startActivity(new Intent(this, ZoeLiveActivity.class).putExtra(ZoeLiveActivity.EXTRA_AUTO_START_LIVE, true)); }

    @Override
    public void onOpenSisterPicker() {
        String conn = workstationFrontierReady ? "Workstation Pro Vision linked (" + workstationModelLabel + ")"
                : (workstationReachable ? "Workstation linked (" + workstationModelLabel + ")" : "On-device Qwen 2.5 1.5B · Offline");
        ZoeSisterPickerSheet.show(this, activeSisterKey, claraCheckEnabled, conn, new ZoeSisterPickerSheet.Callbacks() {
            @Override public void onSelectSister(String key) { selectSister(key, true); }
            @Override public void onToggleClaraCheck() { onToggleClara(); }
        });
    }

    @Override
    public void onSelectThread(ChatHistoryStore.ChatThread thread) {
        if (thread == null) return;
        currentThread = thread; renderChatFeed(); ui.setStatusBanner("");
    }

    @Override
    public void onDeleteThread(ChatHistoryStore.ChatThread thread) {
        if (thread == null) return;
        threads.remove(thread);
        if (threads.isEmpty()) { currentThread = ChatHistoryStore.newThread(); threads.add(currentThread); }
        else if (thread == currentThread) currentThread = threads.get(0);
        ChatHistoryStore.save(this, threads); ui.drawer.updateThreads(threads, currentThread); renderChatFeed();
    }

    @Override
    public void onShowAttachMenu() {
        ui.showAttachSheet(() -> launchSystemChatCapture(false), () -> pickPhotoLauncher.launch(new String[]{"image/*"}),
                () -> pickVideoLauncher.launch(new String[]{"video/*"}), this::onOpenLiveVision,
                this::promptTeachAttachment, this::onOpenBrainObservatory, this::onOpenSisterPicker, this::openSettingsSheet);
    }

    @Override
    public void onExecutePlanStep(OsToolsBridge.ActionSuggestion step) {
        ConversationHeaderView.executeOsAction(this, step, () -> talkTorchOn = ConversationHeaderView.toggleFlashlight(this, talkTorchOn, ui.status), ui.status);
    }

    @Override
    public void onCopyReply(String t) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) { cm.setPrimaryClip(ClipData.newPlainText("Zoe reply", t)); ui.setStatusBanner("Copied to clipboard"); }
    }

    @Override
    public void onOpenBrowserUrl(String url) {
        AblationDefensiveShield.UrlVerdict verdict = AblationDefensiveShield.inspectUrl(url);
        if (!verdict.allowed) {
            ui.setStatusBanner("Blocked unsafe link (" + verdict.reason + ")");
            return;
        }
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(verdict.normalizedUrl))); }
        catch (ActivityNotFoundException ignored) { ui.setStatusBanner("No browser available"); }
    }

    private void selectSister(String sisterQuery, boolean announce) {
        SisterRegistry.SisterSpec spec = brain.setSelectedSisterKey(sisterQuery);
        activeSisterKey = spec.key;
        applyActiveSisterUi(announce);
        if (currentThread.messages.isEmpty()) renderChatFeed();
    }

    private void applyActiveSisterUi(boolean announce) {
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(activeSisterKey);
        ui.chatTitle.setText(spec.name);
        ui.typedInput.setHint("Message " + spec.name + "...");
        lastResponse = "zoe".equals(spec.key)
                ? "Hi, I'm Zoe. Ready at your side, completely offline. What shall we explore or build together today?"
                : spec.greeting;
        if (announce) {
            ui.setStatusBanner(spec.name + " (" + spec.coord + ") active");
        }
    }

    private void probeWorkstationBridgeAsync() {
        String endpoint = ElizaGemClient.savedEndpoint(this);
        executor.execute(() -> {
            kokoroReachable = studioClient.isLoopbackReachable(ElizaGemClient.DEFAULT_KOKORO_ENDPOINT, "/api/status");
            romeReachable = studioClient.isLoopbackReachable(ElizaGemClient.DEFAULT_ROME_ENDPOINT, "/api/rome/zoeverse");
            try {
                ElizaGemClient.Status st = studioClient.fetchStatusQuick(endpoint);
                workstationReachable = true;
                workstationFrontierReady = st.frontierReady;
                workstationModelLabel = st.frontierReady && !st.frontierModel.isEmpty()
                        ? st.frontierModel : (st.localLlmReady ? st.localLlmLabel : st.defaultGear);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
                });
            } catch (Exception ignored) {
                workstationReachable = false; workstationFrontierReady = false; workstationModelLabel = "";
            }
        });
    }

    private void renderChatFeed() {
        ui.hideThinkingIndicator();
        ui.chatFeed.removeAllViews();
        if (currentThread.messages.isEmpty()) {
            ui.chatFeed.addView(ui.buildWelcomeCanvas(activeSisterKey));
            return;
        }
        for (ChatHistoryStore.ChatMessage m : currentThread.messages) {
            ui.chatFeed.addView(ui.buildMessageView(m));
        }
        scrollChatToBottom();
    }

    private void scrollChatToBottom() {
        ui.chatScroll.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            if (Ui.isComfortMotionReduced()) ui.chatScroll.fullScroll(View.FOCUS_DOWN);
            else {
                View last = ui.chatScroll.getChildAt(0);
                ui.chatScroll.smoothScrollTo(0, last == null ? 0 : Math.max(0, last.getBottom() - ui.chatScroll.getHeight()));
            }
        });
    }

    private void appendMessage(ChatHistoryStore.ChatMessage msg) {
        if ("user".equals(msg.role) && currentThread.messages.isEmpty()) {
            currentThread.title = ChatHistoryStore.titleFromPrompt(msg.text);
        }
        currentThread.messages.add(msg);
        currentThread.updatedIso = ChatHistoryStore.nowIso();
        threads.remove(currentThread);
        threads.add(0, currentThread);
        while (threads.size() > ChatHistoryStore.MAX_THREADS) threads.remove(threads.size() - 1);
        ChatHistoryStore.save(this, threads);
        renderChatFeed();
    }

    private void startNewThread() {
        clearPendingPlan();
        if (!currentThread.messages.isEmpty()) {
            currentThread = ChatHistoryStore.newThread();
            threads.add(0, currentThread);
            ChatHistoryStore.save(this, threads);
        }
        renderChatFeed();
        ui.setStatusBanner("");
    }

    private void clearCurrentOrAllChats() {
        clearPendingPlan();
        if (!currentThread.messages.isEmpty()) {
            currentThread.messages.clear();
            currentThread.title = "New conversation";
            ChatHistoryStore.save(this, threads);
            renderChatFeed();
            ui.setStatusBanner("Chat cleared");
            return;
        }
        if (threads.size() > 1) {
            ui.confirmClearAllChats(threads.size(), () -> {
                threads.clear();
                currentThread = ChatHistoryStore.newThread();
                threads.add(currentThread);
                ChatHistoryStore.save(this, threads);
                renderChatFeed();
                ui.setStatusBanner("All chats cleared");
            });
        } else {
            ui.setStatusBanner("Chat is already empty");
        }
    }

    private void launchSystemChatCapture(boolean isVideo) {
        try {
            pendingChatCaptureUri = ZoeLearnQueue.createTempCaptureUri(this, isVideo ? "chat_vid" : "chat_cam", isVideo ? "mp4" : "jpg");
            if (isVideo) takeChatVideoLauncher.launch(pendingChatCaptureUri);
            else takeChatPhotoLauncher.launch(pendingChatCaptureUri);
        } catch (Exception err) {
            ui.setStatusBanner("Camera unavailable: " + err.getMessage());
        }
    }

    private void attachMediaUri(Uri uri, boolean isVideo) {
        ui.setStatusBanner(isVideo ? "Inspecting video..." : "Inspecting photo...");
        executor.execute(() -> {
            try {
                MediaChatHelper.MediaAttachment att = isVideo
                        ? MediaChatHelper.analyzeVideoUri(this, uri)
                        : MediaChatHelper.analyzePhotoUri(this, uri);
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) {
                        pendingAttachment = att;
                        ui.attachmentThumb.setImageBitmap(att.thumbnail);
                        ui.attachmentLabel.setText(att.label + " attached");
                        ui.setAttachmentVisible(true);
                        ui.setStatusBanner("");
                    }
                });
            } catch (Exception err) {
                runOnUiThread(() -> {
                    if (!isFinishing() && !isDestroyed()) ui.setStatusBanner("Could not load media");
                });
            }
        });
    }

    private void promptTeachAttachment() {
        if (pendingAttachment == null || pendingAttachment.jpegBytes == null || pendingAttachment.jpegBytes.length == 0) {
            ui.setStatusBanner("Attach a photo first (+ -> Take Photo or Gallery), then tap Teach.");
            return;
        }
        final MediaChatHelper.MediaAttachment att = pendingAttachment;
        ui.showTeachAttachmentDialog(ArExploreBrain.extractPrimaryLabel(att.offlineReport),
                raw -> ConversationHeaderView.teachPhotoAsync(this, executor, att, raw, ui::setStatusBanner));
    }

    private void sendTypedMessage() {
        String text = ui.typedInput.getText() == null ? "" : ui.typedInput.getText().toString().trim();
        if (text.isEmpty() && pendingAttachment == null) return;
        if (text.isEmpty()) {
            text = "video".equals(pendingAttachment.kind) ? "What is happening in this video?" : "What do you see in this photo?";
        }
        ui.typedInput.setText("");
        processUserPrompt(text, false);
    }

    private void processUserPrompt(String text, boolean voiceTurn) {
        MediaChatHelper.MediaAttachment attached = pendingAttachment;
        onClearAttachment();
        appendMessage(new ChatHistoryStore.ChatMessage("user", attached == null ? text : ("[" + attached.label + "] " + text), "YOU", "", 0));
        if (attached != null) {
            handleAttachedMediaPrompt(attached, text, voiceTurn);
            return;
        }

        SisterRegistry.SisterSpec switchTarget = SisterRegistry.parseSpokenSwitchRequest(text);
        if (switchTarget != null) {
            selectSister(switchTarget.key, true);
            String clara = (claraCheckEnabled || switchTarget.isPeer)
                    ? ZoeBrainEngine.buildClaraEpistemicNote(switchTarget, text, null) : "";
            deliverAssistantReply(switchTarget.greeting, switchTarget.name + " · " + switchTarget.signet,
                    "Sister Switch · " + switchTarget.displayLabel(), 1L, "", voiceTurn, null, switchTarget.key, clara);
            return;
        }

        ui.updatePlanView(OsToolsBridge.parseActionPlan(text), pendingPlan,
                s -> ConversationHeaderView.executeOsAction(this, s,
                        () -> talkTorchOn = ConversationHeaderView.toggleFlashlight(this, talkTorchOn, ui.status), ui.status),
                this::scrollChatToBottom);

        String lower = text.toLowerCase(Locale.US);
        boolean isFastLocal = lower.startsWith("remember ") || lower.startsWith("relay ") || lower.equals("recall")
                || lower.contains("my notes") || lower.contains("who are you") || lower.contains("who built you")
                || lower.contains("are you zoe") || lower.contains("alibaba") || !pendingPlan.isEmpty()
                || (NeuroscienceKnowledge.lookup(text) != null && !lower.contains("what if ")
                && (brainMode == BrainMode.STEM || (brainMode == BrainMode.AUTO
                && MultiAiClient.savedKey(this, MultiAiClient.activeProvider(this)).isEmpty())));

        if (ConversationResponse.isStop(text)) {
            deliverLocalStem(text, "Conversation stopped · Microphone is off", false);
            active = false;
            ui.setVoiceRecording(false);
            return;
        }
        if (isFastLocal) {
            deliverLocalStem(text, "", voiceTurn);
            return;
        }

        BrainMode eff = brainMode;
        boolean autoRouted = false;
        if (brainMode == BrainMode.AUTO) {
            autoRouted = true;
            boolean hasCloud = !MultiAiClient.savedKey(this, MultiAiClient.activeProvider(this)).isEmpty();
            File localModel = OnDeviceLlmEngine.findInstalledModelFile(this, OnDeviceLlmEngine.selectedModel(this));
            eff = hasCloud ? BrainMode.CLOUD_AI
                    : (workstationReachable ? BrainMode.LAB_QWEN
                    : (localModel != null ? BrainMode.LOCAL_LLM : BrainMode.STEM));
        }

        if (eff == BrainMode.STEM) {
            if (webSearchEnabled) runWebOnlyStem(text, autoRouted, voiceTurn);
            else deliverLocalStem(text, "", voiceTurn);
        } else if (eff == BrainMode.LOCAL_LLM) {
            File modelFile = OnDeviceLlmEngine.findInstalledModelFile(this, OnDeviceLlmEngine.selectedModel(this));
            if (modelFile == null) deliverLocalStem(text, "", voiceTurn);
            else runOnDeviceLlm(modelFile, text, autoRouted, webSearchEnabled, voiceTurn);
        } else if (eff == BrainMode.LAB_QWEN) {
            runWorkstationTextTurn(text, autoRouted, voiceTurn);
        } else {
            MultiAiClient.Provider p = MultiAiClient.activeProvider(this);
            if (p != MultiAiClient.Provider.LOCAL_OPENAI && MultiAiClient.savedKey(this, p).isEmpty()) {
                deliverLocalStem(text, "No cloud key saved; replied offline", voiceTurn);
            } else {
                runCloudStreaming(p, text, autoRouted, webSearchEnabled, voiceTurn);
            }
        }
    }

    private void runWorkstationTextTurn(String text, boolean wasAutoRouted, boolean voiceTurn) {
        final String k = activeSisterKey;
        final boolean clara = claraCheckEnabled;
        String endpoint = ElizaGemClient.savedEndpoint(this);
        String gear = ElizaGemClient.normalizeChatGear(workstationReachable ? "gear2" : "gear1");
        ui.showThinkingIndicator(k);
        scrollChatToBottom();
        long t0 = System.currentTimeMillis();
        executor.execute(() -> {
            ConversationTurnRouter.RouteInput rIn = new ConversationTurnRouter.RouteInput.Builder()
                    .setHasVisualInput(false)
                    .setRomeReachable(romeReachable)
                    .setWorkstationReachable(workstationReachable)
                    .setPreferRomeForText(false)
                    .setPreferredMode(ConversationTurnRouter.PreferredMode.WORKSTATION_STUDIO)
                    .build();
            ConversationTurnRouter.TurnResult res = turnRouter.executeWorkstationTextTurn(
                    new ConversationTurnRouter.TurnRequest.Builder()
                            .setPrompt(text).setSisterKey(k).setIncludeClaraCheck(clara)
                            .setRequestedGear(gear).setStudioEndpoint(endpoint).setRouteInput(rIn).build());
            long dt = System.currentTimeMillis() - t0;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (res.offlineFallback && wasAutoRouted) {
                    File f = OnDeviceLlmEngine.findInstalledModelFile(this, OnDeviceLlmEngine.selectedModel(this));
                    if (f != null) { runOnDeviceLlm(f, text, true, webSearchEnabled, voiceTurn); return; }
                }
                deliverAssistantReply(res.reply, res.providerBadge, res.glassBoxSummary, dt, "", voiceTurn, null, res.sisterKey, res.claraNote);
            });
        });
    }

    private final ConversationHeaderView.ReplySink replySink = new ConversationHeaderView.ReplySink() {
        @Override
        public void deliver(String r, String b, String g, long dt, String st, boolean v, List<String> s, String k, String c) {
            deliverAssistantReply(r, b, g, dt, st, v, s, k, c);
        }
        @Override
        public void fallbackStem(String p, String note, boolean v) { deliverLocalStem(p, note, v); }
    };

    private void handleAttachedMediaPrompt(MediaChatHelper.MediaAttachment att, String prompt, boolean voiceTurn) {
        final String k = activeSisterKey;
        final boolean clara = claraCheckEnabled;
        ui.showThinkingIndicator(k);
        scrollChatToBottom();
        List<ChatHistoryStore.ChatMessage> hist = new ArrayList<>(currentThread.messages);
        String mem = buildMemorySummary();
        executor.execute(() -> ConversationHeaderView.runMediaVisionTurn(
                this, turnRouter, localLlm, att, prompt, k, clara, workstationReachable, romeReachable, hist, mem, voiceTurn, replySink));
    }

    private void runWebOnlyStem(String prompt, boolean autoRouted, boolean voiceTurn) {
        ui.showThinkingIndicator(activeSisterKey);
        scrollChatToBottom();
        long t0 = System.currentTimeMillis();
        executor.execute(() -> {
            WebSearchClient.SearchResult sr = WebSearchClient.search(prompt);
            long dt = System.currentTimeMillis() - t0;
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                if (sr.hasSources()) deliverAssistantReply(sr.formatFallbackAnswer(), "Zoe · Live Web",
                        sr.sources.size() + " public sources", dt, "", voiceTurn, sr.toSourceBadges(), activeSisterKey, "");
                else deliverLocalStem(prompt, "", voiceTurn);
            });
        });
    }

    private void runCloudStreaming(MultiAiClient.Provider provider, String prompt, boolean autoRouted, boolean useWeb, boolean voiceTurn) {
        ui.showThinkingIndicator(activeSisterKey);
        scrollChatToBottom();
        List<ChatHistoryStore.ChatMessage> hist = new ArrayList<>(currentThread.messages);
        String mem = buildMemorySummary();
        executor.execute(() -> ConversationHeaderView.runCloudOrLocalTurn(
                this, localLlm, provider, null, prompt, activeSisterKey, claraCheckEnabled, autoRouted, useWeb, hist, mem, voiceTurn, replySink));
    }

    private void runOnDeviceLlm(File modelFile, String prompt, boolean autoRouted, boolean useWeb, boolean voiceTurn) {
        ui.showThinkingIndicator(activeSisterKey);
        scrollChatToBottom();
        List<ChatHistoryStore.ChatMessage> hist = new ArrayList<>(currentThread.messages);
        String mem = buildMemorySummary();
        executor.execute(() -> ConversationHeaderView.runCloudOrLocalTurn(
                this, localLlm, null, modelFile, prompt, activeSisterKey, claraCheckEnabled, autoRouted, useWeb, hist, mem, voiceTurn, replySink));
    }

    private void deliverLocalStem(String input, String statusNote, boolean voiceTurn) {
        long t0 = System.currentTimeMillis();
        ZoeBrainEngine.BrainReply res = brain.respondAsSister(activeSisterKey, input, claraCheckEnabled);
        long dt = Math.max(1L, System.currentTimeMillis() - t0);
        String badge = (res.brainFocusQuery != null && !res.brainFocusQuery.isEmpty()) ? "Dorothy Neuro-Atlas" : res.sisterName;
        deliverAssistantReply(res.reply, badge, res.telemetryBadge() + " · " + res.citation, dt,
                statusNote == null ? "" : statusNote, voiceTurn, null, res.sisterKey, res.claraNote);
    }

    private void deliverAssistantReply(String reply, String badge, String glassBox, long latencyMs,
            String statusNote, boolean voiceTurn, List<String> sources, String sisterKey, String claraNote) {
        String resolvedKey = SisterRegistry.resolveOrDefault(sisterKey).key;
        String finalClara = claraNote;
        if ((finalClara == null || finalClara.isEmpty()) && (claraCheckEnabled || "clara".equals(resolvedKey))) {
            finalClara = ZoeBrainEngine.buildClaraEpistemicNote(SisterRegistry.resolveOrDefault(resolvedKey), reply, null);
        }
        lastResponse = reply;
        appendMessage(new ChatHistoryStore.ChatMessage("zoe", reply, badge, glassBox, latencyMs, sources, resolvedKey, finalClara));
        ui.setStatusBanner(statusNote == null ? "" : statusNote);
        if (!captionMode) {
            if (voiceTurn && active) speakThenListen(reply, resolvedKey);
            else if (autoSpeakTyped) speakReply(reply, "zoe-typed", resolvedKey);
        }
    }

    private String buildMemorySummary() {
        List<ZoeBrainEngine.MemoryNote> notes = brain.notesSnapshot();
        if (notes.isEmpty()) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = Math.max(0, notes.size() - 4); i < notes.size(); i++) sb.append("- ").append(notes.get(i).text).append('\n');
        return sb.toString().trim();
    }

    private void clearPendingPlan() { pendingPlan.clear(); ui.extraPlanSteps.removeAllViews(); ui.osActionBar.setVisibility(View.GONE); }

    private void openSettingsSheet() {
        List<String> labels = new ArrayList<>();
        if (voices.isEmpty()) labels.add("Default voice");
        else for (int i = 0; i < voices.size(); i++) labels.add("Voice #" + (i + 1));
        ui.showSettingsSheet(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady,
                captionMode, autoSpeakTyped, useNativeVoice, labels, selectedVoiceIndex, new ConversationHeaderView.SettingsCallbacks() {
                    @Override public void onSelectMode(int idx) {
                        brainMode = BrainMode.values()[Math.max(0, Math.min(BrainMode.values().length - 1, idx))];
                        ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
                        ui.setStatusBanner("Mode: " + brainMode.name());
                    }
                    @Override public void onToggleWeb() {
                        webSearchEnabled = !webSearchEnabled;
                        ZoeUnifiedSettings.save(ConversationActivity.this,
                                ZoeUnifiedSettings.load(ConversationActivity.this).withWebGroundingEnabled(webSearchEnabled));
                        ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
                        ui.setStatusBanner(webSearchEnabled ? "Live web ON (synced everywhere)" : "Offline Atelier mode");
                    }
                    @Override public void onToggleCaptions() {
                        captionMode = !captionMode;
                        ui.captionToggle.setText(captionMode ? "Caption Mode: On" : "Caption Mode: Off");
                        ui.setStatusBanner(captionMode ? "Caption mode ON" : "Caption mode OFF");
                    }
                    @Override public void onToggleAutoSpeak() { autoSpeakTyped = !autoSpeakTyped; ui.setStatusBanner(autoSpeakTyped ? "Auto-speak ON" : "Auto-speak OFF"); }
                    @Override public void onToggleTheme() { Ui.toggleDark(ConversationActivity.this); recreate(); }
                    @Override public void onSelectVoiceIndex(int idx) { selectedVoiceIndex = idx; if (textToSpeech != null && idx >= 0 && idx < voices.size()) textToSpeech.setVoice(voices.get(idx)); }
                    @Override public void onSaveCloud(MultiAiClient.Provider p, String key, String model) {
                        MultiAiClient.saveActiveProvider(ConversationActivity.this, p);
                        MultiAiClient.saveKey(ConversationActivity.this, p, key);
                        MultiAiClient.saveModel(ConversationActivity.this, p, model);
                        brainMode = BrainMode.CLOUD_AI;
                        ui.styleBrainModeStrip(brainMode.ordinal(), webSearchEnabled, workstationReachable, workstationFrontierReady);
                        ui.setStatusBanner("Saved " + p.displayName);
                    }
                    @Override public boolean onToggleNativeVoice() {
                        useNativeVoice = !useNativeVoice;
                        ZoeUnifiedSettings.save(ConversationActivity.this,
                                ZoeUnifiedSettings.load(ConversationActivity.this).withUseNativeVoice(useNativeVoice));
                        ui.setStatusBanner(useNativeVoice ? "Zoe Synth voice active (synced)" : "OS voice active");
                        return useNativeVoice;
                    }
                    @Override public void onSingZoe() { ui.setStatusBanner("Singing Zoe's native soprano theme..."); nativeVoice.singZoe(null); }
                });
    }

    private void speakReply(String text, String utteranceId, String sisterKey) {
        if (text == null || text.isBlank()) return;
        String speakable = LiveSessionLogic.sanitizeForSpeech(text);
        if (speakable.isEmpty()) { onNativeSpeechFinished(utteranceId); return; }
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(sisterKey);
        final long epoch = speechTurnEpoch.incrementAndGet();
        if (kokoroReachable) {
            executor.execute(() -> {
                try {
                    String clipped = speakable.length() > 360 ? speakable.substring(0, 360) : speakable;
                    byte[] wav = studioClient.fetchKokoroPerformWav(ElizaGemClient.DEFAULT_KOKORO_ENDPOINT, clipped, spec.voice.kokoroVoice);
                    if (epoch != speechTurnEpoch.get() || isFinishing() || isDestroyed()) return;
                    if (wav != null && wav.length >= 44) { nativeVoice.playWavBytes(wav, () -> onNativeSpeechFinished(utteranceId)); return; }
                } catch (Exception ignored) { kokoroReachable = false; }
                runOnUiThread(() -> { if (epoch == speechTurnEpoch.get() && !isFinishing() && !isDestroyed()) speakOfflineTier(speakable, utteranceId, spec); });
            });
            return;
        }
        speakOfflineTier(speakable, utteranceId, spec);
    }

    private void speakOfflineTier(String speakable, String utteranceId, SisterRegistry.SisterSpec spec) {
        if (useNativeVoice || !ttsReady || textToSpeech == null) { nativeVoice.speak(speakable, spec.key, () -> onNativeSpeechFinished(utteranceId)); return; }
        textToSpeech.setPitch(ZoeNativeVoice.androidTtsPitch(spec));
        textToSpeech.setSpeechRate(ZoeNativeVoice.androidTtsRate(spec));
        if (textToSpeech.speak(speakable, TextToSpeech.QUEUE_FLUSH, null, utteranceId) != TextToSpeech.SUCCESS) {
            nativeVoice.speak(speakable, spec.key, () -> onNativeSpeechFinished(utteranceId));
        }
    }

    private void onNativeSpeechFinished(String utteranceId) {
        runOnUiThread(() -> { if (!isFinishing() && !isDestroyed() && active && "zoe-turn".equals(utteranceId)) startListening(); });
    }

    private boolean isSpeechRecognitionSupported() {
        if (SpeechRecognizer.isRecognitionAvailable(this)) {
            return true;
        }
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
                && SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
    }

    private void startConversation() {
        if (active) return;
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.RECORD_AUDIO}, MICROPHONE_PERMISSION); return;
        }
        if (!isSpeechRecognitionSupported()) { ui.setStatusBanner("Speech recognition unavailable"); return; }
        speechRetryCount = 0;
        active = true; ui.setVoiceRecording(true); startListening();
    }

    private void speakThenListen(String response, String sisterKey) {
        if (!active) return;
        lastResponse = response;
        ui.setStatusBanner(SisterRegistry.resolveOrDefault(sisterKey).name + " is speaking...");
        speakReply(response, "zoe-turn", sisterKey);
    }

    private void scheduleListeningRestart(long delayMs) {
        final long myEpoch = listenEpoch.incrementAndGet();
        mainHandler.postDelayed(() -> {
            if (myEpoch == listenEpoch.get() && active && !isFinishing() && !isDestroyed()) {
                startListening();
            }
        }, Math.max(80L, delayMs));
    }

    private void startListening() {
        if (!active) return;
        if (!isSpeechRecognitionSupported()) {
            active = false;
            ui.setVoiceRecording(false);
            ui.setStatusBanner("Speech recognition unavailable");
            return;
        }
        final long myEpoch = listenEpoch.incrementAndGet();
        destroyRecognizer();
        try {
            if (preferOnDeviceSpeech && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
                    && SpeechRecognizer.isOnDeviceRecognitionAvailable(this)) {
                recognizer = SpeechRecognizer.createOnDeviceSpeechRecognizer(this);
                ui.setStatusBanner("Listening (on-device)...");
            } else {
                recognizer = SpeechRecognizer.createSpeechRecognizer(this);
                ui.setStatusBanner("Listening...");
            }
        } catch (RuntimeException err) {
            preferOnDeviceSpeech = false;
            recognizer = SpeechRecognizer.createSpeechRecognizer(this);
            ui.setStatusBanner("Listening...");
        }
        recognizer.setRecognitionListener(new RecognitionListener() {
            @Override public void onReadyForSpeech(Bundle params) { speechRetryCount = 0; }
            @Override public void onBeginningOfSpeech() {}
            @Override public void onRmsChanged(float rmsdB) {}
            @Override public void onBufferReceived(byte[] buffer) {}
            @Override public void onEndOfSpeech() {}
            @Override public void onPartialResults(Bundle partialResults) {}
            @Override public void onEvent(int eventType, Bundle params) {}
            @Override public void onError(int error) {
                if (!active || myEpoch != listenEpoch.get()) return;
                LiveSessionLogic.ErrorPolicy policy = LiveSessionLogic.classifySpeechError(error);
                if (policy.action == LiveSessionLogic.RecoveryAction.SILENT_REARM) {
                    speechRetryCount = 0;
                    scheduleListeningRestart(policy.delayMs);
                    return;
                }
                if (policy.action == LiveSessionLogic.RecoveryAction.FATAL_PERMISSION) {
                    active = false;
                    ui.setVoiceRecording(false);
                    ui.setStatusBanner(policy.userMessage.isEmpty() ? speechErrorLabel(error) : policy.userMessage);
                    return;
                }
                if (++speechRetryCount <= 4) {
                    if (policy.action == LiveSessionLogic.RecoveryAction.FALLBACK_RECOGNIZER) {
                        preferOnDeviceSpeech = !preferOnDeviceSpeech;
                    }
                    scheduleListeningRestart(policy.delayMs);
                    return;
                }
                active = false;
                ui.setVoiceRecording(false);
                ui.setStatusBanner(speechErrorLabel(error));
            }
            @Override public void onResults(Bundle results) {
                if (!active || myEpoch != listenEpoch.get()) return;
                speechRetryCount = 0;
                ArrayList<String> alts = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                if (alts == null || alts.isEmpty()) { scheduleListeningRestart(220L); return; }
                String heard = alts.get(0);
                if (captionMode) {
                    appendMessage(new ChatHistoryStore.ChatMessage("user", "[CAPTION] " + heard, "CAPTION", "", 0));
                    scheduleListeningRestart(160L);
                    return;
                }
                processUserPrompt(heard, true);
            }
        });
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault())
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3)
                .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
        try {
            recognizer.startListening(intent);
        } catch (RuntimeException error) {
            active = false;
            ui.setVoiceRecording(false);
            ui.setStatusBanner("Listening could not start: " + error.getMessage());
        }
    }

    static String speechErrorLabel(int error) {
        return ConversationHeaderView.speechErrorLabel(error);
    }

    private void stopConversation() {
        active = false;
        listenEpoch.incrementAndGet();
        mainHandler.removeCallbacksAndMessages(null);
        ui.setVoiceRecording(false);
        speechTurnEpoch.incrementAndGet();
        startWhenReady = false;
        destroyRecognizer();
        if (textToSpeech != null) textToSpeech.stop();
        if (nativeVoice != null) nativeVoice.stop();
        ui.setStatusBanner("Conversation stopped · Microphone is off");
    }

    private void destroyRecognizer() {
        if (recognizer != null) {
            try { recognizer.cancel(); recognizer.destroy(); } catch (RuntimeException ignored) {}
            recognizer = null;
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == MICROPHONE_PERMISSION && grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            startConversation();
        }
    }

    @Override protected void onPause() { if (active) stopConversation(); super.onPause(); }

    @Override
    protected void onDestroy() {
        stopConversation();
        if (textToSpeech != null) { textToSpeech.shutdown(); textToSpeech = null; }
        if (nativeVoice != null) nativeVoice.close();
        if (localLlm != null) { localLlm.cancelDownload(); localLlm.close(); }
        executor.shutdownNow();
        super.onDestroy();
    }
}
