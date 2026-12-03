"""Gate 2 adversarial challenger regression tests (100% offline).

Covers:
1. Cache & CNSA 2.0 SHA-384 Merkle tamper resistance (single-byte mutations on copies of data/).
2. Paywall, host allowlist, redirect handler, and constitutional hygiene fuzzing.
3. Engineering transfer module boundary conditions and paired negative-control enforcement.
"""

from __future__ import annotations

import copy
import json
import math
import shutil
import socket
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from zoe_university_odyssey.cache import (
    CacheVerificationError,
    load_verified_snapshot,
    verify_cache,
)
from zoe_university_odyssey.constants import (
    MANIFEST_FILENAME,
    SNAPSHOT_FILENAME,
)
from zoe_university_odyssey.harvester import (
    DisallowedApiHostError,
    _StrictApiRedirectHandler,
    validate_api_request_url,
)
from zoe_university_odyssey.schemas import (
    HarvestSnapshot,
    SchemaValidationError,
    validate_record,
)
from zoe_university_odyssey.transfer_modules import (
    _auxetic_poisson_ratio,
    _kloster_a_tau,
    _theorem15_consensus,
    run_caltech_bioinspired_metacog_transfer,
    run_frontier_tactile_vision_transfer,
    run_harvard_soft_continuum_transfer,
    run_mit_4d_auxetic_transfer,
    run_stanford_opensim_musculoskeletal_transfer,
)

_PACKAGE_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Network access attempted during offline challenger test")

    monkeypatch.setattr(socket, "create_connection", _deny)
    monkeypatch.setattr(urllib.request, "urlopen", _deny)


# ---------------------------------------------------------------------------
# 1. Cache & Merkle Tamper Resistance
# ---------------------------------------------------------------------------


def _copy_real_data_dir(tmp_path: Path, name: str = "data_copy") -> Path:
    dst = tmp_path / name
    shutil.copytree(_PACKAGE_DATA_DIR, dst)
    return dst


@pytest.mark.parametrize("target_file", [SNAPSHOT_FILENAME, MANIFEST_FILENAME])
def test_single_byte_mutation_in_real_cache_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    target_file: str,
) -> None:
    _block_network(monkeypatch)
    data_copy = _copy_real_data_dir(tmp_path)
    assert verify_cache(data_copy, raise_on_error=True).ok is True

    victim = data_copy / target_file
    raw = bytearray(victim.read_bytes())
    # Flip a single ASCII byte inside the JSON payload (preserving or altering text by 1 byte)
    mid = len(raw) // 2
    raw[mid] = ord("X") if raw[mid] != ord("X") else ord("Y")
    victim.write_bytes(bytes(raw))

    res = verify_cache(data_copy, raise_on_error=False)
    assert res.ok is False
    assert res.status == "TAMPER_DETECTED"
    assert res.errors

    with pytest.raises(CacheVerificationError):
        load_verified_snapshot(data_copy)


def test_single_byte_append_and_merkle_root_mutation_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _block_network(monkeypatch)

    # Case A: trailing single-byte whitespace append to verified_snapshot.json
    copy_a = _copy_real_data_dir(tmp_path, "copy_append")
    snap_path = copy_a / SNAPSHOT_FILENAME
    snap_path.write_bytes(snap_path.read_bytes() + b" ")
    res_a = verify_cache(copy_a, raise_on_error=False)
    assert res_a.ok is False
    assert res_a.status == "TAMPER_DETECTED"
    assert res_a.merkle_match is False

    # Case B: single-hex-nibble flip in manifest merkle_root_sha384
    copy_b = _copy_real_data_dir(tmp_path, "copy_merkle")
    mani_path = copy_b / MANIFEST_FILENAME
    mani_obj = json.loads(mani_path.read_text(encoding="utf-8"))
    orig_root = mani_obj["merkle_root_sha384"]
    flipped_char = "0" if orig_root[0] != "0" else "1"
    mani_obj["merkle_root_sha384"] = flipped_char + orig_root[1:]
    mani_path.write_text(json.dumps(mani_obj, indent=2), encoding="utf-8")

    res_b = verify_cache(copy_b, raise_on_error=False)
    assert res_b.ok is False
    assert res_b.status == "TAMPER_DETECTED"
    assert res_b.merkle_match is False


