"""Tier 1: Isolated Opaque-Box Feature Coverage Checks (70 tests, 5 per Feature F1-F14)."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import random
import re
from typing import Any

import pytest

from conftest import (
    BASELINE_EVIDENCE_DIR,
    BASE_HEAD_SHA,
    EXPECTED_GIT_AUTHOR,
    EXPANSION_EVIDENCE_DIR,
    EXPANSION_FIGURES_DIR,
    EXPANSION_SLIDES_DIR,
    ORBIT_SUMS_PATH,
    PRES_SUMS_PATH,
    REPO_ROOT,
    assert_no_em_dashes,
    call_with_supported_kwargs,
    discover_expansion_evidence_jsons,
    discover_figure_pngs,
    discover_slide_render_pngs,
    extract_png_text_metadata,
    extract_pptx_text_and_notes,
    find_hygiene_violations,
    inspect_pptx_layout_and_assets,
    iter_expansion_files,
    pick,
    require_expansion_artifact,
    require_expansion_module,
    resolve_solver_pair,
    run_isolated_script,
    scan_new_git_commits,
    verify_canonical_evidence_sha256,
    verify_expansion_constitution,
    verify_png_plate_stats,
    verify_sha256sums_manifest,
)

BASELINE_JSON_NAMES: tuple[str, ...] = (
    "kloster-cryptanalysis-report.json",
    "nsa-research-puzzle-pack-report.json",
    "bio-crypto-circle-report.json",
    "cnsa2-scrna-ring2-report.json",
    "nsa-ring3-deep-crypto-report.json",
    "botanical-atlas-c27-report.json",
    "pharmacophore-spatial-c28-report.json",
    "nsa-ring4-crack-arsenal-report.json",
)


def _deterministic_bytes(label: str, length: int) -> bytes:
    """Generate deterministic pseudo-random bytes via SHA-256 counter expansion."""
    chunks: list[bytes] = []
    counter = 0
    while sum(len(c) for c in chunks) < length:
        chunks.append(hashlib.sha256(f"{label}:{counter}".encode("utf-8")).digest())
        counter += 1
    return b"".join(chunks)[:length]


def _cipher_sizes(mod: Any) -> tuple[int, int, int]:
    """Infer valid (block_size, key_size, nonce_size) from public module API."""
    b_hint = getattr(mod, "BLOCK_SIZE", getattr(mod, "BLOCK_BYTES", None))
    k_hint = getattr(mod, "KEY_SIZE", getattr(mod, "KEY_BYTES", None))
    n_hint = getattr(mod, "NONCE_SIZE", getattr(mod, "NONCE_BYTES", None))
    if isinstance(b_hint, int) and isinstance(k_hint, int) and isinstance(n_hint, int):
        return b_hint, k_hint, n_hint
    for b_sz in (b_hint,) if isinstance(b_hint, int) else (16, 32, 8):
        for k_sz in (k_hint,) if isinstance(k_hint, int) else (32, 16):
            try:
                ct = mod.encrypt_block(b"\x11" * b_sz, b"\x22" * k_sz)
                if isinstance(ct, (bytes, bytearray)) and len(ct) == b_sz:
                    for n_sz in (n_hint,) if isinstance(n_hint, int) else (16, 12, 24, 8):
                        try:
                            full_ct = mod.encrypt(b"probe", b"\x22" * k_sz, b"\x33" * n_sz)
                            if isinstance(full_ct, (bytes, bytearray)):
                                return b_sz, k_sz, n_sz
                        except (ValueError, TypeError):
                            continue
            except (ValueError, TypeError):
                continue
    return 16, 32, 16


# =============================================================================
# F1: Baseline Observatory Integrity (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.baseline
def test_t1_f1_01_orbit_sha256sums_all_47_verified() -> None:
    count, failures = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    assert count == 47, f"Expected 47 orbit seal entries, got {count}"
    assert not failures, f"Orbit seal verification failed: {failures}"


@pytest.mark.tier1
@pytest.mark.baseline
def test_t1_f1_02_presentations_sha256sums_all_157_verified() -> None:
    count, failures = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert count == 159, f"Expected 159 presentation seal entries, got {count}"
    assert not failures, f"Presentation seal verification failed: {failures}"


@pytest.mark.tier1
@pytest.mark.baseline
def test_t1_f1_03_baseline_evidence_jsons_valid_and_offline() -> None:
    for name in BASELINE_JSON_NAMES:
        path = BASELINE_EVIDENCE_DIR / name
        assert path.is_file(), f"Missing baseline JSON: {path}"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data.get("contract"), str) and "/" in data["contract"]
        assert data.get("all_verified") is True, f"{name} all_verified is not True"
        checks = data.get("checks", {})
        assert isinstance(checks, dict) and checks and all(bool(v) for v in checks.values())
        sha = data.get("evidence_sha256", "")
        assert isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), f"Bad sha in {name}"
        const = data.get("constitution", {})
        assert const.get("cloud_tokens_used") == 0
        assert const.get("offline_and_100pct_legal") is True


@pytest.mark.tier1
@pytest.mark.baseline
def test_t1_f1_04_ring1_and_ring2_offline_suites_pass(ring1_2_suites_cache: dict[str, dict[str, Any]]) -> None:
    assert len(ring1_2_suites_cache) == 4
    for filename, report in ring1_2_suites_cache.items():
        assert report.get("all_verified") is True, f"Suite {filename} failed all_verified"
        checks = report.get("checks", {})
        assert checks and all(bool(v) for v in checks.values()), f"Suite {filename} had failing checks: {checks}"
        disk_data = json.loads((BASELINE_EVIDENCE_DIR / filename).read_text(encoding="utf-8"))
        assert report.get("evidence_sha256") == disk_data.get("evidence_sha256"), (
            f"Runtime SHA mismatch vs disk for {filename}"
        )


@pytest.mark.tier1
@pytest.mark.baseline
def test_t1_f1_05_ring3_and_ring4_offline_suites_pass(ring3_4_suites_cache: dict[str, dict[str, Any]]) -> None:
    assert len(ring3_4_suites_cache) == 4
    for filename, report in ring3_4_suites_cache.items():
        assert report.get("all_verified") is True, f"Suite {filename} failed all_verified"
        checks = report.get("checks", {})
        assert checks and all(bool(v) for v in checks.values()), f"Suite {filename} had failing checks: {checks}"
        disk_data = json.loads((BASELINE_EVIDENCE_DIR / filename).read_text(encoding="utf-8"))
        assert report.get("evidence_sha256") == disk_data.get("evidence_sha256"), (
            f"Runtime SHA mismatch vs disk for {filename}"
        )


# =============================================================================
# F2: R1 Cipher Specification (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f2_01_cipher_spec_exists_and_non_empty() -> None:
    spec_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        milestone="M1",
        req_id="T1-F2-01",
    )
    text = spec_path.read_text(encoding="utf-8")
    assert len(text.strip()) >= 800, "R1 cipher specification is unexpectedly short"


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f2_02_cipher_spec_matches_implementation_constants() -> None:
    spec_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        milestone="M1",
        req_id="T1-F2-02",
    )
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F2-02")
    text = spec_path.read_text(encoding="utf-8")
    cipher_name = str(mod.CIPHER_NAME)
    full_rounds = int(mod.DEFAULT_FULL_ROUNDS)
    assert cipher_name in text or cipher_name.lower() in text.lower(), (
        f"Spec does not mention CIPHER_NAME {cipher_name!r}"
    )
    assert str(full_rounds) in text, f"Spec does not document DEFAULT_FULL_ROUNDS={full_rounds}"
    low = text.lower()
    assert "key schedule" in low or "subkey" in low
    assert "round" in low and ("diffusion" in low or "avalanche" in low)


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f2_03_cipher_spec_contains_required_epistemic_disclaimers() -> None:
    spec_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        milestone="M1",
        req_id="T1-F2-03",
    )
    low = spec_path.read_text(encoding="utf-8").lower()
    assert "experimental" in low
    assert any(
        tok in low
        for tok in ("not production", "non-production", "not suitable for production", "production_ready = false", "do not deploy")
    )
    assert "peer review" in low


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f2_04_cipher_spec_documents_self_attacks_and_no_unbreakable_claim() -> None:
    spec_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        milestone="M1",
        req_id="T1-F2-04",
    )
    low = spec_path.read_text(encoding="utf-8").lower()
    assert "reduced" in low and ("attack" in low or "distinguish" in low)
    if "unbreakable" in low:
        assert any(
            neg in low
            for neg in (
                "not unbreakable",
                "not claimed to be unbreakable",
                "never claim",
                "no claim",
                "does not claim",
                "is not unbreakable",
                "unbreakable_claim=false",
                "unbreakable_claim: false",
                "unbreakable_claim = false",
            )
        )


@pytest.mark.tier1
@pytest.mark.r1
@pytest.mark.r4
def test_t1_f2_05_cipher_spec_zero_em_dash_and_hygiene_clean() -> None:
    spec_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        milestone="M1",
        req_id="T1-F2-05",
    )
    text = spec_path.read_text(encoding="utf-8")
    assert_no_em_dashes(text, label=str(spec_path.name))
    hits = find_hygiene_violations(text, strict_file_scheme=True)
    assert not hits, f"Hygiene violations in {spec_path.name}: {hits}"


# =============================================================================
# F3: R1 Reference Implementation (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f3_01_exports_cipher_name_and_full_rounds() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F3-01")
    name = getattr(mod, "CIPHER_NAME", None)
    rounds = getattr(mod, "DEFAULT_FULL_ROUNDS", None)
    assert isinstance(name, str) and len(name.strip()) >= 3
    assert isinstance(rounds, int) and rounds >= 8


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f3_02_block_encrypt_decrypt_roundtrip_vectors() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F3-02")
    b_sz, k_sz, _ = _cipher_sizes(mod)
    vectors = [
        (b"\x00" * b_sz, b"\x00" * k_sz),
        (bytes(range(b_sz)), bytes((i * 7 + 3) & 0xFF for i in range(k_sz))),
        (_deterministic_bytes("blk_vec", b_sz), _deterministic_bytes("key_vec", k_sz)),
    ]
    for blk, key in vectors:
        for rds in (1, 4, int(mod.DEFAULT_FULL_ROUNDS)):
            ct = mod.encrypt_block(blk, key, rounds=rds)
            assert isinstance(ct, (bytes, bytearray)) and len(ct) == b_sz
            pt = mod.decrypt_block(bytes(ct), key, rounds=rds)
            assert bytes(pt) == blk


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f3_03_full_mode_encrypt_decrypt_variable_lengths() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F3-03")
    _, k_sz, n_sz = _cipher_sizes(mod)
    key = _deterministic_bytes("mode_key", k_sz)
    nonce = _deterministic_bytes("mode_nonce", n_sz)
    for length in (0, 1, 15, 16, 17, 63, 128):
        pt = _deterministic_bytes(f"pt_{length}", length)
        ct = mod.encrypt(pt, key, nonce, rounds=int(mod.DEFAULT_FULL_ROUNDS))
        recovered = mod.decrypt(ct, key, nonce, rounds=int(mod.DEFAULT_FULL_ROUNDS))
        assert recovered == pt, f"Roundtrip failed for plaintext length {length}"


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f3_04_encrypt_is_deterministic() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F3-04")
    b_sz, k_sz, n_sz = _cipher_sizes(mod)
    key = _deterministic_bytes("det_key", k_sz)
    nonce = _deterministic_bytes("det_nonce", n_sz)
    blk = _deterministic_bytes("det_blk", b_sz)
    pt = _deterministic_bytes("det_pt", 41)
    assert mod.encrypt_block(blk, key) == mod.encrypt_block(blk, key)
    assert mod.encrypt(pt, key, nonce) == mod.encrypt(pt, key, nonce)


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f3_05_full_round_avalanche_and_key_sensitivity() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F3-05")
    b_sz, k_sz, _ = _cipher_sizes(mod)
    key = _deterministic_bytes("av_key", k_sz)
    blk = _deterministic_bytes("av_blk", b_sz)
    ct0 = mod.encrypt_block(blk, key, rounds=int(mod.DEFAULT_FULL_ROUNDS))
    assert ct0 != blk
    flipped_blk = bytes([blk[0] ^ 0x01]) + blk[1:]
    ct1 = mod.encrypt_block(flipped_blk, key, rounds=int(mod.DEFAULT_FULL_ROUNDS))
    flipped_key = bytes([key[0] ^ 0x01]) + key[1:]
    ct2 = mod.encrypt_block(blk, flipped_key, rounds=int(mod.DEFAULT_FULL_ROUNDS))
    bits_pt = sum((a ^ b).bit_count() for a, b in zip(ct0, ct1))
    bits_key = sum((a ^ b).bit_count() for a, b in zip(ct0, ct2))
    total_bits = b_sz * 8
    assert bits_pt >= int(0.20 * total_bits), f"Weak plaintext avalanche: {bits_pt}/{total_bits}"
    assert bits_key >= int(0.20 * total_bits), f"Weak key avalanche: {bits_key}/{total_bits}"


# =============================================================================
# F4: R1 Diagnostics & Self-Attacks (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f4_01_statistical_diagnostics_metrics() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F4-01")
    _, k_sz, _ = _cipher_sizes(mod)
    key = _deterministic_bytes("diag_key", k_sz)
    rounds_list = [1, 2, 4, int(mod.DEFAULT_FULL_ROUNDS)]
    diag = mod.run_statistical_diagnostics(key, rounds_list)
    assert isinstance(diag, dict)
    text_repr = json.dumps(diag, sort_keys=True, default=str).lower()
    assert any(tok in text_repr for tok in ("a_tau", "m2", "m4", "avalanche", "sac")), (
        "Diagnostics output missing Kloster/SAC/avalanche metrics"
    )
    assert str(int(mod.DEFAULT_FULL_ROUNDS)) in text_repr


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f4_02_self_attack_probes_reduced_vs_full_round_abstain() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F4-02")
    probes = mod.run_self_attack_probes(seed=2026)
    assert isinstance(probes, dict)
    serial = json.dumps(probes, sort_keys=True, default=str)
    assert "ABSTAIN_INSUFFICIENT_EVIDENCE" in serial, (
        "Full-round self-attack must trigger Theorem 13 ABSTAIN_INSUFFICIENT_EVIDENCE"
    )
    assert any(tok in serial for tok in ("DECIDE_SIGNAL", "SOLVED", "DISTINGUISHED", "BROKEN")), (
        "Reduced-round self-attack must exhibit vulnerability/distinguishability"
    )


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f4_03_experimental_cipher_suite_evidence_contract() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F4-03")
    rep = mod.run_experimental_cipher_suite()
    assert isinstance(rep, dict)
    assert isinstance(rep.get("contract"), str) and rep["contract"]
    assert rep.get("all_verified") is True
    checks = rep.get("checks", {})
    assert isinstance(checks, dict) and checks and all(bool(v) for v in checks.values())
    verify_canonical_evidence_sha256(rep)


@pytest.mark.tier1
@pytest.mark.r1
@pytest.mark.r4
def test_t1_f4_04_experimental_cipher_constitutional_flags() -> None:
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T1-F4-04")
    rep = mod.run_experimental_cipher_suite()
    verify_expansion_constitution(rep, require_experimental_flags=True)


@pytest.mark.tier1
@pytest.mark.r1
def test_t1_f4_05_verify_experimental_cipher_cli_isolated(tmp_path: Path) -> None:
    proc, ws = run_isolated_script(
        "scripts/verify_kloster_experimental_cipher.py",
        tmp_path,
        milestone="M1",
        req_id="T1-F4-05",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/*.json",),
    )
    assert proc.returncode == 0, f"CLI failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
    target_json = ws / "evidence" / "kloster-cryptanalysis-expansion" / "kloster-experimental-cipher-report.json"
    assert target_json.is_file(), "verify_kloster_experimental_cipher.py did not write expected JSON in isolated ws"
    data = json.loads(target_json.read_text(encoding="utf-8"))
    assert data.get("all_verified") is True and "experimental" in str(data.get("contract", "")).lower()
    verify_canonical_evidence_sha256(data)
    verify_expansion_constitution(data, require_experimental_flags=True)


# =============================================================================
# F5: R2 Classical Missing Solvers (5 tests)
# =============================================================================


def _opaque_playfair_encrypt(pt: str, keyword: str) -> tuple[str, str]:
    """Local opaque-box 5x5 Playfair encryptor (I/J merged) for blind E2E testing."""
    alpha = "ABCDEFGHIKLMNOPQRSTUVWXYZ"
    seen: set[str] = set()
    sq: list[str] = []
    for ch in keyword.upper() + alpha:
        c = "I" if ch == "J" else ch
        if c in alpha and c not in seen:
            seen.add(c)
            sq.append(c)
    pos = {c: i for i, c in enumerate(sq)}
    clean = ["I" if c == "J" else c for c in pt.upper() if "A" <= c <= "Z"]
    digraphs: list[tuple[str, str]] = []
    i = 0
    while i < len(clean):
        a = clean[i]
        if i + 1 < len(clean) and clean[i + 1] != a:
            digraphs.append((a, clean[i + 1]))
            i += 2
        else:
            digraphs.append((a, "X"))
            i += 1
    prep = "".join(a + b for a, b in digraphs)
    out: list[str] = []
    for a, b in digraphs:
        r1, c1 = divmod(pos[a], 5)
        r2, c2 = divmod(pos[b], 5)
        if r1 == r2:
            out.extend((sq[r1 * 5 + (c1 + 1) % 5], sq[r2 * 5 + (c2 + 1) % 5]))
        elif c1 == c2:
            out.extend((sq[((r1 + 1) % 5) * 5 + c1], sq[((r2 + 1) % 5) * 5 + c2]))
        else:
            out.extend((sq[r1 * 5 + c2], sq[r2 * 5 + c1]))
    return "".join(out), prep


def _assert_solver_and_ctrl(
    mod: Any,
    aliases: tuple[str, ...],
    instance: dict[str, Any],
    *,
    req_id: str,
    expected_sub: str | None = None,
) -> dict[str, Any]:
    solve_fn, ctrl_fn = resolve_solver_pair(mod, aliases, req_id=req_id)
    assert ctrl_fn is not None, f"Negative control missing for {aliases!r} ({req_id})"
    res = solve_fn(instance)
    assert isinstance(res, dict), f"{solve_fn.__name__} must return dict"
    for k in ("family", "attack", "status", "recovered", "negative_control_passed", "impossibility_reason"):
        assert k in res, f"Missing standard key {k!r} in {solve_fn.__name__} result"
    assert res["status"] in {"SOLVED", "DISTINGUISHED"}, f"Expected crack on weak instance: {res}"
    if expected_sub:
        combined = {"recovered": res.get("recovered"), "plaintext": res.get("plaintext")}
        assert expected_sub.lower() in json.dumps(combined, default=str).lower()
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}
    assert bool(ctrl.get("impossibility_reason"))
    return res


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f5_01_caesar_affine_solver_and_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F5-01")
    pt = "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOGANDKLOSTEROBSERVATORY"
    a, b = 5, 8
    ct = "".join(chr(((a * (ord(c) - 65) + b) % 26) + 65) for c in pt)
    res = _assert_solver_and_ctrl(
        mod,
        ("caesar_affine", "affine", "caesar"),
        {"family": "classical", "cipher": "affine", "ciphertext": ct},
        req_id="T1-F5-01",
        expected_sub="QUICKBROWN",
    )
    assert res["recovered"]["a"] == a and res["recovered"]["b"] == b


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f5_02_hill_mod26_solver_and_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F5-02")
    pt = "HELPKLOSTERZ"
    key_mat = [[3, 3], [2, 5]]
    nums = [ord(c) - 65 for c in pt]
    ct_chars: list[str] = []
    for i in range(0, len(nums), 2):
        x0, x1 = nums[i], nums[i + 1]
        y0 = (key_mat[0][0] * x0 + key_mat[0][1] * x1) % 26
        y1 = (key_mat[1][0] * x0 + key_mat[1][1] * x1) % 26
        ct_chars.extend([chr(y0 + 65), chr(y1 + 65)])
    ct = "".join(ct_chars)
    res = _assert_solver_and_ctrl(
        mod,
        ("hill", "hill_mod26"),
        {
            "family": "classical",
            "cipher": "hill",
            "ciphertext": ct,
            "known_plaintext": pt[:4],
            "known_ciphertext": ct[:4],
            "block_size": 2,
            "dim": 2,
        },
        req_id="T1-F5-02",
        expected_sub="HELP",
    )
    assert res["recovered"]["key_matrix"] == key_mat


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f5_03_playfair_solver_and_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F5-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("playfair",), req_id="T1-F5-03")
    assert ctrl_fn is not None, "Playfair negative control missing"
    prose = (
        "CLASSICAL SUBSTITUTION CIPHERS REPLACE SINGLE LETTERS OR DIGRAPHS ACCORDING TO A FIXED KEY TABLE. "
        "THE FIVE BY FIVE PLAYFAIR GRID ENCRYPTS PAIRS OF CHARACTERS SO THAT SINGLE LETTER FREQUENCY PEAKS "
        "BECOME FLATTENED ACROSS TWENTY FIVE SYMBOLS. EVEN THOUGH MONOGRAM COUNTS APPEAR SMOOTHER THAN IN "
        "SIMPLE CAESAR OR AFFINE ENCRYPTION, DIGRAPH STATISTICS AND ENGLISH QUADGRAM LANGUAGE MODELS STILL "
        "REVEAL THE UNDERLYING STRUCTURE WHEN ENOUGH CIPHERTEXT IS OBSERVED. SIMULATED ANNEALING OVER KEY "
        "SQUARE PERMUTATIONS RAPIDLY DISCOVERS THE SECRET GRID BY MAXIMIZING LOG PROBABILITY ACROSS FOUR "
        "CHARACTER WINDOWS. CRYPTOGRAPHIC OBSERVATORIES ALSO VERIFY NEGATIVE CONTROLS SO THAT IMPOSSIBLE "
        "EVEN BOUNDARY DOUBLE LETTERS OR UNIFORM RANDOM SEQUENCES ARE REJECTED HONESTLY WITHOUT FABRICATION. "
        "HISTORICAL FIELD MESSAGES OFTEN CONTAIN REPEATED PHRASES AND PREDICTABLE HEADINGS THAT ASSIST RECOVERY."
    )
    ct, prep = _opaque_playfair_encrypt(prose, "ZOEOBSERVATORY")
    res = solve_fn(
        {"family": "classical", "cipher": "playfair", "ciphertext": ct, "chains": 64, "steps": 5000, "seed": 2026}
    )
    assert res.get("status") == "SOLVED"
    pt_rec = res.get("plaintext", "")
    assert isinstance(pt_rec, str) and "CLASSICAL" in pt_rec
    char_acc = sum(a == b for a, b in zip(pt_rec, prep)) / len(prep)
    assert char_acc >= 0.85, f"Low blind Playfair accuracy: {char_acc:.3f}"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f5_04_rail_fence_solver_and_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F5-04")
    pt = "DEFENDTHEEASTWALLOFTHECASTLEATKLOSTEROBSERVATORY"
    rails = 3
    fence: list[list[str]] = [[] for _ in range(rails)]
    rail, step = 0, 1
    for ch in pt:
        fence[rail].append(ch)
        if rail == 0:
            step = 1
        elif rail == rails - 1:
            step = -1
        rail += step
    ct = "".join("".join(row) for row in fence)
    res = _assert_solver_and_ctrl(
        mod,
        ("rail_fence", "railfence"),
        {"family": "classical", "cipher": "rail_fence", "ciphertext": ct},
        req_id="T1-F5-04",
        expected_sub="DEFEND",
    )
    assert res["recovered"]["rails"] == rails


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f5_05_keyed_columnar_solver_and_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F5-05")
    pt = "WEAREDISCOVEREDFLEEATONCEOBSERVATORY"
    perm = [2, 0, 3, 1]
    cols = len(perm)
    grid = [pt[i : i + cols] for i in range(0, len(pt), cols)]
    ct = "".join(row[c] for c in perm for row in grid if c < len(row))
    res = _assert_solver_and_ctrl(
        mod,
        ("columnar", "keyed_columnar", "columnar_transposition"),
        {"family": "classical", "cipher": "columnar", "ciphertext": ct},
        req_id="T1-F5-05",
        expected_sub="DISCOVER",
    )
    assert res["recovered"]["permutation"] == perm


# =============================================================================
# F6: R2 Stream & PRNG Solvers (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f6_01_rc4_bias_or_reuse_solver() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F6-01")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("rc4",), req_id="T1-F6-01")
    assert ctrl_fn is not None, "RC4 negative control missing"
    ks = _deterministic_bytes("rc4_ks", 32)
    pt1 = b"ATTACK_AT_DAWN_OBSERVATORY_ZERO!"
    pt2 = b"DEFEND_THE_CASTLE_NIGHT_WATCH_12"
    c1 = bytes(a ^ b for a, b in zip(pt1, ks))
    c2 = bytes(a ^ b for a, b in zip(pt2, ks))
    res = solve_fn({"mode": "keystream_reuse", "c1": c1, "c2": c2, "known_p1": pt1})
    assert res.get("status") in {"SOLVED", "DISTINGUISHED"}
    assert res.get("plaintext") == pt2.decode("utf-8")
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f6_02_chacha_salsa_reduced_or_reuse_solver() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F6-02")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("chacha", "salsa"), req_id="T1-F6-02")
    assert ctrl_fn is not None, "ChaCha/Salsa negative control missing"
    ks = _deterministic_bytes("chacha_ks", 32)
    pt1 = b"KLOSTER_CHACHA_NONCE_REUSE_TEST1"
    pt2 = b"ZOE_OBSERVATORY_SECRET_MESSAGE_2"
    c1 = bytes(a ^ b for a, b in zip(pt1, ks))
    c2 = bytes(a ^ b for a, b in zip(pt2, ks))
    res_reuse = solve_fn(
        {
            "family": "stream",
            "cipher": "chacha20",
            "mode": "nonce_reuse",
            "c1": c1,
            "c2": c2,
            "known_p1": pt1,
        }
    )
    assert res_reuse.get("status") == "SOLVED"
    assert res_reuse.get("plaintext") == pt2.decode("utf-8")

    res_diff = solve_fn(
        {
            "family": "stream",
            "cipher": "chacha20",
            "mode": "reduced_round_differential",
            "rounds": 2,
        }
    )
    assert res_diff.get("status") in {"DISTINGUISHED", "SOLVED"}
    assert res_diff.get("metrics", {}).get("z_kloster", 0.0) > 4.5

    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") == "ABSTAIN_INSUFFICIENT_EVIDENCE"


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f6_03_lcg_parameter_and_state_recovery() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F6-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("lcg",), req_id="T1-F6-03")
    assert ctrl_fn is not None, "LCG negative control missing"
    m, a, c = 2**31 - 1, 1103515245, 12345
    x = 424242
    seq: list[int] = []
    for _ in range(10):
        x = (a * x + c) % m
        seq.append(x)
    res = solve_fn({"family": "prng", "cipher": "lcg", "outputs": seq[:6], "modulus": m})
    assert res.get("status") in {"SOLVED", "DISTINGUISHED"}
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f6_04_mt19937_624_untempering_clone() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F6-04")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("mt19937", "mersenne"), req_id="T1-F6-04")
    assert ctrl_fn is not None, "MT19937 negative control missing"
    rng = random.Random(20260306)
    outputs = [rng.getrandbits(32) for _ in range(624)]
    expected_next = [rng.getrandbits(32) for _ in range(10)]
    res = solve_fn({"family": "prng", "cipher": "mt19937", "outputs": outputs, "predict_count": 10})
    assert res.get("status") == "SOLVED"
    serial = json.dumps(res.get("recovered"), default=str)
    assert str(expected_next[0]) in serial
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f6_05_stream_csprng_and_otp_negative_controls() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T1-F6-05")
    ctrl_names = [
        n
        for n in dir(mod)
        if not n.startswith("_") and n.startswith("verify_") and ("control" in n or "neg" in n)
    ]
    assert ctrl_names, "No public verify_*_negative_control functions found in stream module"
    results = [getattr(mod, name)() for name in ctrl_names]
    for r in results:
        assert r.get("negative_control_passed") is True
        assert r.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


# =============================================================================
# F7: R2 Block & Mode Solvers (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f7_01_ecb_byte_at_a_time_oracle() -> None:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad

    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F7-01")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("ecb",), req_id="T1-F7-01")
    assert ctrl_fn is not None, "ECB negative control missing"
    key = _deterministic_bytes("ecb_oracle_key", 16)
    secret = b"ZOE_ECB_SECRET_42"

    def oracle(prefix: bytes) -> bytes:
        return AES.new(key, AES.MODE_ECB).encrypt(pad(prefix + secret, 16))

    dup_ct = oracle(b"REPEATED_16_BYTE" * 3)
    res = solve_fn({"oracle": oracle, "duplicate_ct": dup_ct})
    assert res.get("status") == "SOLVED"
    assert "ZOE_ECB_SECRET_42" in json.dumps(res.get("recovered"), default=str)
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f7_02_ctr_nonce_reuse_recovery() -> None:
    from Crypto.Cipher import AES

    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F7-02")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("ctr",), req_id="T1-F7-02")
    assert ctrl_fn is not None, "CTR negative control missing"
    key = _deterministic_bytes("ctr_key", 16)
    nonce = _deterministic_bytes("ctr_nonce", 8)
    pt1 = b"KLOSTER_CTR_REUSE_TARGET_ALPHA01"
    pt2 = b"OBSERVATORY_SECOND_PLAINTEXT_B02"
    c1 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(pt1)
    c2 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(pt2)
    res = solve_fn({"c1": c1, "c2": c2, "known_p1": pt1})
    assert res.get("status") in {"SOLVED", "DISTINGUISHED"}
    assert "OBSERVATORY_SECOND_PLAINTEXT_B02" in json.dumps(res.get("recovered"), default=str)
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f7_03_2des_meet_in_the_middle() -> None:
    from Crypto.Cipher import DES

    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F7-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("2des", "mitm", "double_des"), req_id="T1-F7-03")
    assert ctrl_fn is not None, "2DES MITM negative control missing"
    pref1, pref2 = b"TESTK1", b"TESTK2"
    k1_t = pref1 + bytes([0x12, 0x34])
    k2_t = pref2 + bytes([0xAB, 0xCD])
    p1, p2 = b"PLAINTX1", b"PLAINTX2"
    c1 = DES.new(k2_t, DES.MODE_ECB).encrypt(DES.new(k1_t, DES.MODE_ECB).encrypt(p1))
    c2 = DES.new(k2_t, DES.MODE_ECB).encrypt(DES.new(k1_t, DES.MODE_ECB).encrypt(p2))
    res = solve_fn({"p1": p1, "c1": c1, "p2": p2, "c2": c2, "prefix1": pref1, "prefix2": pref2, "keyspace_bits": 16})
    assert res.get("status") == "SOLVED"
    k1_rec = bytes.fromhex(res["recovered"]["k1_hex"])
    k2_rec = bytes.fromhex(res["recovered"]["k2_hex"])
    assert DES.new(k2_rec, DES.MODE_ECB).encrypt(DES.new(k1_rec, DES.MODE_ECB).encrypt(p1)) == c1
    assert DES.new(k2_rec, DES.MODE_ECB).encrypt(DES.new(k1_rec, DES.MODE_ECB).encrypt(p2)) == c2
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f7_04_reduced_aes128_square_distinguisher() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F7-04")
    solve_fn, _ = resolve_solver_pair(mod, ("aes", "square"), req_id="T1-F7-04")
    key = _deterministic_bytes("aes_sq_k", 16)
    res = solve_fn({"key": key, "rounds": 4})
    assert res.get("status") in {"DISTINGUISHED", "SOLVED"}


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f7_05_full_10round_aes128_abstain_control() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F7-05")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("aes", "square"), req_id="T1-F7-05")
    key = _deterministic_bytes("aes_10_k", 16)
    res = solve_fn({"key": key, "rounds": 10})
    assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}
    assert ctrl_fn is not None, "AES-128 negative control missing"
    ctrl = ctrl_fn()
    assert ctrl.get("negative_control_passed") is True
    assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


# =============================================================================
# F8: R2 Asymmetric & DLP Solvers (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f8_01_rsa_common_modulus_recovery() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F8-01")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("common_modulus", "rsa_common"), req_id="T1-F8-01")
    p, q = 1000000007, 1000000009
    n = p * q
    e1, e2 = 17, 65537
    m = 123456789012345
    c1 = pow(m, e1, n)
    c2 = pow(m, e2, n)
    assert ctrl_fn is not None, "RSA common modulus negative control missing"
    res = solve_fn({"family": "asymmetric", "attack": "rsa_common_modulus", "n": n, "e1": e1, "e2": e2, "c1": c1, "c2": c2})
    assert res.get("status") == "SOLVED"
    assert str(m) in json.dumps(res.get("recovered"), default=str)
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f8_02_rsa_fermat_close_prime_factorization() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F8-02")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("fermat", "rsa_factorization"), req_id="T1-F8-02")
    assert ctrl_fn is not None, "RSA Fermat negative control missing"
    p, q = 1000000007, 1000000087
    n = p * q
    res = solve_fn({"family": "asymmetric", "attack": "rsa_fermat", "n": n})
    assert res.get("status") == "SOLVED"
    serial = json.dumps(res.get("recovered"), default=str)
    assert str(p) in serial and str(q) in serial
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f8_03_pollard_p_minus_1_or_rho_factorization() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F8-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("pollard", "rsa_factorization"), req_id="T1-F8-03")
    assert ctrl_fn is not None, "Pollard negative control missing"
    p, q = 2 * 3 * 5 * 7 * 11 * 13 * 17 + 1, 1000000007
    assert math.gcd(p, q) == 1
    n = p * q
    res = solve_fn({"n_p1": n, "n_rho": 8051 * 1000000007, "smooth_bound": 50, "rho_iters": 50000})
    assert res.get("status") == "SOLVED"
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f8_04_dh_pohlig_hellman_and_bsgs_dlp() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F8-04")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("pohlig", "bsgs", "dh", "dlp"), req_id="T1-F8-04")
    import sympy as sp

    base = 2 * 3 * 5 * 7 * 11 * 13
    k = 2
    while not sp.isprime(k * base + 1):
        k += 2
    p = k * base + 1
    factors = {int(q): int(e) for q, e in sp.factorint(p - 1).items()}
    g = 2
    while any(pow(g, (p - 1) // q, p) == 1 for q in factors):
        g += 1
    x_true = 12345
    h = pow(g, x_true, p)
    assert ctrl_fn is not None, "DH/DLP negative control missing"
    res = solve_fn({"p": p, "g": g, "pub_a": h, "pub_b": pow(g, 54321, p), "factors": factors})
    assert res.get("status") == "SOLVED"
    assert str(x_true) in json.dumps(res.get("recovered"), default=str)
    bsgs_res = mod.solve_dlp_bsgs({"p": p, "g": g, "h": h, "order": p - 1})
    assert bsgs_res.get("status") == "SOLVED"
    assert bsgs_res.get("recovered", {}).get("recovered_x") == x_true
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f8_05_elgamal_dsa_nonce_reuse_and_controls() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F8-05")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("elgamal", "dsa"), req_id="T1-F8-05")
    assert ctrl_fn is not None, "ElGamal/DSA negative control missing"
    q = 1000000007
    g = 5
    x = 42424242
    k = 7777777
    r = pow(g, k, q)
    h1, h2 = 111111, 222222
    kinv = pow(k, -1, q)
    s1 = (kinv * (h1 + x * r)) % q
    s2 = (kinv * (h2 + x * r)) % q
    res = solve_fn({"q": q, "r1": r, "s1": s1, "h1": h1, "r2": r, "s2": s2, "h2": h2})
    assert res.get("status") == "SOLVED"
    assert res.get("recovered", {}).get("recovered_x") == x
    assert ctrl_fn().get("negative_control_passed") is True


# =============================================================================
# F9: R2 Hash, MAC & PQ Lattice Solvers (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f9_01_truncated_hash_birthday_collision() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F9-01")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("birthday", "collision", "hash"), req_id="T1-F9-01")
    assert ctrl_fn is not None, "Hash collision negative control missing"
    res = solve_fn({"family": "hash", "attack": "truncated_hash_collision", "bits": 24})
    assert res.get("status") == "SOLVED"
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f9_02_cbc_mac_variable_length_forgery() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F9-02")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("cbc_mac", "cbcmac", "mac"), req_id="T1-F9-02")
    assert ctrl_fn is not None, "CBC-MAC negative control missing"
    from Crypto.Cipher import AES

    mac_key = _deterministic_bytes("cbcmac_k", 16)
    m1 = b"TRANSFER_FROM_01"
    m2 = b"TO_AUDIT_LEDGER_WITH_APPROVED_TX"
    t1 = AES.new(mac_key, AES.MODE_CBC, iv=b"\x00" * 16).encrypt(m1)[-16:]
    t2 = AES.new(mac_key, AES.MODE_CBC, iv=b"\x00" * 16).encrypt(m2)[-16:]
    res = solve_fn({"key": mac_key, "m1": m1, "m2": m2, "t1": t1, "t2": t2})
    assert res.get("status") == "SOLVED"
    assert res["recovered"]["forged_msg_len"] == len(m1) + len(m2)
    assert bytes.fromhex(res["recovered"]["forged_tag_hex"]) == t2
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f9_03_merkle_hellman_knapsack_lll() -> None:
    import sympy as sp

    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F9-03")
    solve_fn, ctrl_fn = resolve_solver_pair(mod, ("merkle_hellman", "knapsack", "lll"), req_id="T1-F9-03")
    assert ctrl_fn is not None, "Merkle-Hellman/PQ negative control missing"
    n = 16
    w = [2 ** (2 * i + 20) + (i * 19 + 5) for i in range(n)]
    q = int(sp.nextprime(sum(w) * 4 + 1))
    r_mult = int(sp.nextprime(q // 3))
    a = [(r_mult * wi) % q for wi in w]
    m_bits = [(0x5A3C >> i) & 1 for i in range(n)]
    s_sum = sum(b * ai for b, ai in zip(m_bits, a))
    res = solve_fn({"public_weights": a, "subset_sum": s_sum})
    assert res.get("status") == "SOLVED"
    assert res.get("recovered", {}).get("recovered_bits") == m_bits
    assert ctrl_fn().get("negative_control_passed") is True


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f9_04_hash_mac_pq_negative_controls() -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F9-04")
    ctrl_names = [
        n
        for n in dir(mod)
        if not n.startswith("_") and n.startswith("verify_") and ("control" in n or "neg" in n)
    ]
    assert ctrl_names, "No negative-control verifier functions in block/pk/pq module"
    for name in ctrl_names:
        r = getattr(mod, name)()
        assert r.get("negative_control_passed") is True
        assert r.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f9_05_all_missing_family_suite_and_cli_verifier(tmp_path: Path) -> None:
    mod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T1-F9-05")
    rep = mod.run_all_missing_family_solvers_suite()
    assert rep.get("all_verified") is True
    verify_canonical_evidence_sha256(rep)
    verify_expansion_constitution(rep)
    proc, ws = run_isolated_script(
        "scripts/verify_kloster_all_family_solvers.py",
        tmp_path,
        milestone="M2",
        req_id="T1-F9-05",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/*.json",),
    )
    assert proc.returncode == 0, f"M2 verifier failed:\n{proc.stdout}\n{proc.stderr}"
    target_json = ws / "evidence" / "kloster-cryptanalysis-expansion" / "all-family-solvers-report.json"
    assert target_json.is_file(), "verify_kloster_all_family_solvers.py wrote no report in isolated ws"
    data = json.loads(target_json.read_text(encoding="utf-8"))
    assert data.get("all_verified") is True
    verify_canonical_evidence_sha256(data)
    verify_expansion_constitution(data)


# =============================================================================
# F10: R2 Mathematical Impossibility Boundaries (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f10_01_shannon_otp_secrecy_vs_two_time_pad() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T1-F10-01")
    otp_cts = [_deterministic_bytes(f"otp_{i}", 64) for i in range(64)]
    verdict_otp = mod.evaluate_shannon_otp_secrecy(otp_cts)
    status_otp = pick(verdict_otp, "status", "action", "verdict")
    assert status_otp in {"REFUSED_IMPOSSIBLE", "ABSTAIN_INSUFFICIENT_EVIDENCE", "PERFECT_SECRECY_PRESERVED"}

    reused_key = _deterministic_bytes("two_time_key", 64)
    p1 = b"A" * 64
    p2 = b"B" * 64
    reused_cts = [bytes(x ^ y for x, y in zip(p1, reused_key)), bytes(x ^ y for x, y in zip(p2, reused_key))]
    verdict_reuse = mod.evaluate_shannon_otp_secrecy(reused_cts)
    status_reuse = pick(verdict_reuse, "status", "action", "verdict")
    assert status_reuse != status_otp or pick(verdict_reuse, "key_reuse_detected", "secrecy_violated", default=False)


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f10_02_round_diffusion_cliff_skewed_signal() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T1-F10-02")
    skewed = [bytes([i % 4]) * 16 for i in range(512)]
    res = call_with_supported_kwargs(
        mod.evaluate_round_diffusion_cliff,
        skewed,
        alphabet_size=256,
        label="skewed_1rd",
    )
    action = pick(res, "action", "status", "verdict")
    assert action == "DECIDE_SIGNAL", f"Expected DECIDE_SIGNAL on skewed samples, got {res}"


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f10_03_round_diffusion_cliff_uniform_abstain() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T1-F10-03")
    uniform = [_deterministic_bytes(f"uni_{i}", 16) for i in range(512)]
    res = call_with_supported_kwargs(
        mod.evaluate_round_diffusion_cliff,
        uniform,
        alphabet_size=256,
        label="full_round_uniform",
    )
    action = pick(res, "action", "status", "verdict")
    assert action == "ABSTAIN_INSUFFICIENT_EVIDENCE", f"Expected ABSTAIN on uniform samples, got {res}"


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f10_04_post_quantum_toy_params_vulnerable() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T1-F10-04")
    res = mod.evaluate_post_quantum_hardness("LWE", {"n": 4, "m": 12, "q": 97, "noise_bound": 1})
    verdict = str(pick(res, "status", "verdict", "action"))
    assert verdict.startswith("VULNERABLE_"), f"Expected VULNERABLE_* on toy LWE, got {res}"


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f10_05_post_quantum_sound_mlkem_mldsa_refused() -> None:
    mod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T1-F10-05")
    for scheme, params in (
        ("ML-KEM", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2}),
        ("ML-DSA", {"n": 256, "k": 5, "m": 1280, "q": 8380417, "sigma": 2.0}),
    ):
        res = mod.evaluate_post_quantum_hardness(scheme, params)
        verdict = str(pick(res, "status", "verdict", "action"))
        assert verdict in {"REFUSED_HARD_INSTANCE", "ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}, (
            f"Sound {scheme} must be refused/abstained, got {res}"
        )


# =============================================================================
# F11: R2 Unified Taxonomy & Family Router (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f11_01_taxonomy_registry_covers_all_rings_m1_m2() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T1-F11-01")
    reg = mod.TAXONOMY_REGISTRY
    assert isinstance(reg, dict) and len(reg) >= 12
    serial = json.dumps(reg, default=str).lower()
    for token in ("classical", "stream", "block", "asymmetric", "hash", "post_quantum"):
        assert token in serial or token.replace("_", "") in serial


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f11_02_classify_family_across_major_families() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T1-F11-02")
    samples = [
        {"cipher": "affine", "ciphertext": "KHOOR"},
        {"cipher": "mt19937", "outputs": [1, 2, 3]},
        {"cipher": "aes_ecb", "block_size": 16},
        {"cipher": "rsa_common_modulus", "n": 15},
        {"cipher": "cbc_mac", "tag": "00"},
        {"cipher": "ml-kem-768", "params": {"n": 768}},
    ]
    labels = [mod.classify_family(c) for c in samples]
    assert all(isinstance(lbl, str) and lbl for lbl in labels)
    assert len(set(labels)) >= 4


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f11_03_route_and_solve_weak_instances() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T1-F11-03")
    res_affine = mod.route_and_solve({"family": "classical", "cipher": "caesar", "shift": 3, "ciphertext": "KHOORZRUOG"})
    assert res_affine.get("status") in {"SOLVED", "DISTINGUISHED"}
    res_rsa = mod.route_and_solve(
        {"family": "asymmetric", "cipher": "rsa_fermat", "attack": "rsa_fermat", "n": 1000000007 * 1000000087}
    )
    assert res_rsa.get("status") == "SOLVED"


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f11_04_route_and_solve_negative_controls_abstain() -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T1-F11-04")
    for challenge in (
        {"family": "block", "cipher": "aes_128", "rounds": 10, "negative_control": True},
        {"family": "post_quantum", "scheme": "ML-KEM-768", "params": {"n": 768, "q": 3329}},
        {"family": "stream", "cipher": "otp", "ciphertexts": [_deterministic_bytes("otp_r", 32)]},
    ):
        res = mod.route_and_solve(challenge)
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}


@pytest.mark.tier1
@pytest.mark.r2
def test_t1_f11_05_unified_observatory_suite_doc_and_cli(tmp_path: Path) -> None:
    mod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T1-F11-05")
    doc = require_expansion_artifact(
        REPO_ROOT / "docs" / "UNIFIED-CRYPTANALYSIS-TAXONOMY.md",
        milestone="M3",
        req_id="T1-F11-05",
    )
    doc_txt = doc.read_text(encoding="utf-8")
    assert len(doc_txt.strip()) >= 500
    assert_no_em_dashes(doc_txt, label=doc.name)

    rep = mod.run_unified_cryptanalysis_observatory(zoe_root=REPO_ROOT, include_rings_1_to_4=False)
    assert rep.get("all_verified") is True
    verify_canonical_evidence_sha256(rep)
    verify_expansion_constitution(rep)

    proc, ws = run_isolated_script(
        "scripts/verify_unified_cryptanalysis_observatory.py",
        tmp_path,
        milestone="M3",
        req_id="T1-F11-05",
        clear_targets=(
            "evidence/kloster-cryptanalysis-expansion/*unified*.json",
            "evidence/kloster-cryptanalysis-expansion/*observatory*.json",
        ),
    )
    assert proc.returncode == 0, f"M3 CLI failed:\n{proc.stdout}\n{proc.stderr}"
    out_jsons = list((ws / "evidence" / "kloster-cryptanalysis-expansion").glob("*.json"))
    unified_docs = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in out_jsons
        if "unified" in p.name.lower()
        or "observatory" in p.name.lower()
        or "unified" in str(json.loads(p.read_text(encoding="utf-8")).get("contract", "")).lower()
        or "observatory" in str(json.loads(p.read_text(encoding="utf-8")).get("contract", "")).lower()
    ]
    assert unified_docs, f"M3 CLI did not write unified observatory JSON: {[p.name for p in out_jsons]}"
    for d in unified_docs:
        assert d.get("all_verified") is True
        verify_canonical_evidence_sha256(d)
        verify_expansion_constitution(d)


# =============================================================================
# F12: R3 Visual Diagrams & Empirical Plots (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f12_01_visual_render_script_produces_5_plates(tmp_path: Path) -> None:
    proc, ws = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path,
        milestone="M4",
        req_id="T1-F12-01",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    assert proc.returncode == 0, f"Visual script failed:\n{proc.stdout}\n{proc.stderr}"
    fig_dir = ws / "evidence" / "kloster-cryptanalysis-expansion" / "figures"
    pngs = sorted(fig_dir.glob("*.png"))
    assert len(pngs) >= 5, f"Expected >=5 rendered PNG plates, found {[p.name for p in pngs]}"
    assert (fig_dir / "fig1_unified_solver_taxonomy.png").is_file()
    assert (fig_dir / "fig5_observatory_benchmark_matrix.png").is_file()


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f12_02_committed_plates_pillow_valid_and_high_res() -> None:
    fig1 = require_expansion_artifact(
        EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T1-F12-02"
    )
    fig5 = require_expansion_artifact(
        EXPANSION_FIGURES_DIR / "fig5_observatory_benchmark_matrix.png", milestone="M4", req_id="T1-F12-02"
    )
    pngs = discover_figure_pngs()
    assert len(pngs) == 5, f"Expected 5 plates in figures/, found {[p.name for p in pngs]}"
    for p in (fig1, fig5, *pngs):
        verify_png_plate_stats(p, min_width=1000, min_height=600)


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f12_03_plates_non_blank_and_dark_observatory_theme() -> None:
    require_expansion_artifact(
        EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T1-F12-03"
    )
    pngs = discover_figure_pngs()
    assert len(pngs) == 5
    for p in pngs:
        stats = verify_png_plate_stats(p)
        assert stats["mean_luma"] < 110.0, f"Expected dark-observatory palette on {p.name}, mean_luma={stats['mean_luma']}"


@pytest.mark.tier1
@pytest.mark.r3
@pytest.mark.r4
def test_t1_f12_04_plates_metadata_zero_em_dash_and_hygiene() -> None:
    require_expansion_artifact(
        EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T1-F12-04"
    )
    for p in discover_figure_pngs():
        meta = extract_png_text_metadata(p)
        for k, v in meta.items():
            assert_no_em_dashes(v, label=f"{p.name}[{k}]")
            assert not find_hygiene_violations(v, strict_file_scheme=True), f"Hygiene leak in {p.name}[{k}]"


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f12_05_plates_idempotent_regeneration_in_isolated_ws(tmp_path: Path) -> None:
    proc1, ws1 = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path / "run1",
        milestone="M4",
        req_id="T1-F12-05",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    proc2, ws2 = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path / "run2",
        milestone="M4",
        req_id="T1-F12-05",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    assert proc1.returncode == 0 and proc2.returncode == 0
    names1 = sorted(p.name for p in (ws1 / "evidence" / "kloster-cryptanalysis-expansion" / "figures").glob("*.png"))
    names2 = sorted(p.name for p in (ws2 / "evidence" / "kloster-cryptanalysis-expansion" / "figures").glob("*.png"))
    assert names1 == names2 and len(names1) == 5


# =============================================================================
# F13: R3 PowerPoint Deck & Visual QA (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f13_01_deck_build_script_runs_offline_isolated(tmp_path: Path) -> None:
    proc, ws = run_isolated_script(
        "scripts/build_cryptanalysis_deck.py",
        tmp_path,
        milestone="M4",
        req_id="T1-F13-01",
        clear_targets=(
            "docs/zoe_cryptanalysis_observatory_expansion.pptx",
            "evidence/kloster-cryptanalysis-expansion/slide_renders",
        ),
    )
    assert proc.returncode == 0, f"Deck builder failed:\n{proc.stdout}\n{proc.stderr}"
    pptx_out = ws / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx"
    assert pptx_out.is_file() and pptx_out.stat().st_size > 20_000


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f13_02_deck_pptx_parses_with_non_empty_slides() -> None:
    pptx_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx",
        milestone="M4",
        req_id="T1-F13-02",
    )
    info = inspect_pptx_layout_and_assets(pptx_path)
    assert info["slide_count"] >= 6, f"Expected >=6 slides, got {info['slide_count']}"
    entries = extract_pptx_text_and_notes(pptx_path)
    assert entries, "PowerPoint deck has zero extracted slide text"


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f13_03_deck_embeds_all_5_visual_plates() -> None:
    pptx_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx",
        milestone="M4",
        req_id="T1-F13-03",
    )
    require_expansion_artifact(
        EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T1-F13-03"
    )
    info = inspect_pptx_layout_and_assets(pptx_path)
    embedded = set(info["image_hashes"])
    assert len(embedded) >= 5, f"Expected >=5 embedded images in deck, found {len(embedded)}"


@pytest.mark.tier1
@pytest.mark.r3
def test_t1_f13_04_slide_png_renders_match_deck_count_and_aspect() -> None:
    pptx_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx",
        milestone="M4",
        req_id="T1-F13-04",
    )
    info = inspect_pptx_layout_and_assets(pptx_path)
    renders = discover_slide_render_pngs()
    if not renders:
        require_expansion_artifact(EXPANSION_SLIDES_DIR / "slide_01.png", milestone="M4", req_id="T1-F13-04")
    assert len(renders) == info["slide_count"], (
        f"Slide render count ({len(renders)}) != slide count ({info['slide_count']})"
    )
    for r in renders:
        stats = verify_png_plate_stats(r, min_width=800, min_height=450)
        aspect = stats["width"] / stats["height"]
        assert 1.25 <= aspect <= 1.85, f"Unexpected slide aspect ratio {aspect:.2f} for {r.name}"


@pytest.mark.tier1
@pytest.mark.r3
@pytest.mark.r4
def test_t1_f13_05_deck_layout_qa_no_overflow_overlap_or_em_dash() -> None:
    pptx_path = require_expansion_artifact(
        REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx",
        milestone="M4",
        req_id="T1-F13-05",
    )
    info = inspect_pptx_layout_and_assets(pptx_path)
    assert not info["boilerplate_hits"], f"Boilerplate text found: {info['boilerplate_hits']}"
    assert not info["out_of_bounds"], f"Out-of-bounds shapes: {info['out_of_bounds']}"
    assert not info["severe_overlaps"], f"Severe shape overlaps: {info['severe_overlaps']}"
    for loc, txt in extract_pptx_text_and_notes(pptx_path):
        assert_no_em_dashes(txt, label=f"{pptx_path.name}:{loc}")


# =============================================================================
# F14: R4 Safety, Isolation & Zero Em-Dash Compliance (5 tests)
# =============================================================================


@pytest.mark.tier1
@pytest.mark.static
@pytest.mark.r4
def test_t1_f14_01_zero_em_dash_across_all_present_expansion_and_e2e_files() -> None:
    scanned = 0
    for path in iter_expansion_files(REPO_ROOT):
        if path.suffix.lower() in {".py", ".md", ".json", ".ini", ".txt", ".yml", ".yaml"}:
            assert_no_em_dashes(path.read_text(encoding="utf-8"), label=str(path.relative_to(REPO_ROOT)))
            scanned += 1
        elif path.suffix.lower() == ".pptx":
            for loc, txt in extract_pptx_text_and_notes(path):
                assert_no_em_dashes(txt, label=f"{path.name}:{loc}")
            scanned += 1
        elif path.suffix.lower() == ".png":
            for k, v in extract_png_text_metadata(path).items():
                assert_no_em_dashes(v, label=f"{path.name}[{k}]")
            scanned += 1
    assert scanned >= 5, f"Expected E2E files to be scanned, got {scanned}"


@pytest.mark.tier1
@pytest.mark.static
@pytest.mark.r4
def test_t1_f14_02_hygiene_violations_zero_across_expansion_artifacts() -> None:
    for path in iter_expansion_files(REPO_ROOT):
        if path.suffix.lower() in {".py", ".md", ".json", ".ini", ".txt"}:
            hits = find_hygiene_violations(path.read_text(encoding="utf-8"), strict_file_scheme=True)
            assert not hits, f"Hygiene leak in {path.relative_to(REPO_ROOT)}: {hits}"
        elif path.suffix.lower() == ".pptx":
            for loc, txt in extract_pptx_text_and_notes(path):
                hits = find_hygiene_violations(txt, strict_file_scheme=True)
                assert not hits, f"Hygiene leak in {path.name}:{loc}: {hits}"


@pytest.mark.tier1
@pytest.mark.r4
def test_t1_f14_03_constitutional_flags_across_expansion_jsons() -> None:
    jsons = discover_expansion_evidence_jsons()
    if not jsons:
        require_expansion_artifact(
            EXPANSION_EVIDENCE_DIR / "kloster-experimental-cipher-report.json",
            milestone="M1",
            req_id="T1-F14-03",
        )
    for jp in jsons:
        data = json.loads(jp.read_text(encoding="utf-8"))
        verify_canonical_evidence_sha256(data)
        verify_expansion_constitution(data, require_experimental_flags=("experimental" in jp.name.lower()))


@pytest.mark.tier1
@pytest.mark.static
@pytest.mark.baseline
@pytest.mark.r4
def test_t1_f14_04_protected_seals_and_manifests_unmutated() -> None:
    orbit_n, orbit_bad = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_n, pres_bad = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_n == 47 and not orbit_bad
    assert pres_n == 159 and not pres_bad


@pytest.mark.tier1
@pytest.mark.static
@pytest.mark.r4
def test_t1_f14_05_git_commits_author_and_zero_em_dash() -> None:
    commits = scan_new_git_commits(REPO_ROOT)
    for c in commits:
        assert c["author"] == EXPECTED_GIT_AUTHOR, (
            f"Commit {c['sha']} has unauthorized author {c['author']!r}"
        )
        assert_no_em_dashes(c["message"], label=f"git commit {c['sha']}")
