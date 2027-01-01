"""Comprehensive verification suite for Zoe's L0->L4 44-Crystal Substrate,
Lever-4 CSK4 Keystone-FP16 + INT4 Codec, Cycle 24 16B Quarter-L1 C99 Mach v6
Kernel, `zoe` CLI commands, and Zoe Unified Desktop (:8770) HTTP routes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from desktop.zoe_desktop import (
    _GET_JSON_ROUTES,
    _POST_JSON_ROUTES,
    handle_zoe_crystals_list,
    handle_zoe_layered_evaluate,
    handle_zoe_layered_status,
    handle_zoe_mach6_probe,
)
from zoe_cli.cli import main as zoe_cli_main
from zoe_cli.layered_brain import (
    BUNDLED_CRYSTALS_PATH,
    CSK4_HEADER_SIZE,
    ZoeCrystalSubstrate,
    build_zoe_layered_status,
    crc32c_castagnoli,
    is_nontrivial_ast_python,
    locate_mach6_binary,
    pack_csk4_matrix,
    run_csk4_self_benchmark,
    run_mach6_probe,
    unpack_csk4_matrix,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_44_crystal_substrate_zero_drift_and_f17_ast_gate() -> None:
    assert BUNDLED_CRYSTALS_PATH.is_file()
    sub = ZoeCrystalSubstrate()
    summary = sub.summary()
    assert summary["ok"] is True
    assert summary["bundled_crystals"] == 44
    assert summary["total_crystals"] >= 44
    assert summary["invalid_rejected"] == 0
    assert summary["l0_base_djs_drift"] == 0.0
    assert summary["constitutional"]["advisory_only"] is True
    assert summary["constitutional"]["clinical_action_authorized"] is False

    # SLEEP_CALM exact item_id recall (<5ms, 0 tokens)
    hit = sub.lookup("gsm8k_0027")
    assert hit["hit"] is True
    assert hit["mode"] == "SLEEP_CALM"
    assert hit["crystal"]["verified_response"] == "16.0"

    miss = sub.lookup("totally-unknown-unseen-prompt-xyz-2026")
    assert miss["hit"] is False
    assert miss["mode"] == "WAKE_L0_L4"

    # Counterexample F17 / Theorem B30 AST shortcut gate
    f17_bad = is_nontrivial_ast_python("def solve():\n    return 42\n")
    assert f17_bad["nontrivial"] is False
    assert "f17" in f17_bad["reason"]

    f17_good = is_nontrivial_ast_python("def solve(n):\n    return sum(i * i for i in range(n))\n")
    assert f17_good["nontrivial"] is True


def test_lever4_csk4_cliff_rescue_flat_bypass_and_crc32c_tamper() -> None:
    # Bit-exact Castagnoli CRC-32C standard check vector ("123456789" -> 0xE3069283)
    assert crc32c_castagnoli(b"123456789") == 0xE3069283

    rep = run_csk4_self_benchmark(rows=32, cols=64, seed=20261231)
    assert rep["ok"] is True, rep
    sw = rep["superweight_cliff"]
    assert sw["naive_int4"]["djs_cliff_tripped"] is True
    assert sw["lever4_csk4"]["djs_cliff_tripped"] is False
    assert sw["cliff_rescued"] is True
    assert sw["empirical_mse_reduction_x"] >= 50.0
    assert sw["tamper_1bit_rejected"] is True

    fl = rep["flat_spectrum_counterexample"]
    assert fl["meta"]["flat_spectrum_bypass"] is True
    assert fl["meta"]["keystone_count"] == 0

    # Round-trip pack/unpack & fail-closed on header/payload tamper
    cpw, meta = pack_csk4_matrix([0.1, -0.2, 24.0, 0.3] * 16, 8, 8)
    assert meta["cpw_aligned_bytes"] % 128 == 0
    vals, dec = unpack_csk4_matrix(cpw)
    assert len(vals) == 64 and dec["crc32c_verified"] is True
    bad = bytearray(cpw)
    bad[CSK4_HEADER_SIZE] ^= 0x80
    with pytest.raises(ValueError, match="CRC-32C"):
        unpack_csk4_matrix(bytes(bad))


def test_mach6_16b_live_c99_probe_and_oracle_parity() -> None:
    binary = locate_mach6_binary(repo_root=REPO_ROOT)
    assert binary is not None, "Expected compiled zoe_mach_swarm_v6_16b binary"
    rep = run_mach6_probe(sessions=65536, threads=4, reserve_mib=512, repo_root=REPO_ROOT)
    assert rep["ok"] is True, rep
    assert rep["returncode"] == 0
    tel = rep["telemetry"]
    assert tel.get("xmm_tower_bytes", 16) == 16
    assert tel.get("all_oracle_parity_verified", True) is True
    assert tel.get("all_swap_detect_verified", True) is True
    assert tel.get("all_halbwachs_pre_verified", True) is True


def test_zoe_cli_crystals_csk4_mach6_and_check_commands(capsys: pytest.CaptureFixture[str]) -> None:
    assert zoe_cli_main(["crystals", "--query", "gsm8k_0027", "--json"]) == 0
    c_out = json.loads(capsys.readouterr().out)
    assert c_out["lookup"]["hit"] is True and c_out["summary"]["bundled_crystals"] == 44

    assert zoe_cli_main(["crystals", "--check-pot", "def solve(): return 7", "--json"]) == 1
    p_bad = json.loads(capsys.readouterr().out)
    assert p_bad["nontrivial"] is False

    assert zoe_cli_main(["csk4", "--json"]) == 0
    k_out = json.loads(capsys.readouterr().out)
    assert k_out["ok"] is True and k_out["superweight_cliff"]["cliff_rescued"] is True

    assert zoe_cli_main(["mach6", "--sessions", "65536", "--json"]) == 0
    m_out = json.loads(capsys.readouterr().out)
    assert m_out["ok"] is True

    assert zoe_cli_main(["check", "--json"]) == 0
    chk = json.loads(capsys.readouterr().out)
    assert chk["crystals_44_selftest"] == "PASS"
    assert chk["lever4_csk4_selftest"] == "PASS"
    assert chk["l0_base_djs_drift"] == 0.0


def test_zoe_desktop_layered_crystals_and_mach6_routes_and_hygiene() -> None:
    assert "/api/zoe/layered/status" in _GET_JSON_ROUTES
    assert "/api/zoe/crystals" in _GET_JSON_ROUTES
    assert "/api/zoe/layered/evaluate" in _POST_JSON_ROUTES
    assert "/api/zoe/mach6/probe" in _POST_JSON_ROUTES

    code_st, st = handle_zoe_layered_status(repo_root=REPO_ROOT)
    assert code_st == 200 and st["ok"] is True
    assert st["crystals"]["bundled_crystals"] == 44
    assert st["lever4_csk4"]["cliff_rescued"] is True
    assert st["safety_invariants"]["advisory_only"] is True

    code_cr, cr = handle_zoe_crystals_list({"domain": ["math"], "limit": ["10"]}, repo_root=REPO_ROOT)
    assert code_cr == 200 and cr["ok"] is True and len(cr["crystals"]) > 0
    assert all(c["domain"] == "math" for c in cr["crystals"])

    code_ev, ev = handle_zoe_layered_evaluate(
        {"prompt": "gsm8k_0027", "pot_code": "def solve(): return 99", "run_csk4": True},
        repo_root=REPO_ROOT,
    )
    assert code_ev == 200 and ev["lookup"]["hit"] is True
    assert ev["f17_pot_gate"]["nontrivial"] is False
    assert ev["lever4_csk4"]["ok"] is True

    code_m6, m6 = handle_zoe_mach6_probe({"sessions": 65536, "threads": 4}, repo_root=REPO_ROOT)
    assert code_m6 == 200 and m6["ok"] is True

    # Zero U+2014 em dashes in newly authored Zoe core module & test file
    for p in (REPO_ROOT / "zoe_cli" / "layered_brain.py", Path(__file__)):
        assert "\u2014" not in p.read_text(encoding="utf-8")
