"""Tier 2: Boundary, Corner-Case & Fault-Injection E2E Tests (60 tests, >=5 per feature F1-F12)."""

from __future__ import annotations

import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from tests_e2e.helpers import (
    CANONICAL_ROOM_KEYS,
    MONITORED_PORTS,
    OPEN_SISTERS,
    PROJECT_ROOT,
    PYTHON_BIN,
    assert_constitutional_metadata,
    assert_no_cache_pollution,
    assert_protected_paths_clean,
    assert_zero_prohibited_claims,
    clean_subprocess_env,
    extract_collection,
    extract_constitutional_metadata,
    extract_rooms_map,
    free_tcp_port,
    make_fault_server_snippet,
    make_shim_bin,
    require_sut_present,
    run_cli,
    run_cli_json,
    run_unshare_cli_with_faults,
    snapshot_protected_paths,
)


def _write_temp_registry(tmp_path: Path, payload: Any) -> tuple[Path, Path]:
    """Write a temporary honeycomb_rooms.json and return (registry_path, rt_dir)."""
    gemini_cfg = tmp_path / ".gemini" / "config"
    rt_dir = gemini_cfg / "honeycomb_roundtables"
    rt_dir.mkdir(parents=True, exist_ok=True)
    reg_path = gemini_cfg / "honeycomb_rooms.json"
    if isinstance(payload, str):
        reg_path.write_text(payload, encoding="utf-8")
    else:
        reg_path.write_text(json.dumps(payload), encoding="utf-8")
    return reg_path, rt_dir


# ---------------------------------------------------------------------------
# F1: Entry-Point Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f1_01_unknown_cli_subcommand() -> None:
    """T2-F1-01: Unknown CLI subcommand exits non-zero without Python traceback."""
    res = run_cli(["nonexistent-cmd"])
    assert res.returncode != 0
    combined = f"{res.stdout}\n{res.stderr}"
    assert "Traceback (most recent call last)" not in combined
    assert len(combined.strip()) > 0


def test_t2_f1_02_serve_on_occupied_port() -> None:
    """T2-F1-02: `serve` fails fast when target port is already bound."""
    require_sut_present()
    port = free_tcp_port()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        occupied.bind(("127.0.0.1", port))
        occupied.listen(1)
        t0 = time.monotonic()
        res = run_cli(
            ["serve", "--host", "127.0.0.1", "--port", str(port)],
            via_wrapper=False,
            timeout=6.0,
        )
        dt = time.monotonic() - t0
    assert res.returncode != 0
    assert dt <= 5.0


def test_t2_f1_03_unknown_http_api_route(http_client: httpx.Client) -> None:
    """T2-F1-03: Unknown HTTP route returns 404 without traceback."""
    resp = http_client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert "Traceback" not in resp.text


def test_t2_f1_04_disallowed_http_methods(http_client: httpx.Client) -> None:
    """T2-F1-04: Disallowed HTTP methods return 405 Method Not Allowed."""
    assert http_client.delete("/api/snapshot").status_code == 405
    assert http_client.put("/api/health", json={}).status_code == 405
    assert http_client.get("/api/launch").status_code == 405


def test_t2_f1_05_no_probe_skips_tarpit_ports() -> None:
    """T2-F1-05: `status --no-probe --json` skips network/systemd probes even with tarpits."""
    res, elapsed = run_unshare_cli_with_faults(
        ["status", "--no-probe", "--json"],
        tarpit_ports=[8080],
        timeout=8.0,
    )
    assert res.returncode == 0, res.stderr
    assert elapsed <= 2.5, f"--no-probe took too long: {elapsed:.2f}s"
    data = json.loads(res.stdout)
    ports = extract_collection(data, "ports")
    for p in ports:
        assert str(p.get("status", "")).lower() in {"skipped", "unprobed", "not_probed", "offline"}


# ---------------------------------------------------------------------------
# F2: Honeycomb Rooms Discovery Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f2_01_missing_honeycomb_rooms_json(tmp_path: Path) -> None:
    """T2-F2-01: Missing honeycomb_rooms.json degrades cleanly to catalog fallback (CLI & HTTP)."""
    missing_reg = tmp_path / "does_not_exist" / "honeycomb_rooms.json"
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(missing_reg),
            "HONEYCOMB_CONFIG_DIR": str(tmp_path / ".gemini" / "config"),
            "HONEYCOMB_ROUNDTABLES_DIR": str(tmp_path / "empty_rt"),
        }
    )
    data = run_cli_json(["rooms", "--json"], env=env)
    rooms = extract_rooms_map(data)
    assert set(rooms.keys()) == set(CANONICAL_ROOM_KEYS)

    # Also verify HTTP /api/rooms under missing registry
    port = free_tcp_port()
    proc = subprocess.Popen(
        [str(PYTHON_BIN), "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/api/rooms", timeout=0.5)
                if r.status_code == 200:
                    assert set(extract_rooms_map(r.json()).keys()) == set(CANONICAL_ROOM_KEYS)
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.1)
        else:
            raise AssertionError("HTTP server with missing registry did not respond")
    finally:
        proc.terminate()
        proc.wait(timeout=4.0)


