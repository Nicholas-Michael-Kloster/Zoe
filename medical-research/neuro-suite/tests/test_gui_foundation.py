"""Unit, QThread worker, geometry, and offscreen layout tests for neuro_suite.gui (M1)."""

from __future__ import annotations

import gc
import importlib
import json
import math
import os
import subprocess
import sys
import threading
import time
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEventLoop, QPointF, Qt, QTimer
from PyQt6.QtGui import QImage, QMouseEvent
from PyQt6.QtWidgets import QApplication

from neuro_suite.builds import SISTERS_BUILD_REGISTRY
from neuro_suite.cli import build_parser, collect_doctor_report, collect_info_report
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.app import launch_workbench, parse_window_size
from neuro_suite.gui.main_window import NeuroWorkbenchWindow, audit_window_layout
from neuro_suite.gui.tabs import (
    TAB_SPECS,
    create_tab,
    register_tab_specs,
    resolve_tab_slug,
)
from neuro_suite.gui.tabs.base import PlaceholderSisterTab
from neuro_suite.gui.themes import (
    SISTER_COLORS,
    ThemeMode,
    get_palette_tokens,
    get_stylesheet,
    parse_theme_mode,
)
from neuro_suite.gui.widgets import AdvisoryBanner, JsonMarkdownExportBar
from neuro_suite.gui.workers import (
    MATPLOTLIB_LOCK,
    CancellationToken,
    ProgressCallback,
    TaskCancelledError,
    WorkerTracker,
    make_cancellable_http_client,
    run_in_thread,
)
from neuro_suite.gui.zoe_center import (
    HEX_SEATS,
    HoneycombWidget,
    ZoeCenterTab,
    axial_to_pixel,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_EXE = sys.executable


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    inst = QApplication.instance()
    if isinstance(inst, QApplication):
        return inst
    return QApplication(["pytest-gui"])


def _pump_until(
    app: QApplication,
    predicate: Any,
    *,
    timeout_ms: int = 4000,
) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 25)
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 25)
    return bool(predicate())


def test_themes_and_stylesheet_hygiene() -> None:
    assert parse_theme_mode("dark") == ThemeMode.DARK_OBSERVATORY
    assert parse_theme_mode("dark_observatory") == ThemeMode.DARK_OBSERVATORY
    assert parse_theme_mode("FL41") == ThemeMode.FL41_ROSE_AMBER
    assert parse_theme_mode("fl41_rose_amber") == ThemeMode.FL41_ROSE_AMBER
    assert parse_theme_mode(ThemeMode.FL41_ROSE_AMBER) == ThemeMode.FL41_ROSE_AMBER

    with pytest.raises(ValidationError):
        parse_theme_mode("neon_invalid")

    expected_sisters = {
        "zoe",
        "gemma",
        "eliza",
        "sage",
        "tosi",
        "mono",
        "flora",
        "tetra",
        "lumen",
    }
    assert set(SISTER_COLORS.keys()) == expected_sisters

    for mode in (ThemeMode.DARK_OBSERVATORY, ThemeMode.FL41_ROSE_AMBER):
        tokens = get_palette_tokens(mode)
        assert tokens["bg_window"].startswith("#")
        assert tokens["text_primary"].startswith("#")
        qss = get_stylesheet(mode)
        assert "QMainWindow" in qss
        assert "\u2014" not in qss


