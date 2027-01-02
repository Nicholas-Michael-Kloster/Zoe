/*
 * Nuclide Research ||| - Cycle 29: Deep Multi-Layer Waddington Bio-Helix C99 AVX-512 Engine
 *
 * Implements freestanding ISO C99 + AVX-512F/FMA/SSE4.2 + pthread persistent-pool
 * batched execution of compiled PyTorch Multi-Layer Cayley-Orthogonal Waddington
 * Bio-Helix stacks (.zbh29 binary pack ABI).
 */
#define _POSIX_C_SOURCE 200809L

#include "zoe_bio_helix_deep.h"

#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(__AVX512F__) || defined(__AVX2__) || defined(__SSE4_2__)
#include <immintrin.h>
#endif

static double now_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void *alloc_aligned64(size_t bytes) {
    void *ptr = NULL;
    size_t padded = (bytes + 63u) & ~(size_t)63u;
    if (padded == 0u) padded = 64u;
    if (posix_memalign(&ptr, 64u, padded) != 0) return NULL;
    memset(ptr, 0, padded);
    return ptr;
}

/* --------------------------------------------------------------------------
 * Castagnoli CRC-32C (SSE4.2 hw crc32q + bit-exact ISO C99 LUT)
 * -------------------------------------------------------------------------- */
static uint32_t g_bhd_crc_lut[256];
static int g_bhd_crc_ready = 0;

static void init_bhd_crc_lut(void) {
    if (g_bhd_crc_ready) return;
    for (uint32_t i = 0; i < 256u; ++i) {
        uint32_t c = i;
        for (int b = 0; b < 8; ++b) {
            c = (c & 1u) ? (0x82F63B78u ^ (c >> 1)) : (c >> 1);
        }
        g_bhd_crc_lut[i] = c;
    }
    g_bhd_crc_ready = 1;
}

uint32_t zoe_bhd_crc32c(uint32_t init, const void *data, size_t len) {
    const uint8_t *p = (const uint8_t *)data;
    uint32_t crc = ~init;
#if defined(__SSE4_2__) && (defined(__x86_64__) || defined(_M_X64))
    uint64_t crc64 = (uint64_t)crc;
    while (len >= 8u) {
        uint64_t v;
        memcpy(&v, p, 8u);
        crc64 = _mm_crc32_u64(crc64, v);
        p += 8u;
        len -= 8u;
    }
    crc = (uint32_t)crc64;
    while (len > 0u) {
        crc = _mm_crc32_u8(crc, *p++);
        --len;
    }
#else
    init_bhd_crc_lut();
    for (size_t i = 0; i < len; ++i) {
        crc = g_bhd_crc_lut[(crc ^ p[i]) & 0xFFu] ^ (crc >> 8);
    }
#endif
    return ~crc;
}

const char *zoe_bhd_isa_backend_name(void) {
#if defined(__AVX512F__)
    return "avx512f_deep_cayley_bio_helix";
#elif defined(__AVX2__)
    return "avx2_deep_cayley_bio_helix";
#else
    return "iso_c99_scalar";
#endif
}

const char *zoe_bhd_crc_backend_name(void) {
#if defined(__SSE4_2__) && (defined(__x86_64__) || defined(_M_X64))
    return "sse42_hw_crc32q";
#else
    return "c99_lut256";
#endif
}

/* --------------------------------------------------------------------------
 * Per-Thread 64B-Aligned Scratch Lifecycle
 * -------------------------------------------------------------------------- */
int zoe_bhd_scratch_alloc(zoe_bhd_scratch_t *s, uint32_t d_model, uint32_t num_helpers) {
    if (!s || d_model == 0u || num_helpers == 0u) return -1;
    memset(s, 0, sizeof(*s));
    const size_t tile_vec = (size_t)d_model * ZOE_BHD_BTILE;
    const size_t helper_tile = (size_t)num_helpers * tile_vec;
    s->h       = (float *)alloc_aligned64(tile_vec * sizeof(float));
    s->a       = (float *)alloc_aligned64(tile_vec * sizeof(float));
    s->b       = (float *)alloc_aligned64(tile_vec * sizeof(float));
    s->deltas  = (float *)alloc_aligned64(helper_tile * sizeof(float));
    s->normed  = (float *)alloc_aligned64(helper_tile * sizeof(float));
    s->tap_buf = (float *)alloc_aligned64(tile_vec * sizeof(float));
    if (!s->h || !s->a || !s->b || !s->deltas || !s->normed || !s->tap_buf) {
        zoe_bhd_scratch_free(s);
        return -8;
    }
    s->d_model = d_model;
    s->num_helpers = num_helpers;
    s->tile_cap = ZOE_BHD_BTILE;
    return 0;
}

void zoe_bhd_scratch_free(zoe_bhd_scratch_t *s) {
    if (!s) return;
    free(s->h);
    free(s->a);
    free(s->b);
    free(s->deltas);
    free(s->normed);
    free(s->tap_buf);
    memset(s, 0, sizeof(*s));
}

/* --------------------------------------------------------------------------
 * Single-Token SIMD Primitives (Used for batch_size == 1 fast path)
 * -------------------------------------------------------------------------- */
static inline float dot8_f32(const float *a, const float *b) {
#if defined(__AVX2__) || defined(__AVX512F__)
    __m256 prod = _mm256_mul_ps(_mm256_loadu_ps(a), _mm256_loadu_ps(b));
    __m128 lo = _mm256_castps256_ps128(prod);
    __m128 hi = _mm256_extractf128_ps(prod, 1);
    __m128 s4 = _mm_add_ps(lo, hi);
    __m128 shuf = _mm_movehdup_ps(s4);
    __m128 s2 = _mm_add_ps(s4, shuf);
    __m128 shuf2 = _mm_movehl_ps(shuf, s2);
    return _mm_cvtss_f32(_mm_add_ss(s2, shuf2));
#else
    return ((a[0] * b[0] + a[1] * b[1]) + (a[2] * b[2] + a[3] * b[3]))
         + ((a[4] * b[4] + a[5] * b[5]) + (a[6] * b[6] + a[7] * b[7]));
#endif
}

static inline float dot_n_f32(const float *a, const float *b, uint32_t n) {
    uint32_t i = 0u;
    float sum = 0.0f;
#if defined(__AVX512F__)
    __m512 acc0 = _mm512_setzero_ps();
    __m512 acc1 = _mm512_setzero_ps();
    for (; i + 32u <= n; i += 32u) {
        acc0 = _mm512_fmadd_ps(_mm512_loadu_ps(a + i), _mm512_loadu_ps(b + i), acc0);
        acc1 = _mm512_fmadd_ps(_mm512_loadu_ps(a + i + 16u), _mm512_loadu_ps(b + i + 16u), acc1);
    }
    for (; i + 16u <= n; i += 16u) {
        acc0 = _mm512_fmadd_ps(_mm512_loadu_ps(a + i), _mm512_loadu_ps(b + i), acc0);
    }
    sum = _mm512_reduce_add_ps(_mm512_add_ps(acc0, acc1));
#endif
    for (; i < n; ++i) sum += a[i] * b[i];
    return sum;
}

static inline void axpy_n_f32(float *y, float alpha, const float *x, uint32_t n) {
    uint32_t i = 0u;
#if defined(__AVX512F__)
    __m512 va = _mm512_set1_ps(alpha);
    for (; i + 32u <= n; i += 32u) {
        _mm512_storeu_ps(y + i, _mm512_fmadd_ps(va, _mm512_loadu_ps(x + i), _mm512_loadu_ps(y + i)));
        _mm512_storeu_ps(y + i + 16u, _mm512_fmadd_ps(va, _mm512_loadu_ps(x + i + 16u), _mm512_loadu_ps(y + i + 16u)));
    }
    for (; i + 16u <= n; i += 16u) {
        _mm512_storeu_ps(y + i, _mm512_fmadd_ps(va, _mm512_loadu_ps(x + i), _mm512_loadu_ps(y + i)));
    }
#endif
    for (; i < n; ++i) y[i] += alpha * x[i];
}

static inline void tap_blend_f32(float *h, const float *tap, float alpha, uint32_t n) {
    uint32_t i = 0u;
#if defined(__AVX512F__)
    __m512 va = _mm512_set1_ps(alpha);
    for (; i + 16u <= n; i += 16u) {
        __m512 vh = _mm512_loadu_ps(h + i);
        __m512 vt = _mm512_loadu_ps(tap + i);
        _mm512_storeu_ps(h + i, _mm512_fmadd_ps(va, _mm512_sub_ps(vt, vh), vh));
    }
#endif
    for (; i < n; ++i) h[i] += alpha * (tap[i] - h[i]);
}

