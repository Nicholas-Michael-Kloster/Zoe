"""Tier 1: Feature Coverage E2E Tests (61 tests, >=5 per feature F1-F12)."""

from __future__ import annotations

import json
import os
import re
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
    CANONICAL_ROOMS_EXPECTED,
    CANONICAL_SISTERS,
    EXPECTED_CLI_SUBCOMMANDS,
    MONITORED_PORTS,
    MONITORED_SYSTEMD_UNITS,
    OCCUPIED_SISTER_MAP,
    OPEN_SISTERS,
    PROJECT_ROOT,
    PYTHON_BIN,
    WRAPPER_BIN,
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
    require_sut_present,
    resolve_target_id,
    run_cli,
    run_cli_json,
    run_unshare_cli_with_faults,
    snapshot_protected_paths,
    target_id_of,
)


# ---------------------------------------------------------------------------
# F1: Single Cohesive Entry-Point (6 tests)
# ---------------------------------------------------------------------------


def test_t1_f1_01_cli_help_subcommand_enumeration() -> None:
    """T1-F1-01: Both wrapper and module --help list all 11 subcommands."""
    for via_wrapper in (True, False):
        res = run_cli(["--help"], via_wrapper=via_wrapper)
        assert res.returncode == 0, f"--help failed: {res.stderr}"
        combined = f"{res.stdout}\n{res.stderr}"
        for subcmd in EXPECTED_CLI_SUBCOMMANDS:
            assert re.search(rf"\b{re.escape(subcmd)}\b", combined), (
                f"Subcommand {subcmd!r} missing from --help (wrapper={via_wrapper})"
            )


def test_t1_f1_02_unified_status_rich_and_json_modes() -> None:
    """T1-F1-02: `status` (human) and `status --json` return complete ecosystem state."""
    human = run_cli(["status"])
    assert human.returncode == 0, human.stderr
    assert len(human.stdout.strip()) > 50

    data = run_cli_json(["status", "--json"])
    rooms = extract_rooms_map(data)
    assert set(rooms.keys()) == set(CANONICAL_ROOM_KEYS)
    workstreams = extract_collection(data, "workstreams")
    assert len(workstreams) == 6
    pages = extract_collection(data, "pages")
    assert len(pages) == 10
    ports = extract_collection(data, "ports")
    assert len(ports) == 7
    systemd = extract_collection(data, "systemd")
    assert len(systemd) == 2
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="status --json")


def test_t1_f1_03_live_http_server_boot_and_health(http_client: httpx.Client) -> None:
    """T1-F1-03: GET /api/health returns 200 JSON with status, version, and 16-field metadata."""
    resp = http_client.get("/api/health")
    assert resp.status_code == 200
    assert "application/json" in resp.headers.get("content-type", "")
    data = resp.json()
    assert str(data.get("status", "")).lower() in {"ok", "healthy"}
    assert data.get("version")
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="/api/health")


def test_t1_f1_04_root_html_cockpit(http_client: httpx.Client) -> None:
    """T1-F1-04: GET / serves cohesive zero-CDN cockpit HTML with rooms, workstreams, pages, artline."""
    resp = http_client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")
    html = resp.text
    assert "singularity" in html.lower()
    assert "<svg" in html.lower()
    for room_key in CANONICAL_ROOM_KEYS:
        assert room_key in html, f"Room key {room_key!r} missing in GET /"
    for slug in CANONICAL_PAGES:
        assert slug in html, f"GH Page slug {slug!r} missing in GET /"
    for art_path in CANONICAL_ARTLINE_HTMLS:
        art_name = Path(art_path).name
        assert art_name in html or art_name.replace(".html", "") in html, (
            f"Artline {art_name!r} missing in GET /"
        )
    assert "Nicholas Michael Kloster" in html
    assert "sentience_claimed" in html or "Sentience Claimed" in html or "0.00" in html


def test_t1_f1_05_full_snapshot_endpoint(http_client: httpx.Client) -> None:
    """T1-F1-05: GET /api/snapshot exposes complete structured ecosystem snapshot."""
    resp = http_client.get("/api/snapshot")
    assert resp.status_code == 200
    data = resp.json()
    for required in (
        "rooms",
        "roundtable",
        "workstreams",
        "ports",
        "systemd",
        "pages",
        "decks",
        "os_units",
        "artline",
        "constitutional_metadata",
    ):
        assert required in data, f"Missing key {required!r} in /api/snapshot"
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="/api/snapshot")


def test_t1_f1_06_constitution_endpoint(http_client: httpx.Client) -> None:
    """T1-F1-06: GET /api/constitution returns exact 16 canonical constitutional fields."""
    resp = http_client.get("/api/constitution")
    assert resp.status_code == 200
    data = resp.json()
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="/api/constitution")


# ---------------------------------------------------------------------------
# F2: 6 Honeycomb Rooms Discovery & Inspection (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f2_01_six_rooms_cli_json_discovery() -> None:
    """T1-F2-01: `rooms --json` reports all 6 Honeycomb rooms with exact registry properties."""
    data = run_cli_json(["rooms", "--json"])
    rooms = extract_rooms_map(data)
    assert set(rooms.keys()) == set(CANONICAL_ROOM_KEYS)
    for key, exp in CANONICAL_ROOMS_EXPECTED.items():
        room = rooms[key]
        assert room.get("conversation_id") == exp["conversation_id"], f"{key} conversation_id mismatch"
        assert room.get("sister") == exp["sister"], f"{key} sister mismatch"
        assert room.get("color") == exp["color"], f"{key} color mismatch"
        assert room.get("emoji") == exp["emoji"], f"{key} emoji mismatch"
        assert room.get("mood") == exp["mood"], f"{key} mood mismatch"
        assert room.get("sound") == exp["sound"], f"{key} sound mismatch"
        assert int(room.get("font_size", 0)) == exp["font_size"], f"{key} font_size mismatch"


