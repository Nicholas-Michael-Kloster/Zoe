"""Tier-5 White-Box Adversarial Hardening Tests (M5-P2-T5)."""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import sys
import time
import unittest
import warnings

from Crypto.Cipher import AES, DES
from Crypto.Util.Padding import pad
import numpy as np
from pptx import Presentation
import pytest

ROOT = Path(__file__).resolve().parents[3]
for _p in (ROOT / "guiai-lab", ROOT / "components" / "Zoe-Autonomy" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.kloster_experimental_cipher import (
    DEFAULT_FULL_ROUNDS,
    _encrypt_block_rks,
    attack_1round_key_recovery,
    decrypt,
    decrypt_block,
    encrypt,
    encrypt_block,
    invert_round_key_to_master,
    key_schedule,
    run_statistical_diagnostics,
)
from guiai.gem.kloster_impossibility_bounds import (
    STATUS_ABSTAIN,
    STATUS_DECIDE_SIGNAL,
    STATUS_REFUSED_HARD,
    STATUS_REFUSED_IMPOSSIBLE,
    STATUS_VULNERABLE_LOW_DENSITY,
    STATUS_VULNERABLE_TOY_PARAMS,
    _encode_symbol_stream,
    evaluate_post_quantum_hardness,
    evaluate_round_diffusion_cliff,
    evaluate_shannon_otp_secrecy,
    map_round_cliff_curve,
)
from guiai.gem.kloster_solvers_block_pk_pq import (
    solve_2des_mitm,
    solve_aes128_reduced_square,
    solve_cbc_mac_forgery,
    solve_ctr_nonce_reuse,
    solve_dh_pohlig_hellman,
    solve_dlp_bsgs,
    solve_dsa_elgamal_nonce_reuse,
    solve_ecb_oracle,
    solve_merkle_hellman_lll,
    solve_rsa_common_modulus,
    solve_rsa_fermat,
    solve_rsa_pollard_p1_and_rho,
    solve_truncated_hash_floyd_collision,
)
from guiai.gem.kloster_solvers_classical_stream import (
    _DEFAULT_PROSE,
    _PLAYFAIR_ALPHA,
    _affine_encrypt,
    _build_playfair_square,
    _clean_az,
    _columnar_encrypt,
    _hill_apply,
    _playfair_crypt_indices,
    _playfair_prep_plaintext,
    _rail_encrypt,
    STATUS_SOLVED,
    solve_caesar_affine,
    solve_columnar_transposition,
    solve_hill_cipher,
    solve_lcg_parameters,
    solve_mt19937_state,
    solve_playfair,
    solve_rail_fence,
    solve_rc4_bias_and_reuse,
    solve_reduced_chacha_salsa,
)
from guiai.gem.kloster_unified_observatory import classify_family, route_and_solve
from guiai.gem.presentation.ledger import find_hygiene_violations

_REFUSALS = (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE, STATUS_REFUSED_HARD)


def _load_script(path: Path, name: str) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _slide_text(slide: object) -> str:
    parts: list[str] = []
    for sh in slide.shapes:  # type: ignore[attr-defined]
        if getattr(sh, "has_text_frame", False) and sh.text_frame.text:
            parts.append(sh.text_frame.text)
    return "\n".join(parts)


class TestCryptanalysisTier5Adversarial(unittest.TestCase):
    """White-box adversarial edge-path and invariant tests across M1-M4."""

    def test_t5_m1_round_index_and_input_validation(self) -> None:
        key = bytes.fromhex("00112233445566778899aabbccddeeff")
        pt = bytes(16)
        nonce = bytes(12)
        rk1 = key_schedule(key, 1)[-1]
        self.assertEqual(invert_round_key_to_master(rk1, 1), key)

        for bad_idx in (True, False, 1.5, -1):
            with self.assertRaises(ValueError):
                invert_round_key_to_master(rk1, bad_idx)  # type: ignore[arg-type]
        for bad_rk in (memoryview(rk1), b"short", "00" * 16):
            with self.assertRaises(ValueError):
                invert_round_key_to_master(bad_rk, 1)  # type: ignore[arg-type]

        for bad_rnd in (True, False, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                encrypt_block(pt, key, rounds=bad_rnd)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                decrypt_block(pt, key, rounds=bad_rnd)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                encrypt(pt, key, nonce, rounds=bad_rnd)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                decrypt(bytes(48), key, nonce, rounds=bad_rnd)  # type: ignore[arg-type]

        for bad_arg in (
            (b"short", key),
            (pt, b"short"),
            (pt, memoryview(key)),
        ):
            with self.assertRaises(ValueError):
                encrypt_block(bad_arg[0], bad_arg[1])  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            encrypt(b"abc", key, b"")
        with self.assertRaises(ValueError):
            decrypt(b"short_ct", key, nonce, rounds=DEFAULT_FULL_ROUNDS)

        for bad_rlist in ([True], [2, True], [1, 0], [1.5]):
            with self.assertRaises(ValueError):
                run_statistical_diagnostics(key, bad_rlist)  # type: ignore[arg-type]

    def test_t5_m2_lwe_primal_subdimension_monotonicity_and_bounds(self) -> None:
        v_314 = evaluate_post_quantum_hardness("lwe", {"n": 256, "k": 1, "m": 314, "q": 3329, "sigma": 1.0})
        v_2000 = evaluate_post_quantum_hardness("lwe", {"n": 256, "k": 1, "m": 2000, "q": 3329, "sigma": 1.0})
        self.assertEqual(v_314["status"], STATUS_VULNERABLE_TOY_PARAMS)
        self.assertEqual(v_2000["status"], STATUS_VULNERABLE_TOY_PARAMS)
        self.assertLess(v_2000["details"]["estimated_classical_bits"], 100.0)
        self.assertLessEqual(
            v_2000["details"]["estimated_classical_bits"],
            v_314["details"]["estimated_classical_bits"],
        )

        nist_cases = [
            ("ml-kem", {"n": 256, "k": 2, "m": 512, "q": 3329, "eta": 3}),
            ("ml-kem", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2}),
            ("ml-kem", {"n": 256, "k": 4, "m": 1024, "q": 3329, "eta": 2}),
            ("ml-dsa", {"n": 256, "k": 4, "m": 1024, "q": 8380417, "sigma": 2.0}),
            ("ml-dsa", {"n": 256, "k": 5, "m": 1280, "q": 8380417, "sigma": 2.0}),
        ]
        for scheme, params in nist_cases:
            res = evaluate_post_quantum_hardness(scheme, params)
            self.assertEqual(res["status"], STATUS_REFUSED_HARD)
            self.assertTrue(res["impossible_or_hard"])

        for bad_params in (
            {"n": 0, "k": 1, "m": 16, "q": 97, "sigma": 1.0},
            {"n": 8, "k": 0, "m": 16, "q": 97, "sigma": 1.0},
            {"n": 8, "k": 1, "m": 0, "q": 97, "sigma": 1.0},
            {"n": 8, "k": 1, "m": 16, "q": 1, "sigma": 1.0},
            {"n": 8, "k": 1, "m": 16, "q": 97, "sigma": 0.0},
            {"n": 8, "k": 1, "m": -5, "q": 97, "sigma": -1.0},
        ):
            bad_res = evaluate_post_quantum_hardness("lwe", bad_params)
            self.assertEqual(bad_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(bad_res["impossible_or_hard"])

        for samples in ([], [1, 2, 3, 4, 5]):
            cliff = evaluate_round_diffusion_cliff(samples)
            self.assertEqual(cliff["action"], STATUS_ABSTAIN)
            self.assertTrue(cliff["impossible_or_hard"])

        for otp_args in (([], None), ([b""], None), ([b"abc"], [-1]), ([], [-5])):
            otp_res = evaluate_shannon_otp_secrecy(otp_args[0], key_lengths=otp_args[1])
            self.assertEqual(otp_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(otp_res["impossible_or_hard"])

        with self.assertRaises(ValueError):
            evaluate_round_diffusion_cliff([0, 1], alphabet_size=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            evaluate_shannon_otp_secrecy([b"abc"], alphabet_size=True)  # type: ignore[arg-type]

    def test_t5_m2_rsa_cm_non_squarefree_and_pk_edge_refusals(self) -> None:
        p_cm = 100003
        cm_sq = solve_rsa_common_modulus({"n": p_cm * p_cm, "e1": 17, "e2": 65537, "c1": 0, "c2": 0})
        self.assertEqual(cm_sq["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(cm_sq["recovered"])
        self.assertTrue(cm_sq["negative_control_passed"])

        k1_fix = b"ZOE1K1" + b"\x00\x00"
        k2_fix = b"ZOE2K2" + b"\x00\x00"
        c1_bad = bytes(b ^ 1 for b in DES.new(k2_fix, DES.MODE_ECB).encrypt(DES.new(k1_fix, DES.MODE_ECB).encrypt(b"2DESMITM")))
        c2_bad = DES.new(k2_fix, DES.MODE_ECB).encrypt(DES.new(k1_fix, DES.MODE_ECB).encrypt(b"PAIR_TWO"))
        mitm_abs = solve_2des_mitm({
            "p1": b"2DESMITM",
            "c1": c1_bad,
            "p2": b"PAIR_TWO",
            "c2": c2_bad,
            "prefix1": b"ZOE1K1",
            "prefix2": b"ZOE2K2",
            "keyspace_bits": 8,
        })
        self.assertEqual(mitm_abs["status"], STATUS_ABSTAIN)
        self.assertIsNone(mitm_abs["recovered"])
        self.assertTrue(mitm_abs["negative_control_passed"])
        self.assertTrue(mitm_abs["impossibility_reason"])

        for bad_n in (1, 0, -15, 100003):
            f_res = solve_rsa_fermat({"n": bad_n})
            self.assertIn(f_res["status"], _REFUSALS)
            self.assertIsNone(f_res["recovered"])

        p_prime2 = solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 2})
        self.assertIn(p_prime2["status"], _REFUSALS)
        self.assertIsNone(p_prime2["recovered"])

        p_partial = solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 100003 * 100019, "smooth_bound": 50, "rho_iters": 1})
        self.assertEqual(p_partial["status"], STATUS_ABSTAIN)
        self.assertIsNone(p_partial["recovered"])

        for bad_bsgs in (
            {"p": 23, "g": 0, "h": 1, "order": 11},
            {"p": 21, "g": 3, "h": 5, "order": 6},
            {"p": 23, "g": 5, "h": 4, "order": -5},
        ):
            b_res = solve_dlp_bsgs(bad_bsgs)
            self.assertEqual(b_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(b_res["recovered"])

        for bad_dsa in (
            {"q": 101, "r1": 0, "s1": 5, "h1": 1, "r2": 0, "s2": 9, "h2": 2},
            {"q": 15, "r1": 2, "s1": 6, "h1": 1, "r2": 2, "s2": 3, "h2": 2},
        ):
            d_res = solve_dsa_elgamal_nonce_reuse(bad_dsa)
            self.assertEqual(d_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(d_res["recovered"])

        cbc_unaligned = solve_cbc_mac_forgery({"key": b"0" * 16, "m1": b"short", "m2": b"also_short", "t1": b"1" * 16, "t2": b"2" * 16})
        self.assertEqual(cbc_unaligned["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(cbc_unaligned["recovered"])

        cbc_bad_tag = solve_cbc_mac_forgery({"key": b"0" * 16, "m1": b"A" * 16, "m2": b"B" * 32, "t1": b"C" * 16, "t2": b"D" * 16})
        self.assertIn(cbc_bad_tag["status"], _REFUSALS)
        self.assertIsNone(cbc_bad_tag["recovered"])

    def test_t5_m2_stream_prng_reuse_and_degenerate_state_boundaries(self) -> None:
        empty_rc4 = solve_rc4_bias_and_reuse({"mode": "keystream_reuse", "c1": b"", "c2": b"", "known_p1": b""})
        trunc_rc4 = solve_rc4_bias_and_reuse({"mode": "keystream_reuse", "c1": b"AA", "c2": b"BBBBBBBB", "known_p1": b"PP"})
        missing_samples_rc4 = solve_rc4_bias_and_reuse({"mode": "both", "c1": b"AA", "c2": b"BB", "known_p1": b"PP"})
        for r in (empty_rc4, trunc_rc4, missing_samples_rc4):
            self.assertIn(r["status"], _REFUSALS)
            self.assertIsNone(r["recovered"])

        empty_ctr = solve_ctr_nonce_reuse({"c1": b"", "c2": b"", "known_p1": b""})
        trunc_ctr = solve_ctr_nonce_reuse({"c1": b"AA", "c2": b"BBBBBBBB", "known_p1": b"PP"})
        for r in (empty_ctr, trunc_ctr):
            self.assertEqual(r["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r["recovered"])

        for bad_cc in (
            {"cipher": "chacha20", "mode": "reduced_round_differential", "rounds": 0},
            {"cipher": "chacha20", "mode": "reduced_round_differential", "rounds": -2},
            {"cipher": "chacha20", "mode": "reduced_round_differential", "rounds": True},
            {"cipher": "chacha20", "mode": "nonce_reuse", "rounds": 2, "c1": b"", "c2": b"", "known_p1": b""},
            {"cipher": "chacha20", "mode": "nonce_reuse", "rounds": 2, "c1": b"AA", "c2": b"BBBBBBBB", "known_p1": b"PP"},
        ):
            r = solve_reduced_chacha_salsa(bad_cc)
            self.assertEqual(r["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r["recovered"])

        ks = b"KLOSTER_TEST_KS_32_BYTES_0123456"
        p1, p2 = b"KNOWN_PLAINTEXT_32_BYTES_AAAAAAA", b"SECRET_TARGET_32_BYTES_BBBBBBBBB"
        c1 = bytes(a ^ b for a, b in zip(p1, ks))
        c2 = bytes(a ^ b for a, b in zip(p2, ks))
        cc_nr20 = solve_reduced_chacha_salsa({"cipher": "chacha20", "mode": "nonce_reuse", "rounds": 20, "c1": c1, "c2": c2, "known_p1": p1})
        self.assertEqual(cc_nr20["status"], STATUS_SOLVED)
        self.assertNotIn("rounds_distinguished", cc_nr20["recovered"])
        self.assertEqual(cc_nr20["plaintext"], p2.decode("utf-8"))

        cc_both20 = solve_reduced_chacha_salsa({"cipher": "chacha20", "mode": "both", "rounds": 20, "c1": c1, "c2": c2, "known_p1": p1})
        self.assertEqual(cc_both20["status"], STATUS_SOLVED)
        self.assertIsNone(cc_both20["recovered"]["rounds_distinguished"])
        self.assertEqual(cc_both20["plaintext"], p2.decode("utf-8"))

        mt_zero = solve_mt19937_state({"outputs": [0] * 624})
        self.assertIn(mt_zero["status"], _REFUSALS)
        self.assertIsNone(mt_zero["recovered"])

        for seq in ([], [5] * 8, [1, 2, 3, 4, 5, 6]):
            lcg_res = solve_lcg_parameters({"outputs": seq})
            self.assertEqual(lcg_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(lcg_res["recovered"])

    def test_t5_m3_floyd_wide_bits_m1_dynamic_th13_and_lfsr_impulse(self) -> None:
        h36 = route_and_solve({"family": "hash_truncated_collision", "bits": 36, "max_bits": 64})
        self.assertEqual(h36["status"], STATUS_SOLVED)
        self.assertTrue(h36["verified"])
        m1 = bytes.fromhex(h36["recovered"]["m1_hex"])
        m2 = bytes.fromhex(h36["recovered"]["m2_hex"])
        self.assertNotEqual(m1, m2)
        mask36 = (1 << 36) - 1
        d1 = int.from_bytes(hashlib.sha256(b"zoe-floyd:" + m1).digest()[:5], "big") & mask36
        d2 = int.from_bytes(hashlib.sha256(b"zoe-floyd:" + m2).digest()[:5], "big") & mask36
        self.assertEqual(d1, d2)
        self.assertEqual(h36["recovered"]["digest_bits"], f"{d1:036b}")

        custom_k = bytes.fromhex("ffeeddccbbaa99887766554433221100")
        m1_r1 = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 1, "key": custom_k})
        self.assertEqual(m1_r1["status"], STATUS_SOLVED)
        self.assertNotEqual(m1_r1["theorem13_verdict"]["z_kloster"], 11556.94)
        self.assertEqual(m1_r1["recovered"]["recovered_rk0_hex"], custom_k.hex())

        for bad_rnd in (0, -1, False, True):
            r_bad = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": bad_rnd})
            self.assertEqual(r_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_bad["recovered"])

        bad_ora = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 1, "oracle_fn": lambda _pt: bytes(16)})
        self.assertEqual(bad_ora["status"], STATUS_ABSTAIN)
        self.assertIsNone(bad_ora["recovered"])

        imp0 = route_and_solve({"bits": [1] + [0] * 31})
        self.assertEqual(imp0["status"], STATUS_SOLVED)
        self.assertEqual(imp0["recovered"]["recovered_taps"], [])
        self.assertEqual(imp0["recovered"]["predicted_bits"], [0] * 16)

        imp_tail = route_and_solve({"bits": [0] * 31 + [1]})
        self.assertEqual(imp_tail["status"], STATUS_ABSTAIN)
        self.assertIsNone(imp_tail["recovered"])

    def test_t5_m3_ring_adapters_anti_fallback_and_malformed_types(self) -> None:
        ring_pairs = (
            ("classical_enigma_m3", "C9"),
            ("classical_kryptos_headline", "C11"),
            ("prng_dual_ec_drbg", "C24"),
            ("block_cbc_padding_oracle", "C7"),
            ("block_aead_gcm_forbidden", "C21"),
            ("block_spn_differential_linear", "C6"),
            ("block_des_biham_shamir", "C31"),
            ("block_skipjack_clipper", "C25"),
            ("hash_length_extension", "C32"),
            ("pq_rlwe_bio_crypto", "C17"),
            ("pq_lms_wots_stateful", "C14"),
        )
        for fam, cid in ring_pairs:
            for ch in ({"family": fam, "unexpected": 123}, {"challenge_id": cid, "unexpected": 123}):
                res = route_and_solve(ch)
                self.assertIn(res["status"], _REFUSALS, f"Unexpected non-refusal on {ch}")
                self.assertIsNone(res["recovered"], f"Fallback leak on {ch}")

        malformed = (
            {"family": "block_simon_speck_arx", "rounds": True},
            {"family": "block_aes128_square", "rounds": True},
            {"family": "stream_chacha_salsa", "rounds": True},
            {"bits": True},
            {"outputs": [True] * 6},
            {"family": "classical_caesar_affine", "ciphertext": 12345},
            {"family": "classical_caesar_affine", "ciphertext": b"short"},
            {"family": "stream_otp_venona", "ciphertext": b"short"},
        )
        for ch in malformed:
            res = route_and_solve(ch)
            self.assertIn(res["status"], _REFUSALS, f"False break on malformed {ch}")
            self.assertIsNone(res["recovered"], f"Non-None recovered on malformed {ch}")

    def test_t5_m4_dynamic_metric_parity_and_card_bounds(self) -> None:
        vis_path = ROOT / "scripts" / "render_cryptanalysis_expansion_visuals.py"
        deck_path = ROOT / "scripts" / "build_cryptanalysis_deck.py"
        for spath in (vis_path, deck_path):
            src = spath.read_text(encoding="utf-8")
            self.assertNotIn("0.04 ms - 8.41 s", src)
            self.assertNotIn("5.15 ms", src)

        vis_mod = _load_script(vis_path, "_t5_vis_mod")
        m1 = json.loads((ROOT / "evidence/kloster-cryptanalysis-expansion/kloster-experimental-cipher-report.json").read_text(encoding="utf-8"))
        m2 = json.loads((ROOT / "evidence/kloster-cryptanalysis-expansion/all-family-solvers-report.json").read_text(encoding="utf-8"))
        m3 = json.loads((ROOT / "evidence/kloster-cryptanalysis-expansion/unified-observatory-report.json").read_text(encoding="utf-8"))
        rows = vis_mod._collect_m2_rows(m2)  # type: ignore[attr-defined]
        vals = [r[1] for r in rows]
        fmt = lambda ms: f"{ms / 1000.0:.2f} s" if ms >= 1000.0 else f"{ms:.2f} ms"
        expected_span = f"{fmt(min(vals))} - {fmt(max(vals))}"
        mh_ms = f"{float(m2['families']['f7_f9_block_pk_pq']['merkle_hellman_lll']['metrics']['elapsed_ms']):.2f} ms"
        kem_cls = f"{float(m2['families']['f10_impossibility_bounds']['pq_mlkem768']['details']['estimated_classical_bits']):.1f}"

        prs = Presentation(str(ROOT / "docs/zoe_cryptanalysis_observatory_expansion.pptx"))
        s2_txt = _slide_text(prs.slides[1])
        s5_txt = _slide_text(prs.slides[4])
        s7_txt = _slide_text(prs.slides[6])
        s8_txt = _slide_text(prs.slides[7])
        s9_txt = _slide_text(prs.slides[8])

        self.assertIn(expected_span, s2_txt)
        self.assertIn(expected_span, s9_txt)
        self.assertIn(mh_ms, s8_txt)
        self.assertIn(kem_cls, s8_txt)
        self.assertIn(f"r={m3['round_cliff_curves']['chacha20_arx']['cliff_round']}", s5_txt)
        self.assertIn(f"{m1['self_attack_probes']['key_recovery_1round']['queries_used']} CP queries", s7_txt)

        e2e_items = pytest.main(["--collect-only", "-q", str(ROOT / "tests/e2e_cryptanalysis_expansion")])
        self.assertEqual(e2e_items, 0)
        collected: list[str] = []
        for tf in sorted((ROOT / "tests/e2e_cryptanalysis_expansion").glob("test_*.py")):
            for line in tf.read_text(encoding="utf-8").splitlines():
                if line.startswith("def test_"):
                    collected.append(line)
        self.assertEqual(len(collected), 166)

        self_src = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual(self_src.count("\u2014"), 0)
        self.assertEqual(find_hygiene_violations(self_src), [])
        el = analyze_python_source(self_src, Path(__file__).name)
        self.assertLess(el["max_cc"], 50)
        self.assertGreaterEqual(el["mi_score"], 40.0)

    def test_t5_iter2_hill_lcg_rsa_p2q_no_false_solved(self) -> None:
        for seed in range(5):
            rng = random.Random(20260 + seed)
            otp_ct = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(48))
            res_h = solve_hill_cipher({"ciphertext": otp_ct, "known_plaintext": "BCCDEFGHJKLM", "block_size": 2})
            self.assertIn(res_h["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res_h["recovered"])
            self.assertTrue(res_h["negative_control_passed"])
            self.assertTrue(res_h["impossibility_reason"])
            res_hr = route_and_solve({"family": "classical_hill", "ciphertext": otp_ct, "known_plaintext": "BCCDEFGHJKLM", "block_size": 2})
            self.assertIn(res_hr["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res_hr["recovered"])
        for bad_bs in (4, True):
            r_bs = solve_hill_cipher({"ciphertext": "ABCD", "known_plaintext": "EFGH", "block_size": bad_bs})
            self.assertEqual(r_bs["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_bs["recovered"])

        for lcg_inst in (
            {"outputs": [1, 2, 5, 14, 100]},
            {"family": "prng_lcg", "outputs": [1, 2, 5, 14, 100]},
        ):
            r_lcg = route_and_solve(lcg_inst) if "family" in lcg_inst else solve_lcg_parameters(lcg_inst)
            self.assertEqual(r_lcg["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_lcg["recovered"])

        m_true, a_true, c_true, x = 2 ** 31 - 1, 16807, 1234567, 987654321
        lcg_seq = []
        for _ in range(8):
            x = (a_true * x + c_true) % m_true
            lcg_seq.append(x)
        r_vn_bad = solve_lcg_parameters({"outputs": lcg_seq, "verify_next": [1, 2, 3, 4]})
        self.assertEqual(r_vn_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_vn_bad["recovered"])
        r_vn_bool = solve_lcg_parameters({"outputs": lcg_seq, "verify_next": [True]})
        self.assertEqual(r_vn_bool["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_vn_bool["recovered"])

        p_cm, q_cm = 101, 103
        n_cm = p_cm * p_cm * q_cm
        e1, e2 = 17, 65537
        r_cm = solve_rsa_common_modulus({"n": n_cm, "e1": e1, "e2": e2, "c1": pow(p_cm, e1, n_cm), "c2": pow(p_cm, e2, n_cm)})
        self.assertEqual(r_cm["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_cm["recovered"])
        self.assertTrue(r_cm["negative_control_passed"])

    def test_t5_iter2_playfair_ecb_knapsack_and_router_validation(self) -> None:
        for pf_inst in (
            {"ciphertext": "AB" * 65, "steps": 0},
            {"ciphertext": "AB" * 65, "chains": 4, "steps": 50},
            {"ciphertext": "ABCDEFGHIKLMNOPQRSTUVWXYZ" * 5, "chains": True},
        ):
            r_pf = solve_playfair(pf_inst)
            self.assertIn(r_pf["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(r_pf["recovered"])

        r_ecb = solve_ecb_oracle({"oracle": lambda _chosen: os.urandom(32), "duplicate_ct": b"A" * 32})
        self.assertIn(r_ecb["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
        self.assertIsNone(r_ecb["recovered"])

        for kn_p in ({"n": 0, "weights": []}, {"n": -5, "bit_length": 10}):
            r_kn = evaluate_post_quantum_hardness("knapsack", kn_p)
            self.assertEqual(r_kn["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(r_kn["impossible_or_hard"])

        c1_ctr = b"A" * 16
        c2_ctr = b"B" * 16
        kp1_ctr = bytes(a ^ b ^ c for a, b, c in zip(c1_ctr, c2_ctr, b"role=guest;12345"))
        direct_bad = [
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_b": 4}),
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 4, "pub_b": 8, "factors": "bad"}),
            solve_dh_pohlig_hellman({"p": 23, "g": True, "pub_a": 4, "pub_b": 8}),
            solve_ctr_nonce_reuse({"c1": c1_ctr, "c2": c2_ctr, "known_p1": kp1_ctr, "key": b"short", "nonce": b"12345678"}),
            solve_truncated_hash_floyd_collision({"bits": 16, "prefix": 123}),
            solve_rail_fence({"ciphertext": "HELLO" * 20, "min_rails": "bad"}),
            solve_rc4_bias_and_reuse({"second_byte_samples": ["bad"]}),
            solve_merkle_hellman_lll({"public_weights": ["bad"], "subset_sum": 1}),
            solve_mt19937_state({"outputs": [1] * 624, "verify_next": ["bad"]}),
            solve_reduced_chacha_salsa({"cipher": "chacha8", "rounds": 2}),
        ]
        router_bad = [
            {"family": "stream_chacha_salsa", "cipher": "chacha8"},
            {"family": "stream_chacha_salsa", "cipher": "chacha8", "rounds": 2},
            {"family": "KLOSTER-ARX-SPN-128", "round_samples": {1: [1, 2]}},
            {"family": "KLOSTER-ARX-SPN-128", "round_samples": None},
            {"A": [[1]], "b": [2], "q": "bad"},
            {"A": [[1]], "b": [2], "q": 97, "sigma": "bad"},
            {"bits": [1] + [0] * 31, "predict_count": "bad"},
            {"bits": [1] + [0] * 31, "predict_count": True},
            {"family": "hash_truncated_collision", "bits": 20, "prefix": 123},
        ]
        for res in direct_bad:
            self.assertIn(res["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res["recovered"])
        for ch in router_bad:
            res = route_and_solve(ch)
            self.assertIn(res["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res["recovered"])

    def test_t5_iter3_rsa_cm_inconsistent_and_degenerate_classical_zero_key_guards(self) -> None:
        cm_bad = solve_rsa_common_modulus({"n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3})
        self.assertEqual(cm_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(cm_bad["recovered"])
        self.assertFalse(cm_bad["verified"])

        cm_neg = solve_rsa_common_modulus({"n": 143, "e1": 7, "e2": 11, "c1": -5, "c2": 3})
        self.assertEqual(cm_neg["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(cm_neg["recovered"])
        self.assertFalse(cm_neg["verified"])

        for ch_cm in (
            {"family": "asymmetric_rsa_common_modulus", "n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3},
            {"family": "asymmetric_rsa_common_modulus", "n": 143, "e1": 7, "e2": 11, "c1": -5, "c2": 3},
        ):
            r_cm = route_and_solve(ch_cm)
            self.assertEqual(r_cm["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_cm["recovered"])

        cm_gt_n = solve_rsa_common_modulus({"n": 143, "e1": 7, "e2": 11, "c1": pow(42, 7, 143) + 143, "c2": pow(42, 11, 143)})
        self.assertEqual(cm_gt_n["status"], STATUS_SOLVED)
        self.assertEqual(cm_gt_n["recovered"], {"m": 42})
        self.assertTrue(cm_gt_n["verified"])

        rf_deg = solve_rail_fence({"ciphertext": "THE" * 40, "min_rails": 2, "max_rails": 10})
        col_deg = solve_columnar_transposition({"ciphertext": "THE" * 40, "min_cols": 3, "max_cols": 6})
        self.assertEqual(rf_deg["status"], STATUS_ABSTAIN)
        self.assertIsNone(rf_deg["recovered"])
        self.assertEqual(col_deg["status"], STATUS_ABSTAIN)
        self.assertIsNone(col_deg["recovered"])

        aes_int = solve_aes128_reduced_square({"key": 16, "rounds": 4})
        aes_int_r = route_and_solve({"family": "block_aes128_square", "key": 16, "rounds": 4})
        des_int = solve_2des_mitm({"p1": 8, "c1": 8, "p2": 8, "c2": 8, "prefix1": 6, "prefix2": 6, "keyspace_bits": 4})
        dsa_k0 = solve_dsa_elgamal_nonce_reuse({"q": 101, "r1": 2, "s1": 5, "h1": 7, "r2": 2, "s2": 9, "h2": 7})
        for res in (aes_int, aes_int_r, des_int, dsa_k0):
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

    def test_t5_iter3_router_solver_and_bounds_malformed_input_hardening(self) -> None:
        router_malformed = [
            {"family": "block_ecb_oracle", "oracle": "not_callable"},
            {"family": "block_aes128_square", "key": "bad", "rounds": 4},
            {"family": "block_2des_mitm", "p1": "bad", "c1": b"12345678", "p2": b"12345678", "c2": b"12345678", "prefix1": b"123456", "prefix2": b"123456"},
            {"family": "classical_columnar", "ciphertext": "HELLO" * 40, "min_cols": "bad"},
            {"family": "asymmetric_rsa_factorization", "n_p1": 15, "n_rho": 21, "smooth_bound": "bad"},
            {"family": "stream_otp_venona", "ciphertexts": 123},
            {"family": "stream_otp_venona", "ciphertext": ["bad"]},
            {"family": "stream_otp_venona", "ciphertexts": [b"abc"], "key_lengths": 123},
        ]
        for ch in router_malformed:
            res = route_and_solve(ch)
            self.assertIn(res["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res["recovered"])

        direct_malformed = [
            solve_aes128_reduced_square({"rounds": 4}),
            solve_2des_mitm({"p1": b"12345678"}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "smooth_bound": True}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "rho_iters": "bad"}),
            solve_columnar_transposition({}),
            solve_columnar_transposition({"ciphertext": "HELLO" * 40, "min_cols": True}),
            solve_caesar_affine({}),
            solve_caesar_affine({"ciphertext": 123}),
        ]
        for res in direct_malformed:
            self.assertIn(res["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_ABSTAIN))
            self.assertIsNone(res["recovered"])

        lwe_huge_q = evaluate_post_quantum_hardness("lwe", {"n": 256, "k": 1, "m": 256, "q": 2 ** 2000, "sigma": 1.0})
        self.assertIn(lwe_huge_q["status"], (STATUS_VULNERABLE_TOY_PARAMS, STATUS_REFUSED_HARD))
        self.assertTrue(math.isfinite(lwe_huge_q["details"]["estimated_classical_bits"]))

        cliff_mixed = evaluate_round_diffusion_cliff([b"abc", "def"])  # type: ignore[list-item]
        self.assertEqual(cliff_mixed["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertTrue(cliff_mixed["impossible_or_hard"])

        otp_bad_seq = evaluate_shannon_otp_secrecy(123)  # type: ignore[arg-type]
        otp_bad_kl = evaluate_shannon_otp_secrecy([b"abc"], key_lengths=123)  # type: ignore[arg-type]
        for r in (otp_bad_seq, otp_bad_kl):
            self.assertEqual(r["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(r["impossible_or_hard"])

        with self.assertRaises(ValueError):
            evaluate_round_diffusion_cliff([0, 1], alphabet_size=1)

    def test_t5_iter4_ecb_mt19937_lwe_matrix_false_solved_guards(self) -> None:
        for bad_ecb in (
            {"oracle": lambda _x: "not_bytes", "duplicate_ct": b"A" * 32},
            {"oracle": lambda _x: b"A" * 32, "duplicate_ct": b"A" * 32},
            {"oracle": lambda _x: b"", "duplicate_ct": b"A" * 32},
            {"oracle": lambda x: b"A" * (len(x) + 15), "duplicate_ct": b"A" * 32},
        ):
            r_ecb = solve_ecb_oracle(bad_ecb)
            self.assertEqual(r_ecb["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_ecb["recovered"])
            self.assertFalse(r_ecb["verified"])

        r_ecb_route = route_and_solve({"family": "block_ecb_oracle", "oracle": lambda _x: b"A" * 32, "duplicate_ct": b"A" * 32})
        self.assertEqual(r_ecb_route["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_ecb_route["recovered"])

        prng = random.Random(20260604)
        valid_outs = [prng.getrandbits(32) for _ in range(624)]
        for bad_mt in (
            {"outputs": [-1] * 624},
            {"outputs": [1 << 32] * 624},
            {"outputs": valid_outs, "verify_next": [-1]},
            {"outputs": valid_outs, "verify_next": [1 << 32]},
        ):
            r_mt = solve_mt19937_state(bad_mt)
            self.assertEqual(r_mt["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_mt["recovered"])
            self.assertFalse(r_mt["verified"])

        for bad_lwe in (
            {"family": "pq_lwe_lattice", "A": 123, "b": 456, "q": 97},
            {"family": "pq_lwe_lattice", "A": [["bad"]], "b": [1], "q": 97},
            {"family": "pq_lwe_lattice", "A": [[1, 2], [3]], "b": [1, 2], "q": 97},
            {"family": "pq_lwe_lattice", "A": [[True]], "b": [1], "q": 97},
            {"family": "pq_lwe_lattice", "A": [[1], [2]], "b": [1], "q": 97},
        ):
            r_lwe = route_and_solve(bad_lwe)
            self.assertEqual(r_lwe["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_lwe["recovered"])

    def test_t5_iter4_ndarray_nondict_and_unhashable_nonce_hardening(self) -> None:
        r_rc4_arr = route_and_solve({"family": "stream_rc4", "second_byte_samples": np.array([1, 2, 3])})
        self.assertIn(r_rc4_arr["status"], (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE))
        self.assertIsNone(r_rc4_arr["recovered"])

        for bad_rc4 in (
            {"second_byte_samples": np.array(5)},
            {"second_byte_samples": np.array([], dtype=int)},
            {"second_byte_samples": np.array([True, False])},
            {"second_byte_samples": np.array([[1, 2], [3, 4]])},
        ):
            r_d = solve_rc4_bias_and_reuse(bad_rc4)
            self.assertIn(r_d["status"], (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE))
            self.assertIsNone(r_d["recovered"])

        for r_otp in (
            route_and_solve({"family": "stream_otp_venona", "ciphertexts": np.array(123)}),
            route_and_solve({"family": "stream_otp_venona", "ciphertext": np.array(123)}),
            route_and_solve({"family": "stream_otp_venona", "ciphertexts": [b"abc"], "key_lengths": np.array(5)}),
            evaluate_shannon_otp_secrecy(np.array(123)),  # type: ignore[arg-type]
            evaluate_shannon_otp_secrecy([b"abc"], key_lengths=np.array(5)),  # type: ignore[arg-type]
        ):
            self.assertEqual(r_otp["status"], STATUS_REFUSED_IMPOSSIBLE)
            if "recovered" in r_otp:
                self.assertIsNone(r_otp["recovered"])
            if "impossible_or_hard" in r_otp:
                self.assertTrue(r_otp["impossible_or_hard"])

        r_pq = evaluate_post_quantum_hardness("lwe", "bad")  # type: ignore[arg-type]
        self.assertEqual(r_pq["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertTrue(r_pq["impossible_or_hard"])

        for unhash_ch in (
            {"family": "block_ctr_nonce_reuse", "nonces": [{"a": 1}, {"b": 2}], "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
            {"family": "stream_rc4", "nonces": [{"a": 1}, {"b": 2}]},
            {"family": "stream_chacha_salsa", "nonces": [np.array([1, 2]), np.array([3, 4])], "mode": "nonce_reuse", "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
        ):
            r_unhash = route_and_solve(unhash_ch)
            self.assertEqual(r_unhash["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_unhash["recovered"])

    def test_t5_iter5_ecb_content_sensitivity_and_nested_ndarray_nonces(self) -> None:
        len_only_zero = lambda x: b"A" * (16 * ((len(x) // 16) + 1))
        len_only_16 = lambda x: b"A" * (16 * ((len(x) // 16) + 2))
        aes_key = b"0123456789abcdef"
        empty_secret_ecb = lambda x: AES.new(aes_key, AES.MODE_ECB).encrypt(pad(x, 16))
        dup_empty = empty_secret_ecb(b"REPEATED_16_BYTE" * 3)

        for bad_ecb in (
            {"oracle": len_only_zero, "duplicate_ct": b"A" * 32},
            {"oracle": len_only_16, "duplicate_ct": b"A" * 32},
            {"oracle": empty_secret_ecb, "duplicate_ct": dup_empty},
        ):
            r_ecb = solve_ecb_oracle(bad_ecb)
            self.assertEqual(r_ecb["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_ecb["recovered"])
            self.assertFalse(r_ecb["verified"])

            r_route = route_and_solve({"family": "block_ecb_oracle", **bad_ecb})
            self.assertEqual(r_route["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_route["recovered"])

        self.assertTrue(solve_ecb_oracle()["verified"])

        for distinct_ch in (
            {"family": "block_ctr_nonce_reuse", "nonce1": np.array([1, 2]), "nonce2": np.array([3, 4]), "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
            {"family": "block_ctr_nonce_reuse", "nonces": [{"a": np.array([1, 2])}, {"a": np.array([3, 4])}], "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
            {"family": "block_ctr_nonce_reuse", "nonces": np.array([[1, 2], [3, 4]]), "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
            {"family": "stream_rc4", "nonce1": np.array([1, 2]), "nonce2": np.array([3, 4])},
            {"family": "stream_chacha_salsa", "nonces": [{"k": bytearray(b"ab")}, {"k": b"cd"}], "mode": "nonce_reuse", "c1": b"aa", "c2": b"bb", "known_p1": b"cc"},
        ):
            r_dist = route_and_solve(distinct_ch)
            self.assertEqual(r_dist["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_dist["recovered"])

        p1 = b"USER=alice;ACTION=READ;"
        p2 = b"USER=bob_x;ACTION=STOP;"
        ks = hashlib.sha256(b"t5-iter5-ctr-ks").digest()
        c1 = bytes(a ^ b for a, b in zip(p1, ks))
        c2 = bytes(a ^ b for a, b in zip(p2, ks))
        for reused_ch in (
            {"family": "block_ctr_nonce_reuse", "nonce1": np.array([1, 2]), "nonce2": np.array([1, 2]), "c1": c1, "c2": c2, "known_p1": p1},
            {"family": "block_ctr_nonce_reuse", "nonces": [{"a": np.array([1, 2])}, {"a": np.array([1, 2])}], "c1": c1, "c2": c2, "known_p1": p1},
            {"family": "block_ctr_nonce_reuse", "nonces": np.array([[1, 2], [1, 2]]), "c1": c1, "c2": c2, "known_p1": p1},
        ):
            r_reused = route_and_solve(reused_ch)
            self.assertEqual(r_reused["status"], STATUS_SOLVED)
            self.assertEqual(r_reused["recovered"]["recovered_p2"], p2.decode("utf-8"))


    def test_t5_iter6_ecb_partial_rc4_byte_bounds_and_bsgs_range(self) -> None:
        partial_oracle = lambda x: (hashlib.sha256(x[:15]).digest()[:16]) * (((len(x) + 5) // 16) + 1)
        dup_partial = partial_oracle(b"REPEATED_16_BYTE" * 3)
        r_partial = solve_ecb_oracle({"oracle": partial_oracle, "duplicate_ct": dup_partial})
        self.assertEqual(r_partial["status"], STATUS_ABSTAIN)
        self.assertIsNone(r_partial["recovered"])
        self.assertFalse(r_partial["verified"])

        r_partial_route = route_and_solve({"family": "block_ecb_oracle", "oracle": partial_oracle, "duplicate_ct": dup_partial})
        self.assertEqual(r_partial_route["status"], STATUS_ABSTAIN)
        self.assertIsNone(r_partial_route["recovered"])

        q_cnt = [0]
        k_ecb = b"0123456789abcdef"

        def noisy_ecb_oracle(x: bytes) -> bytes:
            q_cnt[0] += 1
            if q_cnt[0] > 270:
                return hashlib.sha256(x + q_cnt[0].to_bytes(4, "big")).digest()[:16] * (((len(x) + 5) // 16) + 1)
            return AES.new(k_ecb, AES.MODE_ECB).encrypt(pad(x + b"ABCDE", 16))

        dup_noisy = AES.new(k_ecb, AES.MODE_ECB).encrypt(pad(b"REPEATED_16_BYTE" * 3 + b"ABCDE", 16))
        r_noisy = solve_ecb_oracle({"oracle": noisy_ecb_oracle, "duplicate_ct": dup_noisy})
        self.assertEqual(r_noisy["status"], STATUS_ABSTAIN)
        self.assertIsNone(r_noisy["recovered"])
        self.assertFalse(r_noisy["verified"])

        r_ecb_default = solve_ecb_oracle()
        self.assertEqual(r_ecb_default["status"], STATUS_SOLVED)
        self.assertTrue(r_ecb_default["verified"])

        for bad_samples in ([-1] * 256, [256] * 256, np.array([-1] * 256), np.array([300] * 256)):
            r_rc4 = solve_rc4_bias_and_reuse({"second_byte_samples": bad_samples})
            self.assertEqual(r_rc4["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_rc4["recovered"])
            self.assertFalse(r_rc4["verified"])

            r_rc4_route = route_and_solve({"family": "stream_rc4", "second_byte_samples": bad_samples})
            self.assertEqual(r_rc4_route["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_rc4_route["recovered"])

        for bad_bsgs in (
            {"p": 23, "g": 5, "h": 28, "order": 22},
            {"p": 23, "g": 5, "h": -18, "order": 22},
            {"p": 23, "g": 28, "h": 5, "order": 22},
        ):
            r_bsgs = solve_dlp_bsgs(bad_bsgs)
            self.assertEqual(r_bsgs["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_bsgs["recovered"])
            self.assertFalse(r_bsgs["verified"])

            r_bsgs_route = route_and_solve({"family": "asymmetric_dh_dlp", **bad_bsgs})
            self.assertEqual(r_bsgs_route["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_bsgs_route["recovered"])

        r_lcg_neg = solve_lcg_parameters({"outputs": [-1000, 37, 17, 58, 80, 45]})
        self.assertEqual(r_lcg_neg["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_lcg_neg["recovered"])
        self.assertFalse(r_lcg_neg["verified"])

        rks1 = key_schedule(b"0123456789abcdef", 1)
        with self.assertRaises(ValueError):
            attack_1round_key_recovery(lambda pt: _encrypt_block_rks(pt, rks1), base_pt=16)  # type: ignore[arg-type]

    def test_t5_iter6_huge_int_overflow_and_sig_ndarray_guards(self) -> None:
        r_otp = evaluate_shannon_otp_secrecy([[1 << 100]])
        self.assertEqual(r_otp["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertTrue(r_otp["impossible_or_hard"])

        r_otp_surr = evaluate_shannon_otp_secrecy(["\ud800"])
        self.assertEqual(r_otp_surr["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertTrue(r_otp_surr["impossible_or_hard"])

        r_cliff = evaluate_round_diffusion_cliff([1 << 100, 1 << 101])
        self.assertEqual(r_cliff["action"], STATUS_ABSTAIN)
        self.assertTrue(r_cliff["impossible_or_hard"])

        r_otp_route = route_and_solve({"family": "stream_otp_venona", "ciphertexts": [[1 << 100]]})
        self.assertEqual(r_otp_route["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_otp_route["recovered"])

        r_m1_route = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2, "round_samples": [1 << 100]})
        self.assertEqual(r_m1_route["status"], STATUS_ABSTAIN)
        self.assertIsNone(r_m1_route["recovered"])

        pq_cases = (
            ("lwe", {"n": 2 ** 2000, "k": 1, "m": 16, "q": 97, "sigma": 1.0}, (STATUS_REFUSED_HARD,)),
            ("lwe", {"n": 8, "k": 1, "m": 2 ** 2000, "q": 97, "sigma": 1.0}, (STATUS_VULNERABLE_TOY_PARAMS,)),
            ("lwe", {"n": 8, "k": 1, "m": 16, "q": 97, "eta": 1 << 2000}, (STATUS_REFUSED_IMPOSSIBLE,)),
            ("lwe", {"n": 8, "k": 1, "m": 16, "q": 97, "sigma": 1 << 2000}, (STATUS_REFUSED_IMPOSSIBLE,)),
            ("knapsack", {"n": 2 ** 2000, "bit_length": 100}, (STATUS_REFUSED_HARD,)),
            ("knapsack", {"n": 10, "bit_length": 2 ** 2000}, (STATUS_VULNERABLE_LOW_DENSITY,)),
        )
        for scheme, params, expected_statuses in pq_cases:
            res = evaluate_post_quantum_hardness(scheme, params)
            self.assertIn(res["status"], expected_statuses)
            self.assertTrue(math.isfinite(res["confidence_metric"]))

        for fam in ("asymmetric_dsa_elgamal", "asymmetric_ecdsa_secp256k1"):
            r_sig = route_and_solve({
                "family": fam,
                "q": 101,
                "r1": np.array([1, 2]),
                "r2": np.array([3, 4]),
                "s1": 5,
                "h1": 1,
                "s2": 9,
                "h2": 2,
            })
            self.assertEqual(r_sig["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_sig["recovered"])


    def test_t5_iter7_playfair_neg_seed_floyd_surrogate_and_alphabet_bounds(self) -> None:
        prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE"
        )
        sq = _build_playfair_square("KLOSTERZOE")
        pt_25 = _playfair_prep_plaintext(prose)
        valid_pf_ct = "".join(_PLAYFAIR_ALPHA[i] for i in _playfair_crypt_indices(pt_25, sq, enc=True))

        pf_neg = solve_playfair({"ciphertext": valid_pf_ct, "chains": 4, "steps": 100, "seed": -1})
        self.assertEqual(pf_neg["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(pf_neg["recovered"])
        self.assertFalse(pf_neg["verified"])

        pf_neg_route = route_and_solve({"family": "classical_playfair", "ciphertext": valid_pf_ct, "chains": 4, "steps": 100, "seed": -1})
        self.assertEqual(pf_neg_route["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(pf_neg_route["recovered"])

        floyd_surr = solve_truncated_hash_floyd_collision({"bits": 16, "prefix": "\ud800"})
        self.assertEqual(floyd_surr["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(floyd_surr["recovered"])
        self.assertFalse(floyd_surr["verified"])

        for bits in (15, 16):
            floyd_route = route_and_solve({"family": "hash_truncated_collision", "bits": bits, "prefix": "\ud800"})
            self.assertEqual(floyd_route["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(floyd_route["recovered"])

        with self.assertRaises(ValueError):
            evaluate_shannon_otp_secrecy([b"abc"], alphabet_size=10**12)
        with self.assertRaises(ValueError):
            evaluate_round_diffusion_cliff([1, 2, 3], alphabet_size=10**12)

        otp_huge_route = route_and_solve({"family": "stream_otp_venona", "ciphertexts": [b"abc"], "alphabet_size": 10**12})
        self.assertEqual(otp_huge_route["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(otp_huge_route["recovered"])

        self.assertEqual(_encode_symbol_stream(np.array([(1 << 63) + 1], dtype=np.uint64), 26).tolist(), [9])
        u64_mixed = np.array([((1 << 63) + 1)] * 32 + [9] * 32, dtype=np.uint64)
        cliff_u64 = evaluate_round_diffusion_cliff(u64_mixed, alphabet_size=26)
        self.assertEqual(cliff_u64["action"], STATUS_DECIDE_SIGNAL)
        self.assertEqual(cliff_u64["shannon_entropy_bits"], 0.0)

    def test_t5_iter7_ndarray_flag_and_field_guards(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unable to classify"):
            classify_family({"block_size": np.array([2, 3])})

        r_cls_bs = route_and_solve({"family": "classical", "block_size": np.array([2, 3])})
        self.assertIn(r_cls_bs["status"], (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE))
        self.assertIsNone(r_cls_bs["recovered"])

        arr_num = np.array([1, 2])
        arr_str = np.array(["a", "b"])
        for ch in (
            {"family": "classical_caesar_affine", "negative_control": arr_num},
            {"family": "classical_caesar_affine", "mode": arr_str},
            {"family": "stream_otp_venona", "pad_reused": arr_num},
            {"family": "classical_caesar_affine", "verify_negative_control": arr_num},
            {"family": "block_ecb_oracle", "duplicate_ct": arr_num},
            {"family": "block_ecb_oracle", "ciphertext": arr_str},
            {"family": "block_ecb_oracle", "oracle": lambda x: b"A" * 32, "duplicate_ct": arr_num},
            {"family": "block_ecb_oracle", "oracle": lambda x: b"A" * 32, "ciphertext": arr_str},
        ):
            res = route_and_solve(ch)
            self.assertIn(res["status"], (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE))
            self.assertIsNone(res["recovered"])

        cm_arr = solve_rsa_common_modulus({"n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3, "distinct_moduli": arr_num})
        self.assertEqual(cm_arr["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(cm_arr["recovered"])

        kn_arr = evaluate_post_quantum_hardness("knapsack", {"n": 10, "bit_length": 10, "superincreasing": arr_num})
        self.assertEqual(kn_arr["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertTrue(kn_arr["impossible_or_hard"])

        rf_ct = _rail_encrypt(_clean_az(_DEFAULT_PROSE), 5)
        rf_res = solve_rail_fence({"ciphertext": rf_ct, "expected_plaintext": arr_num})
        self.assertEqual(rf_res["status"], STATUS_SOLVED)
        self.assertFalse(rf_res["verified"])

    def test_t5_iter8_mt19937_trailing_outputs_and_impossibility_param_guards(self) -> None:
        csprng_640 = [
            int.from_bytes(hmac.new(b"zoe-t5-iter8-mt", i.to_bytes(4, "big"), hashlib.sha256).digest()[:4], "big")
            for i in range(640)
        ]
        for mt_res in (
            solve_mt19937_state({"outputs": csprng_640}),
            solve_mt19937_state({"outputs": csprng_640 * 2}),
        ):
            self.assertEqual(mt_res["status"], STATUS_ABSTAIN)
            self.assertIsNone(mt_res["recovered"])
            self.assertFalse(mt_res["verified"])
        mt_route = route_and_solve({"outputs": csprng_640})
        self.assertEqual(mt_route["status"], STATUS_ABSTAIN)
        self.assertIsNone(mt_route["recovered"])
        self.assertTrue(mt_route["impossibility_boundary"]["impossible_or_hard"])

        prng = random.Random(20261127)
        mt_stream = [prng.getrandbits(32) for _ in range(1260)]
        for split_idx in (640, 1250):
            ok_mt = solve_mt19937_state({"outputs": mt_stream[:split_idx], "verify_next": mt_stream[split_idx:]})
            self.assertEqual(ok_mt["status"], STATUS_SOLVED)
            self.assertTrue(ok_mt["verified"])
            self.assertEqual(ok_mt["recovered"]["predicted_next"][: len(mt_stream) - split_idx], mt_stream[split_idx:])
            ok_route = route_and_solve({"outputs": mt_stream[:split_idx], "verify_next": mt_stream[split_idx:]})
            self.assertEqual(ok_route["status"], STATUS_SOLVED)
            self.assertTrue(ok_route["verified"])

        for bad_pad in (np.array([1, 2]), "false", 1):
            otp_res = evaluate_shannon_otp_secrecy([b"AAAAAAAAAA", b"ABBBBBBBBB"], pad_reused=bad_pad)  # type: ignore[arg-type]
            self.assertEqual(otp_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(otp_res["impossible_or_hard"])

        cliff_samples = [0, 1] * 64
        for kwargs in (
            {"delta": "bad"},
            {"delta": np.array([0.002])},
            {"delta": True},
            {"delta": 1.5},
            {"batch_size": "bad"},
            {"batch_size": np.array([64])},
            {"batch_size": True},
            {"batch_size": 0},
        ):
            c_res = evaluate_round_diffusion_cliff(cliff_samples, **kwargs)  # type: ignore[arg-type]
            self.assertEqual(c_res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(c_res["impossible_or_hard"])

        with self.assertRaises(ValueError):
            evaluate_post_quantum_hardness(123, {"n": 8, "q": 97})  # type: ignore[arg-type]

    def test_t5_iter8_zoe_root_rounds_cap_and_expected_oracle_guards(self) -> None:
        for bad_root in (123, np.array(["a"])):
            r_zr = route_and_solve({"challenge_id": "C1", "zoe_root": bad_root})
            self.assertEqual(r_zr["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_zr["recovered"])

        for res in (
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 10**9}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2, "samples": 10**9}),
            solve_aes128_reduced_square({"key": b"0" * 16, "rounds": 10**9}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 10**9}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 2, "samples": 10**9}),
            route_and_solve({"family": "block_simon_speck_arx", "cipher": "simon", "rounds": 10**9}),
        ):
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        prose = _clean_az(_DEFAULT_PROSE)
        col_ct = _columnar_encrypt(prose[:248], [3, 0, 4, 1, 2])
        caesar_ct = _affine_encrypt(prose, 7, 11)
        hill_ct = _hill_apply(prose[:20], [[3, 3], [2, 5]])
        k_ecb = b"0123456789abcdef"
        ecb_ora = lambda x: AES.new(k_ecb, AES.MODE_ECB).encrypt(pad(x + b"SEC", 16))
        ecb_dup = ecb_ora(b"REPEATED_16_BYTE" * 3)
        k1_2des, k2_2des = bytes.fromhex("5a4f45314b310012"), bytes.fromhex("5a4f45324b320034")
        c1_2des = DES.new(k2_2des, DES.MODE_ECB).encrypt(DES.new(k1_2des, DES.MODE_ECB).encrypt(b"2DESMITM"))
        c2_2des = DES.new(k2_2des, DES.MODE_ECB).encrypt(DES.new(k1_2des, DES.MODE_ECB).encrypt(b"PAIR_TWO"))

        m_lcg, a_lcg, c_lcg, x_lcg = 2**31 - 1, 16807, 1234567, 987654321
        lcg_outs: list[int] = []
        for _ in range(8):
            x_lcg = (a_lcg * x_lcg + c_lcg) % m_lcg
            lcg_outs.append(x_lcg)

        mh_w = [2**20, 2**22, 2**24, 2**26]
        mh_sum = mh_w[0] + mh_w[2]

        expected_cases = [
            route_and_solve({"bits": [1] + [0] * 31, "expected_taps": [np.array([1, 2])]}),
            route_and_solve({"bits": [1] + [0] * 31, "expected_taps": ["bad"]}),
            solve_columnar_transposition({"ciphertext": col_ct, "expected_perm": [np.array([3, 0]), 0, 4, 1, 2]}),
            route_and_solve({"family": "classical_columnar", "ciphertext": col_ct, "expected_perm": [np.array([3, 0]), 0, 4, 1, 2]}),
            solve_caesar_affine({"ciphertext": caesar_ct, "expected_key": "bad"}),
            solve_caesar_affine({"ciphertext": caesar_ct, "expected_key": np.array([1, 2])}),
            solve_hill_cipher({"ciphertext": hill_ct, "known_plaintext": prose[:12], "block_size": 2, "expected_key": np.array([[3, 3], [2, 5]])}),
            solve_hill_cipher({"ciphertext": hill_ct, "known_plaintext": prose[:12], "block_size": 2, "expected_key": [np.array([3, 3]), [2, 5]]}),
            solve_rc4_bias_and_reuse({"mode": "keystream_reuse", "c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": "bad"}),
            solve_rc4_bias_and_reuse({"mode": "keystream_reuse", "c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": 10**12}),
            solve_rc4_bias_and_reuse({"mode": "second_byte_bias", "second_byte_samples": [0x5A] * 256, "expected_secret_byte": np.array([0x5A])}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "mode": "nonce_reuse", "c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": "bad"}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "mode": "nonce_reuse", "c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": 10**12}),
            solve_ctr_nonce_reuse({"c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": "bad"}),
            solve_ctr_nonce_reuse({"c1": b"AA", "c2": b"BB", "known_p1": b"PP", "expected_p2": 10**12}),
            solve_lcg_parameters({"outputs": lcg_outs, "expected_params": "bad"}),
            solve_lcg_parameters({"outputs": lcg_outs, "expected_params": np.array([1, 2])}),
            solve_ecb_oracle({"oracle": ecb_ora, "duplicate_ct": ecb_dup, "expected_secret": "bad"}),
            solve_ecb_oracle({"oracle": ecb_ora, "duplicate_ct": ecb_dup, "expected_secret": 10**12}),
            solve_2des_mitm({"p1": b"2DESMITM", "c1": c1_2des, "p2": b"PAIR_TWO", "c2": c2_2des, "prefix1": bytes.fromhex("5a4f45314b3100"), "prefix2": bytes.fromhex("5a4f45324b3200"), "keyspace_bits": 8, "expected_keys": 123}),
            solve_rsa_fermat({"n": 100003 * 100019, "expected_factors": 123}),
            solve_rsa_fermat({"n": 100003 * 100019, "expected_factors": np.array([100003, 100019])}),
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": pow(5, 6, 23), "pub_b": pow(5, 9, 23), "expected_shared": np.array([1])}),
            solve_dlp_bsgs({"p": 23, "g": 5, "h": pow(5, 6, 23), "order": 22, "expected_x": np.array([6])}),
            solve_dsa_elgamal_nonce_reuse({"q": 101, "r1": 2, "s1": 5, "h1": 1, "r2": 2, "s2": 9, "h2": 2, "expected_x": np.array([1])}),
            solve_merkle_hellman_lll({"public_weights": mh_w, "subset_sum": mh_sum, "expected_bits": 123}),
            solve_merkle_hellman_lll({"public_weights": mh_w, "subset_sum": mh_sum, "expected_bits": np.array([1, 0, 1, 0])}),
        ]
        for res in expected_cases:
            self.assertIn(res["status"], (STATUS_SOLVED, "DISTINGUISHED"))
            self.assertFalse(res["verified"])

    def test_t5_iter9_bounds_label_map_json_and_short_caesar_expected_guards(self) -> None:
        for bad_lbl in (np.array([1, 2]), 123):
            res_lbl = evaluate_round_diffusion_cliff([0, 1] * 64, label=bad_lbl)  # type: ignore[arg-type]
            self.assertIsInstance(res_lbl["label"], str)
            self.assertEqual(res_lbl["label"], "alphabet_256")

        otp_np = evaluate_shannon_otp_secrecy([b"A" * 20], key_lengths=[np.int64(5)])  # type: ignore[list-item]
        serialized = json.dumps(otp_np)
        self.assertIn("otp_key_shortage", serialized)
        self.assertEqual(otp_np["details"]["key_lengths"], [5])
        self.assertIs(type(otp_np["details"]["key_lengths"][0]), int)

        for bad_map_args in (
            ("bad", {}),
            ({"bad": [0, 1] * 64}, {}),
            ({True: [0, 1] * 64}, {}),
            ({1: [0, 1] * 64}, {"label_prefix": 123}),
        ):
            with self.assertRaises(ValueError):
                map_round_cliff_curve(bad_map_args[0], **bad_map_args[1])  # type: ignore[arg-type]

        short_ct = _affine_encrypt("THEQUICKBROWNFOX", 1, 3)
        ok_short = route_and_solve({
            "family": "classical_caesar_affine",
            "mode": "caesar",
            "ciphertext": short_ct,
            "expected_key": {"a": 1, "b": 3},
            "expected_plaintext": "THEQUICKBROWNFOX",
        })
        self.assertEqual(ok_short["status"], STATUS_SOLVED)
        self.assertTrue(ok_short["verified"])

        for bad_exp in (
            {"expected_key": {"a": 1, "b": 99}},
            {"expected_key": np.array([1, 3])},
            {"expected_plaintext": "WRONG"},
            {"expected_plaintext": np.array(["THEQUICKBROWNFOX"])},
        ):
            r_sc = route_and_solve({
                "family": "classical_caesar_affine",
                "mode": "caesar",
                "ciphertext": short_ct,
                **bad_exp,
            })
            self.assertEqual(r_sc["status"], STATUS_SOLVED)
            self.assertFalse(r_sc["verified"])

    def test_t5_iter9_bounded_budget_resource_exhaustion_guards(self) -> None:
        capped_cases = [
            route_and_solve({"bits": [1] + [0] * 31, "predict_count": 10**9}),
            solve_truncated_hash_floyd_collision({"bits": 64, "max_bits": 64}),
            route_and_solve({"family": "hash_truncated_collision", "bits": 64, "max_bits": 64}),
            route_and_solve({"family": "hash_truncated_collision", "bits": 41, "max_bits": 64}),
            solve_rsa_fermat({"n": 100003 * 100019, "max_steps": 10**9}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "smooth_bound": 10**9}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "rho_iters": 10**9}),
            solve_dlp_bsgs({"p": (1 << 61) - 1, "g": 2, "h": 8, "order": 1 << 58, "max_steps": 10**9}),
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 1, "pub_b": 1, "factors": {2: 10**6}}),
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 1, "pub_b": 1, "smooth_limit": 10**9}),
            solve_playfair({"ciphertext": "ABCDEFGHIKLMNOPQRSTUVWXY" * 6, "chains": 10**6, "steps": 100}),
            solve_playfair({"ciphertext": "ABCDEFGHIKLMNOPQRSTUVWXY" * 6, "chains": 4, "steps": 10**7}),
            solve_rail_fence({"ciphertext": "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 20, "min_rails": 2, "max_rails": 10**6}),
            solve_columnar_transposition({"ciphertext": "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 20, "min_cols": 3, "max_cols": 100}),
        ]
        for res in capped_cases:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])


    def test_t5_iter10_nondict_zoe_root_null_m1_rounds_and_expected_guards(self) -> None:
        all_solvers = (
            solve_caesar_affine, solve_hill_cipher, solve_playfair, solve_rail_fence,
            solve_columnar_transposition, solve_rc4_bias_and_reuse, solve_reduced_chacha_salsa,
            solve_lcg_parameters, solve_mt19937_state, solve_ecb_oracle, solve_ctr_nonce_reuse,
            solve_2des_mitm, solve_aes128_reduced_square, solve_rsa_common_modulus, solve_rsa_fermat,
            solve_rsa_pollard_p1_and_rho, solve_dh_pohlig_hellman, solve_dlp_bsgs,
            solve_dsa_elgamal_nonce_reuse, solve_truncated_hash_floyd_collision,
            solve_cbc_mac_forgery, solve_merkle_hellman_lll,
        )
        for fn in all_solvers:
            r_bad = fn("bad")  # type: ignore[arg-type]
            self.assertEqual(r_bad["status"], STATUS_REFUSED_IMPOSSIBLE, fn.__name__)
            self.assertIsNone(r_bad["recovered"], fn.__name__)

        class _BadPath:
            def __fspath__(self) -> bytes:
                return b"/tmp/bad"

        for bad_root in ("/tmp/\x00bad", _BadPath()):
            r_zr = route_and_solve({"challenge_id": "C1", "zoe_root": bad_root})
            self.assertEqual(r_zr["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_zr["recovered"])

        key, pt, nonce = bytes(16), bytes(16), bytes(12)
        for bad_rd in (257, 1 << 32, 10**8):
            with self.assertRaises(ValueError):
                key_schedule(key, rounds=bad_rd)
            with self.assertRaises(ValueError):
                invert_round_key_to_master(key, bad_rd)
            with self.assertRaises(ValueError):
                encrypt_block(pt, key, rounds=bad_rd)
            with self.assertRaises(ValueError):
                decrypt_block(pt, key, rounds=bad_rd)
            with self.assertRaises(ValueError):
                encrypt(pt, key, nonce, rounds=bad_rd)
            with self.assertRaises(ValueError):
                decrypt(bytes(48), key, nonce, rounds=bad_rd)
            with self.assertRaises(ValueError):
                run_statistical_diagnostics(key, [bad_rd])

        prose = _clean_az(_DEFAULT_PROSE)
        c_ct = _affine_encrypt(prose, 1, 3)
        for bad_exp in ("WRONG", np.array([prose])):
            r_ca = solve_caesar_affine({"ciphertext": c_ct, "mode": "caesar", "expected_plaintext": bad_exp})
            self.assertEqual(r_ca["status"], STATUS_SOLVED)
            self.assertFalse(r_ca["verified"])
            r_cr = route_and_solve({"family": "classical_caesar_affine", "ciphertext": c_ct, "mode": "caesar", "expected_plaintext": bad_exp})
            self.assertEqual(r_cr["status"], STATUS_SOLVED)
            self.assertFalse(r_cr["verified"])

        pf_prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE "
            + "WHICH ELIMINATES SINGLE LETTER FREQUENCY SIGNATURES YET REMAINS VULNERABLE TO DIGRAPH AND QUADGRAM SEARCH"
        )
        sq = _build_playfair_square("KLOSTERZOE")
        pt_25 = _playfair_prep_plaintext(pf_prose)
        pf_pt = "".join(_PLAYFAIR_ALPHA[i] for i in pt_25)
        pf_ct = "".join(_PLAYFAIR_ALPHA[i] for i in _playfair_crypt_indices(pt_25, sq, enc=True))
        r_pf = solve_playfair({"ciphertext": pf_ct, "chains": 64, "steps": 3500, "seed": 123, "expected_plaintext": pf_pt[0]})
        self.assertEqual(r_pf["status"], STATUS_SOLVED)
        self.assertFalse(r_pf["verified"])
        self.assertLess(r_pf["metrics"]["char_accuracy"], 0.85)

        for bits in (np.int64(24), np.int64(25)):
            r_fl = route_and_solve({"family": "hash_truncated_collision", "bits": bits})
            self.assertEqual(r_fl["status"], STATUS_SOLVED)
            self.assertTrue(r_fl["verified"])

        r_dh = solve_dh_pohlig_hellman({"p": 37, "g": 2, "pub_a": 32, "pub_b": 32, "factors": {4: 1, 6: 1}})
        self.assertEqual(r_dh["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_dh["recovered"])
        self.assertIn("prime", r_dh["impossibility_reason"].lower())

    def test_t5_iter10_tightened_budget_caps(self) -> None:
        prose = _clean_az(_DEFAULT_PROSE)
        pf_ct = "ABCDEFGHIKLMNOPQRSTUVWXY" * 6
        capped = [
            solve_truncated_hash_floyd_collision({"bits": 40, "max_bits": 40}),
            route_and_solve({"family": "hash_truncated_collision", "bits": 40, "max_bits": 40}),
            solve_playfair({"ciphertext": pf_ct, "chains": 1024, "steps": 20000}),
            solve_columnar_transposition({"ciphertext": prose * 3, "min_cols": 15, "max_cols": 20}),
            solve_merkle_hellman_lll({"public_weights": [2 ** (2 * i + 20) + 1 for i in range(250)], "subset_sum": 12345}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "smooth_bound": 10, "rho_iters": 2_000_000}),
        ]
        for res in capped:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        ok_36 = route_and_solve({"family": "hash_truncated_collision", "bits": 36, "max_bits": 64})
        self.assertEqual(ok_36["status"], STATUS_SOLVED)
        self.assertTrue(ok_36["verified"])

    def test_t5_iter11_round_sample_product_and_input_budget_caps(self) -> None:
        prose = _clean_az(_DEFAULT_PROSE)
        t0 = time.perf_counter()
        capped_calls = [
            solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 256, "samples": 200_000}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 20, "samples": 200_000}),
            solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 256, "samples": 2048}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 256, "samples": 200_000}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 16, "samples": 200_000}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2, "samples": 200_000}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 256, "samples": 2048}),
            solve_aes128_reduced_square({"key": b"0" * 16, "rounds": 256}),
            solve_2des_mitm({
                "p1": b"AAAAAAAA", "c1": b"BBBBBBBB", "p2": b"CCCCCCCC", "c2": b"DDDDDDDD",
                "prefix1": b"12345", "prefix2": b"12345", "keyspace_bits": 20,
            }),
            solve_rsa_fermat({"n": 15, "max_steps": 1_000_000}),
            solve_rsa_pollard_p1_and_rho({"n_p1": 15, "n_rho": 21, "smooth_bound": 100_000, "rho_iters": 500_000}),
            solve_playfair({"ciphertext": "AB" * 1001, "chains": 80, "steps": 5000}),
            solve_playfair({"ciphertext": "ABCDEFGHIKLMNOPQRSTUVWXY" * 80, "chains": 80, "steps": 5000}),
            solve_columnar_transposition({"ciphertext": prose * 20, "min_cols": 7, "max_cols": 12}),
            route_and_solve({"family": "classical_vigenere", "ciphertext": "A" * 50_000}),
            route_and_solve({"bits": [1, 0] * 10_000}),
        ]
        elapsed_refusal = time.perf_counter() - t0
        self.assertLess(elapsed_refusal, 2.0)
        for res in capped_calls:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        k1_2des, k2_2des = bytes.fromhex("5a4f45314b310029"), bytes.fromhex("5a4f45324b320047")
        c1_2des = DES.new(k2_2des, DES.MODE_ECB).encrypt(DES.new(k1_2des, DES.MODE_ECB).encrypt(b"2DESMITM"))
        c2_2des = DES.new(k2_2des, DES.MODE_ECB).encrypt(DES.new(k1_2des, DES.MODE_ECB).encrypt(b"PAIR_TWO"))
        ok_2des = solve_2des_mitm({
            "p1": b"2DESMITM", "c1": c1_2des, "p2": b"PAIR_TWO", "c2": c2_2des,
            "prefix1": bytes.fromhex("5a4f45314b3100"), "prefix2": bytes.fromhex("5a4f45324b3200"),
            "keyspace_bits": 8, "expected_keys": (k1_2des, k2_2des),
        })
        self.assertEqual(ok_2des["status"], STATUS_SOLVED)
        self.assertTrue(ok_2des["verified"])

        aes_key = b"0123456789abcdef"
        ok_aes4 = solve_aes128_reduced_square({"key": aes_key, "rounds": 4})
        self.assertEqual(ok_aes4["status"], STATUS_SOLVED)
        self.assertTrue(ok_aes4["verified"])
        ok_aes10 = solve_aes128_reduced_square({"key": aes_key, "rounds": 10})
        self.assertEqual(ok_aes10["status"], STATUS_ABSTAIN)
        self.assertTrue(ok_aes10["negative_control_passed"])

        ok_cc = solve_reduced_chacha_salsa({"cipher": "chacha20", "rounds": 2, "samples": 2048})
        self.assertEqual(ok_cc["status"], "DISTINGUISHED")
        self.assertTrue(ok_cc["verified"])

        ok_m1_1 = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 1})
        self.assertEqual(ok_m1_1["status"], STATUS_SOLVED)
        self.assertTrue(ok_m1_1["verified"])
        ok_m1_2 = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2})
        self.assertEqual(ok_m1_2["status"], "DISTINGUISHED")
        self.assertTrue(ok_m1_2["verified"])
        ok_m1_16 = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 16})
        self.assertEqual(ok_m1_16["status"], STATUS_ABSTAIN)
        self.assertTrue(ok_m1_16["negative_control_verified"])

        pf_prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE "
            + "WHICH ELIMINATES SINGLE LETTER FREQUENCY SIGNATURES YET REMAINS VULNERABLE TO DIGRAPH AND QUADGRAM SEARCH"
        )
        sq = _build_playfair_square("SECRET")
        pt_25 = _playfair_prep_plaintext(pf_prose)
        pf_pt = "".join(_PLAYFAIR_ALPHA[i] for i in pt_25)
        pf_ct = "".join(_PLAYFAIR_ALPHA[i] for i in _playfair_crypt_indices(pt_25, sq, enc=True))
        ok_pf = solve_playfair({"ciphertext": pf_ct, "chains": 64, "steps": 3500, "seed": 123, "expected_plaintext": pf_pt})
        self.assertEqual(ok_pf["status"], STATUS_SOLVED)
        self.assertTrue(ok_pf["verified"])


    def test_t5_iter12_uncapped_lengths_bitwidths_lfsr_predict_and_complex_guards(self) -> None:
        prose = _clean_az(_DEFAULT_PROSE)
        prose_100k = (prose * 500)[:100_000]
        prose_15k = (prose * 100)[:15_000]
        ecb_key = b"0123456789abcdef"
        secret_16kb = b"S" * 16_384
        large_ecb_16kb_oracle = lambda x: AES.new(ecb_key, AES.MODE_ECB).encrypt(pad(x + secret_16kb, 16))
        secret_1030 = b"S" * 1030
        ecb_1030_oracle = lambda x: AES.new(ecb_key, AES.MODE_ECB).encrypt(pad(x + secret_1030, 16))

        t0 = time.perf_counter()
        refused_calls = [
            solve_caesar_affine({"ciphertext": "A" * 50_000, "mode": "affine"}),
            route_and_solve({"family": "classical_caesar_affine", "ciphertext": "A" * 50_000, "mode": "affine"}),
            solve_rail_fence({"ciphertext": prose_100k, "min_rails": 2, "max_rails": 256}),
            solve_rail_fence({"ciphertext": prose_15k, "min_rails": 2, "max_rails": 256}),
            solve_hill_cipher({"ciphertext": "ABCD" * 50_001, "known_plaintext": "EFGH", "block_size": 2}),
            route_and_solve({"bits": [1] + [0] * 1800 + [1] + [0] * 2294, "predict_count": 200_000}),
            solve_merkle_hellman_lll({"public_weights": [1 << 2047] * 64, "subset_sum": 1 << 2047}),
            solve_merkle_hellman_lll({"public_weights": [1 << 399] * 64, "subset_sum": 1 << 399}),
            solve_rsa_pollard_p1_and_rho({"n_p1": (1 << 4096) + 15, "n_rho": (1 << 4096) + 15, "smooth_bound": 25_000, "rho_iters": 250_000}),
            solve_rsa_pollard_p1_and_rho({"n_p1": (1 << 2047) + 15, "n_rho": (1 << 2047) + 15, "smooth_bound": 10_000, "rho_iters": 200_000}),
            solve_rsa_fermat({"n": (1 << 8192) + 15, "max_steps": 250_000}),
            solve_rsa_fermat({"n": (1 << 65536) + 15, "max_steps": 250_000}),
            solve_dh_pohlig_hellman({"p": (1 << 16384) + 15, "g": 2, "pub_a": 4, "pub_b": 8, "smooth_limit": 1_000_000}),
            solve_dlp_bsgs({"p": 23, "g": 5, "h": 4, "order": 1 << 45, "max_steps": 1_000_000}),
            solve_dlp_bsgs({"p": (1 << 8192) + 15, "g": 2, "h": 4, "order": 100, "max_steps": 100}),
            solve_ecb_oracle({"oracle": large_ecb_16kb_oracle, "duplicate_ct": b"A" * 32}),
            solve_ecb_oracle({"oracle": ecb_1030_oracle, "duplicate_ct": b"A" * 32}),
        ]
        self.assertLess(time.perf_counter() - t0, 2.0)
        for res in refused_calls:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            for c_params in (
                {"n": 256, "k": 1, "m": 256, "q": 3329, "sigma": np.complex128(1 + 2j)},
                {"n": 256, "k": 1, "m": 256, "q": 3329, "eta": np.complex128(1 + 2j)},
            ):
                r_c = evaluate_post_quantum_hardness("lwe", c_params)
                self.assertEqual(r_c["status"], STATUS_REFUSED_IMPOSSIBLE)
                self.assertTrue(r_c["impossible_or_hard"])
            self.assertEqual(caught, [])

        for fn in (
            solve_caesar_affine,
            solve_rail_fence,
            solve_hill_cipher,
            solve_merkle_hellman_lll,
            solve_rsa_fermat,
            solve_rsa_pollard_p1_and_rho,
            solve_dh_pohlig_hellman,
            solve_dlp_bsgs,
            solve_ecb_oracle,
        ):
            pos = fn()
            self.assertEqual(pos["status"], STATUS_SOLVED, fn.__name__)
            self.assertTrue(pos["verified"], fn.__name__)

        lfsr_pos = route_and_solve({"bits": [1] + [0] * 1800 + [1] + [0] * 2294, "predict_count": 64})
        self.assertEqual(lfsr_pos["status"], STATUS_SOLVED)
        self.assertEqual(len(lfsr_pos["recovered"]["predicted_bits"]), 64)

    def test_t5_iter13_rsa_common_modulus_and_bsgs_work_guards(self) -> None:
        t0 = time.perf_counter()
        cm_refused = [
            solve_rsa_common_modulus({"n": (1 << 16384) + 1, "e1": 6, "e2": 10, "c1": 2, "c2": 3}),
            solve_rsa_common_modulus({"n": (1 << 65536) + 1, "e1": (1 << 16384) + 1, "e2": (1 << 16384) + 3, "c1": 5, "c2": 7}),
            solve_rsa_common_modulus({"n": (1 << 4095) + 1, "e1": 7, "e2": 11, "c1": (1 << 8192) + 1, "c2": 3}),
        ]
        self.assertLess(time.perf_counter() - t0, 1.0)
        for res in cm_refused:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["negative_control_passed"])

        cm_pos = solve_rsa_common_modulus()
        self.assertEqual(cm_pos["status"], STATUS_SOLVED)
        self.assertTrue(cm_pos["verified"])

        p4096 = (1 << 4095) + 579
        t1 = time.perf_counter()
        bsgs_over = solve_dlp_bsgs({"p": p4096, "g": 2, "h": 3, "order": 249_999**2, "max_steps": 250_000})
        self.assertLess(time.perf_counter() - t1, 1.0)
        self.assertEqual(bsgs_over["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(bsgs_over["recovered"])
        self.assertTrue(bsgs_over["negative_control_passed"])

        t2 = time.perf_counter()
        bsgs_at_cap = solve_dlp_bsgs({"p": p4096, "g": 2, "h": 3, "order": 3_905**2, "max_steps": 3_906})
        self.assertLess(time.perf_counter() - t2, 2.5)
        self.assertEqual(bsgs_at_cap["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(bsgs_at_cap["recovered"])
        self.assertTrue(bsgs_at_cap["negative_control_passed"])

        bsgs_pos = solve_dlp_bsgs()
        self.assertEqual(bsgs_pos["status"], STATUS_SOLVED)
        self.assertTrue(bsgs_pos["verified"])

    def test_t5_iter14_exact_cap_playfair_columnar_2des_knapsack_and_parity(self) -> None:
        rng = random.Random(202614)
        alpha_pf = "ABCDEFGHIKLMNOPQRSTUVWXYZ"
        pf_pairs = []
        for _ in range(1000):
            ca = rng.choice(alpha_pf)
            cb = rng.choice([ch for ch in alpha_pf if ch != ca])
            pf_pairs.extend((ca, cb))
        pf_rand_2000 = "".join(pf_pairs)

        t0 = time.perf_counter()
        pf_over_calls = [
            solve_playfair({"ciphertext": pf_rand_2000, "chains": 80, "steps": 1560}),
            solve_playfair({"ciphertext": pf_rand_2000, "chains": 80, "steps": 755}),
            solve_playfair({"ciphertext": " " * 20_001}),
            route_and_solve({"family": "classical_playfair", "ciphertext": pf_rand_2000, "chains": 80, "steps": 1560}),
        ]
        self.assertLess(time.perf_counter() - t0, 0.5)
        for res in pf_over_calls:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        t1 = time.perf_counter()
        pf_at_cap = solve_playfair({"ciphertext": pf_rand_2000, "chains": 80, "steps": 750})
        self.assertLess(time.perf_counter() - t1, 4.0)
        self.assertEqual(pf_at_cap["status"], STATUS_ABSTAIN)
        self.assertIsNone(pf_at_cap["recovered"])
        pf_pos = solve_playfair()
        self.assertEqual(pf_pos["status"], STATUS_SOLVED)
        self.assertTrue(pf_pos["verified"])

        rand_az_2000 = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(2000))
        t2 = time.perf_counter()
        col_over_calls = [
            solve_columnar_transposition({"ciphertext": rand_az_2000, "min_cols": 7, "max_cols": 12}),
            solve_columnar_transposition({"ciphertext": " " * 20_001, "min_cols": 3, "max_cols": 5}),
            route_and_solve({"family": "classical_columnar", "ciphertext": rand_az_2000, "min_cols": 7, "max_cols": 12}),
        ]
        self.assertLess(time.perf_counter() - t2, 0.5)
        for res in col_over_calls:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        t3 = time.perf_counter()
        col_at_cap = solve_columnar_transposition({"ciphertext": rand_az_2000[:1000], "min_cols": 7, "max_cols": 12})
        self.assertLess(time.perf_counter() - t3, 4.0)
        self.assertEqual(col_at_cap["status"], STATUS_ABSTAIN)
        self.assertIsNone(col_at_cap["recovered"])
        col_pos = solve_columnar_transposition()
        self.assertEqual(col_pos["status"], STATUS_SOLVED)
        self.assertTrue(col_pos["verified"])

        pref1, pref2 = b"ZOE1K", b"ZOE2K"
        k1 = pref1 + (0x04B92).to_bytes(3, "big")
        k2 = pref2 + (0x0A31E).to_bytes(3, "big")
        p1, p2 = b"2DESMITM", b"PAIR_TWO"
        c1 = DES.new(k2, DES.MODE_ECB).encrypt(DES.new(k1, DES.MODE_ECB).encrypt(p1))
        c2 = DES.new(k2, DES.MODE_ECB).encrypt(DES.new(k1, DES.MODE_ECB).encrypt(p2))
        t4 = time.perf_counter()
        des18 = solve_2des_mitm({
            "p1": p1, "c1": c1, "p2": p2, "c2": c2, "prefix1": pref1, "prefix2": pref2, "keyspace_bits": 18,
        })
        self.assertLess(time.perf_counter() - t4, 0.5)
        self.assertEqual(des18["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(des18["recovered"])

        t5 = time.perf_counter()
        des17_miss = solve_2des_mitm({
            "p1": p1, "c1": b"BBBBBBBB", "p2": p2, "c2": b"DDDDDDDD",
            "prefix1": pref1, "prefix2": pref2, "keyspace_bits": 17,
        })
        self.assertLess(time.perf_counter() - t5, 3.5)
        self.assertEqual(des17_miss["status"], STATUS_ABSTAIN)
        des16_pos = solve_2des_mitm({
            "p1": p1, "c1": c1, "p2": p2, "c2": c2,
            "prefix1": b"ZOE1K\x00", "prefix2": b"ZOE2K\x00", "keyspace_bits": 16, "expected_keys": (k1, k2),
        })
        self.assertEqual(des16_pos["status"], STATUS_SOLVED)
        self.assertTrue(des16_pos["verified"])

        w_64x256 = [rng.randrange(1 << 255, 1 << 256) for _ in range(64)]
        w_48x341 = [rng.randrange(1 << 340, 1 << 341) for _ in range(48)]
        t6 = time.perf_counter()
        kn_over = [
            solve_merkle_hellman_lll({"public_weights": w_64x256, "subset_sum": sum(w_64x256[:16])}),
            solve_merkle_hellman_lll({"public_weights": w_48x341, "subset_sum": sum(w_48x341[:16])}),
            route_and_solve({"family": "pq_merkle_hellman_knapsack", "public_weights": w_64x256, "subset_sum": sum(w_64x256[:16])}),
        ]
        self.assertLess(time.perf_counter() - t6, 0.5)
        for res in kn_over:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        w_48x170 = [rng.randrange(1 << 169, 1 << 170) for _ in range(48)]
        bits_48 = [rng.randint(0, 1) for _ in range(48)]
        t7 = time.perf_counter()
        kn_cap = solve_merkle_hellman_lll({"public_weights": w_48x170, "subset_sum": sum(b * wi for b, wi in zip(bits_48, w_48x170)), "expected_bits": bits_48})
        self.assertLess(time.perf_counter() - t7, 2.5)
        self.assertEqual(kn_cap["status"], STATUS_SOLVED)
        self.assertTrue(kn_cap["verified"])
        kn_pos = solve_merkle_hellman_lll()
        self.assertEqual(kn_pos["status"], STATUS_SOLVED)
        self.assertTrue(kn_pos["verified"])

    def test_t5_iter18_rsa_cm_e1_e2_one_inconsistent_refusal(self) -> None:
        for inst in (
            {"n": 15, "e1": 1, "e2": 1, "c1": 3, "c2": 6},
            {"n": 15, "e1": 1, "e2": 1, "c1": 6, "c2": 3},
            {"n": 100003 * 100019, "e1": 1, "e2": 1, "c1": 100003 * 2, "c2": 100003 * 3},
            {"n": 20, "e1": 1, "e2": 1, "c1": 4, "c2": 8},
            {"n": 15, "e1": 1, "e2": 2, "c1": 3, "c2": 6},
            {"n": 15, "e1": 1, "e2": 1, "c1": 0, "c2": 6},
        ):
            r_dir = solve_rsa_common_modulus(inst)
            self.assertEqual(r_dir["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_dir["recovered"])
            self.assertFalse(r_dir["verified"])
            r_rt = route_and_solve({"family": "asymmetric_rsa_common_modulus", **inst})
            self.assertEqual(r_rt["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_rt["recovered"])

        for ok_inst in (
            {"n": 15, "e1": 1, "e2": 1, "c1": 3, "c2": 3, "expected_m": 3},
            {"n": 15, "e1": 1, "e2": 2, "c1": 3, "c2": 9, "expected_m": 3},
            {"n": 20, "e1": 1, "e2": 1, "c1": 4, "c2": 4, "expected_m": 4},
        ):
            r_ok = solve_rsa_common_modulus(ok_inst)
            self.assertEqual(r_ok["status"], STATUS_SOLVED)
            self.assertEqual(r_ok["recovered"], {"m": ok_inst["expected_m"]})
            self.assertTrue(r_ok["verified"])
            r_ok_rt = route_and_solve({"family": "asymmetric_rsa_common_modulus", **ok_inst})
            self.assertEqual(r_ok_rt["status"], STATUS_SOLVED)
            self.assertEqual(r_ok_rt["recovered"], {"m": ok_inst["expected_m"]})
            self.assertTrue(r_ok_rt["verified"])

    def test_t5_iter19_aes4_ctr_overflow_cliff_delta_and_lwe_m_cap_guards(self) -> None:
        # 1. Valid 16-byte key causing multi-candidate byte in 3-set AES-128 Square recovery
        k_collision = bytes.fromhex("d2b5d6428a2d0788a5bd9d3235868a9a")
        for res in (
            solve_aes128_reduced_square({"key": k_collision, "rounds": 4}),
            route_and_solve({"family": "block_aes128_square", "key": k_collision, "rounds": 4}),
        ):
            self.assertIn(res["status"], (STATUS_SOLVED, STATUS_ABSTAIN))
            if res["status"] == STATUS_SOLVED:
                self.assertTrue(res["verified"])
                self.assertEqual(res["recovered"]["master_key_hex"], k_collision.hex())
            else:
                self.assertIsNone(res["recovered"])

        # 2. CTR nonce reuse with 15-byte nonce and >4096-byte payload containing role=guest
        key16 = b"0123456789abcdef"
        p1 = b"A" * 5000
        p2 = b"role=guest" + b"B" * 4990
        ks = hashlib.sha256(b"ks").digest() * 157
        c1 = bytes(a ^ b for a, b in zip(p1, ks[:5000]))
        c2 = bytes(a ^ b for a, b in zip(p2, ks[:5000]))
        for res in (
            solve_ctr_nonce_reuse({"key": key16, "nonce": b"N" * 15, "c1": c1, "c2": c2, "known_p1": p1}),
            route_and_solve({"family": "block_ctr_nonce_reuse", "key": key16, "nonce": b"N" * 15, "c1": c1, "c2": c2, "known_p1": p1}),
        ):
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

        # 3. Huge integer delta in evaluate_round_diffusion_cliff (OverflowError guard)
        res_cliff = evaluate_round_diffusion_cliff(b"A" * 64, alphabet_size=256, delta=10**400)
        self.assertEqual(res_cliff["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertEqual(res_cliff["action"], STATUS_ABSTAIN)

        # 4. Huge LWE m parameter bounded in < 0.5s (and multi-megabit capped cleanly)
        t0 = time.perf_counter()
        res_lwe = evaluate_post_quantum_hardness("lwe", {"n": 256, "k": 1, "m": 1 << 20000, "q": 3329})
        self.assertLess(time.perf_counter() - t0, 0.5)
        self.assertIn(res_lwe["status"], (STATUS_REFUSED_IMPOSSIBLE, STATUS_VULNERABLE_TOY_PARAMS))

        t1 = time.perf_counter()
        res_lwe_mega = evaluate_post_quantum_hardness("lwe", {"n": 256, "k": 1, "m": 1 << 100000, "q": 3329})
        self.assertLess(time.perf_counter() - t1, 0.5)
        self.assertEqual(res_lwe_mega["status"], STATUS_REFUSED_IMPOSSIBLE)

    def test_t5_iter20_router_param_bypass_and_ctr_nokey_guest_guards(self) -> None:
        # 1. Bug 1: ChaCha/Salsa router must not drop cipher/samples to ChaCha20 demo
        for ch_refuse in (
            {"family": "stream_chacha_salsa", "cipher": "salsa20", "samples": 10**9},
            {"family": "stream_chacha_salsa", "samples": 10**9},
        ):
            r_ref = route_and_solve(ch_refuse)
            self.assertEqual(r_ref["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_ref["recovered"])

        r_salsa = route_and_solve({"family": "stream_chacha_salsa", "cipher": "salsa20"})
        if r_salsa["status"] in _REFUSALS:
            self.assertIsNone(r_salsa["recovered"])
        else:
            self.assertEqual(r_salsa["status"], "DISTINGUISHED")
            self.assertEqual(r_salsa["recovered"]["cipher"], "salsa20")
            self.assertTrue(r_salsa["verified"])

        # Preserve pure selector and 20-round negative control
        r_cc_pure = route_and_solve({"family": "stream_chacha_salsa"})
        self.assertEqual(r_cc_pure["status"], STATUS_SOLVED)
        self.assertTrue(r_cc_pure["verified"])
        r_cc_20 = route_and_solve({"family": "stream_chacha_salsa", "rounds": 20})
        self.assertIn(r_cc_20["status"], _REFUSALS)
        self.assertIsNone(r_cc_20["recovered"])

        # 2. Bug 2: Solver-parameter keys must not trigger silent demo fallback
        for ch_param_refuse in (
            {"family": "classical_hill", "block_size": 99},
            {"family": "classical_hill", "block_size": 3},
            {"family": "block_aes128_square", "samples": 10**9},
        ):
            r_p = route_and_solve(ch_param_refuse)
            self.assertIn(r_p["status"], _REFUSALS)
            self.assertIsNone(r_p["recovered"])

        # Preserve AES-4 pure-round dispatch and aes_ecb classification
        r_aes4 = route_and_solve({"family": "block_aes128_square", "rounds": 4})
        self.assertEqual(r_aes4["status"], STATUS_SOLVED)
        self.assertTrue(r_aes4["verified"])
        self.assertEqual(classify_family({"cipher": "aes_ecb", "block_size": 16}), "block_ecb_oracle")

        # 3. Bug 3: CTR nonce reuse without key/nonce on plaintext containing role=guest
        p1 = b"A" * 32
        p2 = b"prefix;role=guest;suffix_1234567"
        ks = hashlib.sha256(b"ctr-nokey-iter20").digest()
        c1 = bytes(a ^ b for a, b in zip(p1, ks))
        c2 = bytes(a ^ b for a, b in zip(p2, ks))
        for res_ctr in (
            solve_ctr_nonce_reuse({"c1": c1, "c2": c2, "known_p1": p1, "expected_p2": p2}),
            route_and_solve({"family": "block_ctr_nonce_reuse", "c1": c1, "c2": c2, "known_p1": p1, "expected_p2": p2}),
        ):
            self.assertEqual(res_ctr["status"], STATUS_SOLVED)
            self.assertTrue(res_ctr["verified"])
            self.assertEqual(res_ctr["recovered"]["recovered_p2"], p2.decode("utf-8"))


    def test_t5_iter21_arx_param_caps_ring_mode_and_bigint_json_guards(self) -> None:
        # 1. Gap 1: ARX parameter/cap/cipher/mode validation and Ring/AES4/M1 bogus mode refusal
        arx_refuse = [
            {"family": "block_simon_speck_arx", "cipher": "simon", "samples": 10**9},
            {"family": "block_simon_speck_arx", "cipher": "simon", "rounds": 6, "samples": 10**9},
            {"family": "block_simon_speck_arx", "samples": 10**9},
            {"family": "block_simon_speck_arx", "cipher": "speck", "block_size": 99},
            {"family": "block_simon_speck_arx", "cipher": "simon", "ciphertext": "AAAA"},
            {"family": "block_simon_speck_arx", "cipher": "unknown_cipher", "rounds": 6},
            {"family": "block_simon_speck_arx", "cipher": "simon", "mode": "bogus_mode"},
            {"family": "block_aes128_square", "rounds": 4, "mode": "bogus"},
            {"family": "KLOSTER-ARX-SPN-128", "rounds": 1, "mode": "bogus"},
            {"family": "KLOSTER-ARX-SPN-128", "rounds": 2, "mode": "bogus"},
        ]
        ring_fams = (
            "asymmetric_ecdsa_secp256k1", "block_aead_gcm_forbidden", "block_cbc_padding_oracle",
            "block_des_biham_shamir", "block_simon_speck_arx", "block_skipjack_clipper",
            "block_spn_differential_linear", "classical_enigma_m3", "classical_kryptos_headline",
            "classical_vigenere", "hash_length_extension", "pq_lms_wots_stateful",
            "pq_rlwe_bio_crypto", "prng_dual_ec_drbg", "stream_lfsr_bm",
        )
        for ch in arx_refuse + [{"family": fam, "mode": "bogus"} for fam in ring_fams]:
            res = route_and_solve(ch)
            self.assertIn(res["status"], _REFUSALS, ch)
            self.assertIsNone(res["recovered"], ch)

        # Preserve valid SIMON/SPECK, AES-4, and M1 mode routing
        for ok_ch in (
            {"family": "block_simon_speck_arx", "cipher": "simon32_64", "rounds": 8},
            {"family": "block_simon_speck_arx", "cipher": "speck32_64", "rounds": 6},
            {"family": "block_aes128_square", "rounds": 4},
        ):
            r_ok = route_and_solve(ok_ch)
            self.assertEqual(r_ok["status"], STATUS_SOLVED, ok_ch)
            self.assertTrue(r_ok["verified"], ok_ch)
        for full_arx in (
            {"family": "block_simon_speck_arx", "cipher": "simon32_64", "rounds": 32},
            {"family": "block_simon_speck_arx", "cipher": "speck32_64", "rounds": 22},
            {"family": "KLOSTER-ARX-SPN-128", "mode": "full_round_negative_control"},
            {"family": "KLOSTER-ARX-SPN-128", "mode": "negative_control"},
        ):
            r_fa = route_and_solve(full_arx)
            self.assertIn(r_fa["status"], _REFUSALS, full_arx)
            self.assertIsNone(r_fa["recovered"], full_arx)
        m1_2rd = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "mode": "2round_truncated_diff"})
        self.assertEqual(m1_2rd["status"], "DISTINGUISHED")
        self.assertTrue(m1_2rd["verified"])

        # 2. Gap 2: Knapsack unbounded bigint details['n'] JSON/repr safety
        for n_val in (2**2000, 1 << 20000, 1 << 100000):
            r_kn = evaluate_post_quantum_hardness("knapsack", {"n": n_val, "bit_length": 16})
            self.assertEqual(r_kn["status"], STATUS_REFUSED_HARD)
            self.assertIsInstance(json.dumps(r_kn), str)
            self.assertIsInstance(repr(r_kn), str)

        # 3. Gap 3: MAX_MODULUS_BITS caps in DSA/ElGamal and LCG solvers
        q_big = (1 << 20000) + 12345
        lcg_seq = []
        x_val = 42
        for _ in range(8):
            x_val = (16807 * x_val + 99991) % q_big
            lcg_seq.append(x_val)
        for r_big in (
            solve_dsa_elgamal_nonce_reuse({"q": q_big, "r1": 3, "s1": 5, "h1": 7, "r2": 3, "s2": 11, "h2": 13}),
            solve_dsa_elgamal_nonce_reuse({"q": 101, "r1": q_big, "s1": 5, "h1": 7, "r2": q_big, "s2": 11, "h2": 13}),
            solve_lcg_parameters({"outputs": lcg_seq}),
            solve_lcg_parameters({"outputs": [1, 2, 3, 4, 5, 6], "verify_next": [q_big]}),
        ):
            self.assertEqual(r_big["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_big["recovered"])
            self.assertIsInstance(json.dumps(r_big), str)
            self.assertIsInstance(repr(r_big), str)


    def test_t5_iter22_bounds_bigint_ecb_oracle_m2_mode_and_work_caps(self) -> None:
        # 1. Gap 1: BigInt JSON/repr safety in Shannon OTP and round cliff mapper
        v_otp = evaluate_shannon_otp_secrecy([b"A" * 100], key_lengths=[10, 1 << 20000])
        self.assertEqual(v_otp["status"], STATUS_DECIDE_SIGNAL)
        self.assertIsInstance(json.dumps(v_otp), str)
        self.assertIsInstance(repr(v_otp), str)
        with self.assertRaises(ValueError):
            map_round_cliff_curve({1 << 20000: [0] * 64})
        with self.assertRaises(ValueError):
            map_round_cliff_curve({-1: [0] * 64})

        # 2. Gap 2: Raising ECB oracle returns STATUS_REFUSED_IMPOSSIBLE cleanly
        def bad_oracle(_: bytes) -> bytes:
            raise RuntimeError("boom")

        r_ecb_bad = solve_ecb_oracle({"oracle": bad_oracle, "duplicate_ct": b"A" * 32})
        self.assertEqual(r_ecb_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_ecb_bad["recovered"])
        self.assertFalse(r_ecb_bad["verified"])
        for r_bad in (
            route_and_solve({"family": "block_ecb_oracle", "oracle": bad_oracle, "duplicate_ct": b"A" * 32}),
            route_and_solve({"family": "block_ecb_oracle", "oracle": bad_oracle}),
        ):
            self.assertEqual(r_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_bad["recovered"])

        # 3. Gap 3: Unrecognized mode rejected in solve_caesar_affine and all M2 families
        pt_az = _clean_az(_DEFAULT_PROSE)
        affine_ct = _affine_encrypt(pt_az, 7, 11)
        caesar_ct = _affine_encrypt(pt_az, 1, 5)
        r_ca_bogus = solve_caesar_affine({"ciphertext": affine_ct, "mode": "bogus_mode"})
        self.assertEqual(r_ca_bogus["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_ca_bogus["recovered"])

        k16 = hashlib.sha256(b"iter22-k16").digest()[:16]
        ecb_ora = lambda ch: AES.new(k16, AES.MODE_ECB).encrypt(pad(ch + b"SECRET", 16))
        ecb_dup = ecb_ora(b"REPEATED_16_BYTE" * 3)
        ctr_p1 = b"KNOWN_PLAINTEXT_"
        ctr_p2 = b"TARGET_SECRET_P2"
        ctr_ks = hashlib.sha256(b"iter22-ctr").digest()[:16]
        ctr_c1 = bytes(a ^ b for a, b in zip(ctr_p1, ctr_ks))
        ctr_c2 = bytes(a ^ b for a, b in zip(ctr_p2, ctr_ks))
        lcg_m, lcg_a, lcg_c, lcg_x = 2**31 - 1, 16807, 12345, 987654
        lcg_seq = []
        for _ in range(12):
            lcg_x = (lcg_a * lcg_x + lcg_c) % lcg_m
            lcg_seq.append(lcg_x)
        prng = random.Random(20260605)
        mt_outs = [prng.getrandbits(32) for _ in range(624)]
        mt_vn = [prng.getrandbits(32) for _ in range(8)]
        cbc_t1 = AES.new(k16, AES.MODE_CBC, iv=b"\x00" * 16).encrypt(b"BLOCK_ONE_16BYTE")[-16:]
        cbc_t2 = AES.new(k16, AES.MODE_CBC, iv=b"\x00" * 16).encrypt(b"BLOCK_TWO_16BYTE")[-16:]

        m2_valid_payloads = [
            {"family": "classical_caesar_affine", "ciphertext": affine_ct},
            {"family": "classical_hill", "ciphertext": "APADJTFTWLFJ", "known_plaintext": "SHORTEXAMPLE", "block_size": 2},
            {"family": "classical_playfair", "ciphertext": pt_az[:140]},
            {"family": "classical_rail_fence", "ciphertext": _rail_encrypt(pt_az, 4)},
            {"family": "classical_columnar", "ciphertext": _columnar_encrypt(pt_az[:248], [3, 0, 4, 1, 2]), "min_cols": 3, "max_cols": 7},
            {"family": "prng_lcg", "outputs": lcg_seq[:8], "verify_next": lcg_seq[8:]},
            {"family": "prng_mt19937", "outputs": mt_outs, "verify_next": mt_vn},
            {"family": "block_ecb_oracle", "oracle": ecb_ora, "duplicate_ct": ecb_dup},
            {"family": "block_ctr_nonce_reuse", "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1},
            {"family": "block_2des_mitm", "p1": b"12345678", "c1": b"abcdefgh", "p2": b"87654321", "c2": b"hgfedcba", "prefix1": b"\x00" * 6, "prefix2": b"\x00" * 6},
            {"family": "asymmetric_rsa_common_modulus", "n": 3233, "e1": 17, "e2": 7, "c1": pow(42, 17, 3233), "c2": pow(42, 7, 3233)},
            {"family": "asymmetric_rsa_factorization", "n": 1000003 * 1000033},
            {"family": "asymmetric_dh_dlp", "p": 467, "g": 2, "pub_a": pow(2, 13, 467), "pub_b": pow(2, 19, 467)},
            {"family": "asymmetric_dsa_elgamal", "q": 101, "r1": 7, "s1": 5, "h1": 11, "r2": 7, "s2": 9, "h2": 13},
            {"family": "hash_truncated_collision", "bits": 16},
            {"family": "mac_cbc_splicing", "key": k16, "m1": b"BLOCK_ONE_16BYTE", "m2": b"BLOCK_TWO_16BYTE", "t1": cbc_t1, "t2": cbc_t2},
            {"family": "pq_merkle_hellman_knapsack", "public_weights": [11, 23, 47, 95], "subset_sum": 11 + 47},
            {"family": "stream_rc4", "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1},
            {"family": "stream_chacha_salsa", "rounds": 2},
        ]
        for payload in m2_valid_payloads:
            r_bogus = route_and_solve({**payload, "mode": "bogus_mode"})
            self.assertEqual(r_bogus["status"], STATUS_REFUSED_IMPOSSIBLE, payload["family"])
            self.assertIsNone(r_bogus["recovered"], payload["family"])

        # Preserve valid modes across Caesar/Affine, RC4, and ChaCha20
        self.assertEqual(route_and_solve({"family": "classical_caesar_affine", "ciphertext": caesar_ct, "mode": "caesar"})["status"], STATUS_SOLVED)
        self.assertEqual(route_and_solve({"family": "classical_caesar_affine", "ciphertext": affine_ct, "mode": "affine"})["status"], STATUS_SOLVED)
        self.assertEqual(route_and_solve({"family": "stream_rc4", "mode": "keystream_reuse", "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1})["status"], STATUS_SOLVED)
        self.assertEqual(route_and_solve({"family": "stream_rc4", "mode": "second_byte_bias", "second_byte_samples": [0x5A] * 512})["status"], "DISTINGUISHED")
        self.assertEqual(route_and_solve({"family": "stream_rc4", "mode": "both", "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1, "second_byte_samples": [0x5A] * 512})["status"], STATUS_SOLVED)
        self.assertEqual(route_and_solve({"family": "stream_chacha_salsa", "mode": "nonce_reuse", "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1})["status"], STATUS_SOLVED)
        self.assertEqual(route_and_solve({"family": "stream_chacha_salsa", "mode": "reduced_round_differential", "rounds": 2})["status"], "DISTINGUISHED")
        self.assertEqual(route_and_solve({"family": "stream_chacha_salsa", "mode": "both", "rounds": 2, "c1": ctr_c1, "c2": ctr_c2, "known_p1": ctr_p1})["status"], STATUS_SOLVED)

        # 4. Gap 4: Work / length / prefix caps in < 0.5s / < 0.2s
        t0 = time.perf_counter()
        fam_big = classify_family({"ciphertext": "ETAOINSHRDLU" * 350_000})
        self.assertLess(time.perf_counter() - t0, 0.5)
        self.assertIsInstance(fam_big, str)
        r_big_txt = route_and_solve({"ciphertext": "ETAOINSHRDLU" * 350_000})
        self.assertEqual(r_big_txt["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_big_txt["recovered"])

        t1 = time.perf_counter()
        r_vig_bang = route_and_solve({"family": "classical_vigenere", "ciphertext": "!" * 500_000})
        self.assertLess(time.perf_counter() - t1, 0.5)
        self.assertEqual(r_vig_bang["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_vig_bang["recovered"])

        t2 = time.perf_counter()
        r_fl24 = solve_truncated_hash_floyd_collision({"bits": 24, "prefix": b"A" * 50_000})
        r_fl25 = route_and_solve({"family": "hash_truncated_collision", "bits": 25, "prefix": b"A" * 50_000})
        self.assertLess(time.perf_counter() - t2, 0.2)
        for r_fl in (r_fl24, r_fl25):
            self.assertEqual(r_fl["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_fl["recovered"])

        t3 = time.perf_counter()
        r_caps = [
            solve_lcg_parameters({"outputs": [1] * 25_000}),
            solve_lcg_parameters({"outputs": lcg_seq[:8], "verify_next": [1] * 25_000}),
            solve_mt19937_state({"outputs": [1] * 25_000}),
            solve_mt19937_state({"outputs": mt_outs, "verify_next": [1] * 2_000_000}),
            solve_rc4_bias_and_reuse({"second_byte_samples": [0] * 300_000}),
        ]
        self.assertLess(time.perf_counter() - t3, 0.2)
        for r_c in r_caps:
            self.assertEqual(r_c["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_c["recovered"])


    def test_t5_iter23_mode_norm_hex_caesar_caps_and_ecb_diag(self) -> None:
        # 1. Gap 1: Case/whitespace negative_control normalization, mac_cbc_splicing mode check, RC4/ChaCha mode normalization
        for mode_val in ("NEGATIVE_CONTROL", " negative_control "):
            neg_payloads = [
                {"family": "classical_hill", "ciphertext": "APADJTFTWLFJ", "known_plaintext": "SHORTEXAMPLE", "block_size": 2, "mode": mode_val},
                {"family": "asymmetric_rsa_common_modulus", "n": 3233, "e1": 17, "e2": 7, "c1": pow(42, 17, 3233), "c2": pow(42, 7, 3233), "mode": mode_val},
                {"family": "block_aes128_square", "rounds": 4, "mode": mode_val},
                {"family": "block_simon_speck_arx", "cipher": "simon32_64", "rounds": 8, "mode": mode_val},
                {"family": "stream_otp_venona", "pad_reused": True, "mode": mode_val},
                {"family": "pq_lwe_lattice", "n": 4, "q": 97, "mode": mode_val},
            ]
            for ch in neg_payloads:
                res = route_and_solve(ch)
                self.assertIn(res["status"], _REFUSALS, ch)
                self.assertIsNone(res["recovered"], ch)

        for mac_bad in (
            {"family": "mac_cbc_splicing", "mode": "hmac_bogus"},
            {"family": "mac_cbc_splicing", "cipher": "hmac", "mode": "bogus_mode"},
        ):
            r_mb = route_and_solve(mac_bad)
            self.assertEqual(r_mb["status"], STATUS_REFUSED_IMPOSSIBLE, mac_bad)
            self.assertIsNone(r_mb["recovered"], mac_bad)
            self.assertIn("Unsupported mode", r_mb["impossibility_boundary"]["reason"], mac_bad)

        for mac_ok in (
            {"family": "mac_cbc_splicing", "mode": "hmac"},
            {"family": "mac_cbc_splicing", "mode": " HMAC "},
            {"family": "mac_cbc_splicing", "cipher": "hmac"},
        ):
            r_mo = route_and_solve(mac_ok)
            self.assertEqual(r_mo["status"], STATUS_REFUSED_IMPOSSIBLE, mac_ok)
            self.assertIsNone(r_mo["recovered"], mac_ok)
            self.assertTrue(r_mo["negative_control_verified"], mac_ok)

        ks = hashlib.sha256(b"iter23-stream-ks").digest()
        p1 = b"KNOWN_PLAINTEXT_HEADER_123456789"
        p2 = b"SECRET_TARGET_PAYLOAD_9876543210"
        c1 = bytes(a ^ b for a, b in zip(p1, ks))
        c2 = bytes(a ^ b for a, b in zip(p2, ks))

        r_rc4_sb = route_and_solve({"family": "stream_rc4", "mode": "SECOND_BYTE_BIAS", "second_byte_samples": [0x5A] * 512})
        self.assertEqual(r_rc4_sb["status"], "DISTINGUISHED")
        r_rc4_both = route_and_solve({"family": "stream_rc4", "mode": " BOTH ", "c1": c1, "c2": c2, "known_p1": p1, "second_byte_samples": [0x5A] * 512})
        self.assertEqual(r_rc4_both["status"], STATUS_SOLVED)
        r_rc4_kr = solve_rc4_bias_and_reuse({"mode": " KEYSTREAM_REUSE ", "c1": c1, "c2": c2, "known_p1": p1, "expected_p2": p2})
        self.assertEqual(r_rc4_kr["status"], STATUS_SOLVED)
        self.assertTrue(r_rc4_kr["verified"])

        r_cc_diff = route_and_solve({"family": "stream_chacha_salsa", "mode": "REDUCED_ROUND_DIFFERENTIAL", "rounds": 2})
        self.assertEqual(r_cc_diff["status"], "DISTINGUISHED")
        r_cc_reuse = route_and_solve({"family": "stream_chacha_salsa", "mode": " NONCE_REUSE ", "c1": c1, "c2": c2, "known_p1": p1})
        self.assertEqual(r_cc_reuse["status"], STATUS_SOLVED)
        r_cc_both = solve_reduced_chacha_salsa({"mode": " BOTH ", "rounds": 2, "c1": c1, "c2": c2, "known_p1": p1, "expected_p2": p2})
        self.assertEqual(r_cc_both["status"], STATUS_SOLVED)
        self.assertTrue(r_cc_both["verified"])

        for bad_mode in (123, None):
            r_rc4_bad = solve_rc4_bias_and_reuse({"mode": bad_mode, "second_byte_samples": [0x5A] * 512})
            self.assertEqual(r_rc4_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_rc4_bad["recovered"])
            r_cc_bad = solve_reduced_chacha_salsa({"mode": bad_mode, "rounds": 2})
            self.assertEqual(r_cc_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_cc_bad["recovered"])

        # 2. Gap 2: Bounded multi-MB hex and _dispatch_caesar cap checks
        big_hex = "0123456789abcdef" * 5_000_000
        big_ws_hex = (" " * 50_000_000) + ("0123456789abcdef" * 2)
        t_hex = time.perf_counter()
        fam_hex = classify_family({"ciphertext": big_hex})
        r_ecb_big = route_and_solve({"family": "block_ecb_oracle", "ciphertext": big_hex})
        r_otp_big = route_and_solve({"family": "stream_otp_venona", "ciphertext": big_hex})
        r_ws_ecb = route_and_solve({"family": "block_ecb_oracle", "ciphertext": big_ws_hex})
        r_ws_otp = route_and_solve({"family": "stream_otp_venona", "ciphertext": big_ws_hex})
        self.assertLess(time.perf_counter() - t_hex, 0.5)
        self.assertEqual(fam_hex, "block_ecb_oracle")
        for r_big in (r_ecb_big, r_otp_big, r_ws_ecb, r_ws_otp):
            self.assertEqual(r_big["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_big["recovered"])

        big_caesar = "A" * 50_000_000
        t_ca = time.perf_counter()
        r_ca_big = route_and_solve({"family": "classical_caesar_affine", "ciphertext": big_caesar})
        self.assertLess(time.perf_counter() - t_ca, 0.2)
        self.assertEqual(r_ca_big["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_ca_big["recovered"])

        # 3. Gap 3: _dispatch_ecb hex ciphertext with oracle & run_statistical_diagnostics ValueError
        k16 = hashlib.sha256(b"iter23-ecb-key").digest()[:16]
        ecb_secret = b"ZOE_HEX_ECB_SECRET!"
        valid_ecb_oracle = lambda pt: AES.new(k16, AES.MODE_ECB).encrypt(pad(pt + ecb_secret, 16))
        valid_ecb_dup_hex = valid_ecb_oracle(b"REPEATED_16_BYTE" * 3).hex()
        r_ecb_hex = route_and_solve({
            "family": "block_ecb_oracle",
            "oracle": valid_ecb_oracle,
            "ciphertext": valid_ecb_dup_hex,
            "expected_secret": ecb_secret,
        })
        self.assertEqual(r_ecb_hex["status"], STATUS_SOLVED)
        self.assertTrue(r_ecb_hex["verified"])
        self.assertEqual(r_ecb_hex["recovered"]["recovered_secret"], ecb_secret.decode("utf-8"))

        for bad_rounds in (5, "123", b"123"):
            with self.assertRaises(ValueError):
                run_statistical_diagnostics(k16, bad_rounds)  # type: ignore[arg-type]


    def test_t5_iter24_round_samples_expected_reuse_knapsack_caps_and_rc4_mode(self) -> None:
        # 1. Gap 1a: round_samples length & total-byte cap before elementwise iteration (< 0.1 s)
        for rs_payload in ([0] * 10_000_000, [b"A" * 1_000_000]):
            t_rs = time.perf_counter()
            r_rs = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2, "round_samples": rs_payload})
            self.assertLess(time.perf_counter() - t_rs, 0.1)
            self.assertEqual(r_rs["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_rs["recovered"])

        # 2. Gap 1b: expected_plaintext / expected_key caps before _clean_az (< 0.5 s) + small-string parity
        prose = _clean_az(_DEFAULT_PROSE)
        caesar_ct = _affine_encrypt(prose, 1, 5)
        short_ct = _affine_encrypt("THEQUICKBROWNFOX", 1, 3)
        vig_ct = "".join(chr(65 + (ord(c) - 65 + ord("KLOSTER"[i % 7]) - 65) % 26) for i, c in enumerate(prose))
        pf_prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE "
            + "WHICH ELIMINATES SINGLE LETTER FREQUENCY SIGNATURES YET REMAINS VULNERABLE TO DIGRAPH AND QUADGRAM SEARCH"
        )
        pf_sq = _build_playfair_square("KLOSTERZOE")
        pf_ct = "".join(_PLAYFAIR_ALPHA[i] for i in _playfair_crypt_indices(_playfair_prep_plaintext(pf_prose), pf_sq, enc=True))

        huge_exp = "A" * 50_000_000
        exp_probes = [
            lambda: solve_caesar_affine({"ciphertext": caesar_ct, "mode": "caesar", "expected_plaintext": huge_exp}),
            lambda: route_and_solve({"family": "classical_caesar_affine", "mode": "caesar", "ciphertext": short_ct, "expected_plaintext": huge_exp}),
            lambda: route_and_solve({"family": "classical_vigenere", "ciphertext": vig_ct, "expected_plaintext": huge_exp, "expected_key": huge_exp}),
            lambda: solve_playfair({"ciphertext": pf_ct, "chains": 16, "steps": 800, "seed": 123, "expected_plaintext": huge_exp}),
        ]
        for probe_fn in exp_probes:
            t_exp = time.perf_counter()
            res_exp = probe_fn()
            self.assertLess(time.perf_counter() - t_exp, 0.5)
            self.assertEqual(res_exp["status"], STATUS_SOLVED)
            self.assertFalse(res_exp["verified"])

        self.assertTrue(solve_caesar_affine({"ciphertext": caesar_ct, "mode": "caesar", "expected_plaintext": prose})["verified"])
        self.assertTrue(route_and_solve({"family": "classical_caesar_affine", "mode": "caesar", "ciphertext": short_ct, "expected_plaintext": "THEQUICKBROWNFOX"})["verified"])
        self.assertTrue(route_and_solve({"family": "classical_vigenere", "ciphertext": vig_ct, "expected_plaintext": prose, "expected_key": "KLOSTER"})["verified"])

        # 3. Gap 1c: keystream reuse byte-length cap MAX_KEYSTREAM_BYTES (< 0.1 s)
        big_b = b"A" * 5_000_000
        t_ks = time.perf_counter()
        ks_cases = [
            solve_rc4_bias_and_reuse({"mode": "keystream_reuse", "c1": big_b, "c2": big_b, "known_p1": big_b}),
            solve_reduced_chacha_salsa({"mode": "nonce_reuse", "c1": big_b, "c2": big_b, "known_p1": big_b}),
            solve_ctr_nonce_reuse({"c1": big_b, "c2": big_b, "known_p1": big_b}),
            route_and_solve({"family": "block_ctr_nonce_reuse", "c1": big_b, "c2": big_b, "known_p1": big_b}),
            route_and_solve({"family": "stream_rc4", "c1": big_b, "c2": big_b, "known_p1": big_b}),
        ]
        self.assertLess(time.perf_counter() - t_ks, 0.1)
        for r_ks in ks_cases:
            self.assertEqual(r_ks["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_ks["recovered"])

        # 4. Gap 1d: knapsack weights length cap before element iteration (< 0.05 s)
        for w_len in (1_000_000, 5_000_000):
            w_payload = [1] * w_len
            t_kn = time.perf_counter()
            r_kn = evaluate_post_quantum_hardness("knapsack", {"weights": w_payload})
            self.assertLess(time.perf_counter() - t_kn, 0.05)
            self.assertEqual(r_kn["status"], STATUS_REFUSED_IMPOSSIBLE)

        # 5. Gap 2: _dispatch_rc4 preserves explicit mode="second_byte_bias" without overwriting to keystream_reuse
        ks = hashlib.sha256(b"iter24-rc4-mode").digest()
        p1 = b"KNOWN_PREFIX_1234567"
        p2 = b"SECRET_TARGET_123456"
        c1 = bytes(a ^ b for a, b in zip(p1, ks))
        c2 = bytes(a ^ b for a, b in zip(p2, ks))

        direct_sb = solve_rc4_bias_and_reuse({"mode": "second_byte_bias", "c1": c1, "c2": c2, "known_p1": p1})
        self.assertEqual(direct_sb["status"], STATUS_ABSTAIN)
        self.assertIsNone(direct_sb["recovered"])
        for mode_str in ("second_byte_bias", " SECOND_BYTE_BIAS "):
            r_sb = route_and_solve({"family": "stream_rc4", "mode": mode_str, "c1": c1, "c2": c2, "known_p1": p1})
            self.assertEqual(r_sb["status"], STATUS_ABSTAIN)
            self.assertIsNone(r_sb["recovered"])

        r_both = route_and_solve({"family": "stream_rc4", "mode": "both", "c1": b"aaaa", "c2": b"bbbb", "known_p1": b"pppp"})
        self.assertEqual(r_both["status"], STATUS_SOLVED)
        self.assertTrue(r_both["verified"])


    def test_t5_iter25_nonce_recursion_and_direct_router_resource_caps(self) -> None:
        # 1. Gap 1: Iterative _norm_nonce_val prevents RecursionError on 2000-deep nonces (< 0.1 s)
        deep_l: object = [1]
        deep_d: object = {"k": 1}
        deep_t: object = (1,)
        for _ in range(2000):
            deep_l = [deep_l]
            deep_d = {"k": deep_d}
            deep_t = (deep_t,)
        t_rec = time.perf_counter()
        deep_cases = [
            {"family": "block_ctr_nonce_reuse", "nonce1": deep_l, "nonce2": [1], "c1": b"a", "c2": b"b", "known_p1": b"c"},
            {"family": "block_ctr_nonce_reuse", "nonce1": [1], "nonce2": deep_l, "c1": b"a", "c2": b"b", "known_p1": b"c"},
            {"family": "stream_rc4", "nonce1": deep_d, "nonce2": {"k": 2}},
            {"family": "stream_chacha_salsa", "mode": "nonce_reuse", "nonce1": deep_t, "nonce2": (1,), "c1": b"a", "c2": b"b", "known_p1": b"c"},
        ]
        for ch_deep in deep_cases:
            res_deep = route_and_solve(ch_deep)
            self.assertEqual(res_deep["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res_deep["recovered"])
        self.assertLess(time.perf_counter() - t_rec, 0.1)

        # 2. Gap 2a: solve_merkle_hellman_lll & solve_2des_mitm pre-check caps (< 0.05 s)
        big_weights = [1] * 10_000_000
        t_mh = time.perf_counter()
        r_mh = solve_merkle_hellman_lll({"public_weights": big_weights, "subset_sum": 1})
        self.assertLess(time.perf_counter() - t_mh, 0.05)
        self.assertEqual(r_mh["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_mh["recovered"])

        big_ba = bytearray(50_000_000)
        t_2des = time.perf_counter()
        r_2des = solve_2des_mitm({"p1": big_ba, "c1": b"12345678", "p2": b"23456789", "c2": b"87654321", "prefix1": b"ZOE1K1", "prefix2": b"ZOE2K2"})
        self.assertLess(time.perf_counter() - t_2des, 0.05)
        self.assertEqual(r_2des["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_2des["recovered"])

        # 3. Gap 2b: solve_cbc_mac_forgery m1/m2 byte cap (< 0.05 s)
        k16 = hashlib.sha256(b"iter25-key").digest()[:16]
        big_mac_msg = b"A" * 5_000_000
        tag16 = b"0" * 16
        t_mac = time.perf_counter()
        r_mac_dir = solve_cbc_mac_forgery({"key": k16, "m1": big_mac_msg, "m2": b"B" * 32, "t1": tag16, "t2": tag16})
        r_mac_rt = route_and_solve({"family": "mac_cbc_splicing", "key": k16, "m1": b"B" * 32, "m2": big_mac_msg, "t1": tag16, "t2": tag16})
        self.assertLess(time.perf_counter() - t_mac, 0.05)
        for r_mac in (r_mac_dir, r_mac_rt):
            self.assertEqual(r_mac["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_mac["recovered"])

        # 4. Gap 2c: direct solve_ecb_oracle duplicate_ct cap (< 0.05 s)
        ecb_ora = lambda pt: AES.new(k16, AES.MODE_ECB).encrypt(pad(pt + b"SECRET", 16))
        big_dup = b"REPEATED_16_BYTE" * 312_500
        t_ecb = time.perf_counter()
        r_ecb = solve_ecb_oracle({"oracle": ecb_ora, "duplicate_ct": big_dup})
        self.assertLess(time.perf_counter() - t_ecb, 0.05)
        self.assertEqual(r_ecb["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_ecb["recovered"])

        # 5. Gap 2d: Router nonces, key_lengths, and LWE A/b caps (< 0.1 s)
        big_nonces_list = [1] * 1_000_000
        big_nonces_arr = np.ones(1_000_000, dtype=np.int64)
        big_kl = [10] * 1_000_000
        big_a_rows = [[1]] * 1_000_000
        big_b_rows = [1] * 1_000_000
        big_a_cols = [[1] * 1_000_000]
        t_rt = time.perf_counter()
        rt_cases = [
            {"family": "block_ctr_nonce_reuse", "nonces": big_nonces_list, "c1": b"a", "c2": b"b", "known_p1": b"c"},
            {"family": "block_ctr_nonce_reuse", "nonces": big_nonces_arr, "c1": b"a", "c2": b"b", "known_p1": b"c"},
            {"family": "stream_rc4", "nonces": big_nonces_list},
            {"family": "stream_chacha_salsa", "mode": "nonce_reuse", "nonces": big_nonces_list, "c1": b"a", "c2": b"b", "known_p1": b"c"},
            {"family": "stream_otp_venona", "ciphertexts": [b"A" * 16], "key_lengths": big_kl},
            {"family": "pq_lwe_lattice", "A": big_a_rows, "b": big_b_rows, "q": 97},
            {"family": "pq_lwe_lattice", "A": big_a_cols, "b": [1], "q": 97},
        ]
        for ch_rt in rt_cases:
            res_rt = route_and_solve(ch_rt)
            self.assertEqual(res_rt["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res_rt["recovered"])
        self.assertLess(time.perf_counter() - t_rt, 0.1)

        # 6. Gap 2e: Direct kloster_impossibility_bounds caps (< 0.1 s) & valid MAX_SAMPLES preservation
        big_sh_b = [b"A" * 1_000_000]
        big_sh_i = [[10] * 1_000_000]
        big_cl_b = b"A" * 1_000_000
        big_cl_i = [10] * 1_000_000
        big_cl_list = [b"A" * 200_000, b"B" * 200_001]
        big_map = {i: [0, 1] for i in range(300)}
        t_ib = time.perf_counter()
        ib_refusals = [
            evaluate_shannon_otp_secrecy(big_sh_b),
            evaluate_shannon_otp_secrecy(big_sh_i),
            evaluate_shannon_otp_secrecy([b"A" * 16], key_lengths=big_kl),
            evaluate_round_diffusion_cliff(big_cl_b),
            evaluate_round_diffusion_cliff(big_cl_i),
            evaluate_round_diffusion_cliff(big_cl_list),
        ]
        for r_ib in ib_refusals:
            self.assertEqual(r_ib["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertTrue(r_ib["impossible_or_hard"])
        with self.assertRaises(ValueError):
            map_round_cliff_curve(big_map)
        self.assertLess(time.perf_counter() - t_ib, 0.1)

        ok_sh = evaluate_shannon_otp_secrecy([b"A" * 200_000], key_lengths=[10])
        self.assertEqual(ok_sh["status"], STATUS_DECIDE_SIGNAL)
        ok_cl = evaluate_round_diffusion_cliff(b"A" * 200_000)
        self.assertEqual(ok_cl["action"], STATUS_DECIDE_SIGNAL)

        # 7. Static caveat: run_statistical_diagnostics deduplicates repeated rounds and caps huge inputs
        rep_rounds = [1] * 1000
        t_diag = time.perf_counter()
        diag_rep = run_statistical_diagnostics(k16, rep_rounds)
        self.assertLess(time.perf_counter() - t_diag, 0.5)
        self.assertEqual(diag_rep["rounds_evaluated"], [1])
        self.assertEqual(list(diag_rep["per_round"].keys()), ["1"])

        huge_rounds = [1] * 100_000
        t_diag_cap = time.perf_counter()
        with self.assertRaises(ValueError):
            run_statistical_diagnostics(k16, huge_rounds)
        self.assertLess(time.perf_counter() - t_diag_cap, 0.05)



    def test_t5_iter26_lcg_quadratic_hang_bigint_str_limit_and_selector_types(self) -> None:
        # 1. Gap 1: LCG O(N^2 * g) fix (< 0.1s at N=400, < 0.2s at N=2000) + valid g=128 recovery
        for n_items, max_dt in ((400, 0.1), (2000, 0.2)):
            outs = [256 * i for i in range(n_items)] + [256 * (n_items - 1) + 256 + ((1 << 3000) + 1)]
            t_lcg = time.perf_counter()
            r_lcg = solve_lcg_parameters({"outputs": outs})
            self.assertLess(time.perf_counter() - t_lcg, max_dt)
            self.assertEqual(r_lcg["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(r_lcg["recovered"])

        m_g128 = 128 * 1000003
        a_g128 = 128 * 12345 + 1
        c_g128 = 67891
        x_val = 42
        seq_g128 = []
        for _ in range(12):
            x_val = (a_g128 * x_val + c_g128) % m_g128
            seq_g128.append(x_val)
        r_g128 = solve_lcg_parameters({
            "outputs": seq_g128[:8],
            "verify_next": seq_g128[8:],
            "expected_params": {"m": m_g128, "a": a_g128, "c": c_g128},
        })
        self.assertEqual(r_g128["status"], STATUS_SOLVED)
        self.assertTrue(r_g128["verified"])

        # 2. Gap 2: Huge-integer 4300-digit ValueError & JSON/repr safety across all 4 core modules
        huge_pos = 1 << 20_000
        huge_neg = -(1 << 20_000)
        lfsr_bits = [1, 0, 0]
        for _ in range(25):
            lfsr_bits.append(lfsr_bits[-3] ^ lfsr_bits[-2])

        t_big = time.perf_counter()
        huge_refusals = [
            solve_truncated_hash_floyd_collision({"bits": huge_pos}),
            solve_truncated_hash_floyd_collision({"bits": 24, "max_bits": huge_neg}),
            solve_truncated_hash_floyd_collision({"bits": 40, "max_bits": huge_pos}),
            solve_aes128_reduced_square({"key": b"0" * 16, "rounds": huge_pos}),
            solve_rsa_fermat({"n": 143, "max_steps": huge_pos}),
            solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 4, "pub_b": 8, "smooth_limit": huge_pos}),
            solve_dlp_bsgs({"p": 23, "g": 5, "h": 4, "order": 11, "max_steps": huge_pos}),
            solve_2des_mitm({
                "p1": b"12345678", "c1": b"12345678", "p2": b"12345678", "c2": b"12345678",
                "prefix1": b"ZOE1K1", "prefix2": b"ZOE2K2", "keyspace_bits": huge_pos,
            }),
            solve_hill_cipher({"ciphertext": "ABCD", "known_plaintext": "ABCD", "block_size": huge_pos}),
            solve_playfair({"ciphertext": "ABCD", "chains": huge_pos}),
            solve_playfair({"ciphertext": "ABCD", "seed": huge_neg}),
            solve_reduced_chacha_salsa({"rounds": huge_pos}),
            solve_reduced_chacha_salsa({"samples": huge_pos}),
            evaluate_round_diffusion_cliff(b"A" * 64, delta=huge_pos),
            evaluate_round_diffusion_cliff(b"A" * 64, batch_size=huge_neg),
            evaluate_shannon_otp_secrecy([b"A" * 64], pad_reused=huge_pos),
            evaluate_post_quantum_hardness("knapsack", {"n": huge_neg}),
            evaluate_post_quantum_hardness("knapsack", {"max_weight": huge_neg}),
            evaluate_post_quantum_hardness("knapsack", {"bit_length": huge_neg}),
            evaluate_post_quantum_hardness("lwe", {"n": huge_neg}),
            evaluate_post_quantum_hardness("lwe", {"k": huge_neg}),
            evaluate_post_quantum_hardness("lwe", {"m": huge_neg}),
            evaluate_post_quantum_hardness("lwe", {"q": huge_neg}),
            route_and_solve({"family": "classical_hill", "block_size": huge_neg}),
            route_and_solve({"family": "hash_truncated_collision", "bits": huge_pos}),
            route_and_solve({"family": "stream_otp_venona", "alphabet_size": huge_pos}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": huge_pos}),
            route_and_solve({"family": "KLOSTER-ARX-SPN-128", "samples": huge_pos}),
            route_and_solve({"family": "block_simon_speck_arx", "rounds": huge_pos}),
            route_and_solve({"family": "block_simon_speck_arx", "samples": huge_pos}),
            route_and_solve({"family": "stream_lfsr_bm", "bits": lfsr_bits, "predict_count": huge_pos}),
        ]
        self.assertLess(time.perf_counter() - t_big, 0.2)
        for res in huge_refusals:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            if "recovered" in res:
                self.assertIsNone(res["recovered"])
            self.assertIsInstance(json.dumps(res), str)
            self.assertIsInstance(repr(res), str)

        r_floyd_ok = solve_truncated_hash_floyd_collision({"bits": 24, "max_bits": huge_pos})
        self.assertEqual(r_floyd_ok["status"], STATUS_SOLVED)
        self.assertIsInstance(json.dumps(r_floyd_ok), str)
        self.assertIsInstance(repr(r_floyd_ok), str)

        # 3. Gap 3: Non-string / oversized selector str(...) guard (< 0.05s, zero demo fallback)
        big_sel = [1] * 1_000_000
        t_sel = time.perf_counter()
        sel_refusals = [
            route_and_solve({"family": "classical_caesar_affine", "challenge_id": big_sel}),
            route_and_solve({"family": "classical_caesar_affine", "challenge_id": 123}),
            route_and_solve({"family": "classical_caesar_affine", "scheme": big_sel}),
            route_and_solve({"family": "pq_lwe_lattice", "scheme": big_sel}),
            route_and_solve({"family": "stream_chacha_salsa", "cipher": big_sel}),
            solve_reduced_chacha_salsa({"cipher": big_sel}),
            solve_reduced_chacha_salsa({"cipher": 123}),
            solve_reduced_chacha_salsa({"cipher": "A" * 300}),
        ]
        self.assertLess(time.perf_counter() - t_sel, 0.05)
        for res in sel_refusals:
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])

    def test_t5_iter27_dh_factors_cap_json_and_dict_nonce_bigint_keys(self) -> None:
        # 1. Gap 1: solve_dh_pohlig_hellman factors cap & max_factor JSON/repr safety (< 0.05 s)
        huge_pos = 1 << 20_000
        res_huge = solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 4, "pub_b": 8, "factors": {huge_pos: 1}})
        self.assertEqual(res_huge["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(res_huge["recovered"])
        self.assertIsInstance(json.dumps(res_huge), str)
        self.assertIsInstance(repr(res_huge), str)

        many_factors = dict.fromkeys(range(2, 1_000_002), 1)
        t_dh = time.perf_counter()
        res_many = solve_dh_pohlig_hellman({"p": 23, "g": 5, "pub_a": 4, "pub_b": 8, "factors": many_factors})
        self.assertLess(time.perf_counter() - t_dh, 0.05)
        self.assertEqual(res_many["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(res_many["recovered"])

        dh_pos = solve_dh_pohlig_hellman()
        self.assertEqual(dh_pos["status"], STATUS_SOLVED)
        self.assertTrue(dh_pos["verified"])

        # 2. Gap 2: _norm_nonce_val dict-key sort without repr 4300-digit crash (equal & distinct huge keys)
        n_eq1 = {huge_pos: 1, (huge_pos, 2): "x", True: "b", 2: "i"}
        n_eq2 = {2: "i", True: "b", (huge_pos, 2): "x", huge_pos: 1}
        r_eq = route_and_solve({
            "family": "block_ctr_nonce_reuse",
            "nonce1": n_eq1,
            "nonce2": n_eq2,
            "c1": b"KNOWN_PLAINTEXT_",
            "c2": b"SECRET_TARGET_P2",
            "known_p1": b"KNOWN_PLAINTEXT_",
        })
        self.assertEqual(r_eq["status"], STATUS_SOLVED)
        self.assertTrue(r_eq["verified"])

        r_dist = route_and_solve({
            "family": "block_ctr_nonce_reuse",
            "nonce1": {huge_pos: 1},
            "nonce2": {huge_pos + 1: 1},
            "c1": b"KNOWN_PLAINTEXT_",
            "c2": b"SECRET_TARGET_P2",
            "known_p1": b"KNOWN_PLAINTEXT_",
        })
        self.assertEqual(r_dist["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_dist["recovered"])
        self.assertNotIn("4300 digits", r_dist["impossibility_boundary"]["reason"])

        deep_t: object = (1,)
        for _ in range(100):
            deep_t = (deep_t,)
        r_deep_k = route_and_solve({
            "family": "block_ctr_nonce_reuse",
            "nonce1": {deep_t: 1},
            "nonce2": {1: 1},
            "c1": b"KNOWN_PLAINTEXT_",
            "c2": b"SECRET_TARGET_P2",
            "known_p1": b"KNOWN_PLAINTEXT_",
        })
        self.assertEqual(r_deep_k["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_deep_k["recovered"])

        # 3. Audit guard: _extract_lwe_params avoids copying oversized params dict
        t_lwe = time.perf_counter()
        r_lwe = route_and_solve({"family": "pq_lwe_lattice", "params": many_factors})
        self.assertLess(time.perf_counter() - t_lwe, 0.05)
        self.assertEqual(r_lwe["status"], STATUS_VULNERABLE_TOY_PARAMS)

if __name__ == "__main__":
    unittest.main()
