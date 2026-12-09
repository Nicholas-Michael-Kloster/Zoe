/* Nuclide Research - Zero-Heap C99 Bare-Metal Edge Core (EQ-01, EQ-06, EQ-08, EQ-09, EQ-12).
 *
 * Exports deterministic IEEE-754 C ABI entrypoints for Python ctypes (`edge_ffi.py`)
 * and embedded/AUTOCON targets with < 1e-12 cross-language parity.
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

#define AUTOCON_MAX_SCORES 8192
#define AUTOCON_MAX_SESSIONS 512

typedef enum {
    ZOE_LENS_UNIFORM  = 0,
    ZOE_LENS_EARLY    = 1,
    ZOE_LENS_LUXURY   = 2,
    ZOE_LENS_LATE     = 3,
    ZOE_LENS_BANDPASS = 4
} zoe_edge_lens_t;

/* Compensated summation (Neumaier-Shewchuk style) over double array. */
double zoe_fsum_f64(const double *vals, size_t n);

/* W. J. Cody rational Chebyshev erf(x) in double precision (< 1e-15 accuracy). */
double zoe_erf_f64(double x);

/* EQ-01: Strict Accessible Volume A_tau(p) = |{i : p[i] > tau}|. */
int32_t zoe_accessible_volume_f64(const double *probs, size_t n, double tau);

/* EQ-08: GAM-1 Bare-Metal Edge Core Lens phi_edge(t) in [0, 1]. */
double zoe_edge_lens_f64(double t, int32_t lens_id);

/* EQ-06 + THM-12: Exact sorted-knot Kloster functional Q_knot(phi_lens; p).
 * Returns -1.0 on invalid arguments (n == 0 or n > AUTOCON_MAX_SCORES).
 */
double zoe_kloster_knot_f64(const double *probs, size_t n, int32_t lens_id);

/* EQ-09: Closed-form Capped-Tsallis Bandpass KKT water-filling solver p*(x).
 * Zero dynamic heap allocation (stack bounded by AUTOCON_MAX_SCORES).
 * Returns 0 on success, non-zero on invalid input.
 */
int32_t zoe_solve_bandpass_kkt_f64(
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
 * Enforces hard MTC <= 0 => G_safety = 0.0 (trip hazard cannot be masked by speed).
 */
double zoe_gam1_safety_score_f64(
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

#ifdef __cplusplus
}
#endif

#endif /* ZOE_EDGE_H */
