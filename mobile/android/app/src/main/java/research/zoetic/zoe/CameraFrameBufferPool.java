package research.zoetic.zoe;

import android.graphics.Bitmap;
import android.graphics.ImageFormat;

import androidx.camera.core.ImageProxy;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.util.Arrays;

/**
 * Zero-Allocation CameraX YUV_420_888 to Upright ARGB Bitmap & 8x8 Luma Pool.
 *
 * Reuses pre-allocated {@code argbBuffer}, {@code uprightBitmap}, {@code lumaThumbBuffer},
 * and {@code ReusableByteArrayOutputStream} across consecutive same-dimension frames using
 * direct inverse-rotated sampling (zero per-frame {@code Matrix}, zero rotation
 * {@code Bitmap.createBitmap}, and zero per-frame {@code int[]} / {@code byte[64]} churn).
 */
public final class CameraFrameBufferPool {
    public static final int DEFAULT_MAX_LONG_EDGE = 512;
    public static final int DEFAULT_JPEG_QUALITY = 80;
    public static final int LUMA_THUMB_BYTES = LiveVisionStreamEngine.THUMB_BYTES;

    /**
     * Reusable ByteArrayOutputStream that retains its internal byte[] backing buffer
     * across {@link #reset()} calls to eliminate per-snapshot JPEG encoding allocations.
     */
    public static final class ReusableByteArrayOutputStream extends ByteArrayOutputStream {
        public ReusableByteArrayOutputStream(int initialCapacity) {
            super(Math.max(1024, initialCapacity));
        }

        public int capacity() {
            return buf.length;
        }

        public byte[] internalBuffer() {
            return buf;
        }
    }

    /**
     * Snapshot view of the latest processed frame. {@code argbPixels}, {@code lumaThumb8x8},
     * and {@code bitmap} are owned and reused by the pool across same-dimension frames;
     * callers needing an independent snapshot across frames should invoke
     * {@link #copyLatestBitmap()} or {@link #encodeLatestJpeg()}.
     */
    public static final class ProcessedFrame {
        public final int width;
        public final int height;
        public final int rotationDegrees;
        public final int[] argbPixels;
        public final byte[] lumaThumb8x8;
        public final Bitmap bitmap;

        ProcessedFrame(
                int width,
                int height,
                int rotationDegrees,
                int[] argbPixels,
                byte[] lumaThumb8x8,
                Bitmap bitmap) {
            this.width = width;
            this.height = height;
            this.rotationDegrees = rotationDegrees;
            this.argbPixels = argbPixels;
            this.lumaThumb8x8 = lumaThumb8x8;
            this.bitmap = bitmap;
        }
    }

    private final Object poolLock = new Object();
    private final int maxLongEdge;
    private final byte[] lumaThumbBuffer = new byte[LUMA_THUMB_BYTES];
    private final ReusableByteArrayOutputStream jpegStream = new ReusableByteArrayOutputStream(65_536);

    private int[] argbBuffer;
    private Bitmap uprightBitmap;
    private int latestWidth;
    private int latestHeight;
    private int latestRotationDegrees;

    public CameraFrameBufferPool() {
        this(DEFAULT_MAX_LONG_EDGE);
    }

    public CameraFrameBufferPool(int maxLongEdge) {
        this.maxLongEdge = Math.max(64, Math.min(1024, maxLongEdge));
    }

    /**
     * Processes a CameraX {@link ImageProxy} (YUV_420_888) into the pooled upright ARGB buffer,
     * pooled {@link Bitmap}, and pooled 8x8 luma fingerprint. Does not close {@code proxy}.
     */
    public ProcessedFrame processImageProxy(ImageProxy proxy) {
        return processImageProxy(proxy, false);
    }

