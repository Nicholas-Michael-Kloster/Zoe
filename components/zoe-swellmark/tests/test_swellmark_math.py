"""Tests for Zoe Swellmark mathematical engine (SPEC.md section 4)."""

from __future__ import annotations

import math
import random

import pytest

from zoe_swellmark import engine


def test_input_validation_errors() -> None:
    with pytest.raises(ValueError):
        engine.normalize_probs([])
    with pytest.raises(ValueError):
        engine.normalize_probs([1.0, float("nan")])
    with pytest.raises(ValueError):
        engine.normalize_probs([1.0, -0.1])
    with pytest.raises(ValueError):
        engine.normalize_probs([0.0, 0.0])
    with pytest.raises(ValueError):
        engine.accessible_volume([0.5, 0.4], 0.1)  # non-simplex
    with pytest.raises(ValueError):
        engine.accessible_volume([0.5, 0.5], -0.01)
    with pytest.raises(ValueError):
        engine.layer_cake_functional([0.5, 0.5], lambda u: u + 0.1)
    with pytest.raises(ValueError):
        engine.solve_capped_tsallis([1.0, 2.0, 3.0], alpha=1.0, lam=0.3, tau_max=0.5)
    with pytest.raises(ValueError):
        engine.solve_capped_tsallis([1.0, 2.0, 3.0], alpha=1.75, lam=0.3, tau_max=0.2)  # < 1/3
    with pytest.raises(ValueError):
        engine.solve_capped_tsallis([1.0, float("inf")], alpha=1.75, lam=0.3, tau_max=0.8)
    with pytest.raises(ValueError):
        engine.solve_capped_tsallis([True, 1.0], alpha=1.75, lam=0.3, tau_max=0.8)
    with pytest.raises(ValueError):
        engine.accessible_volume([0.5, 0.5], True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        engine.softmax_from_logits([1.0, 2.0], temperature=True)  # type: ignore[arg-type]


def test_structural_identity_1_cadlag_and_limits() -> None:
    p = [0.40, 0.25, 0.25, 0.10, 0.0]
    assert engine.accessible_volume(p, 0.0) == 4  # |supp(p)|
    assert engine.accessible_volume(p, 0.40) == 0  # tau == max(p)
    assert engine.accessible_volume(p, 0.55) == 0

    eps = 1e-12
    # Right-continuity at jump point tau_k = 0.25 (multiplicity 2)
    assert engine.accessible_volume(p, 0.25 + eps) == engine.accessible_volume(p, 0.25) == 1
    assert engine.accessible_volume(p, 0.25 - eps) == engine.accessible_volume(p, 0.25) + 2


def test_structural_identity_2_sharp_markov_envelope() -> None:
    for n in (7, 14, 18, 19, 49):
        uniform = [1.0 / n] * n
        assert engine.accessible_volume(uniform, 1.0 / n) == 0
        assert engine.accessible_volume(uniform, 1.0 / n) <= math.ceil(1.0 / (1.0 / n)) - 1

    rng = random.Random(42)
    for _ in range(30):
        p = engine.normalize_probs([rng.random() ** 2 for _ in range(25)])
        for k in range(1, 50):
            tau = k / 50.0
            assert engine.accessible_volume(p, tau) <= math.ceil(1.0 / tau) - 1


def test_logit_space_a_tau_parity_and_zero_extra_exp(monkeypatch: pytest.MonkeyPatch) -> None:
    for n in (2, 3, 4, 7, 14, 18, 19, 49):
        uniform_logits = [3.2] * n
        inv_n = 1.0 / n
        assert engine.a_tau_from_logits(uniform_logits, inv_n) == 0
        assert engine.a_tau_from_logits(uniform_logits, inv_n - 1e-16) == n

    # Near-tie 1e-16 splitting and underflowed tau=0.0 support
    assert engine.a_tau_from_logits([0.0, 1e-16, -1e-16], 1.0 / 3.0) == 2
    assert engine.a_tau_from_logits([-1000.0, 1000.0], 0.0) == 1

    logits = [4.1, 2.7, 2.7, 1.3, 0.4, -0.9, -2.5]
    probs = engine.softmax_from_logits(logits)
    taus = [0.0, 0.01, 0.05, 0.1, 0.14, 0.25, 0.5, 1.0]

    exp_calls = 0
    real_exp = math.exp

    def counted_exp(x: float) -> float:
        nonlocal exp_calls
        exp_calls += 1
        return real_exp(x)

    monkeypatch.setattr(engine.math, "exp", counted_exp)
    got_list = engine.a_tau_from_logits(logits, taus)
    assert exp_calls == len(logits)  # Zero extra exp() calls across all 8 taus!
    expected = [engine.accessible_volume(probs, t) for t in taus]
    assert got_list == expected

    exp_calls = 0
    got_scalar = engine.a_tau_from_logits(logits, 0.1)
    assert exp_calls == len(logits)
    assert got_scalar == engine.accessible_volume(probs, 0.1)


def test_structural_identities_3_and_4_layer_cake_projections() -> None:
    # Includes multiple exact zeros to test sparse-safe (0, t_pos_min] tanh-sinh path.
    probs = [0.0, 0.0, 0.42, 0.27, 0.18, 0.09, 0.04]

    # Identity 3: Unit normalization
    unit_int = engine.integrate_layer_cake_piecewise(probs, lambda _t: 1.0)
    assert abs(unit_int - 1.0) < 1e-12
    assert abs(engine.layer_cake_functional(probs, lambda u: u) - 1.0) < 1e-12

    # Identity 4a: Gini purity
    gini_direct = sum(p * p for p in probs)
    gini_int = engine.integrate_layer_cake_piecewise(probs, lambda t: 2.0 * t)
    gini_lc = engine.layer_cake_functional(probs, lambda u: u * u)
    assert abs(gini_int - gini_direct) < 1e-12
    assert abs(gini_lc - gini_direct) < 1e-12

    # Identity 4b: Shannon entropy
    shannon_direct = -sum(p * math.log(p) for p in probs if p > 0.0)
    shannon_int = engine.integrate_layer_cake_piecewise(probs, lambda t: -math.log(t) - 1.0)
    shannon_lc = engine.layer_cake_functional(probs, lambda u: 0.0 if u == 0.0 else -u * math.log(u))
    assert abs(shannon_int - shannon_direct) < 1e-12
    assert abs(shannon_lc - shannon_direct) < 1e-12

    # Identity 4c: Tsallis power sums across q in (0, 1) and q > 1
    for q in (0.2, 0.5, 1.5, 2.0, 4.0):
        power_direct = sum(p ** q for p in probs if p > 0.0)
        power_int = engine.integrate_layer_cake_piecewise(probs, lambda t, q=q: q * (t ** (q - 1.0)))
        power_lc = engine.layer_cake_functional(probs, lambda u, q=q: 0.0 if u == 0.0 else u ** q)
        assert abs(power_int - power_direct) < 1e-12
        assert abs(power_lc - power_direct) < 1e-12
        if q != 1.0:
            s_q_direct = (1.0 - power_direct) / (q - 1.0)
            s_q_int = (1.0 - power_int) / (q - 1.0)
            assert abs(s_q_int - s_q_direct) < 1e-12


def test_structural_identity_5_schur_concavity_majorization() -> None:
    q = [0.62, 0.22, 0.11, 0.05]
    # Robin Hood transfer: move 0.14 from coordinate 0 to coordinate 3
    p = [0.48, 0.22, 0.11, 0.19]
    assert engine.is_majorized_by(p, q)
    assert not engine.is_majorized_by(q, p)
    assert max(p) < max(q)
    assert engine.accessible_volume(p, 0.12) >= engine.accessible_volume(q, 0.12)

    shannon = lambda u: 0.0 if u == 0.0 else -u * math.log(u)
    assert engine.layer_cake_functional(p, shannon) > engine.layer_cake_functional(q, shannon)
    tsallis_15 = lambda u: 0.0 if u == 0.0 else (u - (u ** 1.5)) / 0.5
    assert engine.layer_cake_functional(p, tsallis_15) > engine.layer_cake_functional(q, tsallis_15)
    assert -engine.layer_cake_functional(p, lambda u: u * u) > -engine.layer_cake_functional(
        q, lambda u: u * u
    )
    assert engine.k_band(p, 0.08, 0.45) > engine.k_band(q, 0.08, 0.45)


def test_bandpass_integral_parity() -> None:
    probs = [0.35, 0.24, 0.20, 0.13, 0.08]
    tau_min, tau_max = 0.10, 0.28
    kb = engine.k_band(probs, tau_min, tau_max)
    kb_num = engine.integrate_layer_cake_piecewise(
        probs,
        lambda t: 1.0 if tau_min <= t <= tau_max else 0.0,
        breakpoints=(tau_min, tau_max),
    )
    assert abs(kb - kb_num) < 1e-12

    alpha = 1.75
    bt = engine.bandpass_tsallis_entropy(probs, alpha=alpha, tau_max=tau_max)
    bt_num = engine.integrate_layer_cake_piecewise(
        probs,
        lambda t: ((1.0 - alpha * (t ** (alpha - 1.0))) / (alpha - 1.0)) if t <= tau_max else 0.0,
        breakpoints=(tau_max,),
    )
    assert abs(bt - bt_num) < 1e-12


def test_solve_capped_tsallis_kkt_and_extreme_regimes() -> None:
    Q = [2.5, 1.9, 1.4, 0.9, 0.4, 0.1, -0.5]
    res = engine.solve_capped_tsallis(Q, alpha=1.75, lam=0.35, tau_max=0.25)
    assert res.sum_error < 1e-12
    assert res.kkt_max_residual < 1e-12
    assert all(0.0 <= p <= 0.25 + 1e-15 for p in res.probs)
    # Universal zero sub-support leak when Q(x) <= mu
    for q_val, p_val in zip(Q, res.probs):
        if q_val <= res.mu:
            assert p_val == 0.0

    # Shift invariance at |Q| ~ 1e8
    Q_shifted = [q + 1e8 for q in Q]
    res_shifted = engine.solve_capped_tsallis(Q_shifted, alpha=1.75, lam=0.35, tau_max=0.25)
    assert max(abs(a - b) for a, b in zip(res.probs, res_shifted.probs)) < 1e-12
    assert res_shifted.kkt_max_residual < 1e-12

    # Near-Shannon alpha -> 1+
    res_alpha = engine.solve_capped_tsallis(Q, alpha=1.0 + 1e-12, lam=0.35, tau_max=0.25)
    assert res_alpha.sum_error < 1e-12
    assert res_alpha.kkt_max_residual < 1e-12

    # Ultra-small lambda with tied plateaus & distinct interior
    res_tiny = engine.solve_capped_tsallis([2.5, 2.5, 0.8, 0.1], alpha=1.75, lam=1e-10, tau_max=0.4)
    assert res_tiny.sum_error < 1e-12
    assert res_tiny.kkt_max_residual < 1e-12

    # Exact lam = 0 water-filling
    res_wf = engine.solve_capped_tsallis([3.0, 2.0, 2.0, 0.5], alpha=1.75, lam=0.0, tau_max=0.4)
    assert res_wf.sum_error < 1e-12
    assert abs(res_wf.probs[0] - 0.4) < 1e-12
    assert abs(res_wf.probs[1] - 0.3) < 1e-12
    assert abs(res_wf.probs[2] - 0.3) < 1e-12
    assert res_wf.probs[3] == 0.0


def test_challenger_kkt_and_quadrature_repairs() -> None:
    # 1. Interior solution with alpha -> 1+ and |Q| ~ 1e12 (shift-invariant KKT)
    q_int = [2.9, 2.3, 1.7, 1.1, 0.5, -0.4, -1.8, -3.5]
    for q_vec, alpha, lam in (
        (q_int, 1.0 + 1e-12, 0.35),
        ([1e8 + v for v in q_int], 1.0 + 1e-9, 0.35),
        ([1e12 + v for v in [2.5, 1.8, 1.2, 0.9, 0.4, 0.1]], 1.0 + 1e-10, 0.35),
    ):
        res = engine.solve_capped_tsallis(q_vec, alpha=alpha, lam=lam, tau_max=0.30 if len(q_vec) == 8 else 0.25)
        assert res.sum_error < 1e-12
        assert res.kkt_max_residual < 1e-12

    # 2. err > 0 plateau (alpha=12, lam=1e-10, tau_max=0.25)
    q_zipf12 = [2.5 / ((i + 1) ** 0.7) for i in range(12)]
    res_plat = engine.solve_capped_tsallis(q_zipf12, alpha=12.0, lam=1e-10, tau_max=0.25)
    assert res_plat.sum_error < 1e-12
    assert res_plat.kkt_max_residual < 1e-12
    assert res_plat.support_size == 4

    # 3. Smooth alpha >= 5, lam=10, tau_max=1.0 sub-ULP sensitivity distribution
    for alpha in (5.0, 12.0):
        res_sm = engine.solve_capped_tsallis(q_zipf12, alpha=alpha, lam=10.0, tau_max=1.0)
        assert res_sm.sum_error < 1e-12
        assert res_sm.kkt_max_residual < 1e-12

    # 4. Underflowed positive roots at alpha -> 1+ and small lam (including lam=1e-12)
    for alpha, lam in ((1.0 + 1e-10, 1e-5), (1.0 + 1e-10, 1e-12), (1.0 + 1e-7, 1e-8)):
        res_uf = engine.solve_capped_tsallis(q_zipf12, alpha=alpha, lam=lam, tau_max=0.25)
        assert res_uf.sum_error < 1e-12
        assert res_uf.kkt_max_residual < 1e-12

    # 5. Exact zero tail leak on critique plateau
    res_crit = engine.solve_capped_tsallis([2.4, 1.9, 1.5, 1.1, 0.7, 0.3], alpha=1.75, lam=0.35, tau_max=0.25)
    assert res_crit.support_size == 4
    assert res_crit.probs[4] == 0.0

    # 6. Geometric subdivision and q=0.05 tanh-sinh quadrature accuracy (< 1e-12)
    p_tiny = [1e-12, 0.499999999999, 0.5, 0.0]
    shannon_exact = -sum(p * math.log(p) for p in p_tiny if p > 0.0)
    assert abs(engine.integrate_layer_cake_piecewise(p_tiny, lambda t: -math.log(t) - 1.0) - shannon_exact) < 1e-12
    for q in (0.2, 0.5, 1.5):
        exact_q = sum(p ** q for p in p_tiny if p > 0.0)
        got_q = engine.integrate_layer_cake_piecewise(p_tiny, lambda t, q=q: q * (t ** (q - 1.0)))
        assert abs(got_q - exact_q) < 1e-12

    p_dense = engine.normalize_probs([1.0 / (k + 1) for k in range(15)])
    exact_005 = sum(p ** 0.05 for p in p_dense)
    got_005 = engine.integrate_layer_cake_piecewise(p_dense, lambda t: 0.05 * (t ** -0.95))
    assert abs(got_005 - exact_005) < 1e-12


def test_trajectory_small_vocab_crystallize_and_json_inf() -> None:
    for q_small in ([2.5], [2.5, 1.0], [2.5, 1.0, 0.5]):
        traj = engine.run_trajectory(q_small, t_bridge=2, t_horizon=10)
        assert abs(sum(traj["final_probs"]) - 1.0) < 1e-12
        assert "deliberation_required_any" in traj
        if len(q_small) == 1:
            assert traj["steps"][0]["evidence_gap"] is None


def test_pareto_benchmark_zipfian_guarantees() -> None:
    report = engine.run_pareto_benchmark()
    pol = report["policies"]
    assert pol["softmax_t1"]["tail_leak_pct"] > 0.0
    assert pol["softmax_t2_5"]["tail_leak_pct"] > 0.0
    assert pol["bandpass_p_star"]["tail_leak_pct"] == 0.0
    assert pol["bandpass_p_star"]["p_max"] <= report["tau_max"] + 1e-12
    assert pol["bandpass_p_star"]["expected_q"] > pol["softmax_t1"]["expected_q"]
    assert pol["bandpass_p_star"]["expected_q"] > pol["softmax_t2_5"]["expected_q"]
    assert pol["bandpass_p_star"]["k_band"] > pol["softmax_t1"]["k_band"]
    assert pol["bandpass_p_star"]["k_band"] > pol["softmax_t2_5"]["k_band"]
    assert pol["bandpass_p_star"]["k_band"] > pol["min_p"]["k_band"]
    assert pol["bandpass_p_star"]["k_band"] > pol["sparsemax_entmax"]["k_band"]


def test_closed_loop_trajectory_and_abstain_gate() -> None:
    Q = [3.2, 2.1, 1.7, 1.3, 0.9, 0.6, 0.2]
    traj = engine.run_trajectory(Q, t_bridge=3, t_horizon=6, verification_margin=0.35)
    assert traj["abstained"] is False
    sub_stages = [s["sub_stage"] for s in traj["steps"]]
    assert sub_stages[0] == "concept"
    assert sub_stages[3] == "draft"
    assert sub_stages[6] == "polish"
    # Converges cleanly onto Rule-of-One winner at t_horizon
    assert abs(traj["final_probs"][0] - 1.0) < 1e-12

    # Low evidence gap triggers deliberation hold
    close_q = [2.05, 2.00, 1.6, 1.2, 0.8]
    hold = engine.step_trajectory_policy(close_q, step=5, t_bridge=3, t_horizon=6, verification_margin=0.35)
    assert hold.deliberation_required is True
    assert hold.tau_max_t < 1.0

    # Standalone Abstain Gate
    gate = engine.check_abstain_gate([0.2, 0.2, 0.2, 0.2, 0.2], tau_min=0.25)
    assert gate.abstain is True
    assert gate.action == "ABSTAIN_AND_WIDEN"

    # Closed-loop Abstain Gate inside trajectory when craft_floor > max(p_t)
    abstained_traj = engine.run_trajectory(Q, t_bridge=2, t_horizon=4, craft_floor=0.30)
    assert abstained_traj["abstained"] is True
    assert abstained_traj["steps"][0]["abstain_gate"]["action"] == "ABSTAIN_AND_WIDEN"
