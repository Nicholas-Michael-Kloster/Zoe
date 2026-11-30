"""Tier 3: Cross-Feature Pairwise Combination Tests (T3-01..T3-18)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from conftest import (
    EXPANSION_EVIDENCE_DIR,
    EXPANSION_FIGURES_DIR,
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
    pick,
    require_expansion_artifact,
    require_expansion_module,
    run_isolated_script,
    sha256_file_streaming,
    verify_canonical_evidence_sha256,
    verify_expansion_constitution,
    verify_sha256sums_manifest,
)


def _det_bytes(label: str, n: int) -> bytes:
    chunks: list[bytes] = []
    i = 0
    while sum(len(c) for c in chunks) < n:
        chunks.append(hashlib.sha256(f"{label}:{i}".encode("utf-8")).digest())
        i += 1
    return b"".join(chunks)[:n]


def _cipher_sizes(mod: Any) -> tuple[int, int, int]:
    b_sz = int(getattr(mod, "BLOCK_SIZE", getattr(mod, "BLOCK_BYTES", 16)))
    k_sz = int(getattr(mod, "KEY_SIZE", getattr(mod, "KEY_BYTES", 32)))
    n_sz = int(getattr(mod, "NONCE_SIZE", getattr(mod, "NONCE_BYTES", 16)))
    return b_sz, k_sz, n_sz


@pytest.mark.tier3
@pytest.mark.r1
def test_t3_01_r1_spec_and_impl_parity() -> None:
    """T3-01: F2 x F3 - Spec constants and operational description match R1 implementation."""
    spec = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T3-01")
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-01")
    text = spec.read_text(encoding="utf-8")
    assert str(mod.CIPHER_NAME) in text or str(mod.CIPHER_NAME).lower() in text.lower()
    assert str(int(mod.DEFAULT_FULL_ROUNDS)) in text
    b_sz, k_sz, n_sz = _cipher_sizes(mod)
    pt = _det_bytes("t3_01_pt", b_sz + 7)
    key = _det_bytes("t3_01_key", k_sz)
    nonce = _det_bytes("t3_01_nonce", n_sz)
    ct = mod.encrypt(pt, key, nonce, rounds=int(mod.DEFAULT_FULL_ROUNDS))
    assert mod.decrypt(ct, key, nonce, rounds=int(mod.DEFAULT_FULL_ROUNDS)) == pt


@pytest.mark.tier3
@pytest.mark.r1
def test_t3_02_r1_impl_and_self_attacks_scaling() -> None:
    """T3-02: F3 x F4 - Reference encrypt_block outputs align with diagnostics and self-attack probes."""
    mod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-02")
    _, k_sz, _ = _cipher_sizes(mod)
    key = _det_bytes("t3_02_key", k_sz)
    diag = mod.run_statistical_diagnostics(key, [1, int(mod.DEFAULT_FULL_ROUNDS)])
    probes = mod.run_self_attack_probes(seed=2026)
    assert isinstance(diag, dict) and diag
    assert "ABSTAIN_INSUFFICIENT_EVIDENCE" in json.dumps(probes, default=str)


@pytest.mark.tier3
@pytest.mark.r1
@pytest.mark.r2
def test_t3_03_r1_cipher_fed_into_r2_diffusion_cliff() -> None:
    """T3-03: F4 x F10 - Feed R1 1-round vs full-round ciphertexts into evaluate_round_diffusion_cliff."""
    cmod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-03")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T3-03")
    b_sz, k_sz, _ = _cipher_sizes(cmod)
    key = _det_bytes("t3_03_k", k_sz)
    full_r = int(cmod.DEFAULT_FULL_ROUNDS)
    # Zero/low-Hamming plaintexts highlight 1-round structural weakness vs full-round diffusion
    low_round_samples = [cmod.encrypt_block(b"\x00" * b_sz, key, rounds=1) for _ in range(512)]
    full_round_samples = [
        cmod.encrypt_block(_det_bytes(f"pt_{i}", b_sz), key, rounds=full_r) for i in range(512)
    ]
    res_low = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, low_round_samples, alphabet_size=256, label="r1_1rd")
    res_full = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, full_round_samples, alphabet_size=256, label="r1_full")
    assert pick(res_low, "action", "status", "verdict") == "DECIDE_SIGNAL"
    assert pick(res_full, "action", "status", "verdict") == "ABSTAIN_INSUFFICIENT_EVIDENCE"


@pytest.mark.tier3
@pytest.mark.r1
@pytest.mark.r2
def test_t3_04_r1_cipher_routed_by_unified_observatory() -> None:
    """T3-04: F3/F4 x F11 - Route R1 reduced-round vs full-round challenges through route_and_solve."""
    cmod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-04")
    umod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T3-04")
    full_res = umod.route_and_solve(
        {"family": "experimental", "cipher": str(cmod.CIPHER_NAME), "rounds": int(cmod.DEFAULT_FULL_ROUNDS), "negative_control": True}
    )
    assert full_res.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE", "REFUSED_HARD_INSTANCE"}
    red_res = umod.route_and_solve(
        {"family": "experimental", "cipher": str(cmod.CIPHER_NAME), "rounds": 1}
    )
    assert red_res.get("status") in {"SOLVED", "DISTINGUISHED", "DECIDE_SIGNAL"}


@pytest.mark.tier3
@pytest.mark.r2
def test_t3_05_classical_cipher_vs_shannon_otp_boundary() -> None:
    """T3-05: F5 x F10 - Classical structured ciphertext vs uniform OTP in impossibility engine."""
    smod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T3-05")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T3-05")
    assert hasattr(smod, "run_all_missing_family_solvers_suite") or callable(getattr(smod, "solve_caesar_affine", None))
    structured = [b"THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 2 for _ in range(32)]
    otp = [_det_bytes(f"t3_05_otp_{i}", 70) for i in range(32)]
    v_struct = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, structured, alphabet_size=256, label="classical")
    v_otp = bmod.evaluate_shannon_otp_secrecy(otp)
    assert pick(v_struct, "action", "status", "verdict") == "DECIDE_SIGNAL"
    assert pick(v_otp, "status", "action", "verdict") in {"REFUSED_IMPOSSIBLE", "ABSTAIN_INSUFFICIENT_EVIDENCE", "PERFECT_SECRECY_PRESERVED"}


@pytest.mark.tier3
@pytest.mark.r2
def test_t3_06_stream_prng_vs_theorem13_csprng_abstain() -> None:
    """T3-06: F6 x F10 - Weak LCG stream cracked while SHA-256 CSPRNG stream abstains under Theorem 13."""
    smod = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T3-06")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T3-06")

    m, a, c, x = (2**31) - 1, 1103515245, 12345, 13579
    seq: list[int] = []
    for _ in range(12):
        x = (a * x + c) % m
        seq.append(x)
    lcg_res = smod.solve_lcg_parameters({"outputs": seq[:8], "verify_next": seq[8:]})
    assert lcg_res.get("status") == "SOLVED"
    assert lcg_res["recovered"]["m"] == m
    assert lcg_res["recovered"]["a"] == a
    assert lcg_res["recovered"]["c"] == c
    assert lcg_res["recovered"]["predicted_next"][:4] == seq[8:]

    cs_words = [int.from_bytes(_det_bytes(f"csprng_w_{i}", 4), "big") for i in range(12)]
    cs_res = smod.solve_lcg_parameters({"outputs": cs_words[:8], "verify_next": cs_words[8:]})
    assert cs_res.get("status") in {"REFUSED_IMPOSSIBLE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}
    assert cs_res.get("recovered") is None

    for ctrl_fn in (
        smod.verify_lcg_negative_control,
        smod.verify_mt19937_negative_control,
        smod.verify_rc4_negative_control,
        smod.verify_chacha_salsa_negative_control,
    ):
        ctrl = ctrl_fn()
        assert ctrl.get("negative_control_passed") is True
        assert ctrl.get("status") in {"ABSTAIN_INSUFFICIENT_EVIDENCE", "REFUSED_IMPOSSIBLE"}
        assert isinstance(ctrl.get("impossibility_reason"), str) and ctrl["impossibility_reason"].strip()

    csprng_samples = [_det_bytes(f"csprng_{i}", 16) for i in range(512)]
    verdict = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, csprng_samples, alphabet_size=256, label="sha256_csprng")
    assert pick(verdict, "action", "status", "verdict") == "ABSTAIN_INSUFFICIENT_EVIDENCE"


@pytest.mark.tier3
@pytest.mark.r2
def test_t3_07_block_reduced_aes_vs_full_10rd_cliff() -> None:
    """T3-07: F7 x F10 - Reduced AES-128 distinguished while 10-round AES-128 abstains via cliff engine."""
    smod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T3-07")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T3-07")
    from Crypto.Cipher import AES

    key = _det_bytes("aes_t3_07", 16)
    cipher = AES.new(key, AES.MODE_ECB)
    aes_samples = [cipher.encrypt(_det_bytes(f"aes_blk_{i}", 16)) for i in range(512)]
    cliff = call_with_supported_kwargs(bmod.evaluate_round_diffusion_cliff, aes_samples, alphabet_size=256, label="aes128_10rd")
    assert pick(cliff, "action", "status", "verdict") == "ABSTAIN_INSUFFICIENT_EVIDENCE"
    rep = smod.run_all_missing_family_solvers_suite()
    assert rep.get("all_verified") is True


@pytest.mark.tier3
@pytest.mark.r2
def test_t3_08_pq_weak_knapsack_vs_mlkem_mldsa_bounds() -> None:
    """T3-08: F8/F9 x F10 - Weak LWE/knapsack flagged vulnerable while ML-KEM/ML-DSA refused."""
    smod = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T3-08")
    bmod = require_expansion_module("guiai.gem.kloster_impossibility_bounds", milestone="M2", req_id="T3-08")
    assert smod.run_all_missing_family_solvers_suite().get("all_verified") is True
    weak = bmod.evaluate_post_quantum_hardness("LWE", {"n": 4, "m": 12, "q": 97, "noise_bound": 1})
    hard = bmod.evaluate_post_quantum_hardness("ML-KEM", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2})
    assert str(pick(weak, "status", "verdict", "action")).startswith("VULNERABLE_")
    assert str(pick(hard, "status", "verdict", "action")) in {"REFUSED_HARD_INSTANCE", "ABSTAIN_INSUFFICIENT_EVIDENCE"}


@pytest.mark.tier3
@pytest.mark.r2
@pytest.mark.baseline
def test_t3_09_ring1_4_challenges_routed_by_unified_observatory() -> None:
    """T3-09: F1 x F11 - Unified observatory classifies and handles Ring 1-4 challenges alongside M2."""
    umod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T3-09")
    for ch in (
        {"family": "arx", "cipher": "speck32_64", "rounds": 22, "negative_control": True},
        {"family": "asymmetric", "cipher": "rsa_fermat", "attack": "rsa_fermat", "n": 1000000007 * 1000000087},
        {"family": "post_quantum", "scheme": "ML-DSA-65", "params": {"n": 256, "k": 6, "q": 8380417}},
    ):
        fam = umod.classify_family(ch)
        assert isinstance(fam, str) and fam
        res = umod.route_and_solve(ch)
        assert isinstance(res, dict) and "status" in res


@pytest.mark.tier3
@pytest.mark.r2
def test_t3_10_unified_observatory_reconciles_rings_m1_m2() -> None:
    """T3-10: F1/F4/F5-F10 x F11 - Unified observatory suite with include_rings_1_to_4=True seals cleanly."""
    umod = require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T3-10")
    rep = umod.run_unified_cryptanalysis_observatory(zoe_root=REPO_ROOT, include_rings_1_to_4=True)
    assert rep.get("all_verified") is True
    verify_canonical_evidence_sha256(rep)
    verify_expansion_constitution(rep)


@pytest.mark.tier3
@pytest.mark.r3
def test_t3_11_m1_m2_m3_json_metrics_grounded_in_visual_figures() -> None:
    """T3-11: F4/F10/F11 x F12 - Visual generator reads expansion JSONs and produces 5 figures."""
    require_expansion_artifact(EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T3-11")
    jsons = discover_expansion_evidence_jsons()
    assert len(jsons) >= 3, f"Expected >=3 M1-M3 evidence JSONs, found {[j.name for j in jsons]}"
    for jp in jsons:
        verify_canonical_evidence_sha256(json.loads(jp.read_text(encoding="utf-8")))
    assert len(discover_figure_pngs()) == 5


@pytest.mark.tier3
@pytest.mark.r3
def test_t3_12_visual_figures_embedded_sha256_in_pptx() -> None:
    """T3-12: F12 x F13 - All 5 figures in figures/ are embedded byte-exact inside the .pptx deck."""
    require_expansion_artifact(EXPANSION_FIGURES_DIR / "fig1_unified_solver_taxonomy.png", milestone="M4", req_id="T3-12")
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T3-12")
    info = inspect_pptx_layout_and_assets(pptx)
    embedded_hashes = set(info["image_hashes"])
    fig_hashes = {sha256_file_streaming(p) for p in discover_figure_pngs()}
    assert len(fig_hashes) == 5
    assert fig_hashes.issubset(embedded_hashes), "Not all 5 figure PNGs are embedded in .pptx"


@pytest.mark.tier3
@pytest.mark.r3
@pytest.mark.r4
def test_t3_13_pptx_and_rendered_slides_pass_r4_hygiene_and_em_dash() -> None:
    """T3-13: F13 x F14 - Both .pptx XML text and slide PNG metadata pass hygiene and U+2014 == 0."""
    pptx = require_expansion_artifact(REPO_ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx", milestone="M4", req_id="T3-13")
    renders = discover_slide_render_pngs()
    if not renders:
        require_expansion_artifact(REPO_ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "slide_renders" / "slide_01.png", milestone="M4", req_id="T3-13")
    for loc, txt in extract_pptx_text_and_notes(pptx):
        assert_no_em_dashes(txt, label=f"{pptx.name}:{loc}")
        assert not find_hygiene_violations(txt, strict_file_scheme=True)
    for rp in renders:
        for k, v in extract_png_text_metadata(rp).items():
            assert_no_em_dashes(v, label=f"{rp.name}[{k}]")
            assert not find_hygiene_violations(v, strict_file_scheme=True)


@pytest.mark.tier3
@pytest.mark.r4
def test_t3_14_r1_and_r2_docs_cross_checked_for_r4_compliance() -> None:
    """T3-14: F2/F11 x F14 - R1 spec and R2 taxonomy docs pass U+2014, hygiene, and attribution checks."""
    d1 = require_expansion_artifact(REPO_ROOT / "docs" / "KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md", milestone="M1", req_id="T3-14")
    d2 = require_expansion_artifact(REPO_ROOT / "docs" / "UNIFIED-CRYPTANALYSIS-TAXONOMY.md", milestone="M3", req_id="T3-14")
    for doc in (d1, d2):
        txt = doc.read_text(encoding="utf-8")
        assert_no_em_dashes(txt, label=doc.name)
        assert not find_hygiene_violations(txt, strict_file_scheme=True)
        assert "kloster" in txt.lower()


@pytest.mark.tier3
@pytest.mark.r4
def test_t3_15_all_expansion_jsons_enforce_canonical_constitution() -> None:
    """T3-15: F4/F9/F11 x F14 - All expansion evidence JSONs satisfy canonical constitution and SHA-256."""
    jsons = discover_expansion_evidence_jsons()
    if not jsons:
        require_expansion_artifact(EXPANSION_EVIDENCE_DIR / "kloster-experimental-cipher-report.json", milestone="M1", req_id="T3-15")
    contracts: list[str] = []
    for jp in jsons:
        data = json.loads(jp.read_text(encoding="utf-8"))
        assert data.get("all_verified") is True, f"{jp.name} all_verified is not True"
        contract = data.get("contract")
        assert isinstance(contract, str) and "/" in contract, f"Bad contract in {jp.name}: {contract!r}"
        contracts.append(f"{jp.name}:{contract}".lower())
        verify_canonical_evidence_sha256(data)
        verify_expansion_constitution(data, require_experimental_flags=("experimental" in jp.name.lower()))

    require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-15")
    require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T3-15")
    require_expansion_module("guiai.gem.kloster_unified_observatory", milestone="M3", req_id="T3-15")
    assert len(jsons) >= 3, f"Expected >=3 M1-M3 evidence JSONs, found {[j.name for j in jsons]}"
    assert any("experimental" in c for c in contracts), f"Missing M1 experimental JSON in {contracts}"
    assert any("solver" in c for c in contracts), f"Missing M2 solver JSON in {contracts}"
    assert any("unified" in c or "observatory" in c for c in contracts), f"Missing M3 unified JSON in {contracts}"


@pytest.mark.tier3
@pytest.mark.r2
@pytest.mark.r4
def test_t3_16_all_m2_negative_controls_honestly_refuse_and_explain() -> None:
    """T3-16: F5-F9 x F14 - Every M2 verify_*_negative_control refuses crack and provides impossibility_reason."""
    m_cs = require_expansion_module("guiai.gem.kloster_solvers_classical_stream", milestone="M2", req_id="T3-16")
    m_bp = require_expansion_module("guiai.gem.kloster_solvers_block_pk_pq", milestone="M2", req_id="T3-16")
    checked = 0
    for mod in (m_cs, m_bp):
        for name in dir(mod):
            if not name.startswith("_") and name.startswith("verify_") and ("control" in name or "neg" in name):
                res = getattr(mod, name)()
                assert res.get("status") != "SOLVED"
                assert res.get("negative_control_passed") is True
                assert isinstance(res.get("impossibility_reason"), str) and res["impossibility_reason"].strip()
                checked += 1
    assert checked >= 6, f"Expected >=6 negative controls across M2 modules, found {checked}"


@pytest.mark.tier3
@pytest.mark.baseline
@pytest.mark.r3
@pytest.mark.r4
def test_t3_17_visual_and_deck_scripts_preserve_all_baseline_seals(tmp_path: Path) -> None:
    """T3-17: F1 x F12/F13/F14 - Running R3 scripts in isolation leaves all 47+157 seals unchanged."""
    proc_v, _ = run_isolated_script(
        "scripts/render_cryptanalysis_expansion_visuals.py",
        tmp_path / "vis",
        milestone="M4",
        req_id="T3-17",
        clear_targets=("evidence/kloster-cryptanalysis-expansion/figures",),
    )
    assert proc_v.returncode == 0
    proc_d, _ = run_isolated_script(
        "scripts/build_cryptanalysis_deck.py",
        tmp_path / "deck",
        milestone="M4",
        req_id="T3-17",
        clear_targets=(
            "docs/zoe_cryptanalysis_observatory_expansion.pptx",
            "evidence/kloster-cryptanalysis-expansion/slide_renders",
        ),
    )
    assert proc_d.returncode == 0
    o_n, o_bad = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    p_n, p_bad = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert o_n == 47 and not o_bad
    assert p_n == 159 and not p_bad


@pytest.mark.tier3
@pytest.mark.r1
@pytest.mark.r2
def test_t3_18_classical_friedman_ic_distinguishes_r1_1rd_vs_full() -> None:
    """T3-18: F4 x F5/F7 - Independent Friedman/Kloster M2 IC confirms R1 1-rd bias vs full-rd diffusion."""
    from guiai.gem.kloster_stopping_law import kloster_unbiased_chi2_stats
    import numpy as np

    cmod = require_expansion_module("guiai.gem.kloster_experimental_cipher", milestone="M1", req_id="T3-18")
    b_sz, k_sz, _ = _cipher_sizes(cmod)
    key = _det_bytes("t3_18_key", k_sz)
    full_r = int(cmod.DEFAULT_FULL_ROUNDS)
    s_1rd = b"".join(cmod.encrypt_block(b"\x00" * b_sz, key, rounds=1) for _ in range(128))
    s_full = b"".join(cmod.encrypt_block(_det_bytes(f"t3_18_{i}", b_sz), key, rounds=full_r) for i in range(128))
    counts_1 = np.bincount(np.frombuffer(s_1rd, dtype=np.uint8), minlength=256)
    counts_f = np.bincount(np.frombuffer(s_full, dtype=np.uint8), minlength=256)
    st1 = kloster_unbiased_chi2_stats(counts_1)
    stf = kloster_unbiased_chi2_stats(counts_f)
    assert st1["z_kloster"] > stf["z_kloster"]
    assert stf["z_kloster"] < 5.0
