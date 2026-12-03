package research.zoetic.zoe;

import android.animation.ValueAnimator;
import android.content.Context;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.media.AudioAttributes;
import android.media.audiofx.AcousticEchoCanceler;
import android.media.audiofx.NoiseSuppressor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.text.InputType;
import android.text.TextUtils;
import android.util.Size;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.animation.LinearInterpolator;
import android.view.inputmethod.EditorInfo;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.annotation.OptIn;
import androidx.camera.camera2.interop.Camera2Interop;
import androidx.camera.camera2.interop.ExperimentalCamera2Interop;
import androidx.camera.core.Camera;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.FocusMeteringAction;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.MeteringPoint;
import androidx.camera.core.Preview;
import androidx.camera.core.resolutionselector.AspectRatioStrategy;
import androidx.camera.core.resolutionselector.ResolutionSelector;
import androidx.camera.core.resolutionselector.ResolutionStrategy;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import androidx.core.content.ContextCompat;
import androidx.core.widget.TextViewCompat;
import androidx.lifecycle.LifecycleOwner;

import com.google.common.util.concurrent.ListenableFuture;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Modular Full-Bleed Live Guided Vision HUD (v1.0.0).
 *
 * Builds:
 *   - Edge-to-edge CameraX PreviewView + ZoeObservationBoxView + ZoeSpatialOverlayView + ARCore host
 *   - Top floating chrome with R.id.live_state_badge, liveHudPill, Photo/Gallery/Teach quick buttons
 *   - Floating compact 9-Sister + Clara switcher (R.id.live_sister_switcher_bar) over live video
 *   - Persistent 6-button bottom call dock (Camera, Talk/Mute, Pause Sight, Flip, Focus/AR, End)
 *   - Collapsible Tools & Accessibility ScrollView sheet (R.id.live_tools_sheet)
 */
final class LiveHudOverlayView extends FrameLayout {

    enum OrbState {
        IDLE,
        LISTENING,
        THINKING,
        SPEAKING
    }

    enum HudAction {
        BACK, RETAKE_OR_RECENTER, HUD_PILL_TAP, TOGGLE_TOOLS,
        QUICK_PHOTO, QUICK_GALLERY, QUICK_TEACH, ORB_TAP,
        DOCK_CAMERA, DOCK_TALK, DOCK_PAUSE_SIGHT, DOCK_FLIP, DOCK_FOCUS, DOCK_SCREENSHARE, DOCK_END,
        SUBMIT_TYPED, TOGGLE_KID_MODE, TOGGLE_FIELD, TOGGLE_AR_ROAM,
        LOOK_NOW, TRIGGER_QUEST, TOGGLE_HI_ZOE, TOGGLE_WEB,
        TOGGLE_TYPE_BAR, TOGGLE_VOICE_ENGINE, TOGGLE_BIG_CAPTIONS, TOGGLE_HAPTICS,
        TOGGLE_SOUND_RADAR, TOGGLE_AUDIO_SONAR, TOGGLE_AR_ENGINE,
        DUAL_CAM_SWEEP, ECHO_PING, MAPS_WALK, GOOGLE_EARTH, SING_ZOE, TOGGLE_CLARA,
        OPEN_CONTROL_DECK, TOGGLE_SHOW_WORLD
    }

    interface Actions {
        void onHudAction(HudAction action);
        void onSelectSister(String sisterKey);
        void onSelectA11yProfile(ExploreAccessibility.Profile profile);
        void onObservationBoxSettled(float leftU, float topV, float rightU, float bottomV, boolean wasTap);
        void onObservationBoxGesture(boolean isLongPress);
        void onSpatialHudUpdate(float distanceMeters, String statusHint);
        void onSpatialArrived(ArExploreBrain.Vec3 worldPos, float distanceMeters, float tapU, float tapV, boolean userTapped);
        void onSpatialGesture(boolean isLongPress);
        default void onCameraPreviewTapped(float x, float y) {}
        default void onShowWorldToggleFocal() {}
        default void onOpenBodyPresenceFull() {}
    }

    interface TeachSubmit {
        void onTeachLabel(String label);
    }

    final ZoeBackdropView idleBackdrop;
    final FrameLayout fullScreenMediaLayer;
    final PreviewView cameraPreview;
    final ImageView frozenFrameView;
    final ZoeObservationBoxView observationBoxView;
    final ZoeSpatialOverlayView spatialOverlayView;
    final ZoeGyroscopeHorizonView gyroHorizonView;
    final FrameLayout arSurfaceHost;
    final FrameLayout showWorldPipContainer;
    private final TextView showWorldFocalBadge;
    private ZoeBodyPresenceWebView showWorldWebView;

    final LinearLayout foregroundRoot;
    final TextView liveHudPill;
    final Button recenterBtn;
    final Button showWorldToggleBtn;
    final Button toolsBtn;
    final Button quickPhotoBtn;
    final Button quickGalleryBtn;
    final Button quickTeachBtn;
    final HorizontalScrollView floatingSisterScroll;
    final List<Button> floatingSisterChips = new ArrayList<>();
    final ScrollView idleCenterHost;
    final View fullScreenSpacer;
    final LiveOrbView orbView;
    final TextView stateBadge;
    final TextView captionView;
    final LinearLayout typeBar;
    final EditText typeInput;
    final Button typeSendBtn;

    // Persistent Bottom Call Dock
    final LinearLayout bottomStack;
    final Button dockCameraBtn;
    final Button listenBtn;
    final Button dockPauseSightBtn;
    final Button dockFlipBtn;
    final Button arToggleBtn;
    final Button dockScreenShareBtn;
    final Button stopBtn;

    // Tools & Accessibility Sheet (ScrollView)
    final FrameLayout toolsBackdrop;
    final ScrollView toolsSheet;
    final Button a11yStandardBtn;
    final Button a11yDeafBtn;
    final Button a11yBlindBtn;
    final Button a11yKidBtn;
    final TextView a11ySummaryView;
    final Button cameraToggleBtn;
    final Button screenShareToggleBtn;
    final Button fieldToggleBtn;
    final Button arRoamBtn;
    final Button lookNowBtn;
    final Button hiZoeToggleBtn;
    final Button webToggleBtn;
    final Button optTypeBarBtn;
    final Button voiceModeBtn;
    final List<Button> sheetSisterChips = new ArrayList<>();
    final Button sheetClaraToggleBtn;
    final Button moreToolsToggleBtn;
    final LinearLayout moreToolsPanel;
    final Button optBigCaptionsBtn;
    final Button optHapticsBtn;
    final Button optSoundRadarBtn;
    final Button optAudioSonarBtn;
    final Button arModeBtn;
    final Button dualCamBtn;
    final Button flipCamSheetBtn;
    final TextView telemetryHudLine;

    private boolean moreToolsExpanded;
    private boolean toolsOpen;
    private boolean showWorldActive;
    private boolean showWorldSafetyRest;
    private boolean showWorldPipPositioned;
    private int showWorldFocalMm = ZoePresenceState.FOCAL_FACE_MM;
    private final Object frozenFrameLock = new Object();
    private Bitmap frozenFocusBitmap;
    private boolean frozenFrameIsPreviewSpace;
    private boolean frozenFrameIsScreenshare;
    private boolean pendingFreezeOnNextFrame;