    public ProcessedFrame processImageProxy(ImageProxy proxy, boolean mirrorHorizontal) {
        if (proxy == null || proxy.getFormat() != ImageFormat.YUV_420_888) {
            return null;
        }
        ImageProxy.PlaneProxy[] planes = proxy.getPlanes();
        if (planes == null || planes.length < 3) {
            return null;
        }
        int srcW = proxy.getWidth();
        int srcH = proxy.getHeight();
        int rot = proxy.getImageInfo() != null ? proxy.getImageInfo().getRotationDegrees() : 0;
        return convertYuvBuffersToArgb(
                planes[0].getBuffer(), planes[0].getRowStride(), planes[0].getPixelStride(),
                planes[1].getBuffer(), planes[1].getRowStride(), planes[1].getPixelStride(),
                planes[2].getBuffer(), planes[2].getRowStride(), planes[2].getPixelStride(),
                srcW, srcH, rot, mirrorHorizontal);
    }

    /**
     * Ingests an {@code RGBA_8888} buffer (e.g., from {@code ImageReader} during MediaProjection
     * screenshare), stripping any {@code rowStride > width * pixelStride} padding and scaling
     * cleanly into the zero-allocation upright ARGB pool + 8x8 luma fingerprint.
     */
    public ProcessedFrame processRgbaBuffer(
            ByteBuffer rgbaBuf, int srcWidth, int srcHeight, int rowStride, int pixelStride) {
        if (rgbaBuf == null || srcWidth <= 0 || srcHeight <= 0 || pixelStride <= 0) {
            return null;
        }
        int step = Math.max(1, Math.max(srcWidth, srcHeight) / maxLongEdge);
        int outW = Math.max(1, srcWidth / step);
        int outH = Math.max(1, srcHeight / step);
        int effectiveRowStride = Math.max(rowStride, srcWidth * pixelStride);
        int limit = rgbaBuf.limit();

        synchronized (poolLock) {
            ensureBuffersLocked(outW, outH);
            int dst = 0;
            for (int dstY = 0; dstY < outH; dstY++) {
                int srcY = Math.min(srcHeight - 1, dstY * step);
                int rowOff = srcY * effectiveRowStride;
                for (int dstX = 0; dstX < outW; dstX++) {
                    int srcX = Math.min(srcWidth - 1, dstX * step);
                    int off = rowOff + srcX * pixelStride;
                    if (off >= 0 && off + 3 < limit) {
                        int r = rgbaBuf.get(off) & 0xFF;
                        int g = rgbaBuf.get(off + 1) & 0xFF;
                        int b = rgbaBuf.get(off + 2) & 0xFF;
                        int a = rgbaBuf.get(off + 3) & 0xFF;
                        argbBuffer[dst++] = (a << 24) | (r << 16) | (g << 8) | b;
                    } else {
                        argbBuffer[dst++] = 0xFF000000;
                    }
                }
            }
            return finalizeFrameLocked(outW, outH, 0);
        }
    }

    /**
     * Pure byte[] RGBA_8888 entry point for deterministic JVM unit testing of rowStride stripping.
     */
    public ProcessedFrame convertRgbaBytesToArgb(
            byte[] rgbaBytes, int srcWidth, int srcHeight, int rowStride, int pixelStride) {
        if (rgbaBytes == null || srcWidth <= 0 || srcHeight <= 0 || pixelStride <= 0) {
            return null;
        }
        return processRgbaBuffer(ByteBuffer.wrap(rgbaBytes), srcWidth, srcHeight, rowStride, pixelStride);
    }

