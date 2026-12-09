//! Nuclide Research - Rust 2021 Edge Core (EQ-01, EQ-06, EQ-08, EQ-09, EQ-10, EQ-11, EQ-12).
//!
//! Cross-runtime parity (< 1e-12 IEEE-754) with C99 `edge_core/c/zoe_edge.c`
//! and Python `kloster_calculus.py`.
//!
//! Constitutional Invariant:
//!     measurement != evidence != belief update != action
//!     advisory_only=True | clinical_action_authorized=False | sentience_claimed=False

use std::f64::consts::PI;

pub const S_STAR_DEFAULT: f64 = 6.8;
pub const LAMBDA_METER_DEFAULT: f64 = 1.0;
pub const GAMMA_VOICE_DEFAULT: f64 = 0.45;

#[inline]
fn clamp01(t: f64) -> f64 {
    t.clamp(0.0, 1.0)
}

/// Compensated summation (Neumaier) in double precision.
pub fn fsum(vals: &[f64]) -> f64 {
    let mut sum = 0.0_f64;
    let mut c = 0.0_f64;
    for &x in vals {
        let t = sum + x;
        if sum.abs() >= x.abs() {
            c += (sum - t) + x;
        } else {
            c += (x - t) + sum;
        }
        sum = t;
    }
    sum + c
}

/// W. J. Cody rational Chebyshev erf(x) in double precision (< 1e-15).
pub fn erf_f64(x: f64) -> f64 {
    const A: [f64; 5] = [
        3.16112374387056560e00,
        1.13864154151050156e02,
        3.77485237685302021e02,
        3.20937758913846947e03,
        1.85777706184603153e-1,
    ];
    const B: [f64; 4] = [
        2.36012909523441209e01,
        2.44024637934444173e02,
        1.28261652607737228e03,
        2.84423683343917062e03,
    ];
    const C: [f64; 9] = [
        5.64188496988670089e-1,
        8.88314979438837594e00,
        6.61191906371416295e01,
        2.98635138197400131e02,
        8.81952221241769090e02,
        1.71204761263407058e03,
        2.05107837782607147e03,
        1.23033935479799725e03,
        2.15311535474403846e-8,
    ];
    const D: [f64; 8] = [
        1.57449261107098347e01,
        1.17693950891312499e02,
        5.37181101862009858e02,
        1.62138957456669019e03,
        3.29079923573345963e03,
        4.36261909014324716e03,
        3.43936767414372164e03,
        1.23033935480374942e03,
    ];
    const P: [f64; 6] = [
        3.05326634961232344e-1,
        3.60344899949804439e-1,
        1.25781726111229246e-1,
        1.60837851487422766e-2,
        6.58749161529837803e-4,
        1.63153871373020978e-2,
    ];
    const Q: [f64; 5] = [
        2.56852019228982242e00,
        1.87295284992346047e00,
        5.27905102951428412e-1,
        6.05183413124413191e-2,
        2.33520497626869185e-3,
    ];

    if x.is_nan() {
        return x;
    }
    let y = x.abs();
    let sign = if x < 0.0 { -1.0 } else { 1.0 };

    if y <= 0.46875 {
        let ysq = if y > 1.11e-16 { y * y } else { 0.0 };
        let mut xnum = A[4] * ysq;
        let mut xden = ysq;
        for i in 0..3 {
            xnum = (xnum + A[i]) * ysq;
            xden = (xden + B[i]) * ysq;
        }
        return x * (xnum + A[3]) / (xden + B[3]);
    }

    if y <= 4.0 {
        let mut xnum = C[8] * y;
        let mut xden = y;
        for i in 0..7 {
            xnum = (xnum + C[i]) * y;
            xden = (xden + D[i]) * y;
        }
        let mut erfc_val = (xnum + C[7]) / (xden + D[7]);
        let ysq = (y * 16.0).floor() / 16.0;
        let del = (y - ysq) * (y + ysq);
        erfc_val = (-ysq * ysq).exp() * (-del).exp() * erfc_val;
        return sign * (1.0 - erfc_val);
    }

    if y >= 26.543 {
        return sign;
    }

    let ysq = 1.0 / (y * y);
    let mut xnum = P[5] * ysq;
    let mut xden = ysq;
    for i in 0..4 {
        xnum = (xnum + P[i]) * ysq;
        xden = (xden + Q[i]) * ysq;
    }
    let mut res = ysq * (xnum + P[4]) / (xden + Q[4]);
    res = (0.56418958354775628695 - res) / y;
    let ytrunc = (y * 16.0).floor() / 16.0;
    let del = (y - ytrunc) * (y + ytrunc);
    let erfc_val = (-ytrunc * ytrunc).exp() * (-del).exp() * res;
    sign * (1.0 - erfc_val)
}

