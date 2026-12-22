/*
 * 36-Test Deterministic C99 Suite for Zoe Bare-Metal Edge Core.
 * Compile with -O2 -Wall -Wextra -Werror (and -fsanitize=address,undefined).
 */

#include "zoe_edge_core.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(name, cond) do { \
    if (cond) { \
        ++g_pass; \
    } else { \
        ++g_fail; \
        fprintf(stderr, "[FAIL] %s (line %d)\n", (name), __LINE__); \
    } \
} while (0)

int main(void) {
    /* 1-3: Constitutional & AUTOCON constants */
    CHECK("const_flags", ZOE_OPERATIONAL_METACOGNITION_VERIFIED == 1 && ZOE_ADVISORY_ONLY == 1 && ZOE_CLINICAL_ACTION_AUTHORIZED == 0);
    CHECK("const_non_claims", ZOE_CURE_CLAIM == 0 && ZOE_WET_LAB_VALIDATION_REQUIRED == 1 && ZOE_SENTIENCE_CLAIMED == 0 && ZOE_CLONE_CLAIMED == 0 && ZOE_L5_AGI_QUALIFIED == 0);
    CHECK("autocon_limits", AUTOCON_MAX_SCORES == 8192u && AUTOCON_MAX_SESSIONS == 512u);

    /* 4-6: Shewchuk fsum cancellation resistance */
    double cancel[4] = {1.0, 1e100, 1.0, -1e100};
    CHECK("fsum_cancellation", fabs(zoe_fsum_f64(cancel, 4) - 2.0) < 1e-15);
    double tenths[10] = {0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1};
    CHECK("fsum_tenths", fabs(zoe_fsum_f64(tenths, 10) - 1.0) < 1e-15);
    CHECK("fsum_empty", zoe_fsum_f64(NULL, 0) == 0.0);

    /* 7-11: Cody erf_f64 parity with C99 math.h erf across all 3 regions */
    CHECK("erf_zero", zoe_erf_f64(0.0) == 0.0);
    CHECK("erf_region1", fabs(zoe_erf_f64(0.35) - erf(0.35)) < 1e-14);
    CHECK("erf_region2", fabs(zoe_erf_f64(1.75) - erf(1.75)) < 1e-14);
    CHECK("erf_region3", fabs(zoe_erf_f64(5.25) - erf(5.25)) < 1e-14);
    CHECK("erf_antisym", fabs(zoe_erf_f64(-2.1) + zoe_erf_f64(2.1)) < 1e-15);

    /* 12-16: Accessible Volume strict inequality, normalized, adaptive, invalid */
    double p_strict[5] = {0.50, 0.25, 0.15, 0.05, 0.05};
    CHECK("av_strict_excl", zoe_accessible_volume_f64(p_strict, 5, 0.05) == 3);
    CHECK("av_strict_half", zoe_accessible_volume_f64(p_strict, 5, 0.50) == 0);
    CHECK("av_norm", fabs(zoe_normalized_accessible_volume_f64(p_strict, 5, 0.05) - 0.6) < 1e-15);
    CHECK("av_adaptive", zoe_adaptive_accessible_volume_f64(p_strict, 5, 0.4, 0.10) == 2); /* max(0.10, 0.20)=0.20 => 0.50, 0.25 */
    CHECK("av_invalid_tau", zoe_accessible_volume_f64(p_strict, 5, 1.0) == -1);

    /* 17-22: All 5 GAM-1 edge lenses boundary & monotonicity */
    CHECK("lens_uniform", fabs(zoe_edge_lens_f64(0.37, ZOE_LENS_UNIFORM) - 0.37) < 1e-15);
    CHECK("lens_early_bounds", zoe_edge_lens_f64(0.0, ZOE_LENS_EARLY_NORMAL) == 0.0 && fabs(zoe_edge_lens_f64(1.0, ZOE_LENS_EARLY_NORMAL) - 1.0) < 1e-14);
    CHECK("lens_luxury_zero_below_half", zoe_edge_lens_f64(0.50, ZOE_LENS_LUXURY_HIGH_BAR) == 0.0 && fabs(zoe_edge_lens_f64(1.0, ZOE_LENS_LUXURY_HIGH_BAR) - 1.0) < 1e-15);
    CHECK("lens_luxury_mid", fabs(zoe_edge_lens_f64(0.75, ZOE_LENS_LUXURY_HIGH_BAR) - pow(0.5, 2.75)) < 1e-15);
    CHECK("lens_late_bounds", zoe_edge_lens_f64(0.0, ZOE_LENS_LATE_NORMAL) == 0.0 && fabs(zoe_edge_lens_f64(1.0, ZOE_LENS_LATE_NORMAL) - 1.0) < 1e-14);
    CHECK("lens_bandpass_plateaus", zoe_edge_lens_f64(0.55, ZOE_LENS_BANDPASS_SMOOTHSTEP) == 0.0 && fabs(zoe_edge_lens_f64(0.85, ZOE_LENS_BANDPASS_SMOOTHSTEP) - 1.0) < 1e-14 && fabs(zoe_edge_lens_f64(0.99, ZOE_LENS_BANDPASS_SMOOTHSTEP) - 1.0) < 1e-14);

    /* 23-25: Sorted-knot Kloster quadrature parity with direct sum phi(p_i) & M4 */
    double p_knot[4] = {0.10, 0.72, 0.13, 0.05};
    double k_uniform = zoe_kloster_knot_f64(p_knot, 4, ZOE_LENS_UNIFORM);
    CHECK("knot_uniform_conservation", fabs(k_uniform - 1.0) < 1e-15);
    double direct_early = 0.0;
    for (int i = 0; i < 4; ++i) direct_early += zoe_edge_lens_f64(p_knot[i], ZOE_LENS_EARLY_NORMAL);
    CHECK("knot_early_parity", fabs(zoe_kloster_knot_f64(p_knot, 4, ZOE_LENS_EARLY_NORMAL) - direct_early) < 1e-14);
    double m4_exp = pow(pow(0.10, 4) + pow(0.72, 4) + pow(0.13, 4) + pow(0.05, 4), 0.25);
    CHECK("m4_sharpness", fabs(zoe_m4_sharpness_f64(p_knot, 4) - m4_exp) < 1e-15);
    static double p_large[16384];
    p_large[0] = 0.85;
    for (size_t li = 1; li < 16384; ++li) p_large[li] = 0.15 / 16383.0;
    CHECK("m4_sharpness_gt_8192", fabs(zoe_m4_sharpness_f64(p_large, 16384) - 0.85) < 1e-9);
    CHECK("m4_sharpness_null_nan", isnan(zoe_m4_sharpness_f64(NULL, 0)));

    /* 26-30: Capped-Tsallis Bandpass KKT solver (normal, sparse, plateau, invalid) */
    double q_norm[6] = {4.2, 3.5, 2.9, 2.3, 1.8, 1.1};
    double p_out[6];
    double mu_out = 0.0;
    CHECK("kkt_ok", zoe_solve_bandpass_kkt_f64(q_norm, 6, 2.0, 0.8, 0.35, p_out, &mu_out) == 0);
    CHECK("kkt_simplex_sum", fabs(zoe_fsum_f64(p_out, 6) - 1.0) < 1e-12);
    CHECK("kkt_box_cap", p_out[0] <= 0.35 + 1e-12 && p_out[5] >= 0.0);
    /* Flat dual-plateau singularity: 1/tau_max = 4 integral, alpha = 6.0 */
    CHECK("kkt_flat_plateau_ok", zoe_solve_bandpass_kkt_f64(q_norm, 6, 6.0, 0.5, 0.25, p_out, &mu_out) == 0);
    CHECK("kkt_flat_plateau_exact", fabs(zoe_fsum_f64(p_out, 6) - 1.0) < 1e-12 && fabs(p_out[0] - 0.25) < 1e-12 && fabs(p_out[3] - 0.25) < 1e-12 && p_out[4] == 0.0);

    /* 31-35: GAM-1 non-compensatory whole-body rehab safety score (EQ-12) */
    zoe_gam1_input_t g_in = {0.9, 0.9, 0.9, 0.9, 1.0, 5.0, 5.0, 0.8, 0.05, 0, 0, 40.0, 60.0, 0.80};
    zoe_gam1_output_t g_out;
    double pr_safe = zoe_gam1_safety_score_f64(&g_in, &g_out);
    CHECK("gam1_safe_score", fabs(pr_safe - (0.60 * 0.9 + 0.25 * 1.0 + 0.15 * 0.8)) < 1e-15 && g_out.advisory_only == 1 && g_out.clinical_action_authorized == 0);
    CHECK("gam1_exo_blend", fabs(g_out.p_exo_gait - (0.45 * 0.80 + 0.55 * pr_safe)) < 1e-15);

    g_in.mtc_m = 0.0; /* Trip hazard => hard zero regardless of speed/quality */
    double pr_trip = zoe_gam1_safety_score_f64(&g_in, &g_out);
    CHECK("gam1_mtc_zero", pr_trip == 0.0 && g_out.g_safety == 0.0);

    g_in.mtc_m = 0.04;
    g_in.joint_violation = 1;
    g_in.postural_instability = 1;
    g_in.torque_nm = 65.0; /* >= 60 Nm => 0.80x */
    double pr_pen = zoe_gam1_safety_score_f64(&g_in, &g_out);
    CHECK("gam1_penalties", fabs(g_out.g_safety - (0.25 * 0.30 * 0.80)) < 1e-15 && fabs(pr_pen - pr_safe * 0.06) < 1e-15);

    /* Exact limit & reverse over-torque boundary (G-06: |torque_nm| >= torque_limit_nm) */
    g_in.joint_violation = 0;
    g_in.postural_instability = 0;
    g_in.torque_nm = 60.0;
    (void)zoe_gam1_safety_score_f64(&g_in, &g_out);
    CHECK("gam1_torque_exact_limit", fabs(g_out.g_safety - 0.80) < 1e-15);
    g_in.torque_nm = -80.0;
    (void)zoe_gam1_safety_score_f64(&g_in, &g_out);
    CHECK("gam1_torque_reverse_overlimit", fabs(g_out.g_safety - 0.80) < 1e-15);

    /* Peaked tau_max = 1.0 boundary (G-06) */
    double q_peak[3] = {100.0, 0.0, 0.0};
    double p_peak[3];
    CHECK("kkt_peaked_tau1_ok", zoe_solve_bandpass_kkt_f64(q_peak, 3, 2.0, 1.0, 1.0, p_peak, &mu_out) == 0 && fabs(p_peak[0] - 1.0) < 1e-12 && p_peak[1] == 0.0 && p_peak[2] == 0.0);

    CHECK("gam1_null_input", zoe_gam1_safety_score_f64(NULL, &g_out) == -1.0);

    /* 36: Zero-heap INT8 dot product */
    int8_t va[4] = {10, -20, 30, -40};
    int8_t vb[4] = {2, 3, -4, -5};
    CHECK("int8_dot", zoe_int8_dot_i32(va, vb, 4) == (20 - 60 - 120 + 200));

    printf("C99 EDGE CORE TEST SUMMARY: %d/%d PASS\n", g_pass, g_pass + g_fail);
    return (g_fail == 0) ? 0 : 1;
}
