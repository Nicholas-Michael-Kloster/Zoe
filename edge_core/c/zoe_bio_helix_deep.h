/*
 * Nuclide Research ||| - Cycle 29: Deep Multi-Layer Waddington Bio-Helix C99 AVX-512 Engine
 *
 * Freestanding ISO C99 + AVX-512F/AVX2/SSE4.2 compiler runtime for Theorem B53, B54, B57:
 *   - Executes real PyTorch-trained L-layer Cayley-orthogonal mixed-radix Bio-Helix adapters
 *     loaded from Castagnoli CRC-32C sealed .zbh29 binary packs (0.0 external dependencies).
 *   - Supports arbitrary mixed-radix model dimensions (d=896 (8,8,14), d=1536 (8,8,8,3),
 *     d=4096 (8,8,8,8), d=64 (8,8)) with Hill n_H=3 gating, Divisive Lateral Inhibition,
 *     multi-depth tap fusion, single-exon knockout (Q4 -> Q3), and live Theorem B53
 *     non-expansive norm monitoring (||h_out||_2 / ||h_in||_2 <= 1.0).
 *
 * Constitutional Invariants:
 *   advisory_only=1, clinical_action_authorized=0, cure_claim=0,
 *   wet_lab_validation_required=1, sentience_claimed=0,
 *   zoe_clone_claimed=0, l5_agi_qualified=0.
 * Axiom: measurement != evidence != belief update != action
 */
#ifndef ZOE_BIO_HELIX_DEEP_H
#define ZOE_BIO_HELIX_DEEP_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZOE_BHD_MAGIC          "ZBH29PK1"
#define ZOE_BHD_VERSION        1u
#define ZOE_BHD_MAX_STAGES     8u
#define ZOE_BHD_MAX_HELPERS    16u
#define ZOE_BHD_MAX_LAYERS     32u
#define ZOE_BHD_BTILE          16u
#define ZOE_BHD_MAX_THREADS    16u

typedef struct zoe_bhd_scratch {
    float   *h;       /* [d_model * ZOE_BHD_BTILE], 64B-aligned */
    float   *a;       /* [d_model * ZOE_BHD_BTILE], 64B-aligned */
    float   *b;       /* [d_model * ZOE_BHD_BTILE], 64B-aligned */
    float   *deltas;  /* [num_helpers * d_model * ZOE_BHD_BTILE], 64B-aligned */
    float   *normed;  /* [num_helpers * d_model * ZOE_BHD_BTILE], 64B-aligned */
    float   *tap_buf; /* [d_model * ZOE_BHD_BTILE], 64B-aligned */
    uint32_t d_model;
    uint32_t num_helpers;
    uint32_t tile_cap;
    uint8_t  _pad[52];
} zoe_bhd_scratch_t;

typedef struct zoe_bhd_layer {
    float  gamma_eff[ZOE_BHD_MAX_HELPERS];
    float *gate_weight; /* [num_helpers * d_model] */
    float *gate_bias;   /* [num_helpers] */
    /* helper_stages[a * num_stages + s] -> float[(d_model / r_s) * r_s * r_s] */
    float **helper_stages;
} zoe_bhd_layer_t;

typedef struct zoe_bhd_model {
    uint32_t d_model;
    uint32_t num_layers;
    uint32_t num_helpers;
    uint32_t num_stages;
    uint32_t radices[ZOE_BHD_MAX_STAGES];
    uint32_t n_samples;
    uint32_t has_taps;
    uint32_t payload_crc32c;
    float    alpha_inh;
    float    hill_k;
    float    gamma_max;
    float    tap_scale;
    float   *tap_alpha;          /* [num_layers - 1] */
    zoe_bhd_layer_t *layers;     /* [num_layers] */
    /* Optional embedded verification tensors from .zbh29 pack */
    float   *sample_inputs;      /* [n_samples * d_model] */
    float  **sample_taps;        /* [num_layers - 1][n_samples * d_model] */
    float   *sample_outputs;     /* [n_samples * d_model] */
    float   *sample_ko0_outputs; /* [n_samples * d_model] */
    /* Scratch buffers allocated once for zero-malloc forward pass */
    float   *scratch_h;          /* [d_model] */
    float   *scratch_a;          /* [d_model] */
    float   *scratch_b;          /* [d_model] */
    float   *scratch_deltas;     /* [num_helpers * d_model] */
    float   *scratch_normed;     /* [num_helpers * d_model] */
} zoe_bhd_model_t;

typedef struct zoe_bhd_eval_report {
    double   max_abs_err;
    double   rel_l2_err;
    double   ko0_max_abs_err;
    double   max_layer_norm_ratio;
    double   ko0_max_layer_norm_ratio;
    double   bench_elapsed_sec;
    double   us_per_token;
    double   tokens_per_sec;
    double   physical_gflops;
    uint64_t total_tokens;
    uint32_t output_crc32c;
    uint32_t ko0_crc32c;
    int      tamper_rejected_ok;
    int      b53_non_expansive_ok;
    int      parity_ok;
    int      passed;
} zoe_bhd_eval_report_t;

uint32_t    zoe_bhd_crc32c(uint32_t init, const void *data, size_t len);
const char *zoe_bhd_isa_backend_name(void);
const char *zoe_bhd_crc_backend_name(void);

int  zoe_bhd_load_pack_bytes(zoe_bhd_model_t *m, const uint8_t *buf, size_t len);
int  zoe_bhd_load_pack_file(zoe_bhd_model_t *m, const char *path);
void zoe_bhd_free(zoe_bhd_model_t *m);

int  zoe_bhd_scratch_alloc(zoe_bhd_scratch_t *s, uint32_t d_model, uint32_t num_helpers);
void zoe_bhd_scratch_free(zoe_bhd_scratch_t *s);

/* Forward pass for one token vector x[d_model] with optional depth taps[num_layers-1][d_model].
 * Pass knockout_idx < 0 for full Q4 quaternary execution, or 0..num_helpers-1 for Q3 knockout. */
int zoe_bhd_forward_one(
    zoe_bhd_model_t *m,
    const float *x,
    const float *const *taps,
    int knockout_idx,
    float *out,
    double *out_max_layer_norm_ratio
);

/* Thread-safe batched forward pass across batch_size tokens using per-thread 64B-aligned scratch.
 * taps_batch[t] points to [batch_size * d_model] for t in 0..num_layers-2 (or NULL if no taps). */
int zoe_bhd_forward_batch(
    const zoe_bhd_model_t *m,
    const float *x_batch,
    const float *const *taps_batch,
    uint32_t batch_size,
    int knockout_idx,
    uint32_t num_threads,
    float *out_batch,
    double *out_max_layer_norm_ratio
);

/* Verify parity against embedded PyTorch reference tensors, test 1-byte tamper rejection, and benchmark. */
int zoe_bhd_verify_and_bench_pack(
    const char *path,
    uint32_t bench_iters,
    zoe_bhd_model_t *out_meta,
    zoe_bhd_eval_report_t *out_rep
);

/* Multi-threaded persistent-pool parity & benchmark with scratch allocated once outside timed loop. */
int zoe_bhd_verify_and_bench_pack_mt(
    const char *path,
    uint32_t bench_iters,
    uint32_t num_threads,
    zoe_bhd_model_t *out_meta,
    zoe_bhd_eval_report_t *out_rep
);

#ifdef __cplusplus
}
#endif

#endif /* ZOE_BIO_HELIX_DEEP_H */
