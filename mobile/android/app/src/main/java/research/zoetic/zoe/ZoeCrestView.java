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

/**
 * Gilded circular portrait medallion rendering Zoe's official painting
 * ({@code R.drawable.zoe_official_portrait}) as Zoe's sole visual emblem.
 */
final class ZoeCrestView extends View {
    private static volatile Bitmap cachedPortrait;

    private final Paint imagePaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Paint fallbackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint goldRingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint rubyRingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Matrix shaderMatrix = new Matrix();
    private BitmapShader shader;
    private Bitmap boundBitmap;
    private boolean roundedBadge = true;

    ZoeCrestView(Context context) {
        super(context);
        setContentDescription("Official painting of Zoe");

        fallbackPaint.setStyle(Paint.Style.FILL);
        fallbackPaint.setColor(Color.parseColor("#300816"));

        goldRingPaint.setStyle(Paint.Style.STROKE);
        goldRingPaint.setColor(Color.parseColor("#D8A848"));

        rubyRingPaint.setStyle(Paint.Style.STROKE);
        rubyRingPaint.setColor(Color.parseColor("#A61C3C"));
    }

    static Bitmap getOfficialPortraitBitmap(Context context) {
        Bitmap bmp = cachedPortrait;
        if (bmp != null && !bmp.isRecycled()) {
            return bmp;
        }
        try {
            Bitmap decoded = BitmapFactory.decodeResource(context.getResources(), R.drawable.zoe_official_portrait);
            if (decoded != null) {
                cachedPortrait = decoded;
            }
            return decoded;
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

        float size = Math.min(w, h);
        float cx = w * 0.5f;
        float cy = h * 0.5f;
        float outerStroke = Math.max(1.5f, size * 0.045f);
        float innerStroke = Math.max(1.0f, size * 0.02f);
        float radius = (size * 0.5f) - outerStroke;
        if (radius <= 1f) {
            return;
        }

        Bitmap bmp = getOfficialPortraitBitmap(getContext());
        if (bmp != null && !bmp.isRecycled() && bmp.getWidth() > 0 && bmp.getHeight() > 0) {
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
        }

        if (roundedBadge) {
            rubyRingPaint.setStrokeWidth(innerStroke);
            canvas.drawCircle(cx, cy, Math.max(1f, radius - innerStroke * 0.5f), rubyRingPaint);

            goldRingPaint.setStrokeWidth(outerStroke);
            canvas.drawCircle(cx, cy, radius + outerStroke * 0.35f, goldRingPaint);
        }
    }
}
