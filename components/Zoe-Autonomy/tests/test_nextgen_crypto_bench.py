"""Comprehensive Unit & Property Tests for Milestone M2 Next-Gen Primitives & Experimental Candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "guiai-lab"))
sys.path.insert(0, str(ROOT / "components/Zoe-Autonomy/src"))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.kloster_impossibility_bounds import STATUS_ABSTAIN, STATUS_DECIDE_SIGNAL
from guiai.gem.kloster_nextgen_crypto_bench import (
    CONTRACT,
    SPONGE_TREE_DEFAULT_ROUNDS,
    SPONGE_TREE_NAME,
    blake3_hash,
    evaluate_sponge_tree_self_audit,
    kloster_sponge_tree_512,
    run_nextgen_crypto_bench_suite,
    run_nextgen_primitive_benchmark,
    verify_blake3_official_vectors,
)
from guiai.gem.presentation.ledger import find_hygiene_violations


class TestNextgenCryptoBench(unittest.TestCase):
    def test_blake3_official_vectors_and_merkle_tree(self) -> None:
        self.assertEqual(
            blake3_hash(b"").hex(),
            "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262",
        )
        self.assertEqual(
            blake3_hash(b"\x00").hex(),
            "2d3adedff11b61f14c886e35afa036736dcd87a74d27b5c1510225d0f592e213",
        )
        seq_64 = bytes(i % 251 for i in range(64))
        self.assertEqual(
            blake3_hash(seq_64).hex(),
            "4eed7141ea4a5cd4b788606bd23f46e212af9cacebacdc7d1f4c6dc7f2511b98",
        )

        # Chunk and multi-chunk Merkle boundaries (>1024 B and >2048 B and 8192 B)
        for length in (1024, 1025, 2048, 2049, 8192):
            payload = bytes((i * 13 + 5) % 256 for i in range(length))
            d32 = blake3_hash(payload, out_len=32)
            d64 = blake3_hash(payload, out_len=64)
            d131 = blake3_hash(payload, out_len=131)
            self.assertEqual(len(d32), 32)
            self.assertEqual(len(d64), 64)
            self.assertEqual(len(d131), 131)
            self.assertEqual(d64[:32], d32)
            self.assertEqual(d131[:64], d64)

        self.assertNotEqual(blake3_hash(b"A" * 1024), blake3_hash(b"A" * 1025))
        self.assertNotEqual(blake3_hash(b"A" * 2048), blake3_hash(b"A" * 2049))

        # Keyed MAC mode vs unkeyed concat
        key = bytes(range(32))
        msg = b"zoe-blake3-mac-test-payload"
        mac = blake3_hash(msg, key=key)
        self.assertEqual(len(mac), 32)
        self.assertNotEqual(mac, blake3_hash(key + msg))
        self.assertNotEqual(mac, blake3_hash(msg, key=bytes([key[0] ^ 0xFF]) + key[1:]))

        vec_res = verify_blake3_official_vectors()
        self.assertTrue(vec_res["verified"])
        self.assertTrue(all(vec_res["checks"].values()))

        for bad_key in (b"short", b"x" * 33, "not-bytes"):
            with self.assertRaises(ValueError):
                blake3_hash(b"abc", key=bad_key)  # type: ignore[arg-type]

    def test_kloster_sponge_tree_512_structure_and_flags(self) -> None:
        r1 = kloster_sponge_tree_512(b"hello-sponge-tree", out_len=64)
        r2 = kloster_sponge_tree_512(b"hello-sponge-tree", out_len=64)
        self.assertEqual(r1["contract"], CONTRACT)
        self.assertEqual(r1["primitive"], SPONGE_TREE_NAME)
        self.assertEqual(r1["digest_hex"], r2["digest_hex"])
        self.assertEqual(len(bytes.fromhex(r1["digest_hex"])), 64)
        self.assertEqual(r1["rounds"], SPONGE_TREE_DEFAULT_ROUNDS)
        self.assertEqual(r1["tree_arity"], 4)
        self.assertEqual(r1["domain_tags"], {"leaf": "0x01", "internal_node": "0x02", "root_finalization": "0x04"})

        # Mandatory experimental flags
        self._assert_experimental_flags(r1)
        self._assert_constitution(r1["constitution"])

        # Multi-level 4-ary Merkle tree height check (5000 bytes -> 5 chunks -> height 2)
        multi = kloster_sponge_tree_512(b"M" * 5000, out_len=64)
        self.assertEqual(multi["chunk_count"], 5)
        self.assertEqual(multi["tree_height"], 2)

        # Keyed PRF domain separation
        key = b"K" * 32
        keyed = kloster_sponge_tree_512(b"hello-sponge-tree", out_len=64, key=key)
        self.assertTrue(keyed["keyed_mode"])
        self.assertNotEqual(keyed["digest_hex"], r1["digest_hex"])

        with self.assertRaises(ValueError):
            kloster_sponge_tree_512(b"x", key=b"too-short")
        with self.assertRaises(ValueError):
            kloster_sponge_tree_512(b"x", rounds=0)

    def test_sponge_tree_reduced_round_self_audit(self) -> None:
        audit = evaluate_sponge_tree_self_audit(rounds_list=list(range(1, 13)), num_trials=24)
        self.assertEqual(audit["rounds_evaluated"], list(range(1, 13)))
        self._assert_experimental_flags(audit)
        self._assert_constitution(audit["constitution"])

        r1 = audit["per_round"]["1"]
        r12 = audit["per_round"]["12"]
        self.assertEqual(r1["theorem13_action"], STATUS_DECIDE_SIGNAL)
        self.assertLess(r1["sac_mean"], 0.30)
        self.assertEqual(r12["theorem13_action"], STATUS_ABSTAIN)
        self.assertGreaterEqual(r12["sac_mean"], 0.44)
        self.assertLessEqual(r12["sac_mean"], 0.56)

    def test_head_to_head_benchmark_all_10_primitives_and_honest_backends(self) -> None:
        bench = run_nextgen_primitive_benchmark(message_sizes=(64, 4096), iterations=10)
        self.assertEqual(bench["contract"], CONTRACT)
        self.assertEqual(bench["primitive_count"], 10)
        self._assert_constitution(bench["constitution"])

        expected_names = {
            "SHA-512", "SHA-384", "SHA3-512", "SHAKE256", "KMAC256",
            "BLAKE3", "ML-KEM-1024", "ML-DSA-87", "LMS/XMSS", SPONGE_TREE_NAME,
        }
        self.assertEqual(set(bench["by_primitive"].keys()), expected_names)

        valid_backends = {
            "stdlib_openssl_c",
            "pycryptodome_c",
            "pure_python_reference",
            "repo_pqc_lab_model",
        }
        for name, entry in bench["by_primitive"].items():
            self.assertIn(entry["implementation_backend"], valid_backends)
            self.assertGreater(entry["ops_per_sec"], 0.0, f"Zero ops/sec for {name}")
            self.assertGreater(entry["digest_or_sig_bytes"], 0)
            self.assertIn("experimental_flags", entry)

        by_p = bench["by_primitive"]
        self.assertFalse(by_p["SHA-512"]["length_extension_proof"])
        for safe in ("SHA-384", "SHA3-512", "SHAKE256", "KMAC256", "BLAKE3", SPONGE_TREE_NAME):
            self.assertTrue(by_p[safe]["length_extension_proof"], f"{safe} should be length-extension proof")
            self.assertGreater(by_p[safe]["throughput_mb_s"], 0.0)

        self.assertEqual(by_p["BLAKE3"]["implementation_backend"], "pure_python_reference")
        self.assertEqual(by_p["KMAC256"]["implementation_backend"], "pycryptodome_c")
        self.assertEqual(by_p["ML-KEM-1024"]["implementation_backend"], "repo_pqc_lab_model")
        self.assertEqual(by_p["ML-KEM-1024"]["digest_or_sig_bytes"], 1568)
        self.assertEqual(by_p["ML-DSA-87"]["implementation_backend"], "repo_pqc_lab_model")
        self.assertEqual(by_p["ML-DSA-87"]["digest_or_sig_bytes"], 4627)
        self.assertEqual(by_p["LMS/XMSS"]["implementation_backend"], "repo_pqc_lab_model")
        self._assert_experimental_flags(by_p[SPONGE_TREE_NAME]["experimental_flags"])

    def test_suite_determinism_hygiene_and_elegance(self) -> None:
        report = run_nextgen_crypto_bench_suite(message_sizes=(64, 4096), iterations=8)
        self.assertEqual(report["contract"], CONTRACT)
        self.assertTrue(report["all_verified"])
        self.assertTrue(all(report["checks"].values()))
        self._assert_constitution(report["constitution"])

        no_hash = {k: v for k, v in report.items() if k != "evidence_sha256"}
        expected_sha = hashlib.sha256(
            json.dumps(no_hash, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertEqual(report["evidence_sha256"], expected_sha)

        owned_files = [
            ROOT / "guiai-lab/guiai/gem/kloster_nextgen_crypto_bench.py",
            ROOT / "scripts/verify_nextgen_crypto_bench.py",
            ROOT / "components/Zoe-Autonomy/tests/test_nextgen_crypto_bench.py",
        ]
        report_file = ROOT / "evidence/kloster-cryptanalysis-expansion/nextgen-crypto-bench-report.json"
        if report_file.exists():
            owned_files.append(report_file)
        for fp in owned_files:
            txt = fp.read_text(encoding="utf-8")
            self.assertEqual(txt.count("\u2014"), 0, f"Em dash U+2014 found in {fp}")
            self.assertEqual(find_hygiene_violations(txt), [], f"Hygiene violation in {fp}")
            if fp.suffix == ".py":
                el = analyze_python_source(txt, fp.name)
                self.assertLess(el["max_cc"], 50, f"High CC in {fp}: {el}")
                self.assertGreaterEqual(el["mi_score"], 40.0, f"Low MI in {fp}: {el}")

    def _assert_experimental_flags(self, obj: dict) -> None:
        self.assertTrue(obj["experimental_only"])
        self.assertFalse(obj["production_ready"])
        self.assertFalse(obj["unbreakable_claim"])
        self.assertFalse(obj["independent_peer_review"])

    def _assert_constitution(self, c: dict) -> None:
        self.assertTrue(c["advisory_only"])
        self.assertFalse(c["clinical_action_authorized"])
        self.assertFalse(c["cure_claim"])
        self.assertFalse(c["sentience_claimed"])
        self.assertFalse(c["zoe_clone_claimed"])
        self.assertFalse(c["l5_agi_qualified"])
        self.assertTrue(c["offline_and_100pct_legal"])
        self.assertTrue(c["negative_controls_verified"])
        self.assertTrue(c["theorem13_stopping_integrated"])