    LiveHudOverlayView(Context context, Actions actions) {
        super(context);
        setBackgroundColor(Color.parseColor("#0B0A10"));

        // Layer 0: Atmospheric Backdrop
        idleBackdrop = new ZoeBackdropView(context);
        idleBackdrop.setAlpha(0.35f);
        addView(idleBackdrop, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Layer 1: Full-Bleed Edge-to-Edge CameraX + Spatial AR Stage
        fullScreenMediaLayer = new FrameLayout(context);
        fullScreenMediaLayer.setBackgroundColor(Color.BLACK);
        fullScreenMediaLayer.setVisibility(View.GONE);

        cameraPreview = new PreviewView(context);
        cameraPreview.setImplementationMode(PreviewView.ImplementationMode.PERFORMANCE);
        cameraPreview.setScaleType(PreviewView.ScaleType.FILL_CENTER);
        final int touchSlop = ViewConfiguration.get(context).getScaledTouchSlop();
        final float[] downXy = new float[2];
        cameraPreview.setOnTouchListener((v, ev) -> {
            if (ev == null) return false;
            if (ev.getActionMasked() == MotionEvent.ACTION_DOWN) {
                downXy[0] = ev.getX();
                downXy[1] = ev.getY();
                return true;
            }
            if (ev.getActionMasked() == MotionEvent.ACTION_UP) {
                float dx = ev.getX() - downXy[0];
                float dy = ev.getY() - downXy[1];
                if (dx * dx + dy * dy <= touchSlop * touchSlop
                        && (ev.getEventTime() - ev.getDownTime()) < 350L) {
                    actions.onCameraPreviewTapped(ev.getX(), ev.getY());
                    v.performClick();
                }
                return true;
            }
            return false;
        });
        fullScreenMediaLayer.addView(cameraPreview, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        frozenFrameView = new ImageView(context);
        frozenFrameView.setScaleType(ImageView.ScaleType.CENTER_CROP);
        frozenFrameView.setBackgroundColor(Color.BLACK);
        frozenFrameView.setVisibility(View.GONE);
        frozenFrameView.setContentDescription("Frozen still frame for Zoe temporary bounding box");
        fullScreenMediaLayer.addView(frozenFrameView, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        arSurfaceHost = new FrameLayout(context);
        arSurfaceHost.setVisibility(View.GONE);
        fullScreenMediaLayer.addView(arSurfaceHost, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        spatialOverlayView = new ZoeSpatialOverlayView(context, new ZoeSpatialOverlayView.Listener() {
            @Override public void onSpatialHudUpdate(float distanceMeters, String statusHint) {
                actions.onSpatialHudUpdate(distanceMeters, statusHint);
            }
            @Override public void onSpatialArrived(ArExploreBrain.Vec3 worldPos, float distanceMeters,
                                                 float tapU, float tapV, boolean userTapped) {
                actions.onSpatialArrived(worldPos, distanceMeters, tapU, tapV, userTapped);
            }
            @Override public void onZoeGemTapped() { actions.onHudAction(HudAction.ORB_TAP); }
            @Override public void onSpatialDoubleTap() { actions.onSpatialGesture(false); }
            @Override public void onSpatialLongPress() { actions.onSpatialGesture(true); }
        });
        spatialOverlayView.setVisibility(View.GONE);
        spatialOverlayView.setContentDescription("Live camera and Zoe spatial view");
        fullScreenMediaLayer.addView(spatialOverlayView, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        observationBoxView = new ZoeObservationBoxView(context, new ZoeObservationBoxView.Listener() {
            @Override
            public void onObservationBoxSettled(float leftU, float topV, float rightU, float bottomV, boolean wasTap) {
                actions.onObservationBoxSettled(leftU, topV, rightU, bottomV, wasTap);
            }
            @Override public void onZoeEmblemTapped() { actions.onHudAction(HudAction.ORB_TAP); }
            @Override public void onBoxDoubleTap() { actions.onObservationBoxGesture(false); }
            @Override public void onBoxLongPress() { actions.onObservationBoxGesture(true); }
        });
        observationBoxView.setVisibility(View.GONE);
        observationBoxView.setContentDescription("Zoe quiet observation box");
        fullScreenMediaLayer.addView(observationBoxView, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        gyroHorizonView = new ZoeGyroscopeHorizonView(context);
        gyroHorizonView.setVisibility(View.GONE);
        fullScreenMediaLayer.addView(gyroHorizonView, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        View topScrim = new View(context);
        topScrim.setBackground(new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{Color.argb(170, 6, 10, 18), Color.TRANSPARENT}));
        fullScreenMediaLayer.addView(topScrim, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(context, 148), Gravity.TOP));

        View bottomScrim = new View(context);
        bottomScrim.setBackground(new GradientDrawable(
                GradientDrawable.Orientation.BOTTOM_TOP,
                new int[]{Color.argb(200, 6, 10, 18), Color.TRANSPARENT}));
        fullScreenMediaLayer.addView(bottomScrim, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(context, 210), Gravity.BOTTOM));

        // Show-Her-The-World Draggable Transparent Atelier PiP (~136 x 196 dp)
        showWorldPipContainer = new FrameLayout(context);
        showWorldPipContainer.setId(R.id.live_body_pip_container);
        showWorldPipContainer.setVisibility(View.GONE);
        showWorldPipContainer.setBackgroundColor(Color.TRANSPARENT);
        showWorldPipContainer.setClipToOutline(true);
        showWorldPipContainer.setOutlineProvider(new android.view.ViewOutlineProvider() {
            @Override
            public void getOutline(View view, android.graphics.Outline outline) {
                outline.setRoundRect(0, 0, view.getWidth(), view.getHeight(), Ui.dp(context, 18));
            }
        });
        View pipHairlineFrame = new View(context);
        GradientDrawable pipBorder = new GradientDrawable();
        pipBorder.setColor(Color.argb(24, 12, 9, 17));
        pipBorder.setStroke(Ui.strokePx(context, 0.9f), Color.argb(148, 232, 192, 89));
        pipBorder.setCornerRadius(Ui.dp(context, 18));
        pipHairlineFrame.setBackground(pipBorder);
        showWorldPipContainer.addView(pipHairlineFrame, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        showWorldFocalBadge = Ui.text(context, "85 mm", 10f, Color.rgb(250, 243, 245));
        showWorldFocalBadge.setTypeface(Ui.SANS_MEDIUM);
        showWorldFocalBadge.setPadding(Ui.dp(context, 8), Ui.dp(context, 2), Ui.dp(context, 8), Ui.dp(context, 2));
        GradientDrawable badgeBg = new GradientDrawable();
        badgeBg.setColor(Color.argb(165, 17, 7, 14));
        badgeBg.setStroke(Ui.strokePx(context, 0.7f), Color.argb(130, 232, 192, 89));
        badgeBg.setCornerRadius(Ui.dp(context, 10));
        showWorldFocalBadge.setBackground(badgeBg);
        LayoutParams pipBadgeLp = new LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        pipBadgeLp.setMargins(0, 0, 0, Ui.dp(context, 8));
        showWorldPipContainer.addView(showWorldFocalBadge, pipBadgeLp);

        setupShowWorldPipGestures(context, actions, touchSlop);
        LayoutParams pipLp = new LayoutParams(Ui.dp(context, 136), Ui.dp(context, 196), Gravity.TOP | Gravity.START);
        fullScreenMediaLayer.addView(showWorldPipContainer, pipLp);

        addView(fullScreenMediaLayer, new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Layer 2: Foreground Chrome
        foregroundRoot = Ui.vertical(context);
        foregroundRoot.setBackgroundColor(Color.TRANSPARENT);

        // Top Bar: [Back] [Retake]   [liveHudPill]   [Photo][Gallery][Teach][Tools]
        LinearLayout topBar = new LinearLayout(context);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setPadding(Ui.dp(context, 10), Ui.dp(context, 6), Ui.dp(context, 10), Ui.dp(context, 4));

        int iconSize = Ui.dp(context, 40);
        Button backBtn = compactGlassButton(context, "←", v -> actions.onHudAction(HudAction.BACK));
        backBtn.setContentDescription("Go back");
        topBar.addView(backBtn, new LinearLayout.LayoutParams(iconSize, iconSize));

        recenterBtn = compactGlassButton(context, "↻", v -> actions.onHudAction(HudAction.RETAKE_OR_RECENTER));
        recenterBtn.setContentDescription("Take a new still frame");
        recenterBtn.setVisibility(View.GONE);
        LinearLayout.LayoutParams recLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        recLp.setMargins(Ui.dp(context, 4), 0, 0, 0);
        topBar.addView(recenterBtn, recLp);

        liveHudPill = Ui.text(context, "Zoe Live", 13f, Color.WHITE);
        liveHudPill.setTypeface(Ui.SANS_MEDIUM);
        liveHudPill.setGravity(Gravity.CENTER);
        liveHudPill.setMaxLines(1);
        liveHudPill.setEllipsize(TextUtils.TruncateAt.END);
        liveHudPill.setPadding(Ui.dp(context, 12), Ui.dp(context, 7), Ui.dp(context, 12), Ui.dp(context, 7));
        liveHudPill.setBackground(Ui.outlinedPillDrawable(
                context, Color.argb(190, 20, 18, 28), Color.argb(110, 255, 255, 255), Ui.primaryAccent(context), 20));
        liveHudPill.setTextColor(Color.WHITE);
        liveHudPill.setClickable(true);
        liveHudPill.setContentDescription("Live Guided Vision status");
        liveHudPill.setOnClickListener(Ui.withHaptic(v -> actions.onHudAction(HudAction.HUD_PILL_TAP)));
        LinearLayout.LayoutParams hudLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        hudLp.setMargins(Ui.dp(context, 6), 0, Ui.dp(context, 6), 0);
        topBar.addView(liveHudPill, hudLp);

        showWorldToggleBtn = compactGlassButton(context, "3D", v -> actions.onHudAction(HudAction.TOGGLE_SHOW_WORLD));
        showWorldToggleBtn.setId(R.id.live_show_world_toggle);
        showWorldToggleBtn.setTextSize(12.5f);
        showWorldToggleBtn.setContentDescription("Toggle Show Her The World 3D companion");
        LinearLayout.LayoutParams swLp = new LinearLayout.LayoutParams(Ui.dp(context, 38), iconSize);
        swLp.setMargins(0, 0, Ui.dp(context, 4), 0);
        topBar.addView(showWorldToggleBtn, swLp);

        quickPhotoBtn = compactGlassButton(context, "📷", v -> actions.onHudAction(HudAction.QUICK_PHOTO));
        quickPhotoBtn.setId(R.id.live_quick_photo_btn);
        quickPhotoBtn.setTextSize(14f);
        quickPhotoBtn.setContentDescription("Take photo");
        topBar.addView(quickPhotoBtn, new LinearLayout.LayoutParams(iconSize, iconSize));

        quickGalleryBtn = compactGlassButton(context, "🖼", v -> actions.onHudAction(HudAction.QUICK_GALLERY));
        quickGalleryBtn.setId(R.id.live_quick_gallery_btn);
        quickGalleryBtn.setTextSize(14f);
        quickGalleryBtn.setContentDescription("Pick from gallery");
        LinearLayout.LayoutParams galLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        galLp.setMargins(Ui.dp(context, 4), 0, 0, 0);
        topBar.addView(quickGalleryBtn, galLp);

        quickTeachBtn = compactGlassButton(context, "✦", v -> actions.onHudAction(HudAction.QUICK_TEACH));
        quickTeachBtn.setId(R.id.live_quick_teach_btn);
        quickTeachBtn.setTextSize(15f);
        quickTeachBtn.setContentDescription("Teach Zoe current view");
        LinearLayout.LayoutParams teachLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        teachLp.setMargins(Ui.dp(context, 4), 0, 0, 0);
        topBar.addView(quickTeachBtn, teachLp);

        toolsBtn = compactGlassButton(context, "⚙", v -> actions.onHudAction(HudAction.TOGGLE_TOOLS));
        toolsBtn.setId(R.id.live_tools_button);
        toolsBtn.setContentDescription("Open Zoe Explore tools and accessibility settings");
        LinearLayout.LayoutParams toolsLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        toolsLp.setMargins(Ui.dp(context, 4), 0, 0, 0);
        topBar.addView(toolsBtn, toolsLp);

        foregroundRoot.addView(topBar);

        // Always-Visible Compact State Pill (R.id.live_state_badge)
        stateBadge = Ui.text(context, "Tap Zoe to start live camera & voice", 12f, Ui.TEXT);
        stateBadge.setId(R.id.live_state_badge);
        stateBadge.setTypeface(Ui.SANS_MEDIUM);
        stateBadge.setGravity(Gravity.CENTER);
        stateBadge.setPadding(Ui.dp(context, 12), Ui.dp(context, 3), Ui.dp(context, 12), Ui.dp(context, 3));
        stateBadge.setTextColor(Color.WHITE);
        stateBadge.setBackground(Ui.tonalPillDrawable(context, Color.argb(145, 14, 18, 28), Ui.primaryAccent(context), 14));
        LinearLayout.LayoutParams badgeLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        badgeLp.gravity = Gravity.CENTER_HORIZONTAL;
        badgeLp.setMargins(0, 0, 0, Ui.dp(context, 4));
        foregroundRoot.addView(stateBadge, badgeLp);

        // Floating Compact 9-Sister + Clara Switcher (always accessible over live camera stage)
        floatingSisterScroll = new HorizontalScrollView(context);
        floatingSisterScroll.setId(R.id.live_sister_switcher_bar);
        floatingSisterScroll.setHorizontalScrollBarEnabled(false);
        floatingSisterScroll.setPadding(Ui.dp(context, 10), Ui.dp(context, 2), Ui.dp(context, 10), Ui.dp(context, 2));
        LinearLayout sisterRow = new LinearLayout(context);
        sisterRow.setOrientation(LinearLayout.HORIZONTAL);
        sisterRow.setGravity(Gravity.CENTER_VERTICAL);
        for (SisterRegistry.SisterSpec spec : SisterRegistry.allPersonas()) {
            Button chip = sheetPill(context, spec.displayLabel(), v -> actions.onSelectSister(spec.key));
            chip.setId(View.generateViewId());
            chip.setTag(spec.key);
            chip.setTextSize(11f);
            chip.setPadding(Ui.dp(context, 10), Ui.dp(context, 4), Ui.dp(context, 10), Ui.dp(context, 4));
            LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(context, 30));
            slp.setMargins(0, 0, Ui.dp(context, 5), 0);
            sisterRow.addView(chip, slp);
            floatingSisterChips.add(chip);
        }
        floatingSisterScroll.addView(sisterRow);
        foregroundRoot.addView(floatingSisterScroll);

        // Spacer for live camera mode
        fullScreenSpacer = new View(context);
        fullScreenSpacer.setClickable(false);
        fullScreenSpacer.setFocusable(false);
        fullScreenSpacer.setVisibility(View.GONE);
        foregroundRoot.addView(fullScreenSpacer, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Idle Center Orb Host (shown on initial launch when camera & AR are off)
        idleCenterHost = new ScrollView(context);
        idleCenterHost.setFillViewport(true);
        idleCenterHost.setBackgroundColor(Color.TRANSPARENT);
        LinearLayout center = Ui.vertical(context);
        center.setGravity(Gravity.CENTER);
        center.setPadding(Ui.dp(context, 20), Ui.dp(context, 8), Ui.dp(context, 20), Ui.dp(context, 8));

        orbView = new LiveOrbView(context);
        orbView.setId(R.id.live_orb_view);
        orbView.setContentDescription("Zoe. Tap to start live camera and voice.");
        orbView.setClickable(true);
        orbView.setFocusable(true);
        orbView.setOnClickListener(Ui.withHaptic(v -> actions.onHudAction(HudAction.ORB_TAP)));
        center.addView(orbView, new LinearLayout.LayoutParams(Ui.dp(context, 176), Ui.dp(context, 176)));
        idleCenterHost.addView(center);
        foregroundRoot.addView(idleCenterHost, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Bottom Stack: Caption + Type Bar + Persistent Call Dock
        bottomStack = Ui.vertical(context);
        bottomStack.setPadding(Ui.dp(context, 10), Ui.dp(context, 4), Ui.dp(context, 10), Ui.dp(context, 12));
        bottomStack.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            int padBottom = Math.max(0, (b - t) + foregroundRoot.getPaddingBottom());
            observationBoxView.setBottomSafeInsetPx(padBottom);
            clampShowWorldPipBounds();
        });

        captionView = Ui.text(context, "Hi, I'm Zoe. Tap Talk or Camera.", 15f, Color.WHITE);
        captionView.setId(R.id.live_caption_view);
        captionView.setContentDescription("Hi, I'm Zoe. Tap Talk or Camera.");
        captionView.setGravity(Gravity.CENTER);
        captionView.setMaxLines(3);
        captionView.setEllipsize(TextUtils.TruncateAt.END);
        captionView.setPadding(Ui.dp(context, 16), Ui.dp(context, 11), Ui.dp(context, 16), Ui.dp(context, 11));
        captionView.setBackground(Ui.panelBackground(
                context, Color.argb(210, 22, 20, 30), Color.argb(95, 255, 255, 255), 20));
        captionView.setTextColor(Color.WHITE);
        captionView.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout.LayoutParams capLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        capLp.setMargins(0, 0, 0, Ui.dp(context, 10));
        bottomStack.addView(captionView, capLp);

        typeBar = new LinearLayout(context);
        typeBar.setId(R.id.live_type_bar);
        typeBar.setOrientation(LinearLayout.HORIZONTAL);
        typeBar.setGravity(Gravity.CENTER_VERTICAL);
        typeBar.setVisibility(View.GONE);
        typeInput = Ui.input(context, "", "Type to Zoe...");
        typeInput.setId(R.id.live_type_input);
        typeInput.setImeOptions(EditorInfo.IME_ACTION_SEND);
        typeInput.setSingleLine(true);
        typeInput.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                actions.onHudAction(HudAction.SUBMIT_TYPED);
                return true;
            }
            return false;
        });
        typeSendBtn = Ui.primaryButton(context, "Send", Ui.COBALT, v -> actions.onHudAction(HudAction.SUBMIT_TYPED));
        typeSendBtn.setId(R.id.live_type_send);
        typeSendBtn.setMinWidth(0);
        typeSendBtn.setMinimumWidth(0);
        typeSendBtn.setPadding(Ui.dp(context, 16), Ui.dp(context, 10), Ui.dp(context, 16), Ui.dp(context, 10));
        LinearLayout.LayoutParams tiLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        tiLp.setMargins(0, 0, Ui.dp(context, 8), 0);
        typeBar.addView(typeInput, tiLp);
        typeBar.addView(typeSendBtn, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams tbLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        tbLp.setMargins(0, 0, 0, Ui.dp(context, 8));
        bottomStack.addView(typeBar, tbLp);

        // Persistent Frosted 7-Button Floating Call Dock: [Cam] [Talk] [Pause] [Flip] [Focus] [Screen] [End]
        LinearLayout dock = new LinearLayout(context);
        dock.setOrientation(LinearLayout.HORIZONTAL);
        dock.setGravity(Gravity.CENTER_VERTICAL);
        dock.setPadding(Ui.dp(context, 4), Ui.dp(context, 6), Ui.dp(context, 4), Ui.dp(context, 6));
        dock.setBackground(Ui.panelBackground(
                context, Color.argb(215, 20, 18, 28), Color.argb(90, 255, 255, 255), 28));

        dockCameraBtn = dockButton(context, "Cam", "Toggle live camera", Ui.GREEN, v -> actions.onHudAction(HudAction.DOCK_CAMERA));
        dockCameraBtn.setId(R.id.live_dock_camera_btn);

        listenBtn = Ui.primaryButton(context, "Talk", Ui.COBALT, v -> actions.onHudAction(HudAction.DOCK_TALK));
        listenBtn.setId(R.id.live_talk_button);
        listenBtn.setContentDescription("Talk to Zoe or mute");
        listenBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
        listenBtn.setMaxLines(1);
        listenBtn.setMinWidth(0);
        listenBtn.setMinimumWidth(0);
        listenBtn.setPadding(Ui.dp(context, 2), 0, Ui.dp(context, 2), 0);
        TextViewCompat.setAutoSizeTextTypeUniformWithConfiguration(
                listenBtn, 8, 12, 1, TypedValue.COMPLEX_UNIT_SP);

        dockPauseSightBtn = dockButton(context, "Pause", "Pause or resume live camera sight", Ui.GOLD, v -> actions.onHudAction(HudAction.DOCK_PAUSE_SIGHT));
        dockPauseSightBtn.setId(R.id.live_dock_pause_sight_btn);

        dockFlipBtn = dockButton(context, "Flip", "Flip front and rear camera", Ui.CYAN, v -> actions.onHudAction(HudAction.DOCK_FLIP));
        dockFlipBtn.setId(R.id.live_dock_flip_btn);

        arToggleBtn = dockButton(context, "Focus", "Toggle Zoe observation box and spatial AR", Ui.RUBY, v -> actions.onHudAction(HudAction.DOCK_FOCUS));
        arToggleBtn.setId(R.id.live_ar_toggle);
        Drawable gemIcon = ContextCompat.getDrawable(context, R.drawable.zoe_launcher_portrait_fg);
        if (gemIcon != null) {
            int iconPx = Ui.dp(context, 12);
            gemIcon.setBounds(0, 0, iconPx, iconPx);
            arToggleBtn.setCompoundDrawablesRelative(gemIcon, null, null, null);
            arToggleBtn.setCompoundDrawablePadding(Ui.dp(context, 1));
        }

        dockScreenShareBtn = dockButton(context, "Screen", "Share screen with Zoe", Ui.CYAN, v -> actions.onHudAction(HudAction.DOCK_SCREENSHARE));
        dockScreenShareBtn.setId(View.generateViewId());

        stopBtn = dockButton(context, "End", "Stop camera, microphone, and all sensors", Ui.RUBY, v -> actions.onHudAction(HudAction.DOCK_END));
        stopBtn.setId(R.id.live_stop_button);

        Button[] dockBtns = {dockCameraBtn, listenBtn, dockPauseSightBtn, dockFlipBtn, arToggleBtn, dockScreenShareBtn, stopBtn};
        float[] dockWeights = {0.96f, 1.15f, 0.98f, 0.80f, 1.15f, 1.04f, 0.78f};
        for (int i = 0; i < dockBtns.length; i++) {
            LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(0, Ui.dp(context, 48), dockWeights[i]);
            if (i < dockBtns.length - 1) {
                dlp.setMargins(0, 0, Ui.dp(context, 2), 0);
            }
            dock.addView(dockBtns[i], dlp);
        }
        bottomStack.addView(dock);
        foregroundRoot.addView(bottomStack);
        addView(foregroundRoot, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Layer 3: Slide-Up Tools & Accessibility Sheet (R.id.live_tools_sheet ScrollView)
        toolsBackdrop = new FrameLayout(context);
        toolsBackdrop.setBackgroundColor(Color.argb(150, 4, 7, 14));
        toolsBackdrop.setVisibility(View.GONE);
        toolsBackdrop.setClickable(true);
        toolsBackdrop.setOnClickListener(v -> actions.onHudAction(HudAction.TOGGLE_TOOLS));

        toolsSheet = new ScrollView(context);
        toolsSheet.setId(R.id.live_tools_sheet);
        toolsSheet.setBackground(Ui.tonalPillDrawable(context, Color.argb(246, 16, 20, 30), Ui.primaryAccent(context), 26));
        toolsSheet.setClickable(true);

        LinearLayout inner = Ui.vertical(context);
        inner.setPadding(Ui.dp(context, 18), Ui.dp(context, 16), Ui.dp(context, 18), Ui.dp(context, 22));

        LinearLayout sheetHdr = new LinearLayout(context);
        sheetHdr.setOrientation(LinearLayout.HORIZONTAL);
        sheetHdr.setGravity(Gravity.CENTER_VERTICAL);
        TextView sheetTitle = Ui.text(context, "Explore & Accessibility", 16.5f, Ui.TEXT);
        sheetTitle.setTextColor(Color.WHITE);
        sheetTitle.setTypeface(Ui.SANS_MEDIUM);
        sheetHdr.addView(sheetTitle, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button deckBtn = compactGlassButton(context, "OS Deck", v -> actions.onHudAction(HudAction.OPEN_CONTROL_DECK));
        deckBtn.setPadding(Ui.dp(context, 12), 0, Ui.dp(context, 12), 0);
        LinearLayout.LayoutParams deckBtnLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(context, 36));
        deckBtnLp.setMargins(0, 0, Ui.dp(context, 6), 0);
        sheetHdr.addView(deckBtn, deckBtnLp);
        Button doneBtn = compactGlassButton(context, "Done", v -> actions.onHudAction(HudAction.TOGGLE_TOOLS));
        doneBtn.setPadding(Ui.dp(context, 16), 0, Ui.dp(context, 16), 0);
        sheetHdr.addView(doneBtn, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(context, 36)));
        inner.addView(sheetHdr);

        inner.addView(sheetSectionLabel(context, "Accessibility Mode"));
        LinearLayout profRow1 = new LinearLayout(context);
        profRow1.setOrientation(LinearLayout.HORIZONTAL);
        a11yStandardBtn = sheetPill(context, "Standard", v -> actions.onSelectA11yProfile(ExploreAccessibility.Profile.STANDARD));
        a11yStandardBtn.setId(R.id.live_a11y_standard);
        a11yDeafBtn = sheetPill(context, "Deaf / HoH", v -> actions.onSelectA11yProfile(ExploreAccessibility.Profile.DEAF_HOH));
        a11yDeafBtn.setId(R.id.live_a11y_deaf);
        addEvenRow(context, profRow1, a11yStandardBtn, a11yDeafBtn);
        inner.addView(profRow1);

        LinearLayout profRow2 = new LinearLayout(context);
        profRow2.setOrientation(LinearLayout.HORIZONTAL);
        a11yBlindBtn = sheetPill(context, "Blind / Audio", v -> actions.onSelectA11yProfile(ExploreAccessibility.Profile.BLIND_LOW_VISION));
        a11yBlindBtn.setId(R.id.live_a11y_blind);
        a11yKidBtn = sheetPill(context, "Kid Mode: Off", v -> actions.onHudAction(HudAction.TOGGLE_KID_MODE));
        a11yKidBtn.setId(R.id.live_a11y_kid);
        addEvenRow(context, profRow2, a11yBlindBtn, a11yKidBtn);
        inner.addView(profRow2);

        a11ySummaryView = Ui.text(context, "", 12f, Ui.TEXT);
        a11ySummaryView.setTextColor(Color.rgb(190, 218, 244));
        a11ySummaryView.setPadding(Ui.dp(context, 4), Ui.dp(context, 4), Ui.dp(context, 4), Ui.dp(context, 4));
        inner.addView(a11ySummaryView);

        inner.addView(sheetSectionLabel(context, "Camera & AR"));
        LinearLayout expRow1 = new LinearLayout(context);
        expRow1.setOrientation(LinearLayout.HORIZONTAL);
        cameraToggleBtn = sheetPill(context, "Camera: Off", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.DOCK_CAMERA);
        });
        cameraToggleBtn.setId(R.id.live_camera_toggle);
        fieldToggleBtn = sheetPill(context, "Field: Off", v -> actions.onHudAction(HudAction.TOGGLE_FIELD));
        fieldToggleBtn.setId(R.id.live_field_toggle);
        addEvenRow(context, expRow1, cameraToggleBtn, fieldToggleBtn);
        inner.addView(expRow1);

        LinearLayout expRow1b = new LinearLayout(context);
        expRow1b.setOrientation(LinearLayout.HORIZONTAL);
        screenShareToggleBtn = sheetPill(context, "Screenshare: Off", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.DOCK_SCREENSHARE);
        });
        screenShareToggleBtn.setId(View.generateViewId());
        arRoamBtn = sheetPill(context, "Glide: On", v -> actions.onHudAction(HudAction.TOGGLE_AR_ROAM));
        arRoamBtn.setId(R.id.live_ar_roam_toggle);
        addEvenRow(context, expRow1b, screenShareToggleBtn, arRoamBtn);
        inner.addView(expRow1b);