def test_honeycomb_axial_geometry_and_hit_testing(qapp: QApplication) -> None:
    origin = QPointF(250.0, 200.0)
    radius = 60.0
    expected_coords: dict[str, tuple[int, int]] = {
        "zoe": (0, 0),
        "gemma": (0, -1),
        "tosi": (1, -1),
        "mono": (2, -1),
        "tetra": (1, 0),
        "eliza": (0, 1),
        "sage": (-1, 1),
        "flora": (-2, 1),
        "lumen": (-1, 0),
    }
    assert len(HEX_SEATS) == 9
    for slug, _name, (q, r) in HEX_SEATS:
        assert expected_coords[slug] == (q, r)
        pt = axial_to_pixel(q, r, radius, origin)
        assert math.isclose(pt.x(), origin.x() + radius * 1.5 * q, rel_tol=1e-9)
        assert math.isclose(
            pt.y(),
            origin.y() + radius * math.sqrt(3.0) * (r + q / 2.0),
            rel_tol=1e-9,
        )

    widget = HoneycombWidget()
    widget.resize(520, 360)
    widget.show()
    qapp.processEvents()

    polys = widget.seat_polygons()
    centers = widget.seat_centers()
    assert len(polys) == 9

    widget_rect = widget.rect()
    slugs = list(polys.keys())
    for idx_a, slug_a in enumerate(slugs):
        poly_a = polys[slug_a]
        assert not poly_a.isEmpty()
        assert widget_rect.contains(poly_a.boundingRect().toAlignedRect())
        assert widget.seat_at_point(centers[slug_a]) == slug_a
        for slug_b in slugs[idx_a + 1 :]:
            assert poly_a.intersected(polys[slug_b]).isEmpty()

    selected: list[str] = []
    activated: list[str] = []
    widget.sister_selected.connect(selected.append)
    widget.sister_activated.connect(activated.append)

    gemma_pt = centers["gemma"]
    press_ev = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        gemma_pt,
        gemma_pt,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mousePressEvent(press_ev)
    assert widget.selected_slug() == "gemma"
    assert selected == ["gemma"]

    dbl_ev = QMouseEvent(
        QMouseEvent.Type.MouseButtonDblClick,
        gemma_pt,
        gemma_pt,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mouseDoubleClickEvent(dbl_ev)
    assert activated == ["gemma"]
    widget.close()


def test_cancellable_http_client_aborts_before_open_and_during_retry() -> None:
    tok_pre = CancellationToken()
    tok_pre.cancel()
    called = False

    def _never_called(_req: Any, timeout: float | None = None) -> Any:
        nonlocal called
        called = True
        raise AssertionError("opener should not be called when already cancelled")

    client_pre = make_cancellable_http_client(tok_pre, base_opener=_never_called)
    with pytest.raises(TaskCancelledError):
        client_pre.fetch_bytes("https://example.invalid/data")
    assert called is False

    tok_retry = CancellationToken()
    attempts = 0

    def _failing_opener(req: Any, timeout: float | None = None) -> Any:
        nonlocal attempts
        attempts += 1
        hdrs = Message()
        hdrs["Retry-After"] = "2"

        def _cancel_soon() -> None:
            time.sleep(0.06)
            tok_retry.cancel()

        threading.Thread(target=_cancel_soon, daemon=True).start()
        raise urllib.error.HTTPError(
            req.full_url,
            429,
            "Too Many Requests",
            hdrs,
            None,
        )

    client_retry = make_cancellable_http_client(
        tok_retry,
        timeout=5.0,
        max_retries=3,
        base_opener=_failing_opener,
    )
    t0 = time.monotonic()
    with pytest.raises(TaskCancelledError):
        client_retry.fetch_bytes("https://example.invalid/retry")
    elapsed = time.monotonic() - t0
    assert attempts == 1
    assert elapsed < 1.0


def test_cancellable_http_client_aborts_mid_chunked_read() -> None:
    tok = CancellationToken()
    reads = 0

    class _ChunkedResp:
        def __enter__(self) -> _ChunkedResp:
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

        def read(self, amt: int | None = None) -> bytes:
            nonlocal reads
            reads += 1
            if reads == 1:
                tok.cancel()
                return b"chunk1"
            return b"chunk2"

    client = make_cancellable_http_client(tok, base_opener=lambda _r, timeout=None: _ChunkedResp())
    with pytest.raises(TaskCancelledError):
        client.fetch_bytes("https://example.invalid/stream")
    assert reads == 1


def test_matplotlib_lock_and_workbench_worker_lifecycle(qapp: QApplication) -> None:
    assert MATPLOTLIB_LOCK.acquire(timeout=1.0)
    MATPLOTLIB_LOCK.release()

    tracker = WorkerTracker()
    results: list[Any] = []
    progress_events: list[tuple[int, str]] = []
    finished_flags: list[bool] = []

    def _ok_task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, int]:
        token.raise_if_cancelled()
        progress_cb(50, "Halfway \u2014 done")
        return {"answer": 42}

    h_ok = run_in_thread(
        _ok_task,
        label="ok-task",
        tracker=tracker,
        on_progress=lambda pct, msg: progress_events.append((pct, msg)),
        on_succeeded=lambda res: results.append(res),
        on_finished=lambda: finished_flags.append(True),
    )
    assert _pump_until(qapp, lambda: len(finished_flags) == 1 and tracker.active_count() == 0)
    assert h_ok.wait(2000)
    assert results == [{"answer": 42}]
    assert progress_events == [(50, "Halfway - done")]

    failures: list[str] = []
    fail_done: list[bool] = []

    def _fail_task(_token: CancellationToken, _progress_cb: ProgressCallback) -> None:
        raise ValueError("broken \u2014 input")

    run_in_thread(
        _fail_task,
        label="fail-task",
        tracker=tracker,
        on_failed=lambda msg: failures.append(msg),
        on_finished=lambda: fail_done.append(True),
    )
    assert _pump_until(qapp, lambda: len(fail_done) == 1 and tracker.active_count() == 0)
    assert len(failures) == 1
    assert "\u2014" not in failures[0]
    assert "broken - input" in failures[0]

    cancelled_events: list[bool] = []
    cancel_done: list[bool] = []

    def _slow_task(token: CancellationToken, _progress_cb: ProgressCallback) -> str:
        for _ in range(100):
            token.raise_if_cancelled()
            time.sleep(0.02)
        return "unreachable"

    h_cancel = run_in_thread(
        _slow_task,
        label="slow-task",
        tracker=tracker,
        on_cancelled=lambda: cancelled_events.append(True),
        on_finished=lambda: cancel_done.append(True),
    )
    QTimer.singleShot(40, h_cancel.cancel)
    assert _pump_until(qapp, lambda: len(cancel_done) == 1 and tracker.active_count() == 0)
    assert h_cancel.wait(2000)
    assert cancelled_events == [True]


