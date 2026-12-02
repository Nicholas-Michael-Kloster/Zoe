package research.zoetic.zoe;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.util.DisplayMetrics;
import android.view.WindowManager;

import androidx.annotation.Nullable;
import androidx.core.app.NotificationCompat;
import androidx.core.app.ServiceCompat;
import androidx.core.content.ContextCompat;

import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Foreground MediaProjection Screen Capture Service for Zoe Live (targetSdk 36).
 *
 * Enforces the mandatory Android 14-16 capture sequence:
 *   1. Call ServiceCompat.startForeground(..., FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION) FIRST.
 *   2. Obtain MediaProjection from single-use consent resultCode + Intent.
 *   3. Register MediaProjection.Callback BEFORE createVirtualDisplay().
 *   4. Strip ImageReader RGBA_8888 rowStride padding before feeding CameraFrameBufferPool.
 *   5. Propagate OS status-bar / notification onStop() revocation cleanly back to ZoeLiveActivity.
 */
public final class ZoeScreenCaptureService extends Service {
    static final String ACTION_START = "research.zoetic.zoe.action.START_SCREENSHARE";
    static final String ACTION_STOP = "research.zoetic.zoe.action.STOP_SCREENSHARE";
    static final String EXTRA_RESULT_CODE = "extra_result_code";
    static final String EXTRA_DATA_INTENT = "extra_data_intent";

    private static final String CHANNEL_ID = "zoe_screenshare_channel";
    private static final int NOTIFICATION_ID = 8402;
    private static final int MAX_CAPTURE_LONG_EDGE = 720;
    private static final long MIN_FRAME_INTERVAL_MS = 180L;

    interface CaptureListener {
        void onScreenCaptureStarted(int width, int height);
        void onScreenFrameCaptured(ByteBuffer rgbaBuffer, int width, int height, int rowStride, int pixelStride, long nowMs);
        void onScreenCaptureStopped(boolean stoppedBySystem);
        void onScreenCaptureError(String message);
    }

    private static final Object LISTENER_LOCK = new Object();
    private static volatile CaptureListener activeListener;
    private static final AtomicBoolean serviceRunning = new AtomicBoolean(false);

    static void setCaptureListener(@Nullable CaptureListener listener) {
        synchronized (LISTENER_LOCK) {
            activeListener = listener;
        }
    }

    static boolean isRunning() {
        return serviceRunning.get();
    }

    static void startCapture(Context context, int resultCode, Intent dataIntent) {
        if (context == null || dataIntent == null) {
            return;
        }
        Intent svc = new Intent(context, ZoeScreenCaptureService.class)
                .setAction(ACTION_START)
                .putExtra(EXTRA_RESULT_CODE, resultCode)
                .putExtra(EXTRA_DATA_INTENT, dataIntent);
        ContextCompat.startForegroundService(context, svc);
    }

    static void stopCapture(Context context) {
        if (context == null) {
            return;
        }
        Intent svc = new Intent(context, ZoeScreenCaptureService.class).setAction(ACTION_STOP);
        try {
            context.startService(svc);
        } catch (IllegalStateException ignored) {
            serviceRunning.set(false);
        }
    }

    private final Object captureLock = new Object();
    private MediaProjection mediaProjection;
    private VirtualDisplay virtualDisplay;
    private ImageReader imageReader;
    private HandlerThread captureThread;
    private Handler captureHandler;
    private boolean projectionCallbackRegistered;
    private volatile long lastFrameMs;
    private volatile boolean stopping;

    private final MediaProjection.Callback projectionCallback = new MediaProjection.Callback() {
        @Override
        public void onStop() {
            if (!stopping) {
                shutdownProjection(true);
            }
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        ensureNotificationChannel();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? null : intent.getAction();
        if (ACTION_STOP.equals(action)) {
            shutdownProjection(false);
            return START_NOT_STICKY;
        }
        if (!ACTION_START.equals(action)) {
            stopSelf();
            return START_NOT_STICKY;
        }

        // Step 1 (mandatory on targetSdk 34-36): Enter foreground with mediaProjection type FIRST.
        try {
            ServiceCompat.startForeground(
                    this,
                    NOTIFICATION_ID,
                    buildNotification(),
                    Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
                            ? ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
                            : 0);
        } catch (Throwable err) {
            notifyError("Screen capture foreground service failed: " + err.getMessage());
            stopSelf();
            return START_NOT_STICKY;
        }

        int resultCode = intent.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED);
        Intent projectionData = getParcelableExtraCompat(intent, EXTRA_DATA_INTENT);
        // Single-use consent Intent: strip from incoming Intent immediately so it is never replayed.
        intent.removeExtra(EXTRA_DATA_INTENT);

        if (resultCode != Activity.RESULT_OK || projectionData == null) {
            notifyError("Screen sharing permission was not granted.");
            stopForegroundCompat();
            stopSelf();
            return START_NOT_STICKY;
        }

        startProjectionPipeline(resultCode, projectionData);
        return START_NOT_STICKY;
    }