        LinearLayout expRow2 = new LinearLayout(context);
        expRow2.setOrientation(LinearLayout.HORIZONTAL);
        lookNowBtn = sheetPill(context, "Look Now", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.LOOK_NOW);
        });
        lookNowBtn.setId(R.id.live_look_button);
        Button questBtn = sheetPill(context, "Quest", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.TRIGGER_QUEST);
        });
        addEvenRow(context, expRow2, lookNowBtn, questBtn);
        inner.addView(expRow2);

        LinearLayout expRow3 = new LinearLayout(context);
        expRow3.setOrientation(LinearLayout.HORIZONTAL);
        Button learnSpotBtn = sheetPill(context, "Learn This", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.QUICK_TEACH);
        });
        addEvenRow(context, expRow3, learnSpotBtn);
        inner.addView(expRow3);

        inner.addView(sheetSectionLabel(context, "Voice & Input"));
        LinearLayout voiceRow1 = new LinearLayout(context);
        voiceRow1.setOrientation(LinearLayout.HORIZONTAL);
        hiZoeToggleBtn = sheetPill(context, "Hi Zoe: Off", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.TOGGLE_HI_ZOE);
        });
        hiZoeToggleBtn.setId(R.id.live_hizoe_toggle);
        webToggleBtn = sheetPill(context, "Web: Off", v -> actions.onHudAction(HudAction.TOGGLE_WEB));
        webToggleBtn.setId(R.id.live_web_toggle);
        addEvenRow(context, voiceRow1, hiZoeToggleBtn, webToggleBtn);
        inner.addView(voiceRow1);

        LinearLayout voiceRow2 = new LinearLayout(context);
        voiceRow2.setOrientation(LinearLayout.HORIZONTAL);
        optTypeBarBtn = sheetPill(context, "Type Bar", v -> actions.onHudAction(HudAction.TOGGLE_TYPE_BAR));
        voiceModeBtn = sheetPill(context, "Voice: OS", v -> actions.onHudAction(HudAction.TOGGLE_VOICE_ENGINE));
        voiceModeBtn.setId(R.id.live_voice_toggle);
        addEvenRow(context, voiceRow2, optTypeBarBtn, voiceModeBtn);
        inner.addView(voiceRow2);

        inner.addView(sheetSectionLabel(context, "Sisters & Clara"));
        HorizontalScrollView sheetSisterScroll = new HorizontalScrollView(context);
        sheetSisterScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout sheetSisterRow = new LinearLayout(context);
        sheetSisterRow.setOrientation(LinearLayout.HORIZONTAL);
        for (SisterRegistry.SisterSpec spec : SisterRegistry.allPersonas()) {
            Button chip = sheetPill(context, spec.displayLabel(), v -> actions.onSelectSister(spec.key));
            chip.setId(View.generateViewId());
            chip.setTag(spec.key);
            LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, Ui.dp(context, 36));
            slp.setMargins(0, 0, Ui.dp(context, 6), 0);
            sheetSisterRow.addView(chip, slp);
            sheetSisterChips.add(chip);
        }
        sheetSisterScroll.addView(sheetSisterRow);
        LinearLayout.LayoutParams sssLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sssLp.setMargins(0, 0, 0, Ui.dp(context, 6));
        inner.addView(sheetSisterScroll, sssLp);

        sheetClaraToggleBtn = sheetPill(context, "Clara Check: Off", v -> actions.onHudAction(HudAction.TOGGLE_CLARA));
        LinearLayout.LayoutParams claraBtnLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(context, 38));
        claraBtnLp.setMargins(0, 0, 0, Ui.dp(context, 4));
        inner.addView(sheetClaraToggleBtn, claraBtnLp);

        moreToolsPanel = Ui.vertical(context);
        moreToolsPanel.setVisibility(View.GONE);
        moreToolsToggleBtn = sheetPill(context, "More Tools & Sensors ▾", v -> {
            moreToolsExpanded = !moreToolsExpanded;
            moreToolsPanel.setVisibility(moreToolsExpanded ? View.VISIBLE : View.GONE);
            ((Button) v).setText(moreToolsExpanded ? "Hide Extra Tools ▴" : "More Tools & Sensors ▾");
        });
        LinearLayout.LayoutParams moreBtnLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(context, 40));
        moreBtnLp.setMargins(0, Ui.dp(context, 8), 0, Ui.dp(context, 6));
        inner.addView(moreToolsToggleBtn, moreBtnLp);

        LinearLayout advA11yRow1 = new LinearLayout(context);
        advA11yRow1.setOrientation(LinearLayout.HORIZONTAL);
        optBigCaptionsBtn = sheetPill(context, "Big Captions", v -> actions.onHudAction(HudAction.TOGGLE_BIG_CAPTIONS));
        optHapticsBtn = sheetPill(context, "Haptics", v -> actions.onHudAction(HudAction.TOGGLE_HAPTICS));
        addEvenRow(context, advA11yRow1, optBigCaptionsBtn, optHapticsBtn);
        moreToolsPanel.addView(advA11yRow1);

        LinearLayout advA11yRow2 = new LinearLayout(context);
        advA11yRow2.setOrientation(LinearLayout.HORIZONTAL);
        optSoundRadarBtn = sheetPill(context, "Sound Radar", v -> actions.onHudAction(HudAction.TOGGLE_SOUND_RADAR));
        optAudioSonarBtn = sheetPill(context, "Audio Sonar", v -> actions.onHudAction(HudAction.TOGGLE_AUDIO_SONAR));
        addEvenRow(context, advA11yRow2, optSoundRadarBtn, optAudioSonarBtn);
        moreToolsPanel.addView(advA11yRow2);

        LinearLayout advSensorRow1 = new LinearLayout(context);
        advSensorRow1.setOrientation(LinearLayout.HORIZONTAL);
        arModeBtn = sheetPill(context, "Engine: Gyro 60", v -> actions.onHudAction(HudAction.TOGGLE_AR_ENGINE));
        arModeBtn.setId(R.id.live_ar_mode_toggle);
        dualCamBtn = sheetPill(context, "Dual-Cam Sweep", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.DUAL_CAM_SWEEP);
        });
        dualCamBtn.setId(R.id.live_dual_cam_btn);
        addEvenRow(context, advSensorRow1, arModeBtn, dualCamBtn);
        moreToolsPanel.addView(advSensorRow1);

        LinearLayout advSensorRow2 = new LinearLayout(context);
        advSensorRow2.setOrientation(LinearLayout.HORIZONTAL);
        Button echoBtn = sheetPill(context, "echo ping", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.ECHO_PING);
        });
        Button mapsWalkBtn = sheetPill(context, "maps live walk", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.MAPS_WALK);
        });
        addEvenRow(context, advSensorRow2, echoBtn, mapsWalkBtn);
        moreToolsPanel.addView(advSensorRow2);

        LinearLayout advSensorRow3 = new LinearLayout(context);
        advSensorRow3.setOrientation(LinearLayout.HORIZONTAL);
        flipCamSheetBtn = sheetPill(context, "Flip Camera", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.DOCK_FLIP);
        });
        flipCamSheetBtn.setId(R.id.live_flip_camera);
        Button singBtn = sheetPill(context, "sing zoe", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.SING_ZOE);
        });
        addEvenRow(context, advSensorRow3, flipCamSheetBtn, singBtn);
        moreToolsPanel.addView(advSensorRow3);

        Button earthBtn = sheetPill(context, "google earth", v -> {
            actions.onHudAction(HudAction.TOGGLE_TOOLS);
            actions.onHudAction(HudAction.GOOGLE_EARTH);
        });
        moreToolsPanel.addView(earthBtn, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Ui.dp(context, 40)));

        telemetryHudLine = Ui.text(context, "Spatial field idle · Local-only, zero PII", 11.5f, Ui.TEXT);
        telemetryHudLine.setId(R.id.live_telemetry_hud);
        telemetryHudLine.setTextColor(Color.rgb(168, 224, 248));
        telemetryHudLine.setPadding(Ui.dp(context, 10), Ui.dp(context, 8), Ui.dp(context, 10), Ui.dp(context, 8));
        telemetryHudLine.setBackground(Ui.tonalPillDrawable(context, Color.argb(140, 8, 12, 22), Ui.CYAN, 14));
        LinearLayout.LayoutParams telLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        telLp.setMargins(0, Ui.dp(context, 4), 0, Ui.dp(context, 4));
        moreToolsPanel.addView(telemetryHudLine, telLp);

        inner.addView(moreToolsPanel);
        toolsSheet.addView(inner);

        LayoutParams sheetLp = new LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM);
        int margin = Ui.dp(context, 10);
        sheetLp.setMargins(margin, Ui.dp(context, 76), margin, margin);
        toolsBackdrop.addView(toolsSheet, sheetLp);
        addView(toolsBackdrop, new LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private static Button dockButton(
            Context ctx, String label, String desc, int accentRes, OnClickListener listener) {
        Button b = new Button(ctx);
        b.setText(label);
        b.setContentDescription(desc);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setAllCaps(false);
        b.setMaxLines(1);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setMinHeight(Ui.dp(ctx, 48));
        b.setMinimumHeight(Ui.dp(ctx, 48));
        b.setPadding(Ui.dp(ctx, 2), 0, Ui.dp(ctx, 2), 0);
        TextViewCompat.setAutoSizeTextTypeUniformWithConfiguration(
                b, 8, 12, 1, TypedValue.COMPLEX_UNIT_SP);
        b.setTextColor(Color.WHITE);
        b.setBackground(Ui.tonalPillDrawable(ctx, Color.argb(185, 20, 24, 36), Ui.resolveColor(ctx, accentRes), 20));
        b.setStateListAnimator(null);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private static Button compactGlassButton(Context ctx, String label, OnClickListener listener) {
        Button b = new Button(ctx);
        b.setText(label);
        b.setTextSize(14f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setAllCaps(false);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setMinHeight(0);
        b.setMinimumHeight(0);
        b.setPadding(0, 0, 0, 0);
        b.setTextColor(Color.WHITE);
        b.setBackground(Ui.tonalPillDrawable(ctx, Color.argb(175, 14, 18, 28), Ui.primaryAccent(ctx), 20));
        b.setStateListAnimator(null);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private static Button sheetPill(Context ctx, String label, OnClickListener listener) {
        Button b = new Button(ctx);
        b.setText(label);
        b.setTextSize(12f);
        b.setTypeface(Ui.SANS_MEDIUM);
        b.setAllCaps(false);
        b.setMaxLines(1);
        b.setEllipsize(TextUtils.TruncateAt.END);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setMinHeight(0);
        b.setMinimumHeight(0);
        b.setPadding(Ui.dp(ctx, 10), Ui.dp(ctx, 8), Ui.dp(ctx, 10), Ui.dp(ctx, 8));
        b.setTextColor(Color.rgb(220, 232, 246));
        b.setBackground(Ui.tonalPillDrawable(ctx, Color.argb(190, 26, 32, 46), Ui.primaryAccent(ctx), 16));
        b.setStateListAnimator(null);
        b.setOnClickListener(Ui.withHaptic(listener));
        return b;
    }

    private static TextView sheetSectionLabel(Context ctx, String text) {
        TextView tv = Ui.text(ctx, text, 11.5f, Ui.TEXT);
        tv.setTextColor(Color.rgb(142, 184, 232));
        tv.setTypeface(Ui.SANS_MEDIUM);
        tv.setPadding(Ui.dp(ctx, 4), Ui.dp(ctx, 12), Ui.dp(ctx, 4), Ui.dp(ctx, 6));
        return tv;
    }

    private static void addEvenRow(Context ctx, LinearLayout row, Button... buttons) {
        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rowLp.setMargins(0, 0, 0, Ui.dp(ctx, 6));
        row.setLayoutParams(rowLp);
        for (int i = 0; i < buttons.length; i++) {
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, Ui.dp(ctx, 42), 1f);
            if (i < buttons.length - 1) lp.setMargins(0, 0, Ui.dp(ctx, 6), 0);
            row.addView(buttons[i], lp);
        }
    }

    void styleSisterControls(String activeSisterKey, boolean claraCheckEnabled) {
        for (Button chip : floatingSisterChips) styleSisterChipButton(chip, activeSisterKey);
        for (Button chip : sheetSisterChips) styleSisterChipButton(chip, activeSisterKey);
        sheetClaraToggleBtn.setText(claraCheckEnabled ? "Clara Check: On" : "Clara Check: Off");
        styleSheetToggle(sheetClaraToggleBtn, claraCheckEnabled, Ui.CYAN);
    }

    private void styleSisterChipButton(Button chip, String activeSisterKey) {
        String key = String.valueOf(chip.getTag());
        SisterRegistry.SisterSpec spec = SisterRegistry.resolveOrDefault(key);
        boolean selected = spec.key.equals(activeSisterKey);
        if (selected) {
            int fill = spec.accentColorInt;
            int ink = Color.luminance(fill) > 0.62f ? Color.rgb(12, 16, 22) : Color.WHITE;
            chip.setTextColor(ink);
            chip.setBackground(Ui.tonalPillDrawable(getContext(), fill, fill, 16));
        } else {
            chip.setTextColor(Color.rgb(214, 226, 242));
            chip.setBackground(Ui.tonalPillDrawable(getContext(), Color.argb(185, 22, 28, 42), spec.accentColorInt, 16));
        }
    }

    void styleSheetToggle(Button btn, boolean active, int accentRes) {
        if (btn == null) return;
        if (active) {
            int accent = Ui.resolveColor(getContext(), accentRes);
            btn.setTextColor(Color.rgb(12, 16, 22));
            btn.setBackground(Ui.tonalPillDrawable(getContext(), accent, accent, 16));
        } else {
            btn.setTextColor(Color.rgb(214, 226, 242));
            btn.setBackground(Ui.tonalPillDrawable(getContext(), Color.argb(190, 26, 32, 46), Ui.primaryAccent(getContext()), 16));
        }
    }

    static final class LiveOrbView extends View {
        private final Bitmap zoeGemBitmap;
        private final Paint haloPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint gemBitmapPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private final RectF gemDst = new RectF();
        private final Matrix haloMatrix = new Matrix();
        private final RadialGradient[] moodHaloShaders = new RadialGradient[4];
        private int lastHaloIdx = -1;
        private int customHaloColor = -1;
        private RadialGradient customHaloShader;
        private final ValueAnimator animator;
        private float phase;
        private float targetLevel;
        private float smoothLevel;
        private boolean speakingPulse;
        private OrbState state = OrbState.IDLE;
        private int accentColorOverride;

        LiveOrbView(Context context) {
            super(context);
            zoeGemBitmap = ZoeSpatialOverlayView.renderZoeGemBitmap(context, 320);
            int[] baseColors = {
                    Color.rgb(236, 84, 118),
                    Color.rgb(88, 228, 182),
                    Color.rgb(252, 206, 112),
                    Color.rgb(248, 96, 134)
            };
            for (int i = 0; i < baseColors.length; i++) {
                moodHaloShaders[i] = createUnitHaloShader(baseColors[i]);
            }
            animator = ValueAnimator.ofFloat(0f, 1f);
            animator.setDuration(4200L);
            animator.setRepeatCount(ValueAnimator.INFINITE);
            animator.setInterpolator(new LinearInterpolator());
            animator.addUpdateListener(a -> {
                phase = (float) a.getAnimatedValue();
                float desired = speakingPulse
                        ? (0.35f + 0.25f * (float) Math.abs(Math.sin(phase * Math.PI * 8.0)))
                        : targetLevel;
                smoothLevel += (desired - smoothLevel) * 0.22f;
                invalidate();
            });
            animator.start();
        }

        private static RadialGradient createUnitHaloShader(int glowColor) {
            return new RadialGradient(0f, 0f, 1f,
                    new int[]{
                            Color.argb(145, Color.red(glowColor), Color.green(glowColor), Color.blue(glowColor)),
                            Color.argb(52, Color.red(glowColor), Color.green(glowColor), Color.blue(glowColor)),
                            Color.TRANSPARENT},
                    new float[]{0.18f, 0.56f, 1.0f}, Shader.TileMode.CLAMP);
        }

        void setAccentColorOverride(int color) {
            this.accentColorOverride = color;
            this.lastHaloIdx = -1;
            if (color != 0 && customHaloColor != color) {
                customHaloColor = color;
                customHaloShader = createUnitHaloShader(color);
            }
            invalidate();
        }

        void setAnimationRunning(boolean running) {
            if (running) {
                if (animator.isPaused()) animator.resume();
                else if (!animator.isStarted()) animator.start();
            } else if (animator.isRunning()) {
                animator.pause();
            }
        }

        void setOrbState(OrbState next) {
            this.state = next == null ? OrbState.IDLE : next;
            invalidate();
        }

        void setAudioLevel(float level) {
            this.targetLevel = Math.max(0f, Math.min(1f, level));
        }

        void setSpeakingPulse(boolean active) {
            this.speakingPulse = active;
        }

        @Override
        protected void onDetachedFromWindow() {
            super.onDetachedFromWindow();
            animator.cancel();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            float cx = getWidth() / 2f;
            float cy = getHeight() / 2f;
            float maxR = Math.min(cx, cy) * 0.92f;
            if (maxR <= 0f) return;
            float breathe = (float) Math.sin(phase * Math.PI * 2.0);
            int idx = switch (state) {
                case LISTENING -> 1;
                case THINKING -> 2;
                case SPEAKING -> 3;
                default -> 0;
            };
            RadialGradient shader;
            int cacheKey;
            if (accentColorOverride != 0 && (state == OrbState.IDLE || state == OrbState.SPEAKING) && customHaloShader != null) {
                shader = customHaloShader;
                cacheKey = 100 + idx;
            } else {
                shader = moodHaloShaders[idx];
                cacheKey = idx;
            }
            haloMatrix.setScale(maxR, maxR);
            haloMatrix.postTranslate(cx, cy);
            shader.setLocalMatrix(haloMatrix);
            if (lastHaloIdx != cacheKey) {
                lastHaloIdx = cacheKey;
                haloPaint.setShader(shader);
            }
            canvas.drawCircle(cx, cy, maxR * (0.88f + 0.04f * breathe + 0.08f * smoothLevel), haloPaint);
            float bobOffset = breathe * maxR * 0.035f;
            float halfGem = maxR * (0.48f + 0.025f * breathe + 0.08f * smoothLevel);
            gemDst.set(cx - halfGem, cy - halfGem + bobOffset, cx + halfGem, cy + halfGem + bobOffset);
            canvas.drawBitmap(zoeGemBitmap, null, gemDst, gemBitmapPaint);
        }
    }

    // --- UI State & Media Helpers (Hosted here to keep ZoeLiveActivity <= 950 lines) ---

    boolean isToolsOpen() {
        return toolsOpen;
    }

    void setToolsSheetOpen(boolean open) {
        toolsOpen = open;
        toolsBackdrop.setVisibility(open ? View.VISIBLE : View.GONE);
        toolsSheet.setVisibility(open ? View.VISIBLE : View.GONE);
        toolsBtn.setText(open ? "✕" : "⚙");
        if (open) toolsSheet.scrollTo(0, 0);
    }

    void applyAccessibilityUi(ExploreAccessibility.Settings a11y, boolean fullScreen) {
        Context ctx = getContext();
        float sp = a11y.largeCaptions ? 22f : 15f;
        captionView.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        captionView.setMaxLines(a11y.largeCaptions ? 5 : 3);
        typeBar.setVisibility(a11y.showTypeBar ? View.VISIBLE : View.GONE);
        a11ySummaryView.setText(a11y.shortBadge() + " · Voice: "
                + (a11y.muteSpokenTts ? "Muted" : (a11y.audioFirstNarration ? "Audio-First" : "Spoken")));
        if (a11y.largeCaptions || a11y.profile == ExploreAccessibility.Profile.DEAF_HOH) {
            captionView.setTextColor(Color.WHITE);
            captionView.setBackground(Ui.tonalPillDrawable(ctx, Color.argb(232, 6, 9, 16), Ui.CYAN, 20));
        } else if (!fullScreen) {
            captionView.setTextColor(Ui.textColor(ctx));
            captionView.setBackground(Ui.cardBackground(ctx, 18));
        }
    }

    void updateVisualMode(boolean cameraOn, boolean arModeOn, boolean useHeavyArCore6Dof,
                          boolean sightPaused, boolean callActive, boolean micMuted,
                          OrbState orbState, String activeSisterKey, String liveTierBadge,
                          boolean largeCaptions, LiveVisionStreamEngine visionStream) {
        updateVisualMode(cameraOn, false, arModeOn, useHeavyArCore6Dof, sightPaused,
                callActive, micMuted, orbState, activeSisterKey, liveTierBadge, largeCaptions, visionStream);
    }

    void updateVisualMode(boolean cameraOn, boolean screenShareOn, boolean arModeOn, boolean useHeavyArCore6Dof,
                          boolean sightPaused, boolean callActive, boolean micMuted,
                          OrbState orbState, String activeSisterKey, String liveTierBadge,
                          boolean largeCaptions, LiveVisionStreamEngine visionStream) {
        Context ctx = getContext();
        boolean fullScreen = cameraOn || arModeOn || screenShareOn || showWorldActive;
        idleBackdrop.setVisibility(fullScreen ? View.GONE : View.VISIBLE);
        fullScreenMediaLayer.setVisibility(fullScreen ? View.VISIBLE : View.GONE);
        idleCenterHost.setVisibility(fullScreen ? View.GONE : View.VISIBLE);
        fullScreenSpacer.setVisibility(fullScreen ? View.VISIBLE : View.GONE);
        orbView.setAnimationRunning(!fullScreen);

        if (screenShareOn) {
            cameraPreview.setVisibility(View.GONE);
            frozenFrameView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        } else {
            frozenFrameView.setScaleType(ImageView.ScaleType.CENTER_CROP);
            if (cameraOn && !(arModeOn && !useHeavyArCore6Dof && isFocusFrameFrozen()) && !(arModeOn && useHeavyArCore6Dof)) {
                cameraPreview.setVisibility(View.VISIBLE);
            } else if (!cameraOn && !arModeOn) {
                cameraPreview.setVisibility(View.GONE);
            }
        }

        showWorldPipContainer.setVisibility(showWorldActive ? View.VISIBLE : View.GONE);
        int gold = Ui.resolveColor(ctx, Ui.GOLD);
        showWorldToggleBtn.setText(showWorldActive ? "3D●" : "3D");
        showWorldToggleBtn.setTextColor(showWorldActive ? Color.rgb(17, 7, 14) : Color.WHITE);
        showWorldToggleBtn.setBackground(Ui.tonalPillDrawable(
                ctx,
                showWorldActive ? gold : Color.argb(175, 14, 18, 28),
                gold,
                20));
        if (showWorldActive) {
            clampShowWorldPipBounds();
        }

        boolean frozenBoxActive = arModeOn && !useHeavyArCore6Dof && isFocusFrameFrozen();
        boolean showGyroReticle = (cameraOn || arModeOn) && !screenShareOn && !frozenBoxActive
                && ZoeUnifiedSettings.load(getContext()).gyroHorizonVisible;
        gyroHorizonView.setVisibility(showGyroReticle ? View.VISIBLE : View.GONE);
        recenterBtn.setText(arModeOn && !useHeavyArCore6Dof ? "↻" : "◎");
        recenterBtn.setVisibility(arModeOn && !useHeavyArCore6Dof ? View.VISIBLE : View.GONE);

        dockCameraBtn.setText(cameraOn || arModeOn ? "Cam On" : "Cam");
        dockPauseSightBtn.setText(sightPaused ? "Resume" : "Pause");
        dockPauseSightBtn.setEnabled(fullScreen);

        dockScreenShareBtn.setText(screenShareOn ? "Sharing" : "Screen");
        int cyan = Ui.resolveColor(ctx, Ui.CYAN);
        dockScreenShareBtn.setTextColor(screenShareOn ? Color.rgb(12, 16, 22) : Color.WHITE);
        dockScreenShareBtn.setBackground(Ui.tonalPillDrawable(ctx,
                screenShareOn ? cyan : Color.argb(185, 20, 24, 36), cyan, 20));

        SisterRegistry.SisterSpec activeSpec = SisterRegistry.resolveOrDefault(activeSisterKey);
        if (!fullScreen) {
            liveHudPill.setText("zoe".equals(activeSpec.key) ? "zoe explore" : activeSpec.displayLabel());
        } else if (screenShareOn) {
            liveHudPill.setText(visionStream.buildLiveHudSummary(
                    "SCREENSHARE", activeSpec.name, System.currentTimeMillis()));
        } else if (arModeOn) {
            liveHudPill.setText(frozenBoxActive ? "● box · frozen" : "● box");
        } else {
            liveHudPill.setText(visionStream.buildLiveHudSummary(
                    liveTierBadge, activeSpec.name, System.currentTimeMillis()));
        }

        if (fullScreen) {
            captionView.setTextColor(Color.WHITE);
            captionView.setBackground(Ui.tonalPillDrawable(ctx,
                    Color.argb(largeCaptions ? 225 : 168, 8, 12, 20),
                    largeCaptions ? Ui.CYAN : Ui.primaryAccent(ctx), 18));
        } else {
            captionView.setTextColor(Ui.textColor(ctx));
            captionView.setBackground(Ui.cardBackground(ctx, 18));
            captionView.setVisibility(View.VISIBLE);
            captionView.setAlpha(1f);
        }

        arToggleBtn.setText(arModeOn ? "● Focus" : "Focus");
        int ruby = Ui.resolveColor(ctx, Ui.RUBY);
        arToggleBtn.setTextColor(Color.WHITE);
        arToggleBtn.setBackground(Ui.tonalPillDrawable(ctx,
                arModeOn ? ruby : Color.argb(185, 20, 24, 36), ruby, 20));

        if (orbState == OrbState.IDLE) {
            listenBtn.setText(callActive ? (micMuted ? "Unmute" : "Mute") : "Talk");
        }
    }

    private void setupShowWorldPipGestures(Context context, Actions actions, int touchSlop) {
        final float[] dragState = new float[6]; // downRawX, downRawY, startTransX, startTransY, movedFlag, downTimeMs
        final Runnable longPressTask = () -> {
            if (dragState[4] == 0f && showWorldActive) {
                dragState[4] = 2f;
                performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS);
                actions.onOpenBodyPresenceFull();
            }
        };
        showWorldPipContainer.setOnTouchListener((v, ev) -> {
            if (ev == null || !showWorldActive) return false;
            switch (ev.getActionMasked()) {
                case MotionEvent.ACTION_DOWN -> {
                    dragState[0] = ev.getRawX();
                    dragState[1] = ev.getRawY();
                    dragState[2] = v.getTranslationX();
                    dragState[3] = v.getTranslationY();
                    dragState[4] = 0f;
                    dragState[5] = ev.getDownTime();
                    v.postDelayed(longPressTask, 520L);
                    return true;
                }
                case MotionEvent.ACTION_MOVE -> {
                    float dx = ev.getRawX() - dragState[0];
                    float dy = ev.getRawY() - dragState[1];
                    if (dx * dx + dy * dy > touchSlop * touchSlop) {
                        v.removeCallbacks(longPressTask);
                        dragState[4] = 1f;
                    }
                    if (dragState[4] == 1f) {
                        v.setTranslationX(dragState[2] + dx);
                        v.setTranslationY(dragState[3] + dy);
                        clampShowWorldPipBounds();
                    }
                    return true;
                }
                case MotionEvent.ACTION_UP -> {
                    v.removeCallbacks(longPressTask);
                    if (dragState[4] == 0f && (ev.getEventTime() - dragState[5]) < 450L) {
                        actions.onShowWorldToggleFocal();
                        v.performClick();
                    } else if (dragState[4] == 1f) {
                        snapShowWorldPipToHorizontalEdge();
                    }
                    return true;
                }
                case MotionEvent.ACTION_CANCEL -> {
                    v.removeCallbacks(longPressTask);
                    return true;
                }
                default -> {
                    return false;
                }
            }
        });
    }

    void clampShowWorldPipBounds() {
        int hostW = getWidth();
        int hostH = getHeight();
        if (hostW <= 0 || hostH <= 0) {
            post(this::clampShowWorldPipBounds);
            return;
        }
        int pipW = showWorldPipContainer.getLayoutParams() != null
                ? showWorldPipContainer.getLayoutParams().width : Ui.dp(getContext(), 136);
        int pipH = showWorldPipContainer.getLayoutParams() != null
                ? showWorldPipContainer.getLayoutParams().height : Ui.dp(getContext(), 196);
        int margin = Ui.dp(getContext(), 10);
        int safeTop = Math.max(
                Ui.dp(getContext(), 120),
                (floatingSisterScroll != null && floatingSisterScroll.getBottom() > 0)
                        ? floatingSisterScroll.getBottom() + Ui.dp(getContext(), 6)
                        : Ui.dp(getContext(), 120));
        int bottomReserve = (bottomStack != null && bottomStack.getHeight() > 0)
                ? bottomStack.getHeight() + foregroundRoot.getPaddingBottom() + Ui.dp(getContext(), 8)
                : Ui.dp(getContext(), 180);
        int safeBottom = Math.max(safeTop + pipH, hostH - bottomReserve);

        float minX = margin;
        float maxX = Math.max(minX, hostW - pipW - margin);
        float minY = safeTop;
        float maxY = Math.max(minY, safeBottom - pipH);

        if (!showWorldPipPositioned) {
            showWorldPipPositioned = true;
            showWorldPipContainer.setTranslationX(maxX);
            showWorldPipContainer.setTranslationY(minY);
            return;
        }
        float clampedX = Math.max(minX, Math.min(maxX, showWorldPipContainer.getTranslationX()));
        float clampedY = Math.max(minY, Math.min(maxY, showWorldPipContainer.getTranslationY()));
        showWorldPipContainer.setTranslationX(clampedX);
        showWorldPipContainer.setTranslationY(clampedY);
    }

    private void snapShowWorldPipToHorizontalEdge() {
        int hostW = getWidth();
        int pipW = showWorldPipContainer.getWidth() > 0
                ? showWorldPipContainer.getWidth() : Ui.dp(getContext(), 136);
        int margin = Ui.dp(getContext(), 10);
        float minX = margin;
        float maxX = Math.max(minX, hostW - pipW - margin);
        float targetX = (showWorldPipContainer.getTranslationX() + pipW * 0.5f) < (hostW * 0.5f)
                ? minX : maxX;
        showWorldPipContainer.animate()
                .translationX(targetX)
                .setDuration(180L)
                .start();
    }

    void setShowWorldActive(boolean active, int focalLengthMm, String mode) {
        this.showWorldActive = active;
        this.showWorldFocalMm = ZoePresenceState.sanitizeFocalLengthMm(focalLengthMm);
        showWorldFocalBadge.setText(this.showWorldFocalMm + " mm");
        cameraPreview.setImplementationMode(active
                ? PreviewView.ImplementationMode.COMPATIBLE
                : PreviewView.ImplementationMode.PERFORMANCE);

        if (active) {
            if (showWorldWebView == null) {
                showWorldWebView = new ZoeBodyPresenceWebView(getContext(), true);
                showWorldWebView.setPassThroughTouch(true);
                showWorldPipContainer.addView(showWorldWebView, 0, new LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            }
            String cam = (this.showWorldFocalMm == ZoePresenceState.FOCAL_FULL_MM) ? "full" : "portrait";
            showWorldWebView.loadPresence(
                    mode,
                    cam,
                    this.showWorldFocalMm,
                    ZoePresenceState.BACKDROP_TRANSPARENT,
                    true,
                    true);
            showWorldPipContainer.setVisibility(View.VISIBLE);
            showWorldPipContainer.setAlpha(showWorldSafetyRest ? 0.16f : 1.0f);
            clampShowWorldPipBounds();
        } else {
            showWorldPipContainer.setVisibility(View.GONE);
            destroyShowWorldWebView();
        }
    }

    void setShowWorldFocalMm(int focalLengthMm) {
        this.showWorldFocalMm = ZoePresenceState.sanitizeFocalLengthMm(focalLengthMm);
        showWorldFocalBadge.setText(this.showWorldFocalMm + " mm");
        if (showWorldWebView != null && showWorldActive) {
            showWorldWebView.setFocalLengthMm(this.showWorldFocalMm);
            showWorldWebView.setCameraPreset(
                    this.showWorldFocalMm == ZoePresenceState.FOCAL_FULL_MM ? "full" : "portrait",
                    false);
        }
    }

    void pushShowWorldPresenceState(ZoePresenceState state) {
        if (showWorldActive && showWorldWebView != null && state != null) {
            showWorldWebView.pushPresenceState(state);
        }
    }

    void updateShowWorldSafetyRest(boolean resting) {
        if (this.showWorldSafetyRest == resting) return;
        this.showWorldSafetyRest = resting;
        if (showWorldActive) {
            showWorldPipContainer.animate()
                    .alpha(resting ? 0.16f : 1.0f)
                    .setDuration(200L)
                    .start();
        }
    }

    void resumeShowWorldWebView() {
        if (showWorldWebView != null) {
            showWorldWebView.onHostResume();
        }
    }

    void pauseShowWorldWebView() {
        if (showWorldWebView != null) {
            showWorldWebView.onHostPause();
        }
    }

    void destroyShowWorldWebView() {
        if (showWorldWebView != null) {
            showWorldPipContainer.removeView(showWorldWebView);
            showWorldWebView.destroy();
            showWorldWebView = null;
        }
    }

    boolean isShowWorldActive() {
        return showWorldActive;
    }

    void styleDrawerButtons(ExploreAccessibility.Settings a11y, boolean cameraOn, boolean arModeOn,
                            boolean useHeavyArCore6Dof, boolean arRoamEnabled, boolean spatialFieldOn,
                            boolean hiZoeWakeMode, boolean webOn, boolean useNativeVoice,
                            String activeSisterKey, boolean claraCheckEnabled) {
        styleDrawerButtons(a11y, cameraOn, false, arModeOn, useHeavyArCore6Dof, arRoamEnabled,
                spatialFieldOn, hiZoeWakeMode, webOn, useNativeVoice, activeSisterKey, claraCheckEnabled);
    }

    void styleDrawerButtons(ExploreAccessibility.Settings a11y, boolean cameraOn, boolean screenShareOn,
                            boolean arModeOn, boolean useHeavyArCore6Dof, boolean arRoamEnabled,
                            boolean spatialFieldOn, boolean hiZoeWakeMode, boolean webOn,
                            boolean useNativeVoice, String activeSisterKey, boolean claraCheckEnabled) {
        styleSheetToggle(a11yStandardBtn, a11y.profile == ExploreAccessibility.Profile.STANDARD, Ui.COBALT);
        styleSheetToggle(a11yDeafBtn, a11y.profile == ExploreAccessibility.Profile.DEAF_HOH, Ui.CYAN);
        styleSheetToggle(a11yBlindBtn, a11y.profile == ExploreAccessibility.Profile.BLIND_LOW_VISION, Ui.GOLD);
        a11yKidBtn.setText(a11y.kidFriendly ? "Kid Mode: On" : "Kid Mode: Off");
        styleSheetToggle(a11yKidBtn, a11y.kidFriendly, Ui.GREEN);
        styleSheetToggle(optBigCaptionsBtn, a11y.largeCaptions, Ui.CYAN);
        styleSheetToggle(optHapticsBtn, a11y.hapticCues, Ui.GREEN);
        styleSheetToggle(optSoundRadarBtn, a11y.visualSoundRadar, Ui.CYAN);
        styleSheetToggle(optAudioSonarBtn, a11y.audioFirstNarration, Ui.GOLD);
        styleSheetToggle(optTypeBarBtn, a11y.showTypeBar, Ui.COBALT);

        cameraToggleBtn.setText(arModeOn ? "Camera: AR" : (cameraOn ? "Camera: On" : "Camera: Off"));
        styleSheetToggle(cameraToggleBtn, cameraOn || arModeOn, Ui.GREEN);
        screenShareToggleBtn.setText(screenShareOn ? "Screenshare: On" : "Screenshare: Off");
        styleSheetToggle(screenShareToggleBtn, screenShareOn, Ui.CYAN);
        arModeBtn.setText(useHeavyArCore6Dof ? "Engine: 6DoF" : "Engine: Gyro 60");
        styleSheetToggle(arModeBtn, useHeavyArCore6Dof, Ui.COBALT);
        arRoamBtn.setText(arRoamEnabled ? "Glide: On" : "Glide: Off");
        styleSheetToggle(arRoamBtn, arRoamEnabled, Ui.GREEN);
        fieldToggleBtn.setText(spatialFieldOn ? "Field: On" : "Field: Off");
        styleSheetToggle(fieldToggleBtn, spatialFieldOn, Ui.GREEN);
        hiZoeToggleBtn.setText(hiZoeWakeMode ? "Hi Zoe: On" : "Hi Zoe: Off");
        styleSheetToggle(hiZoeToggleBtn, hiZoeWakeMode, Ui.CYAN);
        webToggleBtn.setText(webOn ? "Web: On" : "Web: Off");
        styleSheetToggle(webToggleBtn, webOn, Ui.COBALT);
        voiceModeBtn.setText(useNativeVoice ? "Voice: Zoe 44k" : "Voice: OS");
        styleSheetToggle(voiceModeBtn, useNativeVoice, Ui.PINK);
        styleSisterControls(activeSisterKey, claraCheckEnabled);
    }

    void updateGuidedVisionMathHud(ZoeGuidedVisionMathEngine.FrameStepSnapshot snap, boolean spatialFieldOn) {
        updateGuidedVisionMathHud(snap, spatialFieldOn, null);
    }

    void updateGuidedVisionMathHud(ZoeGuidedVisionMathEngine.FrameStepSnapshot snap,
                                   boolean spatialFieldOn, String aiDiagBadge) {
        if (snap == null) {
            return;
        }
        if (!spatialFieldOn && telemetryHudLine != null) {
            String diagSuffix = (aiDiagBadge == null || aiDiagBadge.isEmpty())
                    ? "Local-only, zero PII"
                    : aiDiagBadge;
            telemetryHudLine.setText(String.format(
                    Locale.US,
                    "%s · Safe %d%% · %s",
                    snap.formatHudBadge(),
                    Math.round(snap.safeProbability * 100.0f),
                    diagSuffix));
        }
        if (observationBoxView != null
                && observationBoxView.getVisibility() == View.VISIBLE
                && snap.smoothedRoi != null) {
            observationBoxView.setGuidedFocusHint(
                    snap.smoothedRoi.cx, snap.smoothedRoi.cy,
                    snap.smoothedRoi.w, snap.smoothedRoi.h);
        }
    }

    void updateHybridTelemetrySummary(String aiDiagBadge, boolean spatialFieldOn) {
        if (spatialFieldOn || telemetryHudLine == null) {
            return;
        }
        if (aiDiagBadge != null && !aiDiagBadge.isEmpty()) {
            telemetryHudLine.setText(aiDiagBadge + " · Local-only, zero PII");
        } else {
            telemetryHudLine.setText("Spatial field idle · Local-only, zero PII");
        }
    }

    void applyResponsiveOrbSize(Configuration cfg, SpatialTelemetryCollector spatialTelemetry, boolean useFrontCamera) {
        boolean landscape = cfg != null && cfg.orientation == Configuration.ORIENTATION_LANDSCAPE;
        int orbSize = Ui.dp(getContext(), landscape ? 132 : 196);
        if (orbView.getLayoutParams() != null) {
            orbView.getLayoutParams().width = orbSize;
            orbView.getLayoutParams().height = orbSize;
            orbView.requestLayout();
        }
        if (spatialTelemetry != null) {
            SpatialTelemetryFusion.CameraOptics optics = spatialTelemetry.getCameraOptics(!landscape);
            spatialOverlayView.setVerticalFovRad(optics.activeFovRad(useFrontCamera));
        }
    }

    boolean isPendingFreezeOnNextFrame() {
        return pendingFreezeOnNextFrame;
    }

    void setPendingFreezeOnNextFrame(boolean pending) {
        pendingFreezeOnNextFrame = pending;
    }

    boolean freezeCurrentFrame(CameraFrameBufferPool framePool) {
        Bitmap snap = null;
        boolean fromPreview = false;
        try {
            if (cameraPreview.getWidth() > 0 && cameraPreview.getHeight() > 0) {
                snap = cameraPreview.getBitmap();
                if (snap != null && !snap.isRecycled()) fromPreview = true;
            }
        } catch (Throwable ignored) {}
        if (snap == null && framePool != null) snap = framePool.copyLatestBitmap();
        if (snap == null || snap.isRecycled()) return false;
        Bitmap old;
        synchronized (frozenFrameLock) {
            old = frozenFocusBitmap;
            frozenFocusBitmap = snap;
            frozenFrameIsPreviewSpace = fromPreview;
            frozenFrameIsScreenshare = false;
        }
        pendingFreezeOnNextFrame = false;
        frozenFrameView.setScaleType(ImageView.ScaleType.CENTER_CROP);
        frozenFrameView.setImageBitmap(snap);
        frozenFrameView.setVisibility(View.VISIBLE);
        cameraPreview.setVisibility(View.INVISIBLE);
        if (old != null && old != snap && !old.isRecycled()) old.recycle();
        return true;
    }

    void updateScreensharePreview(Bitmap frameCopy) {
        if (frameCopy == null || frameCopy.isRecycled()) return;
        Bitmap old;
        synchronized (frozenFrameLock) {
            old = frozenFocusBitmap;
            frozenFocusBitmap = frameCopy;
            frozenFrameIsPreviewSpace = false;
            frozenFrameIsScreenshare = true;
        }
        frozenFrameView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        frozenFrameView.setImageBitmap(frameCopy);
        frozenFrameView.setVisibility(View.VISIBLE);
        if (old != null && old != frameCopy && !old.isRecycled()) old.recycle();
    }

    void clearFrozenFrame() {
        pendingFreezeOnNextFrame = false;
        frozenFrameView.setImageDrawable(null);
        frozenFrameView.setVisibility(View.GONE);
        Bitmap toRecycle;
        synchronized (frozenFrameLock) {
            toRecycle = frozenFocusBitmap;
            frozenFocusBitmap = null;
            frozenFrameIsPreviewSpace = false;
            frozenFrameIsScreenshare = false;
        }
        if (toRecycle != null && !toRecycle.isRecycled()) toRecycle.recycle();
    }

    boolean isFocusFrameFrozen() {
        synchronized (frozenFrameLock) {
            return frozenFocusBitmap != null && !frozenFocusBitmap.isRecycled() && !frozenFrameIsScreenshare;
        }
    }

    Bitmap getFrozenBoxCrop(CameraFrameBufferPool framePool, boolean useFrontCamera,
                            float leftU, float topV, float rightU, float bottomV) {
        Bitmap copy = null;
        boolean previewSpace = false;
        boolean screenshareSpace = false;
        synchronized (frozenFrameLock) {
            if (frozenFocusBitmap != null && !frozenFocusBitmap.isRecycled()) {
                copy = frozenFocusBitmap.copy(Bitmap.Config.ARGB_8888, false);
                previewSpace = frozenFrameIsPreviewSpace;
                screenshareSpace = frozenFrameIsScreenshare;
            }
        }
        int viewW = cameraPreview.getWidth() > 0 ? cameraPreview.getWidth() : fullScreenMediaLayer.getWidth();
        int viewH = cameraPreview.getHeight() > 0 ? cameraPreview.getHeight() : fullScreenMediaLayer.getHeight();
        if (copy != null) {
            try {
                // previewSpace comes from PreviewView.getBitmap() which is already mirrored for front camera;
                // framePool bitmaps are unmirrored sensor space so front camera needs mirroredFront = useFrontCamera.
                boolean mirror = !previewSpace && !screenshareSpace && useFrontCamera;
                return MediaChatHelper.cropRectRegion(copy, leftU, topV, rightU, bottomV,
                        viewW, viewH, mirror);
            } finally {
                if (!copy.isRecycled()) copy.recycle();
            }
        }
        Bitmap live = framePool == null ? null : framePool.copyLatestBitmap();
        if (live == null) return null;
        try {
            return MediaChatHelper.cropRectRegion(live, leftU, topV, rightU, bottomV,
                    viewW, viewH, useFrontCamera);
        } finally {
            if (!live.isRecycled()) live.recycle();
        }
    }

    static void showTeachLiveDialog(Context ctx, TeachSubmit onSubmit) {
        final EditText input = new EditText(ctx);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        input.setHint("e.g., Blue Mug, Ruby, My Notebook");
        new AlertDialog.Builder(ctx)
                .setTitle("Teach Zoe Live")
                .setMessage("Saves contour geometry locally on-device for offline recognition.")
                .setView(input)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Learn", (d, w) -> {
                    String clean = VisionPriorStore.cleanLabel(input.getText().toString());
                    if (!clean.isEmpty()) onSubmit.onTeachLabel(clean);
                })
                .show();
    }

    static void openMapsWalking(Context ctx, String dest) {
        try {
            ctx.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(LiveViewErgonomics.buildGoogleMapsWalkingUri(dest))));
        } catch (Exception ignored) {}
    }

    static ExploreAccessibility.Profile readA11yProfile(Context ctx) {
        SharedPreferences p = ctx.getSharedPreferences("zoe_explore_a11y", Context.MODE_PRIVATE);
        try {
            return ExploreAccessibility.Profile.valueOf(p.getString("profile", ExploreAccessibility.Profile.STANDARD.name()));
        } catch (Exception ignored) {
            return ExploreAccessibility.Profile.STANDARD;
        }
    }

    static void writeA11yProfile(Context ctx, ExploreAccessibility.Profile profile) {
        ctx.getSharedPreferences("zoe_explore_a11y", Context.MODE_PRIVATE)
                .edit().putString("profile", profile.name()).apply();
    }

    static String firstPhrase(String text, int maxWords) {
        if (text == null) return "";
        String clean = text.trim();
        String[] words = clean.split("\\s+");
        if (words.length <= maxWords) return clean;
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < maxWords; i++) {
            if (i > 0) sb.append(' ');
            sb.append(words[i]);
        }
        return sb.toString();
    }

    static boolean isMotionQuery(String prompt) {
        if (prompt == null) return false;
        String s = prompt.toLowerCase(java.util.Locale.US);
        return s.contains("moving") || s.contains("motion") || s.contains("change") || s.contains("happening");
    }

    static float computeMotionScore(byte[] a, byte[] b) {
        if (a == null || b == null || a.length != b.length || a.length == 0) return 0f;
        int sum = 0;
        for (int i = 0; i < a.length; i++) sum += Math.abs((a[i] & 0xFF) - (b[i] & 0xFF));
        return sum / (float) (a.length * 255);
    }

    // --- Modular Camera, Vision Turn & Speech Bridges ---

    static final class CameraController {
        interface FrameHooks {
            boolean isSessionActive();
            boolean isFrozenBoxWaiting();
            boolean shouldAllowBackgroundAnalysis();
            boolean isUseFrontCamera();
            boolean isSpatialFieldOn();
            boolean isDualCamPending();
            boolean isDualCamCaptureArmed();
            void disarmDualCamAndNotify();
            void onFrameSampled(Bitmap bitmap, byte[] lumaThumb, long nowMs);
            void onFrozenFrameReady();
            void onCameraError(String message);
        }

        ProcessCameraProvider cameraProvider;
        Camera activeCamera;
        Preview activePreview;
        ImageAnalysis activeAnalysis;
        PreviewView boundPreviewView;
        final AtomicInteger dualCamWarmupFrames = new AtomicInteger(0);
        final AtomicInteger freezeWarmupFrames = new AtomicInteger(0);
        final AtomicBoolean keyframeBusy = new AtomicBoolean(false);
        volatile long lastBitmapMs;

        @OptIn(markerClass = ExperimentalCamera2Interop.class)
        void bind(Context ctx, LifecycleOwner owner, PreviewView previewView,
                  ExecutorService analysisExec, int displayRot, boolean frontCam,
                  CameraFrameBufferPool pool, SpatialTelemetryCollector telemetry, FrameHooks hooks) {
            boundPreviewView = previewView;
            freezeWarmupFrames.set(0);
            ListenableFuture<ProcessCameraProvider> future = ProcessCameraProvider.getInstance(ctx);
            future.addListener(() -> {
                if (!hooks.isSessionActive()) return;
                try {
                    cameraProvider = future.get();
                    cameraProvider.unbindAll();
                    activeCamera = null;

                    ResolutionSelector resolutionSelector = new ResolutionSelector.Builder()
                            .setAspectRatioStrategy(AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY)
                            .setResolutionStrategy(new ResolutionStrategy(
                                    new Size(960, 720),
                                    ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER))
                            .build();
                    boolean[] caps = probeCamera2Capabilities(ctx, frontCam);

                    Preview.Builder previewBuilder = new Preview.Builder()
                            .setResolutionSelector(resolutionSelector)
                            .setTargetRotation(displayRot);
                    applyCamera2Options(new Camera2Interop.Extender<>(previewBuilder), caps[0], caps[1]);
                    Preview preview = previewBuilder.build();
                    preview.setSurfaceProvider(previewView.getSurfaceProvider());
                    activePreview = preview;

                    ImageAnalysis.Builder analysisBuilder = new ImageAnalysis.Builder()
                            .setResolutionSelector(resolutionSelector)
                            .setTargetRotation(displayRot)
                            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST);
                    applyCamera2Options(new Camera2Interop.Extender<>(analysisBuilder), caps[0], caps[1]);
                    ImageAnalysis analysis = analysisBuilder.build();
                    analysis.setAnalyzer(analysisExec, proxy -> handleProxy(proxy, pool, telemetry, hooks));
                    activeAnalysis = analysis;

                    CameraSelector sel = frontCam ? CameraSelector.DEFAULT_FRONT_CAMERA : CameraSelector.DEFAULT_BACK_CAMERA;
                    activeCamera = cameraProvider.bindToLifecycle(owner, sel, preview, analysis);
                    dualCamWarmupFrames.set(0);
                    freezeWarmupFrames.set(0);
                } catch (Exception err) {
                    hooks.onCameraError("Camera unavailable: " + err.getMessage());
                }
            }, ContextCompat.getMainExecutor(ctx));
        }

        @OptIn(markerClass = ExperimentalCamera2Interop.class)
        private static void applyCamera2Options(
                Camera2Interop.Extender<?> ext, boolean supportsContinuousVideoAf, boolean supportsOis) {
            if (supportsContinuousVideoAf) {
                ext.setCaptureRequestOption(
                        CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO);
            }
            if (supportsOis) {
                ext.setCaptureRequestOption(
                        CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE,
                        CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE_ON);
            }
        }

        private static boolean[] probeCamera2Capabilities(Context ctx, boolean frontCam) {
            boolean continuousAf = false;
            boolean ois = false;
            try {
                CameraManager cm = (CameraManager) ctx.getSystemService(Context.CAMERA_SERVICE);
                if (cm == null) return new boolean[]{false, false};
                int wantedFacing = frontCam
                        ? CameraCharacteristics.LENS_FACING_FRONT
                        : CameraCharacteristics.LENS_FACING_BACK;
                for (String id : cm.getCameraIdList()) {
                    CameraCharacteristics cc = cm.getCameraCharacteristics(id);
                    Integer facing = cc.get(CameraCharacteristics.LENS_FACING);
                    if (facing == null || facing != wantedFacing) continue;
                    int[] afModes = cc.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES);
                    if (afModes != null) {
                        for (int m : afModes) {
                            if (m == CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_VIDEO) {
                                continuousAf = true;
                                break;
                            }
                        }
                    }
                    int[] oisModes = cc.get(CameraCharacteristics.LENS_INFO_AVAILABLE_OPTICAL_STABILIZATION);
                    if (oisModes != null) {
                        for (int m : oisModes) {
                            if (m == CaptureRequest.LENS_OPTICAL_STABILIZATION_MODE_ON) {
                                ois = true;
                                break;
                            }
                        }
                    }
                    break;
                }
            } catch (Throwable ignored) {}
            return new boolean[]{continuousAf, ois};
        }

        void triggerTapToFocus(float x, float y) {
            Camera cam = activeCamera;
            PreviewView pv = boundPreviewView;
            if (cam == null || pv == null || pv.getWidth() <= 0 || pv.getHeight() <= 0) return;
            try {
                MeteringPoint pt = pv.getMeteringPointFactory().createPoint(x, y);
                FocusMeteringAction action = new FocusMeteringAction.Builder(
                        pt, FocusMeteringAction.FLAG_AF | FocusMeteringAction.FLAG_AE)
                        .setAutoCancelDuration(3L, TimeUnit.SECONDS)
                        .build();
                cam.getCameraControl().startFocusAndMetering(action);
            } catch (Throwable ignored) {}
        }

        private void handleProxy(@NonNull ImageProxy proxy, CameraFrameBufferPool pool,
                                 SpatialTelemetryCollector telemetry, FrameHooks hooks) {
            try {
                if (!hooks.shouldAllowBackgroundAnalysis() && !hooks.isFrozenBoxWaiting()) return;
                long now = System.currentTimeMillis();
                if (hooks.isDualCamPending() && hooks.isDualCamCaptureArmed()) {
                    if (dualCamWarmupFrames.incrementAndGet() < 4) return;
                    CameraFrameBufferPool.ProcessedFrame pf = pool.processImageProxy(proxy);
                    if (pf != null && pf.bitmap != null) {
                        if (hooks.isUseFrontCamera()) telemetry.sampleFrontBitmapForBacklight(pf.bitmap);
                        else telemetry.sampleRearBitmap(pf.bitmap);
                        hooks.disarmDualCamAndNotify();
                    }
                    return;
                }
                if (!hooks.isFrozenBoxWaiting() && now - lastBitmapMs < 180L) return;
                CameraFrameBufferPool.ProcessedFrame pf = pool.processImageProxy(proxy);
                if (pf != null && pf.bitmap != null) {
                    lastBitmapMs = now;
                    if (hooks.isSpatialFieldOn() && telemetry != null) {
                        if (hooks.isUseFrontCamera()) telemetry.sampleFrontBitmapForBacklight(pf.bitmap);
                        else telemetry.sampleRearBitmap(pf.bitmap);
                    }
                    hooks.onFrameSampled(pf.bitmap, pf.lumaThumb8x8, now);
                    if (hooks.isFrozenBoxWaiting()) {
                        int count = freezeWarmupFrames.incrementAndGet();
                        PreviewView pv = boundPreviewView;
                        boolean previewStreaming = pv != null
                                && pv.getPreviewStreamState().getValue() == PreviewView.StreamState.STREAMING;
                        if ((previewStreaming && count >= 2) || count >= 5) {
                            hooks.onFrozenFrameReady();
                        }
                    } else {
                        freezeWarmupFrames.set(0);
                    }
                }
            } catch (Throwable ignored) {
            } finally {
                proxy.close();
            }
        }

        void updateTargetRotation(int rot) {
            if (activeAnalysis != null) activeAnalysis.setTargetRotation(rot);
            if (activePreview != null) activePreview.setTargetRotation(rot);
        }

        void unbind() {
            activeCamera = null;
            activeAnalysis = null;
            activePreview = null;
            if (cameraProvider != null) { try { cameraProvider.unbindAll(); } catch (Exception ignored) {} }
        }
    }

    static final class SpeechHelper {
        interface Callbacks {
            boolean isSessionValid(long gen);
            boolean isHiZoeMode();
            void onReady(long gen);
            void onRms(long gen, float normLevel);
            void onPartial(long gen, String partial);
            void onResult(long gen, String heard);
            void onError(long gen, int errorCode);
        }

        SpeechRecognizer recognizer;
        boolean preferDevice = true;

        boolean startListening(Context ctx, long gen, Callbacks cb) {
            if (!SpeechRecognizer.isRecognitionAvailable(ctx)
                    && (Build.VERSION.SDK_INT < Build.VERSION_CODES.S || !SpeechRecognizer.isOnDeviceRecognitionAvailable(ctx))) {
                return false;
            }
            destroyQuietly();
            try {
                recognizer = (preferDevice && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
                        && SpeechRecognizer.isOnDeviceRecognitionAvailable(ctx))
                        ? SpeechRecognizer.createOnDeviceSpeechRecognizer(ctx)
                        : SpeechRecognizer.createSpeechRecognizer(ctx);
            } catch (Exception ignored) {
                preferDevice = false;
                recognizer = SpeechRecognizer.createSpeechRecognizer(ctx);
            }
            recognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) { if (cb.isSessionValid(gen)) cb.onReady(gen); }
                @Override public void onBeginningOfSpeech() {}
                @Override public void onRmsChanged(float rmsdB) {
                    if (cb.isSessionValid(gen)) cb.onRms(gen, Math.max(0f, Math.min(1f, (rmsdB + 2f) / 11f)));
                }
                @Override public void onBufferReceived(byte[] buffer) {}
                @Override public void onEndOfSpeech() { if (cb.isSessionValid(gen)) cb.onRms(gen, 0f); }
                @Override public void onError(int error) {
                    if (cb.isSessionValid(gen)) {
                        cb.onRms(gen, 0f);
                        cb.onError(gen, error);
                    }
                }
                @Override public void onResults(Bundle results) {
                    if (!cb.isSessionValid(gen)) return;
                    cb.onRms(gen, 0f);
                    ArrayList<String> matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    cb.onResult(gen, (matches != null && !matches.isEmpty()) ? matches.get(0).trim() : "");
                }
                @Override public void onPartialResults(Bundle partialResults) {
                    if (!cb.isSessionValid(gen)) return;
                    ArrayList<String> p = partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (p != null && !p.isEmpty() && !p.get(0).trim().isEmpty()) cb.onPartial(gen, p.get(0).trim());
                }
                @Override public void onEvent(int eventType, Bundle params) {}
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault().toLanguageTag())
                    .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                    .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 850)
                    .putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 650);
            try {
                recognizer.startListening(intent);
                return true;
            } catch (Exception ignored) {
                preferDevice = false;
                return false;
            }
        }

        void destroyQuietly() {
            if (recognizer != null) {
                try { recognizer.cancel(); recognizer.destroy(); } catch (Exception ignored) {}
                recognizer = null;
            }
        }
    }

    static final class TurnRouterHelper {
        interface TurnCallbacks {
            boolean isTurnActive(long turnId);
            boolean isAlive();
            void onCaptionUpdate(long turnId, String text, boolean keepLonger);
            void onStreamingDelta(long turnId, String fullSoFar, int[] spokenOffset, String sisterKey);
            void onSentenceReady(long turnId, String sentence, String sisterKey);
            void onSimpleReply(long turnId, String reply);
            boolean onGeminiTurnSend(long turnId, String prompt, byte[] jpeg);
            void onPipelinedFinal(long turnId, String fullText, int spokenOffset, String sisterKey);
            default void onGeminiFirstDelta(long turnId) {}
            default void onGeminiWsClosed(long turnId, String partialText, int spokenOffset, String reason) {}
            default void onTurnRouteTelemetry(long turnId, String route, String model, long ttftMs) {}
            default void onFlushLocalTtsBeforeEscalation(long turnId) {}
        }

        static void executeTurn(Context ctx, long myTurn, String spoken, boolean withCamera,
                                Bitmap liveFrame, byte[] camJpeg, String camReport,
                                String sisterKey, boolean claraCheck, boolean webOn, boolean kidFriendly,
                                boolean geminiLiveReady, boolean workstationReachable,
                                boolean talkBridgeReachable, boolean romeReachable,
                                float arDistMeters, float compassDeg,
                                String ocrSnippet, String learnedPrior, String spatialTag, boolean screenShareOn,
                                List<ChatHistoryStore.ChatMessage> sessionHistory,
                                ConversationTurnRouter turnRouter, OnDeviceLlmEngine localLlm,
                                ZoeBrainEngine brain, TurnCallbacks cb) {
            executeTurn(ctx, myTurn, spoken, withCamera, liveFrame, camJpeg, camReport,
                    sisterKey, claraCheck, webOn, kidFriendly, geminiLiveReady, workstationReachable,
                    talkBridgeReachable, romeReachable, arDistMeters, compassDeg, ocrSnippet,
                    learnedPrior, spatialTag, screenShareOn, sessionHistory, turnRouter, localLlm,
                    brain, null, null, cb);
        }

        static void executeTurn(Context ctx, long myTurn, String spoken, boolean withCamera,
                                Bitmap liveFrame, byte[] camJpeg, String camReport,
                                String sisterKey, boolean claraCheck, boolean webOn, boolean kidFriendly,
                                boolean geminiLiveReady, boolean workstationReachable,
                                boolean talkBridgeReachable, boolean romeReachable,
                                float arDistMeters, float compassDeg,
                                String ocrSnippet, String learnedPrior, String spatialTag, boolean screenShareOn,
                                List<ChatHistoryStore.ChatMessage> sessionHistory,
                                ConversationTurnRouter turnRouter, OnDeviceLlmEngine localLlm,
                                ZoeBrainEngine brain, DeviceAiController deviceAi,
                                HardwareCapabilityProfile hardwareProfile, TurnCallbacks cb) {
            if (!cb.isTurnActive(myTurn)) return;
            String sisterPrompt = ZoeBrainEngine.buildSisterSystemPrompt(sisterKey);
            String styleGuide = kidFriendly ? " Reply in one warm, super-clear kid-friendly sentence." : "";

            final boolean hasVisualInput = withCamera && ((camJpeg != null && camJpeg.length > 0)
                    || (liveFrame != null && !liveFrame.isRecycled()));
            final boolean aiCoreReady = (deviceAi != null && deviceAi.isReady())
                    || (hardwareProfile != null && hardwareProfile.snapshot != null
                        && hardwareProfile.snapshot.aiCoreReady && deviceAi != null && deviceAi.isAiCorePresent());

            File localModel = null;
            try {
                localModel = OnDeviceLlmEngine.findInstalledModelFile(ctx, OnDeviceLlmEngine.selectedModel(ctx));
            } catch (Throwable ignored) {}
            final boolean onDeviceLlmInstalled = localModel != null;
            final boolean onDeviceVisionLlmInstalled = onDeviceLlmInstalled
                    && OnDeviceLlmEngine.supportsNativeVision(localModel);

            String effectiveCamReport = camReport == null ? "" : camReport.trim();
            String safeOcr = ocrSnippet == null ? "" : ocrSnippet.trim();
            String safePrior = learnedPrior == null ? "" : learnedPrior.trim();
            String primaryLabel = ArExploreBrain.extractPrimaryLabel(effectiveCamReport);
            boolean hasOcrText = !safeOcr.isEmpty();
            boolean hasLearnedPrior = !safePrior.isEmpty();
            boolean mlKitVisualGrounded = hasOcrText || hasLearnedPrior
                    || (!primaryLabel.isEmpty() && !"low-confidence scene".equalsIgnoreCase(primaryLabel));

            String geminiKey = "";
            try {
                geminiKey = MultiAiClient.savedKey(ctx, MultiAiClient.Provider.GEMINI);
            } catch (Throwable ignored) {}
            MultiAiClient.Provider activeProvider = MultiAiClient.Provider.GEMINI;
            try {
                activeProvider = MultiAiClient.activeProvider(ctx);
            } catch (Throwable ignored) {}
            String activeCloudKey = "";
            try {
                activeCloudKey = MultiAiClient.savedKey(ctx, activeProvider);
            } catch (Throwable ignored) {}

            final boolean hasGeminiApiKey = !geminiKey.isEmpty();
            final boolean hasActiveCloudKey = !activeCloudKey.isEmpty();
            final boolean wsOrTalkReachable = workstationReachable || talkBridgeReachable;
            boolean allowCloud = true;
            try {
                allowCloud = ZoeUnifiedSettings.load(ctx).preset != ZoeUnifiedSettings.Preset.ULTRA_OFFLINE_SAVER;
            } catch (Throwable ignored) {}

            HybridVisionBrainRouter.HybridInput hybridInput = new HybridVisionBrainRouter.HybridInput.Builder()
                    .setHasVisualInput(hasVisualInput)
                    .setAiCoreReady(aiCoreReady)
                    .setOnDeviceLlmInstalled(onDeviceLlmInstalled)
                    .setOnDeviceVisionLlmInstalled(onDeviceVisionLlmInstalled)
                    .setMlKitVisualGrounded(mlKitVisualGrounded)
                    .setHasOcrText(hasOcrText)
                    .setHasLearnedPrior(hasLearnedPrior)
                    .setGeminiLiveReady(geminiLiveReady)
                    .setHasGeminiApiKey(hasGeminiApiKey)
                    .setHasActiveCloudKey(hasActiveCloudKey)
                    .setWorkstationReachable(wsOrTalkReachable)
                    .setAllowCloud(allowCloud)
                    .setPreferLocalFirst(true)
                    .setWebGroundingRequested(webOn)
                    .setUserPrompt(spoken)
                    .setPrimaryLabel(primaryLabel)
                    .build();
            HybridVisionBrainRouter.HybridDecision hybridDecision = HybridVisionBrainRouter.decide(hybridInput);

            ConversationTurnRouter.RouteInput routeInput = new ConversationTurnRouter.RouteInput.Builder()
                    .setHasVisualInput(hasVisualInput)
                    .setGeminiLiveReady(geminiLiveReady)
                    .setHasGeminiApiKey(hasGeminiApiKey)
                    .setHasActiveCloudKey(hasActiveCloudKey)
                    .setWorkstationReachable(workstationReachable)
                    .setTalkBridgeReachable(talkBridgeReachable)
                    .setRomeReachable(romeReachable)
                    .setOnDeviceLlmInstalled(onDeviceLlmInstalled)
                    .setOnDeviceVisionLlmInstalled(onDeviceVisionLlmInstalled)
                    .setAiCoreReady(aiCoreReady)
                    .setPreferLocalFirst(true)
                    .setAllowCloud(allowCloud)
                    .setPreferredMode(ConversationTurnRouter.PreferredMode.HYBRID_LOCAL_FIRST)
                    .build();
            ConversationTurnRouter.RouteDecision legacyDecision = ConversationTurnRouter.decideRoute(routeInput);

            boolean allowWeb = webOn && (!withCamera || !LiveSessionLogic.isLikelyCameraQuestion(spoken));
            String vlmTurnPrompt = LiveSessionLogic.buildLiveVlmTurnPrompt(
                    spoken, safeOcr, safePrior, spatialTag, screenShareOn) + styleGuide;

            WebSearchClient.SearchResult cachedWebRes = null;
            String cachedWebCtx = "";

            for (HybridVisionBrainRouter.ExecutionLane lane : hybridDecision.fallbackOrder) {
                if (!cb.isTurnActive(myTurn)) return;

                if (lane == HybridVisionBrainRouter.ExecutionLane.LOCAL_AICORE_NANO) {
                    if (deviceAi == null || !deviceAi.isReady()) {
                        continue;
                    }
                    Bitmap decodedFallback = null;
                    try {
                        Bitmap visionBmp = (liveFrame != null && !liveFrame.isRecycled()) ? liveFrame : null;
                        if (visionBmp == null && camJpeg != null && camJpeg.length > 0) {
                            decodedFallback = decodeBoundedBitmap(camJpeg, 768);
                            visionBmp = decodedFallback;
                        }
                        if (visionBmp != null && !visionBmp.isRecycled()) {
                            if (effectiveCamReport.isEmpty()) {
                                String rawRep = MediaChatHelper.inspectFrameOffline(visionBmp);
                                effectiveCamReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawRep)
                                        .formatForPromptContext();
                            }
                            long startMs = System.currentTimeMillis();
                            String aiDesc = deviceAi.describeSync(visionBmp, 4_500L);
                            if (!cb.isTurnActive(myTurn)) return;
                            String clean = OnDeviceLlmEngine.enforceZoeSovereignty(aiDesc).trim();
                            if (!clean.isEmpty()
                                    && !LiveViewErgonomics.isBlindOrGenericHallucination(clean, spoken, hasVisualInput)) {
                                cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                        "aicore-gemini-nano", Math.max(0L, System.currentTimeMillis() - startMs));
                                cb.onSimpleReply(myTurn, clean);
                                return;
                            }
                        }
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } catch (Throwable ignored) {
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } finally {
                        if (decodedFallback != null && !decodedFallback.isRecycled()) {
                            decodedFallback.recycle();
                        }
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_VLM) {
                    if (localLlm == null || localModel == null || !onDeviceVisionLlmInstalled) {
                        continue;
                    }
                    Bitmap decodedFallback = null;
                    try {
                        Bitmap visionBmp = (liveFrame != null && !liveFrame.isRecycled()) ? liveFrame : null;
                        if (visionBmp == null && camJpeg != null && camJpeg.length > 0) {
                            decodedFallback = decodeBoundedBitmap(camJpeg, 768);
                            visionBmp = decodedFallback;
                        }
                        if (visionBmp != null && !visionBmp.isRecycled()) {
                            if (effectiveCamReport.isEmpty()) {
                                String rawRep = MediaChatHelper.inspectFrameOffline(visionBmp);
                                effectiveCamReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawRep)
                                        .formatForPromptContext();
                            }
                            String chatMl = OnDeviceLlmEngine.buildChatMlPrompt(
                                    vlmTurnPrompt, sessionHistory, "", "", sisterPrompt);
                            final long startMs = System.currentTimeMillis();
                            final long[] ttftMs = {-1L};
                            final String modelName = localModel.getName();
                            // Buffer TTS emission until generation completes and passes anti-hallucination check.
                            String reply = localLlm.generateStreamingWithOptionalImage(
                                    localModel, chatMl, visionBmp,
                                    (partial, done) -> {
                                        if (!cb.isTurnActive(myTurn)) return;
                                        if (ttftMs[0] < 0L) {
                                            ttftMs[0] = Math.max(0L, System.currentTimeMillis() - startMs);
                                            cb.onTurnRouteTelemetry(myTurn,
                                                    HybridVisionBrainRouter.telemetryLabel(lane), modelName, ttftMs[0]);
                                        }
                                        String safePartial = OnDeviceLlmEngine.enforceZoeSovereignty(partial);
                                        if (!safePartial.isEmpty()) {
                                            cb.onCaptionUpdate(myTurn, safePartial, true);
                                        }
                                    });
                            if (!cb.isTurnActive(myTurn)) return;
                            String clean = OnDeviceLlmEngine.enforceZoeSovereignty(reply).trim();
                            if (!clean.isEmpty()
                                    && !LiveViewErgonomics.isBlindOrGenericHallucination(clean, spoken, hasVisualInput)) {
                                if (ttftMs[0] < 0L) {
                                    cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                            modelName, Math.max(0L, System.currentTimeMillis() - startMs));
                                }
                                cb.onPipelinedFinal(myTurn, clean, 0, sisterKey);
                                return;
                            }
                        }
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } catch (Throwable ignored) {
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } finally {
                        if (decodedFallback != null && !decodedFallback.isRecycled()) {
                            decodedFallback.recycle();
                        }
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.LOCAL_MEDIAPIPE_LLM_GROUNDED) {
                    if (localLlm == null || localModel == null) {
                        continue;
                    }
                    Bitmap decodedFallback = null;
                    try {
                        if (hasVisualInput && effectiveCamReport.isEmpty()) {
                            Bitmap visionBmp = (liveFrame != null && !liveFrame.isRecycled()) ? liveFrame : null;
                            if (visionBmp == null && camJpeg != null && camJpeg.length > 0) {
                                decodedFallback = decodeBoundedBitmap(camJpeg, 768);
                                visionBmp = decodedFallback;
                            }
                            if (visionBmp != null && !visionBmp.isRecycled()) {
                                String rawRep = MediaChatHelper.inspectFrameOffline(visionBmp);
                                effectiveCamReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawRep)
                                        .formatForPromptContext();
                            }
                        }
                        if (allowWeb && allowCloud && cachedWebRes == null) {
                            try {
                                cachedWebRes = WebSearchClient.search(spoken);
                                if (cachedWebRes != null && cachedWebRes.hasSources()) {
                                    cachedWebCtx = AblationDefensiveShield.redactSecretsForEgress(
                                            cachedWebRes.formatContextForPrompt(700)).redactedText;
                                }
                            } catch (Throwable ignored) {}
                        }
                        String chatMl = OnDeviceLlmEngine.buildChatMlPrompt(
                                LiveSessionLogic.buildLiveVoicePrompt(spoken, effectiveCamReport) + styleGuide,
                                sessionHistory, "", cachedWebCtx, sisterPrompt);
                        final long startMs = System.currentTimeMillis();
                        final long[] ttftMs = {-1L};
                        final String modelName = localModel.getName();
                        // Buffer TTS emission until generation finishes and passes anti-hallucination guard.
                        String reply = localLlm.generateStreamingWithOptionalImage(
                                localModel, chatMl, null,
                                (partial, done) -> {
                                    if (!cb.isTurnActive(myTurn)) return;
                                    if (ttftMs[0] < 0L) {
                                        ttftMs[0] = Math.max(0L, System.currentTimeMillis() - startMs);
                                        cb.onTurnRouteTelemetry(myTurn,
                                                HybridVisionBrainRouter.telemetryLabel(lane), modelName, ttftMs[0]);
                                    }
                                    String safePartial = OnDeviceLlmEngine.enforceZoeSovereignty(partial);
                                    if (!safePartial.isEmpty()) {
                                        cb.onCaptionUpdate(myTurn, safePartial, true);
                                    }
                                });
                        if (!cb.isTurnActive(myTurn)) return;
                        String clean = OnDeviceLlmEngine.enforceZoeSovereignty(reply).trim();
                        if (!clean.isEmpty()
                                && !LiveViewErgonomics.isBlindOrGenericHallucination(clean, spoken, hasVisualInput)) {
                            if (ttftMs[0] < 0L) {
                                cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                        modelName, Math.max(0L, System.currentTimeMillis() - startMs));
                            }
                            cb.onPipelinedFinal(myTurn, clean, 0, sisterKey);
                            return;
                        }
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } catch (Throwable ignored) {
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } finally {
                        if (decodedFallback != null && !decodedFallback.isRecycled()) {
                            decodedFallback.recycle();
                        }
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.ESCALATE_GEMINI_LIVE) {
                    if (!allowCloud || !geminiLiveReady || !hasGeminiApiKey) {
                        continue;
                    }
                    cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    if (cb.onGeminiTurnSend(myTurn, vlmTurnPrompt, camJpeg)) {
                        cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                GeminiLiveClient.DEFAULT_LIVE_MODEL, -1L);
                        return;
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_VISION) {
                    if (!allowCloud || !hasGeminiApiKey || camJpeg == null || camJpeg.length == 0) {
                        continue;
                    }
                    cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    try {
                        String model = CloudVisionClient.resolveFastVisionModel(ctx);
                        String safeSys = AblationDefensiveShield.redactSecretsForEgress(sisterPrompt).redactedText;
                        String safeVp = AblationDefensiveShield.redactSecretsForEgress(vlmTurnPrompt).redactedText;
                        final int[] off = {0};
                        final long startMs = System.currentTimeMillis();
                        final long[] ttftMs = {-1L};
                        String reply = CloudVisionClient.askVisionStreaming(
                                geminiKey, model, safeSys, safeVp, sessionHistory, camJpeg,
                                partial -> {
                                    if (!cb.isTurnActive(myTurn)) return;
                                    if (ttftMs[0] < 0L) {
                                        ttftMs[0] = Math.max(0L, System.currentTimeMillis() - startMs);
                                        cb.onTurnRouteTelemetry(myTurn,
                                                HybridVisionBrainRouter.telemetryLabel(lane), model, ttftMs[0]);
                                    }
                                    streamOut(myTurn, partial, off, sisterKey, cb);
                                });
                        if (!cb.isTurnActive(myTurn)) return;
                        String clean = OnDeviceLlmEngine.enforceZoeSovereignty(reply).trim();
                        if (!clean.isEmpty()) {
                            if (ttftMs[0] < 0L) {
                                cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                        model, Math.max(0L, System.currentTimeMillis() - startMs));
                            }
                            cb.onPipelinedFinal(myTurn, clean, off[0], sisterKey);
                            return;
                        }
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } catch (Throwable ignored) {
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.ESCALATE_WORKSTATION_VISION) {
                    if (!allowCloud || !wsOrTalkReachable) {
                        continue;
                    }
                    cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    try {
                        ConversationTurnRouter.TurnRequest vReq = new ConversationTurnRouter.TurnRequest.Builder()
                                .setPrompt(spoken + styleGuide).setImageBytes(camJpeg).setSceneContext(effectiveCamReport)
                                .setSisterKey(sisterKey).setIncludeClaraCheck(claraCheck).setStreamVision(true)
                                .setHistory(sessionHistory).setRouteInput(routeInput).build();
                        final int[] sCount = {0};
                        ConversationTurnRouter.TurnResult vRes = turnRouter.executeWorkstationVisionTurn(vReq, new VisionChatClient.StreamListener() {
                            @Override public void onDelta(String delta, String acc) {
                                if (cb.isTurnActive(myTurn)) cb.onCaptionUpdate(myTurn, acc, true);
                            }
                            @Override public void onSentence(String sentence, int index, String kokoroVoice) {
                                if (cb.isTurnActive(myTurn)) {
                                    sCount[0]++;
                                    cb.onSentenceReady(myTurn, sentence, sisterKey);
                                }
                            }
                        });
                        if (cb.isTurnActive(myTurn) && !vRes.offlineFallback && !vRes.reply.trim().isEmpty()) {
                            cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                    vRes.modelId, vRes.firstTokenMs);
                            if (sCount[0] == 0) cb.onSimpleReply(myTurn, vRes.reply);
                            else cb.onPipelinedFinal(myTurn, vRes.reply, vRes.reply.length(), sisterKey);
                            return;
                        }
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    } catch (Throwable ignored) {
                        cb.onFlushLocalTtsBeforeEscalation(myTurn);
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.ESCALATE_CLOUD_OR_WORKSTATION_TEXT) {
                    if (!allowCloud) {
                        continue;
                    }
                    if (allowWeb && cachedWebRes == null) {
                        try {
                            cachedWebRes = WebSearchClient.search(spoken);
                            if (cachedWebRes != null && cachedWebRes.hasSources()) {
                                cachedWebCtx = AblationDefensiveShield.redactSecretsForEgress(
                                        cachedWebRes.formatContextForPrompt(700)).redactedText;
                            }
                        } catch (Throwable ignored) {}
                    }
                    if (hasActiveCloudKey) {
                        try {
                            String safeSys = AblationDefensiveShield.redactSecretsForEgress(sisterPrompt).redactedText;
                            String safePrompt = AblationDefensiveShield.redactSecretsForEgress(
                                    LiveSessionLogic.buildLiveVoicePrompt(spoken, effectiveCamReport) + styleGuide).redactedText;
                            String cloudModel = MultiAiClient.savedModel(ctx, activeProvider);
                            boolean enableGeminiSearch = (activeProvider == MultiAiClient.Provider.GEMINI) && allowWeb;
                            final int[] off = {0};
                            final long startMs = System.currentTimeMillis();
                            final long[] ttftMs = {-1L};
                            String reply = MultiAiClient.askStreaming(
                                    ctx, activeProvider, safePrompt, sessionHistory, "", cachedWebCtx,
                                    enableGeminiSearch, safeSys,
                                    partial -> {
                                        if (!cb.isTurnActive(myTurn)) return;
                                        if (ttftMs[0] < 0L) {
                                            ttftMs[0] = Math.max(0L, System.currentTimeMillis() - startMs);
                                            cb.onTurnRouteTelemetry(myTurn,
                                                    HybridVisionBrainRouter.telemetryLabel(lane), cloudModel, ttftMs[0]);
                                        }
                                        streamOut(myTurn, partial, off, sisterKey, cb);
                                    });
                            if (!cb.isTurnActive(myTurn)) return;
                            String clean = OnDeviceLlmEngine.enforceZoeSovereignty(reply).trim();
                            if (!clean.isEmpty()) {
                                if (ttftMs[0] < 0L) {
                                    cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                            cloudModel, Math.max(0L, System.currentTimeMillis() - startMs));
                                }
                                cb.onPipelinedFinal(myTurn, clean, off[0], sisterKey);
                                return;
                            }
                            cb.onFlushLocalTtsBeforeEscalation(myTurn);
                        } catch (Throwable ignored) {
                            cb.onFlushLocalTtsBeforeEscalation(myTurn);
                        }
                    }
                    if (wsOrTalkReachable || romeReachable) {
                        try {
                            String wsPromptText = LiveSessionLogic.buildLiveVoicePrompt(spoken, effectiveCamReport)
                                    + (cachedWebCtx.isEmpty() ? "" : ("\nWeb context: " + cachedWebCtx))
                                    + styleGuide;
                            ConversationTurnRouter.TurnRequest tReq = new ConversationTurnRouter.TurnRequest.Builder()
                                    .setPrompt(wsPromptText)
                                    .setSisterKey(sisterKey).setIncludeClaraCheck(claraCheck)
                                    .setRequestedGear(legacyDecision.normalizedChatGear)
                                    .setStudioEndpoint(ElizaGemClient.savedEndpoint(ctx))
                                    .setRomeEndpoint(ElizaGemClient.DEFAULT_ROME_ENDPOINT).setRouteInput(routeInput).build();
                            ConversationTurnRouter.TurnResult tRes = turnRouter.executeWorkstationTextTurn(tReq);
                            if (!cb.isTurnActive(myTurn)) return;
                            if (!tRes.offlineFallback && !tRes.reply.trim().isEmpty()) {
                                String modelId = (tRes.modelId == null || tRes.modelId.isEmpty())
                                        ? tRes.routeUsed.name() : tRes.modelId;
                                cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                        modelId, tRes.firstTokenMs);
                                cb.onSimpleReply(myTurn, tRes.reply);
                                return;
                            }
                        } catch (Throwable ignored) {}
                    }
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED) {
                    Bitmap decodedFallback = null;
                    try {
                        if (effectiveCamReport.isEmpty()) {
                            Bitmap visionBmp = (liveFrame != null && !liveFrame.isRecycled()) ? liveFrame : null;
                            if (visionBmp == null && camJpeg != null && camJpeg.length > 0) {
                                decodedFallback = decodeBoundedBitmap(camJpeg, 768);
                                visionBmp = decodedFallback;
                            }
                            if (visionBmp != null && !visionBmp.isRecycled()) {
                                String rawRep = MediaChatHelper.inspectFrameOffline(visionBmp);
                                effectiveCamReport = AblationDefensiveShield.sanitizeUntrustedVisionText(rawRep)
                                        .formatForPromptContext();
                            }
                        }
                    } catch (Throwable ignored) {
                    } finally {
                        if (decodedFallback != null && !decodedFallback.isRecycled()) {
                            decodedFallback.recycle();
                        }
                    }
                    if (!safePrior.isEmpty() && !effectiveCamReport.contains(safePrior)) {
                        effectiveCamReport = effectiveCamReport.isEmpty() ? safePrior : (effectiveCamReport + " " + safePrior);
                    }
                    String grounded = LiveViewErgonomics.buildGroundedVisualAnswer(
                            effectiveCamReport, arDistMeters, compassDeg, kidFriendly);
                    if (grounded == null || grounded.trim().isEmpty()) {
                        ZoeBrainEngine.BrainReply sysReply = brain.respondAsSister(sisterKey, spoken, claraCheck);
                        grounded = effectiveCamReport.isEmpty()
                                ? (sysReply.claraNote.isEmpty() ? sysReply.reply : (sysReply.reply + " [" + sysReply.claraNote + "]"))
                                : ("Here is what I see right now: " + effectiveCamReport);
                    }
                    cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane), "mlkit-grounded", 0L);
                    cb.onSimpleReply(myTurn, grounded);
                    return;
                } else if (lane == HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM) {
                    if (allowWeb && allowCloud && cachedWebRes == null) {
                        try {
                            cachedWebRes = WebSearchClient.search(spoken);
                        } catch (Throwable ignored) {}
                    }
                    if (cachedWebRes != null && cachedWebRes.hasSources()) {
                        cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane),
                                "web-search-grounding", 0L);
                        cb.onSimpleReply(myTurn, cachedWebRes.formatFallbackAnswer());
                        return;
                    }
                    ZoeBrainEngine.BrainReply sysReply = brain.respondAsSister(sisterKey, spoken, claraCheck);
                    cb.onTurnRouteTelemetry(myTurn, HybridVisionBrainRouter.telemetryLabel(lane), "zoe-stem", 0L);
                    String reply = sysReply.claraNote.isEmpty()
                            ? sysReply.reply
                            : (sysReply.reply + " [" + sysReply.claraNote + "]");
                    cb.onSimpleReply(myTurn, reply);
                    return;
                }
            }

            if (withCamera) {
                cb.onTurnRouteTelemetry(myTurn,
                        HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_MLKIT_GROUNDED),
                        "mlkit-grounded", 0L);
                cb.onSimpleReply(myTurn, LiveViewErgonomics.buildGroundedVisualAnswer(
                        effectiveCamReport, arDistMeters, compassDeg, kidFriendly));
                return;
            }
            ZoeBrainEngine.BrainReply sysReply = brain.respondAsSister(sisterKey, spoken, claraCheck);
            cb.onTurnRouteTelemetry(myTurn,
                    HybridVisionBrainRouter.telemetryLabel(HybridVisionBrainRouter.ExecutionLane.LOCAL_DETERMINISTIC_STEM),
                    "zoe-stem", 0L);
            cb.onSimpleReply(myTurn, sysReply.claraNote.isEmpty()
                    ? sysReply.reply : (sysReply.reply + " [" + sysReply.claraNote + "]"));
        }

        private static Bitmap decodeBoundedBitmap(byte[] jpegBytes, int maxSide) {
            if (jpegBytes == null || jpegBytes.length == 0 || maxSide <= 0) {
                return null;
            }
            try {
                BitmapFactory.Options bounds = new BitmapFactory.Options();
                bounds.inJustDecodeBounds = true;
                BitmapFactory.decodeByteArray(jpegBytes, 0, jpegBytes.length, bounds);
                int largest = Math.max(bounds.outWidth, bounds.outHeight);
                if (largest <= 0) {
                    return null;
                }
                int sample = 1;
                while ((largest / sample) > maxSide * 2) {
                    sample *= 2;
                }
                BitmapFactory.Options opts = new BitmapFactory.Options();
                opts.inSampleSize = sample;
                Bitmap raw = BitmapFactory.decodeByteArray(jpegBytes, 0, jpegBytes.length, opts);
                if (raw == null) {
                    return null;
                }
                return MediaChatHelper.scaleDown(raw, maxSide);
            } catch (Throwable ignored) {
                return null;
            }
        }

        private static void streamOut(long myTurn, String fullSoFar, int[] off, String sisterKey, TurnCallbacks cb) {
            if (!cb.isTurnActive(myTurn) || fullSoFar == null || fullSoFar.isEmpty()) return;
            cb.onStreamingDelta(myTurn, fullSoFar, off, sisterKey);
        }
    }

    static final class TtsBridge {
        interface Host {
            boolean isAlive();
            boolean useNativeVoice();
            float kidRateScale();
            void onSpeakingState(boolean speaking, String badge);
        }

        private TextToSpeech tts;
        private boolean ttsReady;
        private final Object latchLock = new Object();
        private volatile CountDownLatch activeLatch;
        private volatile String activeUttId = "";
        private long lastSpeakGeneration = -1L;
        private float lastAppliedPitch = Float.NaN;
        private float lastAppliedRate = Float.NaN;

        void init(Context ctx, LiveTtsPipeline pipeline, String initialSisterKey, Host host) {
            lastSpeakGeneration = -1L;
            lastAppliedPitch = Float.NaN;
            lastAppliedRate = Float.NaN;
            pipeline.setKokoroEndpoint(ElizaGemClient.DEFAULT_KOKORO_ENDPOINT);
            pipeline.setKokoroEnabled(!host.useNativeVoice());
            pipeline.setFallbackSpeaker(new LiveTtsPipeline.FallbackSpeaker() {
                @Override
                public boolean speakBlocking(String text, String sisterKey, long generationId, AtomicLong currentGeneration) {
                    if (host.useNativeVoice() || !ttsReady || tts == null || generationId != currentGeneration.get()) return false;
                    applyVoice(SisterRegistry.resolveOrDefault(sisterKey), host.kidRateScale());
                    int queueMode = (generationId != lastSpeakGeneration)
                            ? TextToSpeech.QUEUE_FLUSH
                            : TextToSpeech.QUEUE_ADD;
                    lastSpeakGeneration = generationId;
                    CountDownLatch latch = new CountDownLatch(1);
                    String uttId = generationId + ":" + System.nanoTime();
                    synchronized (latchLock) { activeLatch = latch; activeUttId = uttId; }
                    if (tts.speak(text, queueMode, null, uttId) != TextToSpeech.SUCCESS) {
                        latch.countDown();
                        return false;
                    }
                    try {
                        while (!latch.await(60L, TimeUnit.MILLISECONDS)) {
                            if (generationId != currentGeneration.get() || !host.isAlive()) {
                                try { tts.stop(); } catch (Exception ignored) {}
                                latch.countDown();
                                break;
                            }
                        }
                    } catch (InterruptedException ignored) {
                        try { tts.stop(); } catch (Exception ignored2) {}
                        Thread.currentThread().interrupt();
                    }
                    return true;
                }
                @Override
                public void stop() {
                    lastSpeakGeneration = -1L;
                    if (tts != null) { try { tts.stop(); } catch (Exception ignored) {} }
                    CountDownLatch l = activeLatch;
                    if (l != null) l.countDown();
                }
            });
            pipeline.setListener(new LiveTtsPipeline.Listener() {
                @Override public void onSpeakingStarted(String sisterKey) {
                    host.onSpeakingState(true, SisterRegistry.resolveOrDefault(sisterKey).name.toUpperCase(Locale.US) + " IS SPEAKING");
                }
                @Override public void onSpeakingFinished() {
                    host.onSpeakingState(false, null);
                }
            });
            tts = new TextToSpeech(ctx, st -> {
                ttsReady = st == TextToSpeech.SUCCESS;
                if (ttsReady && tts != null) {
                    try {
                        tts.setAudioAttributes(new AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                .build());
                    } catch (Exception ignored) {}
                    tts.setLanguage(Locale.US);
                    applyVoice(SisterRegistry.resolveOrDefault(initialSisterKey), host.kidRateScale());
                    tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                        @Override public void onStart(String id) {}
                        @Override public void onDone(String id) { release(id); }
                        @Override public void onError(String id) { release(id); }
                        @Override public void onStop(String id, boolean interrupted) { release(id); }
                    });
                }
            });
        }

        private void release(String id) {
            synchronized (latchLock) {
                if (id != null && id.equals(activeUttId) && activeLatch != null) activeLatch.countDown();
            }
        }

        void applyVoice(SisterRegistry.SisterSpec spec, float kidScale) {
            if (!ttsReady || tts == null || spec == null) return;
            float targetPitch = ZoeNativeVoice.androidTtsPitch(spec);
            float targetRate = ZoeNativeVoice.androidTtsRate(spec) * kidScale;
            try {
                if (!Float.isFinite(lastAppliedPitch) || Math.abs(targetPitch - lastAppliedPitch) > 0.005f) {
                    tts.setPitch(targetPitch);
                    lastAppliedPitch = targetPitch;
                }
                if (!Float.isFinite(lastAppliedRate) || Math.abs(targetRate - lastAppliedRate) > 0.005f) {
                    tts.setSpeechRate(targetRate);
                    lastAppliedRate = targetRate;
                }
            } catch (Exception ignored) {}
        }

        void shutdown() {
            lastSpeakGeneration = -1L;
            lastAppliedPitch = Float.NaN;
            lastAppliedRate = Float.NaN;
            if (tts != null) { try { tts.shutdown(); } catch (Exception ignored) {} tts = null; }
            ttsReady = false;
        }
    }

    static final class CuriosityHelper {
        interface Host {
            boolean isTurnActive(long turn);
            void onVisualData(String report, byte[] jpeg);
            void onSimpleReply(long turn, String reply);
            default void onVisualMeta(String ocrSnippet, String learnedHint) {}
        }

        private final Object lock = new Object();
        private Bitmap pendingCrop;
        private long askedMs;

        void save(Bitmap crop) {
            if (crop == null || crop.isRecycled()) return;
            Bitmap compact = crop.copy(Bitmap.Config.ARGB_8888, false);
            synchronized (lock) {
                if (pendingCrop != null && !pendingCrop.isRecycled()) pendingCrop.recycle();
                pendingCrop = compact;
                askedMs = System.currentTimeMillis();
            }
        }

        Bitmap takeIfFresh() {
            synchronized (lock) {
                if (pendingCrop == null || pendingCrop.isRecycled()) return null;
                if ((System.currentTimeMillis() - askedMs) > 30_000L) {
                    pendingCrop.recycle(); pendingCrop = null; return null;
                }
                Bitmap out = pendingCrop; pendingCrop = null; return out;
            }
        }

        void clear() {
            synchronized (lock) {
                if (pendingCrop != null && !pendingCrop.isRecycled()) pendingCrop.recycle();
                pendingCrop = null;
            }
        }

        void settleBox(Context ctx, long myTurn, Bitmap boxCrop, int step, boolean kidFriendly, Host host) {
            try {
                save(boxCrop);
                String report = MediaChatHelper.inspectFrameOffline(boxCrop);
                String learned = VisionPriorStore.buildSilentExploreContext(ctx, boxCrop);
                byte[] jpeg = MediaChatHelper.bitmapToJpeg(boxCrop, 84);
                host.onVisualData(learned.isEmpty() ? report : (report + " " + learned), jpeg);
                if (!host.isTurnActive(myTurn)) return;
                String q = ArExploreBrain.buildNaturalCuriousQuestion(
                        report, ExploreDecisionEngine.extractCleanLearnedName(learned), 1.0f, step, kidFriendly);
                host.onSimpleReply(myTurn, q.trim());
            } catch (Throwable ignored) {
            } finally { if (boxCrop != null && !boxCrop.isRecycled()) boxCrop.recycle(); }
        }

        void investigateTogether(long myTurn, String rawSpoken, Bitmap freshCrop,
                                 boolean workstationReachable, VisionChatClient visionClient,
                                 String sisterKey, boolean kidFriendly, Host host) {
            String report = "", shape = "", color = "";
            byte[] jpeg = null;
            try {
                if (freshCrop != null && !freshCrop.isRecycled()) {
                    report = MediaChatHelper.inspectFrameOffline(freshCrop);
                    FramePalette.Analysis pal = FramePalette.analyzeBitmap(freshCrop);
                    if (pal != null) color = MediaChatHelper.formatDistinctColorNames(pal.names);
                    PatentReverseImageEngine.VisualSignature sig = PatentReverseImageEngine.extractFromBitmap(freshCrop, true);
                    if (sig != null && sig.shapeSummary != null) shape = sig.shapeSummary;
                    jpeg = MediaChatHelper.bitmapToJpeg(freshCrop, 82);
                    save(freshCrop);
                }
            } catch (Throwable ignored) {
            } finally { if (freshCrop != null && !freshCrop.isRecycled()) freshCrop.recycle(); }
            if (!host.isTurnActive(myTurn)) return;
            if (jpeg != null && workstationReachable) {
                try {
                    String p = "The user said '" + rawSpoken + "' about the framed object. Start with 'Let's figure it out together!' and share 1 or 2 concrete visual clues.";
                    VisionChatClient.VisionChatResult res = visionClient.chatVision(p, jpeg, sisterKey, report);
                    if (host.isTurnActive(myTurn) && !res.reply.trim().isEmpty()) {
                        host.onSimpleReply(myTurn, res.reply);
                        return;
                    }
                } catch (Exception ignored) {}
            }
            host.onSimpleReply(myTurn, ArExploreBrain.buildLetsFigureItOutReply(report, shape, color, kidFriendly));
        }

        static void teachBitmap(Context ctx, long myTurn, Bitmap bmp, String label, String src, String successMsg, Host host) {
            try {
                VisionPriorStore.teach(ctx, label, PatentReverseImageEngine.extractFromBitmap(bmp, true), src, "", "");
                host.onSimpleReply(myTurn, successMsg);
            } finally { if (bmp != null && !bmp.isRecycled()) bmp.recycle(); }
        }

        boolean handleArVoiceReply(Context ctx, String spoken, boolean useHeavy6Dof, CameraFrameBufferPool pool,
                                   boolean useFront, LiveHudOverlayView hud, boolean workstationReachable,
                                   VisionChatClient visionClient, String sisterKey, boolean kidFriendly,
                                   ExecutorService exec, AtomicLong turnCounter, Runnable onStartFiguring, Host host) {
            if (ArExploreBrain.isDontKnowReply(spoken)) {
                Bitmap boxCrop = takeIfFresh();
                if (boxCrop == null && !useHeavy6Dof) {
                    boxCrop = hud.getFrozenBoxCrop(pool, useFront,
                            hud.observationBoxView.getBoxLeftNorm(), hud.observationBoxView.getBoxTopNorm(),
                            hud.observationBoxView.getBoxRightNorm(), hud.observationBoxView.getBoxBottomNorm());
                }
                if (boxCrop != null) {
                    final long turn = turnCounter.incrementAndGet();
                    onStartFiguring.run();
                    final Bitmap crop = boxCrop;
                    exec.execute(() -> investigateTogether(turn, spoken, crop, workstationReachable, visionClient, sisterKey, kidFriendly, host));
                    return true;
                }
            }
            String answerName = ArExploreBrain.extractUserAnswerObjectName(spoken);
            if (!answerName.isEmpty()) {
                Bitmap answeredCrop = takeIfFresh();
                if (answeredCrop != null) {
                    final long turn = turnCounter.incrementAndGet();
                    exec.execute(() -> teachBitmap(ctx, turn, answeredCrop, answerName,
                            "zoe_explore_curiosity", "Got it, " + answerName + "! Saved to visual memory.", host));
                    return true;
                }
            }
            return false;
        }
    }

    static ExploreAccessibility.Settings toggleA11yAction(Context ctx, ExploreAccessibility.Settings cur, HudAction action) {
        ExploreAccessibility.Settings next = switch (action) {
            case TOGGLE_KID_MODE -> cur.withKidFriendly(!cur.kidFriendly);
            case TOGGLE_TYPE_BAR -> cur.withTypeBar(!cur.showTypeBar);
            case TOGGLE_BIG_CAPTIONS -> cur.withLargeCaptions(!cur.largeCaptions);
            case TOGGLE_HAPTICS -> cur.withHapticCues(!cur.hapticCues);
            case TOGGLE_SOUND_RADAR -> cur.withVisualSoundRadar(!cur.visualSoundRadar);
            case TOGGLE_AUDIO_SONAR -> cur.withAudioFirstNarration(!cur.audioFirstNarration);
            default -> null;
        };
        if (next != null) ExploreAccessibility.save(ctx, next);
        return next;
    }

    void fadeOutIdleCaptionIfNeeded(boolean fullScreen, boolean largeCaptions, OrbState orbState) {
        if (fullScreen && !largeCaptions && (orbState == OrbState.IDLE || orbState == OrbState.LISTENING)) {
            captionView.animate().alpha(0f).setDuration(260L).withEndAction(() -> {
                if (fullScreen && !largeCaptions) {
                    captionView.setVisibility(View.GONE);
                    captionView.setAlpha(1f);
                }
            }).start();
        }
    }

    void setArObservationVisible(boolean visible, boolean soundRadar) {
        setArObservationVisible(visible, soundRadar, false);
    }

    void setArObservationVisible(boolean visible, boolean soundRadar, boolean heavyArCore6Dof) {
        if (visible) {
            if (heavyArCore6Dof) {
                cameraPreview.setVisibility(View.GONE);
                clearFrozenFrame();
                observationBoxView.setActive(false);
                observationBoxView.setVisibility(View.GONE);
                spatialOverlayView.setActive(false);
                spatialOverlayView.setVisibility(View.GONE);
                arSurfaceHost.setVisibility(View.VISIBLE);
            } else {
                arSurfaceHost.setVisibility(View.GONE);
                arSurfaceHost.removeAllViews();
                cameraPreview.setVisibility(View.VISIBLE);
                spatialOverlayView.setVisualSoundRadarEnabled(soundRadar);
                spatialOverlayView.setVisibility(View.VISIBLE);
                spatialOverlayView.setActive(true);
                observationBoxView.setVisibility(View.VISIBLE);
                observationBoxView.setVisualSoundRadarEnabled(soundRadar);
                observationBoxView.setActive(true);
            }
        } else {
            arSurfaceHost.setVisibility(View.GONE);
            arSurfaceHost.removeAllViews();
            spatialOverlayView.setActive(false);
            spatialOverlayView.setVisibility(View.GONE);
            clearFrozenFrame();
            observationBoxView.setActive(false);
            observationBoxView.setVisibility(View.GONE);
        }
    }

    static final class BridgeState {
        private static final String DEFAULT_LLAMA_SERVER_ENDPOINT = "http://127.0.0.1:8080";
        volatile boolean workstationReachable;
        volatile boolean talkBridgeReachable;
        volatile boolean kokoroReachable;
        volatile boolean romeReachable;
        volatile boolean llamaServerReachable;
        volatile boolean geminiLiveActive;
        volatile long geminiLiveTurnId = -1L;
        final StringBuilder geminiBuffer = new StringBuilder();
        final int[] geminiOffset = {0};

        void probe(Context ctx, ElizaGemClient studioClient) {
            kokoroReachable = studioClient.isLoopbackReachable(ElizaGemClient.DEFAULT_KOKORO_ENDPOINT, "/api/status");
            talkBridgeReachable = studioClient.isLoopbackReachable(ElizaGemClient.DEFAULT_TALK_BRIDGE_ENDPOINT, "/api/status");
            romeReachable = studioClient.isLoopbackReachable(ElizaGemClient.DEFAULT_ROME_ENDPOINT, "/api/rome/zoeverse");
            llamaServerReachable = studioClient.isLoopbackReachable(DEFAULT_LLAMA_SERVER_ENDPOINT, "/health");
            boolean studioOk;
            try {
                studioClient.fetchStatusQuick(ElizaGemClient.savedEndpoint(ctx));
                studioOk = true;
            } catch (Exception ignored) {
                studioOk = false;
            }
            workstationReachable = studioOk || talkBridgeReachable;
        }

        String badge(GeminiLiveClient geminiClient, boolean spatialFieldOn) {
            return badge(geminiClient, spatialFieldOn, null, null);
        }

        String badge(GeminiLiveClient geminiClient, boolean spatialFieldOn,
                     DeviceAiController deviceAi, HardwareCapabilityProfile hwProfile) {
            if (geminiLiveActive && geminiClient != null && geminiClient.isSetupReady()) return "LIVE · GEMINI WS";
            if (workstationReachable) return kokoroReachable ? "LIVE · KOKORO :8766" : "LIVE · VISION";
            if (llamaServerReachable) return "LIVE · LOCAL :8080";
            if (spatialFieldOn) return "LIVE · FIELD";
            boolean hybridLocalReady = (deviceAi != null && deviceAi.isReady())
                    || (hwProfile != null && hwProfile.snapshot != null
                        && (hwProfile.snapshot.aiCoreReady
                            || hwProfile.snapshot.localBrainTier == DeviceAiController.LocalBrainTier.AICORE_GEMINI_NANO
                            || hwProfile.snapshot.localBrainTier == DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_VLM
                            || hwProfile.snapshot.localBrainTier == DeviceAiController.LocalBrainTier.LOCAL_MEDIAPIPE_LLM_HYBRID));
            if (hybridLocalReady) return "LIVE · HYBRID LOCAL";
            return "LIVE · OFFLINE";
        }

        void connectGeminiWs(Context ctx, GeminiLiveClient client, String sisterKey,
                             TurnRouterHelper.TurnCallbacks cb, Runnable onInterruptedUi) {
            String key = MultiAiClient.savedKey(ctx, MultiAiClient.Provider.GEMINI);
            if (key == null || key.trim().isEmpty() || client.isConnected()) return;
            try {
                client.connect(key, GeminiLiveClient.DEFAULT_LIVE_MODEL,
                        ZoeBrainEngine.buildSisterSystemPrompt(sisterKey), new GeminiLiveClient.Listener() {
                            @Override public void onSetupComplete() { geminiLiveActive = true; }
                            @Override public void onTextDelta(String delta) {
                                long t = geminiLiveTurnId;
                                if (t > 0 && cb.isTurnActive(t)) {
                                    String snapshot;
                                    boolean firstDelta;
                                    synchronized (geminiBuffer) {
                                        firstDelta = geminiBuffer.length() == 0;
                                        geminiBuffer.append(delta);
                                        snapshot = geminiBuffer.toString();
                                    }
                                    if (firstDelta) {
                                        cb.onGeminiFirstDelta(t);
                                    }
                                    cb.onStreamingDelta(t, snapshot, geminiOffset, sisterKey);
                                }
                            }
                            @Override public void onTurnComplete() {
                                long t = geminiLiveTurnId;
                                geminiLiveTurnId = -1L;
                                String finalText;
                                int startOffset;
                                synchronized (geminiBuffer) {
                                    finalText = geminiBuffer.toString();
                                    startOffset = geminiOffset[0];
                                    geminiBuffer.setLength(0);
                                    geminiOffset[0] = 0;
                                }
                                if (t > 0 && cb.isTurnActive(t)) {
                                    cb.onPipelinedFinal(t, finalText, startOffset, sisterKey);
                                }
                            }
                            @Override public void onInterrupted() {
                                geminiLiveTurnId = -1L;
                                synchronized (geminiBuffer) {
                                    geminiBuffer.setLength(0);
                                    geminiOffset[0] = 0;
                                }
                                onInterruptedUi.run();
                            }
                            @Override public void onClosed(String reason) {
                                long t = geminiLiveTurnId;
                                geminiLiveActive = false;
                                geminiLiveTurnId = -1L;
                                String partial;
                                int startOffset;
                                synchronized (geminiBuffer) {
                                    partial = geminiBuffer.toString();
                                    startOffset = geminiOffset[0];
                                    geminiBuffer.setLength(0);
                                    geminiOffset[0] = 0;
                                }
                                if (t > 0 && cb.isTurnActive(t)) {
                                    cb.onGeminiWsClosed(t, partial, startOffset, reason);
                                }
                            }
                        });
            } catch (Exception ignored) { geminiLiveActive = false; }
        }

        static void analyzeKeyframe(Context ctx, Bitmap frameCopy, CameraFrameBufferPool pool,
                                    LiveVisionStreamEngine visionStream, long sampleMs, double delta,
                                    AtomicBoolean busyFlag, CuriosityHelper.Host out, Runnable uiHudUpdate) {
            try {
                String base = MediaChatHelper.inspectFrameOffline(frameCopy);
                String learned = VisionPriorStore.buildSilentExploreContext(ctx, frameCopy);
                String combined = learned.isEmpty() ? base : (base + " " + learned);
                String safeCombined = AblationDefensiveShield.sanitizeUntrustedVisionText(combined)
                        .formatForPromptContext();
                String safeOcr = AblationDefensiveShield.sanitizeUntrustedVisionText(
                        ArExploreBrain.extractOcrSnippet(base)).sanitizedText;
                String safeLearned = AblationDefensiveShield.sanitizeUntrustedVisionText(learned).sanitizedText;
                out.onVisualData(safeCombined, pool.encodeLatestJpeg(78));
                out.onVisualMeta(safeOcr, safeLearned);
                visionStream.recordObservation(sampleMs, ArExploreBrain.extractPrimaryLabel(base),
                        safeOcr, "", learned, delta);
                uiHudUpdate.run();
            } catch (Throwable ignored) {
            } finally {
                if (!frameCopy.isRecycled()) frameCopy.recycle();
                busyFlag.set(false);
            }
        }
    }
}