def test_tab_registry_and_placeholder_fallback(monkeypatch: pytest.MonkeyPatch, qapp: QApplication) -> None:
    specs = register_tab_specs()
    assert len(specs) == 8
    assert len(TAB_SPECS) == 8
    assert [s.build_id for s in specs] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert [s.subcommand for s in specs] == [str(b["subcommand"]) for b in SISTERS_BUILD_REGISTRY]

    assert resolve_tab_slug("zoe") == "zoe"
    assert resolve_tab_slug("trials") == "gemma"
    assert resolve_tab_slug("dossier-filter") == "tosi"
    assert resolve_tab_slug("shield") == "lumen"

    with pytest.raises(ValidationError):
        resolve_tab_slug("   ")
    with pytest.raises(ValidationError):
        resolve_tab_slug("unknown_sister")

    real_import = importlib.import_module

    def _fake_import(name: str, package: str | None = None) -> Any:
        if name == "neuro_suite.gui.tabs.tab_trials":
            exc = ModuleNotFoundError("No module named 'neuro_suite.gui.tabs.tab_trials'")
            exc.name = "neuro_suite.gui.tabs.tab_trials"
            raise exc
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _fake_import)
    tab = create_tab("gemma", dry_run_shield=True)
    assert isinstance(tab, PlaceholderSisterTab)
    assert tab.slug == "gemma"
    assert tab.build_id == 1
    assert tab.dry_run_shield is True
    assert tab.advisory_only is True
    assert tab.clinical_action_authorized is False
    assert tab.sentience_claimed is False
    tab.cleanup()


