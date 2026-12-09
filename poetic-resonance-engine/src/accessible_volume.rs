//! Accessible Volume A_tau(p), N400 Competitor Leap, Fast-Map Crossover,
//! and Closed-Form Capped-Tsallis Bandpass KKT Solver p*(x) (EQ-01, EQ-09, EQ-11).
//! Organization: Nuclide Research (nuclide-research.com)

pub fn fsum(values: &[f64]) -> f64 {
    let mut partials: [f64; 64] = [0.0; 64];
    let mut n_partials: usize = 0;

    for &val in values {
        let mut x = val;
        if !x.is_finite() {
            return x;
        }
        let mut i = 0usize;
        for j in 0..n_partials {
            let mut y = partials[j];
            if x.abs() < y.abs() {
                std::mem::swap(&mut x, &mut y);
            }
            let hi = x + y;
            let lo = y - (hi - x);
            if lo != 0.0 {
                partials[i] = lo;
                i += 1;
            }
            x = hi;
        }
        if i < 64 {
            partials[i] = x;
            i += 1;
        } else {
            partials[63] += x;
        }
        n_partials = i;
    }

    let mut total = 0.0;
    for k in 0..n_partials {
        total += partials[k];
    }
    total
}

/// Strict superlevel-set cardinality A_tau(p) = sum_x 1[p(x) > tau].
pub fn accessible_volume(probs: &[f64], tau: f64) -> usize {
    probs.iter().filter(|&&p| p.is_finite() && p > tau).count()
}

/// Exact integer N400 Competitor Leap: Leap(w_t) = A_{p_t(w_t)}(p_t) (by probability).
pub fn n400_leap(probs: &[f64], chosen_prob: f64) -> usize {
    n400_leap_at_prob(probs, chosen_prob)
}

/// Unambiguous N400 Competitor Leap by chosen probability (shared signature with zoe_edge_core).
pub fn n400_leap_at_prob(probs: &[f64], chosen_prob: f64) -> usize {
    accessible_volume(probs, chosen_prob)
}