    @SuppressWarnings("deprecation")
    private static Intent getParcelableExtraCompat(Intent intent, String key) {
        if (intent == null) {
            return null;
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            return intent.getParcelableExtra(key, Intent.class);
        }
        return intent.getParcelableExtra(key);
    }

    private void startProjectionPipeline(int resultCode, Intent projectionData) {
        synchronized (captureLock) {
            tearDownMediaObjectsLocked();
            stopping = false;

            MediaProjectionManager mgr = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
            if (mgr == null) {
                notifyError("MediaProjectionManager unavailable on this device.");
                stopForegroundCompat();
                stopSelf();
                return;
            }

            try {
                mediaProjection = mgr.getMediaProjection(resultCode, projectionData);
            } catch (Throwable err) {
                notifyError("Could not start screen projection: " + err.getMessage());
                stopForegroundCompat();
                stopSelf();
                return;
            }
            if (mediaProjection == null) {
                notifyError("MediaProjection token rejected.");
                stopForegroundCompat();
                stopSelf();
                return;
            }

            captureThread = new HandlerThread("zoe-screen-capture");
            captureThread.start();
            captureHandler = new Handler(captureThread.getLooper());

            // Step 3 (mandatory on targetSdk 34-36): Register Callback BEFORE createVirtualDisplay().
            mediaProjection.registerCallback(projectionCallback, captureHandler);
            projectionCallbackRegistered = true;

            int[] dims = computeCaptureDimensions();
            int capW = dims[0];
            int capH = dims[1];
            int densityDpi = dims[2];

            imageReader = ImageReader.newInstance(capW, capH, PixelFormat.RGBA_8888, 2);
            imageReader.setOnImageAvailableListener(reader -> handleImageAvailable(reader, capW, capH), captureHandler);

            try {
                virtualDisplay = mediaProjection.createVirtualDisplay(
                        "ZoeLiveScreenShare",
                        capW,
                        capH,
                        densityDpi,
                        DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                        imageReader.getSurface(),
                        null,
                        captureHandler);
            } catch (Throwable err) {
                notifyError("VirtualDisplay creation failed: " + err.getMessage());
                tearDownMediaObjectsLocked();
                stopForegroundCompat();
                stopSelf();
                return;
            }

            serviceRunning.set(true);
            CaptureListener listener = activeListener;
            if (listener != null) {
                listener.onScreenCaptureStarted(capW, capH);
            }
        }
    }

