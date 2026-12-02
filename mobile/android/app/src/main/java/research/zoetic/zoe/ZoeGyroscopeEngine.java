package research.zoetic.zoe;

import android.content.Context;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.view.Surface;

import java.util.Locale;

/**
 * Zoe Hardware Gyroscope & 6-DOF IMU Stabilization Engine for Guided Vision & Spatial AR.
 *
 * Fuses hardware {@link Sensor#TYPE_GAME_ROTATION_VECTOR} (or {@link Sensor#TYPE_ROTATION_VECTOR})
 * with 3-axis {@link Sensor#TYPE_GYROSCOPE} angular velocity (and complementary accelerometer fallback
 * on devices without fused rotation sensors) into smooth pitch, roll, yaw, stability score,
 * anti-blur shutter gating, and accessible horizon-level guidance.
 *
 * Pure-Java {@link AttitudeFilter} core enables 100% deterministic JVM unit testing without
 * Android framework mocks.
 */
final class ZoeGyroscopeEngine implements SensorEventListener {
    static final float LEVEL_TOLERANCE_DEG = 3.5f;
    static final float STEADY_SPEED_MAX_DEG_PER_SEC = 12.0f;
    static final float SHARP_FRAME_MAX_DEG_PER_SEC = 28.0f;
    static final float TILT_DOWN_ENTER_DEG = -62.0f;
    static final float TILT_DOWN_EXIT_DEG = -48.0f;
    static final long TILT_DOWN_HOLD_MS = 750L;

    enum MotionState {
        STEADY,
        PANNING,
        FAST_MOTION,
        TILTED_DOWN_REST
    }

    static final class Snapshot {
        final float pitchDeg;             // -90 (straight down) .. 0 (level horizon) .. +90 (straight up)
        final float rollDeg;              // -180 .. +180 (0 = level horizon)
        final float yawDeg;               // 0 .. 360 relative heading
        final float angularSpeedDegPerSec;
        final float stabilityScore;       // 0.0 (fast shake) .. 1.0 (rock steady)
        final boolean horizonLevel;       // |rollDeg| <= LEVEL_TOLERANCE_DEG
        final boolean frameSharpEnough;   // safe to analyze/stream without motion blur
        public final boolean motionBlurRisk; // true only on FAST_MOTION (never on TILTED_DOWN_REST)
        final boolean justLeveled;        // rising edge into level + steady
        final MotionState motionState;
        final String guidanceCue;
        final String sensorSource;
        final long timestampMs;

        Snapshot(float pitchDeg,
                 float rollDeg,
                 float yawDeg,
                 float angularSpeedDegPerSec,
                 float stabilityScore,
                 boolean horizonLevel,
                 boolean frameSharpEnough,
                 boolean justLeveled,
                 MotionState motionState,
                 String guidanceCue,
                 String sensorSource,
                 long timestampMs) {
            this.pitchDeg = pitchDeg;
            this.rollDeg = rollDeg;
            this.yawDeg = yawDeg;
            this.angularSpeedDegPerSec = angularSpeedDegPerSec;
            this.stabilityScore = stabilityScore;
            this.horizonLevel = horizonLevel;
            this.frameSharpEnough = frameSharpEnough;
            this.motionBlurRisk = motionState == MotionState.FAST_MOTION;
            this.justLeveled = justLeveled;
            this.motionState = motionState;
            this.guidanceCue = guidanceCue == null ? "" : guidanceCue;
            this.sensorSource = sensorSource == null ? "none" : sensorSource;
            this.timestampMs = timestampMs;
        }

        static Snapshot neutral() {
            return new Snapshot(
                    0f, 0f, 0f, 0f, 1.0f, true, true, false,
                    MotionState.STEADY, "Level & steady", "idle", 0L);
        }