static inline void sub_and_norm_f32(const float *src, const float *h, float *da, float *na, uint32_t n) {
    uint32_t i = 0u;
    float sum2 = 0.0f;
#if defined(__AVX512F__)
    __m512 acc0 = _mm512_setzero_ps();
    __m512 acc1 = _mm512_setzero_ps();
    for (; i + 32u <= n; i += 32u) {
        __m512 d0 = _mm512_sub_ps(_mm512_loadu_ps(src + i), _mm512_loadu_ps(h + i));
        __m512 d1 = _mm512_sub_ps(_mm512_loadu_ps(src + i + 16u), _mm512_loadu_ps(h + i + 16u));
        _mm512_storeu_ps(da + i, d0);
        _mm512_storeu_ps(da + i + 16u, d1);
        acc0 = _mm512_fmadd_ps(d0, d0, acc0);
        acc1 = _mm512_fmadd_ps(d1, d1, acc1);
    }
    for (; i + 16u <= n; i += 16u) {
        __m512 d0 = _mm512_sub_ps(_mm512_loadu_ps(src + i), _mm512_loadu_ps(h + i));
        _mm512_storeu_ps(da + i, d0);
        acc0 = _mm512_fmadd_ps(d0, d0, acc0);
    }
    sum2 = _mm512_reduce_add_ps(_mm512_add_ps(acc0, acc1));
#endif
    for (; i < n; ++i) {
        float d = src[i] - h[i];
        da[i] = d;
        sum2 += d * d;
    }
    float dnorm = sqrtf(sum2);
    float inv = 1.0f / (dnorm > 1e-8f ? dnorm : 1e-8f);
    i = 0u;
#if defined(__AVX512F__)
    __m512 vinv = _mm512_set1_ps(inv);
    for (; i + 32u <= n; i += 32u) {
        _mm512_storeu_ps(na + i, _mm512_mul_ps(_mm512_loadu_ps(da + i), vinv));
        _mm512_storeu_ps(na + i + 16u, _mm512_mul_ps(_mm512_loadu_ps(da + i + 16u), vinv));
    }
    for (; i + 16u <= n; i += 16u) {
        _mm512_storeu_ps(na + i, _mm512_mul_ps(_mm512_loadu_ps(da + i), vinv));
    }
#endif
    for (; i < n; ++i) na[i] = da[i] * inv;
}

static void apply_butterfly_stage(
    const float *G,
    const float *in_vec,
    float *out_vec,
    uint32_t d_model,
    uint32_t r
) {
    const uint32_t n_blocks = d_model / r;
    const size_t blk_stride = (size_t)r * (size_t)r;
    if (r == 8u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 64u;
            const float *xb = in_vec + (size_t)blk * 8u;
            out_vec[(size_t)0u * n_blocks + blk] = dot8_f32(M + 0u,  xb);
            out_vec[(size_t)1u * n_blocks + blk] = dot8_f32(M + 8u,  xb);
            out_vec[(size_t)2u * n_blocks + blk] = dot8_f32(M + 16u, xb);
            out_vec[(size_t)3u * n_blocks + blk] = dot8_f32(M + 24u, xb);
            out_vec[(size_t)4u * n_blocks + blk] = dot8_f32(M + 32u, xb);
            out_vec[(size_t)5u * n_blocks + blk] = dot8_f32(M + 40u, xb);
            out_vec[(size_t)6u * n_blocks + blk] = dot8_f32(M + 48u, xb);
            out_vec[(size_t)7u * n_blocks + blk] = dot8_f32(M + 56u, xb);
        }
        return;
    }
    if (r == 14u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 196u;
            const float *xb = in_vec + (size_t)blk * 14u;
            for (uint32_t row = 0; row < 14u; ++row) {
                const float *mr = M + (size_t)row * 14u;
                float acc = dot8_f32(mr, xb)
                          + ((mr[8] * xb[8] + mr[9] * xb[9]) + (mr[10] * xb[10] + mr[11] * xb[11]))
                          + (mr[12] * xb[12] + mr[13] * xb[13]);
                out_vec[(size_t)row * n_blocks + blk] = acc;
            }
        }
        return;
    }
    if (r == 3u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 9u;
            const float *xb = in_vec + (size_t)blk * 3u;
            out_vec[(size_t)0u * n_blocks + blk] = M[0] * xb[0] + M[1] * xb[1] + M[2] * xb[2];
            out_vec[(size_t)1u * n_blocks + blk] = M[3] * xb[0] + M[4] * xb[1] + M[5] * xb[2];
            out_vec[(size_t)2u * n_blocks + blk] = M[6] * xb[0] + M[7] * xb[1] + M[8] * xb[2];
        }
        return;
    }
    for (uint32_t blk = 0; blk < n_blocks; ++blk) {
        const float *M = G + (size_t)blk * blk_stride;
        const float *xb = in_vec + (size_t)blk * r;
        for (uint32_t row = 0; row < r; ++row) {
            const float *mr = M + (size_t)row * r;
            float acc = 0.0f;
            for (uint32_t c = 0; c < r; ++c) acc += mr[c] * xb[c];
            out_vec[(size_t)row * n_blocks + blk] = acc;
        }
    }
}

/* --------------------------------------------------------------------------
 * B_TILE = 16 ([d_model][16] SOA Layout) AVX-512F + FMA Microkernels
 * Amortizes weight matrix loads across 16 simultaneous tokens in ZMM registers
 * with zero horizontal reductions.
 * -------------------------------------------------------------------------- */
#if defined(__AVX512F__)
static inline __m512 fast_expf_avx512(__m512 x) {
    const __m512 lo = _mm512_set1_ps(-87.3365f);
    const __m512 hi = _mm512_set1_ps(88.3762f);
    x = _mm512_min_ps(_mm512_max_ps(x, lo), hi);

    const __m512 log2e  = _mm512_set1_ps(1.4426950408889634f);
    const __m512 ln2_hi = _mm512_set1_ps(0.693145751953125f);
    const __m512 ln2_lo = _mm512_set1_ps(1.4286068203094172e-6f);

    __m512 kf = _mm512_roundscale_ps(_mm512_mul_ps(x, log2e), _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC);
    __m512 r  = _mm512_fnmadd_ps(kf, ln2_hi, x);
    r = _mm512_fnmadd_ps(kf, ln2_lo, r);

    /* Degree-6 Taylor polynomial on |r| <= ln(2)/2 (max rel error < 1.2e-7) */
    __m512 p = _mm512_set1_ps(1.0f / 720.0f);
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(1.0f / 120.0f));
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(1.0f / 24.0f));
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(1.0f / 6.0f));
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(0.5f));
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(1.0f));
    p = _mm512_fmadd_ps(p, r, _mm512_set1_ps(1.0f));

    __m512i ki = _mm512_cvtps_epi32(kf);
    __m512i pow2i = _mm512_slli_epi32(_mm512_add_epi32(ki, _mm512_set1_epi32(127)), 23);
    return _mm512_mul_ps(p, _mm512_castsi512_ps(pow2i));
}
#endif

