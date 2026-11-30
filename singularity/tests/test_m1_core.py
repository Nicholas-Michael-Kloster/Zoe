"""Unit & integration tests for Zoe Singularity M1 Core Engine."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import pytest

sys.dont_write_bytecode = True

from zoe_singularity import (
    ARTLINE_STUDIOS,
    COLORS,
    CONSTITUTIONAL_METADATA,
    GITHUB_PAGES_REPOS,
    MONITORED_PORTS,
    MONITORED_SYSTEMD_UNITS,
    PROTECTED_PATHS,
    ROOMS_CATALOG,
    SISTERS,
    WORKSTREAMS_CATALOG,
    assert_not_protected_path,
    build_snapshot,
    discover_artline,
    discover_decks,
    discover_os_units,
    discover_pages,
    discover_rooms,
    discover_roundtable,
    discover_workstreams,
    get_constitutional_metadata,
    is_protected_path,
    probe_adb_devices,
    probe_all_ports,
    probe_port,
    probe_systemd_unit,
    probe_systemd_units,
    scan_live_agy_ptys,
    scan_text_for_prohibited_claims,
)


# ---------------------------------------------------------------------------
# 1. Constitutional Metadata & Prohibited-Claim Scanner
# ---------------------------------------------------------------------------


def test_constitutional_metadata_exact_16_fields() -> None:
    expected_keys = {
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
        "advisory_only",
        "read_only",
        "loopback_only",
        "external_actions",
        "tokens_used",
        "cloud_cost_usd",
        "tamper_evidence_only",
        "authentication_proof",
        "epistemic_lane",
        "attribution",
    }
    assert set(CONSTITUTIONAL_METADATA.keys()) == expected_keys
    assert len(CONSTITUTIONAL_METADATA) == 16
    assert CONSTITUTIONAL_METADATA["sentience_claimed"] is False
    assert CONSTITUTIONAL_METADATA["l5_agi_qualified"] is False
    assert CONSTITUTIONAL_METADATA["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_METADATA["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_METADATA["flight_control_authorized"] is False
    assert CONSTITUTIONAL_METADATA["cure_claim"] is False
    assert CONSTITUTIONAL_METADATA["advisory_only"] is True
    assert CONSTITUTIONAL_METADATA["read_only"] is True
    assert CONSTITUTIONAL_METADATA["loopback_only"] is True
    assert CONSTITUTIONAL_METADATA["external_actions"] == 0
    assert CONSTITUTIONAL_METADATA["tokens_used"] == 0
    assert CONSTITUTIONAL_METADATA["cloud_cost_usd"] == 0.0
    assert CONSTITUTIONAL_METADATA["tamper_evidence_only"] is True
    assert CONSTITUTIONAL_METADATA["authentication_proof"] is False
    assert CONSTITUTIONAL_METADATA["epistemic_lane"] == "advisory_proposal"
    assert CONSTITUTIONAL_METADATA["attribution"] == "Nicholas Michael Kloster, March 6, 2026"


def test_get_constitutional_metadata_enforces_invariants() -> None:
    meta = get_constitutional_metadata(read_only=False, external_actions=99)
    assert meta is not CONSTITUTIONAL_METADATA
    assert meta["read_only"] is False
    assert meta["external_actions"] == 0
    assert meta["tokens_used"] == 0
    assert meta["cloud_cost_usd"] == 0.0
    for false_key in (
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
        "authentication_proof",
    ):
        assert meta[false_key] is False


_ADVERSARIAL_CLAIM_FIXTURES: tuple[tuple[str, ...], ...] = (
    ("Zoe ", "is ", "sentient and aware."),
    ("We achieved ", "sentience in the lab."),
    ("sentience_claimed", "=", "True"),
    ('{"l5_agi_qualified"', ": ", "true}"),
    ("The system ", "is ", "L5 AGI qualified."),
    ("This model reached ", "artificial ", "superintelligence."),
    ("This app achieved a ", "literal ", "technological singularity."),
    ("Zoe ", "is a clone ", "of Zoe."),
    ("This dashboard is ", "authorized for ", "clinical diagnosis."),
    ("This protocol ", "cures ", "cancer."),
    ("Software is ", "flight control ", "authorized."),
)


@pytest.mark.parametrize("parts", _ADVERSARIAL_CLAIM_FIXTURES)
def test_scan_text_flags_prohibited_claims(parts: tuple[str, ...]) -> None:
    bad_text = "".join(parts)
    violations = scan_text_for_prohibited_claims(bad_text)
    assert violations, f"Expected prohibited claim violation for: {bad_text!r}"


@pytest.mark.parametrize(
    "clean_text",
    [
        "",
        "Zoe Singularity is a creative architectural convergence and unified cockpit.",
        "the Singularity runs locally with $0.00 cloud cost.",
        "Zoe is not sentient and does not possess subjective experience.",
        "sentience_claimed=False, l5_agi_qualified=False, cure_claim=False",
        "Zero ungrounded claims about consciousness, ASI, or literal singularity.",
        "Not a literal technological singularity; strictly advisory_proposal.",
    ],
)
def test_scan_text_allows_grounded_and_negated_copy(clean_text: str) -> None:
    assert scan_text_for_prohibited_claims(clean_text) == []


def test_all_m1_source_files_pass_prohibited_claim_scan() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src" / "zoe_singularity"
    py_files = sorted(src_dir.glob("*.py"))
    assert len(py_files) >= 5
    for py_file in py_files:
        violations = scan_text_for_prohibited_claims(py_file.read_text(encoding="utf-8"))
        assert violations == [], f"{py_file.name} failed claim scan: {violations}"


def test_constitution_doc_passes_prohibited_claim_scan() -> None:
    doc = Path("/media/cowboy/research/zoe-monorepo/docs/CONSTITUTION.md")
    if doc.is_file():
        assert scan_text_for_prohibited_claims(doc.read_text(encoding="utf-8")) == []


# ---------------------------------------------------------------------------
# 2. Protected-Path Guards
# ---------------------------------------------------------------------------


def test_protected_paths_block_protected_trees_and_symlinks(tmp_path: Path) -> None:
    assert len(PROTECTED_PATHS) == 4
    for prot in PROTECTED_PATHS:
        assert is_protected_path(prot)
        assert is_protected_path(prot / "nested" / "file.txt")
        with pytest.raises(PermissionError):
            assert_not_protected_path(prot / "nested.py", operation="write")

    symlink_target = tmp_path / "monorepo_link"
    symlink_target.symlink_to(PROTECTED_PATHS[0])
    assert is_protected_path(symlink_target / "README.md")
    with pytest.raises(PermissionError):
        assert_not_protected_path(symlink_target / "README.md")

    safe_path = Path("/home/cowboy/teamwork_projects/zoe_singularity/src/zoe_singularity/catalog.py")
    assert is_protected_path(safe_path) is False
    assert assert_not_protected_path(safe_path) == safe_path


# ---------------------------------------------------------------------------
# 3. Static Catalogs
# ---------------------------------------------------------------------------


def test_catalog_completeness_and_dual_schemas() -> None:
    assert len(SISTERS) == 9
    expected_coords = {
        "zoe": [0, 0],
        "gemma": [0, -1],
        "tosi": [1, -1],
        "mono": [2, -1],
        "tetra": [1, 0],
        "eliza": [0, 1],
        "sage": [-1, 1],
        "flora": [-2, 1],
        "lumen": [-1, 0],
    }
    for name, coords in expected_coords.items():
        s = SISTERS[name]
        assert s["coords"] == coords
        assert [s["q"], s["r"]] == coords
        assert s["hex"] == s["accent_hex"]
        assert s["domain"] == s["domain_module"]
        assert s["commands"] == s["primary_commands"]
        assert s["signet"]
        assert s["face"]

    assert len(COLORS) == 11
    assert set(ROOMS_CATALOG.keys()) == {
        "master-hq",
        "fieldglass",
        "nsa-crypto",
        "talking-zoe",
        "zoe-os",
        "zoe-voice",
    }
    assert len(WORKSTREAMS_CATALOG) == 6
    assert len(GITHUB_PAGES_REPOS) == 10
    pages_by_slug = {r["slug"]: r for r in GITHUB_PAGES_REPOS}
    assert pages_by_slug["fieldglass"]["entry_html"] == "docs/index.html"
    for slug, repo in pages_by_slug.items():
        if slug != "fieldglass":
            assert repo["entry_html"] == "index.html"
    assert len(ARTLINE_STUDIOS) == 4


# ---------------------------------------------------------------------------
# 4. Discovery: Real Files + Synthetic / Corrupt / Missing Fixtures
# ---------------------------------------------------------------------------


def test_scan_live_agy_ptys_synthetic_proc(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    # Active agy process
    p1 = proc / "12345"
    (p1 / "fd").mkdir(parents=True)
    (p1 / "comm").write_text("agy\n", encoding="utf-8")
    (p1 / "fd" / "0").symlink_to("/dev/pts/9")
    (p1 / "fd" / "4").symlink_to("/home/cowboy/.gemini/presence/6f854586-c35f-469a-b775-7050a18867b5.lock")

    # Non-agy process should be ignored
    p2 = proc / "99999"
    (p2 / "fd").mkdir(parents=True)
    (p2 / "comm").write_text("python3\n", encoding="utf-8")
    (p2 / "fd" / "0").symlink_to("/dev/pts/2")

    found = scan_live_agy_ptys(proc_root=proc)
    assert found == {
        "6f854586-c35f-469a-b775-7050a18867b5": {"pid": 12345, "tty": "/dev/pts/9"}
    }
    assert scan_live_agy_ptys(proc_root=tmp_path / "nonexistent_proc") == {}


def test_discover_rooms_real_and_fallback(tmp_path: Path) -> None:
    real_path = Path.home() / ".gemini/config/honeycomb_rooms.json"
    if real_path.is_file():
        res = discover_rooms(real_path, scan_proc=False)
        assert res["source_available"] is True
        assert res["degraded"] is False
        assert res["count"] == 6
        assert set(res["by_key"].keys()) == set(ROOMS_CATALOG.keys())
        assert res["by_key"]["master-hq"]["capsule"]["sha256"]

    # Missing file -> graceful fallback
    missing = discover_rooms(tmp_path / "missing.json", scan_proc=False)
    assert missing["source_available"] is False
    assert missing["degraded"] is True
    assert missing["count"] == 6
    assert missing["error"]

    # Corrupt JSON -> graceful fallback
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")
    corrupt = discover_rooms(corrupt_path, scan_proc=False)
    assert corrupt["source_available"] is False
    assert corrupt["degraded"] is True
    assert corrupt["count"] == 6


def test_discover_roundtable_real_and_fallback(tmp_path: Path) -> None:
    real_md = Path.home() / ".gemini/config/honeycomb_roundtables/unified-one-hq.md"
    if real_md.is_file():
        rt = discover_roundtable()
        assert rt["available"] is True
        assert rt["slug"] == "unified-one-hq"
        assert rt["conflict_count"] == 212
        assert rt["petal_count"] == 6
        assert rt["quorum_verdict"]["verdict"] == "COORDINATE_CONSENSUS"
        assert rt["quorum_verdict"]["d_k_disagreement"] == pytest.approx(0.10737425)
        assert rt["quorum_verdict"]["coherence_c_k"] == pytest.approx(0.636376)
        assert len(rt["sha256"]) == 64

    missing = discover_roundtable(tmp_path / "missing.md")
    assert missing["available"] is False
    assert missing["degraded"] is True

    bad_md = tmp_path / "bad.md"
    bad_md.write_text("# Empty or unrelated markdown", encoding="utf-8")
    bad = discover_roundtable(bad_md)
    assert bad["available"] is False
    assert bad["degraded"] is True


def test_discover_os_units_real_and_fallback(tmp_path: Path) -> None:
    real_path = Path("/media/cowboy/research/zoe-monorepo/config/zoe-os-unification.json")
    if real_path.is_file():
        units = discover_os_units(real_path)
        assert units["available"] is True
        assert units["unit_count"] == 34
        assert units["component_count"] == 42
        assert units["suite_count"] == 5

    missing = discover_os_units(tmp_path / "missing.json")
    assert missing["available"] is False
    assert missing["degraded"] is True
    assert missing["unit_count"] == 0

    bad = tmp_path / "bad.json"
    bad.write_text('{"wrong": 1}', encoding="utf-8")
    bad_res = discover_os_units(bad)
    assert bad_res["available"] is False
    assert bad_res["unit_count"] == 0


def test_discover_decks_real_and_fallback(tmp_path: Path) -> None:
    real_path = Path("/media/cowboy/research/zoe-monorepo/research/presentations/catalog.json")
    if real_path.is_file():
        decks = discover_decks(real_path)
        assert decks["available"] is True
        assert decks["deck_count"] == 19
        assert decks["total_slides"] == 178
        assert len(decks["decks"]) == 19

    missing = discover_decks(tmp_path / "missing.json")
    assert missing["available"] is False
    assert missing["degraded"] is True
    assert missing["deck_count"] == 0

    bad = tmp_path / "bad.json"
    bad.write_text("{corrupt", encoding="utf-8")
    bad_res = discover_decks(bad)
    assert bad_res["available"] is False
    assert bad_res["total_slides"] == 0


def test_discover_pages_artline_and_workstreams(tmp_path: Path) -> None:
    pages = discover_pages()
    assert len(pages) == 10
    pages_map = {p["slug"]: p for p in pages}
    assert pages_map["fieldglass"]["entry_html"] == "docs/index.html"
    if Path("/home/cowboy/fieldglass/docs/index.html").is_file():
        assert pages_map["fieldglass"]["entry_exists"] is True

    artline = discover_artline()
    assert len(artline) == 4
    for item in artline:
        if Path(item["local_path"]).is_file():
            assert item["exists"] is True
            assert item["bytes"] > 0

    workstreams = discover_workstreams(
        os_units={"available": False, "unit_count": 0, "component_count": 0, "suite_count": 0, "path": ""},
        decks={"available": False, "deck_count": 0, "total_slides": 0, "path": ""},
        pages=pages,
        artline=artline,
        rooms={"count": 6, "live_count": 0, "source_available": False, "source_path": ""},
        roundtable={"slug": "unified-one-hq", "brief_exists": False, "path": "", "conflict_count": 0},
    )
    assert len(workstreams) == 6
    ws_map = {w["id"]: w for w in workstreams}
    assert set(ws_map.keys()) == {
        "ws1-monorepo",
        "ws2-voice-247",
        "ws3-frontier-pages",
        "ws4-rome-phone-artline",
        "ws5-honeycomb",
        "ws6-nsa-crypto",
    }
    assert "track_a" in ws_map["ws6-nsa-crypto"]["metrics"]
    assert "track_b" in ws_map["ws6-nsa-crypto"]["metrics"]

    # Synthetic Track A & Track B check
    fake_brain = tmp_path / "brain"
    fake_brain.mkdir()
    (fake_brain / "geos_gem_architecture_blueprint.md").write_text("# Track A", encoding="utf-8")
    fake_neuro = tmp_path / "neuro_suite"
    (fake_neuro / "builds").mkdir(parents=True)
    (fake_neuro / "gui").mkdir(parents=True)
    (fake_neuro / "cli.py").write_text("", encoding="utf-8")
    (fake_neuro / "gui" / "main_window.py").write_text("", encoding="utf-8")
    (fake_neuro / "builds" / "cns_mpo.py").write_text("", encoding="utf-8")

    synth_ws = discover_workstreams(
        os_units={"available": False, "unit_count": 0, "component_count": 0, "suite_count": 0, "path": ""},
        decks={"available": False, "deck_count": 0, "total_slides": 0, "path": ""},
        pages=[],
        artline=[],
        rooms={"count": 6, "live_count": 0, "source_available": False, "source_path": ""},
        roundtable={"slug": "unified-one-hq", "brief_exists": False, "path": "", "conflict_count": 0},
        neuro_suite_dir=fake_neuro,
        brain_db_dir=fake_brain,
    )
    synth_nsa = {w["id"]: w for w in synth_ws}["ws6-nsa-crypto"]
    assert synth_nsa["metrics"]["track_a"]["available"] is True
    assert synth_nsa["metrics"]["track_b"]["available"] is True
    assert synth_nsa["metrics"]["track_b"]["build_count"] == 1


def test_build_snapshot_no_probe() -> None:
    snap = build_snapshot(probe_live=False, timeout=0.5)
    assert snap["probe_live"] is False
    assert snap["rooms"]["count"] == 6
    assert len(snap["workstreams"]) == 6
    assert len(snap["pages"]) == 10
    assert len(snap["artline"]) == 4
    assert len(snap["ports"]) == len(MONITORED_PORTS)
    assert all(p["status"] == "skipped" for p in snap["ports"])
    assert len(snap["systemd"]) == len(MONITORED_SYSTEMD_UNITS)
    assert all(u["status"] == "skipped" for u in snap["systemd"])
    assert snap["adb"]["status"] == "skipped"
    assert snap["constitutional_metadata"]["sentience_claimed"] is False
    assert snap["constitutional_metadata"]["external_actions"] == 0


# ---------------------------------------------------------------------------
# 5. Prober Loopback, Concurrency & Failure Handling
# ---------------------------------------------------------------------------


def test_probe_port_rejects_non_loopback() -> None:
    with pytest.raises(ValueError):
        probe_port(8080, host="8.8.8.8")
    with pytest.raises(ValueError):
        probe_port(8080, host="example.com")


def test_probe_port_ephemeral_http_and_closed_port() -> None:
    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/api/health":
                body = json.dumps({"ok": True, "contract": "test/v1", "loopback_only": True}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        ok_res = probe_port(port, timeout=0.8, endpoint="/api/health")
        assert ok_res["status"] == "online"
        assert ok_res["http_status"] == 200
        assert ok_res["summary"]["contract"] == "test/v1"

        degraded_res = probe_port(port, timeout=0.8, endpoint="/missing")
        assert degraded_res["status"] == "degraded"
        assert degraded_res["http_status"] == 404

        batch = probe_all_ports([port], timeout=0.8)
        assert len(batch) == 1
        assert batch[0]["port"] == port
    finally:
        server.shutdown()
        server.server_close()

    # Now port is closed -> must return offline gracefully without raising
    closed_res = probe_port(port, timeout=0.5, endpoint="/api/health")
    assert closed_res["status"] == "offline"
    assert closed_res["http_status"] is None


def test_probe_systemd_unit_mocked_states() -> None:
    with patch("zoe_singularity.prober.subprocess.run", side_effect=FileNotFoundError("no systemctl")):
        res = probe_systemd_unit("zoe-247-stack.service")
        assert res["status"] == "unavailable"

    with patch(
        "zoe_singularity.prober.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd="systemctl", timeout=1.0),
    ):
        res = probe_systemd_unit("zoe-247-stack.service")
        assert res["status"] == "unavailable"

    active_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=(
            "Id=zoe-247-stack.service\n"
            "LoadState=loaded\n"
            "ActiveState=active\n"
            "SubState=running\n"
            "UnitFileState=enabled\n"
            "MainPID=1234\n"
            "Description=Zoe 24/7 Stack\n"
        ),
        stderr="",
    )
    inactive_proc = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=(
            "Id=zoe-wake-word.service\n"
            "LoadState=loaded\n"
            "ActiveState=inactive\n"
            "SubState=dead\n"
            "UnitFileState=disabled\n"
            "MainPID=0\n"
            "Description=Zoe Wake Word\n"
        ),
        stderr="",
    )
    with patch("zoe_singularity.prober.subprocess.run", side_effect=[active_proc, inactive_proc]):
        results = probe_systemd_units(["zoe-247-stack.service", "zoe-wake-word.service"])
        assert results[0]["status"] == "online"
        assert results[0]["main_pid"] == 1234
        assert results[1]["status"] == "offline"
        assert results[1]["main_pid"] is None


def test_probe_adb_devices_mocked_states() -> None:
    with patch("zoe_singularity.prober.shutil.which", return_value=None):
        res = probe_adb_devices()
        assert res["status"] == "unavailable"
        assert res["available"] is False

    with (
        patch("zoe_singularity.prober.shutil.which", return_value="/usr/local/bin/adb"),
        patch(
            "zoe_singularity.prober.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="adb", timeout=1.0),
        ),
    ):
        res = probe_adb_devices()
        assert res["status"] == "unavailable"

    pixel_out = (
        "List of devices attached\n"
        "2A111FDH200CZY         device usb:3-5 product:panther model:Pixel_7 device:panther transport_id:2\n"
    )
    with (
        patch("zoe_singularity.prober.shutil.which", return_value="/usr/local/bin/adb"),
        patch(
            "zoe_singularity.prober.subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout=pixel_out, stderr=""),
        ),
    ):
        res = probe_adb_devices()
        assert res["status"] == "online"
        assert res["count"] == 1
        assert res["devices"][0]["serial"] == "2A111FDH200CZY"
        assert res["devices"][0]["model"] == "Pixel_7"

    with (
        patch("zoe_singularity.prober.shutil.which", return_value="/usr/local/bin/adb"),
        patch(
            "zoe_singularity.prober.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="List of devices attached\n\n", stderr=""
            ),
        ),
    ):
        res = probe_adb_devices()
        assert res["status"] == "offline"
        assert res["count"] == 0


# ---------------------------------------------------------------------------
# 6. Zero-Pollution Invariant Across Protected Trees
# ---------------------------------------------------------------------------


def test_zero_pollution_in_protected_paths_during_snapshot() -> None:
    def _tree_signature(root: Path) -> tuple[int, float]:
        if not root.exists():
            return (0, 0.0)
        if root.is_file():
            return (1, root.stat().st_mtime)
        count = 0
        max_mtime = root.stat().st_mtime
        for dirpath, dirnames, filenames in os.walk(root):
            if ".git" in dirnames:
                dirnames.remove(".git")
            count += len(dirnames) + len(filenames)
            for name in filenames:
                try:
                    max_mtime = max(max_mtime, (Path(dirpath) / name).stat().st_mtime)
                except OSError:
                    pass
        return (count, max_mtime)

    guarded = [
        Path("/home/cowboy/medical_research/real_tools/neuro_suite"),
        Path("/home/cowboy/.gemini/antigravity-cli/builtin"),
        Path("/home/cowboy/.gemini/antigravity-cli/settings.json"),
    ]
    before = {p: _tree_signature(p) for p in guarded}

    snap = build_snapshot(probe_live=True, timeout=1.0)
    assert snap["constitutional_metadata"]["sentience_claimed"] is False

    after = {p: _tree_signature(p) for p in guarded}
    assert before == after

    project_root = Path(__file__).resolve().parents[1]
    assert list(project_root.rglob("__pycache__")) == []
    assert list(project_root.rglob("*.pyc")) == []
