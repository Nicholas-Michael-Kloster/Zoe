/*
 * zoe_gem_sha512.h - Clean-Room Freestanding FIPS 180-4 SHA-512 & SHA-384 Engine
 *
 * Designed for Zoe-GEM OS v2 bare-metal UEFI (x86_64 / ARM64) and portable host C11 builds.
 * Zero libc / zero OpenSSL dependencies: relies strictly on <stdint.h> and <stddef.h>.
 *
 * Features:
 *   - Unified 64-bit compression core shared by SHA-512 (64-byte) and SHA-384 (48-byte CNSA 2.0)
 *   - 128-byte (1024-bit) block streaming with full 128-bit message bit-length counter
 *   - Unified digest interface: zoe_digest_init / update / final
 *   - Constant-time digest comparison (zoe_ct_memeq) and volatile stack wiping (zoe_secure_zero)
 */
#ifndef ZOE_GEM_SHA512_H
#define ZOE_GEM_SHA512_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZOE_SHA512_BLOCK_BYTES   128U
#define ZOE_SHA512_DIGEST_BYTES   64U
#define ZOE_SHA384_DIGEST_BYTES   48U
#define ZOE_MERKLE_LEAF_DOMAIN   0x00U
#define ZOE_MERKLE_NODE_DOMAIN   0x01U

typedef enum {
    ZOE_DIGEST_SHA384 = 48,
    ZOE_DIGEST_SHA512 = 64
} zoe_digest_alg_t;

typedef struct {
    uint64_t state[8];
    uint64_t bitlen_lo;
    uint64_t bitlen_hi;
    uint8_t  buf[ZOE_SHA512_BLOCK_BYTES];
    size_t   buf_len;
    zoe_digest_alg_t alg;
} zoe_sha2_64_ctx;

static const uint64_t ZOE_SHA512_K[80] = {
    0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL, 0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL,
    0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL, 0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL,
    0xd807aa98a3030242ULL, 0x12835b0145706fbeULL, 0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
    0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL, 0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL,
    0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL, 0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL,
    0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL, 0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
    0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL, 0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL,
    0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL, 0x06ca6351e003826fULL, 0x142929670a0e6e70ULL,
    0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL, 0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
    0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL, 0x81c2c92e47edaee6ULL, 0x92722c851482353bULL,
    0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL, 0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL,
    0xd192e819d6ef5218ULL, 0xd69906245565a910ULL, 0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
    0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL, 0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL,
    0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL, 0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL,
    0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL, 0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
    0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL, 0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL,
    0xca273eceea26619cULL, 0xd186b8c721c0c207ULL, 0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL,
    0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL, 0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
    0x28db77f523047d84ULL, 0x32caab7b40c72493ULL, 0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL,
    0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL, 0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL
};

static inline uint64_t zoe_rotr64(uint64_t x, unsigned int n) {
    return (x >> n) | (x << (64U - n));
}

static inline uint64_t zoe_load_be64(const uint8_t *p) {
    return ((uint64_t)p[0] << 56) | ((uint64_t)p[1] << 48) |
           ((uint64_t)p[2] << 40) | ((uint64_t)p[3] << 32) |
           ((uint64_t)p[4] << 24) | ((uint64_t)p[5] << 16) |
           ((uint64_t)p[6] <<  8) | ((uint64_t)p[7]);
}

static inline void zoe_store_be64(uint8_t *p, uint64_t v) {
    p[0] = (uint8_t)(v >> 56);
    p[1] = (uint8_t)(v >> 48);
    p[2] = (uint8_t)(v >> 40);
    p[3] = (uint8_t)(v >> 32);
    p[4] = (uint8_t)(v >> 24);
    p[5] = (uint8_t)(v >> 16);
    p[6] = (uint8_t)(v >>  8);
    p[7] = (uint8_t)(v);
}

static inline void zoe_secure_zero(void *ptr, size_t len) {
    volatile uint8_t *p = (volatile uint8_t *)ptr;
    while (len--) {
        *p++ = 0U;
    }
}

static inline int zoe_ct_memeq(const uint8_t *a, const uint8_t *b, size_t len) {
    uint8_t diff = 0U;
    for (size_t i = 0; i < len; i++) {
        diff |= (uint8_t)(a[i] ^ b[i]);
    }
    return diff == 0U ? 1 : 0;
}

