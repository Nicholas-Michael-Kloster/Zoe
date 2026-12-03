/*
 * zoe_gem_sha512_bench.c - NIST CAVP FIPS 180-4 Self-Test & Native Throughput Benchmark
 */
#include "zoe_gem_sha512.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static void to_hex(const uint8_t *buf, size_t len, char *out) {
    static const char hex[] = "0123456789abcdef";
    for (size_t i = 0; i < len; i++) {
        out[i * 2U]     = hex[buf[i] >> 4];
        out[i * 2U + 1] = hex[buf[i] & 0x0FU];
    }
    out[len * 2U] = '\0';
}

static int check_vec(const char *label, zoe_digest_alg_t alg, const uint8_t *msg, size_t len, const char *expected) {
    uint8_t digest[ZOE_SHA512_DIGEST_BYTES];
    char actual[ZOE_SHA512_DIGEST_BYTES * 2U + 1U];
    size_t dlen = (alg == ZOE_DIGEST_SHA384) ? ZOE_SHA384_DIGEST_BYTES : ZOE_SHA512_DIGEST_BYTES;

    zoe_sha2_64_ctx ctx;
    zoe_digest_init(&ctx, alg);
    zoe_digest_update(&ctx, msg, len);
    zoe_digest_final(&ctx, digest);
    to_hex(digest, dlen, actual);

    if (strcmp(actual, expected) != 0) {
        fprintf(stderr, "FAIL [%s]:\n  got:      %s\n  expected: %s\n", label, actual, expected);
        return 1;
    }

    /* Streaming invariance check across odd chunk boundaries (1, 7, 13, 129 bytes) */
    uint8_t stream_digest[ZOE_SHA512_DIGEST_BYTES];
    static const size_t chunks[4] = {1U, 7U, 13U, 129U};
    zoe_digest_init(&ctx, alg);
    size_t pos = 0U;
    size_t ci = 0U;
    while (pos < len) {
        size_t step = chunks[ci++ % 4U];
        if (pos + step > len) {
            step = len - pos;
        }
        zoe_digest_update(&ctx, msg + pos, step);
        pos += step;
    }
    zoe_digest_final(&ctx, stream_digest);
    if (!zoe_ct_memeq(digest, stream_digest, dlen)) {
        fprintf(stderr, "FAIL [%s]: streaming mismatch\n", label);
        return 1;
    }

    /* Single-bit flip detection test */
    stream_digest[0] ^= 0x01U;
    if (zoe_ct_memeq(digest, stream_digest, dlen)) {
        fprintf(stderr, "FAIL [%s]: constant-time compare missed bit flip\n", label);
        return 1;
    }

    printf("PASS [%s]\n", label);
    return 0;
}