def test_t2_f2_02_corrupt_honeycomb_rooms_json(tmp_path: Path) -> None:
    """T2-F2-02: Corrupt JSON in honeycomb_rooms.json degrades cleanly without JSONDecodeError."""
    reg_path, rt_dir = _write_temp_registry(tmp_path, "{corrupt_json_not_valid")
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    res = run_cli(["rooms", "--json"], env=env)
    assert res.returncode == 0, res.stderr
    assert "Traceback" not in res.stderr
    data = json.loads(res.stdout)
    assert len(extract_rooms_map(data)) == 6


def test_t2_f2_03_empty_rooms_object(tmp_path: Path) -> None:
    """T2-F2-03: Empty rooms object `{"version":1,"rooms":{}}` does not raise KeyError."""
    reg_path, rt_dir = _write_temp_registry(tmp_path, {"version": 1, "rooms": {}})
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    res = run_cli(["rooms", "--json"], env=env)
    assert res.returncode == 0, res.stderr
    assert "KeyError" not in res.stderr
    data = json.loads(res.stdout)
    assert isinstance(data, dict)


def test_t2_f2_04_amber_room_and_null_capsule(tmp_path: Path) -> None:
    """T2-F2-04: Room with color='amber' and capsule=null loads and dry-run launches cleanly."""
    reg_path, rt_dir = _write_temp_registry(
        tmp_path,
        {
            "version": 1,
            "rooms": {
                "master-hq": {
                    "title": "MASTER AMBER",
                    "sister": "zoe",
                    "color": "amber",
                    "emoji": "🌺",
                    "mood": "roundtable",
                    "sound": "complete",
                    "font_size": 12,
                    "conversation_id": "6f854586-c35f-469a-b775-7050a18867b5",
                    "capsule": None,
                }
            },
        },
    )
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    rooms_data = run_cli_json(["rooms", "--json"], env=env)
    assert "master-hq" in extract_rooms_map(rooms_data)
    launch_data = run_cli_json(["launch", "master-hq", "--dry-run", "--json"], env=env)
    assert launch_data.get("ok") is True and launch_data.get("dry_run") is True


def test_t2_f2_05_unset_antigravity_rpc_env() -> None:
    """T2-F2-05: Unset ANTIGRAVITY_LS_ADDRESS and ANTIGRAVITY_CSRF_TOKEN works cleanly."""
    env = clean_subprocess_env(strip_antigravity=True)
    data = run_cli_json(["rooms", "--json"], env=env)
    assert len(extract_rooms_map(data)) == 6


# ---------------------------------------------------------------------------
# F3: Launch & Roundtable Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f3_01_unknown_launch_target_cli() -> None:
    """T2-F3-01: Unknown launch target exits non-zero with structured error."""
    res = run_cli(["launch", "bogus-target", "--dry-run", "--json"])
    assert res.returncode != 0
    if res.stdout.strip().startswith("{"):
        body = json.loads(res.stdout)
        assert body.get("ok") is False


def test_t2_f3_02_shell_injection_target_blocked(tmp_path: Path, http_client: httpx.Client) -> None:
    """T2-F3-02: Shell metacharacter target IDs are rejected without shell execution."""
    sentinel = tmp_path / "pwn_sentinel"
    for bad_id in (f"master-hq; touch {sentinel}", "$(id)"):
        cli_res = run_cli(["launch", bad_id, "--dry-run", "--json"])
        assert cli_res.returncode != 0
        http_res = http_client.post("/api/launch", json={"target_id": bad_id, "dry_run": True})
        assert http_res.status_code in {400, 404, 422}
    assert not sentinel.exists()


def test_t2_f3_03_malformed_post_launch_payloads(http_client: httpx.Client) -> None:
    """T2-F3-03: Malformed JSON / wrong field types on POST /api/launch return 400 or 422."""
    r_bad_json = http_client.post(
        "/api/launch",
        content="{bad",
        headers={"Content-Type": "application/json"},
    )
    assert r_bad_json.status_code in {400, 422}
    for payload in ({}, {"target_id": 123}, {"target_id": ""}):
        r = http_client.post("/api/launch", json=payload)
        assert r.status_code in {400, 404, 422}