        String compactHudLabel() {
            int rollInt = Math.round(rollDeg);
            int pitchInt = Math.round(pitchDeg);
            return switch (motionState) {
                case TILTED_DOWN_REST -> String.format(Locale.US, "REST %d°", pitchInt);
                case FAST_MOTION -> String.format(Locale.US, "HOLD STEADY · %d°/s", Math.round(angularSpeedDegPerSec));
                case PANNING -> String.format(Locale.US, "PAN %+d° · %+d°", rollInt, pitchInt);
                case STEADY -> horizonLevel
                        ? String.format(Locale.US, "LEVEL %+d° · STEADY", pitchInt)
                        : String.format(Locale.US, "TILT %+d° · STEADY", rollInt);
            };
        }

        String formatVisionAttitudeTag() {
            if ("idle".equals(sensorSource) || "none".equals(sensorSource)) {
                return "";
            }
            String state = switch (motionState) {
                case STEADY -> horizonLevel ? "level and steady" : "steady";
                case PANNING -> "gently panning";
                case FAST_MOTION -> "moving fast";
                case TILTED_DOWN_REST -> "tilted down resting";
            };
            return String.format(Locale.US, "[gyro: pitch %+d deg, roll %+d deg, %s]",
                    Math.round(pitchDeg), Math.round(rollDeg), state);
        }
    }

    interface Listener {
        void onGyroSnapshot(Snapshot snapshot);
    }

    /**
     * Pure-Java attitude fusion, low-pass filter, hysteresis, and anti-blur gating core.
     */
    static final class AttitudeFilter {
        private static final float ATTITUDE_ALPHA = 0.28f;
        private static final float SPEED_ALPHA = 0.35f;

        private boolean initialized;
        private float smoothPitchDeg;
        private float smoothRollDeg;
        private float smoothYawDeg;
        private float smoothSpeedDegPerSec;
        private float prevRawPitchDeg;
        private float prevRawRollDeg;
        private float prevRawYawDeg;
        private long prevAttitudeTimeMs;
        private long tiltDownSinceMs = -1L;
        private boolean inTiltDownRest;
        private boolean wasLevelSteady;
        private int displayRotation = Surface.ROTATION_0;
        private final float[] lastRemappedRotMat = {
                1f, 0f, 0f,
                0f, 1f, 0f,
                0f, 0f, 1f
        };
        private boolean hasRotMat;

        void reset() {
            initialized = false;
            smoothPitchDeg = 0f;
            smoothRollDeg = 0f;
            smoothYawDeg = 0f;
            smoothSpeedDegPerSec = 0f;
            prevRawPitchDeg = 0f;
            prevRawRollDeg = 0f;
            prevRawYawDeg = 0f;
            prevAttitudeTimeMs = 0L;
            tiltDownSinceMs = -1L;
            inTiltDownRest = false;
            wasLevelSteady = false;
            hasRotMat = false;
            lastRemappedRotMat[0] = 1f; lastRemappedRotMat[1] = 0f; lastRemappedRotMat[2] = 0f;
            lastRemappedRotMat[3] = 0f; lastRemappedRotMat[4] = 1f; lastRemappedRotMat[5] = 0f;
            lastRemappedRotMat[6] = 0f; lastRemappedRotMat[7] = 0f; lastRemappedRotMat[8] = 1f;
        }

        boolean copyLatestRotationMatrix(float[] dst9) {
            if (dst9 == null || dst9.length < 9) {
                return false;
            }
            System.arraycopy(lastRemappedRotMat, 0, dst9, 0, 9);
            return hasRotMat;
        }

        void setDisplayRotation(int surfaceRotation) {
            this.displayRotation = surfaceRotation;
        }

        int getDisplayRotation() {
            return displayRotation;
        }

        /**
         * Ingests a raw 3-axis gyroscope sample (rad/s) and updates smoothed angular speed (deg/s).
         */
        float ingestGyroRadPerSec(float gx, float gy, float gz) {
            if (!isFinite(gx) || !isFinite(gy) || !isFinite(gz)) {
                return smoothSpeedDegPerSec;
            }
            double magRad = Math.sqrt((double) gx * gx + (double) gy * gy + (double) gz * gz);
            float degPerSec = (float) Math.toDegrees(magRad);
            smoothSpeedDegPerSec = initialized
                    ? (smoothSpeedDegPerSec + SPEED_ALPHA * (degPerSec - smoothSpeedDegPerSec))
                    : degPerSec;
            return smoothSpeedDegPerSec;
        }

