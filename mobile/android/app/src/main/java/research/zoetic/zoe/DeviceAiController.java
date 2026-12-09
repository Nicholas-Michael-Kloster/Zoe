package research.zoetic.zoe;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import com.google.common.util.concurrent.FutureCallback;
import com.google.common.util.concurrent.Futures;
import com.google.mlkit.genai.common.DownloadCallback;
import com.google.mlkit.genai.common.FeatureStatus;
import com.google.mlkit.genai.common.GenAiException;
import com.google.mlkit.genai.imagedescription.ImageDescriber;
import com.google.mlkit.genai.imagedescription.ImageDescriberOptions;
import com.google.mlkit.genai.imagedescription.ImageDescription;
import com.google.mlkit.genai.imagedescription.ImageDescriptionRequest;
import com.google.mlkit.genai.imagedescription.ImageDescriptionResult;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;

final class DeviceAiController {
    private static final String TAG_DIAG = "ZOE_AICORE_DIAG";
    private static final String AICORE_PACKAGE = "com.google.android.aicore";
    private static final String AICORE_SERVICE = "com.google.android.apps.aicore.service.AiCoreService";
    private static final String AICORE_MULTIUSER_SERVICE = "com.google.android.apps.aicore.service.multiuser.AiCoreMultiUserService";
    private static final String ACTION_AICORE_BIND = "com.google.android.apps.aicore.service.BIND_SERVICE";
    private static final String ACTION_ON_DEVICE_INTELLIGENCE = "android.service.ondeviceintelligence.OnDeviceIntelligenceService";
    private static final String FEATURE_AICORE_GMS_ONBOARDED = "com.google.android.feature.AICORE_GMS_ONBOARDED";
    private static final int MAX_DESCRIBE_BITMAP_SIDE_PX = 1024;
    static final long MIN_LITERT_MODEL_BYTES = 1_000_000L;
    private static final String DEFAULT_PACKAGE_NAME = "research.zoetic.zoe";
    private static final String ZOE_MODELS_SUBDIR = "zoe_models";
    private static final String LITERT_MODELS_SUBDIR = "litert_models";
    private static final Executor DIRECT_EXECUTOR = Runnable::run;

    static final class OfflineModelReadiness {
        final boolean modelPresent;
        final String discoveredPath;
        final String discoveredFileName;
        final long discoveredBytes;
        final String modelFormat;
        final boolean nativeVisionCapable;
        final int undersizedCandidateCount;
        final List<String> scannedDirectories;
        final String recommendedPushDir;
        final String adbPushCommand;
        final String summary;
        final boolean advisoryOnly = OperationalMetacognition.ADVISORY_ONLY;
        final boolean clinicalActionAuthorized = OperationalMetacognition.CLINICAL_ACTION_AUTHORIZED;
        final boolean sentienceClaimed = OperationalMetacognition.SENTIENCE_CLAIMED;

        OfflineModelReadiness(
                boolean modelPresent,
                String discoveredPath,
                String discoveredFileName,
                long discoveredBytes,
                String modelFormat,
                boolean nativeVisionCapable,
                int undersizedCandidateCount,
                List<String> scannedDirectories,
                String recommendedPushDir,
                String adbPushCommand,
                String summary) {
            this.modelPresent = modelPresent;
            this.discoveredPath = discoveredPath == null ? "" : discoveredPath;
            this.discoveredFileName = discoveredFileName == null ? "" : discoveredFileName;
            this.discoveredBytes = Math.max(0L, discoveredBytes);
            this.modelFormat = modelFormat == null ? "none" : modelFormat;
            this.nativeVisionCapable = nativeVisionCapable;
            this.undersizedCandidateCount = Math.max(0, undersizedCandidateCount);
            this.scannedDirectories = scannedDirectories == null
                    ? Collections.emptyList()
                    : Collections.unmodifiableList(new ArrayList<>(scannedDirectories));
            this.recommendedPushDir = recommendedPushDir == null ? "" : recommendedPushDir;
            this.adbPushCommand = adbPushCommand == null ? "" : adbPushCommand;
            this.summary = summary == null ? "" : summary;
        }

        String formatReport() {
            StringBuilder sb = new StringBuilder();
            sb.append("Status: ")
                    .append(modelPresent
                            ? "STAGED (" + modelFormat + ")"
                            : "NOT STAGED (deterministic offline mode)");
            sb.append('\n').append(summary);
            if (modelPresent) {
                sb.append("\nModel path: ").append(discoveredPath);
            } else {
                sb.append("\n1-step stage: ").append(adbPushCommand);
            }
            sb.append("\nScanned directories (").append(scannedDirectories.size()).append("):");
            for (String dir : scannedDirectories) {
                sb.append("\n  - ").append(dir);
            }
            sb.append("\nFlags: advisory_only=").append(advisoryOnly)
                    .append(" · sentience_claimed=").append(sentienceClaimed)
                    .append(" · clinical_action_authorized=").append(clinicalActionAuthorized);
            return sb.toString();
        }
    }

    enum AiCoreStatus {
        READY,
        DOWNLOADABLE,
        DOWNLOADING,
        SERVICE_UNAVAILABLE,
        STUB_PREBUILT,
        SERVICE_MISSING,
        DISABLED,
        PACKAGE_MISSING
    }

    enum LocalBrainTier {
        AICORE_GEMINI_NANO,
        LOCAL_MEDIAPIPE_VLM,
        LOCAL_MEDIAPIPE_LLM_HYBRID,
        LOCAL_MLKIT_VISION_STEM
    }

