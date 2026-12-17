"""Comprehensive verification suite for Clean-Room Horst Zuse (1991) Engine.

Verifies Chapters 4-10 of Horst Zuse (1991), "Software Complexity: Measures and Methods",
including all audited print/MDS errata fixes, exact textbook flowgraph ground truth
(P1, P2, P3, P4, P6, P6F, P8, PWS, PWN, PWN1, SE4, SE5, LC1, LD, PRATH1A, PRATH1B),
BSEQ/BALT Modified Extensive Structure axioms A1-A5, Bache's 9 Axioms on VINAP-PD/SUM,
Sec. 9.6 exact Fraction ordinal-mean drift, Paper #27 scale certification for A_tau(p) vs.
Fuzzy-Trace ordinal gist tiers, and live ABLATION/Zoe operational bridges.
"""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_zuse_complexity_v1 as z


def _mk_fg(edges, start="1", exit_node=None) -> z.ZuseFlowgraph:
    nodes = sorted(
        {str(x) for u, v in edges for x in (u, v)},
        key=lambda val: (0, int(val)) if val.isdigit() else (1, val),
    )
    end = str(exit_node) if exit_node is not None else nodes[-1]
    return z.ZuseFlowgraph(nodes, [(str(u), str(v)) for u, v in edges], str(start), end)


# Canonical Zuse (1991) benchmark flowgraphs
P1 = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (9, 10), (10, 11), (11, 12)])
P2 = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 8), (4, 5), (4, 6), (5, 7), (6, 7), (7, 9), (8, 9), (9, 10), (10, 11), (11, 12)])
P3 = _mk_fg([(1, 2), (2, 3), (2, 11), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (9, 10), (10, 11), (11, 12)])
P4 = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (9, 10), (10, 11), (11, 2), (11, 12)])
P6 = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (9, 10), (10, 11), (11, 8), (11, 12)])
P6F = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (8, 11), (9, 10), (10, 11), (11, 12)])
P8 = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (7, 9), (8, 10), (9, 10), (10, 11), (11, 4), (11, 12)])
PWS = _mk_fg([(1, 2), (2, 3), (2, 4), (3, 5), (4, 5), (5, 6), (5, 7), (6, 8), (7, 8), (8, 9), (8, 10), (9, 11), (10, 11), (11, 12)])
PWN = _mk_fg([(1, 2), (1, 9), (2, 3), (2, 8), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (8, 10), (9, 10)])
PWN1 = _mk_fg([(1, 2), (1, 9), (2, 3), (2, 8), (3, 4), (3, 5), (4, 6), (5, 6), (6, 7), (7, 8), (8, 10), (9, 6)])
SE4 = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 2), (4, 5), (5, 6), (6, 7), (7, 5), (7, 8)])
SE5 = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 2), (4, 5), (5, 6), (6, 4), (6, 7)])
LC1 = _mk_fg([(1, 2), (2, 3), (2, 4), (3, 4), (3, 5), (4, 3), (4, 5), (5, 6)])
LD = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 5), (4, 2), (4, 5), (5, 6)])
PRATH1A = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 2), (3, 5), (5, 6), (6, 7), (7, 5), (6, 8), (8, 9), (9, 10), (10, 8), (9, 11)])
PRATH1B = _mk_fg([(1, 2), (2, 3), (3, 4), (3, 11), (4, 5), (5, 6), (6, 7), (6, 2), (7, 8), (8, 9), (9, 10), (10, 8), (9, 5)])


