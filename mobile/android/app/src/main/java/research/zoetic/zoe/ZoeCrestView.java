package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;

/**
 * Pixel-crisp vector renderer for Zoe Ruth Kloster's canonical 18x18 crimson
 * 4-stroke flower crest (from zoe_gem_fb.c: #C81E3A crimson field, #FAF8F2 ivory
 * petals & stem, #9CA4B4 brushed bezel, #141822 outer frame).
 */
final class ZoeCrestView extends View {
    private static final String[] GRID = {
            "BBBBBBBBBBBBBBBBBB",
            "BWWWWWWWWWWWWWWWWB",
            "BWCCCCCCCCCCCCCCWB",
            "BWCCCCCCCCCCCCCCWB",
            "BWCCWWCCWWCCWWCCWB",
            "BWCCCWWWWWWWWCCCWB",
            "BWCCCCWWWWWWCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCWWCWWCWWCCCWB",
            "BWCCCCWWWWWWCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCCCCWWCCCCCCWB",
            "BWCCCCCCCCCCCCCCWB",
            "BGGGGGGGGGGGGGGGGB",
            "BBBBBBBBBBBBBBBBBB"
    };

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF cellRect = new RectF();
    private final RectF outerRect = new RectF();
    private final int colorCrimson = Color.parseColor("#C81E3A");
    private final int colorIvory = Color.parseColor("#FAF8F2");
    private final int colorBezel = Color.parseColor("#9CA4B4");
    private final int colorFrame = Color.parseColor("#141822");
    private boolean roundedBadge = true;

    ZoeCrestView(Context context) {
        super(context);
        setContentDescription("Zoe crimson flower crest");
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
        float left = (w - size) * 0.5f;
        float top = (h - size) * 0.5f;

        if (roundedBadge) {
            outerRect.set(left, top, left + size, top + size);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(colorFrame);
            float radius = size * 0.24f;
            canvas.drawRoundRect(outerRect, radius, radius, paint);

            float inset = size * 0.09f;
            float innerSize = size - inset * 2f;
            drawGrid(canvas, left + inset, top + inset, innerSize);
        } else {
            drawGrid(canvas, left, top, size);
        }
    }

    private void drawGrid(Canvas canvas, float startX, float startY, float totalSize) {
        int rows = GRID.length;
        int cols = GRID[0].length();
        float cellW = totalSize / cols;
        float cellH = totalSize / rows;
        paint.setStyle(Paint.Style.FILL);
        paint.setAntiAlias(false);

        for (int r = 0; r < rows; r++) {
            String row = GRID[r];
            for (int c = 0; c < cols; c++) {
                char ch = row.charAt(c);
                if (ch == 'C') {
                    paint.setColor(colorCrimson);
                } else if (ch == 'W') {
                    paint.setColor(colorIvory);
                } else if (ch == 'G') {
                    paint.setColor(colorBezel);
                } else {
                    paint.setColor(colorFrame);
                }
                cellRect.set(
                        startX + c * cellW,
                        startY + r * cellH,
                        startX + (c + 1) * cellW + 0.5f,
                        startY + (r + 1) * cellH + 0.5f);
                canvas.drawRect(cellRect, paint);
            }
        }
        paint.setAntiAlias(true);
    }
}