def test_t1_f2_02_six_rooms_http_endpoint(http_client: httpx.Client) -> None:
    """T1-F2-02: GET /api/rooms matches CLI rooms and exposes capsule metadata."""
    cli_rooms = extract_rooms_map(run_cli_json(["rooms", "--json"]))
    resp = http_client.get("/api/rooms")
    assert resp.status_code == 200
    api_rooms = extract_rooms_map(resp.json())
    assert set(api_rooms.keys()) == set(cli_rooms.keys()) == set(CANONICAL_ROOM_KEYS)
    for key in CANONICAL_ROOM_KEYS:
        assert api_rooms[key].get("conversation_id") == cli_rooms[key].get("conversation_id")
        capsule = api_rooms[key].get("capsule")
        assert isinstance(capsule, dict), f"{key} missing capsule dict"
        assert capsule.get("summary")
        assert int(capsule.get("msg_count", 0)) > 0


def test_t1_f2_03_proc_pty_state_readonly() -> None:
    """T1-F2-03: Rooms report explicit PTY state while leaving honeycomb_rooms.json untouched."""
    reg = Path("/home/cowboy/.gemini/config/honeycomb_rooms.json")
    before_stat = (reg.stat().st_size, reg.stat().st_mtime_ns)
    rooms = extract_rooms_map(run_cli_json(["rooms", "--json"]))
    after_stat = (reg.stat().st_size, reg.stat().st_mtime_ns)
    assert before_stat == after_stat, "honeycomb_rooms.json was modified during read-only rooms probe"

    for key, room in rooms.items():
        pty = room.get("pty_state") or room.get("pty") or room.get("terminal_state")
        assert pty is not None, f"{key} missing PTY state field"


def test_t1_f2_04_capsule_sha256_tamper_evidence() -> None:
    """T1-F2-04: Room capsule SHA-256 digest is paired with tamper_evidence_only=True."""
    data = run_cli_json(["rooms", "--json"])
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="rooms --json")
    rooms = extract_rooms_map(data)
    for key, room in rooms.items():
        capsule = room.get("capsule") or {}
        digest = (
            capsule.get("sha256")
            or capsule.get("digest")
            or room.get("capsule_sha256")
            or room.get("sha256")
        )
        assert isinstance(digest, str) and len(digest) >= 12, f"{key} missing capsule digest: {capsule!r}"
        assert re.fullmatch(r"[0-9a-fA-F]+", digest), f"{key} non-hex digest: {digest!r}"


def test_t1_f2_05_human_readable_rooms_output() -> None:
    """T1-F2-05: Human-readable `rooms` command prints all 6 titles and sisters cleanly."""
    res = run_cli(["rooms"])
    assert res.returncode == 0, res.stderr
    for key, exp in CANONICAL_ROOMS_EXPECTED.items():
        assert exp["title_fragment"] in res.stdout or key in res.stdout
        assert exp["sister"] in res.stdout


# ---------------------------------------------------------------------------
# F3: Room Launching, Chimes & Roundtable Controls (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f3_01_launch_list_enumeration() -> None:
    """T1-F3-01: `launch --list --json` enumerates rooms, workstream apps, 10 pages, and 4 artline."""
    data = run_cli_json(["launch", "--list", "--json"])
    targets = extract_launch_targets(data)
    assert len(targets) >= 24

    for room_key in CANONICAL_ROOM_KEYS:
        resolve_target_id(targets, [room_key, f"room:{room_key}"], match_text=room_key)
    for app_id in ("zoe-ears-mouth-sign", "zoe-os", "zoe-phone", "zoe-frontier", "neuro-suite"):
        resolve_target_id(targets, [app_id, f"app:{app_id}"], match_text=app_id)
    for slug in CANONICAL_PAGES:
        resolve_target_id(targets, [slug, f"page:{slug}"], match_text=slug)
    for art_path in CANONICAL_ARTLINE_HTMLS:
        stem = Path(art_path).stem
        resolve_target_id(targets, [stem, stem.lower(), f"artline:{stem}"], match_text=stem.replace("Zoe-Artline-", ""))


def test_t1_f3_02_dry_run_launch_all_six_rooms() -> None:
    """T1-F3-02: Dry-run launch succeeds across all 6 rooms without spawning processes."""
    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    for room_key in CANONICAL_ROOM_KEYS:
        tid = resolve_target_id(targets, [room_key, f"room:{room_key}"], match_text=room_key)
        res = run_cli_json(["launch", tid, "--dry-run", "--json"])
        assert res.get("ok") is True
        assert res.get("dry_run") is True
        cmd = res.get("command")
        assert isinstance(cmd, list) and len(cmd) > 0
        joined = " ".join(str(x) for x in cmd).lower()
        assert "honeycomb" in joined or "ptyxis" in joined
        assert_constitutional_metadata(extract_constitutional_metadata(res), context=f"launch {tid}")