    static final class DiagnosticReport {
        final String deviceModel;
        final int apiLevel;
        final boolean aiCorePackageInstalled;
        final String aiCoreVersionName;
        final long aiCoreVersionCode;
        final boolean aiCoreApplicationEnabled;
        final boolean stubPackageDetected;
        final boolean bindServiceResolved;
        final boolean onDeviceIntelligenceResolved;
        final boolean gmsOnboardedFeature;
        final int mlKitFeatureStatus;
        final AiCoreStatus aiCoreStatus;
        final boolean localLlmInstalled;
        final boolean localLlmNativeVision;
        final String localLlmModelLabel;
        final LocalBrainTier activeLocalBrainTier;
        final String userReason;

        DiagnosticReport(
                String deviceModel,
                int apiLevel,
                boolean aiCorePackageInstalled,
                String aiCoreVersionName,
                long aiCoreVersionCode,
                boolean aiCoreApplicationEnabled,
                boolean stubPackageDetected,
                boolean bindServiceResolved,
                boolean onDeviceIntelligenceResolved,
                boolean gmsOnboardedFeature,
                int mlKitFeatureStatus,
                AiCoreStatus aiCoreStatus,
                boolean localLlmInstalled,
                boolean localLlmNativeVision,
                String localLlmModelLabel,
                LocalBrainTier activeLocalBrainTier,
                String userReason) {
            this.deviceModel = deviceModel == null ? "" : deviceModel;
            this.apiLevel = apiLevel;
            this.aiCorePackageInstalled = aiCorePackageInstalled;
            this.aiCoreVersionName = aiCoreVersionName == null ? "" : aiCoreVersionName;
            this.aiCoreVersionCode = aiCoreVersionCode;
            this.aiCoreApplicationEnabled = aiCoreApplicationEnabled;
            this.stubPackageDetected = stubPackageDetected;
            this.bindServiceResolved = bindServiceResolved;
            this.onDeviceIntelligenceResolved = onDeviceIntelligenceResolved;
            this.gmsOnboardedFeature = gmsOnboardedFeature;
            this.mlKitFeatureStatus = mlKitFeatureStatus;
            this.aiCoreStatus = aiCoreStatus == null ? AiCoreStatus.PACKAGE_MISSING : aiCoreStatus;
            this.localLlmInstalled = localLlmInstalled;
            this.localLlmNativeVision = localLlmNativeVision;
            this.localLlmModelLabel = localLlmModelLabel == null ? "" : localLlmModelLabel;
            this.activeLocalBrainTier = activeLocalBrainTier == null
                    ? LocalBrainTier.LOCAL_MLKIT_VISION_STEM : activeLocalBrainTier;
            this.userReason = userReason == null ? "" : userReason;
        }

        String compactBadge() {
            String modelTag = deviceModel.isEmpty() ? "Android" : deviceModel;
            String localTag = localTierShortLabel();
            switch (aiCoreStatus) {
                case READY:
                    return "AICore Ready (Gemini Nano)";
                case DOWNLOADABLE:
                    return "AICore Downloadable · Local: " + localTag;
                case DOWNLOADING:
                    return "AICore Downloading · Local: " + localTag;
                case STUB_PREBUILT:
                    return "AICore Stub (" + modelTag + ") · Local: " + localTag;
                case SERVICE_MISSING:
                    return "AICore No Service (" + modelTag + ") · Local: " + localTag;
                case DISABLED:
                    return "AICore Disabled · Local: " + localTag;
                case PACKAGE_MISSING:
                    return "AICore Absent · Local: " + localTag;
                case SERVICE_UNAVAILABLE:
                default:
                    return "AICore Unavailable · Local: " + localTag;
            }
        }

        String toTelemetryLine() {
            return String.format(
                    Locale.US,
                    "device=%s api=%d status=%s installed=%s enabled=%s stub=%s version=%s code=%d bindSvc=%s onDeviceIntel=%s gmsOnboarded=%s mlkitStatus=%d localLlm=%s nativeVlm=%s localTier=%s",
                    sanitizeToken(deviceModel),
                    apiLevel,
                    aiCoreStatus.name(),
                    aiCorePackageInstalled,
                    aiCoreApplicationEnabled,
                    stubPackageDetected,
                    sanitizeToken(aiCoreVersionName),
                    aiCoreVersionCode,
                    bindServiceResolved,
                    onDeviceIntelligenceResolved,
                    gmsOnboardedFeature,
                    mlKitFeatureStatus,
                    localLlmInstalled,
                    localLlmNativeVision,
                    activeLocalBrainTier.name());
        }

        private String localTierShortLabel() {
            switch (activeLocalBrainTier) {
                case AICORE_GEMINI_NANO:
                    return "Gemini Nano";
                case LOCAL_MEDIAPIPE_VLM:
                    return (localLlmModelLabel.isEmpty() ? "MediaPipe VLM" : localLlmModelLabel) + " + ML Kit";
                case LOCAL_MEDIAPIPE_LLM_HYBRID:
                    return (localLlmModelLabel.isEmpty() ? "Local LLM" : localLlmModelLabel) + " + ML Kit";
                case LOCAL_MLKIT_VISION_STEM:
                default:
                    return "ML Kit + Stem";
            }
        }

        private static String sanitizeToken(String value) {
            if (value == null || value.trim().isEmpty()) {
                return "none";
            }
            return value.trim().replaceAll("\\s+", "_");
        }
    }

    interface StatusListener {
        void onStatus(String status);
    }

    private static volatile int lastProbedMlKitStatus = -1;

    private final Context appContext;
    private final ImageDescriber describer;
    private final boolean aiCorePresent;
    private final String diagnostic;
    private final ExecutorService workerExecutor;
    private final StatusListener listener;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable statusTimeout;
    private final Set<CountDownLatch> activeSyncWaiters = ConcurrentHashMap.newKeySet();

    private volatile DiagnosticReport lastReport;
    private volatile boolean ready;
    private volatile boolean closed;