static double now_sec(void) {
    struct timespec ts;
    timespec_get(&ts, TIME_UTC);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static int check_merkle_helpers(void) {
    uint8_t leaf_empty[ZOE_SHA384_DIGEST_BYTES];
    uint8_t leaf_abc[ZOE_SHA384_DIGEST_BYTES];
    uint8_t node_0a[ZOE_SHA384_DIGEST_BYTES];
    uint8_t raw_concat[ZOE_SHA384_DIGEST_BYTES * 2U];
    uint8_t leaf_as_node[ZOE_SHA384_DIGEST_BYTES];
    char hex[ZOE_SHA384_DIGEST_BYTES * 2U + 1U];

    zoe_merkle_leaf_sha384((const uint8_t *)"", 0U, leaf_empty);
    to_hex(leaf_empty, ZOE_SHA384_DIGEST_BYTES, hex);
    if (strcmp(hex,
        "bec021b4f368e3069134e012c2b4307083d3a9bdd206e24e5f0d86e13d663665"
        "5933ec2b413465966817a9c208a11717") != 0) {
        fprintf(stderr, "FAIL [SHA-384 Merkle leaf empty]: got %s\n", hex);
        return 1;
    }

    zoe_merkle_leaf_sha384((const uint8_t *)"abc", 3U, leaf_abc);
    to_hex(leaf_abc, ZOE_SHA384_DIGEST_BYTES, hex);
    if (strcmp(hex,
        "a45b0b05c85dde55663f17cf00bb13d2a767760095577fa7e3a73216743baef"
        "01d0f7c81dca56374585436ce7e1e95c7") != 0) {
        fprintf(stderr, "FAIL [SHA-384 Merkle leaf abc]: got %s\n", hex);
        return 1;
    }

    zoe_merkle_node_sha384(leaf_empty, leaf_abc, node_0a);
    to_hex(node_0a, ZOE_SHA384_DIGEST_BYTES, hex);
    if (strcmp(hex,
        "9f89d52e2a02a24ad8efac8495aaeae1be043e5b4eb99778ab15a96fa273c758"
        "82e31bd7298cb2f2888a8051cfcc5523") != 0) {
        fprintf(stderr, "FAIL [SHA-384 Merkle node 0a]: got %s\n", hex);
        return 1;
    }

    /* Domain separation check: leaf(left || right) != node(left, right) */
    memcpy(raw_concat, leaf_empty, ZOE_SHA384_DIGEST_BYTES);
    memcpy(raw_concat + ZOE_SHA384_DIGEST_BYTES, leaf_abc, ZOE_SHA384_DIGEST_BYTES);
    zoe_merkle_leaf_sha384(raw_concat, sizeof(raw_concat), leaf_as_node);
    if (zoe_ct_memeq(leaf_as_node, node_0a, ZOE_SHA384_DIGEST_BYTES)) {
        fprintf(stderr, "FAIL [SHA-384 Merkle domain separation]: leaf collided with node\n");
        return 1;
    }

    /* Batch leaf + 3-leaf odd-count fold */
    const uint8_t *items[3] = {
        (const uint8_t *)"a",
        (const uint8_t *)"b",
        (const uint8_t *)"c"
    };
    const size_t lens[3] = {1U, 1U, 1U};
    uint8_t batch[3U * ZOE_SHA384_DIGEST_BYTES];
    uint8_t root3[ZOE_SHA384_DIGEST_BYTES];
    zoe_merkle_hash_leaves_sha384(items, lens, 3U, batch);
    zoe_merkle_fold_sha384(batch, 3U, root3);
    to_hex(root3, ZOE_SHA384_DIGEST_BYTES, hex);
    if (strcmp(hex,
        "5866176341ab02ab445b2ef53fd98ad0480f5aba056151f6624a7330f86a55b7"
        "e3f2caf6f60566a967035690a0164407") != 0) {
        fprintf(stderr, "FAIL [SHA-384 Merkle batch+fold3]: got %s\n", hex);
        return 1;
    }

    printf("PASS [SHA-384 Merkle domain-separated helpers]\n");
    return 0;
}

int main(int argc, char **argv) {
    int failures = 0;

    /* Official NIST FIPS 180-4 / CAVP Test Vectors */
    failures += check_vec(
        "SHA-512 empty", ZOE_DIGEST_SHA512, (const uint8_t *)"", 0U,
        "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce"
        "47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e"
    );
    failures += check_vec(
        "SHA-512 abc", ZOE_DIGEST_SHA512, (const uint8_t *)"abc", 3U,
        "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
        "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f"
    );
    const char *nist_multi =
        "abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmno"
        "ijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu";
    failures += check_vec(
        "SHA-512 112-byte multi-block", ZOE_DIGEST_SHA512,
        (const uint8_t *)nist_multi, strlen(nist_multi),
        "8e959b75dae313da8cf4f72814fc143f8f7779c6eb9f7fa17299aeadb6889018"
        "501d289e4900f7e4331b99dec4b5433ac7d329eeb6dd26545e96e55b874be909"
    );
    failures += check_vec(
        "SHA-384 empty", ZOE_DIGEST_SHA384, (const uint8_t *)"", 0U,
        "38b060a751ac96384cd9327eb1b1e36a21fdb71114be07434c0cc7bf63f6e1da"
        "274edebfe76f65fbd51ad2f14898b95b"
    );
    failures += check_vec(
        "SHA-384 abc", ZOE_DIGEST_SHA384, (const uint8_t *)"abc", 3U,
        "cb00753f45a35e8bb5a03d699ac65007272c32ab0eded1631a8b605a43ff5bed"
        "8086072ba1e7cc2358baeca134c825a7"
    );
    failures += check_vec(
        "SHA-384 112-byte multi-block", ZOE_DIGEST_SHA384,
        (const uint8_t *)nist_multi, strlen(nist_multi),
        "09330c33f71147e83d192fc782cd1b4753111b173b3b05d22fa08086e3b0f712"
        "fcc7c71a557e2db966c3e9fa91746039"
    );

    /* 1,000,000 x 'a' NIST vector */
    uint8_t *million = (uint8_t *)malloc(1000000U);
    if (!million) {
        return 2;
    }
    memset(million, 'a', 1000000U);
    failures += check_vec(
        "SHA-512 1M x a", ZOE_DIGEST_SHA512, million, 1000000U,
        "e718483d0ce769644e2e42c7bc15b4638e1f98b13b2044285632a803afa973eb"
        "de0ff244877ea60a4cb0432ce577c31beb009c5c2c49aa2e4eadb217ad8cc09b"
    );
    failures += check_vec(
        "SHA-384 1M x a", ZOE_DIGEST_SHA384, million, 1000000U,
        "9d0e1809716474cb086e834e310a4a1ced149e9c00f248527972cec5704c2a5b"
        "07b8b3dc38ecc4ebae97ddd87f3d8985"
    );
    free(million);

    failures += check_merkle_helpers();

    if (failures != 0) {
        return 1;
    }

    if (argc > 1 && strcmp(argv[1], "--bench") == 0) {
        const size_t mb = 64U;
        const size_t chunk = 1024U * 1024U;
        uint8_t *buf = (uint8_t *)malloc(chunk);
        if (!buf) {
            return 2;
        }
        memset(buf, 0x5A, chunk);

        zoe_digest_alg_t algs[2] = {ZOE_DIGEST_SHA384, ZOE_DIGEST_SHA512};
        const char *names[2] = {"SHA-384", "SHA-512"};
        for (int a = 0; a < 2; a++) {
            uint8_t out[ZOE_SHA512_DIGEST_BYTES];
            zoe_sha2_64_ctx ctx;
            double t0 = now_sec();
            zoe_digest_init(&ctx, algs[a]);
            for (size_t i = 0; i < mb; i++) {
                zoe_digest_update(&ctx, buf, chunk);
            }
            zoe_digest_final(&ctx, out);
            double dt = now_sec() - t0;
            char hex[17];
            to_hex(out, 8U, hex);
            printf("BENCH %-7s: %7.1f MB/s (%6.1f ms for %zu MB, freestanding C11, prefix=%s)\n",
                   names[a], (double)mb / dt, dt * 1000.0, mb, hex);
        }

        /* SHA-384 Merkle tree throughput benchmark (4096 x 4 KiB leaves = 16 MiB) */
        const size_t n_leaves = 4096U;
        const size_t leaf_sz = 4096U;
        uint8_t *merkle_hashes = (uint8_t *)malloc(n_leaves * ZOE_SHA384_DIGEST_BYTES);
        if (!merkle_hashes) {
            free(buf);
            return 2;
        }
        uint8_t merkle_root[ZOE_SHA384_DIGEST_BYTES];
        double tm0 = now_sec();
        for (size_t i = 0U; i < n_leaves; i++) {
            zoe_merkle_leaf_sha384(buf, leaf_sz, merkle_hashes + i * ZOE_SHA384_DIGEST_BYTES);
        }
        zoe_merkle_fold_sha384(merkle_hashes, n_leaves, merkle_root);
        double dtm = now_sec() - tm0;
        char mhex[17];
        to_hex(merkle_root, 8U, mhex);
        double m_mb = (double)(n_leaves * leaf_sz) / (1024.0 * 1024.0);
        printf("BENCH SHA384-MERKLE: %7.1f MB/s (%6.1f ms for %zu x %zu B leaves, root_prefix=%s)\n",
               m_mb / dtm, dtm * 1000.0, n_leaves, leaf_sz, mhex);
        free(merkle_hashes);
        free(buf);
    }

    printf("ALL_CAVP_TESTS_PASS\n");
    return 0;
}