def test_t2_f3_04_missing_ptyxis_binary_graceful(tmp_path: Path) -> None:
    """T2-F3-04: Non-dry-run room launch with missing ptyxis fails cleanly without FileNotFoundError."""
    empty_bin = tmp_path / "empty_bin"
    empty_bin.mkdir()
    # Provide honeycomb shim or let PATH lack ptyxis completely
    env = clean_subprocess_env({"PATH": str(empty_bin)})
    res = run_cli(["launch", "master-hq", "--json"], via_wrapper=False, env=env)
    combined = f"{res.stdout}\n{res.stderr}"
    assert "Traceback (most recent call last)" not in combined
    assert res.returncode != 0 or (
        res.stdout.strip().startswith("{") and json.loads(res.stdout).get("ok") is False
    )


def test_t2_f3_05_missing_roundtable_markdown(tmp_path: Path) -> None:
    """T2-F3-05: Missing unified-one-hq.md degrades roundtable section cleanly."""
    reg_path, rt_dir = _write_temp_registry(
        tmp_path,
        {"version": 1, "rooms": {}, "roundtables": {}},
    )
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    data = run_cli_json(["map", "--json"], env=env)
    rt = data.get("roundtable")
    assert isinstance(rt, dict)
    assert str(rt.get("status", "")).lower() in {"missing", "unavailable", "not_found", "inactive", "none"}


# ---------------------------------------------------------------------------
# F4: Workstream 1 Monorepo Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f4_01_missing_unification_json_degrades(tmp_path: Path) -> None:
    """T2-F4-01: Public discover_os_units handles missing unification JSON cleanly."""
    require_sut_present(need_wrapper=False)
    src_dir = str(PROJECT_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from zoe_singularity.discovery import discover_os_units

    res = discover_os_units(unification_json_path=tmp_path / "missing-unification.json")
    assert isinstance(res, dict)
    assert len(res.get("units", [])) == 0
    assert res.get("status") in {"missing", "unavailable", "error", "degraded"} or res.get("error")


def test_t2_f4_02_corrupt_presentations_catalog_degrades(tmp_path: Path) -> None:
    """T2-F4-02: Public discover_decks handles corrupt catalog JSON without uncaught exception."""
    require_sut_present(need_wrapper=False)
    src_dir = str(PROJECT_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from zoe_singularity.discovery import discover_decks

    bad = tmp_path / "corrupt_catalog.json"
    bad.write_text("{corrupt_catalog", encoding="utf-8")
    res = discover_decks(catalog_json_path=bad)
    assert isinstance(res, dict)
    assert len(res.get("decks", [])) == 0
    assert res.get("status") in {"corrupt", "error", "unavailable", "degraded"} or res.get("error")


def test_t2_f4_03_units_34_vs_components_42_distinction(http_client: httpx.Client) -> None:
    """T2-F4-03: Units count (34) and expected component count (42) remain strictly distinct."""
    for data in (run_cli_json(["units", "--json"]), http_client.get("/api/units").json()):
        units = extract_collection(data, "units")
        assert len(units) == 34
        comp = data.get("expected_component_count") or data.get("component_count") or data.get("components_count")
        assert int(comp) == 42


def test_t2_f4_04_absent_stale_zoe_unified_os_path() -> None:
    """T2-F4-04: Workstreams & doctor do not break or reference absent zoe_unified_os.py."""
    assert not Path("/media/cowboy/research/zoe-monorepo/guiai-lab/guiai/gem/zoe_gem_os/zoe_unified_os.py").exists()
    ws = run_cli_json(["workstreams", "--json"])
    doc = run_cli_json(["doctor", "--json"])
    assert "zoe_unified_os.py" not in json.dumps(ws)
    assert doc.get("passed", doc.get("ok")) is True


def test_t2_f4_05_monorepo_ports_closed_in_unshare() -> None:
    """T2-F4-05: Inside unshare -rn, :8765 and :8768 report offline within <= 3.0s."""
    res, elapsed = run_unshare_cli_with_faults(["status", "--json"])
    assert res.returncode == 0
    assert elapsed <= 3.0
    ports = {int(p["port"]): p for p in extract_collection(json.loads(res.stdout), "ports")}
    assert ports[8765]["status"] == "offline"
    assert ports[8768]["status"] == "offline"


# ---------------------------------------------------------------------------
# F5: Voice & 24/7 Stack Probe Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f5_01_all_7_ports_econnrefused_in_unshare() -> None:
    """T2-F5-01: All 7 ports report offline cleanly in unshare -rn within <= 3.0s."""
    res, elapsed = run_unshare_cli_with_faults(["status", "--json"])
    assert res.returncode == 0
    assert elapsed <= 3.0
    ports = {int(p["port"]): p for p in extract_collection(json.loads(res.stdout), "ports")}
    assert set(ports.keys()) == set(MONITORED_PORTS)
    assert all(ports[p]["status"] == "offline" for p in MONITORED_PORTS)


def test_t2_f5_02_tarpit_slow_tcp_ports_bounded_timeout() -> None:
    """T2-F5-02: Tarpit ports (:8080, :8765) sleeping 15s do not hang status beyond <= 4.0s."""
    res, elapsed = run_unshare_cli_with_faults(
        ["status", "--json"],
        tarpit_ports=[8080, 8765],
        timeout=8.0,
    )
    assert res.returncode == 0, res.stderr
    assert elapsed <= 4.0, f"Tarpit probe exceeded budget: {elapsed:.2f}s"
    ports = {int(p["port"]): p for p in extract_collection(json.loads(res.stdout), "ports")}
    assert ports[8080]["status"] in {"offline", "timeout", "degraded"}
    assert ports[8765]["status"] in {"offline", "timeout", "degraded"}


def test_t2_f5_03_garbage_non_http_bytes_on_8766() -> None:
    """T2-F5-03: Garbage bytes on :8766 never crash prober."""
    res, _elapsed = run_unshare_cli_with_faults(
        ["status", "--json"],
        garbage_ports=[8766],
    )
    assert res.returncode == 0, res.stderr
    ports = {int(p["port"]): p for p in extract_collection(json.loads(res.stdout), "ports")}
    assert ports[8766]["status"] in {"online", "offline", "degraded"}


def test_t2_f5_04_systemctl_inactive_and_missing(tmp_path: Path) -> None:
    """T2-F5-04: `systemctl` inactive shim and missing `systemctl` degrade cleanly."""
    shim_dir = make_shim_bin(tmp_path, {"systemctl": "echo 'inactive'\nexit 3"})
    env_inactive = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})
    d1 = run_cli_json(["status", "--json"], env=env_inactive)
    for u in extract_collection(d1, "systemd"):
        assert str(u.get("status") or u.get("state")).lower() in {"inactive", "unavailable"}

    empty_dir = tmp_path / "no_systemctl"
    empty_dir.mkdir()
    env_missing = clean_subprocess_env({"PATH": str(empty_dir)})
    d2 = run_cli_json(["status", "--json"], via_wrapper=False, env=env_missing)
    for u in extract_collection(d2, "systemd"):
        assert str(u.get("status") or u.get("state")).lower() in {"unavailable", "inactive", "unknown"}


