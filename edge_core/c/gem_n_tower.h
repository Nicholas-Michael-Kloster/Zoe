/*
 * Nuclide Research ||| - GEM-N Freestanding Zero-Libc C99 Recursive Tower Hypervisor
 *
 * Unites Presentation Team (visual OBJECT[]/VDI state), Operational Metacognition &
 * Accessible Volume (A_tau, Phi_4, K_band, Capped-Tsallis p*), and nested AES + VDI
 * hypervisor seams across arbitrary bounded depth N (1..GEM_N_MAX_DEPTH):
 *
 *   L0: Core-47 / VDI / GPU bare-metal substrate
 *   L1: GEM Workbench <-> Rome OS dual host OS
 *   L2: Creative Intelligence Computer [PT + OM + A_tau + AI]
 *   L3+: Reflective Meta-Supervisor Computers observing L_{k-1} through pre(state)
 *
 * Four Formal Invariants Enforced in Silicon-Down C99:
 *   1. Halbwachs pre(state) Causality Barrier:
 *        Level k+1 at tick t reads ONLY pre_snap[k] (tick t-1). Attempting to read
 *        same-tick neighbor state fails with GEM_N_ERR_CAUSAL_CYCLE (-4).
 *   2. 0-Token Sub-Clocked Wakeup:
 *        Level k+1 AI stays asleep (0 tokens) unless Level k raises an epistemic,
 *        bandpass, F16 echo, FEPIA, or taint alarm through 16-byte AES IPC.
 *   3. Cross-Family Diversity & FEPIA Vector Portal:
 *        Detects Counterexample F16 (same-family recursion) at 0 tokens, and detects
 *        nested raster sub-pixel ambiguity (2 * H_k * r_TV <= 32768) switching
 *        automatically to lossless .GEM VDI vector portal mode.
 *   4. Automatic Fixed-Point Halting Law (d*):
 *        Halts deeper recursion at the first depth d* where marginal bandpass gain
 *        |K_band(k) - K_band(k-1)| <= eps or Lyapunov energy V_k stops descending.
 *
 * Hard Guarantees:
 *   - Strict Freestanding C99: 0 malloc, 0 libc (nm -u == 0), 0 bss, 0 FPU.
 *   - Direct 4-backend VDI Droste renderer via canonical gem_vdi_pb_t callback.
 *
 * Constitutional Invariants (bitmask 0x09):
 *   advisory_only=1, clinical_action_authorized=0, cure_claim=0,
 *   wet_lab_validation_required=1, sentience_claimed=0,
 *   zoe_clone_claimed=0, l5_agi_qualified=0.
 * Axiom: measurement != evidence != belief update != action
 */
#ifndef NUCLIDE_GEM_N_TOWER_H
#define NUCLIDE_GEM_N_TOWER_H

#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "gem_vdi.h"