fn gauss_cdf_antideriv(u: f64, mu: f64, sigma: f64) -> f64 {
    let z = (u - mu) / sigma;
    let cdf = 0.5 * (1.0 + erf_f64(z / std::f64::consts::SQRT_2));
    let pdf = (-0.5 * z * z).exp() / (2.0 * PI).sqrt();
    (u - mu) * cdf + sigma * pdf
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EdgeLens {
    Uniform = 0,
    Early = 1,
    Luxury = 2,
    Late = 3,
    Bandpass = 4,
}

/// EQ-08: Five GAM-1 Bare-Metal Edge Core Lenses.
pub fn edge_lens_f64(t: f64, lens: EdgeLens) -> f64 {
    let u = clamp01(t);
    match lens {
        EdgeLens::Uniform => u,
        EdgeLens::Early => {
            let g0 = gauss_cdf_antideriv(0.0, 0.70, 0.10);
            let g1 = gauss_cdf_antideriv(1.0, 0.70, 0.10);
            (gauss_cdf_antideriv(u, 0.70, 0.10) - g0) / (g1 - g0)
        }
        EdgeLens::Luxury => ((u - 0.50).max(0.0) / 0.50).powf(2.75),
        EdgeLens::Late => {
            let g0 = gauss_cdf_antideriv(0.0, 0.85, 0.10);
            let g1 = gauss_cdf_antideriv(1.0, 0.85, 0.10);
            (gauss_cdf_antideriv(u, 0.85, 0.10) - g0) / (g1 - g0)
        }
        EdgeLens::Bandpass => {
            if u <= 0.55 {
                0.0
            } else {
                let s = ((u - 0.55) / 0.30).min(1.0);
                let s3 = s * s * s;
                2.0 * s3 - s3 * s
            }
        }
    }
}

/// EQ-01: Strict Accessible Volume A_tau(p).
pub fn accessible_volume(probs: &[f64], tau: f64) -> usize {
    probs.iter().filter(|&&p| p > tau).count()
}

/// EQ-06 + THM-12: Exact sorted-knot Stieltjes quadrature Q_knot(phi; p).
pub fn kloster_knot(probs: &[f64], lens: EdgeLens) -> f64 {
    if probs.is_empty() {
        return 0.0;
    }
    let mut sorted = probs.to_vec();
    sorted.sort_by(|a, b| b.total_cmp(a));
    let mut terms = Vec::with_capacity(sorted.len());
    let mut prev_phi = edge_lens_f64(sorted[0], lens);
    for j in 0..sorted.len() {
        let next_phi = if j + 1 < sorted.len() {
            edge_lens_f64(sorted[j + 1], lens)
        } else {
            0.0
        };
        terms.push((j + 1) as f64 * (prev_phi - next_phi));
        prev_phi = next_phi;
    }
    fsum(&terms)
}

/// EQ-09: Closed-form Capped-Tsallis Bandpass KKT solver p*(x).
pub fn solve_bandpass_kkt(
    q_scores: &[f64],
    alpha: f64,
    lam: f64,
    tau_max: f64,
) -> (Vec<f64>, f64, f64) {
    assert!(!q_scores.is_empty() && alpha > 1.0 && lam > 0.0);
    let n = q_scores.len();
    let eff_tau_max = tau_max.max(1.0 / n as f64).min(1.0);
    let q_max = q_scores.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let q_min = q_scores.iter().copied().fold(f64::INFINITY, f64::min);
    let qs: Vec<f64> = q_scores.iter().map(|&q| q - q_max).collect();
    let am1 = alpha - 1.0;
    let inv_am1 = 1.0 / am1;
    let scale = am1 / (alpha * lam);
    let cap_delta = (alpha * lam / am1) * eff_tau_max.powf(am1);

    let eval_at = |mu_s: f64| -> Vec<f64> {
        qs.iter()
            .map(|&q| {
                let arg = scale * (q - mu_s);
                if arg <= 0.0 {
                    0.0
                } else {
                    arg.powf(inv_am1).min(eff_tau_max)
                }
            })
            .collect()
    };

    let mut lo = (q_min - q_max) - cap_delta - 1.0;
    let mut hi = 0.0_f64;
    let mut mu_s = 0.5 * (lo + hi);
    let mut probs = eval_at(mu_s);
    for _ in 0..100 {
        let mid = 0.5 * (lo + hi);
        let cand = eval_at(mid);
        let s_mid = fsum(&cand);
        mu_s = mid;
        probs = cand;
        if (s_mid - 1.0).abs() <= 1e-15 || mid == lo || mid == hi {
            break;
        }
        if s_mid > 1.0 {
            lo = mid;
        } else {
            hi = mid;
        }
    }

    for _ in 0..14 {
        let err = fsum(&probs) - 1.0;
        if err.abs() <= 1e-15 {
            break;
        }
        let mut deriv = 0.0_f64;
        for &pv in &probs {
            if pv > 0.0 && pv < eff_tau_max {
                deriv -= (1.0 / (alpha * lam)) * pv.powf(2.0 - alpha);
            }
        }
        if deriv == 0.0 {
            break;
        }
        let next_mu = mu_s - err / deriv;
        let cand = eval_at(next_mu);
        if (fsum(&cand) - 1.0).abs() < err.abs() {
            mu_s = next_mu;
            probs = cand;
        } else {
            break;
        }
    }

    let mut kkt_res = 0.0_f64;
    for (&qv, &pv) in qs.iter().zip(probs.iter()) {
        let res = if pv <= 0.0 {
            (qv - mu_s).max(0.0)
        } else if pv >= eff_tau_max - 1e-14 && eff_tau_max < 1.0 - 1e-14 {
            (-(qv - mu_s - cap_delta)).max(0.0)
        } else {
            (qv - mu_s - (alpha * lam / am1) * pv.powf(am1)).abs()
        };
        if res > kkt_res {
            kkt_res = res;
        }
    }
    (probs, q_max + mu_s, kkt_res)
}

/// EQ-10: Goldilocks Poetic Token Resonance R(w).
pub fn compute_token_resonance(
    surprisal: f64,
    h_meter: f64,
    dh_sem: f64,
    phi_voice: f64,
) -> f64 {
    let goldilocks = if surprisal > 0.0 {
        surprisal * (1.0 - surprisal / S_STAR_DEFAULT).exp()
    } else {
        0.0
    };
    (-LAMBDA_METER_DEFAULT * h_meter).exp()
        * goldilocks
        * dh_sem
        * (1.0 + GAMMA_VOICE_DEFAULT * phi_voice)
}

/// EQ-10: Two-threshold sequence transition functional R_tau(w_t).
pub fn compute_r_tau_step(
    p_prev: &[f64],
    p_curr: &[f64],
    surprisal: f64,
    h_meter: f64,
    phi_voice: f64,
) -> f64 {
    let a_low_prev = accessible_volume(p_prev, 0.02) as f64;
    let a_low_curr = accessible_volume(p_curr, 0.02) as f64;
    let a_high_curr = accessible_volume(p_curr, 0.25);
    let g_cross = ((a_low_prev - a_low_curr) + if a_high_curr >= 1 { 1.0 } else { 0.0 }).max(0.0);
    let surp = if surprisal > 0.0 {
        surprisal * (-surprisal / S_STAR_DEFAULT).exp()
    } else {
        0.0
    };
    (-LAMBDA_METER_DEFAULT * h_meter).exp()
        * surp
        * g_cross
        * (1.0 + GAMMA_VOICE_DEFAULT * phi_voice)
}

/// EQ-11: Exact N400 Competitor Leap A_{p(w_t)}(p).
pub fn n400_leap(probs: &[f64], chosen_idx: usize) -> usize {
    let p_chosen = probs[chosen_idx];
    probs.iter().filter(|&&p| p > p_chosen).count()
}

/// EQ-11: Fast-Map Crossover detector (tau_low contraction + tau_high 0 -> >=1).
pub fn detect_fast_map_crossover(p_prev: &[f64], p_curr: &[f64]) -> bool {
    let a_low_prev = accessible_volume(p_prev, 0.02);
    let a_low_curr = accessible_volume(p_curr, 0.02);
    let a_high_prev = accessible_volume(p_prev, 0.25);
    let a_high_curr = accessible_volume(p_curr, 0.25);
    (a_low_prev > a_low_curr) && (a_high_prev == 0) && (a_high_curr >= 1)
}

/// EQ-11: Closed-loop Diverge-to-Crystallize trajectory controller.
pub fn evaluate_poetic_token(
    q_scores: &[f64],
    step_idx: usize,
    total_steps: usize,
    is_line_end: bool,
    has_clause_break: bool,
    alpha: f64,
    lam: f64,
    tau_max: f64,
    k_target: usize,
    delta_margin: f64,
) -> (bool, Vec<f64>, f64) {
    let mut sorted = q_scores.to_vec();
    sorted.sort_by(|a, b| b.total_cmp(a));
    let delta_q = if sorted.len() >= 2 {
        sorted[0] - sorted[1]
    } else {
        f64::INFINITY
    };
    let rho = step_idx as f64 / total_steps.max(1) as f64;
    let is_crystallize = (is_line_end && (has_clause_break || step_idx + 2 >= total_steps))
        || (rho > 0.72 && delta_q > delta_margin);
    let (tau_eff, lam_eff) = if is_crystallize {
        (tau_max.max(0.82), (0.42 * lam).max(0.15))
    } else {
        (tau_max.min((2.0 / k_target.max(1) as f64).max(0.16)), lam)
    };
    let (p_star, _mu, kkt_res) = solve_bandpass_kkt(q_scores, alpha, lam_eff, tau_eff);
    (is_crystallize, p_star, kkt_res)
}

/// EQ-12: GAM-1 non-compensatory safety-gated rehabilitation score.
pub fn gam1_safety_score(
    q_seg: f64,
    succ: f64,
    elapsed_t: f64,
    t_ref: f64,
    c_cf: f64,
    mtc_m: f64,
    joint_violation: bool,
    major_instability: bool,
    torque_nm: f64,
    torque_limit_nm: f64,
) -> (f64, f64) {
    let mut g_safety = 1.0_f64;
    if mtc_m <= 0.0 {
        g_safety = 0.0;
    } else {
        if joint_violation {
            g_safety *= 0.25;
        }
        if major_instability {
            g_safety *= 0.30;
        }
        if torque_limit_nm > 0.0 && torque_nm.abs() >= torque_limit_nm {
            g_safety *= 0.80;
        }
    }
    let dt = (elapsed_t - t_ref).max(0.0);
    let r_task = 0.5 * clamp01(succ) + 0.5 * (-dt / 6.0).exp();
    let score = clamp01((0.60 * clamp01(q_seg) + 0.25 * r_task + 0.15 * clamp01(c_cf)) * g_safety);
    (score, g_safety)
}

/// C ABI wrapper for cdylib interop.
#[no_mangle]
pub extern "C" fn zoe_rust_token_resonance(
    surprisal: f64,
    h_meter: f64,
    dh_sem: f64,
    phi_voice: f64,
) -> f64 {
    compute_token_resonance(surprisal, h_meter, dh_sem, phi_voice)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_01_fsum_cancellation() {
        assert!((fsum(&[1.0, 1e16, 1.0, -1e16]) - 2.0).abs() < 1e-12);
    }

    #[test]
    fn test_02_cody_erf_symmetry_and_values() {
        assert!((erf_f64(0.0)).abs() < 1e-15);
        assert!((erf_f64(1.0) - 0.8427007929497149).abs() < 1e-13);
        assert!((erf_f64(-1.0) + erf_f64(1.0)).abs() < 1e-15);
        assert!((erf_f64(5.0) - 0.9999999999984626).abs() < 1e-13);
    }

    #[test]
    fn test_03_accessible_volume_strict_inequality() {
        let p = [0.40, 0.25, 0.15, 0.10, 0.05, 0.05];
        assert_eq!(accessible_volume(&p, 0.05), 4);
        assert_eq!(accessible_volume(&p, 0.10), 3);
    }

    #[test]
    fn test_04_edge_lens_endpoints_all_five() {
        for lens in [
            EdgeLens::Uniform,
            EdgeLens::Early,
            EdgeLens::Luxury,
            EdgeLens::Late,
            EdgeLens::Bandpass,
        ] {
            assert!(edge_lens_f64(0.0, lens).abs() < 1e-15);
            assert!((edge_lens_f64(1.0, lens) - 1.0).abs() < 1e-15);
        }
    }

    #[test]
    fn test_05_sorted_knot_equals_direct_sum() {
        let p = [0.10, 0.60, 0.05, 0.20, 0.05];
        for lens in [
            EdgeLens::Uniform,
            EdgeLens::Early,
            EdgeLens::Luxury,
            EdgeLens::Late,
            EdgeLens::Bandpass,
        ] {
            let knot = kloster_knot(&p, lens);
            let direct: f64 = p.iter().map(|&v| edge_lens_f64(v, lens)).sum();
            assert!((knot - direct).abs() < 1e-14);
        }
    }

    #[test]
    fn test_06_bandpass_kkt_simplex_and_cap() {
        let q = [2.5, 2.2, 1.4, 0.5, -1.0, -3.5];
        let (p_star, _mu, res) = solve_bandpass_kkt(&q, 1.5, 0.8, 0.35);
        assert!((fsum(&p_star) - 1.0).abs() < 1e-12);
        assert!(p_star.iter().all(|&v| v >= 0.0 && v <= 0.35 + 1e-14));
        assert!(res < 1e-12);
    }

    #[test]
    fn test_07_bandpass_kkt_exact_zero_tail() {
        let q = [3.0, 2.8, 2.6, -4.0, -5.0, -6.0];
        let (p_star, _mu, res) = solve_bandpass_kkt(&q, 1.6, 1.0, 0.45);
        assert_eq!(p_star[3], 0.0);
        assert_eq!(p_star[4], 0.0);
        assert_eq!(p_star[5], 0.0);
        assert!(res < 1e-12);
    }

    #[test]
    fn test_08_token_resonance_parity_with_python() {
        let r = compute_token_resonance(6.8, 0.2, 1.2, 0.3);
        assert!((r - 7.582756742707036).abs() < 1e-12);
    }

    #[test]
    fn test_09_r_tau_step_positive_on_crossover() {
        let p_prev = [0.05; 20];
        let mut p_curr = vec![0.18 / 18.0; 20];
        p_curr[0] = 0.60;
        p_curr[1] = 0.22;
        let rt = compute_r_tau_step(&p_prev, &p_curr, 6.8, 0.1, 0.25);
        assert!(rt > 0.0);
    }

    #[test]
    fn test_10_n400_leap_exact() {
        let p = [0.45, 0.22, 0.15, 0.08, 0.05, 0.03, 0.02];
        assert_eq!(n400_leap(&p, 0), 0);
        assert_eq!(n400_leap(&p, 2), 2);
    }

    #[test]
    fn test_11_fast_map_crossover_detection() {
        let p_prev = [0.05; 20];
        let mut p_curr = vec![0.18 / 18.0; 20];
        p_curr[0] = 0.60;
        p_curr[1] = 0.22;
        assert!(detect_fast_map_crossover(&p_prev, &p_curr));
    }

    #[test]
    fn test_12_diverge_to_crystallize_controller() {
        let q = [3.5, 1.0, 0.8, 0.5, 0.2, -1.0];
        let (cryst_early, p_div, res1) =
            evaluate_poetic_token(&q, 1, 10, false, false, 1.5, 1.0, 0.4, 8, 0.75);
        let (cryst_late, p_cry, res2) =
            evaluate_poetic_token(&q, 8, 10, false, false, 1.5, 1.0, 0.4, 8, 0.75);
        assert!(!cryst_early && cryst_late);
        assert!(p_cry[0] > p_div[0]);
        assert!(res1 < 1e-12 && res2 < 1e-12);
    }

    #[test]
    fn test_13_gam1_non_compensatory_mtc_zero() {
        let (score_trip, g_trip) =
            gam1_safety_score(0.95, 1.0, 2.0, 5.0, 0.95, 0.0, false, false, 10.0, 60.0);
        assert_eq!(score_trip, 0.0);
        assert_eq!(g_trip, 0.0);
        let (score_ok, g_ok) =
            gam1_safety_score(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, false, false, 20.0, 60.0);
        assert!((g_ok - 1.0).abs() < 1e-15);
        assert!((score_ok - 0.91).abs() < 1e-12);
    }
}