static void apply_butterfly_stage_tile16(
    const float *G,
    const float *in_tile,
    float *out_tile,
    uint32_t d_model,
    uint32_t r
) {
    const uint32_t n_blocks = d_model / r;
    const size_t blk_stride = (size_t)r * (size_t)r;

#if defined(__AVX512F__)
    if (r == 8u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 64u;
            const float *xb = in_tile + (size_t)blk * (8u * ZOE_BHD_BTILE);
            __m512 x0 = _mm512_load_ps(xb + 0u * 16u);
            __m512 x1 = _mm512_load_ps(xb + 1u * 16u);
            __m512 x2 = _mm512_load_ps(xb + 2u * 16u);
            __m512 x3 = _mm512_load_ps(xb + 3u * 16u);
            __m512 x4 = _mm512_load_ps(xb + 4u * 16u);
            __m512 x5 = _mm512_load_ps(xb + 5u * 16u);
            __m512 x6 = _mm512_load_ps(xb + 6u * 16u);
            __m512 x7 = _mm512_load_ps(xb + 7u * 16u);
            for (uint32_t row = 0; row < 8u; ++row) {
                const float *mr = M + (size_t)row * 8u;
                __m512 acc = _mm512_mul_ps(_mm512_set1_ps(mr[0]), x0);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[1]), x1, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[2]), x2, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[3]), x3, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[4]), x4, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[5]), x5, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[6]), x6, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[7]), x7, acc);
                _mm512_store_ps(out_tile + ((size_t)row * n_blocks + blk) * 16u, acc);
            }
        }
        return;
    }
    if (r == 14u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 196u;
            const float *xb = in_tile + (size_t)blk * (14u * ZOE_BHD_BTILE);
            __m512 x0  = _mm512_load_ps(xb +  0u * 16u);
            __m512 x1  = _mm512_load_ps(xb +  1u * 16u);
            __m512 x2  = _mm512_load_ps(xb +  2u * 16u);
            __m512 x3  = _mm512_load_ps(xb +  3u * 16u);
            __m512 x4  = _mm512_load_ps(xb +  4u * 16u);
            __m512 x5  = _mm512_load_ps(xb +  5u * 16u);
            __m512 x6  = _mm512_load_ps(xb +  6u * 16u);
            __m512 x7  = _mm512_load_ps(xb +  7u * 16u);
            __m512 x8  = _mm512_load_ps(xb +  8u * 16u);
            __m512 x9  = _mm512_load_ps(xb +  9u * 16u);
            __m512 x10 = _mm512_load_ps(xb + 10u * 16u);
            __m512 x11 = _mm512_load_ps(xb + 11u * 16u);
            __m512 x12 = _mm512_load_ps(xb + 12u * 16u);
            __m512 x13 = _mm512_load_ps(xb + 13u * 16u);
            for (uint32_t row = 0; row < 14u; ++row) {
                const float *mr = M + (size_t)row * 14u;
                __m512 acc = _mm512_mul_ps(_mm512_set1_ps(mr[0]), x0);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[1]),  x1,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[2]),  x2,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[3]),  x3,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[4]),  x4,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[5]),  x5,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[6]),  x6,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[7]),  x7,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[8]),  x8,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[9]),  x9,  acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[10]), x10, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[11]), x11, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[12]), x12, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[13]), x13, acc);
                _mm512_store_ps(out_tile + ((size_t)row * n_blocks + blk) * 16u, acc);
            }
        }
        return;
    }
    if (r == 3u) {
        for (uint32_t blk = 0; blk < n_blocks; ++blk) {
            const float *M = G + (size_t)blk * 9u;
            const float *xb = in_tile + (size_t)blk * (3u * ZOE_BHD_BTILE);
            __m512 x0 = _mm512_load_ps(xb + 0u * 16u);
            __m512 x1 = _mm512_load_ps(xb + 1u * 16u);
            __m512 x2 = _mm512_load_ps(xb + 2u * 16u);
            for (uint32_t row = 0; row < 3u; ++row) {
                const float *mr = M + (size_t)row * 3u;
                __m512 acc = _mm512_mul_ps(_mm512_set1_ps(mr[0]), x0);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[1]), x1, acc);
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[2]), x2, acc);
                _mm512_store_ps(out_tile + ((size_t)row * n_blocks + blk) * 16u, acc);
            }
        }
        return;
    }
    for (uint32_t blk = 0; blk < n_blocks; ++blk) {
        const float *M = G + (size_t)blk * blk_stride;
        const float *xb = in_tile + (size_t)blk * (r * ZOE_BHD_BTILE);
        for (uint32_t row = 0; row < r; ++row) {
            const float *mr = M + (size_t)row * r;
            __m512 acc = _mm512_setzero_ps();
            for (uint32_t c = 0; c < r; ++c) {
                acc = _mm512_fmadd_ps(_mm512_set1_ps(mr[c]), _mm512_load_ps(xb + (size_t)c * 16u), acc);
            }
            _mm512_store_ps(out_tile + ((size_t)row * n_blocks + blk) * 16u, acc);
        }
    }
#else
    for (uint32_t blk = 0; blk < n_blocks; ++blk) {
        const float *M = G + (size_t)blk * blk_stride;
        const float *xb = in_tile + (size_t)blk * (r * ZOE_BHD_BTILE);
        for (uint32_t row = 0; row < r; ++row) {
            const float *mr = M + (size_t)row * r;
            float *dst = out_tile + ((size_t)row * n_blocks + blk) * 16u;
            for (uint32_t t = 0; t < ZOE_BHD_BTILE; ++t) {
                float acc = 0.0f;
                for (uint32_t c = 0; c < r; ++c) {
                    acc += mr[c] * xb[(size_t)c * 16u + t];
                }
                dst[t] = acc;
            }
        }
    }
#endif
}

/* --------------------------------------------------------------------------
 * Binary .zbh29 Pack Loader with Strict Castagnoli CRC-32C Verification
 * -------------------------------------------------------------------------- */
static uint32_t rd_u32_le(const uint8_t *p) {
    return (uint32_t)p[0]
         | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16)
         | ((uint32_t)p[3] << 24);
}

static float rd_f32_le(const uint8_t *p) {
    uint32_t u = rd_u32_le(p);
    float f = 0.0f;
    memcpy(&f, &u, sizeof(f));
    return f;
}

static int read_f32_slice(const uint8_t *buf, size_t len, size_t *off, float *dst, size_t count) {
    size_t nbytes = count * sizeof(float);
    if (*off + nbytes > len) return -1;
    memcpy(dst, buf + *off, nbytes);
    *off += nbytes;
    return 0;
}

void zoe_bhd_free(zoe_bhd_model_t *m) {
    if (!m) return;
    if (m->layers) {
        for (uint32_t l = 0; l < m->num_layers; ++l) {
            free(m->layers[l].gate_weight);
            free(m->layers[l].gate_bias);
            if (m->layers[l].helper_stages) {
                uint32_t ns = m->num_helpers * m->num_stages;
                for (uint32_t k = 0; k < ns; ++k) free(m->layers[l].helper_stages[k]);
                free(m->layers[l].helper_stages);
            }
        }
        free(m->layers);
    }
    if (m->sample_taps && m->num_layers > 1u) {
        for (uint32_t t = 0; t < m->num_layers - 1u; ++t) free(m->sample_taps[t]);
        free(m->sample_taps);
    }
    free(m->tap_alpha);
    free(m->sample_inputs);
    free(m->sample_outputs);
    free(m->sample_ko0_outputs);
    free(m->scratch_h);
    free(m->scratch_a);
    free(m->scratch_b);
    free(m->scratch_deltas);
    free(m->scratch_normed);
    memset(m, 0, sizeof(*m));
}

int zoe_bhd_load_pack_bytes(zoe_bhd_model_t *m, const uint8_t *buf, size_t len) {
    if (!m || !buf || len < 88u) return -1;
    memset(m, 0, sizeof(*m));
    init_bhd_crc_lut();

    if (memcmp(buf, ZOE_BHD_MAGIC, 8u) != 0) return -2;
    uint32_t version = rd_u32_le(buf + 8u);
    if (version != ZOE_BHD_VERSION) return -3;

    m->d_model        = rd_u32_le(buf + 12u);
    m->num_layers     = rd_u32_le(buf + 16u);
    m->num_helpers    = rd_u32_le(buf + 20u);
    m->num_stages     = rd_u32_le(buf + 24u);
    m->n_samples      = rd_u32_le(buf + 28u);
    m->has_taps       = rd_u32_le(buf + 32u);
    m->payload_crc32c = rd_u32_le(buf + 36u);

    if (m->d_model == 0u || m->d_model > 16384u) return -4;
    if (m->num_layers == 0u || m->num_layers > ZOE_BHD_MAX_LAYERS) return -4;
    if (m->num_helpers == 0u || m->num_helpers > ZOE_BHD_MAX_HELPERS) return -4;
    if (m->num_stages == 0u || m->num_stages > ZOE_BHD_MAX_STAGES) return -4;

    uint64_t rad_prod = 1ULL;
    for (uint32_t s = 0; s < ZOE_BHD_MAX_STAGES; ++s) {
        m->radices[s] = rd_u32_le(buf + 40u + (size_t)s * 4u);
        if (s < m->num_stages) {
            if (m->radices[s] < 2u) return -5;
            rad_prod *= (uint64_t)m->radices[s];
        }
    }
    if (rad_prod != (uint64_t)m->d_model) return -5;

    m->alpha_inh = rd_f32_le(buf + 72u);
    m->hill_k    = rd_f32_le(buf + 76u);
    m->gamma_max = rd_f32_le(buf + 80u);
    m->tap_scale = rd_f32_le(buf + 84u);

    uint32_t actual_crc = zoe_bhd_crc32c(0u, buf + 88u, len - 88u);
    if (actual_crc != m->payload_crc32c) {
        memset(m, 0, sizeof(*m));
        return -6;
    }

    size_t off = 88u;
    if (m->num_layers > 1u) {
        m->tap_alpha = (float *)alloc_aligned64((size_t)(m->num_layers - 1u) * sizeof(float));
        if (!m->tap_alpha || read_f32_slice(buf, len, &off, m->tap_alpha, m->num_layers - 1u) != 0) {
            zoe_bhd_free(m);
            return -7;
        }
    }

    m->layers = (zoe_bhd_layer_t *)calloc(m->num_layers, sizeof(zoe_bhd_layer_t));
    if (!m->layers) { zoe_bhd_free(m); return -8; }

    for (uint32_t l = 0; l < m->num_layers; ++l) {
        zoe_bhd_layer_t *L = &m->layers[l];
        if (read_f32_slice(buf, len, &off, L->gamma_eff, m->num_helpers) != 0) {
            zoe_bhd_free(m); return -7;
        }
        L->gate_weight = (float *)alloc_aligned64((size_t)m->num_helpers * m->d_model * sizeof(float));
        L->gate_bias   = (float *)alloc_aligned64((size_t)m->num_helpers * sizeof(float));
        L->helper_stages = (float **)calloc((size_t)m->num_helpers * m->num_stages, sizeof(float *));
        if (!L->gate_weight || !L->gate_bias || !L->helper_stages) { zoe_bhd_free(m); return -8; }
        if (read_f32_slice(buf, len, &off, L->gate_weight, (size_t)m->num_helpers * m->d_model) != 0
            || read_f32_slice(buf, len, &off, L->gate_bias, m->num_helpers) != 0) {
            zoe_bhd_free(m); return -7;
        }
        for (uint32_t a = 0; a < m->num_helpers; ++a) {
            for (uint32_t s = 0; s < m->num_stages; ++s) {
                uint32_t r = m->radices[s];
                size_t cnt = (size_t)(m->d_model / r) * (size_t)r * (size_t)r;
                float *mat = (float *)alloc_aligned64(cnt * sizeof(float));
                if (!mat || read_f32_slice(buf, len, &off, mat, cnt) != 0) {
                    free(mat);
                    zoe_bhd_free(m);
                    return -7;
                }
                L->helper_stages[(size_t)a * m->num_stages + s] = mat;
            }
        }
    }

    if (m->n_samples > 0u) {
        size_t scnt = (size_t)m->n_samples * m->d_model;
        m->sample_inputs = (float *)alloc_aligned64(scnt * sizeof(float));
        m->sample_outputs = (float *)alloc_aligned64(scnt * sizeof(float));
        m->sample_ko0_outputs = (float *)alloc_aligned64(scnt * sizeof(float));
        if (!m->sample_inputs || !m->sample_outputs || !m->sample_ko0_outputs) {
            zoe_bhd_free(m); return -8;
        }
        if (read_f32_slice(buf, len, &off, m->sample_inputs, scnt) != 0) { zoe_bhd_free(m); return -7; }
        if (m->has_taps && m->num_layers > 1u) {
            m->sample_taps = (float **)calloc(m->num_layers - 1u, sizeof(float *));
            if (!m->sample_taps) { zoe_bhd_free(m); return -8; }
            for (uint32_t t = 0; t < m->num_layers - 1u; ++t) {
                m->sample_taps[t] = (float *)alloc_aligned64(scnt * sizeof(float));
                if (!m->sample_taps[t] || read_f32_slice(buf, len, &off, m->sample_taps[t], scnt) != 0) {
                    zoe_bhd_free(m); return -7;
                }
            }
        }
        if (read_f32_slice(buf, len, &off, m->sample_outputs, scnt) != 0
            || read_f32_slice(buf, len, &off, m->sample_ko0_outputs, scnt) != 0) {
            zoe_bhd_free(m); return -7;
        }
    }

    if (off != len) { zoe_bhd_free(m); return -9; }

    m->scratch_h      = (float *)alloc_aligned64((size_t)m->d_model * sizeof(float));
    m->scratch_a      = (float *)alloc_aligned64((size_t)m->d_model * sizeof(float));
    m->scratch_b      = (float *)alloc_aligned64((size_t)m->d_model * sizeof(float));
    m->scratch_deltas = (float *)alloc_aligned64((size_t)m->num_helpers * m->d_model * sizeof(float));
    m->scratch_normed = (float *)alloc_aligned64((size_t)m->num_helpers * m->d_model * sizeof(float));
    if (!m->scratch_h || !m->scratch_a || !m->scratch_b || !m->scratch_deltas || !m->scratch_normed) {
        zoe_bhd_free(m);
        return -8;
    }
    return 0;
}