/// Unambiguous N400 Competitor Leap by token index (shared signature with zoe_edge_core).
pub fn n400_leap_at_index(probs: &[f64], chosen_idx: usize) -> usize {
    accessible_volume(probs, probs[chosen_idx])
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LeapRegime {
    Cliche,
    ConventionalPivot,
    SweetSpotPoeticTurn,
    HighDivergence,
}

pub fn classify_n400_leap(leap: usize) -> (LeapRegime, bool) {
    match leap {
        0 => (LeapRegime::Cliche, true),
        1..=4 => (LeapRegime::ConventionalPivot, true),
        5..=50 => (LeapRegime::SweetSpotPoeticTurn, true),
        _ => (LeapRegime::HighDivergence, false),
    }
}

/// Fast-Map Crossover (EQ-11): low-bar possibilities contract while high-bar crystallizes from 0.
pub fn detect_fast_map_crossover(
    prev_probs: &[f64],
    curr_probs: &[f64],
    tau_low: f64,
    tau_high: f64,
) -> bool {
    let a_low_prev = accessible_volume(prev_probs, tau_low) as isize;
    let a_low_curr = accessible_volume(curr_probs, tau_low) as isize;
    let a_high_prev = accessible_volume(prev_probs, tau_high);
    let a_high_curr = accessible_volume(curr_probs, tau_high);
    (a_low_prev - a_low_curr > 0) && (a_high_prev == 0) && (a_high_curr >= 1)
}

#[derive(Debug, Clone)]
pub struct BandpassKktSolution {
    pub p_star: Vec<f64>,
    pub mu_star: f64,
    pub kkt_residual: f64,
    pub support_size: usize,
    pub capped_count: usize,
    pub tail_leak: f64,
}

fn eval_shifted(
    q_shift: &[f64],
    alpha: f64,
    lam: f64,
    tau_max: f64,
    mu: f64,
) -> (Vec<f64>, f64, f64) {
    let inv_am1 = 1.0 / (alpha - 1.0);
    let scale = (alpha - 1.0) / (alpha * lam);
    let sat_gap = (alpha * lam / (alpha - 1.0)) * tau_max.powf(alpha - 1.0);
    let mut p = Vec::with_capacity(q_shift.len());
    let mut dp = Vec::with_capacity(q_shift.len());
    for &qs in q_shift {
        let gap = qs - mu;
        if gap <= 0.0 {
            p.push(0.0);
            dp.push(0.0);
        } else if gap >= sat_gap {
            p.push(tau_max);
            dp.push(0.0);
        } else {
            let base = scale * gap;
            let val = base.powf(inv_am1).min(tau_max);
            let dval = -inv_am1 * scale * base.powf(inv_am1 - 1.0);
            p.push(val);
            dp.push(if dval.is_finite() { dval } else { 0.0 });
        }
    }
    (p.clone(), fsum(&p), fsum(&dp))
}

/// Closed-form Capped-Tsallis Bandpass KKT solver p*(x) (EQ-09) with integral plateau handling.
pub fn solve_bandpass_kkt(
    q: &[f64],
    alpha: f64,
    lam: f64,
    tau_max: f64,
) -> Result<BandpassKktSolution, &'static str> {
    let n = q.len();
    if n == 0 {
        return Err("empty score vector");
    }
    if !alpha.is_finite() || alpha <= 1.0 {
        return Err("alpha must be > 1");
    }
    if !lam.is_finite() || lam <= 0.0 {
        return Err("lam must be > 0");
    }
    if !tau_max.is_finite() || tau_max <= 0.0 || tau_max > 1.0 {
        return Err("tau_max must be in (0, 1]");
    }
    if (n as f64) * tau_max + 1e-12 < 1.0 {
        return Err("infeasible n * tau_max < 1");
    }
    let mut q_max = q[0];
    let mut q_min = q[0];
    for &v in q {
        if !v.is_finite() {
            return Err("non-finite score");
        }
        if v > q_max { q_max = v; }
        if v < q_min { q_min = v; }
    }
    let q_shift: Vec<f64> = q.iter().map(|&v| v - q_max).collect();
    let sat_gap = (alpha * lam / (alpha - 1.0)) * tau_max.powf(alpha - 1.0);

    if ((n as f64) * tau_max - 1.0).abs() <= 1e-12 {
        return Ok(BandpassKktSolution {
            p_star: vec![tau_max; n],
            mu_star: q_min - sat_gap,
            kkt_residual: 0.0,
            support_size: n,
            capped_count: n,
            tail_leak: 0.0,
        });
    }

    let mut lo = (q_min - q_max) - sat_gap - 1.0;
    let mut hi = 0.0;
    for _ in 0..64 {
        let (_, s_lo, _) = eval_shifted(&q_shift, alpha, lam, tau_max, lo);
        if s_lo >= 1.0 {
            break;
        }
        lo -= (sat_gap + 1.0) * 2.0;
    }

    let mut best_mu = 0.5 * (lo + hi);
    let mut best_err = f64::INFINITY;
    for _ in 0..120 {
        let mid = 0.5 * (lo + hi);
        let (_, s_mid, _) = eval_shifted(&q_shift, alpha, lam, tau_max, mid);
        let err = (s_mid - 1.0).abs();
        if err < best_err {
            best_err = err;
            best_mu = mid;
        }
        if err <= 1e-15 {
            best_mu = mid;
            break;
        }
        if s_mid > 1.0 { lo = mid; } else { hi = mid; }
        if (hi - lo).abs() <= 1e-15 * (1.0 + mid.abs()) {
            break;
        }
    }

    let mut mu = best_mu;
    for _ in 0..12 {
        let (_, s_val, ds_val) = eval_shifted(&q_shift, alpha, lam, tau_max, mu);
        let err = (s_val - 1.0).abs();
        if err <= 1e-15 || ds_val.abs() <= 1e-18 {
            break;
        }
        let step = (s_val - 1.0) / ds_val;
        let mut cand = mu - step;
        if !cand.is_finite() || cand <= lo || cand >= hi {
            cand = mu - 0.5 * step;
        }
        if cand.is_finite() && cand > lo && cand < hi {
            let (_, s_cand, _) = eval_shifted(&q_shift, alpha, lam, tau_max, cand);
            if (s_cand - 1.0).abs() < err {
                mu = cand;
                if s_cand > 1.0 { lo = cand; } else { hi = cand; }
                continue;
            }
        }
        break;
    }

    let (p_star, _, _) = eval_shifted(&q_shift, alpha, lam, tau_max, mu);
    let support_size = p_star.iter().filter(|&&v| v > 0.0).count();
    let capped_count = p_star.iter().filter(|&&v| (v - tau_max).abs() <= 1e-12).count();
    let mu_star = mu + q_max;
    /* Exact KKT zeroes out all candidates with q_i <= mu_star => 0.0% tail leak. */
    let tail_leak = fsum(
        &q.iter()
            .zip(p_star.iter())
            .filter(|(&qi, _)| qi <= mu_star)
            .map(|(_, &pi)| pi)
            .collect::<Vec<_>>(),
    );
    let mut kkt_residual = 0.0_f64;
    for (&qv, &pv) in q.iter().zip(p_star.iter()) {
        let res = if pv <= 0.0 {
            (qv - mu_star).max(0.0)
        } else if pv >= tau_max - 1e-14 {
            (-(qv - mu_star - sat_gap)).max(0.0)
        } else {
            (qv - mu_star - (alpha * lam / (alpha - 1.0)) * pv.powf(alpha - 1.0)).abs()
        };
        if res > kkt_residual {
            kkt_residual = res;
        }
    }
    Ok(BandpassKktSolution {
        p_star,
        mu_star,
        kkt_residual,
        support_size,
        capped_count,
        tail_leak,
    })
}