        /**
         * Converts a unit quaternion (qx, qy, qz, qw) in Android sensor frame into a camera-frame
         * attitude snapshot (where holding the phone upright aimed at the horizon is pitch=0, roll=0).
         */
        Snapshot ingestQuaternion(float qx, float qy, float qz, float qw,
                                  long nowMs, String sensorSource) {
            float norm = (float) Math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw);
            if (!isFinite(norm) || norm < 1e-5f) {
                return Snapshot.neutral();
            }
            float x = qx / norm;
            float y = qy / norm;
            float z = qz / norm;
            float w = qw / norm;

            // 3x3 rotation matrix R (device frame -> world ENU frame)
            float r00 = 1f - 2f * (y * y + z * z);
            float r01 = 2f * (x * y - z * w);
            float r02 = 2f * (x * z + y * w);
            float r10 = 2f * (x * y + z * w);
            float r11 = 1f - 2f * (x * x + z * z);
            float r12 = 2f * (y * z - x * w);
            float r20 = 2f * (x * z - y * w);
            float r21 = 2f * (y * z + x * w);
            float r22 = 1f - 2f * (x * x + y * y);

            // Remap horizontal device axes according to screen rotation (camera looks along -Z)
            // Camera right vector in world Z (vertical component) & camera forward (-Z) in world Z:
            float forwardWorldZ = -r22;
            float rightWorldZ;
            float upWorldZ;
            switch (displayRotation) {
                case Surface.ROTATION_90 -> {
                    rightWorldZ = -r21;
                    upWorldZ = r20;
                    lastRemappedRotMat[0] = r01;  lastRemappedRotMat[1] = -r00; lastRemappedRotMat[2] = r02;
                    lastRemappedRotMat[3] = r11;  lastRemappedRotMat[4] = -r10; lastRemappedRotMat[5] = r12;
                    lastRemappedRotMat[6] = r21;  lastRemappedRotMat[7] = -r20; lastRemappedRotMat[8] = r22;
                }
                case Surface.ROTATION_180 -> {
                    rightWorldZ = -r20;
                    upWorldZ = -r21;
                    lastRemappedRotMat[0] = -r00; lastRemappedRotMat[1] = -r01; lastRemappedRotMat[2] = r02;
                    lastRemappedRotMat[3] = -r10; lastRemappedRotMat[4] = -r11; lastRemappedRotMat[5] = r12;
                    lastRemappedRotMat[6] = -r20; lastRemappedRotMat[7] = -r21; lastRemappedRotMat[8] = r22;
                }
                case Surface.ROTATION_270 -> {
                    rightWorldZ = r21;
                    upWorldZ = -r20;
                    lastRemappedRotMat[0] = -r01; lastRemappedRotMat[1] = r00;  lastRemappedRotMat[2] = r02;
                    lastRemappedRotMat[3] = -r11; lastRemappedRotMat[4] = r10;  lastRemappedRotMat[5] = r12;
                    lastRemappedRotMat[6] = -r21; lastRemappedRotMat[7] = r20;  lastRemappedRotMat[8] = r22;
                }
                default -> { // ROTATION_0 (portrait)
                    rightWorldZ = r20;
                    upWorldZ = r21;
                    lastRemappedRotMat[0] = r00;  lastRemappedRotMat[1] = r01;  lastRemappedRotMat[2] = r02;
                    lastRemappedRotMat[3] = r10;  lastRemappedRotMat[4] = r11;  lastRemappedRotMat[5] = r12;
                    lastRemappedRotMat[6] = r20;  lastRemappedRotMat[7] = r21;  lastRemappedRotMat[8] = r22;
                }
            }
            hasRotMat = true;

