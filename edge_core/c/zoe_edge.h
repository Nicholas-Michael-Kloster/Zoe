/* Nuclide Research - Zero-Heap C99 Scalar Companion Edge Core (EQ-01, EQ-06, EQ-08, EQ-09, EQ-12).
 *
 * Namespaced under `zoe_scalar_*` so it can be included and linked side-by-side
 * with the canonical 12-symbol `zoe_edge_core.h` / `libzoe_edge.so` C ABI with
 * zero header or linker symbol collisions (G-06).
 *
 * Constitutional Invariant:
 *     measurement != evidence != belief update != action
 *     advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
 */

#ifndef ZOE_EDGE_H
#define ZOE_EDGE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#ifndef AUTOCON_MAX_SCORES
#define AUTOCON_MAX_SCORES 8192u
#endif
#ifndef AUTOCON_MAX_SESSIONS
#define AUTOCON_MAX_SESSIONS 512u
#endif

typedef enum {
    ZOE_SCALAR_LENS_UNIFORM  = 0,
    ZOE_SCALAR_LENS_EARLY    = 1,
    ZOE_SCALAR_LENS_LUXURY   = 2,
    ZOE_SCALAR_LENS_LATE     = 3,
    ZOE_SCALAR_LENS_BANDPASS = 4
} zoe_scalar_lens_t;

/* Compensated summation (Neumaier-Shewchuk style) over double array. */
double zoe_scalar_fsum_f64(const double *vals, size_t n);

/* W. J. Cody rational Chebyshev erf(x) in double precision (< 1e-15 accuracy). */
double zoe_scalar_erf_f64(double x);

/* EQ-01: Strict Accessible Volume A_tau(p) = |{i : p[i] > tau}|. */
int32_t zoe_scalar_accessible_volume_f64(const double *probs, size_t n, double tau);

/* EQ-08: GAM-1 Bare-Metal Edge Core Lens phi_edge(t) in [0, 1] (analytic erf antideriv). */
double zoe_scalar_edge_lens_f64(double t, int32_t lens_id);

/* EQ-06 + THM-12: Exact sorted-knot Kloster functional Q_knot(phi_lens; p).
 * Returns -1.0 on invalid arguments (n == 0 or n > AUTOCON_MAX_SCORES).
 */
double zoe_scalar_kloster_knot_f64(const double *probs, size_t n, int32_t lens_id);

/* EQ-09: Closed-form Capped-Tsallis Bandpass KKT water-filling solver p*(x).
 * Zero dynamic heap allocation (stack bounded by AUTOCON_MAX_SCORES).
 * Returns 0 on success, negative error code on invalid/infeasible input.
 */
int32_t zoe_scalar_solve_bandpass_kkt_f64(
    const double *q_scores,
    size_t n,
    double alpha,
    double lam,
    double tau_max,
    double *out_probs,
    double *out_mu_star,
    double *out_kkt_residual
);

/* EQ-12: GAM-1 Non-Compensatory Whole-Body Rehabilitation Safety Score.
 * Enforces hard MTC <= 0 => G_safety = 0.0 and |torque_nm| >= torque_limit_nm => 0.80x.
 */
double zoe_scalar_gam1_safety_score_f64(
    double q_seg,
    double succ,
    double elapsed_t,
    double t_ref,
    double c_cf,
    double mtc_m,
    int32_t joint_violation,
    int32_t major_instability,
    double torque_nm,
    double torque_limit_nm,
    double *out_g_safety
);

/* Opt-in legacy aliases only when zoe_edge_core.h is NOT also included. */
#if !defined(ZOE_EDGE_CORE_H) && defined(ZOE_EDGE_LEGACY_ALIASES)
#define zoe_fsum_f64                zoe_scalar_fsum_f64
#define zoe_erf_f64                 zoe_scalar_erf_f64
#define zoe_accessible_volume_f64   zoe_scalar_accessible_volume_f64
#define zoe_edge_lens_f64           zoe_scalar_edge_lens_f64
#define zoe_kloster_knot_f64        zoe_scalar_kloster_knot_f64
#define zoe_solve_bandpass_kkt_f64  zoe_scalar_solve_bandpass_kkt_f64
#define zoe_gam1_safety_score_f64   zoe_scalar_gam1_safety_score_f64
#endif

#ifdef __cplusplus
}
#endif

#endif /* ZOE_EDGE_H */
