package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

/**
 * Unobtrusive peripheral Artificial Horizon & Gyroscope Stability Gauge for Zoe Guided Vision.
 *
 * Renders a compact translucent level badge with a miniature burnished gold / emerald horizon
 * indicator in the upper-center peripheral zone below the top HUD bar, leaving the central
 * camera subject 100% unobstructed. Skips {@code invalidate()} when hidden or when roll/pitch/state
 * deltas are below {@code 0.15 deg}, respects Reduce Motion, and performs zero allocations in {@code onDraw}.
 */
final class ZoeGyroscopeHorizonView extends View {
    static final float REDRAW_EPSILON_DEG = 0.15f;

    private static final int COLOR_GOLD = Color.rgb(228, 185, 86);
    private static final int COLOR_EMERALD = Color.rgb(52, 211, 153);
    private static final int COLOR_ROSE = Color.rgb(244, 63, 94);
    private static final int COLOR_IVORY = Color.argb(200, 250, 246, 240);
    private static final int COLOR_PILL_BG = Color.argb(132, 14, 12, 20);

    private final Paint wingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint centerTickPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint ringPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pillBgPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pillBorderPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pillTextPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF pillRect = new RectF();

    private ZoeGyroscopeEngine.Snapshot snapshot = ZoeGyroscopeEngine.Snapshot.neutral();
    private float drawnRollDeg;
    private float drawnPitchDeg;
    private boolean hasDrawnSnapshot;

    ZoeGyroscopeHorizonView(Context context) {
        super(context);
        setClickable(false);
        setFocusable(false);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);

        wingPaint.setStyle(Paint.Style.STROKE);
        wingPaint.setStrokeCap(Paint.Cap.ROUND);
        wingPaint.setStrokeWidth(Ui.strokePx(context, 1.5f));

        centerTickPaint.setStyle(Paint.Style.STROKE);
        centerTickPaint.setStrokeCap(Paint.Cap.ROUND);
        centerTickPaint.setStrokeWidth(Ui.strokePx(context, 1.1f));
        centerTickPaint.setColor(COLOR_IVORY);

        ringPaint.setStyle(Paint.Style.STROKE);
        ringPaint.setStrokeWidth(Ui.strokePx(context, 0.9f));
        ringPaint.setColor(Color.argb(85, 228, 185, 86));

        pillBgPaint.setStyle(Paint.Style.FILL);
        pillBgPaint.setColor(COLOR_PILL_BG);

        pillBorderPaint.setStyle(Paint.Style.STROKE);
        pillBorderPaint.setStrokeWidth(Ui.strokePx(context, 0.9f));
        pillBorderPaint.setColor(Color.argb(72, 255, 255, 255));