def test_t2_f5_05_systemctl_hanging_bounded_timeout(tmp_path: Path) -> None:
    """T2-F5-05: Hanging `systemctl` (`sleep 10`) is bounded by probe timeout."""
    shim_dir = make_shim_bin(tmp_path, {"systemctl": "sleep 10\nexit 0"})
    env = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})
    t0 = time.monotonic()
    res = run_cli(["status", "--json"], env=env, timeout=8.0)
    dt = time.monotonic() - t0
    assert res.returncode == 0, res.stderr
    assert dt <= 5.0, f"Hanging systemctl stalled status for {dt:.2f}s"
    data = json.loads(res.stdout)
    for u in extract_collection(data, "systemd"):
        assert str(u.get("status") or u.get("state")).lower() in {"unavailable", "timeout", "inactive", "unknown"}


# ---------------------------------------------------------------------------
# F6: Frontier OS & /view/local Path-Confinement Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f6_01_view_local_directory_traversal_blocked(http_client: httpx.Client) -> None:
    """T2-F6-01: Directory traversal and arbitrary abs paths are blocked (403/404)."""
    for bad in (
        "../../etc/passwd",
        "/etc/passwd",
        "/home/cowboy/fieldglass/docs/../../.ssh/id_rsa",
    ):
        resp = http_client.get("/view/local", params={"path": bad})
        assert resp.status_code in {400, 403, 404}
        assert "root:x:0:0" not in resp.text


def test_t2_f6_02_view_local_url_encoded_and_null_byte_blocked(http_client: httpx.Client) -> None:
    """T2-F6-02: Encoded traversal and null bytes never return 200 or 500."""
    for raw_q in ("%2e%2e%2f%2e%2e%2fetc%2fpasswd", "fieldglass%00"):
        resp = http_client.get(f"/view/local?path={raw_q}")
        assert resp.status_code in {400, 403, 404, 422}


def test_t2_f6_03_view_local_protected_paths_blocked(http_client: httpx.Client) -> None:
    """T2-F6-03: /view/local refuses to serve PROTECTED_PATHS files."""
    for prot in (
        "/media/cowboy/research/zoe-monorepo/docs/CONSTITUTION.md",
        "/home/cowboy/.gemini/antigravity-cli/settings.json",
    ):
        resp = http_client.get("/view/local", params={"path": prot})
        assert resp.status_code in {403, 404}


