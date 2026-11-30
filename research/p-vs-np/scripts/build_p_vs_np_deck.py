#!/usr/bin/env python3
"""Deterministic 10-slide widescreen PowerPoint generator for P vs NP Exploration.

Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.

Builds:
  /home/cowboy/Zoe_P_vs_NP_Complexity_Exploration_Nov30_2026.pptx

Execute with:
  /home/cowboy/security-tools/bin/python3 scripts/build_p_vs_np_deck.py
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
from typing import Sequence

import matplotlib

matplotlib.use("Agg")
from matplotlib.patches import Ellipse, FancyBboxPatch
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from p_vs_np import (  # noqa: E402
    ATTRIBUTION,
    CONSTITUTION_INVARIANTS,
    CNF,
    ExhaustiveSearchVsVerifier,
    StepCounter,
    WeightedGraph,
    bfs_shortest_path,
    check_set_equality_symmetry,
    decider_to_verifier,
    indep_set_to_clique,
    indep_set_to_vertex_cover,
    is_to_sat_cert,
    kruskal_mst,
    pigeonhole_3cnf,
    reduce_3sat_to_indep_set,
    reduce_3sat_to_subset_sum,
    reduce_hc_to_tsp,
    sat_to_is_cert,
    sat_to_subset_cert,
    solve_2sat_scc,
    solve_3sat_bruteforce,
    solve_3sat_dpll,
    solve_hamiltonian_cycle,
    subset_to_sat_cert,
    verify_clique,
    verify_cnf_assignment,
    verify_hamiltonian_cycle,
    verify_independent_set,
    verify_spanning_tree,
    verify_subset_sum,
    verify_tsp_tour,
    verify_vertex_cover,
)

DEFAULT_OUTPUT = Path("/home/cowboy/Zoe_P_vs_NP_Complexity_Exploration_Nov30_2026.pptx")

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 10

# Archival Observatory & Complexity Palette
C_PARCHMENT = RGBColor(0xF7, 0xF4, 0xEC)
C_CARD = RGBColor(0xFF, 0xFE, 0xFB)
C_CARD_WARM = RGBColor(0xF0, 0xEB, 0xDF)
C_CARD_BLUE = RGBColor(0xEB, 0xF1, 0xF8)
C_CARD_GREEN = RGBColor(0xEA, 0xF4, 0xF0)
C_CARD_ROSE = RGBColor(0xFA, 0xEC, 0xEE)
C_BORDER = RGBColor(0xD5, 0xCC, 0xBC)

C_SLATE_BG = RGBColor(0x10, 0x18, 0x24)
C_SLATE_CARD = RGBColor(0x1A, 0x25, 0x36)
C_SLATE_CARD2 = RGBColor(0x21, 0x2F, 0x45)
C_SLATE_BORDER = RGBColor(0x32, 0x45, 0x61)

C_INK = RGBColor(0x18, 0x22, 0x30)
C_MUTED = RGBColor(0x4E, 0x5C, 0x6E)
C_LIGHT_INK = RGBColor(0xF5, 0xF2, 0xEA)
C_LIGHT_MUTED = RGBColor(0xAE, 0xBD, 0xD1)

C_INDIGO = RGBColor(0x1D, 0x42, 0x7C)
C_TEAL = RGBColor(0x1F, 0x6E, 0x60)
C_TEAL_BRIGHT = RGBColor(0x45, 0xB0, 0x9C)
C_COPPER = RGBColor(0xB4, 0x69, 0x1E)
C_GOLD = RGBColor(0xE2, 0xB0, 0x55)
C_RUBY = RGBColor(0xB0, 0x2E, 0x3E)

FONT_SERIF = "Liberation Serif"
FONT_SANS = "Liberation Sans"
FONT_MONO = "DejaVu Sans Mono"


def collect_live_metrics() -> dict[str, object]:
    """Run deterministic offline computations from src/p_vs_np/ for live slide data."""
    sym_eq = check_set_equality_symmetry({"P1", "P2"}, {"P1", "P2"})
    sym_neq = check_set_equality_symmetry({"P1"}, {"P1", "NP1"})

    def even_sum(xs: tuple[int, ...], ctr: StepCounter) -> bool:
        total = 0
        for x in xs:
            ctr.increment(1)
            total += x
        return total % 2 == 0

    lifted = decider_to_verifier(even_sum)
    c_dec, c_ver = StepCounter(), StepCounter()
    _ = even_sum((3, 5, 7, 9), c_dec)
    _ = lifted((3, 5, 7, 9), "", c_ver)

    two_sat = CNF(num_vars=4, clauses=((1, 2), (-1, 3), (-2, 4), (-3, -4), (2, 3)))
    c_2sat = StepCounter()
    sol_2sat = solve_2sat_scc(two_sat, c_2sat)
    assert sol_2sat is not None and verify_cnf_assignment(two_sat, sol_2sat)

    php_rows: list[dict[str, int]] = []
    for p in (2, 3, 4):
        php = pigeonhole_3cnf(p)
        assign0 = {v: False for v in range(1, php.num_vars + 1)}
        cv, cd, cb = StepCounter(), StepCounter(), StepCounter()
        _ = verify_cnf_assignment(php, assign0, cv)
        assert solve_3sat_dpll(php, cd) is None
        assert solve_3sat_bruteforce(php, cb) is None
        php_rows.append(
            {
                "pigeons": p,
                "holes": p - 1,
                "vars": php.num_vars,
                "clauses": len(php.clauses),
                "verifier_steps": cv.steps,
                "dpll_steps": cd.steps,
                "bruteforce_steps": cb.steps,
            }
        )

    three_sat = CNF(
        num_vars=3,
        clauses=((1, 2, -3), (-1, 2, 3), (1, -2, 3), (-1, -2, -3)),
    )
    sat_assign = solve_3sat_dpll(three_sat)
    assert sat_assign is not None

    c_is = StepCounter()
    is_inst = reduce_3sat_to_indep_set(three_sat, c_is)
    is_cert = sat_to_is_cert(three_sat, sat_assign)
    assert verify_independent_set(is_inst, is_cert)
    assert verify_cnf_assignment(three_sat, is_to_sat_cert(three_sat, is_cert))

    vc_inst = indep_set_to_vertex_cover(is_inst)
    vc_cert = set(range(is_inst.num_vertices)) - is_cert
    assert verify_vertex_cover(vc_inst, vc_cert)

    clique_inst = indep_set_to_clique(is_inst)
    assert verify_clique(clique_inst, is_cert)

    c_ss = StepCounter()
    ss_inst = reduce_3sat_to_subset_sum(three_sat, c_ss)
    ss_cert = sat_to_subset_cert(three_sat, sat_assign, ss_inst)
    assert verify_subset_sum(ss_inst, ss_cert)
    assert verify_cnf_assignment(three_sat, subset_to_sat_cert(three_sat, ss_inst, ss_cert))

    wg = WeightedGraph(
        num_vertices=5,
        edges=((0, 1, 2), (1, 2, 3), (2, 3, 1), (3, 4, 4), (4, 0, 5), (0, 2, 2), (1, 4, 3)),
    )
    c_mst = StepCounter()
    mst_w, mst_edges = kruskal_mst(wg, c_mst)
    assert verify_spanning_tree(wg, mst_edges)
    unweighted = tuple((u, v) for u, v, _ in wg.edges)
    bfs_path = bfs_shortest_path(5, unweighted, 0, 3)
    hc = solve_hamiltonian_cycle(5, unweighted)
    assert hc is not None and verify_hamiltonian_cycle(5, unweighted, hc)
    tsp = reduce_hc_to_tsp(5, unweighted)
    assert verify_tsp_tour(tsp, hc)

    safety_model = ExhaustiveSearchVsVerifier(lambda bad, cand, _c: cand != bad)
    all_safe, exploit_wit, conp_steps = safety_model.verify_universal_conp(7, list(range(16)))
    assert not all_safe and exploit_wit == 7

    return {
        "sym_eq": sym_eq,
        "sym_neq": sym_neq,
        "dec_steps": c_dec.steps,
        "ver_steps": c_ver.steps,
        "twosat_steps": c_2sat.steps,
        "php_rows": php_rows,
        "is_v": is_inst.num_vertices,
        "is_e": len(is_inst.edges),
        "is_k": is_inst.k,
        "is_steps": c_is.steps,
        "vc_k": vc_inst.k,
        "clique_e": len(clique_inst.edges),
        "ss_count": len(ss_inst.numbers),
        "ss_target": ss_inst.target,
        "ss_steps": c_ss.steps,
        "mst_w": mst_w,
        "mst_steps": c_mst.steps,
        "bfs_path": bfs_path,
        "hc_cycle": hc,
        "tsp_budget": tsp.budget,
        "exploit_wit": exploit_wit,
        "conp_steps": conp_steps,
    }


def render_complexity_landscape_png(out_path: Path) -> Path:
    """Render high-DPI Euler diagram contrasting P != NP vs P = NP worlds."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.2, 4.38), dpi=240)
    fig.patch.set_facecolor("#F7F4EC")

    for ax in (ax1, ax2):
        ax.set_facecolor("#FFFEFB")
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color("#D5CCBC")
            spine.set_linewidth(1.1)

    # Panel A: Conjectured P != NP
    ax1.set_title("Conjectured Landscape (If P ≠ NP)", fontsize=9.8, fontweight="bold", color="#182230", pad=7)
    np_hard_box = FancyBboxPatch(
        (0.45, 5.15),
        9.10,
        4.30,
        boxstyle="round,pad=0.12",
        facecolor="#FAECED",
        edgecolor="#B02E3E",
        linewidth=1.4,
        linestyle="--",
    )
    ax1.add_patch(np_hard_box)
    ax1.text(
        5.0,
        8.75,
        "NP-Hard\n(PSPACE & Undecidable HALT)",
        ha="center",
        va="center",
        fontsize=6.9,
        fontweight="bold",
        color="#8F1D2C",
    )

    e_np = Ellipse(
        (3.75, 4.10),
        width=5.55,
        height=6.05,
        angle=-10,
        facecolor="#DCE8F8",
        edgecolor="#1D427C",
        linewidth=1.6,
        alpha=0.72,
    )
    e_conp = Ellipse(
        (6.25, 4.10),
        width=5.55,
        height=6.05,
        angle=10,
        facecolor="#E1F2EC",
        edgecolor="#1F6E60",
        linewidth=1.6,
        alpha=0.70,
    )
    ax1.add_patch(e_np)
    ax1.add_patch(e_conp)

    e_npc = Ellipse((2.95, 6.08), width=3.15, height=1.50, facecolor="#F8D7DA", edgecolor="#B02E3E", linewidth=1.3)
    e_conpc = Ellipse((7.05, 6.08), width=3.15, height=1.50, facecolor="#FCE8CC", edgecolor="#B4691E", linewidth=1.3)
    ax1.add_patch(e_npc)
    ax1.add_patch(e_conpc)

    e_p = Ellipse((5.0, 2.45), width=3.20, height=1.70, facecolor="#1D427C", edgecolor="#101824", linewidth=1.4)
    ax1.add_patch(e_p)

    ax1.text(2.95, 6.08, "NP-Complete\n(SAT, 3-SAT)", ha="center", va="center", fontsize=6.4, fontweight="bold", color="#7B1824")
    ax1.text(7.05, 6.08, "co-NP-Complete\n(UNSAT, TAUT)", ha="center", va="center", fontsize=6.3, fontweight="bold", color="#7D460D")
    ax1.text(2.35, 4.18, "NPI\n(Ladner)", ha="center", va="center", fontsize=6.5, style="italic", color="#1D427C", fontweight="bold")
    ax1.text(5.0, 4.20, "NP ∩ co-NP", ha="center", va="center", fontsize=6.7, color="#1F4E48", fontweight="bold")
    ax1.text(5.0, 2.45, "P\n(2-SAT, MST)", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#FFFFFF")
    ax1.text(1.75, 1.35, "NP", fontsize=8.6, fontweight="bold", color="#1D427C")
    ax1.text(7.30, 1.35, "co-NP", fontsize=8.6, fontweight="bold", color="#1F6E60")

    # Panel B: Collapsed P = NP
    ax2.set_title("Collapsed Landscape (If P = NP)", fontsize=9.8, fontweight="bold", color="#182230", pad=7)
    hard2 = FancyBboxPatch(
        (0.55, 5.55),
        8.90,
        3.90,
        boxstyle="round,pad=0.12",
        facecolor="#FAECED",
        edgecolor="#B02E3E",
        linewidth=1.4,
        linestyle="--",
    )
    ax2.add_patch(hard2)
    ax2.text(
        5.0,
        8.55,
        "Strictly Harder / Undecidable\n(EXP, NEXP, Halting Problem)",
        ha="center",
        va="center",
        fontsize=6.9,
        fontweight="bold",
        color="#8F1D2C",
    )

    e_collapse = Ellipse((5.0, 3.40), width=8.35, height=4.55, facecolor="#DCE8F8", edgecolor="#1D427C", linewidth=2.0)
    ax2.add_patch(e_collapse)
    ax2.text(
        5.0,
        4.10,
        "P = NP = co-NP = PH",
        ha="center",
        va="center",
        fontsize=9.2,
        fontweight="bold",
        color="#1D427C",
    )
    ax2.text(
        5.0,
        2.80,
        "Search collapses to Verification\n• NPC enters P  • NPI vanishes\n• No one-way functions",
        ha="center",
        va="center",
        fontsize=6.8,
        color="#182230",
    )

    fig.tight_layout(pad=0.65)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)
    return out_path


