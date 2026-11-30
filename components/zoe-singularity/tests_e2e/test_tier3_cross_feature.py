"""Tier 3: Pairwise Cross-Feature Combination E2E Tests (15 tests, >=12)."""

from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx

from tests_e2e.helpers import (
    CANONICAL_ARTLINE_HTMLS,
    CANONICAL_PAGES,
    CANONICAL_ROOM_KEYS,
    CANONICAL_SISTERS,
    MONITORED_PORTS,
    PROJECT_ROOT,
    PYTHON_BIN,
    assert_constitutional_metadata,
    assert_no_cache_pollution,
    assert_protected_paths_clean,
    assert_zero_cdn_in_html,
    assert_zero_prohibited_claims,
    clean_subprocess_env,
    extract_collection,
    extract_constitutional_metadata,
    extract_launch_targets,
    extract_rooms_map,
    free_tcp_port,
    make_fault_server_snippet,
    make_shim_bin,
    require_sut_present,
    resolve_target_id,
    run_cli_json,
    snapshot_protected_paths,
)


def test_t3_01_cli_vs_http_room_and_hex_parity(http_client: httpx.Client) -> None:
    """T3-01 (F1xF2xF8): rooms/map CLI JSON matches /api/rooms and /api/snapshot."""
    cli_rooms = extract_rooms_map(run_cli_json(["rooms", "--json"]))
    cli_map = run_cli_json(["map", "--json"])
    api_rooms = extract_rooms_map(http_client.get("/api/rooms").json())
    snap = http_client.get("/api/snapshot").json()
    snap_rooms = extract_rooms_map(snap)

    assert set(cli_rooms) == set(api_rooms) == set(snap_rooms) == set(CANONICAL_ROOM_KEYS)
    for k in CANONICAL_ROOM_KEYS:
        assert cli_rooms[k]["conversation_id"] == api_rooms[k]["conversation_id"] == snap_rooms[k]["conversation_id"]
        assert cli_rooms[k]["sister"] == api_rooms[k]["sister"] == snap_rooms[k]["sister"]

    cli_sisters = {
        (s.get("name") or s.get("id") or s.get("sister")): list(s["coords"])
        for s in extract_collection(cli_map, "sisters")
    }
    for name, exp in CANONICAL_SISTERS.items():
        assert cli_sisters[name] == exp["coords"]
    assert "COORDINATE_CONSENSUS" in json.dumps(cli_map.get("roundtable"))
    assert "COORDINATE_CONSENSUS" in json.dumps(snap.get("roundtable"))


def test_t3_02_workstreams_units_decks_ports_parity(http_client: httpx.Client) -> None:
    """T3-02 (F1xF4xF5): CLI workstreams/units/decks match HTTP endpoints and snapshot."""
    cli_ws = extract_collection(run_cli_json(["workstreams", "--json"]), "workstreams")
    api_ws = extract_collection(http_client.get("/api/workstreams").json(), "workstreams")
    cli_units = extract_collection(run_cli_json(["units", "--json"]), "units")
    api_units = extract_collection(http_client.get("/api/units").json(), "units")
    cli_decks = extract_collection(run_cli_json(["decks", "--json"]), "decks")
    api_decks = extract_collection(http_client.get("/api/decks").json(), "decks")
    snap = http_client.get("/api/snapshot").json()

    assert len(cli_ws) == len(api_ws) == 6
    assert len(cli_units) == len(api_units) == 34
    assert len(cli_decks) == len(api_decks) == 19
    assert sum(int(d.get("slides", 0)) for d in api_decks) == 178
    assert {int(p["port"]) for p in extract_collection(snap, "ports")} == set(MONITORED_PORTS)