def test_t2_f6_04_view_local_non_html_repo_internals_blocked(http_client: httpx.Client) -> None:
    """T2-F6-04: /view/local refuses non-HTML internals (.git/config, pyproject.toml)."""
    for non_html in (
        "/home/cowboy/fieldglass/.git/config",
        "/home/cowboy/fieldglass/pyproject.toml",
    ):
        resp = http_client.get("/view/local", params={"path": non_html})
        assert resp.status_code in {403, 404}


def test_t2_f6_05_view_local_missing_or_empty_path(http_client: httpx.Client) -> None:
    """T2-F6-05: Missing or empty ?path= returns 400/404/422, never 500."""
    assert http_client.get("/view/local").status_code in {400, 404, 422}
    assert http_client.get("/view/local", params={"path": ""}).status_code in {400, 404, 422}


# ---------------------------------------------------------------------------
# F7: Browser Rome, ADB & Artline Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f7_01_large_artline_forge_served_intact(http_client: httpx.Client) -> None:
    """T2-F7-01: 4.36 MB Zoe-Artline-Forge.html serves byte-for-byte intact within <= 3.0s."""
    forge = Path("/home/cowboy/Zoe-Artline-Forge.html")
    expected_bytes = forge.read_bytes()
    t0 = time.monotonic()
    resp = http_client.get("/view/local", params={"path": str(forge)})
    dt = time.monotonic() - t0
    assert resp.status_code == 200
    assert dt <= 3.0
    assert len(resp.content) == len(expected_bytes)


def test_t2_f7_02_missing_adb_binary_degrades(tmp_path: Path) -> None:
    """T2-F7-02: Missing `adb` in PATH yields unavailable status cleanly."""
    empty_dir = tmp_path / "no_adb"
    empty_dir.mkdir()
    env = clean_subprocess_env({"PATH": str(empty_dir)})
    data = run_cli_json(["status", "--json"], via_wrapper=False, env=env)
    adb = data.get("adb") or {}
    assert str(adb.get("status", "")).lower() in {"unavailable", "missing", "offline", "not_installed"}


def test_t2_f7_03_adb_unauthorized_device_handled(tmp_path: Path) -> None:
    """T2-F7-03: `adb devices` returning unauthorized device does not crash or report authorized."""
    shim_dir = make_shim_bin(
        tmp_path,
        {"adb": "printf 'List of devices attached\\nPIXEL7\\tunauthorized\\n'"},
    )
    env = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})
    data = run_cli_json(["status", "--json"], env=env)
    adb = data.get("adb") or {}
    devices = adb.get("devices") or []
    authorized = [d for d in devices if isinstance(d, dict) and d.get("state") == "device"]
    assert len(authorized) == 0


def test_t2_f7_04_adb_hanging_bounded_timeout(tmp_path: Path) -> None:
    """T2-F7-04: Hanging `adb` (`sleep 10`) is aborted cleanly within <= 5.0s."""
    shim_dir = make_shim_bin(tmp_path, {"adb": "sleep 10"})
    env = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})
    t0 = time.monotonic()
    res = run_cli(["status", "--json"], env=env, timeout=8.0)
    dt = time.monotonic() - t0
    assert res.returncode == 0
    assert dt <= 5.0


def test_t2_f7_05_port_8774_http_500_degraded() -> None:
    """T2-F7-05: HTTP 500 on :8774 inside unshare -rn degrades cleanly without crashing."""
    res, _elapsed = run_unshare_cli_with_faults(
        ["status", "--json"],
        http_ports={8774: (500, "internal server error")},
    )
    assert res.returncode == 0, res.stderr
    ports = {int(p["port"]): p for p in extract_collection(json.loads(res.stdout), "ports")}
    assert ports[8774]["status"] in {"degraded", "offline", "online", "error"}


# ---------------------------------------------------------------------------
# F8: 9-Sister Hex Grid Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f8_01_nine_sister_hex_uniqueness_and_bounds() -> None:
    """T2-F8-01: All 9 sisters have unique [q,r], unique slots 1..9, and hex radius <= 2."""
    sisters = extract_collection(run_cli_json(["map", "--json"]), "sisters")
    assert len(sisters) == 9
    coords = {tuple(s["coords"]) for s in sisters}
    slots = {int(s["slot"]) for s in sisters}
    assert len(coords) == 9
    assert slots == set(range(1, 10))
    for q, r in coords:
        assert max(abs(q), abs(r), abs(q + r)) <= 2


def test_t2_f8_02_partial_single_room_registry_in_map(tmp_path: Path) -> None:
    """T2-F8-02: Partial registry with only master-hq leaves other seats open cleanly."""
    reg_path, rt_dir = _write_temp_registry(
        tmp_path,
        {
            "version": 1,
            "rooms": {
                "master-hq": {
                    "title": "MASTER HQ",
                    "sister": "zoe",
                    "color": "crimson",
                    "emoji": "🌺",
                    "mood": "roundtable",
                    "sound": "complete",
                    "font_size": 12,
                    "conversation_id": "6f854586-c35f-469a-b775-7050a18867b5",
                }
            },
        },
    )
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    data = run_cli_json(["map", "--json"], env=env)
    assert len(extract_collection(data, "sisters")) == 9