            float pitchDeg = (float) Math.toDegrees(Math.asin(clamp(forwardWorldZ, -1f, 1f)));
            float rollMag = (float) Math.hypot(rightWorldZ, upWorldZ);
            float rollDeg = rollMag < 0.14f
                    ? (initialized ? smoothRollDeg : 0f)
                    : (float) Math.toDegrees(Math.atan2(rightWorldZ, upWorldZ));
            float yawRad = (float) Math.atan2(-r02, -r12);
            float yawDeg = normalize360((float) Math.toDegrees(yawRad));

            return updateFromEuler(pitchDeg, rollDeg, yawDeg, nowMs, sensorSource);
        }

        /**
         * Complementary fallback for devices without fused rotation vector: computes pitch/roll
         * directly from gravity/accelerometer vector (ax, ay, az in m/s^2).
         */
        Snapshot ingestGravityVector(float ax, float ay, float az, long nowMs, String sensorSource) {
            float g = (float) Math.sqrt(ax * ax + ay * ay + az * az);
            if (!isFinite(g) || g < 1.0f) {
                return Snapshot.neutral();
            }
            float gx = ax / g;
            float gy = ay / g;
            float gz = az / g;

            float rightZ;
            float upZ;
            switch (displayRotation) {
                case Surface.ROTATION_90 -> {
                    rightZ = -gy;
                    upZ = gx;
                }
                case Surface.ROTATION_180 -> {
                    rightZ = -gx;
                    upZ = -gy;
                }
                case Surface.ROTATION_270 -> {
                    rightZ = gy;
                    upZ = -gx;
                }
                default -> {
                    rightZ = gx;
                    upZ = gy;
                }
            }
            float pitchDeg = (float) Math.toDegrees(Math.asin(clamp(-gz, -1f, 1f)));
            float rollMag = (float) Math.hypot(rightZ, upZ);
            float rollDeg = rollMag < 0.14f
                    ? (initialized ? smoothRollDeg : 0f)
                    : (float) Math.toDegrees(Math.atan2(rightZ, upZ));
            return updateFromEuler(pitchDeg, rollDeg, smoothYawDeg, nowMs, sensorSource);
        }

