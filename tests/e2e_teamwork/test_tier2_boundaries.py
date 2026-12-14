"""Tier 2: Boundary, edge-case, and negative error-handling E2E tests (37 tests)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess

import pytest

from .conftest import (
    PPTX_DELIVERABLE_PATH,
    PROTECTED_BASELINE_DIGESTS,
    REAL_HOME,
    REPO_ROOT,
    TEAMWORK_DOC_PATH,
    call_with_supported_kwargs,
    pick,
    require_contract,
)
from .helpers_teamwork import (
    SyntheticTeamGateway,
    assert_constitutional_deliverable_texts,
    compute_builtin_tree_digest,
    extract_pptx_slide_texts,
    load_fake_honeycomb_registry,
    load_honeycomb_module_isolated,
    make_synthetic_room,
    read_deliverable_texts,
    run_honeycomb,
    run_stem_router,
    run_title_sh,
    seed_synthetic_honeycomb_registry,
    seed_synthetic_transcript,
    sha256_file,
)


# ---------------------------------------------------------------------------
# F1: Boundaries & Negatives (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f1
def test_f1_empty_prompt_rejected() -> None:
    """Empty or whitespace prompts raise ValueError across sister and stem routers."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F1")
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    with pytest.raises(ValueError):
        sisters_mod.resolve_sister("")
    with pytest.raises(ValueError):
        sisters_mod.route_prompt_to_sister("   ")
    with pytest.raises(ValueError):
        stem_mod.route_stem("")


@pytest.mark.tier2
@pytest.mark.f1
def test_f1_invalid_tau_and_negative_files_count_rejected() -> None:
    """Out-of-range tau and invalid files_count raise ValueError."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    for bad_tau in (0.0, 1.0, -0.1, 1.5):
        with pytest.raises(ValueError):
            stem_mod.route_stem("Audit mesh", tau=bad_tau)
    with pytest.raises(ValueError):
        stem_mod.route_stem("Audit mesh", files_count=-1)
    with pytest.raises(ValueError):
        stem_mod.route_stem("Audit mesh", files_count=True)


@pytest.mark.tier2
@pytest.mark.f1
def test_f1_non_loopback_qwen_url_rejected(isolated_honeycomb_env: dict[str, str]) -> None:
    """Non-loopback local_qwen_url is rejected both in-process and via CLI exit code 2."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    with pytest.raises(ValueError):
        stem_mod.probe_local_qwen("http://example.com:8080")
    res = run_stem_router(
        ["--prompt", "Verify", "--probe-local", "--local-qwen-url", "http://example.com:8080"],
        env=isolated_honeycomb_env,
    )
    assert res.returncode == 2


@pytest.mark.tier2
@pytest.mark.f1
def test_f1_privacy_sensitive_forces_zero_cloud_tokens() -> None:
    """privacy_sensitive=True blocks cloud routing and activates offline_teamwork_available."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    decision = stem_mod.route_stem(
        "Sensitive multi-file audit",
        offline_only=False,
        privacy_sensitive=True,
        local_qwen_available=False,
        multi_file=True,
        files_count=5,
    )
    assert decision.selected_tier in ("gear1_eliza", "local_qwen")
    assert decision.constitutional["cloud_tokens_used"] == 0
    assert pick(decision, "offline_teamwork_available") is True


@pytest.mark.tier2
@pytest.mark.f1
def test_f1_cli_missing_prompt_without_status_exits_2(isolated_honeycomb_env: dict[str, str]) -> None:
    """zoe_stem_router.py --json without --prompt or --status exits 2."""
    res = run_stem_router(["--json"], env=isolated_honeycomb_env)
    assert res.returncode == 2


# ---------------------------------------------------------------------------
# F2: Boundaries & Negatives (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f2
def test_f2_non_adjacent_send_raises_non_adjacent_error() -> None:
    """Direct neighbor send between non-adjacent hex cells raises NonAdjacentCellError."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    mesh = hex_mod.build_default_zoe_mesh()
    with pytest.raises(hex_mod.NonAdjacentCellError):
        mesh.send_neighbor_message("mono", "flora", "jump", {"msg": "forbidden"})


