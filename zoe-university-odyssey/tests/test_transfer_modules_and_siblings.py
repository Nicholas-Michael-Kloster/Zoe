"""Offline tests for the 5 university-to-Zoe engineering transfer modules and sibling handling."""

from __future__ import annotations

import math
import socket
import urllib.request
from pathlib import Path

import pytest

from zoe_university_odyssey.constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID
from zoe_university_odyssey.provenance import assert_clean_text_hygiene, verify_payload_seal
from zoe_university_odyssey.schemas import HarvestSnapshot
from zoe_university_odyssey.siblings import default_repo_root, inspect_all_siblings
from zoe_university_odyssey.transfer_modules import (
    run_all_transfers,
    run_caltech_bioinspired_metacog_transfer,
    run_frontier_tactile_vision_transfer,
    run_harvard_soft_continuum_transfer,
    run_mit_4d_auxetic_transfer,
    run_stanford_opensim_musculoskeletal_transfer,
)


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*args, **kwargs):
        raise AssertionError("Network access attempted during offline transfer test")

    monkeypatch.setattr(socket, "create_connection", _deny)
    monkeypatch.setattr(urllib.request, "urlopen", _deny)


def test_five_transfer_modules_and_negative_controls(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    siblings = inspect_all_siblings(repo_root=tmp_path)

    mit = run_mit_4d_auxetic_transfer(synthetic_snapshot, siblings)
    assert mit["passed"] is True
    assert mit["negative_control"]["passed"] is True
    assert mit["parameters"]["transferred_nu_at_phi_0_7"] < 0.0
    assert mit["negative_control"]["auxetic_radial_gain"] > 0.0
    assert mit["negative_control"]["control_radial_gain"] <= 0.0
    assert len(mit["sweep"]) == 9

    stan = run_stanford_opensim_musculoskeletal_transfer(synthetic_snapshot, siblings)
    assert stan["passed"] is True
    assert stan["negative_control"]["passed"] is True
    assert math.isclose(stan["parameters"]["isovolumetric_v_ratio"], 1.0, abs_tol=1e-12)
    assert stan["negative_control"]["rigid_max_volume_violation"] > 0.15

    harv = run_harvard_soft_continuum_transfer(synthetic_snapshot, siblings)
    assert harv["passed"] is True
    assert harv["negative_control"]["passed"] is True
    assert harv["parameters"]["safe_contact_force_n"] < harv["parameters"]["gentle_touch_max_n"]
    assert harv["parameters"]["rigid_touch_force_n"] > harv["parameters"]["gentle_touch_max_n"]
    assert harv["cephalopod_sibling_present"] is False
    assert harv["cephalopod_sibling_status"] == "not_present_in_repo"
    assert harv["cephalopod_continuum_adapter"]["fabricated_files_created"] is False

    cal = run_caltech_bioinspired_metacog_transfer(synthetic_snapshot, siblings)
    assert cal["passed"] is True
    assert cal["negative_control"]["passed"] is True
    assert cal["negative_control"]["fault_decision"] == "ABSTAIN"
    assert cal["negative_control"]["external_actions"] == 0
    assert cal["parameters"]["nominal_brier_residual"] < 1e-12

    front = run_frontier_tactile_vision_transfer(synthetic_snapshot, siblings)
    assert front["passed"] is True
    assert front["negative_control"]["passed"] is True
    assert front["negative_control"]["spurious_alerts"] == 0


def test_cephalopod_sibling_present_and_absent_graceful(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)

    # Case 1: absent
    sibs_absent = inspect_all_siblings(repo_root=tmp_path)
    res_absent = run_harvard_soft_continuum_transfer(synthetic_snapshot, sibs_absent)
    assert res_absent["cephalopod_sibling_present"] is False
    assert res_absent["cephalopod_sibling_status"] == "not_present_in_repo"
    assert not (tmp_path / "zoe-cephalopod-embodiment").exists()

    # Case 2: present in synthetic tmp_path sibling tree
    ceph_dir = tmp_path / "zoe-cephalopod-embodiment" / "src"
    ceph_dir.mkdir(parents=True)
    (ceph_dir / "continuum.py").write_text("PCC_SEGMENTS = 6\n", encoding="utf-8")

    sibs_present = inspect_all_siblings(repo_root=tmp_path)
    res_present = run_harvard_soft_continuum_transfer(synthetic_snapshot, sibs_present)
    assert res_present["cephalopod_sibling_present"] is True
    assert res_present["cephalopod_sibling_status"] == "present"
    assert res_present["cephalopod_continuum_adapter"]["present_on_disk"] is True


def test_run_all_transfers_sealed_report_and_real_siblings_read_only(
    monkeypatch: pytest.MonkeyPatch,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    real_root = default_repo_root()
    report = run_all_transfers(synthetic_snapshot, root_dir=real_root)

    assert report["contract_id"] == CONTRACT_ID
    assert report["constitutional_flags"] == dict(CONSTITUTIONAL_FLAGS)

    ok, errs = verify_payload_seal(report, expected_contract_id=CONTRACT_ID)
    assert ok is True, errs

    assert len(report["design_parameter_table"]) >= 10
    assert all(p["within_bound"] is True for p in report["design_parameter_table"])
    param_by_id = {p["parameter_id"]: p for p in report["design_parameter_table"]}
    assert "oxcam" in param_by_id["neuromorphic_event_sparsity"]["source_record_id"]

    assert len(report["benchmark_comparators"]) == 5
    assert all(b["passed"] is True for b in report["benchmark_comparators"])
    assert all(b["negative_control_passed"] is True for b in report["benchmark_comparators"])

    recs = report["closed_loop_recommendations"]
    assert len(recs) >= 5
    assert all(r["requires_human_review"] is True for r in recs)
    assert all(r["autonomous_action_authorized"] is False for r in recs)

    assert report["summary"]["all_passed"] is True
    assert report["sibling_inventory_summary"]["zoe-morphogenesis"]["present"] is True
    assert report["sibling_inventory_summary"]["zoe-morphogenesis"]["read_only"] is True
    ceph_summary = report["sibling_inventory_summary"]["zoe-cephalopod-embodiment"]
    assert ceph_summary["read_only"] is True
    assert ceph_summary["status"] == (
        "present" if ceph_summary["present"] else "not_present_in_repo"
    )

    assert_clean_text_hygiene(str(report), context="full_odyssey_report")
