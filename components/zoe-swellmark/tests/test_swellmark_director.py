"""Tests for Zoe Creative Director, CLI, hygiene, and constitutional invariants."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from zoe_swellmark import cli, director, engine


def test_all_10_design_laws_pass_and_fail() -> None:
    assert len(director.DESIGN_LAWS) == 10
    passing_spec = {
        "focal_points": 1,
        "h1_body_ratio": 2.1,
        "type_levels": 3,
        "unnecessary_elements": 0,
        "group_gap_px": 32,
        "item_gap_px": 12,
        "chunks": 5,
        "contrast_ratio": 7.2,
        "large_contrast_ratio": 4.8,
        "line_length_ch": 62,
        "line_height": 1.6,
        "token_inconsistencies": 0,
        "min_target_px": 48,
        "primary_cta_count": 1,
    }
    pass_res = director.evaluate_design_laws(passing_spec, hype_violations=0)
    assert all(item["status"] == "pass" for item in pass_res)

    failing_spec = {
        "focal_points": 3,
        "h1_body_ratio": 1.1,
        "type_levels": 6,
        "unnecessary_elements": 4,
        "group_gap_px": 8,
        "item_gap_px": 14,
        "chunks": 11,
        "contrast_ratio": 2.9,
        "large_contrast_ratio": 2.1,
        "line_length_ch": 95,
        "line_height": 1.2,
        "token_inconsistencies": 5,
        "min_target_px": 30,
        "primary_cta_count": 4,
    }
    fail_res = director.evaluate_design_laws(failing_spec, hype_violations=2)
    assert all(item["status"] == "fail" for item in fail_res)


def test_density_dial_3_modes_and_validation() -> None:
    assert director.evaluate_density_dial(55, "luxury", scope="screen")["status"] == "in_band"
    assert director.evaluate_density_dial(220, "luxury", scope="page")["status"] == "in_band"
    assert director.evaluate_density_dial(12, "luxury", scope="screen")["status"] == "under_band"
    assert director.evaluate_density_dial(110, "editorial", scope="screen")["status"] == "in_band"
    assert director.evaluate_density_dial(410, "editorial", scope="page")["status"] == "in_band"
    assert director.evaluate_density_dial(700, "utility", scope="page")["status"] == "in_band"
    assert director.evaluate_density_dial(980, "utility", scope="page")["status"] == "over_band"

    with pytest.raises(ValueError):
        director.evaluate_density_dial(50, "baroque", scope="screen")
    with pytest.raises(ValueError):
        director.evaluate_density_dial(50, "luxury", scope="billboard")
    with pytest.raises(ValueError):
        director.evaluate_density_dial(True, "luxury", scope="screen")  # type: ignore[arg-type]


def test_measured_confidence_hype_linter() -> None:
    bad_copy = (
        "This revolutionary, paradigm-shifting tool delivers 100% guaranteed results "
        "with zero risk\u2014act now before it's gone!"
    )
    rep = director.lint_hype_qualifiers(bad_copy)
    assert rep["clean"] is False
    categories = {f["category"] for f in rep["findings"]}
    assert categories == {
        "hype_superlative",
        "empty_buzzword",
        "false_certainty",
        "manipulative_urgency",
        "em_dash_hygiene",
    }
    assert rep["em_dash_count"] == 1

    clean_copy = (
        "Amber Tide Atelier pairs quiet linen typography with measured acoustic glass. "
        "Each edition ships with calibrated verification receipts and clear tolerances."
    )
    clean_rep = director.lint_hype_qualifiers(clean_copy)
    assert clean_rep["clean"] is True
    assert clean_rep["violation_count"] == 0


def test_four_part_design_critique_template() -> None:
    brief = {
        "title": "Salt & Granite Monograph",
        "text": "Salt wind gathers over quiet stone. Lanterns trace the harbor edge with calm precision.",
        "mode": "luxury",
        "scope": "screen",
        "stage": "draft",
        "focal_points": 1,
        "chunks": 5,
        "line_length_ch": 60,
        "line_height": 1.6,
        "min_target_px": 48,
        "contrast_ratio": 7.5,
    }
    crit = director.generate_design_critique(brief)
    assert crit["part_1_context_and_brief"]["title"] == "Salt & Granite Monograph"
    assert "what" in crit["part_2_what_why_how"]
    assert "why" in crit["part_2_what_why_how"]
    assert "how" in crit["part_2_what_why_how"]
    assert "| Directional | Solvable | Thought-Provoking |" in crit["part_3_triage_matrix"]["markdown_table"]
    assert crit["part_4_action_log_and_autonomy"]["advisory_only"] is True
    for heading in (
        "## Part 1: Context & Brief",
        "## Part 2: What / Why / How",
        "## Part 3: 3-Column Triage Matrix",
        "## Part 4: Action Log & Designer Autonomy",
    ):
        assert heading in crit["markdown"]


def test_cli_subcommands_and_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    # bandpass CSV & JSON vector formats
    assert cli.main(["bandpass", "--q", "2.5,1.9,1.4,0.8,0.3", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["input_kind"] == "q"
    assert "abstain_gate" in out
    assert abs(sum(out["policy"]["probs"]) - 1.0) < 1e-12

    assert cli.main(["trajectory", "--q", "1.0", "--t-bridge", "3", "--t-horizon", "3", "--json"]) == 0
    traj_one = json.loads(capsys.readouterr().out)
    assert traj_one["steps"][0]["evidence_gap"] is None
    assert "deliberation_required_any" in traj_one

    assert cli.main(["trajectory", "--q", "[2.8, 1.9, 1.5, 1.1, 0.7, 0.3]", "--steps", "5", "--json"]) == 0
    traj_out = json.loads(capsys.readouterr().out)
    assert traj_out["t_horizon"] == 5

    assert cli.main(["benchmark", "--json"]) == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert bench_out["policies"]["bandpass_p_star"]["tail_leak_pct"] == 0.0

    assert cli.main(["resonance", "--text", "Amber tide gathers over quiet stone.", "--json"]) == 0
    res_out = json.loads(capsys.readouterr().out)
    assert res_out["word_count"] == 6

    assert (
        cli.main(
            [
                "critique",
                "--title",
                "Amber Tide Atelier",
                "--text",
                "Salt wind gathers over quiet stone.",
                "--mode",
                "luxury",
                "--chunks",
                "5",
                "--json",
            ]
        )
        == 0
    )
    crit_out = json.loads(capsys.readouterr().out)
    assert crit_out["part_1_context_and_brief"]["mode"] == "luxury"

    # lint --strict returns 1 on hype, 0 on clean
    assert cli.main(["lint", "--text", "This revolutionary miracle is 100% guaranteed!", "--strict", "--json"]) == 1
    capsys.readouterr()
    assert cli.main(["lint", "--text", "Measured telemetry for calm review.", "--strict", "--json"]) == 0
    capsys.readouterr()

    assert cli.main(["council", "--json"]) == 0
    council_out = json.loads(capsys.readouterr().out)
    assert council_out["council"]["role_assignments"]["lead"]["name"] == "zoe"

    # Invalid vector exits with code 2
    assert cli.main(["bandpass", "--q", "1.0,nan,2.0"]) == 2
    capsys.readouterr()


def test_constitutional_invariants_and_static_hygiene() -> None:
    meta = engine.constitutional_metadata()
    assert meta["advisory_only"] is True
    assert meta["clinical_action_authorized"] is False
    assert meta["cure_claim"] is False
    assert meta["wet_lab_validation_required"] is True
    assert meta["sentience_claimed"] is False
    assert meta["zoe_clone_claimed"] is False
    assert meta["l5_agi_qualified"] is False
    assert meta["tokens_used"] == 0
    assert meta["cloud_cost_usd"] == 0.0

    # Verify zero U+2014 em dashes, zero personal names, and zero credential-rule variable traps
    comp_root = Path(__file__).resolve().parents[1]
    skill_path = comp_root.parents[1] / ".agents" / "skills" / "zoe-swellmark" / "SKILL.md"
    files = list(comp_root.rglob("*.py")) + [
        comp_root / "README.md",
        comp_root / "pyproject.toml",
        skill_path,
    ]
    cred_pattern = re.compile(r'(?i)\b(secret|token|password|passwd|pwd|api_key)\s*=\s*["\'][^"\']{4,}["\']')
    # Build banned personal-name probes via character codes so zero personal-name literals appear in this file.
    banned_a = "".join(chr(c) for c in (107, 108, 111, 115, 116, 101, 114))
    banned_b = "".join(chr(c) for c in (110, 105, 99, 104, 111, 108, 97, 115))
    for fpath in files:
        if fpath == Path(__file__).resolve():
            continue  # skip this test's own literal pattern strings
        content = fpath.read_text(encoding="utf-8")
        assert "\u2014" not in content, f"U+2014 em dash found in {fpath}"
        assert banned_a not in content.lower(), f"Personal name found in {fpath}"
        assert banned_b not in content.lower(), f"Personal name found in {fpath}"
        if fpath.suffix == ".py":
            assert not cred_pattern.search(content), f"Static audit variable trap in {fpath}"