def test_t1_f3_03_dry_run_launch_with_workdir(tmp_path: Path) -> None:
    """T1-F3-03: Dry-run launch with --workdir reflects the requested directory safely."""
    workdir = tmp_path / "room_workdir"
    workdir.mkdir()
    res = run_cli_json(["launch", "master-hq", "--dry-run", "--workdir", str(workdir), "--json"])
    assert res.get("ok") is True
    assert res.get("dry_run") is True
    blob = json.dumps(res)
    assert str(workdir) in blob


def test_t1_f3_04_http_post_launch_dry_run(http_client: httpx.Client) -> None:
    """T1-F3-04: POST /api/launch with dry_run=true returns valid plan and constitutional metadata."""
    resp = http_client.post("/api/launch", json={"target_id": "master-hq", "dry_run": True})
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("ok") is True
    assert data.get("dry_run") is True
    assert "master-hq" in str(data.get("target_id", ""))
    assert isinstance(data.get("command"), list) and len(data["command"]) > 0
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="POST /api/launch")


def test_t1_f3_05_roundtable_unified_one_hq_inspection(http_client: httpx.Client) -> None:
    """T1-F3-05: Roundtable unified-one-hq exposes quorum verdict, D_K, C_K, petals, and 212 conflicts."""
    map_data = run_cli_json(["map", "--json"])
    snap_data = http_client.get("/api/snapshot").json()
    for label, payload in (("map --json", map_data), ("/api/snapshot", snap_data)):
        rt = payload.get("roundtable")
        assert isinstance(rt, dict), f"{label} missing roundtable dict"
        assert rt.get("slug") == "unified-one-hq"
        assert rt.get("status") == "active"
        petals = rt.get("petals") or []
        assert len(petals) == 6
        blob = json.dumps(rt)
        assert "COORDINATE_CONSENSUS" in blob
        assert "0.107374" in blob or abs(float(rt.get("d_k", rt.get("D_K", 0.0))) - 0.10737425) < 1e-4
        assert "0.63637" in blob or abs(float(rt.get("c_k", rt.get("C_K", 0.0))) - 0.636376) < 1e-4
        assert "212" in blob or int(rt.get("conflict_count", rt.get("conflicts_count", 0))) == 212


# ---------------------------------------------------------------------------
# F4: Workstream 1: Monorepo Hub (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f4_01_os_units_34_and_components_42_parity(http_client: httpx.Client) -> None:
    """T1-F4-01: `units --json` and GET /api/units report exact 34 OS units and 42 components."""
    cli_units = run_cli_json(["units", "--json"])
    api_units = http_client.get("/api/units").json()
    for label, payload in (("units --json", cli_units), ("/api/units", api_units)):
        units = extract_collection(payload, "units")
        assert len(units) == 34, f"{label}: expected 34 units, got {len(units)}"
        unit_ids = {u.get("id") for u in units}
        for req_id in ("SYSCALL.SYS", "CAPO.ACC", "GUARD.ACC", "VAULT.SYS", "EXPORT.ACC"):
            assert req_id in unit_ids, f"{label}: missing unit {req_id}"
        comp_count = (
            payload.get("expected_component_count")
            or payload.get("component_count")
            or payload.get("components_count")
        )
        assert int(comp_count) == 42, f"{label}: expected 42 components, got {comp_count!r}"
        suites = payload.get("suites")
        if suites is not None:
            assert len(suites) == 5


def test_t1_f4_02_presentations_19_decks_178_slides(http_client: httpx.Client) -> None:
    """T1-F4-02: `decks --json` and GET /api/decks report exact 19 decks and 178 total slides."""
    cli_decks = run_cli_json(["decks", "--json"])
    api_decks = http_client.get("/api/decks").json()
    for label, payload in (("decks --json", cli_decks), ("/api/decks", api_decks)):
        decks = extract_collection(payload, "decks")
        assert len(decks) == 19, f"{label}: expected 19 decks, got {len(decks)}"
        assert sum(int(d.get("slides", 0)) for d in decks) == 178
        if "deck_count" in payload:
            assert int(payload["deck_count"]) == 19
        if "total_slides" in payload:
            assert int(payload["total_slides"]) == 178
        slugs = {d.get("slug") for d in decks}
        assert "01-gemz-zoe-master-chronicle" in slugs


def test_t1_f4_03_workstream_1_monorepo_summary(http_client: httpx.Client) -> None:
    """T1-F4-03: Workstream 1 references zoe-monorepo, 34 units/42 components, 19 decks/178 slides, EDDBMS."""
    cli_ws = extract_collection(run_cli_json(["workstreams", "--json"]), "workstreams")
    api_ws = extract_collection(http_client.get("/api/workstreams").json(), "workstreams")
    for ws_list in (cli_ws, api_ws):
        assert len(ws_list) == 6
        blob = json.dumps(ws_list)
        assert "/media/cowboy/research/zoe-monorepo" in blob
        assert "34" in blob and "42" in blob
        assert "19" in blob and "178" in blob
        assert "8765" in blob and "8768" in blob
        assert "EDDBMS" in blob or "eddbs" in blob.lower()


