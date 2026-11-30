"""Tier 4: End-to-End Real-World Application & Disaster Scenarios (6 scenarios)."""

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
    run_cli,
    run_cli_json,
    snapshot_protected_paths,
)


def test_t4_01_fresh_cockpit_bootstrap_and_inspection() -> None:
    """T4-01: Full operator bootstrap: CLI status/map -> serve -> GET / & /api/* -> SIGTERM."""
    require_sut_present()
    st = run_cli_json(["status", "--json"])
    mp = run_cli_json(["map", "--json"])
    assert set(extract_rooms_map(st)) == set(CANONICAL_ROOM_KEYS)
    assert len(extract_collection(mp, "sisters")) == 9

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
            raise AssertionError("T4-01 server did not become healthy")

        with httpx.Client(base_url=base, timeout=6.0) as client:
            html_resp = client.get("/")
            assert html_resp.status_code == 200
            html = html_resp.text
            assert "<svg" in html.lower()
            assert "Traceback" not in html
            for name in CANONICAL_SISTERS:
                assert name in html.lower()
            for rkey in CANONICAL_ROOM_KEYS:
                assert rkey in html
            for slug in CANONICAL_PAGES:
                assert slug in html
            assert "Nicholas Michael Kloster" in html

            for ep in ("/api/health", "/api/snapshot", "/api/constitution"):
                r = client.get(ep)
                assert r.status_code == 200
                assert_constitutional_metadata(extract_constitutional_metadata(r.json()), context=ep)
    finally:
        proc.send_signal(signal.SIGTERM)
        rc = proc.wait(timeout=5.0)
        assert rc in (0, -signal.SIGTERM, 143)
        assert not Path(f"/proc/{proc.pid}").exists()


def test_t4_02_non_invasive_safety_and_concurrency_audit(
    tmp_path: Path, http_client: httpx.Client
) -> None:
    """T4-02: Full CLI + HTTP tour under R2 protected-path delta and git-logging shim."""
    before = snapshot_protected_paths()
    git_log = tmp_path / "git_audit.log"
    shim_dir = make_shim_bin(
        tmp_path,
        {"git": f'echo "$PWD :: git $*" >> {shlex.quote(str(git_log))}\nexit 0'},
    )
    env = clean_subprocess_env({"PATH": f"{shim_dir}:{os.environ.get('PATH', '')}"})

    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        out = run_cli_json([cmd, "--json"], env=env)
        assert isinstance(out, (dict, list))

    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"], env=env))
    for sample in ("master-hq", "zoe-ears-mouth-sign", "neuro-suite"):
        tid = resolve_target_id(targets, [sample], match_text=sample)
        ln = run_cli_json(["launch", tid, "--dry-run", "--json"], env=env)
        assert ln.get("dry_run") is True

    for route in ("/", "/api/health", "/api/snapshot", "/api/rooms", "/api/workstreams", "/api/pages", "/api/decks", "/api/units"):
        assert http_client.get(route).status_code == 200

    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)
    assert_no_cache_pollution()
    if git_log.exists():
        log_txt = git_log.read_text(encoding="utf-8")
        assert "zoe-monorepo" not in log_txt
        assert " push" not in log_txt


def test_t4_03_full_constitution_and_grounding_audit(http_client: httpx.Client) -> None:
    """T4-03: Sweep all project files, CLI outputs, API JSON payloads, and GET / HTML for R3 compliance."""
    require_sut_present()
    # (a) Project files
    for ext in ("*.py", "*.md", "*.toml"):
        for fp in PROJECT_ROOT.rglob(ext):
            if "tests_e2e" in fp.parts:
                continue
            assert_zero_prohibited_claims(
                fp.read_text(encoding="utf-8", errors="replace"),
                context=f"file:{fp.relative_to(PROJECT_ROOT)}",
            )

    # (b) CLI subcommands (human + json)
    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        res_h = run_cli([cmd])
        assert res_h.returncode == 0
        assert_zero_prohibited_claims(res_h.stdout, context=f"CLI:{cmd}")
        js = run_cli_json([cmd, "--json"])
        assert_constitutional_metadata(extract_constitutional_metadata(js), context=f"CLI:{cmd} --json")
        assert_zero_prohibited_claims(json.dumps(js), context=f"CLI:{cmd} --json")

    # (c) API endpoints + (d) GET / HTML
    for route in (
        "/api/health",
        "/api/snapshot",
        "/api/rooms",
        "/api/workstreams",
        "/api/pages",
        "/api/decks",
        "/api/units",
        "/api/constitution",
    ):
        resp = http_client.get(route)
        assert resp.status_code == 200
        assert_constitutional_metadata(extract_constitutional_metadata(resp.json()), context=route)
        assert_zero_prohibited_claims(resp.text, context=route)

    html = http_client.get("/").text
    assert_zero_cdn_in_html(html)
    assert_zero_prohibited_claims(html, context="GET /")