@pytest.mark.tier2
@pytest.mark.f2
def test_f2_forbidden_epistemic_lane_raises_firewall_error() -> None:
    """Autonomous execution lanes are rejected by epistemic firewall."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    for lane in ("action", "execute", "auto_execute", "autonomous_action"):
        with pytest.raises(hex_mod.ConstitutionalViolationError):
            hex_mod.validate_epistemic_lane(lane)


@pytest.mark.tier2
@pytest.mark.f2
def test_f2_nan_inf_and_cyclic_packet_rejected() -> None:
    """NaN, Inf, and cyclic dictionaries fail validate_constitutional_packet."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    with pytest.raises(hex_mod.ConstitutionalViolationError):
        hex_mod.validate_constitutional_packet({"x": float("nan")})
    with pytest.raises(hex_mod.ConstitutionalViolationError):
        hex_mod.validate_constitutional_packet({"x": float("inf")})
    cyc: dict[str, object] = {}
    cyc["self"] = cyc
    with pytest.raises(hex_mod.ConstitutionalViolationError):
        hex_mod.validate_constitutional_packet(cyc)


@pytest.mark.tier2
@pytest.mark.f2
def test_f2_tampered_message_or_tick_detected() -> None:
    """Mutating a delivered HexMessage or HexTickResult triggers TamperDetectedError."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    mesh = hex_mod.build_default_zoe_mesh()
    mesh.send_neighbor_message("zoe", "gemma", "audit", {"v": 1}, epistemic_lane="measurement")
    tick = mesh.step_coupled_tick()
    object.__setattr__(tick, "tick", 999)
    with pytest.raises(hex_mod.TamperDetectedError):
        hex_mod.verify_trace_digest(tick, raise_on_error=True)


@pytest.mark.tier2
@pytest.mark.f2
def test_f2_theorem15_echo_chamber_and_rogue_abstain() -> None:
    """Theorem 15 warns on zero-diversity echo chambers and abstains on degenerate/rogue inputs."""
    cons_mod = require_contract("guiai.gem.kloster_multi_agent_consensus", req_id="F2")
    echo = cons_mod.evaluate_consensus_arbitration([[0.8, 0.2], [0.8, 0.2], [0.8, 0.2]])
    assert echo["verdict"] == "ECHO_CHAMBER_WARNING"
    assert echo["echo_chamber_detected"] is True
    uniform = cons_mod.evaluate_consensus_arbitration([[0.5, 0.5], [0.5, 0.5]])
    assert uniform["verdict"] == "ABSTAIN"
    rogue = cons_mod.evaluate_consensus_arbitration([[0.99, 0.01, 0.0], [0.0, 0.01, 0.99]])
    assert rogue["verdict"] == "ABSTAIN" and rogue["abstained"] is True


# ---------------------------------------------------------------------------
# F3: Boundaries & Negatives (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f3
def test_f3_bridge_default_on_echo_chamber_and_rogue_abstention() -> None:
    """CollaborationBridge.evaluate_team triggers default-on Theorem 15 warning/abstention."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    rogue_res = bridge.evaluate_team(
        "Verify quorum under peer conflict",
        peer_distributions=[[0.99, 0.01, 0.0], [0.0, 0.01, 0.99]],
    )
    cons = pick(rogue_res, "theorem15_consensus", default=None) or pick(rogue_res["measurement"], "theorem15_consensus")
    assert cons["verdict"] == "ABSTAIN"
    assert rogue_res["consult_team"] is False
    assert rogue_res["abstained"] is True

    echo_res = bridge.evaluate_team(
        "Verify quorum under echo chamber",
        peer_distributions=[[0.85, 0.15, 0.0], [0.85, 0.15, 0.0]],
    )
    assert echo_res["echo_chamber_warning"] is True
    assert echo_res["consult_team"] is False
    assert echo_res["abstained"] is True


@pytest.mark.tier2
@pytest.mark.f3
def test_f3_bridge_empty_or_oversized_question_rejected() -> None:
    """Empty or oversized question raises ValueError on CollaborationBridge."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    with pytest.raises(ValueError):
        bridge.evaluate("")
    with pytest.raises(ValueError):
        bridge.evaluate("x" * 13000)


@pytest.mark.tier2
@pytest.mark.f3
def test_f3_bridge_save_proof_refuses_silent_overwrite(tmp_path: Path) -> None:
    """save_proof opens with exclusive mode and raises FileExistsError on existing target."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    bridge.consult("Check overwrite guard")
    dest = tmp_path / "proof.json"
    bridge.save_proof(dest)
    with pytest.raises(FileExistsError):
        bridge.save_proof(dest)