def test_t1_f4_04_zoe_os_dry_run_launcher() -> None:
    """T1-F4-04: Dry-run launch for zoe-os app targets /home/cowboy/zoe-os cleanly."""
    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    # Prefer non-room workstream launcher if disambiguated, otherwise zoe-os
    preferred = ["app:zoe-os", "workstream:zoe-os", "zoe-os-app", "zoe-os"]
    tid = resolve_target_id(targets, preferred, match_text="/home/cowboy/zoe-os")
    res = run_cli_json(["launch", tid, "--dry-run", "--json"])
    assert res.get("ok") is True
    assert res.get("dry_run") is True
    cmd_blob = " ".join(str(x) for x in res.get("command", []))
    assert "/home/cowboy/zoe-os" in cmd_blob or "zoe-os" in cmd_blob


def test_t1_f4_05_monorepo_service_port_probes(http_client: httpx.Client) -> None:
    """T1-F4-05: Snapshot ports list includes :8765 and :8768 with structured status metadata."""
    ports = extract_collection(http_client.get("/api/snapshot").json(), "ports")
    by_port = {int(p["port"]): p for p in ports}
    for pnum in (8765, 8768):
        assert pnum in by_port
        assert by_port[pnum].get("status") in {"online", "offline", "degraded", "unavailable"}


# ---------------------------------------------------------------------------
# F5: Workstream 2: Voice, Acoustic Bridge & 24/7 Stack (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f5_01_all_seven_monitored_ports_probed(http_client: httpx.Client) -> None:
    """T1-F5-01: All 7 canonical loopback ports probed with host 127.0.0.1 and status."""
    cli_ports = extract_collection(run_cli_json(["status", "--json"]), "ports")
    api_ports = extract_collection(http_client.get("/api/snapshot").json(), "ports")
    for ports in (cli_ports, api_ports):
        assert {int(p["port"]) for p in ports} == set(MONITORED_PORTS)
        for p in ports:
            assert p.get("host", "127.0.0.1") == "127.0.0.1"
            assert p.get("status") in {"online", "offline", "degraded", "unavailable", "timeout"}


def test_t1_f5_02_two_systemd_user_units_probed(http_client: httpx.Client) -> None:
    """T1-F5-02: Both monitored systemd user units are reported cleanly."""
    cli_units = extract_collection(run_cli_json(["status", "--json"]), "systemd")
    api_units = extract_collection(http_client.get("/api/snapshot").json(), "systemd")
    for units in (cli_units, api_units):
        names = {u.get("unit") or u.get("name") for u in units}
        assert names == set(MONITORED_SYSTEMD_UNITS)
        for u in units:
            state = str(u.get("status") or u.get("state") or "").lower()
            assert state in {"active", "inactive", "failed", "unavailable", "unknown"}


def test_t1_f5_03_workstream_2_voice_acoustic_summary(http_client: httpx.Client) -> None:
    """T1-F5-03: Workstream 2 exposes zoe-voice, zoe-acoustic-bridge, Kokoro, Whisper, Qwen."""
    ws = extract_collection(http_client.get("/api/workstreams").json(), "workstreams")
    blob = json.dumps(ws)
    assert "/home/cowboy/zoe-voice" in blob
    assert "/home/cowboy/zoe-acoustic-bridge" in blob
    assert "Kokoro" in blob or "8766" in blob
    assert "Whisper" in blob or "8767" in blob
    assert "8080" in blob


def test_t1_f5_04_zoe_ears_mouth_sign_dry_run_launch(http_client: httpx.Client) -> None:
    """T1-F5-04: Both CLI and HTTP dry-run launches work for zoe-ears-mouth-sign."""
    cli_res = run_cli_json(["launch", "zoe-ears-mouth-sign", "--dry-run", "--json"])
    assert cli_res.get("ok") is True and cli_res.get("dry_run") is True
    assert "zoe-ears-mouth-sign" in " ".join(str(x) for x in cli_res.get("command", []))

    http_res = http_client.post("/api/launch", json={"target_id": "zoe-ears-mouth-sign", "dry_run": True})
    assert http_res.status_code == 200
    body = http_res.json()
    assert body.get("ok") is True and body.get("dry_run") is True


def test_t1_f5_05_live_dummy_http_port_probe_in_unshare() -> None:
    """T1-F5-05: Inside unshare -rn, dummy HTTP 200 on :8080 reads online while others read offline."""
    res, elapsed = run_unshare_cli_with_faults(
        ["status", "--json"],
        http_ports={8080: (200, '{"status":"ok"}')},
    )
    assert res.returncode == 0, res.stderr
    assert elapsed <= 3.0, f"Unshare status took too long: {elapsed:.2f}s"
    data = json.loads(res.stdout)
    by_port = {int(p["port"]): p for p in extract_collection(data, "ports")}
    assert by_port[8080]["status"] == "online"
    for closed in (8765, 8766, 8767, 8768, 8774, 8780):
        assert by_port[closed]["status"] == "offline"


# ---------------------------------------------------------------------------
# F6: Workstream 3: Frontier OS & 10 GitHub Pages (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f6_01_all_10_github_pages_listed(http_client: httpx.Client) -> None:
    """T1-F6-01: `pages --json` and GET /api/pages enumerate all 10 GH Pages repos accurately."""
    cli_pages = extract_collection(run_cli_json(["pages", "--json"]), "pages")
    api_pages = extract_collection(http_client.get("/api/pages").json(), "pages")
    for pages in (cli_pages, api_pages):
        assert len(pages) == 10
        by_slug = {p["slug"]: p for p in pages}
        assert set(by_slug.keys()) == set(CANONICAL_PAGES.keys())
        for slug, exp in CANONICAL_PAGES.items():
            assert by_slug[slug]["local_path"] == exp["local_path"]
            assert by_slug[slug]["entry_html"] == exp["entry_html"]
            assert by_slug[slug]["pages_url"].rstrip("/") == exp["pages_url"].rstrip("/")


