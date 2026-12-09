pub mod accessible_volume;
pub mod resonance;

#[cfg(test)]
mod tests {
    use crate::accessible_volume::{
        accessible_volume, classify_n400_leap, detect_fast_map_crossover, fsum, n400_leap,
        solve_bandpass_kkt, LeapRegime,
    };
    use crate::resonance::{
        compute_r_tau_sequence, compute_r_tau_step, compute_token_resonance, evaluate_poetic_token,
        is_chill_peak, TrajectoryPhase, GAMMA_VOICE_DEFAULT, LAMBDA_METER_DEFAULT, S_STAR_DEFAULT,
        TAU_HIGH_DEFAULT, TAU_LOW_DEFAULT,
    };

    #[test]
    fn test_goldilocks_peak_at_s_star() {
        let peak = compute_token_resonance(
            S_STAR_DEFAULT, 0.0, 1.0, 1.0, S_STAR_DEFAULT, LAMBDA_METER_DEFAULT, GAMMA_VOICE_DEFAULT,
        );
        let low = compute_token_resonance(
            2.0, 0.0, 1.0, 1.0, S_STAR_DEFAULT, LAMBDA_METER_DEFAULT, GAMMA_VOICE_DEFAULT,
        );
        let high = compute_token_resonance(
            14.0, 0.0, 1.0, 1.0, S_STAR_DEFAULT, LAMBDA_METER_DEFAULT, GAMMA_VOICE_DEFAULT,
        );
        assert!((peak.r_100 - 100.0).abs() < 1e-12);
        assert!(peak.r_val > low.r_val && peak.r_val > high.r_val);
        assert!(is_chill_peak(S_STAR_DEFAULT, 0.1, 0.8, peak.r_val, S_STAR_DEFAULT, 0.35, 0.25, 1.5));
    }

    #[test]
    fn test_n400_leap_and_fast_map_crossover() {
        let prev = vec![0.10; 10]; // A_0.02 = 10, A_0.25 = 0
        let curr = vec![0.60, 0.20, 0.10, 0.05, 0.05, 0.0, 0.0, 0.0, 0.0, 0.0]; // A_0.02 = 5, A_0.25 = 1
        assert_eq!(accessible_volume(&prev, TAU_LOW_DEFAULT), 10);
        assert!(detect_fast_map_crossover(&prev, &curr, TAU_LOW_DEFAULT, TAU_HIGH_DEFAULT));
        let r_tau = compute_r_tau_step(
            &prev, &curr, 5.5, 0.1, 0.8, TAU_LOW_DEFAULT, TAU_HIGH_DEFAULT,
            S_STAR_DEFAULT, LAMBDA_METER_DEFAULT, GAMMA_VOICE_DEFAULT,
        );
        assert!(r_tau > 0.0);
        assert!((compute_r_tau_sequence(&[r_tau, r_tau]) - 2.0 * r_tau).abs() < 1e-12);
        assert_eq!(n400_leap(&curr, 0.60), 0);
        assert_eq!(classify_n400_leap(0), (LeapRegime::Cliche, true));
        assert_eq!(classify_n400_leap(12), (LeapRegime::SweetSpotPoeticTurn, true));
        assert_eq!(classify_n400_leap(60), (LeapRegime::HighDivergence, false));
    }

    #[test]
    fn test_diverge_to_crystallize_and_kkt_plateau() {
        let q = vec![4.2, 3.5, 2.9, 2.3, 1.8, 1.1, 0.8, 0.4];
        let prev = vec![0.125; 8];
        let div = evaluate_poetic_token(
            &q, &prev, 1, 2, 10, false, false, 2.0, 0.6, 0.35, 8.0, 0.4, 0.1, 0.7, 0.8,
        ).unwrap();
        assert_eq!(div.phase, TrajectoryPhase::Diverge);
        assert!((fsum(&div.policy.p_star) - 1.0).abs() < 1e-12);
        assert_eq!(div.policy.tail_leak, 0.0);

        let cry = evaluate_poetic_token(
            &q, &prev, 0, 8, 10, true, true, 2.0, 0.6, 0.35, 8.0, 0.4, 0.1, 0.9, 0.9,
        ).unwrap();
        assert_eq!(cry.phase, TrajectoryPhase::Crystallize);
        assert!(cry.tau_max_eff >= 0.82);
        assert!((fsum(&cry.policy.p_star) - 1.0).abs() < 1e-12);

        let plat = solve_bandpass_kkt(&[4.2, 3.5, 2.9, 2.3, 1.8, 1.1], 6.0, 0.5, 0.25).unwrap();
        assert!((fsum(&plat.p_star) - 1.0).abs() < 1e-12);
        assert_eq!(plat.capped_count, 4);
        assert!(plat.kkt_residual < 1e-12);

        let peak = solve_bandpass_kkt(&[100.0, 0.0, 0.0], 2.0, 1.0, 1.0).unwrap();
        assert!((peak.p_star[0] - 1.0).abs() < 1e-12);
        assert!(peak.kkt_residual < 1e-12);
    }

    #[test]
    fn test_n400_unambiguous_signatures() {
        use crate::accessible_volume::{n400_leap_at_index, n400_leap_at_prob};
        let p = [0.45, 0.22, 0.15, 0.08, 0.05, 0.03, 0.02];
        assert_eq!(n400_leap_at_index(&p, 2), 2);
        assert_eq!(n400_leap_at_prob(&p, 0.15), 2);
    }
}
