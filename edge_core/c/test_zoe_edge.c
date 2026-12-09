/* Nuclide Research - 41-Check C99 Bare-Metal Scalar Companion & Co-Link Test Suite (G-06). */

#include "zoe_edge.h"
#include "zoe_edge_core.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond, name) do { \
    if (cond) { \
        ++g_pass; \
    } else { \
        ++g_fail; \
        fprintf(stderr, "[FAIL] %s (line %d)\n", (name), __LINE__); \
    } \
} while (0)

int main(void) {
    /* 1-6: Cody Chebyshev erf_f64 parity against libc erf across all 3 branches */
    const double erf_pts[6] = {0.0, 0.25, -0.45, 1.5, -3.2, 5.5};
    for (int i = 0; i < 6; ++i) {
        double cody = zoe_scalar_erf_f64(erf_pts[i]);
        double ref = erf(erf_pts[i]);
        CHECK(fabs(cody - ref) < 1e-13, "cody_erf_f64_parity");
    }

    /* 7-10: Compensated summation zoe_scalar_fsum_f64 */
    double ill[4] = {1.0, 1e16, 1.0, -1e16};
    CHECK(fabs(zoe_scalar_fsum_f64(ill, 4) - 2.0) < 1e-12, "fsum_cancellation");
    CHECK(zoe_scalar_fsum_f64(NULL, 0) == 0.0, "fsum_null");
    double uni[5] = {0.2, 0.2, 0.2, 0.2, 0.2};
    CHECK(fabs(zoe_scalar_fsum_f64(uni, 5) - 1.0) < 1e-15, "fsum_unit");
    double tiny[3] = {0.1, 0.2, 0.3};
    CHECK(fabs(zoe_scalar_fsum_f64(tiny, 3) - 0.6) < 1e-15, "fsum_small");

    /* 11-15: EQ-01 strict Accessible Volume A_tau */
    double p_test[6] = {0.40, 0.25, 0.15, 0.10, 0.05, 0.05};
    CHECK(zoe_scalar_accessible_volume_f64(p_test, 6, 0.05) == 4, "a_tau_strict_gt");
    CHECK(zoe_scalar_accessible_volume_f64(p_test, 6, 0.10) == 3, "a_tau_strict_010");
    CHECK(zoe_scalar_accessible_volume_f64(p_test, 6, 0.50) == 0, "a_tau_zero");
    CHECK(zoe_scalar_accessible_volume_f64(p_test, 6, 0.0) == 6, "a_tau_support");
    CHECK(zoe_scalar_accessible_volume_f64(p_test, 6, -0.1) == -1, "a_tau_invalid_tau");

    /* 16-25: EQ-08 All 5 GAM-1 edge lenses endpoints & monotonicity */
    for (int lens = 0; lens < 5; ++lens) {
        double v0 = zoe_scalar_edge_lens_f64(0.0, lens);
        double v1 = zoe_scalar_edge_lens_f64(1.0, lens);
        CHECK(fabs(v0) < 1e-15 && fabs(v1 - 1.0) < 1e-15, "edge_lens_endpoints");
        double prev = v0;
        int mono = 1;
        for (int k = 1; k <= 20; ++k) {
            double cur = zoe_scalar_edge_lens_f64((double)k / 20.0, lens);
            if (cur + 1e-15 < prev) mono = 0;
            prev = cur;
        }
        CHECK(mono, "edge_lens_monotone");
    }

    /* 26-30: EQ-06 + THM-12 Sorted-knot quadrature equals direct sum across all 5 lenses */
    double p_unsorted[5] = {0.10, 0.60, 0.05, 0.20, 0.05};
    for (int lens = 0; lens < 5; ++lens) {
        double q_knot = zoe_scalar_kloster_knot_f64(p_unsorted, 5, lens);
        double direct_terms[5];
        for (int i = 0; i < 5; ++i) {
            direct_terms[i] = zoe_scalar_edge_lens_f64(p_unsorted[i], lens);
        }
        double direct = zoe_scalar_fsum_f64(direct_terms, 5);
        CHECK(fabs(q_knot - direct) < 1e-14, "sorted_knot_equals_direct");
    }

    /* 31-35: EQ-09 Bandpass KKT solver sum == 1, cap respected, tau_max == 1.0 & infeasible checks */
    double scores[6] = {2.5, 2.2, 1.4, 0.5, -1.0, -3.5};
    double p_star[6];
    double mu_star = 0.0;
    double kkt_res = 1.0;
    int32_t rc = zoe_scalar_solve_bandpass_kkt_f64(scores, 6, 1.5, 0.8, 0.35, p_star, &mu_star, &kkt_res);
    CHECK(rc == 0 && fabs(zoe_scalar_fsum_f64(p_star, 6) - 1.0) < 1e-12, "kkt_unit_simplex");
    int cap_ok = 1;
    for (int i = 0; i < 6; ++i) {
        if (p_star[i] < 0.0 || p_star[i] > 0.35 + 1e-14) cap_ok = 0;
    }
    CHECK(cap_ok, "kkt_box_cap_respected");
    CHECK(kkt_res < 1e-12, "kkt_stationarity_residual");

    double q_peak[3] = {100.0, 0.0, 0.0};
    double p_peak[3];
    double mu_peak = 0.0;
    double res_peak = 99.0;
    CHECK(
        zoe_scalar_solve_bandpass_kkt_f64(q_peak, 3, 2.0, 1.0, 1.0, p_peak, &mu_peak, &res_peak) == 0
            && fabs(p_peak[0] - 1.0) < 1e-12
            && res_peak < 1e-12,
        "kkt_tau_max_one_peaked_residual"
    );

    double q_inf[4] = {1.0, 2.0, 3.0, 4.0};
    double p_inf[4];
    CHECK(
        zoe_scalar_solve_bandpass_kkt_f64(q_inf, 4, 2.0, 1.0, 0.1, p_inf, &mu_peak, &res_peak) == -5,
        "kkt_infeasible_cap_error"
    );

    /* 36-41: EQ-12 GAM-1 non-compensatory safety multiplier & co-linked core parity */
    double gs = 1.0;
    double sc_trip = zoe_scalar_gam1_safety_score_f64(0.95, 1.0, 2.0, 5.0, 0.95, 0.0, 0, 0, 20.0, 60.0, &gs);
    CHECK(sc_trip == 0.0 && gs == 0.0, "gam1_mtc_zero_hard_stop");
    double sc_clean = zoe_scalar_gam1_safety_score_f64(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, 0, 0, 30.0, 60.0, &gs);
    CHECK(fabs(gs - 1.0) < 1e-15 && fabs(sc_clean - 0.91) < 1e-12, "gam1_clean_score");
    double sc_sat = zoe_scalar_gam1_safety_score_f64(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, 1, 0, 65.0, 60.0, &gs);
    CHECK(fabs(gs - 0.20) < 1e-15 && fabs(sc_sat - 0.91 * 0.20) < 1e-12, "gam1_joint_plus_torque_sat");
    (void)zoe_scalar_gam1_safety_score_f64(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, 0, 0, 60.0, 60.0, &gs);
    CHECK(fabs(gs - 0.80) < 1e-15, "gam1_exact_torque_limit");
    (void)zoe_scalar_gam1_safety_score_f64(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, 0, 0, -80.0, 60.0, &gs);
    CHECK(fabs(gs - 0.80) < 1e-15, "gam1_reverse_torque_limit");

    /* Co-link check against canonical zoe_edge_core.c */
    zoe_gam1_input_t core_in = {0.9, 0.9, 0.9, 0.9, 1.0, 4.0, 5.0, 0.80, 0.03, 0, 0, -80.0, 60.0, 0.5};
    zoe_gam1_output_t core_out;
    double core_sc = zoe_gam1_safety_score_f64(&core_in, &core_out);
    CHECK(fabs(core_out.g_safety - 0.80) < 1e-15 && fabs(core_sc - 0.91 * 0.80) < 1e-12, "colink_core_reverse_torque_parity");

    printf("zoe_edge C99 suite: %d/%d PASS (%d failed)\n", g_pass, g_pass + g_fail, g_fail);
    return (g_fail == 0) ? 0 : 1;
}