class TestRepresentationalMeasurementAndScales:
    def test_statement_meaningfulness_hierarchy(self):
        # Ordinal allows median/rank_order, forbids arithmetic_mean and ratio/CREF
        assert z.check_statement_meaningfulness("median", z.ScaleType.ORDINAL)["meaningful"] is True
        assert z.check_statement_meaningfulness("rank_order", "ordinal")["meaningful"] is True
        res_mean_ord = z.check_statement_meaningfulness("arithmetic_mean", z.ScaleType.ORDINAL)
        assert res_mean_ord["meaningful"] is False
        assert res_mean_ord["recommended_safe_alternative"] == "median_or_rank_order"
        assert z.check_statement_meaningfulness("percentage_change_cref", z.ScaleType.ORDINAL)["meaningful"] is False

        # Interval allows mean (with corrected a > 0 affine transform), forbids ratio/CREF
        res_int = z.check_statement_meaningfulness("arithmetic_mean", z.ScaleType.INTERVAL)
        assert res_int["meaningful"] is True
        assert "a > 0" in res_int["admissible_transformation"]
        assert z.check_statement_meaningfulness("ratio_comparison", z.ScaleType.INTERVAL)["meaningful"] is False

        # Ratio allows additivity and CREF; Absolute allows exact_count
        assert z.check_statement_meaningfulness("percentage_change_cref", z.ScaleType.RATIO)["meaningful"] is True
        assert z.check_statement_meaningfulness("additivity", z.ScaleType.RATIO)["meaningful"] is True
        assert z.check_statement_meaningfulness("exact_count", z.ScaleType.RATIO)["meaningful"] is False
        assert z.check_statement_meaningfulness("exact_count", z.ScaleType.ABSOLUTE)["meaningful"] is True

    def test_sec96_ordinal_mean_instability_exact_fraction(self):
        # Zuse Fig. 2.12 (p. 22) & Fig. 9.51 (p. 557), fixing -0.01 MDS truncation erratum
        res = z.verify_ordinal_mean_instability()
        assert res["sample_size"] == 10
        assert res["mean_nearest_program_drifted"] is True
        assert res["all_medians_invariant"] is True

        tr = res["transforms"]
        assert tr["MCC-V2"]["exact_mean"] == "33/10"
        assert tr["MCC-V2"]["exact_mean_float"] == 3.3
        assert set(tr["MCC-V2"]["nearest_programs"]) == {"PWS", "P10"}
        assert tr["MCC-VQ2"]["exact_mean"] == "201/10"
        assert tr["MCC-VQ3"]["exact_mean"] == "997/10"
        assert tr["MCC-VQ4"]["exact_mean"] == "5157/10"  # Fixes 515.69 print erratum
        assert tr["MCC-VQ5"]["exact_mean"] == "27493/10"
        # Under strictly increasing x^5, nearest program shifts away from PWS/P10 to P6/P8/P11
        assert "P11" in tr["MCC-VQ5"]["nearest_programs"]
        assert "PWS" not in tr["MCC-VQ5"]["nearest_programs"]

    def test_sec97_cref_percentage(self):
        assert z.compute_cref_percentage(6.0, 3.0) == {"defined": True, "cref_pct": 100.0, "increased": True}
        assert z.compute_cref_percentage(3.0, 0.0) == {"defined": True, "cref_pct": 300.0, "increased": True}
        undef = z.compute_cref_percentage(-1.0, 4.0)
        assert undef["defined"] is False
        assert undef["cref_pct"] is None

    def test_paper27_kloster_scale_hierarchy_certification(self):
        cert = z.certify_zoe_kloster_scale_hierarchy(tau=0.05)
        a_tau = cert["accessible_volume_a_tau"]
        gist = cert["fuzzy_trace_gist_tiers"]
        assert a_tau["scale_type"] == "RATIO"
        assert a_tau["modified_extensive_structure"] is True
        assert a_tau["directly_additive"] is True
        assert a_tau["arithmetic_mean_meaningful"] is True
        assert a_tau["ratio_and_cref_meaningful"] is True

        assert gist["scale_type"] == "ORDINAL"
        assert gist["arithmetic_mean_meaningful"] is False
        assert gist["ratio_and_cref_meaningful"] is False
        assert gist["median_meaningful"] is True
        assert gist["rank_order_meaningful"] is True
        assert cert["constitutional"] == z.CONSTITUTIONAL_FLAGS


