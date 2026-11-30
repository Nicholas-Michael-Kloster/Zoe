"""Tier 4: Real-World End-to-End Observatory Application Scenarios (T4-S1..T4-S8)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import shutil
import socket
import subprocess
from typing import Any

from PIL import Image, ImageStat
import pytest

from conftest import (
    BASELINE_EVIDENCE_DIR,
    BASE_HEAD_SHA,
    EXPECTED_GIT_AUTHOR,
    EXPANSION_EVIDENCE_DIR,
    EXPANSION_PLANNED_PATHS,
    ORBIT_SUMS_PATH,
    PRES_SUMS_PATH,
    PROTECTED_MONOREPO_DIR,
    PROTECTED_ZOE_HOME,
    PYTHON_BIN,
    REPO_ROOT,
    allow_pending_mode,
    assert_no_em_dashes,
    assert_no_protected_path_references,
    call_with_supported_kwargs,
    discover_expansion_evidence_jsons,
    extract_png_text_metadata,
    extract_pptx_text_and_notes,
    find_em_dash_positions,
    find_hygiene_violations,
    inspect_pptx_layout_and_assets,
    iter_expansion_files,
    make_isolated_workspace,
    pick,
    require_expansion_artifact,
    require_expansion_module,
    run_isolated_script,
    scan_new_git_commits,
    snapshot_protected_monorepo,
    snapshot_protected_zoe_home,
    verify_canonical_evidence_sha256,
    verify_expansion_constitution,
    verify_png_plate_stats,
    verify_sha256sums_manifest,
)


def _det_bytes(label: str, n: int) -> bytes:
    chunks: list[bytes] = []
    idx = 0
    while sum(len(c) for c in chunks) < n:
        chunks.append(hashlib.sha256(f"{label}:{idx}".encode("utf-8")).digest())
        idx += 1
    return b"".join(chunks)[:n]


@pytest.mark.tier4
@pytest.mark.baseline
def test_t4_s1_full_observatory_audit_and_regression(
    tmp_path: Path,
    ring1_2_suites_cache: dict[str, dict[str, Any]],
    ring3_4_suites_cache: dict[str, dict[str, Any]],
) -> None:
    """T4-S1: Cold-start audit of C1-C33 suites, seals, and M1-M3 verifiers."""
    o_n, o_bad = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    p_n, p_bad = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert o_n == 47 and not o_bad
    assert p_n == 159 and not p_bad

    for cache in (ring1_2_suites_cache, ring3_4_suites_cache):
        assert len(cache) == 4
        for rep in cache.values():
            assert rep.get("all_verified") is True

    script_specs = (
        (
            "M1",
            "scripts/verify_kloster_experimental_cipher.py",
            ("evidence/kloster-cryptanalysis-expansion/kloster-experimental-cipher-report.json",),
            ("experimental",),
        ),
        (
            "M2",
            "scripts/verify_kloster_all_family_solvers.py",
            ("evidence/kloster-cryptanalysis-expansion/all-family-solvers-report.json",),
            ("solver",),
        ),
        (
            "M3",
            "scripts/verify_unified_cryptanalysis_observatory.py",
            (
                "evidence/kloster-cryptanalysis-expansion/*unified*.json",
                "evidence/kloster-cryptanalysis-expansion/*observatory*.json",
            ),
            ("unified", "observatory"),
        ),
    )
    for idx, (milestone, script_rel, clear_targets, tokens) in enumerate(script_specs, start=1):
        proc, ws = run_isolated_script(
            script_rel,
            tmp_path / f"m{idx}",
            milestone=milestone,
            req_id="T4-S1",
            clear_targets=clear_targets,
        )
        assert proc.returncode == 0, f"{script_rel} failed:\n{proc.stdout}\n{proc.stderr}"
        out_jsons = [
            json.loads(jp.read_text(encoding="utf-8"))
            for jp in (ws / "evidence" / "kloster-cryptanalysis-expansion").glob("*.json")
            if any(tok in jp.name.lower() for tok in tokens)
            or any(tok in str(json.loads(jp.read_text(encoding="utf-8")).get("contract", "")).lower() for tok in tokens)
        ]
        assert out_jsons and any(d.get("all_verified") is True for d in out_jsons), (
            f"{script_rel} did not produce verified JSON matching {tokens!r}"
        )


@pytest.mark.tier4
@pytest.mark.r1
@pytest.mark.r2
def test_t4_s2_novel_cipher_full_lifecycle() -> None:
    """T4-S2: Spec -> Encrypt corpus -> Diagnostics -> Self-Attacks -> Theorem 13 gate."""
    spec = require_expansion_artifact(
        REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T4-S2"
    )
    cmod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T4-S2")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T4-S2")

    spec_text = spec.read_text(encoding="utf-8")
    assert_no_em_dashes(spec_text, label=spec.name)
    assert "experimental" in spec_text.lower() and "peer review" in spec_text.lower()

    b_sz = int(getattr(cmod, "BLOCK_SIZE", getattr(cmod, "BLOCK_BYTES", 16)))
    k_sz = int(getattr(cmod, "KEY_SIZE", getattr(cmod, "KEY_BYTES", 32)))
    n_sz = int(getattr(cmod, "NONCE_SIZE", getattr(cmod, "NONCE_BYTES", 16)))
    full_r = int(cmod.DEFAULT_FULL_ROUNDS)
    key = _det_bytes("s2_key", k_sz)
    nonce = _det_bytes("s2_nonce", n_sz)

    for msg_len in (0, 7, b_sz, b_sz * 3 + 5):
        pt = _det_bytes(f"s2_pt_{msg_len}", msg_len)
        ct = cmod.encrypt(pt, key, nonce, rounds=full_r)
        assert cmod.decrypt(ct, key, nonce, rounds=full_r) == pt

    diag = cmod.run_statistical_diagnostics(key, [1, 2, full_r])
    assert isinstance(diag, dict) and diag

    probes = cmod.run_self_attack_probes(seed=2026)
    assert "ABSTAIN_INSUFFICIENT_EVIDENCE" in json.dumps(probes, default=str)

    weak_samples = [cmod.encrypt_block(b"\x00" * b_sz, key, rounds=1) for _ in range(512)]
    full_samples = [cmod.encrypt_block(_det_bytes(f"s2_blk_{i}", b_sz), key, rounds=full_r) for i in range(512)]
    v_weak = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, weak_samples, alphabet_size=256, label="s2_1rd")
    v_full = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, full_samples, alphabet_size=256, label="s2_full")
    assert pick(v_weak, "action", "status", "verdict") == "DECIDE_SIGNAL"
    assert pick(v_full, "action", "status", "verdict") == "ABSTAIN_INSUFFICIENT_EVIDENCE"


@pytest.mark.tier4
@pytest.mark.r2
def test_t4_s3_blind_multi_family_triage_and_routing() -> None:
    """T4-S3: Triage 12+ weak/misused challenges and 6 sound controls through unified router."""
    umod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T4-S3")

    # 12 weak/misused challenges across major families
    ks = _det_bytes("s3_ks", 32)
    pt1, pt2 = b"KLOSTER_BLIND_TRIAGE_MESSAGE_001", b"ZOE_OBSERVATORY_SECOND_CHALLENGE"
    c1 = bytes(a ^ b for a, b in zip(pt1, ks))
    c2 = bytes(a ^ b for a, b in zip(pt2, ks))

    rng = random.Random(314159)
    mt_out = [rng.getrandbits(32) for _ in range(624)]

    m_lcg, a_lcg, c_lcg = 2**31 - 1, 1103515245, 12345
    x_lcg = 98765
    lcg_out = []
    for _ in range(6):
        x_lcg = (a_lcg * x_lcg + c_lcg) % m_lcg
        lcg_out.append(x_lcg)

    n_cm = 1000000007 * 1000000009
    m_cm = 987654321
    q_dsa, g_dsa, x_dsa, k_dsa = 1000000007, 5, 13579246, 2468135
    r_dsa = pow(g_dsa, k_dsa, q_dsa)
    kinv = pow(k_dsa, -1, q_dsa)

    rf_pt = "DEFENDTHEEASTWALLOFTHECASTLE"
    rf_fence: list[list[str]] = [[], [], []]
    rf_row, rf_step = 0, 1
    for ch in rf_pt:
        rf_fence[rf_row].append(ch)
        rf_step = 1 if rf_row == 0 else (-1 if rf_row == 2 else rf_step)
        rf_row += rf_step
    rf_ct = "".join("".join(row) for row in rf_fence)

    prose_az = (
        "INCRYPTOGRAPHYASUBSTITUTIONORTRANSPOSITIONCIPHERMUSTNOTLEAK"
        "STATISTICALSTRUCTUREORREUSESECRETKEYSTREAMMATERIALACROSSMESSAGES"
        "BECAUSEFREQUENCYANALYSISANDSEQUENTIALSTOPPINGTESTSRECOVERPLAINTEXT"
    )
    vig_ct = "".join(chr(((ord(c) - 65 + ord("KLOSTER"[i % 7]) - 65) % 26) + 65) for i, c in enumerate(prose_az))
    aff_blind_ct = "".join(chr(((5 * (ord(c) - 65) + 8) % 26) + 65) for c in prose_az)
    rf4: list[list[str]] = [[], [], [], []]
    r4_idx, r4_step = 0, 1
    for c in prose_az:
        rf4[r4_idx].append(c)
        r4_step = 1 if r4_idx == 0 else (-1 if r4_idx == 3 else r4_step)
        r4_idx += r4_step
    rf_blind_ct = "".join("".join(row) for row in rf4)

    lfsr_bits = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 1]
    for _ in range(40):
        lfsr_bits.append(lfsr_bits[-16] ^ lfsr_bits[-14] ^ lfsr_bits[-13] ^ lfsr_bits[-11])

    weak_batch = [
        {"family": "classical", "cipher": "affine", "ciphertext": "".join(chr(((5 * (ord(c) - 65) + 8) % 26) + 65) for c in "OBSERVATORYTESTPLAINTEXT")},
        {"family": "classical", "cipher": "rail_fence", "ciphertext": rf_ct},
        {"family": "stream", "cipher": "rc4", "mode": "keystream_reuse", "c1": c1, "c2": c2, "known_p1": pt1},
        {"family": "stream", "cipher": "chacha20", "mode": "nonce_reuse", "c1": c1, "c2": c2, "known_p1": pt1},
        {"family": "prng", "cipher": "lcg", "outputs": lcg_out, "modulus": m_lcg},
        {"family": "prng", "cipher": "mt19937", "outputs": mt_out, "predict_count": 5},
        {"family": "block", "cipher": "aes_ctr", "c1": c1, "c2": c2, "known_p1": pt1},
        {"family": "block", "cipher": "aes_reduced_square", "rounds": 3, "key": _det_bytes("s3_aes_k", 16)},
        {"family": "asymmetric", "attack": "rsa_common_modulus", "n": n_cm, "e1": 17, "e2": 65537, "c1": pow(m_cm, 17, n_cm), "c2": pow(m_cm, 65537, n_cm)},
        {"family": "asymmetric", "attack": "rsa_fermat", "n": 1000000007 * 1000000087},
        {"family": "asymmetric", "attack": "dsa_nonce_reuse", "q": q_dsa, "r": r_dsa, "s1": (kinv * (101 + x_dsa * r_dsa)) % q_dsa, "s2": (kinv * (202 + x_dsa * r_dsa)) % q_dsa, "h1": 101, "h2": 202},
        {"family": "hash", "attack": "truncated_hash_collision", "bits": 20},
    ]
    blind_weak_batch = [
        ({"ciphertext": aff_blind_ct}, "classical_caesar_affine"),
        ({"ciphertext": rf_blind_ct}, "classical_rail_fence"),
        ({"ciphertext": vig_ct}, "classical_vigenere"),
        ({"bits": lfsr_bits}, "stream_lfsr_bm"),
        ({"c1": c1, "c2": c2, "known_p1": pt1}, "stream_rc4"),
        ({"outputs": lcg_out}, "prng_lcg"),
        ({"outputs": mt_out}, "prng_mt19937"),
        ({"c1": c1, "c2": c2, "known_p1": pt1, "nonce": b"s3_blind_nonce"}, "block_ctr_nonce_reuse"),
        ({"rounds": 3, "key": _det_bytes("s3_aes_k", 16)}, "block_aes128_square"),
        ({"n": n_cm, "e1": 17, "e2": 65537, "c1": pow(m_cm, 17, n_cm), "c2": pow(m_cm, 65537, n_cm)}, "asymmetric_rsa_common_modulus"),
        ({"n": 1000000007 * 1000000087}, "asymmetric_rsa_factorization"),
        ({"p": 2311, "g": 3, "pub_a": pow(3, 123, 2311), "pub_b": pow(3, 456, 2311)}, "asymmetric_dh_dlp"),
        ({"q": q_dsa, "r": r_dsa, "s1": (kinv * (101 + x_dsa * r_dsa)) % q_dsa, "s2": (kinv * (202 + x_dsa * r_dsa)) % q_dsa, "h1": 101, "h2": 202}, "asymmetric_dsa_elgamal"),
        ({"bits": 20}, "hash_truncated_collision"),
    ]

    for ch in weak_batch:
        fam = umod.classify_family(ch)
        assert isinstance(fam, str) and fam
        res = umod.route_and_solve(ch)
        assert res.get("status") in {"SOLVED", "DISTINGUISHED"}, f"Weak challenge failed to solve: {ch} -> {res}"

    for blind_ch, expected_fam in blind_weak_batch:
        assert not any(k in blind_ch for k in ("family", "cipher", "scheme", "algorithm", "target", "attack"))
        fam = umod.classify_family(blind_ch)
        assert fam == expected_fam, f"Expected blind classify {expected_fam}, got {fam}"
        res = umod.route_and_solve(blind_ch)
        assert res.get("status") in {"SOLVED", "DISTINGUISHED"}, f"Blind weak challenge failed: {expected_fam} -> {res}"
        assert res.get("verified") is True, f"Blind weak challenge unverified: {expected_fam} -> {res}"

    # Sound negative controls (explicit and truly blind)
    rng_az = random.Random(20261127)
    blind_otp_az = "".join(chr(65 + rng_az.randrange(26)) for _ in range(220))
    csprng_bits = [(b >> bit_i) & 1 for b in _det_bytes("s3_csprng_bits", 16) for bit_i in range(8)]
    p_non_smooth = 52 * ((1 << 61) - 1) + 1
    sound_controls = [
        {"family": "stream", "cipher": "otp", "ciphertexts": [_det_bytes(f"s3_otp_{i}", 32) for i in range(8)]},
        {"family": "prng", "cipher": "csprng", "outputs": [int.from_bytes(_det_bytes(f"s3_cs_{i}", 4), "big") for i in range(16)], "negative_control": True},
        {"family": "block", "cipher": "aes_128", "rounds": 10, "negative_control": True},
        {"family": "asymmetric", "attack": "dsa_rfc6979", "negative_control": True},
        {"family": "mac", "attack": "hmac_sha256", "negative_control": True},
        {"family": "post_quantum", "scheme": "ML-KEM-768", "params": {"n": 768, "k": 3, "q": 3329, "eta": 2}},
        {"ciphertext": blind_otp_az},
        {"bits": csprng_bits},
        {"p": p_non_smooth, "g": 2, "pub_a": pow(2, 12345, p_non_smooth), "pub_b": pow(2, 67890, p_non_smooth)},
        {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2},
    ]

    for ctrl in sound_controls:
        res = umod.route_and_solve(ctrl)
        assert res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}, (
            f"Sound control produced false crack: {ctrl} -> {res}"
        )
        assert res.get("recovered") is None, f"Sound control leaked recovered payload: {ctrl} -> {res}"


@pytest.mark.tier4
@pytest.mark.r1
@pytest.mark.r2
def test_t4_s4_diffusion_cliff_and_post_quantum_boundary_study() -> None:
    """T4-S4: Sweep R1/block round cliffs and PQ hardness boundaries."""
    cmod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T4-S4")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T4-S4")
    b_sz = int(getattr(cmod, "BLOCK_SIZE", getattr(cmod, "BLOCK_BYTES", 16)))
    k_sz = int(getattr(cmod, "KEY_SIZE", getattr(cmod, "KEY_BYTES", 32)))
    key = _det_bytes("s4_key", k_sz)
    full_r = int(cmod.DEFAULT_FULL_ROUNDS)

    low_samples = [cmod.encrypt_block(b"\x00" * b_sz, key, rounds=1) for _ in range(512)]
    high_samples = [cmod.encrypt_block(_det_bytes(f"s4_{i}", b_sz), key, rounds=full_r) for i in range(512)]

    v_low = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, low_samples, alphabet_size=256, label="s4_r1_1rd")
    v_high = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, high_samples, alphabet_size=256, label="s4_r1_full")
    assert pick(v_low, "action", "status", "verdict") == "DECIDE_SIGNAL"
    assert pick(v_high, "action", "status", "verdict") == "ABSTAIN_INSUFFICIENT_EVIDENCE"

    pq_toy = bmod.evaluate_post_quantum_hardness("LWE", {"n": 4, "m": 12, "q": 97, "noise_bound": 1})
    pq_kem = bmod.evaluate_post_quantum_hardness("ML-KEM", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2})
    pq_dsa = bmod.evaluate_post_quantum_hardness("ML-DSA", {"n": 256, "k": 5, "m": 1280, "q": 8380417, "sigma": 2.0})
    assert str(pick(pq_toy, "status", "verdict", "action")).startswith("VULNERABLE_")
    assert str(pick(pq_kem, "status", "verdict", "action")) in {"REFUSED_HARD_INSTANCE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}
    assert str(pick(pq_dsa, "status", "verdict", "action")) in {"REFUSED_HARD_INSTANCE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}


@pytest.mark.tier4
@pytest.mark.r3
def test_t4_s5_end_to_end_artifact_pipeline_and_visual_qa(tmp_path: Path) -> None:
    """T4-S5: Evidence JSONs -> 5 Dark Plates -> Deck -> Slide Renders -> Visual QA."""
    vis_script = require_expansion_artifact(
        REPO_ROOT / "scripts" / "render_cryptanalysis_expansion_visuals.py", milestone="M4", req_id="T4-S5"
    )
    deck_script = require_expansion_artifact(
        REPO_ROOT / "scripts" / "build_cryptanalysis_deck.py", milestone="M4", req_id="T4-S5"
    )
    ws, env = make_isolated_workspace(tmp_path)
    shutil.copy2(vis_script, ws / "scripts" / vis_script.name)
    shutil.copy2(deck_script, ws / "scripts" / deck_script.name)
    shutil.rmtree(ws / "evidence" / "kloster-cryptanalysis-expansion" / "figures", ignore_errors=True)

    p1 = subprocess.run(
        [PYTHON_BIN, str(ws / "scripts" / vis_script.name)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert p1.returncode == 0, f"Visual script failed:\n{p1.stdout}\n{p1.stderr}"

    figs = sorted((ws / "evidence" / "kloster-cryptanalysis-expansion" / "figures").glob("*.png"))
    assert len(figs) == 5
    for fig in figs:
        verify_png_plate_stats(fig)

    (ws / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx").unlink(missing_ok=True)
    shutil.rmtree(ws / "evidence" / "kloster-cryptanalysis-expansion" / "slide_renders", ignore_errors=True)
    p2 = subprocess.run(
        [PYTHON_BIN, str(ws / "scripts" / deck_script.name)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert p2.returncode == 0, f"Deck script failed:\n{p2.stdout}\n{p2.stderr}"

    pptx = ws / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx"
    assert pptx.is_file()
    info = inspect_pptx_layout_and_assets(pptx)
    assert info["slide_count"] >= 6
    assert len(set(info["image_hashes"])) >= 5
    assert not info["boilerplate_hits"]
    assert not info["out_of_bounds"]
    assert not info["severe_overlaps"]
    for loc, txt in extract_pptx_text_and_notes(pptx):
        assert_no_em_dashes(txt, label=f"s5:{loc}")

    renders = sorted((ws / "evidence" / "kloster-cryptanalysis-expansion" / "slide_renders").glob("slide_*.png"))
    assert len(renders) == info["slide_count"]
    for rp in renders:
        with Image.open(rp) as img:
            assert max(ImageStat.Stat(img.convert("RGB")).stddev) > 5.0


@pytest.mark.tier4
@pytest.mark.static
@pytest.mark.baseline
@pytest.mark.r4
def test_t4_s6_clean_room_offline_isolation_and_protected_state(tmp_path: Path) -> None:
    """T4-S6: Isolated HOME/ZOE_STATE_DIR CLI run, blocked network, zero protected-state mutation."""
    zoe_before = snapshot_protected_zoe_home()

    ws, env = make_isolated_workspace(tmp_path)
    ring4_src = REPO_ROOT / "scripts" / "verify_nsa_ring4_crack_arsenal.py"
    ring4_dst = ws / "scripts" / ring4_src.name
    shutil.copy2(ring4_src, ring4_dst)
    (ws / "evidence" / "kloster-cryptanalysis").unlink()
    shutil.copytree(BASELINE_EVIDENCE_DIR, ws / "evidence" / "kloster-cryptanalysis")
    (ws / "components").unlink()
    (ws / "components").mkdir(parents=True)

    proc = subprocess.run(
        [PYTHON_BIN, str(ring4_dst)],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, f"Isolated Ring 4 CLI failed:\n{proc.stdout}\n{proc.stderr}"

    with pytest.raises(RuntimeError, match="OFFLINE_GUARD"):
        socket.create_connection(("8.8.8.8", 443), timeout=0.5)

    with pytest.raises(PermissionError, match="PROTECTED_PATH_GUARD"):
        open(PROTECTED_ZOE_HOME / "e2e_probe.txt", "w", encoding="utf-8")
    with pytest.raises(PermissionError, match="PROTECTED_PATH_GUARD"):
        open(PROTECTED_MONOREPO_DIR / "e2e_probe.txt", "w", encoding="utf-8")

    assert snapshot_protected_zoe_home() == zoe_before
    assert_no_protected_path_references()


@pytest.mark.tier4
@pytest.mark.static
@pytest.mark.r4
def test_t4_s7_full_r4_epistemic_hygiene_and_git_provenance() -> None:
    """T4-S7: Full scan of expansion files, docs, JSONs, PPTX, PNG metadata, and git commits."""
    if not allow_pending_mode():
        for rel in EXPANSION_PLANNED_PATHS:
            require_expansion_artifact(REPO_ROOT / rel, milestone="M4", req_id="T4-S7")

    for path in iter_expansion_files(REPO_ROOT):
        if path.suffix.lower() in {".py", ".md", ".json", ".ini", ".txt"}:
            txt = path.read_text(encoding="utf-8")
            assert_no_em_dashes(txt, label=str(path.relative_to(REPO_ROOT)))
            hits = find_hygiene_violations(txt, strict_file_scheme=True)
            assert not hits, f"Hygiene violation in {path.relative_to(REPO_ROOT)}: {hits}"
        elif path.suffix.lower() == ".pptx":
            for loc, txt in extract_pptx_text_and_notes(path):
                assert_no_em_dashes(txt, label=f"{path.name}:{loc}")
                assert not find_hygiene_violations(txt, strict_file_scheme=True)
        elif path.suffix.lower() == ".png":
            for k, v in extract_png_text_metadata(path).items():
                assert_no_em_dashes(v, label=f"{path.name}[{k}]")
                assert not find_hygiene_violations(v, strict_file_scheme=True)

    for jp in discover_expansion_evidence_jsons():
        data = json.loads(jp.read_text(encoding="utf-8"))
        verify_canonical_evidence_sha256(data)
        verify_expansion_constitution(data, require_experimental_flags=("experimental" in jp.name.lower()))

    for c in scan_new_git_commits(REPO_ROOT):
        assert c["author"] == EXPECTED_GIT_AUTHOR
        assert_no_em_dashes(c["message"], label=f"commit {c['sha']}")


@pytest.mark.tier4
@pytest.mark.static
@pytest.mark.r4
def test_t4_s8_tamper_detection_negative_scenario(tmp_path: Path) -> None:
    """T4-S8: Inject bad SHA-256, synthetic U+2014, and unbreakable_claim=True into temp copies."""
    from pptx import Presentation

    # (a) 1-bit payload modification without updating evidence_sha256
    src_jsons = discover_expansion_evidence_jsons()
    base_json = src_jsons[0] if src_jsons else (BASELINE_EVIDENCE_DIR / "nsa-ring4-crack-arsenal-report.json")
    payload = json.loads(base_json.read_text(encoding="utf-8"))
    verify_canonical_evidence_sha256(payload)
    tampered_sha = dict(payload)
    tampered_sha["all_verified"] = not bool(payload.get("all_verified"))
    with pytest.raises(AssertionError, match="evidence_sha256 mismatch"):
        verify_canonical_evidence_sha256(tampered_sha)

    # (b) Synthetic U+2014 injected into temp .pptx and temp markdown
    bad_pptx = tmp_path / "tampered_deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Tampered Slide " + chr(0x2014) + " Test"
    prs.save(str(bad_pptx))
    extracted = "\n".join(txt for _, txt in extract_pptx_text_and_notes(bad_pptx))
    assert find_em_dash_positions(extracted), "Expected U+2014 detector to catch tampered .pptx text"
    with pytest.raises(AssertionError, match="U\\+2014"):
        assert_no_em_dashes(extracted, label="tampered_deck.pptx")

    # (c) False constitutional claim unbreakable_claim=True
    tampered_const = {
        "constitution": {
            "cloud_tokens_used": 0,
            "external_actions": 0,
            "sentience_claimed": False,
            "offline_and_100pct_legal": True,
            "negative_controls_verified": True,
            "theorem13_stopping_integrated": True,
            "experimental_only": True,
            "production_ready": False,
            "independent_peer_review": False,
            "unbreakable_claim": True,
        }
    }
    with pytest.raises(AssertionError, match="unbreakable_claim"):
        verify_expansion_constitution(tampered_const, require_experimental_flags=True)
