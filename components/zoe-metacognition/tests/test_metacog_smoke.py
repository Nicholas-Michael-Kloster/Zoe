"""Smoke tests for zoe-metacognition package exports and constitutional invariants (G-12)."""

from __future__ import annotations

import zoe_metacognition as zm


def test_metacog_exports_and_constitutional_invariants() -> None:
    inv = zm.CONSTITUTIONAL_INVARIANTS
    assert inv["advisory_only"] is True
    assert inv["clinical_action_authorized"] is False
    assert inv["cure_claim"] is False
    assert inv["wet_lab_validation_required"] is True
    assert inv["sentience_claimed"] is False
    assert inv["zoe_clone_claimed"] is False
    assert inv["l5_agi_qualified"] is False


def test_metacog_evaluate_breadth_and_tiny_zoe_witness() -> None:
    breadth = zm.evaluate_breadth({"a": 0.45, "b": 0.30, "c": 0.15, "d": 0.10}, tau=0.10)
    assert breadth["metrics"]["a_tau"] == 3

    witness = zm.evaluate_tiny_zoe_witness([0.70, 0.20, 0.08, 0.02], tau=0.05, tau_max=0.25)
    assert witness["a_min"] == 3
    assert witness["a_max"] == 1
    assert witness["k_band_q15"] == 12453
    assert witness["m2_q15"] == 17588
    assert witness["ins_0x03_response_hex"] == "0003000130A544B49000"
