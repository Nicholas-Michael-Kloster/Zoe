"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations are preserved accurately.

Offline unit, reduction round-trip, step-bound, attribution, citation,
and AST network-safety tests for `p_vs_np`.
"""

from __future__ import annotations

import ast
from itertools import combinations
from pathlib import Path
import random
import unittest

import p_vs_np
from p_vs_np import (
    ATTRIBUTION,
    CONSTITUTION_INVARIANTS,
    CNF,
    ExhaustiveSearchVsVerifier,
    StepCounter,
    WeightedGraph,
    bfs_shortest_path,
    check_set_equality_symmetry,
    decider_to_verifier,
    indep_set_to_clique,
    indep_set_to_vertex_cover,
    is_to_sat_cert,
    kruskal_mst,
    pigeonhole_3cnf,
    reduce_3sat_to_indep_set,
    reduce_3sat_to_subset_sum,
    reduce_hc_to_tsp,
    sat_to_is_cert,
    sat_to_subset_cert,
    solve_2sat_scc,
    solve_3sat_bruteforce,
    solve_3sat_dpll,
    solve_hamiltonian_cycle,
    subset_to_sat_cert,
    verify_clique,
    verify_cnf_assignment,
    verify_hamiltonian_cycle,
    verify_independent_set,
    verify_spanning_tree,
    verify_subset_sum,
    verify_tsp_tour,
    verify_vertex_cover,
)
from p_vs_np.demos import main as demos_main, run_all_demos

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestSymmetryAndClasses(unittest.TestCase):
    def test_set_equality_symmetry_axioms(self) -> None:
        pairs = [
            (set(), set()),
            ({1, 2}, {1, 2}),
            ({1}, {1, 2}),
            ({1, 2}, {1}),
            ({1, 2}, {2, 3}),
        ]
        for a, b in pairs:
            res = check_set_equality_symmetry(a, b)
            self.assertTrue(res["symmetry_holds"])
            self.assertEqual(res["a_eq_b"], res["b_eq_a"])
            self.assertEqual(res["a_neq_b"], res["b_neq_a"])
            self.assertEqual(res["a_eq_b"], res["a_subset_b"] and res["b_subset_a"])

    def test_constructive_p_subseteq_np_lift(self) -> None:
        def is_multiple_of_three(x: int, ctr: StepCounter) -> bool:
            ctr.increment(1)
            return x % 3 == 0

        verifier = decider_to_verifier(is_multiple_of_three)
        for x in range(30):
            cd, cv = StepCounter(), StepCounter()
            d_out = is_multiple_of_three(x, cd)
            v_empty = verifier(x, "", cv)
            v_bad = verifier(x, "non-empty", StepCounter())
            self.assertEqual(d_out, v_empty)
            self.assertLessEqual(cv.steps, cd.steps + 1)
            self.assertFalse(v_bad)

    def test_exhaustive_np_vs_universal_conp(self) -> None:
        domain = list(range(12))
        model = ExhaustiveSearchVsVerifier(lambda target, w, _c: w == target)
        found, wit, steps = model.search_existential(9, domain)
        self.assertTrue(found)
        self.assertEqual(wit, 9)
        self.assertEqual(steps, 10)
        self.assertTrue(model.verify_witness(9, 9))
        self.assertFalse(model.verify_witness(9, 8))

        # Universal co-NP check: all w < 12 hold, fails when forbidden value is in domain
        bound_model = ExhaustiveSearchVsVerifier(lambda limit, w, _c: w < limit)
        all_ok, cex, _ = bound_model.verify_universal_conp(12, domain)
        self.assertTrue(all_ok)
        self.assertIsNone(cex)

        all_ok_fail, cex_fail, _ = bound_model.verify_universal_conp(5, domain)
        self.assertFalse(all_ok_fail)
        self.assertEqual(cex_fail, 5)


class TestSatBoundary(unittest.TestCase):
    def test_verify_cnf_assignment_edge_cases(self) -> None:
        empty_formula = CNF(num_vars=2, clauses=())
        self.assertTrue(verify_cnf_assignment(empty_formula, {1: False, 2: True}))
        self.assertFalse(verify_cnf_assignment(empty_formula, {1: False}))  # missing var 2

        unsat_empty_clause = CNF(num_vars=1, clauses=((),))
        self.assertFalse(verify_cnf_assignment(unsat_empty_clause, {1: True}))

    def test_2sat_scc_matches_bruteforce_across_random_instances(self) -> None:
        rng = random.Random(20261129)
        for trial in range(40):
            n = 2 + (trial % 5)  # 2..6 vars
            m = 2 * n + (trial % 4)
            lits = [v for v in range(1, n + 1)] + [-v for v in range(1, n + 1)]
            clauses = []
            for _ in range(m):
                if rng.random() < 0.15:
                    clauses.append((rng.choice(lits),))
                else:
                    clauses.append((rng.choice(lits), rng.choice(lits)))
            cnf = CNF(num_vars=n, clauses=tuple(clauses))

            scc_sol = solve_2sat_scc(cnf)
            bf_sol = solve_3sat_bruteforce(cnf)
            if bf_sol is None:
                self.assertIsNone(scc_sol, f"2-SAT solver missed UNSAT on trial {trial}")
            else:
                self.assertIsNotNone(scc_sol, f"2-SAT solver missed SAT on trial {trial}")
                assert scc_sol is not None
                self.assertTrue(verify_cnf_assignment(cnf, scc_sol))

    def test_2sat_rejects_3_literal_clause(self) -> None:
        cnf = CNF(num_vars=3, clauses=((1, 2, 3),))
        with self.assertRaises(ValueError):
            solve_2sat_scc(cnf)

    def test_3sat_dpll_and_bruteforce_on_sat_and_php_unsat(self) -> None:
        sat_cnf = CNF(
            num_vars=4,
            clauses=((1, 2, -3), (-1, 3, 4), (2, -3, -4), (-2, -4, 1), (3, 4, -1)),
        )
        d_sol = solve_3sat_dpll(sat_cnf)
        b_sol = solve_3sat_bruteforce(sat_cnf)
        self.assertIsNotNone(d_sol)
        self.assertIsNotNone(b_sol)
        assert d_sol is not None and b_sol is not None
        self.assertTrue(verify_cnf_assignment(sat_cnf, d_sol))
        self.assertTrue(verify_cnf_assignment(sat_cnf, b_sol))

        for p in (2, 3, 4):
            php = pigeonhole_3cnf(p)
            self.assertTrue(all(len(c) <= 3 for c in php.clauses))
            self.assertIsNone(solve_3sat_dpll(php))
            self.assertIsNone(solve_3sat_bruteforce(php))

        php5 = pigeonhole_3cnf(5)
        self.assertTrue(all(len(c) <= 3 for c in php5.clauses))
        self.assertIsNone(solve_3sat_dpll(php5))


class TestKarpReductions(unittest.TestCase):
    def test_3sat_to_is_vc_clique_roundtrip_sat_and_unsat(self) -> None:
        sat_cnf = CNF(
            num_vars=3,
            clauses=((1, 2, -3), (-1, 2, 3), (1, -2, 3), (-1, -2, -3)),
        )
        assign = solve_3sat_dpll(sat_cnf)
        self.assertIsNotNone(assign)
        assert assign is not None

        ctr = StepCounter()
        is_inst = reduce_3sat_to_indep_set(sat_cnf, ctr)
        self.assertGreater(ctr.steps, 0)
        is_cert = sat_to_is_cert(sat_cnf, assign)
        self.assertTrue(verify_independent_set(is_inst, is_cert))
        recovered = is_to_sat_cert(sat_cnf, is_cert)
        self.assertTrue(verify_cnf_assignment(sat_cnf, recovered))

        vc_inst = indep_set_to_vertex_cover(is_inst)
        vc_cert = set(range(is_inst.num_vertices)) - is_cert
        self.assertTrue(verify_vertex_cover(vc_inst, vc_cert))
        self.assertFalse(verify_vertex_cover(vc_inst, set()))

        clique_inst = indep_set_to_clique(is_inst)
        self.assertTrue(verify_clique(clique_inst, is_cert))

        # Exhaustive UNSAT preservation check: 2-var unsat 3-CNF
        unsat_cnf = CNF(
            num_vars=2,
            clauses=((1, 2), (1, -2), (-1, 2), (-1, -2)),
        )
        unsat_is = reduce_3sat_to_indep_set(unsat_cnf)
        for comb in combinations(range(unsat_is.num_vertices), unsat_is.k):
            self.assertFalse(verify_independent_set(unsat_is, comb))

    def test_3sat_to_subset_sum_roundtrip_sat_and_unsat(self) -> None:
        sat_cnf = CNF(
            num_vars=3,
            clauses=((1,), (1, 1, -2), (-1, 2, 3), (-2, -3)),
        )
        assign = solve_3sat_dpll(sat_cnf)
        self.assertIsNotNone(assign)
        assert assign is not None

        ctr = StepCounter()
        ss_inst = reduce_3sat_to_subset_sum(sat_cnf, ctr)
        self.assertGreater(ctr.steps, 0)
        ss_cert = sat_to_subset_cert(sat_cnf, assign, ss_inst)
        self.assertTrue(verify_subset_sum(ss_inst, ss_cert))
        recovered = subset_to_sat_cert(sat_cnf, ss_inst, ss_cert)
        self.assertTrue(verify_cnf_assignment(sat_cnf, recovered))

        # Exhaustive UNSAT preservation check on tiny unsat CNF
        unsat_cnf = CNF(num_vars=1, clauses=((1,), (-1,)))
        unsat_ss = reduce_3sat_to_subset_sum(unsat_cnf)
        for r in range(len(unsat_ss.numbers) + 1):
            for comb in combinations(range(len(unsat_ss.numbers)), r):
                self.assertFalse(verify_subset_sum(unsat_ss, comb))


class TestGraphProblems(unittest.TestCase):
    def test_kruskal_mst_and_bfs(self) -> None:
        wg = WeightedGraph(
            num_vertices=5,
            edges=(
                (0, 1, 2),
                (1, 2, 3),
                (2, 3, 1),
                (3, 4, 4),
                (4, 0, 5),
                (0, 2, 2),
                (1, 4, 3),
            ),
        )
        weight, mst = kruskal_mst(wg)
        self.assertEqual(weight, 8)
        self.assertTrue(verify_spanning_tree(wg, mst))
        self.assertFalse(verify_spanning_tree(wg, mst[:-1]))

        unweighted = tuple((u, v) for u, v, _ in wg.edges)
        path = bfs_shortest_path(5, unweighted, 0, 3)
        self.assertEqual(path, [0, 2, 3])
        self.assertEqual(bfs_shortest_path(5, unweighted, 2, 2), [2])
        self.assertIsNone(bfs_shortest_path(4, ((0, 1), (2, 3)), 0, 3))

    def test_hamiltonian_cycle_and_tsp_reduction(self) -> None:
        # Cycle C_5: Hamiltonian
        c5_edges = ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0))
        hc = solve_hamiltonian_cycle(5, c5_edges)
        self.assertIsNotNone(hc)
        assert hc is not None
        self.assertTrue(verify_hamiltonian_cycle(5, c5_edges, hc))
        tsp = reduce_hc_to_tsp(5, c5_edges)
        self.assertTrue(verify_tsp_tour(tsp, hc))

        # Petersen graph (10 vertices, 15 edges): famously non-Hamiltonian
        petersen_edges = (
            # Outer 5-cycle: 0-1-2-3-4-0
            (0, 1), (1, 2), (2, 3), (3, 4), (4, 0),
            # Spokes: i -- i+5
            (0, 5), (1, 6), (2, 7), (3, 8), (4, 9),
            # Inner 5-star: 5-7-9-6-8-5
            (5, 7), (7, 9), (9, 6), (6, 8), (8, 5),
        )
        self.assertIsNone(solve_hamiltonian_cycle(10, petersen_edges))
        petersen_tsp = reduce_hc_to_tsp(10, petersen_edges)
        self.assertFalse(verify_tsp_tour(petersen_tsp, list(range(10))))


class TestDocsAttributionAndSafety(unittest.TestCase):
    def test_cli_determinism_and_caveat(self) -> None:
        out1 = run_all_demos()
        out2 = run_all_demos()
        self.assertEqual(out1, out2)
        self.assertIn(ATTRIBUTION, out1)
        self.assertIn("OPEN", out1)
        self.assertIn("NOT a proof that P != NP", out1)
        self.assertEqual(demos_main(), 0)

    def test_constitution_invariants_and_attribution(self) -> None:
        self.assertEqual(
            ATTRIBUTION,
            "Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude",
        )
        self.assertEqual(
            CONSTITUTION_INVARIANTS,
            {
                "sentience_claimed": False,
                "l5_agi_qualified": False,
                "external_actions": 0,
                "offline_cost_usd": 0.00,
            },
        )
        self.assertEqual(p_vs_np.ATTRIBUTION, ATTRIBUTION)

    def test_docs_contain_required_citations_and_honest_status(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        essay = (REPO_ROOT / "docs" / "P_VS_NP_EXPLORATION.md").read_text(encoding="utf-8")

        for doc in (readme, essay):
            self.assertIn(ATTRIBUTION, doc)
            self.assertIn("OPEN", doc)
            self.assertIn("sentience_claimed", doc)
            self.assertIn("l5_agi_qualified", doc)
            self.assertIn("external_actions", doc)

        required_markers = [
            "Turing",
            "Cook",
            "Karp",
            "Levin",
            "Baker",
            "Razborov",
            "Aaronson",
            "Gödel",
            "Ladner",
            "Branch",
            "Carlini",
            "García",
            "Goodfellow",
            "Greshake",
            "Jones",
            "Yupei",
            "arXiv:2310.12815",
            "Mądry",
            "Madry",
            "Perez",
            "Ribeiro",
            "Sharma",
            "Vaswani",
            "Wei",
            "Zou",
            "Milad Nasr",
            "16(42)",
            "Zoe Autonomy",
            "verification-exploitation-asymmetry.md",
            "The P vs NP Shadow",
        ]
        for marker in required_markers:
            self.assertIn(marker, essay, f"Missing marker {marker!r} in essay")

    def test_deck_builder_script_offline_and_attributed(self) -> None:
        deck_script = REPO_ROOT / "scripts" / "build_p_vs_np_deck.py"
        self.assertTrue(deck_script.is_file())
        source = deck_script.read_text(encoding="utf-8")
        self.assertIn("ATTRIBUTION", source)
        self.assertIn("The P vs NP Shadow", source)
        self.assertIn("Zoe_P_vs_NP_Complexity_Exploration_Nov30_2026.pptx", source)

        forbidden_net = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ssl", "subprocess"}
        tree = ast.parse(source, filename=str(deck_script))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], forbidden_net)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], forbidden_net)

    def test_ast_zero_forbidden_network_imports(self) -> None:
        forbidden = {
            "urllib",
            "http",
            "socket",
            "requests",
            "httpx",
            "aiohttp",
            "ssl",
            "ftplib",
            "smtplib",
            "subprocess",
            "webbrowser",
        }
        src_dir = REPO_ROOT / "src" / "p_vs_np"
        py_files = sorted(src_dir.glob("*.py"))
        self.assertEqual(len(py_files), 6)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertNotIn(top, forbidden, f"{top} imported in {path}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertNotIn(top, forbidden, f"{top} imported in {path}")


if __name__ == "__main__":
    unittest.main()