int zoe_bhd_load_pack_file(zoe_bhd_model_t *m, const char *path) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return -10;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return -10; }
    long sz = ftell(fp);
    if (sz < 88L || sz > 256L * 1024L * 1024L) { fclose(fp); return -10; }
    if (fseek(fp, 0, SEEK_SET) != 0) { fclose(fp); return -10; }
    uint8_t *buf = (uint8_t *)malloc((size_t)sz);
    if (!buf) { fclose(fp); return -8; }
    size_t got = fread(buf, 1u, (size_t)sz, fp);
    fclose(fp);
    if (got != (size_t)sz) { free(buf); return -10; }
    int rc = zoe_bhd_load_pack_bytes(m, buf, (size_t)sz);
    free(buf);
    return rc;
}

/* --------------------------------------------------------------------------
 * Single-Token Thread-Safe & Legacy Forward Pass
 * -------------------------------------------------------------------------- */
static int forward_one_buffers(
    const zoe_bhd_model_t *m,
    const float *x,
    const float *const *taps,
    int knockout_idx,
    float *out,
    double *out_max_layer_norm_ratio,
    float *h,
    float *scratch_a,
    float *scratch_b,
    float *scratch_deltas,
    float *scratch_normed
) {
    const uint32_t d = m->d_model;
    const uint32_t nh = m->num_helpers;
    const uint32_t ns = m->num_stages;
    const float k3 = m->hill_k * m->hill_k * m->hill_k;

    memcpy(h, x, (size_t)d * sizeof(float));
    double max_ratio = 0.0;

    for (uint32_t l = 0; l < m->num_layers; ++l) {
        const zoe_bhd_layer_t *L = &m->layers[l];
        if (taps != NULL && l + 1u < m->num_layers && taps[l] != NULL) {
            tap_blend_f32(h, taps[l], m->tap_alpha[l], d);
        }

        float in_norm = sqrtf(dot_n_f32(h, h, d));
        float hill_w[ZOE_BHD_MAX_HELPERS];
        float w_eff[ZOE_BHD_MAX_HELPERS];

        for (uint32_t a = 0; a < nh; ++a) {
            const float *src = h;
            float *dst = scratch_a;
            float *alt = scratch_b;
            for (uint32_t s = 0; s < ns; ++s) {
                const float *G = L->helper_stages[(size_t)a * ns + s];
                apply_butterfly_stage(G, src, dst, d, m->radices[s]);
                src = dst;
                dst = (dst == scratch_a) ? alt : scratch_a;
            }
            float *da = scratch_deltas + (size_t)a * d;
            float *na = scratch_normed + (size_t)a * d;
            sub_and_norm_f32(src, h, da, na, d);

            float g_lin = dot_n_f32(L->gate_weight + (size_t)a * d, h, d) + L->gate_bias[a];
            float s_raw = 1.0f / (1.0f + expf(-g_lin));
            float s3 = s_raw * s_raw * s_raw;
            hill_w[a] = s3 / (k3 + s3 + 1e-8f);
        }

        float w_sum = 0.0f;
        for (uint32_t a = 0; a < nh; ++a) {
            const float *na = scratch_normed + (size_t)a * d;
            float inhib = 0.0f;
            for (uint32_t b = 0; b < nh; ++b) {
                if (b == a) continue;
                float cos_ab = dot_n_f32(na, scratch_normed + (size_t)b * d, d);
                if (cos_ab > 0.0f) inhib += cos_ab * hill_w[b];
            }
            float we = hill_w[a] / (1.0f + m->alpha_inh * inhib);
            if (knockout_idx >= 0 && (uint32_t)knockout_idx == a) we = 0.0f;
            w_eff[a] = we;
            w_sum += we;
        }
        if (w_sum < 1e-6f) w_sum = 1e-6f;

        for (uint32_t a = 0; a < nh; ++a) {
            float scale = (w_eff[a] / w_sum) * L->gamma_eff[a];
            if (scale != 0.0f) {
                axpy_n_f32(h, scale, scratch_deltas + (size_t)a * d, d);
            }
        }

        float out_norm = sqrtf(dot_n_f32(h, h, d));
        double ratio = (in_norm > 1e-8f) ? ((double)out_norm / (double)in_norm) : 1.0;
        if (ratio > max_ratio) max_ratio = ratio;
    }

    memcpy(out, h, (size_t)d * sizeof(float));
    if (out_max_layer_norm_ratio) *out_max_layer_norm_ratio = max_ratio;
    return 0;
}

int zoe_bhd_forward_one(
    zoe_bhd_model_t *m,
    const float *x,
    const float *const *taps,
    int knockout_idx,
    float *out,
    double *out_max_layer_norm_ratio
) {
    if (!m || !x || !out) return -1;
    return forward_one_buffers(
        m, x, taps, knockout_idx, out, out_max_layer_norm_ratio,
        m->scratch_h, m->scratch_a, m->scratch_b, m->scratch_deltas, m->scratch_normed
    );
}

/* --------------------------------------------------------------------------
 * Tiled 16-Token Forward Pass Using Per-Thread 64B-Aligned zoe_bhd_scratch_t
 * -------------------------------------------------------------------------- */