    /**
     * Pure byte[] YUV_420_888 entry point for deterministic JVM unit testing without Robolectric
     * or CameraX ImageProxy stubs. Reuses {@code argbBuffer}, {@code lumaThumbBuffer}, and
     * {@code uprightBitmap} across consecutive calls with matching upright dimensions.
     */
    public ProcessedFrame convertYuvPlanesToArgb(
            byte[] yPlane, int yRowStride, int yPixelStride,
            byte[] uPlane, int uRowStride, int uPixelStride,
            byte[] vPlane, int vRowStride, int vPixelStride,
            int srcWidth, int srcHeight, int rotationDegrees) {
        if (yPlane == null || uPlane == null || vPlane == null || srcWidth <= 0 || srcHeight <= 0) {
            return null;
        }
        int rot = normalizeRotation(rotationDegrees);
        int step = Math.max(1, Math.max(srcWidth, srcHeight) / maxLongEdge);
        int sampleW = Math.max(1, srcWidth / step);
        int sampleH = Math.max(1, srcHeight / step);
        boolean swapAxes = (rot == 90 || rot == 270);
        int outW = swapAxes ? sampleH : sampleW;
        int outH = swapAxes ? sampleW : sampleH;

        synchronized (poolLock) {
            ensureBuffersLocked(outW, outH);
            int yLim = yPlane.length;
            int uLim = uPlane.length;
            int vLim = vPlane.length;

            int dst = 0;
            for (int dstY = 0; dstY < outH; dstY++) {
                for (int dstX = 0; dstX < outW; dstX++) {
                    int sxIdx;
                    int syIdx;
                    if (rot == 90) {
                        sxIdx = dstY;
                        syIdx = (sampleH - 1) - dstX;
                    } else if (rot == 180) {
                        sxIdx = (sampleW - 1) - dstX;
                        syIdx = (sampleH - 1) - dstY;
                    } else if (rot == 270) {
                        sxIdx = (sampleW - 1) - dstY;
                        syIdx = dstX;
                    } else {
                        sxIdx = dstX;
                        syIdx = dstY;
                    }
                    int srcX = Math.min(srcWidth - 1, sxIdx * step);
                    int srcY = Math.min(srcHeight - 1, syIdx * step);

                    int yo = srcY * yRowStride + srcX * yPixelStride;
                    int uvX = srcX >> 1;
                    int uvY = srcY >> 1;
                    int uo = uvY * uRowStride + uvX * uPixelStride;
                    int vo = uvY * vRowStride + uvX * vPixelStride;

                    int yVal = (yo >= 0 && yo < yLim) ? (yPlane[yo] & 0xFF) : 0;
                    int uVal = (uo >= 0 && uo < uLim) ? ((uPlane[uo] & 0xFF) - 128) : 0;
                    int vVal = (vo >= 0 && vo < vLim) ? ((vPlane[vo] & 0xFF) - 128) : 0;

                    argbBuffer[dst++] = yuvToArgb(yVal, uVal, vVal);
                }
            }
            return finalizeFrameLocked(outW, outH, rot);
        }
    }

    /**
     * Direct {@link ByteBuffer} YUV_420_888 conversion used by CameraX {@link ImageProxy}
     * without copying plane ByteBuffers to intermediate byte arrays.
     */
    public ProcessedFrame convertYuvBuffersToArgb(
            ByteBuffer yBuf, int yRowStride, int yPixelStride,
            ByteBuffer uBuf, int uRowStride, int uPixelStride,
            ByteBuffer vBuf, int vRowStride, int vPixelStride,
            int srcWidth, int srcHeight, int rotationDegrees) {
        return convertYuvBuffersToArgb(
                yBuf, yRowStride, yPixelStride,
                uBuf, uRowStride, uPixelStride,
                vBuf, vRowStride, vPixelStride,
                srcWidth, srcHeight, rotationDegrees, false);
    }