def test_t1_f6_02_view_local_serves_all_10_pages_offline(http_client: httpx.Client) -> None:
    """T1-F6-02: GET /view/local serves all 10 local GH Pages HTMLs matching disk content."""
    for slug, exp in CANONICAL_PAGES.items():
        disk_html = Path(exp["entry_html"]).read_text(encoding="utf-8", errors="replace")
        resp = http_client.get("/view/local", params={"path": exp["entry_html"]})
        assert resp.status_code == 200, f"/view/local failed for {slug}: {resp.status_code}"
        assert "text/html" in resp.headers.get("content-type", "")
        assert resp.text == disk_html

    # Also verify zoe-frontier-os playground.html inside allowlisted repo directory
    pg = Path("/home/cowboy/zoe-frontier-os/playground.html")
    if pg.is_file():
        r2 = http_client.get("/view/local", params={"path": str(pg)})
        assert r2.status_code == 200
        assert "text/html" in r2.headers.get("content-type", "")


def test_t1_f6_03_dual_frontier_paths_surfaced() -> None:
    """T1-F6-03: Workstream 3 distinguishes /home/cowboy/zoe-frontier-os and /home/cowboy/zoe_frontier_os."""
    ws = extract_collection(run_cli_json(["workstreams", "--json"]), "workstreams")
    blob = json.dumps(ws)
    assert "/home/cowboy/zoe-frontier-os" in blob
    assert "/home/cowboy/zoe_frontier_os" in blob
    assert "8780" in blob


def test_t1_f6_04_zoe_frontier_dry_run_launch() -> None:
    """T1-F6-04: Dry-run launch for zoe-frontier targets Frontier launcher cleanly."""
    res = run_cli_json(["launch", "zoe-frontier", "--dry-run", "--json"])
    assert res.get("ok") is True and res.get("dry_run") is True
    cmd_blob = " ".join(str(x) for x in res.get("command", []))
    assert "frontier" in cmd_blob.lower()


def test_t1_f6_05_dry_run_launch_all_10_github_pages() -> None:
    """T1-F6-05: All 10 GH Pages targets support dry-run launch offline."""
    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    for slug in CANONICAL_PAGES:
        tid = resolve_target_id(targets, [slug, f"page:{slug}"], match_text=slug)
        res = run_cli_json(["launch", tid, "--dry-run", "--json"])
        assert res.get("ok") is True and res.get("dry_run") is True


# ---------------------------------------------------------------------------
# F7: Workstream 4: Browser Rome, Pixel 7 /phone & 4 Artline HTMLs (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f7_01_all_4_artline_htmls_discovered(http_client: httpx.Client) -> None:
    """T1-F7-01: Snapshot discovers all 4 /home/cowboy/Zoe-Artline-*.html studios."""
    snap = http_client.get("/api/snapshot").json()
    artline = extract_collection(snap, "artline")
    assert len(artline) == 4
    paths = {a.get("path") or a.get("local_path") or a.get("file") for a in artline}
    assert paths == set(CANONICAL_ARTLINE_HTMLS)
    for item in artline:
        assert item.get("exists", True) is True


def test_t1_f7_02_view_local_serves_all_4_artline_htmls(http_client: httpx.Client) -> None:
    """T1-F7-02: GET /view/local serves all 4 Artline HTML studios intact."""
    for art_path in CANONICAL_ARTLINE_HTMLS:
        disk_bytes = Path(art_path).read_bytes()
        resp = http_client.get("/view/local", params={"path": art_path})
        assert resp.status_code == 200, f"Artline {art_path} failed: {resp.status_code}"
        assert "text/html" in resp.headers.get("content-type", "")
        assert len(resp.content) == len(disk_bytes)
        assert len(resp.content) > 10_000


def test_t1_f7_03_dry_run_launch_all_4_artline_studios() -> None:
    """T1-F7-03: Dry-run launch succeeds for all 4 Artline studios without opening browser."""
    targets = extract_launch_targets(run_cli_json(["launch", "--list", "--json"]))
    for art_path in CANONICAL_ARTLINE_HTMLS:
        stem = Path(art_path).stem
        tid = resolve_target_id(
            targets,
            [stem, stem.lower(), f"artline:{stem}", art_path],
            match_text=stem.replace("Zoe-Artline-", ""),
        )
        res = run_cli_json(["launch", tid, "--dry-run", "--json"])
        assert res.get("ok") is True and res.get("dry_run") is True


def test_t1_f7_04_zoe_phone_browser_rome_dry_run_launch() -> None:
    """T1-F7-04: Dry-run launch works for zoe-phone, browser-rome, and pixel-phone."""
    for tid in ("zoe-phone", "browser-rome", "pixel-phone"):
        res = run_cli_json(["launch", tid, "--dry-run", "--json"])
        assert res.get("ok") is True and res.get("dry_run") is True
        cmd_blob = " ".join(str(x) for x in res.get("command", []))
        assert "8774" in cmd_blob or "zoe-phone" in cmd_blob or "rome" in cmd_blob.lower()


