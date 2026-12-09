//! Poetic Resonance R(w), R_100(w), Two-Threshold R_tau(w), Chill Peak,
//! and Closed-Loop Diverge-to-Crystallize Trajectory Controller (EQ-10, EQ-11).
//! Organization: Nuclide Research (nuclide-research.com)

use crate::accessible_volume::{
    accessible_volume, classify_n400_leap, detect_fast_map_crossover, fsum, n400_leap,
    solve_bandpass_kkt, BandpassKktSolution, LeapRegime,
};

pub const S_STAR_DEFAULT: f64 = 6.8;
pub const LAMBDA_METER_DEFAULT: f64 = 1.0;
pub const GAMMA_VOICE_DEFAULT: f64 = 0.45;
pub const TAU_LOW_DEFAULT: f64 = 0.02;
pub const TAU_HIGH_DEFAULT: f64 = 0.25;

#[derive(Debug, Clone, Copy)]
pub struct TokenResonanceOutput {
    pub r_val: f64,
    pub r_100: f64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TrajectoryPhase {
    Diverge,
    Crystallize,
}

#[derive(Debug, Clone)]
pub struct PoeticTokenEvaluation {
    pub phase: TrajectoryPhase,
    pub tau_max_eff: f64,
    pub lambda_eff: f64,
    pub policy: BandpassKktSolution,
    pub resonance: TokenResonanceOutput,
    pub r_tau: f64,
    pub leap: usize,
    pub leap_regime: LeapRegime,
    pub recoverable: bool,
    pub crossover: bool,
    pub chill_peak: bool,
}

/// Normalized Goldilocks Token Resonance R(w) and R_100(w) (EQ-10).
pub fn compute_token_resonance(
    surprisal_bits: f64,
    h_meter: f64,
    delta_h_sem: f64,
    phi_voice: f64,
    s_star: f64,
    lambda_meter: f64,
    gamma_voice: f64,
) -> TokenResonanceOutput {
    let s = surprisal_bits.max(0.0);
    let hm = h_meter.max(0.0);
    let dh = delta_h_sem.max(0.0);
    let pv = phi_voice.clamp(0.0, 1.0);
    let ss = if s_star > 0.0 { s_star } else { S_STAR_DEFAULT };
    let r_val = (-lambda_meter * hm).exp()
        * (s * (1.0 - s / ss).exp())
        * dh
        * (1.0 + gamma_voice * pv);
    let denom = ss * (1.0 + gamma_voice);
    let r_100 = if denom > 0.0 {
        (100.0 * r_val / denom).clamp(0.0, 100.0)
    } else {
        0.0
    };
    TokenResonanceOutput { r_val, r_100 }
}

/// Two-Threshold Accessible-Volume Transition Functional R_tau(w_t) (EQ-10).
pub fn compute_r_tau_step(
    prev_probs: &[f64],
    curr_probs: &[f64],
    surprisal_bits: f64,
    h_meter: f64,
    phi_voice: f64,
    tau_low: f64,
    tau_high: f64,
    s_star: f64,
    lambda_meter: f64,
    gamma_voice: f64,
) -> f64 {
    let a_low_prev = accessible_volume(prev_probs, tau_low) as f64;
    let a_low_curr = accessible_volume(curr_probs, tau_low) as f64;
    let high_ind = if accessible_volume(curr_probs, tau_high) >= 1 { 1.0 } else { 0.0 };
    let g_cross = ((a_low_prev - a_low_curr) + high_ind).max(0.0);
    let s = surprisal_bits.max(0.0);
    let ss = if s_star > 0.0 { s_star } else { S_STAR_DEFAULT };
    (-lambda_meter * h_meter.max(0.0)).exp()
        * (s * (-s / ss).exp())
        * g_cross
        * (1.0 + gamma_voice * phi_voice.clamp(0.0, 1.0))
}

pub fn compute_r_tau_sequence(steps: &[f64]) -> f64 {
    fsum(steps)
}

/// Goldilocks Chill Peak Predicate (EQ-10).
pub fn is_chill_peak(
    surprisal_bits: f64,
    h_meter: f64,
    delta_h_sem: f64,
    r_val: f64,
    s_star: f64,
    h_meter_max: f64,
    delta_h_min: f64,
    r_thresh: f64,
) -> bool {
    let ss = if s_star > 0.0 { s_star } else { S_STAR_DEFAULT };
    (0.45 * ss <= surprisal_bits)
        && (surprisal_bits <= 1.65 * ss)
        && (h_meter <= h_meter_max)
        && (delta_h_sem >= delta_h_min)
        && (r_val >= r_thresh)
}

/// Closed-Loop Diverge-to-Crystallize Trajectory Law (EQ-11).
#[allow(clippy::too_many_arguments)]
pub fn evaluate_poetic_token(
    q_scores: &[f64],
    prev_probs: &[f64],
    chosen_idx: usize,
    step_t: usize,
    total_steps: usize,
    is_line_end: bool,
    has_clause_break: bool,
    alpha: f64,
    lam: f64,
    tau_max: f64,
    k_target: f64,
    delta_margin: f64,
    h_meter: f64,
    delta_h_sem: f64,
    phi_voice: f64,
) -> Result<PoeticTokenEvaluation, &'static str> {
    if q_scores.is_empty() || chosen_idx >= q_scores.len() {
        return Err("invalid q_scores or chosen_idx");
    }
    let mut sorted_q = q_scores.to_vec();
    sorted_q.sort_by(|a, b| b.total_cmp(a));
    let delta_q = if sorted_q.len() >= 2 {
        sorted_q[0] - sorted_q[1]
    } else {
        f64::INFINITY
    };
    let rho = (step_t as f64) / (total_steps.max(1) as f64);
    let is_crystallize = (is_line_end && (has_clause_break || step_t + 2 >= total_steps))
        || (rho > 0.72 && delta_q > delta_margin);