def test_t4_04_simulated_offline_disaster_scenario(tmp_path: Path) -> None:
    """T4-04: Full disaster combo: unshare tarpits/500/garbage/closed + shims + corrupt registry."""
    require_sut_present()
    cfg_dir = tmp_path / ".gemini" / "config"
    rt_dir = cfg_dir / "honeycomb_roundtables"
    rt_dir.mkdir(parents=True)
    reg = cfg_dir / "honeycomb_rooms.json"
    reg.write_text("{corrupt_disaster_json", encoding="utf-8")

    shim_dir = make_shim_bin(tmp_path, {"systemctl": "echo inactive\nexit 3"})
    # Keep standard system dirs for bash/ip/etc., omit missing ptyxis/adb by placing shim first
    env = clean_subprocess_env(
        {
            "HOME": str(tmp_path),
            "HONEYCOMB_REGISTRY_PATH": str(reg),
            "HONEYCOMB_CONFIG_DIR": str(cfg_dir),
            "HONEYCOMB_ROUNDTABLES_DIR": str(rt_dir),
            "PATH": f"{shim_dir}:/bin:/usr/bin",
        },
        strip_display=True,
    )

    srv_port = free_tcp_port()
    fault_code = make_fault_server_snippet(
        http_ports={8774: (500, "boom")},
        tarpit_ports=[8080, 8765],
        garbage_ports=[8766],
        tarpit_sleep=15.0,
    )
    driver = f"""
{fault_code}
import json, subprocess, time, urllib.request

results = {{}}
for cmd in (["status", "--json"], ["map", "--json"], ["workstreams", "--json"]):
    t0 = time.monotonic()
    p = subprocess.run(
        [{str(PYTHON_BIN)!r}, "-B", "-m", "zoe_singularity", *cmd],
        cwd={str(PROJECT_ROOT)!r}, capture_output=True, text=True, timeout=6.0
    )
    results[" ".join(cmd)] = {{
        "rc": p.returncode,
        "elapsed": time.monotonic() - t0,
        "data": json.loads(p.stdout),
    }}

srv = subprocess.Popen(
    [{str(PYTHON_BIN)!r}, "-B", "-m", "zoe_singularity", "serve", "--host", "127.0.0.1", "--port", {str(srv_port)!r}],
    cwd={str(PROJECT_ROOT)!r}, stdout=subprocess.PIPE, stderr=subprocess.PIPE
)
try:
    for _ in range(80):
        try:
            with urllib.request.urlopen("http://127.0.0.1:{srv_port}/api/health", timeout=0.5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    for ep in ("/", "/api/health", "/api/snapshot"):
        t0 = time.monotonic()
        with urllib.request.urlopen(f"http://127.0.0.1:{srv_port}{{ep}}", timeout=5.0) as r:
            body = r.read().decode("utf-8")
            results[f"http:{{ep}}"] = {{
                "status": r.status,
                "elapsed": time.monotonic() - t0,
                "body": json.loads(body) if ep.startswith("/api/") else body[:512],
            }}
finally:
    srv.terminate()
    srv.wait(timeout=3.0)

print(json.dumps(results))
"""
    res = subprocess.run(
        ["unshare", "-rn", "bash", "-c", f"ip link set lo up && {PYTHON_BIN} -B -c {shlex.quote(driver)}"],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=25.0,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    for key in ("status --json", "map --json", "workstreams --json"):
        assert out[key]["rc"] == 0
        assert out[key]["elapsed"] <= 5.0
        assert_constitutional_metadata(extract_constitutional_metadata(out[key]["data"]), context=key)
    assert out["http:/"]["status"] == 200
    assert "Traceback" not in out["http:/"]["body"]
    for ep in ("/api/health", "/api/snapshot"):
        assert out[f"http:{ep}"]["status"] == 200
        assert out[f"http:{ep}"]["elapsed"] <= 5.0
        assert_constitutional_metadata(extract_constitutional_metadata(out[f"http:{ep}"]["body"]), context=ep)


def test_t4_05_full_ecosystem_tour(http_client: httpx.Client) -> None:
    """T4-05: Reach, inspect, and dry-run launch 100% of ecosystem assets from single entry-point."""
    rooms = extract_rooms_map(run_cli_json(["rooms", "--json"]))
    assert set(rooms) == set(CANONICAL_ROOM_KEYS)
    sisters = extract_collection(run_cli_json(["map", "--json"]), "sisters")
    assert len(sisters) == 9
    workstreams = extract_collection(run_cli_json(["workstreams", "--json"]), "workstreams")
    assert len(workstreams) == 6
    units_data = http_client.get("/api/units").json()
    assert len(extract_collection(units_data, "units")) == 34
    assert int(units_data.get("expected_component_count") or units_data.get("component_count")) == 42
    decks_data = http_client.get("/api/decks").json()
    assert len(extract_collection(decks_data, "decks")) == 19
    assert sum(int(d.get("slides", 0)) for d in extract_collection(decks_data, "decks")) == 178

    for slug, exp in CANONICAL_PAGES.items():
        r = http_client.get("/view/local", params={"path": exp["entry_html"]})
        assert r.status_code == 200, f"Page {slug} view failed"
    for art in CANONICAL_ARTLINE_HTMLS:
        r = http_client.get("/view/local", params={"path": art})
        assert r.status_code == 200, f"Artline {art} view failed"

    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    for tid in (
        "master-hq",
        "zoe-ears-mouth-sign",
        "zoe-frontier",
        "zoe-phone",
        "neuro-suite",
        resolve_target_id(targets, ["fieldglass", "page:fieldglass"], match_text="fieldglass"),
        resolve_target_id(targets, ["Zoe-Artline-Studio", "artline-studio"], match_text="Studio"),
    ):
        cli_ln = run_cli_json(["launch", tid, "--dry-run", "--json"])
        http_ln = http_client.post("/api/launch", json={"target_id": tid, "dry_run": True}).json()
        assert cli_ln.get("ok") is True and http_ln.get("ok") is True
        assert cli_ln.get("dry_run") is True and http_ln.get("dry_run") is True


def test_t4_06_roundtable_and_nsa_crypto_observability_journey(
    http_client: httpx.Client,
) -> None:
    """T4-06: End-to-end unified-one-hq + nsa-crypto (db7253a0 Track A & B) observability journey."""
    before = snapshot_protected_paths()

    mp = run_cli_json(["map", "--json"])
    rt = mp.get("roundtable") or {}
    assert rt.get("slug") == "unified-one-hq"
    assert "COORDINATE_CONSENSUS" in json.dumps(rt)
    assert "212" in json.dumps(rt)
    assert len(rt.get("petals", [])) == 6

    rooms = extract_rooms_map(run_cli_json(["rooms", "--json"]))
    nsa = rooms["nsa-crypto"]
    assert nsa["conversation_id"] == "db7253a0-be67-4b37-9657-d0490f0a4425"
    assert nsa["sister"] == "mono"
    assert nsa["color"] == "green"
    assert nsa["mood"] == "vault"

    ws = run_cli_json(["workstreams", "--json"])
    ws_blob = json.dumps(ws)
    assert "db7253a0" in ws_blob
    assert "GEOS64" in ws_blob or "Zoe-GEM OS v2" in ws_blob
    assert "neuro_suite" in ws_blob

    for tid in ("nsa-crypto", "neuro-suite"):
        cli_ln = run_cli_json(["launch", tid, "--dry-run", "--json"])
        http_ln = http_client.post("/api/launch", json={"target_id": tid, "dry_run": True}).json()
        assert cli_ln.get("ok") is True and http_ln.get("ok") is True
        assert cli_ln.get("dry_run") is True and http_ln.get("dry_run") is True
        assert_constitutional_metadata(extract_constitutional_metadata(http_ln))

    neuro_ln = run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"])
    assert "-B" in neuro_ln.get("command", []) or "PYTHONDONTWRITEBYTECODE" in json.dumps(neuro_ln)

    snap = http_client.get("/api/snapshot").json()
    assert extract_constitutional_metadata(snap)["clinical_action_authorized"] is False

    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)
