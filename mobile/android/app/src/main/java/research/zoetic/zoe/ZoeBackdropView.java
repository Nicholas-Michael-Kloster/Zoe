package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Shader;
import android.view.View;

/**
 * Illuminated Fine-Press Folio ambient atelier canvas:
 * Nocturnal Velvet (#11070E) with a gentle candlelit Ruby-Gold-Teal glow in Dark mode,
 * or Archival Vellum (#F6EFE2) with a warm sunlit Gold-Ruby-Teal mist in Light mode.
 * Zero grids, zero dots, zero distracting visual noise.
 */
final class ZoeBackdropView extends View {
    private final Paint rubyGlowPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint tealGlowPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private int lastW = -1;
    private int lastH = -1;
    private boolean lastDark;

    ZoeBackdropView(Context context) {
        super(context);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        setLayerType(LAYER_TYPE_HARDWARE, null);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        Context ctx = getContext();
        boolean dark = Ui.isDark(ctx);
        canvas.drawColor(Ui.bgColor(ctx));

        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) {
            return;
        }
        if (w != lastW || h != lastH || dark != lastDark) {
            lastW = w;
            lastH = h;
            lastDark = dark;

            float radius = Math.max(w, h) * 0.65f;
            int rubyCenter = dark
                    ? Color.argb(66, 166, 28, 60)    // Candlelit Living Ruby glow
                    : Color.argb(38, 212, 130, 90);  // Warm sunlit parchment blush
            int goldMid = dark
                    ? Color.argb(28, 232, 192, 89)   // Subtle Burnished Gold warmth
                    : Color.argb(34, 184, 138, 46);  // Soft Vellum gold mist
            rubyGlowPaint.setShader(new RadialGradient(
                    w * 0.22f, h * 0.14f, radius,
                    new int[]{rubyCenter, goldMid, Color.TRANSPARENT},
                    new float[]{0f, 0.48f, 1f},
                    Shader.TileMode.CLAMP));

            int tealCenter = dark
                    ? Color.argb(58, 21, 97, 109)    // Calm Peacock Teal atelier depth
                    : Color.argb(34, 21, 97, 109);   // Whisper-soft Peacock Teal tint
            int tealMid = dark
                    ? Color.argb(22, 43, 196, 204)
                    : Color.argb(14, 184, 138, 46);
            tealGlowPaint.setShader(new RadialGradient(
                    w * 0.80f, h * 0.82f, radius,
                    new int[]{tealCenter, tealMid, Color.TRANSPARENT},
                    new float[]{0f, 0.52f, 1f},
                    Shader.TileMode.CLAMP));
        }
        canvas.drawRect(0, 0, w, h, rubyGlowPaint);
        canvas.drawRect(0, 0, w, h, tealGlowPaint);
    }
}