static inline void zoe_sha2_64_compress(uint64_t state[8], const uint8_t *block) {
    uint64_t w[80];
    for (unsigned int i = 0; i < 16U; i++) {
        w[i] = zoe_load_be64(block + i * 8U);
    }
    for (unsigned int i = 16U; i < 80U; i++) {
        uint64_t s0 = zoe_rotr64(w[i - 15U], 1U) ^ zoe_rotr64(w[i - 15U], 8U) ^ (w[i - 15U] >> 7U);
        uint64_t s1 = zoe_rotr64(w[i - 2U], 19U) ^ zoe_rotr64(w[i - 2U], 61U) ^ (w[i - 2U] >> 6U);
        w[i] = w[i - 16U] + s0 + w[i - 7U] + s1;
    }

    uint64_t a = state[0];
    uint64_t b = state[1];
    uint64_t c = state[2];
    uint64_t d = state[3];
    uint64_t e = state[4];
    uint64_t f = state[5];
    uint64_t g = state[6];
    uint64_t h = state[7];

    for (unsigned int i = 0; i < 80U; i++) {
        uint64_t S1 = zoe_rotr64(e, 14U) ^ zoe_rotr64(e, 18U) ^ zoe_rotr64(e, 41U);
        uint64_t ch = (e & f) ^ ((~e) & g);
        uint64_t t1 = h + S1 + ch + ZOE_SHA512_K[i] + w[i];
        uint64_t S0 = zoe_rotr64(a, 28U) ^ zoe_rotr64(a, 34U) ^ zoe_rotr64(a, 39U);
        uint64_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint64_t t2 = S0 + maj;

        h = g;
        g = f;
        f = e;
        e = d + t1;
        d = c;
        c = b;
        b = a;
        a = t1 + t2;
    }

    state[0] += a;
    state[1] += b;
    state[2] += c;
    state[3] += d;
    state[4] += e;
    state[5] += f;
    state[6] += g;
    state[7] += h;

    zoe_secure_zero(w, sizeof(w));
}

static inline void zoe_digest_init(zoe_sha2_64_ctx *ctx, zoe_digest_alg_t alg) {
    ctx->bitlen_lo = 0ULL;
    ctx->bitlen_hi = 0ULL;
    ctx->buf_len = 0U;
    ctx->alg = alg;
    if (alg == ZOE_DIGEST_SHA384) {
        /* FIPS 180-4 SHA-384 IVs (fractional sqrts of primes 23..53) */
        ctx->state[0] = 0xcbbb9d5dc1059ed8ULL;
        ctx->state[1] = 0x629a292a367cd507ULL;
        ctx->state[2] = 0x9159015a3070dd17ULL;
        ctx->state[3] = 0x152fecd8f70e5939ULL;
        ctx->state[4] = 0x67332667ffc00b31ULL;
        ctx->state[5] = 0x8eb44a8768581511ULL;
        ctx->state[6] = 0xdb0c2e0d64f98fa7ULL;
        ctx->state[7] = 0x47b5481dbefa4fa4ULL;
    } else {
        /* FIPS 180-4 SHA-512 IVs (fractional sqrts of primes 2..19) */
        ctx->state[0] = 0x6a09e667f3bcc908ULL;
        ctx->state[1] = 0xbb67ae8584caa73bULL;
        ctx->state[2] = 0x3c6ef372fe94f82bULL;
        ctx->state[3] = 0xa54ff53a5f1d36f1ULL;
        ctx->state[4] = 0x510e527fade682d1ULL;
        ctx->state[5] = 0x9b05688c2b3e6c1fULL;
        ctx->state[6] = 0x1f83d9abfb41bd6bULL;
        ctx->state[7] = 0x5be0cd19137e2179ULL;
    }
}

static inline void zoe_sha512_init(zoe_sha2_64_ctx *ctx) {
    zoe_digest_init(ctx, ZOE_DIGEST_SHA512);
}

static inline void zoe_sha384_init(zoe_sha2_64_ctx *ctx) {
    zoe_digest_init(ctx, ZOE_DIGEST_SHA384);
}

static inline void zoe_digest_update(zoe_sha2_64_ctx *ctx, const uint8_t *data, size_t len) {
    if (!ctx || !data || len == 0U) {
        return;
    }
    uint64_t add_bits = (uint64_t)len << 3;
    uint64_t prev_lo = ctx->bitlen_lo;
    ctx->bitlen_lo += add_bits;
    if (ctx->bitlen_lo < prev_lo) {
        ctx->bitlen_hi += 1ULL;
    }
    ctx->bitlen_hi += (uint64_t)len >> 61;

    size_t offset = 0U;
    if (ctx->buf_len > 0U) {
        size_t take = ZOE_SHA512_BLOCK_BYTES - ctx->buf_len;
        if (take > len) {
            take = len;
        }
        for (size_t i = 0; i < take; i++) {
            ctx->buf[ctx->buf_len + i] = data[i];
        }
        ctx->buf_len += take;
        offset += take;
        if (ctx->buf_len == ZOE_SHA512_BLOCK_BYTES) {
            zoe_sha2_64_compress(ctx->state, ctx->buf);
            ctx->buf_len = 0U;
        }
    }

    while (offset + ZOE_SHA512_BLOCK_BYTES <= len) {
        zoe_sha2_64_compress(ctx->state, data + offset);
        offset += ZOE_SHA512_BLOCK_BYTES;
    }

    while (offset < len) {
        ctx->buf[ctx->buf_len++] = data[offset++];
    }
}