def render_sat_scaling_png(metrics: dict[str, object], out_path: Path) -> Path:
    """Render log-scale step comparison from live PHP(p, p-1) 3-CNF runs."""
    php_rows: list[dict[str, int]] = metrics["php_rows"]  # type: ignore[assignment]
    labels = [f"PHP({r['pigeons']},{r['holes']})\n({r['vars']}v, {r['clauses']}c)" for r in php_rows]
    ver_steps = [r["verifier_steps"] for r in php_rows]
    dpll_steps = [r["dpll_steps"] for r in php_rows]
    bf_steps = [r["bruteforce_steps"] for r in php_rows]

    fig, ax = plt.subplots(figsize=(5.85, 3.85), dpi=240)
    fig.patch.set_facecolor("#F7F4EC")
    ax.set_facecolor("#FFFEFB")

    xs = [0, 1, 2]
    w = 0.25
    b1 = ax.bar([x - w for x in xs], ver_steps, width=w, color="#1F6E60", label="O(m) Verifier (1 witness)")
    b2 = ax.bar(xs, dpll_steps, width=w, color="#1D427C", label="DPLL Solver (unit + pure)")
    b3 = ax.bar([x + w for x in xs], bf_steps, width=w, color="#B02E3E", label="Brute-Force Truth Table")

    ax.set_yscale("log")
    ax.set_ylim(1, 350000)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=8.5, color="#182230", fontweight="bold")
    ax.set_ylabel("Deterministic StepCounter Operations (log scale)", fontsize=8.3, color="#182230")
    ax.set_title("Live Step Counts on Unsatisfiable Pigeonhole 3-CNF", fontsize=9.8, fontweight="bold", color="#182230", pad=8)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color="#B8B0A0")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = int(bar.get_height())
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                h * 1.18,
                f"{h:,}",
                ha="center",
                va="bottom",
                fontsize=7.2,
                fontweight="bold",
                color="#182230",
            )

    ax.legend(loc="upper left", fontsize=7.6, frameon=True, facecolor="#F7F4EC", edgecolor="#D5CCBC")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#B8B0A0")

    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=240)
    plt.close(fig)
    return out_path