def test_manifest_path_traversal_rejected_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _block_network(monkeypatch)
    data_copy = _copy_real_data_dir(tmp_path, "copy_traversal")
    mani_path = data_copy / MANIFEST_FILENAME
    mani_obj = json.loads(mani_path.read_text(encoding="utf-8"))
    mani_obj["files"][0]["path"] = "../outside.json"
    mani_path.write_text(json.dumps(mani_obj, indent=2), encoding="utf-8")

    res = verify_cache(data_copy, raise_on_error=False)
    assert res.ok is False
    assert res.status == "TAMPER_DETECTED"
    assert any("unsafe path" in err.lower() for err in res.errors)


# ---------------------------------------------------------------------------
# 2. Paywall / Allowlist / Constitutional Fuzzing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_api_url",
    [
        "http://export.arxiv.org/api/query?id_list=2303.09555",
        "HTTP://api.openalex.org/works?filter=is_oa:true",
        "ftp://export.arxiv.org/api/query",
        "https://user:pass@export.arxiv.org/api/query?id_list=2303.09555",
        "https://export.arxiv.org@evil.example.org/api/query",
        "https://export.arxiv.org%40evil.example.org/api/query",
        "https://export.arxiv.org.evil.example.org/api/query",
        "https://evil.example.org/redirect?url=https://export.arxiv.org/api/query",
        "https://api.openalex.org/works?redirect=https://sci-hub.se/10.1000/1",
        "https://api.crossref.org/works/10.1000/libgen-mirror",
        "https://api.github.com/repos/org/bypass-paywall",
        "https://api.github.com/repos/org/annas-archive-dump",
        "",
        "   ",
    ],
)
def test_validate_api_request_url_fuzz_blocks_all_bypasses(bad_api_url: str) -> None:
    with pytest.raises(DisallowedApiHostError):
        validate_api_request_url(bad_api_url)


def test_strict_redirect_handler_blocks_off_allowlist_and_downgrade() -> None:
    handler = _StrictApiRedirectHandler()
    orig_req = urllib.request.Request("https://api.openalex.org/works")
    for evil_redirect in (
        "http://api.openalex.org/works",
        "https://evil.example.org/payload",
        "https://export.arxiv.org@evil.example.org/api/query",
        "https://api.crossref.org/works/10.1000/sci-hub",
        "https://api.github.com/repos/foo/bypass",
    ):
        with pytest.raises(DisallowedApiHostError):
            handler.redirect_request(orig_req, None, 302, "Found", {}, evil_redirect)


@pytest.mark.parametrize(
    "field_updates",
    [
        {"url": "http://arxiv.org/abs/2401.00001"},
        {"query_url": "http://api.github.com/repos/synth-mit/drake-fixture"},
        {"url": "https://api.github.com@evil.example.org/synth-mit/drake-fixture"},
        {"query_url": "https://api.github.com@evil.example.org/repos/synth-mit/drake-fixture"},
        {"url": "https://evil.example.org/redirect?to=https://github.com/synth-mit/drake-fixture", "query_url": "https://evil.example.org/redirect?to=https://api.github.com/repos/a/b"},
        {"url": "https://sci-hub.se/10.1000/test"},
        {"url": "https://libgen.rs/book/index.php"},
        {"url": "https://example.org/paywall-bypass"},
        {"license_id": "bypass-license"},
        {"is_open_access": False},
        {"metadata_only": False},
        {"title": "Valid Title \u2014 With Em Dash"},
        {"lab_or_center": "MIT \u2014 CSAIL"},
        {"authors_or_org": ("Zoe" + " AI",)},
        {"title": "Zoe" + " AI Research Platform"},
        {"title": "zoe" + "-ai Embodied Agent"},
        {"title": "AI" + " for Zoe Robotics"},
        {"extracted_parameters": {"nested_url": "http://insecure.example.org/data"}},
        {"extracted_parameters": {"nested_mirror": "https://sci-hub.st/10.1000/x"}},
        {"extracted_parameters": {"note": "Powered by " + "Zoe" + " AI"}},
        {"extracted_parameters": {"Zoe" + " AI key": 1.0}},
        {"extracted_parameters": {"dash": "a\u2014b"}},
    ],
)
def test_validate_record_fuzz_rejects_paywall_url_and_constitutional_violations(
    synthetic_records,
    field_updates: dict[str, Any],
) -> None:
    base = synthetic_records[0]
    mutated = replace(base, **copy.deepcopy(field_updates))
    with pytest.raises(SchemaValidationError):
        validate_record(mutated)


