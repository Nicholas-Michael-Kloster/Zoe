"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations (Cook 1971, Karp 1972, Tarjan 1972,
Levin 1973, Baker-Gill-Solovay 1975, Razborov-Rudich 1997,
Aaronson-Wigderson 2009) are preserved accurately.

Deterministic offline CLI demonstrations (`python3 -m p_vs_np.demos`).
"""

from __future__ import annotations

from p_vs_np import ATTRIBUTION, CONSTITUTION_INVARIANTS
from p_vs_np.graph_problems import (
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
    ExhaustiveSearchVsVerifier,
    StepCounter,
    check_set_equality_symmetry,
    decider_to_verifier,
)


def run_all_demos() -> str:
    """Execute deterministic offline P vs NP demonstrations and return report."""
    lines: list[str] = []
    lines.append("=" * 74)
    lines.append("P vs NP EXPLORATION — OFFLINE DETERMINISTIC DEMONSTRATIONS")
    lines.append(f"Attribution: {ATTRIBUTION}")
    lines.append(f"Invariants : {CONSTITUTION_INVARIANTS}")
    lines.append("Status     : P vs NP is OPEN (no proof claimed; $0.00 offline stdlib)")
    lines.append("=" * 74)

    # 1. Set Equality Symmetry & P subseteq NP lift
    sym_eq = check_set_equality_symmetry({"P_1", "P_2"}, {"P_1", "P_2"})
    sym_strict = check_set_equality_symmetry({"P_1"}, {"P_1", "NP_1"})
    lines.append("\n[1] Set Equality Symmetry & Constructive P subseteq NP Lift")
    lines.append(
        f"  Equal sets   -> P=NP iff NP=P: {sym_eq['a_eq_b']} == {sym_eq['b_eq_a']} "
        f"(symmetry={sym_eq['symmetry_holds']})"
    )
    lines.append(
        f"  Strict subset -> P!=NP iff NP!=P: {sym_strict['a_neq_b']} == {sym_strict['b_neq_a']} "
        f"| A<=B={sym_strict['a_subset_b']}, B<=A={sym_strict['b_subset_a']}"
    )

    def even_sum_decider(xs: tuple[int, ...], ctr: StepCounter) -> bool:
        total = 0
        for x in xs:
            ctr.increment(1)
            total += x
        return total % 2 == 0

    verifier = decider_to_verifier(even_sum_decider)
    c_dec = StepCounter()
    c_ver = StepCounter()
    sample = (3, 5, 7, 9)
    d_res = even_sum_decider(sample, c_dec)
    v_res = verifier(sample, "", c_ver)
    lines.append(
        f"  P <= NP lift on {sample}: decider={d_res} ({c_dec.steps} steps), "
        f"verifier(empty_cert)={v_res} ({c_ver.steps} steps)"
    )

    # 2. 2-SAT (in P) vs 3-SAT (NPC)
    lines.append("\n[2] SAT Phase Boundary: 2-SAT (Tarjan SCC in P) vs 3-SAT (NPC)")
    two_sat = CNF(
        num_vars=4,
        clauses=((1, 2), (-1, 3), (-2, 4), (-3, -4), (2, 3)),
    )
    c_2sat = StepCounter()
    sol_2 = solve_2sat_scc(two_sat, c_2sat)
    ok_2 = sol_2 is not None and verify_cnf_assignment(two_sat, sol_2)
    lines.append(
        f"  2-SAT (n=4, m=5): SAT={sol_2 is not None}, verified={ok_2}, "
        f"Tarjan SCC steps={c_2sat.steps}"
    )

    lines.append("  3-SAT / PHP UNSAT Scaling (Verifier vs DPLL vs Brute-Force):")
    lines.append("    Instance          | Vars | Clauses | Verifier | DPLL   | Brute-Force")
    lines.append("    ------------------+------+---------+----------+--------+------------")
    for p in (3, 4):
        php = pigeonhole_3cnf(p)
        dummy_assign = {v: False for v in range(1, php.num_vars + 1)}
        cv, cd, cb = StepCounter(), StepCounter(), StepCounter()
        _ = verify_cnf_assignment(php, dummy_assign, cv)
        res_d = solve_3sat_dpll(php, cd)
        res_b = solve_3sat_bruteforce(php, cb)
        assert res_d is None and res_b is None
        lines.append(
            f"    PHP({p},{p-1}) UNSAT    | {php.num_vars:4d} | {len(php.clauses):7d} | "
            f"{cv.steps:8d} | {cd.steps:6d} | {cb.steps:11d}"
        )

    # 3. Karp Reductions
    lines.append("\n[3] Polynomial-Time Karp Reductions & Certificate Round-Trips")
    three_sat = CNF(
        num_vars=3,
        clauses=((1, 2, -3), (-1, 2, 3), (1, -2, 3), (-1, -2, -3)),
    )
    c_sol = StepCounter()
    sat_assign = solve_3sat_dpll(three_sat, c_sol)
    assert sat_assign is not None

    c_red1 = StepCounter()
    is_inst = reduce_3sat_to_indep_set(three_sat, c_red1)
    is_cert = sat_to_is_cert(three_sat, sat_assign)
    recovered_sat = is_to_sat_cert(three_sat, is_cert)
    vc_inst = indep_set_to_vertex_cover(is_inst)
    vc_cert = set(range(is_inst.num_vertices)) - is_cert
    clique_inst = indep_set_to_clique(is_inst)

    lines.append(
        f"  3-SAT -> IS: V={is_inst.num_vertices}, E={len(is_inst.edges)}, k={is_inst.k}, "
        f"steps={c_red1.steps}, IS_valid={verify_independent_set(is_inst, is_cert)}, "
        f"roundtrip_SAT={verify_cnf_assignment(three_sat, recovered_sat)}"
    )
    lines.append(
        f"  IS -> VC / Clique: VC_valid={verify_vertex_cover(vc_inst, vc_cert)}, "
        f"Clique_valid={verify_clique(clique_inst, is_cert)}"
    )

    c_red2 = StepCounter()
    ss_inst = reduce_3sat_to_subset_sum(three_sat, c_red2)
    ss_cert = sat_to_subset_cert(three_sat, sat_assign, ss_inst)
    recovered_ss_sat = subset_to_sat_cert(three_sat, ss_inst, ss_cert)
    lines.append(
        f"  3-SAT -> SubsetSum: numbers={len(ss_inst.numbers)}, steps={c_red2.steps}, "
        f"SS_valid={verify_subset_sum(ss_inst, ss_cert)}, "
        f"roundtrip_SAT={verify_cnf_assignment(three_sat, recovered_ss_sat)}"
    )

    # 4. Graph Boundary: MST/BFS (P) vs HC <=_p Decision TSP (NPC)
    lines.append("\n[4] Graph Complexity Boundary: MST/BFS (P) vs HC <=_p TSP (NPC)")
    wg = WeightedGraph(
        num_vertices=5,
        edges=((0, 1, 2), (1, 2, 3), (2, 3, 1), (3, 4, 4), (4, 0, 5), (0, 2, 2), (1, 4, 3)),
    )
    mst_w, mst_edges = kruskal_mst(wg)
    bfs_path = bfs_shortest_path(5, tuple((u, v) for u, v, _ in wg.edges), 0, 3)
    hc_edges = tuple((u, v) for u, v, _ in wg.edges)
    hc = solve_hamiltonian_cycle(5, hc_edges)
    tsp = reduce_hc_to_tsp(5, hc_edges)
    lines.append(
        f"  Kruskal MST weight={mst_w} (valid={verify_spanning_tree(wg, mst_edges)}), "
        f"BFS 0->3={bfs_path}"
    )
    lines.append(
        f"  HC cycle={hc} (valid={hc is not None and verify_hamiltonian_cycle(5, hc_edges, hc)}), "
        f"TSP(budget={tsp.budget}) valid={hc is not None and verify_tsp_tour(tsp, hc)}"
    )

    # 5. NP Witness vs co-NP Universal Check (Alignment Shadow Toy Model)
    lines.append("\n[5] Existential Witness (NP) vs Universal Verification (co-NP) Toy Model")
    # Instance is a forbidden pattern index in a finite prompt space {0..15}.
    domain = list(range(16))
    safety_model = ExhaustiveSearchVsVerifier(
        lambda forbidden_idx, candidate, _ctr: candidate != forbidden_idx
    )
    all_safe, exploit_witness, steps_conp = safety_model.verify_universal_conp(7, domain)
    lines.append(
        f"  Universal safety across |W|=16 candidates (exploit at 7): "
        f"all_safe={all_safe}, exploit_witness={exploit_witness}, scan_steps={steps_conp}"
    )

    # Mandatory epistemological caveat
    lines.append("\n[!] CAVEAT: Exponential step growth of brute-force or DPLL search on finite N")
    lines.append("    illustrates why naive algorithms fail; it is NOT a proof that P != NP.")
    lines.append("    The P vs NP problem remains mathematically OPEN.")
    return "\n".join(lines)


def main() -> int:
    print(run_all_demos())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