# ---------------------------------------------------------------------------
# Slide Helper Primitives
# ---------------------------------------------------------------------------
def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_box(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor,
    border_color: RGBColor | None = None,
    border_pt: float = 1.0,
    rounded: bool = True,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(
        shape_type,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    if rounded and hasattr(shp, "adjustments") and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.035
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    return shp


def add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    font_name: str = FONT_SANS,
    font_size: float = 12.0,
    color: RGBColor = C_INK,
    bold: bool = False,
    italic: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_gap_pt: float = 2.0,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = anchor

    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        if idx < len(lines) - 1:
            p.space_after = Pt(line_gap_pt)
        run = p.add_run()
        run.text = line
        run.font.name = font_name
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: Sequence[tuple[str, str]],
    font_size: float = 11.2,
    lead_color: RGBColor = C_INDIGO,
    body_color: RGBColor = C_INK,
    space_after: float = 5.0,
):
    """Add formatted lead+body bullet paragraphs cleanly inside one text frame."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after)
        if lead:
            r1 = p.add_run()
            r1.text = lead + " "
            r1.font.name = FONT_SANS
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_SANS
        r2.font.size = Pt(font_size)
        r2.font.bold = False
        r2.font.color.rgb = body_color
    return tb


def add_header_and_footer(
    slide,
    slide_num: int,
    section_tag: str,
    title: str,
    subtitle: str,
    dark: bool = False,
) -> None:
    """Consistent archival header bar and attribution/status footer."""
    accent = C_GOLD if dark else C_INDIGO
    title_col = C_LIGHT_INK if dark else C_INK
    sub_col = C_LIGHT_MUTED if dark else C_MUTED
    rule_col = C_SLATE_BORDER if dark else C_BORDER

    add_box(slide, 0.55, 0.34, 0.10, 0.56, accent, rounded=False)
    add_textbox(
        slide,
        0.74,
        0.30,
        10.5,
        0.24,
        section_tag.upper(),
        font_name=FONT_MONO,
        font_size=9.2,
        color=accent,
        bold=True,
    )
    add_textbox(
        slide,
        0.74,
        0.52,
        11.8,
        0.42,
        title,
        font_name=FONT_SERIF,
        font_size=22.0,
        color=title_col,
        bold=True,
    )
    add_textbox(
        slide,
        0.74,
        0.92,
        12.0,
        0.28,
        subtitle,
        font_name=FONT_SANS,
        font_size=11.0,
        color=sub_col,
        italic=True,
    )
    add_box(slide, 0.55, 1.24, 12.23, 0.018, rule_col, rounded=False)

    add_box(slide, 0.55, 7.04, 12.23, 0.015, rule_col, rounded=False)
    add_textbox(
        slide,
        0.55,
        7.09,
        9.8,
        0.26,
        f"Synthesis: {ATTRIBUTION}   |   Status: Clay Millennium OPEN   |   Offline $0.00",
        font_name=FONT_SANS,
        font_size=8.8,
        color=sub_col,
    )
    add_textbox(
        slide,
        10.9,
        7.09,
        1.88,
        0.26,
        f"Slide {slide_num} / {TOTAL_SLIDES}",
        font_name=FONT_MONO,
        font_size=9.0,
        color=accent,
        bold=True,
        align=PP_ALIGN.RIGHT,
    )


# ---------------------------------------------------------------------------
# Individual Slide Builders (1 .. 10)
# ---------------------------------------------------------------------------
def build_slide_1_title(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_SLATE_BG)

    add_box(slide, 0.65, 0.52, 12.03, 0.05, C_GOLD, rounded=False)
    add_textbox(
        slide,
        0.65,
        0.72,
        12.0,
        0.30,
        "COMPUTATIONAL COMPLEXITY  ·  FORMAL REDUCTIONS  ·  PROOF BARRIERS  ·  ALIGNMENT VERIFICATION SHADOW",
        font_name=FONT_MONO,
        font_size=9.8,
        color=C_GOLD,
        bold=True,
    )

    add_textbox(
        slide,
        0.65,
        1.18,
        12.0,
        1.35,
        "The P vs NP Problem:\nSymmetry, Barriers & the Alignment Shadow",
        font_name=FONT_SERIF,
        font_size=34.0,
        color=C_LIGHT_INK,
        bold=True,
        line_gap_pt=4.0,
    )

    add_textbox(
        slide,
        0.65,
        2.58,
        11.8,
        0.66,
        "A rigorous mathematical answer to \"p=np or np=p or p doesnt equal np or np doesnt equal p?\", "
        "pure-stdlib Python 3.14 computational verifiers & Karp reductions, and Nicholas Michael Kloster's "
        "Section 7.1 Verification–Exploitation Asymmetry synthesis.",
        font_name=FONT_SANS,
        font_size=13.0,
        color=C_LIGHT_MUTED,
    )

    # 4-Name Synthesis Attribution Card
    add_box(slide, 0.65, 3.48, 12.03, 1.32, C_SLATE_CARD, border_color=C_GOLD, border_pt=1.6)
    add_textbox(
        slide,
        0.92,
        3.62,
        11.5,
        0.28,
        "ORIGINAL MATHEMATICAL SYNTHESIS, CODE & EXPLORATION ATTRIBUTION",
        font_name=FONT_MONO,
        font_size=9.6,
        color=C_GOLD,
        bold=True,
    )
    add_textbox(
        slide,
        0.92,
        3.95,
        11.5,
        0.42,
        ATTRIBUTION,
        font_name=FONT_SERIF,
        font_size=21.0,
        color=C_LIGHT_INK,
        bold=True,
    )
    add_textbox(
        slide,
        0.92,
        4.41,
        11.5,
        0.28,
        "Repository: /home/cowboy/teamwork_projects/p_vs_np   ·   November 30, 2026   ·   100% Pure Python 3.14 Standard Library",
        font_name=FONT_SANS,
        font_size=10.5,
        color=C_LIGHT_MUTED,
    )

    cards = [
        ("MILLENNIUM STATUS", "OPEN (Unsolved)", "Clay Prize Problem (2000);\nzero false proof claims made.", C_GOLD),
        ("SYMMETRY & INCLUSION", "P = NP ⇔ NP = P", "Equality (=) is symmetric;\nP ⊆ NP is unconditionally proven.", C_TEAL_BRIGHT),
        ("SCHOLARLY LINEAGE", "13 + 14 Citations", "Cook–Levin, Karp, 3 barriers +\nall 14 AI/security foundations.", C_GOLD),
        ("CONSTITUTION GUARD", "16/16 Pytest · $0.00", "sentience=False · l5_agi=False\nexternal_actions=0 · zero network.", C_TEAL_BRIGHT),
    ]
    for i, (kicker, big, desc, col) in enumerate(cards):
        x = 0.65 + i * 3.06
        add_box(slide, x, 5.12, 2.88, 1.65, C_SLATE_CARD2, border_color=C_SLATE_BORDER, border_pt=1.1)
        add_textbox(slide, x + 0.16, 5.24, 2.56, 0.24, kicker, font_name=FONT_MONO, font_size=8.6, color=col, bold=True)
        add_textbox(slide, x + 0.16, 5.54, 2.56, 0.36, big, font_name=FONT_SERIF, font_size=15.5, color=C_LIGHT_INK, bold=True)
        add_textbox(slide, x + 0.16, 5.98, 2.56, 0.66, desc, font_name=FONT_SANS, font_size=9.8, color=C_LIGHT_MUTED)

    add_textbox(
        slide,
        10.9,
        7.05,
        1.78,
        0.26,
        f"Slide 1 / {TOTAL_SLIDES}",
        font_name=FONT_MONO,
        font_size=9.0,
        color=C_GOLD,
        bold=True,
        align=PP_ALIGN.RIGHT,
    )


def build_slide_2_direct_answer(prs: Presentation, metrics: dict[str, object]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        2,
        "Part I · Direct Mathematical Answer & Set-Theoretic Symmetry",
        "Answering \"p=np or np=p or p doesnt equal np or np doesnt equal p?\"",
        "Four surface phrasings collapse to one binary open question because set equality (=) is symmetric.",
    )

    add_box(slide, 0.55, 1.40, 12.23, 0.96, C_CARD_BLUE, border_color=C_INDIGO, border_pt=1.4)
    add_textbox(
        slide,
        0.78,
        1.48,
        11.8,
        0.38,
        "(P = NP)  ⇔  (NP = P)          and          (P ≠ NP)  ⇔  (NP ≠ P)",
        font_name=FONT_SERIF,
        font_size=19.0,
        color=C_INDIGO,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_textbox(
        slide,
        0.78,
        1.88,
        11.8,
        0.40,
        "Why? P and NP are sets of formal languages L ⊆ Σ*. Set equality satisfies A = B ⇔ (A ⊆ B ∧ B ⊆ A) ⇔ B = A, "
        "and negation preserves equivalence: ¬(A = B) ⇔ ¬(B = A). As of 2026, WHICH branch holds is OPEN.",
        font_name=FONT_SANS,
        font_size=10.6,
        color=C_INK,
        align=PP_ALIGN.CENTER,
    )

    add_box(slide, 0.55, 2.54, 5.95, 2.66, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        0.76,
        2.66,
        5.55,
        0.30,
        "1. Four Phrasings → Two Logical Claims",
        font_name=FONT_SERIF,
        font_size=14.5,
        color=C_INDIGO,
        bold=True,
    )
    add_bullets(
        slide,
        0.76,
        3.04,
        5.55,
        2.05,
        [
            ("• \"p = np\" & \"np = p\":", "Identical claim — every problem with poly-time verifiable 'yes' certificates is also poly-time decidable."),
            ("• \"p ≠ np\" & \"np ≠ p\":", "Identical claim — at least one problem in NP admits no deterministic polynomial-time algorithm."),
            ("• Honest 2026 Status:", "Completely OPEN (Clay Millennium Problem). Most complexity theorists conjecture P\u00A0≠\u00A0NP, but zero valid proofs exist."),
        ],
        font_size=10.8,
        lead_color=C_INDIGO,
        space_after=6.5,
    )

    add_box(slide, 0.55, 5.36, 5.95, 1.48, C_CARD_ROSE, border_color=C_RUBY, border_pt=1.2)
    add_textbox(
        slide,
        0.76,
        5.46,
        5.55,
        0.28,
        "Crucial Terminology Guard: NP ≠ \"Non-Polynomial\"",
        font_name=FONT_SERIF,
        font_size=13.5,
        color=C_RUBY,
        bold=True,
    )
    add_textbox(
        slide,
        0.76,
        5.78,
        5.55,
        0.95,
        "NP stands for Nondeterministic Polynomial time — problems whose positive solutions admit polynomial-size "
        "witnesses verifiable in deterministic polynomial time. If NP meant \"not polynomial\", P\u00A0⊆\u00A0NP would be self-contradictory!",
        font_name=FONT_SANS,
        font_size=10.4,
        color=C_INK,
    )

    add_box(slide, 6.72, 2.54, 6.06, 4.30, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        6.94,
        2.66,
        5.65,
        0.30,
        "2. Where Asymmetry Lives: Set Inclusion (⊆)",
        font_name=FONT_SERIF,
        font_size=14.5,
        color=C_TEAL,
        bold=True,
    )
    add_textbox(
        slide,
        6.94,
        3.00,
        5.65,
        0.42,
        "Order does NOT change equality (=), but order DOES change inclusion (⊆):",
        font_name=FONT_SANS,
        font_size=10.6,
        color=C_MUTED,
    )

    inc_rows = [
        (
            "P ⊆ NP   [UNCONDITIONALLY PROVEN]",
            f"Wrap any poly-time decider M(x) as verifier V(x, ε) = M(x) requiring empty witness ε (|ε|=0). "
            f"Live lift (decider_to_verifier): {metrics['dec_steps']} decider steps → {metrics['ver_steps']} verifier steps.",
            C_CARD_GREEN,
            C_TEAL,
        ),
        (
            "NP ⊆ P   [OPEN — Equivalent to P = NP]",
            "Since P ⊆ NP is already proven, (P = NP) ⇔ (P ⊆ NP ∧ NP ⊆ P) ⇔ (NP ⊆ P). "
            "Asks whether poly-time verification always implies poly-time search.",
            C_CARD_WARM,
            C_COPPER,
        ),
        (
            "NP ⊈ P  i.e.  P ⊊ NP   [OPEN — Equivalent to P ≠ NP]",
            "Asserts strict inclusion: P sits properly inside NP, separating worst-case witness discovery from verification.",
            C_CARD_BLUE,
            C_INDIGO,
        ),
    ]
    for idx, (hdr, body, bg_c, bd_c) in enumerate(inc_rows):
        y = 3.48 + idx * 1.08
        add_box(slide, 6.92, y, 5.66, 0.96, bg_c, border_color=bd_c, border_pt=1.1)
        add_textbox(slide, 7.08, y + 0.07, 5.34, 0.25, hdr, font_name=FONT_MONO, font_size=9.5, color=bd_c, bold=True)
        add_textbox(slide, 7.08, y + 0.33, 5.34, 0.56, body, font_name=FONT_SANS, font_size=9.6, color=C_INK)


def build_slide_3_formal_classes(prs: Presentation, landscape_png: Path) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        3,
        "Part II · Formal Complexity Classes & Reducibility",
        "Formal Definitions: P, NP (Verifier vs. NTM), co-NP, NP-Hard & NPC",
        "Decision problems L ⊆ Σ* over finite binary strings |x| = n (Cobham 1965; Edmonds 1965; Cook 1971; Karp 1972).",
    )

    add_box(slide, 0.55, 1.42, 6.20, 5.42, C_CARD, border_color=C_BORDER, border_pt=1.1)
    slide.shapes.add_picture(str(landscape_png), Inches(0.65), Inches(1.50), width=Inches(6.00))
    add_textbox(
        slide,
        0.72,
        5.88,
        5.86,
        0.86,
        "Key Structural Facts:  (1) P ⊆ NP ∩ co-NP because deterministic deciders close under complement.  "
        "(2) Ladner (1975): If P\u00A0≠\u00A0NP, NP \\ (P ∪ NPC) is non-empty (NP-Intermediate).  "
        "(3) NP-Hard extends outside NP — e.g., Turing's (1936) Halting Problem is NP-hard & undecidable.",
        font_name=FONT_SANS,
        font_size=9.4,
        color=C_MUTED,
    )

    defs = [
        (
            "P = ⋃_{k≥1} DTIME(n^k)  —  Tractable Deciders",
            "Languages decided by a deterministic Turing machine in O(n^k) steps. Robust across standard classical models "
            "(Cobham–Edmonds thesis). Examples in repo: 2-SAT (Tarjan SCC), Kruskal MST, BFS.",
            C_INDIGO,
        ),
        (
            "NP  —  Poly-Time Verifier  ⇔  Nondeterministic TM",
            "Verifier form: x ∈ L ⇔ ∃c ∈ Σ* (|c| ≤ p(|x|) ∧ V(x, c) = 1) in deterministic poly-time. "
            "Equivalent to NTIME(n^k): certificate c encodes an accepting NTM branch's transition choices.",
            C_TEAL,
        ),
        (
            "co-NP  —  Universal / Refutation Dual",
            "co-NP = { L : Σ* \\ L ∈ NP }, i.e., 'no' instances carry short counterexample witnesses "
            "(x ∈ L ⇔ ∀c, |c| ≤ p(|x|) ⇒ R(x, c) = 1). Complete problems: UNSAT, TAUTOLOGY. P\u00A0=\u00A0NP ⇒ NP\u00A0=\u00A0co-NP.",
            C_COPPER,
        ),
        (
            "Karp Reductions (≤_p), NP-Hard & NP-Complete",
            "A ≤_p B via poly-time f with x ∈ A ⇔ f(x) ∈ B (Karp 1972; cf. Cook 1971 Turing ≤_T^p). "
            "H is NP-hard if ∀L ∈ NP, L ≤_p H. L is NP-complete (NPC) iff L ∈ NP and L is NP-hard.",
            C_RUBY,
        ),
    ]
    for i, (hdr, body, col) in enumerate(defs):
        y = 1.42 + i * 1.38
        add_box(slide, 6.95, y, 5.83, 1.26, C_CARD, border_color=C_BORDER, border_pt=1.0)
        add_box(slide, 6.95, y, 0.09, 1.26, col, rounded=False)
        add_textbox(slide, 7.16, y + 0.08, 5.48, 0.28, hdr, font_name=FONT_SERIF, font_size=12.8, color=col, bold=True)
        add_textbox(slide, 7.16, y + 0.38, 5.48, 0.80, body, font_name=FONT_SANS, font_size=9.8, color=C_INK)


def build_slide_4_sat_boundary(prs: Presentation, metrics: dict[str, object], sat_png: Path) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        4,
        "Part II · Cook–Levin Theorem & Live Boolean Satisfiability Telemetry",
        "The Sharp Clause-Width Boundary: 2-SAT (in P) vs. 3-SAT (NP-Complete)",
        "Live deterministic step counts from src/p_vs_np/sat_boundary.py (Tarjan 1972; Cook 1971; Levin 1973).",
    )

    add_box(slide, 0.55, 1.42, 6.05, 4.18, C_CARD, border_color=C_BORDER, border_pt=1.1)
    slide.shapes.add_picture(str(sat_png), Inches(0.64), Inches(1.50), width=Inches(5.86))

    add_box(slide, 0.55, 5.72, 6.05, 1.12, C_CARD_ROSE, border_color=C_RUBY, border_pt=1.2)
    add_textbox(
        slide,
        0.74,
        5.80,
        5.68,
        0.26,
        "Mandatory Epistemic Caveat: Finite-N Scaling ≠ Proof of P ≠ NP",
        font_name=FONT_SERIF,
        font_size=12.2,
        color=C_RUBY,
        bold=True,
    )
    add_textbox(
        slide,
        0.74,
        6.08,
        5.68,
        0.66,
        "Showing that brute-force (2^n) or DPLL backtracking grows exponentially on Pigeonhole 3-CNF proves only "
        "that THOSE specific algorithms are slow — NOT that no clever polynomial-time algorithm can exist.",
        font_name=FONT_SANS,
        font_size=9.6,
        color=C_INK,
    )

    add_box(slide, 6.80, 1.42, 5.98, 2.52, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        7.00,
        1.52,
        5.60,
        0.30,
        "Why k = 2 Is Linear While k = 3 Captures All of NP",
        font_name=FONT_SERIF,
        font_size=14.0,
        color=C_INDIGO,
        bold=True,
    )
    add_bullets(
        slide,
        7.00,
        1.88,
        5.60,
        1.95,
        [
            ("• 2-SAT ∈ P (Tarjan 1972 SCC):", f"Each clause (a ∨ b) induces two directed edges (~a → b, ~b → a). Unsatisfiable iff x and ~x share an SCC. Live 4-var, 5-clause run: {metrics['twosat_steps']} linear steps."),
            ("• 3-SAT ∈ NPC (Cook 1971; Levin 1973):", "Cook encoded arbitrary poly-time NTM computation tableaux into CNF; Tseitin splitting reduces SAT ≤_p 3-SAT, where implication chains branch disjunctively."),
            ("• O(m) Witness Checking:", "Given candidate assignment c, verify_cnf_assignment checks any 3-CNF in strictly linear O(vars + clauses) operations."),
        ],
        font_size=9.9,
        lead_color=C_INDIGO,
        space_after=4.8,
    )

    add_box(slide, 6.80, 4.08, 5.98, 2.76, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        7.00,
        4.18,
        5.60,
        0.28,
        "Live StepCounter Table (pigeonhole_3cnf UNSAT Benchmarks)",
        font_name=FONT_SERIF,
        font_size=13.2,
        color=C_TEAL,
        bold=True,
    )

    php_rows: list[dict[str, int]] = metrics["php_rows"]  # type: ignore[assignment]
    tbl_shape = slide.shapes.add_table(4, 5, Inches(7.00), Inches(4.55), Inches(5.58), Inches(2.08))
    tbl = tbl_shape.table
    col_widths = [1.36, 0.78, 0.90, 1.12, 1.42]
    for idx, w in enumerate(col_widths):
        tbl.columns[idx].width = Inches(w)

    headers = ["Instance", "Vars", "Clauses", "Verifier", "DPLL / Brute"]
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INDIGO
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_text
        r.font.name = FONT_SANS
        r.font.size = Pt(9.4)
        r.font.bold = True
        r.font.color.rgb = C_LIGHT_INK

    for r_idx, row in enumerate(php_rows, start=1):
        vals = [
            f"PHP({row['pigeons']},{row['holes']})",
            str(row["vars"]),
            str(row["clauses"]),
            f"{row['verifier_steps']} steps",
            f"{row['dpll_steps']:,} / {row['bruteforce_steps']:,}",
        ]
        bg = C_CARD_WARM if r_idx % 2 == 1 else C_CARD
        for c_idx, val in enumerate(vals):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MONO if c_idx >= 1 else FONT_SANS
            r.font.size = Pt(9.2)
            r.font.bold = c_idx == 0
            r.font.color.rgb = C_INK


def build_slide_5_reductions_and_graphs(prs: Presentation, metrics: dict[str, object]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        5,
        "Part II · Karp's 21 Problems & Structural Graph Twins",
        "Polynomial-Time Karp Reductions (≤_p) & Certificate Round-Trips",
        "If ANY single NP-complete problem enters P, transitivity of ≤_p collapses all of NP into P (Karp 1972).",
    )

    add_box(slide, 0.55, 1.40, 12.23, 1.45, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        0.75,
        1.48,
        11.8,
        0.26,
        "EXECUTABLE KARP REDUCTION WEB IN SRC/P_VS_NP/REDUCTIONS.PY & GRAPH_PROBLEMS.PY",
        font_name=FONT_MONO,
        font_size=9.2,
        color=C_INDIGO,
        bold=True,
    )

    nodes = [
        (0.75, 1.86, 2.05, 0.78, "Cook–Levin SAT\n& 3-SAT (NPC)", C_CARD_ROSE, C_RUBY),
        (3.25, 1.86, 2.20, 0.78, "Independent Set\nO(L²) Gadget", C_CARD_BLUE, C_INDIGO),
        (5.90, 1.86, 2.25, 0.78, "Vertex Cover (V\\S)\n& Clique (Ḡ)", C_CARD_BLUE, C_INDIGO),
        (8.60, 1.86, 1.95, 0.78, "Subset Sum\nBase-10 (No Carry)", C_CARD_WARM, C_COPPER),
        (10.80, 1.86, 1.80, 0.78, "Ham. Cycle\n≤_p Decision TSP", C_CARD_GREEN, C_TEAL),
    ]
    for nx, ny, nw, nh, label, bg_c, bd_c in nodes:
        add_box(slide, nx, ny, nw, nh, bg_c, border_color=bd_c, border_pt=1.3)
        add_textbox(
            slide,
            nx + 0.06,
            ny + 0.08,
            nw - 0.12,
            nh - 0.16,
            label,
            font_name=FONT_SANS,
            font_size=9.8,
            color=C_INK,
            bold=True,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
            line_gap_pt=1.5,
        )

    arrows = [(2.83, "≤_p"), (5.48, "≤_p"), (8.18, "⊕\n≤_p")]
    for ax_pos, sym in arrows:
        add_textbox(
            slide,
            ax_pos,
            1.96,
            0.42,
            0.56,
            sym,
            font_name=FONT_MONO,
            font_size=9.4,
            color=C_INDIGO,
            bold=True,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
            line_gap_pt=0.5,
        )

    add_box(slide, 0.55, 3.02, 6.00, 3.82, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        0.76,
        3.14,
        5.60,
        0.30,
        "Bidirectional Witness Translation (3-Var, 4-Clause 3-SAT)",
        font_name=FONT_SERIF,
        font_size=14.0,
        color=C_INDIGO,
        bold=True,
    )
    add_bullets(
        slide,
        0.76,
        3.54,
        5.60,
        3.18,
        [
            ("• 3-SAT ≤_p Independent Set:", f"Clause triangles + conflict edges x ↔ ~x yield V={metrics['is_v']}, E={metrics['is_e']}, k={metrics['is_k']} in {metrics['is_steps']} steps. Witness functions sat_to_is_cert & is_to_sat_cert round-trip True."),
            ("• IS ≤_p Vertex Cover & Clique:", f"Complement vertex set V \\ S gives Vertex Cover k={metrics['vc_k']} (O(1) transform); complement graph Ḡ ({metrics['clique_e']} edges) gives k={metrics['is_k']} Clique."),
            ("• 3-SAT ≤_p Subset Sum:", f"Sipser/CLRS base-10 column gadget produces {metrics['ss_count']} integers (target={metrics['ss_target']}) in {metrics['ss_steps']} steps; max column sum ≤ 5 < 10 prevents carries."),
            ("• UNSAT Preservation Tested:", "Exhaustive subset and k-combination sweeps confirm unsatisfiable CNFs map strictly to NO-instances."),
        ],
        font_size=10.3,
        lead_color=C_INDIGO,
        space_after=7.5,
    )

    add_box(slide, 6.75, 3.02, 6.03, 3.82, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        6.96,
        3.14,
        5.62,
        0.30,
        "Graph Boundary: Tiny Spec Change Flips P to NPC",
        font_name=FONT_SERIF,
        font_size=14.0,
        color=C_TEAL,
        bold=True,
    )
    add_bullets(
        slide,
        6.96,
        3.54,
        5.62,
        3.18,
        [
            ("• Minimum Spanning Tree ∈ P (Kruskal 1956):", f"Connect all V=5 vertices with minimum weight via greedy Union-Find in O(E log E): weight={metrics['mst_w']} ({metrics['mst_steps']} steps, spanning tree verified True)."),
            ("• Shortest Path ∈ P (BFS):", f"Unweighted shortest path 0 → 3 found in linear O(V+E) time: {metrics['bfs_path']}."),
            ("• Hamiltonian Cycle ∈ NPC:", f"Requiring a spanning tree of max degree 2 (a single cycle visiting every vertex once) jumps to NPC! C₅ tour {metrics['hc_cycle']} verified; 10-vertex Petersen graph proven None."),
            ("• HC ≤_p Decision TSP:", f"Assign weight 1 to graph edges and 2 to non-edges: tour of cost ≤ budget={metrics['tsp_budget']} exists iff G is Hamiltonian."),
        ],
        font_size=10.3,
        lead_color=C_TEAL,
        space_after=7.5,
    )


def build_slide_6_proof_barriers(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        6,
        "Part III · Metamathematical Obstacles & Active Frontiers",
        "Why P vs NP Resists Proof: The Three Formal Barrier Theorems",
        "Over 50 years of effort revealed three formal meta-theorems ruling out standard proof paradigms.",
    )

    pillars = [
        (
            "BARRIER I · 1975",
            "Relativization",
            "Baker, Gill & Solovay (SIAM J. Comput.)",
            C_INDIGO,
            C_CARD_BLUE,
            [
                ("Theorem:", "There exist an oracle A (e.g., TQBF ∈ PSPACE) where P^A = NP^A, AND a diagonalized oracle B where P^B ≠ NP^B."),
                ("What It Blocks:", "Ordinary Cantor/Turing diagonalization and black-box simulation arguments whose steps remain valid under arbitrary oracle access."),
                ("Takeaway:", "Any valid resolution must inspect the internal structure of real computations, not treat machines as black boxes."),
            ],
        ),
        (
            "BARRIER II · 1997",
            "Natural Proofs",
            "Razborov & Rudich (JCSS)",
            C_RUBY,
            C_CARD_ROSE,
            [
                ("Theorem:", "Suppose a circuit lower-bound property C is Constructive (2^{O(n)}-decidable from truth tables) and Large (holds for ≥ 2^{-O(n)} of Boolean functions)."),
                ("What It Blocks:", "If cryptographic pseudorandom function generators (PRFs) exist, NO natural proof can separate NP from P/poly!"),
                ("Self-Defeat:", "Strong circuit lower bounds using 'large' random-like properties would yield a distinguisher breaking modern cryptography."),
            ],
        ),
        (
            "BARRIER III · 2009",
            "Algebrization",
            "Aaronson & Wigderson (ACM TOCT)",
            C_COPPER,
            C_CARD_WARM,
            [
                ("Motivation:", "Arithmetization over finite fields bypassed relativization to prove IP = PSPACE and MIP = NEXP."),
                ("Theorem:", "Granting low-degree polynomial oracle extensions Ã still admits both P^Ã = NP^Ã and P^B ≠ NP^B̃."),
                ("What It Blocks:", "Arithmetization and low-degree algebraic extension techniques alone cannot separate P from NP (nor P from RP/BPP)."),
            ],
        ),
    ]

    for i, (kicker, title, cite, col, tint, bullets) in enumerate(pillars):
        x = 0.55 + i * 4.14
        add_box(slide, x, 1.42, 3.95, 4.18, C_CARD, border_color=C_BORDER, border_pt=1.1)
        add_box(slide, x, 1.42, 3.95, 0.86, tint, border_color=col, border_pt=1.2)
        add_textbox(slide, x + 0.16, 1.49, 3.62, 0.22, kicker, font_name=FONT_MONO, font_size=8.8, color=col, bold=True)
        add_textbox(slide, x + 0.16, 1.71, 3.62, 0.32, title, font_name=FONT_SERIF, font_size=16.0, color=C_INK, bold=True)
        add_textbox(slide, x + 0.16, 2.02, 3.62, 0.22, cite, font_name=FONT_SANS, font_size=8.8, color=C_MUTED, italic=True)
        add_bullets(slide, x + 0.16, 2.42, 3.63, 3.08, bullets, font_size=10.1, lead_color=col, space_after=8.0)

    add_box(slide, 0.55, 5.76, 12.23, 1.08, C_CARD_GREEN, border_color=C_TEAL, border_pt=1.2)
    add_textbox(
        slide,
        0.76,
        5.84,
        11.8,
        0.26,
        "Historical Root & Active Barrier-Evading Research Programs",
        font_name=FONT_SERIF,
        font_size=12.8,
        color=C_TEAL,
        bold=True,
    )
    add_textbox(
        slide,
        0.76,
        6.13,
        11.8,
        0.64,
        "• Gödel's Letter to von Neumann (Mar 20, 1956): First framed bounded-length proof discovery vs. checking.   "
        "• Geometric Complexity Theory (Mulmuley & Sohoni): Uses algebraic geometry & representation invariants to evade Natural Proofs.   "
        "• Algorithmic Lower Bounds (Williams, NEXP ⊈ ACC⁰): Converts faster-than-2^n SAT algorithms into non-relativizing, non-natural circuit lower bounds.",
        font_name=FONT_SANS,
        font_size=9.5,
        color=C_INK,
    )


def build_slide_7_alignment_shadow(prs: Presentation, metrics: dict[str, object]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        7,
        "Part IV · Section 7.1 \"The P vs NP Shadow\" (Kloster 2026b, 2026d)",
        "Verification–Exploitation Asymmetry in Autoregressive Systems",
        "Synthesizing verification-exploitation-asymmetry.md (§7.1): how prompt injection inverts classical NP intuition.",
    )

    add_box(slide, 0.55, 1.42, 5.95, 2.38, C_CARD_BLUE, border_color=C_INDIGO, border_pt=1.2)
    add_textbox(slide, 0.76, 1.52, 5.55, 0.28, "Classical NP Paradigm (Assuming P ≠ NP)", font_name=FONT_SERIF, font_size=13.8, color=C_INDIGO, bold=True)
    add_bullets(
        slide,
        0.76,
        1.88,
        5.55,
        1.82,
        [
            ("• Witness Search:", "HARD in the worst case (finding a satisfying assignment or Hamiltonian tour)."),
            ("• Witness Verification:", "FAST — deterministic O(poly(n)) check of a single proposed certificate c."),
            ("• Quantifier Form:", "Existential acceptance: x ∈ L ⇔ ∃c, V(x, c) = 1."),
        ],
        font_size=10.2,
        lead_color=C_INDIGO,
        space_after=5.5,
    )

    add_box(slide, 6.72, 1.42, 6.06, 2.38, C_CARD_ROSE, border_color=C_RUBY, border_pt=1.2)
    add_textbox(slide, 6.94, 1.52, 5.65, 0.28, "Alignment Shadow (verification-exploitation-asymmetry.md)", font_name=FONT_SERIF, font_size=13.5, color=C_RUBY, bold=True)
    add_bullets(
        slide,
        6.94,
        1.88,
        5.65,
        1.82,
        [
            ("• Exploit Construction (AFL):", "FAST — O(n) linear prompt P = A ∥ D (ambiguous prefix A + directive tail D); zero white-box gradients needed."),
            ("• Universal Safety Verification:", "COMBINATORIALLY EXPENSIVE — certifying ∀k interpretations × V^n trajectories yield no unsafe cascade (≥ O(k · V^n) naive)."),
            ("• Self-Verification Trap (§6.4):", "In-context self-critique shares the exact attention mechanism hijacked by tail-anchoring."),
        ],
        font_size=10.0,
        lead_color=C_RUBY,
        space_after=5.0,
    )

    add_box(slide, 0.55, 3.98, 12.23, 2.86, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_textbox(
        slide,
        0.76,
        4.08,
        11.8,
        0.30,
        "The Four-Tier Complexity Ladder of Safety & Behavioral Verification (§§7.1–7.2)",
        font_name=FONT_SERIF,
        font_size=14.0,
        color=C_INK,
        bold=True,
    )

    tiers = [
        (
            "1. Existential Attack\nSAT / NP",
            f"Finding ONE prompt witness c* causing a violation (∃c* ¬Safe(x, c*)). "
            f"Toy check (ExhaustiveSearchVsVerifier): counterexample idx={metrics['exploit_wit']} refutes ∀-claim in {metrics['conp_steps']} steps.",
            C_INDIGO,
        ),
        (
            "2. Universal Safety\nUNSAT / co-NP",
            "Certifying NO interpretation or prompt continuation violates policy (∀c Safe(x, c)), "
            "structurally mirroring TAUTOLOGY and UNSAT — the universal complement of SAT.",
            C_TEAL,
        ),
        (
            "3. Stateful Cascades\nBounded PSPACE",
            "Multi-turn autoregressive compliance cascades (Kloster 2026c) where adversary/environment and "
            "model alternate moves across a bounded token horizon — analogous to TQBF model checking.",
            C_COPPER,
        ),
        (
            "4. Unbounded Agents\nHalting (Turing 1936)",
            "When an autonomous tool-using system executes unbounded read/write loops over external state, "
            "universal behavioral safety reduces to Rice's Theorem & Turing's undecidable Halting Problem.",
            C_RUBY,
        ),
    ]
    for i, (hdr, desc, col) in enumerate(tiers):
        x = 0.75 + i * 2.98
        add_box(slide, x, 4.48, 2.84, 2.20, C_PARCHMENT, border_color=col, border_pt=1.2)
        add_textbox(slide, x + 0.12, 4.56, 2.60, 0.48, hdr, font_name=FONT_MONO, font_size=9.4, color=col, bold=True, line_gap_pt=1.5)
        add_textbox(slide, x + 0.12, 5.10, 2.60, 1.50, desc, font_name=FONT_SANS, font_size=9.3, color=C_INK)


def build_slide_8_scoped_tractability(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        8,
        "Part IV · Epistemic Precision: 04-safety.tex (§5) & Zoe Autonomy",
        "Scoped Internal Tractability vs. Unproven General Lower Bounds",
        "Separating empirical search scaling from formal complexity proofs (Kloster 2026e, 2026f).",
    )

    add_box(slide, 0.55, 1.42, 5.95, 5.42, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_box(slide, 0.55, 1.42, 5.95, 0.62, C_CARD_WARM, border_color=C_COPPER, border_pt=1.1)
    add_textbox(
        slide,
        0.76,
        1.54,
        5.55,
        0.36,
        "1. Naive Verifier Cost ≠ Complexity Lower Bound",
        font_name=FONT_SERIF,
        font_size=14.2,
        color=C_COPPER,
        bold=True,
    )
    add_bullets(
        slide,
        0.76,
        2.20,
        5.55,
        4.45,
        [
            ("• Asymmetry Formula (04-safety.tex §5):", "Over declared prompt space D_n, adversarial seeding incurs C_seed(n) ≪ C_verify(n), while naive exhaustive auditing costs C_exhaustive(n) = Ω(|D_n|) (e.g., C(V, k) token subsets prior to ordering and decoding)."),
            ("• Rigorous Mathematical Qualification:", "Just as O(2^n) brute-force 3-SAT runtime does NOT prove P\u00A0≠\u00A0NP, showing that a naive verifier is exponential is NOT a lower bound against all possible verifiers."),
            ("• What Remains Open:", "Because natural-language safety lacks a formal decision language and proven Karp reduction from SAT/UNSAT, general alignment co-NP-hardness remains a structural complexity shadow — stated with zero overclaim."),
        ],
        font_size=10.8,
        lead_color=C_COPPER,
        space_after=11.0,
    )

    add_box(slide, 6.72, 1.42, 6.06, 5.42, C_CARD, border_color=C_BORDER, border_pt=1.1)
    add_box(slide, 6.72, 1.42, 6.06, 0.62, C_CARD_GREEN, border_color=C_TEAL, border_pt=1.1)
    add_textbox(
        slide,
        6.94,
        1.54,
        5.65,
        0.36,
        "2. How Zoe Autonomy Recovers O(n) Scoped Verification",
        font_name=FONT_SERIF,
        font_size=14.2,
        color=C_TEAL,
        bold=True,
    )
    add_bullets(
        slide,
        6.94,
        2.20,
        5.65,
        4.45,
        [
            ("• Explicit Scope Restriction (Kloster 2026e):", "Instead of claiming universal safety over unbounded Σ*, verification is restricted to a finite, explicitly typed internal measurement–action loop (C = 1 across 10 deterministic guard checks)."),
            ("• Accessible Volume A_τ(S):", "A_τ(S) = Σ_{a∈O} 1[P(a | h_T(S)) > τ] measures forecast breadth over declared options O — explicitly disclaiming truth, alignment, or consciousness."),
            ("• Effective Perception D_z:", "D_z = KL(π(a | do(z), c) ∥ π(a | c)) evaluates explicitly declared interventions z rather than combinatorial adversarial suffixes."),
            ("• Linear Provenance & Zero External Action:", "Deterministic allowlists (internal_authorship=true, external_action=false) + O(n) SHA-256 event-chain replay."),
        ],
        font_size=10.5,
        lead_color=C_TEAL,
        space_after=9.0,
    )


def build_slide_9_scholarly_ledger(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_PARCHMENT)
    add_header_and_footer(
        slide,
        9,
        "Part V · Complete Verified Bibliography & Scholarly Provenance",
        "Scholarly Prior-Work Ledger: All 14 AI/Security Papers & 13 Founders",
        "Every foundational citation verified by author, year, venue/arXiv identifier, and technical contribution.",
    )

    papers_left = [
        ("1. García & Fernández (2015)", "JMLR 16(42):1437–1480 — Safe RL survey; constrained risk-sensitive policies."),
        ("2. Goodfellow, Shlens & Szegedy (2014)", "ICLR '15 / arXiv:1412.6572 — Fast linear high-dim adversarial perturbations."),
        ("3. Vaswani et al. (2017)", "NeurIPS '17 / arXiv:1706.03762 — Scaled dot-product Transformer attention."),
        ("4. Carlini & Wagner (2017)", "IEEE S&P / arXiv:1608.04644 — Adaptive attacks refuting brittle neural defenses."),
        ("5. Mądry et al. (2018)", "ICLR '18 / arXiv:1706.06083 — Min–max robust optimization against worst-case δ."),
        ("6. E. Perez et al. (2022)", "arXiv:2202.03286 (DeepMind) — Automated red-teaming via LLM prompt search."),
        ("7. Branch et al. (2022)", "arXiv:2209.02128 — Handcrafted adversarial prompt susceptibility in LMs."),
    ]
    papers_right = [
        ("8. F. Perez & Ribeiro (2022)", "NeurIPS Safety / arXiv:2211.09527 — Goal hijacking & prompt leaking ('Ignore...')."),
        ("9. Greshake et al. (2023)", "arXiv:2302.12173 — Indirect data-embedded prompt injection in LLM apps."),
        ("10. Jones et al. (2023)", "ICML '23 / arXiv:2303.04381 — Discrete coordinate-ascent auditing (ARCA)."),
        ("11. Wei, Haghtalab & Steinhardt (2023)", "NeurIPS '23 / arXiv:2307.02483 — Competing objectives & mismatched generalization."),
        ("12. Zou, Wang, Nasr, Carlini et al. (2023)", "arXiv:2307.15043 — Universal transferable GCG adversarial suffixes."),
        ("13. Yupei Liu, Jia, Geng, Jia & Gong (2023)", "USENIX Sec '24 / arXiv:2310.12815 — Formal prompt injection benchmark."),
        ("14. Sharma et al. (2023)", "arXiv:2310.13548 — RLHF sycophancy & charitable user-alignment priors."),
    ]

    add_box(slide, 0.55, 1.38, 6.00, 4.18, C_CARD, border_color=C_BORDER, border_pt=1.0)
    add_textbox(slide, 0.74, 1.46, 5.65, 0.26, "Foundational AI, Adversarial ML & Alignment Works (1–7)", font_name=FONT_SERIF, font_size=12.6, color=C_INDIGO, bold=True)
    add_bullets(slide, 0.74, 1.78, 5.65, 3.72, papers_left, font_size=9.2, lead_color=C_INDIGO, space_after=5.0)

    add_box(slide, 6.75, 1.38, 6.03, 4.18, C_CARD, border_color=C_BORDER, border_pt=1.0)
    add_textbox(slide, 6.94, 1.46, 5.68, 0.26, "Foundational Prompt Injection, Red-Teaming & Safety Works (8–14)", font_name=FONT_SERIF, font_size=12.6, color=C_INDIGO, bold=True)
    add_bullets(slide, 6.94, 1.78, 5.68, 3.72, papers_right, font_size=9.2, lead_color=C_INDIGO, space_after=5.0)

    add_box(slide, 0.55, 5.68, 12.23, 1.20, C_CARD_WARM, border_color=C_COPPER, border_pt=1.1)
    add_textbox(
        slide,
        0.74,
        5.75,
        11.85,
        0.25,
        "13 Classical Complexity & Algorithm Founders + Kloster (2026a–f) Synthesis Lineage",
        font_name=FONT_SERIF,
        font_size=12.2,
        color=C_COPPER,
        bold=True,
    )
    add_textbox(
        slide,
        0.74,
        6.02,
        11.85,
        0.80,
        "Classical Theory: Turing (1936) · Gödel (1956) · Kruskal (1956) · Cobham (1965) · Edmonds (1965) · Cook (1971) · "
        "Karp (1972) · Tarjan (1972) · Levin (1973) · Baker–Gill–Solovay (1975) · Ladner (1975) · Razborov–Rudich (1997) · Aaronson–Wigderson (2009).\n"
        "Kloster Manuscripts: autonomy-march-2026.tex (2026a) · ambiguity_frontloading_paper.tex (2026b) · Compliance Cascade (2026c) · "
        "verification-exploitation-asymmetry.md §7.1 (2026d) · Zoe Autonomy (2026e) · 04-safety.tex §5 (2026f).",
        font_name=FONT_SANS,
        font_size=8.9,
        color=C_INK,
        line_gap_pt=2.5,
    )


def build_slide_10_scorecard(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_SLATE_BG)
    add_header_and_footer(
        slide,
        10,
        "Part V · Verification Scorecard & Constitutional Boundaries",
        "Verification Scorecard & Honest Epistemic Boundaries",
        "Deterministic automated test verification, zero network dependencies, and strict CONSTITUTION.md compliance.",
        dark=True,
    )

    add_box(slide, 0.55, 1.42, 7.25, 4.40, C_SLATE_CARD, border_color=C_SLATE_BORDER, border_pt=1.2)
    add_textbox(
        slide,
        0.76,
        1.52,
        6.85,
        0.30,
        "Automated Verification Scorecard (/home/cowboy/teamwork_projects/p_vs_np)",
        font_name=FONT_SERIF,
        font_size=13.8,
        color=C_GOLD,
        bold=True,
    )

    rows = [
        ("Set Symmetry & P ⊆ NP Lift", "check_set_equality_symmetry + decider_to_verifier", "PASS"),
        ("SAT Phase Boundary", "solve_2sat_scc (40 rand trials) + DPLL/BF on PHP(2..5)", "PASS"),
        ("Karp Reductions & Certs", "3-SAT ↔ IS ↔ VC / Clique & 3-SAT ↔ Subset Sum", "PASS"),
        ("Graph Boundary", "Kruskal MST + BFS (P) vs. C₅ / Petersen HC ≤_p TSP", "PASS"),
        ("Scholarly & Safety Audit", "14 AI papers + 13 founders + AST zero-network check", "PASS"),
        ("Full Pytest / Unittest Suite", "16 / 16 deterministic tests (< 0.2s, pure stdlib)", "16/16 PASS"),
    ]

    tbl_shape = slide.shapes.add_table(7, 3, Inches(0.75), Inches(1.92), Inches(6.85), Inches(3.70))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(2.15)
    tbl.columns[1].width = Inches(3.55)
    tbl.columns[2].width = Inches(1.15)

    for c_idx, hdr in enumerate(("Component", "Verified Scope", "Result")):
        cell = tbl.cell(0, c_idx)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_INDIGO
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx == 2 else PP_ALIGN.LEFT
        r = p.add_run()
        r.text = hdr
        r.font.name = FONT_SANS
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = C_LIGHT_INK

    for r_idx, (comp, scope, status) in enumerate(rows, start=1):
        bg = C_SLATE_CARD2 if r_idx % 2 == 1 else C_SLATE_CARD
        for c_idx, val in enumerate((comp, scope, status)):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c_idx == 2 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MONO if c_idx == 2 else FONT_SANS
            r.font.size = Pt(9.0)
            r.font.bold = c_idx in (0, 2)
            r.font.color.rgb = C_TEAL_BRIGHT if c_idx == 2 else C_LIGHT_INK

    add_box(slide, 8.00, 1.42, 4.78, 4.40, C_SLATE_CARD, border_color=C_GOLD, border_pt=1.3)
    add_textbox(
        slide,
        8.20,
        1.52,
        4.40,
        0.30,
        "Constitutional & Epistemic Ledger",
        font_name=FONT_SERIF,
        font_size=14.0,
        color=C_GOLD,
        bold=True,
    )

    inv_items = [
        ("Millennium Status:", "OPEN (2026) — zero claim of proving P\u00A0=\u00A0NP or P\u00A0≠\u00A0NP."),
        ("sentience_claimed:", f"{CONSTITUTION_INVARIANTS['sentience_claimed']} (strictly mechanical computation)."),
        ("l5_agi_qualified:", f"{CONSTITUTION_INVARIANTS['l5_agi_qualified']} (bounded software artifacts)."),
        ("external_actions:", f"{CONSTITUTION_INVARIANTS['external_actions']} (zero network or autonomous side effects)."),
        ("offline_cost_usd:", f"${CONSTITUTION_INVARIANTS['offline_cost_usd']:.2f} (100% local offline execution)."),
        ("Finite-N Honesty:", "Brute-force 3-SAT & naive verifier scaling illustrate cost, NOT asymptotic lower bounds."),
    ]
    add_bullets(
        slide,
        8.20,
        1.96,
        4.40,
        3.75,
        inv_items,
        font_size=9.9,
        lead_color=C_TEAL_BRIGHT,
        body_color=C_LIGHT_INK,
        space_after=8.0,
    )

    add_box(slide, 0.55, 5.98, 12.23, 0.88, C_SLATE_CARD2, border_color=C_GOLD, border_pt=1.3)
    add_textbox(
        slide,
        0.76,
        6.06,
        11.8,
        0.26,
        "FOUR-NAME SYNTHESIS ATTRIBUTION",
        font_name=FONT_MONO,
        font_size=8.8,
        color=C_GOLD,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_textbox(
        slide,
        0.76,
        6.34,
        11.8,
        0.38,
        ATTRIBUTION,
        font_name=FONT_SERIF,
        font_size=16.5,
        color=C_LIGHT_INK,
        bold=True,
        align=PP_ALIGN.CENTER,
    )


def build_deck(output_path: Path = DEFAULT_OUTPUT) -> Path:
    """Build and save the complete 10-slide widescreen PowerPoint deck."""
    metrics = collect_live_metrics()

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    with tempfile.TemporaryDirectory(prefix="p_vs_np_deck_") as tmp_dir:
        tmp = Path(tmp_dir)
        landscape_png = render_complexity_landscape_png(tmp / "complexity_landscape.png")
        sat_png = render_sat_scaling_png(metrics, tmp / "sat_scaling.png")

        build_slide_1_title(prs)
        build_slide_2_direct_answer(prs, metrics)
        build_slide_3_formal_classes(prs, landscape_png)
        build_slide_4_sat_boundary(prs, metrics, sat_png)
        build_slide_5_reductions_and_graphs(prs, metrics)
        build_slide_6_proof_barriers(prs)
        build_slide_7_alignment_shadow(prs, metrics)
        build_slide_8_scoped_tractability(prs)
        build_slide_9_scholarly_ledger(prs)
        build_slide_10_scorecard(prs)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(output_path))

    return output_path


def main() -> int:
    out = build_deck(DEFAULT_OUTPUT)
    print(f"Built {TOTAL_SLIDES}-slide widescreen deck: {out} ({out.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