def test_t3_03_live_vs_offline_telemetry_and_constitution(http_client: httpx.Client) -> None:
    """T3-03 (F2xF5xF11): Live vs unshare-offline keep 6 rooms & 16 constitutional fields identical."""
    live_snap = http_client.get("/api/snapshot").json()
    live_meta = extract_constitutional_metadata(live_snap)
    assert_constitutional_metadata(live_meta)

    require_sut_present()
    env = clean_subprocess_env()
    t0 = time.monotonic()
    res = subprocess.run(
        [
            "unshare",
            "-rn",
            "bash",
            "-c",
            f"ip link set lo up && {PYTHON_BIN} -B -m zoe_singularity status --json",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=10.0,
    )
    dt = time.monotonic() - t0
    assert res.returncode == 0, res.stderr
    assert dt <= 3.5
    off_status = json.loads(res.stdout)
    assert set(extract_rooms_map(off_status)) == set(extract_rooms_map(live_snap)) == set(CANONICAL_ROOM_KEYS)
    assert extract_constitutional_metadata(off_status) == live_meta
    assert all(p["status"] == "offline" for p in extract_collection(off_status, "ports"))


def test_t3_04_offline_pages_artline_viewer_and_constitutional_footer(http_client: httpx.Client) -> None:
    """T3-04 (F6xF7xF11): /, /api/constitution, 10 GH Pages, and 4 Artline HTMLs all pass."""
    root_html = http_client.get("/").text
    assert_zero_cdn_in_html(root_html)
    assert "Nicholas Michael Kloster" in root_html
    assert_constitutional_metadata(extract_constitutional_metadata(http_client.get("/api/constitution").json()))

    for slug, exp in CANONICAL_PAGES.items():
        r = http_client.get("/view/local", params={"path": exp["entry_html"]})
        assert r.status_code == 200, f"Page {slug} failed"
    for art in CANONICAL_ARTLINE_HTMLS:
        r = http_client.get("/view/local", params={"path": art})
        assert r.status_code == 200, f"Artline {art} failed"


def test_t3_05_cross_category_dry_run_launch_parity(http_client: httpx.Client) -> None:
    """T3-05 (F3xF4xF5xF6xF7xF9): CLI and HTTP POST /api/launch dry-run agree across all categories."""
    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    sample_tids = [
        resolve_target_id(targets, ["master-hq", "room:master-hq"], match_text="master-hq"),
        resolve_target_id(targets, ["app:zoe-os", "workstream:zoe-os", "zoe-os-app", "zoe-os"], match_text="/home/cowboy/zoe-os"),
        resolve_target_id(targets, ["zoe-ears-mouth-sign"], match_text="zoe-ears-mouth-sign"),
        resolve_target_id(targets, ["zoe-frontier"], match_text="zoe-frontier"),
        resolve_target_id(targets, ["fieldglass", "page:fieldglass"], match_text="fieldglass"),
        resolve_target_id(targets, ["zoe-phone"], match_text="zoe-phone"),
        resolve_target_id(targets, ["Zoe-Artline-Forge", "artline-forge", "artline:Zoe-Artline-Forge"], match_text="Forge"),
        resolve_target_id(targets, ["neuro-suite"], match_text="neuro-suite"),
    ]
    for tid in sample_tids:
        cli_out = run_cli_json(["launch", tid, "--dry-run", "--json"])
        http_out = http_client.post("/api/launch", json={"target_id": tid, "dry_run": True})
        assert http_out.status_code == 200, f"HTTP launch failed for {tid}: {http_out.text}"
        h_json = http_out.json()
        assert cli_out.get("ok") is True and h_json.get("ok") is True
        assert cli_out.get("dry_run") is True and h_json.get("dry_run") is True
        assert cli_out.get("command") == h_json.get("command")


def test_t3_06_roundtable_conflicts_hex_grid_and_rooms_alignment(http_client: httpx.Client) -> None:
    """T3-06 (F2xF3xF8): unified-one-hq metrics align with 6 occupied hex seats and SVG map."""
    map_data = run_cli_json(["map", "--json"])
    rt_blob = json.dumps(map_data.get("roundtable"))
    assert "COORDINATE_CONSENSUS" in rt_blob
    assert "212" in rt_blob
    html = http_client.get("/").text.lower()
    assert "<svg" in html
    for name in CANONICAL_SISTERS:
        assert name in html
    for key in CANONICAL_ROOM_KEYS:
        assert key in html


def test_t3_07_doctor_verify_protected_paths_and_claim_audit() -> None:
    """T3-07 (F10xF11xF12): doctor + verify pass with zero protected-path deltas and zero claims."""
    before = snapshot_protected_paths()
    doc = run_cli_json(["doctor", "--json"])
    ver = run_cli_json(["verify", "--json"])
    after = snapshot_protected_paths()
    assert doc.get("passed", doc.get("ok")) is True
    assert ver.get("passed", ver.get("ok")) is True
    assert_protected_paths_clean(before, after)
    assert_zero_prohibited_claims(json.dumps({"doctor": doc, "verify": ver}), context="doctor+verify")


def test_t3_08_headless_missing_os_tools_and_zero_git(tmp_path: Path) -> None:
    """T3-08 (F5xF7xF10): Headless + inactive systemctl + missing adb + git logging shim."""
    git_log = tmp_path / "git.log"
    shim_dir = make_shim_bin(
        tmp_path,
        {
            "systemctl": "echo inactive\nexit 3",
            "git": f'echo "$PWD :: git $*" >> {shlex.quote(str(git_log))}\nexit 0',
        },
    )
    # Build minimal PATH containing shim_dir + python dir + /bin without host adb if separate
    env = clean_subprocess_env(
        {"PATH": f"{shim_dir}:/usr/local/bin:/usr/bin:/bin"},
        strip_display=True,
    )
    st = run_cli_json(["status", "--json"], env=env)
    ln = run_cli_json(["launch", "zoe-ears-mouth-sign", "--dry-run", "--json"], env=env)
    assert ln.get("ok") is True and ln.get("dry_run") is True
    for u in extract_collection(st, "systemd"):
        assert str(u.get("status") or u.get("state")).lower() in {"inactive", "unavailable"}
    if git_log.exists():
        log_txt = git_log.read_text(encoding="utf-8")
        assert "zoe-monorepo" not in log_txt
        assert " push" not in log_txt


def test_t3_09_security_hardening_traversal_injection_protected(
    tmp_path: Path, http_client: httpx.Client
) -> None:
    """T3-09 (F3xF6xF10): Traversal, protected file fetch, and shell injection are all blocked."""
    before = snapshot_protected_paths()
    sentinel = tmp_path / "pwn"
    assert http_client.get("/view/local", params={"path": "../../etc/passwd"}).status_code in {400, 403, 404}
    assert (
        http_client.get(
            "/view/local",
            params={"path": "/media/cowboy/research/zoe-monorepo/docs/CONSTITUTION.md"},
        ).status_code
        in {403, 404}
    )
    inj = http_client.post(
        "/api/launch",
        json={"target_id": f"zoe-os; touch {sentinel}", "dry_run": False},
    )
    assert inj.status_code in {400, 404, 422}
    assert not sentinel.exists()
    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)