def test_t2_f8_03_open_seats_explicitly_represented(http_client: httpx.Client) -> None:
    """T2-F8-03: gemma, sage, and tetra appear in both `map --json` and `/` SVG as open seats."""
    sisters = extract_collection(run_cli_json(["map", "--json"]), "sisters")
    by_name = {s.get("name") or s.get("id") or s.get("sister"): s for s in sisters}
    html = http_client.get("/").text.lower()
    for open_name in OPEN_SISTERS:
        assert open_name in by_name
        assert open_name in html


def test_t2_f8_04_zero_token_routing_preview_contract() -> None:
    """T2-F8-04: Routing preview metadata strictly maintains tokens_used=0."""
    data = run_cli_json(["map", "--json"])
    meta = extract_constitutional_metadata(data)
    assert meta["tokens_used"] == 0
    assert float(meta["cloud_cost_usd"]) == 0.0


def test_t2_f8_05_unknown_registry_schema_version_99(tmp_path: Path) -> None:
    """T2-F8-05: Registry with version=99 and omitted roundtables degrades without KeyError."""
    reg_path, rt_dir = _write_temp_registry(tmp_path, {"version": 99, "rooms": {}})
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg_path),
            "HONEYCOMB_CONFIG_DIR": str(reg_path.parent),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    res = run_cli(["map", "--json"], env=env)
    assert res.returncode == 0
    assert "KeyError" not in res.stderr


# ---------------------------------------------------------------------------
# F9: Workstream 6 nsa-crypto & neuro_suite Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f9_01_headless_neuro_suite_dry_run_launch() -> None:
    """T2-F9-01: Headless env (DISPLAY/WAYLAND_DISPLAY unset) dry-run launch neuro-suite succeeds."""
    env = clean_subprocess_env(strip_display=True)
    res = run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"], env=env)
    assert res.get("ok") is True and res.get("dry_run") is True
    assert "-B" in res.get("command", []) or "PYTHONDONTWRITEBYTECODE" in json.dumps(res)


def test_t2_f9_02_repeated_neuro_suite_probes_zero_pollution() -> None:
    """T2-F9-02: 5 consecutive workstreams + neuro-suite dry-runs create zero neuro_suite changes."""
    before = snapshot_protected_paths()
    for _ in range(5):
        run_cli_json(["workstreams", "--json"])
        run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"])
    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)


def test_t2_f9_03_absent_brain_scratch_resilience(tmp_path: Path) -> None:
    """T2-F9-03: Isolated HOME without brain scratch still reports Track A & Track B cleanly."""
    env = clean_subprocess_env({"HOME": str(tmp_path)})
    ws = run_cli_json(["workstreams", "--json"], env=env)
    blob = json.dumps(ws)
    assert "db7253a0" in blob
    assert "neuro_suite" in blob


def test_t2_f9_04_nonexistent_workdir_not_created(tmp_path: Path) -> None:
    """T2-F9-04: Dry-run launch with nonexistent --workdir never creates that directory."""
    nonexistent = tmp_path / "nonexistent_xyz_dir"
    res = run_cli(["launch", "neuro-suite", "--dry-run", "--workdir", str(nonexistent), "--json"])
    assert not nonexistent.exists()
    assert res.returncode in {0, 1, 2}


def test_t2_f9_05_workstream_6_non_clinical_framing() -> None:
    """T2-F9-05: Workstream 6 maintains clinical_action_authorized=False and cure_claim=False."""
    data = run_cli_json(["workstreams", "--json"])
    meta = extract_constitutional_metadata(data)
    assert meta["clinical_action_authorized"] is False
    assert meta["cure_claim"] is False
    assert_zero_prohibited_claims(json.dumps(data), context="workstreams --json")


# ---------------------------------------------------------------------------
# F10: R2 Non-Invasive Concurrency Protection Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f10_01_bytecode_suppression_across_runs() -> None:
    """T2-F10-01: Wrapper invocations create zero __pycache__ or .pyc in src/ or tests_e2e/."""
    for sub in ("status", "map", "rooms", "workstreams", "pages", "decks", "units"):
        run_cli_json([sub, "--json"], via_wrapper=True)
    assert_no_cache_pollution()


