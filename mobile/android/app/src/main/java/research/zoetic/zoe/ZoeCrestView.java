package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Shader;
import android.view.View;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Gilded double-ring circular portrait medallion rendering Zoe's official painting
 * ({@code R.drawable.zoe_official_portrait}) as Zoe's sole visual emblem.
 * Decodes asynchronously with bounded {@code inSampleSize <= 256px} so {@code onDraw()}
 * never blocks the UI thread.
 */
final class ZoeCrestView extends View {
    static final int MAX_CREST_DIMENSION_PX = 256;

    private static volatile Bitmap cachedPortrait;
    private static final AtomicBoolean DECODE_IN_FLIGHT = new AtomicBoolean(false);
    private static final ExecutorService DECODE_EXECUTOR = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "zoe-crest-decode");
        t.setDaemon(true);
        return t;
    });

    private final Paint imagePaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint fallbackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint goldRingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint rubyRingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Matrix shaderMatrix = new Matrix();
    private BitmapShader shader;
    private Bitmap boundBitmap;
    private boolean roundedBadge = true;
    private boolean requestedDecode;

    ZoeCrestView(Context context) {
        super(context);
        setContentDescription("Official painting of Zoe");

        fallbackPaint.setStyle(Paint.Style.FILL);
        goldRingPaint.setStyle(Paint.Style.STROKE);
        rubyRingPaint.setStyle(Paint.Style.STROKE);
        syncPaletteColors();
    }

    private void syncPaletteColors() {
        boolean dark = Ui.isDark(getContext());
        fallbackPaint.setColor(dark ? Color.rgb(36, 18, 30) : Color.rgb(239, 229, 211));
        rubyRingPaint.setColor(dark ? Color.rgb(244, 63, 94) : Color.rgb(166, 28, 60));
        goldRingPaint.setColor(dark ? Color.rgb(232, 192, 89) : Color.rgb(184, 138, 46));
    }

    /** Pre-warms Zoe's downsampled official portrait off the UI thread. */
    static void preloadAsync(Context context) {
        preloadAsync(context, null);
    }

    static void preloadAsync(Context context, Runnable onReady) {
        if (context == null) {
            return;
        }
        Bitmap existing = cachedPortrait;
        if (existing != null && !existing.isRecycled()) {
            if (onReady != null) {
                onReady.run();
            }
            return;
        }
        final Context appCtx = context.getApplicationContext();
        if (!DECODE_IN_FLIGHT.compareAndSet(false, true)) {
            if (onReady != null) {
                DECODE_EXECUTOR.execute(() -> {
                    if (cachedPortrait != null && !cachedPortrait.isRecycled()) {
                        onReady.run();
                    }
                });
            }
            return;
        }
        DECODE_EXECUTOR.execute(() -> {
            try {
                Bitmap decoded = decodeBoundedPortrait(appCtx);
                if (decoded != null) {
                    cachedPortrait = decoded;
                }
            } finally {
                DECODE_IN_FLIGHT.set(false);
            }
            if (onReady != null) {
                onReady.run();
            }
        });
    }

    /** Returns the cached downsampled portrait if ready, or null (never decodes synchronously in onDraw). */
    static Bitmap getCachedPortraitBitmap() {
        Bitmap bmp = cachedPortrait;
        return (bmp != null && !bmp.isRecycled()) ? bmp : null;
    }

    /**
     * Compatibility helper for {@link ZoeSpatialOverlayView}: returns cached downsampled portrait
     * or decodes bounded ({@code <= 256px}) on demand. Never called from {@code ZoeCrestView.onDraw()}.
     */
    static Bitmap getOfficialPortraitBitmap(Context context) {
        Bitmap bmp = getCachedPortraitBitmap();
        if (bmp != null) {
            return bmp;
        }
        if (context == null) {
            return null;
        }
        Bitmap decoded = decodeBoundedPortrait(context.getApplicationContext());
        if (decoded != null) {
            cachedPortrait = decoded;
        }
        return decoded;
    }

    /** Computes power-of-two sample size bounding the decoded portrait within {@code maxDimPx}. */
    static int computeInSampleSize(int rawWidth, int rawHeight, int maxDimPx) {
        int inSampleSize = 1;
        if (rawWidth <= 0 || rawHeight <= 0 || maxDimPx <= 0) {
            return inSampleSize;
        }
        while ((rawWidth / inSampleSize) > maxDimPx || (rawHeight / inSampleSize) > maxDimPx) {
            inSampleSize *= 2;
        }
        return Math.max(1, inSampleSize);
    }

    private static Bitmap decodeBoundedPortrait(Context context) {
        try {
            BitmapFactory.Options bounds = new BitmapFactory.Options();
            bounds.inJustDecodeBounds = true;
            BitmapFactory.decodeResource(context.getResources(), R.drawable.zoe_official_portrait, bounds);
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inSampleSize = computeInSampleSize(bounds.outWidth, bounds.outHeight, MAX_CREST_DIMENSION_PX);
            opts.inPreferredConfig = Bitmap.Config.ARGB_8888;
            return BitmapFactory.decodeResource(context.getResources(), R.drawable.zoe_official_portrait, opts);
        } catch (Throwable ignored) {
            return null;
        }
    }

    void setRoundedBadge(boolean rounded) {
        this.roundedBadge = rounded;
        invalidate();
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) {
            return;
        }

        syncPaletteColors();
        float size = Math.min(w, h);
        float cx = w * 0.5f;
        float cy = h * 0.5f;
        float outerStroke = Math.max(1.5f, size * 0.045f);
        float innerStroke = Math.max(1.2f, size * 0.024f);
        float radius = (size * 0.5f) - outerStroke;
        if (radius <= 1f) {
            return;
        }

        Bitmap bmp = getCachedPortraitBitmap();
        if (bmp != null && bmp.getWidth() > 0 && bmp.getHeight() > 0) {
            if (shader == null || boundBitmap != bmp) {
                shader = new BitmapShader(bmp, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP);
                imagePaint.setShader(shader);
                boundBitmap = bmp;
            }
            float diameter = radius * 2f;
            float scale = Math.max(diameter / bmp.getWidth(), diameter / bmp.getHeight());
            float dx = cx - (bmp.getWidth() * scale * 0.5f);
            float dy = cy - (bmp.getHeight() * scale * 0.44f);
            shaderMatrix.reset();
            shaderMatrix.setScale(scale, scale);
            shaderMatrix.postTranslate(dx, dy);
            shader.setLocalMatrix(shaderMatrix);
            canvas.drawCircle(cx, cy, radius, imagePaint);
        } else {
            canvas.drawCircle(cx, cy, radius, fallbackPaint);
            if (!requestedDecode) {
                requestedDecode = true;
                preloadAsync(getContext(), this::postInvalidate);
            }
        }

        if (roundedBadge) {
            rubyRingPaint.setStrokeWidth(innerStroke);
            canvas.drawCircle(cx, cy, Math.max(1f, radius - innerStroke * 0.5f), rubyRingPaint);

            goldRingPaint.setStrokeWidth(outerStroke);
            canvas.drawCircle(cx, cy, radius + outerStroke * 0.35f, goldRingPaint);
        }
    }
}
