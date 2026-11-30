"""Tests for Milestone M4: Visual Plates (F12), PowerPoint Deck (F13), and R4 Compliance (F14)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageStat
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parents[3]
for _p in (ROOT / "guiai-lab", ROOT / "components" / "Zoe-Autonomy" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.presentation.ledger import find_hygiene_violations

EXP_DIR = ROOT / "evidence" / "kloster-cryptanalysis-expansion"
FIG_DIR = EXP_DIR / "figures"
SLIDES_DIR = EXP_DIR / "slide_renders"
PPTX_PATH = ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx"
ORBIT_SUMS = ROOT / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
PRES_SUMS = ROOT / "research" / "presentations" / "SHA256SUMS.presentations"

EXPECTED_FIGURES = (
    "fig1_unified_solver_taxonomy.png",
    "fig2_round_cliff_impossibility.png",
    "fig3_experimental_cipher_architecture.png",
    "fig4_impossibility_boundaries_pq.png",
    "fig5_observatory_benchmark_matrix.png",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _verify_sha256sums(sums_path: Path, base_dir: Path) -> tuple[int, list[str]]:
    bad: list[str] = []
    count = 0
    for raw in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        expected, rel = line.split(None, 1)
        rel_clean = rel.lstrip("*").strip()
        target = base_dir / rel_clean
        count += 1
        if not target.is_file() or _sha256_file(target) != expected.strip():
            bad.append(rel_clean)
    return count, bad


def _extract_pptx_texts(pptx_path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    prs = Presentation(str(pptx_path))
    for s_idx, slide in enumerate(prs.slides, start=1):
        for sh_idx, shape in enumerate(slide.shapes, start=1):
            if getattr(shape, "has_text_frame", False) and shape.text_frame.text:
                entries.append((f"slide_{s_idx}_shape_{sh_idx}", shape.text_frame.text))
            if getattr(shape, "has_table", False):
                for r_i, row in enumerate(shape.table.rows):
                    for c_i, cell in enumerate(row.cells):
                        if cell.text:
                            entries.append((f"slide_{s_idx}_t_{sh_idx}_r{r_i}c{c_i}", cell.text))
        if getattr(slide, "has_notes_slide", False) and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text
            if notes:
                entries.append((f"slide_{s_idx}_notes", notes))
    with zipfile.ZipFile(pptx_path, "r") as zf:
        for name in sorted(zf.namelist()):
            if name.startswith(("ppt/slides/", "ppt/notesSlides/", "docProps/")) and name.endswith(".xml"):
                root = ET.fromstring(zf.read(name).decode("utf-8", errors="replace"))
                xml_txt = "\n".join(t.strip() for t in root.itertext() if t and t.strip())
                if xml_txt:
                    entries.append((f"xml:{name}", xml_txt))
    return entries


def _load_script_module(script_path: Path, mod_name: str) -> object:
    spec = importlib.util.spec_from_file_location(mod_name, script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestCryptanalysisPresentationAndR4(unittest.TestCase):
    """Automated checks for M4 visuals, PowerPoint deck, slide renders, and R4 compliance."""

    def test_five_visual_plates_exist_dark_theme_and_clean_metadata(self) -> None:
        pngs = sorted(FIG_DIR.glob("*.png"))
        self.assertEqual([p.name for p in pngs], sorted(EXPECTED_FIGURES))
        for p in pngs:
            self.assertGreater(p.stat().st_size, 20_000, f"Too small: {p.name}")
            with Image.open(p) as ver:
                ver.verify()
            with Image.open(p) as im:
                w, h = im.size
                self.assertGreaterEqual(w, 1000)
                self.assertGreaterEqual(h, 600)
                stat = ImageStat.Stat(im.convert("RGB"))
                luma = sum(stat.mean) / 3.0
                self.assertLess(luma, 110.0, f"{p.name} not dark theme: luma={luma:.2f}")
                self.assertGreater(max(stat.stddev), 10.0)
                self.assertTrue(all(s > 5.0 for s in stat.stddev))
                for k, v in im.info.items():
                    s_val = v.decode("utf-8", errors="replace") if isinstance(v, bytes) else str(v)
                    self.assertEqual(s_val.count("\u2014"), 0, f"U+2014 in {p.name}[{k}]")
                    self.assertEqual(find_hygiene_violations(s_val, strict_file_scheme=True), [])

    def test_visual_loader_rejects_corrupt_and_missing_json(self) -> None:
        vis_mod = _load_script_module(
            ROOT / "scripts" / "render_cryptanalysis_expansion_visuals.py",
            "_test_vis_loader",
        )
        with tempfile.TemporaryDirectory(prefix="zoe_vis_neg_") as tmp:
            tdir = Path(tmp)
            missing = tdir / "missing.json"
            with self.assertRaises(FileNotFoundError):
                vis_mod._load_verified_json(missing)  # type: ignore[attr-defined]
            corrupt = tdir / "corrupt.json"
            corrupt.write_text("{corrupt_json", encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                vis_mod._load_verified_json(corrupt)  # type: ignore[attr-defined]
            unverified = tdir / "unverified.json"
            unverified.write_text(json.dumps({"all_verified": False}), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                vis_mod._load_verified_json(unverified)  # type: ignore[attr-defined]

    def test_pptx_integrity_embedded_hashes_bounds_and_disjoint_shapes(self) -> None:
        self.assertTrue(PPTX_PATH.is_file())
        self.assertGreater(PPTX_PATH.stat().st_size, 20_000)
        with zipfile.ZipFile(PPTX_PATH, "r") as zf:
            self.assertIsNone(zf.testzip())

        prs = Presentation(str(PPTX_PATH))
        self.assertGreaterEqual(len(prs.slides), 7)
        sw, sh = int(prs.slide_width), int(prs.slide_height)
        embedded_hashes: set[str] = set()

        for s_idx, slide in enumerate(prs.slides, start=1):
            boxes: list[tuple[str, int, int, int, int]] = []
            for sh_idx, shape in enumerate(slide.shapes, start=1):
                left = int(getattr(shape, "left", 0) or 0)
                top = int(getattr(shape, "top", 0) or 0)
                w = int(getattr(shape, "width", 0) or 0)
                h = int(getattr(shape, "height", 0) or 0)
                self.assertGreaterEqual(left, -int(0.05 * sw))
                self.assertGreaterEqual(top, -int(0.05 * sh))
                self.assertLessEqual(left + w, int(1.03 * sw))
                self.assertLessEqual(top + h, int(1.03 * sh))

                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    embedded_hashes.add(hashlib.sha256(shape.image.blob).hexdigest())
                has_txt = bool(getattr(shape, "has_text_frame", False) and shape.text_frame.text.strip())
                if has_txt:
                    low = shape.text_frame.text.lower()
                    self.assertNotIn("click to add title", low)
                    self.assertNotIn("click to add subtitle", low)
                is_bg = w >= int(0.92 * sw) and h >= int(0.92 * sh)
                if (shape.shape_type == MSO_SHAPE_TYPE.PICTURE or has_txt) and not is_bg and w > 0 and h > 0:
                    boxes.append((f"s{sh_idx}", left, top, left + w, top + h))

            for i in range(len(boxes)):
                _, l1, t1, r1, b1 = boxes[i]
                a1 = max(1, (r1 - l1) * (b1 - t1))
                for j in range(i + 1, len(boxes)):
                    _, l2, t2, r2, b2 = boxes[j]
                    a2 = max(1, (r2 - l2) * (b2 - t2))
                    inter = max(0, min(r1, r2) - max(l1, l2)) * max(0, min(b1, b2) - max(t1, t2))
                    self.assertLessEqual(inter / min(a1, a2), 0.35, f"Overlap on slide {s_idx}")

        fig_hashes = {_sha256_file(FIG_DIR / name) for name in EXPECTED_FIGURES}
        self.assertTrue(fig_hashes.issubset(embedded_hashes), "Missing embedded figure SHA-256")

    def test_pptx_content_attribution_disclaimers_and_zero_em_dash(self) -> None:
        entries = _extract_pptx_texts(PPTX_PATH)
        self.assertTrue(entries)
        joined = "\n".join(txt for _, txt in entries)
        self.assertIn("Nicholas Michael Kloster", joined)
        self.assertIn("March 6, 2026", joined)
        self.assertIn("experimental_only=True", joined)
        self.assertIn("production_ready=False", joined)
        self.assertIn("independent_peer_review=False", joined)
        self.assertIn("unbreakable_claim=False", joined)
        for loc, txt in entries:
            self.assertEqual(txt.count("\u2014"), 0, f"Em dash U+2014 in {loc}")
            self.assertEqual(find_hygiene_violations(txt, strict_file_scheme=True), [], f"Hygiene leak in {loc}")

    def test_slide_renders_match_deck_count_and_stats(self) -> None:
        prs = Presentation(str(PPTX_PATH))
        renders = sorted(SLIDES_DIR.glob("slide_*.png"))
        self.assertEqual(len(renders), len(prs.slides))
        self.assertTrue((SLIDES_DIR / "slide_01.png").is_file())
        for rp in renders:
            with Image.open(rp) as im:
                w, h = im.size
                self.assertGreaterEqual(w, 800)
                self.assertGreaterEqual(h, 450)
                self.assertTrue(1.25 <= (w / h) <= 1.85)
                stat = ImageStat.Stat(im.convert("RGB"))
                self.assertGreater(max(stat.stddev), 10.0)

    def test_repository_r4_compliance_seals_and_complexity(self) -> None:
        orbit_n, orbit_bad = _verify_sha256sums(ORBIT_SUMS, ROOT)
        pres_n, pres_bad = _verify_sha256sums(PRES_SUMS, PRES_SUMS.parent)
        self.assertEqual(orbit_n, 47)
        self.assertEqual(orbit_bad, [])
        self.assertEqual(pres_n, 159)
        self.assertEqual(pres_bad, [])

        m4_py = (
            ROOT / "scripts" / "render_cryptanalysis_expansion_visuals.py",
            ROOT / "scripts" / "build_cryptanalysis_deck.py",
            ROOT / "components" / "Zoe-Autonomy" / "tests" / "test_cryptanalysis_presentation_and_r4.py",
        )
        for fp in m4_py:
            src = fp.read_text(encoding="utf-8")
            el = analyze_python_source(src, fp.name)
            self.assertLess(el["max_cc"], 50, f"High CC in {fp.name}: {el}")
            self.assertGreaterEqual(el["mi_score"], 40.0, f"Low MI in {fp.name}: {el}")
            self.assertEqual(src.count("\u2014"), 0, f"U+2014 in {fp.name}")
            self.assertEqual(find_hygiene_violations(src, strict_file_scheme=True), [], f"Hygiene leak in {fp.name}")

        for jp in sorted(EXP_DIR.glob("*.json")):
            raw = jp.read_text(encoding="utf-8")
            self.assertEqual(raw.count("\u2014"), 0, f"U+2014 in {jp.name}")
            self.assertEqual(find_hygiene_violations(raw, strict_file_scheme=True), [], f"Hygiene leak in {jp.name}")
            c = json.loads(raw)["constitution"]
            self.assertEqual(c["external_actions"], 0)
            self.assertEqual(c["cloud_tokens_used"], 0)
            self.assertIs(c["sentience_claimed"], False)
            self.assertIs(c["offline_and_100pct_legal"], True)


if __name__ == "__main__":
    unittest.main()