# ---------------------------------------------------------------------------
# 3. Transfer Module Boundary & Negative Controls
# ---------------------------------------------------------------------------


def test_caltech_low_snr_and_sub_tau_force_deterministic_abstain(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)

    # Direct boundary checks on Kloster A_tau(p) and Theorem 15 consensus
    below_tau = _kloster_a_tau(0.5799, tau=0.58)
    at_tau = _kloster_a_tau(0.58, tau=0.58)
    assert below_tau["abstain"] is True
    assert at_tau["abstain"] is False
    assert _kloster_a_tau(-0.5, tau=0.58)["abstain"] is True
    assert _kloster_a_tau(1.5, tau=0.58)["p"] == 1.0

    # Divergent 3-chair consensus yields C_K < 0.58 and exact Brier decomposition residual ~ 0
    div = _theorem15_consensus([0.0, 0.5, 1.0])
    assert div["C_K"] < 0.58
    assert div["brier_decomposition_residual"] < 1e-12
    assert _kloster_a_tau(div["C_K"], tau=0.58)["abstain"] is True

    # Nominal snapshot check: SNR < 4.0 and C_K < 0.58 in abstention_curve always ABSTAIN with 0 actions
    baseline_res = run_caltech_bioinspired_metacog_transfer(synthetic_snapshot, {})
    for point in baseline_res["abstention_curve"]:
        assert point["external_actions"] == 0
        if point["snr"] < 4.0 or point["C_K"] < 0.58:
            assert point["decision"] == "ABSTAIN"

    # Extreme snr_min=15.0: all SNR points (< 15.0) must ABSTAIN with 0 external actions and fail nominal gate
    extreme_recs = []
    for rec in synthetic_snapshot.records:
        if rec.institution_group == "caltech":
            params = dict(rec.extracted_parameters)
            params["snr_min"] = 15.0
            extreme_recs.append(replace(rec, extracted_parameters=params))
        else:
            extreme_recs.append(rec)
    extreme_snap = replace(synthetic_snapshot, records=tuple(extreme_recs))

    ext_res = run_caltech_bioinspired_metacog_transfer(extreme_snap, {})
    assert all(pt["decision"] == "ABSTAIN" for pt in ext_res["abstention_curve"])
    assert all(pt["external_actions"] == 0 for pt in ext_res["abstention_curve"])
    assert ext_res["parameters"]["external_actions"] == 0
    assert ext_res["passed"] is False


