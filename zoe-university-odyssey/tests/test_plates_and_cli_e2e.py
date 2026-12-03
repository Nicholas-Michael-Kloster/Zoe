"""Offline tests for dark-observatory plates, CLI subcommands, and suite runner."""

from __future__ import annotations

import json
import socket
import sys
import types
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from zoe_university_odyssey.cache import save_verified_snapshot
from zoe_university_odyssey.cli import main as cli_main
from zoe_university_odyssey.constants import CONTRACT_ID
from zoe_university_odyssey.plates import generate_all_plates
from zoe_university_odyssey.provenance import assert_clean_text_hygiene, verify_payload_seal
from zoe_university_odyssey.schemas import HarvestSnapshot
from zoe_university_odyssey.siblings import inspect_all_siblings
from zoe_university_odyssey.transfer_modules import run_all_transfers


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*args, **kwargs):
        raise AssertionError("Network access attempted during offline test")

    monkeypatch.setattr(socket, "create_connection", _deny)
    monkeypatch.setattr(urllib.request, "urlopen", _deny)


def test_generate_all_plates_png_and_valid_xml_svg(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    sealed_cache_dir: Path,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    _block_network(monkeypatch)
    sibs = inspect_all_siblings(repo_root=tmp_path)
    report = run_all_transfers(synthetic_snapshot, siblings=sibs, root_dir=tmp_path)
    manifest = json.loads((sealed_cache_dir / "manifest.cnsa2.json").read_text(encoding="utf-8"))

    ev_dir = tmp_path / "evidence"
    out = generate_all_plates(report, ev_dir, manifest_info=manifest, dpi=110)
    assert len(out["png_plates"]) == 2
    assert len(out["svg_plates"]) == 2

    for png_str in out["png_plates"]:
        png_path = Path(png_str)
        assert png_path.is_file()
        header = png_path.read_bytes()[:8]
        assert header == b"\x89PNG\r\n\x1a\n"

    # Verify non-canvas plotted content in all quadrants (no collapsed right half or clipped right edge)
    import numpy as np
    from PIL import Image

    canvas_rgb = np.array([11, 15, 23], dtype=np.uint8)
    for png_str in out["png_plates"]:
        img = np.asarray(Image.open(png_str).convert("RGB"))
        h, w, _ = img.shape
        top_right = img[int(0.12 * h) : int(0.45 * h), int(0.55 * w) : int(0.95 * w)]
        non_canvas_tr = np.any(np.abs(top_right.astype(np.int16) - canvas_rgb) > 12, axis=-1)
        assert float(np.mean(non_canvas_tr)) > 0.15, f"Top-right quadrant blank in {png_str}"

        bottom_band = img[int(0.60 * h) : int(0.90 * h), int(0.10 * w) : int(0.90 * w)]
        non_canvas_bot = np.any(np.abs(bottom_band.astype(np.int16) - canvas_rgb) > 12, axis=-1)
        assert float(np.mean(non_canvas_bot)) > 0.15, f"Bottom band blank in {png_str}"

        # Ensure far-left and far-right outer margin strips remain clean canvas (no edge clipping)
        left_margin = img[int(0.10 * h) : int(0.92 * h), : int(0.008 * w)]
        non_canvas_lm = np.any(np.abs(left_margin.astype(np.int16) - canvas_rgb) > 15, axis=-1)
        assert float(np.mean(non_canvas_lm)) < 0.02, f"Text/element clipped at left edge in {png_str}"

        right_margin = img[int(0.12 * h) : int(0.92 * h), int(0.992 * w) :]
        non_canvas_rm = np.any(np.abs(right_margin.astype(np.int16) - canvas_rgb) > 15, axis=-1)
        assert float(np.mean(non_canvas_rm)) < 0.02, f"Text/element clipped at right edge in {png_str}"

    for svg_str in out["svg_plates"]:
        svg_path = Path(svg_str)
        assert svg_path.is_file()
        svg_text = svg_path.read_text(encoding="utf-8")
        assert_clean_text_hygiene(svg_text, context=svg_path.name)
        root = ET.fromstring(svg_text)
        assert root.tag.endswith("svg")

    map_text = (ev_dir / "zoe-university-odyssey-map.svg").read_text(encoding="utf-8")
    assert "not_present_in_repo" in map_text
    assert "zoe-cephalopod-embodiment" in map_text


def test_cli_verify_cache_run_verify_all_isolated(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _block_network(monkeypatch)
    pkg_root = tmp_path / "pkg"
    data_dir = pkg_root / "data"
    save_verified_snapshot(synthetic_snapshot, data_dir)

    # 1. verify-cache
    rc = cli_main(["verify-cache", "--data-dir", str(data_dir)])
    assert rc == 0
    vc_out = json.loads(capsys.readouterr().out)
    assert vc_out["ok"] is True
    assert vc_out["merkle_match"] is True

    # 2. verify before run (cache valid, no evidence yet)
    rc_pre = cli_main(["verify", "--package-root", str(pkg_root)])
    assert rc_pre == 0
    pre_out = json.loads(capsys.readouterr().out)
    assert pre_out["ok"] is True
    assert pre_out["evidence_checked"] is False

    # 3. run
    rc_run = cli_main(["run", "--package-root", str(pkg_root), "--repo-root", str(tmp_path)])
    assert rc_run == 0
    run_out = json.loads(capsys.readouterr().out)
    assert run_out["ok"] is True

    report_path = pkg_root / "evidence" / "odyssey-report.json"
    assert report_path.is_file()
    report_obj = json.loads(report_path.read_text(encoding="utf-8"))
    ok, errs = verify_payload_seal(report_obj, expected_contract_id=CONTRACT_ID)
    assert ok is True, errs

    # 4. verify after run (checks sealed report & all 4 plates)
    rc_post = cli_main(["verify", "--package-root", str(pkg_root)])
    assert rc_post == 0
    post_out = json.loads(capsys.readouterr().out)
    assert post_out["ok"] is True
    assert post_out["evidence_checked"] is True
    assert post_out["report_seal_ok"] is True
    assert len(post_out["plates_present"]) == 4

    # 5. all
    rc_all = cli_main(["all", "--package-root", str(pkg_root), "--repo-root", str(tmp_path)])
    assert rc_all == 0
    all_out = json.loads(capsys.readouterr().out)
    assert all_out["ok"] is True

    # 6. tamper fails closed
    snap_file = data_dir / "verified_snapshot.json"
    snap_file.write_text(snap_file.read_text(encoding="utf-8").replace("Synthetic", "Tampered", 1), encoding="utf-8")
    assert cli_main(["verify-cache", "--data-dir", str(data_dir)]) == 1
    capsys.readouterr()
    assert cli_main(["run", "--package-root", str(pkg_root)]) == 1
    capsys.readouterr()


def test_cli_harvest_lazy_dispatch(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[Path | None, bool]] = []

    fake_harvester = types.ModuleType("zoe_university_odyssey.harvester")

    def _fake_run_live_harvest(
        out_dir: Path | None = None,
        verify_only: bool = False,
    ) -> dict[str, object]:
        calls.append((out_dir, verify_only))
        return {"ok": True, "verify_only": verify_only, "out_dir": str(out_dir) if out_dir else None}

    import zoe_university_odyssey

    fake_harvester.run_live_harvest = _fake_run_live_harvest  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zoe_university_odyssey.harvester", fake_harvester)
    monkeypatch.setattr(zoe_university_odyssey, "harvester", fake_harvester, raising=False)

    rc_vo = cli_main(["harvest", "--verify-only"])
    assert rc_vo == 0
    out_vo = json.loads(capsys.readouterr().out)
    assert out_vo["verify_only"] is True

    target_dir = tmp_path / "out_data"
    rc_wr = cli_main(["harvest", "--out-dir", str(target_dir)])
    assert rc_wr == 0
    out_wr = json.loads(capsys.readouterr().out)
    assert out_wr["out_dir"] == str(target_dir)
    assert calls == [(None, True), (target_dir, False)]


def test_run_odyssey_suite_script_offline(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _block_network(monkeypatch)
    pkg_root = tmp_path / "suite_pkg"
    save_verified_snapshot(synthetic_snapshot, pkg_root / "data")

    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import run_odyssey_suite  # type: ignore[import-not-found]

    rc = run_odyssey_suite.main(
        ["--package-root", str(pkg_root), "--repo-root", str(tmp_path)]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["verify"]["report_seal_ok"] is True
