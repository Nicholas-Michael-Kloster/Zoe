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
    private final Object jpegLock = new Object();
    private final int maxLongEdge;
    private final byte[] lumaThumbBuffer = new byte[LUMA_THUMB_BYTES];
    private final ReusableByteArrayOutputStream jpegStream = new ReusableByteArrayOutputStream(65_536);

    private int[] argbBuffer;
    private Bitmap uprightBitmap;
    private int[] jpegArgbSnapshot;
    private Bitmap jpegBitmapSnapshot;
    private byte[] yScratch;
    private byte[] uScratch;
    private byte[] vScratch;
    private byte[] rgbaScratch;
    private int[] scaleX0;
    private int[] scaleX1;
    private int[] scaleWx;
    private int[] scaleY0;
    private int[] scaleY1;
    private int[] scaleWy;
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
        int longSide = Math.max(srcWidth, srcHeight);
        boolean needsScale = longSide > maxLongEdge;
        int outW;
        int outH;
        if (needsScale) {
            if (srcWidth >= srcHeight) {
                outW = maxLongEdge;
                outH = Math.max(1, (int) Math.round(srcHeight * (double) maxLongEdge / srcWidth));
            } else {
                outH = maxLongEdge;
                outW = Math.max(1, (int) Math.round(srcWidth * (double) maxLongEdge / srcHeight));
            }
        } else {
            outW = srcWidth;
            outH = srcHeight;
        }
        int effectiveRowStride = Math.max(rowStride, srcWidth * pixelStride);
        int limit = rgbaBuf.limit();

        synchronized (poolLock) {
            ensureBuffersLocked(outW, outH);
            byte[] rgbaBytes;
            if (rgbaBuf.hasArray() && rgbaBuf.arrayOffset() == 0) {
                rgbaBytes = rgbaBuf.array();
            } else {
                rgbaScratch = copyDirectBufferLocked(rgbaBuf, rgbaScratch, limit);
                rgbaBytes = rgbaScratch;
            }
            int dst = 0;
            if (!needsScale) {
                for (int dstY = 0; dstY < outH; dstY++) {
                    int rowOff = dstY * effectiveRowStride;
                    for (int dstX = 0; dstX < outW; dstX++) {
                        int off = rowOff + dstX * pixelStride;
                        if (off >= 0 && off + 3 < limit) {
                            int r = rgbaBytes[off] & 0xFF;
                            int g = rgbaBytes[off + 1] & 0xFF;
                            int b = rgbaBytes[off + 2] & 0xFF;
                            int a = rgbaBytes[off + 3] & 0xFF;
                            argbBuffer[dst++] = (a << 24) | (r << 16) | (g << 8) | b;
                        } else {
                            argbBuffer[dst++] = 0xFF000000;
                        }
                    }
                }
            } else {
                prepareScaleTablesLocked(srcWidth, srcHeight, outW, outH);
                for (int dstY = 0; dstY < outH; dstY++) {
                    int row0 = scaleY0[dstY] * effectiveRowStride;
                    int row1 = scaleY1[dstY] * effectiveRowStride;
                    int wy = scaleWy[dstY];
                    for (int dstX = 0; dstX < outW; dstX++) {
                        int x0Off = scaleX0[dstX] * pixelStride;
                        int x1Off = scaleX1[dstX] * pixelStride;
                        int wx = scaleWx[dstX];
                        int o00 = row0 + x0Off;
                        int o10 = row0 + x1Off;
                        int o01 = row1 + x0Off;
                        int o11 = row1 + x1Off;
                        if (o00 < 0 || o00 + 3 >= limit) {
                            argbBuffer[dst++] = 0xFF000000;
                            continue;
                        }
                        if (o10 < 0 || o10 + 3 >= limit) o10 = o00;
                        if (o01 < 0 || o01 + 3 >= limit) o01 = o00;
                        if (o11 < 0 || o11 + 3 >= limit) o11 = o10;

                        int r = bilerpChannel(rgbaBytes[o00] & 0xFF, rgbaBytes[o10] & 0xFF,
                                rgbaBytes[o01] & 0xFF, rgbaBytes[o11] & 0xFF, wx, wy);
                        int g = bilerpChannel(rgbaBytes[o00 + 1] & 0xFF, rgbaBytes[o10 + 1] & 0xFF,
                                rgbaBytes[o01 + 1] & 0xFF, rgbaBytes[o11 + 1] & 0xFF, wx, wy);
                        int b = bilerpChannel(rgbaBytes[o00 + 2] & 0xFF, rgbaBytes[o10 + 2] & 0xFF,
                                rgbaBytes[o01 + 2] & 0xFF, rgbaBytes[o11 + 2] & 0xFF, wx, wy);
                        int a = bilerpChannel(rgbaBytes[o00 + 3] & 0xFF, rgbaBytes[o10 + 3] & 0xFF,
                                rgbaBytes[o01 + 3] & 0xFF, rgbaBytes[o11 + 3] & 0xFF, wx, wy);
                        argbBuffer[dst++] = (a << 24) | (r << 16) | (g << 8) | b;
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
        synchronized (poolLock) {
            return convertYuvArraysLocked(
                    yPlane, yPlane.length, yRowStride, yPixelStride,
                    uPlane, uPlane.length, uRowStride, uPixelStride,
                    vPlane, vPlane.length, vRowStride, vPixelStride,
                    srcWidth, srcHeight, rot, false);
        }
    }

    /**
     * Bulk-buffered {@link ByteBuffer} YUV_420_888 conversion used by CameraX {@link ImageProxy}.
     * Copies direct plane buffers via reusable scratch byte arrays to eliminate per-pixel JNI overhead.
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
        int yLim = yBuf.limit();
        int uLim = uBuf.limit();
        int vLim = vBuf.limit();

        synchronized (poolLock) {
            byte[] yPlane;
            if (yBuf.hasArray() && yBuf.arrayOffset() == 0) {
                yPlane = yBuf.array();
            } else {
                yScratch = copyDirectBufferLocked(yBuf, yScratch, yLim);
                yPlane = yScratch;
            }
            byte[] uPlane;
            if (uBuf.hasArray() && uBuf.arrayOffset() == 0) {
                uPlane = uBuf.array();
            } else {
                uScratch = copyDirectBufferLocked(uBuf, uScratch, uLim);
                uPlane = uScratch;
            }
            byte[] vPlane;
            if (vBuf.hasArray() && vBuf.arrayOffset() == 0) {
                vPlane = vBuf.array();
            } else {
                vScratch = copyDirectBufferLocked(vBuf, vScratch, vLim);
                vPlane = vScratch;
            }
            return convertYuvArraysLocked(
                    yPlane, yLim, yRowStride, yPixelStride,
                    uPlane, uLim, uRowStride, uPixelStride,
                    vPlane, vLim, vRowStride, vPixelStride,
                    srcWidth, srcHeight, rot, mirrorHorizontal);
        }
    }

    private ProcessedFrame convertYuvArraysLocked(
            byte[] yPlane, int yLim, int yRowStride, int yPixelStride,
            byte[] uPlane, int uLim, int uRowStride, int uPixelStride,
            byte[] vPlane, int vLim, int vRowStride, int vPixelStride,
            int srcWidth, int srcHeight, int rot, boolean mirrorHorizontal) {
        int longSide = Math.max(srcWidth, srcHeight);
        boolean needsScale = longSide > maxLongEdge;
        int sampleW;
        int sampleH;
        if (needsScale) {
            if (srcWidth >= srcHeight) {
                sampleW = maxLongEdge;
                sampleH = Math.max(1, (int) Math.round(srcHeight * (double) maxLongEdge / srcWidth));
            } else {
                sampleH = maxLongEdge;
                sampleW = Math.max(1, (int) Math.round(srcWidth * (double) maxLongEdge / srcHeight));
            }
        } else {
            sampleW = srcWidth;
            sampleH = srcHeight;
        }
        boolean swapAxes = (rot == 90 || rot == 270);
        int outW = swapAxes ? sampleH : sampleW;
        int outH = swapAxes ? sampleW : sampleH;

        ensureBuffersLocked(outW, outH);
        if (needsScale) {
            prepareScaleTablesLocked(srcWidth, srcHeight, sampleW, sampleH);
        }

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

                int yVal;
                int uVal;
                int vVal;
                if (!needsScale) {
                    int srcX = sxIdx;
                    int srcY = syIdx;
                    int yo = srcY * yRowStride + srcX * yPixelStride;
                    int uvX = srcX >> 1;
                    int uvY = srcY >> 1;
                    int uo = uvY * uRowStride + uvX * uPixelStride;
                    int vo = uvY * vRowStride + uvX * vPixelStride;

                    yVal = (yo >= 0 && yo < yLim) ? (yPlane[yo] & 0xFF) : 0;
                    uVal = (uo >= 0 && uo < uLim) ? ((uPlane[uo] & 0xFF) - 128) : 0;
                    vVal = (vo >= 0 && vo < vLim) ? ((vPlane[vo] & 0xFF) - 128) : 0;
                } else {
                    int x0 = scaleX0[sxIdx];
                    int x1 = scaleX1[sxIdx];
                    int wx = scaleWx[sxIdx];
                    int y0 = scaleY0[syIdx];
                    int y1 = scaleY1[syIdx];
                    int wy = scaleWy[syIdx];

                    int rowY0 = y0 * yRowStride;
                    int rowY1 = y1 * yRowStride;
                    int o00 = rowY0 + x0 * yPixelStride;
                    int o10 = rowY0 + x1 * yPixelStride;
                    int o01 = rowY1 + x0 * yPixelStride;
                    int o11 = rowY1 + x1 * yPixelStride;

                    int y00 = (o00 >= 0 && o00 < yLim) ? (yPlane[o00] & 0xFF) : 0;
                    int y10 = (o10 >= 0 && o10 < yLim) ? (yPlane[o10] & 0xFF) : y00;
                    int y01 = (o01 >= 0 && o01 < yLim) ? (yPlane[o01] & 0xFF) : y00;
                    int y11 = (o11 >= 0 && o11 < yLim) ? (yPlane[o11] & 0xFF) : y10;
                    yVal = bilerpChannel(y00, y10, y01, y11, wx, wy);

                    int uvX = (wx >= 128 ? x1 : x0) >> 1;
                    int uvY = (wy >= 128 ? y1 : y0) >> 1;
                    int uo = uvY * uRowStride + uvX * uPixelStride;
                    int vo = uvY * vRowStride + uvX * vPixelStride;
                    uVal = (uo >= 0 && uo < uLim) ? ((uPlane[uo] & 0xFF) - 128) : 0;
                    vVal = (vo >= 0 && vo < vLim) ? ((vPlane[vo] & 0xFF) - 128) : 0;
                }

                argbBuffer[dst++] = yuvToArgb(yVal, uVal, vVal);
            }
        }
        return finalizeFrameLocked(outW, outH, rot);
    }

    /**
     * Compresses the latest pooled upright frame into JPEG on a dedicated {@code jpegLock} using
     * a reusable snapshot buffer/Bitmap so {@code ImageAnalysis} never stalls behind compression.
     */
    public byte[] encodeLatestJpeg() {
        return encodeLatestJpeg(DEFAULT_JPEG_QUALITY);
    }

    public byte[] encodeLatestJpeg(int quality) {
        int clampedQuality = Math.max(30, Math.min(100, quality));
        synchronized (jpegLock) {
            int w;
            int h;
            synchronized (poolLock) {
                if (latestWidth <= 0 || latestHeight <= 0 || argbBuffer == null) {
                    return null;
                }
                int needed = latestWidth * latestHeight;
                if (argbBuffer.length < needed) {
                    return null;
                }
                w = latestWidth;
                h = latestHeight;
                if (jpegArgbSnapshot == null || jpegArgbSnapshot.length != needed) {
                    jpegArgbSnapshot = new int[needed];
                }
                System.arraycopy(argbBuffer, 0, jpegArgbSnapshot, 0, needed);
            }
            ensureJpegBitmapLocked(w, h);
            if (jpegBitmapSnapshot == null || jpegBitmapSnapshot.isRecycled()) {
                return null;
            }
            jpegBitmapSnapshot.setPixels(jpegArgbSnapshot, 0, w, 0, 0, w, h);
            jpegStream.reset();
            boolean ok = jpegBitmapSnapshot.compress(Bitmap.CompressFormat.JPEG, clampedQuality, jpegStream);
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
        synchronized (jpegLock) {
            if (jpegBitmapSnapshot != null && !jpegBitmapSnapshot.isRecycled()) {
                jpegBitmapSnapshot.recycle();
            }
            jpegBitmapSnapshot = null;
            jpegArgbSnapshot = null;
            jpegStream.reset();
            synchronized (poolLock) {
                if (uprightBitmap != null && !uprightBitmap.isRecycled()) {
                    uprightBitmap.recycle();
                }
                uprightBitmap = null;
                argbBuffer = null;
                yScratch = null;
                uScratch = null;
                vScratch = null;
                rgbaScratch = null;
                scaleX0 = null;
                scaleX1 = null;
                scaleWx = null;
                scaleY0 = null;
                scaleY1 = null;
                scaleWy = null;
                Arrays.fill(lumaThumbBuffer, (byte) 0);
                latestWidth = 0;
                latestHeight = 0;
                latestRotationDegrees = 0;
            }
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
        synchronized (jpegLock) {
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

    private void ensureJpegBitmapLocked(int outW, int outH) {
        boolean bitmapMismatch = jpegBitmapSnapshot == null
                || jpegBitmapSnapshot.isRecycled()
                || jpegBitmapSnapshot.getWidth() != outW
                || jpegBitmapSnapshot.getHeight() != outH;
        if (bitmapMismatch) {
            if (jpegBitmapSnapshot != null && !jpegBitmapSnapshot.isRecycled()) {
                jpegBitmapSnapshot.recycle();
            }
            jpegBitmapSnapshot = Bitmap.createBitmap(outW, outH, Bitmap.Config.ARGB_8888);
        }
    }

    private void prepareScaleTablesLocked(int srcW, int srcH, int dstW, int dstH) {
        if (scaleX0 == null || scaleX0.length < dstW) {
            scaleX0 = new int[dstW];
            scaleX1 = new int[dstW];
            scaleWx = new int[dstW];
        }
        if (scaleY0 == null || scaleY0.length < dstH) {
            scaleY0 = new int[dstH];
            scaleY1 = new int[dstH];
            scaleWy = new int[dstH];
        }
        for (int x = 0; x < dstW; x++) {
            float fx = ((x + 0.5f) * srcW) / (float) dstW - 0.5f;
            if (fx < 0f) fx = 0f;
            else if (fx > srcW - 1f) fx = srcW - 1f;
            int x0 = (int) fx;
            scaleX0[x] = x0;
            scaleX1[x] = Math.min(srcW - 1, x0 + 1);
            scaleWx[x] = Math.round((fx - x0) * 256f);
        }
        for (int y = 0; y < dstH; y++) {
            float fy = ((y + 0.5f) * srcH) / (float) dstH - 0.5f;
            if (fy < 0f) fy = 0f;
            else if (fy > srcH - 1f) fy = srcH - 1f;
            int y0 = (int) fy;
            scaleY0[y] = y0;
            scaleY1[y] = Math.min(srcH - 1, y0 + 1);
            scaleWy[y] = Math.round((fy - y0) * 256f);
        }
    }

    private static byte[] copyDirectBufferLocked(ByteBuffer buf, byte[] scratch, int limit) {
        if (scratch == null || scratch.length < limit) {
            scratch = new byte[limit];
        }
        if (limit > 0) {
            ByteBuffer dup = buf.duplicate();
            dup.clear();
            dup.limit(limit);
            dup.get(scratch, 0, limit);
        }
        return scratch;
    }

    private static int bilerpChannel(int c00, int c10, int c01, int c11, int wx, int wy) {
        int top = c00 + (((c10 - c00) * wx) >> 8);
        int bot = c01 + (((c11 - c01) * wx) >> 8);
        int val = top + (((bot - top) * wy) >> 8);
        if (val < 0) return 0;
        if (val > 255) return 255;
        return val;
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