    DeviceAiController(Context context, StatusListener listener) {
        this.appContext = context == null ? null : context.getApplicationContext();
        this.listener = listener;
        this.workerExecutor = Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r, "zoe-device-ai");
            t.setDaemon(true);
            return t;
        });
        this.lastReport = inspectRuntime(this.appContext);
        this.aiCorePresent = hasRealAiCoreService(this.appContext);
        this.diagnostic = runtimeDiagnostic(this.appContext);
        this.describer = (aiCorePresent && this.appContext != null)
                ? ImageDescription.getClient(ImageDescriberOptions.builder(this.appContext).build())
                : null;
        this.statusTimeout = () -> {
            if (!closed) {
                postListenerStatus(
                        "On-device Gemini Nano (AICore) did not respond within 10 seconds. "
                                + localFallbackSentence(lastReport));
            }
        };
    }

    static boolean isStubVersionName(String versionName) {
        return versionName != null && versionName.toLowerCase(Locale.US).contains("stub");
    }

    static DiagnosticReport classifyDiagnostic(
            boolean installed,
            String versionName,
            long versionCode,
            boolean enabled,
            boolean bindServiceResolved,
            boolean onDeviceIntelResolved,
            boolean gmsOnboarded,
            int mlKitStatus,
            boolean localLlmInstalled,
            boolean localLlmNativeVision,
            String localLlmModelLabel,
            String deviceModel,
            int apiLevel) {
        String safeModel = (deviceModel == null || deviceModel.trim().isEmpty()) ? "Android" : deviceModel.trim();
        String safeVersion = versionName == null ? "" : versionName.trim();
        String safeLlmLabel = localLlmModelLabel == null ? "" : localLlmModelLabel.trim();
        boolean stubDetected = installed && isStubVersionName(safeVersion);

        AiCoreStatus status;
        if (!installed) {
            status = AiCoreStatus.PACKAGE_MISSING;
        } else if (!enabled) {
            status = AiCoreStatus.DISABLED;
        } else if (stubDetected && !bindServiceResolved && !onDeviceIntelResolved) {
            status = AiCoreStatus.STUB_PREBUILT;
        } else if (!bindServiceResolved && !onDeviceIntelResolved) {
            status = AiCoreStatus.SERVICE_MISSING;
        } else if (mlKitStatus == FeatureStatus.AVAILABLE) {
            status = AiCoreStatus.READY;
        } else if (mlKitStatus == FeatureStatus.DOWNLOADABLE) {
            status = AiCoreStatus.DOWNLOADABLE;
        } else if (mlKitStatus == FeatureStatus.DOWNLOADING) {
            status = AiCoreStatus.DOWNLOADING;
        } else {
            status = AiCoreStatus.SERVICE_UNAVAILABLE;
        }

        LocalBrainTier localTier;
        if (status == AiCoreStatus.READY) {
            localTier = LocalBrainTier.AICORE_GEMINI_NANO;
        } else if (localLlmInstalled && localLlmNativeVision) {
            localTier = LocalBrainTier.LOCAL_MEDIAPIPE_VLM;
        } else if (localLlmInstalled) {
            localTier = LocalBrainTier.LOCAL_MEDIAPIPE_LLM_HYBRID;
        } else {
            localTier = LocalBrainTier.LOCAL_MLKIT_VISION_STEM;
        }

        String fallbackName = describeFallbackTier(localTier, safeLlmLabel);
        String reason;
        switch (status) {
            case READY:
                reason = "Google AICore Gemini Nano is ready on " + safeModel
                        + " (" + (safeVersion.isEmpty() ? "active" : safeVersion) + ").";
                break;
            case DOWNLOADABLE:
                reason = "Google AICore service is present on " + safeModel
                        + " and Gemini Nano is downloadable. Active local fallback: " + fallbackName + ".";
                break;
            case DOWNLOADING:
                reason = "Google AICore Gemini Nano is downloading on " + safeModel
                        + ". Active local fallback: " + fallbackName + ".";
                break;
            case STUB_PREBUILT:
                reason = AICORE_PACKAGE + " on " + safeModel + " is a stub prebuilt ("
                        + (safeVersion.isEmpty() ? "0.stub.aicore" : safeVersion)
                        + ") with no active OnDeviceIntelligenceService or AICore BIND_SERVICE. "
                        + "Active sanctioned fallback: " + fallbackName + ".";
                break;
            case SERVICE_MISSING:
                reason = AICORE_PACKAGE + " is installed on " + safeModel
                        + " but no active OnDeviceIntelligenceService or AICore BIND_SERVICE resolved. "
                        + "Active sanctioned fallback: " + fallbackName + ".";
                break;
            case DISABLED:
                reason = AICORE_PACKAGE + " is disabled on " + safeModel
                        + ". Active sanctioned fallback: " + fallbackName + ".";
                break;
            case PACKAGE_MISSING:
                reason = AICORE_PACKAGE + " is not installed on " + safeModel
                        + ". Active sanctioned fallback: " + fallbackName + ".";
                break;
            case SERVICE_UNAVAILABLE:
            default:
                reason = "Google AICore inference is currently unavailable on " + safeModel
                        + " (ML Kit FeatureStatus=" + mlKitStatus + "). Active sanctioned fallback: "
                        + fallbackName + ".";
                break;
        }

        return new DiagnosticReport(
                safeModel,
                apiLevel,
                installed,
                safeVersion,
                versionCode,
                enabled,
                stubDetected,
                bindServiceResolved,
                onDeviceIntelResolved,
                gmsOnboarded,
                mlKitStatus,
                status,
                localLlmInstalled,
                localLlmNativeVision,
                safeLlmLabel,
                localTier,
                reason);
    }

    /**
     * Strictly non-blocking runtime diagnostic probe: inspects PackageManager, local MediaPipe
     * `.task` storage, and cached ML Kit status without ever blocking on ListenableFuture.get()
     * or AICore Binder IPC.
     */
    static DiagnosticReport inspectRuntime(Context context) {
        String model = Build.MODEL == null ? "Android" : Build.MODEL;
        int apiLevel = Build.VERSION.SDK_INT;
        if (context == null) {
            return classifyDiagnostic(
                    false, "", 0L, false, false, false, false,
                    lastProbedMlKitStatus, false, false, "", model, apiLevel);
        }

        PackageManager pm = context.getPackageManager();
        boolean installed = false;
        String versionName = "";
        long versionCode = 0L;
        boolean enabled = false;
        boolean bindResolved = false;
        boolean onDeviceIntelResolved = false;
        boolean gmsOnboarded = false;

        if (pm != null) {
            PackageInfo info = packageInfo(pm, AICORE_PACKAGE);
            if (info != null) {
                installed = true;
                versionName = info.versionName == null ? "" : info.versionName;
                versionCode = Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : legacyVersionCode(info);
                enabled = info.applicationInfo == null || info.applicationInfo.enabled;
            }
            bindResolved = resolvesService(pm, AICORE_SERVICE)
                    || resolvesService(pm, AICORE_MULTIUSER_SERVICE)
                    || resolvesActionService(pm, ACTION_AICORE_BIND);
            onDeviceIntelResolved = resolvesActionService(pm, ACTION_ON_DEVICE_INTELLIGENCE);
            try {
                gmsOnboarded = pm.hasSystemFeature(FEATURE_AICORE_GMS_ONBOARDED);
            } catch (Throwable ignored) {
                gmsOnboarded = false;
            }
        }

        boolean localLlmInstalled = false;
        boolean localLlmNativeVision = false;
        String localLlmLabel = "";
        try {
            OnDeviceLlmEngine.ModelSpec selected = OnDeviceLlmEngine.selectedModel(context);
            File modelFile = OnDeviceLlmEngine.findInstalledModelFile(context, selected);
            if (modelFile != null) {
                localLlmInstalled = true;
                localLlmNativeVision = OnDeviceLlmEngine.supportsNativeVision(modelFile);
                localLlmLabel = conciseModelLabel(modelFile, selected);
            }
        } catch (Throwable ignored) {
        }

        return classifyDiagnostic(
                installed,
                versionName,
                versionCode,
                enabled,
                bindResolved,
                onDeviceIntelResolved,
                gmsOnboarded,
                lastProbedMlKitStatus,
                localLlmInstalled,
                localLlmNativeVision,
                localLlmLabel,
                model,
                apiLevel);
    }

    /**
     * Strictly read-only LiteRT `.task` / `.litertlm` discovery diagnostics.
     * Inspects app-private and app-external model directories without downloading weights,
     * mutating storage, or touching network APIs.
     */
    static OfflineModelReadiness inspectOfflineModelReadiness(Context context) {
        String packageName = DEFAULT_PACKAGE_NAME;
        List<File> directories = new ArrayList<>();
        if (context != null) {
            try {
                String pkg = context.getPackageName();
                if (pkg != null && !pkg.trim().isEmpty()) {
                    packageName = pkg.trim();
                }
            } catch (Throwable ignored) {
            }
            try {
                File filesDir = context.getFilesDir();
                if (filesDir != null) {
                    directories.add(new File(filesDir, ZOE_MODELS_SUBDIR));
                    directories.add(new File(filesDir, LITERT_MODELS_SUBDIR));
                }
            } catch (Throwable ignored) {
            }
            try {
                File extZoe = context.getExternalFilesDir(ZOE_MODELS_SUBDIR);
                if (extZoe != null) {
                    directories.add(extZoe);
                }
            } catch (Throwable ignored) {
            }
            try {
                File extLiteRt = context.getExternalFilesDir(LITERT_MODELS_SUBDIR);
                if (extLiteRt != null) {
                    directories.add(extLiteRt);
                }
            } catch (Throwable ignored) {
            }
        }
        return inspectOfflineModelReadiness(directories, packageName);
    }

    static OfflineModelReadiness inspectOfflineModelReadiness(List<File> directories, String packageName) {
        String safePkg = (packageName == null || packageName.trim().isEmpty())
                ? DEFAULT_PACKAGE_NAME
                : packageName.trim();
        String pushDir = "/sdcard/Android/data/" + safePkg + "/files/" + ZOE_MODELS_SUBDIR + "/";
        String adbCmd = "adb push <model.task> " + pushDir;

        LinkedHashSet<String> scannedSet = new LinkedHashSet<>();
        List<File> uniqueDirs = new ArrayList<>();
        if (directories != null) {
            for (File dir : directories) {
                if (dir == null) {
                    continue;
                }
                String path = dir.getAbsolutePath();
                if (scannedSet.add(path)) {
                    uniqueDirs.add(dir);
                }
            }
        }
        if (scannedSet.isEmpty()) {
            scannedSet.add("<app-internal>/files/" + ZOE_MODELS_SUBDIR);
            scannedSet.add(pushDir);
        }

        File discovered = null;
        String format = "none";
        int undersized = 0;

        for (File dir : uniqueDirs) {
            if (!dir.isDirectory()) {
                continue;
            }
            File[] children = dir.listFiles();
            if (children == null || children.length == 0) {
                continue;
            }
            Arrays.sort(children, Comparator.comparing(File::getName));
            for (File child : children) {
                if (child == null || !child.isFile()) {
                    continue;
                }
                String ext = liteRtModelExtension(child.getName());
                if (ext == null) {
                    continue;
                }
                if (child.length() > MIN_LITERT_MODEL_BYTES) {
                    if (discovered == null) {
                        discovered = child;
                        format = ext;
                    }
                } else {
                    undersized++;
                }
            }
        }

        List<String> scannedList = new ArrayList<>(scannedSet);
        if (discovered != null) {
            boolean vision = OnDeviceLlmEngine.supportsNativeVision(discovered);
            double mb = discovered.length() / (1024.0 * 1024.0);
            String summary = String.format(
                    Locale.US,
                    "Offline LiteRT bundle staged: %s (%s, %.1f MB, %s). Ready for local inference with zero downloads.",
                    discovered.getName(),
                    format,
                    mb,
                    vision ? "multimodal vision" : "local text");
            return new OfflineModelReadiness(
                    true,
                    discovered.getAbsolutePath(),
                    discovered.getName(),
                    discovered.length(),
                    format,
                    vision,
                    undersized,
                    scannedList,
                    pushDir,
                    adbCmd,
                    summary);
        }

        String summary = undersized > 0
                ? "No valid offline .task or .litertlm bundle ready (" + undersized
                        + " file(s) <= 1 MB skipped). Deterministic Tiny Zoe Q0.15 and Kloster calculus stay active offline."
                : "No local .task or .litertlm weights staged on device. Deterministic Tiny Zoe Q0.15 and Kloster calculus stay active offline.";
        return new OfflineModelReadiness(
                false,
                "",
                "",
                0L,
                "none",
                false,
                undersized,
                scannedList,
                pushDir,
                adbCmd,
                summary);
    }

    private static String liteRtModelExtension(String fileName) {
        if (fileName == null) {
            return null;
        }
        String lower = fileName.toLowerCase(Locale.US);
        if (lower.endsWith(".task")) {
            return ".task";
        }
        if (lower.endsWith(".litertlm")) {
            return ".litertlm";
        }
        return null;
    }

    static String runtimeDiagnostic(Context context) {
        if (context == null) {
            return "unavailable";
        }
        DiagnosticReport report = inspectRuntime(context);
        return report.userReason;
    }

    static boolean hasRealAiCoreService(Context context) {
        if (context == null) {
            return false;
        }
        PackageManager pm = context.getPackageManager();
        if (pm == null) {
            return false;
        }
        PackageInfo info = packageInfo(pm, AICORE_PACKAGE);
        if (info == null || isStubVersionName(info.versionName)) {
            return false;
        }
        if (info.applicationInfo != null && !info.applicationInfo.enabled) {
            return false;
        }
        return hasAnyAiCoreService(pm);
    }

    private static boolean hasAnyAiCoreService(PackageManager pm) {
        return resolvesService(pm, AICORE_SERVICE)
                || resolvesService(pm, AICORE_MULTIUSER_SERVICE)
                || resolvesActionService(pm, ACTION_AICORE_BIND)
                || resolvesActionService(pm, ACTION_ON_DEVICE_INTELLIGENCE);
    }

    private static boolean resolvesService(PackageManager pm, String className) {
        Intent intent = new Intent().setClassName(AICORE_PACKAGE, className);
        List<ResolveInfo> resolved = Build.VERSION.SDK_INT >= 33
                ? pm.queryIntentServices(intent, PackageManager.ResolveInfoFlags.of(0))
                : queryLegacyServices(pm, intent);
        return resolved != null && !resolved.isEmpty();
    }

    private static boolean resolvesActionService(PackageManager pm, String action) {
        Intent intent = new Intent(action).setPackage(AICORE_PACKAGE);
        List<ResolveInfo> resolved = Build.VERSION.SDK_INT >= 33
                ? pm.queryIntentServices(intent, PackageManager.ResolveInfoFlags.of(0))
                : queryLegacyServices(pm, intent);
        return resolved != null && !resolved.isEmpty();
    }

    @SuppressWarnings("deprecation")
    private static List<ResolveInfo> queryLegacyServices(PackageManager pm, Intent intent) {
        return pm.queryIntentServices(intent, 0);
    }

    private static PackageInfo packageInfo(PackageManager pm, String packageName) {
        try {
            return Build.VERSION.SDK_INT >= 33
                    ? pm.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(0))
                    : getLegacyPackageInfo(pm, packageName);
        } catch (PackageManager.NameNotFoundException ignored) {
            return null;
        }
    }

    @SuppressWarnings("deprecation")
    private static PackageInfo getLegacyPackageInfo(PackageManager pm, String packageName)
            throws PackageManager.NameNotFoundException {
        return pm.getPackageInfo(packageName, 0);
    }

    @SuppressWarnings("deprecation")
    private static long legacyVersionCode(PackageInfo info) {
        return info.versionCode;
    }

    private static String conciseModelLabel(File modelFile, OnDeviceLlmEngine.ModelSpec selected) {
        String fileName = modelFile.getName().toLowerCase(Locale.US);
        if (fileName.contains("gemma-3n") || fileName.contains("gemma3n")) {
            return "Gemma 3n";
        }
        if (fileName.contains("1.5b")) {
            return "Zoe 1.5B";
        }
        if (fileName.contains("0.5b")) {
            return "Zoe 0.5B";
        }
        if (fileName.contains("135m")) {
            return "Zoe 135M";
        }
        if (selected != null && selected.id != null && !selected.id.isEmpty()) {
            return selected.id;
        }
        return "Local .task";
    }

    private static String describeFallbackTier(LocalBrainTier tier, String modelLabel) {
        switch (tier) {
            case AICORE_GEMINI_NANO:
                return "AICore Gemini Nano";
            case LOCAL_MEDIAPIPE_VLM:
                return (modelLabel.isEmpty() ? "MediaPipe VLM" : modelLabel) + " + ML Kit Vision";
            case LOCAL_MEDIAPIPE_LLM_HYBRID:
                return (modelLabel.isEmpty() ? "OnDeviceLlmEngine" : modelLabel) + " + ML Kit Vision + Stem";
            case LOCAL_MLKIT_VISION_STEM:
            default:
                return "ML Kit OCR/Labels + FramePalette + Zoe Stem";
        }
    }

    private static String localFallbackSentence(DiagnosticReport report) {
        if (report == null) {
            return "Bundled OCR, image labels, and color math remain available.";
        }
        return "Active local fallback: " + describeFallbackTier(report.activeLocalBrainTier, report.localLlmModelLabel) + ".";
    }

    DiagnosticReport getDiagnosticReport() {
        return lastReport;
    }

    boolean isReady() {
        return ready && !closed;
    }

    boolean isAiCorePresent() {
        return aiCorePresent && !closed;
    }

    /**
     * Resolves the active tier in Zoe's 3-tier native Guided Vision pipeline:
     * ON_DEVICE_OCR -> AICORE_GEMINI_NANO -> WORKSTATION_OR_BYOK_GEMINI_ERGO.
     */
    static HardwareCapabilityProfile.VisionTier resolveGuidedVisionTier(
            boolean aiCoreReady,
            boolean workstationOrByokReady) {
        if (workstationOrByokReady) {
            return HardwareCapabilityProfile.VisionTier.WORKSTATION_OR_BYOK_GEMINI_ERGO;
        }
        if (aiCoreReady) {
            return HardwareCapabilityProfile.VisionTier.AICORE_GEMINI_NANO;
        }
        return HardwareCapabilityProfile.VisionTier.ON_DEVICE_OCR;
    }

    HardwareCapabilityProfile.VisionTier activeVisionTier(boolean workstationOrByokReady) {
        return resolveGuidedVisionTier(isReady(), workstationOrByokReady);
    }

    private void postListenerStatus(String message) {
        if (closed || listener == null || message == null) {
            return;
        }
        Looper mainLooper = Looper.getMainLooper();
        if (mainLooper != null && Looper.myLooper() == mainLooper) {
            listener.onStatus(message);
        } else if (mainLooper != null) {
            handler.post(() -> {
                if (!closed && listener != null) {
                    listener.onStatus(message);
                }
            });
        } else {
            listener.onStatus(message);
        }
    }

    private void postStatus(String message) {
        postListenerStatus(message);
    }

    private void armStatusCheck(String message) {
        handler.removeCallbacks(statusTimeout);
        postStatus(message);
        handler.postDelayed(statusTimeout, 10_000L);
    }

    private void reportError(String message) {
        handler.removeCallbacks(statusTimeout);
        postStatus(message);
    }

    void check() {
        if (closed) {
            return;
        }
        lastReport = inspectRuntime(appContext);
        if (!aiCorePresent || describer == null) {
            reportError(lastReport.userReason);
            return;
        }
        armStatusCheck("Checking device AI feature status...");
        try {
            Futures.addCallback(describer.checkFeatureStatus(), new FutureCallback<Integer>() {
                @Override
                public void onSuccess(Integer status) {
                    if (!closed) {
                        reportStatus(status == null ? FeatureStatus.UNAVAILABLE : status);
                    }
                }

                @Override
                public void onFailure(Throwable error) {
                    lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
                    ready = false;
                    lastReport = inspectRuntime(appContext);
                    String safeMsg = error == null || error.getMessage() == null ? "service unavailable" : error.getMessage();
                    reportError("On-device Gemini Nano (AICore) is unavailable on this device (" + safeMsg
                            + "). " + localFallbackSentence(lastReport));
                }
            }, workerExecutor);
        } catch (Throwable error) {
            lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
            ready = false;
            lastReport = inspectRuntime(appContext);
            String safeMsg = error.getMessage() == null ? "service unavailable" : error.getMessage();
            reportError("On-device Gemini Nano (AICore) is unavailable on this device (" + safeMsg
                    + "). " + localFallbackSentence(lastReport));
        }
    }

    void enable() {
        if (closed) {
            return;
        }
        lastReport = inspectRuntime(appContext);
        if (!aiCorePresent || describer == null) {
            reportError(lastReport.userReason);
            return;
        }
        armStatusCheck("Checking device AI before enabling it...");
        try {
            Futures.addCallback(describer.checkFeatureStatus(), new FutureCallback<Integer>() {
                @Override
                public void onSuccess(Integer status) {
                    if (closed) {
                        return;
                    }
                    int code = status == null ? FeatureStatus.UNAVAILABLE : status;
                    lastProbedMlKitStatus = code;
                    if (code == FeatureStatus.DOWNLOADABLE) {
                        postStatus("Device AI model download authorized by this action...");
                        download();
                    } else {
                        reportStatus(code);
                    }
                }

                @Override
                public void onFailure(Throwable error) {
                    lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
                    ready = false;
                    lastReport = inspectRuntime(appContext);
                    String safeMsg = error == null || error.getMessage() == null ? "service unavailable" : error.getMessage();
                    reportError("On-device Gemini Nano (AICore) is unavailable on this device (" + safeMsg
                            + "). " + localFallbackSentence(lastReport));
                }
            }, workerExecutor);
        } catch (Throwable error) {
            lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
            ready = false;
            lastReport = inspectRuntime(appContext);
            String safeMsg = error.getMessage() == null ? "service unavailable" : error.getMessage();
            reportError("On-device Gemini Nano (AICore) is unavailable on this device (" + safeMsg
                    + "). " + localFallbackSentence(lastReport));
        }
    }

    private void reportStatus(int status) {
        handler.removeCallbacks(statusTimeout);
        lastProbedMlKitStatus = status;
        ready = status == FeatureStatus.AVAILABLE;
        lastReport = inspectRuntime(appContext);
        if (status == FeatureStatus.UNAVAILABLE) {
            postStatus("Device AI image description is unavailable on this device. " + localFallbackSentence(lastReport));
        } else if (status == FeatureStatus.DOWNLOADABLE) {
            postStatus("Device AI model is downloadable. Enable it only if you want the model service to download it.");
        } else if (status == FeatureStatus.DOWNLOADING) {
            postStatus("Device AI model is downloading. No inference has been requested yet.");
        } else if (status == FeatureStatus.AVAILABLE) {
            postStatus("Device AI image description is ready. The next inspection can use it.");
            if (describer != null) {
                try {
                    Futures.addCallback(describer.getBaseModelName(), new FutureCallback<String>() {
                        @Override
                        public void onSuccess(String name) {
                            postStatus("Device AI ready: " + name + ". Separate from Zoe's deterministic measurements.");
                        }

                        @Override
                        public void onFailure(Throwable error) {
                        }
                    }, workerExecutor);
                } catch (Throwable ignored) {
                }
            }
        } else {
            postStatus("Device AI returned unknown feature status " + status + ".");
        }
    }

    private void download() {
        handler.removeCallbacks(statusTimeout);
        if (describer == null) {
            return;
        }
        describer.downloadFeature(new DownloadCallback() {
            @Override
            public void onDownloadCompleted() {
                lastProbedMlKitStatus = FeatureStatus.AVAILABLE;
                ready = true;
                lastReport = inspectRuntime(appContext);
                postStatus("Device AI model downloaded and ready. No inference has run yet.");
            }

            @Override
            public void onDownloadFailed(GenAiException error) {
                lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
                ready = false;
                lastReport = inspectRuntime(appContext);
                postStatus("Device AI download failed with code " + error.getErrorCode() + ": " + error.getMessage());
            }

            @Override
            public void onDownloadProgress(long totalBytesDownloaded) {
                postStatus("Device AI model downloaded " + totalBytesDownloaded + " bytes...");
            }

            @Override
            public void onDownloadStarted(long bytesToDownload) {
                postStatus("Device AI model download started: " + bytesToDownload + " bytes planned.");
            }
        });
    }

    /**
     * Silently checks whether the device's public AICore service already has Gemini Nano AVAILABLE
     * (never triggers an unrequested download) and prepares the inference engine on a background worker.
     */
    void autoPrepareQuietly() {
        prepareQuietly(false);
    }

    /**
     * Refreshes the structured diagnostic report and, if a real AICore service is present,
     * asynchronously probes ML Kit GenAI availability + prepares the inference engine off the UI thread.
     */
    void inspectAndPrepareQuietly() {
        prepareQuietly(true);
    }

    private void prepareQuietly(boolean notifyDiagnostic) {
        if (closed) {
            return;
        }
        DiagnosticReport report = inspectRuntime(appContext);
        lastReport = report;
        try {
            Log.i(TAG_DIAG, report.toTelemetryLine());
        } catch (Throwable ignored) {
        }
        if (!aiCorePresent || describer == null) {
            ready = false;
            if (notifyDiagnostic) {
                postStatus(report.userReason);
            }
            return;
        }
        if (ready) {
            if (notifyDiagnostic) {
                postStatus(report.userReason);
            }
            return;
        }
        try {
            workerExecutor.execute(() -> {
                if (closed || describer == null) {
                    return;
                }
                try {
                    Futures.addCallback(describer.checkFeatureStatus(), new FutureCallback<Integer>() {
                        @Override
                        public void onSuccess(Integer status) {
                            if (closed) {
                                return;
                            }
                            int code = status == null ? FeatureStatus.UNAVAILABLE : status;
                            lastProbedMlKitStatus = code;
                            if (code == FeatureStatus.AVAILABLE) {
                                try {
                                    Futures.addCallback(describer.prepareInferenceEngine(), new FutureCallback<Void>() {
                                        @Override
                                        public void onSuccess(Void unused) {
                                            if (closed) {
                                                return;
                                            }
                                            ready = true;
                                            lastReport = inspectRuntime(appContext);
                                            if (notifyDiagnostic) {
                                                postStatus(lastReport.userReason);
                                            }
                                        }

                                        @Override
                                        public void onFailure(Throwable error) {
                                            handlePrepareFailure(error);
                                        }
                                    }, workerExecutor);
                                } catch (Throwable error) {
                                    handlePrepareFailure(error);
                                }
                            } else {
                                ready = false;
                                lastReport = inspectRuntime(appContext);
                                if (notifyDiagnostic) {
                                    postStatus(lastReport.userReason);
                                }
                            }
                        }

                        @Override
                        public void onFailure(Throwable error) {
                            handlePrepareFailure(error);
                        }
                    }, workerExecutor);
                } catch (Throwable error) {
                    handlePrepareFailure(error);
                }
            });
        } catch (RejectedExecutionException ignored) {
        }
    }

    private void handlePrepareFailure(Throwable error) {
        ready = false;
        lastProbedMlKitStatus = FeatureStatus.UNAVAILABLE;
        lastReport = inspectRuntime(appContext);
        String msg = error == null || error.getMessage() == null ? "service unavailable" : error.getMessage();
        postStatus("On-device Gemini Nano (AICore) unavailable (" + msg + "). " + localFallbackSentence(lastReport));
    }

    void describe(Bitmap bitmap, Consumer<String> completion) {
        if (completion == null) {
            return;
        }
        if (!ready || closed || !aiCorePresent || describer == null || bitmap == null || bitmap.isRecycled()) {
            dispatchCompletion(completion, null);
            return;
        }
        final Bitmap ownedCopy = createOwnedScaledCopy(bitmap);
        if (ownedCopy == null) {
            dispatchCompletion(completion, null);
            return;
        }

        final AtomicBoolean finished = new AtomicBoolean(false);
        final Runnable guard = () -> {
            if (finished.compareAndSet(false, true)) {
                dispatchCompletion(completion, null);
            }
        };
        handler.postDelayed(guard, 5_000L);
        try {
            ImageDescriptionRequest request = ImageDescriptionRequest.builder(ownedCopy).build();
            Futures.addCallback(describer.runInference(request), new FutureCallback<ImageDescriptionResult>() {
                @Override
                public void onSuccess(ImageDescriptionResult result) {
                    handler.removeCallbacks(guard);
                    try {
                        if (finished.compareAndSet(false, true)) {
                            completion.accept(closed || result == null ? null : result.getDescription());
                        }
                    } finally {
                        recycleQuietly(ownedCopy);
                    }
                }

                @Override
                public void onFailure(Throwable error) {
                    handler.removeCallbacks(guard);
                    try {
                        if (finished.compareAndSet(false, true)) {
                            reportError("Device AI inference failed: " + (error == null ? "unknown" : error.getMessage()));
                            completion.accept(null);
                        }
                    } finally {
                        recycleQuietly(ownedCopy);
                    }
                }
            }, workerExecutor);
        } catch (Throwable error) {
            handler.removeCallbacks(guard);
            recycleQuietly(ownedCopy);
            if (finished.compareAndSet(false, true)) {
                reportError("Device AI inference failed: " + (error.getMessage() == null ? "unknown" : error.getMessage()));
                dispatchCompletion(completion, null);
            }
        }
    }

    /**
     * Bounded synchronous image description for background routing threads.
     * Immediately returns null if called on the main thread or when AICore is not ready.
     */
    String describeSync(Bitmap bitmap, long timeoutMs) {
        Looper mainLooper = Looper.getMainLooper();
        if (mainLooper != null && Looper.myLooper() == mainLooper) {
            return null;
        }
        if (!ready || closed || !aiCorePresent || describer == null || bitmap == null || bitmap.isRecycled()) {
            return null;
        }
        final Bitmap ownedCopy = createOwnedScaledCopy(bitmap);
        if (ownedCopy == null) {
            return null;
        }

        final CountDownLatch latch = new CountDownLatch(1);
        final AtomicReference<String> resultRef = new AtomicReference<>(null);
        activeSyncWaiters.add(latch);
        try {
            ImageDescriptionRequest request = ImageDescriptionRequest.builder(ownedCopy).build();
            Futures.addCallback(describer.runInference(request), new FutureCallback<ImageDescriptionResult>() {
                @Override
                public void onSuccess(ImageDescriptionResult result) {
                    try {
                        if (!closed && result != null) {
                            resultRef.set(result.getDescription());
                        }
                    } finally {
                        recycleQuietly(ownedCopy);
                        latch.countDown();
                    }
                }

                @Override
                public void onFailure(Throwable error) {
                    try {
                        reportError("Device AI inference failed: " + (error == null ? "unknown" : error.getMessage()));
                    } finally {
                        recycleQuietly(ownedCopy);
                        latch.countDown();
                    }
                }
            }, DIRECT_EXECUTOR);

            long boundedTimeoutMs = Math.max(100L, timeoutMs);
            latch.await(boundedTimeoutMs, TimeUnit.MILLISECONDS);
            return closed ? null : resultRef.get();
        } catch (InterruptedException ie) {
            Thread.currentThread().interrupt();
            return null;
        } catch (Throwable error) {
            recycleQuietly(ownedCopy);
            reportError("Device AI inference failed: " + (error.getMessage() == null ? "unknown" : error.getMessage()));
            return null;
        } finally {
            activeSyncWaiters.remove(latch);
        }
    }

    private void dispatchCompletion(Consumer<String> completion, String value) {
        try {
            if (!workerExecutor.isShutdown()) {
                workerExecutor.execute(() -> completion.accept(value));
                return;
            }
        } catch (RejectedExecutionException ignored) {
        }
        completion.accept(value);
    }

    private static Bitmap createOwnedScaledCopy(Bitmap src) {
        if (src == null || src.isRecycled()) {
            return null;
        }
        int width = src.getWidth();
        int height = src.getHeight();
        if (width <= 0 || height <= 0) {
            return null;
        }
        int maxSide = Math.max(width, height);
        try {
            if (maxSide > MAX_DESCRIBE_BITMAP_SIDE_PX) {
                float scale = (float) MAX_DESCRIBE_BITMAP_SIDE_PX / (float) maxSide;
                int targetW = Math.max(1, Math.round(width * scale));
                int targetH = Math.max(1, Math.round(height * scale));
                Bitmap scaled = Bitmap.createScaledBitmap(src, targetW, targetH, true);
                if (scaled == null) {
                    return null;
                }
                if (scaled == src) {
                    return src.copy(Bitmap.Config.ARGB_8888, false);
                }
                if (scaled.getConfig() != Bitmap.Config.ARGB_8888 || scaled.isMutable()) {
                    Bitmap immutable = scaled.copy(Bitmap.Config.ARGB_8888, false);
                    if (immutable != scaled) {
                        scaled.recycle();
                    }
                    return immutable;
                }
                return scaled;
            }
            return src.copy(Bitmap.Config.ARGB_8888, false);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static void recycleQuietly(Bitmap bitmap) {
        if (bitmap != null && !bitmap.isRecycled()) {
            bitmap.recycle();
        }
    }

    void close() {
        closed = true;
        ready = false;
        handler.removeCallbacksAndMessages(null);
        for (CountDownLatch latch : activeSyncWaiters) {
            latch.countDown();
        }
        activeSyncWaiters.clear();
        workerExecutor.shutdownNow();
        if (describer != null) {
            try {
                describer.close();
            } catch (Throwable ignored) {
            }
        }
    }
}