    public ProcessedFrame convertYuvBuffersToArgb(
            ByteBuffer yBuf, int yRowStride, int yPixelStride,
            ByteBuffer uBuf, int uRowStride, int uPixelStride,
            ByteBuffer vBuf, int vRowStride, int vPixelStride,
            int srcWidth, int srcHeight, int rotationDegrees, boolean mirrorHorizontal) {
        if (yBuf == null || uBuf == null || vBuf == null || srcWidth <= 0 || srcHeight <= 0) {
            return null;
        }
        int rot = normalizeRotation(rotationDegrees);
        int step = Math.max(1, Math.max(srcWidth, srcHeight) / maxLongEdge);
        int sampleW = Math.max(1, srcWidth / step);
        int sampleH = Math.max(1, srcHeight / step);
        boolean swapAxes = (rot == 90 || rot == 270);
        int outW = swapAxes ? sampleH : sampleW;
        int outH = swapAxes ? sampleW : sampleH;

        synchronized (poolLock) {
            ensureBuffersLocked(outW, outH);
            int yLim = yBuf.limit();
            int uLim = uBuf.limit();
            int vLim = vBuf.limit();

            int dst = 0;
            for (int dstY = 0; dstY < outH; dstY++) {
                for (int dstX = 0; dstX < outW; dstX++) {
                    int logicalX = mirrorHorizontal ? ((outW - 1) - dstX) : dstX;
                    int sxIdx;
                    int syIdx;
                    if (rot == 90) {
                        sxIdx = dstY;
                        syIdx = (sampleH - 1) - logicalX;
                    } else if (rot == 180) {
                        sxIdx = (sampleW - 1) - logicalX;
                        syIdx = (sampleH - 1) - dstY;
                    } else if (rot == 270) {
                        sxIdx = (sampleW - 1) - dstY;
                        syIdx = logicalX;
                    } else {
                        sxIdx = logicalX;
                        syIdx = dstY;
                    }
                    int srcX = Math.min(srcWidth - 1, sxIdx * step);
                    int srcY = Math.min(srcHeight - 1, syIdx * step);

                    int yo = srcY * yRowStride + srcX * yPixelStride;
                    int uvX = srcX >> 1;
                    int uvY = srcY >> 1;
                    int uo = uvY * uRowStride + uvX * uPixelStride;
                    int vo = uvY * vRowStride + uvX * vPixelStride;

                    int yVal = (yo >= 0 && yo < yLim) ? (yBuf.get(yo) & 0xFF) : 0;
                    int uVal = (uo >= 0 && uo < uLim) ? ((uBuf.get(uo) & 0xFF) - 128) : 0;
                    int vVal = (vo >= 0 && vo < vLim) ? ((vBuf.get(vo) & 0xFF) - 128) : 0;

                    argbBuffer[dst++] = yuvToArgb(yVal, uVal, vVal);
                }
            }
            return finalizeFrameLocked(outW, outH, rot);
        }
    }

    /**
     * Compresses the latest pooled upright Bitmap into JPEG using the reusable
     * {@link ReusableByteArrayOutputStream} buffer. Returns {@code null} if no Bitmap exists.
     */
    public byte[] encodeLatestJpeg() {
        return encodeLatestJpeg(DEFAULT_JPEG_QUALITY);
    }

    public byte[] encodeLatestJpeg(int quality) {
        int clampedQuality = Math.max(30, Math.min(100, quality));
        synchronized (poolLock) {
            if (uprightBitmap == null || uprightBitmap.isRecycled()) {
                return null;
            }
            jpegStream.reset();
            boolean ok = uprightBitmap.compress(Bitmap.CompressFormat.JPEG, clampedQuality, jpegStream);
            if (!ok || jpegStream.size() == 0) {
                return null;
            }
            return jpegStream.toByteArray();
        }
    }

    /**
     * Returns an independent copy of the latest upright Bitmap for callers that hold it across frames
     * (e.g., async OCR/VLM or Teach-Zoe frame tagging). Caller owns and should recycle the copy.
     */
    public Bitmap copyLatestBitmap() {
        synchronized (poolLock) {
            if (uprightBitmap == null || uprightBitmap.isRecycled()) {
                return null;
            }
            return uprightBitmap.copy(Bitmap.Config.ARGB_8888, false);
        }
    }

    /**
     * Returns a defensive 64-byte copy of the latest 8x8 luminance fingerprint.
     */
    public byte[] copyLatestLumaThumb() {
        synchronized (poolLock) {
            return Arrays.copyOf(lumaThumbBuffer, lumaThumbBuffer.length);
        }
    }

    public int getLatestWidth() {
        synchronized (poolLock) {
            return latestWidth;
        }
    }

    public int getLatestHeight() {
        synchronized (poolLock) {
            return latestHeight;
        }
    }

    public int getLatestRotationDegrees() {
        synchronized (poolLock) {
            return latestRotationDegrees;
        }
    }

    /**
     * Releases pooled Bitmap and clears pixel/JPEG buffers. Safe to call repeatedly from {@code onDestroy()}.
     */
    public void release() {
        synchronized (poolLock) {
            if (uprightBitmap != null && !uprightBitmap.isRecycled()) {
                uprightBitmap.recycle();
            }
            uprightBitmap = null;
            argbBuffer = null;
            Arrays.fill(lumaThumbBuffer, (byte) 0);
            jpegStream.reset();
            latestWidth = 0;
            latestHeight = 0;
            latestRotationDegrees = 0;
        }
    }

    int[] getArgbBufferForTest() {
        synchronized (poolLock) {
            return argbBuffer;
        }
    }

