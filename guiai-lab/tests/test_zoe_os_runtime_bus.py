"""Tests for Zoe-GEM OS live 34-unit runtime bus, GUARD.ACC, CANARY.ACC, and os-desk GEM layer."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from guiai.gem import gemos_view
from guiai.gem.geometry import verify as verify_geometry
from guiai.gem.operating_environment import GemOperatingEnvironment
from guiai.gem.zoe_gem_os import (
    DefensiveCanaryEngine,
    analyze_config_drift,
    audit_localhost_service_posture,
    build_unified_os_gem_scene,
    enforce_loopback_host,
    execute_os_unit,
    is_strict_loopback,
    run_os_self_check,
    scan_bundle_secret_hygiene,
    verify_local_model_integrity,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_guard_loopback_boundary_blocks_remote_hosts() -> None:
    assert is_strict_loopback("127.0.0.1") is True
    assert is_strict_loopback("::1") is True
    assert is_strict_loopback("localhost") is True
    assert is_strict_loopback("0.0.0.0") is False
    assert is_strict_loopback("8.8.8.8") is False
    assert is_strict_loopback("example.com") is False

    assert enforce_loopback_host("127.0.0.1") == "127.0.0.1"
    with pytest.raises(ValueError, match="loopback-only"):
        enforce_loopback_host("192.168.1.10")
    with pytest.raises(ValueError, match="loopback-only"):
        enforce_loopback_host("example.org")


def test_local_model_integrity_and_service_posture() -> None:
    good_hash = hashlib.sha256(b"qwen2.5-3b-verified-weights").hexdigest()
    bad_hash = hashlib.sha256(b"tampered").hexdigest()

    ok_res = verify_local_model_integrity("qwen2.5", good_hash, good_hash, "127.0.0.1")
    assert ok_res["ok"] is True
    assert ok_res["issues"] == []

    bad_res = verify_local_model_integrity("qwen2.5", bad_hash, good_hash, "0.0.0.0")
    assert bad_res["ok"] is False
    assert "model_digest_mismatch" in bad_res["issues"]
    assert "non_loopback_model_bind" in bad_res["issues"]

    clean_posture = audit_localhost_service_posture([
        {"name": "zoe-eliza", "bind_host": "127.0.0.1", "auth_enabled": True, "rate_limit_enabled": True}
    ])
    assert clean_posture["ok"] is True
    assert clean_posture["posture_score"] == 100

    risky_posture = audit_localhost_service_posture([
        {
            "name": "vector-db",
            "bind_host": "0.0.0.0",
            "auth_enabled": False,
            "rate_limit_enabled": False,
            "trusts_unverified_proxy_headers": True,
            "exposed_endpoints": ["/actuator/env"],
        }
    ])
    assert risky_posture["ok"] is False
    assert risky_posture["posture_score"] < 30
    codes = {f["code"] for f in risky_posture["findings"]}
    assert {"NON_LOOPBACK_BIND", "AUTH_DISABLED", "UNVERIFIED_PROXY_HEADER_TRUST", "SENSITIVE_ENDPOINT_EXPOSED"} <= codes


def test_secret_hygiene_redacts_matches_never_leaks_raw() -> None:
    synthetic_key = "AKIA" + "0123456789ABCDEF"
    res = scan_bundle_secret_hygiene(f"sample line with {synthetic_key} inside", label="unit-test")
    assert res["clean"] is False
    assert res["hit_count"] == 1
    assert res["raw_secrets_emitted"] is False
    assert synthetic_key not in json.dumps(res)


def test_canary_tripwire_and_config_drift() -> None:
    canary = DefensiveCanaryEngine("test-seed")
    tok = canary.mint_canary("drawer-poetry")
    assert tok.startswith("ZOE-CANARY-")
    assert canary.check_canary_leak("all safe text", [tok])["leaked"] is False
    assert canary.check_canary_leak(f"oops {tok}", [tok])["leaked"] is True

    benign = canary.score_process_injection_indicators([])
    assert benign["verdict"] == "benign"
    high = canary.score_process_injection_indicators(["unbacked_rwx_section", "suspended_create_write_resume"])
    assert high["verdict"] == "high_confidence_alert"

    drift = analyze_config_drift(
        {"auth_enabled": True, "bind_host": "127.0.0.1", "debug_mode": False},
        {"auth_enabled": False, "bind_host": "0.0.0.0", "debug_mode": True},
    )
    assert drift["safe_drift"] is False
    assert drift["regression_count"] == 3


def test_execute_all_40_os_units_live_self_check() -> None:
    report = run_os_self_check(REPO_ROOT)
    assert report["ok"] is True, json.dumps(report["failed_units"], indent=2)
    assert report["units_passed"] == 40
    assert report["units_total"] == 40
    assert report["wave1_2_units"] == 34
    assert report["tier2_units"] == 6
    assert report["failed_units"] == []
    assert report["canary_self_test_ok"] is True
    assert report["external_actions"] == 0
    assert report["sentience_claimed"] is False

    vol = execute_os_unit("VOLUME.SYS", payload={"probs": [0.5, 0.3, 0.2], "tau": 0.1}, repo_root=REPO_ROOT)
    assert vol["ok"] is True
    assert vol["result"]["A_tau"] == 3

    with pytest.raises(ValueError, match="unknown Zoe-GEM OS unit"):
        execute_os_unit("DOES_NOT_EXIST.SYS", repo_root=REPO_ROOT)


def test_unified_os_desk_gem_layer_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    scene, rep = build_unified_os_gem_scene(REPO_ROOT)
    assert rep["ok"] is True
    check = verify_geometry(scene)  # type: ignore[no-untyped-call]
    assert check.passed is True, check.text()

    env = GemOperatingEnvironment(REPO_ROOT)  # type: ignore[no-untyped-call]
    opened = env.open("os-desk")  # type: ignore[no-untyped-call]
    assert opened["scene_id"] == "zoe-unified-os-desk"
    exported = env.export("os-desk", tmp_path / "os_desk.gem")  # type: ignore[no-untyped-call]
    assert Path(exported["output"]).is_file()
    assert exported["bytes"] > 100

    assert gemos_view.main(["run", "SYSCALL.SYS", "--json"]) == 0
    out_run = json.loads(capsys.readouterr().out)
    assert out_run["ok"] is True
    assert out_run["unit_id"] == "SYSCALL.SYS"

    assert gemos_view.main(["harden", "--json"]) == 0
    out_h = json.loads(capsys.readouterr().out)
    assert out_h["ok"] is True

    assert gemos_view.main(["self-check", "--json"]) == 0
    out_sc = json.loads(capsys.readouterr().out)
    assert out_sc["ok"] is True
    assert out_sc["units_passed"] == 40