def test_t3_10_concurrent_monorepo_and_neuro_suite_readonly() -> None:
    """T3-10 (F4xF9xF10): Monorepo + neuro-suite inspection enforces -B and zero __pycache__ writes."""
    before = snapshot_protected_paths()
    run_cli_json(["units", "--json"])
    run_cli_json(["decks", "--json"])
    run_cli_json(["workstreams", "--json"])
    ln = run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"])
    assert "-B" in ln.get("command", []) or "PYTHONDONTWRITEBYTECODE" in json.dumps(ln)
    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)
    assert_no_cache_pollution()


def test_t3_11_degraded_registry_preserves_constitutional_invariance(tmp_path: Path) -> None:
    """T3-11 (F2xF8xF11): Corrupt registry + empty roundtables dir preserve 16 constitutional fields."""
    cfg_dir = tmp_path / ".gemini" / "config"
    rt_dir = cfg_dir / "honeycomb_roundtables"
    rt_dir.mkdir(parents=True)
    reg = cfg_dir / "honeycomb_rooms.json"
    reg.write_text("{corrupt!", encoding="utf-8")
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg),
            "HONEYCOMB_CONFIG_DIR": str(cfg_dir),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
        }
    )
    st = run_cli_json(["status", "--json"], env=env)
    mp = run_cli_json(["map", "--json"], env=env)
    assert_constitutional_metadata(extract_constitutional_metadata(st), context="degraded status")
    assert_constitutional_metadata(extract_constitutional_metadata(mp), context="degraded map")


def test_t3_12_html_cockpit_dom_vs_snapshot_consistency(http_client: httpx.Client) -> None:
    """T3-12 (F1xF6xF8): Every room, sister, page slug, and artline from /api/snapshot is in GET /."""
    snap = http_client.get("/api/snapshot").json()
    html = http_client.get("/").text
    low = html.lower()
    for rkey in extract_rooms_map(snap):
        assert rkey in html
    for s in extract_collection(snap, "sisters"):
        sname = (s.get("name") or s.get("id") or s.get("sister")).lower()
        assert sname in low
    for p in extract_collection(snap, "pages"):
        assert p["slug"] in html
    for a in extract_collection(snap, "artline"):
        name = Path(a.get("path") or a.get("local_path") or a.get("name")).stem
        assert name in html or name.replace("Zoe-Artline-", "") in html