    private void handleImageAvailable(ImageReader reader, int expectedW, int expectedH) {
        if (stopping || reader == null) {
            return;
        }
        Image image = null;
        try {
            image = reader.acquireLatestImage();
            if (image == null) {
                return;
            }
            long now = System.currentTimeMillis();
            if (now - lastFrameMs < MIN_FRAME_INTERVAL_MS) {
                return;
            }
            Image.Plane[] planes = image.getPlanes();
            if (planes == null || planes.length == 0) {
                return;
            }
            Image.Plane plane = planes[0];
            ByteBuffer buffer = plane.getBuffer();
            if (buffer == null) {
                return;
            }
            int width = image.getWidth() > 0 ? image.getWidth() : expectedW;
            int height = image.getHeight() > 0 ? image.getHeight() : expectedH;
            int rowStride = plane.getRowStride();
            int pixelStride = plane.getPixelStride();
            lastFrameMs = now;

            CaptureListener listener = activeListener;
            if (listener != null) {
                listener.onScreenFrameCaptured(buffer, width, height, rowStride, pixelStride, now);
            }
        } catch (Throwable ignored) {
        } finally {
            if (image != null) {
                try {
                    image.close();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    private int[] computeCaptureDimensions() {
        DisplayMetrics dm = getResources().getDisplayMetrics();
        int rawW = Math.max(360, dm.widthPixels);
        int rawH = Math.max(640, dm.heightPixels);
        int dpi = Math.max(120, dm.densityDpi);
        try {
            WindowManager wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
            if (wm != null) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    android.graphics.Rect bounds = wm.getCurrentWindowMetrics().getBounds();
                    if (bounds.width() > 0 && bounds.height() > 0) {
                        rawW = bounds.width();
                        rawH = bounds.height();
                    }
                } else if (wm.getDefaultDisplay() != null) {
                    DisplayMetrics real = new DisplayMetrics();
                    wm.getDefaultDisplay().getRealMetrics(real);
                    if (real.widthPixels > 0 && real.heightPixels > 0) {
                        rawW = real.widthPixels;
                        rawH = real.heightPixels;
                        dpi = Math.max(120, real.densityDpi);
                    }
                }
            }
        } catch (Throwable ignored) {
        }
        int longEdge = Math.max(rawW, rawH);
        float scale = longEdge > MAX_CAPTURE_LONG_EDGE ? (MAX_CAPTURE_LONG_EDGE / (float) longEdge) : 1f;
        int capW = Math.max(240, (Math.round(rawW * scale) & ~1));
        int capH = Math.max(240, (Math.round(rawH * scale) & ~1));
        return new int[]{capW, capH, dpi};
    }

    private void shutdownProjection(boolean stoppedBySystem) {
        stopping = true;
        serviceRunning.set(false);
        synchronized (captureLock) {
            tearDownMediaObjectsLocked();
        }
        stopForegroundCompat();
        stopSelf();
        CaptureListener listener = activeListener;
        if (listener != null) {
            listener.onScreenCaptureStopped(stoppedBySystem);
        }
    }

    private void tearDownMediaObjectsLocked() {
        if (virtualDisplay != null) {
            try {
                virtualDisplay.release();
            } catch (Throwable ignored) {
            }
            virtualDisplay = null;
        }
        if (imageReader != null) {
            try {
                imageReader.setOnImageAvailableListener(null, null);
                imageReader.close();
            } catch (Throwable ignored) {
            }
            imageReader = null;
        }
        if (mediaProjection != null) {
            if (projectionCallbackRegistered) {
                try {
                    mediaProjection.unregisterCallback(projectionCallback);
                } catch (Throwable ignored) {
                }
                projectionCallbackRegistered = false;
            }
            try {
                mediaProjection.stop();
            } catch (Throwable ignored) {
            }
            mediaProjection = null;
        }
        if (captureThread != null) {
            try {
                captureThread.quitSafely();
            } catch (Throwable ignored) {
            }
            captureThread = null;
            captureHandler = null;
        }
    }

    private void stopForegroundCompat() {
        try {
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE);
        } catch (Throwable ignored) {
        }
    }

    private void notifyError(String message) {
        serviceRunning.set(false);
        CaptureListener listener = activeListener;
        if (listener != null) {
            listener.onScreenCaptureError(message);
        }
    }

    private void ensureNotificationChannel() {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null && nm.getNotificationChannel(CHANNEL_ID) == null) {
            NotificationChannel channel = new NotificationChannel(
                    CHANNEL_ID,
                    "Zoe Live Screenshare",
                    NotificationManager.IMPORTANCE_LOW);
            channel.setDescription("Active screen capture for Zoe Live Guided Vision");
            channel.setShowBadge(false);
            nm.createNotificationChannel(channel);
        }
    }

    private Notification buildNotification() {
        Intent openIntent = new Intent(this, ZoeLiveActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent contentPi = PendingIntent.getActivity(
                this, 10, openIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Intent stopIntent = new Intent(this, ZoeScreenCaptureService.class).setAction(ACTION_STOP);
        PendingIntent stopPi = PendingIntent.getService(
                this, 11, stopIntent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        return new NotificationCompat.Builder(this, CHANNEL_ID)
                .setSmallIcon(R.drawable.zoe_launcher_portrait_fg)
                .setContentTitle("Zoe Live is viewing your screen")
                .setContentText("Tap to return or Stop to end screen sharing.")
                .setOngoing(true)
                .setCategory(NotificationCompat.CATEGORY_SERVICE)
                .setContentIntent(contentPi)
                .addAction(0, "Stop Sharing", stopPi)
                .build();
    }

    @Override
    public void onDestroy() {
        stopping = true;
        serviceRunning.set(false);
        synchronized (captureLock) {
            tearDownMediaObjectsLocked();
        }
        super.onDestroy();
    }

    @Nullable
    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