        /**
         * Updates smoothed Euler angles, derives angular velocity if no raw gyro arrived,
         * applies Tilt-Down Safety Rest hysteresis, and builds an immutable {@link Snapshot}.
         */
        Snapshot updateFromEuler(float rawPitchDeg, float rawRollDeg, float rawYawDeg,
                                 long nowMs, String sensorSource) {
            float pitch = clamp(rawPitchDeg, -90f, 90f);
            float roll = normalizeSigned180(rawRollDeg);
            float yaw = normalize360(rawYawDeg);

            if (!initialized) {
                smoothPitchDeg = pitch;
                smoothRollDeg = roll;
                smoothYawDeg = yaw;
                prevRawPitchDeg = pitch;
                prevRawRollDeg = roll;
                prevRawYawDeg = yaw;
                prevAttitudeTimeMs = nowMs;
                initialized = true;
            } else {
                long dtMs = nowMs - prevAttitudeTimeMs;
                if (dtMs >= 5L && dtMs <= 500L) {
                    float dPitch = pitch - prevRawPitchDeg;
                    float dRoll = shortestAngleDelta(prevRawRollDeg, roll);
                    float dYaw = shortestAngleDelta(prevRawYawDeg, yaw);
                    float derivedSpeed = (float) (Math.sqrt(dPitch * dPitch + dRoll * dRoll + dYaw * dYaw) * 1000.0 / dtMs);
                    // Blend derived attitude rate so devices without dedicated gyro still get blur gating
                    if (derivedSpeed > smoothSpeedDegPerSec) {
                        smoothSpeedDegPerSec = smoothSpeedDegPerSec + SPEED_ALPHA * (derivedSpeed - smoothSpeedDegPerSec);
                    } else {
                        smoothSpeedDegPerSec = smoothSpeedDegPerSec + 0.15f * (derivedSpeed - smoothSpeedDegPerSec);
                    }
                }
                prevRawPitchDeg = pitch;
                prevRawRollDeg = roll;
                prevRawYawDeg = yaw;
                prevAttitudeTimeMs = nowMs;

                smoothPitchDeg = smoothPitchDeg + ATTITUDE_ALPHA * (pitch - smoothPitchDeg);
                smoothRollDeg = normalizeSigned180(smoothRollDeg + ATTITUDE_ALPHA * shortestAngleDelta(smoothRollDeg, roll));
                smoothYawDeg = normalize360(smoothYawDeg + ATTITUDE_ALPHA * shortestAngleDelta(smoothYawDeg, yaw));
            }

            // Tilt-down safety rest hysteresis
            if (smoothPitchDeg <= TILT_DOWN_ENTER_DEG) {
                if (tiltDownSinceMs < 0L) {
                    tiltDownSinceMs = nowMs;
                } else if (nowMs - tiltDownSinceMs >= TILT_DOWN_HOLD_MS) {
                    inTiltDownRest = true;
                }
            } else if (smoothPitchDeg >= TILT_DOWN_EXIT_DEG) {
                tiltDownSinceMs = -1L;
                inTiltDownRest = false;
            }

            MotionState state;
            if (inTiltDownRest) {
                state = MotionState.TILTED_DOWN_REST;
            } else if (smoothSpeedDegPerSec > SHARP_FRAME_MAX_DEG_PER_SEC) {
                state = MotionState.FAST_MOTION;
            } else if (smoothSpeedDegPerSec > STEADY_SPEED_MAX_DEG_PER_SEC) {
                state = MotionState.PANNING;
            } else {
                state = MotionState.STEADY;
            }

            boolean horizonLevel = Math.abs(smoothRollDeg) <= LEVEL_TOLERANCE_DEG;
            boolean frameSharpEnough = state == MotionState.STEADY || state == MotionState.PANNING;
            float stabilityScore = clamp(1.0f - (smoothSpeedDegPerSec / 65.0f), 0.0f, 1.0f);
            boolean levelSteadyNow = horizonLevel && state == MotionState.STEADY;
            boolean justLeveled = levelSteadyNow && !wasLevelSteady;
            wasLevelSteady = levelSteadyNow;

            String cue = buildGuidanceCue(smoothPitchDeg, smoothRollDeg, state, horizonLevel);
            return new Snapshot(
                    smoothPitchDeg, smoothRollDeg, smoothYawDeg, smoothSpeedDegPerSec,
                    stabilityScore, horizonLevel, frameSharpEnough, justLeveled,
                    state, cue, sensorSource, nowMs);
        }