#ifdef __cplusplus
extern "C" {
#endif

#define GEM_N_MAGIC                 0x47454D4Eu /* "GEMN" */
#define GEM_N_ABI_VERSION           0x01000000u /* v1.0.0 */
#define GEM_N_CONSTITUTIONAL_MASK   0x09u       /* advisory_only=1, wet_lab_validation_required=1 */

#define GEM_N_MAX_DEPTH             8u
#define GEM_N_MAX_CANDS             32u
#define GEM_N_LABEL_MAX             24u
#define GEM_N_Q15_ONE               32768u
#define GEM_N_NDC_MAX               32767u
#define GEM_N_STACK_SAFE_VERTS      93u         /* GSX p.5-2: 4*93 + 128 == 500 B */

/* Status return codes */
typedef enum gem_n_status {
    GEM_N_OK               =  0,
    GEM_N_ERR_INVAL        = -1,
    GEM_N_ERR_DEPTH        = -2,
    GEM_N_ERR_BOUNDS       = -3,
    GEM_N_ERR_CAUSAL_CYCLE = -4
} gem_n_status_t;

/* Canonical depth roles */
typedef enum gem_n_layer_kind {
    GEM_N_KIND_SILICON_CORE47  = 0,
    GEM_N_KIND_HOST_GEM_ROME   = 1,
    GEM_N_KIND_CREATIVE_PT     = 2,
    GEM_N_KIND_META_SUPERVISOR = 3
} gem_n_layer_kind_t;

/* Creative Intelligence closed-loop mode */
typedef enum gem_n_creative_mode {
    GEM_N_MODE_DIVERGE         = 0,
    GEM_N_MODE_CRYSTALLIZE     = 1,
    GEM_N_MODE_ABSTAIN_WIDEN   = 2
} gem_n_creative_mode_t;

/* Advisory gate verdicts */
typedef enum gem_n_verdict {
    GEM_N_VERDICT_SLEEP_CALM   = 0,
    GEM_N_VERDICT_COMMIT       = 1,
    GEM_N_VERDICT_DIVERGE      = 2,
    GEM_N_VERDICT_ESCALATE     = 3,
    GEM_N_VERDICT_ABSTAIN_WIDE = 4,
    GEM_N_VERDICT_HALT_FIXEDPT = 5
} gem_n_verdict_t;

/* 16-byte GEM AES Inter-Layer IPC Opcodes (0x5810..0x5814) */
#define GEM_N_IPC_NONE              0x0000u
#define GEM_N_IPC_WAKE_PARENT       0x5810u
#define GEM_N_IPC_POLICY_DOWN       0x5811u
#define GEM_N_IPC_ECHO_F16_STOP     0x5812u
#define GEM_N_IPC_FEPIA_PORTAL      0x5813u
#define GEM_N_IPC_FIXED_POINT       0x5814u

/* Diagnostic & Halbwachs Observer Flags */
#define GEM_N_FLAG_UNJUST_NARROW    (1u << 0)
#define GEM_N_FLAG_PHI4_DROP        (1u << 1)
#define GEM_N_FLAG_BANDPASS_COLLAPSE (1u << 2)
#define GEM_N_FLAG_ECHO_CHAMBER_F16 (1u << 3)
#define GEM_N_FLAG_SUBPIXEL_FEPIA   (1u << 4)
#define GEM_N_FLAG_DISAGREE_HIGH    (1u << 5)
#define GEM_N_FLAG_FIXED_POINT_HALT (1u << 6)
#define GEM_N_FLAG_TAINT_CONTAINED  (1u << 7)
#define GEM_N_FLAG_CLICHE_MONOPOLY  (1u << 8)
#define GEM_N_FLAG_STACK_CLAMPED    (1u << 9)

/* Canonical VDIPB dispatcher callback (matches gem_vdi_dispatch; keeps nm -u == 0) */
typedef int32_t (*gem_n_vdi_dispatch_fn)(void *vdi_ctx, gem_vdi_pb_t *pb);

/* Snapshot committed across Halbwachs pre(state) barrier at tick boundaries */
typedef struct gem_n_cell_snap {
    uint32_t tick_id;
    uint32_t n_cands;
    uint16_t probs_q15[GEM_N_MAX_CANDS];
    uint16_t a_tau_min;
    uint16_t a_tau_max;
    int32_t  delta_a_tau;
    uint16_t m2_sqrt_q15;
    uint16_t phi4_q15;
    uint16_t k_band_q15;
    uint16_t r_tv_q15;
    uint16_t top1_q15;
    uint16_t top2_q15;
    uint16_t brier_vs_child_q15;
    uint16_t lyapunov_v_q15;
    uint16_t delta_k_band_q15;
    uint32_t flags;
    uint8_t  verdict;
    uint8_t  creative_mode;
    uint8_t  vdi_portal_mode;
    uint8_t  ai_awake;
} gem_n_cell_snap_t;

/* Per-depth AES + VDI + Operational Metacognition Cell C_k */
typedef struct gem_n_cell {
    uint8_t  depth;
    uint8_t  kind;
    uint8_t  family_id;           /* 0=C99/silicon, 1=Qwen, 2=Gemma, 3=Granite, 4=Ministral... */
    uint8_t  sister_id;           /* 0..8 canonical 9-Sister index */
    char     label[GEM_N_LABEL_MAX];

    /* Nested AES GRECT viewport inside parent workstation */
    int16_t  win_rect[4];         /* x0, y0, x1, y1 */
    uint16_t tau_min_q15;
    uint16_t tau_max_q15;
    uint16_t phi4_commit_q15;
    uint16_t trust_floor_q15;

    /* Temporal Halbwachs buffers: curr (tick t) vs pre (tick t-1) */
    gem_n_cell_snap_t curr;
    gem_n_cell_snap_t pre;
    uint8_t  has_pre;
    uint8_t  curr_dirty;
    uint8_t  reserved[2];

    /* 0-token wakeup & sleep accounting */
    uint32_t ai_wake_count;
    uint32_t ai_sleep_ticks;
    uint32_t f16_echo_hits;
    uint32_t fepia_portal_hits;

    /* 16-byte GEM AES IPC channels across seam B_k */
    uint16_t ipc_up[8];
    uint16_t ipc_down[8];
} gem_n_cell_t;

/* Full caller-owned GEM-N Recursive Tower State (zero heap, zero global mutable state) */
typedef struct gem_n_tower {
    uint32_t magic;
    uint32_t abi_version;
    uint32_t constitutional_mask;

    uint8_t  depth_count;         /* Active levels N in 1..GEM_N_MAX_DEPTH */
    uint8_t  fixed_point_depth;   /* Computed halting depth d* in 0..N-1 */
    uint8_t  fixed_point_reached; /* 1 when marginal gain <= eps or Lyapunov stalled */
    uint8_t  obs_never_causal_loop; /* Past-time Halbwachs invariant (1 = intact) */

    uint16_t display_w_px;
    uint16_t display_h_px;
    uint16_t fixed_point_eps_q15; /* Stopping tolerance eps in Q0.15 */
    uint16_t disagree_alarm_q15;  /* Cross-layer Brier disagreement alarm threshold */

    uint32_t tick;
    uint32_t causal_reject_count;
    uint32_t total_ai_wakeups;
    uint32_t total_zero_token_sleeps;

    gem_n_cell_t cells[GEM_N_MAX_DEPTH];
} gem_n_tower_t;

/* Summary report emitted after each synchronous tower tick */
typedef struct gem_n_tick_summary {
    uint32_t tick;
    uint8_t  depth_count;
    uint8_t  fixed_point_depth;
    uint8_t  fixed_point_reached;
    uint8_t  obs_never_causal_loop;
    uint8_t  awake_mask;          /* Bit k = 1 iff depth k woke AI on this tick */
    uint8_t  f16_echo_mask;       /* Bit k = 1 iff depth k violated cross-family F16 */
    uint8_t  fepia_portal_mask;   /* Bit k = 1 iff depth k crossed sub-pixel FEPIA floor */
    uint8_t  taint_mask;          /* Bit k = 1 iff depth k contained taint */
    uint16_t tower_lyapunov_q15;  /* Aggregate tower Lyapunov energy */
    uint16_t max_disagree_q15;    /* Max inter-layer Brier disagreement */
    uint32_t causal_reject_count;
    uint32_t total_ai_wakeups;
    uint32_t total_zero_token_sleeps;
} gem_n_tick_summary_t;

/* ABI & Metadata */
uint32_t gem_n_abi_version(void);
uint32_t gem_n_constitutional_mask(void);
size_t   gem_n_tower_size(void);

/* Zero-FPU Q0.15 Capped-Tsallis (alpha=2) Exact Water-Filling Projection */
int32_t  gem_n_capped_tsallis_q15(const uint16_t *scores_q15,
                                  uint32_t n_cands,
                                  uint16_t tau_max_q15,
                                  uint16_t *out_p_q15);

/* Tower Lifecycle & Depth Configuration */
int32_t  gem_n_tower_init(gem_n_tower_t *t,
                          uint8_t depth_count,
                          uint16_t display_w_px,
                          uint16_t display_h_px,
                          uint16_t fixed_point_eps_q15);

int32_t  gem_n_tower_config_cell(gem_n_tower_t *t,
                                 uint8_t depth,
                                 uint8_t kind,
                                 uint8_t family_id,
                                 uint8_t sister_id,
                                 const char *label,
                                 uint16_t tau_min_q15,
                                 uint16_t tau_max_q15,
                                 uint16_t phi4_commit_q15);

/* Halbwachs pre(state) Causal Barrier Reader (rejects same-tick neighbor reads) */
int32_t  gem_n_tower_read_neighbor_safe(gem_n_tower_t *t,
                                        uint8_t reader_depth,
                                        uint8_t target_depth,
                                        uint8_t request_current_tick,
                                        gem_n_cell_snap_t *out_snap);

/* Step a Single Depth Cell C_k (writes curr only; reads neighbor pre only) */
int32_t  gem_n_tower_step_cell(gem_n_tower_t *t,
                               uint8_t depth,
                               const uint16_t *probs_q15,
                               uint32_t n_cands,
                               uint16_t transition_trust_q15,
                               uint8_t taint_detected,
                               uint8_t creative_mode_req,
                               gem_n_cell_snap_t *out_snap);

/* Commit Tick Barrier: curr -> pre across all depths, compute fixed point d* */
int32_t  gem_n_tower_commit_tick(gem_n_tower_t *t,
                                 gem_n_tick_summary_t *out_summary);

/* Direct Canonical VDIPB 4-Backend Droste Tower Renderer (Screen/Mono/.GEM/SVG) */
int32_t  gem_n_tower_render_vdi(void *vdi_ctx,
                                gem_n_vdi_dispatch_fn dispatch,
                                int16_t handle,
                                const gem_n_tower_t *t,
                                const int16_t rect_xy[4],
                                uint8_t monochrome_hatch_mode);

#ifdef __cplusplus
}
#endif

#endif /* NUCLIDE_GEM_N_TOWER_H */
