/*
 * Clean-room C99 GSX-80/86 Core Arithmetic, Clipping, GKS Automaton, and
 * Tektronix 4014 10-bit Coordinate Codec.
 *
 * Strictly zero proprietary Digital Research / GSS code.
 * Build: gcc -std=c99 -Wall -Wextra -Werror -O2 -shared -fPIC -o libzoe_gsx_core.so gsx_core.c
 */

#include <stdint.h>

#define GSX_NDC_MIN 0
#define GSX_NDC_MAX 32767

#define CLIP_INSIDE 0
#define CLIP_TOP    1
#define CLIP_BOTTOM 2
#define CLIP_RIGHT  4
#define CLIP_LEFT   8

/* GKS Level 0a operating states */
#define GKS_GKCL 0
#define GKS_GKOP 1
#define GKS_WSOP 2
#define GKS_WSAC 3
#define GKS_SGOP 4

/*
 * Exact 16-bit unsigned MulDiv: floor((a * b) / d) with 32-bit intermediate.
 * Returns 0 on success and stores quotient in *out_q.
 * Returns -1 on division by zero, -2 on 16-bit quotient overflow.
 */
int gsx_muldiv_u16(uint16_t a, uint16_t b, uint16_t d, uint16_t *out_q) {
    if (d == 0 || out_q == 0) {
        return -1;
    }
    uint32_t prod = (uint32_t)a * (uint32_t)b;
    if ((prod >> 16) >= (uint32_t)d) {
        return -2;
    }
    *out_q = (uint16_t)(prod / (uint32_t)d);
    return 0;
}

int gsx_clip_outcode(int32_t x, int32_t y, int32_t xmin, int32_t ymin, int32_t xmax, int32_t ymax) {
    int code = CLIP_INSIDE;
    if (x < xmin) {
        code |= CLIP_LEFT;
    } else if (x > xmax) {
        code |= CLIP_RIGHT;
    }
    if (y < ymin) {
        code |= CLIP_BOTTOM;
    } else if (y > ymax) {
        code |= CLIP_TOP;
    }
    return code;
}

/*
 * Exact integer Cohen-Sutherland 2D line segment clipper.
 * Returns 1 if visible (writing clipped endpoints to out[0..3]), 0 if rejected, -1 on bad rect.
 */
int gsx_cohen_sutherland_clip(
    int32_t x0, int32_t y0, int32_t x1, int32_t y1,
    int32_t xmin, int32_t ymin, int32_t xmax, int32_t ymax,
    int32_t out_xy[4]
) {
    if (xmin > xmax || ymin > ymax || out_xy == 0) {
        return -1;
    }
    int c0 = gsx_clip_outcode(x0, y0, xmin, ymin, xmax, ymax);
    int c1 = gsx_clip_outcode(x1, y1, xmin, ymin, xmax, ymax);

    for (int iter = 0; iter < 16; ++iter) {
        if ((c0 | c1) == 0) {
            out_xy[0] = x0;
            out_xy[1] = y0;
            out_xy[2] = x1;
            out_xy[3] = y1;
            return 1;
        }
        if ((c0 & c1) != 0) {
            return 0;
        }
        int cout = c0 ? c0 : c1;
        int64_t dx = (int64_t)x1 - (int64_t)x0;
        int64_t dy = (int64_t)y1 - (int64_t)y0;
        int32_t nx = 0;
        int32_t ny = 0;

        if (cout & CLIP_TOP) {
            if (dy == 0) return 0;
            nx = (int32_t)((int64_t)x0 + (dx * ((int64_t)ymax - (int64_t)y0)) / dy);
            ny = ymax;
        } else if (cout & CLIP_BOTTOM) {
            if (dy == 0) return 0;
            nx = (int32_t)((int64_t)x0 + (dx * ((int64_t)ymin - (int64_t)y0)) / dy);
            ny = ymin;
        } else if (cout & CLIP_RIGHT) {
            if (dx == 0) return 0;
            ny = (int32_t)((int64_t)y0 + (dy * ((int64_t)xmax - (int64_t)x0)) / dx);
            nx = xmax;
        } else {
            if (dx == 0) return 0;
            ny = (int32_t)((int64_t)y0 + (dy * ((int64_t)xmin - (int64_t)x0)) / dx);
            nx = xmin;
        }

        if (cout == c0) {
            x0 = nx;
            y0 = ny;
            c0 = gsx_clip_outcode(x0, y0, xmin, ymin, xmax, ymax);
        } else {
            x1 = nx;
            y1 = ny;
            c1 = gsx_clip_outcode(x1, y1, xmin, ymin, xmax, ymax);
        }
    }
    return 0;
}

/*
 * Verify whether a GKS Level 0a drawing opcode (6..11) is legal in state gksopr.
 * Returns 1 iff gksopr is WSAC or SGOP; 0 otherwise.
 */
int gsx_gks_draw_allowed(int gksopr, int opcode) {
    if (opcode >= 6 && opcode <= 11) {
        return (gksopr == GKS_WSAC || gksopr == GKS_SGOP) ? 1 : 0;
    }
    if (opcode == 1) {
        return (gksopr >= GKS_GKOP) ? 1 : 0;
    }
    if (opcode == 2) {
        return (gksopr == GKS_WSOP || gksopr == GKS_WSAC) ? 1 : 0;
    }
    return (gksopr >= GKS_WSOP && opcode >= 1 && opcode <= 33) ? 1 : 0;
}

/*
 * Encode a 10-bit Tektronix 4010/4014 coordinate pair (x, y) in [0, 1023]^2
 * into 4 canonical 7-bit ASCII wire bytes: HiY, LoY, HiX, LoX.
 */
int gsx_tek4014_encode_xy(uint16_t x, uint16_t y, uint8_t out4[4]) {
    if (x > 1023 || y > 1023 || out4 == 0) {
        return -1;
    }
    out4[0] = (uint8_t)(0x20 | ((y >> 5) & 0x1F));
    out4[1] = (uint8_t)(0x60 | (y & 0x1F));
    out4[2] = (uint8_t)(0x20 | ((x >> 5) & 0x1F));
    out4[3] = (uint8_t)(0x40 | (x & 0x1F));
    return 0;
}

/*
 * Decode 4 canonical Tektronix 4010/4014 coordinate bytes into (x, y) in [0, 1023]^2.
 */
int gsx_tek4014_decode_xy(const uint8_t in4[4], uint16_t *out_x, uint16_t *out_y) {
    if (in4 == 0 || out_x == 0 || out_y == 0) {
        return -1;
    }
    if ((in4[0] & 0xE0) != 0x20 || (in4[1] & 0xE0) != 0x60 ||
        (in4[2] & 0xE0) != 0x20 || (in4[3] & 0xE0) != 0x40) {
        return -2;
    }
    *out_y = (uint16_t)(((uint16_t)(in4[0] & 0x1F) << 5) | (uint16_t)(in4[1] & 0x1F));
    *out_x = (uint16_t)(((uint16_t)(in4[2] & 0x1F) << 5) | (uint16_t)(in4[3] & 0x1F));
    return 0;
}
