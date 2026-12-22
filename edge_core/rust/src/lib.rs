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
pub const LAMBDA_METER_DEFAULT: f64 = 0.22;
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
        } else if pv >= eff_tau_max - 1e-14 {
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

/// EQ-11: Exact N400 Competitor Leap A_{p(w_t)}(p) by token index (legacy alias).
pub fn n400_leap(probs: &[f64], chosen_idx: usize) -> usize {
    n400_leap_at_index(probs, chosen_idx)
}

/// EQ-11: Unambiguous N400 Competitor Leap by token index (shared signature with poetic-resonance-engine).
pub fn n400_leap_at_index(probs: &[f64], chosen_idx: usize) -> usize {
    let p_chosen = probs[chosen_idx];
    n400_leap_at_prob(probs, p_chosen)
}

/// EQ-11: Unambiguous N400 Competitor Leap by chosen token probability (shared signature with poetic-resonance-engine).
pub fn n400_leap_at_prob(probs: &[f64], chosen_prob: f64) -> usize {
    probs.iter().filter(|&&p| p.is_finite() && p > chosen_prob).count()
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

/// Canonical `zoe_edge_core.h` GAM-1 input struct (C ABI compatible).
#[repr(C)]
#[derive(Debug, Clone, Copy)]
pub struct ZoeGam1Input {
    pub q_knee: f64,
    pub q_ankle: f64,
    pub q_hip: f64,
    pub q_arm: f64,
    pub success: f64,
    pub duration_s: f64,
    pub t_ref_s: f64,
    pub comfort_fatigue_pain: f64,
    pub mtc_m: f64,
    pub joint_violation: i32,
    pub postural_instability: i32,
    pub torque_nm: f64,
    pub torque_limit_nm: f64,
    pub p_control: f64,
}

/// Canonical `zoe_edge_core.h` GAM-1 output struct (C ABI compatible).
#[repr(C)]
#[derive(Debug, Clone, Copy)]
pub struct ZoeGam1Output {
    pub q_seg: f64,
    pub r_task: f64,
    pub g_safety: f64,
    pub p_rehab: f64,
    pub p_exo_gait: f64,
    pub advisory_only: i32,
    pub clinical_action_authorized: i32,
}

fn lens_from_id(lens_id: i32) -> Option<EdgeLens> {
    match lens_id {
        0 => Some(EdgeLens::Uniform),
        1 => Some(EdgeLens::Early),
        2 => Some(EdgeLens::Luxury),
        3 => Some(EdgeLens::Late),
        4 => Some(EdgeLens::Bandpass),
        _ => None,
    }
}

/// 1-Lipschitz L4 sharpness M_4^(1/4)(p) = ||p||_4 (THM-12).
pub fn m4_sharpness(probs: &[f64]) -> f64 {
    if probs.is_empty() {
        return 0.0;
    }
    let mut sum = 0.0_f64;
    let mut c = 0.0_f64;
    for &v in probs {
        let v2 = v * v;
        let x = v2 * v2;
        let t = sum + x;
        if sum.abs() >= x.abs() {
            c += (sum - t) + x;
        } else {
            c += (x - t) + sum;
        }
        sum = t;
    }
    let s = sum + c;
    if s <= 0.0 {
        0.0
    } else {
        s.powf(0.25)
    }
}

/// C ABI wrapper for cdylib interop (EQ-10).
#[no_mangle]
pub extern "C" fn zoe_rust_token_resonance(
    surprisal: f64,
    h_meter: f64,
    dh_sem: f64,
    phi_voice: f64,
) -> f64 {
    compute_token_resonance(surprisal, h_meter, dh_sem, phi_voice)
}

/// Full 12-symbol `zoe_edge_core.h` C ABI parity exports (G-07).
#[no_mangle]
pub unsafe extern "C" fn zoe_fsum_f64(values: *const f64, n: usize) -> f64 {
    if values.is_null() || n == 0 {
        return 0.0;
    }
    let slice = std::slice::from_raw_parts(values, n);
    fsum(slice)
}

#[no_mangle]
pub extern "C" fn zoe_erf_f64(x: f64) -> f64 {
    erf_f64(x)
}

#[no_mangle]
pub extern "C" fn zoe_norm_cdf_f64(x: f64) -> f64 {
    0.5 * (1.0 + erf_f64(x / std::f64::consts::SQRT_2))
}

#[no_mangle]
pub unsafe extern "C" fn zoe_accessible_volume_f64(
    probs: *const f64,
    n: usize,
    tau: f64,
) -> i32 {
    if probs.is_null() || n == 0 || !tau.is_finite() || !(0.0..1.0).contains(&tau) {
        return -1;
    }
    let slice = std::slice::from_raw_parts(probs, n);
    if slice.iter().any(|&p| !p.is_finite() || p < 0.0) {
        return -1;
    }
    accessible_volume(slice, tau) as i32
}

#[no_mangle]
pub unsafe extern "C" fn zoe_normalized_accessible_volume_f64(
    probs: *const f64,
    n: usize,
    tau: f64,
) -> f64 {
    let c = zoe_accessible_volume_f64(probs, n, tau);
    if c < 0 || n == 0 {
        -1.0
    } else {
        c as f64 / n as f64
    }
}

#[no_mangle]
pub unsafe extern "C" fn zoe_adaptive_accessible_volume_f64(
    probs: *const f64,
    n: usize,
    alpha: f64,
    beta: f64,
) -> i32 {
    if probs.is_null()
        || n == 0
        || !alpha.is_finite()
        || !beta.is_finite()
        || alpha < 0.0
        || beta < 0.0
    {
        return -1;
    }
    let slice = std::slice::from_raw_parts(probs, n);
    let mut p_max = 0.0_f64;
    for &p in slice {
        if !p.is_finite() || p < 0.0 {
            return -1;
        }
        if p > p_max {
            p_max = p;
        }
    }
    let floor_val = (alpha * p_max).max(beta);
    slice.iter().filter(|&&p| p > floor_val).count() as i32
}

#[no_mangle]
pub extern "C" fn zoe_edge_lens_f64(t: f64, lens_id: i32) -> f64 {
    if !t.is_finite() {
        return 0.0;
    }
    match lens_from_id(lens_id) {
        Some(lens) => edge_lens_f64(t, lens),
        None => clamp01(t),
    }
}

#[no_mangle]
pub unsafe extern "C" fn zoe_kloster_knot_f64(
    probs: *const f64,
    n: usize,
    lens_id: i32,
) -> f64 {
    if probs.is_null() || n == 0 || n > 8192 {
        return f64::NAN;
    }
    let lens = match lens_from_id(lens_id) {
        Some(l) => l,
        None => return f64::NAN,
    };
    let slice = std::slice::from_raw_parts(probs, n);
    if slice.iter().any(|&p| !p.is_finite() || p < 0.0) {
        return f64::NAN;
    }
    kloster_knot(slice, lens)
}

#[no_mangle]
pub unsafe extern "C" fn zoe_m4_sharpness_f64(probs: *const f64, n: usize) -> f64 {
    if probs.is_null() || n == 0 {
        return f64::NAN;
    }
    let slice = std::slice::from_raw_parts(probs, n);
    if slice.iter().any(|&p| !p.is_finite() || p < 0.0) {
        return f64::NAN;
    }
    m4_sharpness(slice)
}

#[no_mangle]
pub unsafe extern "C" fn zoe_solve_bandpass_kkt_f64(
    q: *const f64,
    n: usize,
    alpha: f64,
    lam: f64,
    tau_max: f64,
    out_p: *mut f64,
    out_mu: *mut f64,
) -> i32 {
    if q.is_null() || out_p.is_null() || n == 0 || n > 8192 {
        return -1;
    }
    if !alpha.is_finite() || alpha <= 1.0 {
        return -2;
    }
    if !lam.is_finite() || lam <= 0.0 {
        return -3;
    }
    if !tau_max.is_finite() || tau_max <= 0.0 || tau_max > 1.0 {
        return -4;
    }
    if (n as f64) * tau_max + 1e-12 < 1.0 {
        return -5;
    }
    let slice = std::slice::from_raw_parts(q, n);
    if slice.iter().any(|&v| !v.is_finite()) {
        return -6;
    }
    let (p_star, mu_star, _res) = solve_bandpass_kkt(slice, alpha, lam, tau_max);
    let out_slice = std::slice::from_raw_parts_mut(out_p, n);
    out_slice.copy_from_slice(&p_star);
    if !out_mu.is_null() {
        *out_mu = mu_star;
    }
    0
}

#[no_mangle]
pub unsafe extern "C" fn zoe_gam1_safety_score_f64(
    input: *const ZoeGam1Input,
    output: *mut ZoeGam1Output,
) -> f64 {
    if input.is_null() {
        return -1.0;
    }
    let inp = &*input;
    let q_seg = 0.25
        * (clamp01(inp.q_knee) + clamp01(inp.q_ankle) + clamp01(inp.q_hip) + clamp01(inp.q_arm));
    let t_lim = if inp.torque_limit_nm > 0.0 {
        inp.torque_limit_nm
    } else {
        60.0
    };
    let (p_rehab, g_safety) = gam1_safety_score(
        q_seg,
        inp.success,
        inp.duration_s,
        inp.t_ref_s,
        inp.comfort_fatigue_pain,
        inp.mtc_m,
        inp.joint_violation != 0,
        inp.postural_instability != 0,
        inp.torque_nm,
        t_lim,
    );
    let dt = (inp.duration_s - inp.t_ref_s).max(0.0);
    let r_task = 0.5 * clamp01(inp.success) + 0.5 * (-dt / 6.0).exp();
    let p_exo_gait = clamp01(0.45 * clamp01(inp.p_control) + 0.55 * p_rehab);
    if !output.is_null() {
        (*output) = ZoeGam1Output {
            q_seg,
            r_task,
            g_safety,
            p_rehab,
            p_exo_gait,
            advisory_only: 1,
            clinical_action_authorized: 0,
        };
    }
    p_rehab
}

#[no_mangle]
pub unsafe extern "C" fn zoe_int8_dot_i32(a: *const i8, b: *const i8, dim: usize) -> i32 {
    if a.is_null() || b.is_null() || dim == 0 {
        return 0;
    }
    let sa = std::slice::from_raw_parts(a, dim);
    let sb = std::slice::from_raw_parts(b, dim);
    sa.iter()
        .zip(sb.iter())
        .map(|(&x, &y)| (x as i32) * (y as i32))
        .sum()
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
        let expected = (-0.22_f64 * 0.2).exp() * 6.8 * 1.2 * (1.0 + 0.45 * 0.3);
        assert!((r - expected).abs() < 1e-12);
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

    #[test]
    fn test_14_kkt_tau_max_one_peaked_and_torque_boundaries() {
        let (p_peak, _mu, res) = solve_bandpass_kkt(&[100.0, 0.0, 0.0], 2.0, 1.0, 1.0);
        assert!((p_peak[0] - 1.0).abs() < 1e-12 && p_peak[1] == 0.0 && p_peak[2] == 0.0);
        assert!(res < 1e-12, "expected KKT residual < 1e-12, got {}", res);

        let (_s_eq, g_eq) =
            gam1_safety_score(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, false, false, 60.0, 60.0);
        let (_s_neg, g_neg) =
            gam1_safety_score(0.90, 1.0, 4.0, 5.0, 0.80, 0.03, false, false, -80.0, 60.0);
        assert!((g_eq - 0.80).abs() < 1e-15);
        assert!((g_neg - 0.80).abs() < 1e-15);
    }

    #[test]
    fn test_15_n400_unambiguous_and_c_abi_12_symbols() {
        let p = [0.45, 0.22, 0.15, 0.08, 0.05, 0.03, 0.02];
        assert_eq!(n400_leap_at_index(&p, 2), 2);
        assert_eq!(n400_leap_at_prob(&p, 0.15), 2);

        unsafe {
            assert!((zoe_fsum_f64(p.as_ptr(), p.len()) - 1.0).abs() < 1e-15);
            assert!((zoe_erf_f64(1.0) - 0.8427007929497149).abs() < 1e-13);
            assert!((zoe_norm_cdf_f64(0.0) - 0.5).abs() < 1e-15);
            assert_eq!(zoe_accessible_volume_f64(p.as_ptr(), p.len(), 0.10), 3);
            assert!((zoe_normalized_accessible_volume_f64(p.as_ptr(), p.len(), 0.10) - 3.0 / 7.0).abs() < 1e-15);
            assert_eq!(zoe_adaptive_accessible_volume_f64(p.as_ptr(), p.len(), 0.25, 0.02), 3);
            assert!((zoe_edge_lens_f64(0.5, 0) - 0.5).abs() < 1e-15);
            assert!((zoe_kloster_knot_f64(p.as_ptr(), p.len(), 0) - 1.0).abs() < 1e-14);
            assert!(zoe_m4_sharpness_f64(p.as_ptr(), p.len()) > 0.45);
            assert!(zoe_m4_sharpness_f64(std::ptr::null(), 0).is_nan());
            let bad_p = [0.5_f64, -0.1_f64];
            assert!(zoe_m4_sharpness_f64(bad_p.as_ptr(), bad_p.len()).is_nan());
            let mut large_p = vec![0.15_f64 / 16383.0; 16384];
            large_p[0] = 0.85;
            assert!((zoe_m4_sharpness_f64(large_p.as_ptr(), large_p.len()) - 0.85).abs() < 1e-9);

            let q = [2.5, 2.2, 1.4, 0.5, -1.0, -3.5];
            let mut out_p = [0.0_f64; 6];
            let mut out_mu = 0.0_f64;
            assert_eq!(
                zoe_solve_bandpass_kkt_f64(q.as_ptr(), 6, 1.5, 0.8, 0.35, out_p.as_mut_ptr(), &mut out_mu),
                0
            );
            assert!((fsum(&out_p) - 1.0).abs() < 1e-12);
            assert_eq!(
                zoe_solve_bandpass_kkt_f64(q.as_ptr(), 4, 2.0, 1.0, 0.1, out_p.as_mut_ptr(), &mut out_mu),
                -5
            );

            let gin = ZoeGam1Input {
                q_knee: 0.9,
                q_ankle: 0.9,
                q_hip: 0.9,
                q_arm: 0.9,
                success: 1.0,
                duration_s: 4.0,
                t_ref_s: 5.0,
                comfort_fatigue_pain: 0.8,
                mtc_m: 0.03,
                joint_violation: 0,
                postural_instability: 0,
                torque_nm: -80.0,
                torque_limit_nm: 60.0,
                p_control: 0.8,
            };
            let mut gout = ZoeGam1Output {
                q_seg: 0.0,
                r_task: 0.0,
                g_safety: 0.0,
                p_rehab: 0.0,
                p_exo_gait: 0.0,
                advisory_only: 0,
                clinical_action_authorized: 1,
            };
            let pr = zoe_gam1_safety_score_f64(&gin, &mut gout);
            assert!((gout.g_safety - 0.80).abs() < 1e-15);
            assert!((pr - 0.91 * 0.80).abs() < 1e-12);
            assert_eq!(gout.advisory_only, 1);
            assert_eq!(gout.clinical_action_authorized, 0);

            let a = [10_i8, -20, 30, -40];
            let b = [2_i8, 3, -4, -5];
            assert_eq!(zoe_int8_dot_i32(a.as_ptr(), b.as_ptr(), 4), 40);
        }
    }
}
