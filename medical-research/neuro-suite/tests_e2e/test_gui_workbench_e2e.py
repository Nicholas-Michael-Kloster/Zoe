"""Opaque-box 4-tier E2E test suite for the Neuro-Suite PyQt6 Desktop Workbench.

Strict opaque-box & hygiene invariants enforced on this file:
- Zero imports from ``neuro_suite`` (AST-checked by ``test_t1_f10_04``).
- Zero ``unittest.mock`` imports and zero ``monkeypatch`` fixture parameters.
- Only registered markers from ``tests_e2e/pytest.ini``:
  ``tier1``, ``tier2``, ``tier3``, ``tier4``, ``live_api``, ``offline``, ``slow``, ``desktop_dry_run``.
- Zero U+2014 em dashes, zero PII, zero sentience claims, zero sealed references.
- Desktop isolation: headless/offscreen GUI tests pass ``--dry-run-shield`` and
  verify ``assert_desktop_unchanged(before)``.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pytest
from PIL import Image

from .conftest import (
    DOSSIER_DIR,
    REAL_TOOLS_DIR,
    TIMELINE_DEMO_E2E,
    assert_1page_pdf,
    assert_clean_error,
    assert_desktop_unchanged,
    assert_envelope,
    assert_no_em_dash,
    assert_no_pii,
    assert_no_sentience,
    assert_valid_png,
    offline_env,
    parse_json_output,
    run_neuro_suite,
    snapshot_live_desktop,
)

WORKBENCH_SCRIPT = REAL_TOOLS_DIR / "neuro_workbench.py"

ALL_9_TAB_SLUGS = (
    "zoe",
    "gemma",
    "eliza",
    "sage",
    "tosi",
    "mono",
    "flora",
    "tetra",
    "lumen",
)

OUTER_8_SISTER_COORDS = (
    ("Gemma", "(0,-1)"),
    ("Eliza", "(0,1)"),
    ("Sage", "(-1,1)"),
    ("Tosi", "(1,-1)"),
    ("Mono", "(2,-1)"),
    ("Flora", "(-2,1)"),
    ("Tetra", "(1,0)"),
    ("Lumen", "(-1,0)"),
)

_JSON_BEGIN = "__E2E_JSON_BEGIN__"
_JSON_END = "__E2E_JSON_END__"


# ---------------------------------------------------------------------------
# Opaque-Box Mode A (CLI / Standalone) & Mode B (Offscreen PyQt6 Driver)
# ---------------------------------------------------------------------------


def _run_workbench_cli(
    args: Sequence[str],
    cwd: Path,
    timeout: int = 45,
    env_overrides: Mapping[str, str | None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run standalone neuro_workbench.py via subprocess."""
    import os

    assert WORKBENCH_SCRIPT.exists(), f"Missing standalone launcher: {WORKBENCH_SCRIPT}"
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    rt_str = str(REAL_TOOLS_DIR)
    env["PYTHONPATH"] = f"{rt_str}{os.pathsep}{existing_pp}" if existing_pp else rt_str
    env["PYTHONUTF8"] = "1"
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    if env_overrides:
        for k, v in env_overrides.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = str(v)
    return subprocess.run(
        [sys.executable, str(WORKBENCH_SCRIPT), *[str(a) for a in args]],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


_DRIVER_PRELUDE = textwrap.dedent(
    """
    import json
    import re
    import runpy
    import sys
    import time
    from pathlib import Path

    from PyQt6.QtCore import QEventLoop, QPoint, QRect, Qt, QTimer
    from PyQt6.QtGui import QFontMetrics, QPixmap
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QFormLayout,
        QFrame,
        QGroupBox,
        QLabel,
        QLayout,
        QLineEdit,
        QMainWindow,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QRadioButton,
        QScrollArea,
        QSlider,
        QSpinBox,
        QStackedWidget,
        QTableWidget,
        QTextEdit,
        QWidget,
    )

    WORKBENCH_PY = {workbench_py!r}
    CLI_ARGS = {cli_args!r}
    DEADLINE_MS = {deadline_ms!r}
    JSON_BEGIN = {json_begin!r}
    JSON_END = {json_end!r}

    def pump(ms=30):
        app = QApplication.instance()
        if app is None:
            return
        deadline = time.monotonic() + (ms / 1000.0)
        app.processEvents()
        while time.monotonic() < deadline:
            time.sleep(0.01)
            app.processEvents()

    def find_main_window():
        app = QApplication.instance()
        for w in app.topLevelWidgets():
            if isinstance(w, QMainWindow) and w.isVisible():
                return w
        for w in app.topLevelWidgets():
            if isinstance(w, QMainWindow):
                return w
        raise RuntimeError("No QMainWindow found in QApplication.topLevelWidgets()")

    def active_tab_widget(win):
        stack = win.findChild(QStackedWidget)
        if stack is None:
            raise RuntimeError("No QStackedWidget found inside main window")
        cur = stack.currentWidget()
        if isinstance(cur, QScrollArea) and cur.widget() is not None:
            return cur.widget()
        return cur

    def tab_is_implemented(tab):
        if tab is None:
            return False
        for lbl in tab.findChildren(QLabel):
            if "Module Pending Plug-In" in (lbl.text() or ""):
                return False
        return True

    def find_nav_buttons(win):
        btns = []
        for btn in win.findChildren(QPushButton):
            if btn.property("nav") is True:
                btns.append(btn)
        if btns:
            return btns
        rail = win.findChild(QFrame, "navRail")
        if rail is not None:
            return rail.findChildren(QPushButton)
        return []

    def click_nav_tab(win, slug):
        slug_l = slug.lower()
        for btn in find_nav_buttons(win):
            txt = (btn.text() or "").lower()
            obj = (btn.objectName() or "").lower()
            if obj == f"nav_btn_{{slug_l}}" or re.search(rf"\\b{{re.escape(slug_l)}}\\b", txt):
                QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
                pump(50)
                return active_tab_widget(win)
        raise RuntimeError(f"Nav button not found for tab slug: {{slug}}")

    def find_theme_toggle_btn(win):
        for btn in win.findChildren(QPushButton):
            obj = (btn.objectName() or "").lower()
            txt = (btn.text() or "").lower()
            tip = (btn.toolTip() or "").lower()
            if obj in ("theme_toggle_btn", "fl41_toggle_btn") or "fl-41" in txt or "fl-41" in tip:
                return btn
        raise RuntimeError("Theme toggle button not found")

    def worker_status_text(win):
        for lbl in win.findChildren(QLabel):
            txt = (lbl.text() or "")
            if txt.startswith("Workers:") or (lbl.objectName() or "").lower() == "worker_status_label":
                return txt
        return ""

    def wait_until(pred, timeout_ms=15000, poll_ms=40):
        app = QApplication.instance()
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        while time.monotonic() < deadline:
            app.processEvents()
            val = pred()
            if val:
                return val
            time.sleep(poll_ms / 1000.0)
        app.processEvents()
        return pred()

    def wait_workers_idle(win, timeout_ms=20000):
        def _is_idle():
            st = worker_status_text(win)
            if not st:
                return True
            return "idle" in st.lower()
        return bool(wait_until(_is_idle, timeout_ms=timeout_ms))

    def _adjacent_label_text(widget):
        parent = widget.parentWidget()
        if parent is None:
            return ""
        lay = parent.layout()
        if isinstance(lay, QFormLayout):
            lbl_w = lay.labelForField(widget)
            if isinstance(lbl_w, QLabel):
                return lbl_w.text() or ""
        if lay is not None:
            idx = lay.indexOf(widget)
            if idx > 0:
                item = lay.itemAt(idx - 1)
                if item is not None and isinstance(item.widget(), QLabel):
                    return item.widget().text() or ""
        wg = widget.geometry()
        best = ""
        best_dist = 10**9
        for ch in parent.findChildren(QLabel):
            if ch is widget:
                continue
            cg = ch.geometry()
            if cg.y() <= wg.bottom() and cg.x() <= wg.right():
                dist = abs(wg.y() - cg.y()) + abs(wg.x() - cg.x())
                if dist < best_dist:
                    best_dist = dist
                    best = ch.text() or ""
        return best

    def find_input_widget(root, cls_types, object_names=(), hints=()):
        candidates = root.findChildren(cls_types)
        obj_l = {{o.lower() for o in object_names}}
        for w in candidates:
            if (w.objectName() or "").lower() in obj_l:
                return w
        for hint in hints:
            h = hint.lower()
            for w in candidates:
                meta = " ".join([
                    w.objectName() or "",
                    w.accessibleName() or "",
                    w.toolTip() or "",
                    w.placeholderText() if hasattr(w, "placeholderText") else "",
                    _adjacent_label_text(w),
                ]).lower()
                if h in meta:
                    return w
        return None

    def require_widget(root, cls_types, object_names=(), hints=(), label="widget"):
        w = find_input_widget(root, cls_types, object_names=object_names, hints=hints)
        if w is None:
            raise AssertionError(
                f"Required widget {{label}} not found (object_names={{object_names}}, hints={{hints}})"
            )
        return w

    def find_button(root, object_names=(), text_hints=()):
        btns = root.findChildren(QPushButton)
        obj_l = {{o.lower() for o in object_names}}
        for b in btns:
            if (b.objectName() or "").lower() in obj_l:
                return b
        for hint in text_hints:
            h = hint.lower()
            for b in btns:
                txt = (b.text() or "").lower()
                tip = (b.toolTip() or "").lower()
                if h in txt or h in tip:
                    return b
        return None

    def require_button(root, object_names=(), text_hints=(), label="button"):
        b = find_button(root, object_names=object_names, text_hints=text_hints)
        if b is None:
            raise AssertionError(
                f"Required button {{label}} not found (object_names={{object_names}}, text_hints={{text_hints}})"
            )
        return b

    def set_text_widget(w, value):
        if w is None:
            raise AssertionError("Cannot set text on None widget")
        if isinstance(w, QLineEdit):
            w.setText(str(value))
        elif isinstance(w, (QTextEdit, QPlainTextEdit)):
            w.setPlainText(str(value))
        else:
            raise AssertionError(f"Unsupported text widget type: {{type(w).__name__}}")

    def set_spin_widget(w, value):
        if w is None:
            raise AssertionError("Cannot set value on None spin widget")
        if isinstance(w, QSpinBox):
            w.setValue(int(value))
        elif isinstance(w, QDoubleSpinBox):
            w.setValue(float(value))
        elif isinstance(w, QLineEdit):
            w.setText(str(value))
        else:
            raise AssertionError(f"Unsupported spin widget type: {{type(w).__name__}}")

    def _norm_choice(s):
        return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()

    def select_combo_normalized(w, query):
        if w is None:
            raise AssertionError(f"Cannot select {{query!r}} on None combo/input widget")
        if isinstance(w, QLineEdit):
            w.setText(str(query))
            return str(query)
        if not isinstance(w, QComboBox):
            raise AssertionError(f"Expected QComboBox or QLineEdit, got {{type(w).__name__}}")
        q_norm = _norm_choice(query)
        q_compact = q_norm.replace(" ", "")
        q_tokens = [tok for tok in q_norm.split() if tok]
        best_idx = -1
        best_rank = 99
        for i in range(w.count()):
            txt_n = _norm_choice(w.itemText(i))
            data_val = w.itemData(i)
            data_n = _norm_choice(data_val) if isinstance(data_val, str) else ""
            cand_list = [txt_n] + ([data_n] if data_n else [])
            for c in cand_list:
                c_compact = c.replace(" ", "")
                if c == q_norm:
                    rank = 0
                elif q_compact and c_compact == q_compact:
                    rank = 1
                elif q_norm and q_norm in c:
                    rank = 2
                elif q_compact and q_compact in c_compact:
                    rank = 3
                elif q_tokens and all(tok in c.split() or tok in c for tok in q_tokens):
                    rank = 4
                else:
                    rank = 99
                if rank < best_rank:
                    best_rank = rank
                    best_idx = i
        if best_idx < 0:
            items = [w.itemText(i) for i in range(w.count())]
            raise AssertionError(
                f"QComboBox {{w.objectName()}} has no choice matching {{query!r}}; items={{items!r}}"
            )
        w.setCurrentIndex(best_idx)
        pump(20)
        return w.currentText()

    def extract_table_rows(root, object_names=()):
        tbl = None
        if object_names:
            obj_l = {{o.lower() for o in object_names}}
            for cand in root.findChildren(QTableWidget):
                if (cand.objectName() or "").lower() in obj_l:
                    tbl = cand
                    break
        if tbl is None:
            tbl = root.findChild(QTableWidget)
        if tbl is None:
            raise AssertionError(f"Required QTableWidget not found (object_names={{object_names}})")
        rows = []
        for r in range(tbl.rowCount()):
            rows.append([
                tbl.item(r, c).text() if tbl.item(r, c) else ""
                for c in range(tbl.columnCount())
            ])
        return tbl, rows

    def collect_non_input_texts(root):
        texts = []
        for w in root.findChildren(QWidget):
            if isinstance(w, QLabel):
                if w.text():
                    texts.append(w.text())
            elif isinstance(w, (QPushButton, QGroupBox, QCheckBox, QRadioButton)):
                if isinstance(w, QGroupBox) and w.title():
                    texts.append(w.title())
                elif hasattr(w, "text") and w.text():
                    texts.append(w.text())
            elif isinstance(w, (QTextEdit, QPlainTextEdit)):
                if w.isReadOnly() and w.toPlainText():
                    texts.append(w.toPlainText())
            elif isinstance(w, QTableWidget):
                for c in range(w.columnCount()):
                    hi = w.horizontalHeaderItem(c)
                    if hi and hi.text():
                        texts.append(hi.text())
                for r in range(w.rowCount()):
                    for c in range(w.columnCount()):
                        it = w.item(r, c)
                        if it and it.text():
                            texts.append(it.text())
        return texts

    def collect_visible_texts(root):
        texts = list(collect_non_input_texts(root))
        for w in root.findChildren(QWidget):
            if isinstance(w, QComboBox):
                for i in range(w.count()):
                    texts.append(w.itemText(i))
            elif isinstance(w, (QTextEdit, QPlainTextEdit)):
                if not w.isReadOnly() and w.toPlainText():
                    texts.append(w.toPlainText())
            if w.toolTip():
                texts.append(w.toolTip())
        return texts

    def audit_visible_geometry(win):
        zero_size = []
        overlaps = []
        clipped = []
        out_of_bounds = []
        checked = 0
        win_rect = QRect(0, 0, win.width(), win.height())

        def _label(w):
            n = w.objectName() or type(w).__name__
            if isinstance(w, (QLabel, QPushButton)) and w.text():
                return f"{{n}}({{w.text()[:24]}})"
            return n

        def _walk(parent, inside_scroll=False):
            nonlocal checked
            children = [
                ch for ch in parent.children()
                if isinstance(ch, QWidget) and ch.isVisibleTo(win)
                and not isinstance(ch, QScrollArea)
            ]
            if parent.layout() is not None:
                vis_children = [ch for ch in children if ch.geometry().isValid()]
                for i in range(len(vis_children)):
                    r1 = vis_children[i].geometry()
                    for j in range(i + 1, len(vis_children)):
                        r2 = vis_children[j].geometry()
                        inter = r1.intersected(r2)
                        if inter.width() > 2 and inter.height() > 2:
                            overlaps.append({{
                                "parent": _label(parent),
                                "a": _label(vis_children[i]),
                                "b": _label(vis_children[j]),
                                "inter": [inter.x(), inter.y(), inter.width(), inter.height()],
                            }})
            for ch in children:
                checked += 1
                if ch.width() <= 0 or ch.height() <= 0:
                    zero_size.append(_label(ch))
                if not inside_scroll and isinstance(ch, (QPushButton, QLineEdit, QComboBox)):
                    top_left = ch.mapTo(win, QPoint(0, 0))
                    mapped = QRect(top_left.x(), top_left.y(), ch.width(), ch.height())
                    if not win_rect.contains(mapped):
                        out_of_bounds.append({{
                            "widget": _label(ch),
                            "rect": [mapped.x(), mapped.y(), mapped.width(), mapped.height()],
                            "win": [win.width(), win.height()],
                        }})
                if isinstance(ch, QLabel) and not ch.wordWrap():
                    txt = (ch.text() or "").strip()
                    if txt and "\\n" not in txt and ch.pixmap().isNull():
                        tw = QFontMetrics(ch.font()).horizontalAdvance(txt)
                        aw = ch.contentsRect().width()
                        if aw > 0 and tw > aw + 6:
                            clipped.append({{"widget": _label(ch), "tw": tw, "aw": aw}})
                elif isinstance(ch, QPushButton):
                    txt = (ch.text() or "").strip()
                    if txt and "\\n" not in txt:
                        tw = QFontMetrics(ch.font()).horizontalAdvance(txt)
                        aw = ch.contentsRect().width() - 6
                        if aw > 0 and tw > aw + 6:
                            clipped.append({{"widget": _label(ch), "tw": tw, "aw": aw}})
                _walk(ch, inside_scroll=inside_scroll)

        for sa in win.findChildren(QScrollArea):
            if sa.isVisibleTo(win) and sa.widget() is not None:
                _walk(sa.widget(), inside_scroll=True)
        for frame_name in ("topCommandBar", "navRail", "advisoryBanner"):
            fr = win.findChild(QFrame, frame_name)
            if fr is not None and fr.isVisibleTo(win):
                _walk(fr, inside_scroll=False)

        return {{
            "ok": not zero_size and not overlaps and not clipped and not out_of_bounds,
            "checked": checked,
            "window_size": [win.width(), win.height()],
            "zero_size": zero_size,
            "overlaps": overlaps,
            "clipped": clipped,
            "out_of_bounds": out_of_bounds,
        }}
    """
)


def _run_qt_driver(
    scenario_code: str,
    *,
    cli_args: Sequence[str] = ("--dry-run-shield",),
    cwd: Path,
    env_overrides: Mapping[str, str | None] | None = None,
    timeout: int = 45,
    deadline_ms: int = 35000,
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    """Execute a Mode B black-box PyQt6 driver script in a clean subprocess."""
    import os

    assert deadline_ms < timeout * 1000, (
        f"Invalid driver budget: deadline_ms={deadline_ms} must be < timeout*1000={timeout * 1000}"
    )

    prelude = _DRIVER_PRELUDE.format(
        workbench_py=str(WORKBENCH_SCRIPT),
        cli_args=list(cli_args),
        deadline_ms=int(deadline_ms),
        json_begin=_JSON_BEGIN,
        json_end=_JSON_END,
    )
    indented_body = textwrap.indent(textwrap.dedent(scenario_code).strip(), "            ")
    full_script = (
        prelude
        + "\n"
        + textwrap.dedent(
            """
            def _main_driver():
                app = QApplication.instance() or QApplication(["neuro-workbench"])
                result = {"ok": False}
                def _run_scenario():
                    nonlocal result
                    win = None
                    try:
                        win = find_main_window()
                        pump(50)
            """
        )
        + indented_body
        + "\n"
        + textwrap.dedent(
            """
                    except Exception as exc:
                        import traceback
                        result = {
                            "ok": False,
                            "driver_error": f"{type(exc).__name__}: {exc}",
                            "traceback": traceback.format_exc(),
                        }
                    finally:
                        if win is not None:
                            try:
                                win.close()
                            except Exception:
                                pass
                        print(JSON_BEGIN)
                        print(json.dumps(result))
                        print(JSON_END)
                        sys.stdout.flush()
                        QTimer.singleShot(10, app.quit)

                QTimer.singleShot(60, _run_scenario)
                QTimer.singleShot(DEADLINE_MS, app.quit)
                sys.argv = [WORKBENCH_PY, *CLI_ARGS]
                try:
                    runpy.run_path(WORKBENCH_PY, run_name="__main__")
                except SystemExit as exc:
                    if exc.code not in (None, 0):
                        print(JSON_BEGIN)
                        print(json.dumps({"ok": False, "system_exit": exc.code}))
                        print(JSON_END)

            _main_driver()
            """
        )
    )

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    rt_str = str(REAL_TOOLS_DIR)
    env["PYTHONPATH"] = f"{rt_str}{os.pathsep}{existing_pp}" if existing_pp else rt_str
    env["PYTHONUTF8"] = "1"
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    if env_overrides:
        for k, v in env_overrides.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = str(v)

    proc = subprocess.run(
        [sys.executable, "-c", full_script],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    assert_no_em_dash(proc.stdout + "\n" + proc.stderr, context="Qt driver output")
    assert "QThread: Destroyed while thread is still running" not in proc.stderr, (
        f"Unsafe QThread teardown detected in stderr:\n{proc.stderr}"
    )

    m = re.search(
        re.escape(_JSON_BEGIN) + r"\s*(.*?)\s*" + re.escape(_JSON_END),
        proc.stdout,
        re.DOTALL,
    )
    assert m is not None, (
        f"Driver did not emit JSON result (rc={proc.returncode}).\n"
        f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    )
    payload = json.loads(m.group(1))
    assert payload.get("driver_error") is None, (
        f"Driver exception: {payload.get('driver_error')}\n{payload.get('traceback', '')}"
    )
    return proc, payload


def _seed_biobert_cache(cache_dir: Path) -> Path:
    """Create deterministic offline UniProt + ClinVar cache for Sage Tab 3."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cds_wt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAC"
    cds_alt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAG"
    (cache_dir / "uniprot_sequences.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "retrieved_utc": "2026-11-28T00:00:00Z",
                "sequences": {
                    "O75874:protein": {
                        "accession": "O75874",
                        "gene": "IDH1",
                        "organism": "human",
                        "seq_type": "protein",
                        "header": "O75874",
                        "sequence": "MRSAADEFGHIKLMNPQRSTVWY",
                    },
                    "O88844:protein": {
                        "accession": "O88844",
                        "gene": "IDH1",
                        "organism": "mouse",
                        "seq_type": "protein",
                        "header": "O88844",
                        "sequence": "MRSAADEFGHIKLMNPQRSTVWY",
                    },
                    "P48735:protein": {
                        "accession": "P48735",
                        "gene": "IDH2",
                        "organism": "human",
                        "seq_type": "protein",
                        "header": "P48735",
                        "sequence": "MRSAADEFGHIKLMNPQRSTVWF",
                    },
                    "P16455:protein": {
                        "accession": "P16455",
                        "gene": "MGMT",
                        "organism": "human",
                        "seq_type": "protein",
                        "header": "P16455",
                        "sequence": "MDKDCEMKRTTLDSPLGKLELSGCEQGLHEIKLLGKGTSAADAVEVPAPAAV",
                    },
                    "O75874:dna": {
                        "accession": "O75874",
                        "gene": "IDH1",
                        "organism": "human",
                        "seq_type": "dna",
                        "header": "NM_005896.4",
                        "sequence": cds_wt,
                    },
                    "P48735:dna": {
                        "accession": "P48735",
                        "gene": "IDH2",
                        "organism": "human",
                        "seq_type": "dna",
                        "header": "NM_002168",
                        "sequence": cds_alt,
                    },
                },
                "resolved_accessions": {},
            }
        ),
        encoding="utf-8",
    )
    (cache_dir / "clinvar_variants.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "retrieved_utc": "2026-11-28T00:00:00Z",
                "genes": {
                    "IDH1": {
                        "pathogenic": [
                            {
                                "uid": "1",
                                "gene": "IDH1",
                                "title": "NM_005896.4(IDH1):c.4G>A (p.Arg2His)",
                                "protein_change": "R2H",
                                "cdna_change": "c.4G>A",
                                "germline_classification": "Pathogenic",
                                "label": 1,
                            }
                        ],
                        "benign": [
                            {
                                "uid": "2",
                                "gene": "IDH1",
                                "title": "NM_005896.4(IDH1):c.8G>A (p.Ser3Asn)",
                                "protein_change": "S3N",
                                "cdna_change": "c.8G>A",
                                "germline_classification": "Benign",
                                "label": 0,
                            }
                        ],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return cache_dir


# ===========================================================================
# TIER 1: FEATURE COVERAGE (20 tests across Shell/Zoe, Nav/Theme/Shield, & All 8 Sisters)
# ===========================================================================


@pytest.mark.tier1
@pytest.mark.offline
def test_gui_t1_a01_cli_gui_help_and_console_script(tmp_path: Path) -> None:
    unset_disp = {"DISPLAY": "", "WAYLAND_DISPLAY": "", "QT_QPA_PLATFORM": None}
    for use_cs in (False, True):
        res = run_neuro_suite(
            ["gui", "--help"],
            cwd=tmp_path,
            env_overrides=unset_disp,
            use_console_script=use_cs,
        )
        assert res.returncode == 0, f"gui --help failed (console={use_cs}): {res.stderr}"
        assert "Traceback" not in res.stderr
        assert_no_em_dash(res.stdout + "\n" + res.stderr, context="gui --help")
        for flag in ("--theme", "--tab", "--dry-run-shield", "--screenshot-dir", "--size"):
            assert flag in res.stdout, f"Missing CLI flag {flag} in gui --help"


@pytest.mark.tier1
@pytest.mark.offline
def test_gui_t1_a02_standalone_launcher_help(tmp_path: Path) -> None:
    res = _run_workbench_cli(
        ["--help"],
        cwd=tmp_path,
        env_overrides={"DISPLAY": "", "WAYLAND_DISPLAY": "", "QT_QPA_PLATFORM": None},
    )
    assert res.returncode == 0, f"neuro_workbench.py --help failed: {res.stderr}"
    assert "Traceback" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr, context="neuro_workbench --help")
    for flag in ("--theme", "--tab", "--dry-run-shield", "--screenshot-dir", "--size"):
        assert flag in res.stdout


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_a03_headless_display_guard_clean_exit_1(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    unset_disp = {"DISPLAY": "", "WAYLAND_DISPLAY": "", "QT_QPA_PLATFORM": None}

    res_cli = run_neuro_suite(
        ["gui", "--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=unset_disp,
    )
    assert_clean_error(res_cli, allowed_codes=(1,))
    assert re.search(r"display|x11|wayland", res_cli.stderr, re.IGNORECASE)

    res_wb = _run_workbench_cli(
        ["--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=unset_disp,
    )
    assert_clean_error(res_wb, allowed_codes=(1,))
    assert re.search(r"display|x11|wayland", res_wb.stderr, re.IGNORECASE)
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_a04_offscreen_boot_default_1440x900(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        result = {
            "ok": True,
            "visible": bool(win.isVisible()),
            "width": int(win.width()),
            "height": int(win.height()),
            "title": str(win.windowTitle()),
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert data["visible"] is True
    assert (data["width"], data["height"]) == (1440, 900)
    assert "Zoe" in data["title"]
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_a05_zoe_command_center_honeycomb_9_seats_and_doctor(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        tab = active_tab_widget(win)
        texts = collect_non_input_texts(tab)
        joined = "\\n".join(texts)
        table, rows = extract_table_rows(tab)
        assert len(rows) >= 8, f"Expected >= 8 doctor rows, got {len(rows)}"
        result = {
            "ok": True,
            "joined": joined,
            "doctor_rows": rows,
            "quick_btn_count": len(tab.findChildren(QPushButton)),
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    joined = data["joined"]
    assert "Zoe" in joined and "(0,0)" in joined
    for sister, coords in OUTER_8_SISTER_COORDS:
        assert sister in joined, f"Missing Sister {sister} in Zoe Command Center"
        assert coords in joined, f"Missing coordinates {coords} for {sister}"

    doctor_joined = "\n".join(" | ".join(r) for r in data["doctor_rows"]) + "\n" + joined
    assert "Python" in doctor_joined
    assert "PyQt6" in doctor_joined
    assert "bio-bert" in doctor_joined
    assert "8/8" in joined or "Builds" in joined
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_a06_non_clinical_advisory_banner_invariant(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        banner = win.findChild(QFrame, "advisoryBanner")
        assert banner is not None and banner.isVisibleTo(win), "Advisory banner missing or hidden"
        banner_texts = collect_non_input_texts(banner)
        all_texts = collect_visible_texts(win)
        result = {
            "ok": True,
            "banner": "\\n".join(banner_texts),
            "all_text": "\\n".join(all_texts),
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    banner = data["banner"]
    assert "not medical advice" in banner.lower()
    assert "advisory_only=True" in banner
    assert "clinical_action_authorized=False" in banner
    assert "sentience_claimed=False" in banner
    assert_no_em_dash(data["all_text"], context="workbench UI text")
    assert_no_sentience(data["all_text"], context="workbench UI text")
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b01_tab_switching_all_9_tabs_via_click_and_cli(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        slugs = {list(ALL_9_TAB_SLUGS)!r}
        stack = win.findChild(QStackedWidget)
        visited = {{}}
        for s in slugs:
            tab = click_nav_tab(win, s)
            visited[s] = {{
                "index": int(stack.currentIndex()),
                "top_text": " | ".join(
                    lbl.text() for lbl in win.findChild(QFrame, "topCommandBar").findChildren(QLabel)
                ),
            }}
        result = {{"ok": True, "visited": visited}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    visited = data["visited"]
    assert len(visited) == 9
    indices = {info["index"] for info in visited.values()}
    assert len(indices) == 9, f"Expected 9 distinct stacked indices, got {visited}"
    for slug in ALL_9_TAB_SLUGS:
        assert slug in visited[slug]["top_text"].lower(), (
            f"Top bar did not reflect active tab {slug}: {visited[slug]}"
        )

    proc_cli, data_cli = _run_qt_driver(
        """
        top_text = " | ".join(
            lbl.text() for lbl in win.findChild(QFrame, "topCommandBar").findChildren(QLabel)
        )
        result = {"ok": True, "top_text": top_text}
        """,
        cli_args=("--dry-run-shield", "--tab", "tetra"),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc_cli.returncode == 0, proc_cli.stderr
    assert "tetra" in data_cli["top_text"].lower()
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b02_honeycomb_quick_launch_switches_sister_tab(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        sisters = {[s for s in ALL_9_TAB_SLUGS if s != "zoe"]!r}

        def _top_text():
            return " | ".join(
                lbl.text() for lbl in win.findChild(QFrame, "topCommandBar").findChildren(QLabel)
            )

        # 1. Direct HoneycombWidget hex single-click (inspector) & double-click (tab activation)
        click_nav_tab(win, "zoe")
        zoe_tab = active_tab_widget(win)
        hc = next(
            (w for w in zoe_tab.findChildren(QWidget) if w.metaObject().className() == "HoneycombWidget"),
            None,
        )
        assert hc is not None, "HoneycombWidget not found on Zoe Center tab"
        centers = hc.seat_centers()
        assert len(centers) == 9, f"Expected 9 honeycomb seats, got {{len(centers)}}"

        hex_checks = {{}}
        for s in ("gemma", "tetra"):
            click_nav_tab(win, "zoe")
            pt = centers[s].toPoint()
            QTest.mouseClick(hc, Qt.MouseButton.LeftButton, pos=pt)
            pump(40)
            insp_txt = "\\n".join(collect_non_input_texts(zoe_tab))
            top_after_click = _top_text()
            QTest.mouseDClick(hc, Qt.MouseButton.LeftButton, pos=pt)
            pump(50)
            top_after_dclick = _top_text()
            hex_checks[s] = {{
                "insp_has_slug": s in insp_txt.lower(),
                "stayed_on_zoe": "zoe" in top_after_click.lower(),
                "activated_tab": s in top_after_dclick.lower(),
            }}

        # Single-click center Zoe hex updates inspector back to Zoe (0,0)
        click_nav_tab(win, "zoe")
        QTest.mouseClick(hc, Qt.MouseButton.LeftButton, pos=centers["zoe"].toPoint())
        pump(30)
        zoe_selected = "zoe (0,0)" in "\\n".join(collect_non_input_texts(zoe_tab)).lower()

        # 2. Quick-Launch Grid buttons for all 8 outer Sisters
        switched = {{}}
        for s in sisters:
            click_nav_tab(win, "zoe")
            zoe_tab = active_tab_widget(win)
            qbtn = require_button(
                zoe_tab,
                object_names=[f"zoe_quick_{{s}}_btn"],
                text_hints=[f"{{s}} ("],
                label=f"Zoe quick-launch {{s}}",
            )
            QTest.mouseClick(qbtn, Qt.MouseButton.LeftButton)
            pump(50)
            switched[s] = _top_text()
        result = {{"ok": True, "hex_checks": hex_checks, "zoe_selected": zoe_selected, "switched": switched}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    for s, info in data["hex_checks"].items():
        assert info["insp_has_slug"] is True, f"Hex single-click did not update inspector for {s}"
        assert info["stayed_on_zoe"] is True, f"Hex single-click unexpectedly left Zoe for {s}"
        assert info["activated_tab"] is True, f"Hex double-click did not activate tab for {s}"
    assert data["zoe_selected"] is True, "Center Zoe (0,0) hex click did not select Zoe in inspector"
    for slug, top_text in data["switched"].items():
        assert slug in top_text.lower(), f"Quick-launch failed for {slug}: {top_text}"
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b03_theme_dark_observatory_default_palette(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    shot_dir = tmp_path / "dark_shot"
    res = run_neuro_suite(
        [
            "gui",
            "--theme",
            "dark",
            "--size",
            "1440x900",
            "--dry-run-shield",
            "--screenshot-dir",
            str(shot_dir),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    zoe_png = shot_dir / "zoe.png"
    w, h, _ = assert_valid_png(zoe_png)
    assert (w, h) == (1440, 900)
    with Image.open(zoe_png) as img:
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        median_lum = float(np.median(arr.mean(axis=2)))
    assert median_lum < 85.0, f"Dark-Observatory palette unexpectedly bright (median={median_lum:.2f})"
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b04_theme_fl41_rose_amber_toggle_and_cli(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    dark_png = tmp_path / "grab_dark.png"
    fl41_png = tmp_path / "grab_fl41.png"
    reverted_png = tmp_path / "grab_reverted.png"

    proc, data = _run_qt_driver(
        f"""
        btn = find_theme_toggle_btn(win)
        txt0 = btn.text()
        win.grab().save({str(dark_png)!r}, "PNG")
        QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
        pump(60)
        txt1 = btn.text()
        win.grab().save({str(fl41_png)!r}, "PNG")
        QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
        pump(60)
        txt2 = btn.text()
        win.grab().save({str(reverted_png)!r}, "PNG")
        result = {{"ok": True, "txt0": txt0, "txt1": txt1, "txt2": txt2}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert "OFF" in data["txt0"]
    assert "ON" in data["txt1"]
    assert "OFF" in data["txt2"]

    with Image.open(dark_png) as im_d, Image.open(fl41_png) as im_f, Image.open(reverted_png) as im_r:
        a_d = np.asarray(im_d.convert("RGB"), dtype=np.float32)
        a_f = np.asarray(im_f.convert("RGB"), dtype=np.float32)
        a_r = np.asarray(im_r.convert("RGB"), dtype=np.float32)
        diff_df = float(np.mean(np.abs(a_d - a_f)))
        diff_dr = float(np.mean(np.abs(a_d - a_r)))
        assert diff_df > 8.0, f"Dark vs FL-41 visual diff too small: {diff_df:.2f}"
        assert diff_dr < 2.0, f"Second toggle did not restore dark palette cleanly (diff={diff_dr:.2f})"
        assert float(a_f[:, :, 0].mean()) >= float(a_f[:, :, 2].mean()), (
            "FL-41 rose-amber palette should be warmer (R >= B)"
        )

    shot_fl41 = tmp_path / "cli_fl41"
    res = run_neuro_suite(
        ["gui", "--theme", "fl41", "--dry-run-shield", "--screenshot-dir", str(shot_fl41)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    assert_valid_png(shot_fl41 / "zoe.png")
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b05_offscreen_screenshot_dir_capture(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    shot_dir = tmp_path / "all_shots"
    res = run_neuro_suite(
        [
            "gui",
            "--screenshot-dir",
            str(shot_dir),
            "--dry-run-shield",
            "--size",
            "1440x900",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    for slug in ALL_9_TAB_SLUGS:
        w, h, _ = assert_valid_png(shot_dir / f"{slug}.png")
        assert (w, h) == (1440, 900)
    audit = parse_json_output(res, out_json=shot_dir / "layout_audit.json")
    assert_envelope(audit)
    assert audit.get("all_ok") is True
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_b06_lumen_shield_dry_run_guard_and_desktop_unchanged(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    state_file = tmp_path / "lumen_state.json"
    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "lumen")
        impl = tab_is_implemented(tab)
        assert impl is True, "Lumen Shield Tab 8 is still PlaceholderSisterTab"
        state_in = require_widget(tab, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        state_in.setText({str(state_file)!r})
        on_btn = require_button(tab, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        off_btn = require_button(tab, object_names=["lumen_restore_btn", "lumen_off_btn"], text_hints=["restore", "off"], label="lumen_restore_btn")

        QTest.mouseClick(on_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(60)
        sf = Path({str(state_file)!r})
        assert sf.exists(), f"Lumen apply did not persist state file: {{sf}}"
        state_on = json.loads(sf.read_text(encoding="utf-8"))
        texts_on = "\\n".join(collect_non_input_texts(tab))

        QTest.mouseClick(off_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(60)
        state_exists_after_off = sf.exists()
        texts_off = "\\n".join(collect_non_input_texts(tab))

        result = {{
            "ok": True,
            "implemented": impl,
            "state_on": state_on,
            "texts_on": texts_on,
            "state_exists_after_off": state_exists_after_off,
            "texts_off": texts_off,
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["state_on"].get("active") is True, f"Expected active=True in {data['state_on']}"
    assert int(data["state_on"].get("target_temp", 0)) > 0
    assert 0.05 <= float(data["state_on"].get("target_vol", 0.0)) <= 1.0
    assert re.search(r"active|2\d{3}k|1\d{3}k", data["texts_on"], re.IGNORECASE)
    assert "dry" in data["texts_on"].lower()
    assert data["state_exists_after_off"] is False, "Restore/Off must clean up temporary state_file"
    assert re.search(r"off|restore|inactive", data["texts_off"], re.IGNORECASE)
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c01_gemma_tab_cached_trials_search_and_export(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    out_json = tmp_path / "gemma_trials.json"
    out_md = tmp_path / "gemma_trials.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "gemma")
        impl = tab_is_implemented(tab)
        assert impl is True, "Gemma Trials Tab 1 is still PlaceholderSisterTab"

        tumor_in = require_widget(tab, (QLineEdit,), object_names=["gemma_tumor_input"], hints=["tumor", "condition"], label="gemma_tumor_input")
        state_in = require_widget(tab, (QLineEdit,), object_names=["gemma_state_input"], hints=["state"], label="gemma_state_input")
        phase_cb = require_widget(tab, (QComboBox, QLineEdit), object_names=["gemma_phase_input"], hints=["phase"], label="gemma_phase_input")
        cache_in = require_widget(tab, (QLineEdit,), object_names=["gemma_cache_input"], hints=["cache"], label="gemma_cache_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["gemma_out_json_input"], hints=["json"], label="gemma_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["gemma_out_md_input"], hints=["markdown", "md"], label="gemma_out_md_input")

        tumor_in.setText("glioma")
        state_in.setText("CA")
        select_combo_normalized(phase_cb, "PHASE2")
        cache_in.setText({str(cache_path)!r})
        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True, "Gemma worker did not become idle"
        pump(80)

        tbl, rows = extract_table_rows(tab, object_names=["gemma_results_table"])
        assert len(rows) >= 1, "Expected >= 1 cached glioma PHASE2 CA trial row"

        # Click first table row and verify detail inspector updates
        tbl.selectRow(0)
        first_item = tbl.item(0, 0)
        if first_item is not None:
            rect = tbl.visualItemRect(first_item)
            QTest.mouseClick(tbl.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        pump(50)

        detail_w = require_widget(tab, (QTextEdit, QPlainTextEdit, QLabel), object_names=["gemma_detail_view"], hints=["detail", "selected"], label="gemma_detail_view")
        detail_txt = detail_w.toPlainText() if hasattr(detail_w, "toPlainText") else detail_w.text()

        json_btn = require_button(tab, object_names=["gemma_export_json_btn"], text_hints=["export json"], label="gemma_export_json_btn")
        QTest.mouseClick(json_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(60)

        md_btn = require_button(tab, object_names=["gemma_export_md_btn"], text_hints=["export markdown"], label="gemma_export_md_btn")
        QTest.mouseClick(md_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(60)

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "first_row": rows[0],
            "detail_txt": detail_txt,
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert re.search(r"NCT\d{8}", " ".join(data["first_row"])), (
        f"Expected NCT ID in first Gemma row: {data['first_row']}"
    )
    assert re.search(r"NCT\d{8}", data["detail_txt"]), (
        "Expected clicked table row detail to display selected NCT ID in gemma_detail_view"
    )
    payload = parse_json_output(proc, out_json=out_json)
    assert_envelope(payload)
    assert len(payload.get("studies", payload.get("trials", []))) >= 1
    assert out_md.exists(), f"Missing Gemma Markdown export: {out_md}"
    md_txt = out_md.read_text(encoding="utf-8")
    assert "NCT" in md_txt
    assert_no_em_dash(md_txt, context="Gemma Markdown export")
    assert_no_sentience(md_txt, context="Gemma Markdown export")
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c02_eliza_tab_init_add_entry_and_summary(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    db_path = tmp_path / "gui_eliza.db"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "eliza")
        impl = tab_is_implemented(tab)
        assert impl is True, "Eliza Timeline Tab 2 is still PlaceholderSisterTab"

        db_in = require_widget(tab, (QLineEdit,), object_names=["eliza_db_input"], hints=["db", "sqlite"], label="eliza_db_input")
        db_in.setText({str(db_path)!r})
        init_btn = require_button(tab, object_names=["eliza_init_btn"], text_hints=["init"], label="eliza_init_btn")
        QTest.mouseClick(init_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=10000) is True
        pump(60)

        hd_date = require_widget(tab, (QLineEdit,), object_names=["eliza_hd_date_input"], hints=["headache date", "date"], label="eliza_hd_date_input")
        hd_sev = require_widget(tab, (QSpinBox, QLineEdit), object_names=["eliza_hd_severity_input"], hints=["severity"], label="eliza_hd_severity_input")
        hd_trig = require_widget(tab, (QLineEdit,), object_names=["eliza_hd_triggers_input"], hints=["trigger"], label="eliza_hd_triggers_input")
        hd_aura = require_widget(tab, (QCheckBox,), object_names=["eliza_hd_aura_checkbox"], hints=["aura"], label="eliza_hd_aura_checkbox")
        hd_date.setText("2026-11-24")
        set_spin_widget(hd_sev, 7)
        hd_trig.setText("bright_light")
        hd_aura.setChecked(True)
        add_hd_btn = require_button(tab, object_names=["eliza_add_headache_btn"], text_hints=["add headache", "log headache"], label="eliza_add_headache_btn")
        QTest.mouseClick(add_hd_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=10000) is True
        pump(60)

        med_date = require_widget(tab, (QLineEdit,), object_names=["eliza_med_date_input"], hints=["med date"], label="eliza_med_date_input")
        med_name = require_widget(tab, (QLineEdit,), object_names=["eliza_med_name_input"], hints=["medication", "drug"], label="eliza_med_name_input")
        med_dose = require_widget(tab, (QLineEdit,), object_names=["eliza_med_dose_input"], hints=["dose"], label="eliza_med_dose_input")
        med_taper = require_widget(tab, (QSpinBox, QLineEdit), object_names=["eliza_med_taper_input"], hints=["taper"], label="eliza_med_taper_input")
        med_date.setText("2026-11-24")
        med_name.setText("dexamethasone")
        med_dose.setText("4 mg")
        set_spin_widget(med_taper, 2)
        add_med_btn = require_button(tab, object_names=["eliza_add_med_btn"], text_hints=["add med", "log med"], label="eliza_add_med_btn")
        QTest.mouseClick(add_med_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=10000) is True
        pump(60)

        sum_btn = require_button(tab, object_names=["eliza_summary_btn"], text_hints=["summary", "refresh"], label="eliza_summary_btn")
        QTest.mouseClick(sum_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=10000) is True
        pump(60)

        result = {{"ok": True, "implemented": impl, "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=70,
        deadline_ms=55000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert db_path.exists() and db_path.stat().st_size > 0
    low = data["texts"].lower()
    assert "dexamethasone" in low, f"Expected dexamethasone in Eliza non-input summary: {low[:400]!r}"
    assert "bright_light" in low or "7" in low or "headache" in low
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c03_sage_tab_cached_biobert_homology_and_gate(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    cache_dir = _seed_biobert_cache(tmp_path / "sage_cache")

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "sage")
        impl = tab_is_implemented(tab)
        assert impl is True, "Sage Bio-BERT Tab 3 is still PlaceholderSisterTab"

        genes_in = require_widget(tab, (QLineEdit,), object_names=["sage_genes_input"], hints=["gene"], label="sage_genes_input")
        cache_in = require_widget(tab, (QLineEdit,), object_names=["sage_cache_input"], hints=["cache"], label="sage_cache_input")
        mode_cb = require_widget(tab, (QComboBox,), object_names=["sage_mode_combo"], hints=["mode"], label="sage_mode_combo")
        genes_in.setText("IDH1")
        cache_in.setText({str(cache_dir)!r})
        select_combo_normalized(mode_cb, "jaccard")

        run_btn = require_button(tab, object_names=["sage_run_btn"], text_hints=["run", "benchmark", "screen"], label="sage_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=20000) is True
        pump(80)

        tbl, rows = extract_table_rows(tab, object_names=["sage_results_table"])
        assert len(rows) >= 1, "Expected >= 1 row in Sage homology results table"
        gate_w = None
        for cand in tab.findChildren((QLabel, QTextEdit, QPlainTextEdit)):
            if (cand.objectName() or "").lower() == "sage_gate_summary":
                gate_w = cand
                break
        gate_txt = (
            gate_w.toPlainText() if (gate_w is not None and hasattr(gate_w, "toPlainText"))
            else (gate_w.text() if gate_w is not None else "")
        )

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "rows": rows,
            "gate_txt": gate_txt,
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    rows_txt = "\n".join(" ".join(r) for r in data["rows"])
    tier_txt = "\n".join([rows_txt, data["gate_txt"]])
    assert any(tier in tier_txt for tier in ("HIGH", "MEDIUM", "LOW")), (
        f"Expected false-positive gate tier labels in sage_results_table or sage_gate_summary: {tier_txt[:400]!r}"
    )
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c04_tosi_tab_offline_dossier_filter_and_md_export(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_md = tmp_path / "tosi_brief.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tosi")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tosi Dossier Tab 4 is still PlaceholderSisterTab"

        sub_cb = require_widget(tab, (QComboBox, QLineEdit), object_names=["tosi_subtype_input"], hints=["subtype"], label="tosi_subtype_input")
        st_in = require_widget(tab, (QLineEdit,), object_names=["tosi_state_input"], hints=["state"], label="tosi_state_input")
        data_in = require_widget(tab, (QLineEdit,), object_names=["tosi_data_dir_input"], hints=["data dir", "dossier"], label="tosi_data_dir_input")
        nolive_cb = require_widget(tab, (QCheckBox,), object_names=["tosi_no_live_fallback"], hints=["no live", "offline"], label="tosi_no_live_fallback")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["tosi_out_md_input"], hints=["markdown", "md"], label="tosi_out_md_input")

        select_combo_normalized(sub_cb, "meningioma")
        st_in.setText("MO")
        data_in.setText({str(DOSSIER_DIR)!r})
        nolive_cb.setChecked(True)
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(80)

        tbl, rows = extract_table_rows(tab, object_names=["tosi_results_table"])
        assert len(rows) >= 1, "Expected >= 1 filtered dossier row in Tosi table"

        md_btn = require_button(tab, object_names=["tosi_export_md_btn"], text_hints=["export markdown", "brief"], label="tosi_export_md_btn")
        QTest.mouseClick(md_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(60)

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert "meningioma" in data["texts"].lower()
    assert out_md.exists(), f"Missing Tosi Markdown export: {out_md}"
    md_txt = out_md.read_text(encoding="utf-8")
    assert md_txt.strip()
    assert "meningioma" in md_txt.lower()
    assert "not medical advice" in md_txt.lower()
    assert_no_em_dash(md_txt, context="Tosi Markdown brief")
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c05_tetra_tab_synthetic_mri_diff_and_glossary(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    out_png = tmp_path / "tetra_diff.png"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tetra")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tetra MRI Diff Tab 7 is still PlaceholderSisterTab"

        base_in = require_widget(tab, (QLineEdit,), object_names=["tetra_baseline_input"], hints=["baseline"], label="tetra_baseline_input")
        fup_in = require_widget(tab, (QLineEdit,), object_names=["tetra_followup_input"], hints=["follow-up", "followup"], label="tetra_followup_input")
        out_png_in = require_widget(tab, (QLineEdit,), object_names=["tetra_out_png_input"], hints=["png"], label="tetra_out_png_input")
        base_in.setText({str(session_mri_cache["baseline"])!r})
        fup_in.setText({str(session_mri_cache["followup"])!r})
        out_png_in.setText({str(out_png)!r})

        run_btn = require_button(tab, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=25000) is True
        pump(100)

        tbl, rows = extract_table_rows(tab, object_names=["tetra_metrics_table"])
        assert len(rows) >= 1, "Expected >= 1 quantitative metric row in Tetra table"

        has_pixmap = False
        for lbl in tab.findChildren(QLabel):
            pm = lbl.pixmap()
            if pm is not None and not pm.isNull() and pm.width() >= 200:
                has_pixmap = True
                break

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "has_pixmap": has_pixmap,
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=55,
        deadline_ms=40000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert data["has_pixmap"] is True, "Expected embedded 3-plane MRI QPixmap preview"
    txt_low = data["texts"].lower()
    assert "dice" in txt_low and "midline" in txt_low
    assert "glossary" in txt_low or "flair" in txt_low or "edema" in txt_low
    assert_valid_png(out_png)
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c06_lumen_tab_presets_sliders_and_restore(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    state_file = tmp_path / "lumen_c06_state.json"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "lumen")
        impl = tab_is_implemented(tab)
        assert impl is True, "Lumen Shield Tab 8 is still PlaceholderSisterTab"

        state_in = require_widget(tab, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        state_in.setText({str(state_file)!r})

        preset_cb = require_widget(tab, (QComboBox,), object_names=["lumen_preset_combo"], hints=["preset", "profile"], label="lumen_preset_combo")
        for p in ("mild", "standard", "deep"):
            select_combo_normalized(preset_cb, p)
            pump(25)

        sliders = tab.findChildren(QSlider)
        assert len(sliders) >= 2, f"Expected >= 2 Lumen sliders (tint & volume), got {{len(sliders)}}"
        for sl in sliders:
            mid = (sl.minimum() + sl.maximum()) // 2
            sl.setValue(mid)
            pump(20)

        on_btn = require_button(tab, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        QTest.mouseClick(on_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(40)
        sf = Path({str(state_file)!r})
        assert sf.exists(), f"Lumen apply did not write state_file: {{sf}}"
        state_on = json.loads(sf.read_text(encoding="utf-8"))
        texts_on = "\\n".join(collect_non_input_texts(tab))

        off_btn = require_button(tab, object_names=["lumen_restore_btn", "lumen_off_btn"], text_hints=["restore", "off"], label="lumen_restore_btn")
        QTest.mouseClick(off_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(40)
        state_exists_after_off = sf.exists()
        texts_off = "\\n".join(collect_non_input_texts(tab))

        result = {{
            "ok": True,
            "implemented": impl,
            "state_on": state_on,
            "texts_on": texts_on,
            "state_exists_after_off": state_exists_after_off,
            "texts_off": texts_off,
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["state_on"].get("active") is True
    assert data["state_on"].get("level") == "deep"
    assert int(data["state_on"].get("target_temp", 0)) == 1850
    assert re.search(r"1850|active", data["texts_on"], re.IGNORECASE)
    assert data["state_exists_after_off"] is False
    assert re.search(r"off|restore|inactive", data["texts_off"], re.IGNORECASE)
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c07_mono_tab_controls_regimen_and_offline_worker_handling(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_json = tmp_path / "mono_t1.json"
    out_md = tmp_path / "mono_t1.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "mono")
        impl = tab_is_implemented(tab)
        assert impl is True, "Mono Clash Auditor Tab 5 is still PlaceholderSisterTab"

        drugs_in = require_widget(tab, (QLineEdit, QPlainTextEdit, QTextEdit), object_names=["mono_drugs_input"], hints=["drug", "regimen"], label="mono_drugs_input")
        rx_cb = require_widget(tab, (QCheckBox,), object_names=["mono_rxnorm_checkbox"], hints=["rxnorm"], label="mono_rxnorm_checkbox")
        dm_cb = require_widget(tab, (QCheckBox,), object_names=["mono_dailymed_checkbox"], hints=["dailymed"], label="mono_dailymed_checkbox")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["mono_out_json_input"], hints=["json"], label="mono_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["mono_out_md_input"], hints=["markdown", "md"], label="mono_out_md_input")
        run_btn = require_button(tab, object_names=["mono_run_btn"], text_hints=["audit", "run"], label="mono_run_btn")
        _ = require_button(tab, object_names=["mono_export_json_btn"], text_hints=["export json"], label="mono_export_json_btn")
        _ = require_button(tab, object_names=["mono_export_md_btn"], text_hints=["export markdown"], label="mono_export_md_btn")
        tbl, _ = extract_table_rows(tab, object_names=["mono_results_table"])

        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})
        rx_cb.setChecked(True)
        dm_cb.setChecked(False)

        # Duplicate case-insensitive drug regimen must validate locally before HTTP
        set_text_widget(drugs_in, "ibuprofen, IBUPROFEN")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=8000) is True
        pump(40)
        dup_texts = "\\n".join(collect_non_input_texts(tab))

        # Valid 3-drug regimen under offline_env() surfaces clean worker error without freezing
        set_text_widget(drugs_in, "vorasidenib, dexamethasone, levetiracetam")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(60)
        net_texts = "\\n".join(collect_non_input_texts(tab))

        result = {{"ok": True, "implemented": impl, "dup_texts": dup_texts, "net_texts": net_texts}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=55,
        deadline_ms=40000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert re.search(r"at least 2|distinct|error|invalid|validation", data["dup_texts"], re.IGNORECASE)
    assert re.search(r"error|fail|offline|network|api|proxy|refused", data["net_texts"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t1_c08_flora_tab_controls_thresholds_and_offline_worker_handling(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_json = tmp_path / "flora_t1.json"
    out_md = tmp_path / "flora_t1.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "flora")
        impl = tab_is_implemented(tab)
        assert impl is True, "Flora BBB Miner Tab 6 is still PlaceholderSisterTab"

        targets_in = require_widget(tab, (QLineEdit,), object_names=["flora_targets_input"], hints=["target"], label="flora_targets_input")
        mpo_in = require_widget(tab, (QDoubleSpinBox, QLineEdit), object_names=["flora_min_mpo_input"], hints=["mpo"], label="flora_min_mpo_input")
        nm_in = require_widget(tab, (QDoubleSpinBox, QSpinBox, QLineEdit), object_names=["flora_max_nm_input"], hints=["nm"], label="flora_max_nm_input")
        top_in = require_widget(tab, (QSpinBox, QLineEdit), object_names=["flora_top_check_input"], hints=["top"], label="flora_top_check_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["flora_out_json_input"], hints=["json"], label="flora_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["flora_out_md_input"], hints=["markdown", "md"], label="flora_out_md_input")
        run_btn = require_button(tab, object_names=["flora_run_btn"], text_hints=["mine", "run", "screen"], label="flora_run_btn")
        _ = require_button(tab, object_names=["flora_export_json_btn"], text_hints=["export json"], label="flora_export_json_btn")
        _ = require_button(tab, object_names=["flora_export_md_btn"], text_hints=["export markdown"], label="flora_export_md_btn")
        tbl, _ = extract_table_rows(tab, object_names=["flora_results_table"])

        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})

        # Invalid target gene symbol validates locally before HTTP
        targets_in.setText("INVALID_GENE_99")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=8000) is True
        pump(40)
        val_texts = "\\n".join(collect_non_input_texts(tab))

        # Valid targets & thresholds under offline_env() cleanly surface worker error
        targets_in.setText("KDR,EGFR")
        set_spin_widget(mpo_in, 4.0)
        set_spin_widget(nm_in, 500)
        set_spin_widget(top_in, 5)
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(60)
        net_texts = "\\n".join(collect_non_input_texts(tab))

        result = {{"ok": True, "implemented": impl, "val_texts": val_texts, "net_texts": net_texts}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=55,
        deadline_ms=40000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert re.search(r"unknown target|invalid|error|validation", data["val_texts"], re.IGNORECASE)
    assert re.search(r"error|fail|offline|network|api|proxy|refused", data["net_texts"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


# ===========================================================================
# TIER 2: BOUNDARY & CORNER CASES (22 functions / 29 parametrized items)
# ===========================================================================


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize(
    "bad_size",
    ["bad", "0x0", "-100x900", "1440", "1440x", "200x100"],
)
def test_gui_t2_a01_invalid_size_flag_exits_2(tmp_path: Path, bad_size: str) -> None:
    res = run_neuro_suite(
        ["gui", "--size", bad_size, "--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_tab", ["unknown_sister", "", "   "])
def test_gui_t2_a02_invalid_tab_slug_exits_2(tmp_path: Path, bad_tab: str) -> None:
    res = run_neuro_suite(
        ["gui", "--tab", bad_tab, "--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_gui_t2_a03_invalid_theme_flag_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["gui", "--theme", "neon", "--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_gui_t2_a04_screenshot_dir_existing_file_whitespace_and_unwritable(tmp_path: Path) -> None:
    reg_file = tmp_path / "existing.txt"
    reg_file.write_text("keep_me", encoding="utf-8")

    for bad_dir in (str(reg_file), "   ", "/proc/invalid_ro_dir/shots"):
        res = run_neuro_suite(
            ["gui", "--screenshot-dir", bad_dir, "--dry-run-shield"],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert_clean_error(res, allowed_codes=(1, 2))
    assert reg_file.read_text(encoding="utf-8") == "keep_me"


@pytest.mark.tier2
@pytest.mark.offline
def test_gui_t2_a05_unknown_gui_flag_and_extra_positional_exits_2(tmp_path: Path) -> None:
    res_cli = run_neuro_suite(
        ["gui", "--bogus-flag"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res_cli, allowed_codes=(2,))

    res_wb = _run_workbench_cli(
        ["unexpected_positional_arg"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res_wb, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_a06_screenshot_dir_nonexistent_nested_creates_cleanly(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    nested = tmp_path / "nested" / "sub" / "shots"
    assert not nested.exists()
    res = run_neuro_suite(
        ["gui", "--screenshot-dir", str(nested), "--dry-run-shield"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    assert nested.is_dir()
    assert_valid_png(nested / "zoe.png")
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_b01_geometry_1280x800_no_clipping_or_overlap(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        audits = {{}}
        all_ok = True
        for s in {list(ALL_9_TAB_SLUGS)!r}:
            click_nav_tab(win, s)
            pump(40)
            a = audit_visible_geometry(win)
            audits[s] = a
            if not a["ok"]:
                all_ok = False
        result = {{"ok": all_ok, "audits": audits}}
        """,
        cli_args=("--size", "1280x800", "--dry-run-shield"),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True, f"Geometry audit failed at 1280x800: {data['audits']}"
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_b02_geometry_1440x900_no_clipping_or_overlap(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        audits = {{}}
        all_ok = True
        for s in {list(ALL_9_TAB_SLUGS)!r}:
            click_nav_tab(win, s)
            pump(40)
            a = audit_visible_geometry(win)
            audits[s] = a
            if not a["ok"]:
                all_ok = False
        result = {{"ok": all_ok, "audits": audits}}
        """,
        cli_args=("--size", "1440x900", "--dry-run-shield"),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True, f"Geometry audit failed at 1440x900: {data['audits']}"
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_b03_compact_resize_resilience(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        sizes = [(1440, 900), (1280, 800), (1100, 720)]
        reports = []
        for w, h in sizes:
            win.resize(w, h)
            pump(40)
            for s in ("zoe", "eliza", "tetra", "lumen"):
                click_nav_tab(win, s)
                a = audit_visible_geometry(win)
                reports.append({
                    "size": [w, h],
                    "tab": s,
                    "ok": a["ok"],
                    "zero_size": a["zero_size"],
                    "overlaps": a["overlaps"],
                    "clipped": a["clipped"],
                    "out_of_bounds": a["out_of_bounds"],
                })
        ok = all(r["ok"] for r in reports)
        result = {"ok": ok, "reports": reports}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True, f"Resize collapse/overlap/clipping/OOB detected: {data['reports']}"
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_b04_rapid_theme_and_tab_switching_stability(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        slugs = {list(ALL_9_TAB_SLUGS)!r}
        btn = find_theme_toggle_btn(win)
        for i in range(18):
            click_nav_tab(win, slugs[i % len(slugs)])
            QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
            pump(15)
        result = {{"ok": True, "final_theme_btn": btn.text()}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert "OFF" in data["final_theme_btn"]
    assert "QSS" not in proc.stderr and "Could not parse stylesheet" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_b05_zero_em_dash_and_zero_sentience_in_all_visible_ui_text(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        f"""
        collected = {{}}
        for s in {list(ALL_9_TAB_SLUGS)!r}:
            tab = click_nav_tab(win, s)
            collected[s] = "\\n".join(collect_visible_texts(tab))
        collected["shell"] = "\\n".join(collect_visible_texts(win))
        result = {{"ok": True, "collected": collected}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    for scope, txt in data["collected"].items():
        assert_no_em_dash(txt, context=f"visible UI text in {scope}")
        assert_no_sentience(txt, context=f"visible UI text in {scope}")
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c01_empty_and_invalid_form_inputs_surface_validation_error(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        checks = {}
        # Gemma empty tumor
        t_gemma = click_nav_tab(win, "gemma")
        assert tab_is_implemented(t_gemma) is True, "Gemma Tab 1 is still PlaceholderSisterTab"
        g_in = require_widget(t_gemma, (QLineEdit,), object_names=["gemma_tumor_input"], hints=["tumor", "condition"], label="gemma_tumor_input")
        g_in.setText("   ")
        g_btn = require_button(t_gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(g_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["gemma"] = "\\n".join(collect_non_input_texts(t_gemma))

        # Sage invalid gene
        t_sage = click_nav_tab(win, "sage")
        assert tab_is_implemented(t_sage) is True, "Sage Tab 3 is still PlaceholderSisterTab"
        s_in = require_widget(t_sage, (QLineEdit,), object_names=["sage_genes_input"], hints=["gene"], label="sage_genes_input")
        s_in.setText("BAD GENE!")
        s_btn = require_button(t_sage, object_names=["sage_run_btn"], text_hints=["run", "benchmark", "screen"], label="sage_run_btn")
        QTest.mouseClick(s_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["sage"] = "\\n".join(collect_non_input_texts(t_sage))

        # Tosi invalid state XX
        t_tosi = click_nav_tab(win, "tosi")
        assert tab_is_implemented(t_tosi) is True, "Tosi Tab 4 is still PlaceholderSisterTab"
        to_in = require_widget(t_tosi, (QLineEdit,), object_names=["tosi_state_input"], hints=["state"], label="tosi_state_input")
        to_in.setText("XX")
        to_btn = require_button(t_tosi, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(to_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["tosi"] = "\\n".join(collect_non_input_texts(t_tosi))

        # Mono single drug
        t_mono = click_nav_tab(win, "mono")
        assert tab_is_implemented(t_mono) is True, "Mono Tab 5 is still PlaceholderSisterTab"
        m_in = require_widget(t_mono, (QLineEdit, QPlainTextEdit, QTextEdit), object_names=["mono_drugs_input"], hints=["drug", "regimen"], label="mono_drugs_input")
        set_text_widget(m_in, "ibuprofen")
        m_btn = require_button(t_mono, object_names=["mono_run_btn"], text_hints=["audit", "run"], label="mono_run_btn")
        QTest.mouseClick(m_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["mono"] = "\\n".join(collect_non_input_texts(t_mono))

        # Flora invalid target
        t_flora = click_nav_tab(win, "flora")
        assert tab_is_implemented(t_flora) is True, "Flora Tab 6 is still PlaceholderSisterTab"
        f_in = require_widget(t_flora, (QLineEdit,), object_names=["flora_targets_input"], hints=["target"], label="flora_targets_input")
        f_in.setText("BAD_TARGET!")
        f_btn = require_button(t_flora, object_names=["flora_run_btn"], text_hints=["mine", "run", "screen"], label="flora_run_btn")
        QTest.mouseClick(f_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["flora"] = "\\n".join(collect_non_input_texts(t_flora))

        # Tetra empty baseline
        t_tetra = click_nav_tab(win, "tetra")
        assert tab_is_implemented(t_tetra) is True, "Tetra Tab 7 is still PlaceholderSisterTab"
        te_in = require_widget(t_tetra, (QLineEdit,), object_names=["tetra_baseline_input"], hints=["baseline"], label="tetra_baseline_input")
        te_in.setText("")
        te_btn = require_button(t_tetra, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        QTest.mouseClick(te_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        checks["tetra"] = "\\n".join(collect_non_input_texts(t_tetra))

        result = {"ok": True, "checks": checks}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=60,
        deadline_ms=45000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    for slug, txt in data["checks"].items():
        assert_no_em_dash(txt, context=f"validation error text in {slug}")
        assert re.search(r"error|invalid|must|unknown|empty|required|at least 2", txt, re.IGNORECASE), (
            f"Expected surfaced validation error on {slug}, got: {txt[:300]!r}"
        )
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c02_pii_and_em_dash_rejected_in_eliza_timeline_ui(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    db_path = tmp_path / "eliza_pii.db"
    bad_email = "test.patient@example.invalid"
    em_dash = chr(0x2014)

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "eliza")
        impl = tab_is_implemented(tab)
        assert impl is True, "Eliza Timeline Tab 2 is still PlaceholderSisterTab"

        db_in = require_widget(tab, (QLineEdit,), object_names=["eliza_db_input"], hints=["db", "sqlite"], label="eliza_db_input")
        db_in.setText({str(db_path)!r})
        init_btn = require_button(tab, object_names=["eliza_init_btn"], text_hints=["init"], label="eliza_init_btn")
        QTest.mouseClick(init_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        hd_date = require_widget(tab, (QLineEdit,), object_names=["eliza_hd_date_input"], hints=["headache date", "date"], label="eliza_hd_date_input")
        hd_notes = require_widget(tab, (QLineEdit, QTextEdit, QPlainTextEdit), object_names=["eliza_hd_notes_input"], hints=["note", "trigger"], label="eliza_hd_notes_input")
        add_btn = require_button(tab, object_names=["eliza_add_headache_btn"], text_hints=["add headache", "log headache"], label="eliza_add_headache_btn")
        hd_date.setText("2026-11-25")

        set_text_widget(hd_notes, {bad_email!r})
        QTest.mouseClick(add_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        pii_texts = "\\n".join(collect_non_input_texts(tab))

        set_text_widget(hd_notes, "severe " + {em_dash!r} + " aura")
        QTest.mouseClick(add_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        em_texts = "\\n".join(collect_non_input_texts(tab))

        result = {{"ok": True, "implemented": impl, "pii_texts": pii_texts, "em_texts": em_texts}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert re.search(r"pii|email|error|reject|forbidden|invalid", data["pii_texts"], re.IGNORECASE)
    assert re.search(r"em dash|u\+2014|error|invalid|forbidden", data["em_texts"], re.IGNORECASE)
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c03_qthread_worker_error_surfacing_under_offline_proxy(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        zoe = click_nav_tab(win, "zoe")
        ping_btn = require_button(zoe, text_hints=["ping live apis"], label="Zoe Ping Live APIs")
        QTest.mouseClick(ping_btn, Qt.MouseButton.LeftButton)
        idle_zoe = wait_workers_idle(win, timeout_ms=22000)
        assert idle_zoe is True, "Zoe Ping Live APIs worker did not finish"
        pump(60)
        zoe_texts = "\\n".join(collect_non_input_texts(zoe))

        gemma = click_nav_tab(win, "gemma")
        gemma_impl = tab_is_implemented(gemma)
        assert gemma_impl is True, "Gemma Tab 1 is still PlaceholderSisterTab"
        cache_in = require_widget(gemma, (QLineEdit,), object_names=["gemma_cache_input"], hints=["cache"], label="gemma_cache_input")
        tumor_in = require_widget(gemma, (QLineEdit,), object_names=["gemma_tumor_input"], hints=["tumor", "condition"], label="gemma_tumor_input")
        run_btn = require_button(gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")

        cache_in.setText("")
        tumor_in.setText("glioblastoma")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        idle_gemma = wait_workers_idle(win, timeout_ms=22000)
        assert idle_gemma is True, "Gemma live error worker did not finish"
        pump(60)
        gemma_texts = "\\n".join(collect_non_input_texts(gemma))

        result = {
            "ok": True,
            "idle_zoe": idle_zoe,
            "idle_gemma": idle_gemma,
            "gemma_impl": gemma_impl,
            "zoe_texts": zoe_texts,
            "gemma_texts": gemma_texts,
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=75,
        deadline_ms=60000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["idle_zoe"] is True
    assert data["idle_gemma"] is True
    assert re.search(r"fail|error|offline|unreachable", data["zoe_texts"], re.IGNORECASE)
    assert data["gemma_impl"] is True
    assert re.search(r"fail|error|offline|network|api|proxy|refused", data["gemma_texts"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c04_qthread_worker_cancellation_clean_shutdown(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        zoe = click_nav_tab(win, "zoe")
        ping_btn = require_button(zoe, text_hints=["ping live apis"], label="Zoe Ping Live APIs")
        cancel_btn = require_button(zoe, text_hints=["cancel ping"], label="Zoe Cancel Ping")
        cancel_all_btn = require_button(win, object_names=["cancel_all_btn"], text_hints=["cancel active"], label="Top-Bar Cancel Active")

        # 1. Cancel via Zoe tab's Cancel Ping button
        QTest.mouseClick(ping_btn, Qt.MouseButton.LeftButton)
        pump(120)
        assert cancel_btn.isEnabled() is True, "Cancel Ping button did not enable during active worker"
        QTest.mouseClick(cancel_btn, Qt.MouseButton.LeftButton)
        idle_after_cancel = wait_workers_idle(win, timeout_ms=12000)
        assert idle_after_cancel is True
        pump(60)
        status_after_local = "\\n".join(collect_non_input_texts(zoe))

        # 2. Cancel via Top-Bar 'Cancel Active' button
        QTest.mouseClick(ping_btn, Qt.MouseButton.LeftButton)
        pump(120)
        active_top_text = worker_status_text(win)
        assert cancel_all_btn.isEnabled() is True, "Top-bar Cancel Active button did not enable during active worker"
        QTest.mouseClick(cancel_all_btn, Qt.MouseButton.LeftButton)
        idle_after_topbar = wait_workers_idle(win, timeout_ms=12000)
        assert idle_after_topbar is True
        pump(60)
        status_after_topbar = "\\n".join(collect_non_input_texts(zoe))
        cancel_all_disabled_after = not cancel_all_btn.isEnabled()

        # 3. Start a third worker and close window immediately while active (clean shutdown)
        QTest.mouseClick(ping_btn, Qt.MouseButton.LeftButton)
        pump(60)
        result = {
            "ok": True,
            "active_top_text": active_top_text,
            "status_after_local": status_after_local,
            "status_after_topbar": status_after_topbar,
            "cancel_all_disabled_after": cancel_all_disabled_after,
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=55,
        deadline_ms=40000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert "active" in data["active_top_text"].lower()
    assert data["cancel_all_disabled_after"] is True
    assert "cancel" in data["status_after_local"].lower() or "idle" in data["status_after_local"].lower()
    assert "cancel" in data["status_after_topbar"].lower()
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c05_corrupted_nifti_and_missing_mri_path_in_tetra(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    corrupt_nii = tmp_path / "corrupt.nii.gz"
    corrupt_nii.write_bytes(b"NOT_A_VALID_NIFTI_FILE_BYTES_12345")
    missing_nii = tmp_path / "does_not_exist.nii.gz"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tetra")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tetra MRI Diff Tab 7 is still PlaceholderSisterTab"

        base_in = require_widget(tab, (QLineEdit,), object_names=["tetra_baseline_input"], hints=["baseline"], label="tetra_baseline_input")
        fup_in = require_widget(tab, (QLineEdit,), object_names=["tetra_followup_input"], hints=["follow-up", "followup"], label="tetra_followup_input")
        run_btn = require_button(tab, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")

        base_in.setText({str(corrupt_nii)!r})
        fup_in.setText({str(missing_nii)!r})
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=10000) is True
        pump(60)

        result = {{"ok": True, "implemented": impl, "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert re.search(r"error|corrupt|invalid|not found|failed", data["texts"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c06_zero_variance_mri_volume_in_tetra(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    zv = session_mri_cache["zero_var"]
    out_json = tmp_path / "tetra_zero_var.json"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tetra")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tetra MRI Diff Tab 7 is still PlaceholderSisterTab"

        base_in = require_widget(tab, (QLineEdit,), object_names=["tetra_baseline_input"], hints=["baseline"], label="tetra_baseline_input")
        fup_in = require_widget(tab, (QLineEdit,), object_names=["tetra_followup_input"], hints=["follow-up", "followup"], label="tetra_followup_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["tetra_out_json_input"], hints=["json"], label="tetra_out_json_input")
        run_btn = require_button(tab, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        json_btn = require_button(tab, object_names=["tetra_export_json_btn"], text_hints=["export json"], label="tetra_export_json_btn")

        base_in.setText({str(zv)!r})
        fup_in.setText({str(zv)!r})
        out_json_in.setText({str(out_json)!r})
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(60)

        QTest.mouseClick(json_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(50)

        tbl, rows = extract_table_rows(tab, object_names=["tetra_metrics_table"])
        result = {{"ok": True, "implemented": impl, "row_count": len(rows), "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert "nan" not in data["texts"].lower()
    assert re.search(r"zero|0\.0|variance", data["texts"], re.IGNORECASE)
    payload = parse_json_output(proc, out_json=out_json)
    assert_envelope(payload)
    metrics = payload.get("metrics", payload)
    assert float(metrics["dice"]) == 0.0
    assert float(metrics["baseline_roi_ml"]) == 0.0
    assert float(metrics["followup_roi_ml"]) == 0.0
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c07_corrupt_sqlite_db_path_and_dir_in_eliza(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    corrupt_db = tmp_path / "corrupt.db"
    corrupt_db.write_bytes(b"NOT_A_SQLITE_DATABASE_HEADER")
    dir_db = tmp_path / "db_as_dir"
    dir_db.mkdir()

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "eliza")
        impl = tab_is_implemented(tab)
        assert impl is True, "Eliza Timeline Tab 2 is still PlaceholderSisterTab"

        db_in = require_widget(tab, (QLineEdit,), object_names=["eliza_db_input"], hints=["db", "sqlite"], label="eliza_db_input")
        sum_btn = require_button(tab, object_names=["eliza_summary_btn"], text_hints=["summary", "refresh"], label="eliza_summary_btn")

        db_in.setText({str(corrupt_db)!r})
        QTest.mouseClick(sum_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        err1 = "\\n".join(collect_non_input_texts(tab))

        db_in.setText({str(dir_db)!r})
        QTest.mouseClick(sum_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        err2 = "\\n".join(collect_non_input_texts(tab))

        result = {{"ok": True, "implemented": impl, "err1": err1, "err2": err2}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert dir_db.is_dir()
    assert re.search(r"error|corrupt|sqlite|directory|invalid|failed", data["err1"] + "\n" + data["err2"], re.IGNORECASE)
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c08_lumen_shield_window_close_restores_dry_run_cleanly(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    state_file = tmp_path / "lumen_close_state.json"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "lumen")
        impl = tab_is_implemented(tab)
        assert impl is True, "Lumen Shield Tab 8 is still PlaceholderSisterTab"

        state_in = require_widget(tab, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        state_in.setText({str(state_file)!r})
        on_btn = require_button(tab, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        QTest.mouseClick(on_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(50)

        sf = Path({str(state_file)!r})
        assert sf.exists(), f"Lumen apply did not persist state_file before close: {{sf}}"
        state_before_close = json.loads(sf.read_text(encoding="utf-8"))
        # Immediately close without clicking Restore/Off; cleanup() must handle dry-run restore
        result = {{"ok": True, "implemented": impl, "state_before_close": state_before_close}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["state_before_close"].get("active") is True
    assert not state_file.exists(), "Window close cleanup() must restore shield and remove temporary state_file"
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c09_mono_regimen_boundary_and_offline_error_surfacing(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        tab = click_nav_tab(win, "mono")
        impl = tab_is_implemented(tab)
        assert impl is True, "Mono Clash Auditor Tab 5 is still PlaceholderSisterTab"

        drugs_in = require_widget(tab, (QLineEdit, QPlainTextEdit, QTextEdit), object_names=["mono_drugs_input"], hints=["drug", "regimen"], label="mono_drugs_input")
        run_btn = require_button(tab, object_names=["mono_run_btn"], text_hints=["audit", "run"], label="mono_run_btn")

        cases = {}
        for cname, raw_val in (
            ("empty", "   "),
            ("single", "dexamethasone"),
            ("duplicate", "levetiracetam, LEVETIRACETAM"),
            ("valid_offline", "vorasidenib, dexamethasone"),
        ):
            set_text_widget(drugs_in, raw_val)
            QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=8000) is True
            pump(40)
            cases[cname] = "\\n".join(collect_non_input_texts(tab))

        result = {"ok": True, "implemented": impl, "cases": cases}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=60,
        deadline_ms=45000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    for cname in ("empty", "single", "duplicate"):
        assert re.search(r"at least 2|distinct|empty|error|invalid|required", data["cases"][cname], re.IGNORECASE), (
            f"Expected validation error for Mono case {cname}: {data['cases'][cname][:300]!r}"
        )
    assert re.search(r"error|fail|offline|network|api|proxy|refused", data["cases"]["valid_offline"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c10_flora_target_boundary_and_offline_error_surfacing(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        tab = click_nav_tab(win, "flora")
        impl = tab_is_implemented(tab)
        assert impl is True, "Flora BBB Miner Tab 6 is still PlaceholderSisterTab"

        targets_in = require_widget(tab, (QLineEdit,), object_names=["flora_targets_input"], hints=["target"], label="flora_targets_input")
        run_btn = require_button(tab, object_names=["flora_run_btn"], text_hints=["mine", "run", "screen"], label="flora_run_btn")

        cases = {}
        for cname, raw_val in (
            ("empty", "   "),
            ("empty_segment", "KDR, "),
            ("unknown_gene", "UNKNOWN_TARGET_XYZ"),
            ("valid_offline", "KDR,EGFR"),
        ):
            targets_in.setText(raw_val)
            QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=8000) is True
            pump(40)
            cases[cname] = "\\n".join(collect_non_input_texts(tab))

        result = {"ok": True, "implemented": impl, "cases": cases}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=60,
        deadline_ms=45000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    for cname in ("empty", "empty_segment", "unknown_gene"):
        assert re.search(r"unknown|empty|non-empty|error|invalid|target", data["cases"][cname], re.IGNORECASE), (
            f"Expected validation error for Flora case {cname}: {data['cases'][cname][:300]!r}"
        )
    assert re.search(r"error|fail|offline|network|api|proxy|refused", data["cases"]["valid_offline"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t2_c11_sister_tab_worker_cancel_via_topbar(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        tab = click_nav_tab(win, "gemma")
        impl = tab_is_implemented(tab)
        assert impl is True, "Gemma Trials Tab 1 is still PlaceholderSisterTab"

        cache_in = require_widget(tab, (QLineEdit,), object_names=["gemma_cache_input"], hints=["cache"], label="gemma_cache_input")
        tumor_in = require_widget(tab, (QLineEdit,), object_names=["gemma_tumor_input"], hints=["tumor", "condition"], label="gemma_tumor_input")
        run_btn = require_button(tab, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        cancel_all_btn = require_button(win, object_names=["cancel_all_btn"], text_hints=["cancel active"], label="Top-Bar Cancel Active")

        cache_in.setText("")
        tumor_in.setText("glioblastoma")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        pump(90)

        active_text = worker_status_text(win)
        assert cancel_all_btn.isEnabled() is True, f"Top-bar Cancel Active not enabled during Gemma worker (status={active_text!r})"
        QTest.mouseClick(cancel_all_btn, Qt.MouseButton.LeftButton)
        idle_ok = wait_workers_idle(win, timeout_ms=15000)
        assert idle_ok is True, "Gemma worker did not become idle after top-bar Cancel Active"
        pump(60)

        result = {
            "ok": True,
            "implemented": impl,
            "active_text": active_text,
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=45,
        deadline_ms=35000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert "active" in data["active_text"].lower()
    assert re.search(r"cancel|idle", data["texts"], re.IGNORECASE)
    assert "Traceback" not in proc.stderr
    assert_desktop_unchanged(before)


# ===========================================================================
# TIER 3: CROSS-FEATURE COMBINATIONS (10 pairwise tests)
# ===========================================================================


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_01_theme_toggle_plus_tab_switching_plus_screenshot_capture(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    dark_shots = {s: tmp_path / f"{s}_dark.png" for s in ("zoe", "eliza", "tetra")}
    fl41_shots = {s: tmp_path / f"{s}_fl41.png" for s in ("zoe", "eliza", "tetra")}

    proc, data = _run_qt_driver(
        f"""
        dark_paths = { {k: str(v) for k, v in dark_shots.items()}!r }
        fl41_paths = { {k: str(v) for k, v in fl41_shots.items()}!r }
        audits = {{}}
        for s in ("zoe", "eliza", "tetra"):
            click_nav_tab(win, s)
            pump(40)
            win.grab().save(dark_paths[s], "PNG")
            audits[f"{{s}}_dark"] = audit_visible_geometry(win)["ok"]

        btn = find_theme_toggle_btn(win)
        QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
        pump(60)
        for s in ("zoe", "eliza", "tetra"):
            click_nav_tab(win, s)
            pump(40)
            win.grab().save(fl41_paths[s], "PNG")
            audits[f"{{s}}_fl41"] = audit_visible_geometry(win)["ok"]

        result = {{"ok": all(audits.values()), "audits": audits}}
        """,
        cli_args=("--dry-run-shield", "--size", "1440x900"),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True, f"Layout audit failed during theme+tab cycle: {data['audits']}"
    for s in ("zoe", "eliza", "tetra"):
        assert_valid_png(dark_shots[s])
        assert_valid_png(fl41_shots[s])
        with Image.open(dark_shots[s]) as d_im, Image.open(fl41_shots[s]) as f_im:
            diff = float(np.mean(np.abs(np.asarray(d_im, dtype=np.float32) - np.asarray(f_im, dtype=np.float32))))
            assert diff > 8.0, f"Theme diff too small on {s}: {diff:.2f}"
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_02_eliza_db_init_import_demo_json_and_1page_pdf_inline_preview(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    db_path = tmp_path / "eliza_t3.db"
    pdf_path = tmp_path / "eliza_visit.pdf"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "eliza")
        impl = tab_is_implemented(tab)
        assert impl is True, "Eliza Timeline Tab 2 is still PlaceholderSisterTab"

        db_in = require_widget(tab, (QLineEdit,), object_names=["eliza_db_input"], hints=["db", "sqlite"], label="eliza_db_input")
        imp_in = require_widget(tab, (QLineEdit,), object_names=["eliza_import_path_input"], hints=["import", "json"], label="eliza_import_path_input")
        pdf_in = require_widget(tab, (QLineEdit,), object_names=["eliza_out_pdf_input"], hints=["pdf"], label="eliza_out_pdf_input")
        db_in.setText({str(db_path)!r})
        imp_in.setText({str(TIMELINE_DEMO_E2E)!r})
        pdf_in.setText({str(pdf_path)!r})

        for btn_names, btn_hints, lbl in (
            (["eliza_init_btn"], ["init"], "eliza_init_btn"),
            (["eliza_import_btn"], ["import"], "eliza_import_btn"),
            (["eliza_summary_btn"], ["summary", "refresh"], "eliza_summary_btn"),
            (["eliza_export_pdf_btn"], ["export pdf", "pdf"], "eliza_export_pdf_btn"),
        ):
            b = require_button(tab, object_names=btn_names, text_hints=btn_hints, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=15000) is True, f"{{lbl}} worker did not finish"
            pump(80)

        preview_dims = None
        for lbl in tab.findChildren(QLabel):
            pm = lbl.pixmap()
            if pm is not None and not pm.isNull() and pm.width() >= 150 and pm.height() >= 150:
                preview_dims = [pm.width(), pm.height()]
                qimg = pm.toImage()
                qimg.save({str(tmp_path / "inline_preview.png")!r}, "PNG")
                break

        result = {{
            "ok": True,
            "implemented": impl,
            "preview_dims": preview_dims,
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=90,
        deadline_ms=75000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    pdf_txt = assert_1page_pdf(pdf_path)
    assert "dexamethasone" in pdf_txt.lower()
    assert data["preview_dims"] is not None, "Expected inline pdftoppm QPixmap preview in Eliza tab"
    assert data["preview_dims"][1] > data["preview_dims"][0], (
        f"Expected portrait Letter PDF preview, got {data['preview_dims']}"
    )
    assert_valid_png(tmp_path / "inline_preview.png")
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_03_tetra_mri_diff_3plane_png_metrics_and_glossary(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    out_png = tmp_path / "t3_mri.png"
    out_json = tmp_path / "t3_mri.json"
    out_md = tmp_path / "t3_mri.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tetra")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tetra MRI Diff Tab 7 is still PlaceholderSisterTab"

        base_in = require_widget(tab, (QLineEdit,), object_names=["tetra_baseline_input"], hints=["baseline"], label="tetra_baseline_input")
        fup_in = require_widget(tab, (QLineEdit,), object_names=["tetra_followup_input"], hints=["follow-up", "followup"], label="tetra_followup_input")
        rep_in = require_widget(tab, (QLineEdit, QTextEdit, QPlainTextEdit), object_names=["tetra_report_input"], hints=["report", "radiology"], label="tetra_report_input")
        out_png_in = require_widget(tab, (QLineEdit,), object_names=["tetra_out_png_input"], hints=["png"], label="tetra_out_png_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["tetra_out_json_input"], hints=["json"], label="tetra_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["tetra_out_md_input"], hints=["markdown", "md"], label="tetra_out_md_input")

        base_in.setText({str(session_mri_cache["baseline"])!r})
        fup_in.setText({str(session_mri_cache["followup"])!r})
        set_text_widget(rep_in, "FLAIR hyperintensity with vasogenic edema and minimal midline shift")
        out_png_in.setText({str(out_png)!r})
        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=25000) is True
        pump(80)

        for bn, bh, lbl in (
            (["tetra_export_json_btn"], ["export json"], "tetra_export_json_btn"),
            (["tetra_export_md_btn"], ["export markdown"], "tetra_export_md_btn"),
        ):
            b = require_button(tab, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=5000) is True
            pump(50)

        result = {{"ok": True, "implemented": impl, "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=65,
        deadline_ms=50000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert_valid_png(out_png)
    payload = parse_json_output(proc, out_json=out_json)
    assert_envelope(payload)
    metrics = payload.get("metrics", payload)
    assert float(metrics["followup_roi_ml"]) > 0.0
    assert out_md.exists(), f"Missing Tetra Markdown output: {out_md}"
    md_txt = out_md.read_text(encoding="utf-8")
    assert_no_em_dash(md_txt, context="Tetra Markdown")
    for term in ("flair", "vasogenic edema", "midline shift"):
        assert term in md_txt.lower() and term in data["texts"].lower()
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_04_tosi_offline_dossier_filter_no_live_fallback(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_md = tmp_path / "tosi_idh.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "tosi")
        impl = tab_is_implemented(tab)
        assert impl is True, "Tosi Dossier Tab 4 is still PlaceholderSisterTab"

        sub_cb = require_widget(tab, (QComboBox, QLineEdit), object_names=["tosi_subtype_input"], hints=["subtype"], label="tosi_subtype_input")
        reg_cb = require_widget(tab, (QComboBox, QLineEdit), object_names=["tosi_region_input"], hints=["region"], label="tosi_region_input")
        st_in = require_widget(tab, (QLineEdit,), object_names=["tosi_state_input"], hints=["state"], label="tosi_state_input")
        data_in = require_widget(tab, (QLineEdit,), object_names=["tosi_data_dir_input"], hints=["data dir", "dossier"], label="tosi_data_dir_input")
        nolive_cb = require_widget(tab, (QCheckBox,), object_names=["tosi_no_live_fallback"], hints=["no live", "offline"], label="tosi_no_live_fallback")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["tosi_out_md_input"], hints=["markdown", "md"], label="tosi_out_md_input")

        select_combo_normalized(sub_cb, "idh_glioma")
        select_combo_normalized(reg_cb, "Midwest")
        st_in.setText("MO")
        data_in.setText({str(DOSSIER_DIR)!r})
        nolive_cb.setChecked(True)
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(60)

        tbl, rows = extract_table_rows(tab, object_names=["tosi_results_table"])
        assert len(rows) >= 1, "Expected >= 1 IDH-glioma dossier row in Tosi table"

        md_btn = require_button(tab, object_names=["tosi_export_md_btn"], text_hints=["export markdown", "brief"], label="tosi_export_md_btn")
        QTest.mouseClick(md_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(50)

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert "idh" in data["texts"].lower() or "vorasidenib" in data["texts"].lower()
    assert out_md.exists(), f"Missing Tosi Markdown output: {out_md}"
    md_txt = out_md.read_text(encoding="utf-8")
    assert "idh" in md_txt.lower() or "vorasidenib" in md_txt.lower()
    assert_no_em_dash(data["texts"] + "\n" + md_txt, context="Tosi offline brief")
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_05_sage_offline_cached_biobert_homology_gate(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    cache_dir = _seed_biobert_cache(tmp_path / "sage_t3_cache")
    out_json = tmp_path / "sage_t3.json"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "sage")
        impl = tab_is_implemented(tab)
        assert impl is True, "Sage Bio-BERT Tab 3 is still PlaceholderSisterTab"

        genes_in = require_widget(tab, (QLineEdit,), object_names=["sage_genes_input"], hints=["gene"], label="sage_genes_input")
        cache_in = require_widget(tab, (QLineEdit,), object_names=["sage_cache_input"], hints=["cache"], label="sage_cache_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["sage_out_json_input"], hints=["json"], label="sage_out_json_input")
        genes_in.setText("IDH1")
        cache_in.setText({str(cache_dir)!r})
        out_json_in.setText({str(out_json)!r})

        run_btn = require_button(tab, object_names=["sage_run_btn"], text_hints=["run", "benchmark", "screen"], label="sage_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=20000) is True
        pump(60)

        tbl, rows = extract_table_rows(tab, object_names=["sage_results_table"])
        assert len(rows) >= 1, "Expected >= 1 homology row in Sage table"

        json_btn = require_button(tab, object_names=["sage_export_json_btn"], text_hints=["export json"], label="sage_export_json_btn")
        QTest.mouseClick(json_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=5000) is True
        pump(50)

        result = {{"ok": True, "implemented": impl, "row_count": len(rows), "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    txt = data["texts"]
    assert any(g in txt for g in ("HIGH", "MEDIUM", "LOW"))
    assert "auc" in txt.lower()
    assert_envelope(parse_json_output(proc, out_json=out_json))
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_06_gemma_offline_cache_plus_export_envelope_and_pdf(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    out_json = tmp_path / "gemma_t3.json"
    out_md = tmp_path / "gemma_t3.md"
    out_pdf = tmp_path / "gemma_t3.pdf"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "gemma")
        impl = tab_is_implemented(tab)
        assert impl is True, "Gemma Trials Tab 1 is still PlaceholderSisterTab"

        for names, hints, val, lbl in (
            (["gemma_tumor_input"], ["tumor", "condition"], "glioma", "gemma_tumor_input"),
            (["gemma_cache_input"], ["cache"], {str(cache_path)!r}, "gemma_cache_input"),
            (["gemma_out_json_input"], ["json"], {str(out_json)!r}, "gemma_out_json_input"),
            (["gemma_out_md_input"], ["markdown", "md"], {str(out_md)!r}, "gemma_out_md_input"),
            (["gemma_out_pdf_input"], ["pdf"], {str(out_pdf)!r}, "gemma_out_pdf_input"),
        ):
            w = require_widget(tab, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)

        run_btn = require_button(tab, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=15000) is True
        pump(60)

        tbl, rows = extract_table_rows(tab, object_names=["gemma_results_table"])
        assert len(rows) >= 1, "Expected >= 1 cached glioma row in Gemma table"

        for bn, bh, lbl in (
            (["gemma_export_json_btn"], ["export json"], "gemma_export_json_btn"),
            (["gemma_export_md_btn"], ["export markdown"], "gemma_export_md_btn"),
            (["gemma_export_pdf_btn"], ["export pdf"], "gemma_export_pdf_btn"),
        ):
            b = require_button(tab, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=15000) is True
            pump(50)

        result = {{"ok": True, "implemented": impl, "row_count": len(rows), "texts": "\\n".join(collect_non_input_texts(tab))}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=90,
        deadline_ms=75000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert_envelope(parse_json_output(proc, out_json=out_json))
    assert out_md.exists(), f"Missing Gemma Markdown export: {out_md}"
    assert_no_em_dash(out_md.read_text(encoding="utf-8"), context="Gemma T3 MD")
    assert_1page_pdf(out_pdf)
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t3_07_zoe_doctor_offline_and_lumen_dry_run_shield_isolation(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    state_file = tmp_path / "lumen_t3_state.json"

    proc, data = _run_qt_driver(
        f"""
        zoe = click_nav_tab(win, "zoe")
        ref_btn = require_button(zoe, text_hints=["refresh local"], label="Zoe Refresh Local")
        QTest.mouseClick(ref_btn, Qt.MouseButton.LeftButton)
        pump(40)
        zoe_txt = "\\n".join(collect_non_input_texts(zoe))

        lumen = click_nav_tab(win, "lumen")
        lumen_impl = tab_is_implemented(lumen)
        assert lumen_impl is True, "Lumen Shield Tab 8 is still PlaceholderSisterTab"

        state_in = require_widget(lumen, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        state_in.setText({str(state_file)!r})
        on_btn = require_button(lumen, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        QTest.mouseClick(on_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        sf = Path({str(state_file)!r})
        assert sf.exists(), f"Lumen apply did not persist state_file: {{sf}}"
        state_on = json.loads(sf.read_text(encoding="utf-8"))

        off_btn = require_button(lumen, object_names=["lumen_restore_btn", "lumen_off_btn"], text_hints=["restore", "off"], label="lumen_restore_btn")
        QTest.mouseClick(off_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        state_exists_after_off = sf.exists()

        result = {{
            "ok": True,
            "lumen_impl": lumen_impl,
            "zoe_txt": zoe_txt,
            "state_on": state_on,
            "state_exists_after_off": state_exists_after_off,
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc.returncode == 0, proc.stderr
    assert "Python" in data["zoe_txt"] and "PyQt6" in data["zoe_txt"]
    assert data["lumen_impl"] is True
    assert data["state_on"].get("active") is True
    assert data["state_exists_after_off"] is False
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.desktop_dry_run
def test_gui_t3_08_live_api_mono_clash_auditor_and_badges(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_json = tmp_path / "mono_live.json"
    out_md = tmp_path / "mono_live.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "mono")
        impl = tab_is_implemented(tab)
        assert impl is True, "Mono Clash Auditor Tab 5 is still PlaceholderSisterTab"

        drugs_in = require_widget(tab, (QLineEdit, QPlainTextEdit, QTextEdit), object_names=["mono_drugs_input"], hints=["drug", "regimen"], label="mono_drugs_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["mono_out_json_input"], hints=["json"], label="mono_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["mono_out_md_input"], hints=["markdown", "md"], label="mono_out_md_input")

        set_text_widget(drugs_in, "vorasidenib, dexamethasone, levetiracetam")
        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["mono_run_btn"], text_hints=["audit", "run"], label="mono_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=35000) is True
        pump(80)

        tbl, rows = extract_table_rows(tab, object_names=["mono_results_table"])
        assert len(rows) >= 1, "Expected >= 1 clash/profile row in Mono table"

        for bn, bh, lbl in (
            (["mono_export_json_btn"], ["export json"], "mono_export_json_btn"),
            (["mono_export_md_btn"], ["export markdown"], "mono_export_md_btn"),
        ):
            b = require_button(tab, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=5000) is True
            pump(50)

        result = {{
            "ok": True,
            "implemented": impl,
            "row_count": len(rows),
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        timeout=65,
        deadline_ms=50000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["row_count"] >= 1
    assert re.search(r"HIGH_REVIEW|MODERATE_REVIEW|LOW_REVIEW", data["texts"], re.IGNORECASE)
    assert "vorasidenib" in data["texts"].lower()
    payload = parse_json_output(proc, out_json=out_json)
    assert_envelope(payload)
    assert [d.lower() for d in payload.get("regimen", [])] == [
        "vorasidenib",
        "dexamethasone",
        "levetiracetam",
    ]
    assert out_md.exists(), f"Missing Mono Markdown export: {out_md}"
    assert_no_em_dash(out_md.read_text(encoding="utf-8"), context="Mono MD export")
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.slow
@pytest.mark.desktop_dry_run
def test_gui_t3_09_live_api_flora_bbb_miner_fruquintinib(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out_json = tmp_path / "flora_live.json"
    out_md = tmp_path / "flora_live.md"

    proc, data = _run_qt_driver(
        f"""
        tab = click_nav_tab(win, "flora")
        impl = tab_is_implemented(tab)
        assert impl is True, "Flora BBB Miner Tab 6 is still PlaceholderSisterTab"

        targets_in = require_widget(tab, (QLineEdit,), object_names=["flora_targets_input"], hints=["target"], label="flora_targets_input")
        mpo_in = require_widget(tab, (QDoubleSpinBox, QLineEdit), object_names=["flora_min_mpo_input"], hints=["mpo"], label="flora_min_mpo_input")
        nm_in = require_widget(tab, (QDoubleSpinBox, QSpinBox, QLineEdit), object_names=["flora_max_nm_input"], hints=["nm"], label="flora_max_nm_input")
        top_in = require_widget(tab, (QSpinBox, QLineEdit), object_names=["flora_top_check_input"], hints=["top"], label="flora_top_check_input")
        out_json_in = require_widget(tab, (QLineEdit,), object_names=["flora_out_json_input"], hints=["json"], label="flora_out_json_input")
        out_md_in = require_widget(tab, (QLineEdit,), object_names=["flora_out_md_input"], hints=["markdown", "md"], label="flora_out_md_input")

        targets_in.setText("KDR,EGFR")
        set_spin_widget(mpo_in, 4.0)
        set_spin_widget(nm_in, 500)
        set_spin_widget(top_in, 5)
        out_json_in.setText({str(out_json)!r})
        out_md_in.setText({str(out_md)!r})

        run_btn = require_button(tab, object_names=["flora_run_btn"], text_hints=["mine", "run", "screen"], label="flora_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=165000) is True
        pump(80)

        tbl, rows = extract_table_rows(tab, object_names=["flora_results_table"])
        assert len(rows) >= 1, "Expected >= 1 BBB miner hit row in Flora table"

        for bn, bh, lbl in (
            (["flora_export_json_btn"], ["export json"], "flora_export_json_btn"),
            (["flora_export_md_btn"], ["export markdown"], "flora_export_md_btn"),
        ):
            b = require_button(tab, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, timeout_ms=5000) is True
            pump(50)

        result = {{
            "ok": True,
            "implemented": impl,
            "rows": len(rows),
            "texts": "\\n".join(collect_non_input_texts(tab)),
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        timeout=210,
        deadline_ms=190000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["implemented"] is True
    assert data["rows"] >= 1
    assert "fruquintinib" in data["texts"].lower(), (
        f"Expected Fruquintinib highlight in Flora BBB results UI: {data['texts'][:500]!r}"
    )
    payload = parse_json_output(proc, out_json=out_json)
    assert_envelope(payload)
    assert "fruquintinib" in json.dumps(payload).lower(), "Expected Fruquintinib in Flora JSON export"
    assert out_md.exists(), f"Missing Flora Markdown export: {out_md}"
    md_txt = out_md.read_text(encoding="utf-8")
    assert "fruquintinib" in md_txt.lower(), "Expected Fruquintinib in Flora Markdown export"
    assert_no_em_dash(md_txt, context="Flora MD export")
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.desktop_dry_run
def test_gui_t3_10_live_api_gemma_trials_and_zoe_ping_apis(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    proc, data = _run_qt_driver(
        """
        zoe = click_nav_tab(win, "zoe")
        ping_btn = require_button(zoe, text_hints=["ping live apis"], label="Zoe Ping Live APIs")
        QTest.mouseClick(ping_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=25000) is True
        pump(60)
        zoe_txt = "\\n".join(collect_non_input_texts(zoe))

        gemma = click_nav_tab(win, "gemma")
        gemma_impl = tab_is_implemented(gemma)
        assert gemma_impl is True, "Gemma Trials Tab 1 is still PlaceholderSisterTab"

        cache_in = require_widget(gemma, (QLineEdit,), object_names=["gemma_cache_input"], hints=["cache"], label="gemma_cache_input")
        tumor_in = require_widget(gemma, (QLineEdit,), object_names=["gemma_tumor_input"], hints=["tumor", "condition"], label="gemma_tumor_input")
        marker_in = require_widget(gemma, (QLineEdit,), object_names=["gemma_marker_input"], hints=["marker"], label="gemma_marker_input")
        limit_in = require_widget(gemma, (QSpinBox, QLineEdit), object_names=["gemma_limit_input"], hints=["limit"], label="gemma_limit_input")

        cache_in.setText("")
        tumor_in.setText("glioma")
        marker_in.setText("IDH1")
        set_spin_widget(limit_in, 5)
        run_btn = require_button(gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(run_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, timeout_ms=25000) is True
        pump(60)

        tbl, rows = extract_table_rows(gemma, object_names=["gemma_results_table"])
        assert len(rows) >= 1, "Expected >= 1 live NCT trial row in Gemma table"
        gemma_txt = "\\n".join(collect_non_input_texts(gemma))

        result = {
            "ok": True,
            "gemma_impl": gemma_impl,
            "zoe_txt": zoe_txt,
            "gemma_txt": gemma_txt,
        }
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        timeout=80,
        deadline_ms=65000,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK" in data["zoe_txt"]
    assert data["gemma_impl"] is True
    assert re.search(r"NCT\d{8}", data["gemma_txt"]), "Expected live NCT trial ID in Gemma results"
    assert_desktop_unchanged(before)


# ===========================================================================
# TIER 4: REAL-WORLD WORKFLOWS (5 application-level E2E tests)
# ===========================================================================


@pytest.mark.tier4
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t4_01_visual_verification_matrix_36_pngs(tmp_path: Path) -> None:
    import hashlib
    import os

    before = snapshot_live_desktop()

    # Verify zero PlaceholderSisterTab ('Module Pending Plug-In') across all 9 tabs
    proc_impl, data_impl = _run_qt_driver(
        f"""
        pending = []
        for s in {list(ALL_9_TAB_SLUGS)!r}:
            tab = click_nav_tab(win, s)
            if not tab_is_implemented(tab):
                pending.append(s)
        result = {{"ok": len(pending) == 0, "pending": pending}}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert proc_impl.returncode == 0, proc_impl.stderr
    assert data_impl["ok"] is True, (
        f"'Module Pending Plug-In' placeholder still present on tabs: {data_impl['pending']}"
    )

    visual_mirror = os.environ.get("NEURO_GUI_VISUAL_OUT")
    matrix_root = Path(visual_mirror) if visual_mirror else (tmp_path / "visual_matrix_36")
    matrix_root.mkdir(parents=True, exist_ok=True)

    themes = ("dark", "fl41")
    sizes = ("1440x900", "1280x800")

    captured: dict[tuple[str, str, str], np.ndarray] = {}
    hashes: dict[tuple[str, str], set[str]] = {}

    for theme in themes:
        for size in sizes:
            expected_w, expected_h = (int(x) for x in size.split("x"))
            sub_dir = matrix_root / f"{theme}_{size}"
            res = run_neuro_suite(
                [
                    "gui",
                    "--theme",
                    theme,
                    "--size",
                    size,
                    "--dry-run-shield",
                    "--screenshot-dir",
                    str(sub_dir),
                ],
                cwd=tmp_path,
                env_overrides=offline_env(),
                timeout=60,
            )
            assert res.returncode == 0, f"Screenshot capture failed for {theme}/{size}: {res.stderr}"
            audit = parse_json_output(res, out_json=sub_dir / "layout_audit.json")
            assert_envelope(audit)
            assert audit.get("all_ok") is True, f"Layout audit failed for {theme}/{size}: {audit}"

            hashes[(theme, size)] = set()
            for slug in ALL_9_TAB_SLUGS:
                png_path = sub_dir / f"{slug}.png"
                w, h, _ = assert_valid_png(png_path)
                assert (w, h) == (expected_w, expected_h)
                hashes[(theme, size)].add(hashlib.sha256(png_path.read_bytes()).hexdigest())
                with Image.open(png_path) as img:
                    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
                    p99 = float(np.percentile(arr, 99))
                    p01 = float(np.percentile(arr, 1))
                    assert (p99 - p01) > 60.0, (
                        f"Insufficient contrast range on {theme}/{size}/{slug}: p99-p01={p99 - p01:.2f}"
                    )
                    captured[(theme, size, slug)] = arr

            assert len(hashes[(theme, size)]) == 9, (
                f"Expected 9 distinct tab PNGs for {theme}/{size}, got {len(hashes[(theme, size)])}"
            )

    assert len(captured) == 36
    for size in sizes:
        for idx_a, slug_a in enumerate(ALL_9_TAB_SLUGS):
            diff_theme = float(
                np.mean(np.abs(captured[("dark", size, slug_a)] - captured[("fl41", size, slug_a)]))
            )
            assert diff_theme > 8.0, (
                f"Theme differentiation too weak on {slug_a}@{size}: {diff_theme:.2f}"
            )
            for slug_b in ALL_9_TAB_SLUGS[idx_a + 1 :]:
                for theme in themes:
                    diff_tab = float(
                        np.mean(np.abs(captured[(theme, size, slug_a)] - captured[(theme, size, slug_b)]))
                    )
                    assert diff_tab > 1.5, (
                        f"Tabs {slug_a} and {slug_b} visually indistinguishable in {theme}/{size}: {diff_tab:.2f}"
                    )

    assert_desktop_unchanged(before)


@pytest.mark.tier4
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t4_02_air_gapped_local_research_session(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    tosi_md = tmp_path / "t4_02_tosi.md"
    gemma_json = tmp_path / "t4_02_gemma.json"
    eliza_db = tmp_path / "t4_02_eliza.db"
    eliza_pdf = tmp_path / "t4_02_eliza.pdf"
    tetra_png = tmp_path / "t4_02_tetra.png"
    tetra_json = tmp_path / "t4_02_tetra.json"
    lumen_state = tmp_path / "t4_02_lumen.json"

    proc, data = _run_qt_driver(
        f"""
        # 1. Zoe (0,0) local doctor health check
        zoe = click_nav_tab(win, "zoe")
        ref_btn = require_button(zoe, text_hints=["refresh local"], label="Zoe Refresh Local")
        QTest.mouseClick(ref_btn, Qt.MouseButton.LeftButton)
        pump(40)
        zoe_txt = "\\n".join(collect_non_input_texts(zoe))

        # 2. Tosi (1,-1) idh_glioma offline dossier filter + MD
        tosi = click_nav_tab(win, "tosi")
        tosi_impl = tab_is_implemented(tosi)
        assert tosi_impl is True, "Tosi Tab 4 is still PlaceholderSisterTab"
        sub_cb = require_widget(tosi, (QComboBox, QLineEdit), object_names=["tosi_subtype_input"], hints=["subtype"], label="tosi_subtype_input")
        select_combo_normalized(sub_cb, "idh_glioma")
        data_in = require_widget(tosi, (QLineEdit,), object_names=["tosi_data_dir_input"], hints=["data dir", "dossier"], label="tosi_data_dir_input")
        data_in.setText({str(DOSSIER_DIR)!r})
        nolive = require_widget(tosi, (QCheckBox,), object_names=["tosi_no_live_fallback"], hints=["no live", "offline"], label="tosi_no_live_fallback")
        nolive.setChecked(True)
        md_in = require_widget(tosi, (QLineEdit,), object_names=["tosi_out_md_input"], hints=["markdown", "md"], label="tosi_out_md_input")
        md_in.setText({str(tosi_md)!r})
        rb = require_button(tosi, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(50)
        mb = require_button(tosi, object_names=["tosi_export_md_btn"], text_hints=["export markdown", "brief"], label="tosi_export_md_btn")
        QTest.mouseClick(mb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 3. Gemma (0,-1) cached trials + JSON
        gemma = click_nav_tab(win, "gemma")
        gemma_impl = tab_is_implemented(gemma)
        assert gemma_impl is True, "Gemma Tab 1 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["gemma_tumor_input"], ["tumor", "condition"], "glioma", "gemma_tumor_input"),
            (["gemma_cache_input"], ["cache"], {str(DOSSIER_DIR / "clinical_trials_live.json")!r}, "gemma_cache_input"),
            (["gemma_out_json_input"], ["json"], {str(gemma_json)!r}, "gemma_out_json_input"),
        ):
            w = require_widget(gemma, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(50)
        jb = require_button(gemma, object_names=["gemma_export_json_btn"], text_hints=["export json"], label="gemma_export_json_btn")
        QTest.mouseClick(jb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 4. Eliza (0,1) DB init + import + 1-page PDF + inline pdftoppm preview
        eliza = click_nav_tab(win, "eliza")
        eliza_impl = tab_is_implemented(eliza)
        assert eliza_impl is True, "Eliza Tab 2 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["eliza_db_input"], ["db", "sqlite"], {str(eliza_db)!r}, "eliza_db_input"),
            (["eliza_import_path_input"], ["import", "json"], {str(TIMELINE_DEMO_E2E)!r}, "eliza_import_path_input"),
            (["eliza_out_pdf_input"], ["pdf"], {str(eliza_pdf)!r}, "eliza_out_pdf_input"),
        ):
            w = require_widget(eliza, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        for bn, bh, lbl in (
            (["eliza_init_btn"], ["init"], "eliza_init_btn"),
            (["eliza_import_btn"], ["import"], "eliza_import_btn"),
            (["eliza_export_pdf_btn"], ["export pdf", "pdf"], "eliza_export_pdf_btn"),
        ):
            b = require_button(eliza, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 15000) is True
            pump(50)
        eliza_preview = False
        for lbl in eliza.findChildren(QLabel):
            pm = lbl.pixmap()
            if pm is not None and not pm.isNull() and pm.width() >= 150:
                eliza_preview = True
                break

        # 5. Tetra (1,0) synthetic MRI diff + 3-plane PNG + JSON
        tetra = click_nav_tab(win, "tetra")
        tetra_impl = tab_is_implemented(tetra)
        assert tetra_impl is True, "Tetra Tab 7 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["tetra_baseline_input"], ["baseline"], {str(session_mri_cache["baseline"])!r}, "tetra_baseline_input"),
            (["tetra_followup_input"], ["follow-up", "followup"], {str(session_mri_cache["followup"])!r}, "tetra_followup_input"),
            (["tetra_out_png_input"], ["png"], {str(tetra_png)!r}, "tetra_out_png_input"),
            (["tetra_out_json_input"], ["json"], {str(tetra_json)!r}, "tetra_out_json_input"),
        ):
            w = require_widget(tetra, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(tetra, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 25000) is True
        pump(60)
        jb = require_button(tetra, object_names=["tetra_export_json_btn"], text_hints=["export json"], label="tetra_export_json_btn")
        QTest.mouseClick(jb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 6. Lumen (-1,0) dry-run shield ON/OFF
        lumen = click_nav_tab(win, "lumen")
        lumen_impl = tab_is_implemented(lumen)
        assert lumen_impl is True, "Lumen Tab 8 is still PlaceholderSisterTab"
        st_in = require_widget(lumen, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        st_in.setText({str(lumen_state)!r})
        on_b = require_button(lumen, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        QTest.mouseClick(on_b, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        sf = Path({str(lumen_state)!r})
        assert sf.exists() and json.loads(sf.read_text(encoding="utf-8")).get("active") is True
        off_b = require_button(lumen, object_names=["lumen_restore_btn", "lumen_off_btn"], text_hints=["restore", "off"], label="lumen_restore_btn")
        QTest.mouseClick(off_b, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        lumen_restored = not sf.exists()

        result = {{
            "ok": True,
            "impl": {{"tosi": tosi_impl, "gemma": gemma_impl, "eliza": eliza_impl, "tetra": tetra_impl, "lumen": lumen_impl}},
            "zoe_txt": zoe_txt,
            "eliza_preview": eliza_preview,
            "lumen_restored": lumen_restored,
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=140,
        deadline_ms=120000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert "Python" in data["zoe_txt"]
    assert tosi_md.exists()
    assert_no_em_dash(tosi_md.read_text(encoding="utf-8"), context="T4.02 Tosi MD")
    assert_envelope(parse_json_output(proc, out_json=gemma_json))
    assert_no_pii(assert_1page_pdf(eliza_pdf))
    assert data["eliza_preview"] is True
    assert data["lumen_restored"] is True
    assert_valid_png(tetra_png)
    assert_envelope(parse_json_output(proc, out_json=tetra_json))
    assert_desktop_unchanged(before)


@pytest.mark.tier4
@pytest.mark.live_api
@pytest.mark.slow
@pytest.mark.desktop_dry_run
def test_gui_t4_03_live_translational_neuro_oncology_workflow(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    gemma_pdf = tmp_path / "t4_03_gemma.pdf"
    mono_json = tmp_path / "t4_03_mono.json"
    mono_md = tmp_path / "t4_03_mono.md"
    flora_json = tmp_path / "t4_03_flora.json"

    proc, data = _run_qt_driver(
        f"""
        # 1. Tosi (1,-1) idh_glioma local filter
        tosi = click_nav_tab(win, "tosi")
        tosi_impl = tab_is_implemented(tosi)
        assert tosi_impl is True, "Tosi Tab 4 is still PlaceholderSisterTab"
        sub_cb = require_widget(tosi, (QComboBox, QLineEdit), object_names=["tosi_subtype_input"], hints=["subtype"], label="tosi_subtype_input")
        select_combo_normalized(sub_cb, "idh_glioma")
        data_in = require_widget(tosi, (QLineEdit,), object_names=["tosi_data_dir_input"], hints=["data dir", "dossier"], label="tosi_data_dir_input")
        data_in.setText({str(DOSSIER_DIR)!r})
        rb = require_button(tosi, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(40)

        # 2. Gemma (0,-1) live glioma/IDH1 trials + PDF
        gemma = click_nav_tab(win, "gemma")
        gemma_impl = tab_is_implemented(gemma)
        assert gemma_impl is True, "Gemma Tab 1 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["gemma_cache_input"], ["cache"], "", "gemma_cache_input"),
            (["gemma_tumor_input"], ["tumor", "condition"], "glioma", "gemma_tumor_input"),
            (["gemma_marker_input"], ["marker"], "IDH1", "gemma_marker_input"),
            (["gemma_out_pdf_input"], ["pdf"], {str(gemma_pdf)!r}, "gemma_out_pdf_input"),
        ):
            w = require_widget(gemma, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 30000) is True
        pump(50)
        pb = require_button(gemma, object_names=["gemma_export_pdf_btn"], text_hints=["export pdf"], label="gemma_export_pdf_btn")
        QTest.mouseClick(pb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(50)

        # 3. Mono (2,-1) live OpenFDA/ChEMBL clash audit + JSON/MD
        mono = click_nav_tab(win, "mono")
        mono_impl = tab_is_implemented(mono)
        assert mono_impl is True, "Mono Tab 5 is still PlaceholderSisterTab"
        drugs_in = require_widget(mono, (QLineEdit, QPlainTextEdit, QTextEdit), object_names=["mono_drugs_input"], hints=["drug", "regimen"], label="mono_drugs_input")
        set_text_widget(drugs_in, "vorasidenib, dexamethasone, levetiracetam")
        for names, hints, val, lbl in (
            (["mono_out_json_input"], ["json"], {str(mono_json)!r}, "mono_out_json_input"),
            (["mono_out_md_input"], ["markdown", "md"], {str(mono_md)!r}, "mono_out_md_input"),
        ):
            w = require_widget(mono, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(mono, object_names=["mono_run_btn"], text_hints=["audit", "run"], label="mono_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 35000) is True
        pump(50)
        for bn, bh, lbl in (
            (["mono_export_json_btn"], ["export json"], "mono_export_json_btn"),
            (["mono_export_md_btn"], ["export markdown"], "mono_export_md_btn"),
        ):
            b = require_button(mono, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 5000) is True
            pump(40)

        # 4. Flora (-2,1) live ChEMBL/NIH BBB screen + JSON
        flora = click_nav_tab(win, "flora")
        flora_impl = tab_is_implemented(flora)
        assert flora_impl is True, "Flora Tab 6 is still PlaceholderSisterTab"
        t_in = require_widget(flora, (QLineEdit,), object_names=["flora_targets_input"], hints=["target"], label="flora_targets_input")
        m_in = require_widget(flora, (QDoubleSpinBox, QLineEdit), object_names=["flora_min_mpo_input"], hints=["mpo"], label="flora_min_mpo_input")
        top_in = require_widget(flora, (QSpinBox, QLineEdit), object_names=["flora_top_check_input"], hints=["top"], label="flora_top_check_input")
        oj = require_widget(flora, (QLineEdit,), object_names=["flora_out_json_input"], hints=["json"], label="flora_out_json_input")
        t_in.setText("KDR,EGFR")
        set_spin_widget(m_in, 4.0)
        set_spin_widget(top_in, 2)
        oj.setText({str(flora_json)!r})
        rb = require_button(flora, object_names=["flora_run_btn"], text_hints=["mine", "run", "screen"], label="flora_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 165000) is True
        pump(50)
        jb = require_button(flora, object_names=["flora_export_json_btn"], text_hints=["export json"], label="flora_export_json_btn")
        QTest.mouseClick(jb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        result = {{
            "ok": True,
            "impl": {{"tosi": tosi_impl, "gemma": gemma_impl, "mono": mono_impl, "flora": flora_impl}},
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        timeout=260,
        deadline_ms=240000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert_1page_pdf(gemma_pdf)
    assert_envelope(parse_json_output(proc, out_json=mono_json))
    assert mono_md.exists(), f"Missing T4.03 Mono Markdown: {mono_md}"
    assert_no_em_dash(mono_md.read_text(encoding="utf-8"), context="T4.03 Mono MD")
    assert_envelope(parse_json_output(proc, out_json=flora_json))
    assert_desktop_unchanged(before)


@pytest.mark.tier4
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t4_04_longitudinal_headache_mri_and_shield_workflow(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    db_path = tmp_path / "t4_04_diary.db"
    pdf_path = tmp_path / "t4_04_diary.pdf"
    mri_png = tmp_path / "t4_04_mri_multigrid.png"
    mri_md = tmp_path / "t4_04_mri_multigrid.md"
    lumen_state = tmp_path / "t4_04_lumen.json"

    proc, data = _run_qt_driver(
        f"""
        # 1. Eliza (0,1) multi-entry diary + taper summary + 1-page PDF + inline preview
        eliza = click_nav_tab(win, "eliza")
        eliza_impl = tab_is_implemented(eliza)
        assert eliza_impl is True, "Eliza Tab 2 is still PlaceholderSisterTab"
        db_in = require_widget(eliza, (QLineEdit,), object_names=["eliza_db_input"], hints=["db", "sqlite"], label="eliza_db_input")
        imp_in = require_widget(eliza, (QLineEdit,), object_names=["eliza_import_path_input"], hints=["import", "json"], label="eliza_import_path_input")
        pdf_in = require_widget(eliza, (QLineEdit,), object_names=["eliza_out_pdf_input"], hints=["pdf"], label="eliza_out_pdf_input")
        db_in.setText({str(db_path)!r})
        imp_in.setText({str(TIMELINE_DEMO_E2E)!r})
        pdf_in.setText({str(pdf_path)!r})

        for bn, bh, lbl in (
            (["eliza_init_btn"], ["init"], "eliza_init_btn"),
            (["eliza_import_btn"], ["import"], "eliza_import_btn"),
        ):
            b = require_button(eliza, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 10000) is True
            pump(40)

        hd_date = require_widget(eliza, (QLineEdit,), object_names=["eliza_hd_date_input"], hints=["headache date", "date"], label="eliza_hd_date_input")
        hd_sev = require_widget(eliza, (QSpinBox, QLineEdit), object_names=["eliza_hd_severity_input"], hints=["severity"], label="eliza_hd_severity_input")
        hd_date.setText("2026-11-26")
        set_spin_widget(hd_sev, 6)
        add_hd = require_button(eliza, object_names=["eliza_add_headache_btn"], text_hints=["add headache", "log headache"], label="eliza_add_headache_btn")
        QTest.mouseClick(add_hd, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 10000) is True
        pump(40)

        for bn, bh, lbl in (
            (["eliza_summary_btn"], ["summary", "refresh"], "eliza_summary_btn"),
            (["eliza_export_pdf_btn"], ["export pdf", "pdf"], "eliza_export_pdf_btn"),
        ):
            b = require_button(eliza, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 15000) is True
            pump(60)
        eliza_preview = False
        for lbl in eliza.findChildren(QLabel):
            pm = lbl.pixmap()
            if pm is not None and not pm.isNull() and pm.width() >= 150:
                eliza_preview = True
                break

        # 2. Tetra (1,0) multi-grid grid_64 / grid_32 MRI diff + radiology glossary
        tetra = click_nav_tab(win, "tetra")
        tetra_impl = tab_is_implemented(tetra)
        assert tetra_impl is True, "Tetra Tab 7 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["tetra_baseline_input"], ["baseline"], {str(session_mri_cache["grid_64"])!r}, "tetra_baseline_input"),
            (["tetra_followup_input"], ["follow-up", "followup"], {str(session_mri_cache["grid_32"])!r}, "tetra_followup_input"),
            (["tetra_out_png_input"], ["png"], {str(mri_png)!r}, "tetra_out_png_input"),
            (["tetra_out_md_input"], ["markdown", "md"], {str(mri_md)!r}, "tetra_out_md_input"),
        ):
            w = require_widget(tetra, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rep_in = require_widget(tetra, (QLineEdit, QTextEdit, QPlainTextEdit), object_names=["tetra_report_input"], hints=["report", "radiology"], label="tetra_report_input")
        set_text_widget(rep_in, "Perilesional edema with mass effect")
        rb = require_button(tetra, object_names=["tetra_run_btn"], text_hints=["compute", "diff", "run"], label="tetra_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 25000) is True
        pump(60)
        mb = require_button(tetra, object_names=["tetra_export_md_btn"], text_hints=["export markdown"], label="tetra_export_md_btn")
        QTest.mouseClick(mb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 3. Lumen (-1,0) FL-41 shield dry-run preset cycle & restore
        lumen = click_nav_tab(win, "lumen")
        lumen_impl = tab_is_implemented(lumen)
        assert lumen_impl is True, "Lumen Tab 8 is still PlaceholderSisterTab"
        st_in = require_widget(lumen, (QLineEdit,), object_names=["lumen_state_path"], hints=["state"], label="lumen_state_path")
        st_in.setText({str(lumen_state)!r})
        preset_cb = require_widget(lumen, (QComboBox,), object_names=["lumen_preset_combo"], hints=["preset", "profile"], label="lumen_preset_combo")
        on_btn = require_button(lumen, object_names=["lumen_apply_btn", "lumen_on_btn"], text_hints=["apply", "shield on", "enable"], label="lumen_apply_btn")
        for p in ("mild", "deep"):
            select_combo_normalized(preset_cb, p)
            QTest.mouseClick(on_btn, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 5000) is True
            pump(30)
        sf = Path({str(lumen_state)!r})
        assert sf.exists() and json.loads(sf.read_text(encoding="utf-8")).get("level") == "deep"
        off_btn = require_button(lumen, object_names=["lumen_restore_btn", "lumen_off_btn"], text_hints=["restore", "off"], label="lumen_restore_btn")
        QTest.mouseClick(off_btn, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)
        lumen_restored = not sf.exists()

        result = {{
            "ok": True,
            "impl": {{"eliza": eliza_impl, "tetra": tetra_impl, "lumen": lumen_impl}},
            "eliza_preview": eliza_preview,
            "lumen_restored": lumen_restored,
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=135,
        deadline_ms=115000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    pdf_txt = assert_1page_pdf(pdf_path)
    assert "dexamethasone" in pdf_txt.lower()
    assert data["eliza_preview"] is True
    assert data["lumen_restored"] is True
    assert_valid_png(mri_png)
    assert mri_md.exists(), f"Missing T4.04 MRI Markdown: {mri_md}"
    mri_md_txt = mri_md.read_text(encoding="utf-8")
    assert_no_em_dash(mri_md_txt, context="T4.04 MRI MD")
    assert "edema" in mri_md_txt.lower() or "mass effect" in mri_md_txt.lower()
    assert_desktop_unchanged(before)


@pytest.mark.tier4
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_gui_t4_05_variant_homology_and_trial_brief_triage_workflow(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    sage_cache = _seed_biobert_cache(tmp_path / "t4_05_sage_cache")
    sage_json = tmp_path / "t4_05_sage.json"
    tosi_md = tmp_path / "t4_05_tosi.md"
    gemma_json = tmp_path / "t4_05_gemma.json"
    gemma_md = tmp_path / "t4_05_gemma.md"
    gemma_pdf = tmp_path / "t4_05_gemma.pdf"

    proc, data = _run_qt_driver(
        f"""
        # 1. Sage (-1,1) cached UniProt/ClinVar homology gate
        sage = click_nav_tab(win, "sage")
        sage_impl = tab_is_implemented(sage)
        assert sage_impl is True, "Sage Tab 3 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["sage_genes_input"], ["gene"], "IDH1", "sage_genes_input"),
            (["sage_cache_input"], ["cache"], {str(sage_cache)!r}, "sage_cache_input"),
            (["sage_out_json_input"], ["json"], {str(sage_json)!r}, "sage_out_json_input"),
        ):
            w = require_widget(sage, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(sage, object_names=["sage_run_btn"], text_hints=["run", "benchmark", "screen"], label="sage_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 20000) is True
        pump(50)
        jb = require_button(sage, object_names=["sage_export_json_btn"], text_hints=["export json"], label="sage_export_json_btn")
        QTest.mouseClick(jb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 2. Tosi (1,-1) subtype/region filter brief
        tosi = click_nav_tab(win, "tosi")
        tosi_impl = tab_is_implemented(tosi)
        assert tosi_impl is True, "Tosi Tab 4 is still PlaceholderSisterTab"
        sub_cb = require_widget(tosi, (QComboBox, QLineEdit), object_names=["tosi_subtype_input"], hints=["subtype"], label="tosi_subtype_input")
        select_combo_normalized(sub_cb, "idh_glioma")
        for names, hints, val, lbl in (
            (["tosi_state_input"], ["state"], "MO", "tosi_state_input"),
            (["tosi_data_dir_input"], ["data dir", "dossier"], {str(DOSSIER_DIR)!r}, "tosi_data_dir_input"),
            (["tosi_out_md_input"], ["markdown", "md"], {str(tosi_md)!r}, "tosi_out_md_input"),
        ):
            w = require_widget(tosi, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        nolive = require_widget(tosi, (QCheckBox,), object_names=["tosi_no_live_fallback"], hints=["no live", "offline"], label="tosi_no_live_fallback")
        nolive.setChecked(True)
        rb = require_button(tosi, object_names=["tosi_run_btn"], text_hints=["filter", "run"], label="tosi_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(50)
        mb = require_button(tosi, object_names=["tosi_export_md_btn"], text_hints=["export markdown", "brief"], label="tosi_export_md_btn")
        QTest.mouseClick(mb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 5000) is True
        pump(40)

        # 3. Gemma (0,-1) cached trials JSON/MD/PDF export
        gemma = click_nav_tab(win, "gemma")
        gemma_impl = tab_is_implemented(gemma)
        assert gemma_impl is True, "Gemma Tab 1 is still PlaceholderSisterTab"
        for names, hints, val, lbl in (
            (["gemma_tumor_input"], ["tumor", "condition"], "glioma", "gemma_tumor_input"),
            (["gemma_cache_input"], ["cache"], {str(DOSSIER_DIR / "clinical_trials_live.json")!r}, "gemma_cache_input"),
            (["gemma_out_json_input"], ["json"], {str(gemma_json)!r}, "gemma_out_json_input"),
            (["gemma_out_md_input"], ["markdown", "md"], {str(gemma_md)!r}, "gemma_out_md_input"),
            (["gemma_out_pdf_input"], ["pdf"], {str(gemma_pdf)!r}, "gemma_out_pdf_input"),
        ):
            w = require_widget(gemma, (QLineEdit,), object_names=names, hints=hints, label=lbl)
            w.setText(val)
        rb = require_button(gemma, object_names=["gemma_run_btn"], text_hints=["search", "run"], label="gemma_run_btn")
        QTest.mouseClick(rb, Qt.MouseButton.LeftButton)
        assert wait_workers_idle(win, 15000) is True
        pump(50)
        for bn, bh, lbl in (
            (["gemma_export_json_btn"], ["export json"], "gemma_export_json_btn"),
            (["gemma_export_md_btn"], ["export markdown"], "gemma_export_md_btn"),
            (["gemma_export_pdf_btn"], ["export pdf"], "gemma_export_pdf_btn"),
        ):
            b = require_button(gemma, object_names=bn, text_hints=bh, label=lbl)
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            assert wait_workers_idle(win, 15000) is True
            pump(40)

        result = {{
            "ok": True,
            "impl": {{"sage": sage_impl, "tosi": tosi_impl, "gemma": gemma_impl}},
        }}
        """,
        cli_args=("--dry-run-shield",),
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=135,
        deadline_ms=115000,
    )
    assert proc.returncode == 0, proc.stderr
    assert data["ok"] is True
    assert_envelope(parse_json_output(proc, out_json=sage_json))
    assert tosi_md.exists(), f"Missing T4.05 Tosi MD: {tosi_md}"
    tosi_txt = tosi_md.read_text(encoding="utf-8")
    assert_no_em_dash(tosi_txt, context="T4.05 Tosi MD")
    assert_no_pii(tosi_txt)
    assert_no_sentience(tosi_txt, context="T4.05 Tosi MD")
    assert_envelope(parse_json_output(proc, out_json=gemma_json))
    assert gemma_md.exists(), f"Missing T4.05 Gemma MD: {gemma_md}"
    gemma_txt = gemma_md.read_text(encoding="utf-8")
    assert_no_em_dash(gemma_txt, context="T4.05 Gemma MD")
    assert_no_sentience(gemma_txt, context="T4.05 Gemma MD")
    assert_no_pii(assert_1page_pdf(gemma_pdf), allow_public_trial_contacts=True)
    assert_desktop_unchanged(before)
