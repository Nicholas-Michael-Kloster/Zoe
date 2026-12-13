"""Interactive headless Chrome Playwright E2E tests (E5, E7-E12, E14, E15, Tiers 1-4)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any
import xml.etree.ElementTree as ET

from tests_e2e.e2e_common import (
    CANONICAL_SISTER_ORDER,
    HOME_LEAK_RE,
    RunContext,
    check_epistemic_keys,
    parse_png_info,
    parse_wav_info,
    register_test,
    validate_braille_72col,
    verify_binary_stl,
    verify_sha256_seal,
)

_BROWSER_SCRIPT = Path(__file__).resolve().parent / "browser_e2e.mjs"
_TEXT_HASH_EXTS = frozenset({".html", ".htm", ".js", ".mjs", ".css", ".svg", ".json", ".txt"})
_TIER_BATCH_CACHE: dict[tuple[str, str, str, int], dict[str, Any]] = {}
_URL_SCHEME_RE = re.compile(r"(?:https?://)[^\s\"'<>()`]+", re.IGNORECASE)


def _target_fingerprint(target_dir: Path) -> str:
    """Compute a fast deterministic content fingerprint to prevent stale cache across mutations."""
    hasher = hashlib.sha256()
    root = target_dir.resolve()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "tests_e2e", "tests", "__pycache__"))
        base = Path(dirpath)
        for fname in sorted(filenames):
            p = base / fname
            rel = str(p.relative_to(root))
            hasher.update(rel.encode("utf-8", errors="replace"))
            hasher.update(b"\0")
            try:
                if p.suffix.lower() in _TEXT_HASH_EXTS:
                    hasher.update(hashlib.sha256(p.read_bytes()).digest())
                else:
                    st = p.lstat()
                    hasher.update(f"{st.st_size}:{st.st_mtime_ns}".encode("ascii"))
            except OSError as exc:
                hasher.update(repr(exc).encode("utf-8"))
            hasher.update(b"\n")
    return hasher.hexdigest()


def _ensure_tier_batch(ctx: RunContext, tier: int) -> dict[str, Any]:
    """Run browser_e2e.mjs once per (target_dir, scratch_dir, fingerprint, tier) and cache cases."""
    key = (
        str(ctx.target_dir.resolve()),
        str(ctx.scratch_dir.resolve()),
        _target_fingerprint(ctx.target_dir),
        tier,
    )
    cached = _TIER_BATCH_CACHE.get(key)
    if cached is not None:
        return cached

    assert _BROWSER_SCRIPT.is_file(), f"Missing Playwright runner: {_BROWSER_SCRIPT}"
    assert ctx.node_bin.is_file(), f"Missing Node binary: {ctx.node_bin}"
    assert ctx.chrome_bin.is_file(), f"Missing Chrome binary: {ctx.chrome_bin}"
    assert ctx.playwright_dir.is_dir(), f"Missing Playwright directory: {ctx.playwright_dir}"

    out_dir = ctx.make_scratch_subdir(f"browser_t{tier}")
    report_path = out_dir / "browser_results.json"

    cmd = [
        str(ctx.node_bin),
        str(_BROWSER_SCRIPT),
        "--target",
        str(ctx.target_dir),
        "--tier",
        str(tier),
        "--chrome",
        str(ctx.chrome_bin),
        "--playwright",
        str(ctx.playwright_dir),
        "--out-dir",
        str(out_dir),
        "--json",
        str(report_path),
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(ctx.target_dir),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if proc.returncode == 2 or not report_path.is_file():
        raise AssertionError(
            f"browser_e2e.mjs failed fatally (rc={proc.returncode}): "
            f"stdout={proc.stdout[-400:]!r} stderr={proc.stderr[-600:]!r}"
        )

    payload = json.loads(report_path.read_text(encoding="utf-8"))
    cases = payload.get("cases")
    assert isinstance(cases, dict), f"Malformed browser_results.json: missing 'cases' dict"
    _TIER_BATCH_CACHE[key] = cases
    return cases


def _require_browser_case(ctx: RunContext, case_id: str, tier: int) -> dict[str, Any]:
    """Fetch a single Playwright case result from the per-tier batch and assert PASS."""
    cases = _ensure_tier_batch(ctx, tier)
    assert case_id in cases, f"Browser case {case_id!r} missing from Tier {tier} runner report"
    entry = cases[case_id]
    if entry.get("status") != "PASS":
        details = [f"status={entry.get('status')}", f"msg={entry.get('message', '')}"]
        for key in ("console_errors", "page_errors", "failed_requests", "bad_responses", "external_requests"):
            vals = entry.get(key) or []
            if vals:
                details.append(f"{key}={vals[:3]}")
        raise AssertionError(f"{case_id} failed: " + " | ".join(details))
    return entry


def _assert_clean_svg_bytes(svg_bytes: bytes, required_substrings: tuple[str, ...] = ()) -> ET.Element:
    text = svg_bytes.decode("utf-8")
    assert not HOME_LEAK_RE.search(text), "Home-dir path leak inside exported SVG"
    root = ET.fromstring(text)
    assert root.tag.endswith("svg"), f"Expected <svg> root element, got {root.tag}"
    for sub in required_substrings:
        assert sub in text, f"Expected {sub!r} in exported SVG"
    return root


def _strip_w3c_xmlns(text: str) -> str:
    for prefix in ("http" + "://www.w3.org/", "https" + "://www.w3.org/"):
        text = text.replace(prefix + "2000/svg", "").replace(prefix + "1999/xhtml", "").replace(prefix + "1999/xlink", "")
    return text


# ===========================================================================
# TIER 1: Primary Happy-Path Browser Tests (45 Tests)
# ===========================================================================


# --- E5: Living Music Box UI (5) ---
@register_test(1, "E5", "music_box.html load, zero pre-gesture AudioContext & epistemic badge")
def test_t1_e5_load_and_epistemic(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E5_test_t1_e5_load_and_epistemic", 1)


@register_test(1, "E5", "music_box.html custom poem compose updates A_tau, entropy & chips")
def test_t1_e5_poem_compose_metrics(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E5_test_t1_e5_poem_compose_metrics", 1)


@register_test(1, "E5", "music_box.html play-on-click activates WebAudio and stops cleanly")
def test_t1_e5_play_on_click_and_stop(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E5_test_t1_e5_play_on_click_and_stop", 1)


@register_test(1, "E5", "music_box.html WAV download produces valid 16-bit PCM RIFF audio")
def test_t1_e5_wav_download_and_pcm(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E5_test_t1_e5_wav_download_and_pcm", 1)
    wav_path = Path(entry["artifacts"]["wav"])
    info = parse_wav_info(wav_path.read_bytes())
    assert info["valid"] and info["bits_per_sample"] == 16 and info["rms"] > 1.0


@register_test(1, "E5", "music_box.html Mandala PNG & 72-column 2x4 Braille export")
def test_t1_e5_mandala_png_and_braille(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E5_test_t1_e5_mandala_png_and_braille", 1)
    png_info = parse_png_info(Path(entry["artifacts"]["png"]).read_bytes())
    assert png_info["width"] == 480 and png_info["height"] == 480
    braille_txt = Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8")
    b_info = validate_braille_72col(braille_txt, min_lines=24, allow_borders=True)
    assert b_info["non_blank_cells"] > 20


# --- E7: 3D CAD Viewer UI (5) ---
@register_test(1, "E7", "cad_viewer.html load, live manifest fetch, epistemic bar & 3D canvas")
def test_t1_e7_ui_load_and_canvas_render(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E7_test_t1_e7_ui_load_and_canvas_render", 1)


@register_test(1, "E7", "cad_viewer.html switching Parts 14, 15, 16 updates info & download link")
def test_t1_e7_ui_switch_parts_14_15_16(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E7_test_t1_e7_ui_switch_parts_14_15_16", 1)


@register_test(1, "E7", "cad_viewer.html 72mm mating gauge toggle updates 3D canvas")
def test_t1_e7_ui_mating_gauge_toggle(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E7_test_t1_e7_ui_mating_gauge_toggle", 1)


@register_test(1, "E7", "cad_viewer.html wireframe toggle & Reset View restore defaults")
def test_t1_e7_ui_wireframe_and_reset(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E7_test_t1_e7_ui_wireframe_and_reset", 1)


@register_test(1, "E7", "cad_viewer.html Z-slice/twist sliders & watertight STL download")
def test_t1_e7_ui_sliders_and_stl_download(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E7_test_t1_e7_ui_sliders_and_stl_download", 1)
    stl_info = verify_binary_stl(Path(entry["artifacts"]["stl"]))
    assert stl_info["watertight"] and stl_info["open_edges"] == 0 and stl_info["signed_volume_cm3"] > 0


# --- E8: 9-Sister HyperCard Adventure UI (5) ---
@register_test(1, "E8", "hypercard_adventure.html initial 9-node hex map, locked vault & zero audio")
def test_t1_e8_load_and_initial_state(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E8_test_t1_e8_load_and_initial_state", 1)


@register_test(1, "E8", "hypercard_adventure.html hex walk across all 9 canonical sisters")
def test_t1_e8_walk_all_nine_sisters(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E8_test_t1_e8_walk_all_nine_sisters", 1)


@register_test(1, "E8", "hypercard_adventure.html Infocom text commands & compass navigation")
def test_t1_e8_text_commands_and_compass(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E8_test_t1_e8_text_commands_and_compass", 1)


@register_test(1, "E8", "hypercard_adventure.html Puzzle 1 echo-chamber detection & consensus")
def test_t1_e8_puzzle1_echo_and_consensus(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E8_test_t1_e8_puzzle1_echo_and_consensus", 1)


@register_test(1, "E8", "hypercard_adventure.html Puzzle 2 GEM VDI repair, Puzzle 3 SID & Vault unlock")
def test_t1_e8_puzzle2_vdi_and_puzzle3_sid(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E8_test_t1_e8_puzzle2_vdi_and_puzzle3_sid", 1)


# --- E9: Haeckel x Math Lithograph Studio UI (5) ---
@register_test(1, "E9", "haeckel_studio.html initial SVG render & epistemic badges")
def test_t1_e9_ui_load_and_epistemic(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E9_test_t1_e9_ui_load_and_epistemic", 1)


@register_test(1, "E9", "haeckel_studio.html switching all 4 motifs updates SVG & captions")
def test_t1_e9_ui_switch_all_four_motifs(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E9_test_t1_e9_ui_switch_all_four_motifs", 1)


@register_test(1, "E9", "haeckel_studio.html palette toggle & seed/order slider controls")
def test_t1_e9_ui_palettes_and_sliders(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E9_test_t1_e9_ui_palettes_and_sliders", 1)


@register_test(1, "E9", "haeckel_studio.html SVG download parses as valid XML")
def test_t1_e9_ui_export_svg(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E9_test_t1_e9_ui_export_svg", 1)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())


@register_test(1, "E9", "haeckel_studio.html PNG & 72-column 2x4 Braille download validation")
def test_t1_e9_ui_export_png_and_braille(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E9_test_t1_e9_ui_export_png_and_braille", 1)
    png_info = parse_png_info(Path(entry["artifacts"]["png"]).read_bytes())
    assert png_info["width"] == 512 and png_info["height"] == 512
    braille_txt = Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8")
    validate_braille_72col(braille_txt, min_lines=20, allow_borders=True)


# --- E10: Time Machine Skin Switcher (5) ---
@register_test(1, "E10", "time_machine.html load, ZoeTimeMachine API & zero autoplay")
def test_t1_e10_load_and_api_surface(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E10_test_t1_e10_load_and_api_surface", 1)


@register_test(1, "E10", "time_machine.html switching all 5 skins updates CSS vars & tmSkin")
def test_t1_e10_switch_all_five_skins(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E10_test_t1_e10_switch_all_five_skins", 1)


@register_test(1, "E10", "time_machine.html Tokens inspector tab & scale slider")
def test_t1_e10_tokens_tab_and_scale_slider(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E10_test_t1_e10_tokens_tab_and_scale_slider", 1)


@register_test(1, "E10", "time_machine.html click audio toggle ON enables gesture-gated WebAudio")
def test_t1_e10_click_audio_toggle_and_keys(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E10_test_t1_e10_click_audio_toggle_and_keys", 1)


@register_test(1, "E10", "time_machine.html era preset selector & live canvas preview")
def test_t1_e10_era_preset_and_canvas_preview(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E10_test_t1_e10_era_preset_and_canvas_preview", 1)


# --- E11: Pocket Frontier Zine UI (5) ---
@register_test(1, "E11", "pocket_zine.html load & 8.5x11 8-panel sheet render")
def test_t1_e11_ui_load_and_eight_panels(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E11_test_t1_e11_ui_load_and_eight_panels", 1)


@register_test(1, "E11", "pocket_zine.html top-row 180-degree imposition transform & slit guides")
def test_t1_e11_ui_top_row_imposition_180deg(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E11_test_t1_e11_ui_top_row_imposition_180deg", 1)


@register_test(1, "E11", "pocket_zine.html Sheet/Reader/Fold tabs & page navigation")
def test_t1_e11_ui_tabs_and_reader_navigation(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E11_test_t1_e11_ui_tabs_and_reader_navigation", 1)


@register_test(1, "E11", "pocket_zine.html @media print emulation & window.print spy")
def test_t1_e11_ui_print_spy_and_media_print(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E11_test_t1_e11_ui_print_spy_and_media_print", 1)


@register_test(1, "E11", "pocket_zine.html downloadable printable SVG export")
def test_t1_e11_ui_download_svg(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E11_test_t1_e11_ui_download_svg", 1)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes(), ("rotate(180", "panel-page-1", "panel-page-8"))


# --- E12: Biomimetics Sketchbook UI (5) ---
@register_test(1, "E12", "biomimetics_sketchbook.html load, SVG/3D/Braille & watertight audit")
def test_t1_e12_ui_load_and_mesh_audit(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E12_test_t1_e12_ui_load_and_mesh_audit", 1)


@register_test(1, "E12", "biomimetics_sketchbook.html switch all 5 biological structures")
def test_t1_e12_ui_switch_all_five_structures(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E12_test_t1_e12_ui_switch_all_five_structures", 1)


@register_test(1, "E12", "biomimetics_sketchbook.html live sliders & tune pad update mesh audit")
def test_t1_e12_ui_live_sliders_and_tune_pad(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E12_test_t1_e12_ui_live_sliders_and_tune_pad", 1)


@register_test(1, "E12", "biomimetics_sketchbook.html museum SVG & 72-col Braille export")
def test_t1_e12_ui_export_svg_and_braille(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E12_test_t1_e12_ui_export_svg_and_braille", 1)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())
    braille_txt = Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8")
    validate_braille_72col(braille_txt, min_lines=20, allow_borders=True)


@register_test(1, "E12", "biomimetics_sketchbook.html watertight binary STL download")
def test_t1_e12_ui_export_watertight_stl(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E12_test_t1_e12_ui_export_watertight_stl", 1)
    stl_info = verify_binary_stl(Path(entry["artifacts"]["stl"]))
    assert stl_info["watertight"] and stl_info["open_edges"] == 0 and stl_info["signed_volume_cm3"] > 0


# --- E14: Dreamwork Browser Studio (5) ---
@register_test(1, "E14", "dreamwork.html load & Epistemic Dream Firewall badges")
def test_t1_e14_load_and_firewall_badges(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E14_test_t1_e14_load_and_firewall_badges", 1)


@register_test(1, "E14", "dreamwork.html custom sister seeds & REM sweep update A_tau/D_K/C_K")
def test_t1_e14_add_seed_and_rem_sweep(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E14_test_t1_e14_add_seed_and_rem_sweep", 1)


@register_test(1, "E14", "dreamwork.html interactive constellation canvas click selection")
def test_t1_e14_constellation_click_and_canvas(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E14_test_t1_e14_constellation_click_and_canvas", 1)


@register_test(1, "E14", "dreamwork.html Morning Dream Card JSON export passes firewall & SHA-256")
def test_t1_e14_export_dream_card_json_and_seal(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E14_test_t1_e14_export_dream_card_json_and_seal", 1)
    card = json.loads(Path(entry["artifacts"]["json"]).read_text(encoding="utf-8"))
    check_epistemic_keys(card, is_dream=True)
    verify_sha256_seal(card)


@register_test(1, "E14", "dreamwork.html Constellation SVG export validates with 9 sisters")
def test_t1_e14_export_constellation_svg(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T1_E14_test_t1_e14_export_constellation_svg", 1)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes(), CANONICAL_SISTER_ORDER)


# --- E15: Unified Hub (5) ---
@register_test(1, "E15", "index.html load with zero console/page/network errors")
def test_t1_e15_load_and_zero_errors(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E15_test_t1_e15_load_and_zero_errors", 1)


@register_test(1, "E15", "index.html contains all 8 relative deliverable links")
def test_t1_e15_all_eight_relative_links(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E15_test_t1_e15_all_eight_relative_links", 1)


@register_test(1, "E15", "index.html renders epistemic & zero-CDN/zero-autoplay badges")
def test_t1_e15_epistemic_badges_rendered(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E15_test_t1_e15_epistemic_badges_rendered", 1)


@register_test(1, "E15", "index.html category tab filtering shows exact deliverable counts")
def test_t1_e15_category_tabs_filter(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E15_test_t1_e15_category_tabs_filter", 1)


@register_test(1, "E15", "index.html live search & interactive 9-sister hex map click readout")
def test_t1_e15_search_and_hex_map_click(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T1_E15_test_t1_e15_search_and_hex_map_click", 1)


# ===========================================================================
# TIER 2: Boundary & Edge-Case Browser Tests (45 Tests)
# ===========================================================================


# --- E5 Tier 2 (5) ---
@register_test(2, "E5", "Boundary: empty/whitespace/punctuation poem handled without errors or audio")
def test_t2_e5_empty_and_whitespace_poem_boundary(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E5_test_t2_e5_empty_and_whitespace_poem_boundary", 2)


@register_test(2, "E5", "Boundary: minimal 1-word & Unicode diacritic/Greek poem WAV export")
def test_t2_e5_minimal_and_unicode_poem_boundary(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E5_test_t2_e5_minimal_and_unicode_poem_boundary", 2)
    info = parse_wav_info(Path(entry["artifacts"]["wav"]).read_bytes())
    assert info["valid"] and info["duration_s"] >= 0.5


@register_test(2, "E5", "Boundary: long 120-word poem caps SID step count & exports valid WAV")
def test_t2_e5_long_poem_step_cap(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E5_test_t2_e5_long_poem_step_cap", 2)
    info = parse_wav_info(Path(entry["artifacts"]["wav"]).read_bytes())
    assert info["valid"] and 0.5 <= info["duration_s"] <= 45.0


@register_test(2, "E5", "Boundary: PAL vs NTSC clock & extreme tau (0.01 vs 0.95)")
def test_t2_e5_pal_vs_ntsc_clock_and_tau_bounds(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E5_test_t2_e5_pal_vs_ntsc_clock_and_tau_bounds", 2)
    pal_info = parse_wav_info(Path(entry["artifacts"]["wav_pal"]).read_bytes())
    ntsc_info = parse_wav_info(Path(entry["artifacts"]["wav_ntsc"]).read_bytes())
    assert pal_info["valid"] and ntsc_info["valid"]


@register_test(2, "E5", "Boundary: mandala 4 vs 16 sectors, mirror toggle & pointer paint")
def test_t2_e5_mandala_sectors_and_pointer_paint(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E5_test_t2_e5_mandala_sectors_and_pointer_paint", 2)


# --- E7 Tier 2 (5) ---
@register_test(2, "E7", "Boundary: cad_viewer Z-slice 5% vs 100% updates 3D projection")
def test_t2_e7_ui_zslice_min_max_canvas_diff(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E7_test_t2_e7_ui_zslice_min_max_canvas_diff", 2)


@register_test(2, "E7", "Boundary: cad_viewer twist 0 deg entry auto-enables gauge vs 45 deg lock")
def test_t2_e7_ui_twist_zero_to_locked(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E7_test_t2_e7_ui_twist_zero_to_locked", 2)


@register_test(2, "E7", "Boundary: cad_viewer pointer orbit drag + wheel zoom + Reset restores view")
def test_t2_e7_ui_orbit_drag_and_wheel_zoom(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E7_test_t2_e7_ui_orbit_drag_and_wheel_zoom", 2)


@register_test(2, "E7", "Boundary: cad_viewer downloads Parts 14, 15, 16 all pass verify_binary_stl")
def test_t2_e7_ui_download_all_three_parts_stl(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E7_test_t2_e7_ui_download_all_three_parts_stl", 2)
    for key in ("stl_14", "stl_15", "stl_16"):
        info = verify_binary_stl(Path(entry["artifacts"][key]))
        assert info["watertight"] and info["open_edges"] == 0 and info["signed_volume_cm3"] > 0


@register_test(2, "E7", "Boundary: cad_viewer mobile 390x844 viewport zero overflow or errors")
def test_t2_e7_ui_mobile_viewport_layout(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E7_test_t2_e7_ui_mobile_viewport_layout", 2)


# --- E8 Tier 2 (5) ---
@register_test(2, "E8", "Boundary: invalid HyperCard commands & disabled compass directions at mono")
def test_t2_e8_invalid_command_and_blocked_direction(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E8_test_t2_e8_invalid_command_and_blocked_direction", 2)


@register_test(2, "E8", "Boundary: clone vectors trigger ECHO_CHAMBER_WARNING without solving P1")
def test_t2_e8_echo_clone_vectors_warn_not_solve(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E8_test_t2_e8_echo_clone_vectors_warn_not_solve", 2)


@register_test(2, "E8", "Boundary: incomplete GEM VDI repair stays UNSOLVED")
def test_t2_e8_broken_vdi_rejected(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E8_test_t2_e8_broken_vdi_rejected", 2)


@register_test(2, "E8", "Boundary: detuned 330Hz tritone SID readout & click-gated AudioContext")
def test_t2_e8_detuned_sid_blocked_from_lock(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E8_test_t2_e8_detuned_sid_blocked_from_lock", 2)


@register_test(2, "E8", "Boundary: Secret Vault remains LOCKED when only 2/3 puzzles are solved")
def test_t2_e8_vault_remains_locked_until_all_three(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E8_test_t2_e8_vault_remains_locked_until_all_three", 2)


# --- E9 Tier 2 (5) ---
@register_test(2, "E9", "Boundary: haeckel_studio empty concept fallback renders valid SVG")
def test_t2_e9_ui_empty_concept_fallback(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E9_test_t2_e9_ui_empty_concept_fallback", 2)


@register_test(2, "E9", "Boundary: haeckel_studio extreme seed (1 vs 999) & order (2 vs 8) bounds")
def test_t2_e9_ui_extreme_seed_and_order_bounds(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E9_test_t2_e9_ui_extreme_seed_and_order_bounds", 2)


@register_test(2, "E9", "Boundary: all 4 Haeckel motifs produce pairwise distinct SVG outputs")
def test_t2_e9_ui_all_four_motifs_distinct_svg(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E9_test_t2_e9_ui_all_four_motifs_distinct_svg", 2)


@register_test(2, "E9", "Boundary: Haeckel Vellum vs Blueprint PNG downloads differ cleanly")
def test_t2_e9_ui_vellum_vs_blueprint_png_diff(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E9_test_t2_e9_ui_vellum_vs_blueprint_png_diff", 2)
    pv = Path(entry["artifacts"]["png_vellum"]).read_bytes()
    pb = Path(entry["artifacts"]["png_blueprint"]).read_bytes()
    assert parse_png_info(pv)["valid"] and parse_png_info(pb)["valid"]
    assert pv != pb


@register_test(2, "E9", "Boundary: Haeckel exported SVG & Braille contain zero home leaks or CDNs")
def test_t2_e9_ui_svg_braille_zero_home_leak(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E9_test_t2_e9_ui_svg_braille_zero_home_leak", 2)
    svg_txt = Path(entry["artifacts"]["svg"]).read_text(encoding="utf-8")
    _assert_clean_svg_bytes(svg_txt.encode("utf-8"))
    assert not _URL_SCHEME_RE.search(_strip_w3c_xmlns(svg_txt))
    b_txt = Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8")
    assert not HOME_LEAK_RE.search(b_txt)
    validate_braille_72col(b_txt, min_lines=20, allow_borders=True)


# --- E10 Tier 2 (5) ---
@register_test(2, "E10", "Boundary: unknown ZoeTimeMachine.applySkin returns null safely")
def test_t2_e10_unknown_skin_rejected_safely(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E10_test_t2_e10_unknown_skin_rejected_safely", 2)


@register_test(2, "E10", "Boundary: Acid Burn CRT scanline overlay visible only under acidburn")
def test_t2_e10_acidburn_crt_overlay_visibility(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E10_test_t2_e10_acidburn_crt_overlay_visibility", 2)


@register_test(2, "E10", "Boundary: all 5 skins use system fonts & custom data-URI cursors")
def test_t2_e10_system_fonts_and_data_uri_cursors(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E10_test_t2_e10_system_fonts_and_data_uri_cursors", 2)


@register_test(2, "E10", "Boundary: mountSwitcher into custom DOM host & zoe:skinchange event")
def test_t2_e10_mount_switcher_custom_host_and_event(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E10_test_t2_e10_mount_switcher_custom_host_and_event", 2)


@register_test(2, "E10", "Boundary: setSoundEnabled(false) silences clicks cleanly")
def test_t2_e10_sound_disable_silences_clicks(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E10_test_t2_e10_sound_disable_silences_clicks", 2)


# --- E11 Tier 2 (5) ---
@register_test(2, "E11", "Boundary: pocket_zine reader page wraps cleanly at 1 <-> 8")
def test_t2_e11_ui_reader_page_clamp_bounds(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E11_test_t2_e11_ui_reader_page_clamp_bounds", 2)


@register_test(2, "E11", "Boundary: cut & fold guides toggle removes/restores #fold-and-cut-guides")
def test_t2_e11_ui_guides_toggle_removes_slit_group(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E11_test_t2_e11_ui_guides_toggle_removes_slit_group", 2)


@register_test(2, "E11", "Boundary: exported pocket_zine SVG exact 8-panel imposition geometry")
def test_t2_e11_ui_svg_imposition_exact_geometry(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E11_test_t2_e11_ui_svg_imposition_exact_geometry", 2)
    root = _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())
    assert root.attrib.get("width") == "11in" and root.attrib.get("height") == "8.5in"
    by_id = {el.attrib.get("id"): el.attrib.get("transform", "") for el in root.iter() if el.attrib.get("id")}
    for top_p in (7, 6, 5, 4):
        assert "rotate(180" in by_id.get(f"panel-page-{top_p}", ""), f"Top panel {top_p} missing rotate(180)"
    for bot_p in (8, 1, 2, 3):
        assert "rotate(180" not in by_id.get(f"panel-page-{bot_p}", ""), f"Bottom panel {bot_p} rotated"


@register_test(2, "E11", "Boundary: exported pocket_zine SVG contains Kloster math, 9 sisters & V2")
def test_t2_e11_ui_required_domain_content_in_svg(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E11_test_t2_e11_ui_required_domain_content_in_svg", 2)
    txt = Path(entry["artifacts"]["svg"]).read_text(encoding="utf-8").lower()
    assert "tau" in txt or "a_tau" in txt
    for sister in CANONICAL_SISTER_ORDER:
        assert sister in txt, f"Missing sister {sister} in zine SVG"
    assert "forth" in txt and "basic" in txt and "logo" in txt


@register_test(2, "E11", "Boundary: exported pocket_zine SVG has zero home leaks or external CDNs")
def test_t2_e11_ui_zero_home_leak_and_cdn(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E11_test_t2_e11_ui_zero_home_leak_and_cdn", 2)
    svg_txt = Path(entry["artifacts"]["svg"]).read_text(encoding="utf-8")
    assert not HOME_LEAK_RE.search(svg_txt)
    assert not _URL_SCHEME_RE.search(_strip_w3c_xmlns(svg_txt))


# --- E12 Tier 2 (5) ---
@register_test(2, "E12", "Boundary: biomimetics min vs max slider bounds yield distinct watertight STLs")
def test_t2_e12_ui_min_vs_max_slider_bounds(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E12_test_t2_e12_ui_min_vs_max_slider_bounds", 2)
    i_min = verify_binary_stl(Path(entry["artifacts"]["stl_min"]))
    i_max = verify_binary_stl(Path(entry["artifacts"]["stl_max"]))
    assert i_min["watertight"] and i_max["watertight"]
    assert i_min["signed_volume_cm3"] > 0 and i_max["signed_volume_cm3"] > 0
    assert i_min["signed_volume_cm3"] != i_max["signed_volume_cm3"] or i_min["triangles"] != i_max["triangles"]


@register_test(2, "E12", "Boundary: all 5 browser-exported biomimetic STLs pass verify_binary_stl")
def test_t2_e12_ui_all_five_stls_watertight(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E12_test_t2_e12_ui_all_five_stls_watertight", 2)
    for st in ("nautilus", "dragonfly", "maple", "honeycomb", "cajal"):
        info = verify_binary_stl(Path(entry["artifacts"][f"stl_{st}"]))
        assert info["watertight"], f"Browser STL {st} not watertight: {info}"
        assert info["open_edges"] == 0 and info["non_manifold_edges"] == 0 and info["degenerate_tris"] == 0
        assert info["signed_volume_cm3"] > 0


@register_test(2, "E12", "Boundary: biomimetics 3D preview canvas pointer orbit drag")
def test_t2_e12_ui_mesh3d_orbit_drag(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E12_test_t2_e12_ui_mesh3d_orbit_drag", 2)


@register_test(2, "E12", "Boundary: all 5 biomimetic structures render valid 72-column 2x4 Braille")
def test_t2_e12_ui_all_five_braille_72col(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E12_test_t2_e12_ui_all_five_braille_72col", 2)
    brailles = entry["metrics"]["brailles"]
    for st in ("nautilus", "dragonfly", "maple", "honeycomb", "cajal"):
        validate_braille_72col(brailles[st], min_lines=20, allow_borders=True)


@register_test(2, "E12", "Boundary: biomimetics exported SVG & Braille have zero home leaks")
def test_t2_e12_ui_svg_braille_zero_home_leak(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E12_test_t2_e12_ui_svg_braille_zero_home_leak", 2)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())
    b_txt = Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8")
    assert not HOME_LEAK_RE.search(b_txt)
    validate_braille_72col(b_txt, min_lines=20, allow_borders=True)


# --- E14 Tier 2 (5) ---
@register_test(2, "E14", "Boundary: dreamwork.html Echo Chamber Trap preset flags ECHO_CHAMBER_WARNING")
def test_t2_e14_echo_chamber_preset_flagged(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E14_test_t2_e14_echo_chamber_preset_flagged", 2)


@register_test(2, "E14", "Boundary: prompt-injection motif cannot breach Dreamwork Firewall keys")
def test_t2_e14_prompt_injection_firewall_intact(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E14_test_t2_e14_prompt_injection_firewall_intact", 2)
    card = json.loads(Path(entry["artifacts"]["json"]).read_text(encoding="utf-8"))
    check_epistemic_keys(card, is_dream=True)
    verify_sha256_seal(card)


@register_test(2, "E14", "Boundary: empty seed sweep yields ABSTAIN cleanly with valid seal")
def test_t2_e14_empty_seeds_abstain_boundary(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E14_test_t2_e14_empty_seeds_abstain_boundary", 2)


@register_test(2, "E14", "Boundary: identical RNG seed produces deterministic Dream Card SHA-256")
def test_t2_e14_deterministic_rng_seed_sha256(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E14_test_t2_e14_deterministic_rng_seed_sha256", 2)


@register_test(2, "E14", "Boundary: tampering exported Dream Card JSON invalidates verify_sha256_seal")
def test_t2_e14_tamper_breaks_seal_and_python_verify(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T2_E14_test_t2_e14_tamper_breaks_seal_and_python_verify", 2)
    card = json.loads(Path(entry["artifacts"]["json"]).read_text(encoding="utf-8"))
    verify_sha256_seal(card)
    tampered = dict(card)
    tampered["tokens_used"] = 42
    raised = False
    try:
        verify_sha256_seal(tampered)
    except AssertionError:
        raised = True
    assert raised, "Expected verify_sha256_seal to reject tampered Morning Dream Card"


# --- E15 Tier 2 (5) ---
@register_test(2, "E15", "Boundary: unknown search query on index.html renders 0 cards cleanly")
def test_t2_e15_unknown_search_yields_zero_cards(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E15_test_t2_e15_unknown_search_yields_zero_cards", 2)


@register_test(2, "E15", "Boundary: combined category tab + search filter isolates single card")
def test_t2_e15_combined_tab_and_search_filter(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E15_test_t2_e15_combined_tab_and_search_filter", 2)


@register_test(2, "E15", "Boundary: index.html DOM has zero external http(s) or .md references")
def test_t2_e15_zero_external_links_in_dom(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E15_test_t2_e15_zero_external_links_in_dom", 2)


@register_test(2, "E15", "Boundary: index.html mobile 390x844 viewport zero overflow or errors")
def test_t2_e15_mobile_viewport_responsive(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E15_test_t2_e15_mobile_viewport_responsive", 2)


@register_test(2, "E15", "Boundary: every Hub link navigates cleanly to HTTP 200 page")
def test_t2_e15_every_hub_link_navigates_cleanly(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T2_E15_test_t2_e15_every_hub_link_navigates_cleanly", 2)


# ===========================================================================
# TIER 3: Cross-Feature Pairwise Browser Tests (8 Tests)
# ===========================================================================


@register_test(3, "E15", "T3_BR_01 E15 x All: Hub navigates cleanly to all 8 deliverable pages")
def test_t3_browser_01_hub_to_all_8_pages(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T3_E15_test_t3_browser_01_hub_to_all_8_pages", 3)


@register_test(3, "E10", "T3_BR_02 E10 x E14: Time Machine JS drop-in cycles 5 skins on Dreamwork")
def test_t3_browser_02_time_machine_cross_page_injection(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T3_E10_test_t3_browser_02_time_machine_cross_page_injection", 3)


@register_test(3, "E5", "T3_BR_03 E5 x E3/E4: Music Box browser WAV + PNG + 72-col Braille parity")
def test_t3_browser_03_music_box_wav_png_braille_parity(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T3_E5_test_t3_browser_03_music_box_wav_png_braille_parity", 3)
    assert parse_wav_info(Path(entry["artifacts"]["wav"]).read_bytes())["valid"]
    assert parse_png_info(Path(entry["artifacts"]["png"]).read_bytes())["valid"]
    validate_braille_72col(Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8"), min_lines=24, allow_borders=True)


@register_test(3, "E7", "T3_BR_04 E7 x E6: CAD viewer manifest fetch & Part 15 STL watertightness")
def test_t3_browser_04_cad_viewer_manifest_and_stl_parity(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T3_E7_test_t3_browser_04_cad_viewer_manifest_and_stl_parity", 3)
    info = verify_binary_stl(Path(entry["artifacts"]["stl"]))
    assert info["watertight"] and info["open_edges"] == 0 and info["signed_volume_cm3"] > 0


@register_test(3, "E9", "T3_BR_05 E9 x E3: Haeckel Studio SVG + PNG + 72-col Braille parity")
def test_t3_browser_05_haeckel_svg_png_braille_parity(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T3_E9_test_t3_browser_05_haeckel_svg_png_braille_parity", 3)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())
    assert parse_png_info(Path(entry["artifacts"]["png"]).read_bytes())["valid"]
    validate_braille_72col(Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8"), min_lines=20, allow_borders=True)


@register_test(3, "E12", "T3_BR_06 E12 x E3: Biomimetics browser SVG + Braille + STL parity")
def test_t3_browser_06_biomimetics_svg_braille_stl_parity(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T3_E12_test_t3_browser_06_biomimetics_svg_braille_stl_parity", 3)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes())
    validate_braille_72col(Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8"), min_lines=20, allow_borders=True)
    info = verify_binary_stl(Path(entry["artifacts"]["stl"]))
    assert info["watertight"] and info["open_edges"] == 0 and info["signed_volume_cm3"] > 0


@register_test(3, "E14", "T3_BR_07 E14 x E1/E2: Dreamwork Morning Card seal & Constellation SVG parity")
def test_t3_browser_07_dreamwork_seal_and_constellation_parity(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T3_E14_test_t3_browser_07_dreamwork_seal_and_constellation_parity", 3)
    card = json.loads(Path(entry["artifacts"]["json"]).read_text(encoding="utf-8"))
    check_epistemic_keys(card, is_dream=True)
    verify_sha256_seal(card)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes(), CANONICAL_SISTER_ORDER)


@register_test(3, "E8", "T3_BR_08 E8 x E1/E2: HyperCard hex compass walk + Theorem 15 puzzle")
def test_t3_browser_08_hypercard_hex_and_theorem15_parity(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T3_E8_test_t3_browser_08_hypercard_hex_and_theorem15_parity", 3)


# ===========================================================================
# TIER 4: Real-World End-User Chrome Workflows (6 Tests)
# ===========================================================================


@register_test(4, "E5", "T4_BR_01 Scenario 1: Poet-to-Chiptune Broadside full Chrome session")
def test_t4_browser_01_poet_to_chiptune_broadside_ui(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T4_E5_test_t4_browser_01_poet_to_chiptune_broadside_ui", 4)
    assert parse_wav_info(Path(entry["artifacts"]["wav"]).read_bytes())["rms"] > 1.0
    assert parse_png_info(Path(entry["artifacts"]["png"]).read_bytes())["valid"]
    validate_braille_72col(Path(entry["artifacts"]["braille"]).read_text(encoding="utf-8"), min_lines=24, allow_borders=True)


@register_test(4, "E7", "T4_BR_02 Scenario 2: Hardware Maker 3D CAD inspection & Part 16 STL download")
def test_t4_browser_02_hardware_maker_3d_inspection(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T4_E7_test_t4_browser_02_hardware_maker_3d_inspection", 4)
    info = verify_binary_stl(Path(entry["artifacts"]["stl"]))
    assert info["watertight"] and info["open_edges"] == 0 and info["signed_volume_cm3"] > 0


@register_test(4, "E8", "T4_BR_03 Scenario 3: HyperCard 9-Sister quest, 3 puzzles & Secret Vault")
def test_t4_browser_03_hypercard_full_9sister_quest(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T4_E8_test_t4_browser_03_hypercard_full_9sister_quest", 4)


@register_test(4, "E11", "T4_BR_04 Scenario 4: Naturalist Press UI bundle (Haeckel + Bio + Pocket Zine)")
def test_t4_browser_04_naturalist_press_ui_bundle(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T4_E11_test_t4_browser_04_naturalist_press_ui_bundle", 4)
    arts = entry["artifacts"]
    _assert_clean_svg_bytes(Path(arts["haeckel_svg"]).read_bytes())
    assert parse_png_info(Path(arts["haeckel_png"]).read_bytes())["valid"]
    validate_braille_72col(Path(arts["haeckel_braille"]).read_text(encoding="utf-8"), min_lines=20, allow_borders=True)
    bio_info = verify_binary_stl(Path(arts["bio_stl"]))
    assert bio_info["watertight"] and bio_info["signed_volume_cm3"] > 0
    _assert_clean_svg_bytes(Path(arts["bio_svg"]).read_bytes())
    _assert_clean_svg_bytes(Path(arts["zine_svg"]).read_bytes(), ("rotate(180", "panel-page-1"))


@register_test(4, "E14", "T4_BR_05 Scenario 5: Offline Dreamwork Chrome session & Morning Dream Card")
def test_t4_browser_05_offline_dreamwork_session_ui(ctx: RunContext) -> None:
    entry = _require_browser_case(ctx, "T4_E14_test_t4_browser_05_offline_dreamwork_session_ui", 4)
    card = json.loads(Path(entry["artifacts"]["json"]).read_text(encoding="utf-8"))
    check_epistemic_keys(card, is_dream=True)
    verify_sha256_seal(card)
    _assert_clean_svg_bytes(Path(entry["artifacts"]["svg"]).read_bytes(), CANONICAL_SISTER_ORDER)


@register_test(4, "E15", "T4_BR_06 Scenario 6: Hub navigation + Time Machine 5-skin studio walkthrough")
def test_t4_browser_06_hub_and_time_machine_walkthrough(ctx: RunContext) -> None:
    _require_browser_case(ctx, "T4_E15_test_t4_browser_06_hub_and_time_machine_walkthrough", 4)