static void forward_tile16(
    const zoe_bhd_model_t *m,
    zoe_bhd_scratch_t *sc,
    const float *x_batch_base,
    const float *const *taps_batch,
    uint32_t b0,
    uint32_t cnt,
    int knockout_idx,
    float *out_tile_AoS,
    double *out_max_layer_norm_ratio
) {
    const uint32_t d = m->d_model;
    const uint32_t nh = m->num_helpers;
    const uint32_t ns = m->num_stages;
    const float k3 = m->hill_k * m->hill_k * m->hill_k;
    const size_t tile_vec = (size_t)d * ZOE_BHD_BTILE;
    float *h_tile = sc->h;

    /* Transpose AoS [cnt][d] -> SoA [d][16], zero-padding unused tail lanes [cnt..15] */
    for (uint32_t j = 0; j < d; ++j) {
        float *dst = h_tile + (size_t)j * ZOE_BHD_BTILE;
        uint32_t t = 0u;
        for (; t < cnt; ++t) {
            dst[t] = x_batch_base[(size_t)(b0 + t) * d + j];
        }
        for (; t < ZOE_BHD_BTILE; ++t) {
            dst[t] = 0.0f;
        }
    }

    double max_ratio = 0.0;
    float hill_w[ZOE_BHD_MAX_HELPERS][ZOE_BHD_BTILE];
    float w_eff[ZOE_BHD_MAX_HELPERS][ZOE_BHD_BTILE];
    float in_norm[ZOE_BHD_BTILE];

    for (uint32_t l = 0; l < m->num_layers; ++l) {
        const zoe_bhd_layer_t *L = &m->layers[l];
        if (taps_batch != NULL && l + 1u < m->num_layers && taps_batch[l] != NULL) {
            const float *tap_l = taps_batch[l];
            const float alpha = m->tap_alpha[l];
#if defined(__AVX512F__)
            const __m512 va = _mm512_set1_ps(alpha);
            if (cnt == ZOE_BHD_BTILE) {
                for (uint32_t j = 0; j < d; ++j) {
                    __m512 vt = _mm512_set_ps(
                        tap_l[(size_t)(b0 + 15u) * d + j], tap_l[(size_t)(b0 + 14u) * d + j],
                        tap_l[(size_t)(b0 + 13u) * d + j], tap_l[(size_t)(b0 + 12u) * d + j],
                        tap_l[(size_t)(b0 + 11u) * d + j], tap_l[(size_t)(b0 + 10u) * d + j],
                        tap_l[(size_t)(b0 +  9u) * d + j], tap_l[(size_t)(b0 +  8u) * d + j],
                        tap_l[(size_t)(b0 +  7u) * d + j], tap_l[(size_t)(b0 +  6u) * d + j],
                        tap_l[(size_t)(b0 +  5u) * d + j], tap_l[(size_t)(b0 +  4u) * d + j],
                        tap_l[(size_t)(b0 +  3u) * d + j], tap_l[(size_t)(b0 +  2u) * d + j],
                        tap_l[(size_t)(b0 +  1u) * d + j], tap_l[(size_t)(b0 +  0u) * d + j]
                    );
                    __m512 vh = _mm512_load_ps(h_tile + (size_t)j * 16u);
                    _mm512_store_ps(h_tile + (size_t)j * 16u, _mm512_fmadd_ps(va, _mm512_sub_ps(vt, vh), vh));
                }
            } else {
                for (uint32_t j = 0; j < d; ++j) {
                    float *hj = h_tile + (size_t)j * ZOE_BHD_BTILE;
                    for (uint32_t t = 0; t < cnt; ++t) {
                        hj[t] += alpha * (tap_l[(size_t)(b0 + t) * d + j] - hj[t]);
                    }
                }
            }
#else
            for (uint32_t j = 0; j < d; ++j) {
                float *hj = h_tile + (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) {
                    hj[t] += alpha * (tap_l[(size_t)(b0 + t) * d + j] - hj[t]);
                }
            }
#endif
        }

        if (out_max_layer_norm_ratio != NULL) {
#if defined(__AVX512F__)
            __m512 n2 = _mm512_setzero_ps();
            for (uint32_t j = 0; j < d; ++j) {
                __m512 hv = _mm512_load_ps(h_tile + (size_t)j * 16u);
                n2 = _mm512_fmadd_ps(hv, hv, n2);
            }
            _mm512_storeu_ps(in_norm, _mm512_sqrt_ps(n2));
#else
            for (uint32_t t = 0; t < cnt; ++t) in_norm[t] = 0.0f;
            for (uint32_t j = 0; j < d; ++j) {
                const float *hj = h_tile + (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) in_norm[t] += hj[t] * hj[t];
            }
            for (uint32_t t = 0; t < cnt; ++t) in_norm[t] = sqrtf(in_norm[t]);
#endif
        }

        /* Compute all helpers' gate logits in 1 pass over h_tile when nh == 4 (fast path) */
#if defined(__AVX512F__)
        __m512 gate_v[ZOE_BHD_MAX_HELPERS];
        for (uint32_t a = 0; a < nh; ++a) gate_v[a] = _mm512_set1_ps(L->gate_bias[a]);
        if (nh == 4u) {
            const float *gw0 = L->gate_weight + (size_t)0u * d;
            const float *gw1 = L->gate_weight + (size_t)1u * d;
            const float *gw2 = L->gate_weight + (size_t)2u * d;
            const float *gw3 = L->gate_weight + (size_t)3u * d;
            __m512 g0 = gate_v[0], g1 = gate_v[1], g2 = gate_v[2], g3 = gate_v[3];
            for (uint32_t j = 0; j < d; ++j) {
                __m512 hv = _mm512_load_ps(h_tile + (size_t)j * 16u);
                g0 = _mm512_fmadd_ps(_mm512_set1_ps(gw0[j]), hv, g0);
                g1 = _mm512_fmadd_ps(_mm512_set1_ps(gw1[j]), hv, g1);
                g2 = _mm512_fmadd_ps(_mm512_set1_ps(gw2[j]), hv, g2);
                g3 = _mm512_fmadd_ps(_mm512_set1_ps(gw3[j]), hv, g3);
            }
            gate_v[0] = g0; gate_v[1] = g1; gate_v[2] = g2; gate_v[3] = g3;
        } else {
            for (uint32_t a = 0; a < nh; ++a) {
                const float *gw = L->gate_weight + (size_t)a * d;
                __m512 ga = gate_v[a];
                for (uint32_t j = 0; j < d; ++j) {
                    ga = _mm512_fmadd_ps(_mm512_set1_ps(gw[j]), _mm512_load_ps(h_tile + (size_t)j * 16u), ga);
                }
                gate_v[a] = ga;
            }
        }
        const __m512 v_one = _mm512_set1_ps(1.0f);
        const __m512 v_k3_eps = _mm512_set1_ps(k3 + 1e-8f);
        for (uint32_t a = 0; a < nh; ++a) {
            __m512 neg_g = _mm512_sub_ps(_mm512_setzero_ps(), gate_v[a]);
            __m512 ex = fast_expf_avx512(neg_g);
            __m512 s_raw = _mm512_div_ps(v_one, _mm512_add_ps(v_one, ex));
            __m512 s3 = _mm512_mul_ps(_mm512_mul_ps(s_raw, s_raw), s_raw);
            __m512 hw = _mm512_div_ps(s3, _mm512_add_ps(v_k3_eps, s3));
            _mm512_storeu_ps(hill_w[a], hw);
        }
#else
        for (uint32_t a = 0; a < nh; ++a) {
            const float *gw = L->gate_weight + (size_t)a * d;
            float g_lin[ZOE_BHD_BTILE];
            for (uint32_t t = 0; t < cnt; ++t) g_lin[t] = L->gate_bias[a];
            for (uint32_t j = 0; j < d; ++j) {
                const float w = gw[j];
                const float *hj = h_tile + (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) g_lin[t] += w * hj[t];
            }
            for (uint32_t t = 0; t < cnt; ++t) {
                float s_raw = 1.0f / (1.0f + expf(-g_lin[t]));
                float s3 = s_raw * s_raw * s_raw;
                hill_w[a][t] = s3 / (k3 + s3 + 1e-8f);
            }
            for (uint32_t t = cnt; t < ZOE_BHD_BTILE; ++t) hill_w[a][t] = 0.0f;
        }
#endif

        /* Mixed-radix cyclic butterfly stages + delta normalization per helper */
        for (uint32_t a = 0; a < nh; ++a) {
            const float *src = h_tile;
            float *dst = sc->a;
            float *alt = sc->b;
            for (uint32_t s = 0; s < ns; ++s) {
                const float *G = L->helper_stages[(size_t)a * ns + s];
                apply_butterfly_stage_tile16(G, src, dst, d, m->radices[s]);
                src = dst;
                dst = (dst == sc->a) ? alt : sc->a;
            }

            float *da = sc->deltas + (size_t)a * tile_vec;
            float *na = sc->normed + (size_t)a * tile_vec;
#if defined(__AVX512F__)
            __m512 sum2 = _mm512_setzero_ps();
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * 16u;
                __m512 diff = _mm512_sub_ps(_mm512_load_ps(src + off), _mm512_load_ps(h_tile + off));
                _mm512_store_ps(da + off, diff);
                sum2 = _mm512_fmadd_ps(diff, diff, sum2);
            }
            __m512 dnorm = _mm512_sqrt_ps(sum2);
            __m512 inv = _mm512_div_ps(_mm512_set1_ps(1.0f), _mm512_max_ps(dnorm, _mm512_set1_ps(1e-8f)));
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * 16u;
                _mm512_store_ps(na + off, _mm512_mul_ps(_mm512_load_ps(da + off), inv));
            }
#else
            float sum2[ZOE_BHD_BTILE];
            for (uint32_t t = 0; t < ZOE_BHD_BTILE; ++t) sum2[t] = 0.0f;
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) {
                    float diff = src[off + t] - h_tile[off + t];
                    da[off + t] = diff;
                    sum2[t] += diff * diff;
                }
                for (uint32_t t = cnt; t < ZOE_BHD_BTILE; ++t) da[off + t] = 0.0f;
            }
            for (uint32_t t = 0; t < cnt; ++t) {
                float dn = sqrtf(sum2[t]);
                sum2[t] = 1.0f / (dn > 1e-8f ? dn : 1e-8f);
            }
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) na[off + t] = da[off + t] * sum2[t];
                for (uint32_t t = cnt; t < ZOE_BHD_BTILE; ++t) na[off + t] = 0.0f;
            }
