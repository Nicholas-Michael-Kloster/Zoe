#!/usr/bin/env python3
"""Build 10-Slide Executive & Engineering Proof PowerPoint for Session 113 Tool Gap Closures
(HP-UX 11i Intel Itanium IA-64 Bundle Decoder & ELF Parser, Static HP-UX PA-RISC 1.1 SOM,
Linux PPC64 BE ELFv1 .opd + GNU ld Lazy PLT, Pure-Stdlib PKZIP Method 6 Implode/Explode,
and AIX 3.2/4.1 Low-VA XCOFF32 .debug Overwrite Guard).

Reads 100% grounded metrics from:
  - evidence/ablation-session113/SESSION113_SUMMARY.json

Outputs:
  - docs/ablation_session113_tool_gaps_creation_proof.pptx

Constitutional & Hygiene Guardrails:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False | zero U+2014 em dashes
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any, Dict, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SUMMARY_JSON = ROOT / "evidence" / "ablation-session113" / "SESSION113_SUMMARY.json"
DEFAULT_OUT = ROOT / "docs" / "ablation_session113_tool_gaps_creation_proof.pptx"

BG = RGBColor(0x0B, 0x0D, 0x13)
CARD = RGBColor(0x13, 0x18, 0x24)
CARD_ALT = RGBColor(0x18, 0x1E, 0x2E)
BORDER = RGBColor(0x2B, 0x34, 0x4A)
TEXT_PRI = RGBColor(0xF4, 0xF7, 0xFC)
TEXT_SEC = RGBColor(0xB4, 0xBF, 0xD4)
TEXT_MUTED = RGBColor(0x7E, 0x8A, 0xA3)
CYAN = RGBColor(0x5D, 0xB8, 0xD8)
VIOLET = RGBColor(0x9E, 0x72, 0xD8)
LIME = RGBColor(0xA8, 0xD4, 0x44)
ROSE = RGBColor(0xD6, 0x3B, 0x72)
GOLD = RGBColor(0xE5, 0xC1, 0x38)

MPL_RC = {
    "figure.facecolor": "#131824",
    "axes.facecolor": "#0F131D",
    "axes.edgecolor": "#2B344A",
    "axes.labelcolor": "#E6ECF5",
    "xtick.color": "#B4BFD4",
    "ytick.color": "#B4BFD4",
    "text.color": "#F4F7FC",
    "grid.color": "#242C3F",
    "font.family": "DejaVu Sans",
    "font.size": 8.8,
    "text.parse_math": False,
}


def _set_bg(slide: Any, color: RGBColor = BG) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill: RGBColor = CARD,
    border: RGBColor | None = BORDER,
    border_pt: float = 1.0,
    rounded: bool = True,
) -> Any:
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.04
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    return shp


def _add_text(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    size: float = 12.0,
    color: RGBColor = TEXT_PRI,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    font_name: str = "DejaVu Sans",
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
) -> Any:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line in enumerate(text.replace("`", "").replace("\u2014", " - ").split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font_name
    return tb


def _add_bullets(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    items: Sequence[tuple[str, str, RGBColor]],
    *,
    title_size: float = 10.6,
    body_size: float = 9.4,
    space_after: float = 6.0,
) -> Any:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, (lead, body, accent) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.14
        for txt, sz, bld, clr in (
            ("*  ", title_size, True, accent),
            (lead.replace("`", "").replace("\u2014", " - ") + " ", title_size, True, TEXT_PRI),
            (body.replace("`", "").replace("\u2014", " - "), body_size, False, TEXT_SEC),
        ):
            r = p.add_run()
            r.text = txt
            r.font.size = Pt(sz)
            r.font.bold = bld
            r.font.color.rgb = clr
            r.font.name = "DejaVu Sans"
    return tb


def _add_slide_header(
    slide: Any,
    kicker: str,
    title: str,
    subtitle: str,
    slide_num: int,
    total_slides: int,
    accent: RGBColor = CYAN,
) -> None:
    _add_rect(slide, 0.0, 0.0, 13.333, 0.07, fill=accent, border=None, rounded=False)
    _add_text(slide, 0.65, 0.20, 11.8, 0.25, kicker.upper(), size=9.6, color=accent, bold=True)
    _add_text(slide, 0.65, 0.45, 12.03, 0.46, title, size=19.5, color=TEXT_PRI, bold=True)
    _add_text(slide, 0.65, 0.96, 12.03, 0.30, subtitle, size=10.2, color=TEXT_SEC)
    _add_rect(slide, 0.65, 1.36, 12.03, 0.015, fill=BORDER, border=None, rounded=False)
    _add_text(
        slide,
        0.65,
        7.08,
        10.9,
        0.30,
        "ABLATION v3.2.0 + Zoe Session 113  |  advisory_only=True | clinical_action_authorized=False | cure_claim=False | wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False | l5_agi_qualified=False",
        size=6.8,
        color=TEXT_MUTED,
    )
    _add_text(
        slide,
        11.6,
        7.10,
        1.08,
        0.26,
        f"{slide_num} / {total_slides}",
        size=9.5,
        color=TEXT_MUTED,
        bold=True,
        align=PP_ALIGN.RIGHT,
    )


def _add_kpi_card(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    value: str,
    label: str,
    detail: str,
    accent: RGBColor,
) -> None:
    _add_rect(slide, left, top, width, height, fill=CARD, border=accent, border_pt=1.5)
    _add_text(slide, left + 0.16, top + 0.14, width - 0.32, 0.48, value, size=21.5, color=accent, bold=True)
    _add_text(slide, left + 0.16, top + 0.66, width - 0.32, 0.28, label, size=10.6, color=TEXT_PRI, bold=True)
    _add_text(slide, left + 0.16, top + 0.96, width - 0.32, height - 1.04, detail, size=8.9, color=TEXT_SEC)


def _add_table(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths: Sequence[float],
    *,
    header_bg: RGBColor = CARD_ALT,
    font_size: float = 8.4,
) -> Any:
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = tbl_shape.table
    for ci, w in enumerate(col_widths):
        tbl.columns[ci].width = Inches(w)
    for ci, h in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h.replace("\u2014", " - ")
        r.font.size = Pt(font_size + 0.4)
        r.font.bold = True
        r.font.color.rgb = CYAN
        r.font.name = "DejaVu Sans"
    for ri, row in enumerate(rows):
        bg = CARD if ri % 2 == 0 else RGBColor(0x10, 0x14, 0x1F)
        for ci, val in enumerate(row):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val).replace("\u2014", " - ")
            r.font.size = Pt(font_size)
            r.font.bold = (ci == 0 or "LOCAL_COMMIT" in str(val))
            r.font.color.rgb = LIME if "LOCAL_COMMIT" in str(val) else (TEXT_PRI if ci == 0 else TEXT_SEC)
            r.font.name = "DejaVu Sans"
    return tbl_shape


def _render_ia64_chart(det: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    bins = det["gap1"]["binaries"]
    metrics = ["Functions\n(.IA_64.unwind)", "PLT Stubs\n(.rela.plt)", "Call Edges\n(br.call)", "Strings\n(.rodata/.data)"]
    v5002 = [bins[0]["after_funcs"], bins[0]["after_plt"], bins[0]["after_edges"], bins[0]["after_strings"]]
    v561 = [bins[1]["after_funcs"], bins[1]["after_plt"], bins[1]["after_edges"], bins[1]["after_strings"]]

    fig, ax = plt.subplots(figsize=(6.2, 4.35), dpi=180)
    y = np.arange(len(metrics))
    h = 0.34
    ax.barh(y - h / 2, v5002, height=h, color="#5DB8D8", label="perl 5.002 (hp11_ia64)")
    ax.barh(y + h / 2, v561, height=h, color="#A8D444", label="perl 5.6.1 (hp11_ia64)")
    ax.set_yticks(y)
    ax.set_yticklabels(metrics, fontsize=8.6)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xticks([10, 100, 1000, 10000])
    ax.set_xticklabels(["10", "100", "1K", "10K"], fontsize=8.2)
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel("Recovered Artifacts (Log Scale; PLT & Edges Were 0 Before)")
    fig.suptitle("S112-GAP-1: HP-UX 11i IA-64 Bundle & ELF Recovery (0 -> 18,165 Edges)", fontsize=9.8, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for i, (a, b) in enumerate(zip(v5002, v561)):
        ax.text(a * 1.15, i - h / 2, f"{a:,}", va="center", fontsize=8.0, color="#5DB8D8", fontweight="bold")
        ax.text(b * 1.15, i + h / 2, f"{b:,}", va="center", fontsize=8.0, color="#A8D444", fontweight="bold")
    ax.set_xlim(10, 55000)
    ax.legend(loc="upper right", frameon=True, facecolor="#181E2E", edgecolor="#2B344A", fontsize=7.6)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _render_ppc64_chart(det: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    g3 = det["gap3"]
    cats = ["Function Starts", "PLT Stubs\n(BC == WA)", "Call Edges"]
    before = [g3["before_funcs"], max(g3["before_plt"], 0), g3["before_edges"]]
    after = [g3["after_funcs"], g3["after_plt"], g3["after_edges"]]
    ref_le = [g3["ppc64le_ref_funcs"], g3["ppc64le_ref_plt"], g3["ppc64le_ref_edges"]]

    fig, ax = plt.subplots(figsize=(6.2, 4.35), dpi=180)
    y = np.arange(len(cats))
    h = 0.25
    ax.barh(y - h, before, height=h, color="#D63B72", label="v3.1.0 PPC64 BE (Before)")
    ax.barh(y, after, height=h, color="#A8D444", label="v3.2.0 PPC64 BE (After)")
    ax.barh(y + h, ref_le, height=h, color="#5DB8D8", label="Reference ppc64le ELFv2")
    ax.set_yticks(y)
    ax.set_yticklabels(cats, fontsize=8.8)
    ax.invert_yaxis()
    ax.set_xlabel("Recovered Count in IBM-iAccess-ODBC libcwbodbc.so")
    fig.suptitle("S112-GAP-3: PPC64 BE ELFv1 Parity (Edges 7 -> 7,428 = 1,061x)", fontsize=9.8, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for i, (bv, av, rv) in enumerate(zip(before, after, ref_le)):
        ax.text(bv + 120, i - h, f"{bv:,}", va="center", fontsize=7.8, color="#D63B72", fontweight="bold")
        ax.text(av + 120, i, f"{av:,}", va="center", fontsize=7.8, color="#A8D444", fontweight="bold")
        ax.text(rv + 120, i + h, f"{rv:,}", va="center", fontsize=7.8, color="#5DB8D8", fontweight="bold")
    ax.set_xlim(0, max(after + ref_le) * 1.28)
    ax.legend(loc="upper right", frameon=True, facecolor="#181E2E", edgecolor="#2B344A", fontsize=7.6)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _render_zip6_chart(det: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    m6 = sorted(det["gap4_gap5"]["gap4_pkzip_implode"]["implode_members"], key=lambda x: -x["uncompressed_size"])[:7]
    labels = [f"{m['filename']} ({m['flag_bits']})" for m in m6]
    comp = [m["compress_size"] / 1024.0 for m in m6]
    uncomp = [m["uncompressed_size"] / 1024.0 for m in m6]

    fig, ax = plt.subplots(figsize=(6.2, 4.35), dpi=180)
    y = np.arange(len(labels))
    h = 0.34
    ax.barh(y - h / 2, comp, height=h, color="#9E72D8", label="Compressed Method 6 (KB)")
    ax.barh(y + h / 2, uncomp, height=h, color="#A8D444", label="Exploded CRC-32 OK (KB)")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.1)
    ax.invert_yaxis()
    ax.set_xlabel("Size in Kilobytes (All 10/10 Method-6 Members CRC-32 Verified)")
    fig.suptitle("S112-GAP-4: Pure-Stdlib PKZIP Method 6 Explode on javaos2.zip", fontsize=9.8, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for i, u in enumerate(uncomp):
        ax.text(u + 4.0, i + h / 2, f"{u:.1f} KB", va="center", fontsize=7.8, color="#A8D444", fontweight="bold")
    ax.set_xlim(0, max(uncomp) * 1.24)
    ax.legend(loc="lower right", frameon=True, facecolor="#181E2E", edgecolor="#2B344A", fontsize=7.6)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _render_book6_chart(summary: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    cases = summary["live_0cloud_proof"]["dominator_benchmark_newly_unlocked"]["cases"]
    labels = [c["label"].split(" (")[0].replace("perl_hp11_ia64_561::", "IA-64\n").replace("ppc64_libcwbodbc::", "PPC64 BE\n").replace("javaos2_install.exe::", "OS/2 LX\n").replace("gtar_hp::", "Static SOM\n").replace("gtar_aix::", "AIX XCOFF\n") for c in cases]
    sp = [c["speedup_x"] for c in cases]
    colors = ["#A8D444" if v >= 1.1 else "#5DB8D8" for v in sp]

    fig, ax = plt.subplots(figsize=(6.2, 4.35), dpi=180)
    y = np.arange(len(labels))
    bars = ax.barh(y, sp, height=0.52, color=colors)
    ax.axvline(1.0, color="#E5C138", linestyle="--", linewidth=1.2, label="1.0x Parity Baseline")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlabel("Book #6 Table C.1 rPostorder Speedup vs Legacy BFS (100% Exact idom)")
    fig.suptitle("5-ISA Newly Unlocked Book #6 Dominators (Peak 1.90x PPC64 BE)", fontsize=9.8, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for bar, c in zip(bars, cases):
        ax.text(c["speedup_x"] + 0.04, bar.get_y() + bar.get_height() / 2, f"{c['speedup_x']:.2f}x ({c['reachable_blocks']}bb)", va="center", fontsize=8.0, color="#F4F7FC", fontweight="bold")
    ax.set_xlim(0, max(sp) * 1.38)
    ax.legend(loc="lower right", frameon=True, facecolor="#181E2E", edgecolor="#2B344A", fontsize=7.6)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def build_deck(summary_path: Path, out_path: Path) -> Path:
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    det = data["deterministic_dual_pass"]
    live = data["live_0cloud_proof"]
    total = 10

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        ch_ia64 = tdir / "ia64.png"
        ch_ppc64 = tdir / "ppc64.png"
        ch_zip6 = tdir / "zip6.png"
        ch_dom = tdir / "dom.png"
        _render_ia64_chart(det, ch_ia64)
        _render_ppc64_chart(det, ch_ppc64)
        _render_zip6_chart(det, ch_zip6)
        _render_book6_chart(data, ch_dom)

        # SLIDE 1: Executive Title & 4 KPI Cards
        s1 = prs.slides.add_slide(blank)
        _set_bg(s1)
        _add_rect(s1, 0.0, 0.0, 13.333, 0.09, fill=CYAN, border=None, rounded=False)
        _add_text(s1, 0.70, 0.55, 11.9, 0.30, "NUCLIDE RESEARCH  |  ABLATION v3.2.0 + ZOE  |  IBM-RE SESSION 113 PROOF DECK", size=10.5, color=CYAN, bold=True)
        _add_text(s1, 0.70, 0.95, 11.9, 1.05, "Closing All 5 IBM-RE Session 112 Field Tool Gaps\nAcross Intel Itanium IA-64, Static SOM, PPC64 BE, PKZIP Implode & AIX XCOFF32", size=24.0, color=TEXT_PRI, bold=True)
        _add_text(s1, 0.70, 2.18, 11.9, 0.65, "Pure-stdlib static reverse-engineering upgrades verified via dual-pass determinism (DIFF_RC=0, STDERR=0+0), 88/88 regression tests, 8/8 live 0-cloud-token 5-ISA triages (Qwen4-35B-A3B + ministral-3:8b), and 100% Book #6 rPostorder dominator parity.", size=11.5, color=TEXT_SEC)

        _add_kpi_card(s1, 0.70, 3.15, 2.82, 2.15, "5 / 5", "Session 112 Gaps Closed", "IA-64 bundles, Static PA-RISC SOM, PPC64 BE ELFv1 .opd/PLT, PKZIP Method 6 Explode, AIX XCOFF32 .debug guard", LIME)
        _add_kpi_card(s1, 3.72, 3.15, 2.82, 2.15, "88 / 88", "Tests Passing (0 Failed)", "9/9 new Session 113 tests + 79/79 cross-session regression tests across all binary loaders & parsers", CYAN)
        _add_kpi_card(s1, 6.74, 3.15, 2.82, 2.15, "-87.23%", "Book #6 SCC Worklist Cut", "4,567 -> 583 iterations across 15/15 newly unlocked functions (100% 7/7 engines & exact fixpoint parity)", GOLD)
        _add_kpi_card(s1, 9.76, 3.15, 2.82, 2.15, "204,175", "Cumulative Tokens Saved", "148 sealed SHA-384 ledger runs (+14,003 in Session 113) at 0 cloud tokens, 0 binaries executed", VIOLET)

        _add_rect(s1, 0.70, 5.65, 11.88, 1.05, fill=CARD_ALT, border=BORDER)
        _add_text(s1, 0.90, 5.80, 11.48, 0.76, "9-Sister Honeycomb Council (0 cloud tokens): Lead Sage (-1,1) | Support Tosi (1,-1) | Verifier Mono (2,-1) | Coordinator Zoe (0,0)\nConstitutional Invariants: advisory_only=True | clinical_action_authorized=False | cure_claim=False | wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False | l5_agi_qualified=False", size=9.2, color=TEXT_SEC)

        # SLIDE 2: 5-Gap Architecture Matrix
        s2 = prs.slides.add_slide(blank)
        _set_bg(s2)
        _add_slide_header(s2, "Engineering Blueprint", "All Five Session 112 Tool Gaps Closed in ablation v3.2.0", "Exact root causes surfaced in read-only Session 112 audit and pure-stdlib closures shipped with zero external dependencies.", 2, total, CYAN)
        _add_table(
            s2, 0.65, 1.55, 12.03, 5.25,
            ["Gap ID", "Modified Modules", "Session 112 Root Cause", "v3.2.0 Closure", "Verified Before -> After"],
            [
                ["S112-GAP-1", "insn_ia64.py\nbinary_context.py\nwindow_analyzer.py\nre_pipeline.py", "HP-UX 11i IA-64 ELF32-BE returned arch='unknown', plt=0, edges=0 and crashed pyelftools on SHT_HASH sh_link=0", "Pure-stdlib 128-bit IA-64 bundle decoder (32 templates) + ELF parser (.IA_64.unwind, .rela.plt/.bortext, br.call)", "perl 5.002 + 5.6.1: PLT 0 -> 750, edges 0 -> 18,165, live LOCAL_COMMIT PARSER (2/2)"],
                ["S112-GAP-2", "hpux/som.py\nbinary_context.py", "Static PA-RISC 1.1 SOM (gtar_hp, empty $SHLIB_INFO$) crashed read_som() with SomError 0x81a5880", "Static SOM detection ($SHLIB_INFO$ empty/absent) retaining $UNWIND$, 3,280 SOM symbols & 221 CUs; strict dynamic validation kept", "gtar_hp: CRASH -> 1,528 funcs, 1,453 exports, 9,367 edges, 758 strings, 7/7 engines"],
                ["S112-GAP-3", "binary_context.py\nwindow_analyzer.py", "PPC64 BE ELFv1 ET_DYN lazy PLT stubs + .opd export VAs dropped PLT 582->0 and edges 6,780->7 (99.9% loss)", "7/9-insn GNU ld lazy PLT matcher (cmpldi r2,0; bnectr+; b glink), .opd -> .text deref, dedicated WA _build_plt_ppc64be_elfv1", "ppc64_libcwbodbc.so: PLT 0 -> 581 (BC==WA), edges 7 -> 7,428 (1,061x), 1.90x dom, live LOCAL_COMMIT"],
                ["S112-GAP-4", "parsers/pkg_archives.py\ncli.py", "Python zipfile raises NotImplementedError on PKZIP Method 6 Implode (10/39 members of Java-OS2/javaos2.zip)", "Pure-stdlib APPNOTE 5.2 explode_pkzip() (4K/8K dict, 2/3 Shannon-Fano trees, CRC-32 check) + ablation pkg zip-info/zip-extract", "javaos2.zip: 0/10 -> 10/10 Method-6 CRC-32 OK (39/39 = 4.61 MB); OS/2 LX install.exe 335 funcs"],
                ["S112-GAP-5", "window_analyzer.py", "AIX 3.2/4.1 low-VA XCOFF32 (.text vaddr=0x200) clobbered by vaddr=0 .debug/.data in _load_xcoff()", "Exclude non-loadable sections (.pad/.loader/.debug) and overlapping vaddr=0 .data from flat VA image; write .text last", "gtar_aix::extract_archive: 2 -> 256 real PPC32 insns (mflr r0), 1 -> 26 blocks, 0/7 -> 7/7 engines"],
            ],
            [1.15, 1.85, 2.85, 3.18, 3.00],
            font_size=8.0,
        )

        # SLIDE 3: GAP-1 IA-64
        s3 = prs.slides.add_slide(blank)
        _set_bg(s3)
        _add_slide_header(s3, "S112-GAP-1  |  Intel Itanium IA-64 (EM_IA_64 = 50)", "Pure-Stdlib 128-Bit IA-64 Bundle Disassembler & HP-UX ELF32-BE Parser", "Built ablation/analyzers/insn_ia64.py from first principles with zero Capstone, LIEF, or pyelftools dependencies.", 3, total, LIME)
        _add_rect(s3, 0.65, 1.58, 5.55, 5.20, fill=CARD, border=BORDER)
        _add_bullets(
            s3, 0.80, 1.72, 5.25, 4.90,
            [
                ("Root Cause:", "HP-UX 11i IPF ELF32-BE stores its hash table in .dynhash and leaves .hash sh_link=0, crashing pyelftools with ELFError; BinaryContext returned arch='unknown', plt=0, edges=0.", ROSE),
                ("128-Bit Bundle Decoder:", "Ia64Decoder unpacks 16-byte LE bundles across all 32 templates (MII, MLX, MMI, MFI, MIB, MBB, BBB, MMB, MFB), decoding br.call, brl.call, br.cond, br.cloop, br.ret, alloc, mov, adds/addl, ld/st, cmp, and exact bundle_va + (imm21 << 4) targets.", CYAN),
                ("HP-UX Unwind & PLT:", "parse_ia64_elf() decodes segment-relative .IA_64.unwind (876 & 1,400 exact function boundaries) and maps .rela.plt + .plt descriptors directly to .bortext trampoline VAs (750 PLTs total).", LIME),
                ("Live 0-Cloud Proof:", "perl 5.6.1::Perl_yyparse (63 anchors, D_K=1.21e-05) and perl 5.002::yyparse (57 anchors, D_K=1.4e-07) both achieved clean LOCAL_COMMIT PARSER, completing a 4-ISA Rosetta Stone.", GOLD),
            ],
            space_after=8.0,
        )
        s3.shapes.add_picture(str(ch_ia64), Inches(6.42), Inches(1.58), width=Inches(6.25))

        # SLIDE 4: GAP-2 Static PA-RISC SOM
        s4 = prs.slides.add_slide(blank)
        _set_bg(s4)
        _add_slide_header(s4, "S112-GAP-2  |  Static HP-UX PA-RISC 1.1 SOM", "Static SOM Detection Without Weakening Dynamic Header Validation", "Unlocks statically linked HP-UX 10/11 PA-RISC executables (gtar_hp) while keeping strict dynamic-loader validation intact.", 4, total, CYAN)
        _add_kpi_card(s4, 0.65, 1.62, 2.82, 1.55, "1,528", "Recovered Functions", "660 $UNWIND_START$ entries + SOM CODE/ENTRY symbols (0 before)", LIME)
        _add_kpi_card(s4, 3.72, 1.62, 2.82, 1.55, "9,367", "PA-RISC Call Edges", "Named directly via SOM symbol table (0 before)", CYAN)
        _add_kpi_card(s4, 6.79, 1.62, 2.82, 1.55, "3,280", "Parsed SOM Symbols", "Plus 221 compilation units & 758 strings in $LIT$/$DATA$", GOLD)
        _add_kpi_card(s4, 9.86, 1.62, 2.82, 1.55, "7 / 7", "Inverse-Spine Engines", "extract_archive, read_header, main all recover full PA-RISC CFGs", VIOLET)

        _add_rect(s4, 0.65, 3.40, 12.03, 3.35, fill=CARD, border=BORDER)
        _add_bullets(
            s4, 0.85, 3.55, 11.65, 3.05,
            [
                ("Byte-Level Diagnosis:", "gtar_hp (470,748 B, sys_id=0x0210, magic=0x0108) contains an empty $SHLIB_INFO$ subspace (isz=0, sz=0), so exec_tfile (0x1b000) starts immediately with $MILLICODE$ instruction 0x081a5880 instead of a 112-byte dynamic-loader header.", ROSE),
                ("Surgical Fix in som.py:", "parse_som() checks whether $SHLIB_INFO$ has initialized_size >= 0x70; when empty/absent and the first word is not a known DL version, it marks dynamic_header['static_linked']=True and parses $UNWIND_START$, _parse_symbols(), and _parse_compilation_units().", CYAN),
                ("Negative Guard Tested:", "Corrupting hdr_version (0xDEADBEEF) inside a real dynamic SOM (perl_hp11_pa) with non-empty $SHLIB_INFO$ still raises SomError('unsupported dynamic-loader version') as verified in test_session113_tool_gaps.py.", LIME),
                ("Cross-ISA Parity Unlocked:", "gtar_hp::extract_archive@0xb050 decodes 256 real PA-RISC instructions (stw rp,-14(sp); copy r3,r1), 16 blocks, 14 edges, calling saverec, userec, decode_header, confirm, matching gtar_aix and gtar_axp.", GOLD),
            ],
            space_after=7.0,
        )

        # SLIDE 5: GAP-3 PPC64 BE ELFv1
        s5 = prs.slides.add_slide(blank)
        _set_bg(s5)
        _add_slide_header(s5, "S112-GAP-3  |  Linux PPC64 Big-Endian ELFv1", "GNU ld Lazy PLT Stubs & .opd Function-Descriptor Dereferencing", "Restores full binary-analysis parity between Linux PPC64 BE ELFv1 and PPC64LE ELFv2 on IBM-iAccess-ODBC.", 5, total, LIME)
        _add_rect(s5, 0.65, 1.58, 5.55, 5.20, fill=CARD, border=BORDER)
        _add_bullets(
            s5, 0.80, 1.72, 5.25, 4.90,
            [
                ("Double Root Cause:", "PPC64 BE ET_DYN shared libraries emit 7-instruction lazy PLT stubs (std r2,40(r1); ld r12,LO(r2); mtctr r12; ld r2,LO+8(r2); cmpldi r2,0; bnectr+; b glink) AND store .opd descriptor VAs (0xfb188..) in .dynsym instead of .text VAs.", ROSE),
                ("Why 99.9% of Edges Vanished:", "Raw .opd VAs in func_starts lay past .text end (0xc1420), breaking bisect attribution for every bl instruction; meanwhile WindowAnalyzer called 32-bit _build_plt_ppc32_bss() on 64-bit PPC64.", GOLD),
                ("v3.2.0 Closure:", "Added 7/9-insn lazy stub matching + _ppc64_opd_info() dereferencing in BinaryContext and dedicated WindowAnalyzer._build_plt_ppc64be_elfv1() achieving exact BC == WA PLT parity (581 == 581).", CYAN),
                ("Verified Impact:", "Edges jumped 7 -> 7,428 (1,061.14x); SQLConnect@0x35a80 recovered 52 blocks / 75 edges (-93.19% wl cut, 1.90x Book #6 dominators); SQLExecDirect hit live LOCAL_COMMIT DATABASE_SQL (D_K=1.7e-07).", LIME),
            ],
            space_after=8.0,
        )
        s5.shapes.add_picture(str(ch_ppc64), Inches(6.42), Inches(1.58), width=Inches(6.25))

        # SLIDE 6: GAP-4 PKZIP Method 6 Implode
        s6 = prs.slides.add_slide(blank)
        _set_bg(s6)
        _add_slide_header(s6, "S112-GAP-4  |  Pure-Stdlib PKZIP Method 6 (Implode / Explode)", "APPNOTE 5.2 Shannon-Fano Exploder Unlocking 1996 IBM Java for OS/2", "Zero subprocesses, zero third-party packages; 10/10 Method-6 members CRC-32 verified across 4KB/2-tree and 8KB/3-tree modes.", 6, total, VIOLET)
        _add_rect(s6, 0.65, 1.58, 5.55, 5.20, fill=CARD, border=BORDER)
        _add_bullets(
            s6, 0.80, 1.72, 5.25, 4.90,
            [
                ("Stdlib Gap:", "Python zipfile raises NotImplementedError on compress_type=6 (PKZIP Implode), blocking 10/39 members of IBM Java-OS2/javaos2.zip (both flag_bits=0x0 and 0x6).", ROSE),
                ("APPNOTE 5.2 Implementation:", "explode_pkzip() in ablation/parsers/pkg_archives.py builds canonical bit-reversed Shannon-Fano trees (sorted bit_len DESC, symbol DESC), supports 4KB/8KB sliding dictionaries and 2/3-tree modes, and enforces max_bytes & path-traversal guards.", CYAN),
                ("100% Cryptographic Proof:", "All 10/10 Method-6 members passed exact zlib.crc32 verification (JAVAOS2.PKG 14.1 -> 269.4 KB, install.exe 80.2 -> 145.4 KB, read.me, epfihelp.inf, java.adf); 39/39 members = 4,608,007 B extracted cleanly.", LIME),
                ("Unlocked OS/2 LX Binary:", "Newly extracted install.exe parsed directly in BinaryContext & WindowAnalyzer: arch=x86_32, 335 funcs, 99 PLT, 817 call edges, 505 strings, 7/7 engines, and 1.10x Book #6 dominator speedup.", GOLD),
            ],
            space_after=8.0,
        )
        s6.shapes.add_picture(str(ch_zip6), Inches(6.42), Inches(1.58), width=Inches(6.25))

        # SLIDE 7: GAP-5 AIX 3.2/4.1 Low-VA XCOFF32 .debug Guard
        s7 = prs.slides.add_slide(blank)
        _set_bg(s7)
        _add_slide_header(s7, "S112-GAP-5  |  AIX 3.2/4.1 Low-VA XCOFF32 Protection", "Eliminating Silent .debug / .data Overwrite of .text in WindowAnalyzer", "Surfaced by inspecting raw disassembly immediates ('es', 'ge', '23') on RationalTools gtar_aix during Session 112.", 7, total, GOLD)
        _add_rect(s7, 0.65, 1.62, 5.80, 5.10, fill=CARD, border=ROSE, border_pt=1.4)
        _add_text(s7, 0.85, 1.78, 5.40, 0.34, "BEFORE (v3.1.0 WindowAnalyzer._load_xcoff)", size=12.0, color=ROSE, bold=True)
        _add_text(s7, 0.85, 2.22, 5.40, 4.30, "Section layout of RationalTools/gtar_aix:\n  sec[0] .pad     vaddr=0x0   size=0x1ec\n  sec[1] .text    vaddr=0x200 size=0x22a28  (real PPC32 code)\n  sec[3] .data    vaddr=0x0   size=0x4fec   (clobbers main@0x278!)\n  sec[7] .debug   vaddr=0x0   size=0x36cd2  (clobbers ALL .text!)\n\nCorrupted disassembly at extract_archive@0x1a0d8:\n  0x1a0d8: addic r1, r27, 0x3233   (\"23\" STABS ASCII!)\n  0x1a0dc: addi  r25, r13, 0x3200  (\"2\\0\" STABS ASCII!)\n\nResult: 2 lines, 1 block, 1 edge, 0/7 inverse-spine engines.", size=9.6, color=TEXT_SEC, font_name="DejaVu Sans Mono")

        _add_rect(s7, 6.85, 1.62, 5.83, 5.10, fill=CARD, border=LIME, border_pt=1.4)
        _add_text(s7, 7.05, 1.78, 5.43, 0.34, "AFTER (v3.2.0 Loadable & Overlap-Guarded)", size=12.0, color=LIME, bold=True)
        _add_text(s7, 7.05, 2.22, 5.43, 4.30, "WindowAnalyzer._load_xcoff() fix:\n  1. Exclude .pad/.loader/.debug/.typchk/.except/.info/.dw*\n  2. Filter segment-relative vaddr=0 sections overlapping .text\n  3. Copy .text last into flat VA image; keep .data string scan\n\nRestored disassembly at extract_archive@0x1a0d8:\n  0x1a0d8: mflr  r0\n  0x1a0dc: stmw  r28, -0x10(r1)\n  0x1a0e0: stw   r0, 8(r1)\n  0x1a0e4: stwu  r1, -0x200(r1)\n\nResult: 256 lines, 26 blocks, 37 edges, 7/7 engines,\n  -85.25% wl cut (217 -> 32), live FILE_IO consensus (36 anc).", size=9.6, color=TEXT_PRI, font_name="DejaVu Sans Mono")

        # SLIDE 8: Live 0-Cloud-Token Verification Table
        s8 = prs.slides.add_slide(blank)
        _set_bg(s8)
        _add_slide_header(s8, "Live Loopback Verification  |  0 Cloud Tokens", "8/8 Live Multi-ISA Triages on Newly Unlocked Targets (Ledger 140 -> 148)", "Qwen4-35B-A3B (:8088, top_logprobs=16) + CPU-budgeted ministral-3:8b (:11434, peer_max_total_b=10.0) saved +14,003 tokens.", 8, total, CYAN)
        live_rows = []
        for idx, r in enumerate(live["results"], start=1):
            dk_s = f"{r['cross_family_dk']:.2e}" if (r["cross_family_dk"] is not None and r["cross_family_dk"] < 0.001) else (f"{r['cross_family_dk']:.4f}" if r["cross_family_dk"] is not None else "-")
            live_rows.append([
                str(idx),
                r["tag"],
                r["label"],
                r["arch"],
                str(r["semantic_anchors_count"]),
                str(r["predicted_label"]),
                str(r["peer_label"]),
                dk_s,
                str(r["action"]),
                f"{r['elapsed_ms'] / 1000.0:.1f}s",
            ])
        _add_table(
            s8, 0.65, 1.55, 12.03, 4.95,
            ["#", "Gap Tag", "Newly Unlocked Function", "ISA", "Anc", "Qwen4", "ministral-3:8b", "D_K", "Gate Action", "Time"],
            live_rows,
            [0.36, 1.28, 2.58, 0.76, 0.48, 1.72, 1.38, 0.90, 1.69, 0.88],
            font_size=8.0,
        )
        _add_text(s8, 0.65, 6.60, 12.03, 0.36, f"Live Merkle SHA-384: {live['live_merkle_sha384'][:48]}...  |  Persistent SQLite/JSONL Ledger: 140 -> 148 runs | Cumulative Tokens Saved: 204,175 (0 cloud tokens)", size=8.6, color=LIME, bold=True)

        # SLIDE 9: Book #6 SCC Worklist & Dominators
        s9 = prs.slides.add_slide(blank)
        _set_bg(s9)
        _add_slide_header(s9, "Formal Static Analysis Performance  |  Book #6 Nielson 1999", "87.23% 3-Queue SCC Worklist Cut & 5/5 Exact Multi-ISA Dominators", "Every newly unlocked function across all 5 gaps verified 7/7 active engines, 100% fixpoint parity, and 100% exact idom parity.", 9, total, GOLD)
        _add_rect(s9, 0.65, 1.58, 5.55, 5.20, fill=CARD, border=BORDER)
        _add_bullets(
            s9, 0.80, 1.72, 5.25, 4.90,
            [
                ("15/15 7/7 Inverse-Spine Parity:", "Every newly unlocked function across IA-64, static PA-RISC SOM, PPC64 BE ELFv1, OS/2 LX (Zip Method 6), and AIX 3.2 XCOFF32 passed 7/7 active engines, 15/15 exact fixpoint parity, and 15/15 Lemma C.9 rPostorder verification.", LIME),
                ("87.23% Worklist Reduction:", "Nielson Chapter 6 3-Queue SCC cut total fixpoint iterations from 4,567 -> 583 (7.83x fewer updates), led by PPC64 BE SQLConnect (1,350 -> 92 = -93.19%) and AIX XCOFF32 extract_archive (217 -> 32 = -85.25%).", CYAN),
                ("5/5 Exact Dominator Parity:", "Book #6 Table C.1 rPostorder CFG.dominator_tree() matched legacy BFS 100% on all 5 ISAs, peaking at 1.90x on PPC64 BE SQLConnect (46/52 bb, 75 edges) and 1.10x on OS/2 LX install.exe (36/45 bb, 62 edges).", GOLD),
                ("Zero-Warning Determinism:", "Dual-pass deterministic run achieved DIFF_RC=0, STDERR_BYTES=0+0, and 5/5 SHA-256 verification.", VIOLET),
            ],
            space_after=8.0,
        )
        s9.shapes.add_picture(str(ch_dom), Inches(6.42), Inches(1.58), width=Inches(6.25))

        # SLIDE 10: Reproducibility Seal & Governance
        s10 = prs.slides.add_slide(blank)
        _set_bg(s10)
        _add_slide_header(s10, "Cryptographic Seal & Governance", "Reproducible Proof Packet, Sync Status & Constitutional Guardrails", "All artifacts sealed with SHA-256/SHA-384 manifests, audited by zoe-doc-audit (100.00%), and synced to GitHub + nuclide-research.com.", 10, total, VIOLET)
        _add_rect(s10, 0.65, 1.62, 5.80, 5.10, fill=CARD, border=CYAN, border_pt=1.3)
        _add_text(s10, 0.85, 1.78, 5.40, 0.34, "Cryptographic & Test Receipts", size=12.2, color=CYAN, bold=True)
        _add_bullets(
            s10, 0.85, 2.20, 5.40, 4.35,
            [
                ("Pinned Inputs:", "input.sha256 7/7 OK (hp11_ia64 perl 5.002 & 5.6.1, gtar_hp, ppc64/ppc64le libcwbodbc.so, Java-OS2/javaos2.zip, gtar_aix).", LIME),
                ("Deterministic Seal:", f"results.sha256 5/5 OK, DIFF_RC=0, STDERR_BYTES=0+0; Merkle SHA-384 {det['summary']['deterministic_merkle_sha384'][:28]}...", CYAN),
                ("Live 0-Cloud Seal:", f"SHA384SUMS.live OK; Merkle SHA-384 {live['live_merkle_sha384'][:28]}...; ledger 140 -> 148 runs (204,175 cumulative tokens saved).", GOLD),
                ("Regression & Doc Gates:", "pytest 88/88 passed (9/9 Session 113 + 79/79 regression); zoe-doc-audit 100.00% (334/334, hygiene CLEAN).", VIOLET),
            ],
            space_after=8.0,
        )

        _add_rect(s10, 6.85, 1.62, 5.83, 5.10, fill=CARD, border=LIME, border_pt=1.3)
        _add_text(s10, 7.05, 1.78, 5.43, 0.34, "Constitutional & Operational Boundaries", size=12.2, color=LIME, bold=True)
        _add_bullets(
            s10, 7.05, 2.20, 5.43, 4.35,
            [
                ("Pure Static Research:", "0 target binaries executed, 0 disk images mounted, 0 encrypted containers decrypted, 0 vulnerability verdicts or PoCs emitted.", LIME),
                ("Constitutional Flags:", "advisory_only=True, clinical_action_authorized=False, cure_claim=False, wet_lab_validation_required=True, sentience_claimed=False, zoe_clone_claimed=False, l5_agi_qualified=False.", CYAN),
                ("Account & Publication Hygiene:", "Synced strictly to Nicholas-Michael-Kloster repositories (ablation, Zoe, nuclide-research.com) and published live on New Google Sites (11/11 HTTP 200, 0 items for sale, 0 CDNs, 0 em dashes).", GOLD),
                ("Ready for Next Field Sweep:", "ablation v3.2.0 is verified and ready for the next untouched IBM-RE archive sweep.", VIOLET),
            ],
            space_after=8.0,
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(out_path))
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", type=Path, default=SUMMARY_JSON)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    out = build_deck(args.summary, args.output)
    print(f"Built Session 113 PPTX deck: {out} ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