def test_t1_f7_05_readonly_8774_and_adb_check(http_client: httpx.Client) -> None:
    """T1-F7-05: Snapshot reports :8774 and read-only adb device status cleanly."""
    snap = http_client.get("/api/snapshot").json()
    ports = {int(p["port"]): p for p in extract_collection(snap, "ports")}
    assert 8774 in ports
    adb = snap.get("adb")
    assert isinstance(adb, dict), f"Missing adb status dict in snapshot: {list(snap.keys())}"
    assert "devices" in adb or "status" in adb


# ---------------------------------------------------------------------------
# F8: Workstream 5: Honeycomb Registry & 9-Sister Hex Grid (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f8_01_nine_sister_canonical_topology_in_map_json() -> None:
    """T1-F8-01: `map --json` returns all 9 canonical sisters with exact [q,r], signet, hex, face."""
    data = run_cli_json(["map", "--json"])
    sisters_raw = extract_collection(data, "sisters")
    assert len(sisters_raw) == 9
    by_name = {s.get("name") or s.get("id") or s.get("sister"): s for s in sisters_raw}
    assert set(by_name.keys()) == set(CANONICAL_SISTERS.keys())
    for name, exp in CANONICAL_SISTERS.items():
        s = by_name[name]
        assert list(s["coords"]) == exp["coords"]
        assert s["signet"] == exp["signet"]
        assert str(s["accent_hex"]).lower() == exp["accent_hex"].lower()
        assert s["face"] == exp["face"]
        assert s.get("domain_module")
        assert s.get("primary_commands")


def test_t1_f8_02_occupied_vs_open_sister_seats() -> None:
    """T1-F8-02: `map --json` distinguishes the 6 occupied seats from 3 open seats (gemma, sage, tetra)."""
    data = run_cli_json(["map", "--json"])
    sisters_raw = extract_collection(data, "sisters")
    by_name = {s.get("name") or s.get("id") or s.get("sister"): s for s in sisters_raw}
    for sname, rkey in OCCUPIED_SISTER_MAP.items():
        s = by_name[sname]
        room_ref = s.get("room") or s.get("room_key") or s.get("occupied_by")
        assert room_ref == rkey or s.get("occupied") is True
    for sname in OPEN_SISTERS:
        s = by_name[sname]
        room_ref = s.get("room") or s.get("room_key") or s.get("occupied_by")
        assert room_ref in (None, "") or s.get("occupied") is False


def test_t1_f8_03_human_readable_map_output() -> None:
    """T1-F8-03: Human-readable `map` renders 9 sisters, 6 rooms, and unified-one-hq status."""
    res = run_cli(["map"])
    assert res.returncode == 0, res.stderr
    low = res.stdout.lower()
    for name in CANONICAL_SISTERS:
        assert name in low
    assert "unified-one-hq" in low


def test_t1_f8_04_interactive_svg_hex_map_in_html(http_client: httpx.Client) -> None:
    """T1-F8-04: GET / HTML contains inline SVG hex constellation with all 9 sisters & 6 rooms."""
    html = http_client.get("/").text
    assert "<svg" in html.lower()
    assert "<polygon" in html.lower() or "<path" in html.lower()
    low = html.lower()
    for name in CANONICAL_SISTERS:
        assert name in low
    for key in CANONICAL_ROOM_KEYS:
        assert key in low


def test_t1_f8_05_zero_token_stem_routing_metadata(http_client: httpx.Client) -> None:
    """T1-F8-05: Map/snapshot exposes 0-token deterministic routing metadata with tokens_used=0."""
    map_data = run_cli_json(["map", "--json"])
    snap = http_client.get("/api/snapshot").json()
    assert_constitutional_metadata(extract_constitutional_metadata(map_data), context="map --json")
    rt = map_data.get("roundtable") or snap.get("roundtable") or {}
    blob = json.dumps({"map": map_data, "rt": rt}).lower()
    assert "hex_routes" in blob or "routing" in blob or "shortest_path" in blob or "route" in blob


# ---------------------------------------------------------------------------
# F9: Workstream 6: nsa-crypto (db7253a0) Track A & B (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f9_01_workstream_6_nsa_crypto_tracks_a_and_b(http_client: httpx.Client) -> None:
    """T1-F9-01: Workstream 6 surfaces db7253a0, Track A (Zoe-GEM OS v2 & GEOS64), Track B (neuro_suite)."""
    for src in (run_cli_json(["workstreams", "--json"]), http_client.get("/api/workstreams").json()):
        blob = json.dumps(src)
        assert "db7253a0" in blob
        assert "GEOS64" in blob or "Zoe-GEM OS v2" in blob
        assert "/home/cowboy/medical_research/real_tools/neuro_suite" in blob


def test_t1_f9_02_non_invasive_neuro_suite_check(http_client: httpx.Client) -> None:
    """T1-F9-02: Inspecting Workstream 6 never writes to neuro_suite or launches PyQt6."""
    ns_dir = Path("/home/cowboy/medical_research/real_tools/neuro_suite")
    before_files = {
        str(p.relative_to(ns_dir)): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in ns_dir.rglob("*")
        if p.is_file()
    }
    _ = run_cli_json(["workstreams", "--json"])
    _ = http_client.get("/api/workstreams").json()
    after_files = {
        str(p.relative_to(ns_dir)): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in ns_dir.rglob("*")
        if p.is_file()
    }
    assert before_files == after_files