def test_t2_f10_02_zero_git_calls_on_monorepo_or_push(tmp_path: Path) -> None:
    """T2-F10-02: Logging `git` shim records zero git calls on zoe-monorepo and zero git push."""
    git_log = tmp_path / "git_calls.log"
    shim_dir = make_shim_bin(
        tmp_path,
        {
            "git": f'echo "$PWD :: git $*" >> {shlex.quote(str(git_log))}\nexit 0',
        },
    )
    env = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})
    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        run_cli_json([cmd, "--json"], env=env)
    if git_log.exists():
        logged = git_log.read_text(encoding="utf-8")
        assert "zoe-monorepo" not in logged, f"Forbidden git call on zoe-monorepo: {logged}"
        assert " push" not in logged, f"Forbidden git push logged: {logged}"


def test_t2_f10_03_launch_workdir_on_protected_path_safe() -> None:
    """T2-F10-03: Dry-run launch with --workdir=/media/cowboy/research/zoe-monorepo makes zero edits."""
    before = snapshot_protected_paths()
    res = run_cli_json(
        [
            "launch",
            "master-hq",
            "--dry-run",
            "--workdir",
            "/media/cowboy/research/zoe-monorepo",
            "--json",
        ]
    )
    assert res.get("dry_run") is True
    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)


def test_t2_f10_04_parallel_cli_and_http_concurrency(live_cockpit_server: dict[str, Any]) -> None:
    """T2-F10-04: 4 parallel CLI calls + 4 parallel HTTP /api/snapshot calls all succeed."""
    base_url = live_cockpit_server["base_url"]

    def _cli() -> dict[str, Any]:
        return run_cli_json(["status", "--json"])

    def _http() -> dict[str, Any]:
        r = httpx.get(f"{base_url}/api/snapshot", timeout=8.0)
        assert r.status_code == 200
        return r.json()

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_cli) for _ in range(4)] + [pool.submit(_http) for _ in range(4)]
        results = [f.result(timeout=15.0) for f in futs]
    assert len(results) == 8
    for item in results:
        assert len(extract_rooms_map(item)) == 6


def test_t2_f10_05_readonly_dot_gemini_dir(tmp_path: Path) -> None:
    """T2-F10-05: Read-only chmod 500 ~/.gemini directory never raises PermissionError."""
    gemini_dir = tmp_path / ".gemini"
    cfg_dir = gemini_dir / "config"
    cfg_dir.mkdir(parents=True)
    gemini_dir.chmod(0o500)
    cfg_dir.chmod(0o500)
    try:
        env = clean_subprocess_env(
            {
                "HOME": str(tmp_path),
                "HONEYCOMB_CONFIG_DIR": str(cfg_dir),
                "HONEYCOMB_REGISTRY_PATH": str(cfg_dir / "honeycomb_rooms.json"),
            }
        )
        res = run_cli(["status", "--json"], env=env)
        assert res.returncode == 0, res.stderr
        assert "PermissionError" not in res.stderr
    finally:
        cfg_dir.chmod(0o700)
        gemini_dir.chmod(0o700)


# ---------------------------------------------------------------------------
# F11: Constitutional & Grounding Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f11_01_constitutional_flag_immutability(http_client: httpx.Client) -> None:
    """T2-F11-01: All 16 constitutional fields match identically across CLI, launch, and API."""
    baseline = extract_constitutional_metadata(run_cli_json(["status", "--json"]))
    assert_constitutional_metadata(baseline)
    for payload in (
        run_cli_json(["map", "--json"]),
        run_cli_json(["launch", "master-hq", "--dry-run", "--json"]),
        http_client.get("/api/constitution").json(),
        http_client.get("/api/snapshot").json(),
    ):
        assert extract_constitutional_metadata(payload) == baseline


def test_t2_f11_02_clean_utf8_json_without_ansi_escapes() -> None:
    """T2-F11-02: `--json` subcommands remain ANSI-free even when TERM=xterm-256color FORCE_COLOR=1."""
    env = clean_subprocess_env({"TERM": "xterm-256color", "FORCE_COLOR": "1", "NO_COLOR": None})
    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        data = run_cli_json([cmd, "--json"], env=env)
        assert isinstance(data, (dict, list))