class TestBseqBaltModifiedExtensiveStructures:
    @staticmethod
    def _generators():
        p1_seq = _mk_fg([(1, 2), (2, 3)])
        d1 = _mk_fg([(1, 2), (1, 3), (2, 4), (3, 4)])
        d1_nest = _mk_fg([(1, 2), (1, 5), (2, 3), (2, 4), (3, 5), (4, 5)])
        d1_2 = z.ZuseFlowgraph.compose_bseq(d1, d1)
        return [p1_seq, d1, d1_nest, d1_2]

    def test_bseq_extensive_and_non_extensive_measures(self):
        gens = self._generators()
        eval_m = lambda key: (lambda g: z.evaluate_zuse_minimal_vector(g)[key])

        # Directly additive BSEQ Ratio Scales
        for k in ("MCC-V2", "LOC", "VINAP-PD", "VINAP-SUM", "SCOPE", "PEN"):
            r = z.verify_modified_extensive_structure(gens, eval_m(k), z.ZuseFlowgraph.compose_bseq)
            assert r["extensive_structure"] is True, k
            assert r["directly_additive_ratio_scale"] is True, k
            assert r["additive_shift_constant"] == 0.0, k

        # Constant-shift BSEQ Extensive Structures (including p. 486 PIWO shift -1 fix!)
        for k, shift in (("MCC-V", -1.0), ("C2", 1.0), ("PIWO", -1.0)):
            r = z.verify_modified_extensive_structure(gens, eval_m(k), z.ZuseFlowgraph.compose_bseq)
            assert r["extensive_structure"] is True, k
            assert r["directly_additive_ratio_scale"] is False, k
            assert r["additive_shift_constant"] == shift, k

        # DMAX fails Strict Archimedean (max-idempotent; fixes p. 280/531/539 AR=Y erratum!)
        r_dmax = z.verify_modified_extensive_structure(gens, eval_m("DMAX"), z.ZuseFlowgraph.compose_bseq)
        assert r_dmax["extensive_structure"] is False
        assert r_dmax["is_max_idempotent"] is True
        assert r_dmax["axioms"]["A5_strict_archimedean"] is False

        # N-MCCABE density fails Weak Monotonicity
        r_nmcc = z.verify_modified_extensive_structure(gens, eval_m("N-MCCABE"), z.ZuseFlowgraph.compose_bseq)
        assert r_nmcc["extensive_structure"] is False
        assert r_nmcc["axioms"]["A4_weak_monotonicity"] is False

    def test_balt_extensive_and_associativity_failures(self):
        gens = self._generators()
        eval_m = lambda key: (lambda g: z.evaluate_zuse_minimal_vector(g)[key])

        # MCC-V & PATH directly additive under BALT; MCC-V2 (+1), LOC (+2), C2 (+5) shifted
        for k, direct, shift in (
            ("MCC-V", True, 0.0),
            ("PATH", True, 0.0),
            ("MCC-V2", False, 1.0),
            ("LOC", False, 2.0),
            ("C2", False, 5.0),
        ):
            r = z.verify_modified_extensive_structure(gens, eval_m(k), z.ZuseFlowgraph.compose_balt)
            assert r["extensive_structure"] is True, k
            assert r["directly_additive_ratio_scale"] is direct, k
            assert r["additive_shift_constant"] == shift, k

        # PATH is ALSO multiplicative under BSEQ -> sole Absolute Scale under BSEQ + BALT
        g_a, g_b = gens[1], gens[2]
        pa = z.evaluate_zuse_minimal_vector(g_a)["PATH"]
        pb = z.evaluate_zuse_minimal_vector(g_b)["PATH"]
        assert z.evaluate_zuse_minimal_vector(z.ZuseFlowgraph.compose_bseq(g_a, g_b))["PATH"] == pa * pb
        assert z.evaluate_zuse_minimal_vector(z.ZuseFlowgraph.compose_balt(g_a, g_b))["PATH"] == pa + pb

        # Nesting-sensitive measures fail BALT Associativity A2 (AS1 != AS2)
        for k in ("VINAP-PD", "SCOPE", "BAND", "PIWO", "DMAX"):
            r = z.verify_modified_extensive_structure(gens, eval_m(k), z.ZuseFlowgraph.compose_balt)
            assert r["extensive_structure"] is False, k
            assert r["axioms"]["A2_weak_associativity"] is False, k