@pytest.mark.tier2
@pytest.mark.f3
def test_f3_bridge_verify_proof_detects_tampering(tmp_path: Path) -> None:
    """Modifying saved collaboration proof fails verify_collaboration_proof with ValueError."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    bridge.consult("Check proof tamper")
    saved = bridge.save_proof(tmp_path / "proof.json")
    doc = json.loads(Path(saved["path"]).read_text(encoding="utf-8"))
    doc["response"] = "Tampered response text"
    with pytest.raises(ValueError):
        collab_mod.verify_collaboration_proof(doc)


@pytest.mark.tier2
@pytest.mark.f3
def test_f3_orchestrator_empty_prompt_rejected(tmp_path: Path) -> None:
    """SharedReasoningOrchestrator rejects empty prompt with ValueError."""
    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="F3")
    orch = orch_mod.SharedReasoningOrchestrator(
        mode="offline",
        offline_only=True,
        probe_local=False,
        state_dir=tmp_path / "sr",
    )
    with pytest.raises(ValueError):
        orch.run("")


# ---------------------------------------------------------------------------
# F4: Boundaries & Negatives (6)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_honeycomb_resolve_room_key_ambiguity_error(isolated_home: Path) -> None:
    """resolve_room_key fails deterministically on ambiguous queries while preferring exact match."""
    hc = load_honeycomb_module_isolated(isolated_home)
    reg = {
        "rooms": {
            "zoe_1": make_synthetic_room("ZOE ROOM", sister="zoe"),
            "zoe_2": make_synthetic_room("ZOE ROOM", sister="zoe"),
        }
    }
    assert hc.resolve_room_key(reg, "zoe_1") == "zoe_1"
    with pytest.raises((ValueError, KeyError, SystemExit)):
        hc.resolve_room_key(reg, "zoe")


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_honeycomb_roundtable_create_blocks_silent_overwrite(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """roundtable create refuses silent overwrite without --force and succeeds with --force."""
    seed_synthetic_honeycomb_registry(isolated_home)
    r1 = run_honeycomb(["roundtable", "create", "dup-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert r1.returncode == 0
    r2 = run_honeycomb(["roundtable", "create", "dup-rt", "--petals", "alpha_zoe", "gamma_sage"], env=isolated_honeycomb_env)
    assert r2.returncode != 0
    r3 = run_honeycomb(["roundtable", "create", "dup-rt", "--petals", "alpha_zoe", "gamma_sage", "--force"], env=isolated_honeycomb_env)
    assert r3.returncode == 0


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_honeycomb_roundtable_detects_file_overlap_conflict(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """Roundtable creation records conflict when two petals share touched files."""
    r_a = make_synthetic_room("PETAL A", sister="zoe")
    r_a["capsule"] = {"summary": "A", "files": ["guiai/gem/zoe_hex_mesh.py"], "ideas": ["A"]}
    r_b = make_synthetic_room("PETAL B", sister="gemma")
    r_b["capsule"] = {"summary": "B", "files": ["guiai/gem/zoe_hex_mesh.py"], "ideas": ["B"]}
    seed_synthetic_honeycomb_registry(isolated_home, {"petal_a": r_a, "petal_b": r_b})
    res = run_honeycomb(["roundtable", "create", "conflict-rt", "--petals", "petal_a", "petal_b"], env=isolated_honeycomb_env)
    assert res.returncode == 0, res.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    rt = reg["roundtables"]["conflict-rt"]
    assert rt.get("conflicts"), "Expected file-overlap conflict recorded in roundtable"


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_honeycomb_capsule_preserves_long_urls_no_mid_url_cut(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """Transcript URL crossing 360-char boundary is never sliced mid-URL during capsule extraction."""
    mid_room = make_synthetic_room("URL MID PETAL", sister="sage")
    lead_room = make_synthetic_room("URL LEAD PETAL", sister="mono")
    seed_synthetic_honeycomb_registry(isolated_home, {"url_mid": mid_room, "url_lead": lead_room})

    mid_url = "https://example.org/spec/" + ("part/" * 20) + "end_marker_token"
    mid_reply = ("Review " + ("context " * 38)) + mid_url + " and finalize notes."
    seed_synthetic_transcript(isolated_home, mid_room["conversation_id"], "Inspect mid-boundary URL", mid_reply)

    lead_url = "https://example.org/lead/" + ("seg/" * 85) + "tail_marker_token"
    lead_reply = f"{lead_url} trailing notes"
    seed_synthetic_transcript(isolated_home, lead_room["conversation_id"], "Inspect leading URL", lead_reply)

    for key in ("url_mid", "url_lead"):
        res = run_honeycomb(["capsule", key, "--from-transcript"], env=isolated_honeycomb_env)
        assert res.returncode == 0, res.stderr

    reg = load_fake_honeycomb_registry(isolated_home)
    mid_cap = reg["rooms"]["url_mid"]["capsule"]
    mid_text = mid_cap.get("latest_state") or mid_cap.get("last_reply") or mid_cap.get("summary") or ""
    assert len(mid_text) > 100, f"Expected non-empty extracted capsule reply, got {mid_text!r}"
    assert ("https://example.org/" not in mid_text) or (mid_url in mid_text), f"Mid-URL cut detected: {mid_text!r}"

    lead_cap = reg["rooms"]["url_lead"]["capsule"]
    lead_text = lead_cap.get("latest_state") or lead_cap.get("last_reply") or lead_cap.get("summary") or ""
    assert lead_url in lead_text, f"Leading atomic URL was truncated: {lead_text!r}"


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_honeycomb_launch_shell_quotes_metacharacters(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """launch --dry-run quotes metacharacters in room title with shlex.quote."""
    evil_title = "EVIL $(id); rm -rf /"
    evil_room = make_synthetic_room(evil_title, sister="mono", color="amber")
    seed_synthetic_honeycomb_registry(isolated_home, {"evil_room": evil_room})
    res = run_honeycomb(["launch", "evil_room", "--dry-run"], env=isolated_honeycomb_env)
    assert res.returncode == 0, res.stderr
    tokens = shlex.split(res.stdout)
    title_tokens = [tok for tok in tokens if tok.startswith("--title=")]
    assert len(title_tokens) == 1 and evil_title in title_tokens[0], f"Unsafe title tokens: {tokens!r}"
    assert re.search(r"'--title=[^']*EVIL \$\(id\); rm -rf /[^']*'", res.stdout), (
        f"Expected single-quoted --title=... argument in {res.stdout!r}"
    )


@pytest.mark.tier2
@pytest.mark.f4
def test_f4_title_sh_malformed_stdin_and_substring_collision(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """title.sh handles malformed stdin gracefully and prefers exact title over substring."""
    bad = run_title_sh("{not-valid-json", env=isolated_honeycomb_env)
    assert bad.returncode == 0
    rooms = {
        "short_room": make_synthetic_room("ZOE", sister="zoe", color="pink"),
        "long_room": make_synthetic_room("ZOE LAB EXTENDED", sister="gemma", color="amber"),
    }
    seed_synthetic_honeycomb_registry(isolated_home, rooms)
    res = run_title_sh({"agent_state": "working", "conversation_title": "ZOE LAB EXTENDED"}, env=isolated_honeycomb_env)
    assert res.returncode == 0
    assert "ZOE LAB EXTENDED" in res.stdout


# ---------------------------------------------------------------------------
# F5: Boundaries & Negatives (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f5
def test_f5_workbench_rejects_path_traversal_and_symlinks(tmp_path: Path) -> None:
    """Workbench export rejects ../ traversal and symlink destinations."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    wb = wb_mod.create_workbench()
    with pytest.raises(ValueError):
        wb.export_svg(tmp_path / ".." / "escape.svg")
    target = tmp_path / "real.svg"
    link = tmp_path / "link.svg"
    target.write_text("x", encoding="utf-8")
    link.symlink_to(target)
    with pytest.raises(ValueError):
        wb.export_svg(link, overwrite=True)