#endif
        }

        /* Divisive Lateral Inhibition (Theorem B50): exploit symmetry cos(a,b)==cos(b,a) */
        float inhib_mat[ZOE_BHD_MAX_HELPERS][ZOE_BHD_BTILE];
        memset(inhib_mat, 0, (size_t)nh * ZOE_BHD_BTILE * sizeof(float));

        for (uint32_t a = 0; a < nh; ++a) {
            const float *na = sc->normed + (size_t)a * tile_vec;
            for (uint32_t b = a + 1u; b < nh; ++b) {
                const float *nb = sc->normed + (size_t)b * tile_vec;
#if defined(__AVX512F__)
                __m512 c0 = _mm512_setzero_ps();
                for (uint32_t j = 0; j < d; ++j) {
                    size_t off = (size_t)j * 16u;
                    c0 = _mm512_fmadd_ps(_mm512_load_ps(na + off), _mm512_load_ps(nb + off), c0);
                }
                __m512 pos = _mm512_max_ps(c0, _mm512_setzero_ps());
                __m512 hwa = _mm512_loadu_ps(hill_w[a]);
                __m512 hwb = _mm512_loadu_ps(hill_w[b]);
                __m512 ia = _mm512_loadu_ps(inhib_mat[a]);
                __m512 ib = _mm512_loadu_ps(inhib_mat[b]);
                _mm512_storeu_ps(inhib_mat[a], _mm512_fmadd_ps(pos, hwb, ia));
                _mm512_storeu_ps(inhib_mat[b], _mm512_fmadd_ps(pos, hwa, ib));
#else
                float c0[ZOE_BHD_BTILE];
                for (uint32_t t = 0; t < cnt; ++t) c0[t] = 0.0f;
                for (uint32_t j = 0; j < d; ++j) {
                    size_t off = (size_t)j * ZOE_BHD_BTILE;
                    for (uint32_t t = 0; t < cnt; ++t) c0[t] += na[off + t] * nb[off + t];
                }
                for (uint32_t t = 0; t < cnt; ++t) {
                    if (c0[t] > 0.0f) {
                        inhib_mat[a][t] += c0[t] * hill_w[b][t];
                        inhib_mat[b][t] += c0[t] * hill_w[a][t];
                    }
                }
#endif
            }
        }

        float w_sum[ZOE_BHD_BTILE];
        for (uint32_t t = 0; t < ZOE_BHD_BTILE; ++t) w_sum[t] = 0.0f;
        for (uint32_t a = 0; a < nh; ++a) {
            if (knockout_idx >= 0 && (uint32_t)knockout_idx == a) {
                for (uint32_t t = 0; t < ZOE_BHD_BTILE; ++t) w_eff[a][t] = 0.0f;
            } else {
                for (uint32_t t = 0; t < cnt; ++t) {
                    float we = hill_w[a][t] / (1.0f + m->alpha_inh * inhib_mat[a][t]);
                    w_eff[a][t] = we;
                    w_sum[t] += we;
                }
                for (uint32_t t = cnt; t < ZOE_BHD_BTILE; ++t) w_eff[a][t] = 0.0f;
            }
        }
        for (uint32_t t = 0; t < ZOE_BHD_BTILE; ++t) {
            if (w_sum[t] < 1e-6f) w_sum[t] = 1e-6f;
        }

        /* Residual convex-isometry update (Theorem B53) */
#if defined(__AVX512F__)
        __m512 scale_v[ZOE_BHD_MAX_HELPERS];
        __m512 v_wsum = _mm512_loadu_ps(w_sum);
        for (uint32_t a = 0; a < nh; ++a) {
            __m512 we = _mm512_loadu_ps(w_eff[a]);
            scale_v[a] = _mm512_mul_ps(_mm512_div_ps(we, v_wsum), _mm512_set1_ps(L->gamma_eff[a]));
        }
        __m512 out_n2 = _mm512_setzero_ps();
        if (nh == 4u) {
            const float *d0 = sc->deltas + (size_t)0u * tile_vec;
            const float *d1 = sc->deltas + (size_t)1u * tile_vec;
            const float *d2 = sc->deltas + (size_t)2u * tile_vec;
            const float *d3 = sc->deltas + (size_t)3u * tile_vec;
            __m512 s0 = scale_v[0], s1 = scale_v[1], s2 = scale_v[2], s3 = scale_v[3];
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * 16u;
                __m512 hv = _mm512_load_ps(h_tile + off);
                hv = _mm512_fmadd_ps(s0, _mm512_load_ps(d0 + off), hv);
                hv = _mm512_fmadd_ps(s1, _mm512_load_ps(d1 + off), hv);
                hv = _mm512_fmadd_ps(s2, _mm512_load_ps(d2 + off), hv);
                hv = _mm512_fmadd_ps(s3, _mm512_load_ps(d3 + off), hv);
                _mm512_store_ps(h_tile + off, hv);
                if (out_max_layer_norm_ratio != NULL) {
                    out_n2 = _mm512_fmadd_ps(hv, hv, out_n2);
                }
            }
        } else {
            for (uint32_t a = 0; a < nh; ++a) {
                const float *da = sc->deltas + (size_t)a * tile_vec;
                __m512 sa = scale_v[a];
                for (uint32_t j = 0; j < d; ++j) {
                    size_t off = (size_t)j * 16u;
                    __m512 hv = _mm512_load_ps(h_tile + off);
                    _mm512_store_ps(h_tile + off, _mm512_fmadd_ps(sa, _mm512_load_ps(da + off), hv));
                }
            }
            if (out_max_layer_norm_ratio != NULL) {
                for (uint32_t j = 0; j < d; ++j) {
                    __m512 hv = _mm512_load_ps(h_tile + (size_t)j * 16u);
                    out_n2 = _mm512_fmadd_ps(hv, hv, out_n2);
                }
            }
        }
        if (out_max_layer_norm_ratio != NULL) {
            float out_norm[ZOE_BHD_BTILE];
            _mm512_storeu_ps(out_norm, _mm512_sqrt_ps(out_n2));
            for (uint32_t t = 0; t < cnt; ++t) {
                double ratio = (in_norm[t] > 1e-8f) ? ((double)out_norm[t] / (double)in_norm[t]) : 1.0;
                if (ratio > max_ratio) max_ratio = ratio;
            }
        }
#else
        float scale[ZOE_BHD_MAX_HELPERS][ZOE_BHD_BTILE];
        for (uint32_t a = 0; a < nh; ++a) {
            for (uint32_t t = 0; t < cnt; ++t) {
                scale[a][t] = (w_eff[a][t] / w_sum[t]) * L->gamma_eff[a];
            }
        }
        for (uint32_t a = 0; a < nh; ++a) {
            const float *da = sc->deltas + (size_t)a * tile_vec;
            for (uint32_t j = 0; j < d; ++j) {
                size_t off = (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) {
                    h_tile[off + t] += scale[a][t] * da[off + t];
                }
            }
        }
        if (out_max_layer_norm_ratio != NULL) {
            float out_n2[ZOE_BHD_BTILE];
            for (uint32_t t = 0; t < cnt; ++t) out_n2[t] = 0.0f;
            for (uint32_t j = 0; j < d; ++j) {
                const float *hj = h_tile + (size_t)j * ZOE_BHD_BTILE;
                for (uint32_t t = 0; t < cnt; ++t) out_n2[t] += hj[t] * hj[t];
            }
            for (uint32_t t = 0; t < cnt; ++t) {
                float on = sqrtf(out_n2[t]);
                double ratio = (in_norm[t] > 1e-8f) ? ((double)on / (double)in_norm[t]) : 1.0;
                if (ratio > max_ratio) max_ratio = ratio;
            }
        }
#endif
    }

    /* Transpose SoA [d][16] -> AoS [cnt][d] */
    for (uint32_t j = 0; j < d; ++j) {
        const float *src = h_tile + (size_t)j * ZOE_BHD_BTILE;
        for (uint32_t t = 0; t < cnt; ++t) {
            out_tile_AoS[(size_t)t * d + j] = src[t];
        }
    }
    if (out_max_layer_norm_ratio) *out_max_layer_norm_ratio = max_ratio;
}

/* --------------------------------------------------------------------------
 * Thread-Safe Batched Forward API
 * -------------------------------------------------------------------------- */