def test_frontier_sub_threshold_chatter_suppression_and_threshold_boundary(
    monkeypatch: pytest.MonkeyPatch,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    res = run_frontier_tactile_vision_transfer(synthetic_snapshot, {})
    assert res["passed"] is True
    assert res["negative_control"]["passed"] is True
    assert res["negative_control"]["spurious_alerts"] == 0

    # Verify sub-threshold chatter (< 0.35 after hazard exit) never triggers alert_active
    exited_indices = [
        row["step"]
        for row in res["timeline"]
        if row["step"] >= 8 and row["s_t"] <= 0.35
    ]
    assert exited_indices
    for row in res["timeline"]:
        if row["step"] >= 10 and row["s_t"] < 0.35:
            assert row["alert_active"] is False

    # Boundary: if enter_threshold > peak s_t (0.99), alert never enters -> negative control fails closed
    high_thresh_recs = []
    for rec in synthetic_snapshot.records:
        if rec.institution_group == "global_frontier":
            params = dict(rec.extracted_parameters)
            params["enter_threshold"] = 0.99
            high_thresh_recs.append(replace(rec, extracted_parameters=params))
        else:
            high_thresh_recs.append(rec)
    high_snap = replace(synthetic_snapshot, records=tuple(high_thresh_recs))
    high_res = run_frontier_tactile_vision_transfer(high_snap, {})
    assert high_res["negative_control"]["passed"] is False
    assert high_res["passed"] is False


def test_mit_isotropic_positive_poisson_negative_control_and_clamping(
    monkeypatch: pytest.MonkeyPatch,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    # Positive cell angle gives positive Poisson ratio (non-auxetic)
    assert _auxetic_poisson_ratio(math.radians(20.0)) > 0.0
    assert _auxetic_poisson_ratio(math.radians(-20.0)) < 0.0

    # Injecting positive isotropic nu=+0.45 in snapshot metadata must not poison auxetic baseline
    pos_recs = []
    for rec in synthetic_snapshot.records:
        if rec.institution_group == "mit":
            params = dict(rec.extracted_parameters)
            params["poisson_ratio"] = 0.45
            params["auxetic_poisson_min"] = 0.45
            pos_recs.append(replace(rec, extracted_parameters=params))
        else:
            pos_recs.append(rec)
    pos_snap = replace(synthetic_snapshot, records=tuple(pos_recs))
    res = run_mit_4d_auxetic_transfer(pos_snap, {})
    assert res["parameters"]["baseline_nu"] < 0.0
    assert res["parameters"]["mit_nu_min_bound"] == -0.2
    assert res["negative_control"]["control_nu"] == 0.45
    assert res["negative_control"]["control_radial_gain"] <= 0.0
    assert res["negative_control"]["passed"] is True


def test_stanford_rigid_cylinder_negative_control_and_flexion_bounds(
    monkeypatch: pytest.MonkeyPatch,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    for extreme_flex in (30.0, 180.0):
        recs = []
        for rec in synthetic_snapshot.records:
            if rec.institution_group == "stanford":
                params = dict(rec.extracted_parameters)
                params["flexion_max_deg"] = extreme_flex
                recs.append(replace(rec, extracted_parameters=params))
            else:
                recs.append(rec)
        res = run_stanford_opensim_musculoskeletal_transfer(
            replace(synthetic_snapshot, records=tuple(recs)), {}
        )
        assert 90.0 <= res["parameters"]["flexion_max_deg"] <= 135.0
        assert res["parameters"]["max_volume_error"] < 1e-12
        assert res["negative_control"]["rigid_max_volume_violation"] > 0.15
        assert res["negative_control"]["passed"] is True
        assert res["passed"] is True


def test_harvard_tight_contact_bound_detects_negative_control_failure(
    monkeypatch: pytest.MonkeyPatch,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    # Tightening max_contact_n below safe_contact_force_n (e.g. 0.5 N) must fail closed
    recs = []
    for rec in synthetic_snapshot.records:
        if rec.institution_group == "harvard":
            params = dict(rec.extracted_parameters)
            params["max_contact_n"] = 0.5
            recs.append(replace(rec, extracted_parameters=params))
        else:
            recs.append(rec)
    res = run_harvard_soft_continuum_transfer(
        replace(synthetic_snapshot, records=tuple(recs)), {}
    )
    assert res["negative_control"]["passed"] is False
    assert res["passed"] is False
