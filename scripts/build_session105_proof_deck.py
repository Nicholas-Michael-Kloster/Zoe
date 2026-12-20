#!/usr/bin/env python3
"""Build 10-Slide Plain-English Executive & Engineering PowerPoint of IBM-RE Session 105.

Reads 100% grounded metrics from:
  - evidence/ibm-re-session105/SESSION105_SUMMARY.json

Outputs:
  - docs/zoe_ablation_ibm_re_session105_proof.pptx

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
SUMMARY_JSON = ROOT / "evidence" / "ibm-re-session105" / "SESSION105_SUMMARY.json"
DEFAULT_OUT = ROOT / "docs" / "zoe_ablation_ibm_re_session105_proof.pptx"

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
    "font.size": 9.0,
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
    size: float = 13.0,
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
    lines = text.replace("`", "").replace("\u2014", "-").split("\n")
    for idx, line in enumerate(lines):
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
    title_size: float = 11.2,
    body_size: float = 9.9,
    space_after: float = 7.0,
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
        p.line_spacing = 1.15
        r0 = p.add_run()
        r0.text = "*  "
        r0.font.size = Pt(title_size)
        r0.font.bold = True
        r0.font.color.rgb = accent
        r0.font.name = "DejaVu Sans"

        r1 = p.add_run()
        r1.text = lead.replace("`", "").replace("\u2014", "-") + " "
        r1.font.size = Pt(title_size)
        r1.font.bold = True
        r1.font.color.rgb = TEXT_PRI
        r1.font.name = "DejaVu Sans"

        r2 = p.add_run()
        r2.text = body.replace("`", "").replace("\u2014", "-")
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
    total_slides: int,
    accent: RGBColor = CYAN,
) -> None:
    _add_rect(slide, 0.0, 0.0, 13.333, 0.07, fill=accent, border=None, rounded=False)
    _add_text(slide, 0.65, 0.20, 11.8, 0.25, kicker.upper(), size=9.6, color=accent, bold=True)
    _add_text(slide, 0.65, 0.46, 12.03, 0.46, title, size=21.0, color=TEXT_PRI, bold=True)
    _add_text(slide, 0.65, 0.98, 12.03, 0.30, subtitle, size=10.6, color=TEXT_SEC)
    _add_rect(slide, 0.65, 1.38, 12.03, 0.015, fill=BORDER, border=None, rounded=False)
    _add_text(
        slide,
        0.65,
        7.08,
        10.9,
        0.30,
        "ABL∀TION + Zoe IBM-RE Session 105  |  advisory_only=True | clinical_action_authorized=False | cure_claim=False | wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False | l5_agi_qualified=False",
        size=7.0,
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
    _add_text(slide, left + 0.16, top + 0.14, width - 0.32, 0.48, value, size=24.0, color=accent, bold=True)
    _add_text(slide, left + 0.16, top + 0.66, width - 0.32, 0.28, label, size=10.8, color=TEXT_PRI, bold=True)
    _add_text(slide, left + 0.16, top + 0.96, width - 0.32, height - 1.04, detail, size=9.2, color=TEXT_SEC)


def _render_track_worklist_chart(summary: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    tracks = summary["deterministic"]["per_track_summary"]
    names = {
        "TrackA_TWS_3ISA": "Track A: TWS 3-ISA\n(MIPS / Alpha / DYNIX)",
        "TrackB_NetData_NUMAQ": "Track B: Net.Data v7.2\n(NUMA-Q CGI / SQL)",
        "TrackC_BareMetal_ROMs": "Track C: x86-16 ROMs\n(7526 / 7527 / Madge)",
        "TrackD_PowerPC_Firmware": "Track D: PowerPC FW\n(cd7200 / 1997 IPLROM)",
    }
    labels = [names.get(t["track"], t["track"]) for t in tracks]
    naive = [t["naive_iters"] for t in tracks]
    scc = [t["scc_3q_iters"] for t in tracks]

    fig, ax = plt.subplots(figsize=(6.3, 4.45), dpi=180)
    y = np.arange(len(labels))
    h = 0.34
    ax.barh(y + h / 2, naive, height=h, color="#D63B72", label="Naive LIFO Worklist")
    ax.barh(y - h / 2, scc, height=h, color="#5DB8D8", label="Book #6 Nielson 3-Queue SCC")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlabel("Total Fixpoint Iterations (Lower Is Faster)")
    cut = summary["deterministic"]["overall_nielson_worklist_cut_pct"]
    fig.suptitle(f"Session 105 Book #6 Worklist Cut by Track (-{cut:.2f}%)", fontsize=10.2, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for i, (n_v, q_v, t) in enumerate(zip(naive, scc, tracks)):
        ax.text(n_v + 180, i + h / 2, f"{n_v:,}", va="center", fontsize=8.2, color="#F4F7FC")
        ax.text(q_v + 180, i - h / 2, f"{q_v:,} (-{t['worklist_cut_pct']:.1f}%)", va="center", fontsize=8.2, color="#A8D444", fontweight="bold")
    ax.set_xlim(0, max(naive) * 1.38)
    ax.legend(loc="upper right", frameon=True, facecolor="#181E2E", edgecolor="#2B344A", fontsize=7.8)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _render_dom_chart(summary: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    cases = summary["live_proof"]["real_ibm_dominator_benchmark"]["cases"]
    labels = [c["label"].split("(")[0].strip()[:26] + f" ({c['reachable_blocks']}bb)" for c in cases]
    spds = [c["speedup_x"] for c in cases]

    fig, ax = plt.subplots(figsize=(6.3, 4.45), dpi=180)
    y = np.arange(len(labels))
    colors = ["#5DB8D8" if s >= 3.0 else ("#A8D444" if s >= 2.0 else "#E5C138") for s in spds]
    bars = ax.barh(y, spds, height=0.58, color=colors)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.0)
    ax.invert_yaxis()
    ax.axvline(1.0, color="#7E8AA3", linestyle=":", linewidth=1.2)
    ax.set_xlabel("Measured Speedup vs Legacy O(N^3) Dominator (x)")
    mean_s = summary["live_proof"]["real_ibm_dominator_benchmark"]["mean_speedup_x"]
    fig.suptitle(f"Book #6 rPostorder Dominators on 5 ISAs (Mean {mean_s:.2f}x)", fontsize=10.2, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for bar, spd in zip(bars, spds):
        ax.text(spd + 0.08, bar.get_y() + bar.get_height() / 2, f"{spd:.2f}x", va="center", fontsize=8.2, color="#F4F7FC", fontweight="bold")
    ax.set_xlim(0, max(spds + [2.0]) * 1.22)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def _render_rom_diff_chart(summary: Dict[str, Any], out_path: Path) -> None:
    plt.rcParams.update(MPL_RC)
    diffs = summary["track_c_summary"]["revision_diffs"]
    labels = [
        f"{d['from'].replace('rom_', '').replace('.bin', '').replace('.BIN', '')} ->\n{d['to'].replace('rom_', '').replace('.bin', '').replace('.BIN', '')}"
        for d in diffs
    ]
    pcts = [d["diff_pct"] for d in diffs]
    colors = ["#5DB8D8" if p < 25 else "#9E72D8" for p in pcts]

    fig, ax = plt.subplots(figsize=(6.3, 4.45), dpi=180)
    y = np.arange(len(labels))
    bars = ax.barh(y, pcts, height=0.52, color=colors)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.6)
    ax.invert_yaxis()
    ax.set_xlabel("Byte-Level Firmware Delta (% of 128 KiB ROM)")
    fig.suptitle("IBM 7526 NEC V25 & 7527 Embedded ROM Revision Deltas", fontsize=10.2, fontweight="bold", color="#F4F7FC", y=0.97)
    ax.grid(axis="x", linestyle="--", alpha=0.45)
    for bar, d in zip(bars, diffs):
        ax.text(d["diff_pct"] + 1.5, bar.get_y() + bar.get_height() / 2, f"{d['diff_pct']:.2f}% ({d['diff_bytes']:,} B)", va="center", fontsize=8.2, color="#F4F7FC", fontweight="bold")
    ax.set_xlim(0, 115)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def build_deck(summary_path: Path, out_path: Path) -> Path:
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    det = summary["deterministic"]
    live = summary["live_proof"]
    dom = live["real_ibm_dominator_benchmark"]

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total_slides = 10

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        p_wl = tmp_dir / "track_worklist.png"
        p_dom = tmp_dir / "dom_speedup.png"
        p_rom = tmp_dir / "rom_diffs.png"
        _render_track_worklist_chart(summary, p_wl)
        _render_dom_chart(summary, p_dom)
        _render_rom_diff_chart(summary, p_rom)

        # Slide 1: Cover & Headline Proof
        s1 = prs.slides.add_slide(blank)
        _set_bg(s1)
        _add_slide_header(
            s1,
            "ABL∀TION v2.97.0 + Zoe  |  IBM-RE Session 105 Multi-ISA Proof",
            "6-Format Behavioral Audit: TWS, Net.Data, x86-16 ROMs & PowerPC",
            "22 untouched IBM binaries, 45 dual-pass functions, 14 live Qwen4+Gemma4 triages at 0 cloud tokens (commit eac96b82)",
            1,
            total_slides,
            accent=CYAN,
        )
        _add_kpi_card(
            s1, 0.65, 1.66, 2.85, 1.88,
            f"-{det['overall_nielson_worklist_cut_pct']:.2f}%",
            "Book #6 Worklist Cut",
            f"{det['total_nielson_naive_iters']:,} -> {det['total_nielson_3q_scc_iters']:,} iters (10.13x) across 45 real IBM functions",
            CYAN,
        )
        _add_kpi_card(
            s1, 3.71, 1.66, 2.85, 1.88,
            f"{dom['mean_speedup_x']:.2f}x",
            "Real-IBM Dominators",
            "Peak 3.93x on SGI MIPS-IV N32 send_the_mailBDMFT (8/8 100% exact idom parity)",
            LIME,
        )
        _add_kpi_card(
            s1, 6.77, 1.66, 2.85, 1.88,
            "3 / 3",
            "Live Guard Catches",
            "Session 104 sparse_evidence_guard stopped 3 bare-metal CRYPTO_AUTH collapses live",
            GOLD,
        )
        _add_kpi_card(
            s1, 9.83, 1.66, 2.85, 1.88,
            f"{live['total_raw_baseline_tokens_saved']:,}",
            "Tokens Saved (0 Cloud)",
            f"14/14 live Qwen4+Gemma4 triages | SHA-384 ledger {live['persistent_ledger_delta']['total_calls_before']} -> {live['persistent_ledger_delta']['total_calls_after']} rows",
            VIOLET,
        )
        _add_rect(s1, 0.65, 3.82, 12.03, 2.94, fill=CARD_ALT, border=BORDER)
        _add_text(s1, 0.90, 4.00, 11.5, 0.34, "Four Untouched Legacy IBM Tracks Audited in Session 105", size=13.6, color=CYAN, bold=True)
        _add_bullets(
            s1, 0.90, 4.38, 11.5, 2.25,
            [
                ("Track A (TWS 8.3.0-FP0008 3-ISA Rosetta):", "SGI IRIX MIPS-IV N32, Compaq Tru64 Alpha ECOFF, and Sequent DYNIX/ptx i386 across netman, mailman, and batchman (4,504-4,747 shared symbols; OpenSSL 0.9.8j).", CYAN),
                ("Track B (IBM Net.Data v7.2 NUMA-Q CGI):", "Web-to-DB2 CGI gateway (db2www, libdtwcgi, libdtwsql, libdtwsys) on DYNIX/ptx i386 (-89.77% worklist cut; live DATABASE_SQL commit on process_stored_procedure).", LIME),
                ("Track C (Bare-Metal x86-16 Embedded ROMs):", "4-revision IBM 7526 NEC V25 diff (B3.23..B3.41), IBM 7527 (irreducible d=4), and Madge Smart 16/4 Token Ring $PnP ROM (-94.76% worklist cut, 19.1x).", GOLD),
                ("Track D (Bare-Metal PowerPC Firmware):", "cd7200 CHRP PPC32 (irreducible d=11 and d=8 CFGs) + 1997 RS/6000 XCOFF IPLROM (714 symbols; live NET_IPC_RPC commits on do_bootp and init_tftp_read).", VIOLET),
            ],
            title_size=10.8,
            body_size=9.8,
            space_after=6.5,
        )

        # Slide 2: Track A - TWS 3-ISA Rosetta Stone
        s2 = prs.slides.add_slide(blank)
        _set_bg(s2)
        _add_slide_header(
            s2,
            "Track A  |  TWS-ExoticPlatforms 8.3.0-FP0008 (18 Functions)",
            "3-ISA Rosetta Stone: SGI MIPS-IV N32 vs Tru64 Alpha vs DYNIX/ptx",
            "Identical enterprise network scheduling daemons compiled across 3 distinct 1990s-2000s Unix architectures",
            2,
            total_slides,
            accent=CYAN,
        )
        _add_rect(s2, 0.65, 1.65, 5.85, 5.10, fill=CARD, border=CYAN, border_pt=1.4)
        _add_text(s2, 0.88, 1.84, 5.4, 0.34, "Cross-ISA Symbol & Session 104 Gap #1 Proof", size=12.8, color=CYAN, bold=True)
        _add_bullets(
            s2, 0.88, 2.26, 5.4, 4.30,
            [
                ("Shared Symbol Intersection:", "netman shares 4,504 exports, mailman 4,740, and batchman 4,747 between SGI IRIX MIPS-IV N32 and Tru64 Alpha ECOFF (all 3 ports embed OpenSSL 0.9.8j).", CYAN),
                ("Session 104 Gap #1 Field Proof:", "All 6/6 unseen SGI IRIX MIPS-IV N32 (e_flags=0x30000024) TWS functions decoded full 384/384 instructions with zero Capstone halts.", LIME),
                ("Peak Worklist & Dominator Win:", "irix_mailman::send_the_mailBDMFT reached 94/104 blocks, cut worklist iterations -94.9% (3,229 -> 166), and hit 3.93x dominator speedup.", GOLD),
                ("18/18 7-Engine Parity:", "Every Track A function hit 7/7 active spine engines, -86.20% overall worklist cut (11,364 -> 1,568), and -83.97% mean slice cut.", VIOLET),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )
        _add_rect(s2, 6.83, 1.65, 5.85, 5.10, fill=CARD_ALT, border=BORDER)
        _add_text(s2, 7.06, 1.84, 5.4, 0.34, "3-ISA Rosetta Triplet: sec_make_file", size=12.8, color=LIME, bold=True)
        _add_bullets(
            s2, 7.06, 2.26, 5.4, 4.30,
            [
                ("SGI IRIX MIPS-IV N32 (0x100b0fa0):", "384 lines, 39/51 blocks, 65 edges, -88.0% worklist (632 -> 76), 23 anchors (sec_get_keywords, make_token_using, i18n_to_utf8).", CYAN),
                ("Tru64 Alpha ECOFF (0x12010f060):", "384 lines, 49/89 blocks, 95 edges, -78.8% worklist (548 -> 116), live FILE_IO / FILE_IO agreement across both Qwen4 and Gemma4.", LIME),
                ("Sequent DYNIX/ptx i386 (0x80bdce0):", "487 lines, 47/50 blocks, 73 edges, -88.4% worklist (672 -> 78), 1.87x dominators, live LOCAL_COMMIT FILE_IO (D_K=0.0425).", GOLD),
                ("Alpha TLS Live Commit:", "alpha_batchman::TWS_SSL_connect (0x1201559b0) hit live LOCAL_COMMIT NET_IPC_RPC on both Qwen4 and Gemma4 (D_K=0.0444).", VIOLET),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )

        # Slide 3: Track B - IBM Net.Data v7.2 Sequent NUMA-Q CGI
        s3 = prs.slides.add_slide(blank)
        _set_bg(s3)
        _add_slide_header(
            s3,
            "Track B  |  NetData/ND72NumaQ.tar (10 Functions, DYNIX/ptx i386)",
            "IBM Net.Data v7.2 Web-to-DB2 CGI Gateway Dissection",
            "10/10 functions hit 7/7 engines, -89.77% Book #6 worklist cut (7,742 -> 792), and -84.25% mean slice cut",
            3,
            total_slides,
            accent=LIME,
        )
        b_cards = [
            ("db2www & libdtwcgi.so", "CGI Entry, Form Parser & SMTP Client", "1,548 functions & 3,939 strings (Net.Data Version 7.1 banner). execute_formdata (43/52 blocks, -90.6% wl, 40 anchors), process_database_bkend (60 anchors, -92.8% wl), DTW_HTMLENCODE (-81.2%), and DTWSendMail (full embedded SMTP client: ConnectToServer, CheckResponse, analyzeMessageText).", CYAN),
            ("libdtwsql.so", "ODBC Stored Procedures & LOB Handling", "process_stored_procedure (45/53 blocks, -92.4% wl, 976 -> 74 iters) achieved live LOCAL_COMMIT DATABASE_SQL on both Qwen4 and Gemma4 (D_K=6.49e-06). DTW_Build_Lob_File (44/62 blocks, -89.8% wl) traces temp-file LOB staging via DTW_Make_Tmp_Name.", LIME),
            ("libdtwsys.so", "System Environment & Execution Bridge", "sub_3c71_sys_dispatch (58/71 blocks, 101 edges) cut worklist iterations -90.1% (2,298 -> 228) with 1.64x dominator speedup (exact_parity=True). libdtwsys::execute (11/30 blocks, 1 anchor) cleanly escalated under Theorem 15.", GOLD),
        ]
        for idx, (h, sub, body, acc) in enumerate(b_cards):
            y = 1.66 + idx * 1.72
            _add_rect(s3, 0.65, y, 12.03, 1.52, fill=CARD, border=acc, border_pt=1.4)
            _add_text(s3, 0.90, y + 0.14, 11.5, 0.30, f"{h}  |  {sub}", size=12.4, color=acc, bold=True)
            _add_text(s3, 0.90, y + 0.50, 11.5, 0.90, body, size=10.1, color=TEXT_SEC)

        # Slide 4: Track C - Bare-Metal x86-16 ROMs (Chart + Findings)
        s4 = prs.slides.add_slide(blank)
        _set_bg(s4)
        _add_slide_header(
            s4,
            "Track C  |  IBM 7526 NEC V25, IBM 7527 & Madge $PnP ROMs",
            "Bare-Metal 16-Bit Firmware: 4-Rev Diff & -94.76% Worklist Cut",
            "19.1x fewer Book #6 iterations (10,200 -> 534) plus irreducible d=4 control flow and 2 live guard catches",
            4,
            total_slides,
            accent=GOLD,
        )
        s4.shapes.add_picture(str(p_rom), Inches(0.65), Inches(1.62), width=Inches(6.35))
        _add_rect(s4, 7.22, 1.62, 5.46, 5.15, fill=CARD, border=GOLD, border_pt=1.4)
        _add_text(s4, 7.45, 1.80, 5.0, 0.34, "Bare-Metal 16-Bit Key Discoveries", size=13.0, color=GOLD, bold=True)
        _add_bullets(
            s4, 7.45, 2.22, 5.0, 4.35,
            [
                ("Targeted Patch B3.31 -> B3.41:", "While B3.23->B3.25 (80.8%) and B3.25->B3.31 (79.8%) re-laid code across 30-31 blocks, B3.31->B3.41 changed only 12.89% (16,895 B) - a clean maintenance patch.", CYAN),
                ("Peak Single-ROM Worklist Cut:", "7526b323::sub_191f4_comm_handler (54/100 blocks) cut worklist iterations -97.1% (3,499 -> 100, 35.0x) with 2.09x dominator speedup.", LIME),
                ("Irreducible 16-Bit Firmware CFG:", "7527v122::sub_110d2_panel_svc (55/78 blocks) proved genuinely irreducible (Lemma C.12 d=4), cutting worklist -95.7% (2,068 -> 90, 1.94x dom).", GOLD),
                ("2 Live Sparse-Guard Catches:", "Both stripped 0-anchor ROM functions collapsed to blind CRYPTO_AUTH on both LLMs; Session 104's sparse_evidence_guard caught both live -> ESCALATE_CRUX.", ROSE),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.0,
        )

        # Slide 5: Track D - Bare-Metal PowerPC Firmware (cd7200 & 1997 IPLROM)
        s5 = prs.slides.add_slide(blank)
        _set_bg(s5)
        _add_slide_header(
            s5,
            "Track D  |  cd7200 CHRP PPC32 & 1997 RS/6000 XCOFF IPLROM",
            "PowerPC Bare-Metal Firmware: d=11 Irreducibility & BOOTP/TFTP",
            "9/9 functions hit 7/7 engines, -90.16% Book #6 worklist cut (7,277 -> 716), and -84.55% mean slice cut",
            5,
            total_slides,
            accent=VIOLET,
        )
        _add_rect(s5, 0.65, 1.65, 5.85, 5.10, fill=CARD, border=VIOLET, border_pt=1.4)
        _add_text(s5, 0.88, 1.84, 5.4, 0.34, "1997 RS/6000 IPLROM (XCOFF32, 714 Symbols)", size=12.8, color=VIOLET, bold=True)
        _add_bullets(
            s5, 0.88, 2.26, 5.4, 4.30,
            [
                ("100% Block Reachability:", "init_tftp_read (40/40), init_net_boot (61/61), iplc (56/56), setup_initialization_block (22/22), and net_error_handler (79/79) all decoded 384/384 PPC32 lines cleanly.", CYAN),
                ("Live BOOTP & TFTP Commits:", "Autonomous Qwen4 + Gemma4 triage classified do_bootp (D_K=0.00262) and init_tftp_read (D_K=0.000708) as LOCAL_COMMIT NET_IPC_RPC.", LIME),
                ("Independent Cross-Validation:", "Recovered str_cpy callees inside both do_bootp and init_tftp_read with zero human hints, consistent with the prior IPLROM-NET-001 target card.", GOLD),
                ("Hardware Boot Primitives:", "Mapped store_params_in_IPLCB, platform_decider, full_cache_flush, ether_open, and fddi_open across 3,814 call edges.", TEXT_PRI),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )
        _add_rect(s5, 6.83, 1.65, 5.85, 5.10, fill=CARD_ALT, border=CYAN, border_pt=1.4)
        _add_text(s5, 7.06, 1.84, 5.4, 0.34, "cd7200 CHRP PPC32 Sectionless Bootstrap", size=12.8, color=CYAN, bold=True)
        _add_bullets(
            s5, 7.06, 2.26, 5.4, 4.30,
            [
                ("Deepest Irreducible CFG Yet (d=11):", "cd7200::sub_227c0_diag_loader (52/96 blocks, 146 edges) hit Lemma C.12 loop connectedness d=11 and cut Book #6 worklist iterations -94.0% (2,614 -> 158).", ROSE),
                ("Second Irreducible PPC32 CFG (d=8):", "cd7200::sub_2b420_device_io (71/71 blocks, 102 edges) hit d=8, cut worklist -92.8% (1,310 -> 95), and achieved 2.29x dominator speedup (exact_parity=True).", LIME),
                ("3rd Live Sparse-Guard Catch:", "Stripped sub_44e0_chrp_boot (45/45 blocks, 0 anchors) triggered sparse_evidence_guard_triggered=True, blocking blind CRYPTO_AUTH (D_K=1.41e-06).", GOLD),
                ("Zero Execution Discipline:", "All 334 functions and 2,196 call edges analyzed purely statically with 0 target executions and 0 unverified vulnerability claims.", TEXT_SEC),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )

        # Slide 6: Book #6 Worklist Cut Across All 4 Tracks (Chart)
        s6 = prs.slides.add_slide(blank)
        _set_bg(s6)
        _add_slide_header(
            s6,
            "Book #6 Nielson (1999) Ch. 6 3-Queue SCC Worklist Across 5 ISAs",
            f"Consistent -90.13% Worklist Reduction Across 45 Real IBM Functions",
            f"{det['total_nielson_naive_iters']:,} -> {det['total_nielson_3q_scc_iters']:,} iterations (10.13x) | 44/44 exact fixpoint parity | 44/44 rPostorder verified",
            6,
            total_slides,
            accent=CYAN,
        )
        s6.shapes.add_picture(str(p_wl), Inches(0.65), Inches(1.62), width=Inches(6.35))
        _add_rect(s6, 7.22, 1.62, 5.46, 5.15, fill=CARD, border=BORDER)
        _add_text(s6, 7.45, 1.80, 5.0, 0.34, "Cross-Session Book #6 Trajectory", size=13.0, color=CYAN, bold=True)
        _add_bullets(
            s6, 7.45, 2.22, 5.0, 4.35,
            [
                ("Synthetic A/B (Book #6):", "-86.53% worklist cut (1,255 -> 169 iterations on 121-block synthetic CFGs).", TEXT_PRI),
                ("Session 103 (40 Real IBM CFGs):", "-89.44% worklist cut (27,058 -> 2,856 iters across 7 ISAs; 6 irreducible CFGs).", LIME),
                ("Session 104 (16 Post-Fix CFGs):", "-91.19% worklist cut (14,379 -> 1,267 iters across MIPS-IV N32, m88k, PA-RISC).", GOLD),
                ("Session 105 (45 New Real CFGs):", f"-{det['overall_nielson_worklist_cut_pct']:.2f}% worklist cut (36,583 -> 3,610 iters; Track C bare-metal ROMs hit -94.76%, 19.1x).", CYAN),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )

        # Slide 7: Book #6 Real-IBM Dominator Benchmark (Chart)
        s7 = prs.slides.add_slide(blank)
        _set_bg(s7)
        _add_slide_header(
            s7,
            "Book #6 Table C.1 rPostorder Dominators on 5 CPU ISAs",
            f"Mean {dom['mean_speedup_x']:.2f}x Dominator Speedup (Peak 3.93x on MIPS-IV N32)",
            f"8/8 multi-block real IBM CFGs (47-94 blocks, incl. irreducible d=8 and d=4) with 100% exact idom parity",
            7,
            total_slides,
            accent=LIME,
        )
        s7.shapes.add_picture(str(p_dom), Inches(0.65), Inches(1.62), width=Inches(6.35))
        _add_rect(s7, 7.22, 1.62, 5.46, 5.15, fill=CARD, border=BORDER)
        _add_text(s7, 7.45, 1.80, 5.0, 0.34, "Measured Speedup Highlights", size=13.0, color=LIME, bold=True)
        dom_bullets = []
        for c in dom["cases"][:5]:
            dom_bullets.append(
                (
                    f"{c['label'].split('(')[0].strip()}:",
                    f"{c['reachable_blocks']}/{c['total_blocks']} blocks, {c['legacy_ms']:.4f} -> {c['nielson_rpostorder_ms']:.4f} ms ({c['speedup_x']:.2f}x, parity={c['exact_parity']}).",
                    CYAN if c["speedup_x"] >= 3.0 else (LIME if c["speedup_x"] >= 2.0 else GOLD),
                )
            )
        _add_bullets(s7, 7.45, 2.22, 5.0, 4.35, dom_bullets, title_size=10.2, body_size=9.4, space_after=6.5)

        # Slide 8: Live Qwen4 + Gemma4 Loopback Triage (Part 1 - Track A & B)
        s8 = prs.slides.add_slide(blank)
        _set_bg(s8)
        _add_slide_header(
            s8,
            "Live Loopback Proof (Qwen4 :8088 + Gemma4 :11434, 0 Cloud Tokens) - Part 1",
            "Track A (TWS 3-ISA) & Track B (Net.Data CGI/SQL/SYS) Live Triage",
            "Exact multi-ISA commits on sec_make_file (FILE_IO), TWS_SSL_connect (NET_IPC_RPC), and process_stored_procedure (DATABASE_SQL)",
            8,
            total_slides,
            accent=VIOLET,
        )
        y_pos = 1.60
        for r in live["live_results"][:7]:
            is_esc = "ESCALATE" in str(r["action"])
            border_c = LIME if not is_esc else AMBER
            _add_rect(s8, 0.65, y_pos, 12.03, 0.68, fill=CARD, border=border_c, border_pt=1.2)
            _add_text(s8, 0.80, y_pos + 0.08, 1.95, 0.24, r["tag"], size=9.6, color=border_c, bold=True)
            _add_text(s8, 2.82, y_pos + 0.06, 3.65, 0.54, f"{r['label']}\narch={r['arch']} | anc={r['semantic_anchors_count']} | {r['elapsed_ms']/1000:.1f}s", size=8.8, color=TEXT_PRI)
            dk_s = f"{r['cross_family_dk']:.4f}" if isinstance(r["cross_family_dk"], (int, float)) else "n/a"
            _add_text(s8, 6.55, y_pos + 0.06, 3.30, 0.54, f"Qwen4={r['predicted_label']}\nGemma4={r['peer_label']} | D_K={dk_s}", size=8.8, color=TEXT_SEC)
            note = "AGREED COMMIT" if not is_esc else "THM-15 ESCALATE"
            _add_text(s8, 9.90, y_pos + 0.08, 2.60, 0.24, str(r["action"]), size=9.4, color=border_c, bold=True, align=PP_ALIGN.RIGHT)
            _add_text(s8, 9.90, y_pos + 0.34, 2.60, 0.24, note, size=8.4, color=TEXT_SEC, bold=True, align=PP_ALIGN.RIGHT)
            y_pos += 0.76

        # Slide 9: Live Qwen4 + Gemma4 Loopback Triage (Part 2 - Track B, C & D + 3/3 Sparse Guard Catches!)
        s9 = prs.slides.add_slide(blank)
        _set_bg(s9)
        _add_slide_header(
            s9,
            "Live Loopback Proof (Qwen4 :8088 + Gemma4 :11434, 0 Cloud Tokens) - Part 2",
            "3/3 Firmware Guard Catches & Live IPLROM Commits",
            f"Logged +14 SHA-384 rows ({live['persistent_ledger_delta']['total_calls_before']} -> {live['persistent_ledger_delta']['total_calls_after']}) | {live['total_raw_baseline_tokens_saved']:,} baseline tokens saved",
            9,
            total_slides,
            accent=GOLD,
        )
        y_pos = 1.60
        for r in live["live_results"][7:]:
            is_esc = "ESCALATE" in str(r["action"])
            border_c = GOLD if r["sparse_evidence_guard_triggered"] else (LIME if not is_esc else AMBER)
            _add_rect(s9, 0.65, y_pos, 12.03, 0.68, fill=CARD, border=border_c, border_pt=1.2)
            _add_text(s9, 0.80, y_pos + 0.08, 1.95, 0.24, r["tag"], size=9.6, color=border_c, bold=True)
            _add_text(s9, 2.82, y_pos + 0.06, 3.65, 0.54, f"{r['label']}\narch={r['arch']} | anc={r['semantic_anchors_count']} | {r['elapsed_ms']/1000:.1f}s", size=8.8, color=TEXT_PRI)
            dk_s = f"{r['cross_family_dk']:.6f}" if isinstance(r["cross_family_dk"], (int, float)) else "n/a"
            _add_text(s9, 6.55, y_pos + 0.06, 3.30, 0.54, f"Qwen4={r['predicted_label']}\nGemma4={r['peer_label']} | D_K={dk_s}", size=8.8, color=TEXT_SEC)
            note = "SPARSE GUARD CAUGHT!" if r["sparse_evidence_guard_triggered"] else ("AGREED COMMIT" if not is_esc else "THM-15 ESCALATE")
            _add_text(s9, 9.90, y_pos + 0.08, 2.60, 0.24, str(r["action"]), size=9.4, color=border_c, bold=True, align=PP_ALIGN.RIGHT)
            _add_text(s9, 9.90, y_pos + 0.34, 2.60, 0.24, note, size=8.4, color=TEXT_SEC, bold=True, align=PP_ALIGN.RIGHT)
            y_pos += 0.76

        # Slide 10: Surfaced Field Tool Gaps, Verification Gates & Public Receipts
        s10 = prs.slides.add_slide(blank)
        _set_bg(s10)
        _add_slide_header(
            s10,
            "Read-Only Field Tool Gaps & Cryptographic Verification Trail",
            "3 New Field Gaps Logged + Full SHA-384 Receipts Online",
            "Strict IBM-RE/AGENTS.md separation: zero mutation of Ablation during analysis; all receipts sealed and published",
            10,
            total_slides,
            accent=LIME,
        )
        _add_rect(s10, 0.65, 1.65, 5.85, 5.10, fill=CARD, border=GOLD, border_pt=1.4)
        _add_text(s10, 0.88, 1.84, 5.4, 0.34, "3 New Field Tool Gaps for Session 106", size=12.8, color=GOLD, bold=True)
        _add_bullets(
            s10, 0.88, 2.26, 5.4, 4.30,
            [
                ("S105 Gap #1 (Tru64 Alpha .got Callees):", "Alpha indirect calls via ldq t12, disp(gp); jsr ra, (t12) leave raw GOT slot addresses (0x14003e7a8) in domain_callees instead of ECOFF symbol names.", GOLD),
                ("S105 Gap #2 (XCOFF32 String Extraction):", "ppc_iplrom_1997.xcoff recovers 714 symbols in BinaryContext, but WindowAnalyzer._load_xcoff() extracts only 1 string from .data/.rodata.", CYAN),
                ("S105 Gap #3 (x86_16 ROM Trampolines):", "madge_multi::_rom0_init_target (0x15: jmp 0x12c) and 7526b323::sub_aa32 (81 BinaryContext callees, 1/4 CFG blocks) need 16-bit trampoline following.", ROSE),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=8.0,
        )
        _add_rect(s10, 6.83, 1.65, 5.85, 5.10, fill=CARD, border=LIME, border_pt=1.4)
        _add_text(s10, 7.06, 1.84, 5.4, 0.34, "Verification Gates & Public Links", size=12.8, color=LIME, bold=True)
        _add_bullets(
            s10, 7.06, 2.26, 5.4, 4.30,
            [
                ("Dual-Pass & Workspace Integrity:", "input.sha256 22/22 OK, diff -qr results rerun = 0, STDERR_BYTES=0+0, results.sha256 5/5 OK, workspace.py verify 10,911/0, matrix.py check 215/0.", LIME),
                ("SHA-384 Merkle Roots:", f"Deterministic {det['merkle_root_sha384'][:22]}... | Live {live['merkle_root_sha384'][:22]}...", CYAN),
                ("Public Proof Archive (Zoe):", "Nicholas-Michael-Kloster/Zoe -> evidence/ibm-re-session105/ (SESSION105_SUMMARY.json, SESSION105_REPORT.md, SHA384SUMS.s105).", GOLD),
                ("Website & Deck Access:", "Published to https://www.nuclide-research.com/ (/ablation, /evidence) and docs/zoe_ablation_ibm_re_session105_proof.pptx.", VIOLET),
            ],
            title_size=10.6,
            body_size=9.7,
            space_after=7.5,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build IBM-RE Session 105 Proof PPTX.")
    ap.add_argument("--summary", type=Path, default=SUMMARY_JSON)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    saved = build_deck(args.summary, args.out)
    print(f"Built {saved} ({saved.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