typedef struct bhd_batch_worker_arg {
    const zoe_bhd_model_t *m;
    const float *x_batch;
    const float *const *taps_batch;
    uint32_t batch_size;
    int knockout_idx;
    float *out_batch;
    uint32_t tid;
    uint32_t n_threads;
    int track_ratio;
    double max_ratio;
    int rc;
} bhd_batch_worker_arg_t;

static void *bhd_batch_worker(void *raw) {
    bhd_batch_worker_arg_t *arg = (bhd_batch_worker_arg_t *)raw;
    zoe_bhd_scratch_t sc;
    if (zoe_bhd_scratch_alloc(&sc, arg->m->d_model, arg->m->num_helpers) != 0) {
        arg->rc = -8;
        return NULL;
    }
    const uint32_t n_tiles = (arg->batch_size + ZOE_BHD_BTILE - 1u) / ZOE_BHD_BTILE;
    double local_max = 0.0;
    for (uint32_t tile = arg->tid; tile < n_tiles; tile += arg->n_threads) {
        uint32_t b0 = tile * ZOE_BHD_BTILE;
        uint32_t cnt = (b0 + ZOE_BHD_BTILE <= arg->batch_size) ? ZOE_BHD_BTILE : (arg->batch_size - b0);
        double r = 0.0;
        forward_tile16(
            arg->m, &sc, arg->x_batch, arg->taps_batch, b0, cnt, arg->knockout_idx,
            arg->out_batch + (size_t)b0 * arg->m->d_model,
            arg->track_ratio ? &r : NULL
        );
        if (r > local_max) local_max = r;
    }
    zoe_bhd_scratch_free(&sc);
    arg->max_ratio = local_max;
    arg->rc = 0;
    return NULL;
}

int zoe_bhd_forward_batch(
    const zoe_bhd_model_t *m,
    const float *x_batch,
    const float *const *taps_batch,
    uint32_t batch_size,
    int knockout_idx,
    uint32_t num_threads,
    float *out_batch,
    double *out_max_layer_norm_ratio
) {
    if (!m || !x_batch || !out_batch) return -1;
    if (batch_size == 0u) {
        if (out_max_layer_norm_ratio) *out_max_layer_norm_ratio = 1.0;
        return 0;
    }

    if (batch_size == 1u) {
        /* Single-token decode fast path: zero tile transpose, per-call stack-allocated scratch pointers */
        zoe_bhd_scratch_t sc;
        int rc = zoe_bhd_scratch_alloc(&sc, m->d_model, m->num_helpers);
        if (rc != 0) return rc;
        rc = forward_one_buffers(
            m, x_batch, taps_batch, knockout_idx, out_batch, out_max_layer_norm_ratio,
            sc.h, sc.a, sc.b, sc.deltas, sc.normed
        );
        zoe_bhd_scratch_free(&sc);
        return rc;
    }

    uint32_t nt = num_threads;
    if (nt < 1u) nt = 1u;
    if (nt > ZOE_BHD_MAX_THREADS) nt = ZOE_BHD_MAX_THREADS;
    uint32_t n_tiles = (batch_size + ZOE_BHD_BTILE - 1u) / ZOE_BHD_BTILE;
    if (nt > n_tiles) nt = n_tiles;

    if (nt <= 1u) {
        bhd_batch_worker_arg_t arg = {
            m, x_batch, taps_batch, batch_size, knockout_idx, out_batch,
            0u, 1u, (out_max_layer_norm_ratio != NULL) ? 1 : 0, 0.0, 0
        };
        bhd_batch_worker(&arg);
        if (arg.rc != 0) return arg.rc;
        if (out_max_layer_norm_ratio) *out_max_layer_norm_ratio = arg.max_ratio;
        return 0;
    }

    pthread_t th[ZOE_BHD_MAX_THREADS];
    bhd_batch_worker_arg_t args[ZOE_BHD_MAX_THREADS];
    for (uint32_t t = 0; t < nt; ++t) {
        args[t].m = m;
        args[t].x_batch = x_batch;
        args[t].taps_batch = taps_batch;
        args[t].batch_size = batch_size;
        args[t].knockout_idx = knockout_idx;
        args[t].out_batch = out_batch;
        args[t].tid = t;
        args[t].n_threads = nt;
        args[t].track_ratio = (out_max_layer_norm_ratio != NULL) ? 1 : 0;
        args[t].max_ratio = 0.0;
        args[t].rc = 0;
    }
    for (uint32_t t = 1u; t < nt; ++t) {
        pthread_create(&th[t], NULL, bhd_batch_worker, &args[t]);
    }
    bhd_batch_worker(&args[0]);
    for (uint32_t t = 1u; t < nt; ++t) {
        pthread_join(th[t], NULL);
    }
    double max_r = 0.0;
    for (uint32_t t = 0; t < nt; ++t) {
        if (args[t].rc != 0) return args[t].rc;
        if (args[t].max_ratio > max_r) max_r = args[t].max_ratio;
    }
    if (out_max_layer_norm_ratio) *out_max_layer_norm_ratio = max_r;
    return 0;
}

/* --------------------------------------------------------------------------
 * Persistent pthread Pool Benchmark & Verification
 * -------------------------------------------------------------------------- */
typedef struct bhd_pool_bench_arg {
    const zoe_bhd_model_t *m;
    const float *const *sample_taps;
    zoe_bhd_scratch_t *sc;
    float *tile_out;
    uint32_t tid;
    uint32_t n_threads;
    uint32_t bench_iters;
    pthread_barrier_t *bar_start;
    pthread_barrier_t *bar_end;
    float sink;
} bhd_pool_bench_arg_t;

static void run_pool_bench_slice(bhd_pool_bench_arg_t *a) {
    const zoe_bhd_model_t *m = a->m;
    const uint32_t n = m->n_samples;
    const uint32_t tiles_per_iter = (n + ZOE_BHD_BTILE - 1u) / ZOE_BHD_BTILE;
    const uint64_t total_tiles = (uint64_t)a->bench_iters * (uint64_t)tiles_per_iter;
    for (uint64_t g = (uint64_t)a->tid; g < total_tiles; g += (uint64_t)a->n_threads) {
        uint32_t tile_idx = (uint32_t)(g % (uint64_t)tiles_per_iter);
        uint32_t b0 = tile_idx * ZOE_BHD_BTILE;
        uint32_t cnt = (b0 + ZOE_BHD_BTILE <= n) ? ZOE_BHD_BTILE : (n - b0);
        forward_tile16(m, a->sc, m->sample_inputs, a->sample_taps, b0, cnt, -1, a->tile_out, NULL);
    }
    a->sink = a->tile_out[0];
}

static void *bhd_pool_bench_worker(void *raw) {
    bhd_pool_bench_arg_t *a = (bhd_pool_bench_arg_t *)raw;
    const zoe_bhd_model_t *m = a->m;
    /* Warmup 1 pass before timed barrier */
    uint32_t cnt0 = (m->n_samples >= ZOE_BHD_BTILE) ? ZOE_BHD_BTILE : m->n_samples;
    if (cnt0 > 0u) {
        forward_tile16(m, a->sc, m->sample_inputs, a->sample_taps, 0u, cnt0, -1, a->tile_out, NULL);
    }
    pthread_barrier_wait(a->bar_start);
    run_pool_bench_slice(a);
    pthread_barrier_wait(a->bar_end);
    return NULL;
}

static uint32_t quantize_crc_vec(uint32_t crc, const float *v, uint32_t d) {
    float norm = sqrtf(dot_n_f32(v, v, d));
    float inv = 1.0f / (norm > 1e-6f ? norm : 1e-6f);
    uint32_t idxs[4] = { 0u, d / 3u, (2u * d) / 3u, d - 1u };
    int32_t q[5];
    q[0] = (int32_t)lrintf(norm * 10.0f);
    for (int k = 0; k < 4; ++k) {
        q[k + 1] = (int32_t)lrintf(v[idxs[k]] * inv * 64.0f);
    }
    return zoe_bhd_crc32c(crc, q, sizeof(q));
}