        pillTextPaint.setColor(Color.WHITE);
        pillTextPaint.setTextAlign(Paint.Align.LEFT);
        pillTextPaint.setTextSize(10.5f * context.getResources().getDisplayMetrics().density);
        pillTextPaint.setTypeface(Typeface.MONOSPACE);
    }

    static boolean shouldRedraw(
            ZoeGyroscopeEngine.Snapshot prev,
            float drawnRollDeg,
            float drawnPitchDeg,
            boolean hasDrawn,
            ZoeGyroscopeEngine.Snapshot next) {
        if (next == null) {
            return false;
        }
        if (!hasDrawn || prev == null) {
            return true;
        }
        if (next.motionState != prev.motionState || next.horizonLevel != prev.horizonLevel) {
            return true;
        }
        float rollDelta = Math.abs(ZoeGyroscopeEngine.shortestAngleDelta(drawnRollDeg, next.rollDeg));
        float pitchDelta = Math.abs(next.pitchDeg - drawnPitchDeg);
        return rollDelta >= REDRAW_EPSILON_DEG || pitchDelta >= REDRAW_EPSILON_DEG;
    }

    void updateSnapshot(ZoeGyroscopeEngine.Snapshot snap) {
        if (snap == null) {
            return;
        }
        if (getVisibility() != VISIBLE) {
            this.snapshot = snap;
            this.drawnRollDeg = snap.rollDeg;
            this.drawnPitchDeg = snap.pitchDeg;
            this.hasDrawnSnapshot = false;
            return;
        }
        if (!shouldRedraw(this.snapshot, drawnRollDeg, drawnPitchDeg, hasDrawnSnapshot, snap)) {
            this.snapshot = snap;
            return;
        }
        this.snapshot = snap;
        if (Ui.isComfortMotionReduced()) {
            drawnRollDeg = snap.rollDeg;
            drawnPitchDeg = snap.pitchDeg;
        } else {
            float dRoll = ZoeGyroscopeEngine.shortestAngleDelta(drawnRollDeg, snap.rollDeg);
            float dPitch = snap.pitchDeg - drawnPitchDeg;
            drawnRollDeg = Math.abs(dRoll) < REDRAW_EPSILON_DEG ? snap.rollDeg : (drawnRollDeg + 0.35f * dRoll);
            drawnPitchDeg = Math.abs(dPitch) < REDRAW_EPSILON_DEG ? snap.pitchDeg : (drawnPitchDeg + 0.35f * dPitch);
        }
        hasDrawnSnapshot = true;
        invalidate();
    }

    @Override
    protected void onVisibilityChanged(View changedView, int visibility) {
        super.onVisibilityChanged(changedView, visibility);
        if (changedView == this && visibility == VISIBLE) {
            hasDrawnSnapshot = false;
            invalidate();
        }
    }

    ZoeGyroscopeEngine.Snapshot getSnapshot() {
        return snapshot;
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        if (getVisibility() != VISIBLE) {
            return;
        }
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) {
            return;
        }

        Context ctx = getContext();
        boolean landscape = w > h;
        float cx = w * 0.5f;
        float gaugeCy = landscape
                ? Math.min(h * 0.24f, Ui.dp(ctx, 128))
                : Math.max(Ui.dp(ctx, 168), h * 0.195f);

        int accent;
        if (snapshot.motionState == ZoeGyroscopeEngine.MotionState.FAST_MOTION) {
            accent = COLOR_ROSE;
        } else if (snapshot.horizonLevel && snapshot.motionState == ZoeGyroscopeEngine.MotionState.STEADY) {
            accent = COLOR_EMERALD;
        } else {
            accent = COLOR_GOLD;
        }
        boolean resting = snapshot.motionState == ZoeGyroscopeEngine.MotionState.TILTED_DOWN_REST;
        wingPaint.setColor(resting ? Ui.withAlpha(accent, 130) : accent);
        ringPaint.setColor(Ui.withAlpha(accent, 88));
        pillBorderPaint.setColor(Ui.withAlpha(accent, resting ? 55 : 92));

        String label = snapshot.compactHudLabel();
        float textW = pillTextPaint.measureText(label);
        float density = ctx.getResources().getDisplayMetrics().density;
        float miniRadius = 8.5f * density;
        float padH = Ui.dp(ctx, 10);
        float gap = Ui.dp(ctx, 7);
        float pillH = Ui.dp(ctx, 24);
        float totalContentW = miniRadius * 2f + gap + textW;
        float pillW = totalContentW + padH * 2f;

        pillRect.set(cx - pillW * 0.5f, gaugeCy - pillH * 0.5f, cx + pillW * 0.5f, gaugeCy + pillH * 0.5f);
        canvas.drawRoundRect(pillRect, pillH * 0.5f, pillH * 0.5f, pillBgPaint);
        canvas.drawRoundRect(pillRect, pillH * 0.5f, pillH * 0.5f, pillBorderPaint);

        // Peripheral miniature horizon gauge on left side of translucent pill
        float iconCx = pillRect.left + padH + miniRadius;
        float iconCy = pillRect.centerY();
        canvas.drawCircle(iconCx, iconCy, miniRadius, ringPaint);
        float pitchOffsetPx = Math.max(-miniRadius * 0.42f, Math.min(miniRadius * 0.42f, (drawnPitchDeg / 45f) * miniRadius * 0.42f));
        float bracket = miniRadius * 0.34f;
        canvas.drawLine(iconCx - bracket, iconCy, iconCx + bracket, iconCy, centerTickPaint);

        float wingOuter = miniRadius * 0.78f;
        float innerGap = miniRadius * 0.24f;
        canvas.save();
        canvas.rotate(-drawnRollDeg, iconCx, iconCy);
        float hy = iconCy + pitchOffsetPx;
        canvas.drawLine(iconCx - wingOuter, hy, iconCx - innerGap, hy, wingPaint);
        canvas.drawLine(iconCx + innerGap, hy, iconCx + wingOuter, hy, wingPaint);
        canvas.restore();

        // Compact readout text right next to the mini horizon gauge
        pillTextPaint.setColor(accent);
        Paint.FontMetrics fm = pillTextPaint.getFontMetrics();
        float textBaseline = pillRect.centerY() - (fm.ascent + fm.descent) * 0.5f;
        float textX = iconCx + miniRadius + gap;
        canvas.drawText(label, textX, textBaseline, pillTextPaint);
    }
}