    byte[] getLumaThumbBufferForTest() {
        synchronized (poolLock) {
            return lumaThumbBuffer;
        }
    }

    Bitmap getUprightBitmapForTest() {
        synchronized (poolLock) {
            return uprightBitmap;
        }
    }

    ReusableByteArrayOutputStream getJpegStreamForTest() {
        synchronized (poolLock) {
            return jpegStream;
        }
    }

    private void ensureBuffersLocked(int outW, int outH) {
        int needed = outW * outH;
        if (argbBuffer == null || argbBuffer.length != needed) {
            argbBuffer = new int[needed];
        }
        boolean bitmapMismatch = uprightBitmap == null
                || uprightBitmap.isRecycled()
                || uprightBitmap.getWidth() != outW
                || uprightBitmap.getHeight() != outH;
        if (bitmapMismatch) {
            if (uprightBitmap != null && !uprightBitmap.isRecycled()) {
                uprightBitmap.recycle();
            }
            uprightBitmap = Bitmap.createBitmap(outW, outH, Bitmap.Config.ARGB_8888);
        }
    }

    private ProcessedFrame finalizeFrameLocked(int outW, int outH, int rot) {
        if (uprightBitmap != null && !uprightBitmap.isRecycled()) {
            uprightBitmap.setPixels(argbBuffer, 0, outW, 0, 0, outW, outH);
        }
        computeLumaThumbInPlaceLocked(argbBuffer, outW, outH, lumaThumbBuffer);
        latestWidth = outW;
        latestHeight = outH;
        latestRotationDegrees = rot;
        return new ProcessedFrame(outW, outH, rot, argbBuffer, lumaThumbBuffer, uprightBitmap);
    }

    private static void computeLumaThumbInPlaceLocked(int[] argbPixels, int width, int height, byte[] dstThumb) {
        if (argbPixels == null || width <= 0 || height <= 0 || argbPixels.length < width * height) {
            Arrays.fill(dstThumb, (byte) 0);
            return;
        }
        int dim = LiveVisionStreamEngine.THUMB_DIM;
        for (int gy = 0; gy < dim; gy++) {
            int y0 = (gy * height) / dim;
            int y1 = Math.max(y0 + 1, ((gy + 1) * height) / dim);
            for (int gx = 0; gx < dim; gx++) {
                int x0 = (gx * width) / dim;
                int x1 = Math.max(x0 + 1, ((gx + 1) * width) / dim);
                long sum = 0L;
                int count = 0;
                int stepY = Math.max(1, (y1 - y0) / 4);
                int stepX = Math.max(1, (x1 - x0) / 4);
                for (int y = y0; y < y1; y += stepY) {
                    int rowOff = y * width;
                    for (int x = x0; x < x1; x += stepX) {
                        int px = argbPixels[rowOff + x];
                        int r = (px >> 16) & 0xFF;
                        int g = (px >> 8) & 0xFF;
                        int b = px & 0xFF;
                        int luma = (77 * r + 150 * g + 29 * b) >> 8;
                        sum += luma;
                        count++;
                    }
                }
                int avg = count > 0 ? (int) (sum / count) : 0;
                dstThumb[gy * dim + gx] = (byte) Math.max(0, Math.min(255, avg));
            }
        }
    }

    private static int yuvToArgb(int yVal, int uVal, int vVal) {
        int r = yVal + ((359 * vVal) >> 8);
        int g = yVal - ((88 * uVal + 183 * vVal) >> 8);
        int b = yVal + ((454 * uVal) >> 8);
        if (r < 0) r = 0;
        else if (r > 255) r = 255;
        if (g < 0) g = 0;
        else if (g > 255) g = 255;
        if (b < 0) b = 0;
        else if (b > 255) b = 255;
        return 0xFF000000 | (r << 16) | (g << 8) | b;
    }

    static int normalizeRotation(int rotationDegrees) {
        int mod = ((rotationDegrees % 360) + 360) % 360;
        if (mod >= 45 && mod < 135) {
            return 90;
        }
        if (mod >= 135 && mod < 225) {
            return 180;
        }
        if (mod >= 225 && mod < 315) {
            return 270;
        }
        return 0;
    }
}