int zoe_bhd_verify_and_bench_pack_mt(
    const char *path,
    uint32_t bench_iters,
    uint32_t num_threads,
    zoe_bhd_model_t *out_meta,
    zoe_bhd_eval_report_t *out_rep
) {
    if (out_meta) memset(out_meta, 0, sizeof(*out_meta));
    if (!out_rep) return -1;
    memset(out_rep, 0, sizeof(*out_rep));
    if (bench_iters < 1u) bench_iters = 1u;
    if (num_threads < 1u) num_threads = 1u;
    if (num_threads > ZOE_BHD_MAX_THREADS) num_threads = ZOE_BHD_MAX_THREADS;

    FILE *fp = fopen(path, "rb");
    if (!fp) return -10;
    fseek(fp, 0, SEEK_END);
    long sz = ftell(fp);
    if (sz < 100L) { fclose(fp); return -10; }
    fseek(fp, 0, SEEK_SET);
    uint8_t *raw = (uint8_t *)malloc((size_t)sz);
    if (!raw) { fclose(fp); return -8; }
    size_t got = fread(raw, 1u, (size_t)sz, fp);
    fclose(fp);
    if (got != (size_t)sz) { free(raw); return -10; }

    raw[96u] ^= 0x5Au;
    zoe_bhd_model_t bad;
    int tamper_rc = zoe_bhd_load_pack_bytes(&bad, raw, (size_t)sz);
    out_rep->tamper_rejected_ok = (tamper_rc == -6) ? 1 : 0;
    raw[96u] ^= 0x5Au;

    zoe_bhd_model_t m;
    int rc = zoe_bhd_load_pack_bytes(&m, raw, (size_t)sz);
    free(raw);
    if (rc != 0) return rc;

    const uint32_t d = m.d_model;
    const uint32_t n = m.n_samples;
    const float *const *tp = (m.has_taps && m.sample_taps && m.num_layers > 1u)
        ? (const float *const *)m.sample_taps
        : NULL;

    double max_err = 0.0, ko0_max_err = 0.0;
    double err_sq_sum = 0.0, ref_sq_sum = 0.0;
    double max_ratio = 1.0, ko0_max_ratio = 1.0;
    uint32_t crc_out = 0u, crc_ko0 = 0u;

    if (n > 0u) {
        float *y_all = (float *)alloc_aligned64((size_t)n * d * sizeof(float));
        float *y_ko0_all = (float *)alloc_aligned64((size_t)n * d * sizeof(float));
        if (!y_all || !y_ko0_all) {
            free(y_all);
            free(y_ko0_all);
            zoe_bhd_free(&m);
            return -8;
        }
        rc = zoe_bhd_forward_batch(&m, m.sample_inputs, tp, n, -1, num_threads, y_all, &max_ratio);
        if (rc == 0) {
            rc = zoe_bhd_forward_batch(&m, m.sample_inputs, tp, n, 0, num_threads, y_ko0_all, &ko0_max_ratio);
        }
        if (rc != 0) {
            free(y_all);
            free(y_ko0_all);
            zoe_bhd_free(&m);
            return rc;
        }

        for (uint32_t i = 0; i < n; ++i) {
            const float *yi = y_all + (size_t)i * d;
            const float *ref = m.sample_outputs + (size_t)i * d;
            crc_out = quantize_crc_vec(crc_out, yi, d);
            for (uint32_t j = 0; j < d; ++j) {
                double diff = (double)yi[j] - (double)ref[j];
                double e = fabs(diff);
                if (e > max_err) max_err = e;
                err_sq_sum += diff * diff;
                ref_sq_sum += (double)ref[j] * (double)ref[j];
            }

            const float *yko = y_ko0_all + (size_t)i * d;
            const float *ref_ko0 = m.sample_ko0_outputs + (size_t)i * d;
            crc_ko0 = quantize_crc_vec(crc_ko0, yko, d);
            for (uint32_t j = 0; j < d; ++j) {
                double e = fabs((double)yko[j] - (double)ref_ko0[j]);
                if (e > ko0_max_err) ko0_max_err = e;
            }
        }
        free(y_all);
        free(y_ko0_all);

        /* Pre-allocate per-thread scratch & persistent pool ONCE outside timed bench_iters loop */
        zoe_bhd_scratch_t scratches[ZOE_BHD_MAX_THREADS];
        float *tile_outs[ZOE_BHD_MAX_THREADS];
        memset(scratches, 0, sizeof(scratches));
        memset(tile_outs, 0, sizeof(tile_outs));
        for (uint32_t t = 0; t < num_threads; ++t) {
            if (zoe_bhd_scratch_alloc(&scratches[t], d, m.num_helpers) != 0) {
                for (uint32_t k = 0; k <= t; ++k) { zoe_bhd_scratch_free(&scratches[k]); free(tile_outs[k]); }
                zoe_bhd_free(&m);
                return -8;
            }
            tile_outs[t] = (float *)alloc_aligned64((size_t)ZOE_BHD_BTILE * d * sizeof(float));
            if (!tile_outs[t]) {
                for (uint32_t k = 0; k <= t; ++k) { zoe_bhd_scratch_free(&scratches[k]); free(tile_outs[k]); }
                zoe_bhd_free(&m);
                return -8;
            }
        }

        double dt = 0.0;
        if (num_threads == 1u) {
            bhd_pool_bench_arg_t arg = {
                &m, tp, &scratches[0], tile_outs[0], 0u, 1u, bench_iters, NULL, NULL, 0.0f
            };
            uint32_t cnt0 = (n >= ZOE_BHD_BTILE) ? ZOE_BHD_BTILE : n;
            forward_tile16(&m, &scratches[0], m.sample_inputs, tp, 0u, cnt0, -1, tile_outs[0], NULL);
            double t0 = now_sec();
            run_pool_bench_slice(&arg);
            dt = now_sec() - t0;
        } else {
            pthread_barrier_t bar_start, bar_end;
            pthread_barrier_init(&bar_start, NULL, num_threads + 1u);
            pthread_barrier_init(&bar_end, NULL, num_threads + 1u);
            pthread_t th[ZOE_BHD_MAX_THREADS];
            bhd_pool_bench_arg_t args[ZOE_BHD_MAX_THREADS];
            for (uint32_t t = 0; t < num_threads; ++t) {
                args[t].m = &m;
                args[t].sample_taps = tp;
                args[t].sc = &scratches[t];
                args[t].tile_out = tile_outs[t];
                args[t].tid = t;
                args[t].n_threads = num_threads;
                args[t].bench_iters = bench_iters;
                args[t].bar_start = &bar_start;
                args[t].bar_end = &bar_end;
                args[t].sink = 0.0f;
                pthread_create(&th[t], NULL, bhd_pool_bench_worker, &args[t]);
            }
            pthread_barrier_wait(&bar_start);
            double t0 = now_sec();
            pthread_barrier_wait(&bar_end);
            dt = now_sec() - t0;
            for (uint32_t t = 0; t < num_threads; ++t) {
                pthread_join(th[t], NULL);
            }
            pthread_barrier_destroy(&bar_start);
            pthread_barrier_destroy(&bar_end);
        }

        for (uint32_t t = 0; t < num_threads; ++t) {
            zoe_bhd_scratch_free(&scratches[t]);
            free(tile_outs[t]);
        }

        if (dt < 1e-9) dt = 1e-9;
        uint64_t tot_tok = (uint64_t)n * (uint64_t)bench_iters;
        uint64_t sum_r = 0ULL;
        for (uint32_t s = 0; s < m.num_stages; ++s) sum_r += m.radices[s];
        uint64_t macs_per_tok = (uint64_t)m.num_layers * m.num_helpers * d * (sum_r + 1ULL + m.num_helpers);
        out_rep->bench_elapsed_sec = dt;
        out_rep->total_tokens = tot_tok;
        out_rep->us_per_token = (dt * 1e6) / (double)tot_tok;
        out_rep->tokens_per_sec = (double)tot_tok / dt;
        out_rep->physical_gflops = ((double)tot_tok * (double)macs_per_tok * 2.0 / 1e9) / dt;
    }

    out_rep->max_abs_err = max_err;
    out_rep->rel_l2_err = (ref_sq_sum > 0.0) ? sqrt(err_sq_sum / ref_sq_sum) : 0.0;
    out_rep->ko0_max_abs_err = ko0_max_err;
    out_rep->max_layer_norm_ratio = max_ratio;
    out_rep->ko0_max_layer_norm_ratio = ko0_max_ratio;
    out_rep->output_crc32c = crc_out;
    out_rep->ko0_crc32c = crc_ko0;
    out_rep->b53_non_expansive_ok = (max_ratio <= 1.0001 && ko0_max_ratio <= 1.0001) ? 1 : 0;
    out_rep->parity_ok = (max_err < 1e-4 && ko0_max_err < 1e-4) ? 1 : 0;
    out_rep->passed = (out_rep->tamper_rejected_ok && out_rep->b53_non_expansive_ok && out_rep->parity_ok) ? 1 : 0;

    if (out_meta) {
        *out_meta = m;
        out_meta->layers = NULL;
        out_meta->tap_alpha = NULL;
        out_meta->sample_inputs = NULL;
        out_meta->sample_taps = NULL;
        out_meta->sample_outputs = NULL;
        out_meta->sample_ko0_outputs = NULL;
        out_meta->scratch_h = NULL;
        out_meta->scratch_a = NULL;
        out_meta->scratch_b = NULL;
        out_meta->scratch_deltas = NULL;
        out_meta->scratch_normed = NULL;
    }
    zoe_bhd_free(&m);
    return out_rep->passed ? 0 : -20;
}

int zoe_bhd_verify_and_bench_pack(
    const char *path,
    uint32_t bench_iters,
    zoe_bhd_model_t *out_meta,
    zoe_bhd_eval_report_t *out_rep
) {
    return zoe_bhd_verify_and_bench_pack_mt(path, bench_iters, 1u, out_meta, out_rep);
}
