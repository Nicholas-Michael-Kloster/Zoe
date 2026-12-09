"""Black-box acceptance and regression tests for Milestone 1 7-equation bridge.

Covers:
1. Pure-stdlib tomography_bridge.py invariants (Eq 3, Eq 4, Eq 6, Eq 7, NMK -> K_phi,
   2D bipartite transformer NMK).
2. engine.py backwards compatibility (receipt_sha384 parity) and extensions
   (open_boundary, measure_weights, layer_states, nmk_config, new helpers & CLI).
3. mcp_server.py 7-tool contract, matrix-operator eq7_bipartite_nmk with off-diagonal
   sensitivity, and optional meta_evaluate_breadth parameters.
4. Pure-stdlib live_logits.py helpers (format_chat_prompt fallback, open_boundary
   on evaluate_saved_spectrum) with zero PyTorch model loads.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = REPO_ROOT / "components" / "zoe-metacognition"
PKG_SRC = PKG_ROOT / "src"
LIVE_NEURAL_EVIDENCE = (
    REPO_ROOT / "evidence" / "live-neural-metacognition" / "qwen25-live-metacog-scenarios.json"
)

if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

import zoe_metacognition as zm  # noqa: E402
from zoe_metacognition import engine as me  # noqa: E402
from zoe_metacognition import live_logits as ll  # noqa: E402
from zoe_metacognition import mcp_server as mm  # noqa: E402
from zoe_metacognition import tomography_bridge as tb  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Pure-stdlib tomography_bridge.py invariants
# ---------------------------------------------------------------------------


def test_zero_em_dash_in_tomography_bridge_and_this_test() -> None:
    for path in (PKG_SRC / "zoe_metacognition" / "tomography_bridge.py", Path(__file__)):
        txt = path.read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"U+2014 em dash found in {path}"


def test_public_exports_present_in_package_init() -> None:
    expected = {
        "evaluate_layer_composition",
        "smooth_autonomy_convergence_bound",
        "evaluate_canonical_k_phi_suite",
        "compute_nmk_operator",
        "verify_nmk_reduces_to_k_phi",
        "build_transformer_bipartite_nmk",
        "partial_trace_z",
        "build_filtration_laplacian",
        "jacobi_eigh",
        "evaluate_layer_state",
        "evaluate_nmk",
        "evaluate_k_phi_suite",
        "extract_live_7eq_record",
        "format_chat_prompt",
    }
    assert expected.issubset(set(zm.__all__))
    for name in expected:
        assert hasattr(zm, name)


def test_eq3_evaluate_layer_composition_signed_cosine_and_unit_coherence() -> None:
    # Layer 0 is anti-aligned (-1), Layer 1 is orthogonal (0), Layer 2 is near-zero norm,
    # Layer 3 is scaled final direction (+1).
    layers = [
        [-3.0, 0.0, 0.0],
        [0.0, 4.0, 0.0],
        [0.0, 0.0, 0.0],
        [2.0, 0.0, 0.0],
    ]
    res = tb.evaluate_layer_composition(layers, determinism_max_abs_diff=0.0)
    assert res["num_layers"] == 4
    assert res["hidden_dim"] == 3
    assert res["determinism_verified"] is True
    assert res["determinism_max_abs_diff"] == 0.0

    assert math.isclose(res["layer_l2_norms"][0], 3.0, abs_tol=1e-6)
    assert math.isclose(res["layer_l2_norms"][1], 4.0, abs_tol=1e-6)
    assert math.isclose(res["layer_l2_norms"][2], 0.0, abs_tol=1e-6)
    assert math.isclose(res["final_layer_norm"], 2.0, abs_tol=1e-6)

    cos = res["layer_cosine_to_final"]
    coh = res["coherence_unit"]
    assert cos[0] == -1.0
    assert cos[1] == 0.0
    assert cos[2] == 0.0
    assert cos[3] == 1.0
    assert all(-1.0 <= c <= 1.0 for c in cos)
    # coherence_unit must clamp negative cosine cleanly to [0, 1] for NMK filtration
    assert coh == [0.0, 0.0, 0.0, 1.0]
    assert all(0.0 <= c <= 1.0 for c in coh)

    # Non-zero determinism diff marks determinism_verified False
    nondet = tb.evaluate_layer_composition([[1.0, 0.0], [1.0, 0.0]], determinism_max_abs_diff=1e-5)
    assert nondet["determinism_verified"] is False
    omitted = tb.evaluate_layer_composition([[1.0, 0.0], [1.0, 0.0]])
    assert omitted["determinism_verified"] is None


@pytest.mark.parametrize(
    "bad_layers",
    [
        [],
        [[]],
        [[1.0, 2.0], [1.0]],
        [[1.0, float("nan")]],
        [[float("inf"), 0.0]],
        [[True, 0.0]],
        "not_a_sequence",
    ],
)
def test_eq3_evaluate_layer_composition_rejects_invalid_inputs(bad_layers: Any) -> None:
    with pytest.raises(ValueError):
        tb.evaluate_layer_composition(bad_layers)


def test_eq3_evaluate_layer_composition_rejects_negative_det_diff() -> None:
    with pytest.raises(ValueError):
        tb.evaluate_layer_composition([[1.0, 0.0]], determinism_max_abs_diff=-0.01)


@pytest.mark.parametrize("temperature", [0.005, 0.02, 0.05, 0.25, 1.0])
def test_eq4_smooth_autonomy_convergence_bound_across_temperatures(temperature: float) -> None:
    probs = [0.62, 0.25, 0.08, 0.05]
    res = tb.smooth_autonomy_convergence_bound(probs, tau=0.10, temperature=temperature)
    assert res["n_options"] == 4
    assert res["a_tau"] == 2.0
    assert res["bound_holds"] is True
    assert res["uniform_bound_holds"] is True
    assert res["abs_error"] <= res["tight_exp_bound"] + 1e-12
    assert res["tight_exp_bound"] <= res["uniform_vocab_bound"] + 1e-12


def test_eq4_smooth_autonomy_convergence_bound_edge_cases() -> None:
    # Probability exactly equal to tau: delta_min == 0.0, uniform_vocab_bound == n_options
    boundary = tb.smooth_autonomy_convergence_bound([0.50, 0.25, 0.25], tau=0.25, temperature=0.05)
    assert boundary["a_tau"] == 1.0
    assert boundary["delta_min"] == 0.0
    assert boundary["bound_holds"] is True
    assert boundary["uniform_bound_holds"] is True
    assert boundary["recommended_t_eps_1e3"] == 0.0

    # tau == 0.0 and tau == 1.0 endpoints remain finite and valid
    t0 = tb.smooth_autonomy_convergence_bound([0.7, 0.3, 0.0], tau=0.0, temperature=0.05)
    assert t0["a_tau"] == 2.0
    assert t0["bound_holds"] is True
    t1 = tb.smooth_autonomy_convergence_bound([1.0, 0.0], tau=1.0, temperature=0.05)
    assert t1["a_tau"] == 0.0
    assert t1["bound_holds"] is True

    with pytest.raises(ValueError):
        tb.smooth_autonomy_convergence_bound([0.5, 0.5], tau=1.2, temperature=0.05)
    with pytest.raises(ValueError):
        tb.smooth_autonomy_convergence_bound([0.5, 0.5], tau=0.2, temperature=0.0)


def test_eq6_canonical_k_phi_suite_all_5_profiles_and_validation() -> None:
    probs = [0.45, 0.25, 0.15, 0.10, 0.05]
    suite = tb.evaluate_canonical_k_phi_suite(probs, bandpass_lo=0.04, bandpass_hi=0.30)
    expected_profiles = {"conservation_tau", "purity_m2", "quartic_m4", "shannon_nats", "bandpass"}
    assert set(suite["profiles"].keys()) == expected_profiles
    assert suite["max_fubini_error"] < 1e-12
    assert suite["fubini_exact"] is True
    assert math.isclose(suite["profiles"]["conservation_tau"]["sum_rhs"], 1.0, abs_tol=1e-12)
    m4 = suite["profiles"]["quartic_m4"]["sum_rhs"]
    assert math.isclose(suite["m4_root_sharpness"], m4 ** 0.25, abs_tol=1e-12)
    shannon = suite["profiles"]["shannon_nats"]["sum_rhs"]
    assert math.isclose(suite["shannon_bits"], shannon / math.log(2.0), abs_tol=1e-12)

    # Check bandpass analytical sum_rhs = sum max(0, min(p, hi) - lo)
    expected_bp = sum(max(0.0, min(p, 0.30) - 0.04) for p in probs)
    assert math.isclose(suite["profiles"]["bandpass"]["sum_rhs"], expected_bp, abs_tol=1e-12)

    for bad_lo, bad_hi in [
        (-0.01, 0.30),
        (0.30, 0.30),
        (0.40, 0.20),
        (0.10, 1.05),
        (float("nan"), 0.5),
        (0.1, float("inf")),
    ]:
        with pytest.raises(ValueError):
            tb.evaluate_canonical_k_phi_suite(probs, bandpass_lo=bad_lo, bandpass_hi=bad_hi)


def test_eq7_partial_trace_z_exact_bipartite_contraction() -> None:
    # H_main (dim=2) tensor H_z (dim=2) -> 4x4 operator
    op = [
        [1.0, 2.0, 3.0, 4.0],
        [5.0, 6.0, 7.0, 8.0],
        [9.0, 10.0, 11.0, 12.0],
        [13.0, 14.0, 15.0, 16.0],
    ]
    tr_z = tb.partial_trace_z(op, dim_main=2, dim_z=2)
    # Block sums of diagonals:
    # (0,0): 1 + 6 = 7, (0,1): 3 + 8 = 11, (1,0): 9 + 14 = 23, (1,1): 11 + 16 = 27
    assert tr_z == [[7.0, 11.0], [23.0, 27.0]]
    assert math.isclose(tr_z[0][0] + tr_z[1][1], sum(op[i][i] for i in range(4)), abs_tol=1e-12)


def test_eq7_compute_nmk_operator_pinv_heat_kernel_partial_trace_and_bcs() -> None:
    # 2x2 bipartite system: dim_main=2, dim_z=2 (4 nodes total)
    scores = [0.60, 0.55, 0.40, 0.15]
    # Connected graph on all 4 nodes
    adj = [
        [0.0, 1.0, 0.5, 0.0],
        [1.0, 0.0, 0.0, 0.5],
        [0.5, 0.0, 0.0, 1.0],
        [0.0, 0.5, 1.0, 0.0],
    ]
    # Symmetric positive-definite Z with off-diagonal coupling inside both blocks
    z_op = [
        [1.2, 0.3, 0.1, 0.0],
        [0.3, 1.1, 0.0, 0.1],
        [0.1, 0.0, 1.0, 0.25],
        [0.0, 0.1, 0.25, 0.9],
    ]
    w_op = [
        [0.6, 0.0, 0.0, 0.0],
        [0.0, 0.6, 0.0, 0.0],
        [0.0, 0.0, 0.4, 0.0],
        [0.0, 0.0, 0.0, 0.4],
    ]
    res_neu_t0 = tb.compute_nmk_operator(
        state_scores=scores,
        adjacency=adj,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=2,
        dim_z=2,
        tau_grids=((0.10, 0.20, 0.50),),
        t_diff=0.0,
        boundary_mode="neumann",
    )
    res_neu_t1 = tb.compute_nmk_operator(
        state_scores=scores,
        adjacency=adj,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=2,
        dim_z=2,
        tau_grids=((0.10, 0.20, 0.50),),
        t_diff=0.5,
        boundary_mode="neumann",
    )
    res_dir_t1 = tb.compute_nmk_operator(
        state_scores=scores,
        adjacency=adj,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=2,
        dim_z=2,
        tau_grids=((0.10, 0.20, 0.50),),
        t_diff=0.5,
        boundary_mode="dirichlet",
    )

    assert res_neu_t0["max_pinv_idempotence_err"] < 1e-10
    assert res_neu_t0["max_heat_eigenvalue"] == 1.0
    assert 0.0 < res_neu_t1["max_heat_eigenvalue"] <= 1.0
    assert len(res_neu_t1["reduced_operator"]) == 2
    assert len(res_neu_t1["reduced_operator"][0]) == 2
    # Trace of reduced operator equals nmk_scalar (partial trace conservation)
    red = res_neu_t1["reduced_operator"]
    assert math.isclose(red[0][0] + red[1][1], res_neu_t1["nmk_scalar"], abs_tol=1e-12)
    # At tau=0.20 and 0.50, node 3 is masked out; Dirichlet keeps boundary degree while Neumann drops it,
    # yielding stronger heat decay (smaller NMK scalar) under Dirichlet BCs.
    assert res_dir_t1["nmk_scalar"] < res_neu_t1["nmk_scalar"]
    assert res_neu_t1["nmk_scalar"] <= res_neu_t0["nmk_scalar"]

    # Exact analytical heat kernel check on 2-node graph with Z=I, W=I, single threshold tau=0.1
    # Eigenvalues of L = [[1, -1], [-1, 1]] are 0 and 2 -> Tr(exp(-t*L)) = 1 + exp(-2*t)
    exact_2 = tb.compute_nmk_operator(
        state_scores=[0.6, 0.4],
        adjacency=[[0.0, 1.0], [1.0, 0.0]],
        z_operator=[[1.0, 0.0], [0.0, 1.0]],
        w_operator=[[1.0, 0.0], [0.0, 1.0]],
        dim_main=2,
        dim_z=1,
        tau_grids=((0.1,),),
        phi_weights=((1.0,),),
        t_diff=0.5,
        boundary_mode="neumann",
    )
    assert math.isclose(exact_2["nmk_scalar"], 1.0 + math.exp(-1.0), abs_tol=1e-11)


def test_eq7_compute_nmk_operator_rejects_asymmetric_or_indefinite_z() -> None:
    scores = [0.6, 0.4]
    adj = [[0.0, 1.0], [1.0, 0.0]]
    # Asymmetric Z
    with pytest.raises(ValueError, match="symmetric"):
        tb.compute_nmk_operator(
            state_scores=scores,
            adjacency=adj,
            z_operator=[[1.0, 0.5], [0.0, 1.0]],
        )
    # Symmetric but negative eigenvalue (-1.0)
    with pytest.raises(ValueError, match="positive semidefinite"):
        tb.compute_nmk_operator(
            state_scores=scores,
            adjacency=adj,
            z_operator=[[1.0, 2.0], [2.0, 1.0]],
        )


@pytest.mark.parametrize("phi_power", [1.0, 2.0, 3.0, 4.0])
def test_eq7_verify_nmk_reduces_to_k_phi_exact(phi_power: float) -> None:
    probs = [0.52, 0.27, 0.13, 0.08]
    res = tb.verify_nmk_reduces_to_k_phi(probs, phi_power=phi_power)
    assert res["passed"] is True
    assert res["abs_error"] < 1e-11


def test_eq7_build_transformer_bipartite_nmk_monotone_contraction() -> None:
    top_probs = [0.55, 0.30, 0.15]
    action_vecs = [
        [1.0, 0.2, 0.0, 0.0],
        [0.4, 0.9, 0.1, 0.0],
        [0.1, 0.3, 0.8, 0.2],
    ]
    # Include a negative-cosine early layer to verify coherence_unit clamping inside bipartite NMK
    layer_states = [
        [-1.0, 0.0, 0.0, 0.0],
        [0.2, 0.8, 0.2, 0.0],
        [0.6, 0.4, 0.3, 0.1],
        [0.85, 0.2, 0.1, 0.0],
        [1.0, 0.0, 0.0, 0.0],
    ]
    res = tb.build_transformer_bipartite_nmk(top_probs, action_vecs, layer_states)
    assert res["diffusion_monotone_nonincreasing"] is True
    assert res["nmk_t0"] + 1e-9 >= res["nmk_scalar"] >= res["nmk_t1"] - 1e-9
    assert res["max_pinv_idempotence_err"] < 1e-10
    assert res["layer_cosine_to_final"][0] == -1.0
    assert res["coherence_unit"][0] == 0.0
    assert all(0.0 <= c <= 1.0 for c in res["coherence_unit"])


# ---------------------------------------------------------------------------
# 2. engine.py backwards compatibility and Milestone 1 extensions
# ---------------------------------------------------------------------------


def test_engine_evaluate_breadth_receipt_sha384_backwards_compatibility() -> None:
    opts = {"opt_a": 0.55, "opt_b": 0.30, "opt_c": 0.15}
    res = me.evaluate_breadth(
        opts,
        domain="action",
        tau=0.20,
        temperature=0.05,
        already_probabilities=True,
        source_kind="tool",
        source_id="compat-check",
        trust=0.95,
        strength=0.90,
    )
    # Optional Milestone 1 keys must NOT be emitted when defaults are used,
    # preserving exact v1.0.0 payload structure and receipt_sha384.
    for opt_key in ("a_of_s_weighted", "eq3_h_t", "eq7_nmk", "open_boundary"):
        assert opt_key not in res

    expected_v1_sha = me._canonical_sha384(
        {k: v for k, v in res.items() if k not in {"threshold", "receipt_sha384"}}
    )
    assert res["receipt_sha384"] == expected_v1_sha

    # Repeated invocation with identical inputs must produce bit-identical receipt_sha384
    res2 = me.evaluate_breadth(
        opts,
        domain="action",
        tau=0.20,
        temperature=0.05,
        already_probabilities=True,
        source_kind="tool",
        source_id="compat-check",
        trust=0.95,
        strength=0.90,
    )
    assert res2["receipt_sha384"] == res["receipt_sha384"]


def test_engine_open_boundary_blocks_answer_even_with_max_trust() -> None:
    # Focused distribution that normally emits ANSWER with strong sensor provenance
    focused = {"PROVEN_EQUAL": 0.96, "OPEN": 0.03, "OTHER": 0.01}
    closed = me.evaluate_breadth(
        focused,
        tau=0.10,
        already_probabilities=True,
        source_kind="sensor",
        trust=1.0,
        strength=1.0,
        open_boundary=False,
    )
    assert closed["decision_gate"]["action"] == "ANSWER"

    opened = me.evaluate_breadth(
        focused,
        tau=0.10,
        already_probabilities=True,
        source_kind="sensor",
        trust=1.0,
        strength=1.0,
        open_boundary=True,
    )
    assert opened["open_boundary"] is True
    assert opened["decision_gate"]["action"] == "GATHER_MORE"
    assert opened["decision_gate"]["action"] != "ANSWER"

    # Diffuse / sub-threshold distribution with open_boundary=True emits ABSTAIN
    diffuse = {"a": 0.25, "b": 0.25, "c": 0.25, "d": 0.25}
    opened_abstain = me.evaluate_breadth(
        diffuse,
        tau=0.30,
        already_probabilities=True,
        source_kind="sensor",
        trust=1.0,
        strength=1.0,
        open_boundary=True,
    )
    assert opened_abstain["open_boundary"] is True
    assert opened_abstain["decision_gate"]["action"] == "ABSTAIN"


def test_engine_measure_weights_layer_states_and_nmk_config_extensions() -> None:
    opts = {"a": 0.60, "b": 0.25, "c": 0.15}
    res_map = me.evaluate_breadth(
        opts,
        tau=0.20,
        already_probabilities=True,
        measure_weights={"c": 10.0, "a": 2.5, "b": 1.25},
        layer_states=[[0.0, 1.0], [1.0, 0.0]],
        nmk_config={"tau_grids": ((0.10, 0.30),), "t_diff": 0.0},
    )
    # a (0.60 > 0.20) and b (0.25 > 0.20) exceed tau -> 2.5 + 1.25 = 3.75
    assert math.isclose(res_map["a_of_s_weighted"], 3.75, abs_tol=1e-8)
    assert res_map["eq3_h_t"]["layer_cosine_to_final"] == [0.0, 1.0]
    assert res_map["eq7_nmk"]["max_pinv_idempotence_err"] < 1e-10

    # Sequence form matches Mapping order
    res_seq = me.evaluate_breadth(
        opts,
        tau=0.20,
        already_probabilities=True,
        measure_weights=[2.5, 1.25, 10.0],
    )
    assert math.isclose(res_seq["a_of_s_weighted"], 3.75, abs_tol=1e-8)

    # Invalid measure_weights rejections
    for bad_w in (
        {"a": 1.0, "b": 1.0},
        {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0},
        {"a": -1.0, "b": 1.0, "c": 1.0},
        {"a": True, "b": 1.0, "c": 1.0},
        [1.0, 2.0],
        [1.0, float("nan"), 1.0],
        "bad",
    ):
        with pytest.raises(ValueError):
            me.evaluate_breadth(opts, tau=0.20, already_probabilities=True, measure_weights=bad_w)


def test_engine_helpers_and_cli_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    ls = me.evaluate_layer_state([[0.0, 2.0], [2.0, 0.0]], determinism_max_abs_diff=0.0)
    assert ls["determinism_verified"] is True
    assert ls["coherence_unit"] == [0.0, 1.0]
    assert len(ls["receipt_sha384"]) == 96

    nmk = me.evaluate_nmk(state_scores=[0.7, 0.3], t_diff=0.25)
    assert nmk["max_pinv_idempotence_err"] < 1e-10
    assert len(nmk["receipt_sha384"]) == 96

    kp = me.evaluate_k_phi_suite({"a": 0.7, "b": 0.2, "c": 0.1}, already_probabilities=True)
    assert kp["fubini_exact"] is True
    assert set(kp["profiles"].keys()) == {
        "conservation_tau",
        "purity_m2",
        "quartic_m4",
        "shannon_nats",
        "bandpass",
    }

    # CLI subcommands via me.main
    assert me.main(["layer-state", "--layer-states", "[[1,0],[1,0]]", "--determinism-max-abs-diff", "0"]) == 0
    out_ls = json.loads(capsys.readouterr().out)
    assert out_ls["determinism_verified"] is True

    assert me.main(["nmk", "--state-scores", "[0.6, 0.4]", "--boundary-mode", "dirichlet"]) == 0
    out_nmk = json.loads(capsys.readouterr().out)
    assert out_nmk["boundary_mode"] == "dirichlet"

    assert me.main(["k-phi", "--scores", '{"a": 0.7, "b": 0.3}', "--already-probabilities"]) == 0
    out_kp = json.loads(capsys.readouterr().out)
    assert out_kp["fubini_exact"] is True

    # Also run one real subprocess CLI smoke check
    env = dict(os.environ)
    env["PYTHONPATH"] = str(PKG_SRC)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "zoe_metacognition.engine",
            "k-phi",
            "--scores",
            "[0.5, 0.3, 0.2]",
            "--already-probabilities",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    sub_kp = json.loads(proc.stdout)
    assert sub_kp["fubini_exact"] is True


# ---------------------------------------------------------------------------
# 3. mcp_server.py 7-tool contract, matrix NMK off-diagonal sensitivity, & schema
# ---------------------------------------------------------------------------


def test_mcp_server_preserves_10_v2_tools_and_optional_breadth_schema() -> None:
    assert len(mm.TOOLS) == 14
    resp = mm.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert resp is not None
    tools = resp["result"]["tools"]
    assert len(tools) == 14
    names = [t["name"] for t in tools]
    assert names == [
        "meta_evaluate_breadth",
        "meta_evaluate_shift",
        "meta_semantic_autonomy",
        "meta_evaluate_consensus",
        "meta_check_integrity",
        "meta_verify_proof_packet",
        "meta_behavioral_tomography",
        "meta_evaluate_layer_state",
        "meta_evaluate_k_phi_suite",
        "meta_validate_pptx_deck",
        "meta_tiny_zoe_witness",
        "meta_bandpass_kkt",
        "meta_afl_defuse",
        "meta_fok_jol_gate",
    ]
    breadth_props = tools[0]["inputSchema"]["properties"]
    for opt_prop in ("measure_weights", "layer_states", "nmk_config", "open_boundary"):
        assert opt_prop in breadth_props

    # Call meta_evaluate_breadth with open_boundary + measure_weights + layer_states
    call_resp = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "meta_evaluate_breadth",
                "arguments": {
                    "options": {"PROVEN": 0.95, "OPEN": 0.05},
                    "already_probabilities": True,
                    "source_kind": "sensor",
                    "trust": 1.0,
                    "strength": 1.0,
                    "open_boundary": True,
                    "measure_weights": {"PROVEN": 3.0, "OPEN": 1.0},
                    "layer_states": [[0.0, 1.0], [1.0, 0.0]],
                },
            },
        }
    )
    assert call_resp is not None
    sc = call_resp["result"]["structuredContent"]
    assert call_resp["result"]["isError"] is False
    assert sc["open_boundary"] is True
    assert sc["decision_gate"]["action"] == "GATHER_MORE"
    assert math.isclose(sc["a_of_s_weighted"], 4.0 if 0.05 > 0.10 else 3.0, abs_tol=1e-8)
    assert sc["eq3_h_t"]["layer_cosine_to_final"] == [0.0, 1.0]


def test_mcp_behavioral_tomography_matrix_nmk_and_off_diagonal_sensitivity() -> None:
    opts = {"Paris": 0.62, "Berlin": 0.34, "Rome": 0.04}
    # Case A: mutually orthogonal action vectors (no off-diagonal action graph coupling)
    # and orthogonal early layer state
    resp_orth = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "meta_behavioral_tomography",
                "arguments": {
                    "mode": "distribution",
                    "options": opts,
                    "tau": 0.05,
                    "t_diff": 0.5,
                    "action_vectors": [
                        [1.0, 0.0, 0.0],
                        [0.0, 1.0, 0.0],
                        [0.0, 0.0, 1.0],
                    ],
                    "layer_states": [
                        [0.0, 1.0, 0.0],
                        [0.0, 0.0, 1.0],
                        [1.0, 0.0, 0.0],
                    ],
                    "boundary_mode": "neumann",
                },
            },
        }
    )
    # Case B: identical options and identical layer-to-final cosines for last layer,
    # but strong off-diagonal couplings in action_vectors + intermediate layer correlation
    resp_coupled = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "meta_behavioral_tomography",
                "arguments": {
                    "mode": "distribution",
                    "options": opts,
                    "tau": 0.05,
                    "t_diff": 0.5,
                    "action_vectors": [
                        [1.0, 0.2, 0.0],
                        [0.9, 0.4, 0.0],
                        [0.8, 0.5, 0.1],
                    ],
                    "layer_states": [
                        [0.0, 0.8, 0.6],
                        [0.0, 0.8, 0.6],
                        [1.0, 0.0, 0.0],
                    ],
                    "boundary_mode": "neumann",
                },
            },
        }
    )
    # Case C: Dirichlet boundary mode on coupled graph
    resp_dirichlet = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {
                "name": "meta_behavioral_tomography",
                "arguments": {
                    "mode": "distribution",
                    "options": opts,
                    "tau": 0.05,
                    "t_diff": 0.5,
                    "action_vectors": [
                        [1.0, 0.2, 0.0],
                        [0.9, 0.4, 0.0],
                        [0.8, 0.5, 0.1],
                    ],
                    "layer_states": [
                        [0.0, 0.8, 0.6],
                        [0.0, 0.8, 0.6],
                        [1.0, 0.0, 0.0],
                    ],
                    "boundary_mode": "dirichlet",
                },
            },
        }
    )

    assert resp_orth is not None and resp_coupled is not None and resp_dirichlet is not None
    sc_orth = resp_orth["result"]["structuredContent"]
    sc_coupled = resp_coupled["result"]["structuredContent"]
    sc_dir = resp_dirichlet["result"]["structuredContent"]

    for sc in (sc_orth, sc_coupled, sc_dir):
        assert sc["conflict_alert"] is True
        assert sc["scanner_state"] == "CONFLICT_ALERT"
        assert "eq3_h_t" in sc
        assert sc["eq4_convergence_bound"]["bound_holds"] is True
        assert sc["eq6_k_phi"]["max_fubini_error"] < 1e-12
        nmk = sc["eq7_bipartite_nmk"]
        assert nmk["max_pinv_idempotence_err"] < 1e-10
        assert nmk["dim_main"] == 3
        assert nmk["dim_z"] == 3
        assert nmk["diffusion_monotone_nonincreasing"] is True
        assert nmk["reduced_operator_frobenius"] > 0.0
        assert sc["constitutional"]["advisory_only"] is True
        assert sc["constitutional"]["sentience_claimed"] is False

    # Off-diagonal graph/Gram couplings genuinely alter matrix-operator NMK!
    assert sc_coupled["eq7_bipartite_nmk"]["nmk_scalar"] != sc_orth["eq7_bipartite_nmk"]["nmk_scalar"]
    # Dirichlet boundary conditions differ from Neumann under partial masking + diffusion
    assert sc_dir["eq7_bipartite_nmk"]["nmk_scalar"] != sc_coupled["eq7_bipartite_nmk"]["nmk_scalar"]


# ---------------------------------------------------------------------------
# 4. Pure-stdlib live_logits.py helpers (zero PyTorch model loads)
# ---------------------------------------------------------------------------


def test_live_logits_format_chat_prompt_and_open_boundary_replay() -> None:
    class _NoTemplateTok:
        chat_template = None

    plain = ll.format_chat_prompt(_NoTemplateTok(), "Solve 3*x=12", system_prompt="Be brief.")
    assert plain == "System: Be brief.\nUser: Solve 3*x=12\nAssistant:"

    class _WithTemplateTok:
        chat_template = "{{ messages }}"

        def apply_chat_template(self, messages: list[dict[str, str]], tokenize: bool, add_generation_prompt: bool) -> str:
            assert tokenize is False and add_generation_prompt is True
            return "|".join(f"{m['role']}:{m['content']}" for m in messages)

    templated = ll.format_chat_prompt(_WithTemplateTok(), "Hi", system_prompt="Sys")
    assert templated == "system:Sys|user:Hi"

    saved = json.loads(LIVE_NEURAL_EVIDENCE.read_text(encoding="utf-8"))
    f01 = next(r for r in saved["records"] if r["id"] == "F01_clear_fact")
    ev_closed = ll.evaluate_saved_spectrum(f01, tau=float(saved["tau"]), temperature=float(saved["temperature"]))
    assert ev_closed["metacognition_breadth"]["decision_gate"]["action"] == "ANSWER"

    ev_open = ll.evaluate_saved_spectrum(
        f01,
        tau=float(saved["tau"]),
        temperature=float(saved["temperature"]),
        open_boundary=True,
    )
    assert ev_open["metacognition_breadth"]["decision_gate"]["action"] in {"GATHER_MORE", "ABSTAIN"}
    assert ev_open["metacognition_breadth"]["decision_gate"]["action"] != "ANSWER"
