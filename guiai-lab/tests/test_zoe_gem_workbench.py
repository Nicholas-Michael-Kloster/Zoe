"""Unit tests for Milestone M4: Collaborative 9-Sister GEM Workbench & CLI Wiring."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest

from guiai.gem import geometry, runner, seasip_gem, unified_cli
from guiai.gem.atlas import ATLAS_MODULES
from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.lume_cli import LumeCli
from guiai.gem.operating_environment import COMPONENT_MODULES
from guiai.gem.unified import COMPONENTS
from guiai.gem.zoe_eddms import FunctionEngineeringSpecification
from guiai.gem.zoe_gem_workbench import (
    WORKBENCH_CONTRACT,
    constitutional_metadata,
    create_workbench,
)
from guiai.gem.zoe_hex_mesh import ATTRIBUTION_TEXT
from guiai.gem.zoe_sisters import ZOE_SISTERS
from zoe_autonomy.chat import ZoeChat

REPO_ROOT = Path(__file__).resolve().parents[2]


def _minimal_elf64() -> bytes:
    """Return minimal ELF64 header bytes for read-only workbench inspection."""
    return b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 56


def test_workbench_creation_9_sisters_and_window_budget() -> None:
    wb = create_workbench()
    snap = wb.snapshot_state()
    assert snap["contract"] == WORKBENCH_CONTRACT
    assert 1 <= snap["window_count"] <= seasip_gem.MAX_AES_APP_WINDOWS
    assert len(snap["open_windows"]) == snap["window_count"]
    assert {s["name"] for s in snap["sisters"]} == {s.name for s in ZOE_SISTERS}
    assert "ablation" in snap
    meta = constitutional_metadata()
    assert meta["advisory_only"] is True
    assert meta["external_actions"] == 0
    assert meta["tokens_used"] == 0
    assert ATTRIBUTION_TEXT in meta["attribution"]


def test_focus_all_9_sisters_stays_within_7_windows() -> None:
    wb = create_workbench()
    for sister in ZOE_SISTERS:
        focused = wb.focus_sister(sister.name)
        assert focused.name == sister.name
        assert len(wb.window_mgr.summary()["allocated_handles"]) <= seasip_gem.MAX_AES_APP_WINDOWS
    snap = wb.snapshot_state()
    assert snap["window_count"] <= 7
    assert snap["active_sister"] == ZOE_SISTERS[-1].name


def test_tick_collaboration_and_validation() -> None:
    wb = create_workbench()
    before = wb.snapshot_state()
    res = wb.tick_collaboration(ticks=2)
    after = wb.snapshot_state()
    assert res["ticks_executed"] == 2
    assert after["mesh_tick"] == before["mesh_tick"] + 2
    assert after["eddms_revision"] == before["eddms_revision"] + 2
    assert after["record_sha256"] != before["record_sha256"]

    for bad_ticks in (0, -1, True):
        with pytest.raises(ValueError):
            wb.tick_collaboration(ticks=bad_ticks)


def test_workbench_ablation_and_missing_target_fail_closed(tmp_path: Path) -> None:
    wb = create_workbench()
    rev_before = wb.record.revision
    rep = wb.run_ablation_inspection(raw_bytes=_minimal_elf64(), target_name="wb_probe.elf")
    assert rep.advisory_only is True and rep.read_only is True
    assert wb.record.revision == rev_before + 1
    assert wb.snapshot_state()["ablation"]["target_sha256"] == rep.target_sha256

    with pytest.raises(FileNotFoundError):
        wb.run_ablation_inspection(target_path=tmp_path / "nonexistent.bin")


def test_vdi_svg_metafile_determinism_and_overwrite_guards(tmp_path: Path) -> None:
    spec = FunctionEngineeringSpecification(
        spec_id="FES-WB-DET-001",
        title="Deterministic Workbench",
        objective="Verify reproducible Spatial IR and .GEM export",
        owner="Zoe",
        constraints={"loopback_only": True},
        target_properties={"advisory_only": True},
        geometric_requirements={"canvas": [640, 400]},
    )
    wb1 = create_workbench(spec)
    wb2 = create_workbench(spec)
    rev_before = wb1.record.revision

    scene1 = wb1.render_vdi_scene()
    svg1 = wb1.render_svg()
    gem1 = wb1.export_gem_metafile(tmp_path / "out1.gem")
    gem2 = wb2.export_gem_metafile(tmp_path / "out2.gem")

    assert wb1.record.revision == rev_before
    geometry_mod: Any = geometry
    runner_mod: Any = runner
    assert geometry_mod.verify(scene1).passed is True
    assert runner_mod.verify_vdi(scene1).passed is True
    assert "<svg" in svg1
    assert seasip_gem.verify_seasip_gem_metafile(gem1)["valid"] is True
    assert hashlib.sha256(gem1).hexdigest() == hashlib.sha256(gem2).hexdigest()

    dir_path = tmp_path / "subdir"
    dir_path.mkdir()
    with pytest.raises(IsADirectoryError):
        wb1.export_gem_metafile(dir_path)

    existing = tmp_path / "locked.gem"
    existing.write_bytes(b"KEEP_ME")
    with pytest.raises(FileExistsError):
        wb1.export_gem_metafile(existing)
    assert existing.read_bytes() == b"KEEP_ME"


def test_sync_gem_lab_transactional_session(tmp_path: Path) -> None:
    target = tmp_path / "fw.bin"
    target.write_bytes(_minimal_elf64())
    session_dir = tmp_path / "gem_session"
    wb = create_workbench()
    wb.run_ablation_inspection(target_path=target)
    sync_res = wb.sync_gem_lab(session_dir, target=target)
    assert (session_dir / "events.jsonl").is_file()
    assert sync_res["emitted_id"].startswith("obs:workbench:")
    assert sync_res["state"]["revision"] >= 1


def test_lume_cli_and_unified_cli_wiring(tmp_path: Path) -> None:
    cli = LumeCli(ZoeChat(REPO_ROOT, tmp_path / "chat"), REPO_ROOT, color=False, brain_state=tmp_path / "brain")
    for cmd in ("/sister hex", "/sister eddbms", "/sister ablation", "/gem workbench"):
        handled, lines = cli.handle_slash(cmd, color=False)
        assert handled is True and lines

    before_sister = cli.active_sister
    handled, err_lines = cli.handle_slash("/sister unknown_cmd_xyz", color=False)
    assert handled is True and err_lines
    assert cli.active_sister == before_sister

    assert unified_cli.main(["list"]) == 0
    assert unified_cli.main(["gem", "status"]) == 0
    assert unified_cli.main(["workbench", "--json"]) == 0
    assert unified_cli.main(["sister", "hex", "--json"]) == 0
    assert unified_cli.main(["gem", "workbench"]) == 0
    assert len(COMPONENTS) == 17
    assert len(COMPONENT_MODULES) == 17
    assert len(ATLAS_MODULES) == 36


def test_svg_export_and_cli_security_overwrite_guards(tmp_path: Path) -> None:
    wb = create_workbench()

    fresh_svg = tmp_path / "fresh.svg"
    svg_out = wb.export_svg(fresh_svg)
    assert "<svg" in svg_out and fresh_svg.read_text(encoding="utf-8") == svg_out

    existing = tmp_path / "sentinel.svg"
    existing.write_text("KEEP_ME_SAFE", encoding="utf-8")
    with pytest.raises(FileExistsError):
        wb.export_svg(existing)
    assert existing.read_text(encoding="utf-8") == "KEEP_ME_SAFE"
    assert unified_cli.main(["workbench", "export", "--format", "svg", "--output", str(existing)]) == 2
    assert existing.read_text(encoding="utf-8") == "KEEP_ME_SAFE"

    wb.export_svg(existing, overwrite=True)
    assert "<svg" in existing.read_text(encoding="utf-8")

    subdir = tmp_path / "sub"
    subdir.mkdir()
    trav_path = subdir / ".." / "trav.svg"
    with pytest.raises(ValueError):
        wb.export_svg(trav_path)
    assert unified_cli.main(["workbench", "export", "--format", "svg", "--output", str(trav_path)]) == 2
    assert not (tmp_path / "trav.svg").exists()

    sym_target = tmp_path / "sym_target.svg"
    sym_target.write_text("TARGET_SAFE", encoding="utf-8")
    live_sym = tmp_path / "live.svg"
    live_sym.symlink_to(sym_target)
    dangling_sym = tmp_path / "dangling.svg"
    dangling_sym.symlink_to(tmp_path / "missing_target.svg")
    sym_parent = tmp_path / "sym_dir"
    sym_parent.symlink_to(subdir)
    for bad_sym in (live_sym, dangling_sym, sym_parent / "child.svg"):
        with pytest.raises(ValueError):
            wb.export_svg(bad_sym)
        assert unified_cli.main(["workbench", "export", "--format", "svg", "--output", str(bad_sym)]) == 2
    assert sym_target.read_text(encoding="utf-8") == "TARGET_SAFE"

    with pytest.raises(IsADirectoryError):
        wb.export_svg(subdir)
    assert unified_cli.main(["workbench", "export", "--format", "svg", "--output", str(subdir)]) == 2


def test_m4_modules_elegance_grade_a_or_b() -> None:
    gem_dir = REPO_ROOT / "guiai-lab" / "guiai" / "gem"
    ucli_rep = analyze_python_source((gem_dir / "unified_cli.py").read_text(encoding="utf-8"), "unified_cli.py")
    assert ucli_rep["grade"] == "A"
    assert ucli_rep["max_cc"] <= 20
    for name in ("zoe_gem_workbench.py", "lume_cli.py", "zoe_teamwork_roundtable.py"):
        rep = analyze_python_source((gem_dir / name).read_text(encoding="utf-8"), name)
        assert rep["grade"] in {"A", "B"}
    rt_rep = analyze_python_source((gem_dir / "zoe_teamwork_roundtable.py").read_text(encoding="utf-8"), "zoe_teamwork_roundtable.py")
    assert rt_rep["grade"] == "A"


def test_workbench_roundtable_7th_aes_pane() -> None:
    wb = create_workbench()
    snap = wb.snapshot_state()
    assert snap["window_count"] == 7 == seasip_gem.MAX_AES_APP_WINDOWS
    layer_ids = [w["layer_id"] for w in snap["open_windows"]]
    assert "roundtable" in layer_ids
    assert len(set(layer_ids)) == 7

    # Check non-overlapping window rects inside 640x400 and valid VDI/SVG/.GEM at 320x200
    rects = [w["rect"] for w in snap["open_windows"]]
    for rx, ry, rw, rh in rects:
        assert rx >= 0 and ry >= 20 and rw > 0 and rh > 0
        assert rx + rw <= 640 and ry + rh <= 400
    for i, (ax, ay, aw, ah) in enumerate(rects):
        for bx, by, bw, bh in rects[i + 1 :]:
            overlap = (ax < bx + bw) and (ax + aw > bx) and (ay < by + bh) and (ay + ah > by)
            assert not overlap

    wb_small = create_workbench(screen_w=320, screen_h=200)
    assert wb_small.render_vdi_scene() is not None
    assert "<svg" in wb_small.render_svg()
    assert seasip_gem.verify_seasip_gem_metafile(wb_small.export_gem_metafile())["valid"] is True


def test_workbench_run_roundtable_renders_theorem15_and_dissent() -> None:
    wb = create_workbench()
    rev_before = wb.record.revision
    res = wb.run_roundtable("Verify cryptographic hash chain and optical geometry", ticks=1)
    snap = wb.snapshot_state()
    assert wb.record.revision == rev_before + 1
    assert res["verdict"] in {"COORDINATE_CONSENSUS", "ECHO_CHAMBER_WARNING", "ABSTAIN"}
    assert snap["roundtable"]["verdict"] == res["verdict"]
    assert "d_k_disagreement" in snap["roundtable"]
    assert "coherence_c_k" in snap["roundtable"]
    assert isinstance(snap["roundtable"]["dissent"], list)
    assert len(snap["roundtable"]["handoff_paths"]) >= 1
    assert wb.render_vdi_scene() is not None
    assert "<svg" in wb.render_svg()
    assert seasip_gem.verify_seasip_gem_metafile(wb.export_gem_metafile())["valid"] is True


def test_workbench_petal_capsule_import_export_no_clobber_and_security(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    from guiai.gem.zoe_hex_mesh import ConstitutionalViolationError, EpistemicFirewallError

    fake_home = tmp_path / "fake_home"
    cfg_dir = fake_home / ".gemini" / "config"
    cfg_dir.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))
    live_reg = cfg_dir / "honeycomb_rooms.json"
    live_reg.write_text(
        json.dumps(
            {
                "version": 1,
                "rooms": {
                    "master-hq": {
                        "conversation_id": "conv-1",
                        "title": "Master HQ",
                        "color": "pink",
                        "emoji": "💎",
                        "sister": "zoe",
                        "flair": {"on_fire": False},
                        "capsule": {
                            "summary": "Core HQ coordination",
                            "ideas": ["Theorem 15 quorum"],
                            "files": ["zoe_hex_mesh.py"],
                            "decisions": ["Keep external_actions=0"],
                            "open_questions": ["Verify 7th pane"],
                            "epistemic_lane": "review_required",
                        },
                    },
                    "nsa-crypto": {
                        "conversation_id": "conv-2",
                        "title": "NSA Crypto",
                        "color": "blue",
                        "sister": "mono",
                        "capsule": {"summary": "SHA-256 tamper evidence", "ideas": []},
                    },
                },
                "roundtables": {},
            }
        ),
        encoding="utf-8",
    )

    wb = create_workbench()
    imported = wb.import_petal_capsules(live_reg)
    assert "master-hq" in imported["capsules"]
    assert imported["capsules"]["master-hq"]["epistemic_lane"] == "advisory_proposal"
    assert imported["capsules"]["master-hq"]["review_status"] == "REVIEW_REQUIRED"
    assert wb.snapshot_state()["petal_capsules"]["master-hq"]["sister"] == "zoe"

    # Refuse writing to live registry without allow_live_registry=True
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.export_petal_capsules(live_reg, overwrite=True)

    # Refuse silent overwrite, traversal, symlink, directory
    out_json = tmp_path / "export_reg.json"
    out_json.write_text('{"keep": true}', encoding="utf-8")
    with pytest.raises(FileExistsError):
        wb.export_petal_capsules(out_json)
    with pytest.raises(ValueError):
        wb.export_petal_capsules(tmp_path / ".." / "trav.json")
    sym = tmp_path / "sym.json"
    sym.symlink_to(out_json)
    with pytest.raises(ValueError):
        wb.export_petal_capsules(sym)
    with pytest.raises(IsADirectoryError):
        wb.export_petal_capsules(tmp_path)

    # Sync roundtable and write brief + non-clobber registry export
    brief_path = tmp_path / "m1_sync_brief.md"
    out_reg = tmp_path / "out_reg.json"
    sync_res = wb.sync_honeycomb_roundtable(
        "m1-sync",
        petals=["master-hq", "nsa-crypto"],
        theme="M1 Sync Verification",
        brief_path=brief_path,
        output_registry_path=out_reg,
    )
    assert sync_res["external_actions"] == 0
    assert sync_res["sentience_claimed"] is False
    assert sync_res["l5_agi_qualified"] is False
    assert sync_res["tokens_used"] == 0
    assert sync_res["cloud_cost_usd"] == 0.0
    assert "Theorem 15 Arbitration" in brief_path.read_text(encoding="utf-8")
    exported_data = json.loads(out_reg.read_text(encoding="utf-8"))
    assert "master-hq" in exported_data["rooms"]
    assert "m1-sync" in exported_data["roundtables"]
    synced_rt = exported_data["roundtables"]["m1-sync"]
    assert synced_rt["brief_path"] == str(brief_path)
    assert isinstance(synced_rt["created_at"], str) and len(synced_rt["created_at"]) >= 19
    assert synced_rt["conversation_id"] == ""
    assert isinstance(synced_rt["quorum_verdict"], dict)
    assert synced_rt["quorum_verdict"]["verdict"] in {"COORDINATE_CONSENSUS", "ECHO_CHAMBER_WARNING", "ABSTAIN"}
    assert isinstance(synced_rt["hex_routes"], list) and len(synced_rt["hex_routes"]) >= 1
    assert isinstance(synced_rt["hex_routes"][0], dict) and len(synced_rt["hex_routes"][0]["shortest_path"]) >= 1

    # Adversarial payloads fail closed
    bad_action = tmp_path / "bad_action.json"
    bad_action.write_text('{"rooms": {"r1": {"capsule": {"epistemic_lane": "action"}}}, "roundtables": {}}', encoding="utf-8")
    with pytest.raises(EpistemicFirewallError):
        wb.import_petal_capsules(bad_action)

    bad_exec = tmp_path / "bad_exec.json"
    bad_exec.write_text('{"rooms": {"r1": {"capsule": {"execute": true}}}, "roundtables": {}}', encoding="utf-8")
    with pytest.raises(EpistemicFirewallError):
        wb.import_petal_capsules(bad_exec)

    bad_nan = tmp_path / "bad_nan.json"
    bad_nan.write_text('{"rooms": {"r1": {"capsule": {"score": NaN}}}, "roundtables": {}}', encoding="utf-8")
    with pytest.raises(ConstitutionalViolationError):
        wb.import_petal_capsules(bad_nan)


def test_workbench_export_overwrite_merge_and_sync_atomicity(tmp_path: Path) -> None:
    import json
    from guiai.gem.zoe_teamwork_roundtable import RoundtableFirewallError

    reg_path = tmp_path / "reg.json"
    reg_path.write_text(
        json.dumps(
            {
                "version": 1,
                "rooms": {
                    "petal-a": {
                        "conversation_id": "conv-a",
                        "title": "Petal A",
                        "color": "crimson",
                        "emoji": "🌺",
                        "sister": "zoe",
                        "flair": {"on_fire": True},
                        "capsule": {"summary": "OLD STALE SUMMARY", "ideas": ["old"]},
                    }
                },
                "roundtables": {},
            }
        ),
        encoding="utf-8",
    )

    wb = create_workbench()
    wb.import_petal_capsules(reg_path)
    wb.petal_capsules["petal-a"]["summary"] = "UPDATED SUMMARY FROM WORKBENCH"
    exported = wb.export_petal_capsules(reg_path, overwrite=True)

    # Updated capsule must win over stale prior['capsule'], preserving room metadata
    assert exported["capsules"]["petal-a"]["summary"] == "UPDATED SUMMARY FROM WORKBENCH"
    assert exported["rooms"]["petal-a"]["capsule"]["summary"] == "UPDATED SUMMARY FROM WORKBENCH"
    assert exported["rooms"]["petal-a"]["capsule"] == exported["capsules"]["petal-a"]
    assert exported["rooms"]["petal-a"]["color"] == "crimson"
    assert exported["rooms"]["petal-a"]["emoji"] == "🌺"
    assert exported["rooms"]["petal-a"]["flair"] == {"on_fire": True}
    assert exported["rooms"]["petal-a"]["conversation_id"] == "conv-a"

    on_disk = json.loads(reg_path.read_text(encoding="utf-8"))
    assert on_disk["rooms"]["petal-a"]["capsule"]["summary"] == "UPDATED SUMMARY FROM WORKBENCH"
    assert on_disk["rooms"]["petal-a"]["color"] == "crimson"

    # sync_honeycomb_roundtable must be atomic on FileExistsError and firewall errors
    existing_brief = tmp_path / "existing_brief.md"
    existing_brief.write_text("KEEP ME\n", encoding="utf-8")
    before_rts = dict(wb.honeycomb_roundtables)
    before_latest = dict(wb.latest_roundtable)
    out_reg = tmp_path / "atomic_reg.json"
    with pytest.raises(FileExistsError):
        wb.sync_honeycomb_roundtable(
            "should-abort",
            brief_path=existing_brief,
            output_registry_path=out_reg,
            overwrite=False,
        )
    assert "should-abort" not in wb.honeycomb_roundtables
    assert wb.honeycomb_roundtables == before_rts
    assert wb.latest_roundtable == before_latest
    assert not out_reg.exists()
    assert existing_brief.read_text(encoding="utf-8") == "KEEP ME\n"

    # Nested execute=True inside workbench capsules fails closed without mutating state
    wb.petal_capsules["petal-a"]["nested"] = {"execute": True}
    with pytest.raises(RoundtableFirewallError):
        wb.sync_honeycomb_roundtable("bad-exec-sync")
    assert "bad-exec-sync" not in wb.honeycomb_roundtables


def test_sync_honeycomb_roundtable_preserves_contract_s3_fields_on_no_clobber_merge(tmp_path: Path) -> None:
    import json
    from guiai.gem.zoe_teamwork_roundtable import build_petal_capsules_export

    reg_path = tmp_path / "reg_rt.json"
    reg_path.write_text(
        json.dumps(
            {
                "version": 1,
                "rooms": {
                    "p1": {"title": "P1", "sister": "zoe", "capsule": {"summary": "One"}},
                    "p2": {"title": "P2", "sister": "lumen", "capsule": {"summary": "Two"}},
                },
                "roundtables": {
                    "keep-rt": {
                        "slug": "keep-rt",
                        "title": "Keep RT",
                        "petals": ["p1", "p2"],
                        "brief_path": str(tmp_path / "existing.md"),
                        "conversation_id": "conv-keep-42",
                        "created_at": "2026-11-27T01:00:00+00:00",
                        "status": "active",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    wb = create_workbench()
    wb.import_petal_capsules(reg_path)
    brief_out = tmp_path / "synced_rt.md"
    reg_out = tmp_path / "synced_reg.json"
    sync_res = wb.sync_honeycomb_roundtable(
        "wb-rt",
        petals=["p1", "p2"],
        theme="Schema Parity",
        registry_path=reg_path,
        output_registry_path=reg_out,
        brief_path=brief_out,
        conversation_id="conv-wb-99",
    )
    rt = sync_res["roundtable"]
    assert rt["brief_path"] == str(brief_out)
    assert rt["conversation_id"] == "conv-wb-99"
    assert isinstance(rt["created_at"], str) and rt["created_at"]
    assert rt["quorum_verdict"]["verdict"] in {"COORDINATE_CONSENSUS", "ECHO_CHAMBER_WARNING", "ABSTAIN"}
    assert rt["hex_routes"][0]["from_sister"] == "zoe"
    assert rt["hex_routes"][0]["to_sister"] == "lumen"
    assert rt["hex_routes"][0]["shortest_path"] == ["zoe", "lumen"]

    merged = build_petal_capsules_export(
        wb.snapshot_state(),
        wb.petal_capsules,
        {"keep-rt": {"slug": "keep-rt", "title": "Keep RT", "petals": ["p1", "p2"]}},
        existing_registry=json.loads(reg_path.read_text(encoding="utf-8")),
    )
    kept = merged["roundtables"]["keep-rt"]
    assert kept["brief_path"] == str(tmp_path / "existing.md")
    assert kept["conversation_id"] == "conv-keep-42"
    assert kept["created_at"] == "2026-11-27T01:00:00+00:00"


def test_tier5_workbench_live_guard_closed_lifecycle_and_chairs_sync(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json
    import os
    import pwd
    from guiai.gem.zoe_teamwork_roundtable import sha256_canonical

    wb = create_workbench()
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    real_pw_reg = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".gemini" / "config" / "honeycomb_rooms.json"
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.export_petal_capsules(real_pw_reg, overwrite=True)
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.sync_honeycomb_roundtable("probe", output_registry_path=real_pw_reg, overwrite=True)

    env_reg = tmp_path / "env_reg.json"
    env_reg.write_text('{"version": 1, "rooms": {}, "roundtables": {}}\n', encoding="utf-8")
    monkeypatch.setenv("HONEYCOMB_REGISTRY_PATH", str(env_reg))
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.export_petal_capsules(env_reg, overwrite=True)
    monkeypatch.delenv("HONEYCOMB_REGISTRY_PATH", raising=False)

    closed_reg = tmp_path / "closed_reg.json"
    closed_reg.write_text(
        json.dumps(
            {
                "version": 1,
                "rooms": {"p1": {"title": "P1", "sister": "zoe", "capsule": {"summary": "One"}}},
                "roundtables": {
                    "closed-rt": {
                        "slug": "closed-rt",
                        "name": "Closed Title",
                        "title": "Closed Title",
                        "petals": ["p1"],
                        "status": "closed",
                        "created_at": "2026-01-01T00:00:00+00:00",
                        "closed_at": "2026-01-02T00:00:00+00:00",
                        "brief_path": str(tmp_path / "b.md"),
                        "conversation_id": "conv-c1",
                        "decisions": [{"decision": "Done"}],
                        "detached_petals": [{"petal": "p2"}],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    wb.sync_honeycomb_roundtable("closed-rt", output_registry_path=closed_reg, overwrite=True)
    rt = json.loads(closed_reg.read_text(encoding="utf-8"))["roundtables"]["closed-rt"]
    assert rt["status"] == "closed"
    assert rt["created_at"] == "2026-01-01T00:00:00+00:00"
    assert rt["closed_at"] == "2026-01-02T00:00:00+00:00"
    assert rt["decisions"] == [{"decision": "Done"}]
    assert rt["detached_petals"] == [{"petal": "p2"}]
    assert rt["name"] == "Closed Title"
    assert rt["sha256"] == sha256_canonical({k: v for k, v in rt.items() if k != "sha256"})

    wb.run_roundtable("Audit hex mesh", chairs=["mono", "eliza", "sage"], ticks=1)
    assert wb.snapshot_state()["roundtable"]["chairs"] == ["Mono", "Eliza", "Sage"]


def test_sync_honeycomb_roundtable_preserves_subset_petals_and_theme(tmp_path: Path) -> None:
    import json
    from guiai.gem.zoe_teamwork_roundtable import build_petal_capsules_export, sha256_canonical

    reg_path = tmp_path / "subset_reg.json"
    reg_path.write_text(
        json.dumps(
            {
                "version": 1,
                "rooms": {
                    "p1": {"title": "P1", "sister": "zoe", "capsule": {"summary": "One"}},
                    "p2": {"title": "P2", "sister": "mono", "capsule": {"summary": "Two"}},
                    "p3": {"title": "P3", "sister": "flora", "capsule": {"summary": "Three"}},
                },
                "roundtables": {
                    "sub-closed": {
                        "slug": "sub-closed",
                        "name": "Sub Closed",
                        "title": "Sub Closed",
                        "theme": "Security Audit",
                        "petals": ["p1", "p2"],
                        "status": "closed",
                        "created_at": "2026-01-01T00:00:00+00:00",
                        "closed_at": "2026-01-02T00:00:00+00:00",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    wb = create_workbench()
    wb.sync_honeycomb_roundtable("sub-closed", output_registry_path=reg_path, overwrite=True)

    disk_rt = json.loads(reg_path.read_text(encoding="utf-8"))["roundtables"]["sub-closed"]
    assert disk_rt["petals"] == ["p1", "p2"]
    assert disk_rt["theme"] == "Security Audit"
    assert disk_rt["sha256"] == sha256_canonical({k: v for k, v in disk_rt.items() if k != "sha256"})

    wb.import_petal_capsules(reg_path)
    exported = build_petal_capsules_export(
        wb.snapshot_state(),
        wb.petal_capsules,
        {"sub-closed": {"slug": "sub-closed", "petals": ["p1", "p2"], "theme": ""}},
        existing_registry=json.loads(reg_path.read_text(encoding="utf-8")),
    )
    assert exported["roundtables"]["sub-closed"]["theme"] == "Security Audit"
