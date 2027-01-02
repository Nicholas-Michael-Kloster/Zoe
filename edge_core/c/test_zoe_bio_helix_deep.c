/*
 * CLI & Test Runner for Zoe Cycle 29 Deep Multi-Layer Bio-Helix C99 AVX-512 Engine
 */
#include "zoe_bio_helix_deep.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void write_u32_le(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static void write_f32_le(uint8_t *p, float v) {
    uint32_t u = 0u;
    memcpy(&u, &v, sizeof(u));
    write_u32_le(p, u);
}

/* Build a deterministic in-memory synthetic .zbh29 pack (d=64 = 8x8, L=4, m=4) with exact
 * orthogonal Givens/Householder blocks so self-test runs with zero external files under ASan/UBSan. */
static int run_self_test(void) {
    const uint32_t d = 64u, nl = 4u, nh = 4u, ns = 2u;
    const uint32_t r0 = 8u, r1 = 8u;
    const uint32_t n_blk = 8u;
    const size_t stage_floats = (size_t)n_blk * 64u;
    const size_t layer_floats = nh + (size_t)nh * d + nh + (size_t)nh * ns * stage_floats;
    const size_t payload_floats = (nl - 1u) + (size_t)nl * layer_floats;
    const size_t payload_bytes = payload_floats * sizeof(float);
    const size_t total_bytes = 88u + payload_bytes;

    uint8_t *buf = (uint8_t *)calloc(1u, total_bytes);
    if (!buf) return 1;

    float *pf = (float *)calloc(payload_floats, sizeof(float));
    if (!pf) { free(buf); return 1; }

    size_t idx = 0u;
    for (uint32_t t = 0; t < nl - 1u; ++t) pf[idx++] = 0.0f;

    for (uint32_t l = 0; l < nl; ++l) {
        for (uint32_t a = 0; a < nh; ++a) pf[idx++] = 0.22f + 0.03f * (float)a;
        for (uint32_t a = 0; a < nh; ++a) {
            for (uint32_t j = 0; j < d; ++j) {
                pf[idx++] = 0.05f * sinf((float)(l * 17u + a * 7u + j));
            }
        }
        for (uint32_t a = 0; a < nh; ++a) pf[idx++] = 0.3f + 0.1f * (float)a;
        for (uint32_t a = 0; a < nh; ++a) {
            for (uint32_t s = 0; s < ns; ++s) {
                /* Exact orthogonal 8x8 Givens rotation pairs (G^T G == I) */
                float ang = 0.15f * (float)(l + 1u) + 0.11f * (float)(a + 1u) + 0.07f * (float)(s + 1u);
                float c = cosf(ang), sn = sinf(ang);
                for (uint32_t blk = 0; blk < n_blk; ++blk) {
                    float *M = pf + idx;
                    for (uint32_t k = 0; k < 8u; k += 2u) {
                        M[(k + 0u) * 8u + (k + 0u)] =  c;
                        M[(k + 0u) * 8u + (k + 1u)] = -sn;
                        M[(k + 1u) * 8u + (k + 0u)] =  sn;
                        M[(k + 1u) * 8u + (k + 1u)] =  c;
                    }
                    idx += 64u;
                }
            }
        }
    }
    memcpy(buf + 88u, pf, payload_bytes);
    free(pf);

    uint32_t crc = zoe_bhd_crc32c(0u, buf + 88u, payload_bytes);
    memcpy(buf, ZOE_BHD_MAGIC, 8u);
    write_u32_le(buf + 8u,  ZOE_BHD_VERSION);
    write_u32_le(buf + 12u, d);
    write_u32_le(buf + 16u, nl);
    write_u32_le(buf + 20u, nh);
    write_u32_le(buf + 24u, ns);
    write_u32_le(buf + 28u, 0u);
    write_u32_le(buf + 32u, 0u);
    write_u32_le(buf + 36u, crc);
    write_u32_le(buf + 40u, r0);
    write_u32_le(buf + 44u, r1);
    write_f32_le(buf + 72u, 2.0f);
    write_f32_le(buf + 76u, 0.50f);
    write_f32_le(buf + 80u, 0.45f);
    write_f32_le(buf + 84u, 0.20f);

    /* 1-byte tamper check */
    buf[100u] ^= 0xFFu;
    zoe_bhd_model_t bad;
    int tamper_ok = (zoe_bhd_load_pack_bytes(&bad, buf, total_bytes) == -6);
    buf[100u] ^= 0xFFu;

    zoe_bhd_model_t m;
    int rc = zoe_bhd_load_pack_bytes(&m, buf, total_bytes);
    free(buf);
    if (rc != 0) {
        fprintf(stderr, "self-test load failed rc=%d\n", rc);
        return 2;
    }

    float x[64], y_full[64], y_ko0[64];
    for (uint32_t j = 0; j < 64u; ++j) x[j] = cosf(0.13f * (float)j + 0.5f);
    double r_full = 0.0, r_ko0 = 0.0;
    zoe_bhd_forward_one(&m, x, NULL, -1, y_full, &r_full);
    zoe_bhd_forward_one(&m, x, NULL,  0, y_ko0,  &r_ko0);

    /* Verify thread-safe zoe_bhd_forward_batch parity vs zoe_bhd_forward_one */
    float x_batch[18 * 64], y_batch[18 * 64];
    for (uint32_t b = 0; b < 18u; ++b) {
        memcpy(x_batch + (size_t)b * 64u, x, sizeof(x));
    }
    double r_batch = 0.0;
    int rc_batch = zoe_bhd_forward_batch(&m, x_batch, NULL, 18u, -1, 2u, y_batch, &r_batch);
    double batch_max_diff = 0.0;
    for (uint32_t b = 0; b < 18u; ++b) {
        for (uint32_t j = 0; j < 64u; ++j) {
            double d_val = fabs((double)y_batch[(size_t)b * 64u + j] - (double)y_full[j]);
            if (d_val > batch_max_diff) batch_max_diff = d_val;
        }
    }
    zoe_bhd_free(&m);

    int ok = tamper_ok
          && (rc_batch == 0)
          && (batch_max_diff < 1e-5)
          && (r_full <= 1.0001)
          && (r_ko0 <= 1.0001)
          && (r_batch <= 1.0001)
          && isfinite(y_full[0])
          && isfinite(y_ko0[0]);
    printf(
        "{\"ok\":%s,\"mode\":\"self_test\",\"isa_backend\":\"%s\",\"crc_backend\":\"%s\","
        "\"d_model\":64,\"num_layers\":4,\"num_helpers\":4,\"batch_max_diff\":%.8e,"
        "\"max_layer_norm_ratio\":%.6f,\"ko0_max_layer_norm_ratio\":%.6f,"
        "\"tamper_rejected_ok\":%s}\n",
        ok ? "true" : "false",
        zoe_bhd_isa_backend_name(),
        zoe_bhd_crc_backend_name(),
        batch_max_diff,
        r_full,
        r_ko0,
        tamper_ok ? "true" : "false"
    );
    return ok ? 0 : 3;
}

