package research.zoetic.zoe;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.media.AudioManager;
import android.media.audiofx.AcousticEchoCanceler;
import android.media.audiofx.NoiseSuppressor;
import android.media.projection.MediaProjectionManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.view.View;
import android.view.WindowManager;

import androidx.activity.ComponentActivity;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.annotation.NonNull;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Zoe Live Guided Vision & Spatial AR Coordinator (v1.0.0).
 *
 * Delegates HUD/CameraX/Speech/TTS/Curiosity mechanics to {@link LiveHudOverlayView} helpers
 * while coordinating {@link CameraFrameBufferPool}, {@link ConversationTurnRouter},
 * {@link VisionChatClient}, {@link LiveTtsPipeline} (Kokoro :8766 + ZoeNativeVoice + TextToSpeech),
 * and hardware AEC/NS full-duplex barge-in via {@link LiveBargeInMonitor}.
 */
public final class ZoeLiveActivity extends ComponentActivity
        implements LiveHudOverlayView.Actions, LiveHudOverlayView.TurnRouterHelper.TurnCallbacks {
    static final String EXTRA_AUTO_START_LIVE = "zoe_auto_start_live";
    static final String EXTRA_SISTER_ID = "zoe_sister_id";
    static final String EXTRA_GUIDED_VISION_MODE = "zoe_guided_vision_mode";
    static final String EXTRA_START_SCREENSHARE = "zoe_start_screenshare";

    private static final int PERM_REQ = 84;
    private static final long ECHO_GUARD_MS = 420L;
    private static final long CAPTION_IDLE_FADE_MS = 6_500L;

    private enum PendingAction {
        NONE, START_LIVE_CAMERA_AND_VOICE, START_VOICE_ONLY, START_AR_SPACE,
        START_HIZOE, START_CAMERA_ONLY, START_SPATIAL_FIELD,
        SCREENSHARE, TAKE_PHOTO, PICK_GALLERY, PERMISSION_PROMPT
    }

    private final ExecutorService executor = Executors.newCachedThreadPool();
    private final ExecutorService cameraAnalysisExecutor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicLong activeTurnId = new AtomicLong(0L);
    private final AtomicLong listenGen = new AtomicLong(0L);
    private final AtomicBoolean liveKeyframeBusy = new AtomicBoolean(false);

    private final CameraFrameBufferPool framePool = new CameraFrameBufferPool(512);
    private final LiveVisionStreamEngine visionStream = new LiveVisionStreamEngine();
    private final ArExploreBrain arBrain = new ArExploreBrain();
    private final ElizaGemClient studioClient = new ElizaGemClient();
    private final VisionChatClient visionChatClient = new VisionChatClient();
    private final GeminiLiveClient geminiLiveClient = new GeminiLiveClient();
    private final LiveTtsPipeline ttsPipeline = new LiveTtsPipeline();
    private final LiveHudOverlayView.CameraController cameraCtl = new LiveHudOverlayView.CameraController();
    private final LiveHudOverlayView.SpeechHelper speechHelper = new LiveHudOverlayView.SpeechHelper();
    private final LiveHudOverlayView.TtsBridge ttsBridge = new LiveHudOverlayView.TtsBridge();
    private final LiveHudOverlayView.CuriosityHelper curiosityHelper = new LiveHudOverlayView.CuriosityHelper();
    private final LiveHudOverlayView.BridgeState bridge = new LiveHudOverlayView.BridgeState();
    private final List<ChatHistoryStore.ChatMessage> sessionHistory = new ArrayList<>();

    private ZoeBrainEngine brain;
    private ZoeNativeVoice nativeVoice;
    private OnDeviceLlmEngine localLlm;
    private ConversationTurnRouter turnRouter;
    private LiveBargeInMonitor bargeInMonitor;
    private SpatialTelemetryCollector spatialTelemetry;
    private ZoeGyroscopeEngine gyroEngine;
    private HardwareCapabilityProfile hardwareProfile;
    private ZoeUnifiedSettings.Config unifiedSettings;
    private DeviceAiController deviceAi;
    private ExploreAccessibility.Settings a11y;
    private LiveHudOverlayView hud;
    private AudioManager audioManager;
    private ZoeArSurfaceView arSurfaceView;

    private PendingAction pendingAction = PendingAction.NONE;
    private LiveHudOverlayView.OrbState currentOrbState = LiveHudOverlayView.OrbState.IDLE;
    private String activeSisterKey = "zoe";
    private boolean claraCheckEnabled;
    private boolean cameraOn;
    private boolean screenShareOn;
    private boolean resumeCameraAfterScreenshare;
    private boolean arModeOn;
    private boolean useHeavyArCore6Dof;
    private boolean arRoamEnabled = true;
    private boolean useFrontCamera;
    private boolean spatialFieldOn;
    private boolean webOn;
    private boolean hiZoeWakeMode;
    private boolean useNativeVoice;
    private boolean callActive;
    private boolean micMuted;
    private boolean dualCamSweepPending;
    private boolean dualCamCaptureArmed;
    private boolean dualCamReturnToBack;
    private boolean lastGuideWasCentered;
    private int autoCuriosityStep;
    private int curiosityQuestIndex;
    private int consecutiveErrors;
    private long lastSoundAlertHapticMs;
    private long lastGyroLevelHapticMs;
    private long lastScreensharePreviewMs;
    private String activeGuideLabel = "";
    private String lastUserSpoken = "";
    private volatile String latestCameraReport = "";
    private volatile String latestSpatialContext = "";
    private volatile byte[] latestCameraJpeg;
    private volatile float latestArDistanceMeters = 1.2f;
    private Uri pendingPhotoUri;

    private final ActivityResultLauncher<Uri> takePhotoLauncher =
            registerForActivityResult(new ActivityResultContracts.TakePicture(), saved -> {
                pendingAction = PendingAction.NONE;
                Uri uri = pendingPhotoUri;
                pendingPhotoUri = null;
                if (Boolean.TRUE.equals(saved) && uri != null) inspectPickedImageUri(uri);
            });

    private final ActivityResultLauncher<String[]> pickGalleryLauncher =
            registerForActivityResult(new ActivityResultContracts.OpenDocument(), uri -> {
                pendingAction = PendingAction.NONE;
                if (uri != null) inspectPickedImageUri(uri);
            });

    private final ActivityResultLauncher<Intent> screenShareLauncher =
            registerForActivityResult(new ActivityResultContracts.StartActivityForResult(), res -> {
                pendingAction = PendingAction.NONE;
                Intent data = res == null ? null : res.getData();
                if (res != null && res.getResultCode() == Activity.RESULT_OK && data != null) {
                    activateScreenShare(res.getResultCode(), data);
                } else {
                    screenShareOn = false;
                    showCaption("Screen sharing canceled.", false);
                    if (resumeCameraAfterScreenshare && ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                        resumeCameraAfterScreenshare = false;
                        startCamera();
                    } else {
                        refreshVisualAndDrawerState();
                    }
                }
            });

    private final Runnable hideIdleCaptionTask = () -> {
        if (hud != null && isAlive()) hud.fadeOutIdleCaptionIfNeeded(cameraOn || arModeOn || screenShareOn, a11y.largeCaptions, currentOrbState);
    };
    private final Runnable thinkingWatchdog = () -> {
        if (currentOrbState == LiveHudOverlayView.OrbState.THINKING && isAlive())
            finishSimpleReply(activeTurnId.incrementAndGet(), arModeOn ? "Ooh, what's this right here?" : "I'm right here, tell me more.");
    };
    private final Runnable speakingWatchdog = () -> {
        if (currentOrbState == LiveHudOverlayView.OrbState.SPEAKING && isAlive()) {
            ttsPipeline.flushAndInterrupt(); hud.orbView.setSpeakingPulse(false);
            if (callActive && !micMuted) scheduleListeningRearm(ECHO_GUARD_MS);
            else setOrbState(LiveHudOverlayView.OrbState.IDLE, callActive && micMuted ? "Mic muted" : "READY");
        }
    };

    private final LiveHudOverlayView.CuriosityHelper.Host curiosityHost = new LiveHudOverlayView.CuriosityHelper.Host() {
        @Override public boolean isTurnActive(long turn) { return turn == activeTurnId.get(); }
        @Override public void onVisualData(String report, byte[] jpeg) { latestCameraReport = report; latestCameraJpeg = jpeg; }
        @Override public void onSimpleReply(long turn, String reply) { runOnUiThread(() -> finishSimpleReply(turn, reply)); }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        brain = new ZoeBrainEngine(this);
        nativeVoice = new ZoeNativeVoice();
        localLlm = new OnDeviceLlmEngine(this);
        turnRouter = new ConversationTurnRouter(visionChatClient, studioClient, brain);
        bargeInMonitor = new LiveBargeInMonitor(this);
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        String extraSister = getIntent() == null ? null : getIntent().getStringExtra(EXTRA_SISTER_ID);
        if (extraSister != null && !extraSister.trim().isEmpty()) {
            activeSisterKey = brain.setSelectedSisterKey(extraSister).key;
        } else {
            activeSisterKey = brain.getSelectedSisterKey();
        }
        hardwareProfile = HardwareCapabilityProfile.detect(this);
        unifiedSettings = ZoeUnifiedSettings.load(this);
        webOn = unifiedSettings.webGroundingEnabled;
        useNativeVoice = unifiedSettings.useNativeVoice;
        claraCheckEnabled = unifiedSettings.claraSafetyEnabled;
        ttsPipeline.setKokoroEnabled(!useNativeVoice);
        Ui.setComfortMotionReduced(unifiedSettings.reduceMotion || hardwareProfile.recommendReduceMotion);
        visionStream.configureAdaptiveInterval(
                unifiedSettings.resolveVisionIntervalMs(hardwareProfile.targetVisionFrameIntervalMs));
        a11y = ExploreAccessibility.loadWithOsDefaults(this, hardwareProfile);
        if (hardwareProfile.snapshot.aiCoreAvailable) {
            deviceAi = new DeviceAiController(this, status -> {});
            deviceAi.autoPrepareQuietly();
        }
        spatialTelemetry = new SpatialTelemetryCollector(this, this::onSpatialTelemetryUpdated);
        gyroEngine = new ZoeGyroscopeEngine(this, this::onGyroSnapshot);

        executor.execute(() -> {
            MediaChatHelper.warmUp();
            VisionPriorStore.loadAll(this);
            VisionPriorStore.loadBaselineAtlas(this);
            bridge.probe(this, studioClient);
        });

        hud = new LiveHudOverlayView(this, this);
        setContentView(hud);
        Ui.configureEdgeToEdge(this, hud.foregroundRoot);
        initTtsBridge();
        hud.applyResponsiveOrbSize(getResources().getConfiguration(), spatialTelemetry, useFrontCamera);
        applyAccessibilitySettings(false);
        selectLiveSister(activeSisterKey, false);
        registerScreenCaptureListener();
        refreshVisualAndDrawerState();

        if (getIntent() != null && getIntent().getBooleanExtra(EXTRA_START_SCREENSHARE, false)) {
            mainHandler.post(this::startScreenShareFlow);
        } else if (getIntent() != null && getIntent().getBooleanExtra(EXTRA_AUTO_START_LIVE, false)) {
            mainHandler.post(this::startLiveCameraAndVoiceOnEntry);
        }
    }

    private void initTtsBridge() {
        // Explicit TextToSpeech & Kokoro (:8766) integration (never routes visual turns to :8774)
        ttsBridge.init(this, ttsPipeline, activeSisterKey, new LiveHudOverlayView.TtsBridge.Host() {
            @Override public boolean isAlive() { return ZoeLiveActivity.this.isAlive(); }
            @Override public boolean useNativeVoice() { return useNativeVoice; }
            @Override public float kidRateScale() { return a11y != null && a11y.kidFriendly ? 0.94f : 1.0f; }
            @Override public void onSpeakingState(boolean speaking, String badge) {
                runOnUiThread(() -> {
                    if (!isAlive()) return;
                    mainHandler.removeCallbacks(speakingWatchdog); hud.orbView.setSpeakingPulse(speaking);
                    if (speaking) { setOrbState(LiveHudOverlayView.OrbState.SPEAKING, badge); mainHandler.postDelayed(speakingWatchdog, 14_000L); }
                    else if (currentOrbState == LiveHudOverlayView.OrbState.SPEAKING) {
                        if (callActive && !micMuted) scheduleListeningRearm(ECHO_GUARD_MS);
                        else setOrbState(LiveHudOverlayView.OrbState.IDLE, callActive && micMuted ? "Mic muted" : (cameraOn ? "Live Sight" : "READY"));
                    }
                });
            }
        });
    }

    @Override
    public void onHudAction(LiveHudOverlayView.HudAction action) {
        ExploreAccessibility.Settings toggled = LiveHudOverlayView.toggleA11yAction(this, a11y, action);
        if (toggled != null) { a11y = toggled; applyAccessibilitySettings(true); return; }
        switch (action) {
            case BACK -> finish();
            case RETAKE_OR_RECENTER -> {
                if (hud.observationBoxView.getVisibility() == View.VISIBLE) {
                    hud.clearFrozenFrame(); hud.cameraPreview.setVisibility(View.VISIBLE);
                    if (!cameraOn) { cameraOn = true; hud.cameraPreview.post(this::bindCameraPreview); }
                    hud.setPendingFreezeOnNextFrame(true); refreshVisualAndDrawerState();
                } else hud.spatialOverlayView.recenterInFrontOfUser();
                ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.DIRECTION_LOCK, a11y.hapticCues);
            }
            case HUD_PILL_TAP -> {
                if (arModeOn && !useHeavyArCore6Dof) {
                    onObservationBoxSettled(hud.observationBoxView.getBoxLeftNorm(), hud.observationBoxView.getBoxTopNorm(),
                            hud.observationBoxView.getBoxRightNorm(), hud.observationBoxView.getBoxBottomNorm(), true);
                } else if (cameraOn || arModeOn) {
                    if (!spatialFieldOn) activateSpatialFieldNow();
                    showCaption(ExploreAccessibility.formatOrientationSummary(
                            spatialTelemetry.getLastSnapshot(), spatialTelemetry.getCompassDegrees(), a11y.kidFriendly), true);
                } else hud.setToolsSheetOpen(true);
            }
            case TOGGLE_TOOLS -> hud.setToolsSheetOpen(!hud.isToolsOpen());
            case QUICK_PHOTO -> {
                try {
                    pendingAction = PendingAction.TAKE_PHOTO;
                    pendingPhotoUri = ZoeLearnQueue.createTempCaptureUri(this, "zoe_live_cam", "jpg");
                    takePhotoLauncher.launch(pendingPhotoUri);
                } catch (Exception err) {
                    pendingAction = PendingAction.NONE;
                    showCaption("Camera app unavailable: " + err.getMessage(), false);
                }
            }
            case QUICK_GALLERY -> {
                try {
                    pendingAction = PendingAction.PICK_GALLERY;
                    pickGalleryLauncher.launch(new String[]{"image/*"});
                } catch (Exception err) {
                    pendingAction = PendingAction.NONE;
                    showCaption("Gallery unavailable: " + err.getMessage(), false);
                }
            }
            case QUICK_TEACH -> {
                if (!cameraOn && !arModeOn && !screenShareOn) { toggleCamera(); showCaption("Aim at an object and tap Teach again.", true); }
                else LiveHudOverlayView.showTeachLiveDialog(this, this::teachCurrentExploreFrame);
            }
            case ORB_TAP -> { if (!cameraOn && !arModeOn && !screenShareOn) startLiveCameraAndVoiceOnEntry(); else onOrbTapped(); }
            case DOCK_CAMERA -> toggleCamera();
            case DOCK_TALK -> onPrimaryActionTapped();
            case DOCK_PAUSE_SIGHT -> {
                boolean p = !visionStream.isPaused(); visionStream.setPaused(p); refreshVisualAndDrawerState();
                setOrbState(LiveHudOverlayView.OrbState.IDLE, p ? "Sight paused" : (screenShareOn ? "Sharing screen" : (cameraOn ? "Live Sight" : "READY")));
                showCaption(p ? "Live sight paused. Tap Resume to continue." : "Live sight resumed.", false);
            }
            case DOCK_FLIP -> {
                useFrontCamera = !useFrontCamera; hud.spatialOverlayView.setFrontCameraMirrored(useFrontCamera);
                hud.applyResponsiveOrbSize(getResources().getConfiguration(), spatialTelemetry, useFrontCamera);
                if (cameraOn && !screenShareOn) bindCameraPreview();
            }
            case DOCK_FOCUS -> toggleArSpace();
            case DOCK_SCREENSHARE -> toggleScreenShare();
            case DOCK_END -> stopLiveCall();
            case SUBMIT_TYPED -> {
                String t = hud.typeInput.getText() == null ? "" : hud.typeInput.getText().toString().trim();
                if (!t.isEmpty()) { hud.typeInput.setText(""); processSpokenPrompt(t); }
            }
            case TOGGLE_FIELD -> toggleSpatialField();
            case TOGGLE_AR_ROAM -> {
                arRoamEnabled = !arRoamEnabled; hud.spatialOverlayView.setAutonomousRoam(arRoamEnabled);
                if (arSurfaceView != null) arSurfaceView.setAutonomousRoam(arRoamEnabled); refreshVisualAndDrawerState();
            }
            case LOOK_NOW -> { if (!cameraOn && !arModeOn) toggleCamera(); else processSpokenPrompt("What do you see right now?"); }
            case TRIGGER_QUEST -> finishSimpleReply(activeTurnId.incrementAndGet(), ZoeLearnQueue.curiosityQuest(curiosityQuestIndex++));
            case TOGGLE_HI_ZOE -> toggleHiZoeMode();
            case TOGGLE_WEB -> {
                webOn = !webOn;
                unifiedSettings = unifiedSettings.withWebGroundingEnabled(webOn);
                ZoeUnifiedSettings.save(this, unifiedSettings);
                refreshVisualAndDrawerState();
                showCaption(webOn ? "Web grounding ON (synced everywhere)." : "Web grounding OFF ($0 offline).", false);
            }
            case TOGGLE_VOICE_ENGINE -> {
                useNativeVoice = !useNativeVoice;
                unifiedSettings = unifiedSettings.withUseNativeVoice(useNativeVoice);
                ZoeUnifiedSettings.save(this, unifiedSettings);
                ttsPipeline.setKokoroEnabled(!useNativeVoice);
                refreshVisualAndDrawerState();
                showCaption(useNativeVoice ? "Using offline Zoe 44.1k voice." : "Using Kokoro / OS spoken voice.", false);
            }
            case TOGGLE_AR_ENGINE -> {
                if (!useHeavyArCore6Dof && !ZoeArSurfaceView.isArCoreSupported(this)) { showCaption("ARCore 6DoF unavailable.", true); return; }
                useHeavyArCore6Dof = !useHeavyArCore6Dof; refreshVisualAndDrawerState();
                if (arModeOn) startArSpaceAndVoice(callActive);
            }
            case DUAL_CAM_SWEEP -> {
                if (!cameraOn) { showCaption("Turn on Camera first for Dual-Cam sweep.", false); return; }
                dualCamReturnToBack = !useFrontCamera; dualCamSweepPending = true;
                useFrontCamera = !useFrontCamera; hud.spatialOverlayView.setFrontCameraMirrored(useFrontCamera); bindCameraPreview();
            }
            case ECHO_PING -> showCaption("Acoustic echo ping ready.", false);
            case MAPS_WALK -> LiveHudOverlayView.openMapsWalking(this, activeGuideLabel);
            case GOOGLE_EARTH -> showCaption("Turn on Field with Location first.", false);
            case SING_ZOE -> singZoeOffline();
            case TOGGLE_CLARA -> {
                claraCheckEnabled = !claraCheckEnabled;
                unifiedSettings = unifiedSettings.withClaraSafetyEnabled(claraCheckEnabled);
                ZoeUnifiedSettings.save(this, unifiedSettings);
                refreshVisualAndDrawerState();
                showCaption(claraCheckEnabled ? "Clara adversarial safety check ON." : "Clara safety check OFF.", false);
            }
            case OPEN_CONTROL_DECK -> {
                hud.setToolsSheetOpen(false);
                startActivity(new Intent(this, ZoeHomeShellActivity.class));
            }
        }
    }

    @Override public void onSelectSister(String sisterKey) { selectLiveSister(sisterKey, false); }

    @Override public void onSelectA11yProfile(ExploreAccessibility.Profile profile) {
        a11y = ExploreAccessibility.Settings.forProfile(profile, a11y.kidFriendly);
        ExploreAccessibility.save(this, a11y);
        applyAccessibilitySettings(true);
    }

    @Override public void onObservationBoxGesture(boolean isLongPress) {
        if (!arModeOn) return;
        if (isLongPress) onHudAction(LiveHudOverlayView.HudAction.QUICK_TEACH);
        else onObservationBoxSettled(hud.observationBoxView.getBoxLeftNorm(), hud.observationBoxView.getBoxTopNorm(),
                hud.observationBoxView.getBoxRightNorm(), hud.observationBoxView.getBoxBottomNorm(), true);
    }

    @Override public void onSpatialHudUpdate(float distanceMeters, String statusHint) {
        latestArDistanceMeters = distanceMeters;
        if (!arModeOn || useHeavyArCore6Dof) return;
        if (lastSoundAlertHapticMs == 0 || System.currentTimeMillis() - lastSoundAlertHapticMs > 900L) {
            boolean centered = statusHint != null && statusHint.toLowerCase(Locale.US).contains("center");
            if (centered && !lastGuideWasCentered) {
                lastSoundAlertHapticMs = System.currentTimeMillis();
                ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.DIRECTION_LOCK, a11y.hapticCues);
            }
            lastGuideWasCentered = centered;
        }
    }

    @Override public void onSpatialArrived(ArExploreBrain.Vec3 worldPos, float distanceMeters, float tapU, float tapV, boolean userTapped) {
        if (!arModeOn || isFinishing() || isDestroyed()) return;
        Bitmap raw = framePool.copyLatestBitmap();
        if (raw == null) return;
        final long myTurn = activeTurnId.incrementAndGet();
        stopAudioOnly();
        setOrbState(LiveHudOverlayView.OrbState.THINKING, "LOOKING…");
        executor.execute(() -> {
            latestCameraReport = MediaChatHelper.inspectFrameOffline(raw);
            latestCameraJpeg = MediaChatHelper.bitmapToJpeg(raw, 78);
            raw.recycle();
            String reply = LiveViewErgonomics.buildGroundedVisualAnswer(latestCameraReport, distanceMeters, Float.NaN, a11y.kidFriendly);
            runOnUiThread(() -> finishSimpleReply(myTurn, reply));
        });
    }

    @Override public void onSpatialGesture(boolean isLongPress) {
        if (!arModeOn) return;
        if (isLongPress) { stopArSpace(); return; }
        Bitmap snap = framePool.copyLatestBitmap();
        if (snap == null) return;
        final long myTurn = activeTurnId.incrementAndGet();
        executor.execute(() -> { String rep = MediaChatHelper.inspectFrameOffline(snap); snap.recycle(); runOnUiThread(() -> finishSimpleReply(myTurn, rep)); });
    }

    private void selectLiveSister(String sisterKey, boolean speakGreeting) {
        SisterRegistry.SisterSpec spec = brain.setSelectedSisterKey(sisterKey);
        activeSisterKey = spec.key;
        hud.orbView.setAccentColorOverride(spec.accentColorInt);
        ttsBridge.applyVoice(spec, a11y != null && a11y.kidFriendly ? 0.94f : 1.0f);
        refreshVisualAndDrawerState();
        showCaption(speakGreeting ? (spec.displayLabel() + ": " + spec.greeting)
                : (spec.displayLabel() + " active" + (cameraOn || arModeOn ? " · camera live" : "")), false);
    }

    private void applyAccessibilitySettings(boolean announce) {
        hud.applyAccessibilityUi(a11y, cameraOn || arModeOn);
        hud.observationBoxView.setVisualSoundRadarEnabled(a11y.visualSoundRadar);
        hud.spatialOverlayView.setVisualSoundRadarEnabled(a11y.visualSoundRadar);
        ttsBridge.applyVoice(SisterRegistry.resolveOrDefault(activeSisterKey), a11y.kidFriendly ? 0.94f : 1.0f);
        refreshVisualAndDrawerState();
        if (announce) showCaption(a11y.shortBadge() + " mode active.", false);
    }

    private void refreshVisualAndDrawerState() {
        hud.updateVisualMode(cameraOn, screenShareOn, arModeOn, useHeavyArCore6Dof, visionStream.isPaused(),
                callActive, micMuted, currentOrbState, activeSisterKey,
                bridge.badge(geminiLiveClient, spatialFieldOn), a11y.largeCaptions, visionStream);
        hud.styleDrawerButtons(a11y, cameraOn, screenShareOn, arModeOn, useHeavyArCore6Dof, arRoamEnabled,
                spatialFieldOn, hiZoeWakeMode, webOn, useNativeVoice, activeSisterKey, claraCheckEnabled);
    }

    private void showCaption(String text, boolean keepVisibleLonger) {
        mainHandler.removeCallbacks(hideIdleCaptionTask);
        hud.captionView.animate().cancel();
        hud.captionView.setAlpha(1f);
        hud.captionView.setText(text == null ? "" : text);
        hud.captionView.setVisibility(View.VISIBLE);
        if ((cameraOn || arModeOn || screenShareOn) && !a11y.largeCaptions && !keepVisibleLonger) {
            mainHandler.postDelayed(hideIdleCaptionTask, CAPTION_IDLE_FADE_MS);
        }
    }

    private void toggleCamera() {
        if (screenShareOn) {
            stopScreenShare(false);
        }
        LiveSessionLogic.VisionSource cur = LiveSessionLogic.resolveVisionSource(cameraOn, useFrontCamera, false, arModeOn);
        LiveSessionLogic.VisionSource next = LiveSessionLogic.nextCameraCycleSource(cur, useFrontCamera);
        if (arModeOn) {
            stopArSpace();
        }
        if (next == LiveSessionLogic.VisionSource.NONE) {
            stopCamera();
            return;
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            pendingAction = PendingAction.START_CAMERA_ONLY;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.CAMERA}, PERM_REQ);
            return;
        }
        startCamera();
    }

    private void startCamera() {
        cameraOn = true; hud.cameraPreview.setVisibility(View.VISIBLE);
        syncGyroscopeState();
        refreshVisualAndDrawerState(); updateKeepScreenOn();
        setOrbState(LiveHudOverlayView.OrbState.IDLE, visionStream.isPaused() ? "Sight paused" : "Live Sight");
        hud.cameraPreview.post(this::bindCameraPreview);
    }

    private void bindCameraPreview() {
        cameraCtl.bind(this, this, hud.cameraPreview, cameraAnalysisExecutor, getCurrentDisplayRotation(),
                useFrontCamera, framePool, spatialTelemetry, new LiveHudOverlayView.CameraController.FrameHooks() {
                    @Override public boolean isSessionActive() { return cameraOn && isAlive(); }
                    @Override public boolean isFrozenBoxWaiting() { return hud.isPendingFreezeOnNextFrame() && arModeOn && !useHeavyArCore6Dof; }
                    @Override public boolean shouldAllowBackgroundAnalysis() { return !(arModeOn && !useHeavyArCore6Dof && hud.isFocusFrameFrozen()); }
                    @Override public boolean isUseFrontCamera() { return useFrontCamera; }
                    @Override public boolean isSpatialFieldOn() { return spatialFieldOn; }
                    @Override public boolean isDualCamPending() { return dualCamSweepPending; }
                    @Override public boolean isDualCamCaptureArmed() { return dualCamCaptureArmed; }
                    @Override public void disarmDualCamAndNotify() {
                        dualCamCaptureArmed = false;
                        mainHandler.post(() -> {
                            if (!dualCamSweepPending) return;
                            dualCamSweepPending = false; useFrontCamera = !dualCamReturnToBack;
                            if (cameraOn) bindCameraPreview(); showCaption("Light-Field synced.", false);
                        });
                    }
                    @Override public void onFrameSampled(Bitmap bitmap, byte[] lumaThumb, long nowMs) {
                        if (arModeOn || visionStream.isPaused()) return;
                        LiveVisionStreamEngine.GateDecision g = visionStream.evaluateAnalyzeGate(lumaThumb, nowMs);
                        if (g.shouldEmit && liveKeyframeBusy.compareAndSet(false, true)) {
                            Bitmap copy = framePool.copyLatestBitmap();
                            if (copy == null) liveKeyframeBusy.set(false);
                            else executor.execute(() -> LiveHudOverlayView.BridgeState.analyzeKeyframe(
                                    ZoeLiveActivity.this, copy, framePool, visionStream, nowMs, g.delta, liveKeyframeBusy, curiosityHost,
                                    () -> runOnUiThread(() -> {
                                        if (isAlive() && cameraOn && !arModeOn) hud.liveHudPill.setText(visionStream.buildLiveHudSummary(
                                                bridge.badge(geminiLiveClient, spatialFieldOn), SisterRegistry.resolveOrDefault(activeSisterKey).name, System.currentTimeMillis()));
                                    })));
                        }
                        if (bridge.geminiLiveActive && geminiLiveClient.isSetupReady() && visionStream.evaluateLiveApiStreamGate(lumaThumb, nowMs).shouldEmit) {
                            executor.execute(() -> {
                                byte[] j = framePool.encodeLatestJpeg(70);
                                if (j != null && j.length > 0 && bridge.geminiLiveActive && geminiLiveClient.isSetupReady()) {
                                    try { geminiLiveClient.sendVideoFrame(j); } catch (Exception e) { bridge.geminiLiveActive = false; }
                                }
                            });
                        }
                    }
                    @Override public void onFrozenFrameReady() {
                        hud.setPendingFreezeOnNextFrame(false);
                        mainHandler.post(() -> {
                            if (arModeOn && !useHeavyArCore6Dof && isAlive() && !hud.isFocusFrameFrozen() && hud.freezeCurrentFrame(framePool)) {
                                cameraOn = false; cameraCtl.unbind(); refreshVisualAndDrawerState();
                            }
                        });
                    }
                    @Override public void onCameraError(String message) { mainHandler.post(() -> showCaption(message, true)); }
                });
        if (dualCamSweepPending) dualCamCaptureArmed = true;
    }

    private void stopCamera() {
        stopSpatialTelemetry(); cameraOn = false; cameraCtl.unbind();
        syncGyroscopeState();
        latestCameraReport = ""; latestCameraJpeg = null; refreshVisualAndDrawerState(); updateKeepScreenOn();
    }

    private void inspectPickedImageUri(Uri uri) {
        final long myTurn = activeTurnId.incrementAndGet(); stopAudioOnly();
        setOrbState(LiveHudOverlayView.OrbState.THINKING, "Looking…");
        executor.execute(() -> {
            try {
                MediaChatHelper.MediaAttachment att = MediaChatHelper.analyzePhotoUri(this, uri);
                latestCameraReport = att.offlineReport; latestCameraJpeg = att.jpegBytes;
                answerTurnInBackground(myTurn, "What do you see in this photo?", true, null);
            } catch (Exception err) { runOnUiThread(() -> { if (isAlive()) finishSimpleReply(myTurn, "Could not inspect image: " + err.getMessage()); }); }
        });
    }

    private void processSpokenPrompt(String spoken) {
        if (ConversationResponse.isStop(spoken)) { stopLiveCall(); return; }
        String teachLabel = ZoeLearnQueue.parseLiveTeachLabel(spoken);
        if (!teachLabel.isEmpty()) { teachCurrentExploreFrame(teachLabel); return; }

        if (arModeOn && curiosityHelper.handleArVoiceReply(
                this, spoken, useHeavyArCore6Dof, framePool, useFrontCamera, hud,
                bridge.workstationReachable, visionChatClient, activeSisterKey, a11y.kidFriendly,
                executor, activeTurnId, () -> {
                    stopAudioOnly(); lastUserSpoken = spoken;
                    setOrbState(LiveHudOverlayView.OrbState.THINKING, "figuring it out…");
                }, curiosityHost)) {
            return;
        }

        SisterRegistry.SisterSpec switchTarget = SisterRegistry.parseSpokenSwitchRequest(spoken);
        if (switchTarget != null) {
            final long switchTurn = activeTurnId.incrementAndGet();
            stopAudioOnly();
            lastUserSpoken = spoken;
            sessionHistory.add(new ChatHistoryStore.ChatMessage("user", spoken, "YOU", "", 0));
            selectLiveSister(switchTarget.key, false);
            finishSimpleReply(switchTurn, switchTarget.greeting);
            return;
        }

        final long myTurn = activeTurnId.incrementAndGet();
        stopAudioOnly();
        lastUserSpoken = spoken;
        sessionHistory.add(new ChatHistoryStore.ChatMessage("user", spoken, "YOU", "", 0));
        final boolean hasSight = cameraOn || arModeOn || screenShareOn;
        showCaption(LiveSessionLogic.formatLiveCaption(spoken, hasSight ? "Looking…" : "Thinking…"), true);
        setOrbState(LiveHudOverlayView.OrbState.THINKING, "THINKING…");

        String lower = spoken.toLowerCase(Locale.US);
        if (lower.contains("who are you") || lower.contains("who built you")
                || lower.contains("alibaba") || lower.contains("are you zoe")) {
            ZoeBrainEngine.BrainReply idRes = brain.respondAsSister(activeSisterKey, spoken, claraCheckEnabled);
            finishSimpleReply(myTurn, idRes.claraNote.isEmpty() ? idRes.reply : (idRes.reply + " [" + idRes.claraNote + "]"));
            return;
        }
        ZoeBrainEngine.BrainReply fastExact = brain.respondAsSister(activeSisterKey, spoken, claraCheckEnabled);
        if ("exact_math".equals(fastExact.mode) || "unit_conversion".equals(fastExact.mode) || "local_clock".equals(fastExact.mode)) {
            finishSimpleReply(myTurn, fastExact.reply);
            return;
        }

        final Bitmap boxBmp = (arModeOn && !useHeavyArCore6Dof) ? hud.getFrozenBoxCrop(framePool, useFrontCamera,
                hud.observationBoxView.getBoxLeftNorm(), hud.observationBoxView.getBoxTopNorm(),
                hud.observationBoxView.getBoxRightNorm(), hud.observationBoxView.getBoxBottomNorm()) : null;

        executor.execute(() -> {
            if (myTurn != activeTurnId.get()) { if (boxBmp != null && !boxBmp.isRecycled()) boxBmp.recycle(); return; }
            Bitmap frameForVision = boxBmp != null ? boxBmp
                    : (arModeOn && useHeavyArCore6Dof && arSurfaceView != null ? arSurfaceView.getLatestSnapshotCopy()
                    : (hasSight ? framePool.copyLatestBitmap() : null));
            try {
                if (frameForVision != null && !frameForVision.isRecycled()) {
                    String baseReport = MediaChatHelper.inspectFrameOffline(frameForVision);
                    String learnedHint = VisionPriorStore.buildSilentExploreContext(this, frameForVision);
                    String rawReport = learnedHint.isEmpty() ? baseReport : (baseReport + " " + learnedHint);
                    latestCameraReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawReport)
                            .formatForPromptContext();
                    int q = hardwareProfile != null ? hardwareProfile.targetVisionJpegQuality : 80;
                    latestCameraJpeg = MediaChatHelper.bitmapToJpeg(frameForVision, q);
                }
                answerTurnInBackground(myTurn, spoken, hasSight, frameForVision);
            } finally { if (frameForVision != null && !frameForVision.isRecycled()) frameForVision.recycle(); }
        });
    }

    private void answerTurnInBackground(long myTurn, String spoken, boolean withCamera, Bitmap liveFrame) {
        String rollingSight = withCamera ? visionStream.buildRollingVisualContext(System.currentTimeMillis(), 640) : "";
        String gyroTag = (withCamera && !screenShareOn && gyroEngine != null)
                ? gyroEngine.getLatestSnapshot().formatVisionAttitudeTag()
                : "";
        String rawCamReport = (rollingSight + " " + (latestCameraReport == null ? "" : latestCameraReport)
                + " " + (spatialFieldOn ? latestSpatialContext : "")
                + " " + gyroTag).trim();
        String camReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawCamReport)
                .formatForPromptContext();
        int q = hardwareProfile != null ? hardwareProfile.targetVisionJpegQuality : 80;
        byte[] camJpeg = withCamera ? (latestCameraJpeg != null ? latestCameraJpeg : framePool.encodeLatestJpeg(q)) : null;
        float compass = spatialFieldOn ? spatialTelemetry.getCompassDegrees() : Float.NaN;
        LiveHudOverlayView.TurnRouterHelper.executeTurn(
                this, myTurn, spoken, withCamera, liveFrame, camJpeg, camReport,
                activeSisterKey, claraCheckEnabled, webOn, a11y.kidFriendly,
                bridge.geminiLiveActive && geminiLiveClient.isSetupReady(),
                bridge.workstationReachable, bridge.romeReachable,
                latestArDistanceMeters, compass, sessionHistory, turnRouter, localLlm, brain, this);
    }

    @Override public boolean isTurnActive(long turnId) { return turnId == activeTurnId.get(); }
    @Override public boolean isAlive() { return !isFinishing() && !isDestroyed(); }
    @Override public void onCaptionUpdate(long turnId, String text, boolean keepLonger) {
        runOnUiThread(() -> { if (isTurnActive(turnId) && isAlive()) showCaption(LiveSessionLogic.formatLiveCaption(lastUserSpoken, text), keepLonger); });
    }
    @Override public void onStreamingDelta(long turnId, String fullSoFar, int[] off, String sk) { handleStreamToPipeline(turnId, fullSoFar, off, sk); }
    @Override public void onSentenceReady(long turnId, String sentence, String sk) {
        if (isTurnActive(turnId) && !a11y.muteSpokenTts) ttsPipeline.enqueueSentence(sentence, sk);
    }
    @Override public void onSimpleReply(long turnId, String reply) { runOnUiThread(() -> finishSimpleReply(turnId, reply)); }
    @Override public boolean onGeminiTurnSend(long turnId, String prompt, byte[] jpeg) {
        try {
            synchronized (bridge.geminiBuffer) { bridge.geminiBuffer.setLength(0); }
            bridge.geminiOffset[0] = 0; bridge.geminiLiveTurnId = turnId;
            String safeReport = AblationDefensiveShield.sanitizeUntrustedVisionText(latestCameraReport)
                    .formatForPromptContext();
            String rawPrompt = screenShareOn ? LiveSessionLogic.buildScreenshareVoicePrompt(lastUserSpoken, safeReport) : prompt;
            String effectivePrompt = AblationDefensiveShield.redactSecretsForEgress(rawPrompt).redactedText;
            geminiLiveClient.sendUserTurn(effectivePrompt, jpeg);
            return true;
        } catch (Exception ignored) {
            bridge.geminiLiveActive = false;
            bridge.geminiLiveTurnId = -1L;
            return false;
        }
    }
    @Override public void onPipelinedFinal(long turnId, String fullText, int spokenOffset, String sk) { finalizePipelinedTurn(turnId, fullText, spokenOffset, sk); }

    private void handleStreamToPipeline(long myTurn, String fullSoFar, int[] spokenOffset, String sisterKey) {
        if (myTurn != activeTurnId.get() || fullSoFar == null || fullSoFar.isEmpty()) return;
        String display = OnDeviceLlmEngine.enforceZoeSovereignty(fullSoFar);
        if (!a11y.muteSpokenTts) ttsPipeline.enqueueStreamingDelta(display, spokenOffset, sisterKey);
        runOnUiThread(() -> {
            if (myTurn == activeTurnId.get() && !isFinishing() && !isDestroyed()) showCaption(LiveSessionLogic.formatLiveCaption(lastUserSpoken, display), true);
        });
    }

    private void finalizePipelinedTurn(long myTurn, String finalReply, int spokenOffset, String sisterKey) {
        if (!isTurnActive(myTurn)) return;
        String clean = OnDeviceLlmEngine.enforceZoeSovereignty(finalReply);
        if (clean.trim().isEmpty()) clean = "I'm right here with you.";
        if (LiveViewErgonomics.isBlindOrGenericHallucination(clean, lastUserSpoken, cameraOn || arModeOn)) {
            final String c = LiveViewErgonomics.buildGroundedVisualAnswer(latestCameraReport, latestArDistanceMeters,
                    spatialTelemetry != null ? spatialTelemetry.getCompassDegrees() : Float.NaN, a11y.kidFriendly);
            runOnUiThread(() -> finishSimpleReply(myTurn, c));
            return;
        }
        final String d = clean.trim();
        sessionHistory.add(new ChatHistoryStore.ChatMessage("zoe", d, "ZOE EXPLORE", "", 0, null, sisterKey, ""));
        if (!a11y.muteSpokenTts && spokenOffset < d.length()) {
            String rem = LiveSessionLogic.extractRemainder(d, spokenOffset);
            if (!rem.isEmpty()) ttsPipeline.enqueueSentence(rem, sisterKey);
        }
        runOnUiThread(() -> {
            if (!isTurnActive(myTurn) || !isAlive()) return;
            showCaption(LiveSessionLogic.formatLiveCaption(lastUserSpoken, d), a11y.largeCaptions || arModeOn);
            if (a11y.muteSpokenTts) {
                if (callActive && !micMuted) scheduleListeningRearm(320L);
                else setOrbState(LiveHudOverlayView.OrbState.IDLE, callActive && micMuted ? "Mic muted" : "READY");
            }
        });
    }

    private void finishSimpleReply(long myTurn, String reply) {
        if (!isTurnActive(myTurn) || !isAlive()) return;
        String clean = reply == null || reply.trim().isEmpty() ? "I'm right here." : reply.trim();
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(activeSisterKey);
        sessionHistory.add(new ChatHistoryStore.ChatMessage("zoe", clean, "ZOE EXPLORE", "", 0, null, spec.key, ""));
        ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.ZOE_REPLYING, a11y.hapticCues);
        showCaption(LiveSessionLogic.formatLiveCaption(lastUserSpoken, clean), a11y.largeCaptions || arModeOn);
        String say = LiveSessionLogic.sanitizeForSpeech(clean);
        if (a11y.muteSpokenTts || say.isEmpty()) {
            if (callActive && !micMuted) scheduleListeningRearm(320L);
            else setOrbState(LiveHudOverlayView.OrbState.IDLE, callActive && micMuted ? "Mic muted" : "READY");
            return;
        }
        ttsPipeline.enqueueText(say, activeSisterKey);
    }

    private void onUserVoiceBargeIn() {
        if (!callActive || micMuted || currentOrbState != LiveHudOverlayView.OrbState.SPEAKING || isFinishing() || isDestroyed()) return;
        activeTurnId.incrementAndGet();
        stopAudioOnly();
        ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.LISTENING_READY, a11y.hapticCues);
        setOrbState(LiveHudOverlayView.OrbState.LISTENING, "LISTENING…");
        scheduleListeningRearm(80L);
    }

    private void onPrimaryActionTapped() {
        if (a11y.profile == ExploreAccessibility.Profile.DEAF_HOH && (cameraOn || arModeOn)
                && currentOrbState == LiveHudOverlayView.OrbState.IDLE && !callActive) {
            onHudAction(LiveHudOverlayView.HudAction.LOOK_NOW);
            return;
        }
        if (currentOrbState == LiveHudOverlayView.OrbState.SPEAKING) {
            activeTurnId.incrementAndGet();
            stopAudioOnly();
            if (callActive && !micMuted) scheduleListeningRearm(100L);
            else setOrbState(LiveHudOverlayView.OrbState.IDLE, "READY");
            return;
        }
        if (callActive) {
            micMuted = !micMuted;
            if (micMuted) {
                stopAudioOnly();
                setOrbState(LiveHudOverlayView.OrbState.IDLE, "Mic muted");
                showCaption("Microphone muted. Camera stays live.", false);
            } else {
                showCaption("Microphone unmuted.", false);
                scheduleListeningRearm(100L);
            }
            refreshVisualAndDrawerState();
            return;
        }
        onOrbTapped();
    }

    private void onOrbTapped() {
        activeTurnId.incrementAndGet();
        stopAudioOnly();
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            pendingAction = PendingAction.START_VOICE_ONLY;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.RECORD_AUDIO}, PERM_REQ);
            return;
        }
        beginContinuousVoiceSession();
    }

    private void beginContinuousVoiceSession() {
        hiZoeWakeMode = false; micMuted = false; callActive = true; consecutiveErrors = 0;
        if (audioManager != null) { try { audioManager.setMode(AudioManager.MODE_IN_COMMUNICATION); } catch (Exception ignored) {} }
        ttsPipeline.setCommunicationMode(true);
        if (nativeVoice != null) nativeVoice.setCommunicationMode(true);
        try { if (AcousticEchoCanceler.isAvailable() && NoiseSuppressor.isAvailable()) ttsPipeline.setKokoroEnabled(!useNativeVoice); }
        catch (Throwable ignored) {}
        refreshVisualAndDrawerState(); updateKeepScreenOn();
        ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.LISTENING_READY, a11y.hapticCues);
        scheduleListeningRearm(120L);
    }

    private boolean isSpeechRecognitionSupported() {
        if (SpeechRecognizer.isRecognitionAvailable(this)) return true;
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
    }

    private void scheduleListeningRearm(long delayMs) {
        final long myGen = listenGen.incrementAndGet();
        mainHandler.postDelayed(() -> {
            if (myGen != listenGen.get() || !callActive || micMuted || !isAlive()) return;
            boolean started = speechHelper.startListening(this, myGen, new LiveHudOverlayView.SpeechHelper.Callbacks() {
                @Override public boolean isSessionValid(long gen) { return gen == listenGen.get() && callActive && !micMuted && isAlive(); }
                @Override public boolean isHiZoeMode() { return hiZoeWakeMode; }
                @Override public void onReady(long gen) { consecutiveErrors = 0; setOrbState(LiveHudOverlayView.OrbState.LISTENING, hiZoeWakeMode ? "WAITING FOR 'HI ZOE'" : "LISTENING…"); }
                @Override public void onRms(long gen, float norm) {
                    hud.orbView.setAudioLevel(norm);
                    if (arModeOn && !useHeavyArCore6Dof) { hud.observationBoxView.setVoiceLevel(norm); hud.spatialOverlayView.setVoiceLevel(norm); }
                }
                @Override public void onPartial(long gen, String partial) { if (!hiZoeWakeMode) showCaption("You: " + partial, true); }
                @Override public void onResult(long gen, String heard) {
                    consecutiveErrors = 0;
                    if (heard.isEmpty()) { scheduleListeningRearm(260L); return; }
                    if (hiZoeWakeMode) {
                        if (WakeWordDetector.isHiZoeTrigger(heard)) {
                            String tr = WakeWordDetector.stripWakePrefix(heard);
                            hiZoeWakeMode = false; refreshVisualAndDrawerState();
                            if (tr.isEmpty()) finishSimpleReply(activeTurnId.incrementAndGet(), "Hi, I'm Zoe. Ready.");
                            else processSpokenPrompt(tr);
                        } else scheduleListeningRearm(260L);
                        return;
                    }
                    processSpokenPrompt(heard);
                }
                @Override public void onError(long gen, int error) {
                    LiveSessionLogic.ErrorPolicy p = LiveSessionLogic.classifySpeechError(error);
                    if (p.action == LiveSessionLogic.RecoveryAction.SILENT_REARM) { consecutiveErrors = 0; scheduleListeningRearm(p.delayMs); }
                    else if (p.action == LiveSessionLogic.RecoveryAction.FATAL_PERMISSION) { callActive = false; setOrbState(LiveHudOverlayView.OrbState.IDLE, "MIC PERMISSION NEEDED"); }
                    else if (++consecutiveErrors <= 5) {
                        if (p.action == LiveSessionLogic.RecoveryAction.FALLBACK_RECOGNIZER) speechHelper.preferDevice = !speechHelper.preferDevice;
                        scheduleListeningRearm(p.delayMs);
                    } else { callActive = false; setOrbState(LiveHudOverlayView.OrbState.IDLE, "TAP TALK TO RESUME"); }
                }
            });
            if (started) setOrbState(LiveHudOverlayView.OrbState.LISTENING, hiZoeWakeMode ? "WAITING FOR 'HI ZOE'" : "LISTENING…");
            else if (!isSpeechRecognitionSupported()) { callActive = false; setOrbState(LiveHudOverlayView.OrbState.IDLE, "VOICE UNAVAILABLE"); updateKeepScreenOn(); }
            else scheduleListeningRearm(500L);
        }, Math.max(60L, delayMs));
    }

    private void startLiveCameraAndVoiceOnEntry() {
        boolean hasCam = ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
        boolean hasMic = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
        if (!hasCam || (!hasMic && !a11y.muteSpokenTts)) {
            pendingAction = PendingAction.START_LIVE_CAMERA_AND_VOICE;
            List<String> ask = new ArrayList<>();
            if (!hasCam) ask.add(Manifest.permission.CAMERA);
            if (!hasMic && !a11y.muteSpokenTts) ask.add(Manifest.permission.RECORD_AUDIO);
            ActivityCompat.requestPermissions(this, ask.toArray(new String[0]), PERM_REQ);
            return;
        }
        launchLiveCameraSession(hasMic && !a11y.muteSpokenTts);
    }

    private void launchLiveCameraSession(boolean withVoice) {
        if (screenShareOn) stopScreenShare(false);
        if (arModeOn) stopArEnginesOnly();
        arModeOn = false;
        startCamera();
        executor.execute(() -> bridge.connectGeminiWs(this, geminiLiveClient, activeSisterKey, this,
                () -> runOnUiThread(() -> { if (isAlive()) stopAudioOnly(); })));
        if (withVoice) beginContinuousVoiceSession();
    }

    private void toggleScreenShare() {
        if (screenShareOn) {
            stopScreenShare(resumeCameraAfterScreenshare);
        } else {
            startScreenShareFlow();
        }
    }

    private void startScreenShareFlow() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            pendingAction = PendingAction.SCREENSHARE;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.POST_NOTIFICATIONS}, PERM_REQ);
            return;
        }
        launchScreenCaptureConsent();
    }

    private void launchScreenCaptureConsent() {
        MediaProjectionManager mgr = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mgr == null) {
            showCaption("Screen sharing is unavailable on this device.", true);
            return;
        }
        resumeCameraAfterScreenshare = cameraOn || arModeOn;
        try {
            pendingAction = PendingAction.SCREENSHARE;
            screenShareLauncher.launch(mgr.createScreenCaptureIntent());
        } catch (Exception err) {
            pendingAction = PendingAction.NONE;
            showCaption("Could not open screen share prompt: " + err.getMessage(), true);
        }
    }

    private void activateScreenShare(int resultCode, Intent consentData) {
        if (arModeOn) stopArSpace();
        if (cameraOn) {
            cameraOn = false;
            cameraCtl.unbind();
        }
        visionStream.reset();
        screenShareOn = true;
        syncGyroscopeState();
        lastScreensharePreviewMs = 0L;
        ZoeScreenCaptureService.startCapture(this, resultCode, consentData);
        refreshVisualAndDrawerState();
        updateKeepScreenOn();
        setOrbState(LiveHudOverlayView.OrbState.IDLE, "Sharing screen");
        showCaption("Sharing your screen with Zoe. You can switch apps or ask about anything on screen.", true);
        executor.execute(() -> bridge.connectGeminiWs(this, geminiLiveClient, activeSisterKey, this,
                () -> runOnUiThread(() -> { if (isAlive()) stopAudioOnly(); })));
        if (!callActive && !a11y.muteSpokenTts
                && ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            beginContinuousVoiceSession();
        }
    }

    private void stopScreenShare(boolean restoreCamera) {
        boolean wasSharing = screenShareOn;
        screenShareOn = false;
        resumeCameraAfterScreenshare = false;
        if (wasSharing || ZoeScreenCaptureService.isRunning()) {
            ZoeScreenCaptureService.stopCapture(this);
        }
        hud.clearFrozenFrame();
        if (restoreCamera && ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED && isAlive()) {
            startCamera();
        } else {
            refreshVisualAndDrawerState();
            updateKeepScreenOn();
            if (!callActive && !cameraOn && !arModeOn) {
                setOrbState(LiveHudOverlayView.OrbState.IDLE, "READY");
            }
        }
    }

    private void registerScreenCaptureListener() {
        ZoeScreenCaptureService.setCaptureListener(new ZoeScreenCaptureService.CaptureListener() {
            @Override
            public void onScreenCaptureStarted(int width, int height) {
                runOnUiThread(() -> {
                    if (!isAlive()) return;
                    screenShareOn = true;
                    refreshVisualAndDrawerState();
                });
            }

            @Override
            public void onScreenFrameCaptured(ByteBuffer rgbaBuffer, int width, int height,
                                              int rowStride, int pixelStride, long nowMs) {
                if (!screenShareOn || visionStream.isPaused() || !isAlive()) return;
                CameraFrameBufferPool.ProcessedFrame pf = framePool.processRgbaBuffer(
                        rgbaBuffer, width, height, rowStride, pixelStride);
                if (pf == null || pf.bitmap == null) return;
                LiveVisionStreamEngine.GateDecision g = visionStream.evaluateAnalyzeGate(pf.lumaThumb8x8, nowMs);
                if (g.shouldEmit && liveKeyframeBusy.compareAndSet(false, true)) {
                    Bitmap copy = framePool.copyLatestBitmap();
                    if (copy == null) {
                        liveKeyframeBusy.set(false);
                    } else {
                        executor.execute(() -> LiveHudOverlayView.BridgeState.analyzeKeyframe(
                                ZoeLiveActivity.this, copy, framePool, visionStream, nowMs, g.delta, liveKeyframeBusy, curiosityHost,
                                () -> runOnUiThread(() -> {
                                    if (isAlive() && screenShareOn) {
                                        hud.liveHudPill.setText(visionStream.buildLiveHudSummary(
                                                "SCREENSHARE", SisterRegistry.resolveOrDefault(activeSisterKey).name, System.currentTimeMillis()));
                                    }
                                })));
                    }
                }
                if (bridge.geminiLiveActive && geminiLiveClient.isSetupReady()
                        && visionStream.evaluateLiveApiStreamGate(pf.lumaThumb8x8, nowMs).shouldEmit) {
                    executor.execute(() -> {
                        byte[] j = framePool.encodeLatestJpeg(72);
                        if (j != null && j.length > 0 && bridge.geminiLiveActive && geminiLiveClient.isSetupReady()) {
                            try { geminiLiveClient.sendVideoFrame(j); } catch (Exception e) { bridge.geminiLiveActive = false; }
                        }
                    });
                }
                if (nowMs - lastScreensharePreviewMs >= 450L) {
                    lastScreensharePreviewMs = nowMs;
                    Bitmap previewCopy = framePool.copyLatestBitmap();
                    if (previewCopy != null) {
                        runOnUiThread(() -> {
                            if (isAlive() && screenShareOn) {
                                hud.updateScreensharePreview(previewCopy);
                            } else if (!previewCopy.isRecycled()) {
                                previewCopy.recycle();
                            }
                        });
                    }
                }
            }

            @Override
            public void onScreenCaptureStopped(boolean stoppedBySystem) {
                runOnUiThread(() -> {
                    if (!isAlive()) return;
                    boolean shouldResume = stoppedBySystem && resumeCameraAfterScreenshare;
                    screenShareOn = false;
                    resumeCameraAfterScreenshare = false;
                    hud.clearFrozenFrame();
                    if (shouldResume && ContextCompat.checkSelfPermission(ZoeLiveActivity.this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                        startCamera();
                    } else {
                        refreshVisualAndDrawerState();
                        updateKeepScreenOn();
                    }
                    if (stoppedBySystem) {
                        showCaption("Screen sharing stopped from system controls.", false);
                    }
                });
            }

            @Override
            public void onScreenCaptureError(String message) {
                runOnUiThread(() -> {
                    if (!isAlive()) return;
                    screenShareOn = false;
                    resumeCameraAfterScreenshare = false;
                    refreshVisualAndDrawerState();
                    showCaption(message == null ? "Screen sharing failed." : message, true);
                });
            }
        });
    }

    private void toggleArSpace() {
        if (arModeOn) { stopArSpace(); return; }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            pendingAction = PendingAction.START_AR_SPACE;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.CAMERA}, PERM_REQ);
            return;
        }
        startArSpaceAndVoice(ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED && !a11y.muteSpokenTts);
    }

    private void startArSpaceAndVoice(boolean withVoice) {
        if (screenShareOn) stopScreenShare(false);
        stopArEnginesOnly(); arBrain.clearSession(); curiosityHelper.clear(); arModeOn = true;
        hud.setArObservationVisible(true, a11y.visualSoundRadar, useHeavyArCore6Dof);
        if (useHeavyArCore6Dof) {
            if (cameraOn) { cameraOn = false; cameraCtl.unbind(); }
            arSurfaceView = new ZoeArSurfaceView(this, arBrain, new ZoeArSurfaceView.Listener() {
                @Override public void onArTrackingUpdate(int planeCount, float zoeDistMeters, String statusHint) {
                    latestArDistanceMeters = zoeDistMeters;
                    if (isAlive() && arModeOn) hud.liveHudPill.setText(statusHint);
                }
                @Override public void onZoeArrivedAtSpot(Bitmap uprightFrame, ArExploreBrain.Vec3 worldPos,
                                                         float distanceMeters, boolean userTapped) {
                    if (!arModeOn || !isAlive() || uprightFrame == null) return;
                    final long myTurn = activeTurnId.incrementAndGet();
                    stopAudioOnly();
                    setOrbState(LiveHudOverlayView.OrbState.THINKING, "LOOKING…");
                    executor.execute(() -> {
                        try {
                            latestCameraReport = MediaChatHelper.inspectFrameOffline(uprightFrame);
                            latestCameraJpeg = MediaChatHelper.bitmapToJpeg(uprightFrame, 78);
                        } finally {
                            if (!uprightFrame.isRecycled()) uprightFrame.recycle();
                        }
                        String reply = LiveViewErgonomics.buildGroundedVisualAnswer(
                                latestCameraReport, distanceMeters, Float.NaN, a11y.kidFriendly);
                        runOnUiThread(() -> finishSimpleReply(myTurn, reply));
                    });
                }
                @Override public void onArUnavailable(String reason) {
                    if (!isAlive()) return;
                    useHeavyArCore6Dof = false;
                    showCaption(reason == null ? "Switching to Gyro 60 AR." : reason, true);
                    if (arModeOn) startArSpaceAndVoice(callActive);
                }
            });
            arSurfaceView.setAutonomousRoam(arRoamEnabled);
            hud.arSurfaceHost.removeAllViews();
            hud.arSurfaceHost.addView(arSurfaceView, new android.widget.FrameLayout.LayoutParams(
                    android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));
            if (!arSurfaceView.startArSession()) {
                useHeavyArCore6Dof = false;
                stopArEnginesOnly();
                hud.setArObservationVisible(true, a11y.visualSoundRadar, false);
            }
        }
        if (!useHeavyArCore6Dof) {
            hud.spatialOverlayView.setAutonomousRoam(arRoamEnabled);
            hud.spatialOverlayView.setFrontCameraMirrored(useFrontCamera);
            if (!cameraOn) { cameraOn = true; hud.setPendingFreezeOnNextFrame(true); hud.cameraPreview.post(this::bindCameraPreview); }
            else if (hud.freezeCurrentFrame(framePool)) { cameraOn = false; cameraCtl.unbind(); }
            else hud.setPendingFreezeOnNextFrame(true);
        }
        syncGyroscopeState();
        refreshVisualAndDrawerState(); updateKeepScreenOn();
        if (withVoice && !callActive) beginContinuousVoiceSession();
    }

    private void stopArEnginesOnly() {
        if (arSurfaceView != null) { arSurfaceView.stopArSession(); arSurfaceView = null; }
        hud.setArObservationVisible(false, false, false);
    }

    private void stopArSpace() {
        curiosityHelper.clear(); arModeOn = false; stopSpatialTelemetry(); stopArEnginesOnly();
        if (cameraOn) { cameraOn = false; cameraCtl.unbind(); }
        syncGyroscopeState();
        refreshVisualAndDrawerState(); updateKeepScreenOn();
    }

    private void toggleSpatialField() {
        if (spatialFieldOn) { stopSpatialTelemetry(); showCaption("Spatial Field off.", false); return; }
        boolean hasLoc = ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                || ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
        if (!hasLoc) {
            pendingAction = PendingAction.START_SPATIAL_FIELD;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, PERM_REQ);
            return;
        }
        activateSpatialFieldNow();
    }

    private void activateSpatialFieldNow() { spatialFieldOn = true; spatialTelemetry.start(); refreshVisualAndDrawerState(); }

    private void stopSpatialTelemetry() {
        spatialFieldOn = false; dualCamSweepPending = false; dualCamCaptureArmed = false; latestSpatialContext = "";
        if (spatialTelemetry != null) spatialTelemetry.stop();
        hud.telemetryHudLine.setText("Spatial Field idle · Local-only, zero PII");
        refreshVisualAndDrawerState();
    }

    private void onSpatialTelemetryUpdated(SpatialTelemetryFusion.FusedFieldSnapshot snap) {
        if (!spatialFieldOn || snap == null || !isAlive()) return;
        hud.spatialOverlayView.setLightField(snap.lightField); hud.spatialOverlayView.setSpatialCoherence(snap.spatialCoherence);
        hud.spatialOverlayView.setPreferredHoverDepth(snap.suggestedDepthMeters);
        latestSpatialContext = snap.voiceContextLine;
        runOnUiThread(() -> { if (spatialFieldOn && isAlive()) hud.telemetryHudLine.setText(snap.compactHudLine); });
    }

    private void syncGyroscopeState() {
        if (gyroEngine == null) return;
        boolean needGyro = (cameraOn || arModeOn) && !screenShareOn && isAlive();
        if (needGyro) {
            if (!gyroEngine.isRunning()) {
                gyroEngine.start(getCurrentDisplayRotation());
            } else {
                gyroEngine.updateDisplayRotation(getCurrentDisplayRotation());
            }
        } else {
            gyroEngine.stop();
            visionStream.setGyroMotionFast(false);
        }
    }

    private void onGyroSnapshot(ZoeGyroscopeEngine.Snapshot snap) {
        if (snap == null || !isAlive()) return;
        boolean gateBlur = unifiedSettings == null || unifiedSettings.gyroAntiBlurEnabled;
        visionStream.setGyroMotionFast(gateBlur && !snap.frameSharpEnough);
        runOnUiThread(() -> {
            if (!isAlive() || hud == null) return;
            hud.gyroHorizonView.updateSnapshot(snap);
            if (arModeOn && !useHeavyArCore6Dof) {
                hud.spatialOverlayView.setExternalGyroStability(snap.stabilityScore);
            }
            boolean allowLevelHaptic = unifiedSettings == null || unifiedSettings.gyroLevelHapticsEnabled;
            if (allowLevelHaptic && snap.justLeveled && a11y != null && a11y.hapticCues && (cameraOn || arModeOn) && !screenShareOn) {
                long now = System.currentTimeMillis();
                if (now - lastGyroLevelHapticMs >= 2_200L) {
                    lastGyroLevelHapticMs = now;
                    ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.DIRECTION_LOCK, true);
                }
            }
        });
    }

    @Override
    public void onObservationBoxSettled(float leftU, float topV, float rightU, float bottomV, boolean wasTap) {
        if (!arModeOn || !isAlive()) return;
        if (!hud.isFocusFrameFrozen() && hud.freezeCurrentFrame(framePool)) {
            if (cameraOn) { cameraOn = false; cameraCtl.unbind(); }
            refreshVisualAndDrawerState();
        }
        final Bitmap boxCrop = hud.getFrozenBoxCrop(framePool, useFrontCamera, leftU, topV, rightU, bottomV);
        if (boxCrop == null) return;
        final long myTurn = activeTurnId.incrementAndGet();
        stopAudioOnly(); lastUserSpoken = ""; setOrbState(LiveHudOverlayView.OrbState.THINKING, "looking…");
        final int step = autoCuriosityStep++;
        executor.execute(() -> curiosityHelper.settleBox(this, myTurn, boxCrop, step, a11y.kidFriendly, curiosityHost));
    }

    private void teachCurrentExploreFrame(String label) {
        final long myTurn = activeTurnId.incrementAndGet(); Bitmap snap = framePool.copyLatestBitmap();
        if (snap == null) { finishSimpleReply(myTurn, "Turn on camera first so I can learn \"" + label + "\"."); return; }
        executor.execute(() -> LiveHudOverlayView.CuriosityHelper.teachBitmap(
                this, myTurn, snap, label, "explore_live", "Learned \"" + label + "\" into offline visual memory.", curiosityHost));
    }

    private void toggleHiZoeMode() {
        if (hiZoeWakeMode) {
            hiZoeWakeMode = false; callActive = false; micMuted = false; stopAudioOnly();
            setOrbState(LiveHudOverlayView.OrbState.IDLE, "HI ZOE OFF"); refreshVisualAndDrawerState(); return;
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            pendingAction = PendingAction.START_HIZOE;
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.RECORD_AUDIO}, PERM_REQ); return;
        }
        hiZoeWakeMode = true; micMuted = false; callActive = true; refreshVisualAndDrawerState(); scheduleListeningRearm(150L);
    }

    private void singZoeOffline() {
        long myTurn = activeTurnId.incrementAndGet(); stopAudioOnly();
        setOrbState(LiveHudOverlayView.OrbState.SPEAKING, "SINGING ZOE");
        nativeVoice.singZoe(() -> runOnUiThread(() -> {
            if (isTurnActive(myTurn) && isAlive()) {
                if (callActive && !micMuted) scheduleListeningRearm(ECHO_GUARD_MS);
                else setOrbState(LiveHudOverlayView.OrbState.IDLE, "READY");
            }
        }));
    }

    private void stopAudioOnly() {
        mainHandler.removeCallbacks(speakingWatchdog); mainHandler.removeCallbacks(thinkingWatchdog);
        if (bargeInMonitor != null) bargeInMonitor.stop();
        bridge.geminiLiveTurnId = -1L; listenGen.incrementAndGet(); localLlm.cancelActiveGeneration();
        hud.orbView.setAudioLevel(0f); hud.orbView.setSpeakingPulse(false);
        speechHelper.destroyQuietly(); ttsPipeline.flushAndInterrupt(); nativeVoice.stop();
    }

    private void stopLiveCall() {
        hud.setToolsSheetOpen(false); curiosityHelper.clear(); hud.clearFrozenFrame();
        callActive = false; micMuted = false; hiZoeWakeMode = false; bridge.geminiLiveActive = false;
        if (screenShareOn || ZoeScreenCaptureService.isRunning()) {
            screenShareOn = false;
            resumeCameraAfterScreenshare = false;
            ZoeScreenCaptureService.stopCapture(this);
        }
        geminiLiveClient.close(); visionStream.reset(); activeTurnId.incrementAndGet();
        stopAudioOnly(); if (arModeOn) stopArSpace(); stopCamera();
        ttsPipeline.setCommunicationMode(false);
        if (nativeVoice != null) nativeVoice.setCommunicationMode(false);
        if (audioManager != null) { try { audioManager.setMode(AudioManager.MODE_NORMAL); } catch (Exception ignored) {} }
        refreshVisualAndDrawerState(); updateKeepScreenOn();
        ExploreAccessibility.pulseHaptic(this, ExploreAccessibility.HapticCue.STOPPED, a11y.hapticCues);
        setOrbState(LiveHudOverlayView.OrbState.IDLE, "Mic & camera off");
        showCaption("Explore paused. Mic, camera, and sensors are off.", true);
    }

    private void setOrbState(LiveHudOverlayView.OrbState state, String label) {
        currentOrbState = state; mainHandler.removeCallbacks(thinkingWatchdog);
        if (state == LiveHudOverlayView.OrbState.THINKING) mainHandler.postDelayed(thinkingWatchdog, (cameraOn || screenShareOn) ? 46_000L : 20_000L);
        hud.orbView.setOrbState(state); hud.stateBadge.setText(label == null ? "" : label);
        if (bargeInMonitor != null) {
            if (state == LiveHudOverlayView.OrbState.SPEAKING && callActive && !micMuted && !a11y.muteSpokenTts) bargeInMonitor.start(this::onUserVoiceBargeIn);
            else bargeInMonitor.stop();
        }
        hud.listenBtn.setText(switch (state) {
            case LISTENING -> "Listening..."; case SPEAKING -> "Interrupt"; case THINKING -> "Thinking...";
            default -> callActive ? (micMuted ? "Unmute" : "Mute") : "Talk";
        });
    }

    private void updateKeepScreenOn() {
        if (callActive || cameraOn || arModeOn || screenShareOn) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    private int getCurrentDisplayRotation() {
        try {
            if (hud.cameraPreview.getDisplay() != null) return hud.cameraPreview.getDisplay().getRotation();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R && getDisplay() != null) return getDisplay().getRotation();
        } catch (Throwable ignored) {}
        return android.view.Surface.ROTATION_0;
    }

    @Override public void onConfigurationChanged(@NonNull Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        hud.applyResponsiveOrbSize(newConfig, spatialTelemetry, useFrontCamera);
        int rot = getCurrentDisplayRotation();
        cameraCtl.updateTargetRotation(rot);
        if (gyroEngine != null) gyroEngine.updateDisplayRotation(rot);
    }

    @Override public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != PERM_REQ) return;
        boolean mic = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
        boolean cam = ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
        PendingAction act = pendingAction; pendingAction = PendingAction.NONE;
        switch (act) {
            case START_LIVE_CAMERA_AND_VOICE -> { if (cam) launchLiveCameraSession(mic && !a11y.muteSpokenTts); }
            case START_AR_SPACE -> { if (cam) startArSpaceAndVoice(mic && !a11y.muteSpokenTts); }
            case START_VOICE_ONLY -> { if (mic) beginContinuousVoiceSession(); }
            case START_HIZOE -> { if (mic) { hiZoeWakeMode = true; micMuted = false; callActive = true; scheduleListeningRearm(150L); } }
            case START_CAMERA_ONLY -> { if (cam) startCamera(); }
            case START_SPATIAL_FIELD -> activateSpatialFieldNow();
            case SCREENSHARE -> launchScreenCaptureConsent();
            default -> {}
        }
    }

    @Override protected void onResume() {
        super.onResume();
        unifiedSettings = ZoeUnifiedSettings.load(this);
        a11y = ExploreAccessibility.load(this);
        webOn = unifiedSettings.webGroundingEnabled;
        useNativeVoice = unifiedSettings.useNativeVoice;
        claraCheckEnabled = unifiedSettings.claraSafetyEnabled;
        activeSisterKey = brain.getSelectedSisterKey();
        ttsPipeline.setKokoroEnabled(!useNativeVoice);
        Ui.setComfortMotionReduced(unifiedSettings.reduceMotion);
        if (hardwareProfile != null) {
            visionStream.configureAdaptiveInterval(
                    unifiedSettings.resolveVisionIntervalMs(hardwareProfile.targetVisionFrameIntervalMs));
        }
        if (arSurfaceView != null && arModeOn && useHeavyArCore6Dof) {
            arSurfaceView.onResume();
        }
        syncGyroscopeState();
        executor.execute(() -> {
            bridge.probe(this, studioClient);
            if ((cameraOn || screenShareOn) && !geminiLiveClient.isConnected()) {
                bridge.connectGeminiWs(this, geminiLiveClient, activeSisterKey, this,
                        () -> runOnUiThread(() -> { if (isAlive()) stopAudioOnly(); }));
            }
            runOnUiThread(() -> { if (isAlive()) refreshVisualAndDrawerState(); });
        });
    }

    @Override protected void onPause() {
        if (gyroEngine != null) gyroEngine.stop();
        visionStream.setGyroMotionFast(false);
        if (arSurfaceView != null && arModeOn && useHeavyArCore6Dof) {
            arSurfaceView.onPause();
        }
        super.onPause();
    }

    @Override protected void onStop() {
        super.onStop();
        boolean preserve = LiveSessionLogic.shouldPreserveSessionOnStop(
                isFinishing(), screenShareOn, pendingAction != PendingAction.NONE);
        if (!preserve && (callActive || cameraOn || arModeOn || spatialFieldOn || screenShareOn)) {
            stopLiveCall();
        }
    }

    @Override protected void onDestroy() {
        ZoeScreenCaptureService.setCaptureListener(null);
        if (screenShareOn || ZoeScreenCaptureService.isRunning()) {
            ZoeScreenCaptureService.stopCapture(this);
        }
        mainHandler.removeCallbacksAndMessages(null); curiosityHelper.clear(); hud.clearFrozenFrame();
        callActive = false; screenShareOn = false; activeTurnId.incrementAndGet();
        stopAudioOnly(); if (arModeOn) stopArSpace(); stopCamera();
        if (gyroEngine != null) gyroEngine.stop();
        framePool.release(); ttsPipeline.setCommunicationMode(false); ttsPipeline.shutdown(); ttsBridge.shutdown();
        if (bargeInMonitor != null) bargeInMonitor.stop();
        if (deviceAi != null) { deviceAi.close(); deviceAi = null; }
        if (nativeVoice != null) { nativeVoice.setCommunicationMode(false); nativeVoice.close(); }
        if (audioManager != null) { try { audioManager.setMode(AudioManager.MODE_NORMAL); } catch (Exception ignored) {} }
        bridge.geminiLiveActive = false; geminiLiveClient.close(); localLlm.close();
        cameraAnalysisExecutor.shutdownNow(); executor.shutdownNow(); super.onDestroy();
    }
}
