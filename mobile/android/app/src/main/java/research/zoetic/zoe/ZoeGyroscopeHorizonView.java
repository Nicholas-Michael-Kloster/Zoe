package research.zoetic.zoe;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

/**
 * Minimal, zero-clutter Artificial Horizon & Gyroscope Stability Reticle for Zoe Guided Vision.
 *
 * Renders whisper-fine burnished gold / emerald level ticks rotating smoothly with camera roll
 * and pitching subtly with vertical tilt, plus a compact status chip. Automatically respects
 * Reduce Motion via {@link Ui#isComfortMotionReduced()} and uses zero per-frame allocations.
 */
final class ZoeGyroscopeHorizonView extends View {
    private static final int COLOR_GOLD = Color.rgb(228, 185, 86);
    private static final int COLOR_EMERALD = Color.rgb(52, 211, 153);
    private static final int COLOR_ROSE = Color.rgb(244, 63, 94);
    private static final int COLOR_IVORY = Color.argb(215, 250, 246, 240);
    private static final int COLOR_PILL_BG = Color.argb(150, 18, 12, 20);

    private final Paint wingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint centerTickPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint ringPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pillBgPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint pillTextPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF pillRect = new RectF();

    private ZoeGyroscopeEngine.Snapshot snapshot = ZoeGyroscopeEngine.Snapshot.neutral();
    private float drawnRollDeg;
    private float drawnPitchDeg;

    ZoeGyroscopeHorizonView(Context context) {
        super(context);
        setClickable(false);
        setFocusable(false);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);

        wingPaint.setStyle(Paint.Style.STROKE);
        wingPaint.setStrokeCap(Paint.Cap.ROUND);
        wingPaint.setStrokeWidth(Ui.strokePx(context, 1.8f));

        centerTickPaint.setStyle(Paint.Style.STROKE);
        centerTickPaint.setStrokeCap(Paint.Cap.ROUND);
        centerTickPaint.setStrokeWidth(Ui.strokePx(context, 1.5f));
        centerTickPaint.setColor(COLOR_IVORY);

        ringPaint.setStyle(Paint.Style.STROKE);
        ringPaint.setStrokeWidth(Ui.strokePx(context, 1.0f));
        ringPaint.setColor(Color.argb(95, 228, 185, 86));

        pillBgPaint.setStyle(Paint.Style.FILL);
        pillBgPaint.setColor(COLOR_PILL_BG);

        pillTextPaint.setColor(Color.WHITE);
        pillTextPaint.setTextAlign(Paint.Align.CENTER);
        pillTextPaint.setTextSize(Ui.dp(context, 11));
        pillTextPaint.setTypeface(Typeface.MONOSPACE);
    }

    void updateSnapshot(ZoeGyroscopeEngine.Snapshot snap) {
        if (snap == null) {
            return;
        }
        this.snapshot = snap;
        if (Ui.isComfortMotionReduced()) {
            drawnRollDeg = snap.rollDeg;
            drawnPitchDeg = snap.pitchDeg;
        } else {
            drawnRollDeg += 0.35f * ZoeGyroscopeEngine.shortestAngleDelta(drawnRollDeg, snap.rollDeg);
            drawnPitchDeg += 0.35f * (snap.pitchDeg - drawnPitchDeg);
        }
        invalidate();
    }

    ZoeGyroscopeEngine.Snapshot getSnapshot() {
        return snapshot;
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        int w = getWidth();
        int h = getHeight();
        if (w <= 0 || h <= 0) {
            return;
        }

        float cx = w * 0.5f;
        float cy = h * 0.44f;
        float radius = Math.min(w, h) * 0.145f;
        float innerGap = radius * 0.36f;
        float pitchOffsetPx = Math.max(-radius * 0.48f, Math.min(radius * 0.48f, (drawnPitchDeg / 45f) * radius * 0.48f));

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

        // Subtle outer compass/horizon reference ring
        canvas.drawCircle(cx, cy, radius * 1.12f, ringPaint);

        // Fixed reference reticle dot & center brackets
        float bracket = radius * 0.14f;
        canvas.drawLine(cx - bracket, cy, cx - bracket * 0.35f, cy, centerTickPaint);
        canvas.drawLine(cx + bracket * 0.35f, cy, cx + bracket, cy, centerTickPaint);
        canvas.drawCircle(cx, cy, Math.max(2f, radius * 0.032f), wingPaint);

        // Rotating horizon wings compensating for roll & pitching vertically (cleanly inset inside ring)
        float wingOuter = radius * 0.84f;
        canvas.save();
        canvas.rotate(-drawnRollDeg, cx, cy);
        float hy = cy + pitchOffsetPx;
        canvas.drawLine(cx - wingOuter, hy, cx - innerGap, hy, wingPaint);
        canvas.drawLine(cx + innerGap, hy, cx + wingOuter, hy, wingPaint);
        // Fine downward wingtips for aviation-style horizon readability
        float tip = radius * 0.12f;
        canvas.drawLine(cx - innerGap, hy, cx - innerGap, hy + tip, wingPaint);
        canvas.drawLine(cx + innerGap, hy, cx + innerGap, hy + tip, wingPaint);
        canvas.restore();

        // Compact bottom micro-pill readout ("LEVEL +2° · STEADY")
        String label = snapshot.compactHudLabel();
        float textW = pillTextPaint.measureText(label);
        float padH = Ui.dp(getContext(), 10);
        float pillH = Ui.dp(getContext(), 22);
        float pillTop = cy + radius * 1.32f;
        pillRect.set(cx - textW * 0.5f - padH, pillTop, cx + textW * 0.5f + padH, pillTop + pillH);
        canvas.drawRoundRect(pillRect, pillH * 0.5f, pillH * 0.5f, pillBgPaint);
        pillTextPaint.setColor(accent);
        Paint.FontMetrics fm = pillTextPaint.getFontMetrics();
        float textBaseline = pillRect.centerY() - (fm.ascent + fm.descent) * 0.5f;
        canvas.drawText(label, cx, textBaseline, pillTextPaint);
    }
}
