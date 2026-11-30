"""Tier 2: Boundary, Corner, Error-Handling & Negative-Control Tests (70 tests, 5 per Feature F1-F14)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import socket
import subprocess
from typing import Any
import zipfile

from PIL import Image, ImageStat
import pytest

from conftest import (
    BASELINE_EVIDENCE_DIR,
    BASE_HEAD_SHA,
    EXPANSION_EVIDENCE_DIR,
    EXPANSION_FIGURES_DIR,
    ORBIT_SUMS_PATH,
    PRES_SUMS_PATH,
    PYTHON_BIN,
    REPO_ROOT,
    assert_no_em_dashes,
    call_with_supported_kwargs,
    discover_figure_pngs,
    discover_slide_render_pngs,
    extract_png_text_metadata,
    extract_pptx_text_and_notes,
    find_em_dash_positions,
    find_hygiene_violations,
    inspect_pptx_layout_and_assets,
    make_isolated_workspace,
    parse_sha256sums,
    pick,
    require_expansion_artifact,
    require_expansion_module,
    resolve_solver_pair,
    run_isolated_script,
    verify_canonical_evidence_sha256,
    verify_sha256sums_manifest,
)


def _det_bytes(seed_label: str, n: int) -> bytes:
    chunks: list[bytes] = []
    idx = 0
    while sum(len(c) for c in chunks) < n:
        chunks.append(hashlib.sha256(f"{seed_label}:{idx}".encode("utf-8")).digest())
        idx += 1
    return b"".join(chunks)[:n]


def _cipher_sizes(mod: Any) -> tuple[int, int, int]:
    b_hint = getattr(mod, "BLOCK_SIZE", getattr(mod, "BLOCK_BYTES", 16))
    k_hint = getattr(mod, "KEY_SIZE", getattr(mod, "KEY_BYTES", 32))
    n_hint = getattr(mod, "NONCE_SIZE", getattr(mod, "NONCE_BYTES", 16))
    for b_sz in (b_hint,) if isinstance(b_hint, int) else (16, 32, 8):
        for k_sz in (k_hint,) if isinstance(k_hint, int) else (32, 16):
            try:
                ct = mod.encrypt_block(b"\x01" * b_sz, b"\x02" * k_sz)
                if isinstance(ct, (bytes, bytearray)) and len(ct) == b_sz:
                    for n_sz in (n_hint,) if isinstance(n_hint, int) else (16, 12, 24, 8):
                        try:
                            mod.encrypt(b"x", b"\x02" * k_sz, b"\x03" * n_sz)
                            return b_sz, k_sz, n_sz
                        except (ValueError, TypeError):
                            continue
            except (ValueError, TypeError):
                continue
    return 16, 32, 16


# =============================================================================
# F1: Baseline Observatory Integrity Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.baseline
def test_t2_f1_01_tampered_orbit_file_detected_in_temp_copy(tmp_path: Path) -> None:
    entries = parse_sha256sums(ORBIT_SUMS_PATH)
    expected_hex, rel = entries[0]
    dst = tmp_path / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = bytearray((REPO_ROOT / rel).read_bytes())
    raw[0] ^= 0xFF
    dst.write_bytes(bytes(raw))
    manifest = tmp_path / "SHA256SUMS.orbit"
    manifest.write_text(f"{expected_hex}  {rel}\n", encoding="utf-8")
    count, failures = verify_sha256sums_manifest(manifest, tmp_path)
    assert count == 1 and len(failures) == 1 and "MISMATCH" in failures[0]


@pytest.mark.tier2
@pytest.mark.baseline
def test_t2_f1_02_tampered_presentation_file_detected_in_temp_copy(tmp_path: Path) -> None:
    entries = parse_sha256sums(PRES_SUMS_PATH)
    expected_hex, rel = entries[0]
    dst = tmp_path / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = bytearray((PRES_SUMS_PATH.parent / rel).read_bytes())
    raw[-1] ^= 0x01
    dst.write_bytes(bytes(raw))
    manifest = tmp_path / "SHA256SUMS.presentations"
    manifest.write_text(f"{expected_hex}  {rel}\n", encoding="utf-8")
    count, failures = verify_sha256sums_manifest(manifest, tmp_path)
    assert count == 1 and len(failures) == 1 and "MISMATCH" in failures[0]


@pytest.mark.tier2
@pytest.mark.baseline
def test_t2_f1_03_honest_unsolved_benchmarks_remain_unsolved() -> None:
    rep = json.loads((BASELINE_EVIDENCE_DIR / "kloster-cryptanalysis-report.json").read_text(encoding="utf-8"))
    ch = rep["challenges"]
    may26 = ch["c1_nsa_mission_monday"]["series"]["may26_unsolved_forensic"]
    k4 = ch["c10_kryptos_sculpture"]["k4_honest_unsolved_benchmark"]
    assert may26["solved"] is False
    assert k4["solved"] is False
    assert rep["constitution"]["unsolved_ciphers_marked_honestly"] is True


@pytest.mark.tier2
@pytest.mark.baseline
def test_t2_f1_04_ring1_negative_controls_remain_verified() -> None:
    rep = json.loads((BASELINE_EVIDENCE_DIR / "kloster-cryptanalysis-report.json").read_text(encoding="utf-8"))
    ch = rep["challenges"]
    assert ch["c2_vigenere_spectral"]["otp_negative_control_ic"] < 0.05
    assert ch["c3_ecdsa_secp256k1"]["rfc6979_distinct_nonce_neg_ctrl_safe"] is True
    assert ch["c5_berlekamp_massey"]["csprng_neg_ctrl_next_200_accuracy"] < 0.65
    assert ch["c7_cbc_padding_oracle"]["etm_hmac_zero_bytes_leaked"] is True
    assert ch["c8_post_quantum_lll"]["lwe_high_noise_mlkem_neg_ctrl_safe"] is True


@pytest.mark.tier2
@pytest.mark.baseline
def test_t2_f1_05_ring4_full_round_and_cnsa2_controls_abstain() -> None:
    rep = json.loads((BASELINE_EVIDENCE_DIR / "nsa-ring4-crack-arsenal-report.json").read_text(encoding="utf-8"))
    ch = rep["challenges"]
    assert ch["c29_nsa_speck32_64_key_crack"]["theorem13_full_22rd_abstain_ctrl"]["action"] == "ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert ch["c30_nsa_simon32_64_key_crack"]["theorem13_full_32rd_abstain_ctrl"]["action"] == "ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert ch["c31_nsa_des_biham_shamir"]["theorem13_full_16rd_des_abstain_ctrl"]["action"] == "ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert ch["c33_nsa_clipper_leaf_and_skipjack"]["theorem13_full_32rd_skipjack_abstain_ctrl"]["action"] == "ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert ch["c32_nsa_sha1_collision_and_ext"]["full_80step_collision_resisted"] is True
    assert ch["c32_nsa_sha1_collision_and_ext"]["cnsa2_hmac_sha384_blocked"] == "32/32"


# =============================================================================
# F2: R1 Cipher Specification Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f2_01_spec_forbids_unverified_security_claims() -> None:
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T2-F2-01")
    low = spec.read_text(encoding="utf-8").lower()
    assert "provably unbreakable" not in low
    assert "certified for production" not in low
    if "production-ready" in low or "production ready" in low:
        assert any(neg in low for neg in ("not production-ready", "not production ready", "non-production", "not suitable for production"))


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f2_02_spec_documents_exact_default_full_rounds() -> None:
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T2-F2-02")
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F2-02")
    text = spec.read_text(encoding="utf-8")
    assert re.search(rf"\b{int(mod.DEFAULT_FULL_ROUNDS)}\b", text)


@pytest.mark.tier2
@pytest.mark.r1
@pytest.mark.r4
def test_t2_f2_03_spec_contains_zero_hygiene_leaks() -> None:
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T2-F2-03")
    hits = find_hygiene_violations(spec.read_text(encoding="utf-8"), strict_file_scheme=True)
    assert not hits, f"Hygiene leak in R1 spec: {hits}"


@pytest.mark.tier2
@pytest.mark.r1
@pytest.mark.r4
def test_t2_f2_04_spec_contains_zero_em_dashes_anywhere() -> None:
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T2-F2-04")
    assert_no_em_dashes(spec.read_text(encoding="utf-8"), label=spec.name)


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f2_05_spec_includes_kloster_attribution_and_theorem13() -> None:
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T2-F2-05")
    low = spec.read_text(encoding="utf-8").lower()
    assert "kloster" in low
    assert "theorem 13" in low or "a_tau" in low


# =============================================================================
# F3: R1 Reference Implementation Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f3_01_empty_plaintext_roundtrip() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F3-01")
    _, k_sz, n_sz = _cipher_sizes(mod)
    key = _det_bytes("empty_k", k_sz)
    nonce = _det_bytes("empty_n", n_sz)
    ct = mod.encrypt(b"", key, nonce)
    assert mod.decrypt(ct, key, nonce) == b""


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f3_02_unaligned_plaintext_lengths_roundtrip() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F3-02")
    _, k_sz, n_sz = _cipher_sizes(mod)
    key = _det_bytes("unalign_k", k_sz)
    nonce = _det_bytes("unalign_n", n_sz)
    for size in (1, 15, 17, 31, 33, 65):
        pt = _det_bytes(f"unalign_{size}", size)
        ct = mod.encrypt(pt, key, nonce)
        assert mod.decrypt(ct, key, nonce) == pt


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f3_03_wrong_key_nonce_or_rounds_fails_recovery() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F3-03")
    b_sz, k_sz, n_sz = _cipher_sizes(mod)
    key = _det_bytes("wk_k", k_sz)
    wrong_key = bytes([key[0] ^ 0xFF]) + key[1:]
    nonce = _det_bytes("wk_n", n_sz)
    wrong_nonce = bytes([nonce[0] ^ 0xFF]) + nonce[1:]
    pt = _det_bytes("wk_pt", b_sz * 2)
    full_r = int(mod.DEFAULT_FULL_ROUNDS)
    ct = mod.encrypt(pt, key, nonce, rounds=full_r)
    for k_arg, n_arg, r_arg in (
        (wrong_key, nonce, full_r),
        (key, wrong_nonce, full_r),
        (key, nonce, max(1, full_r - 2)),
    ):
        try:
            out = mod.decrypt(ct, k_arg, n_arg, rounds=r_arg)
            assert out != pt
        except ValueError:
            pass


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f3_04_invalid_rounds_key_or_block_raises_value_error() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F3-04")
    b_sz, k_sz, n_sz = _cipher_sizes(mod)
    valid_blk = b"\x00" * b_sz
    valid_key = b"\x11" * k_sz
    valid_nonce = b"\x22" * n_sz
    with pytest.raises((ValueError, TypeError)):
        mod.encrypt_block(valid_blk, valid_key, rounds=0)
    with pytest.raises((ValueError, TypeError)):
        mod.encrypt_block(valid_blk, valid_key, rounds=-1)
    with pytest.raises((ValueError, TypeError)):
        mod.encrypt_block(b"\x00" * 3, valid_key)
    with pytest.raises((ValueError, TypeError)):
        mod.encrypt(b"abc", b"", valid_nonce)


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f3_05_distinct_nonces_produce_distinct_ciphertexts() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F3-05")
    _, k_sz, n_sz = _cipher_sizes(mod)
    key = _det_bytes("n_dist_k", k_sz)
    pt = b"REPEATED_BLOCK_!" * 4
    c1 = mod.encrypt(pt, key, _det_bytes("nonce_a", n_sz))
    c2 = mod.encrypt(pt, key, _det_bytes("nonce_b", n_sz))
    assert c1 != c2


# =============================================================================
# F4: R1 Diagnostics & Self-Attacks Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f4_01_reduced_round_diagnostics_weaker_than_full_rounds() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F4-01")
    _, k_sz, _ = _cipher_sizes(mod)
    key = _det_bytes("cmp_diag", k_sz)
    full_r = int(mod.DEFAULT_FULL_ROUNDS)
    diag = mod.run_statistical_diagnostics(key, [1, full_r])
    assert isinstance(diag, dict) and diag
    per_round = diag.get("per_round")
    assert isinstance(per_round, dict)
    r1 = per_round.get("1") or per_round.get(1)
    rf = per_round.get(str(full_r)) or per_round.get(full_r)
    assert isinstance(r1, dict) and isinstance(rf, dict)
    assert r1["z_kloster"] > rf["z_kloster"]
    assert r1["m2_unbiased"] > 0.25 and rf["m2_unbiased"] < 0.05
    assert r1["diff_entropy_bits"] < rf["diff_entropy_bits"]
    assert abs(r1["sac_mean"] - 0.5) > abs(rf["sac_mean"] - 0.5)
    assert r1["sac_max_dev"] > rf["sac_max_dev"]
    assert abs(r1["hamming_mean_bits"] - 64.0) > abs(rf["hamming_mean_bits"] - 64.0)
    assert diag.get("diffusion_cliff_detected") is True


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f4_02_diagnostics_rejects_empty_or_invalid_rounds_list() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F4-02")
    _, k_sz, _ = _cipher_sizes(mod)
    key = _det_bytes("bad_diag", k_sz)
    with pytest.raises((ValueError, TypeError)):
        mod.run_statistical_diagnostics(key, [])
    with pytest.raises((ValueError, TypeError)):
        mod.run_statistical_diagnostics(key, [0])


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f4_03_self_attack_probes_never_fabricate_full_round_break() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F4-03")
    probes = mod.run_self_attack_probes(seed=2026)
    serial = json.dumps(probes, sort_keys=True, default=str)
    assert "ABSTAIN_INSUFFICIENT_EVIDENCE" in serial


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f4_04_tampered_r1_evidence_fails_canonical_sha(tmp_path: Path) -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F4-04")
    rep = mod.run_experimental_cipher_suite()
    verify_canonical_evidence_sha256(rep)
    tampered = dict(rep)
    tampered["all_verified"] = False
    with pytest.raises(AssertionError):
        verify_canonical_evidence_sha256(tampered)


@pytest.mark.tier2
@pytest.mark.r1
def test_t2_f4_05_self_attack_probes_deterministic_same_seed() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T2-F4-05")
    p1 = mod.run_self_attack_probes(seed=2026)
    p2 = mod.run_self_attack_probes(seed=2026)
    assert json.dumps(p1, sort_keys=True, default=str) == json.dumps(p2, sort_keys=True, default=str)


# =============================================================================
# F5: R2 Classical Solvers Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f5_01_hill_rejects_singular_non_coprime_matrix() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F5-01")
    solve_fn, _ = resolve_solver_pair(mod, ("hill",), req_id="T2-F5-01")
    bad_inst = {"family": "classical", "cipher": "hill", "ciphertext": "ABCD", "known_plaintext": "AAAA", "known_ciphertext": "AAAA", "dim": 2}
    try:
        res = solve_fn(bad_inst)
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    except (ValueError, ZeroDivisionError) as exc:
        assert isinstance(exc, ValueError)


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f5_02_affine_rejects_non_coprime_multiplier_or_empty_ct() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F5-02")
    solve_fn, _ = resolve_solver_pair(mod, ("caesar_affine", "affine", "caesar"), req_id="T2-F5-02")
    rng_az = random.Random(20260502)
    uniform_az = "".join(chr(65 + rng_az.randrange(26)) for _ in range(240))
    for bad in (
        {"family": "classical", "cipher": "affine", "ciphertext": "", "mode": "affine"},
        {"family": "classical", "cipher": "affine", "ciphertext": uniform_az, "mode": "affine"},
    ):
        try:
            res = solve_fn(bad)
            assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
        except ValueError:
            pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f5_03_rail_fence_boundary_rails_one_or_exceeding_len() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F5-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("rail_fence", "railfence"), req_id="T2-F5-03")
    assert ctrl_fn is not None, "Rail Fence negative control missing"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    for ct_bad in ("", "AB", "XYZQW"):
        for rails in (1, 10):
            try:
                res = solve_fn({"family": "classical", "cipher": "rail_fence", "ciphertext": ct_bad, "rails": rails})
                assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
                assert res.get("recovered") is None
            except ValueError:
                pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f5_04_playfair_edge_case_empty_or_negative_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F5-04")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("playfair",), req_id="T2-F5-04")
    assert ctrl_fn is not None, "Playfair negative control missing"
    try:
        res = solve_fn({"family": "classical", "cipher": "playfair", "ciphertext": ""})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    except ValueError:
        pass
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f5_05_columnar_ragged_or_uniform_noise_negative_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F5-05")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("columnar", "keyed_columnar"), req_id="T2-F5-05")
    assert ctrl_fn is not None, "Columnar transposition negative control missing"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    rng_az = random.Random(20260505)
    noise_az = "".join(chr(65 + rng_az.randrange(26)) for _ in range(180))
    res = solve_fn({"family": "classical", "cipher": "columnar", "ciphertext": noise_az, "min_cols": 3, "max_cols": 6})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    assert res.get("recovered") is None


# =============================================================================
# F6: R2 Stream & PRNG Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f6_01_mt19937_under_624_outputs_refuses_clone() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F6-01")
    solve_fn, _ = resolve_solver_pair(mod, ("mt19937", "mersenne"), req_id="T2-F6-01")
    rng = random.Random(99)
    short_outputs = [rng.getrandbits(32) for _ in range(623)]
    try:
        res = solve_fn({"family": "prng", "cipher": "mt19937", "outputs": short_outputs})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    except ValueError:
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f6_02_lcg_insufficient_points_or_zero_modulus_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F6-02")
    solve_fn, _ = resolve_solver_pair(mod, ("lcg",), req_id="T2-F6-02")
    for bad in (
        {"family": "prng", "cipher": "lcg", "outputs": [1, 2], "modulus": 97},
        {"family": "prng", "cipher": "lcg", "outputs": [1, 2, 3, 4], "modulus": 0},
    ):
        try:
            res = solve_fn(bad)
            assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
        except ValueError:
            pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f6_03_rc4_single_clean_stream_without_reuse_abstains() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F6-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("rc4",), req_id="T2-F6-03")
    assert ctrl_fn is not None, "RC4 negative control missing"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    uniform_z2 = list(_det_bytes("rc4_clean_z2", 4096))
    res = solve_fn({"mode": "second_byte_bias", "second_byte_samples": uniform_z2})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f6_04_chacha_distinct_nonces_refuses_recovery() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F6-04")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("chacha", "salsa"), req_id="T2-F6-04")
    res = solve_fn(
        {
            "family": "stream",
            "cipher": "chacha20",
            "c1": _det_bytes("ch_n1", 32),
            "c2": _det_bytes("ch_n2", 32),
            "distinct_nonces": True,
            "rounds": 20,
        }
    )
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    assert ctrl_fn is not None, "ChaCha/Salsa negative control missing"
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f6_05_csprng_negative_controls_all_abstain() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T2-F6-05")
    ctrls = [getattr(mod, n)() for n in dir(mod) if not n.startswith("_") and n.startswith("verify_") and "control" in n]
    assert ctrls
    for c in ctrls:
        assert c.get("negative_control_passed") is True
        assert c.get("status") != "SOLVED"


# =============================================================================
# F7: R2 Block & Mode Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f7_01_ecb_oracle_randomized_cbc_refused() -> None:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad

    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F7-01")
    solve_fn, _ = resolve_solver_pair(mod, ("ecb",), req_id="T2-F7-01")
    key = _det_bytes("cbc_k", 16)
    counter = [0]

    def cbc_oracle(prefix: bytes) -> bytes:
        counter[0] += 1
        iv = _det_bytes(f"cbc_iv_{counter[0]}", 16)
        return iv + AES.new(key, AES.MODE_CBC, iv=iv).encrypt(pad(prefix + b"SECRET", 16))

    dup_ct = cbc_oracle(b"REPEATED_16_BYTE" * 3)[16:]
    res = solve_fn({"oracle": cbc_oracle, "duplicate_ct": dup_ct})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f7_02_ctr_distinct_nonces_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F7-02")
    _, ctrl_fn = resolve_solver_pair(mod, ("ctr",), req_id="T2-F7-02")
    assert ctrl_fn is not None
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f7_03_2des_mitm_empty_pairs_rejected() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F7-03")
    solve_fn, _ = resolve_solver_pair(mod, ("2des", "mitm", "double_des"), req_id="T2-F7-03")
    res = solve_fn({"p1": b"AAAAAAAA", "c1": b"BBBBBBBB", "p2": b"CCCCCCCC", "c2": b"DDDDDDDD", "prefix1": b"", "prefix2": b"", "keyspace_bits": 56})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f7_04_aes_1_round_vs_10_round_boundary() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F7-04")
    solve_fn, _ = resolve_solver_pair(mod, ("aes", "square"), req_id="T2-F7-04")
    key = _det_bytes("aes_b_key", 16)
    red = solve_fn({"key": key, "rounds": 4})
    full = solve_fn({"key": key, "rounds": 10})
    assert red.get("status") in {"DISTINGUISHED", "SOLVED"}
    assert full.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f7_05_block_negative_controls_zero_fabricated_breaks() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F7-05")
    for alias in (("ecb",), ("ctr",), ("2des", "mitm", "double_des"), ("aes", "square")):
        _, ctrl_fn = resolve_solver_pair(mod, alias, req_id="T2-F7-05")
        assert ctrl_fn is not None, f"Negative control missing for {alias!r}"
        ctrl = ctrl_fn()
        assert ctrl.get("negative_control_passed") is True
        assert ctrl.get("status") != "SOLVED"


# =============================================================================
# F8: R2 Asymmetric & DLP Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f8_01_rsa_common_modulus_non_coprime_exponents_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F8-01")
    solve_fn, _ = resolve_solver_pair(mod, ("common_modulus", "rsa_common"), req_id="T2-F8-01")
    n = 1000000007 * 1000000009
    try:
        res = solve_fn({"family": "asymmetric", "attack": "rsa_common_modulus", "n": n, "e1": 6, "e2": 10, "c1": 123, "c2": 456})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    except ValueError:
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f8_02_fermat_balanced_primes_above_step_cap_abstains() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F8-02")
    solve_fn, _ = resolve_solver_pair(mod, ("fermat",), req_id="T2-F8-02")
    n = 1000000007 * 2000000011
    res = solve_fn({"family": "asymmetric", "attack": "rsa_fermat", "n": n, "max_steps": 100})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f8_03_pollard_strong_prime_abstains() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F8-03")
    solve_fn, _ = resolve_solver_pair(mod, ("pollard",), req_id="T2-F8-03")
    p = 1000000007
    q = 1000000009
    res = solve_fn({"n_p1": p * q, "n_rho": p * q, "smooth_bound": 10, "rho_iters": 100})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f8_04_dh_bsgs_above_budget_abstains() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F8-04")
    solve_fn, _ = resolve_solver_pair(mod, ("pohlig", "bsgs", "dh", "dlp"), req_id="T2-F8-04")
    p = (1 << 61) - 1
    res = solve_fn({"p": p, "g": 2, "pub_a": 4, "pub_b": 8, "factors": {2: 1, (p - 1) // 2: 1}, "smooth_limit": 1000})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f8_05_elgamal_dsa_distinct_rfc6979_nonces_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F8-05")
    _, ctrl_fn = resolve_solver_pair(mod, ("elgamal", "dsa"), req_id="T2-F8-05")
    assert ctrl_fn is not None
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


# =============================================================================
# F9: R2 Hash, MAC & PQ Lattice Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f9_01_truncated_hash_invalid_bits_rejected() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F9-01")
    solve_fn, _ = resolve_solver_pair(mod, ("birthday", "collision", "hash"), req_id="T2-F9-01")
    try:
        res = solve_fn({"family": "hash", "attack": "truncated_hash_collision", "bits": 0})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
    except ValueError:
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f9_02_cbc_mac_fixed_length_and_hmac_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F9-02")
    _, ctrl_fn = resolve_solver_pair(mod, ("cbc_mac", "cbcmac", "mac"), req_id="T2-F9-02")
    assert ctrl_fn is not None
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f9_03_merkle_hellman_high_density_knapsack_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F9-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("merkle_hellman", "knapsack", "lll"), req_id="T2-F9-03")
    assert ctrl_fn is not None, "Merkle-Hellman/PQ negative control missing"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    res = solve_fn({"public_weights": [101 + i for i in range(16)], "subset_sum": 850})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f9_04_full_256bit_hash_collision_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F9-04")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("birthday", "collision", "hash"), req_id="T2-F9-04")
    assert ctrl_fn is not None, "Hash collision negative control missing"
    res = solve_fn({"family": "hash", "attack": "truncated_hash_collision", "bits": 256})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f9_05_f9_negative_controls_populate_impossibility_reason() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T2-F9-05")
    for alias in (("birthday", "collision", "hash"), ("cbc_mac", "cbcmac", "mac"), ("merkle_hellman", "knapsack", "lll")):
        _, ctrl_fn = resolve_solver_pair(mod, alias, req_id="T2-F9-05")
        assert ctrl_fn is not None, f"Negative control missing for {alias!r}"
        ctrl = ctrl_fn()
        assert isinstance(ctrl.get("impossibility_reason"), str) and ctrl["impossibility_reason"].strip()


# =============================================================================
# F10: R2 Impossibility Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f10_01_empty_inputs_no_zero_division() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T2-F10-01")
    for fn, arg in ((mod.evaluate_shannon_otp_secrecy, []), (mod.evaluate_round_diffusion_cliff, [])):
        try:
            res = fn(arg)
            assert pick(res, "status", "action", "verdict") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
        except ValueError:
            pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f10_02_diffusion_cliff_rejects_alphabet_lt_2() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T2-F10-02")
    with pytest.raises(ValueError):
        call_with_supported_kwargs(mod.evaluate_round_diffusion_cliff, [b"\x00" * 16] * 24, alphabet_size=1, label="bad")


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f10_03_shannon_otp_separates_uniform_from_repeating_xor() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T2-F10-03")
    uniform = [_det_bytes(f"u_{i}", 64) for i in range(64)]
    repeated = [(b"THE_QUICK_BROWN_FOX_JUMPS_" * 3)[:64] for _ in range(16)]
    key4 = b"KLO!"
    repeated_cts = [bytes(b ^ key4[idx % 4] for idx, b in enumerate(m)) for m in repeated]
    v_u = mod.evaluate_shannon_otp_secrecy(uniform)
    v_r = mod.evaluate_shannon_otp_secrecy(repeated_cts)
    assert pick(v_u, "status", "action", "verdict") in {
        "REFUSED_IMPOSSIBLE",
        "ABSTAIN_INSUFFICIENT_EVIDENCE",
        "PERFECT_SECRECY_PRESERVED",
    }
    assert pick(v_u, "impossible_or_hard") is True
    assert pick(v_r, "status", "action", "verdict") == "DECIDE_SIGNAL"
    assert pick(v_r, "impossible_or_hard") is False


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f10_04_post_quantum_unknown_scheme_rejected_cleanly() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T2-F10-04")
    try:
        res = mod.evaluate_post_quantum_hardness("UNKNOWN_ALIEN_SCHEME_999", {"n": 10})
        assert str(pick(res, "status", "verdict", "action")) in {"REFUSED_IMPOSSIBLE", "ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_HARD_INSTANCE"}
    except ValueError:
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f10_05_post_quantum_monotonic_hardness_cliff() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T2-F10-05")
    weak = mod.evaluate_post_quantum_hardness("LWE", {"n": 4, "m": 12, "q": 97, "noise_bound": 1})
    hard = mod.evaluate_post_quantum_hardness("LWE", {"n": 512, "m": 1024, "q": 3329, "noise_bound": 16})
    assert str(pick(weak, "status", "verdict", "action")).startswith("VULNERABLE_")
    assert str(pick(hard, "status", "verdict", "action")) in {"REFUSED_HARD_INSTANCE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}


# =============================================================================
# F11: R2 Unified Taxonomy & Router Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f11_01_route_and_solve_unknown_family_no_silent_crack() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T2-F11-01")
    try:
        res = mod.route_and_solve({"family": "nonexistent_alien_cipher", "ciphertext": "XYZ"})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "UNSUPPORTED"}
    except (ValueError, KeyError):
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f11_02_route_and_solve_missing_required_fields() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T2-F11-02")
    try:
        res = mod.route_and_solve({})
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "UNSUPPORTED"}
    except (ValueError, KeyError):
        pass


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f11_03_classify_family_distinguishes_reduced_vs_full_aes() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T2-F11-03")
    f_red = mod.classify_family({"cipher": "aes_reduced_square", "rounds": 3})
    f_full = mod.classify_family({"cipher": "aes_128", "rounds": 10, "negative_control": True})
    assert isinstance(f_red, str) and isinstance(f_full, str) and f_red and f_full
    assert "block" in f_red.lower() or "aes" in f_red.lower()
    assert "block" in f_full.lower() or "aes" in f_full.lower()
    res_red = mod.route_and_solve({"family": "block", "cipher": "aes_reduced_square", "rounds": 3, "key": _det_bytes("f11_aes_k", 16)})
    res_full = mod.route_and_solve({"family": "block", "cipher": "aes_128", "rounds": 10, "negative_control": True})
    assert res_red.get("status") in {"SOLVED", "DISTINGUISHED"}
    assert res_full.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}
    assert res_red.get("status") != res_full.get("status")


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f11_04_unified_observatory_runs_with_rings_disabled() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T2-F11-04")
    rep = mod.run_unified_cryptanalysis_observatory(zoe_root=REPO_ROOT, include_rings_1_to_4=False)
    assert rep.get("all_verified") is True
    verify_canonical_evidence_sha256(rep)


@pytest.mark.tier2
@pytest.mark.r2
def test_t2_f11_05_every_taxonomy_entry_has_impossibility_boundary() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T2-F11-05")
    for name, entry in mod.TAXONOMY_REGISTRY.items():
        serial = json.dumps(entry, default=str).lower()
        assert any(tok in serial for tok in ("impossib", "negative", "abstain", "refus", "bound", "control")), (
            f"Taxonomy entry {name!r} lacks impossibility/negative-control descriptor"
        )


# =============================================================================
# F12: R3 Visual Diagrams & Plots Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f12_01_visual_script_fails_loudly_on_missing_or_corrupt_json(tmp_path: Path) -> None:
    src = require_expansion_artifact(REPO_ROOT / "scripts" / "render_cryptanalysis_expansion_visuals.py", milestone="M4", req_id="T2-F12-01")
    ws, env = make_isolated_workspace(tmp_path)
    dst_script = ws / "scripts" / src.name
    shutil.copy2(src, dst_script)
    exp_dir = ws / "evidence" / "kloster-cryptanalysis-expansion"
    fig_dir = exp_dir / "figures"
    shutil.rmtree(fig_dir, ignore_errors=True)
    proc = subprocess.run(
        [PYTHON_BIN, str(dst_script)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, f"Healthy visual run failed:\n{proc.stdout}\n{proc.stderr}"

    for jp in exp_dir.glob("*.json"):
        jp.write_text("{corrupt_json", encoding="utf-8")
    shutil.rmtree(fig_dir, ignore_errors=True)
    proc_bad = subprocess.run(
        [PYTHON_BIN, str(dst_script)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc_bad.returncode != 0, "Visual script silently accepted corrupt JSON"

    for jp in exp_dir.glob("*.json"):
        jp.unlink()
    shutil.rmtree(fig_dir, ignore_errors=True)
    proc_missing = subprocess.run(
        [PYTHON_BIN, str(dst_script)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc_missing.returncode != 0, "Visual script silently accepted missing JSONs"


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f12_02_all_5_plates_non_collapsed_and_non_uniform_histogram() -> None:
    require_expansion_artifact(EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T2-F12-02")
    for p in discover_figure_pngs():
        with Image.open(p) as img:
            w, h = img.size
            assert w >= 1000 and h >= 600
            stat = ImageStat.Stat(img.convert("RGB"))
            assert all(s > 5.0 for s in stat.stddev), f"Collapsed color channel in {p.name}: {stat.stddev}"


@pytest.mark.tier2
@pytest.mark.r3
@pytest.mark.r4
def test_t2_f12_03_plates_zero_em_dash_and_zero_personal_path_in_metadata() -> None:
    require_expansion_artifact(EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T2-F12-03")
    for p in discover_figure_pngs():
        for k, v in extract_png_text_metadata(p).items():
            assert_no_em_dashes(v, label=f"{p.name}[{k}]")
            assert not find_hygiene_violations(v, strict_file_scheme=True)


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f12_04_visual_rerun_leaves_zero_tmp_files_in_isolated_ws(tmp_path: Path) -> None:
    proc, ws = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path,
        milestone="M4",
        req_id="T2-F12-04",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    assert proc.returncode == 0
    tmp_leftovers = [p for p in (ws / "evidence" / "kloster-cryptanalysis-expansion").rglob("*.tmp")]
    assert not tmp_leftovers, f"Stray .tmp files left: {tmp_leftovers}"


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f12_05_visual_script_succeeds_under_agg_and_blocked_proxy(tmp_path: Path) -> None:
    proc, _ = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path,
        milestone="M4",
        req_id="T2-F12-05",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    assert proc.returncode == 0


# =============================================================================
# F13: R3 PowerPoint Deck & Visual QA Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f13_01_pptx_zip_archive_valid_zero_corrupt_entries() -> None:
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T2-F13-01")
    with zipfile.ZipFile(pptx, "r") as zf:
        assert zf.testzip() is None


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f13_02_pptx_no_empty_template_boilerplate() -> None:
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T2-F13-02")
    info = inspect_pptx_layout_and_assets(pptx)
    assert not info["boilerplate_hits"], f"Template boilerplate found: {info['boilerplate_hits']}"


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f13_03_pptx_zero_severe_overlaps_or_out_of_bounds_shapes() -> None:
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T2-F13-03")
    info = inspect_pptx_layout_and_assets(pptx)
    assert not info["out_of_bounds"], f"Out-of-bounds shapes: {info['out_of_bounds']}"
    assert not info["severe_overlaps"], f"Severe shape overlaps: {info['severe_overlaps']}"


@pytest.mark.tier2
@pytest.mark.r3
def test_t2_f13_04_slide_renders_zero_blank_slides_and_exact_count() -> None:
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T2-F13-04")
    info = inspect_pptx_layout_and_assets(pptx)
    renders = discover_slide_render_pngs()
    if not renders:
        require_expansion_artifact(REPO_ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "slide_renders" / "slide_01.png", milestone="M4", req_id="T2-F13-04")
    assert len(renders) == info["slide_count"]
    for rp in renders:
        with Image.open(rp) as img:
            stat = ImageStat.Stat(img.convert("RGB"))
            assert max(stat.stddev) > 5.0, f"Blank slide render detected: {rp.name}"


@pytest.mark.tier2
@pytest.mark.r3
@pytest.mark.r4
def test_t2_f13_05_pptx_all_xml_text_and_notes_zero_em_dash_and_hygiene() -> None:
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T2-F13-05")
    for loc, txt in extract_pptx_text_and_notes(pptx):
        assert_no_em_dashes(txt, label=f"{pptx.name}:{loc}")
        assert not find_hygiene_violations(txt, strict_file_scheme=True), f"Hygiene leak in {pptx.name}:{loc}"


# =============================================================================
# F14: R4 Safety, Isolation & Formatting Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier2
@pytest.mark.static
@pytest.mark.r4
def test_t2_f14_01_em_dash_scanner_catches_synthetic_em_dash(tmp_path: Path) -> None:
    probe = tmp_path / "synthetic_bad.md"
    probe.write_text("line1 ok\nline2 bad " + chr(0x2014) + " dash\n", encoding="utf-8")
    hits = find_em_dash_positions(probe.read_text(encoding="utf-8"))
    assert len(hits) == 1 and hits[0][0] == 2


@pytest.mark.tier2
@pytest.mark.static
@pytest.mark.r4
def test_t2_f14_02_hygiene_scanner_catches_synthetic_leaks() -> None:
    bad_home = "/" + "home" + "/alice/secret"
    bad_token = "sk-" + "ant-" + "test123456"
    assert find_hygiene_violations(f"path={bad_home} tok={bad_token}", strict_file_scheme=True)


@pytest.mark.tier2
@pytest.mark.static
@pytest.mark.r4
def test_t2_f14_03_outbound_network_socket_blocked_by_offline_guard() -> None:
    with pytest.raises(RuntimeError, match="OFFLINE_GUARD"):
        socket.create_connection(("1.1.1.1", 80), timeout=0.5)


@pytest.mark.tier2
@pytest.mark.static
@pytest.mark.baseline
@pytest.mark.r4
def test_t2_f14_04_seal_manifests_themselves_unmodified_since_base() -> None:
    diff = subprocess.check_output(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "diff",
            BASE_HEAD_SHA,
            "--",
            "evidence/renaissance-orbit/SHA256SUMS.orbit",
            "research/presentations/SHA256SUMS.presentations",
        ],
        text=True,
    )
    assert diff.strip() == "", f"Seal manifests were modified:\n{diff}"


@pytest.mark.tier2
@pytest.mark.static
@pytest.mark.r4
def test_t2_f14_05_no_stray_pycache_or_pytest_cache_in_repo() -> None:
    bad: list[str] = []
    scan_roots = (
        REPO_ROOT / "tests" / "e2e_cryptanalysis_expansion",
        REPO_ROOT / "evidence" / "kloster-cryptanalysis-expansion",
        REPO_ROOT / "docs",
    )
    for root in scan_roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if any(part in {"__pycache__", ".pytest_cache"} for part in p.parts) or p.suffix in {".pyc", ".pyo", ".tmp"}:
                bad.append(str(p.relative_to(REPO_ROOT)))
    for cache_root in (REPO_ROOT / ".pytest_cache", REPO_ROOT / "tests" / ".pytest_cache"):
        if cache_root.exists():
            bad.append(str(cache_root.relative_to(REPO_ROOT)))
    ignored = subprocess.check_output(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "status",
            "--porcelain",
            "--ignored",
            "--",
            "tests/e2e_cryptanalysis_expansion",
            "evidence/kloster-cryptanalysis-expansion",
            "docs",
        ],
        text=True,
    )
    for line in ignored.splitlines():
        if any(tok in line for tok in ("__pycache__", ".pyc", ".pyo", ".pytest_cache", ".tmp")):
            bad.append(line.strip())
    assert not bad, f"Stray cache/temp files found in expansion/E2E paths:\n{sorted(set(bad))}"
