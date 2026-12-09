"""Automated tests covering P1-B (MCP v2 & stdlib PPTX validator), P2-A (multi-token trajectories),
P2-B (Lean 4 formal proof-certificate export), and the 8-slide Tool-Gaps & Trajectory PowerPoint deck.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = REPO_ROOT / "components" / "zoe-metacognition" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from zoe_metacognition import lean4_export as l4  # noqa: E402
from zoe_metacognition import live_logits as ll  # noqa: E402
from zoe_metacognition import mcp_server as mm  # noqa: E402
from zoe_metacognition import pptx_validator as pv  # noqa: E402


TRAJ_JSON = REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-7eq-report.json"
TRAJ_PNG = REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-scorecard.png"
TRAJ_SCRIPT = REPO_ROOT / "scripts" / "run_multitoken_math_trajectory.py"
DECK_SCRIPT = REPO_ROOT / "scripts" / "build_tool_gaps_trajectory_deck.py"
DECK_PPTX = REPO_ROOT / "docs" / "zoe_metacognition_tool_gaps_and_trajectory.pptx"
MATH_PPTX = REPO_ROOT / "docs" / "zoe_progressive_math_7eq_exploration.pptx"
LEAN_FILE = REPO_ROOT / "research" / "formal-proofs" / "ZoeMetacognition7Eq.lean"


def test_mcp_v2_new_dedicated_tools_roundtrip_and_prefix_limit() -> None:
    prefix = "mcp_zoe-metacognition_meta_"
    for tool in mm.TOOLS:
        assert len(prefix) + len(tool["name"]) <= 64

    r_ls = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "meta_evaluate_layer_state",
                "arguments": {
                    "layer_states": [[1.0, 0.0, 0.0], [0.8, 0.6, 0.0], [0.6, 0.8, 0.0]],
                    "determinism_max_abs_diff": 0.0,
                },
            },
        }
    )
    assert r_ls is not None and r_ls["result"]["isError"] is False
    assert r_ls["result"]["structuredContent"]["determinism_verified"] is True

    r_kp = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "meta_evaluate_k_phi_suite",
                "arguments": {"options": {"a": 0.5, "b": 0.3, "c": 0.2}, "already_probabilities": True},
            },
        }
    )
    assert r_kp is not None and r_kp["result"]["isError"] is False
    assert r_kp["result"]["structuredContent"]["fubini_exact"] is True

    r_px = mm.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {
                "name": "meta_validate_pptx_deck",
                "arguments": {"pptx_path": str(DECK_PPTX), "expected_slides": 8},
            },
        }
    )
    assert r_px is not None and r_px["result"]["isError"] is False
    assert r_px["result"]["structuredContent"]["passed"] is True


def test_stdlib_pptx_validator_on_both_progressive_and_tool_gap_decks() -> None:
    res_math = pv.validate_pptx_deck(MATH_PPTX, expected_slides=12)
    assert res_math["passed"] is True
    assert res_math["em_dash_slides"] == []
    assert res_math["empty_slides"] == []

    res_gaps = pv.validate_pptx_deck(
        DECK_PPTX,
        expected_slides=8,
        required_tokens=["meta_validate_pptx_deck", "ZoeMetacognition7Eq.lean", "TRAJ_T4_P_VS_NP"],
    )
    assert res_gaps["passed"] is True
    assert res_gaps["em_dash_slides"] == []
    assert res_gaps["empty_slides"] == []
    assert res_gaps["missing_constitutional_invariants"] == []


def test_multitoken_trajectory_offline_replay_pure_stdlib() -> None:
    assert TRAJ_JSON.is_file()
    assert TRAJ_PNG.is_file()
    assert TRAJ_SCRIPT.is_file()
    res = ll.replay_trajectory_evidence(TRAJ_JSON)
    assert res["passed"] is True
    assert res["trajectory_count"] == 4
    assert all(c["passed"] for c in res["checks"])

    proc = subprocess.run(
        [sys.executable, str(TRAJ_SCRIPT), "--offline-replay"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    cli_res = json.loads(proc.stdout)
    assert cli_res["passed"] is True

    raw = json.loads(TRAJ_JSON.read_text(encoding="utf-8"))
    by_id = {t["id"]: t for t in raw["trajectories"]}
    assert by_id["TRAJ_T4_P_VS_NP"]["summary"]["open_boundary_all_gated"] is True
    assert by_id["TRAJ_T4_P_VS_NP"]["summary"]["non_answer_steps"] == by_id["TRAJ_T4_P_VS_NP"]["steps_executed"]


def test_lean4_certificate_exported_zero_sorry_zero_em_dashes(tmp_path: Path) -> None:
    assert LEAN_FILE.is_file()
    lean_txt = LEAN_FILE.read_text(encoding="utf-8")
    assert "\u2014" not in lean_txt
    assert "sorry" not in lean_txt
    assert "theorem kloster_layer_cake_fubini" in lean_txt
    assert "theorem partialTraceZ_conserves_trace" in lean_txt
    assert "theorem accessibleVolume_markov_bound" in lean_txt

    tmp_out = tmp_path / "ZoeTest.lean"
    res = l4.export_lean4_certificate(tmp_out, attempt_kernel_check=False)
    assert res["passed"] is True
    assert res["sorry_count"] == 0
    assert res["axiom_count"] == 0
    assert res["theorem_count"] == 17


def test_zero_em_dashes_across_new_p1_p2_files() -> None:
    for p in (TRAJ_JSON, TRAJ_SCRIPT, DECK_SCRIPT, LEAN_FILE, Path(__file__)):
        assert "\u2014" not in p.read_text(encoding="utf-8"), f"U+2014 found in {p}"
