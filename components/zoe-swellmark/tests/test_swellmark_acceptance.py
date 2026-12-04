"""Independent black-box acceptance tests for Zoe Swellmark (Core + Global Plugin CLI).

Covers:
- End-to-end CLI subprocess checks for both `zoe_swellmark.cli` and `swellmark.py`
  across all 7 subcommands (`bandpass`, `trajectory`, `benchmark`, `resonance`,
  `critique`, `lint`, `council`), including constitutional metadata, zero U+2014
  em dashes, and canonical ASCII equations.
- Upgraded `R_tau(w)` sequence with N400 Leap (0 vs 5..50), Fast-Map Crossover,
  Polysemy (3..15) vs Word Salad (0) vs Cliche (1), and zero-extra-exponential
  `a_tau_from_logits` verification across 50 thresholds.
- All 5 Structural Identities verified to < 1e-12.
- Exact Capped-Tsallis KKT `p*` (`alpha=1+1e-9`, `1.75`, `2.0`, `lam=1e-12`,
  `Q ~ 1e8`), Closed-Loop `Diverge -> Crystallize` + `craft_floor` Abstain gate,
  and Zipfian Pareto benchmark superiority.
- Lively, original Creative Director scenarios: 10 Design Laws (pass + fail),
  4-Part Critique Master Template, 3-Mode Density Dial, and Measured-Confidence
  hype-qualifier linter.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys

import pytest

from zoe_swellmark import (
    CANONICAL_EQUATIONS,
    CONSTITUTIONAL_INVARIANTS,
    DESIGN_LAWS,
    S_STAR_DEFAULT,
    WordStepState,
    a_tau_from_logits,
    accessible_volume,
    bandpass_tsallis_entropy,
    check_abstain_gate,
    classify_semantic_regime,
    compute_r_tau_sequence,
    compute_r_tau_step,
    compute_token_resonance,
    detect_fast_map_crossover,
    evaluate_density_dial,
    evaluate_design_laws,
    generate_design_critique,
    integrate_layer_cake_piecewise,
    is_chill_peak,
    is_majorized_by,
    k_band,
    layer_cake_functional,
    lint_hype_qualifiers,
    n400_leap,
    normalize_probs,
    run_pareto_benchmark,
    run_trajectory,
    score_text_resonance,
    softmax_from_logits,
    solve_capped_tsallis,
    step_trajectory_policy,
)

PYTHON_BIN = "/home/cowboy/security-tools/bin/python3"
MONOREPO_SRC = "/media/cowboy/research/zoe-monorepo/components/zoe-swellmark/src"
PLUGIN_CLI = "/home/cowboy/.gemini/config/plugins/zoe-swellmark/scripts/swellmark.py"

EXPECTED_ASCII_EQ = (
    "A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau],    "
    "K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)"
)


def _run_cli(runner: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if runner == "module":
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{MONOREPO_SRC}:{existing}" if existing else MONOREPO_SRC
        cmd = [PYTHON_BIN, "-m", "zoe_swellmark.cli", *args]
    elif runner == "plugin":
        cmd = [PYTHON_BIN, PLUGIN_CLI, *args]
    else:
        raise ValueError(f"Unknown runner: {runner}")
    return subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)


def _assert_constitutional(meta: dict) -> None:
    for key, val in CONSTITUTIONAL_INVARIANTS.items():
        assert meta[key] == val, f"Constitutional mismatch for {key}: {meta[key]!r} != {val!r}"


def _assert_no_em_dash(text: str) -> None:
    assert chr(0x2014) not in text


# ---------------------------------------------------------------------------
# 1. End-to-End CLI Subprocess Acceptance Tests (Both Entrypoints)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("runner", ["module", "plugin"])
def test_cli_all_subcommands_end_to_end(runner: str, tmp_path: Path) -> None:
    # 1. bandpass (--q, --probs, --logits)
    r_q = _run_cli(runner, ["bandpass", "--q", "2.4,1.9,1.2,0.7,0.2", "--tau-max", "0.35", "--json"])
    assert r_q.returncode == 0, r_q.stderr
    _assert_no_em_dash(r_q.stdout)
    p_q = json.loads(r_q.stdout)
    assert p_q["input_kind"] == "q"
    assert p_q["equation"] == EXPECTED_ASCII_EQ
    assert abs(sum(p_q["policy"]["probs"]) - 1.0) < 1e-12
    _assert_constitutional(p_q["constitutional"])

    r_probs = _run_cli(runner, ["bandpass", "--probs", "[0.4, 0.3, 0.2, 0.1]", "--json"])
    assert r_probs.returncode == 0, r_probs.stderr
    p_probs = json.loads(r_probs.stdout)
    assert p_probs["input_kind"] == "probs"
    assert p_probs["a_tau_min"] == 4
    _assert_constitutional(p_probs["constitutional"])

    r_logits = _run_cli(runner, ["bandpass", "--logits", "3.0,2.0,1.0,0.0", "--json"])
    assert r_logits.returncode == 0, r_logits.stderr
    p_logits = json.loads(r_logits.stdout)
    assert p_logits["input_kind"] == "logits"
    assert p_logits["equation"] == EXPECTED_ASCII_EQ
    _assert_constitutional(p_logits["constitutional"])

    # 2. trajectory
    r_traj = _run_cli(
        runner,
        ["trajectory", "--q", "3.1,2.2,1.6,1.1,0.5,0.2", "--t-bridge", "2", "--t-horizon", "5", "--json"],
    )
    assert r_traj.returncode == 0, r_traj.stderr
    _assert_no_em_dash(r_traj.stdout)
    p_traj = json.loads(r_traj.stdout)
    assert p_traj["final_stage"] == "polish"
    assert p_traj["abstained"] is False
    _assert_constitutional(p_traj["constitutional"])

    # 3. benchmark
    r_bench = _run_cli(runner, ["benchmark", "--json"])
    assert r_bench.returncode == 0, r_bench.stderr
    _assert_no_em_dash(r_bench.stdout)
    p_bench = json.loads(r_bench.stdout)
    assert p_bench["equations"]["ascii"] == EXPECTED_ASCII_EQ
    assert p_bench["policies"]["bandpass_p_star"]["tail_leak_pct"] == 0.0
    _assert_constitutional(p_bench["constitutional"])

    # 4. resonance (--text and --file)
    poem = "Cedar rain settles along quiet slate,\nLantern mist drifts past the tidal gate."
    r_res = _run_cli(runner, ["resonance", "--text", poem, "--json"])
    assert r_res.returncode == 0, r_res.stderr
    _assert_no_em_dash(r_res.stdout)
    p_res = json.loads(r_res.stdout)
    assert p_res["word_count"] == 13
    assert p_res["r_total"] > 0.0
    assert p_res["r_tau_total"] > 0.0
    _assert_constitutional(p_res["constitutional"])

    poem_file = tmp_path / "verse.txt"
    poem_file.write_text(poem, encoding="utf-8")
    r_res_f = _run_cli(runner, ["resonance", "--file", str(poem_file), "--json"])
    assert r_res_f.returncode == 0
    assert json.loads(r_res_f.stdout)["r_total"] == pytest.approx(p_res["r_total"], rel=1e-12)

    # 5. critique
    spec_file = tmp_path / "studio_spec.json"
    spec_file.write_text(
        json.dumps(
            {
                "title": "Saltwater Meridian",
                "mode": "luxury",
                "scope": "screen",
                "stage": "draft",
                "focal_points": 1,
                "h1_body_ratio": 2.2,
                "type_levels": 3,
                "unnecessary_elements": 0,
                "group_gap_px": 32,
                "item_gap_px": 12,
                "chunks": 5,
                "contrast_ratio": 7.1,
                "line_length_ch": 60,
                "line_height": 1.6,
                "token_inconsistencies": 0,
                "min_target_px": 48,
                "primary_cta_count": 1,
            }
        ),
        encoding="utf-8",
    )
    r_crit = _run_cli(
        runner,
        [
            "critique",
            "--spec-json",
            str(spec_file),
            "--text",
            "Saltwind gathers over basalt shelves while clear instruments measure the tide.",
            "--json",
        ],
    )
    assert r_crit.returncode == 0, r_crit.stderr
    _assert_no_em_dash(r_crit.stdout)
    p_crit = json.loads(r_crit.stdout)
    assert "part_1_context_and_brief" in p_crit
    assert "part_2_what_why_how" in p_crit
    assert "part_3_triage_matrix" in p_crit
    assert "part_4_action_log_and_autonomy" in p_crit
    _assert_constitutional(p_crit["constitutional"])

    # 6. lint (clean -> 0, strict dirty -> 1)
    r_lint_ok = _run_cli(runner, ["lint", "--text", "Measured craft holds steady cadence.", "--strict", "--json"])
    assert r_lint_ok.returncode == 0
    assert json.loads(r_lint_ok.stdout)["clean"] is True

    dirty_copy = f"Revolutionary craft {chr(0x2014)} 100% guaranteed."
    r_lint_fail = _run_cli(runner, ["lint", "--text", dirty_copy, "--strict", "--json"])
    assert r_lint_fail.returncode == 1
    p_lint_fail = json.loads(r_lint_fail.stdout)
    assert p_lint_fail["clean"] is False
    assert p_lint_fail["em_dash_count"] == 1
    assert any(f["phrase"].lower() == "100% guaranteed" for f in p_lint_fail["findings"])

    # 7. council
    r_council = _run_cli(runner, ["council", "--json"])
    assert r_council.returncode == 0, r_council.stderr
    _assert_no_em_dash(r_council.stdout)
    p_council = json.loads(r_council.stdout)
    roles = p_council["council"]["role_assignments"]
    assert roles["lead"]["name"] == "zoe" and roles["lead"]["coords"] == [0, 0]
    assert roles["support"]["name"] == "sage" and roles["support"]["coords"] == [-1, 1]
    assert roles["verifier"]["name"] == "mono" and roles["verifier"]["coords"] == [2, -1]
    assert p_council["equations"]["ascii"] == EXPECTED_ASCII_EQ
    _assert_constitutional(p_council["constitutional"])


@pytest.mark.parametrize("runner", ["module", "plugin"])
def test_cli_invalid_inputs_exit_code_2(runner: str) -> None:
    assert _run_cli(runner, ["bandpass", "--q", "1.0,nan,2.0"]).returncode == 2
    assert _run_cli(runner, ["bandpass", "--q", ""]).returncode == 2
    assert _run_cli(runner, ["bandpass", "--q", "1.0,2.0,3.0", "--tau-max", "0.1"]).returncode == 2
    assert _run_cli(runner, ["resonance", "--text", "hi", "--tau", "0.5", "--tau-high", "0.2"]).returncode == 2


# ---------------------------------------------------------------------------
# 2. All 5 Structural Identities (< 1e-12)
# ---------------------------------------------------------------------------


def test_structural_identity_1_cadlag_and_limits() -> None:
    probs = [0.35, 0.25, 0.25, 0.15, 0.0, 0.0]
    # A_0(p) == |supp(p)|
    assert accessible_volume(probs, 0.0) == 4
    # A_tau(p) == 0 for tau >= max_x p(x)
    assert accessible_volume(probs, 0.35) == 0
    assert accessible_volume(probs, 0.50) == 0
    assert accessible_volume(probs, 1.0) == 0

    # Right-continuity and left-limit multiplicity jumps at breakpoints
    eps = 1e-13
    # At tau_k = 0.25 (multiplicity 2):
    assert accessible_volume(probs, 0.25) == 1
    assert accessible_volume(probs, 0.25 + eps) == 1
    assert accessible_volume(probs, 0.25 - eps) == 3  # 1 + multiplicity(2)


def test_structural_identity_2_sharp_markov_envelope() -> None:
    # Check exact rational reciprocals 1/7, 1/14, 1/18, 1/19, 1/49
    for n in (7, 14, 18, 19, 49):
        tau = 1.0 / n
        uniform = [1.0 / n] * n
        assert accessible_volume(uniform, tau) == 0
        assert accessible_volume(uniform, tau) <= math.ceil(1.0 / tau) - 1

        # Logit-space uniform tie must also respect exact Markov cap
        logits_u = [4.2] * n
        assert a_tau_from_logits(logits_u, tau) == 0

    # Skewed simplex across 50 thresholds
    skewed = normalize_probs([1.0 / ((k + 1) ** 1.15) for k in range(80)])
    taus = [0.005 * k for k in range(1, 200)]
    for tau in taus:
        a_val = accessible_volume(skewed, tau)
        assert a_val <= math.ceil(1.0 / tau) - 1
        assert a_val < (1.0 / tau) + 1e-15


def test_structural_identity_3_layer_cake_normalization() -> None:
    sparse = [0.42, 0.0, 0.28, 0.17, 0.0, 0.09, 0.04, 0.0]
    norm_integral = integrate_layer_cake_piecewise(sparse, lambda _: 1.0)
    assert abs(norm_integral - 1.0) < 1e-12
    assert abs(layer_cake_functional(sparse, lambda u: u) - 1.0) < 1e-12


def test_structural_identity_4_integral_generator_projections() -> None:
    p = [0.36, 0.24, 0.18, 0.0, 0.12, 0.07, 0.03, 0.0]

    # Gini purity: 2 * int tau A_tau(p) d(tau) == sum p(x)^2
    gini_direct = math.fsum(x * x for x in p)
    gini_cake = layer_cake_functional(p, lambda u: u * u)
    gini_int = integrate_layer_cake_piecewise(p, lambda tau: 2.0 * tau)
    assert abs(gini_int - gini_direct) < 1e-12
    assert abs(gini_cake - gini_direct) < 1e-12

    # Shannon entropy: int (-ln(tau) - 1) A_tau(p) d(tau) == -sum p(x) ln p(x)
    shannon_direct = -math.fsum(x * math.log(x) for x in p if x > 0.0)
    shannon_cake = layer_cake_functional(p, lambda u: 0.0 if u == 0.0 else -u * math.log(u))
    shannon_int = integrate_layer_cake_piecewise(p, lambda tau: -math.log(tau) - 1.0)
    assert abs(shannon_int - shannon_direct) < 1e-12
    assert abs(shannon_cake - shannon_direct) < 1e-12

    # Tsallis power sums at q=0.2 (singular near 0) and q=2.5
    for q in (0.2, 2.5):
        power_direct = math.fsum(x ** q for x in p if x > 0.0)
        power_cake = layer_cake_functional(p, lambda u, q=q: 0.0 if u == 0.0 else u ** q)
        power_int = integrate_layer_cake_piecewise(p, lambda tau, q=q: q * (tau ** (q - 1.0)))
        assert abs(power_int - power_direct) < 1e-12
        assert abs(power_cake - power_direct) < 1e-12

    # Bandpass Tsallis entropy vs piecewise layer-cake integral
    alpha, tau_max = 1.75, 0.25
    bt_cake = bandpass_tsallis_entropy(p, alpha=alpha, tau_max=tau_max)
    bt_int = integrate_layer_cake_piecewise(
        p,
        lambda tau: ((1.0 - alpha * (tau ** (alpha - 1.0))) / (alpha - 1.0)) if tau <= tau_max else 0.0,
        breakpoints=[tau_max],
    )
    assert abs(bt_int - bt_cake) < 1e-12


def test_structural_identity_5_schur_concavity_majorization() -> None:
    q_dist = [0.50, 0.25, 0.15, 0.07, 0.03]
    # Robin Hood transfer: move 0.18 from index 0 (0.50 -> 0.32) to index 3 (0.07 -> 0.25)
    p_dist = [0.32, 0.25, 0.15, 0.25, 0.03]
    assert is_majorized_by(p_dist, q_dist)
    assert not is_majorized_by(q_dist, p_dist)
    assert max(p_dist) < max(q_dist)

    # Small-tau accessible volume rises under Robin Hood transfer
    assert accessible_volume(p_dist, 0.20) >= accessible_volume(q_dist, 0.20)

    # Concave generators satisfy K_phi(p) >= K_phi(q)
    shannon_p = layer_cake_functional(p_dist, lambda u: 0.0 if u == 0.0 else -u * math.log(u))
    shannon_q = layer_cake_functional(q_dist, lambda u: 0.0 if u == 0.0 else -u * math.log(u))
    assert shannon_p > shannon_q

    tsallis_p = (1.0 - sum(x ** 2.0 for x in p_dist)) / 1.0
    tsallis_q = (1.0 - sum(x ** 2.0 for x in q_dist)) / 1.0
    assert tsallis_p > tsallis_q

    neg_gini_p = -sum(x * x for x in p_dist)
    neg_gini_q = -sum(x * x for x in q_dist)
    assert neg_gini_p > neg_gini_q

    assert k_band(p_dist, 0.05, 0.30) > k_band(q_dist, 0.05, 0.30)


# ---------------------------------------------------------------------------
# 3. Zero-Extra-Exp Logit Evaluator & Upgraded R_tau(w) Sequence
# ---------------------------------------------------------------------------


def test_a_tau_from_logits_zero_extra_exponentials(monkeypatch: pytest.MonkeyPatch) -> None:
    logits = [3.2, 2.5, 2.1, 1.4, 0.9, 0.2, -0.4, -1.1, -2.0, -3.5]
    taus = [0.001 * k for k in range(1, 51)]  # 50 thresholds
    expected = [accessible_volume(softmax_from_logits(logits), t) for t in taus]

    real_exp = math.exp
    exp_calls = 0

    def counted_exp(x: float) -> float:
        nonlocal exp_calls
        exp_calls += 1
        return real_exp(x)

    monkeypatch.setattr(math, "exp", counted_exp)
    got = a_tau_from_logits(logits, taus)
    assert got == expected
    assert exp_calls <= len(logits), f"Expected <= {len(logits)} math.exp calls, got {exp_calls}"


def test_r_tau_sequence_n400_crossover_and_regimes() -> None:
    # Regimes at tau = 0.02 (Markov cap = 49)
    p_salad = [1.0 / 60.0] * 60  # max = 0.01667 < 0.02 -> A_0.02 = 0
    p_cliche = [0.85] + [0.15 / 59.0] * 59  # A_0.02 = 1
    p_polysemy = [0.08] * 8 + [0.36 / 52.0] * 52  # A_0.02 = 8 in [3, 15]

    assert classify_semantic_regime(p_salad, tau=0.02)["regime"] == "word_salad"
    assert classify_semantic_regime(p_salad, tau=0.02)["a_tau"] == 0
    assert classify_semantic_regime(p_cliche, tau=0.02)["regime"] == "cliche"
    assert classify_semantic_regime(p_cliche, tau=0.02)["a_tau"] == 1
    poly = classify_semantic_regime(p_polysemy, tau=0.02)
    assert poly["regime"] == "polysemy"
    assert 3 <= poly["a_tau"] <= 15

    # N400 Leap: 0 (cliche) vs 5..50 (sweet-spot poetic turn)
    assert n400_leap(p_cliche, chosen_index=0)["leap"] == 0
    assert n400_leap(p_cliche, chosen_index=0)["regime"] == "cliche"

    p_turn = [0.10] * 10 + [0.05] * 4 + [0.02] * 5 + [0.70 / 41.0] * 41
    # Ensure exact sum == 1.0
    p_turn = normalize_probs([0.10] * 10 + [0.05] * 4 + [0.008] + [0.002] * 45)
    leap_turn = n400_leap(p_turn, chosen_index=14)
    assert 5 <= leap_turn["leap"] <= 50
    assert leap_turn["regime"] == "sweet_spot_poetic_turn"

    # Fast-Map Crossover: A_tau_low contracts while A_tau_high rises 0 -> >=1
    p_open = normalize_probs([0.07] * 12 + [0.002] * 48)  # A_0.02 = 12, A_0.25 = 0
    p_locked = normalize_probs([0.62] + [0.03] * 4 + [0.004] * 55)  # A_0.02 = 5, A_0.25 = 1
    xover = detect_fast_map_crossover(p_open, p_locked, tau_low=0.02, tau_high=0.25)
    assert xover["delta_a_low"] > 0
    assert xover["crystallized"] is True
    assert xover["crossover"] is True

    # End-to-end R_tau(w) sequence (probability step + logit step)
    seq = [
        WordStepState(
            word="lantern",
            probs_prev=p_open,
            probs_curr=p_turn,
            chosen_index=14,
            h_meter=0.18,
            phi_voice=0.72,
        ),
        WordStepState(
            word="harbor",
            logits_prev=[1.8] * 12 + [-3.0] * 48,
            logits_curr=[4.5, 1.2, 0.8] + [-2.5] * 57,
            chosen_index=0,
            h_meter=0.12,
            phi_voice=0.80,
        ),
    ]
    res_seq = compute_r_tau_sequence(seq, tau=0.02, tau_high=0.25, s_star=S_STAR_DEFAULT)
    assert res_seq["step_count"] == 2
    assert res_seq["r_tau_total"] > 0.0
    assert 1 in res_seq["fast_map_crossovers"]
    assert 5 <= res_seq["steps"][0]["n400_leap"] <= 50
    _assert_constitutional(res_seq["constitutional"])

    # R(w) Goldilocks peak at S == S* = 6.8 & Chill Peak check
    r_at_star = compute_token_resonance(6.8, 0.15, 0.85, 0.70, s_star=6.8)
    r_low = compute_token_resonance(2.0, 0.15, 0.85, 0.70, s_star=6.8)
    r_high = compute_token_resonance(14.0, 0.15, 0.85, 0.70, s_star=6.8)
    assert r_at_star > r_low and r_at_star > r_high
    assert is_chill_peak(r_at_star, 0.15, 0.85, 6.8, s_star=6.8) is True

    # Empty / punctuation-only text safety
    empty_report = score_text_resonance("... --- !!!")
    assert empty_report["empty_input"] is True
    assert empty_report["word_count"] == 0
    assert empty_report["r_total"] == 0.0


# ---------------------------------------------------------------------------
# 4. Exact Capped-Tsallis KKT, Closed-Loop Trajectory, Abstain & Pareto
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "alpha,lam,tau_max,shift",
    [
        (1.0 + 1e-9, 0.35, 0.25, 0.0),
        (1.75, 0.35, 0.25, 0.0),
        (2.0, 0.35, 0.25, 0.0),
        (1.75, 1e-12, 0.25, 0.0),
        (1.75, 0.35, 0.25, 1e8),
    ],
)
def test_solve_capped_tsallis_kkt_and_shift_invariance(
    alpha: float,
    lam: float,
    tau_max: float,
    shift: float,
) -> None:
    base_q = [3.1, 2.5, 2.1, 1.6, 1.1, 0.6, 0.1, -0.5]
    q_vec = [val + shift for val in base_q]
    pol = solve_capped_tsallis(q_vec, alpha=alpha, lam=lam, tau_max=tau_max)

    assert pol.sum_error < 1e-12
    assert abs(sum(pol.probs) - 1.0) < 1e-12
    assert all(0.0 <= p <= tau_max + 1e-15 for p in pol.probs)
    assert pol.kkt_max_residual < 1e-12
    # Zero sub-support leak strictly below mu (scaled for IEEE-754 float64 ULP at large shifts)
    mu_tol = 1e-6 * max(1.0, abs(pol.mu))
    for q_val, p_val in zip(q_vec, pol.probs):
        if q_val <= pol.mu - mu_tol:
            assert p_val == 0.0


def test_closed_loop_trajectory_abstain_and_pareto() -> None:
    # Convergent spectrum clears verification_margin -> concept -> draft -> polish
    q_clear = [3.2, 2.1, 1.5, 1.2, 0.9, 0.6, 0.3, 0.1]
    traj = run_trajectory(q_clear, t_bridge=3, t_horizon=6, verification_margin=0.4)
    assert traj["steps"][0]["sub_stage"] == "concept"
    assert traj["steps"][3]["sub_stage"] == "draft"
    assert traj["final_stage"] == "polish"
    assert traj["steps"][-1]["policy"]["cliche_capped_count"] >= 1
    assert max(traj["final_probs"]) > 0.99
    assert traj["abstained"] is False

    # Ambiguous top candidates hold mesoscopic cap and mark deliberation_required
    q_tied = [2.5, 2.4, 2.0, 1.6, 1.2, 0.8]
    step_ambig = step_trajectory_policy(q_tied, step=5, t_bridge=3, t_horizon=6, verification_margin=0.4)
    assert step_ambig.deliberation_required is True
    assert step_ambig.tau_max_t < 0.5

    # Safety Abstain Gate standalone + inside trajectory with high craft_floor
    flat = [1.0 / 20.0] * 20
    gate = check_abstain_gate(flat, tau_min=0.06)
    assert gate.abstain is True
    assert gate.action == "ABSTAIN_AND_WIDEN"
    assert gate.a_tau_min == 0

    traj_abstain = run_trajectory(q_clear, t_bridge=2, t_horizon=4, craft_floor=0.50)
    assert traj_abstain["abstained"] is True
    assert traj_abstain["steps"][0]["abstain_gate"]["action"] == "ABSTAIN_AND_WIDEN"

    # Pareto benchmark superiority
    bench = run_pareto_benchmark()
    pols = bench["policies"]
    assert pols["softmax_t1"]["tail_leak_pct"] > 0.0
    assert pols["softmax_t2_5"]["tail_leak_pct"] > 0.0
    assert pols["bandpass_p_star"]["tail_leak_pct"] == 0.0
    assert pols["bandpass_p_star"]["p_max"] <= bench["tau_max"] + 1e-12
    assert pols["bandpass_p_star"]["expected_q"] > pols["softmax_t1"]["expected_q"]
    assert pols["bandpass_p_star"]["expected_q"] > pols["softmax_t2_5"]["expected_q"]
    for baseline in ("softmax_t1", "softmax_t2_5", "min_p", "sparsemax_entmax"):
        assert pols["bandpass_p_star"]["k_band"] > pols[baseline]["k_band"]


# ---------------------------------------------------------------------------
# 5. Creative Director Scenarios (10 Laws, 4-Part Critique, Density, Linter)
# ---------------------------------------------------------------------------


def test_creative_director_10_laws_critique_density_and_linter() -> None:
    assert len(DESIGN_LAWS) == 10

    # Clean studio specification passes all 10 laws
    clean_spec = {
        "focal_points": 1,
        "h1_body_ratio": 2.0,
        "type_levels": 3,
        "unnecessary_elements": 0,
        "group_gap_px": 28,
        "item_gap_px": 10,
        "chunks": 5,
        "contrast_ratio": 7.2,
        "large_contrast_ratio": 4.8,
        "line_length_ch": 62,
        "line_height": 1.6,
        "token_inconsistencies": 0,
        "min_target_px": 48,
        "primary_cta_count": 1,
    }
    eval_pass = evaluate_design_laws(clean_spec, hype_violations=0)
    assert all(law["status"] == "pass" for law in eval_pass)

    # Deliberately broken specification fails all 10 laws
    broken_spec = {
        "focal_points": 3,
        "h1_body_ratio": 1.1,
        "type_levels": 6,
        "unnecessary_elements": 4,
        "group_gap_px": 8,
        "item_gap_px": 16,
        "chunks": 11,
        "contrast_ratio": 2.1,
        "large_contrast_ratio": 2.2,
        "line_length_ch": 96,
        "line_height": 1.15,
        "token_inconsistencies": 5,
        "min_target_px": 28,
        "primary_cta_count": 4,
    }
    eval_fail = evaluate_design_laws(broken_spec, hype_violations=2)
    assert all(law["status"] == "fail" for law in eval_fail)

    # 3-Mode Density Dial across luxury, editorial, utility
    assert evaluate_density_dial(45, "luxury", scope="screen")["status"] == "in_band"
    assert evaluate_density_dial(12, "luxury", scope="screen")["status"] == "under_band"
    assert evaluate_density_dial(260, "luxury", scope="page")["status"] == "in_band"
    assert evaluate_density_dial(95, "editorial", scope="screen")["status"] == "in_band"
    assert evaluate_density_dial(620, "editorial", scope="page")["status"] == "over_band"
    assert evaluate_density_dial(300, "utility", scope="screen")["status"] == "in_band"
    assert evaluate_density_dial(700, "utility", scope="page")["status"] == "in_band"

    # Measured-Confidence hype-qualifier linter
    sample_hype = (
        f"Our revolutionary synergy delivers 100% guaranteed results {chr(0x2014)} act now!"
    )
    linted = lint_hype_qualifiers(sample_hype)
    assert linted["clean"] is False
    assert linted["em_dash_count"] == 1
    found_phrases = {item["phrase"].lower() for item in linted["findings"]}
    assert "revolutionary" in found_phrases
    assert "synergy" in found_phrases
    assert "100% guaranteed" in found_phrases
    assert "act now" in found_phrases

    # 4-Part Design Critique Master Template
    critique = generate_design_critique(
        {
            **clean_spec,
            "title": "Amber Tide Atelier",
            "mode": "luxury",
            "scope": "screen",
            "stage": "polish",
            "text": (
                "Saltwind settles across quiet basalt ledges while amber glass holds "
                "the noon tide. Each timber beam carries an exact cedar grain and "
                "balanced bronze latch, inviting calm inspection without haste or noise. "
                "Three measured steps open toward the courtyard fountain under open sky."
            ),
        }
    )
    md = critique["markdown"]
    assert "## Part 1: Context & Brief" in md
    assert "## Part 2: What / Why / How" in md
    assert "## Part 3: 3-Column Triage Matrix" in md
    assert "| Directional | Solvable | Thought-Provoking |" in md
    assert "## Part 4: Action Log & Designer Autonomy" in md
    assert critique["part_4_action_log_and_autonomy"]["advisory_only"] is True
    _assert_no_em_dash(md)
    _assert_constitutional(critique["constitutional"])


# ---------------------------------------------------------------------------
# 6. Gate 2 Regression Tests (Small Vocab, Extreme Regimes, Deep Tail, Parity)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("vocab_size", [1, 2, 3])
def test_regression_small_vocab_trajectory_and_json_null_gap(vocab_size: int) -> None:
    q_vec = [3.2 - 0.8 * i for i in range(vocab_size)]
    step0 = step_trajectory_policy(q_vec, step=0, t_bridge=2, t_horizon=4)
    assert abs(sum(step0.policy.probs) - 1.0) < 1e-12
    assert all(0.0 <= p <= 1.0 for p in step0.policy.probs)

    traj = run_trajectory(q_vec, t_bridge=2, t_horizon=4)
    assert traj["final_stage"] == "polish"
    assert abs(sum(traj["final_probs"]) - 1.0) < 1e-12
    dumped = json.dumps(traj, allow_nan=False)
    reloaded = json.loads(dumped)
    if vocab_size == 1:
        assert reloaded["steps"][0]["evidence_gap"] is None
        assert abs(reloaded["final_probs"][0] - 1.0) < 1e-12

        # Verify CLI JSON serialization succeeds with allow_nan=False
        for runner in ("module", "plugin"):
            res = _run_cli(runner, ["trajectory", "--q", "2.5", "--json"])
            assert res.returncode == 0, res.stderr
            cli_payload = json.loads(res.stdout)
            assert cli_payload["steps"][0]["evidence_gap"] is None


def test_regression_solve_capped_tsallis_extreme_regimes_and_bool_reject() -> None:
    # 1. alpha=12, lam=1e-10, tau_max=0.25 (previously risked sum=1.25 crash)
    q_base = [3.0, 2.4, 2.0, 1.5, 1.0, 0.5, 0.1, -0.4]
    pol_a12 = solve_capped_tsallis(q_base, alpha=12.0, lam=1e-10, tau_max=0.25)
    assert pol_a12.sum_error < 1e-12
    assert abs(sum(pol_a12.probs) - 1.0) < 1e-12
    assert pol_a12.kkt_max_residual < 1e-12

    # 2. alpha in {5.0, 12.0}, lam=10.0, tau_max=1.0
    for alpha in (5.0, 12.0):
        pol_high_a = solve_capped_tsallis(q_base, alpha=alpha, lam=10.0, tau_max=1.0)
        assert pol_high_a.sum_error < 1e-12
        assert pol_high_a.kkt_max_residual < 1e-12

    # 3. alpha=1+1e-10, lam=1e-5 (no spurious ~99999.9 KKT residual)
    pol_near1 = solve_capped_tsallis(q_base, alpha=1.0 + 1e-10, lam=1e-5, tau_max=0.25)
    assert pol_near1.sum_error < 1e-12
    assert pol_near1.kkt_max_residual < 1e-12

    # 4. lam=1e-12: nu matches unshifted water-fill level (not mis-shifted)
    q_wf = [3.0, 2.0, 2.0, 0.5, -1.0]
    pol_wf = solve_capped_tsallis(q_wf, alpha=1.75, lam=1e-12, tau_max=0.4)
    assert pol_wf.sum_error < 1e-12
    assert pol_wf.kkt_max_residual < 1e-12
    expected_mu_shift = pol_wf.mu - max(q_wf)
    expected_nu = expected_mu_shift + (1.75 * 1e-12 / 0.75)
    assert abs(pol_wf.nu - expected_nu) < 1e-12

    # 5. Q ~ 1e12 shift invariance & KKT < 1e-12
    q_huge = [1e12 + v for v in [4.0, 3.0, 2.0, 1.0, 0.0, -1.0]]
    pol_huge = solve_capped_tsallis(q_huge, alpha=1.75, lam=0.35, tau_max=0.30)
    assert pol_huge.sum_error < 1e-12
    assert pol_huge.kkt_max_residual < 1e-12

    # 6. bool rejection in vector validation
    with pytest.raises(ValueError):
        solve_capped_tsallis([True, 1.0], alpha=1.75, lam=0.35, tau_max=0.6)  # type: ignore[list-item]


def test_regression_integrate_layer_cake_tiny_atom_and_dense_zipf() -> None:
    tiny_atom = [1e-12, 0.499999999999, 0.5, 0.0]
    shannon_direct = -math.fsum(p * math.log(p) for p in tiny_atom if p > 0.0)
    shannon_int = integrate_layer_cake_piecewise(tiny_atom, lambda t: -math.log(t) - 1.0)
    assert abs(shannon_int - shannon_direct) < 1e-12

    for q in (0.2, 0.5, 1.5):
        p_direct = math.fsum(p ** q for p in tiny_atom if p > 0.0)
        p_int = integrate_layer_cake_piecewise(tiny_atom, lambda t, qq=q: qq * (t ** (qq - 1.0)))
        assert abs(p_int - p_direct) < 1e-12

    dense_zipf = normalize_probs([1.0 / ((k + 1) ** 0.85) for k in range(50)])
    q_low = 0.05
    zipf_direct = math.fsum(p ** q_low for p in dense_zipf if p > 0.0)
    zipf_int = integrate_layer_cake_piecewise(dense_zipf, lambda t: q_low * (t ** (q_low - 1.0)))
    assert abs(zipf_int - zipf_direct) < 1e-12


def test_regression_a_tau_from_logits_uniform_and_near_ties() -> None:
    for n in (2, 3, 4):
        uni_logits = [1.25] * n
        assert a_tau_from_logits(uni_logits, 1.0 / n) == 0
        assert a_tau_from_logits(uni_logits, (1.0 / n) - 1e-16) == n

    # Near-ties at tau = 1/3 must match softmax_from_logits and obey Markov cap
    near_tie_logits = [0.0, 1e-16, -1e-16]
    tau_third = 1.0 / 3.0
    probs_near = softmax_from_logits(near_tie_logits)
    expected_near = accessible_volume(probs_near, tau_third)
    got_near = a_tau_from_logits(near_tie_logits, tau_third)
    assert got_near == expected_near
    assert got_near <= math.ceil(1.0 / tau_third) - 1

    # Batch mode parity & zero 1e-16 plateau tail leak
    batch_taus = [tau_third, tau_third - 1e-16, tau_third + 1e-16, 0.25, 0.5]
    batch_expected = [accessible_volume(probs_near, t) for t in batch_taus]
    assert a_tau_from_logits(near_tie_logits, batch_taus) == batch_expected

    # Ensure no 1e-16 plateau tail leak in solve_capped_tsallis
    pol_plateau = solve_capped_tsallis([2.0, 2.0, 2.0, 0.0, -2.0], alpha=1.75, lam=0.35, tau_max=0.40)
    assert pol_plateau.probs[3] == 0.0
    assert pol_plateau.probs[4] == 0.0


def test_regression_r_tau_deep_tail_bool_density_and_cli_parity() -> None:
    # Deep-tail logit vs probability parity for [0.0, -50.0]
    logits_prev = [0.0, 0.0]
    logits_curr = [0.0, -50.0]
    p_prev = softmax_from_logits(logits_prev)
    p_curr = softmax_from_logits(logits_curr)

    st_logit = WordStepState(
        word="ember",
        logits_prev=logits_prev,
        logits_curr=logits_curr,
        chosen_index=1,
        h_meter=0.20,
        phi_voice=0.60,
    )
    st_prob = WordStepState(
        word="ember",
        probs_prev=p_prev,
        probs_curr=p_curr,
        chosen_index=1,
        h_meter=0.20,
        phi_voice=0.60,
    )
    res_logit = compute_r_tau_step(st_logit, tau=0.02, tau_high=0.25)
    res_prob = compute_r_tau_step(st_prob, tau=0.02, tau_high=0.25)
    assert res_logit["surprisal"] > 40.0
    assert abs(res_logit["surprisal"] - res_prob["surprisal"]) < 1e-9
    assert abs(res_logit["r_tau"] - res_prob["r_tau"]) < 1e-9
    assert res_logit["n400_leap"] == res_prob["n400_leap"] == 1

    # evaluate_density_dial rejects bool word_count
    with pytest.raises(ValueError):
        evaluate_density_dial(True, "luxury")  # type: ignore[arg-type]

    # Cross-implementation CLI JSON parity across bandpass, trajectory, benchmark, critique
    cli_cases = [
        ["bandpass", "--q", "2.6,1.8,1.2,0.5,-0.3", "--tau-max", "0.35", "--json"],
        ["trajectory", "--q", "3.1,2.2,1.5,0.9,0.4", "--t-bridge", "2", "--t-horizon", "4", "--json"],
        ["benchmark", "--json"],
        [
            "critique",
            "--title",
            "Cedar Slate Studio",
            "--text",
            "Salt mist gathers over basalt ledges while instruments measure calm tide.",
            "--mode",
            "luxury",
            "--json",
        ],
    ]
    for argv in cli_cases:
        out_mod = _run_cli("module", argv)
        out_plg = _run_cli("plugin", argv)
        assert out_mod.returncode == 0, out_mod.stderr
        assert out_plg.returncode == 0, out_plg.stderr
        assert json.loads(out_mod.stdout) == json.loads(out_plg.stdout)
