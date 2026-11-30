"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.

Standard historical theorem citations (Turing 1936, Kruskal 1956, Cook 1971,
Karp 1972, Tarjan 1972, Levin 1973, Baker-Gill-Solovay 1975, Ladner 1975,
Razborov-Rudich 1997, Aaronson-Wigderson 2009) are preserved accurately.
"""

from __future__ import annotations

from typing import Final

ATTRIBUTION: Final[str] = (
    "Zoe Ruth Kloster + Nicholas Michael Kloster + "
    "Helen Ruth Horkan + Claude"
)

CONSTITUTION_INVARIANTS: Final[dict[str, bool | int | float]] = {
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "external_actions": 0,
    "offline_cost_usd": 0.00,
}

from p_vs_np.graph_problems import (
    DecisionTSPInstance,
    WeightedGraph,
    bfs_shortest_path,
    kruskal_mst,
    reduce_hc_to_tsp,
    solve_hamiltonian_cycle,
    verify_hamiltonian_cycle,
    verify_spanning_tree,
    verify_tsp_tour,
)
from p_vs_np.reductions import (
    CliqueInstance,
    IndependentSetInstance,
    SubsetSumInstance,
    VertexCoverInstance,
    indep_set_to_clique,
    indep_set_to_vertex_cover,
    is_to_sat_cert,
    reduce_3sat_to_indep_set,
    reduce_3sat_to_subset_sum,
    sat_to_is_cert,
    sat_to_subset_cert,
    subset_to_sat_cert,
    verify_clique,
    verify_independent_set,
    verify_subset_sum,
    verify_vertex_cover,
)
from p_vs_np.sat_boundary import (
    CNF,
    pigeonhole_3cnf,
    solve_2sat_scc,
    solve_3sat_bruteforce,
    solve_3sat_dpll,
    verify_cnf_assignment,
)
from p_vs_np.symmetry_and_classes import (
    ComplexityRecord,
    ExhaustiveSearchVsVerifier,
    StepCounter,
    check_set_equality_symmetry,
    decider_to_verifier,
)

__all__ = [
    "ATTRIBUTION",
    "CONSTITUTION_INVARIANTS",
    "CNF",
    "CliqueInstance",
    "ComplexityRecord",
    "DecisionTSPInstance",
    "ExhaustiveSearchVsVerifier",
    "IndependentSetInstance",
    "StepCounter",
    "SubsetSumInstance",
    "VertexCoverInstance",
    "WeightedGraph",
    "bfs_shortest_path",
    "check_set_equality_symmetry",
    "decider_to_verifier",
    "indep_set_to_clique",
    "indep_set_to_vertex_cover",
    "is_to_sat_cert",
    "kruskal_mst",
    "pigeonhole_3cnf",
    "reduce_3sat_to_indep_set",
    "reduce_3sat_to_subset_sum",
    "reduce_hc_to_tsp",
    "sat_to_is_cert",
    "sat_to_subset_cert",
    "solve_2sat_scc",
    "solve_3sat_bruteforce",
    "solve_3sat_dpll",
    "solve_hamiltonian_cycle",
    "subset_to_sat_cert",
    "verify_clique",
    "verify_cnf_assignment",
    "verify_hamiltonian_cycle",
    "verify_independent_set",
    "verify_spanning_tree",
    "verify_subset_sum",
    "verify_tsp_tour",
    "verify_vertex_cover",
]
