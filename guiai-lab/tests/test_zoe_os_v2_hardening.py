"""Hardening and regression tests for Zoe-GEM OS v2 M1 modules."""

from __future__ import annotations

import ast
import copy
import json
import subprocess
from pathlib import Path

from PIL import Image
import pytest

from guiai.gem import gemos_view
from guiai.gem.geometry import verify as verify_scene
from guiai.gem.operating_environment import GemOperatingEnvironment, _validate_no_symlink_path
from guiai.gem.render import write_png
from guiai.gem.zoe_gem_os import hal, os_unification, refine, zoe_os_runtime

REPO_ROOT = Path(__file__).resolve().parents[2]


def _relative_luminance(hex_color: str) -> float:
    hx = hex_color.lstrip("#")
    rgb = [int(hx[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast_ratio(c1: str, c2: str) -> float:
    l1 = _relative_luminance(c1)
    l2 = _relative_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _load_real_manifest() -> dict:
    return json.loads((REPO_ROOT / "config" / "zoe-os-unification.json").read_text(encoding="utf-8"))


def _write_temp_repo(tmp_path: Path, manifest: dict, *, create_sources: bool = True) -> Path:
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    (root / "config" / "zoe-os-unification.json").write_text(json.dumps(manifest), encoding="utf-8")
    if create_sources:
        for c in manifest.get("components", []):
            p = root / c["source_path"]
            if str(c["source_path"]).endswith(".py"):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("# stub\n", encoding="utf-8")
            else:
                p.mkdir(parents=True, exist_ok=True)
        for f in manifest.get("folded_components", []):
            p = root / f["source_path"]
            p.mkdir(parents=True, exist_ok=True)
        for s in manifest.get("kernel_subsystems", []):
            p = root / s["module"]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# kernel\n", encoding="utf-8")
    return root


def test_manifest_schema_validation_errors(tmp_path: Path) -> None:
    empty_root = tmp_path / "missing_repo"
    empty_root.mkdir()
    with pytest.raises(FileNotFoundError):
        os_unification.load_os_unification_manifest(empty_root)

    bad_json_root = tmp_path / "bad_json_repo"
    (bad_json_root / "config").mkdir(parents=True)
    (bad_json_root / "config" / "zoe-os-unification.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        os_unification.load_os_unification_manifest(bad_json_root)

    (bad_json_root / "config" / "zoe-os-unification.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        os_unification.load_os_unification_manifest(bad_json_root)

    base = _load_real_manifest()
    mutations = [
        lambda d: d.__setitem__("schema_version", 1),
        lambda d: d.__setitem__("schema_version", True),
        lambda d: d.__setitem__("contract", "wrong/v1"),
        lambda d: d.__setitem__("constitutional_invariants", []),
        lambda d: d.__setitem__("suites", d["suites"][:-1]),
        lambda d: d["suites"][0].__setitem__("id", True),
        lambda d: d.__setitem__("components", d["components"][:-1]),
        lambda d: d["components"][0].__setitem__("index", 99),
        lambda d: d["components"][0].__setitem__("kind", "exe"),
        lambda d: d["components"][1].__setitem__("source_id", d["components"][0]["source_id"]),
        lambda d: d.__setitem__("folded_components", d["folded_components"][:-1]),
        lambda d: d["folded_components"][0].__setitem__("source_id", d["components"][0]["source_id"]),
        lambda d: d.__setitem__("kernel_subsystems", d["kernel_subsystems"][:-1]),
    ]
    for idx, mutate in enumerate(mutations):
        mutated = copy.deepcopy(base)
        mutate(mutated)
        (bad_json_root / "config" / "zoe-os-unification.json").write_text(json.dumps(mutated), encoding="utf-8")
        with pytest.raises(ValueError, match="manifest"):
            os_unification.load_os_unification_manifest(bad_json_root)


def test_symlink_and_repo_containment_rejected(tmp_path: Path) -> None:
    manifest = _load_real_manifest()
    outside = tmp_path / "outside_dir"
    outside.mkdir()

    # 1. Symlinked component directory
    root1 = _write_temp_repo(tmp_path / "r1", manifest)
    target_comp = root1 / manifest["components"][0]["source_path"]
    target_comp.rmdir()
    target_comp.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        os_unification.list_unified_components(root1)

    # 2. Symlinked folded directory
    root2 = _write_temp_repo(tmp_path / "r2", manifest)
    folded_comp = root2 / manifest["folded_components"][0]["source_path"]
    folded_comp.rmdir()
    folded_comp.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        os_unification.list_folded_components(root2)

    # 3. Unreferenced symlink inside components/
    root3 = _write_temp_repo(tmp_path / "r3", manifest)
    (root3 / "components" / "rogue_link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        os_unification.ablation_distillation_report(root3)

    # 4. Symlinked kernel subsystem module
    root4 = _write_temp_repo(tmp_path / "r4", manifest)
    kmod = root4 / manifest["kernel_subsystems"][0]["module"]
    kmod.unlink()
    outside_py = tmp_path / "outside.py"
    outside_py.write_text("# out\n", encoding="utf-8")
    kmod.symlink_to(outside_py)
    with pytest.raises(ValueError, match="symbolic link"):
        os_unification.verify_unified_os(root4, include_airlock=False)

    # 5. Traversal and absolute path in source_path
    for bad_path in ("../../etc/passwd", "/etc/passwd"):
        m_bad = copy.deepcopy(manifest)
        m_bad["components"][0]["source_path"] = bad_path
        root5 = _write_temp_repo(tmp_path / f"r5_{abs(hash(bad_path))}", m_bad, create_sources=False)
        with pytest.raises(ValueError, match="repository"):
            os_unification.list_unified_components(root5)


def test_ablation_report_part_matching_and_nonempty(tmp_path: Path) -> None:
    manifest = _load_real_manifest()

    # Nested components/foo/sub must NOT count as top-level "sub"
    m_nested = copy.deepcopy(manifest)
    orig_dir = Path(m_nested["components"][0]["source_path"]).name
    m_nested["components"][0]["source_path"] = f"components/nested/{orig_dir}"
    root_nested = _write_temp_repo(tmp_path / "nested", m_nested)
    (root_nested / "components" / orig_dir).mkdir(parents=True, exist_ok=True)
    rep_nested = os_unification.ablation_distillation_report(root_nested)
    assert orig_dir in rep_nested["orphans"]
    assert rep_nested["ok"] is False

    # Missing components/ dir must NOT pass vacuously with 100.0% coverage
    root_empty = _write_temp_repo(tmp_path / "empty_comp", manifest, create_sources=False)
    rep_empty = os_unification.ablation_distillation_report(root_empty)
    assert rep_empty["components_dir_total"] == 0
    assert rep_empty["coverage_percent"] == 0.0
    assert rep_empty["ok"] is False

    # Extra orphan directory fails ablation
    root_orphan = _write_temp_repo(tmp_path / "orphan_repo", manifest)
    (root_orphan / "components" / "unexpected-orphan").mkdir()
    rep_orphan = os_unification.ablation_distillation_report(root_orphan)
    assert rep_orphan["orphan_count"] == 1
    assert rep_orphan["orphans"] == ["unexpected-orphan"]
    assert rep_orphan["ok"] is False


def test_export_airlock_hardening(tmp_path: Path) -> None:
    non_git = tmp_path / "not_git"
    non_git.mkdir()
    with pytest.raises(ValueError, match=r"\.git"):
        os_unification.run_export_airlock(non_git)

    git_repo = tmp_path / "git_repo"
    git_repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=git_repo, check=True)
    (git_repo / "README.md").write_text("clean repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=git_repo, check=True)

    symlink_git_repo = tmp_path / "symlink_git_repo"
    symlink_git_repo.mkdir()
    (symlink_git_repo / ".git").symlink_to(git_repo / ".git", target_is_directory=True)
    with pytest.raises(ValueError, match=r"\.git"):
        os_unification.run_export_airlock(symlink_git_repo)

    for bad_sev in ("BOGUS", "", "   ", "LOW"):
        with pytest.raises(ValueError, match="fail_on"):
            os_unification.run_export_airlock(git_repo, fail_on=bad_sev)

    res = os_unification.run_export_airlock(git_repo, fail_on="info")
    assert res["ok"] is True
    assert res["exit_code"] == 0
    assert res["fail_on"] == "INFO"


def test_unified_os_document_rejects_unknown_module() -> None:
    for bad_mod in ("nonexistent-layer", "", "suite99-unknown"):
        with pytest.raises(ValueError, match="unknown unified OS layer"):
            os_unification.unified_os_document(bad_mod, REPO_ROOT)


def test_verify_unified_os_complexity_below_20() -> None:
    os_file = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "os_unification.py"
    tree = ast.parse(os_file.read_text(encoding="utf-8"))
    vg_by_name = {
        n.name: refine._cyclomatic_complexity(n)
        for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert vg_by_name["verify_unified_os"] <= 20

    owned_py = [
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "os_unification.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "hal.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "refine.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "gemos_view.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_os_runtime.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "operating_environment.py",
        Path(__file__).resolve(),
    ]
    for p in owned_py:
        rep = refine.audit_python_file(p, max_vg=25)
        assert rep["ok"] is True, (p.name, rep)
        assert rep["em_dash_count"] == 0, p.name


def test_png_layout_no_truncation_and_high_contrast(tmp_path: Path) -> None:
    # Verify WCAG AA contrast >= 4.5:1 across all 6 suite accents against titlebar (#ffffff) and badge bg (#eeecee)
    assert "#adaa00" not in os_unification._SUITE_ACCENT.values()
    for sid, accent in os_unification._SUITE_ACCENT.items():
        assert _contrast_ratio(accent, os_unification._C_BG) >= 4.5, (sid, accent)
        assert _contrast_ratio(accent, os_unification._C_BADGE_BG) >= 4.5, (sid, accent)

    for layer_id in os_unification.UNIFIED_OS_LAYERS:
        scene, _ = os_unification.unified_os_document(layer_id, REPO_ROOT)
        chk = verify_scene(scene)
        assert chk.passed, (layer_id, chk.text())

    # Overview layer checks: full suite titles & component rows
    ov_scene, _ = os_unification.unified_os_document("unified-os", REPO_ROOT)
    ov_texts = {obj["id"]: obj["text"] for obj in ov_scene.objects if obj["type"] == "text"}
    assert "Collider Physics Lab" in ov_texts["suite_title_6"]
    assert "kloster-impossibility-bounds -> BOUNDS.SYS" in ov_texts["suite_6_item_54"]

    # Suite 6 detail checks: full header, wrapped summary, (OK) source path, badge contrast
    s6_scene, _ = os_unification.unified_os_document("suite6-cryptophysics", REPO_ROOT)
    s6_texts = {obj["id"]: obj["text"] for obj in s6_scene.objects if obj["type"] == "text"}
    assert "kloster-impossibility-bounds" in s6_texts["comp_hdr_54"]
    assert "Stopping Law Engine" in s6_texts["comp_hdr_54"]
    assert s6_texts["comp_src_54"].endswith("(OK)")
    summary_parts = [v for k, v in sorted(s6_texts.items()) if k.startswith("comp_sum_54_")]
    assert len(summary_parts) >= 2
    assert "collision/entropy bounds." in " ".join(summary_parts)

    # Render unified-os and suite6-cryptophysics to 1200x712 RGB PNGs and check pixels
    for layer_id in ("unified-os", "suite6-cryptophysics"):
        scene, _ = os_unification.unified_os_document(layer_id, REPO_ROOT)
        png_path = tmp_path / f"{layer_id}.png"
        write_png(scene, png_path)
        with Image.open(png_path) as im:
            assert im.size == (1200, 712)
            assert im.mode == "RGB"
            extrema = im.getextrema()
            assert any(lo < hi for lo, hi in extrema)


def test_operating_environment_rejects_empty_and_whitespace_paths(tmp_path: Path) -> None:
    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for bad in ("", "   ", "\t\n", None, 123, "foo\x00bar", "../escape"):
        with pytest.raises(ValueError):
            _validate_no_symlink_path(bad)
        with pytest.raises(ValueError):
            env.export("unified-os", bad)
        with pytest.raises(ValueError):
            env.snapshot(bad)

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    link_dir = tmp_path / "link_dir"
    link_dir.symlink_to(real_dir, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        env.export("unified-os", link_dir / "out.json")


def test_hal_classify_malformed_inputs_and_ram_edge_cases() -> None:
    for bad_obs in (None, [], "bad", 123, {}):
        res = hal.classify_host_silicon_tier(bad_obs)
        assert res["resolved_tier"]["tier"] == "T4"
        assert res["ram_total_mb"] == 0
        assert res["auto_flash_allowed"] is False

    for bad_ram in (True, False, float("nan"), float("inf"), float("-inf"), -1, "not_int", None):
        res = hal.classify_host_silicon_tier({"profile": "LAPTOP_BARE_METAL", "probe": {"memory": {"ram_total_mb": bad_ram}}})
        assert res["ram_total_mb"] == 0
        assert res["resolved_tier"]["tier"] == "T4"
        assert res["auto_flash_allowed"] is False


def test_hal_t0_t1_hints_and_t2_to_t5_preservation() -> None:
    assert hal.classify_host_silicon_tier({"profile": "C64_8BIT"})["resolved_tier"]["tier"] == "T0"
    assert hal.classify_host_silicon_tier({"probe": {"cpu": {"arch": "6510"}}})["resolved_tier"]["tier"] == "T0"
    assert hal.classify_host_silicon_tier({"probe": {"memory": {"ram_total_mb": 0.064}}})["resolved_tier"]["tier"] == "T0"
    assert hal.classify_host_silicon_tier({"probe": {"memory": {"ram_total_mb": 1}}})["resolved_tier"]["tier"] == "T0"

    assert hal.classify_host_silicon_tier({"profile": "ATARI_ST"})["resolved_tier"]["tier"] == "T1"
    assert hal.classify_host_silicon_tier({"profile": "16BIT_DOS"})["resolved_tier"]["tier"] == "T1"
    assert hal.classify_host_silicon_tier({"probe": {"cpu": {"arch": "68000"}}})["resolved_tier"]["tier"] == "T1"

    assert hal.classify_host_silicon_tier({"profile": "MICRO_HUD_HEADLAMP"})["resolved_tier"]["tier"] == "T2"
    assert hal.classify_host_silicon_tier({"profile": "PORTRAIT_PHONE_TOUCH"})["resolved_tier"]["tier"] == "T3"
    assert hal.classify_host_silicon_tier({"profile": "LAPTOP_BARE_METAL", "probe": {"memory": {"ram_total_mb": 16384}}})["resolved_tier"]["tier"] == "T4"
    assert hal.classify_host_silicon_tier({"profile": "BEOWULF_COMPUTE_NODE"})["resolved_tier"]["tier"] == "T5"
    assert hal.classify_host_silicon_tier({"probe": {"memory": {"ram_total_mb": 65536}}})["resolved_tier"]["tier"] == "T5"

    # Huge integers exceeding IEEE-754 float range must not raise OverflowError
    huge_res = hal.classify_host_silicon_tier({"probe": {"memory": {"ram_total_mb": 10**400}}})
    assert huge_res["resolved_tier"]["tier"] == "T5"
    assert huge_res["ram_total_mb"] == 10**400
    assert huge_res["auto_flash_allowed"] is False

    # Substring false positives ("GEOS" in "GEOSPATIAL", "DOS" in "PSEUDOS") and workstation RAM >= 1024 MB
    geospatial = hal.classify_host_silicon_tier(
        {"probe": {"cpu": {"model": "Geospatial Workstation CPU"}, "memory": {"ram_total_mb": 16384}}}
    )
    assert geospatial["resolved_tier"]["tier"] == "T4"
    pseudos = hal.classify_host_silicon_tier(
        {"probe": {"cpu": {"model": "Fedora Linux Pseudos CPU"}, "memory": {"ram_total_mb": 16384}}}
    )
    assert pseudos["resolved_tier"]["tier"] == "T4"
    workstation_dos = hal.classify_host_silicon_tier(
        {"probe": {"cpu": {"model": "DOS Emulator Host"}, "memory": {"ram_total_mb": 16384}}}
    )
    assert workstation_dos["resolved_tier"]["tier"] == "T4"
    assert hal.classify_host_silicon_tier({"target": "GEOS64"})["resolved_tier"]["tier"] == "T0"
    assert hal.classify_host_silicon_tier({"target": "GEOS"})["resolved_tier"]["tier"] == "T0"
    assert hal.classify_host_silicon_tier({"target": "VIEWMAX"})["resolved_tier"]["tier"] == "T1"
    assert hal.classify_host_silicon_tier({"profile": "RETRO_C64", "probe": {"memory": {"ram_total_mb": 1024}}})["resolved_tier"]["tier"] == "T0"

    contract = hal.verify_hal_contract()
    assert contract["ok"] is True
    assert len(hal.HAL_PRIMITIVES) == 6
    assert contract["auto_flash_allowed"] is False


def test_refine_decision_nodes_syntax_unicode_max_vg_and_symlinks(tmp_path: Path) -> None:
    # 1. Match/case and TryStar increase V(G)
    py_match = tmp_path / "modern_py.py"
    py_match.write_text(
        "def f(x):\n"
        "    match x:\n"
        "        case 1:\n"
        "            return 1\n"
        "        case 2:\n"
        "            return 2\n"
        "    try:\n"
        "        pass\n"
        "    except* ValueError:\n"
        "        pass\n",
        encoding="utf-8",
    )
    rep_match = refine.audit_python_file(py_match)
    assert rep_match["ok"] is True
    assert rep_match["max_vg"] >= 5

    # 2. SyntaxError returns structured ok=False
    py_syn = tmp_path / "bad_syn.py"
    py_syn.write_text("def broken(:\n", encoding="utf-8")
    rep_syn = refine.audit_python_file(py_syn)
    assert rep_syn["ok"] is False
    assert rep_syn["max_vg_function"] == "<syntax-error>"
    assert "SyntaxError" in rep_syn["error"]
    run_syn = refine.run_refinement_audit(tmp_path, target_paths=[py_syn])
    assert run_syn["ok"] is False
    assert run_syn["promotion_state"] == "CANDIDATE"

    # 3. UnicodeDecodeError returns structured ok=False
    py_bin = tmp_path / "bad_utf8.py"
    py_bin.write_bytes(b"\xff\xfe\x80\n")
    rep_bin = refine.audit_python_file(py_bin)
    assert rep_bin["ok"] is False
    assert rep_bin["max_vg_function"] == "<unicode-error>"
    assert "UnicodeDecodeError" in rep_bin["error"]

    # 4. U+2014 em dash rejected
    py_em = tmp_path / "em_dash.py"
    py_em.write_text("# bad \u2014 dash\n", encoding="utf-8")
    rep_em = refine.audit_python_file(py_em)
    assert rep_em["em_dash_count"] == 1
    assert rep_em["ok"] is False

    # 5. max_vg validation
    for bad_vg in (0, -5, True, False, 2.5, "10"):
        with pytest.raises(ValueError, match="max_vg"):
            refine.audit_python_file(py_match, max_vg=bad_vg)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="max_vg"):
            refine.run_refinement_audit(tmp_path, target_paths=[py_match], max_vg=bad_vg)  # type: ignore[arg-type]

    # 6. Symlink & traversal rejection
    link_file = tmp_path / "link.py"
    link_file.symlink_to(py_match)
    broken_link = tmp_path / "broken_link.py"
    broken_link.symlink_to(tmp_path / "nonexistent.py")
    ledger_link = tmp_path / "ledger_link.jsonl"
    ledger_link.symlink_to(tmp_path / "real_ledger.jsonl")

    for bad_target in (link_file, broken_link, tmp_path / ".." / "modern_py.py"):
        with pytest.raises(ValueError):
            refine.run_refinement_audit(tmp_path, target_paths=[bad_target])

    with pytest.raises(ValueError):
        refine.run_refinement_audit(tmp_path, target_paths=[py_match], ledger_path=ledger_link)
    assert not (tmp_path / "real_ledger.jsonl").exists()


def test_gemos_view_hardening_exit_code_2_and_out_dir_validation(capsys, tmp_path: Path) -> None:
    real_out = tmp_path / "real_out"
    real_out.mkdir()
    link_out = tmp_path / "link_out"
    link_out.symlink_to(real_out, target_is_directory=True)

    bad_invocations = [
        ["geos", "--build-d64", "--out-dir", str(link_out)],
        ["geos", "--build-d64", "--out-dir", str(link_out / "nested")],
        ["geos", "--build-d64", "--out-dir", "../escape"],
        ["geos", "--build-d64", "--out-dir", ""],
        ["themes", "--scheme", "nonexistent_scheme"],
        ["realms", "--realm", "nonexistent_realm"],
        ["pixel", "--device", "nonexistent_device"],
        ["braille", "unknown_template"],
        ["braille", "flower", "--cols", "0"],
        ["braille", "flower", "--cols", "999"],
        ["braille", "dvx", "--cols", "0"],
        ["braille", "dvx", "--cols", "999"],
        ["refine", "--max-vg", "0"],
        ["spotlight", "crypto", "--limit", "0"],
    ]
    for argv in bad_invocations:
        rc = gemos_view.main(argv)
        captured = capsys.readouterr()
        assert rc == 2, (argv, captured)
        assert captured.err.strip() != "", argv
        assert captured.out == "", argv

    assert gemos_view.main(["braille", "flower", "--cols", "16"]) == 0
    assert gemos_view.main(["braille", "flower", "--cols", "96"]) == 0
    assert gemos_view.main(["braille", "dvx"]) == 0
    capsys.readouterr()


def test_runtime_shell_hardening_strip_drawer_wifi_and_subprocess(capsys, tmp_path: Path, monkeypatch) -> None:
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}

    # Whitespace stripping & multi-space tokenization
    assert zoe_os_runtime._dispatch_shell_cmd("  status  ", tmp_path, report) is True
    assert "LAPTOP_BARE_METAL" in capsys.readouterr().out
    assert zoe_os_runtime._dispatch_shell_cmd("\thal\t", tmp_path, report) is True
    assert "HAL.SYS" in capsys.readouterr().out
    assert zoe_os_runtime._dispatch_shell_cmd("  spotlight   shannon   otp ", tmp_path, report) is True
    assert "BOUNDS.SYS" in capsys.readouterr().out
    assert zoe_os_runtime._dispatch_shell_cmd("drawer   add   valid note", tmp_path, report) is True
    assert "Saved to hardware drawer" in capsys.readouterr().out

    # Blank & control characters rejected cleanly
    for bad_cmd in ("", "   ", "status\x00", "status\x1b[31m"):
        assert zoe_os_runtime._dispatch_shell_cmd(bad_cmd, tmp_path, report) is True
    capsys.readouterr()

    # Exit/quit with padding
    assert zoe_os_runtime._dispatch_shell_cmd("  quit  ", tmp_path, report) is False
    assert zoe_os_runtime._dispatch_shell_cmd(" exit ", tmp_path, report) is False

    # Empty drawer add rejected
    drawer_empty_dir = tmp_path / "drawer_empty"
    drawer_empty_dir.mkdir()
    assert zoe_os_runtime._dispatch_shell_cmd("drawer add", drawer_empty_dir, report) is True
    assert "Usage:" in capsys.readouterr().out
    assert zoe_os_runtime._dispatch_shell_cmd("drawer add   ", drawer_empty_dir, report) is True
    assert "Usage:" in capsys.readouterr().out
    zoe_os_runtime._cmd_drawer_add(drawer_empty_dir, report, "   ")
    assert "Usage:" in capsys.readouterr().out
    assert not (drawer_empty_dir / "nick_drawer.json").exists()

    # Wifi flag injection blocked before subprocess.call
    calls: list[list[str]] = []

    def fake_call(argv, *args, **kwargs):
        calls.append(list(argv))
        raise FileNotFoundError("missing binary")

    monkeypatch.setattr(zoe_os_runtime.subprocess, "call", fake_call)
    for bad_wifi in ("wifi -evil psk", "wifi myssid --flag", "wifi - -", "wifi onlyssid"):
        assert zoe_os_runtime._dispatch_shell_cmd(bad_wifi, tmp_path, report) is True
        capsys.readouterr()
    assert calls == []

    # Subprocess wrappers catch FileNotFoundError cleanly
    monkeypatch.setattr(zoe_os_runtime.os, "sync", lambda: None, raising=False)
    for sys_cmd in ("net", "fb", "reboot", "poweroff", "wifi HomeNet Secret123"):
        assert zoe_os_runtime._dispatch_shell_cmd(sys_cmd, tmp_path, report) is True
        out = capsys.readouterr().out
        assert "unavailable" in out, (sys_cmd, out)