@pytest.mark.tier2
@pytest.mark.f5
def test_f5_workbench_rejects_silent_overwrite_and_fifo(tmp_path: Path) -> None:
    """Workbench export rejects silent overwrite and directory/FIFO destinations."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    wb = wb_mod.create_workbench()
    dest = tmp_path / "out.gem"
    wb.export_gem_metafile(dest)
    with pytest.raises(FileExistsError):
        wb.export_gem_metafile(dest, overwrite=False)
    fifo = tmp_path / "pipe.gem"
    os.mkfifo(fifo)
    with pytest.raises(ValueError):
        wb.export_gem_metafile(fifo, overwrite=True)


@pytest.mark.tier2
@pytest.mark.f5
def test_f5_workbench_unknown_sister_focus_rejected() -> None:
    """Focusing an unknown sister on CollaborativeGemWorkbench raises ValueError."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    wb = wb_mod.create_workbench()
    with pytest.raises(ValueError):
        wb.focus_sister("nonexistent_sister_xyz")


@pytest.mark.tier2
@pytest.mark.f5
def test_f5_workbench_capsule_bridge_never_touches_real_home(isolated_home: Path) -> None:
    """Honeycomb bridge import/export works in isolated_home and refuses REAL_HOME live registry writes."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    live_reg = REAL_HOME / ".gemini" / "config" / "honeycomb_rooms.json"
    before_sha = sha256_file(live_reg) if live_reg.is_file() else None
    fake_reg = seed_synthetic_honeycomb_registry(isolated_home)
    wb = wb_mod.create_workbench()
    wb.import_petal_capsules(fake_reg)
    out_reg = isolated_home / "out_reg.json"
    wb.sync_honeycomb_roundtable("safe-sync", output_registry_path=out_reg)
    assert out_reg.is_file()
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.export_petal_capsules(live_reg, overwrite=True)
    with pytest.raises(ValueError, match="live Honeycomb registry"):
        wb.sync_honeycomb_roundtable("blocked-sync", output_registry_path=live_reg, overwrite=True)
    assert (sha256_file(live_reg) if live_reg.is_file() else None) == before_sha


@pytest.mark.tier2
@pytest.mark.f5
def test_f5_workbench_window_count_never_exceeds_max_aes_windows() -> None:
    """Repeated ticks and sister focus operations never exceed MAX_AES_APP_WINDOWS."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    aes_mod = require_contract("guiai.gem.seasip_gem", req_id="F5")
    wb = wb_mod.create_workbench()
    for name in ("zoe", "mono", "sage", "eliza"):
        wb.focus_sister(name)
        wb.tick_collaboration(ticks=1)
    assert wb.snapshot_state()["window_count"] <= aes_mod.MAX_AES_APP_WINDOWS