def test_t3_13_concurrent_tarpit_resilience_cli_and_http() -> None:
    """T3-13 (F5xF12): Inside unshare -rn with 15s tarpits, CLI + 3 concurrent HTTP calls finish <= 5s."""
    require_sut_present()
    srv_port = free_tcp_port()
    fault_code = make_fault_server_snippet(tarpit_ports=[8080, 8765, 8774], tarpit_sleep=15.0)
    driver = f"""
{fault_code}
import concurrent.futures, json, subprocess, time, urllib.request

srv = subprocess.Popen(
    [{str(PYTHON_BIN)!r}, "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", {str(srv_port)!r}],
    cwd={str(PROJECT_ROOT)!r},
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
try:
    for _ in range(80):
        try:
            with urllib.request.urlopen("http://127.0.0.1:{srv_port}/api/health", timeout=0.5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    t0 = time.monotonic()
    def call_http(_):
        with urllib.request.urlopen("http://127.0.0.1:{srv_port}/api/snapshot", timeout=5.0) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    def call_cli(_):
        p = subprocess.run(
            [{str(PYTHON_BIN)!r}, "-B", "-m", "zoe_singularity", "status", "--json"],
            cwd={str(PROJECT_ROOT)!r}, capture_output=True, text=True, timeout=6.0
        )
        return p.returncode, json.loads(p.stdout)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_http = [pool.submit(call_http, i) for i in range(3)]
        f_cli = pool.submit(call_cli, 0)
        http_res = [f.result(timeout=6.0) for f in f_http]
        cli_rc, cli_data = f_cli.result(timeout=6.0)
    dt = time.monotonic() - t0
    print(json.dumps({{"elapsed": dt, "cli_rc": cli_rc, "http_codes": [x[0] for x in http_res], "cli_ports": len(cli_data.get("ports", []))}}))
finally:
    srv.terminate()
    srv.wait(timeout=3.0)
"""
    res = subprocess.run(
        ["unshare", "-rn", "bash", "-c", f"ip link set lo up && {PYTHON_BIN} -B -c {shlex.quote(driver)}"],
        cwd=str(PROJECT_ROOT),
        env=clean_subprocess_env(),
        capture_output=True,
        text=True,
        timeout=15.0,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["elapsed"] <= 5.5
    assert out["cli_rc"] == 0
    assert out["http_codes"] == [200, 200, 200]


def test_t3_14_monorepo_telemetry_attribution_and_non_clinical_parity(
    http_client: httpx.Client,
) -> None:
    """T3-14 (F4xF11): units, decks, and /api/constitution share attribution and non-clinical flags."""
    units_meta = extract_constitutional_metadata(run_cli_json(["units", "--json"]))
    decks_meta = extract_constitutional_metadata(run_cli_json(["decks", "--json"]))
    const_meta = extract_constitutional_metadata(http_client.get("/api/constitution").json())
    for m in (units_meta, decks_meta, const_meta):
        assert_constitutional_metadata(m)
        assert m["clinical_action_authorized"] is False
        assert m["cure_claim"] is False


def test_t3_15_full_server_session_lifecycle() -> None:
    """T3-15 (F1xF3xF12): Start serve -> health -> / -> snapshot -> /view/local -> launch -> SIGTERM."""
    require_sut_present()
    port = free_tcp_port()
    proc = subprocess.Popen(
        [str(PYTHON_BIN), "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        env=clean_subprocess_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                if httpx.get(f"{base}/api/health", timeout=0.5).status_code == 200:
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        else:
            raise AssertionError("Server did not start")

        with httpx.Client(base_url=base, timeout=5.0) as client:
            assert client.get("/").status_code == 200
            assert client.get("/api/snapshot").status_code == 200
            assert client.get("/view/local", params={"path": CANONICAL_PAGES["fieldglass"]["entry_html"]}).status_code == 200
            assert client.get("/view/local", params={"path": CANONICAL_ARTLINE_HTMLS[3]}).status_code == 200
            ln = client.post("/api/launch", json={"target_id": "master-hq", "dry_run": True})
            assert ln.status_code == 200 and ln.json().get("dry_run") is True
    finally:
        proc.send_signal(signal.SIGTERM)
        rc = proc.wait(timeout=5.0)
        assert rc in (0, -signal.SIGTERM, 143)
        assert not Path(f"/proc/{proc.pid}").exists()