class TestCanonicalZuseFlowgraphs:
    def test_p1_p2_p3_p4_exact_tables(self):
        v1 = z.evaluate_zuse_minimal_vector(P1)
        assert v1["LOC"] == 12 and v1["EDGES"] == 13 and v1["DEC"] == 2
        assert v1["UNSTRUCT"] == 0 and v1["H-RED"] == 0 and v1["IDSL"] == 1
        assert v1["MCC-V"] == 3 and v1["MCC-V2"] == 2 and v1["MCC-EV"] == 1 and v1["MCC-EV0"] == 0
        assert v1["PRIMES"] == 2 and v1["VINAP-PD"] == 2 and v1["VINAP-SUM"] == 2 and v1["PATH"] == 4
        assert v1["SCOPE"] == 16 and v1["PEN"] == 4 and v1["AVG"] == 1.3333 and v1["NL"] == 0
        assert v1["PIWO"] == 3 and v1["CPIWO"] == 0 and v1["UN"] == 0 and v1["UOV"] == 0
        assert v1["BAND"] == 16 and v1["DTOT"] == 2 and v1["DMAX"] == 1 and v1["MIN"] == 2 and v1["Z"] == 3
        assert v1["BLA-HA"] == 2 and v1["BLA-W"] == 2 and v1["BLA-WR"] == 0.5
        assert v1["CSG"] == 3.0 and v1["CR"] == 0.0 and v1["CD"] == 0 and v1["CN"] == 4

        v2 = z.evaluate_zuse_minimal_vector(P2)
        assert v2["PRIMES"] == 2 and v2["VINAP-PD"] == 3 and v2["VINAP-SUM"] == 3 and v2["PATH"] == 3
        assert v2["SCOPE"] == 19 and v2["PEN"] == 7 and v2["PIWO"] == 4 and v2["UN"] == 1 and v2["UOV"] == 0
        assert v2["BAND"] == 19 and v2["N-BAND"] == 1.5833 and v2["E-BAND-CYC"] == 1.5
        assert v2["DTOT"] == 3 and v2["DMAX"] == 2 and v2["MIN"] == 3 and v2["Z"] == 4
        assert v2["CSG"] == 3.25 and v2["CR"] == 0.5 and v2["CD"] == 1 and v2["CN"] == 5

        v3 = z.evaluate_zuse_minimal_vector(P3)
        assert v3["SCOPE"] == 24 and v3["PEN"] == 12 and v3["AVG"] == 2.0 and v3["NL"] == 0
        assert v3["PRIMES"] == 3 and v3["PIWO"] == 6 and v3["UN"] == 2 and v3["UOV"] == 0

        v4 = z.evaluate_zuse_minimal_vector(P4)
        assert v4["UNSTRUCT"] == 0 and v4["H-RED"] == 0 and v4["IDSL"] == 2 and v4["N-LOOPS"] == 1 and v4["LC"] == 1
        assert v4["SCOPE"] == 26 and v4["PEN"] == 14 and v4["NL"] == 10 and v4["SCOPE-D"] == 1 and v4["SCOPE-NL"] == 1
        assert v4["PIWO"] == 6 and v4["CPIWO"] == 2 and v4["UN"] == 2 and v4["UOV"] == 0
        assert v4["MWD-MH"] == 4 and v4["MWD-HB"] == 4 and v4["MWD-LC"] == 4 and v4["PATH"] == 5

    def test_p6_p6f_p8_unstructured_and_piwowarski_partition(self):
        # P6 vs P4: identical PIWO=6, CPIWO=2, separated cleanly by UN/UOV (2/0 vs 0/1)!
        v6 = z.evaluate_zuse_minimal_vector(P6)
        assert v6["UNSTRUCT"] == 1 and v6["H-RED"] == -1  # Fixes Zuse MDS H-RED=0 bug on 2-entry loop!
        assert v6["PRIMES"] == 2 and v6["MCC-EV"] == 2 and v6["MCC-EV0"] == 1
        assert v6["SCOPE"] == 19 and v6["PEN"] == 7 and v6["NL"] == 3
        assert v6["PIWO"] == 6 and v6["CPIWO"] == 2 and v6["UN"] == 0 and v6["UOV"] == 1
        assert v6["UO"] == 1 and v6["UOD"] == 0 and v6["UODD"] == 0
        assert v6["UNSTR"] == 1 and v6["UNST"] == 1.0 and v6["UNSTZ"] == 0.3333  # Fixes Fig. 8.366 MDS UNSTZ=1.0 bug!
        assert v6["BAND"] == -1 and v6["DTOT"] == -1 and v6["MIN"] == -1

        # P6F (reversed forward jump 8->11): acyclic -> H-RED=0, UOD=1 (fixes Def. 8.178 negation)
        v6f = z.evaluate_zuse_minimal_vector(P6F)
        assert v6f["UNSTRUCT"] == 1 and v6f["H-RED"] == 0
        assert v6f["PIWO"] == 6 and v6f["CPIWO"] == 2 and v6f["UN"] == 0 and v6f["UOV"] == 1
        assert v6f["UO"] == 0 and v6f["UOD"] == 1 and v6f["UODD"] == 0
        assert v6f["UNSTR"] == 1 and v6f["UNST"] == 1.0 and v6f["UNSTZ"] == 0.3333

        # P8 (back jump 11->4): nests (7,11) and overlaps (3,11)
        v8 = z.evaluate_zuse_minimal_vector(P8)
        assert v8["UNSTRUCT"] == 1 and v8["H-RED"] == -1
        assert v8["PRIMES"] == 2 and v8["VINAP-PD"] == 9
        assert v8["SCOPE"] == 23 and v8["PEN"] == 11 and v8["NL"] == 7
        assert v8["PIWO"] == 7 and v8["CPIWO"] == 3 and v8["UN"] == 1 and v8["UOV"] == 1 and v8["UO"] == 1
        assert v8["UNSTR"] == 1 and v8["UNST"] == 0.3333 and v8["UNSTZ"] == 0.3333

    def test_pws_pwn_pwn1_ld_lc1_se4_se5_prath(self):
        v_pws = z.evaluate_zuse_minimal_vector(PWS)
        v_pwn = z.evaluate_zuse_minimal_vector(PWN)
        v_pwn1 = z.evaluate_zuse_minimal_vector(PWN1)
        assert v_pws["PRIMES"] == 3 and v_pws["PATH"] == 8 and v_pws["VINAP-PD"] == 3 and v_pws["PIWO"] == 4
        assert v_pwn["PRIMES"] == 3 and v_pwn["PATH"] == 4 and v_pwn["VINAP-PD"] == 6 and v_pwn["PIWO"] == 7 and v_pwn["UN"] == 3
        assert v_pwn1["PRIMES"] == 2 and v_pwn1["PIWO"] == 8 and v_pwn1["UN"] == 2 and v_pwn1["UOV"] == 1 and v_pwn1["UOD"] == 1
        assert v_pwn1["UNST"] == 0.5556 and v_pwn1["UNSTZ"] == 0.3333

        # Oulsham LD (mutually overlapping loops -> UODD = 1)
        v_ld = z.evaluate_zuse_minimal_vector(LD)
        assert v_ld["UNSTRUCT"] == 1 and v_ld["PRIMES"] == 1 and v_ld["MCC-EV"] == 2
        assert v_ld["PIWO"] == 5 and v_ld["CPIWO"] == 2 and v_ld["UOV"] == 1 and v_ld["UODD"] == 1

        # Non-reducible LC1 (2-entry loop {3,4})
        v_lc1 = z.evaluate_zuse_minimal_vector(LC1)
        assert v_lc1["H-RED"] == -1 and v_lc1["N-LOOPS"] == -1 and v_lc1["LC"] == -1
        assert v_lc1["SCOPE"] == 12 and v_lc1["PEN"] == 6 and v_lc1["NL"] == 4 and v_lc1["SCOPE-NL"] == 2
        assert v_lc1["KNOTS"] == 1

        # Sec. 9.3.3 M1 paradox: SE5 -> SE4 (inserting 1 statement splits 1 unstructured prime into 2 structured primes!)
        v_se5 = z.evaluate_zuse_minimal_vector(SE5)
        v_se4 = z.evaluate_zuse_minimal_vector(SE4)
        assert v_se5["PRIMES"] == 1 and v_se4["PRIMES"] == 2
        assert v_se5["MCC-EV0"] == 1 and v_se4["MCC-EV0"] == 0
        assert v_se5["PIWO"] == 5 and v_se4["PIWO"] == 3
        assert v_se5["LC"] == 2 and v_se4["LC"] == 1
        assert v_se5["H-RED"] == 0 and v_se4["H-RED"] == 0

        # Prather sequential vs nested do-while loops
        v_pa = z.evaluate_zuse_minimal_vector(PRATH1A)
        v_pb = z.evaluate_zuse_minimal_vector(PRATH1B)
        assert v_pa["SCOPE"] == 20 and v_pa["PEN"] == 9 and v_pa["NL"] == 9 and v_pa["LC"] == 1 and v_pa["PATH"] == 8
        assert v_pb["SCOPE"] == 29 and v_pb["PEN"] == 18 and v_pb["NL"] == 18 and v_pb["LC"] == 3 and v_pb["PATH"] == 4

    def test_tarjan_strong_connectivity_erratum_fix(self):
        # Def. 5.13 p. 70 counterexample: weakly connected + every node on a cycle,
        # yet NOT strongly connected (two cycles 1<->2 and 3<->4 bridged one-way by 2->3).
        g = _mk_fg([(1, 2), (2, 1), (2, 3), (3, 4), (4, 3)], start="1", exit_node="4")
        assert g.is_strongly_connected() is False
        g_sc = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 1)], start="1", exit_node="4")
        assert g_sc.is_strongly_connected() is True

    def test_knots_linear_crossing_erratum_fix(self):
        # Def. 8.157 Cond. 2 erratum fix: crossing edges (1,4) and (2,5) must produce 1 knot;
        # strictly nested edges (1,5) and (2,4) must produce 0 knots.
        g_cross = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 5), (1, 4), (2, 5)])
        g_nest = _mk_fg([(1, 2), (2, 3), (3, 4), (4, 5), (1, 5), (2, 4)])
        assert z.compute_knots_linear(g_cross, ["1", "2", "3", "4", "5"]) == 1
        assert z.compute_knots_linear(g_nest, ["1", "2", "3", "4", "5"]) == 0


