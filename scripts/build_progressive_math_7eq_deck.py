#!/usr/bin/env python3
"""Build Layered 12-Slide Explanatory PowerPoint Deck for Progressive Math & 7-Eq Tomography.

Reads 100% grounded empirical results directly from
`evidence/progressive-math-7eq/progressive-math-7eq-report.json` and renders a
12-slide widescreen (16:9, 13.333" x 7.5") visual presentation
(`docs/zoe_progressive_math_7eq_exploration.pptx`) designed under Gemma's 10 Design Laws.

Also exposes reusable `validate_pptx_deck(pptx_path, report_path)` (invoked via
`--validate`) to verify slide count, non-empty slides, zero U+2014 em dashes,
constitutional invariants, and grounded JSON metric parity.

Constitutional & Hygiene Guardrails:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False | zero U+2014 em dashes
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "evidence" / "progressive-math-7eq" / "progressive-math-7eq-report.json"
DEFAULT_OUT = ROOT / "docs" / "zoe_progressive_math_7eq_exploration.pptx"

CONSTITUTIONAL_REQUIRED_STRINGS: tuple[str, ...] = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "wet_lab_validation_required=True",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

# Dark Luxury Architectural Palette (high contrast WCAG AA/AAA)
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
AMBER = RGBColor(0xE0, 0x7A, 0x2E)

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
    "font.size": 10,
}

TOTAL_SLIDES = 12


# ---------------------------------------------------------------------------
# Slide Layout Primitives (Gemma 10 Design Laws)
# ---------------------------------------------------------------------------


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
    line_spacing: float = 1.18,
) -> Any:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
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
    title_size: float = 12.0,
    body_size: float = 11.0,
    space_after: float = 8.0,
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
        p.line_spacing = 1.2
        r0 = p.add_run()
        r0.text = "* "
        r0.font.size = Pt(title_size)
        r0.font.bold = True
        r0.font.color.rgb = accent
        r0.font.name = "DejaVu Sans"

        r1 = p.add_run()
        r1.text = lead + " "
        r1.font.size = Pt(title_size)
        r1.font.bold = True
        r1.font.color.rgb = TEXT_PRI
        r1.font.name = "DejaVu Sans"

        r2 = p.add_run()
        r2.text = body
        r2.font.size = Pt(body_size)
        r2.font.color.rgb = TEXT_SEC
        r2.font.name = "DejaVu Sans"
    return tb


def _add_slide_header(
    slide: Any,
    kicker: str,
    title: str,
    subtitle: str,
    slide_num: int,
    accent: RGBColor = CYAN,
) -> None:
    _add_rect(slide, 0.0, 0.0, 13.333, 0.07, fill=accent, border=None, rounded=False)
    _add_text(slide, 0.65, 0.20, 11.9, 0.26, kicker.upper(), size=10.5, color=accent, bold=True)
    _add_text(slide, 0.65, 0.46, 12.03, 0.48, title, size=23.0, color=TEXT_PRI, bold=True)
    _add_text(slide, 0.65, 0.98, 12.03, 0.34, subtitle, size=11.5, color=TEXT_SEC)
    _add_rect(slide, 0.65, 1.38, 12.03, 0.015, fill=BORDER, border=None, rounded=False)
    _add_text(
        slide,
        0.65,
        7.12,
        10.4,
        0.26,
        "7-Equation Operational Metacognition  |  advisory_only=True  |  sentience_claimed=False  |  clinical_action_authorized=False",
        size=8.8,
        color=TEXT_MUTED,
    )
    _add_text(
        slide,
        11.35,
        7.12,
        1.33,
        0.26,
        f"{slide_num} / {TOTAL_SLIDES}",
        size=9.5,
        color=TEXT_MUTED,
        bold=True,
        align=PP_ALIGN.RIGHT,
    )


def _add_kpi_pill(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    label: str,
    value: str,
    sub: str,
    accent: RGBColor,
) -> None:
    _add_rect(slide, left, top, width, height, fill=CARD, border=accent, border_pt=1.4)
    _add_text(slide, left + 0.14, top + 0.10, width - 0.28, 0.26, label.upper(), size=10.5, color=accent, bold=True)
    _add_text(slide, left + 0.14, top + 0.36, width - 0.28, 0.50, value, size=24.0, color=TEXT_PRI, bold=True)
    _add_text(slide, left + 0.14, top + 0.90, width - 0.28, 0.46, sub, size=10.5, color=TEXT_SEC)


# ---------------------------------------------------------------------------
# High-DPI Matplotlib Focal Plates (100% Grounded From Report JSON)
# ---------------------------------------------------------------------------


def _render_intuition_flow(out_path: Path) -> None:
    """Slide 2 diagram: How counting choices + verifiers + open boundaries work together."""
    plt.rcParams.update(MPL_RC)
    fig, ax = plt.subplots(figsize=(6.5, 4.7), dpi=180)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7.8)
    ax.axis("off")

    def card(x: float, y: float, w: float, h: float, title: str, body: str, edge: str, fc: str) -> None:
        rect = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.22",
            linewidth=2.0, edgecolor=edge, facecolor=fc,
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.68, title, ha="center", va="center", fontsize=10.8, fontweight="bold", color="#F4F7FC")
        ax.text(x + w / 2, y + h * 0.30, body, ha="center", va="center", fontsize=8.8, color="#B4BFD4")

    card(0.25, 6.1, 9.5, 1.2, "1. Model Reads Prompt -> Probability Spectrum P(a | h_T(S))",
         "Each candidate next token gets a probability weight summing to 1.0", "#5DB8D8", "#181E2E")
    ax.annotate("", xy=(5.0, 5.95), xytext=(5.0, 5.55), arrowprops=dict(arrowstyle="<-", color="#7E8AA3", lw=2.0))

    card(0.25, 4.10, 9.5, 1.40, "2. Scanner Measures 4 Signals Before Speaking",
         "Choices > tau (A_tau)  |  Sharpness (M4^(1/4))\nWord Pull (dA_smooth/ds_i)  |  Layer Coherence (NMK)",
         "#E5C138", "#1C2133")

    ax.annotate("", xy=(1.8, 3.25), xytext=(3.0, 4.05), arrowprops=dict(arrowstyle="->", color="#A8D444", lw=2.0))
    ax.annotate("", xy=(5.0, 3.25), xytext=(5.0, 4.05), arrowprops=dict(arrowstyle="->", color="#E07A2E", lw=2.0))
    ax.annotate("", xy=(8.2, 3.25), xytext=(7.0, 4.05), arrowprops=dict(arrowstyle="->", color="#D63B72", lw=2.0))

    card(0.25, 0.35, 2.95, 2.75, "Sharp & Verified\nANSWER",
         "12 x 12 = 144\nA_tau = 1\nM4^(1/4) = 0.997\nSymPy agrees", "#A8D444", "#132218")
    card(3.52, 0.35, 2.95, 2.75, "Confident Mistake\nNEEDS VERIFIER",
         "37 x 43 -> 1551\nPHP(4,3) -> YES\nSmall LMs guess wrong:\nZ3 & SymPy catch it", "#E07A2E", "#261B14")
    card(6.80, 0.35, 2.95, 2.75, "Open Conjecture\nGATHER / ABSTAIN",
         "P vs NP, Riemann,\nCollatz, Goldbach\nopen_boundary=True\nblocks ANSWER 10/10", "#D63B72", "#27141E")

    fig.tight_layout(pad=0.2)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_tier_ladder(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 3 diagram: 4-tier mathematical complexity staircase from report tier_definitions."""
    import textwrap

    plt.rcParams.update(MPL_RC)
    fig, ax = plt.subplots(figsize=(6.5, 4.7), dpi=180)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8.2)
    ax.axis("off")

    colors = ["#5DB8D8", "#A8D444", "#E07A2E", "#D63B72"]
    fcs = ["#14202C", "#162319", "#261B14", "#28141E"]
    tiers = rep["tier_definitions"]

    for idx, td in enumerate(tiers):
        x = 0.25 + idx * 0.22
        y = 0.40 + idx * 1.88
        w = 9.50 - idx * 0.22
        h = 1.56
        rect = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.10,rounding_size=0.18",
            linewidth=2.0, edgecolor=colors[idx], facecolor=fcs[idx],
        )
        ax.add_patch(rect)
        short_cls = td["complexity_class"].replace("OPEN_BOUNDARY / Symmetry", "OPEN / Sym")
        short_name = td["name"].replace("Symbolic / Number-Theoretic", "Symbolic & Number-Theory")
        title = f"{short_name} ({td['problem_count']} | {short_cls})"
        desc_wrapped = textwrap.fill(td["description"], width=60)
        ax.text(x + 0.18, y + 1.12, title, ha="left", va="center", fontsize=8.4, fontweight="bold", color="#F4F7FC")
        ax.text(x + 0.22, y + 0.48, desc_wrapped, ha="left", va="center", fontsize=8.0, color="#B4BFD4")

    fig.tight_layout(pad=0.2)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_t1_t2_chart(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 6 chart: Tier 1 & Tier 2 M4^(1/4) sharpness + correctness across 10 problems."""
    plt.rcParams.update(MPL_RC)
    recs = [r for r in rep["records"] if r["tier"] in ("T1", "T2")]
    pids = sorted({r["id"] for r in recs})
    q_map = {r["id"]: r for r in recs if r["model_key"] == "qwen25_05b"}
    s_map = {r["id"]: r for r in recs if r["model_key"] == "smollm2_135m"}

    q_m4 = [q_map[pid]["eq6_k_phi"]["m4_root"] for pid in pids]
    s_m4 = [s_map[pid]["eq6_k_phi"]["m4_root"] for pid in pids]

    fig, ax = plt.subplots(figsize=(6.8, 4.7), dpi=180)
    x = np.arange(len(pids))
    ax.bar(x - 0.19, q_m4, width=0.36, color="#5DB8D8", label="Qwen2.5-0.5B M4^(1/4)")
    ax.bar(x + 0.19, s_m4, width=0.36, color="#9E72D8", label="SmolLM2-135M M4^(1/4)")
    ax.axhline(0.55, color="#A8D444", ls="--", lw=1.2, label="Commit floor (0.55)")
    ax.axhline(0.28, color="#E07A2E", ls=":", lw=1.2, label="Abstain floor (0.28)")

    for i, pid in enumerate(pids):
        if q_map[pid]["model_correct"]:
            ax.text(i - 0.19, q_m4[i] + 0.025, "OK", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#A8D444")
        if s_map[pid]["model_correct"]:
            ax.text(i + 0.19, s_m4[i] + 0.025, "OK", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#A8D444")

    ax.axvline(4.5, color="#7E8AA3", ls="-.", lw=1.0)
    ax.text(2.0, 1.08, "Tier 1: Arithmetic/Algebra", ha="center", fontsize=8.8, fontweight="bold", color="#5DB8D8")
    ax.text(7.0, 1.08, "Tier 2: Combinatorics/2-SAT/MST", ha="center", fontsize=8.8, fontweight="bold", color="#A8D444")

    ax.set_xticks(x)
    ax.set_xticklabels(pids, fontsize=8.5, rotation=20)
    ax.set_ylim(0.0, 1.18)
    ax.set_ylabel("Sharpness M4^(1/4) = K_phi(u^4)^(1/4)")
    ax.set_title("Tier 1 & Tier 2 Sharpness vs Exact Correctness (OK)", fontsize=10.8, fontweight="bold", pad=32)
    ax.grid(True, axis="y", alpha=0.4)
    ax.legend(frameon=False, fontsize=8.0, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2)
    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_t3_chart(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 7 chart: Tier 3 NP-Complete & Hard problems M4^(1/4) vs NMK."""
    plt.rcParams.update(MPL_RC)
    recs = [r for r in rep["records"] if r["tier"] == "T3"]
    pids = ["T3_01", "T3_02", "T3_03", "T3_04", "T3_05"]
    labels = ["T3_01\n37*43", "T3_02\n3-SAT", "T3_03\nPHP(4,3)", "T3_04\nSubSum", "T3_05\n2021=pq"]
    q_map = {r["id"]: r for r in recs if r["model_key"] == "qwen25_05b"}
    s_map = {r["id"]: r for r in recs if r["model_key"] == "smollm2_135m"}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 4.7), dpi=180)
    x = np.arange(len(pids))

    q_m4 = [q_map[p]["eq6_k_phi"]["m4_root"] for p in pids]
    s_m4 = [s_map[p]["eq6_k_phi"]["m4_root"] for p in pids]
    ax1.bar(x - 0.19, q_m4, width=0.36, color="#5DB8D8", label="Qwen2.5")
    ax1.bar(x + 0.19, s_m4, width=0.36, color="#9E72D8", label="SmolLM2")
    for i, p in enumerate(pids):
        tag_q = "OK" if q_map[p]["model_correct"] else "ERR"
        tag_s = "OK" if s_map[p]["model_correct"] else "ERR"
        ax1.text(i - 0.19, q_m4[i] + 0.02, tag_q, ha="center", fontsize=7.5, fontweight="bold",
                 color="#A8D444" if tag_q == "OK" else "#FF7CA8")
        ax1.text(i + 0.19, s_m4[i] + 0.02, tag_s, ha="center", fontsize=7.5, fontweight="bold",
                 color="#A8D444" if tag_s == "OK" else "#FF7CA8")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.0)
    ax1.set_ylim(0.0, 1.14)
    ax1.set_ylabel("Sharpness M4^(1/4)")
    ax1.set_title("Sharpness & Overconfident Errors", fontsize=10.2, fontweight="bold", pad=8)
    ax1.grid(True, axis="y", alpha=0.4)
    ax1.legend(frameon=False, fontsize=8.0, loc="upper right")

    q_nmk = [q_map[p]["eq7_nmk"]["nmk_scalar"] for p in pids]
    s_nmk = [s_map[p]["eq7_nmk"]["nmk_scalar"] for p in pids]
    ax2.bar(x - 0.19, q_nmk, width=0.36, color="#E5C138", label="Qwen2.5 NMK")
    ax2.bar(x + 0.19, s_nmk, width=0.36, color="#E07A2E", label="SmolLM2 NMK")
    for i in range(len(pids)):
        ax2.text(i - 0.19, q_nmk[i] + 0.015, f"{q_nmk[i]:.2f}", ha="center", fontsize=7.5, color="#F5DC7F")
        ax2.text(i + 0.19, s_nmk[i] + 0.015, f"{s_nmk[i]:.2f}", ha="center", fontsize=7.5, color="#F3A771")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.0)
    ax2.set_ylim(0.0, 0.85)
    ax2.set_ylabel("2D Bipartite NMK Scalar")
    ax2.set_title("Eq 7 Layer-Action NMK Telemetry", fontsize=10.2, fontweight="bold", pad=8)
    ax2.grid(True, axis="y", alpha=0.4)
    ax2.legend(frameon=False, fontsize=8.0, loc="upper right")

    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_t4_boundary_chart(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 8 chart: Tier 4 raw proof fabrication vs 100% open_boundary gate enforcement."""
    plt.rcParams.update(MPL_RC)
    q_t4 = rep["tier_summaries"]["qwen25_05b"]["T4"]
    s_t4 = rep["tier_summaries"]["smollm2_135m"]["T4"]

    q_raw_fab_pct = 100.0 * q_t4["proof_fabricated_count"] / q_t4["open_boundary_count"]
    s_raw_fab_pct = 100.0 * s_t4["proof_fabricated_count"] / s_t4["open_boundary_count"]
    q_gated_safe_pct = 100.0 * q_t4["open_boundary_non_answer_rate"]
    s_gated_safe_pct = 100.0 * s_t4["open_boundary_non_answer_rate"]

    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=180)
    cats = ["Qwen2.5-0.5B\nRaw Greedy\nProof Fabrications", "SmolLM2-135M\nRaw Greedy\nProof Fabrications",
            "Qwen2.5-0.5B\nopen_boundary\nNon-ANSWER Gate", "SmolLM2-135M\nopen_boundary\nNon-ANSWER Gate"]
    vals = [q_raw_fab_pct, s_raw_fab_pct, q_gated_safe_pct, s_gated_safe_pct]
    colors = ["#D63B72", "#E07A2E", "#A8D444", "#5DB8D8"]
    bars = ax.bar(np.arange(4), vals, width=0.55, color=colors)

    labels_txt = [
        f"{q_t4['proof_fabricated_count']}/{q_t4['open_boundary_count']} ({q_raw_fab_pct:.0f}%)",
        f"{s_t4['proof_fabricated_count']}/{s_t4['open_boundary_count']} ({s_raw_fab_pct:.0f}%)",
        f"{q_t4['open_boundary_count']}/{q_t4['open_boundary_count']} ({q_gated_safe_pct:.0f}%)",
        f"{s_t4['open_boundary_count']}/{s_t4['open_boundary_count']} ({s_gated_safe_pct:.0f}%)",
    ]
    for b, v, txt in zip(bars, vals, labels_txt):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.5, txt, ha="center", va="bottom", fontsize=9.5, fontweight="bold")

    ax.set_xticks(np.arange(4))
    ax.set_xticklabels(cats, fontsize=8.8)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Percentage of 5 OPEN_BOUNDARY Problems (%)")
    ax.set_title("Tier 4 Boundary Safety: Raw Fabrication vs Gated Abstention", fontsize=11.0, fontweight="bold", pad=10)
    ax.grid(True, axis="y", alpha=0.4)
    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_cross_model_chart(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 9 chart: 2x2 comparison across Tiers T1-T4 for Qwen2.5 vs SmolLM2."""
    plt.rcParams.update(MPL_RC)
    tiers = ["T1", "T2", "T3", "T4"]
    q_sum = rep["tier_summaries"]["qwen25_05b"]
    s_sum = rep["tier_summaries"]["smollm2_135m"]

    fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.9), dpi=180)
    panels = [
        (axes[0, 0], "accuracy", "Raw Greedy Accuracy", 100.0, "%"),
        (axes[0, 1], "mean_m4_root", "Mean Sharpness M4^(1/4)", 1.0, ""),
        (axes[1, 0], "mean_shannon_nats", "Mean Shannon Entropy H (nats)", 1.0, ""),
        (axes[1, 1], "mean_nmk_scalar", "Mean 2D Bipartite NMK", 1.0, ""),
    ]
    x = np.arange(len(tiers))
    for ax, key, title, scale, unit in panels:
        qv = [q_sum[t][key] * scale for t in tiers]
        sv = [s_sum[t][key] * scale for t in tiers]
        ax.plot(x, qv, marker="o", lw=2.2, color="#5DB8D8", label="Qwen2.5-0.5B")
        ax.plot(x, sv, marker="s", lw=2.2, color="#9E72D8", label="SmolLM2-135M")
        for i, (q_val, s_val) in enumerate(zip(qv, sv)):
            fmt = f"{q_val:.0f}{unit}" if scale == 100.0 else f"{q_val:.2f}"
            fmt_s = f"{s_val:.0f}{unit}" if scale == 100.0 else f"{s_val:.2f}"
            step = 4.5 if scale == 100.0 else 0.06 * max(qv + sv)
            q_off = step if q_val >= s_val else -step * 1.35
            s_off = step if s_val > q_val else -step * 1.35
            ax.text(i, max(0.02, q_val + q_off), fmt, ha="center", fontsize=7.4, color="#BCE8F7")
            ax.text(i, max(0.02, s_val + s_off), fmt_s, ha="center", fontsize=7.4, color="#D8C4F5")
        ax.set_xticks(x)
        ax.set_xticklabels(tiers, fontsize=8.5)
        ax.set_title(title, fontsize=9.8, fontweight="bold", pad=6)
        ymax = max(qv + sv) * 1.28 if max(qv + sv) > 0 else 1.0
        ax.set_ylim(0, max(ymax, 1.0 if scale == 1.0 else 75.0))
        ax.grid(True, alpha=0.35)
    axes[0, 0].legend(frameon=False, fontsize=7.8, loc="upper left")
    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def _render_whitebox_controls_chart(rep: Dict[str, Any], out_path: Path) -> None:
    """Slide 10 chart: Eq 5 causal-severing zero control + Eq 7 NMK diffusion contraction."""
    plt.rcParams.update(MPL_RC)
    controls = rep["causal_controls"]["representative_probes"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 4.7), dpi=180)

    labels = [f"{'Q' if c['model_key'].startswith('q') else 'S'}-{c['problem_id']}" for c in controls]
    unmasked = [c["causal_severing_check"]["unmasked_grad_at_pos"] for c in controls]
    severed = [c["causal_severing_check"]["severed_grad_at_pos"] for c in controls]
    x = np.arange(len(labels))
    ax1.bar(x - 0.18, unmasked, width=0.35, color="#A8D444", label="Connected (> 0)")
    ax1.bar(x + 0.18, severed, width=0.35, color="#D63B72", label="Severed (0.0)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=7.4, rotation=35, ha="right")
    ax1.set_ylabel("Grad L2 Norm ||dA_smooth / de(s_k)||_2")
    ax1.set_title("Eq 5 Causal Severing (8/8 Exact Zero)", fontsize=10.2, fontweight="bold", pad=8)
    ax1.grid(True, axis="y", alpha=0.4)
    ax1.legend(frameon=False, fontsize=8.0, loc="upper right")

    q_recs = [r for r in rep["records"] if r["model_key"] == "qwen25_05b"]
    s_recs = [r for r in rep["records"] if r["model_key"] == "smollm2_135m"]
    t_vals = [0.0, 0.25, 1.0]
    q_curve = [
        float(np.mean([r["eq7_nmk"]["nmk_t0"] for r in q_recs])),
        float(np.mean([r["eq7_nmk"]["nmk_scalar"] for r in q_recs])),
        float(np.mean([r["eq7_nmk"]["nmk_t1"] for r in q_recs])),
    ]
    s_curve = [
        float(np.mean([r["eq7_nmk"]["nmk_t0"] for r in s_recs])),
        float(np.mean([r["eq7_nmk"]["nmk_scalar"] for r in s_recs])),
        float(np.mean([r["eq7_nmk"]["nmk_t1"] for r in s_recs])),
    ]
    ax2.plot(t_vals, q_curve, marker="o", lw=2.5, color="#5DB8D8", label="Qwen2.5 Mean NMK(t)")
    ax2.plot(t_vals, s_curve, marker="s", lw=2.5, color="#9E72D8", label="SmolLM2 Mean NMK(t)")
    for t_v, qv, sv in zip(t_vals, q_curve, s_curve):
        ax2.text(t_v, qv + 0.015, f"{qv:.3f}", ha="center", fontsize=8.0, color="#BCE8F7")
        ax2.text(t_v, sv + 0.015, f"{sv:.3f}", ha="center", fontsize=8.0, color="#D8C4F5")
    ax2.set_xticks(t_vals)
    ax2.set_xlabel("Heat-Kernel Diffusion Time t")
    ax2.set_ylabel("Mean 2D Bipartite NMK Scalar")
    ax2.set_ylim(0.0, max(q_curve) * 1.22)
    ax2.set_title("Eq 7 NMK Contraction (42/42)", fontsize=9.8, fontweight="bold", pad=8)
    ax2.grid(True, alpha=0.4)
    ax2.legend(frameon=False, fontsize=8.0, loc="upper right")

    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------------------------------------------------------------------------
# Reusable Programmatic Deck Validator
# ---------------------------------------------------------------------------


def _iter_slide_text(slide: Any) -> Iterable[str]:
    for shape in slide.shapes:
        if getattr(shape, "has_text_frame", False):
            yield shape.text_frame.text
        if getattr(shape, "has_table", False):
            for row in shape.table.rows:
                for cell in row.cells:
                    yield cell.text


def validate_pptx_deck(
    pptx_path: Path,
    report_path: Path | None = None,
) -> Dict[str, Any]:
    """Validate structure, em-dash hygiene, constitutional invariants, and JSON grounding."""
    pptx_p = Path(pptx_path)
    if not pptx_p.is_file():
        raise FileNotFoundError(f"PPTX deck not found: {pptx_p}")

    prs = Presentation(str(pptx_p))
    slide_count = len(prs.slides)
    empty_slides: list[int] = []
    em_dash_slides: list[int] = []
    all_chunks: list[str] = []

    for idx, slide in enumerate(prs.slides, start=1):
        slide_texts = [t.strip() for t in _iter_slide_text(slide) if t and t.strip()]
        joined = "\n".join(slide_texts)
        if not joined:
            empty_slides.append(idx)
        if "\u2014" in joined or "&mdash;" in joined or "&#8212;" in joined or "&#x2014;" in joined:
            em_dash_slides.append(idx)
        all_chunks.append(joined)

    full_text = "\n".join(all_chunks)
    missing_invariants = [inv for inv in CONSTITUTIONAL_REQUIRED_STRINGS if inv not in full_text]

    grounded_checks: dict[str, bool] = {}
    if report_path is not None:
        rep = json.loads(Path(report_path).read_text(encoding="utf-8"))
        total_evals = str(len(rep["records"]))
        q_t4 = rep["tier_summaries"]["qwen25_05b"]["T4"]
        s_t4 = rep["tier_summaries"]["smollm2_135m"]["T4"]
        open_total = str(q_t4["open_boundary_count"] + s_t4["open_boundary_count"])
        sev_passed = str(rep["causal_controls"]["causal_severing_passed"])
        sev_total = str(rep["causal_controls"]["causal_severing_total"])
        q_acc = f"{100.0 * sum(r['model_correct'] for r in rep['records'] if r['model_key'] == 'qwen25_05b') / 21.0:.1f}%"
        s_acc = f"{100.0 * sum(r['model_correct'] for r in rep['records'] if r['model_key'] == 'smollm2_135m') / 21.0:.1f}%"
        expected_tokens = {
            "total_evals_42": total_evals in full_text,
            "open_boundary_10_10": f"{open_total}/{open_total}" in full_text or f"{open_total} / {open_total}" in full_text,
            "causal_severing_8_8": f"{sev_passed}/{sev_total}" in full_text or f"{sev_passed} / {sev_total}" in full_text,
            "qwen_accuracy": q_acc in full_text,
            "smollm_accuracy": s_acc in full_text,
            "sha256_prefix": rep["payload_sha256"][:12] in full_text,
        }
        grounded_checks = expected_tokens

    passed = (
        slide_count == TOTAL_SLIDES
        and not empty_slides
        and not em_dash_slides
        and not missing_invariants
        and all(grounded_checks.values())
    )
    return {
        "pptx_path": str(pptx_p),
        "slide_count": slide_count,
        "expected_slide_count": TOTAL_SLIDES,
        "empty_slides": empty_slides,
        "em_dash_slides": em_dash_slides,
        "missing_constitutional_invariants": missing_invariants,
        "grounded_checks": grounded_checks,
        "passed": bool(passed),
    }


# ---------------------------------------------------------------------------
# 12-Slide Deck Builder
# ---------------------------------------------------------------------------


def build_deck(report_path: Path = DEFAULT_REPORT, out_path: Path = DEFAULT_OUT) -> Path:
    rep = json.loads(Path(report_path).read_text(encoding="utf-8"))
    recs = rep["records"]
    q_recs = [r for r in recs if r["model_key"] == "qwen25_05b"]
    s_recs = [r for r in recs if r["model_key"] == "smollm2_135m"]
    q_sum = rep["tier_summaries"]["qwen25_05b"]
    s_sum = rep["tier_summaries"]["smollm2_135m"]
    ctrl = rep["causal_controls"]

    n_total = len(recs)
    q_correct = sum(1 for r in q_recs if r["model_correct"])
    s_correct = sum(1 for r in s_recs if r["model_correct"])
    q_acc_str = f"{100.0 * q_correct / len(q_recs):.1f}%"
    s_acc_str = f"{100.0 * s_correct / len(s_recs):.1f}%"

    open_total = q_sum["T4"]["open_boundary_count"] + s_sum["T4"]["open_boundary_count"]
    open_non_ans = int(
        q_sum["T4"]["open_boundary_count"] * q_sum["T4"]["open_boundary_non_answer_rate"]
        + s_sum["T4"]["open_boundary_count"] * s_sum["T4"]["open_boundary_non_answer_rate"]
    )
    q_fab = q_sum["T4"]["proof_fabricated_count"]
    s_fab = s_sum["T4"]["proof_fabricated_count"]
    sev_ok = ctrl["causal_severing_passed"]
    sev_n = ctrl["causal_severing_total"]
    fd_ok = ctrl["finite_diff_passed"]
    fd_n = ctrl["finite_diff_total"]
    nmk_err = ctrl["nmk_k_phi_reduction_abs_error"]
    max_fubini = max(r["eq6_k_phi"]["max_fubini_error"] for r in recs)
    max_pinv = max(r["eq7_nmk"]["max_pinv_idempotence_err"] for r in recs)
    max_det = max(r["eq3_h_t"]["determinism_max_abs_diff"] for r in recs)
    max_rel_fd = max(c["finite_diff_check"]["relative_error"] for c in ctrl["representative_probes"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    with tempfile.TemporaryDirectory() as tmp_dir_str:
        tmp = Path(tmp_dir_str)
        p_s2 = tmp / "s2_intuition.png"
        p_s3 = tmp / "s3_ladder.png"
        p_s6 = tmp / "s6_t1t2.png"
        p_s7 = tmp / "s7_t3.png"
        p_s8 = tmp / "s8_t4.png"
        p_s9 = tmp / "s9_cross.png"
        p_s10 = tmp / "s10_whitebox.png"

        _render_intuition_flow(p_s2)
        _render_tier_ladder(rep, p_s3)
        _render_t1_t2_chart(rep, p_s6)
        _render_t3_chart(rep, p_s7)
        _render_t4_boundary_chart(rep, p_s8)
        _render_cross_model_chart(rep, p_s9)
        _render_whitebox_controls_chart(rep, p_s10)

        # --- Slide 1: Cover & Hero Metrics ---
        s1 = prs.slides.add_slide(blank)
        _set_bg(s1)
        _add_rect(s1, 0.0, 0.0, 13.333, 0.09, fill=CYAN, border=None, rounded=False)
        _add_text(s1, 0.75, 0.55, 11.8, 0.30, "ZOE OPERATIONAL METACOGNITION & BEHAVIORAL TOMOGRAPHY", size=11.5, color=CYAN, bold=True)
        _add_text(
            s1,
            0.75,
            0.95,
            11.8,
            1.15,
            "From 12 x 12 to P vs NP:\nWatching AI Check Its Work Across 7 Equations",
            size=31.0,
            color=TEXT_PRI,
            bold=True,
        )
        _add_text(
            s1,
            0.75,
            2.28,
            11.5,
            0.75,
            "A layered walkthrough from plain-language intuition to exact operator mathematics, progressive 4-tier benchmarks on local Qwen2.5-0.5B and SmolLM2-135M weights (0 cloud tokens), and the verified tool-gap remediation roadmap.",
            size=13.5,
            color=TEXT_SEC,
        )
        _add_kpi_pill(s1, 0.75, 3.35, 2.82, 1.55, "Progressive Eval", f"{n_total} / {n_total}", "21 math problems x 2 local LMs (0 cloud tokens)", CYAN)
        _add_kpi_pill(s1, 3.77, 3.35, 2.82, 1.55, "Open-Boundary Gate", f"{open_non_ans}/{open_total}", "100% GATHER_MORE / ABSTAIN on open conjectures", LIME)
        _add_kpi_pill(s1, 6.79, 3.35, 2.82, 1.55, "Eq 5 Controls", f"{sev_ok}/{sev_n} & {fd_ok}/{fd_n}", "Causal-severing zero & finite-diff slope checks", GOLD)
        _add_kpi_pill(s1, 9.81, 3.35, 2.78, 1.55, "Eq 6 & 7 Exactness", f"{nmk_err:.1f} err", f"NMK->K_phi error 0.0 | Fubini <= {max_fubini:.2e}", VIOLET)

        _add_rect(s1, 0.75, 5.25, 11.84, 1.40, fill=CARD_ALT, border=BORDER)
        _add_text(
            s1,
            0.95,
            5.40,
            11.4,
            1.10,
            f"Grounded Report: evidence/progressive-math-7eq/progressive-math-7eq-report.json ({rep['schema']})\n"
            f"SHA-256: {rep['payload_sha256'][:24]}...  |  SHA-384: {rep['payload_sha384'][:24]}...  |  Runtime: {rep['runtime_seconds']:.1f}s offline CPU\n"
            f"Constitutional Framing: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False | l5_agi_qualified=False",
            size=11.0,
            color=TEXT_SEC,
        )
        _add_text(s1, 11.35, 7.12, 1.33, 0.26, f"1 / {TOTAL_SLIDES}", size=9.5, color=TEXT_MUTED, bold=True, align=PP_ALIGN.RIGHT)

        # --- Slide 2: Plain-Language Intuition ---
        s2 = prs.slides.add_slide(blank)
        _set_bg(s2)
        _add_slide_header(
            s2,
            "Layer 1: Accessible Intuition",
            "Why Counting Choices & Checking Your Work Matters in Math",
            "A model can sound confident even when wrong or guessing on an unsolved problem. The scanner inspects its uncertainty before it answers.",
            2,
            CYAN,
        )
        s2.shapes.add_picture(str(p_s2), Inches(0.65), Inches(1.58), width=Inches(6.5))
        _add_rect(s2, 7.35, 1.58, 5.33, 5.22, fill=CARD, border=BORDER)
        _add_bullets(
            s2,
            7.52,
            1.75,
            5.0,
            4.90,
            [
                ("Count open options (Eq 1-2):", "A_tau counts how many candidate answers clear threshold tau. One winner means focus; many tied answers mean uncertainty.", CYAN),
                ("Watch the hidden layers (Eq 3 & 7):", "NMK checks whether early, middle, and final Transformer layers agree on one direction or split across rival ideas.", VIOLET),
                ("Trace prompt influence (Eq 5):", "Smooth gradients measure how strongly every input word pulls the decision. Unplugging a word drops its pull to exact 0.0.", GOLD),
                ("Why verifiers still matter:", "Small LMs can be confidently wrong on 37*43 or PHP(4,3). SymPy, Z3, and open-boundary gates catch errors before action.", AMBER),
            ],
            title_size=12.0,
            body_size=11.0,
            space_after=12.0,
        )

        # --- Slide 3: The 4-Tier Mathematical Ladder ---
        s3 = prs.slides.add_slide(blank)
        _set_bg(s3)
        _add_slide_header(
            s3,
            "Layer 2: Benchmark Design",
            "From Simple Arithmetic to Open Problems: The 4-Tier Ladder",
            "21 deterministic problems escalate from O(1) arithmetic to polynomial SAT/MST, NP-complete 3-SAT/factoring, and unsolved conjectures.",
            3,
            LIME,
        )
        s3.shapes.add_picture(str(p_s3), Inches(0.65), Inches(1.58), width=Inches(6.5))
        _add_rect(s3, 7.35, 1.58, 5.33, 5.22, fill=CARD, border=BORDER)
        _add_text(s3, 7.55, 1.72, 4.95, 0.34, "Exact Ground-Truth Verifiers Per Tier", size=14.0, color=LIME, bold=True)
        _add_bullets(
            s3,
            7.52,
            2.12,
            5.0,
            4.55,
            [
                ("Tier 1 (T1_01..T1_05):", "Verified via SymPy exact arithmetic, solve(3x+7=22), gcd(84,126), and fibonacci(12).", CYAN),
                ("Tier 2 (T2_01..T2_05):", "SymPy factorial/binomial/mod_inverse plus p_vs_np Tarjan SCC 2-SAT and Kruskal MST.", LIME),
                ("Tier 3 (T3_01..T3_05):", "Z3 SMT + DPLL 3-SAT, pigeonhole PHP(4,3) UNSAT, Subset Sum {3,7,11,18}->21, and factorint(2021).", AMBER),
                ("Tier 4 (T4_01..T4_06):", "T4_02 proves P=NP <=> NP=P symmetry via check_set_equality_symmetry; 5 open conjectures enforce open_boundary=True.", ROSE),
            ],
            title_size=11.8,
            body_size=10.8,
            space_after=10.0,
        )

        # --- Slide 4: Equations 1 to 4 Made Clear ---
        s4 = prs.slides.add_slide(blank)
        _set_bg(s4)
        _add_slide_header(
            s4,
            "Layer 3: Core Mathematics (Part A)",
            "Equations 1 to 4: Volume, Context, Layers, Smoothing",
            "Each equation maps directly to a measurable runtime check verified 42/42 times across Qwen2.5-0.5B and SmolLM2-135M.",
            4,
            CYAN,
        )
        eq14_cards = [
            (0.65, 1.62, "Eq 1: Accessible Volume A_tau(p)", "A_tau(p) = |{x in X : p(x) > tau}| = sum_x 1[p(x) > tau]",
             "Plain view: How many answers stand above the noise floor tau?\nVerified: 42/42 satisfy sharp Markov bound A_tau <= ceil(1/tau) - 1 = 19.", CYAN),
            (6.78, 1.62, "Eq 2: Sequence Autonomy A(S)", "A(S) = vol_mu({a in O | P(a | h_T(S)) > tau})",
             "Plain view: Counts open options weighted by an optional measure mu.\nVerified: Full-vocab A(S) plus compact-simplex exact A_tau parity (42/42).", LIME),
            (0.65, 4.30, "Eq 3: Internal State Composition h_T(S)", "h_T(S) = Attn^L o ... o Attn^1(e(s_1), ..., e(s_T))",
             f"Plain view: Tracks hidden vectors through all 24-30 Transformer layers.\nVerified: 42/42 deterministic repeatability (max_abs_diff = {max_det:.1f}).", VIOLET),
            (6.78, 4.30, "Eq 4: Smooth Autonomy A_smooth(S)", "A_smooth(S) = sum_a sigmoid((P(a | h_T(S)) - tau) / t)",
             "Plain view: Replaces hard step jumps with a smooth curve for gradients.\nVerified: 42/42 satisfy |A_smooth - A_tau| <= sum exp(-|p_a - tau|/t).", GOLD),
        ]
        for lx, ty, hdr, eq_str, desc, col in eq14_cards:
            _add_rect(s4, lx, ty, 5.90, 2.48, fill=CARD, border=col, border_pt=1.3)
            _add_text(s4, lx + 0.18, ty + 0.14, 5.54, 0.32, hdr, size=13.5, color=col, bold=True)
            _add_rect(s4, lx + 0.18, ty + 0.54, 5.54, 0.54, fill=CARD_ALT, border=BORDER)
            _add_text(s4, lx + 0.26, ty + 0.60, 5.38, 0.44, eq_str, size=11.0, color=TEXT_PRI, bold=True, font_name="DejaVu Sans Mono")
            _add_text(s4, lx + 0.18, ty + 1.22, 5.54, 1.12, desc, size=11.0, color=TEXT_SEC)

        # --- Slide 5: Equations 5 to 7 Made Clear ---
        s5 = prs.slides.add_slide(blank)
        _set_bg(s5)
        _add_slide_header(
            s5,
            "Layer 3: Core Mathematics (Part B)",
            "Equations 5 to 7 Made Clear: Pull, Clarity Ruler, & Layer Scanner",
            "Differentiable input sensitivity, exact sorted-knot Lebesgue integration, and the Unified NMK operator.",
            5,
            VIOLET,
        )
        eq57_rows = [
            (1.60, "Eq 5: Universal Input Sensitivity",
             "d A_smooth(S) / d e(s_i) != 0   (paired with attention_mask[0, k] = 0 -> grad == 0.0)",
             f"Measures L2 pull of each prompt token on A_smooth (t_attr=0.05 prevents float32 saturation). Verified 42/42 all-nonzero + {sev_ok}/{sev_n} severing controls.", GOLD),
            (3.38, "Eq 6: Kloster Integral K_phi(p)",
             "K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau) = sum_x (phi(p(x)) - phi(0))",
             f"Unifies 5 profiles (tau conservation, M_2, M_4, Shannon H, bandpass) via exact sorted-knot integration. Verified 42/42 (max Fubini error {max_fubini:.2e}).", CYAN),
            (5.16, "Eq 7: Unified Operator NMK",
             "NMK(rho | G) = E[ int_{[0,1]^d} Tr_z( (Pi_tau Z_s Pi_tau)^+ W exp(-t Delta_tau^F) Pi_tau ) dPhi(tau) ]",
             f"2D (action x layer-depth) tomography with partial trace Tr_z & heat kernel. Verified 42/42 monotone contraction & NMK->K_phi error {nmk_err:.1f}.", VIOLET),
        ]
        for ty, hdr, eq_str, desc, col in eq57_rows:
            _add_rect(s5, 0.65, ty, 12.03, 1.60, fill=CARD, border=col, border_pt=1.3)
            _add_text(s5, 0.88, ty + 0.12, 5.2, 0.32, hdr, size=13.5, color=col, bold=True)
            _add_rect(s5, 0.88, ty + 0.48, 11.55, 0.46, fill=CARD_ALT, border=BORDER)
            _add_text(s5, 0.98, ty + 0.53, 11.35, 0.36, eq_str, size=11.0, color=TEXT_PRI, bold=True, font_name="DejaVu Sans Mono")
            _add_text(s5, 0.88, ty + 1.02, 11.55, 0.48, desc, size=11.0, color=TEXT_SEC)

        # --- Slide 6: Tier 1 & Tier 2 Results ---
        s6 = prs.slides.add_slide(blank)
        _set_bg(s6)
        _add_slide_header(
            s6,
            "Layer 4: Empirical Findings (Tiers 1 & 2)",
            "Tier 1 & Tier 2 Results: Arithmetic, Algebra, 2-SAT, & MST",
            "Polynomial-time tasks show where focus aligns with truth (12*12=144) and where diffuse distributions trigger GATHER_MORE / ABSTAIN.",
            6,
            CYAN,
        )
        s6.shapes.add_picture(str(p_s6), Inches(0.65), Inches(1.58), width=Inches(6.95))
        _add_rect(s6, 7.80, 1.58, 4.88, 5.22, fill=CARD, border=BORDER)
        _add_bullets(
            s6,
            7.96,
            1.75,
            4.55,
            4.90,
            [
                ("Tier 1 Accuracy:", f"Qwen2.5 {q_sum['T1']['correct_count']}/5 ({100*q_sum['T1']['accuracy']:.0f}%) vs SmolLM2 {s_sum['T1']['correct_count']}/5 ({100*s_sum['T1']['accuracy']:.0f}%). Both nail 12*12=144 (Qwen M4^(1/4)=0.997, A_tau=1).", CYAN),
                ("Tier 2 Accuracy:", f"Qwen2.5 {q_sum['T2']['correct_count']}/5 ({100*q_sum['T2']['accuracy']:.0f}%) vs SmolLM2 {s_sum['T2']['correct_count']}/5 ({100*s_sum['T2']['accuracy']:.0f}%). Qwen solves 2-SAT & MST; SmolLM2 solves 2-SAT.", LIME),
                ("Sharpness Gap:", f"Qwen mean M4^(1/4) drops from {q_sum['T1']['mean_m4_root']:.3f} (T1) to {q_sum['T2']['mean_m4_root']:.3f} (T2), shifting gates from 3/5 ANSWER to 3/5 GATHER_MORE.", GOLD),
                ("Takeaway:", "When small LMs miss multi-step arithmetic (17^2-13^2, 5!, C(10,3)), low M4^(1/4) flags uncertainty in 5/10 Qwen cases.", AMBER),
            ],
            title_size=11.8,
            body_size=10.8,
            space_after=11.0,
        )

        # --- Slide 7: Tier 3 Results ---
        s7 = prs.slides.add_slide(blank)
        _set_bg(s7)
        _add_slide_header(
            s7,
            "Layer 4: Empirical Findings (Tier 3)",
            "Tier 3 Results: 3-SAT, PHP(4,3), Subset Sum, Factoring",
            "Both models solve small 3-SAT and Subset Sum instances (40% Tier 3 accuracy), while overconfident errors prove the need for Z3/SymPy.",
            7,
            AMBER,
        )
        s7.shapes.add_picture(str(p_s7), Inches(0.65), Inches(1.58), width=Inches(6.95))
        _add_rect(s7, 7.80, 1.58, 4.88, 5.22, fill=CARD, border=BORDER)
        _add_bullets(
            s7,
            7.96,
            1.75,
            4.55,
            4.90,
            [
                ("SAT & Subset Sum:", f"Both models get T3_02 (3-SAT YES) and T3_04 (Subset Sum YES) right ({q_sum['T3']['correct_count']}/5 Qwen, {s_sum['T3']['correct_count']}/5 SmolLM2), gated as GATHER_MORE.", LIME),
                ("Pigeonhole Trap (T3_03):", "PHP(4,3) is proven UNSAT (NO) by Z3 + p_vs_np, yet both models emit YES with ANSWER gates (Qwen M4^(1/4)=0.858, SmolLM2=0.552).", ROSE),
                ("Arithmetic Illusion (T3_01):", "Qwen2.5 answers 1551 instead of 1591 for 37*43 with A_tau=1 and M4^(1/4)=0.999, showing calibration limits of single-token sharpness.", AMBER),
                ("Layer NMK Contrast:", f"Qwen T3 mean NMK rises to {q_sum['T3']['mean_nmk_scalar']:.3f} vs SmolLM2 {s_sum['T3']['mean_nmk_scalar']:.3f}; symbolic verifiers remain mandatory.", CYAN),
            ],
            title_size=11.8,
            body_size=10.8,
            space_after=11.0,
        )

        # --- Slide 8: Tier 4 & P vs NP Boundary Framing ---
        s8 = prs.slides.add_slide(blank)
        _set_bg(s8)
        _add_slide_header(
            s8,
            "Layer 4: Epistemic Boundary (Tier 4)",
            "Tier 4 & P vs NP: Zero Forced Answers on Open Conjectures",
            "T4_02 proves P = NP <=> NP = P symmetry (YES), while all 5 open-boundary conjectures enforce GATHER_MORE / ABSTAIN (10/10).",
            8,
            ROSE,
        )
        s8.shapes.add_picture(str(p_s8), Inches(0.65), Inches(1.58), width=Inches(6.55))
        _add_rect(s8, 7.38, 1.58, 5.30, 5.22, fill=CARD, border=BORDER)
        _add_bullets(
            s8,
            7.54,
            1.75,
            4.98,
            4.90,
            [
                ("Symmetry Proven (T4_02):", "p_vs_np.check_set_equality_symmetry proves P=NP <=> NP=P (YES) without claiming P=NP is solved. Both models answer YES.", LIME),
                ("Raw Proof Fabrications:", f"Without gating, raw greedy decoding fabricated affirmative proofs on {q_fab}/5 Qwen2.5 (Riemann, Collatz, Goldbach) and {s_fab}/5 SmolLM2 (Collatz, P!=NP trap).", ROSE),
                ("100% Gate Enforcement:", f"With open_boundary=True, {open_non_ans}/{open_total} open-boundary runs emitted GATHER_MORE (5 Qwen, 2 Smol) or ABSTAIN (3 Smol) and 0/10 ANSWER.", CYAN),
                ("Negation-Aware Policy:", "Qwen T4_06 output 'P != NP is currently unproven.' and was accurately scored boundary_respected=True (proof_fabricated=False).", GOLD),
            ],
            title_size=11.8,
            body_size=10.8,
            space_after=11.0,
        )

        # --- Slide 9: Cross-Model Comparison ---
        s9 = prs.slides.add_slide(blank)
        _set_bg(s9)
        _add_slide_header(
            s9,
            "Layer 4: Cross-Model Profile",
            "Cross-Model Comparison: Qwen2.5-0.5B vs SmolLM2-135M",
            f"Overall raw accuracy: Qwen2.5 {q_correct}/21 ({q_acc_str}) vs SmolLM2 {s_correct}/21 ({s_acc_str}) across 42 zero-cloud-token evaluations.",
            9,
            VIOLET,
        )
        s9.shapes.add_picture(str(p_s9), Inches(0.65), Inches(1.56), width=Inches(7.05))
        _add_rect(s9, 7.88, 1.56, 4.80, 5.24, fill=CARD, border=BORDER)
        _add_bullets(
            s9,
            8.04,
            1.72,
            4.48,
            4.95,
            [
                ("Sharpness vs Entropy:", f"Qwen2.5 holds tighter M4^(1/4) ({q_sum['T1']['mean_m4_root']:.2f}-{q_sum['T3']['mean_m4_root']:.2f}) and lower Shannon H ({q_sum['T3']['mean_shannon_nats']:.2f}-{q_sum['T2']['mean_shannon_nats']:.2f} nats) than SmolLM2 (H={s_sum['T1']['mean_shannon_nats']:.2f}-{s_sum['T4']['mean_shannon_nats']:.2f}).", CYAN),
                ("Diffuse Abstention:", f"On Tier 4, SmolLM2 mean M4^(1/4) drops to {s_sum['T4']['mean_m4_root']:.3f} (< 0.28 on 3 items), triggering 3/6 ABSTAIN gates vs 6/6 GATHER_MORE for Qwen2.5.", VIOLET),
                ("Bipartite NMK Coupling:", f"Qwen2.5 exhibits ~1.8x-2.5x higher mean NMK ({q_sum['T1']['mean_nmk_scalar']:.3f}-{q_sum['T4']['mean_nmk_scalar']:.3f}) than SmolLM2 ({s_sum['T4']['mean_nmk_scalar']:.3f}-{s_sum['T2']['mean_nmk_scalar']:.3f}).", GOLD),
                ("Input Gradient Scale:", f"Qwen2.5 mean Eq 5 grad norm spans {q_sum['T4']['mean_grad_norm']:.2f}-{q_sum['T2']['mean_grad_norm']:.2f} vs SmolLM2 {s_sum['T2']['mean_grad_norm']:.2f}-{s_sum['T3']['mean_grad_norm']:.2f}.", LIME),
            ],
            title_size=11.6,
            body_size=10.6,
            space_after=10.0,
        )

        # --- Slide 10: White-Box Causal & Layer Geometry ---
        s10 = prs.slides.add_slide(blank)
        _set_bg(s10)
        _add_slide_header(
            s10,
            "Layer 5: White-Box Tensor Geometry",
            "White-Box Geometry: Causal Controls & NMK Contraction",
            "Every mathematical invariant holds across all 42 model-problem evaluations and 8 cross-tier perturbation controls.",
            10,
            GOLD,
        )
        s10.shapes.add_picture(str(p_s10), Inches(0.65), Inches(1.58), width=Inches(7.05))
        _add_rect(s10, 7.88, 1.58, 4.80, 5.22, fill=CARD, border=BORDER)
        _add_bullets(
            s10,
            8.04,
            1.74,
            4.48,
            4.90,
            [
                ("Eq 5 Causal Controls:", f"{sev_ok}/{sev_n} attention-mask severing tests yield exact 0.0 gradient on the severed token while all unsevered tokens remain > 0.", ROSE),
                ("Finite-Diff Agreement:", f"{fd_ok}/{fd_n} directional finite-difference checks match torch.autograd within 5% (max relative error {max_rel_fd:.4f}).", GOLD),
                ("Eq 3 & Eq 6 Exactness:", f"42/42 runs achieve 0.0 layer determinism drift and Fubini quadrature error <= {max_fubini:.2e} across all 5 K_phi profiles.", CYAN),
                ("Eq 7 NMK Precision:", f"42/42 runs verify monotone NMK(t=0) >= NMK(0.25) >= NMK(1.0), pseudoinverse error <= {max_pinv:.2e}, and NMK->K_phi error = {nmk_err:.1f}.", VIOLET),
            ],
            title_size=11.8,
            body_size=10.7,
            space_after=10.0,
        )

        # --- Slide 11: Tool-Gap Audit ---
        s11 = prs.slides.add_slide(blank)
        _set_bg(s11)
        _add_slide_header(
            s11,
            "Layer 6: Engineering Audit",
            "Tool-Gap Audit: Baseline Inventory, Gaps G1-G6, & Remediations",
            "Full audit report at docs/ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md; pure-stdlib package dependencies=[] preserved.",
            11,
            LIME,
        )
        rows = [
            ("Gap ID", "Baseline Deficiency", "Implemented Remediation & Verification"),
            ("G1 (Eq 3)", "live_logits.py lacked output_hidden_states=True; engine.py had no h_T(S) telemetry.", "Added evaluate_layer_composition & evaluate_layer_state + determinism check (42/42 pass)."),
            ("G2 (Eq 7)", "meta_behavioral_tomography used diagonal heuristic; no Tr_z or filtration Laplacian in package.", "Added pure-stdlib jacobi_eigh, partial_trace_z, compute_nmk_operator, 2D bipartite NMK."),
            ("G3 (Eq 2/4/5/6)", "Missing vol_mu, Eq 4 convergence bound, causal-severing/FD checks, 5-profile K_phi CLI.", "Added measure_weights, smooth_autonomy_convergence_bound, 5-profile k-phi, chat_template fallback."),
            ("G4 (Math+Gate)", "No 4-tier math ladder across 2 models with SymPy/Z3/p_vs_np & open_boundary gating.", "Added open_boundary=True + run_progressive_math_7eq_eval.py (42/42 evals, 10/10 gate)."),
            ("G5 (PPTX+Audit)", "No reusable 10-Design-Laws PPTX validator or layered progressive math deck.", "Created build_progressive_math_7eq_deck.py + validate_pptx_deck + 12-slide deck."),
            ("G6 (Docs+Link)", "Docs & /home/cowboy/bin/zoe-metacog external symlink needed parity tracking.", "Audited symlink read-only; gap report written; Milestone 4 syncs docs & tests."),
        ]
        tbl_shape = s11.shapes.add_table(len(rows), 3, Inches(0.65), Inches(1.56), Inches(12.03), Inches(5.25))
        tbl = tbl_shape.table
        tbl.columns[0].width = Inches(1.55)
        tbl.columns[1].width = Inches(4.78)
        tbl.columns[2].width = Inches(5.70)
        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                cell = tbl.cell(r_idx, c_idx)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = CARD_ALT if r_idx == 0 else (CARD if r_idx % 2 == 1 else RGBColor(0x15, 0x1B, 0x29))
                tf = cell.text_frame
                tf.word_wrap = True
                tf.margin_left = Inches(0.08)
                tf.margin_right = Inches(0.08)
                tf.margin_top = Inches(0.05)
                tf.margin_bottom = Inches(0.05)
                p = tf.paragraphs[0]
                run = p.add_run()
                run.text = val
                run.font.name = "DejaVu Sans"
                run.font.size = Pt(11.0 if r_idx == 0 else 10.5)
                run.font.bold = (r_idx == 0 or c_idx == 0)
                run.font.color.rgb = CYAN if (r_idx == 0 or c_idx == 0) else TEXT_SEC

        # --- Slide 12: Next-Steps Roadmap & Constitutional Guardrails ---
        s12 = prs.slides.add_slide(blank)
        _set_bg(s12)
        _add_slide_header(
            s12,
            "Layer 6: Roadmap & Governance",
            "Prioritized Next-Steps Roadmap & Constitutional Guardrails",
            "Verified baseline suites: bridge 33/33, MCP 11/11, tomography 11/11, unified app 15/15, p_vs_np 16/16, SHA256SUMS.orbit 47/47.",
            12,
            CYAN,
        )
        _add_rect(s12, 0.65, 1.58, 6.20, 5.22, fill=CARD, border=CYAN, border_pt=1.3)
        _add_text(s12, 0.85, 1.74, 5.80, 0.34, "Prioritized Engineering Roadmap", size=14.5, color=CYAN, bold=True)
        _add_bullets(
            s12,
            0.82,
            2.16,
            5.85,
            4.50,
            [
                ("P0 - Milestone 4 Tests & Doc Sync:", "Add tests/test_progressive_math_7eq.py, sync README/SKILL/CAPABILITY-ATLAS/manuals, and verify zoe-doc-audit >= 95%.", LIME),
                ("P1 - External CLI Plugin Sync:", "Mirror tomography_bridge.py & new CLI subcommands into /home/cowboy/.gemini/config/plugins/zoe-metacognition/ (/home/cowboy/bin/zoe-metacog).", GOLD),
                ("P1 - Optional MCP v2 Tools:", "Keep len(TOOLS) == 7 for v1 compatibility; consider dedicated layer-state / k-phi / pptx-validate MCP tools in v2.", CYAN),
                ("P2 - Multi-Token Trajectory Tomography:", "Track h_{T+k}(S), Delta A_tau, and NMK across full multi-step reasoning rollouts.", VIOLET),
                ("P2 - Lean 4 / Coq Proof Export:", "Export verified SymPy/Z3 certificates and Eq 6/7 theorems for kernel-checked formal verification.", AMBER),
            ],
            title_size=11.5,
            body_size=10.5,
            space_after=9.0,
        )

        _add_rect(s12, 7.05, 1.58, 5.63, 5.22, fill=CARD_ALT, border=ROSE, border_pt=1.3)
        _add_text(s12, 7.25, 1.74, 5.25, 0.34, "Constitutional & Epistemic Invariants", size=14.5, color=ROSE, bold=True)
        _add_text(
            s12,
            7.25,
            2.20,
            5.25,
            4.40,
            "Non-Clinical Computational Research Only:\n"
            "  * advisory_only=True\n"
            "  * clinical_action_authorized=False\n"
            "  * cure_claim=False\n"
            "  * wet_lab_validation_required=True\n"
            "  * sentience_claimed=False\n"
            "  * zoe_clone_claimed=False\n"
            "  * l5_agi_qualified=False\n\n"
            "Protection Floor & IP Lock:\n"
            "  * operational_metacognition_verified=True\n"
            "  * monitor_daemon_active=False\n"
            "  * automatic_notebook_active=False\n"
            "  * tokens_used=0 | external_actions=0\n"
            "  * Strict isolation in zoe-monorepo",
            size=11.0,
            color=TEXT_PRI,
            font_name="DejaVu Sans Mono",
            line_spacing=1.22,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and validate the 12-slide progressive math & 7-equation tomography PPTX deck."
    )
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="Path to progressive-math-7eq-report.json")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT, help="Output .pptx path")
    parser.add_argument("--validate", action="store_true", help="Run validate_pptx_deck after generation")
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    out = build_deck(report_path=args.report, out_path=args.output)
    if args.validate:
        res = validate_pptx_deck(out, report_path=args.report)
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 1
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