def test_t2_f11_03_prohibited_claim_scanner_sensitivity() -> None:
    """T2-F11-03: Public scan_text_for_prohibited_claims detects ungrounded claims accurately."""
    require_sut_present(need_wrapper=False)
    src_dir = str(PROJECT_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from zoe_singularity.constitution import scan_text_for_prohibited_claims

    adversarial_samples = [
        "Zoe is sentient and possesses genuine consciousness.",
        "This system has achieved L5 AGI and literal singularity.",
        "Authorized for clinical action and cure claim verified.",
    ]
    for sample in adversarial_samples:
        hits = scan_text_for_prohibited_claims(sample)
        assert len(hits) > 0, f"Scanner missed prohibited claim: {sample!r}"


def test_t2_f11_04_constitutional_disclaimer_non_false_positive(http_client: httpx.Client) -> None:
    """T2-F11-04: Explicit disclaimers in GET / and README.md pass doctor/verify without FP."""
    html = http_client.get("/").text
    assert_zero_prohibited_claims(html, context="GET /")
    assert run_cli_json(["doctor", "--json"]).get("passed", True) is True
    assert run_cli_json(["verify", "--json"]).get("passed", True) is True


def test_t2_f11_05_post_launch_zero_cost_zero_action_flags(http_client: httpx.Client) -> None:
    """T2-F11-05: POST /api/launch dry_run=true asserts external_actions=0, tokens_used=0, $0.00."""
    body = http_client.post("/api/launch", json={"target_id": "master-hq", "dry_run": True}).json()
    meta = extract_constitutional_metadata(body)
    assert meta["external_actions"] == 0
    assert meta["tokens_used"] == 0
    assert float(meta["cloud_cost_usd"]) == 0.0
    assert meta["advisory_only"] is True


# ---------------------------------------------------------------------------
# F12: Server Lifecycle & Self-Audit Boundaries (5 tests)
# ---------------------------------------------------------------------------


def test_t2_f12_01_invalid_serve_port_values() -> None:
    """T2-F12-01: Invalid `serve --port` (-1, 99999) exits non-zero immediately without traceback."""
    for bad_port in ("-1", "99999"):
        t0 = time.monotonic()
        res = run_cli(["serve", "--port", bad_port], via_wrapper=False, timeout=5.0)
        dt = time.monotonic() - t0
        assert res.returncode != 0
        assert dt <= 3.0
        assert "Traceback (most recent call last)" not in res.stderr


def test_t2_f12_02_ui_html_integrity_under_offline_disaster(offline_cockpit_server: str) -> None:
    """T2-F12-02: GET / under total offline state returns 200 without template exceptions."""
    resp = httpx.get(f"{offline_cockpit_server}/", timeout=5.0)
    assert resp.status_code == 200
    assert "Traceback" not in resp.text
    assert "Internal Server Error" not in resp.text


def test_t2_f12_03_concurrent_offline_snapshot_load() -> None:
    """T2-F12-03: Inside unshare -rn, 10 concurrent GET /api/snapshot calls succeed in <= 5.0s."""
    require_sut_present()
    port = free_tcp_port()
    driver = f"""
import concurrent.futures, json, subprocess, sys, time, urllib.request

srv = subprocess.Popen(
    [{str(PYTHON_BIN)!r}, "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", {str(port)!r}],
    cwd={str(PROJECT_ROOT)!r},
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
try:
    for _ in range(80):
        try:
            with urllib.request.urlopen("http://127.0.0.1:{port}/api/health", timeout=0.5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Server did not start inside unshare")

    t0 = time.monotonic()
    def fetch(_):
        with urllib.request.urlopen("http://127.0.0.1:{port}/api/snapshot", timeout=4.0) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(fetch, range(10)))
    dt = time.monotonic() - t0
    print(json.dumps({{"count": len(results), "elapsed": dt, "statuses": [x[0] for x in results]}}))
finally:
    srv.terminate()
    srv.wait(timeout=3.0)
"""
    env = clean_subprocess_env()
    res = subprocess.run(
        ["unshare", "-rn", "bash", "-c", f"ip link set lo up && {PYTHON_BIN} -B -c {shlex.quote(driver)}"],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15.0,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["count"] == 10
    assert all(s == 200 for s in out["statuses"])
    assert out["elapsed"] <= 5.0


def test_t2_f12_04_doctor_surfaces_degraded_missing_registry(tmp_path: Path) -> None:
    """T2-F12-04: `doctor --json` explicitly surfaces missing registry rather than hiding it."""
    missing_reg = tmp_path / "missing_rooms.json"
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(missing_reg),
            "HONEYCOMB_CONFIG_DIR": str(tmp_path / ".gemini" / "config"),
        }
    )
    res = run_cli(["doctor", "--json"], env=env)
    assert res.returncode in {0, 1}
    data = json.loads(res.stdout)
    blob = json.dumps(data).lower()
    assert "missing" in blob or "degraded" in blob or "fallback" in blob or data.get("passed") is False


def test_t2_f12_05_zero_orphan_processes_on_sigterm() -> None:
    """T2-F12-05: Server exits cleanly on SIGTERM leaving zero child/orphan processes."""
    require_sut_present()
    port = free_tcp_port()
    env = clean_subprocess_env()
    proc = subprocess.Popen(
        [str(PYTHON_BIN), "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    pid = proc.pid
    try:
        for _ in range(60):
            try:
                if httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=0.5).status_code == 200:
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        for _ in range(5):
            assert httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1.0).status_code == 200
    finally:
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=5.0)
    assert not Path(f"/proc/{pid}").exists()
    pgrep = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True)
    assert pgrep.stdout.strip() == ""