class TestHalsteadBacheAndOperationalBridges:
    def test_halstead_gcd_and_monotonicity_violation(self):
        # Sec. 8.2 Euclid GCD example: n1=9, n2=6, N1=31, N2=21 -> N=52, V=203.16, D=15.75, E=3199.74
        h = z.halstead_metrics(9, 6, 31, 21)
        assert h["HALST-N"] == 52
        assert h["HALST-VC"] == 15
        assert abs(h["HALST-V"] - 203.1583) < 0.01
        assert abs(h["HALST-D"] - 15.75) < 0.01
        assert abs(h["HALST-E"] - 3199.74) < 0.1

    def test_bache_9_axioms_on_vinap(self):
        res = z.verify_bache_9_axioms_on_vinap()
        assert res["all_9_axioms_satisfied_vinap_pd"] is True
        assert res["all_9_axioms_satisfied_vinap_sum"] is True
        assert len(res["axioms"]["VINAP-PD"]) == 9

    def test_analyze_cfg_zuse_v1_and_scale_audit_bridges(self):
        res_struct = z.analyze_cfg_zuse_v1(P1.nodes, P1.edges, P1.start, P1.exit_node)
        assert res_struct["contract"] == z.CONTRACT
        assert res_struct["structured"] is True
        assert res_struct["reducible"] is True
        assert res_struct["can_collapse_structured_locally"] is True
        assert res_struct["prime_tree"]["irreducible_primes"] == []
        assert len(res_struct["audit_sha384"]) == 96
        assert res_struct["constitutional"] == z.CONSTITUTIONAL_FLAGS

        res_unstruct = z.analyze_cfg_zuse_v1(P8.nodes, P8.edges, P8.start, P8.exit_node)
        assert res_unstruct["structured"] is False
        assert res_unstruct["reducible"] is False
        assert res_unstruct["can_collapse_structured_locally"] is False
        assert len(res_unstruct["prime_tree"]["irreducible_primes"]) == 1
        assert res_unstruct["ratio_scale_bseq_metrics"]["UOV"] == 1
        assert res_unstruct["ratio_scale_bseq_metrics"]["PIWO_BSEQ_RATIO"] == 6

        audit = z.evaluate_zuse_scale_audit(top_probs=[0.72, 0.18, 0.07, 0.03], tau_used=0.05)
        assert audit["contract"] == z.CONTRACT
        assert audit["a_tau_observed"] == 3
        assert audit["bache_9_axioms"]["vinap_pd_all_9_ok"] is True
        assert audit["sec96_ordinal_mean_guard"]["mean_drifted_under_monotonic_transform"] is True
        assert audit["sec96_ordinal_mean_guard"]["median_strictly_invariant"] is True
        assert len(audit["audit_sha384"]) == 96
        assert audit["constitutional"] == z.CONSTITUTIONAL_FLAGS

    def test_live_wiring_in_fuzzy_trace_and_ablation_partition(self):
        from desktop.zoe_fuzzy_trace_v26 import evaluate_inverse_spine_v1_audit

        ft_audit = evaluate_inverse_spine_v1_audit(
            prompt="Analyze stripped firmware CFG",
            reply="Structured prime decomposition verified.",
            gist_summary="Two sequential structured primes with zero overlaps.",
            verbatim_units=["prime_1: (3,6)", "prime_2: (7,10)"],
            top_probs=[0.86, 0.09, 0.03, 0.02],
            tau_used=0.05,
        )
        zuse_ft = ft_audit["zuse_complexity_v1"]
        assert zuse_ft["contract"] == z.CONTRACT
        assert zuse_ft["a_tau_observed"] == 2
        assert zuse_ft["scale_certification"]["accessible_volume_a_tau"]["modified_extensive_structure"] is True
        assert zuse_ft["scale_certification"]["fuzzy_trace_gist_tiers"]["arithmetic_mean_meaningful"] is False
        assert zuse_ft["bache_9_axioms"]["vinap_pd_all_9_ok"] is True

        ablation_root = Path("/home/cowboy/ablation")
        if ablation_root.is_dir():
            if str(ablation_root) not in sys.path:
                sys.path.insert(0, str(ablation_root))
            from ablation.zoe_stem.partition_wrapper import preprocess_cfg_inverse_spine

            spine = preprocess_cfg_inverse_spine(
                {
                    "cfg_edges": [[u, v] for u, v in P8.edges],
                    "entry_block": P8.start,
                    "sink_block": P8.exit_node,
                }
            )
            zuse_cfg = spine["zuse_complexity_v1"]
            assert zuse_cfg["contract"] == z.CONTRACT
            assert zuse_cfg["structured"] is False
            assert zuse_cfg["reducible"] is False
            assert zuse_cfg["ratio_scale_bseq_metrics"]["UOV"] == 1
            assert zuse_cfg["ratio_scale_bseq_metrics"]["PIWO_BSEQ_RATIO"] == 6
            assert zuse_cfg["ratio_scale_bseq_metrics"]["VINAP-PD"] == 9

    def test_zero_em_dashes_in_engine_and_tests(self):
        for path in (REPO_ROOT / "desktop" / "zoe_zuse_complexity_v1.py", Path(__file__)):
            assert "\u2014" not in path.read_text(encoding="utf-8"), f"U+2014 em dash found in {path}"