# ---------------------------------------------------------------------------
# F6: Boundaries & Negatives (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f6
def test_f6_pptx_non_zero_file_size_and_valid_zip_opc() -> None:
    """PPTX deliverable is a non-empty valid OPC ZIP archive with [Content_Types].xml."""
    import zipfile

    assert PPTX_DELIVERABLE_PATH.is_file() and PPTX_DELIVERABLE_PATH.stat().st_size > 10_000
    with zipfile.ZipFile(PPTX_DELIVERABLE_PATH, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert zf.testzip() is None


@pytest.mark.tier2
@pytest.mark.f6
def test_f6_pptx_no_forbidden_hygiene_leaks() -> None:
    """Deliverable doc and slides contain zero API keys or private credentials."""
    assert TEAMWORK_DOC_PATH.is_file() and PPTX_DELIVERABLE_PATH.is_file()
    corpus = TEAMWORK_DOC_PATH.read_text(encoding="utf-8") + "\n" + "\n".join(extract_pptx_slide_texts(PPTX_DELIVERABLE_PATH))
    assert not re.search(r"sk-ant-[A-Za-z0-9_-]+", corpus)
    assert "exilekingdom" not in corpus.lower()


@pytest.mark.tier2
@pytest.mark.f6
def test_f6_pptx_no_placeholder_lorem_or_tbd_markers() -> None:
    """Deliverable doc and slides contain zero placeholder, TBD, or Lorem Ipsum tokens."""
    assert TEAMWORK_DOC_PATH.is_file() and PPTX_DELIVERABLE_PATH.is_file()
    corpus = TEAMWORK_DOC_PATH.read_text(encoding="utf-8") + "\n" + "\n".join(extract_pptx_slide_texts(PPTX_DELIVERABLE_PATH))
    for marker in ("LOREM IPSUM", "PLACEHOLDER", "[TBD]", "TODO:"):
        assert marker not in corpus.upper(), f"Found unfinished marker {marker!r} in deliverables"


@pytest.mark.tier2
@pytest.mark.f6
def test_f6_docs_local_markdown_links_valid() -> None:
    """Relative markdown links inside docs/TEAMWORK-IMPROVEMENTS.md resolve on disk."""
    assert TEAMWORK_DOC_PATH.is_file()
    raw_text = TEAMWORK_DOC_PATH.read_text(encoding="utf-8")
    stripped = re.sub(r"```.*?```", "", raw_text, flags=re.DOTALL)
    stripped = re.sub(r"`[^`]+`", "", stripped)
    for target in re.findall(r"\[[^\]]+\]\(([^)\s]+)\)", stripped):
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        clean = target.split("#", 1)[0]
        if clean:
            resolved = (TEAMWORK_DOC_PATH.parent / clean).resolve()
            assert resolved.exists(), f"Broken markdown link {target!r} -> {resolved}"


@pytest.mark.tier2
@pytest.mark.f6
def test_f6_pptx_claims_match_constitutional_honesty() -> None:
    """Presentation and docs explicitly state non-sentience and non-L5 invariants."""
    doc_text, pptx_text = read_deliverable_texts()
    assert_constitutional_deliverable_texts(doc_text, pptx_text)


# ---------------------------------------------------------------------------
# F7: Boundaries & Negatives (6)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_elegance_analyzer_flags_synthetic_spaghetti_below_b() -> None:
    """Negative control: high-CC spaghetti function scores below Grade B (MI < 40)."""
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F7")
    branches = "\n".join(f"    if x == {i}:\n        acc += {i}" for i in range(60))
    spaghetti = f"def spaghetti(x):\n    acc = 0\n{branches}\n    return acc\n"
    res = elegance.analyze_python_source(spaghetti, label="spaghetti.py")
    assert res["max_cc"] >= 50
    assert res["grade"] in ("C", "D")


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_offline_guard_blocks_non_loopback_and_curl() -> None:
    """Autouse offline_guard actively blocks external socket connects and curl."""
    with pytest.raises(RuntimeError, match="non-loopback"):
        socket.create_connection(("example.com", 80), timeout=1)
    with pytest.raises(RuntimeError, match="forbidden command"):
        subprocess.Popen(["curl", "https://example.com"])


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_isolated_home_blocks_real_home_paths(isolated_home: Path) -> None:
    """Autouse isolated_home ensures Path.home() points to tmp_path fake_home, not REAL_HOME."""
    assert Path.home().resolve() == isolated_home.resolve()
    assert Path.home().resolve() != REAL_HOME.resolve()


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_honeycomb_subprocess_strips_antigravity_rpc_env(isolated_honeycomb_env: dict[str, str]) -> None:
    """Honeycomb subprocess environment strips ANTIGRAVITY_* RPC variables."""
    for key in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_CONVERSATION_ID"):
        assert key not in isolated_honeycomb_env
        assert key not in os.environ


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_forbidden_execute_lane_rejected_in_constitutional_packet() -> None:
    """Packet validation rejects auto_execute lane and sentience_claimed=True."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F7")
    with pytest.raises(hex_mod.ConstitutionalViolationError):
        hex_mod.validate_constitutional_packet({"epistemic_lane": "auto_execute"}, epistemic_lane="auto_execute")
    with pytest.raises(hex_mod.ConstitutionalViolationError):
        hex_mod.validate_constitutional_packet({"sentience_claimed": True})


@pytest.mark.tier2
@pytest.mark.f7
def test_f7_no_live_service_mutation_in_builtin_manifest() -> None:
    """All files listed in Antigravity builtin/.manifest remain intact with matching tree digest."""
    builtin_dir = REAL_HOME / ".gemini" / "antigravity-cli" / "builtin"
    manifest = (builtin_dir / ".manifest").read_text(encoding="utf-8").splitlines()
    entries = [ln for ln in manifest if ln.strip()]
    assert len(entries) >= 44
    for rel in manifest:
        if rel.strip():
            assert (builtin_dir / rel.strip()).is_file(), f"Missing builtin file: {rel}"
    checksum_text = (builtin_dir / ".checksum").read_text(encoding="utf-8").strip()
    assert re.fullmatch(r"builtin:[0-9a-f]{64}(?:\ncontrib:[0-9a-f]{64})?", checksum_text), f"Unexpected .checksum format: {checksum_text!r}"
    assert compute_builtin_tree_digest(builtin_dir) == PROTECTED_BASELINE_DIGESTS["builtin_tree"]