        private static String buildGuidanceCue(float pitchDeg, float rollDeg,
                                               MotionState state, boolean horizonLevel) {
            if (state == MotionState.TILTED_DOWN_REST) {
                return "Camera tilted down - resting";
            }
            if (state == MotionState.FAST_MOTION) {
                return "Hold steady for a sharp view";
            }
            if (!horizonLevel && Math.abs(rollDeg) >= 7.0f) {
                return rollDeg > 0f ? "Tilt slightly left to level" : "Tilt slightly right to level";
            }
            if (pitchDeg < -38.0f) {
                return "Aimed downward - steady";
            }
            if (pitchDeg > 38.0f) {
                return "Aimed upward - steady";
            }
            return state == MotionState.STEADY ? "Level & steady" : "Smooth pan";
        }
    }

    private final SensorManager sensorManager;
    private final Sensor rotationSensor;
    private final Sensor gyroSensor;
    private final Sensor fallbackAccelSensor;
    private final String rotationSourceName;
    private final AttitudeFilter filter = new AttitudeFilter();
    private final Listener listener;

    private final Object rotMatLock = new Object();
    private final float[] rawRotMat = new float[9];
    private final float[] remappedRotMat = new float[9];
    private final float[] latestRemappedRotMat = {
            1f, 0f, 0f,
            0f, 1f, 0f,
            0f, 0f, 1f
    };
    private boolean hasRotationMatrix;

    private volatile Snapshot latestSnapshot = Snapshot.neutral();
    private boolean running;
    private long lastNotifyMs;

    ZoeGyroscopeEngine(Context context, Listener listener) {
        this.listener = listener;
        Context app = context.getApplicationContext();
        this.sensorManager = (SensorManager) app.getSystemService(Context.SENSOR_SERVICE);
        Sensor gameRot = sensorManager != null ? sensorManager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR) : null;
        Sensor fullRot = sensorManager != null ? sensorManager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR) : null;
        if (gameRot != null) {
            this.rotationSensor = gameRot;
            this.rotationSourceName = "game_rotation_vector";
        } else if (fullRot != null) {
            this.rotationSensor = fullRot;
            this.rotationSourceName = "rotation_vector";
        } else {
            this.rotationSensor = null;
            this.rotationSourceName = "gravity_complementary";
        }
        this.gyroSensor = sensorManager != null ? sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE) : null;
        this.fallbackAccelSensor = (this.rotationSensor == null && sensorManager != null)
                ? sensorManager.getDefaultSensor(Sensor.TYPE_GRAVITY) != null
                ? sensorManager.getDefaultSensor(Sensor.TYPE_GRAVITY)
                : sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
                : null;
    }

    boolean hasHardwareGyroscope() {
        return gyroSensor != null || rotationSensor != null;
    }

    Snapshot getLatestSnapshot() {
        return latestSnapshot;
    }

    /**
     * Copies the latest display-remapped 3x3 world rotation matrix into {@code dst9}
     * (row-major, matching {@link SensorManager#remapCoordinateSystem}).
     * Returns {@code true} if a fused rotation sample has arrived since {@link #start(int)}.
     */
    boolean copyLatestRotationMatrix(float[] dst9) {
        if (dst9 == null || dst9.length < 9) {
            return false;
        }
        synchronized (rotMatLock) {
            System.arraycopy(latestRemappedRotMat, 0, dst9, 0, 9);
            return hasRotationMatrix;
        }
    }

    boolean isRunning() {
        return running;
    }

    void updateDisplayRotation(int surfaceRotation) {
        filter.setDisplayRotation(surfaceRotation);
    }

    void start(int surfaceRotation) {
        filter.setDisplayRotation(surfaceRotation);
        if (running || sensorManager == null) {
            return;
        }
        filter.reset();
        resetRotMat();
        lastNotifyMs = 0L;
        boolean anyRegistered = false;
        try {
            if (rotationSensor != null) {
                anyRegistered |= sensorManager.registerListener(this, rotationSensor, SensorManager.SENSOR_DELAY_GAME);
            }
            if (gyroSensor != null) {
                anyRegistered |= sensorManager.registerListener(this, gyroSensor, SensorManager.SENSOR_DELAY_GAME);
            }
            if (fallbackAccelSensor != null) {
                anyRegistered |= sensorManager.registerListener(this, fallbackAccelSensor, SensorManager.SENSOR_DELAY_GAME);
            }
        } catch (Throwable ignored) {
            anyRegistered = false;
        }
        running = anyRegistered;
    }

    void stop() {
        if (!running) {
            return;
        }
        running = false;
        if (sensorManager != null) {
            try {
                sensorManager.unregisterListener(this);
            } catch (Throwable ignored) {}
        }
        filter.reset();
        resetRotMat();
        latestSnapshot = Snapshot.neutral();
    }

    private void resetRotMat() {
        synchronized (rotMatLock) {
            hasRotationMatrix = false;
            latestRemappedRotMat[0] = 1f; latestRemappedRotMat[1] = 0f; latestRemappedRotMat[2] = 0f;
            latestRemappedRotMat[3] = 0f; latestRemappedRotMat[4] = 1f; latestRemappedRotMat[5] = 0f;
            latestRemappedRotMat[6] = 0f; latestRemappedRotMat[7] = 0f; latestRemappedRotMat[8] = 1f;
        }
    }

    private void updateRotationMatrixFromSensor(float[] values) {
        try {
            SensorManager.getRotationMatrixFromVector(rawRotMat, values);
            int rot = filter.getDisplayRotation();
            int axisX = SensorManager.AXIS_X;
            int axisY = SensorManager.AXIS_Y;
            switch (rot) {
                case Surface.ROTATION_90 -> {
                    axisX = SensorManager.AXIS_Y;
                    axisY = SensorManager.AXIS_MINUS_X;
                }
                case Surface.ROTATION_180 -> {
                    axisX = SensorManager.AXIS_MINUS_X;
                    axisY = SensorManager.AXIS_MINUS_Y;
                }
                case Surface.ROTATION_270 -> {
                    axisX = SensorManager.AXIS_MINUS_Y;
                    axisY = SensorManager.AXIS_X;
                }
                default -> {
                }
            }
            boolean ok = SensorManager.remapCoordinateSystem(rawRotMat, axisX, axisY, remappedRotMat);
            synchronized (rotMatLock) {
                if (ok) {
                    System.arraycopy(remappedRotMat, 0, latestRemappedRotMat, 0, 9);
                    hasRotationMatrix = true;
                } else if (filter.copyLatestRotationMatrix(latestRemappedRotMat)) {
                    hasRotationMatrix = true;
                }
            }
        } catch (Throwable ignored) {
            synchronized (rotMatLock) {
                if (filter.copyLatestRotationMatrix(latestRemappedRotMat)) {
                    hasRotationMatrix = true;
                }
            }
        }
    }

    @Override
    public void onSensorChanged(SensorEvent event) {
        if (!running || event == null || event.values == null) {
            return;
        }
        long nowMs = System.currentTimeMillis();
        int type = event.sensor.getType();
        if (type == Sensor.TYPE_GYROSCOPE && event.values.length >= 3) {
            filter.ingestGyroRadPerSec(event.values[0], event.values[1], event.values[2]);
            return;
        }
        Snapshot snap = null;
        if ((type == Sensor.TYPE_GAME_ROTATION_VECTOR || type == Sensor.TYPE_ROTATION_VECTOR)
                && event.values.length >= 3) {
            float qx = event.values[0];
            float qy = event.values[1];
            float qz = event.values[2];
            float qw;
            if (event.values.length >= 4 && event.values[3] != 0f) {
                qw = event.values[3];
            } else {
                float sq = 1.0f - (qx * qx + qy * qy + qz * qz);
                qw = sq > 0f ? (float) Math.sqrt(sq) : 0f;
            }
            snap = filter.ingestQuaternion(qx, qy, qz, qw, nowMs, rotationSourceName);
            updateRotationMatrixFromSensor(event.values);
        } else if ((type == Sensor.TYPE_GRAVITY || type == Sensor.TYPE_ACCELEROMETER)
                && event.values.length >= 3) {
            snap = filter.ingestGravityVector(event.values[0], event.values[1], event.values[2], nowMs, rotationSourceName);
        }

        if (snap != null) {
            latestSnapshot = snap;
            // Throttle UI callbacks cleanly to ~30 Hz (or immediate on level lock / state change)
            if (listener != null && (snap.justLeveled || nowMs - lastNotifyMs >= 33L)) {
                lastNotifyMs = nowMs;
                listener.onGyroSnapshot(snap);
            }
        }
    }

    @Override
    public void onAccuracyChanged(Sensor sensor, int accuracy) {
        // No-op: Android fused rotation vector handles internal calibration continuously.
    }

    static float shortestAngleDelta(float fromDeg, float toDeg) {
        float diff = (toDeg - fromDeg) % 360f;
        if (diff > 180f) diff -= 360f;
        if (diff < -180f) diff += 360f;
        return diff;
    }

    static float normalizeSigned180(float deg) {
        float d = deg % 360f;
        if (d > 180f) d -= 360f;
        if (d < -180f) d += 360f;
        return d;
    }

    static float normalize360(float deg) {
        float d = deg % 360f;
        return d < 0f ? d + 360f : d;
    }

    private static float clamp(float v, float lo, float hi) {
        return Math.max(lo, Math.min(hi, v));
    }

    private static boolean isFinite(float v) {
        return !Float.isNaN(v) && !Float.isInfinite(v);
    }
}
