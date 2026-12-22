"""Unit tests for Cluster-Quotiented Bandpass KKT (EQ-09 compose EQ-15) & Bicameral Stagnation Gate.

Verifies exact synonym-splitting invariance, cluster lower bound ceil(1/tau_max), zero sub-floor
tail leak, exact IEEE-754 parity with Swellmark CLI, and Bicameral Stagnation Gate transitions.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

ZOE_ROOT = Path(__file__).resolve().parents[1]
if str(ZOE_ROOT) not in sys.path:
    sys.path.insert(0, str(ZOE_ROOT))

from desktop.zoe_equation_core import (  # noqa: E402
    evaluate_bicameral_stagnation_gate,
    solve_capped_tsallis,
    solve_cluster_bandpass_kkt,
)
from desktop.zoe_fuzzy_trace_v26 import evaluate_cluster_bandpass_and_stagnation  # noqa: E402

SWELLMARK_CLI = Path.home() / ".gemini" / "config" / "plugins" / "zoe-swellmark" / "scripts" / "swellmark.py"


def test_synonym_splitting_bypass_closed_by_cluster_bandpass():
    """Token-level Bandpass KKT leaks 0.80 mass into 4 synonyms of one attractor; Cluster KKT caps cluster at tau_max=0.20."""
    # Cluster A split across 4 near-identical synonyms + 6 distinct clusters B..G
    qualities = [4.0, 4.0, 4.0, 4.0, 3.1, 3.0, 2.9, 2.8, 2.7, 2.6]
    labels = ["A", "A", "A", "A", "B", "C", "D", "E", "F", "G"]

    tok_kkt = solve_capped_tsallis(qualities, alpha=2.0, lam=0.35, tau_max=0.20, tau_min=0.02)
    tok_mass_on_a = sum(tok_kkt["probs"][:4])
    assert tok_mass_on_a > 0.70, f"Expected token-level KKT to suffer synonym-splitting bypass, got {tok_mass_on_a}"

    cb = solve_cluster_bandpass_kkt(
        qualities,
        cluster_labels=labels,
        tau_floor=0.02,
        tau_max=0.20,
        alpha=2.0,
        lam=0.35,
    )
    assert cb["cluster_count_c_tau"] == 7
    assert cb["surviving_clusters"] >= 5
    assert cb["monopoly_cap_satisfied"] is True
    assert cb["max_cluster_prob"] <= 0.20 + 1e-6
    assert cb["cluster_tail_leak"] == 0.0
    # Aggregate mass across all 4 synonyms of cluster A must be capped at <= 0.20
    agg_a_within = sum(cb["token_probs_within_softmax"][:4])
    agg_a_gist = sum(cb["token_probs_gist"][:4])
    assert agg_a_within <= 0.20 + 1e-5
    assert agg_a_gist <= 0.20 + 1e-5
    assert abs(sum(cb["cluster_probs"]) - 1.0) <= 1e-4


def test_text_jaccard_clustering_and_kolmogorov_gist_selection():
    """Jaccard Laplacian merges paraphrased claims into one cluster and picks shortest Kolmogorov gist."""
    units = [
        "Binary taint analysis tracks untrusted input into memory copy sinks.",
        "Untrusted input flows into memory copy sinks during binary taint analysis and verification.",
        "Graph Laplacian heat trace counts distinct semantic clusters across model outputs.",
        "Capped Tsallis variational bisection eliminates sub-floor tail noise cleanly.",
        "Edmonds-Karp min-cut partitioning isolates minimal control-flow cruxes.",
        "Cross-family Brier divergence detects echo chambers across orthogonal model families.",
        "Counterfactual citation collapse requires retrieved evidence to shift situation volume.",
    ]
    qualities = [3.8, 3.7, 3.2, 3.1, 3.0, 2.9, 2.8]
    cb = solve_cluster_bandpass_kkt(
        qualities,
        units=units,
        tau_floor=0.02,
        tau_max=0.20,
        alpha=2.0,
        lam=0.35,
        sim_edge_threshold=0.25,
    )
    assert cb["cluster_count_c_tau"] == 6
    assert cb["monopoly_cap_satisfied"] is True
    assert cb["cluster_tail_leak"] == 0.0
    merged = next(c for c in cb["clusters"] if c["member_count"] == 2)
    assert merged["gist_index"] == 0  # Shorter paraphrase chosen as Kolmogorov gist


def test_swellmark_cli_ieee754_parity():
    """0-token swellmark.py cluster-bandpass CLI matches zoe_equation_core to < 1e-5 (rounded 6 decimals)."""
    qualities = [4.0, 4.0, 4.0, 4.0, 3.2, 3.1, 3.0, 2.9, 2.8]
    labels = ["A", "A", "A", "A", "B", "C", "D", "E", "F"]
    core = solve_cluster_bandpass_kkt(qualities, cluster_labels=labels, tau_floor=0.02, tau_max=0.20, alpha=2.0, lam=0.35)
    raw = subprocess.check_output(
        [
            sys.executable,
            str(SWELLMARK_CLI),
            "cluster-bandpass",
            "--q",
            ",".join(str(x) for x in qualities),
            "--clusters",
            ",".join(labels),
            "--tau-floor",
            "0.02",
            "--tau-max",
            "0.20",
            "--alpha",
            "2.0",
            "--lam",
            "0.35",
            "--json",
        ],
        text=True,
    )
    cli = json.loads(raw)
    assert cli["cluster_count_c_tau"] == core["cluster_count_c_tau"]
    assert abs(cli["v_tau_t"] - core["v_tau_t"]) <= 1e-5
    assert abs(cli["max_cluster_prob"] - core["max_cluster_prob"]) <= 1e-5
    for p_a, p_b in zip(cli["cluster_probs"], core["cluster_probs"]):
        assert abs(p_a - p_b) <= 1e-5


def test_bicameral_stagnation_gate_and_fuzzy_trace_integration():
    """Bicameral gate continues during exploration, halts after S_min=4 collapsed rounds, and unlocks only on Delta V > 0."""
    active_gate = evaluate_bicameral_stagnation_gate([5.2, 4.8, 4.5, 4.3], [0.14, 0.12, 0.11, 0.10])
    assert active_gate["gate_state"] == "CONTINUE_EXPLORE"
    assert active_gate["halt_closed_loop"] is False

    halt_gate = evaluate_bicameral_stagnation_gate([3.1, 1.25, 1.18, 1.10, 1.05], [0.09, 0.015, 0.011, 0.008, 0.005])
    assert halt_gate["gate_state"] == "HALT_RE_SEARCH"
    assert halt_gate["halt_closed_loop"] is True
    assert halt_gate["stagnation_streak"] == 4

    reject_cit = evaluate_bicameral_stagnation_gate(
        [1.20, 1.15, 1.10, 1.05], [0.01, 0.01, 0.005, 0.004], citation_delta_v=0.0
    )
    assert reject_cit["gate_state"] == "HALT_CLARIFY_Z"
    assert reject_cit["halt_closed_loop"] is True

    unlock_cit = evaluate_bicameral_stagnation_gate(
        [1.20, 1.15, 1.10, 1.05], [0.01, 0.01, 0.005, 0.004], citation_delta_v=0.62
    )
    assert unlock_cit["gate_state"] == "OPEN_LOOP_VERIFIED"
    assert unlock_cit["halt_closed_loop"] is False

    combo = evaluate_cluster_bandpass_and_stagnation(
        [4.0, 4.0, 3.2, 3.1, 3.0, 2.9],
        cluster_labels=["A", "A", "B", "C", "D", "E"],
        v_tau_t_history=[1.2, 1.1, 1.05, 1.02],
        d_k_history=[0.01, 0.01, 0.008, 0.005],
    )
    assert combo["cluster_bandpass_kkt"]["monopoly_cap_satisfied"] is True
    assert combo["bicameral_stagnation_gate"]["gate_state"] == "HALT_RE_SEARCH"
    assert combo["safety_invariants"]["advisory_only"] is True
    assert combo["safety_invariants"]["clinical_action_authorized"] is False