int main(int argc, char **argv) {
    const char *pack_path = NULL;
    uint32_t iters = 100u;
    uint32_t threads = 4u;
    int threads_explicit = 0;
    int self_test = 0;

    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--self-test") == 0) {
            self_test = 1;
        } else if (strcmp(argv[i], "--pack") == 0 && i + 1 < argc) {
            pack_path = argv[++i];
        } else if (strcmp(argv[i], "--iters") == 0 && i + 1 < argc) {
            iters = (uint32_t)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--threads") == 0 && i + 1 < argc) {
            threads = (uint32_t)strtoul(argv[++i], NULL, 10);
            threads_explicit = 1;
        }
    }
    if (!threads_explicit && (self_test || pack_path == NULL)) threads = 1u;
    if (threads < 1u) threads = 1u;
    if (threads > ZOE_BHD_MAX_THREADS) threads = ZOE_BHD_MAX_THREADS;

    if (self_test || pack_path == NULL) {
        return run_self_test();
    }

    zoe_bhd_model_t meta = {0};
    zoe_bhd_eval_report_t rep = {0};
    int rc = zoe_bhd_verify_and_bench_pack_mt(pack_path, iters, threads, &meta, &rep);
    printf(
        "{\"ok\":%s,\"rc\":%d,\"isa_backend\":\"%s\",\"crc_backend\":\"%s\","
        "\"threads\":%u,\"d_model\":%u,\"num_layers\":%u,\"num_helpers\":%u,\"num_stages\":%u,"
        "\"n_samples\":%u,\"total_tokens\":%llu,"
        "\"max_abs_err\":%.8e,\"rel_l2_err\":%.8e,\"ko0_max_abs_err\":%.8e,"
        "\"max_layer_norm_ratio\":%.6f,\"ko0_max_layer_norm_ratio\":%.6f,"
        "\"bench_elapsed_sec\":%.6f,\"us_per_token\":%.3f,\"tokens_per_sec\":%.2f,\"physical_gflops\":%.3f,"
        "\"output_crc32c\":\"0x%08x\",\"ko0_crc32c\":\"0x%08x\","
        "\"tamper_rejected_ok\":%s,\"b53_non_expansive_ok\":%s,\"parity_ok\":%s}\n",
        rep.passed ? "true" : "false",
        rc,
        zoe_bhd_isa_backend_name(),
        zoe_bhd_crc_backend_name(),
        threads,
        meta.d_model,
        meta.num_layers,
        meta.num_helpers,
        meta.num_stages,
        meta.n_samples,
        (unsigned long long)rep.total_tokens,
        rep.max_abs_err,
        rep.rel_l2_err,
        rep.ko0_max_abs_err,
        rep.max_layer_norm_ratio,
        rep.ko0_max_layer_norm_ratio,
        rep.bench_elapsed_sec,
        rep.us_per_token,
        rep.tokens_per_sec,
        rep.physical_gflops,
        rep.output_crc32c,
        rep.ko0_crc32c,
        rep.tamper_rejected_ok ? "true" : "false",
        rep.b53_non_expansive_ok ? "true" : "false",
        rep.parity_ok ? "true" : "false"
    );
    return rep.passed ? 0 : 1;
}