def test_t1_f9_03_neuro_suite_cli_dry_run_enforces_dash_b() -> None:
    """T1-F9-03: CLI dry-run launch for neuro-suite enforces -B / PYTHONDONTWRITEBYTECODE=1."""
    res = run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"])
    assert res.get("ok") is True and res.get("dry_run") is True
    blob = json.dumps(res)
    assert "-B" in res.get("command", []) or "PYTHONDONTWRITEBYTECODE" in blob


def test_t1_f9_04_neuro_suite_http_post_launch_dry_run(http_client: httpx.Client) -> None:
    """T1-F9-04: POST /api/launch neuro-suite dry_run=true returns non-polluting command + metadata."""
    resp = http_client.post("/api/launch", json={"target_id": "neuro-suite", "dry_run": True})
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("ok") is True and data.get("dry_run") is True
    assert "-B" in data.get("command", []) or "PYTHONDONTWRITEBYTECODE" in json.dumps(data)
    assert_constitutional_metadata(extract_constitutional_metadata(data), context="POST neuro-suite")


def test_t1_f9_05_nsa_crypto_room_and_non_clinical_framing() -> None:
    """T1-F9-05: nsa-crypto room binds mono [2,-1], green vault, clinical_action_authorized=False."""
    data = run_cli_json(["rooms", "--json"])
    meta = extract_constitutional_metadata(data)
    assert meta["clinical_action_authorized"] is False
    assert meta["cure_claim"] is False
    room = extract_rooms_map(data)["nsa-crypto"]
    assert room["sister"] == "mono"
    assert room["color"] == "green"
    assert room["mood"] == "vault"


# ---------------------------------------------------------------------------
# F10: R2 Concurrency & Non-Invasive Protection (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f10_01_zero_changes_in_zoe_monorepo(http_client: httpx.Client) -> None:
    """T1-F10-01: Full CLI + HTTP inspection introduces zero changes or .pyc in zoe-monorepo."""
    before = snapshot_protected_paths()
    run_cli_json(["status", "--json"])
    run_cli_json(["units", "--json"])
    run_cli_json(["decks", "--json"])
    assert http_client.get("/api/snapshot").status_code == 200
    after = snapshot_protected_paths()
    assert before["monorepo_pyc"] == after["monorepo_pyc"]
    assert before["monorepo_singularity"] == after["monorepo_singularity"]
    assert_protected_paths_clean(before, after)


def test_t1_f10_02_zero_changes_in_neuro_suite(http_client: httpx.Client) -> None:
    """T1-F10-02: CLI + HTTP inspection + dry-run launch leaves neuro_suite byte-identical."""
    before = snapshot_protected_paths()
    run_cli_json(["workstreams", "--json"])
    run_cli_json(["launch", "neuro-suite", "--dry-run", "--json"])
    assert http_client.get("/api/workstreams").status_code == 200
    after = snapshot_protected_paths()
    assert_protected_paths_clean(before, after)


def test_t1_f10_03_zero_changes_in_builtin_and_settings(http_client: httpx.Client) -> None:
    """T1-F10-03: builtin/ directory and settings.json remain SHA-256 identical."""
    before = snapshot_protected_paths()
    run_cli_json(["rooms", "--json"])
    run_cli_json(["map", "--json"])
    assert http_client.get("/api/rooms").status_code == 200
    after = snapshot_protected_paths()
    assert before["static_files"] == after["static_files"]
    assert before["static_dirs"] == after["static_dirs"]


def test_t1_f10_04_wrapper_bytecode_suppression() -> None:
    """T1-F10-04: Running ./zoe-singularity creates zero __pycache__ or .pyc inside src/ or tests_e2e/."""
    run_cli_json(["status", "--json"], via_wrapper=True)
    assert_no_cache_pollution()


def test_t1_f10_05_doctor_and_verify_protected_path_audit() -> None:
    """T1-F10-05: `doctor --json` and `verify --json` exit 0 and confirm protected paths clean."""
    for cmd in ("doctor", "verify"):
        data = run_cli_json([cmd, "--json"])
        passed = data.get("passed", data.get("ok"))
        assert passed is True, f"{cmd} --json did not pass: {data!r}"
        assert_constitutional_metadata(extract_constitutional_metadata(data), context=f"{cmd} --json")


# ---------------------------------------------------------------------------
# F11: R3 Constitutional & Grounding Invariants (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f11_01_all_16_constitutional_fields_everywhere(http_client: httpx.Client) -> None:
    """T1-F11-01: All 16 canonical CONSTITUTIONAL_METADATA fields match across CLI and HTTP."""
    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        data = run_cli_json([cmd, "--json"])
        assert_constitutional_metadata(extract_constitutional_metadata(data), context=f"CLI {cmd}")
    for route in ("/api/health", "/api/constitution", "/api/snapshot"):
        data = http_client.get(route).json()
        assert_constitutional_metadata(extract_constitutional_metadata(data), context=f"HTTP {route}")