static inline void zoe_digest_final(zoe_sha2_64_ctx *ctx, uint8_t *out) {
    if (!ctx || !out) {
        return;
    }
    ctx->buf[ctx->buf_len++] = 0x80U;
    if (ctx->buf_len > 112U) {
        while (ctx->buf_len < ZOE_SHA512_BLOCK_BYTES) {
            ctx->buf[ctx->buf_len++] = 0U;
        }
        zoe_sha2_64_compress(ctx->state, ctx->buf);
        ctx->buf_len = 0U;
    }
    while (ctx->buf_len < 112U) {
        ctx->buf[ctx->buf_len++] = 0U;
    }
    zoe_store_be64(ctx->buf + 112U, ctx->bitlen_hi);
    zoe_store_be64(ctx->buf + 120U, ctx->bitlen_lo);
    zoe_sha2_64_compress(ctx->state, ctx->buf);

    unsigned int words = (ctx->alg == ZOE_DIGEST_SHA384) ? 6U : 8U;
    for (unsigned int i = 0; i < words; i++) {
        zoe_store_be64(out + i * 8U, ctx->state[i]);
    }
    zoe_secure_zero(ctx, sizeof(*ctx));
}

static inline void zoe_sha512_oneshot(const uint8_t *data, size_t len, uint8_t out[ZOE_SHA512_DIGEST_BYTES]) {
    zoe_sha2_64_ctx ctx;
    zoe_sha512_init(&ctx);
    zoe_digest_update(&ctx, data, len);
    zoe_digest_final(&ctx, out);
}

static inline void zoe_sha384_oneshot(const uint8_t *data, size_t len, uint8_t out[ZOE_SHA384_DIGEST_BYTES]) {
    zoe_sha2_64_ctx ctx;
    zoe_sha384_init(&ctx);
    zoe_digest_update(&ctx, data, len);
    zoe_digest_final(&ctx, out);
}

static inline void zoe_merkle_leaf_sha384(
    const uint8_t *data,
    size_t len,
    uint8_t out[ZOE_SHA384_DIGEST_BYTES]
) {
    if (!out) {
        return;
    }
    zoe_sha2_64_ctx ctx;
    const uint8_t domain = ZOE_MERKLE_LEAF_DOMAIN;
    zoe_sha384_init(&ctx);
    zoe_digest_update(&ctx, &domain, 1U);
    if (data && len > 0U) {
        zoe_digest_update(&ctx, data, len);
    }
    zoe_digest_final(&ctx, out);
}

static inline void zoe_merkle_node_sha384(
    const uint8_t left[ZOE_SHA384_DIGEST_BYTES],
    const uint8_t right[ZOE_SHA384_DIGEST_BYTES],
    uint8_t out[ZOE_SHA384_DIGEST_BYTES]
) {
    if (!left || !right || !out) {
        return;
    }
    zoe_sha2_64_ctx ctx;
    const uint8_t domain = ZOE_MERKLE_NODE_DOMAIN;
    zoe_sha384_init(&ctx);
    zoe_digest_update(&ctx, &domain, 1U);
    zoe_digest_update(&ctx, left, ZOE_SHA384_DIGEST_BYTES);
    zoe_digest_update(&ctx, right, ZOE_SHA384_DIGEST_BYTES);
    zoe_digest_final(&ctx, out);
}

static inline void zoe_merkle_hash_leaves_sha384(
    const uint8_t *const *items,
    const size_t *lens,
    size_t count,
    uint8_t *out_hashes
) {
    if (!out_hashes || count == 0U || !items || !lens) {
        return;
    }
    for (size_t i = 0U; i < count; i++) {
        zoe_merkle_leaf_sha384(items[i], lens[i], out_hashes + (i * ZOE_SHA384_DIGEST_BYTES));
    }
}

static inline void zoe_merkle_fold_sha384(
    uint8_t *hashes,
    size_t count,
    uint8_t out_root[ZOE_SHA384_DIGEST_BYTES]
) {
    if (!out_root) {
        return;
    }
    if (!hashes || count == 0U) {
        zoe_sha384_oneshot((const uint8_t *)"", 0U, out_root);
        return;
    }
    while (count > 1U) {
        size_t pairs = count / 2U;
        for (size_t i = 0U; i < pairs; i++) {
            zoe_merkle_node_sha384(
                hashes + (i * 2U) * ZOE_SHA384_DIGEST_BYTES,
                hashes + (i * 2U + 1U) * ZOE_SHA384_DIGEST_BYTES,
                hashes + i * ZOE_SHA384_DIGEST_BYTES
            );
        }
        if ((count & 1U) != 0U) {
            const uint8_t *last = hashes + (count - 1U) * ZOE_SHA384_DIGEST_BYTES;
            zoe_merkle_node_sha384(last, last, hashes + pairs * ZOE_SHA384_DIGEST_BYTES);
            count = pairs + 1U;
        } else {
            count = pairs;
        }
    }
    for (size_t i = 0U; i < ZOE_SHA384_DIGEST_BYTES; i++) {
        out_root[i] = hashes[i];
    }
}

#ifdef __cplusplus
}
#endif

#endif /* ZOE_GEM_SHA512_H */
