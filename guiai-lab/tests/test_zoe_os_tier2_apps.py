"""End-to-end tests for the 6 Wave 2+ Tier-2 Standalone Apps (+ Helen's Ideas) in Zoe-GEM OS."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from guiai.gem import gemos_view
from guiai.gem.zoe_gem_os import (
    ALGORITHM_FIELD_GUIDE,
    CNIDARIAN_TAXA,
    CONSERVED_MOTIFS,
    INSTRUMENT_SPECS,
    REBOOK_GLOSSARY,
    REBOOK_PARTS,
    build_ble_help_beacon_packet,
    calming_nook_activity,
    child_plain_language_card,
    convert_safe_units,
    execute_os_unit,
    is_discreet_safety_trigger,
    list_os_units,
    lookup_algorithm_guide,
    navigate_rebook_curriculum,
    post_incident_preservation_checklist,
    route_regional_helplines,
    run_os_self_check,
    step_nightride_state,
    survey_cnidarian_motifs,
    synthesize_instrument_patch,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_TIER2_UNITS = {
    "SAFE.APP": "eliza",
    "INSTRUM.APP": "lumen",
    "NITRIDE.APP": "tosi",
    "REBOOK.APP": "sage",
    "ALGOGUID.APP": "tetra",
    "CNIDARIA.APP": "flora",
}


def test_tier2_manifest_registration_and_sister_mapping() -> None:
    tier2 = list_os_units(repo_root=REPO_ROOT, tier="tier2_standalone")
    assert len(tier2) == 6
    got = {u.unit_id: u.sister for u in tier2}
    assert got == EXPECTED_TIER2_UNITS
    assert all(u.kind == "app" and u.source_components == () for u in tier2)


def test_safe_app_helens_ideas_helplines_checklist_child_and_ble_beacon() -> None:
    assert convert_safe_units(100.0, "c", "f")["converted"] == 212.0
    assert convert_safe_units(10.0, "km", "mi")["converted"] == pytest.approx(6.213712, rel=1e-5)
    for trig in ("911", "991", "119", "9.11", "0.911", "9.99"):
        assert is_discreet_safety_trigger(trig) is True
    assert is_discreet_safety_trigger("42.5") is False

    us = route_regional_helplines("US", "EN")
    eu = route_regional_helplines("EU", "FR")
    uk = route_regional_helplines("UK", "EN")
    au = route_regional_helplines("AU", "EN")
    assert us["contacts"]["emergency_number"] == "911"
    assert eu["contacts"]["emergency_number"] == "112"
    assert "116 111" in eu["contacts"]["child_helpline"]
    assert uk["contacts"]["emergency_number"] == "999"
    assert "55" in uk["contacts"]["silent_solution"]
    assert au["contacts"]["emergency_number"] == "000"
    assert eu["clinical_action_authorized"] is False

    checklist = post_incident_preservation_checklist("EU")
    assert checklist["clinical_action_authorized"] is False
    assert checklist["cure_claim"] is False
    assert any("paper bag" in step for step in checklist["steps"])

    child = child_plain_language_card("UK")
    assert child["clinical_action_authorized"] is False
    assert any("NOT in trouble" in line for line in child["reassurance_lines"])

    nook = calming_nook_activity("story", seed=2)
    assert "Haeckel" in nook["natural_aesthetics_prompt"]
    assert isinstance(nook["gentle_math_puzzle"]["answer"], int)

    b1 = build_ble_help_beacon_packet("ephemeral-key-a", slot_15min=1)
    b2 = build_ble_help_beacon_packet("ephemeral-key-a", slot_15min=2)
    assert b1["packet_bytes_len"] == 22
    assert len(bytes.fromhex(b1["packet_hex"])) == 22
    assert b1["ephemeral_tag_hex"] != b2["ephemeral_tag_hex"]
    assert b1["starts_strictly_off"] is True
    assert b1["advertising_active"] is False
    assert b1["external_actions"] == 0

    out = execute_os_unit("SAFE.APP", payload={"region": "UK", "language": "EN"}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "eliza"
    assert out["clinical_action_authorized"] is False
    assert out["external_actions"] == 0
    assert out["result"]["helplines"]["contacts"]["emergency_number"] == "999"


def test_instrum_app_eight_generative_instruments_deterministic() -> None:
    assert len(INSTRUMENT_SPECS) == 8
    for spec in INSTRUMENT_SPECS:
        p1 = synthesize_instrument_patch(spec["id"], energy=0.7, harmonic_density=0.6)
        p2 = synthesize_instrument_patch(spec["id"], energy=0.7, harmonic_density=0.6)
        assert p1 == p2
        assert len(p1["partials"]) == 6
        assert len(p1["waveform_preview_16"]) == 16
        assert all(-1.0 <= s <= 1.0 for s in p1["waveform_preview_16"])

    with pytest.raises(ValueError, match="unknown instrument_id"):
        synthesize_instrument_patch("nonexistent_synth")

    out = execute_os_unit("INSTRUM.APP", payload={"instrument_id": "karplus_strong_harp"}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "lumen"
    assert out["result"]["instrument_count"] == 8
    assert out["result"]["active_patch"]["instrument"] == "karplus_strong_harp"


def test_nitride_app_wireframe_horizon_and_6d_oklab_eq() -> None:
    state = step_nightride_state(speed=0.8, bank_deg=12.0, eq_6d=(0.7, 0.6, 0.8, 0.5, 0.5, 0.9))
    assert state["flight_control_authorized"] is False
    assert state["wireframe_segment_count"] >= 5
    for hex_col in state["oklab_palette"].values():
        assert hex_col.startswith("#") and len(hex_col) == 7

    out = execute_os_unit("NITRIDE.APP", payload={"bank_deg": -6.0}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "tosi"
    assert out["flight_control_authorized"] is False


def test_rebook_app_curriculum_and_glossary_navigator() -> None:
    assert len(REBOOK_PARTS) == 5
    assert sum(len(p["chapters"]) for p in REBOOK_PARTS) == 17
    assert {".rodata", "plt", "w^x", "semantic_sweep", "carving", "cwe-908"} <= set(REBOOK_GLOSSARY)

    nav = navigate_rebook_curriculum("taint")
    assert nav["vendor_agnostic"] is True
    assert nav["defensive_only"] is True
    assert any("Taint" in ch for ch in nav["matched_chapters"])

    out = execute_os_unit("REBOOK.APP", payload={"query": "rodata"}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "sage"
    assert ".rodata" in out["result"]["curriculum"]["matched_glossary"]


def test_algoguid_app_complexity_and_invariants() -> None:
    assert len(ALGORITHM_FIELD_GUIDE) == 8
    dijkstra = lookup_algorithm_guide("dijkstra", n_estimate=2048)
    assert dijkstra["selected"]["id"] == "dijkstra_shortest_path"
    assert "log" in dijkstra["selected"]["time"].lower()
    assert dijkstra["estimated_characteristic_ops"] > 2048

    out = execute_os_unit("ALGOGUID.APP", payload={"query": "kmp", "n_estimate": 512}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "tetra"
    assert out["result"]["guide"]["selected"]["id"] == "kmp_prefix_automaton"


def test_cnidaria_app_apoptosis_regeneration_motifs_and_nonclinical_locks() -> None:
    assert set(CNIDARIAN_TAXA) == {"hydractinia", "hydra", "nematostella"}
    assert set(CONSERVED_MOTIFS) == {"Bcl-2", "Caspase", "Wnt"}

    for taxon in ("hydractinia", "hydra", "nematostella"):
        res = survey_cnidarian_motifs(taxon=taxon)
        assert res["detected_count"] == 3
        assert res["motifs_detected"] == {"Bcl-2": True, "Caspase": True, "Wnt": True}
        assert res["cure_claim"] is False
        assert res["clinical_action_authorized"] is False

    with pytest.raises(ValueError, match="unknown cnidarian taxon"):
        survey_cnidarian_motifs(taxon="unknown_jelly")

    out = execute_os_unit("CNIDARIA.APP", payload={"taxon": "hydra"}, repo_root=REPO_ROOT)
    assert out["ok"] is True
    assert out["sister"] == "flora"
    assert out["cure_claim"] is False
    assert out["clinical_action_authorized"] is False
    assert out["result"]["survey"]["taxon"]["scientific_name"] == "Hydra vulgaris"


def test_all_6_tier2_apps_pass_in_os_self_check_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    self_check = run_os_self_check(REPO_ROOT)
    assert self_check["ok"] is True
    assert self_check["units_passed"] == 40
    assert self_check["tier2_units"] == 6
    passed_ids = {r["unit_id"] for r in self_check["results"] if r["ok"]}
    assert set(EXPECTED_TIER2_UNITS) <= passed_ids

    for unit_id in EXPECTED_TIER2_UNITS:
        assert gemos_view.main(["run", unit_id, "--json"]) == 0
        parsed = json.loads(capsys.readouterr().out)
        assert parsed["ok"] is True
        assert parsed["unit_id"] == unit_id
        assert parsed["external_actions"] == 0
        assert parsed["clinical_action_authorized"] is False