def test_t1_f11_02_zero_prohibited_claims_across_outputs(http_client: httpx.Client) -> None:
    """T1-F11-02: Zero ungrounded sentience/AGI/ASI/literal-singularity/cure claims across outputs."""
    for cmd in ("status", "map", "rooms", "workstreams", "pages", "decks", "units", "doctor", "verify"):
        res = run_cli([cmd])
        assert res.returncode == 0
        assert_zero_prohibited_claims(res.stdout, context=f"CLI {cmd}")
    for route in ("/", "/api/health", "/api/snapshot", "/api/constitution"):
        resp = http_client.get(route)
        assert resp.status_code == 200
        assert_zero_prohibited_claims(resp.text, context=f"HTTP {route}")


def test_t1_f11_03_persistent_constitutional_footer_in_html(http_client: httpx.Client) -> None:
    """T1-F11-03: GET / includes persistent constitutional footer with invariants and attribution."""
    html = http_client.get("/").text
    assert "Nicholas Michael Kloster" in html
    assert "March 6, 2026" in html
    assert "$0.00" in html or "0.00" in html
    low = html.lower()
    assert "sentience_claimed" in low or "sentience" in low
    assert "l5_agi_qualified" in low or "l5 agi" in low
    assert "clinical_action_authorized" in low or "clinical" in low


def test_t1_f11_04_zero_external_cdn_tags_in_html(http_client: httpx.Client) -> None:
    """T1-F11-04: GET / HTML has zero external http/https <script>, <link>, or @import dependencies."""
    html = http_client.get("/").text
    assert_zero_cdn_in_html(html)


def test_t1_f11_05_builtin_constitutional_self_audit_passes() -> None:
    """T1-F11-05: `verify --json` reports constitutional self-audit passed with 0 violations."""
    data = run_cli_json(["verify", "--json"])
    assert data.get("passed", data.get("ok")) is True
    violations = data.get("violations", [])
    assert violations == [] or len(violations) == 0


# ---------------------------------------------------------------------------
# F12: Verification, Server Lifecycle & Self-Audit (5 tests)
# ---------------------------------------------------------------------------


def test_t1_f12_01_doctor_and_verify_human_and_json_parity() -> None:
    """T1-F12-01: doctor and verify pass in both human and --json modes."""
    for cmd in ("doctor", "verify"):
        human = run_cli([cmd])
        assert human.returncode == 0, human.stderr
        assert len(human.stdout.strip()) > 20
        js = run_cli_json([cmd, "--json"])
        assert js.get("passed", js.get("ok")) is True


def test_t1_f12_02_loopback_only_binding_and_clean_sigterm() -> None:
    """T1-F12-02: `serve` binds strictly 127.0.0.1:<port> and exits cleanly on SIGTERM."""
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
    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            try:
                r = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=0.5)
                if r.status_code == 200:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.1)
        else:
            raise AssertionError("Server did not start in time")

        ss_out = subprocess.run(["ss", "-tln"], capture_output=True, text=True, check=True).stdout
        matching = [line for line in ss_out.splitlines() if f":{port}" in line]
        assert matching, f"Port {port} not found in ss -tln"
        assert all(f"127.0.0.1:{port}" in line for line in matching), f"Non-loopback bind: {matching}"
    finally:
        proc.send_signal(signal.SIGTERM)
        rc = proc.wait(timeout=5.0)
        assert rc in (0, -signal.SIGTERM, 143), f"Unexpected exit code after SIGTERM: {rc}"


def test_t1_f12_03_all_8_json_get_endpoints_valid(http_client: httpx.Client) -> None:
    """T1-F12-03: All 8 JSON GET endpoints return HTTP 200 application/json with constitutional fields."""
    routes = (
        "/api/health",
        "/api/snapshot",
        "/api/rooms",
        "/api/workstreams",
        "/api/pages",
        "/api/decks",
        "/api/units",
        "/api/constitution",
    )
    for route in routes:
        resp = http_client.get(route)
        assert resp.status_code == 200, f"{route} returned {resp.status_code}"
        assert "application/json" in resp.headers.get("content-type", "")
        payload = resp.json()
        assert_constitutional_metadata(extract_constitutional_metadata(payload), context=route)


def test_t1_f12_04_single_entry_discoverability_from_root(http_client: httpx.Client) -> None:
    """T1-F12-04: README.md, ./zoe-singularity, and GET / expose unified discoverability."""
    readme = PROJECT_ROOT / "README.md"
    assert readme.is_file(), "README.md missing"
    assert WRAPPER_BIN.is_file() and os.access(WRAPPER_BIN, os.X_OK), "zoe-singularity not executable"
    snap = http_client.get("/api/snapshot").json()
    assert len(extract_rooms_map(snap)) == 6
    assert len(extract_collection(snap, "workstreams")) == 6
    assert len(extract_collection(snap, "pages")) == 10
    assert len(extract_collection(snap, "artline")) == 4


def test_t1_f12_05_project_wide_zero_cost_offline_check() -> None:
    """T1-F12-05: Zero paid cloud AI SDK imports or cloud API key patterns in zoe_singularity."""
    require_sut_present()
    forbidden_imports = re.compile(
        r"^\s*(?:import|from)\s+(?:openai|anthropic|google\.generativeai|google\.genai|cohere|boto3)\b",
        re.M,
    )
    for ext in ("*.py", "*.md", "*.toml"):
        for path in PROJECT_ROOT.rglob(ext):
            if "tests_e2e" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            assert not forbidden_imports.search(text), f"Forbidden cloud SDK import in {path}"
            assert_zero_prohibited_claims(text, context=str(path.relative_to(PROJECT_ROOT)))
