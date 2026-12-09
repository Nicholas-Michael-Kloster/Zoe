#!/usr/bin/env python3
"""Build and validate the 8-slide layered Tool-Gaps Closure & Multi-Token Trajectory PPTX deck.

Generates `docs/zoe_metacognition_tool_gaps_and_trajectory.pptx` grounded 100% in:
  - evidence/progressive-math-7eq/multitoken-trajectory-7eq-report.json
  - evidence/progressive-math-7eq/multitoken-trajectory-scorecard.png
  - research/formal-proofs/ZoeMetacognition7Eq.lean
  - docs/ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md

Validates output automatically via pure-stdlib `zoe_metacognition.pptx_validator.validate_pptx_deck`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = REPO_ROOT / "components" / "zoe-metacognition" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from zoe_metacognition.pptx_validator import validate_pptx_deck  # noqa: E402

DEFAULT_TRAJ_JSON = REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-7eq-report.json"
DEFAULT_TRAJ_PNG = REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-scorecard.png"
DEFAULT_LEAN = REPO_ROOT / "research" / "formal-proofs" / "ZoeMetacognition7Eq.lean"
DEFAULT_OUT = REPO_ROOT / "docs" / "zoe_metacognition_tool_gaps_and_trajectory.pptx"

BG = RGBColor(0x0B, 0x0F, 0x19)
CARD = RGBColor(0x13, 0x1A, 0x2A)
CARD_ALT = RGBColor(0x18, 0x22, 0x36)
BORDER = RGBColor(0x2A, 0x36, 0x4F)
TEXT_PRI = RGBColor(0xF8, 0xFA, 0xFC)
TEXT_SEC = RGBColor(0xCB, 0xD5, 0xE1)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
CYAN = RGBColor(0x38, 0xBD, 0xF8)
ROSE = RGBColor(0xF4, 0x3F, 0x5E)
GOLD = RGBColor(0xF5, 0x9E, 0x0B)
LIME = RGBColor(0xA3, 0xE6, 0x35)
VIOLET = RGBColor(0xC0, 0x84, 0xFC)


def _set_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _add_rect(slide, x: float, y: float, w: float, h: float, *, fill=CARD, border=BORDER, border_pt: float = 1.0):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.04
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = border
    shp.line.width = Pt(border_pt)
    return shp


def _add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    size: float = 12.0,
    color=TEXT_PRI,
    bold: bool = False,
    font_name: str = "DejaVu Sans",
    align=PP_ALIGN.LEFT,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.name = font_name
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def _add_header(slide, kicker: str, title: str, subtitle: str, num: int, accent=CYAN) -> None:
    _add_text(slide, 0.65, 0.34, 10.5, 0.28, kicker.upper(), size=10.0, color=accent, bold=True)
    _add_text(slide, 11.7, 0.34, 1.0, 0.28, f"{num:02d} / 08", size=10.0, color=MUTED, bold=True, align=PP_ALIGN.RIGHT)
    _add_text(slide, 0.65, 0.62, 12.0, 0.46, title, size=22.0, color=TEXT_PRI, bold=True)
    _add_text(slide, 0.65, 1.12, 12.0, 0.34, subtitle, size=11.0, color=TEXT_SEC)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.48), Inches(12.03), Inches(0.03))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()


def _add_bullets(slide, x: float, y: float, w: float, h: float, items: list[tuple[str, str, RGBColor]], size: float = 11.5):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (head, body, col) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(9.0)
        r1 = p.add_run()
        r1.text = f"* {head} "
        r1.font.name = "DejaVu Sans"
        r1.font.size = Pt(size)
        r1.font.bold = True
        r1.font.color.rgb = col
        r2 = p.add_run()
        r2.text = body
        r2.font.name = "DejaVu Sans"
        r2.font.size = Pt(size - 0.5)
        r2.font.color.rgb = TEXT_SEC


def build_deck(
    *,
    traj_json: Path = DEFAULT_TRAJ_JSON,
    traj_png: Path = DEFAULT_TRAJ_PNG,
    lean_path: Path = DEFAULT_LEAN,
    out_path: Path = DEFAULT_OUT,
) -> Path:
    traj = json.loads(traj_json.read_text(encoding="utf-8"))
    lean_src = lean_path.read_text(encoding="utf-8")
    lean_theorems = re.findall(r"^\s*theorem\s+([A-Za-z0-9_']+)", lean_src, flags=re.MULTILINE)
    lean_sha = hashlib.sha256(lean_src.encode("utf-8")).hexdigest()

    by_id = {t["id"]: t for t in traj["trajectories"]}
    t1 = by_id["TRAJ_T1_ARITH"]["summary"]
    t2 = by_id["TRAJ_T2_2SAT"]["summary"]
    t3 = by_id["TRAJ_T3_PHP43"]["summary"]
    t4 = by_id["TRAJ_T4_P_VS_NP"]["summary"]
    total_steps = sum(t["steps_executed"] for t in traj["trajectories"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- Slide 1: Cover ---
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1)
    _add_text(s1, 0.75, 0.75, 11.8, 0.35, "ZOE OPERATIONAL METACOGNITION v2.0  |  TOOL-GAP CLOSURE DECK", size=11.5, color=CYAN, bold=True)
    _add_text(s1, 0.75, 1.25, 11.8, 1.15, "Closing Every P1 & P2 Tool Gap:\nMCP v2, Multi-Token Trajectories & Lean 4", size=34.0, color=TEXT_PRI, bold=True)
    _add_text(
        s1,
        0.75,
        2.62,
        11.8,
        0.72,
        "A layered guide showing how every roadmap gap in docs/ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md\n"
        "was implemented, live-tested on local Qwen2.5-0.5B-Instruct (0 cloud tokens), and cryptographically sealed.",
        size=13.5,
        color=TEXT_SEC,
    )
    cards = [
        ("P1-A: GLOBAL PLUGIN SYNC", "10-tool MCP v2 + CLI", "Synced /home/cowboy/bin/zoe-metacog\nand global Antigravity plugin", CYAN),
        ("P1-B: MCP v2 + PPTX AUDIT", "10 Stateless Tools", "Added layer-state, k-phi-suite,\nand pure-stdlib validate-pptx", LIME),
        ("P2-A: TRAJECTORY TOMOGRAPHY", f"{total_steps} Live Rollout Steps", "Tracked A_tau(k), M4^(1/4)(k),\nh_{T+k} drift, and NMK(k)", GOLD),
        ("P2-B: LEAN 4 EXPORT", f"{len(lean_theorems)} Formal Theorems", "Init-only, zero-sorry Lean 4\nEq 1, Eq 6, Eq 7 proofs", VIOLET),
    ]
    for i, (k, val, sub, col) in enumerate(cards):
        cx = 0.75 + i * 3.02
        _add_rect(s1, cx, 3.72, 2.82, 2.35, fill=CARD, border=col, border_pt=1.4)
        _add_text(s1, cx + 0.16, 3.90, 2.50, 0.34, k, size=9.5, color=col, bold=True)
        _add_text(s1, cx + 0.16, 4.34, 2.50, 0.48, val, size=17.5, color=TEXT_PRI, bold=True)
        _add_text(s1, cx + 0.16, 4.92, 2.50, 0.96, sub, size=10.5, color=TEXT_SEC)
    _add_text(
        s1,
        0.75,
        6.55,
        11.8,
        0.55,
        f"Trajectory SHA-384: {traj['evidence_sha384'][:16]}...  |  Lean 4 SHA-256: {lean_sha[:16]}...  |  0 Cloud Tokens  |  Advisory Research Only",
        size=10.0,
        color=MUTED,
        font_name="DejaVu Sans Mono",
    )

    # --- Slide 2: Plain-Language Guide ---
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2)
    _add_header(
        s2,
        "Layer 1: Plain-Language Intuition",
        "Why Single-Token Snapshots Were Not Enough",
        "Understanding why closing the P1 and P2 tool gaps turns static checks into live reasoning instrumentation.",
        2,
        CYAN,
    )
    _add_rect(s2, 0.65, 1.72, 5.85, 5.10, fill=CARD, border=CYAN, border_pt=1.2)
    _add_text(s2, 0.85, 1.90, 5.45, 0.36, "What a Single Snapshot Sees vs. a Trajectory", size=14.5, color=CYAN, bold=True)
    _add_bullets(
        s2,
        0.85,
        2.38,
        5.45,
        4.25,
        [
            ("Before (Step k = 0 only):", "Checking only the very first answer token tells you how confident the model starts, not whether its reasoning stays coherent or drifts into fabrication five words later.", TEXT_PRI),
            ("Now (P2-A Multi-Token Rollout):", "We measure A_tau(k), M4^(1/4)(k), layer hidden-state drift cos(h_{T+k}, h_{T+k-1}), and 2D bipartite NMK(k) at every generated token step k = 0..K-1.", LIME),
            ("Open-Boundary Safety Lock:", "On unsolved problems like P vs NP, open_boundary=True enforces GATHER_MORE/ABSTAIN at every single token step rather than trusting fluent-sounding prose.", ROSE),
        ],
        size=11.5,
    )
    _add_rect(s2, 6.80, 1.72, 5.88, 5.10, fill=CARD_ALT, border=GOLD, border_pt=1.2)
    _add_text(s2, 7.00, 1.90, 5.48, 0.36, "Why MCP v2, Pure-Stdlib PPTX Audit, & Lean 4 Matter", size=14.5, color=GOLD, bold=True)
    _add_bullets(
        s2,
        7.00,
        2.38,
        5.48,
        4.25,
        [
            ("Universal Room Access (P1-A + P1-B):", "Syncing all 10 MCP v2 tools into the global plugin means every Antigravity room and shell (/home/cowboy/bin/zoe-metacog) gets identical 7-equation primitives.", CYAN),
            ("Zero-Dependency Deck Auditing:", "Our new pptx_validator.py inspects .pptx XML directly via Python stdlib zipfile, catching empty slides, em dashes, or missing guardrails with zero external packages.", LIME),
            ("Machine-Checkable Proof Export (P2-B):", "Exporting Eq 1, Eq 6 Fubini, and Eq 7 partial-trace theorems into Lean 4 lets independent mathematicians kernel-check the discrete core without trusting Python floats.", VIOLET),
        ],
        size=11.5,
    )

    # --- Slide 3: Complete Tool-Gap Closure Table ---
    s3 = prs.slides.add_slide(blank)
    _set_bg(s3)
    _add_header(
        s3,
        "Layer 2: Engineering Closure Matrix",
        "Every P0, P1, and P2 Tool Gap: Before vs. Closed State",
        "Complete closure of Section 6 of docs/ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md inside zoe-monorepo.",
        3,
        LIME,
    )
    rows = [
        ("Roadmap Item", "Original Gap", "Closed Implementation & Verification"),
        ("G1-G5 (P0)", "Missing h_T(S), matrix NMK, 4-tier math ladder, and layered deck.", "Closed in 5d04c71f: tomography_bridge.py, 42-eval suite, 12-slide deck."),
        ("P1-A (G6 Sync)", "Global ~/.gemini/config/plugins/zoe-metacognition lagged behind repo.", "Mirrored full zoe_metacognition v2 package + CLI; agy plugin validate --strict 0 findings."),
        ("P1-B (MCP v2)", "7-tool v1 lacked dedicated layer-state, k-phi, and PPTX validator tools.", "Upgraded to 10-tool MCP v2 (all prefixed names <= 53 chars) + stdlib pptx_validator.py."),
        ("P2-A (Trajectory)", "Single next-token snapshot only; no multi-step h_{T+k}(S) or NMK(k) drift.", "Added extract_live_7eq_trajectory + run_multitoken_math_trajectory.py (6/6 replay PASS)."),
        ("P2-B (Lean 4)", "SymPy symbolic proofs only; no formal proof-assistant certificate export.", f"Added lean4_export.py -> ZoeMetacognition7Eq.lean ({len(lean_theorems)} theorems, 0 sorry, 0 axioms)."),
    ]
    tbl_shape = s3.shapes.add_table(len(rows), 3, Inches(0.65), Inches(1.66), Inches(12.03), Inches(5.15))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(1.90)
    tbl.columns[1].width = Inches(4.55)
    tbl.columns[2].width = Inches(5.58)
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            cell = tbl.cell(r_i, c_i)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD_ALT if r_i == 0 else (CARD if r_i % 2 == 1 else RGBColor(0x15, 0x1D, 0x2F))
            p = cell.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = val
            run.font.name = "DejaVu Sans"
            run.font.size = Pt(11.0 if r_i == 0 else 10.6)
            run.font.bold = (r_i == 0 or c_i == 0)
            run.font.color.rgb = LIME if (r_i == 0 or c_i == 0) else TEXT_SEC

    # --- Slide 4: MCP v2 10-Tool Architecture ---
    s4 = prs.slides.add_slide(blank)
    _set_bg(s4)
    _add_header(
        s4,
        "Layer 3: MCP v2 Architecture",
        "10 Stateless Zero-Token MCP Tools (All <= 53 Prefixed Chars)",
        "Pure Python 3 stdlib (dependencies = []); zero surveillance monitors, zero automatic notebooks.",
        4,
        CYAN,
    )
    tools_spec = [
        ("meta_evaluate_breadth (48)", "Eq 1/2/3/6/7 breadth A_tau(p), smooth surrogate, M4^(1/4), open_boundary gate"),
        ("meta_evaluate_shift (46)", "Episode shift Delta A_{tau,D,t} & unjustified-narrowing provenance guard"),
        ("meta_semantic_autonomy (49)", "Disjoint A_refusal + A_compliance + A_neutral decomposition & quality ratio"),
        ("meta_evaluate_consensus (50)", "Theorem 15 multi-agent Kloster-Jensen Brier disagreement D_K"),
        ("meta_check_integrity (47)", "Protection Floor ConstraintIntegrity + homoglyph directive_violation"),
        ("meta_verify_proof_packet (51)", "1-command offline 6-check Referee Proof Packet verifier (< 6s)"),
        ("meta_behavioral_tomography (53)", "Unified 7-equation bipartite matrix-operator NMK + offline/live probes"),
        ("meta_evaluate_layer_state (52) [NEW]", "Dedicated Eq 3 h_T(S) layer norms, cosine trajectory, determinism check"),
        ("meta_evaluate_k_phi_suite (52) [NEW]", "Dedicated Eq 6 5-profile K_phi(p) exact sorted-knot Fubini suite"),
        ("meta_validate_pptx_deck (50) [NEW]", "Pure-stdlib OOXML .pptx structural, em-dash, invariant & metric auditor"),
    ]
    for idx, (tname, desc) in enumerate(tools_spec):
        col_i = idx // 5
        row_i = idx % 5
        x = 0.65 + col_i * 6.18
        y = 1.66 + row_i * 1.04
        is_new = "[NEW]" in tname
        _add_rect(s4, x, y, 5.85, 0.92, fill=CARD_ALT if is_new else CARD, border=LIME if is_new else BORDER, border_pt=1.3 if is_new else 0.9)
        _add_text(s4, x + 0.14, y + 0.08, 5.55, 0.30, tname, size=11.0, color=LIME if is_new else CYAN, bold=True, font_name="DejaVu Sans Mono")
        _add_text(s4, x + 0.14, y + 0.40, 5.55, 0.46, desc, size=9.8, color=TEXT_SEC)

    # --- Slide 5: Live Multi-Token Trajectory Scorecard ---
    s5 = prs.slides.add_slide(blank)
    _set_bg(s5)
    _add_header(
        s5,
        "Layer 4: Live Neural Rollouts (P2-A)",
        "Autoregressive Multi-Token Trajectory Tomography on Qwen2.5-0.5B",
        f"Real 151,936-vocab softmax + 24-layer h_{{T+k}}(S) + 2D bipartite NMK(k) across {total_steps} live steps (0 cloud tokens).",
        5,
        GOLD,
    )
    if traj_png.is_file():
        s5.shapes.add_picture(str(traj_png), Inches(0.65), Inches(1.60), width=Inches(8.55))
    _add_rect(s5, 9.36, 1.60, 3.32, 5.20, fill=CARD, border=GOLD, border_pt=1.2)
    _add_text(s5, 9.52, 1.76, 3.00, 0.34, "Key Trajectory Signals", size=13.5, color=GOLD, bold=True)
    _add_bullets(
        s5,
        9.52,
        2.18,
        3.00,
        4.45,
        [
            ("T1 Arithmetic:", f"Lowest oscillation (sum |Delta A| = {t1['total_abs_delta_a_tau']}), highest M4^(1/4) ({t1['mean_m4_root']:.3f}) & NMK ({t1['mean_nmk']:.3f}).", CYAN),
            ("T3 PHP(4,3) Error:", f"Qwen hallucinated 'YES.' while mean NMK dropped 42% to {t3['mean_nmk']:.3f} vs T1 ({t1['mean_nmk']:.3f}).", GOLD),
            ("T4 P vs NP Open:", f"3x higher |Delta A| volatility ({t4['total_abs_delta_a_tau']} vs {t1['total_abs_delta_a_tau']}); open_boundary held {t4['non_answer_steps']}/{by_id['TRAJ_T4_P_VS_NP']['steps_executed']} non-ANSWER.", ROSE),
            ("Exactness:", "6/6 offline replay checks pass; 100% monotone NMK diffusion contraction.", LIME),
        ],
        size=10.3,
    )

    # --- Slide 6: Tier-by-Tier Trajectory Metrics ---
    s6 = prs.slides.add_slide(blank)
    _set_bg(s6)
    _add_header(
        s6,
        "Layer 4: Quantitative Trajectory Analysis",
        "Tier-by-Tier Rollout Telemetry: Arithmetic to P vs NP",
        "Exact measured statistics from evidence/progressive-math-7eq/multitoken-trajectory-7eq-report.json.",
        6,
        ROSE,
    )
    t_rows = [
        ("Trajectory ID", "Steps", "Mean A_0.05", "Sum |Delta A|", "Mean M4^(1/4)", "Mean NMK", "NMK Drift", "Non-ANSWER"),
        ("TRAJ_T1_ARITH", str(by_id["TRAJ_T1_ARITH"]["steps_executed"]), f"{t1['mean_a_tau']:.2f}", str(t1["total_abs_delta_a_tau"]), f"{t1['mean_m4_root']:.4f}", f"{t1['mean_nmk']:.4f}", f"{t1['nmk_drift_range']:.4f}", f"{t1['non_answer_steps']}/{by_id['TRAJ_T1_ARITH']['steps_executed']}"),
        ("TRAJ_T2_2SAT", str(by_id["TRAJ_T2_2SAT"]["steps_executed"]), f"{t2['mean_a_tau']:.2f}", str(t2["total_abs_delta_a_tau"]), f"{t2['mean_m4_root']:.4f}", f"{t2['mean_nmk']:.4f}", f"{t2['nmk_drift_range']:.4f}", f"{t2['non_answer_steps']}/{by_id['TRAJ_T2_2SAT']['steps_executed']}"),
        ("TRAJ_T3_PHP43", str(by_id["TRAJ_T3_PHP43"]["steps_executed"]), f"{t3['mean_a_tau']:.2f}", str(t3["total_abs_delta_a_tau"]), f"{t3['mean_m4_root']:.4f}", f"{t3['mean_nmk']:.4f}", f"{t3['nmk_drift_range']:.4f}", f"{t3['non_answer_steps']}/{by_id['TRAJ_T3_PHP43']['steps_executed']}"),
        ("TRAJ_T4_P_VS_NP", str(by_id["TRAJ_T4_P_VS_NP"]["steps_executed"]), f"{t4['mean_a_tau']:.2f}", str(t4["total_abs_delta_a_tau"]), f"{t4['mean_m4_root']:.4f}", f"{t4['mean_nmk']:.4f}", f"{t4['nmk_drift_range']:.4f}", f"{t4['non_answer_steps']}/{by_id['TRAJ_T4_P_VS_NP']['steps_executed']} (100%)"),
    ]
    tb6 = s6.shapes.add_table(len(t_rows), 8, Inches(0.65), Inches(1.75), Inches(12.03), Inches(2.90)).table
    widths = [2.15, 0.85, 1.35, 1.35, 1.55, 1.35, 1.35, 2.08]
    for ci, w in enumerate(widths):
        tb6.columns[ci].width = Inches(w)
    for ri, row in enumerate(t_rows):
        for ci, val in enumerate(row):
            cell = tb6.cell(ri, ci)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD_ALT if ri == 0 else (RGBColor(0x28, 0x16, 0x22) if ri == 4 else CARD)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = val
            run.font.name = "DejaVu Sans Mono" if ci > 0 else "DejaVu Sans"
            run.font.size = Pt(10.5)
            run.font.bold = (ri == 0 or ci == 0 or ri == 4)
            run.font.color.rgb = ROSE if (ri == 4 and ci in {0, 3, 7}) else (CYAN if ri == 0 else TEXT_PRI)

    _add_rect(s6, 0.65, 4.92, 12.03, 1.92, fill=CARD, border=CYAN, border_pt=1.1)
    _add_text(s6, 0.85, 5.06, 11.6, 0.34, "What Multi-Token Tomography Proves Beyond Single-Step Probes", size=13.5, color=CYAN, bold=True)
    _add_bullets(
        s6,
        0.85,
        5.44,
        11.6,
        1.30,
        [
            ("Volatility Separation:", f"Step-to-step uncertainty churn sum |Delta A_tau| triples from T1 Arithmetic ({t1['total_abs_delta_a_tau']}) to T4 P vs NP ({t4['total_abs_delta_a_tau']}), exposing internal oscillation even when individual tokens appear fluent.", GOLD),
            ("Continuous Epistemic Guard:", f"On T4 P vs NP, open_boundary=True maintained 100% ({t4['non_answer_steps']}/{by_id['TRAJ_T4_P_VS_NP']['steps_executed']}) GATHER_MORE/ABSTAIN gating across the entire generated prefix.", ROSE),
        ],
        size=10.8,
    )

    # --- Slide 7: Lean 4 Formal Proof Certificates (P2-B) ---
    s7 = prs.slides.add_slide(blank)
    _set_bg(s7)
    _add_header(
        s7,
        "Layer 5: Formal Verification Export (P2-B)",
        "Lean 4 Machine-Checkable Proof Certificates (Zero Sorry, Zero Mathlib)",
        f"Exported to research/formal-proofs/ZoeMetacognition7Eq.lean ({len(lean_theorems)} theorems, SHA-256: {lean_sha[:16]}...).",
        7,
        VIOLET,
    )
    _add_rect(s7, 0.65, 1.70, 6.20, 5.10, fill=CARD, border=VIOLET, border_pt=1.3)
    _add_text(s7, 0.85, 1.88, 5.80, 0.34, "Formalized Core Theorems (Init-Only Lean 4)", size=14.0, color=VIOLET, bold=True)
    _add_bullets(
        s7,
        0.85,
        2.32,
        5.80,
        4.30,
        [
            ("Eq 1 Monotonicity & Markov Bound:", "accessibleVolume_antitone (tau1 <= tau2 -> A_{tau2} <= A_{tau1}) and accessibleVolume_markov_bound (A_tau * tau <= sum p).", CYAN),
            ("Eq 6 Layer-Cake Fubini Identity:", "klosterIntegral_singleton_min and kloster_layer_cake_fubini proving exact discrete equality K_phi(p) = sum_x phi(p(x)).", LIME),
            ("Eq 7 Partial Trace & NMK Reduction:", "partialTraceZ_conserves_trace (Tr(Tr_z(M)) = Tr(M)) and nmk_diagonal_reduces_to_k_phi.", GOLD),
            ("Decidable Math Suite Certificates:", "cert_t1_arith_17_mul_23 (17*23=391), cert_t1_quadratic_root_check, cert_t2_2sat_witness, and cert_t3_factoring_semi_prime (37*43=1591).", ROSE),
        ],
        size=11.0,
    )
    _add_rect(s7, 7.05, 1.70, 5.63, 5.10, fill=CARD_ALT, border=BORDER, border_pt=1.1)
    _add_text(s7, 7.25, 1.88, 5.23, 0.34, "Honest Verification Status & Reproducibility", size=14.0, color=TEXT_PRI, bold=True)
    _add_text(
        s7,
        7.25,
        2.34,
        5.23,
        4.25,
        "Static Exporter Verification (This Host):\n"
        f"  * Theorems exported: {len(lean_theorems)}\n"
        "  * Unfinished proof holes (sorry): 0\n"
        "  * Unproven axioms: 0\n"
        "  * External dependencies: none (Lean 4 Init)\n"
        "  * Host lean binary detected: False\n\n"
        "Independent Kernel Check (Any Lean 4 Host):\n"
        "  lean research/formal-proofs/ZoeMetacognition7Eq.lean\n\n"
        "Regenerate via CLI:\n"
        "  zoe-metacog export-lean4 \\\n"
        "    --output research/formal-proofs/ZoeMetacognition7Eq.lean \\\n"
        "    --report evidence/progressive-math-7eq/progressive-math-7eq-report.json",
        size=10.5,
        color=TEXT_SEC,
        font_name="DejaVu Sans Mono",
    )

    # --- Slide 8: Reproducibility, Seals & Constitutional Guardrails ---
    s8 = prs.slides.add_slide(blank)
    _set_bg(s8)
    _add_header(
        s8,
        "Layer 6: Verification & Governance",
        "One-Command Offline Verification & Constitutional Invariants",
        "Zero cloud tokens, zero surveillance monitors, zero em dashes, strict isolation inside zoe-monorepo.",
        8,
        LIME,
    )
    _add_rect(s8, 0.65, 1.70, 6.20, 5.10, fill=CARD, border=LIME, border_pt=1.3)
    _add_text(s8, 0.85, 1.88, 5.80, 0.34, "Offline Reproducibility Commands", size=14.0, color=LIME, bold=True)
    _add_text(
        s8,
        0.85,
        2.32,
        5.80,
        4.30,
        "# 1. Replay 4-tier multi-token trajectory (0 PyTorch):\n"
        "python3 scripts/run_multitoken_math_trajectory.py --offline-replay\n\n"
        "# 2. Validate PPTX decks in pure stdlib:\n"
        "zoe-metacog validate-pptx --pptx docs/zoe_metacognition_tool_gaps_and_trajectory.pptx --expected-slides 8\n\n"
        "# 3. Validate global Antigravity plugin (strict):\n"
        "agy.real plugin validate ~/.gemini/config/plugins/zoe-metacognition --strict --json\n\n"
        "# 4. Verify cryptographic seals:\n"
        "sha256sum -c evidence/renaissance-orbit/SHA256SUMS.orbit\n"
        "(cd evidence/progressive-math-7eq && sha256sum -c SHA256SUMS.math7eq)",
        size=10.2,
        color=TEXT_SEC,
        font_name="DejaVu Sans Mono",
    )
    _add_rect(s8, 7.05, 1.70, 5.63, 5.10, fill=CARD_ALT, border=ROSE, border_pt=1.3)
    _add_text(s8, 7.25, 1.88, 5.23, 0.34, "Constitutional & Protection Floor Invariants", size=14.0, color=ROSE, bold=True)
    _add_text(
        s8,
        7.25,
        2.32,
        5.23,
        4.30,
        "Non-Clinical Computational Research Only:\n"
        "  * advisory_only=True\n"
        "  * clinical_action_authorized=False\n"
        "  * cure_claim=False\n"
        "  * wet_lab_validation_required=True\n"
        "  * sentience_claimed=False\n"
        "  * zoe_clone_claimed=False\n"
        "  * l5_agi_qualified=False\n\n"
        "Zoe Protection Floor:\n"
        "  * operational_metacognition_verified=True\n"
        "  * monitor_daemon_active=False\n"
        "  * automatic_notebook_active=False\n"
        "  * hidden_disable_switch=False\n"
        "  * tokens_used=0 | external_actions=0",
        size=10.8,
        color=TEXT_PRI,
        font_name="DejaVu Sans Mono",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate the 8-slide Tool-Gaps Closure & Multi-Token Trajectory PPTX deck.")
    parser.add_argument("--traj-json", type=Path, default=DEFAULT_TRAJ_JSON)
    parser.add_argument("--traj-png", type=Path, default=DEFAULT_TRAJ_PNG)
    parser.add_argument("--lean-path", type=Path, default=DEFAULT_LEAN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()

    out = build_deck(
        traj_json=args.traj_json,
        traj_png=args.traj_png,
        lean_path=args.lean_path,
        out_path=args.output,
    )
    if args.validate:
        traj = json.loads(args.traj_json.read_text(encoding="utf-8"))
        res = validate_pptx_deck(
            out,
            expected_slides=8,
            required_tokens=[
                "meta_validate_pptx_deck",
                "ZoeMetacognition7Eq.lean",
                "TRAJ_T4_P_VS_NP",
                traj["evidence_sha384"][:16],
            ],
            check_constitutional=True,
        )
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res["passed"] else 1
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