    let (phase, tau_max_eff, lambda_eff) = if is_crystallize {
        (TrajectoryPhase::Crystallize, tau_max.max(0.82), (0.42 * lam).max(0.15))
    } else {
        let div_cap = (2.0 / k_target.max(1.0)).max(0.16);
        let feasible_min = 1.0 / (q_scores.len() as f64) + 1e-6;
        (TrajectoryPhase::Diverge, tau_max.min(div_cap).max(feasible_min).min(1.0), lam)
    };

    let policy = solve_bandpass_kkt(q_scores, alpha, lambda_eff, tau_max_eff)?;
    let chosen_p = policy.p_star[chosen_idx];
    let surprisal_bits = if chosen_p > 1e-15 { -chosen_p.log2() } else { 15.0 };
    let resonance = compute_token_resonance(
        surprisal_bits,
        h_meter,
        delta_h_sem,
        phi_voice,
        S_STAR_DEFAULT,
        LAMBDA_METER_DEFAULT,
        GAMMA_VOICE_DEFAULT,
    );
    let r_tau = compute_r_tau_step(
        prev_probs,
        &policy.p_star,
        surprisal_bits,
        h_meter,
        phi_voice,
        TAU_LOW_DEFAULT,
        TAU_HIGH_DEFAULT,
        S_STAR_DEFAULT,
        LAMBDA_METER_DEFAULT,
        GAMMA_VOICE_DEFAULT,
    );
    let leap = n400_leap(&policy.p_star, chosen_p);
    let (leap_regime, recoverable) = classify_n400_leap(leap);
    let crossover = detect_fast_map_crossover(prev_probs, &policy.p_star, TAU_LOW_DEFAULT, TAU_HIGH_DEFAULT);
    let chill_peak = is_chill_peak(
        surprisal_bits,
        h_meter,
        delta_h_sem,
        resonance.r_val,
        S_STAR_DEFAULT,
        0.35,
        0.25,
        1.5,
    );
    Ok(PoeticTokenEvaluation {
        phase,
        tau_max_eff,
        lambda_eff,
        policy,
        resonance,
        r_tau,
        leap,
        leap_regime,
        recoverable,
        crossover,
        chill_peak,
    })
}

/// C ABI wrapper exported for `cdylib` FFI consumers (Shim 1).
#[no_mangle]
pub extern "C" fn zoe_compute_token_resonance_f64(
    surprisal_bits: f64,
    h_meter: f64,
    delta_h_sem: f64,
    phi_voice: f64,
) -> f64 {
    compute_token_resonance(
        surprisal_bits,
        h_meter,
        delta_h_sem,
        phi_voice,
        S_STAR_DEFAULT,
        LAMBDA_METER_DEFAULT,
        GAMMA_VOICE_DEFAULT,
    )
    .r_val
}