def test_advisory_banner_and_export_bar_validation(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    banner = AdvisoryBanner()
    assert banner.advisory_only is True
    assert banner.clinical_action_authorized is False
    assert banner.sentience_claimed is False
    assert "not medical advice" in banner.disclaimer_text.lower()
    assert "\u2014" not in banner.disclaimer_text

    with pytest.raises(ValidationError):
        JsonMarkdownExportBar.write_json_file("   ", {"a": 1})
    with pytest.raises(ValidationError):
        JsonMarkdownExportBar.write_markdown_file(tmp_path, "valid")
    with pytest.raises(ValueError):
        JsonMarkdownExportBar.write_markdown_file(tmp_path / "bad.md", "bad \u2014 dash")

    out_json = JsonMarkdownExportBar.write_json_file(tmp_path / "ok.json", {"x": "a \u2014 b"})
    out_md = JsonMarkdownExportBar.write_markdown_file(tmp_path / "ok.md", "# Header\nBody\n")
    assert "\u2014" not in out_json.read_text(encoding="utf-8")
    assert "# Header" in out_md.read_text(encoding="utf-8")


@pytest.mark.parametrize("size", [(1440, 900), (1280, 800)])
def test_workbench_window_tabs_theme_toggle_and_layout_audit(
    size: tuple[int, int],
    qapp: QApplication,
) -> None:
    win = NeuroWorkbenchWindow(
        theme=ThemeMode.DARK_OBSERVATORY,
        initial_tab="zoe",
        dry_run_shield=True,
    )
    win.resize(size[0], size[1])
    win.show()
    qapp.processEvents()

    assert win.advisory_banner.advisory_only is True
    assert win.advisory_banner.clinical_action_authorized is False
    assert win.advisory_banner.sentience_claimed is False
    assert win.dry_run_shield_enabled() is True
    assert win.current_slug() == "zoe"

    for slug in win.all_tab_slugs():
        win.switch_tab(slug)
        qapp.processEvents()
        audit = audit_window_layout(win)
        assert audit["ok"] is True, f"Layout audit failed for {slug} at {size}: {audit}"

    assert win.toggle_theme() == ThemeMode.FL41_ROSE_AMBER
    qapp.processEvents()
    win.switch_tab("zoe")
    qapp.processEvents()
    audit_fl41 = audit_window_layout(win)
    assert audit_fl41["ok"] is True, f"FL-41 layout audit failed at {size}: {audit_fl41}"

    assert win.toggle_theme() == ThemeMode.DARK_OBSERVATORY
    win.close()
    qapp.processEvents()


def test_zoe_center_async_doctor_ping_and_cancel(
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    import neuro_suite.gui.zoe_center as zc

    def _fake_doctor_report(*, ping_apis: bool = False, client: Any = None) -> tuple[dict[str, Any], int]:
        if ping_apis:
            time.sleep(0.05)
        return (
            {
                "ok": True,
                "python": {"version": "3.14.4", "ok": True},
                "packages": {
                    "PyQt6": {"installed": True, "status": "available"},
                    "numpy": {"installed": True, "status": "available"},
                    "scipy": {"installed": True, "status": "available"},
                    "matplotlib": {"installed": True, "status": "available"},
                    "pypdf": {"installed": True, "status": "available"},
                    "torch": {"installed": True, "status": "available"},
                },
                "bio_bert": {"sys_path_importable": True, "env_installed": False, "path": "/mock"},
                "neuro_oncology_live": {"exists": True, "path": "/mock_live"},
                "pdf_backend": {"matplotlib_pdf_pages": True, "pypdf": True},
                "builds": {
                    "total": 8,
                    "implemented": 8,
                    "items": [
                        {"sister": str(b["sister"]), "implemented": True}
                        for b in SISTERS_BUILD_REGISTRY
                    ],
                },
                "apis": {
                    "requested": ping_apis,
                    "all_ok": True if ping_apis else None,
                    "endpoints": {
                        "clinicaltrials": {"ok": True, "elapsed_ms": 12.3}
                    }
                    if ping_apis
                    else {},
                },
            },
            0,
        )

    monkeypatch.setattr(zc, "collect_doctor_report", _fake_doctor_report)
    center = ZoeCenterTab()
    center.show()
    qapp.processEvents()

    assert center.doctor_table.rowCount() >= 8
    center.start_api_ping()
    assert _pump_until(qapp, lambda: not center.cancel_ping_btn.isEnabled())
    assert "5/5 reachable" in center._ping_status.text()

    center.cleanup()
    center.close()


def test_headless_guard_cli_and_screenshot_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parser = build_parser()
    info = collect_info_report()
    assert len(info["builds"]) == 8
    assert parser.prog == "neuro-suite"

    with pytest.raises(ValidationError):
        parse_window_size("not-a-size")
    with pytest.raises(ValidationError):
        parse_window_size("400x300")
    with pytest.raises(ValidationError):
        launch_workbench(["--screenshot-dir", "   "])

    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    rc_headless = launch_workbench([])
    assert rc_headless == 1

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    cap_dir = tmp_path / "captures"
    rc_cap = launch_workbench(
        ["--theme", "fl41", "--size", "1280x800", "--screenshot-dir", str(cap_dir)]
    )
    assert rc_cap == 0

    audit_path = cap_dir / "layout_audit.json"
    assert audit_path.is_file()
    audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit_data["all_ok"] is True
    assert audit_data["dry_run_shield"] is True
    assert audit_data["requested_size"] == [1280, 800]
    assert len(audit_data["tabs"]) == 9
    for slug in ("zoe", "gemma", "eliza", "sage", "tosi", "mono", "flora", "tetra", "lumen"):
        png_file = cap_dir / f"{slug}.png"
        assert png_file.is_file()
        img = QImage(str(png_file))
        assert img.width() == 1280
        assert img.height() == 800

    clean_env = {k: v for k, v in os.environ.items() if k not in {"DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"}}
    clean_env["DISPLAY"] = ""
    clean_env["WAYLAND_DISPLAY"] = ""
    proc_headless = subprocess.run(
        [PYTHON_EXE, "-m", "neuro_suite", "gui"],
        cwd=str(REPO_ROOT),
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_headless.returncode == 1
    assert "Traceback" not in proc_headless.stderr

    proc_help = subprocess.run(
        [PYTHON_EXE, "-m", "neuro_suite", "gui", "--help"],
        cwd=str(REPO_ROOT),
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_help.returncode == 0
    assert "--screenshot-dir" in proc_help.stdout
    assert "--dry-run-shield" in proc_help.stdout


def test_midflight_worker_cancel_on_window_close_and_delete(
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    import neuro_suite.gui.zoe_center as zc

    ping_started = threading.Event()

    def _fast_doctor_report(*, ping_apis: bool = False, client: Any = None) -> tuple[dict[str, Any], int]:
        if ping_apis and client is not None:
            ping_started.set()
            client.sleep_fn(2.0)
        return (
            {
                "ok": True,
                "python": {"version": "3.14.4", "ok": True},
                "packages": {},
                "bio_bert": {"sys_path_importable": True, "env_installed": False, "path": "/mock"},
                "neuro_oncology_live": {"exists": True, "path": "/mock_live"},
                "pdf_backend": {"matplotlib_pdf_pages": True, "pypdf": True},
                "builds": {
                    "total": 8,
                    "implemented": 8,
                    "items": [
                        {"sister": str(b["sister"]), "implemented": True}
                        for b in SISTERS_BUILD_REGISTRY
                    ],
                },
                "apis": {"requested": ping_apis, "all_ok": False, "endpoints": {}},
            },
            0,
        )

    monkeypatch.setattr(zc, "collect_doctor_report", _fast_doctor_report)

    def _run_direct_worker_close() -> None:
        win = NeuroWorkbenchWindow(
            theme=ThemeMode.DARK_OBSERVATORY,
            initial_tab="zoe",
            dry_run_shield=True,
        )
        win.show()
        qapp.processEvents()

        started_ev = threading.Event()

        def _midflight_task(token: CancellationToken, _progress_cb: ProgressCallback) -> str:
            started_ev.set()
            for _ in range(200):
                token.raise_if_cancelled()
                time.sleep(0.01)
            return "unreachable"

        handle = run_in_thread(
            _midflight_task,
            label="midflight-direct",
            tracker=win._shared_tracker,
            parent=win,
        )
        assert started_ev.wait(2.0)

        t0 = time.monotonic()
        win.close()
        elapsed = time.monotonic() - t0
        assert elapsed < 1.0
        assert not handle.is_running()
        assert win._shared_tracker.active_count() == 0
        del handle
        del win

    _run_direct_worker_close()
    gc.collect()
    qapp.processEvents()

    def _run_zoe_ping_close() -> None:
        win = NeuroWorkbenchWindow(
            theme=ThemeMode.DARK_OBSERVATORY,
            initial_tab="zoe",
            dry_run_shield=True,
        )
        win.show()
        qapp.processEvents()

        win.zoe_center.start_api_ping()
        assert ping_started.wait(2.0)
        ping_handle = win.zoe_center._ping_handle
        assert ping_handle is not None

        t0 = time.monotonic()
        win.close()
        elapsed = time.monotonic() - t0
        assert elapsed < 1.0
        assert not ping_handle.is_running()
        assert win._shared_tracker.active_count() == 0
        del ping_handle
        del win

    _run_zoe_ping_close()
    gc.collect()
    qapp.processEvents()


def test_doctor_probe_apis_propagates_cancellation_immediately() -> None:
    tok_pre = CancellationToken()
    tok_pre.cancel()
    pre_calls: list[str] = []

    def _pre_opener(req: Any, timeout: float | None = None) -> Any:
        pre_calls.append(str(req.full_url))
        raise AssertionError("opener should not be called when already cancelled")

    client_pre = make_cancellable_http_client(tok_pre, timeout=2.0, max_retries=1, base_opener=_pre_opener)
    with pytest.raises(TaskCancelledError):
        collect_doctor_report(ping_apis=True, client=client_pre)
    assert pre_calls == []

    tok_mid = CancellationToken()
    mid_calls: list[str] = []

    def _cancelling_opener(req: Any, timeout: float | None = None) -> Any:
        mid_calls.append(str(req.full_url))
        tok_mid.cancel()
        return b"{}"

    client_mid = make_cancellable_http_client(tok_mid, timeout=2.0, max_retries=1, base_opener=_cancelling_opener)
    with pytest.raises(TaskCancelledError):
        collect_doctor_report(ping_apis=True, client=client_mid)
    assert len(mid_calls) == 1


def test_tier5_window_size_alignment_1024x680(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ISSUE-04 regression: parse_window_size minimum matches setMinimumSize(1024, 680)."""
    assert parse_window_size("1024x680") == (1024, 680)
    with pytest.raises(ValidationError):
        parse_window_size("800x600")
    with pytest.raises(ValidationError):
        parse_window_size("1023x680")
    with pytest.raises(ValidationError):
        parse_window_size("1024x679")

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    cap_min = tmp_path / "cap_1024x680"
    rc = launch_workbench(
        ["--theme", "dark", "--size", "1024x680", "--dry-run-shield", "--screenshot-dir", str(cap_min)]
    )
    assert rc == 0
    audit = json.loads((cap_min / "layout_audit.json").read_text(encoding="utf-8"))
    assert audit["all_ok"] is True
    assert audit["requested_size"] == [1024, 680]
    for slug in ("zoe", "gemma", "eliza", "sage", "tosi", "mono", "flora", "tetra", "lumen"):
        tab_audit = audit["tabs"][slug]
        assert tab_audit["ok"] is True
        assert tab_audit["window_size"] == [1024, 680]
        assert tab_audit["png_size"] == [1024, 680]
        img = QImage(str(cap_min / f"{slug}.png"))
        assert (img.width(), img.height()) == (1024, 680)


def test_tier5_multi_tab_concurrent_workers_cancel_all(
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    """P2 regression: 4 concurrent workers (Zoe+Gemma+Mono+Flora) cancelled via cancel_all_btn."""
    import urllib.request
    import neuro_suite.gui.zoe_center as zc
    from neuro_suite.gui.tabs.tab_bbb import BbbMinerTab
    from neuro_suite.gui.tabs.tab_clash import ClashAuditorTab
    from neuro_suite.gui.tabs.tab_trials import TrialsTab

    def _slow_doctor_report(*, ping_apis: bool = False, client: Any = None) -> tuple[dict[str, Any], int]:
        if ping_apis and client is not None:
            client.sleep_fn(3.0)
        return (
            {
                "ok": True,
                "python": {"version": "3.14.4", "ok": True},
                "packages": {},
                "bio_bert": {"sys_path_importable": True, "env_installed": False, "path": "/mock"},
                "neuro_oncology_live": {"exists": True, "path": "/mock_live"},
                "pdf_backend": {"matplotlib_pdf_pages": True, "pypdf": True},
                "builds": {
                    "total": 8,
                    "implemented": 8,
                    "items": [
                        {"sister": str(b["sister"]), "implemented": True}
                        for b in SISTERS_BUILD_REGISTRY
                    ],
                },
                "apis": {"requested": ping_apis, "all_ok": False, "endpoints": {}},
            },
            0,
        )

    def _retry_429_urlopen(req: Any, timeout: float | None = None) -> Any:
        _ = timeout
        hdrs = Message()
        hdrs["Retry-After"] = "3"
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", hdrs, None)

    monkeypatch.setattr(zc, "collect_doctor_report", _slow_doctor_report)
    monkeypatch.setattr(urllib.request, "urlopen", _retry_429_urlopen)

    win = NeuroWorkbenchWindow(
        theme=ThemeMode.DARK_OBSERVATORY,
        initial_tab="zoe",
        dry_run_shield=True,
    )
    win.show()
    qapp.processEvents()

    gemma = win.get_tab("gemma")
    mono = win.get_tab("mono")
    flora = win.get_tab("flora")
    assert isinstance(gemma, TrialsTab)
    assert isinstance(mono, ClashAuditorTab)
    assert isinstance(flora, BbbMinerTab)

    win.zoe_center.start_api_ping()
    gemma.tumor_input.setText("glioma")
    gemma.cache_input.setText("")
    gemma.run_btn.click()

    mono.drugs_input.setText("vorasidenib, dexamethasone")
    mono.run_btn.click()

    flora.targets_input.setText("KDR")
    flora.run_btn.click()

    assert _pump_until(
        qapp,
        lambda: "4 active" in win._worker_status_label.text() and win.cancel_all_btn.isEnabled(),
        timeout_ms=3000,
    )

    t0 = time.monotonic()
    win.cancel_all_btn.click()
    assert _pump_until(
        qapp,
        lambda: win._worker_status_label.text() == "Workers: Idle" and not win.cancel_all_btn.isEnabled(),
        timeout_ms=4000,
    )
    elapsed = time.monotonic() - t0
    assert elapsed < 2.0
    assert "cancel" in gemma.status_label.text().lower()
    assert "cancel" in mono.status_label.text().lower()
    assert "cancel" in flora.status_label.text().lower()

    win.close()
    qapp.processEvents()


def test_tier5_worker_tracker_waits_for_queued_gui_callbacks(
    qapp: QApplication,
) -> None:
    """P1/M4 regression: WorkerTracker must stay >0 until queued GUI callbacks run."""
    from neuro_suite.gui.workers import _LIVE_REFS

    qapp.processEvents()
    main_tid = threading.get_ident()
    tracker = WorkerTracker()

    # 1. Cancelled path: thread finishes BEFORE processEvents() pumps GUI callbacks.
    started_ev = threading.Event()
    release_ev = threading.Event()
    cancelled_seen: list[tuple[bool, int]] = []
    finished_seen: list[tuple[bool, int]] = []
    count_transitions: list[tuple[int, int, int]] = []

    tracker.active_count_changed.connect(
        lambda cnt: count_transitions.append((cnt, len(cancelled_seen), len(finished_seen)))
    )

    def _cancellable_task(token: CancellationToken, _progress_cb: ProgressCallback) -> str:
        started_ev.set()
        release_ev.wait(2.0)
        token.raise_if_cancelled()
        return "unexpected"

    h_cancel = run_in_thread(
        _cancellable_task,
        label="queued-cancel-race-check",
        tracker=tracker,
        on_cancelled=lambda: cancelled_seen.append(
            (threading.get_ident() == main_tid, tracker.active_count())
        ),
        on_finished=lambda: finished_seen.append(
            (threading.get_ident() == main_tid, tracker.active_count())
        ),
    )
    assert started_ev.wait(2.0)
    tracker.cancel_all()
    release_ev.set()

    # Join QThread synchronously without pumping Qt events: queued GUI signals are still pending.
    assert h_cancel.wait(2000)
    assert not h_cancel.is_running()
    assert cancelled_seen == []
    assert finished_seen == []
    assert tracker.active_count() == 1

    assert _pump_until(qapp, lambda: tracker.active_count() == 0, timeout_ms=3000)
    assert cancelled_seen == [(True, 1)]
    assert finished_seen == [(True, 1)]
    assert count_transitions[-1] == (0, 1, 1)

    # 2. Succeeded & failed paths: active_count() remains >0 until GUI callbacks execute.
    ok_seen: list[tuple[Any, bool, int]] = []
    ok_finished: list[tuple[bool, int]] = []

    def _fast_ok(_token: CancellationToken, _progress_cb: ProgressCallback) -> dict[str, int]:
        return {"value": 7}

    h_ok = run_in_thread(
        _fast_ok,
        label="queued-ok-race-check",
        tracker=tracker,
        on_succeeded=lambda res: ok_seen.append(
            (res, threading.get_ident() == main_tid, tracker.active_count())
        ),
        on_finished=lambda: ok_finished.append(
            (threading.get_ident() == main_tid, tracker.active_count())
        ),
    )
    assert h_ok.wait(2000)
    assert not h_ok.is_running()
    assert ok_seen == []
    assert ok_finished == []
    assert tracker.active_count() == 1

    assert _pump_until(qapp, lambda: tracker.active_count() == 0, timeout_ms=3000)
    assert ok_seen == [({"value": 7}, True, 1)]
    assert ok_finished == [(True, 1)]

    err_seen: list[tuple[str, bool, int]] = []
    err_finished: list[tuple[bool, int]] = []

    def _fast_fail(_token: CancellationToken, _progress_cb: ProgressCallback) -> None:
        raise RuntimeError("boom")

    h_fail = run_in_thread(
        _fast_fail,
        label="queued-fail-race-check",
        tracker=tracker,
        on_failed=lambda msg: err_seen.append(
            (msg, threading.get_ident() == main_tid, tracker.active_count())
        ),
        on_finished=lambda: err_finished.append(
            (threading.get_ident() == main_tid, tracker.active_count())
        ),
    )
    assert h_fail.wait(2000)
    assert not h_fail.is_running()
    assert err_seen == []
    assert err_finished == []
    assert tracker.active_count() == 1

    assert _pump_until(qapp, lambda: tracker.active_count() == 0, timeout_ms=3000)
    assert len(err_seen) == 1
    assert "boom" in err_seen[0][0]
    assert err_seen[0][1:] == (True, 1)
    assert err_finished == [(True, 1)]

    # 3. Fire-and-forget worker (no tracker, no parent, handle discarded) cleans up _LIVE_REFS.
    anon_done: list[bool] = []
    run_in_thread(
        _fast_ok,
        label="fire-and-forget",
        on_finished=lambda: anon_done.append(True),
    )
    gc.collect()
    assert _pump_until(qapp, lambda: anon_done == [True] and len(_LIVE_REFS) == 0, timeout_ms=3000)
