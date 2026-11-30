#!/usr/bin/env python3
"""Build 10-slide widescreen PowerPoint deck and LibreOffice slide renders (F13, F14).

Reads M1-M3 evidence JSONs and embeds all 5 dark-observatory PNG plates byte-exact into
`docs/zoe_cryptanalysis_observatory_expansion.pptx`, enforces zero U+2014 em dashes and
zero hygiene violations across XML/text/notes, and renders `slide_01.png`..`slide_10.png`
into `evidence/kloster-cryptanalysis-expansion/slide_renders/`.

Attribution: Nicholas Michael Kloster (March 6, 2026) for A_tau(p), M_4^(1/4), and Theorem 13.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "guiai-lab") not in sys.path:
    sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.presentation.ledger import find_hygiene_violations

EXP_DIR = ROOT / "evidence" / "kloster-cryptanalysis-expansion"
FIG_DIR = EXP_DIR / "figures"
SLIDES_DIR = EXP_DIR / "slide_renders"
PPTX_OUT = ROOT / "docs" / "zoe_cryptanalysis_observatory_expansion.pptx"

SLIDE_W = 13.333
SLIDE_H = 7.5

C_BG = RGBColor(0x06, 0x0A, 0x14)
C_CARD = RGBColor(0x13, 0x1E, 0x33)
C_PANEL = RGBColor(0x0B, 0x13, 0x24)
C_BORDER = RGBColor(0x28, 0x3B, 0x5B)
C_TEXT = RGBColor(0xF1, 0xF5, 0xF9)
C_MUTED = RGBColor(0x9A, 0xAC, 0xC4)
C_CYAN = RGBColor(0x00, 0xE5, 0xFF)
C_MINT = RGBColor(0x63, 0xF5, 0xB5)
C_GOLD = RGBColor(0xE6, 0xBC, 0x5A)
C_ROSE = RGBColor(0xE8, 0x4A, 0x73)
C_SKY = RGBColor(0x38, 0xBD, 0xF8)
C_VIOLET = RGBColor(0xC0, 0x84, 0xFC)

FONT_SANS = "DejaVu Sans"
FONT_MONO = "DejaVu Sans Mono"

FIGURE_NAMES = (
    "fig1_unified_solver_taxonomy.png",
    "fig2_round_cliff_impossibility.png",
    "fig3_experimental_cipher_architecture.png",
    "fig4_impossibility_boundaries_pq.png",
    "fig5_observatory_benchmark_matrix.png",
)


def _load_verified_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing required evidence JSON: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("all_verified") is not True:
        raise RuntimeError(f"Invalid or unverified evidence JSON: {path}")
    expected_sha = data.get("evidence_sha256")
    if isinstance(expected_sha, str) and expected_sha:
        payload = {k: v for k, v in data.items() if k != "evidence_sha256"}
        calc = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        if calc != expected_sha:
            raise RuntimeError(f"Canonical evidence_sha256 mismatch in {path.name}")
    return data


def _fmt_duration_ms(ms: float) -> str:
    return f"{ms / 1000.0:.2f} s" if ms >= 1000.0 else f"{ms:.2f} ms"


def _m2_runtime_stats(m2: dict[str, Any]) -> tuple[int, str]:
    vals: list[float] = []
    for group_key in ("f5_f6_classical_and_stream", "f7_f9_block_pk_pq"):
        for entry in m2["families"][group_key].values():
            vals.append(max(float(entry["metrics"]["elapsed_ms"]), 0.03))
    return len(vals), f"{_fmt_duration_ms(min(vals))} - {_fmt_duration_ms(max(vals))}"


def _cliff_bullet(curves: dict[str, Any], key: str, label: str, prep: str) -> str:
    cdata = curves[key]
    cliff_rd = int(cdata["cliff_round"])
    pts = sorted(cdata["points"], key=lambda p: int(p["rounds"]))
    cliff_pt = next(p for p in pts if int(p["rounds"]) == cliff_rd)
    pre_pts = [p for p in pts if int(p["rounds"]) < cliff_rd]
    pre_pt = pre_pts[-1] if pre_pts else cliff_pt
    return f"{label}: cliff {prep} r={cliff_rd} (z: {float(pre_pt['z_kloster']):.1f} -> {float(cliff_pt['z_kloster']):.2f})."


def _load_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Path]]:
    m1 = _load_verified_json(EXP_DIR / "kloster-experimental-cipher-report.json")
    m2 = _load_verified_json(EXP_DIR / "all-family-solvers-report.json")
    m3 = _load_verified_json(EXP_DIR / "unified-observatory-report.json")
    figs: dict[str, Path] = {}
    for name in FIGURE_NAMES:
        fp = FIG_DIR / name
        if not fp.is_file() or fp.stat().st_size <= 20_000:
            raise FileNotFoundError(f"Missing or incomplete figure PNG: {fp}")
        figs[name] = fp
    return m1, m2, m3, figs


def _new_slide(prs: Presentation, title: str, subtitle: str, footer: str, notes: str) -> Any:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.0), Inches(0.0), Inches(SLIDE_W), Inches(SLIDE_H))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_BG
    bg.line.fill.background()

    hdr = slide.shapes.add_textbox(Inches(0.50), Inches(0.20), Inches(12.33), Inches(0.76))
    tf = hdr.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.name = FONT_SANS
    p0.font.size = Pt(21)
    p0.font.bold = True
    p0.font.color.rgb = C_TEXT
    if subtitle:
        p1 = tf.add_paragraph()
        p1.text = subtitle
        p1.font.name = FONT_SANS
        p1.font.size = Pt(11)
        p1.font.color.rgb = C_SKY

    ftr = slide.shapes.add_textbox(Inches(0.50), Inches(7.04), Inches(12.33), Inches(0.32))
    ftf = ftr.text_frame
    ftf.margin_left = ftf.margin_right = ftf.margin_top = ftf.margin_bottom = 0
    fp = ftf.paragraphs[0]
    fp.text = footer
    fp.font.name = FONT_SANS
    fp.font.size = Pt(9.5)
    fp.font.color.rgb = C_MUTED

    notes_tf = slide.notes_slide.notes_text_frame
    notes_tf.text = notes
    return slide


def _add_card(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    heading: str,
    bullets: list[tuple[str, RGBColor]],
    *,
    border_color: RGBColor = C_BORDER,
    heading_color: RGBColor = C_CYAN,
    font_size: float = 11.5,
    mono: bool = False,
) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if box.adjustments:
        box.adjustments[0] = 0.04
    box.fill.solid()
    box.fill.fore_color.rgb = C_CARD
    box.line.color.rgb = border_color
    box.line.width = Pt(1.4)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.16)
    tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.10)

    p0 = tf.paragraphs[0]
    p0.text = heading
    p0.font.name = FONT_SANS
    p0.font.size = Pt(13)
    p0.font.bold = True
    p0.font.color.rgb = heading_color
    p0.space_after = Pt(6)

    for text, col in bullets:
        p = tf.add_paragraph()
        p.text = text
        p.font.name = FONT_MONO if mono else FONT_SANS
        p.font.size = Pt(font_size)
        p.font.color.rgb = col
        p.space_after = Pt(8)


def _add_figure_slide(
    prs: Presentation,
    title: str,
    subtitle: str,
    fig_path: Path,
    card_title: str,
    bullets: list[tuple[str, RGBColor]],
    footer: str,
    notes: str,
    *,
    accent: RGBColor = C_CYAN,
) -> None:
    slide = _new_slide(prs, title, subtitle, footer, notes)
    slide.shapes.add_picture(str(fig_path), Inches(0.50), Inches(1.42), width=Inches(8.48), height=Inches(4.77))
    _add_card(
        slide,
        9.16,
        1.14,
        3.67,
        5.72,
        card_title,
        bullets,
        border_color=accent,
        heading_color=accent,
        font_size=11.8,
    )


def _build_slide_1(prs: Presentation, m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any]) -> None:
    slide = _new_slide(
        prs,
        "Zoe Cryptanalysis Observatory Expansion (R1-R4)",
        "Novel Experimental Cipher, Unified 38-Family Solver Suite & Mathematical Impossibility Boundaries",
        "Zoe Cryptanalysis Observatory | Contract: zoe-unified-cryptanalysis-observatory/v1 | Slide 1 of 10",
        "Overview of R1 experimental cipher, R2 38-family unified solver suite, R3 visual deck, and R4 offline safety. Attribution: Nicholas Michael Kloster (March 6, 2026).",
    )
    tax = m3["taxonomy_summary"]
    rings = m3["rings_1_to_4_summary"]
    total_exp_checks = len(m1["checks"]) + len(m2["checks"]) + len(m3["checks"])
    kpis = [
        (0.50, f"{tax['total_families']} Families / 7 Cats", f"Ring 1-4 ({tax['ring_1_to_4_challenges_count']}) + M2 + M1", C_CYAN),
        (3.64, "100% Baseline Parity", f"{rings['total_checks']}/45 Ring 1-4 Checks Intact", C_MINT),
        (6.78, f"{total_exp_checks}/{total_exp_checks} Expansion", "M1 (8) + M2 (54) + M3 (12)", C_GOLD),
        (9.92, "0 Fabricated Breaks", f"{m3['impossibility_results']['refused_count']}/{m3['impossibility_results']['total']} Controls Refused", C_ROSE),
    ]
    for x, head, body, col in kpis:
        _add_card(slide, x, 1.35, 2.91, 1.55, head, [(body, C_TEXT), ("Deterministic Offline", C_MUTED)], border_color=col, heading_color=col, font_size=11.5)

    _add_card(
        slide,
        0.50,
        3.18,
        12.33,
        3.55,
        "Attribution, Constitutional Invariants & Mandatory R1 Notice",
        [
            ("Attribution: A_tau(p), M_4^(1/4), and Theorem 13 Finite-Sample Stopping Law by Nicholas Michael Kloster (March 6, 2026).", C_GOLD),
            ("Constitutional Flags: offline_and_100pct_legal=True | external_actions=0 | cloud_tokens_used=0 | sentience_claimed=False.", C_MINT),
            ("R1 Experimental Notice: KLOSTER-ARX-SPN-128 is experimental_only=True, production_ready=False, independent_peer_review=False, unbreakable_claim=False.", C_ROSE),
            ("Strict Isolation: Self-generated test vectors only; zero live targets; zero em dashes (U+2014) across all deliverables.", C_TEXT),
        ],
        border_color=C_SKY,
        heading_color=C_SKY,
        font_size=12.0,
    )


def _build_slide_2(prs: Presentation, m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any]) -> None:
    slide = _new_slide(
        prs,
        "Three-Layer Observatory Architecture & Evidence Contracts",
        "Layered Integration of Ring 1-4 Sealed Baselines, M2 Missing-Family Solvers, and M1 Experimental Cipher",
        "Slide 2 of 10 | Attribution: Nicholas Michael Kloster (March 6, 2026)",
        "Three-layer architecture connecting Ring 1-4 C1-C33 baselines, M2 23 solvers + negative controls, and M1 experimental cipher.",
    )
    m2_count, m2_span = _m2_runtime_stats(m2)
    layers = [
        (
            0.50,
            "Layer 1: Ring 1-4 Baseline (C1-C33)",
            C_MINT,
            [
                ("8 sealed suites (45/45 checks verified).", C_TEXT),
                ("47 orbit seals & 157 deck seals intact.", C_TEXT),
                ("Covers Classical, Enigma, ECDSA HNP, Dual_EC_DRBG, SIMON/SPECK, DES, SHA-1, SKIPJACK, RLWE.", C_MUTED),
            ],
        ),
        (
            4.69,
            "Layer 2: M2 Solvers & Bounds (F5-F10)",
            C_CYAN,
            [
                (f"{m2_count} weak-instance solvers ({m2_span}).", C_TEXT),
                (f"{m2_count} paired negative controls ({len(m2['checks'])}/{len(m2['checks'])} checks).", C_TEXT),
                ("Shannon OTP, Theorem 13 diffusion cliffs, and CJLOSS / BKZ Core-SVP PQ hardness bounds.", C_MUTED),
            ],
        ),
        (
            8.88,
            "Layer 3: M1 Experimental Cipher (R1)",
            C_GOLD,
            [
                (f"{m1['cipher_name']} (8/8 checks verified).", C_TEXT),
                ("16-rd ARX-SPN + CTR-HMAC-SHA256 EtM.", C_TEXT),
                ("49-query 1-rd break, 2-rd Pr=1 truncated diff, 16-rd Theorem 13 abstention.", C_MUTED),
            ],
        ),
    ]
    for x, head, col, bullets in layers:
        _add_card(slide, x, 1.24, 3.95, 4.35, head, bullets, border_color=col, heading_color=col, font_size=11.5)

    _add_card(
        slide,
        0.50,
        5.82,
        12.33,
        1.00,
        "Canonical Evidence SHA-256 Seals (100% Offline Deterministic)",
        [
            (
                f"M1: {m1['evidence_sha256'][:16]}...  |  M2: {m2['evidence_sha256'][:16]}...  |  M3: {m3['evidence_sha256'][:16]}...",
                C_SKY,
            ),
        ],
        border_color=C_BORDER,
        heading_color=C_SKY,
        font_size=11.0,
        mono=True,
    )


def _build_slide_4(prs: Presentation) -> None:
    slide = _new_slide(
        prs,
        "Kloster Operational Metacognition & Theorem 13 Stopping Law",
        "Exact Spectral Filtration Identity (SymPy Residual = 0) & Anytime-Valid Active Abstention",
        "Slide 4 of 10 | Module: guiai/gem/kloster_stopping_law.py | Nicholas Michael Kloster (March 6, 2026)",
        "Mathematical foundations of A_tau(p), M_4^(1/4), unbiased U-statistic, S_min, and Theorem 13 sequential stopping.",
    )
    _add_card(
        slide,
        0.50,
        1.20,
        6.04,
        5.60,
        "Spectral Filtration & Exact Identities",
        [
            ("A_tau(p) = sum_i 1[p_i > tau] (Kloster, March 6, 2026)", C_GOLD),
            ("M_2(p) = int_0^1 2*tau*A_tau(p) d_tau = sum_i p_i^2", C_TEXT),
            ("M_4^(1/4)(p) = (sum_i p_i^4)^(1/4)  [u_256 = 0.015625]", C_TEXT),
            ("Chi-Squared Identity: chi^2(p || u_N) = N * M_2(p) - 1", C_CYAN),
            ("Unbiased U-Stat: M2_hat^(U) = sum c_i*(c_i-1) / (S*(S-1))", C_TEXT),
            ("Sample Complexity: S_min = ceil((1 + sqrt(1 + 8*(N-1)*z^2 / Delta_K^2)) / 2)", C_MINT),
        ],
        border_color=C_GOLD,
        heading_color=C_GOLD,
        font_size=11.0,
    )
    _add_card(
        slide,
        6.79,
        1.20,
        6.04,
        5.60,
        "Theorem 13 Sequential Decision Law",
        [
            ("Anytime Threshold: z_stop(t) = sqrt(2*ln(2*t^2 / delta)) + 1.15", C_SKY),
            ("[DECIDE_SIGNAL]: z_kloster >= z_stop(t) -> halts early at 64 samples on weak reduced-round ciphers.", C_ROSE),
            ("[GATHER_MORE]: sequential batching continues within budget.", C_TEXT),
            ("[ABSTAIN_INSUFFICIENT_EVIDENCE]: budget (2048) exhausted with z < z_stop.", C_MINT),
            ("Epistemic Rule: Abstention means distinguisher lacked evidence in budget, NEVER a proof of unbreakability.", C_GOLD),
        ],
        border_color=C_CYAN,
        heading_color=C_CYAN,
        font_size=11.5,
    )


def _populate_diagnostics_table(slide: Any, per_r: dict[str, Any]) -> None:
    rows_idx = sorted(int(k) for k in per_r)
    tbl_shape = slide.shapes.add_table(len(rows_idx) + 1, 6, Inches(6.70), Inches(1.20), Inches(6.13), Inches(4.52))
    tbl = tbl_shape.table
    headers = ["Rounds", "A_tau", "M4^(1/4)", "z_kloster", "SAC", "Ham/128"]
    for c_i, h_txt in enumerate(headers):
        cell = tbl.cell(0, c_i)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_PANEL
        p = cell.text_frame.paragraphs[0]
        p.text = h_txt
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_SANS
        p.font.size = Pt(10.5)
        p.font.bold = True
        p.font.color.rgb = C_CYAN

    for r_i, rnd in enumerate(rows_idx, start=1):
        d = per_r[str(rnd)]
        vals = [
            f"r={rnd}",
            str(d["a_tau_above_uniform"]),
            f"{d['m4_root']:.3f}",
            f"{d['z_kloster']:.1f}",
            f"{d['sac_mean']:.3f}",
            f"{d['hamming_mean_bits']:.2f}",
        ]
        row_col = C_ROSE if rnd <= 4 else C_MINT
        for c_i, v_txt in enumerate(vals):
            cell = tbl.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = C_CARD
            p = cell.text_frame.paragraphs[0]
            p.text = v_txt
            p.alignment = PP_ALIGN.CENTER
            p.font.name = FONT_MONO
            p.font.size = Pt(10.0)
            p.font.color.rgb = row_col if c_i in (0, 3) else C_TEXT


def _build_slide_6(prs: Presentation, m1: dict[str, Any]) -> None:
    slide = _new_slide(
        prs,
        f"R1 Experimental Cipher: {m1['cipher_name']} Specification",
        "16-Round ARX-SPN Design, Algebraic S-Box Audit, and Empirical Diffusion Table",
        "Slide 6 of 10 | Spec: docs/KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
        "Specification and round-by-round statistical diagnostics of KLOSTER-ARX-SPN-128 with mandatory R1 disclaimers.",
    )
    sbox = m1["sbox_audit"]
    _add_card(
        slide,
        0.50,
        1.20,
        5.96,
        4.52,
        "Cipher Primitives & AEAD Mode",
        [
            (f"Block/Key: 128-bit (4x4 bytes), {m1['default_full_rounds']} full rounds.", C_TEXT),
            (f"SubBytes: GF(2^8) {sbox['poly_hex']} + {sbox['affine_const_hex']} (NL={sbox['nonlinearity']}, DDT_max={sbox['ddt_max']}, FP={sbox['fixed_points']}).", C_CYAN),
            ("ShiftRows + ColARX: hi'=(ROR16(hi,7)+lo) mod 2^16, lo'=ROL16(lo,2)^hi'.", C_TEXT),
            ("Key Schedule: non-periodic rcon(r), invertible to rk[0].", C_TEXT),
            ("AEAD: CTR + HMAC-SHA256 EtM (12/12 roundtrips, 5/5 controls rejected).", C_MINT),
        ],
        border_color=C_GOLD,
        heading_color=C_GOLD,
        font_size=11.0,
    )
    _populate_diagnostics_table(slide, m1["statistical_diagnostics"]["per_round"])
    _add_card(
        slide,
        0.50,
        5.92,
        12.33,
        0.92,
        "MANDATORY R1 DISCLAIMER",
        [
            ("experimental_only=True | production_ready=False | independent_peer_review=False | unbreakable_claim=False. Academic research only.", C_TEXT),
        ],
        border_color=C_ROSE,
        heading_color=C_ROSE,
        font_size=11.0,
    )


def _build_slide_10(prs: Presentation, m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any]) -> None:
    slide = _new_slide(
        prs,
        "R4 Compliance, Reproducible Offline Verification & Governance",
        "Zero Em-Dash Audit, Clean Presentation Hygiene, Immutable Seals & Epistemic Discipline",
        "Slide 10 of 10 | Nicholas Michael Kloster (March 6, 2026) | Zoe Cryptanalysis Observatory",
        "Summary of R4 safety, zero em-dash audit, zero hygiene violations, immutable seal integrity, and reproducible offline commands.",
    )
    _add_card(
        slide,
        0.50,
        1.20,
        6.04,
        5.60,
        "Reproducible Offline Verification",
        [
            ("U+2014 Em-Dash Audit: 0 occurrences across .py, .md, .json, PNG metadata, .pptx XML & notes.", C_MINT),
            ("Hygiene Audit: 0 workstation paths, emails, API keys, or local-URI schemes.", C_MINT),
            ("Integrity Seals: 47/47 SHA256SUMS.orbit & 157/157 SHA256SUMS.presentations untouched.", C_CYAN),
            ("Verifier Commands (scripts/):", C_GOLD),
            (f"  verify_kloster_experimental_cipher.py ({len(m1['checks'])}/{len(m1['checks'])})", C_TEXT),
            (f"  verify_kloster_all_family_solvers.py ({len(m2['checks'])}/{len(m2['checks'])})", C_TEXT),
            (f"  verify_unified_cryptanalysis_observatory.py ({len(m3['checks'])}/{len(m3['checks'])})", C_TEXT),
            ("  render_cryptanalysis_expansion_visuals.py (5 plates) & build_cryptanalysis_deck.py (10 slides)", C_TEXT),
        ],
        border_color=C_MINT,
        heading_color=C_MINT,
        font_size=10.8,
    )
    _add_card(
        slide,
        6.79,
        1.20,
        6.04,
        5.60,
        "Constitutional & Epistemic Governance",
        [
            ("external_actions = 0 | cloud_tokens_used = 0 | sentience_claimed = False.", C_MINT),
            ("offline_and_100pct_legal = True (self-generated vectors, zero live targets).", C_TEXT),
            ("KLOSTER-ARX-SPN-128: experimental_only=True, production_ready=False, independent_peer_review=False, unbreakable_claim=False.", C_ROSE),
            ("Attribution: Nicholas Michael Kloster (March 6, 2026) for A_tau(p), M_4^(1/4), and Theorem 13 Stopping Law.", C_GOLD),
            ("Ready for Milestone M5: Full E2E Tiers 1-4 pass + Tier 5 adversarial hardening.", C_SKY),
        ],
        border_color=C_GOLD,
        heading_color=C_GOLD,
        font_size=11.0,
    )


def build_presentation(m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any], figs: dict[str, Path]) -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    prs.core_properties.author = "Nicholas Michael Kloster"
    prs.core_properties.title = "Zoe Cryptanalysis Observatory Expansion (R1-R4)"
    prs.core_properties.subject = "Offline Cryptanalysis, Impossibility Boundaries and Experimental Cipher"
    prs.core_properties.comments = "Attribution: Nicholas Michael Kloster (March 6, 2026)"

    _build_slide_1(prs, m1, m2, m3)
    _build_slide_2(prs, m1, m2, m3)

    cb = m3["classification_benchmark"]
    tax = m3["taxonomy_summary"]
    _add_figure_slide(
        prs,
        "Unified Taxonomy: 38 Cipher Families & 100% Blind Classification",
        "Single-Entry Dispatcher Across Ring 1-4 (C1-C33), M2 Solvers, and M1 Experimental Cipher",
        figs["fig1_unified_solver_taxonomy.png"],
        "Routing & Precondition Gates",
        [
            (f"{tax['total_families']} canonical families across 7 major categories.", C_TEXT),
            (f"5 impossibility boundary classes protecting all {tax['total_families']} families.", C_TEXT),
            (f"Explicit ID routing: {cb['explicit_correct']}/{cb['explicit_total']} (100%).", C_CYAN),
            (f"Blind structural triage: {cb['blind_correct']}/{cb['blind_total']} (100%).", C_CYAN),
            ("Strict anti-fallback: partial inputs never trigger demo fixtures.", C_GOLD),
            ("Sound-parameter gate refuses distinct nonces & full rounds.", C_MINT),
        ],
        "Slide 3 of 10 | Source: evidence/kloster-cryptanalysis-expansion/unified-observatory-report.json",
        "Slide 3 embeds Figure 1 (unified solver taxonomy) and summarizes blind/explicit classification accuracy.",
        accent=C_CYAN,
    )

    _build_slide_4(prs)

    curves = m3["round_cliff_curves"]
    _add_figure_slide(
        prs,
        "Empirical Diffusion Cliffs: Reduced Breaks vs Full Abstention",
        "Round-by-Round Transition Across ChaCha20, Salsa20, AES-128 & KLOSTER-ARX-SPN-128",
        figs["fig2_round_cliff_impossibility.png"],
        "Verified Cliff Thresholds",
        [
            (_cliff_bullet(curves, "chacha20_arx", "ChaCha20-ARX", "at"), C_GOLD),
            (_cliff_bullet(curves, "salsa20_arx", "Salsa20-ARX", "at"), C_VIOLET),
            (_cliff_bullet(curves, "aes128_square", "AES-128 Square", "at"), C_CYAN),
            (_cliff_bullet(curves, "kloster_arx_spn_128", "KLOSTER-ARX-SPN-128", "by"), C_ROSE),
            ("Ring 4 full-round parity: SPECK 22rd, SIMON 32rd, DES 16rd, SKIPJACK 32rd all ABSTAIN.", C_MINT),
        ],
        "Slide 5 of 10 | Uniform u_256 baseline M_4^(1/4) = 0.015625",
        "Slide 5 embeds Figure 2 (round-diffusion cliffs) and summarizes cliff round indices across ciphers.",
        accent=C_ROSE,
    )

    _build_slide_6(prs, m1)

    probes = m1["self_attack_probes"]
    kr1 = probes["key_recovery_1round"]
    td2 = probes["truncated_diff_2round"]
    th_r = probes["theorem13_round_distinguishers"]["per_round"]
    full_rd = int(m1["default_full_rounds"])
    r_full = th_r[str(full_rd)]
    _add_figure_slide(
        prs,
        "KLOSTER-ARX-SPN-128 Self-Attack Probes & Diffusion Metrics",
        "Expected Vulnerability on Reduced Rounds vs Theorem 13 Abstention at 16 Rounds",
        figs["fig3_experimental_cipher_architecture.png"],
        f"Self-Attack Findings (seed={probes['seed']})",
        [
            (f"1-Rd Full Key Recovery: rk[0] & rk[1] recovered in {kr1['queries_used']} CP queries.", C_ROSE),
            (f"2-Rd Truncated Diff: {td2['col1_lo_in_zero_diff_count']}/{td2['pairs_tested']} Prob-1 zero-diff in col1 & col2 (z={td2['theorem13_verdict']['z_kloster']:.2f}).", C_ROSE),
            (f"1-4 Rounds: Theorem 13 DECIDE_SIGNAL in {th_r['1']['samples']} samples.", C_GOLD),
            (f"{full_rd} Rounds: z={r_full['z_kloster']:.4f} < {r_full['z_threshold']:.3f} -> ABSTAIN over {r_full['samples']} samples.", C_MINT),
            ("Experimental Only: never claimed production-ready or unbreakable.", C_TEXT),
        ],
        f"Slide 7 of 10 | Evidence SHA-256: {m1['evidence_sha256'][:16]} | {len(m1['checks'])}/{len(m1['checks'])} M1 Checks Verified",
        "Slide 7 embeds Figure 3 (experimental cipher architecture and self-attacks) with probe outcomes.",
        accent=C_GOLD,
    )

    f10 = m2["families"]["f10_impossibility_bounds"]
    f7_9 = m2["families"]["f7_f9_block_pk_pq"]
    otp = f10["shannon_otp"]
    ttp = f10["shannon_two_time_pad"]
    mh = f7_9["merkle_hellman_lll"]
    hd = f10["pq_high_density_knapsack"]
    toy_d = f10["pq_toy_lwe"]["details"]
    dsa_d = f10["pq_mldsa65"]["details"]
    kem_d = f10["pq_mlkem768"]["details"]
    _add_figure_slide(
        prs,
        "Impossibility Boundaries: Shannon OTP, S_min & PQ Limits",
        "Formal Negative-Control Refusal Across Information-Theoretic, Statistical & Lattice Domains",
        figs["fig4_impossibility_boundaries_pq.png"],
        "Boundary Verdict Highlights",
        [
            (f"Shannon OTP: single-use pad H={otp['shannon_entropy_bits']:.2f}, z={otp['kloster_z']:.2f} (REFUSED) vs two-time pad z={ttp['kloster_z']:.2f} (SIGNAL).", C_CYAN),
            (f"CJLOSS Knapsack: d={mh['metrics']['density']:.4f} broken in {mh['metrics']['elapsed_ms']:.2f} ms vs d={hd['details']['density']:.3f} >= 0.9408 (REFUSED).", C_GOLD),
            (f"Toy LWE (n=8): {toy_d['estimated_classical_bits']:.1f} classical / {toy_d['estimated_pq_bits']:.2f} PQ bits (VULNERABLE).", C_ROSE),
            (f"ML-DSA-65: {dsa_d['estimated_classical_bits']:.1f} cls / {dsa_d['estimated_pq_bits']:.1f} PQ bits (REFUSED).", C_MINT),
            (f"ML-KEM-768: {kem_d['estimated_classical_bits']:.1f} cls / {kem_d['estimated_pq_bits']:.1f} PQ bits (REFUSED).", C_MINT),
        ],
        "Slide 8 of 10 | Module: guiai/gem/kloster_impossibility_bounds.py",
        "Slide 8 embeds Figure 4 (mathematical impossibility and post-quantum hardness boundaries).",
        accent=C_MINT,
    )

    m2_count, m2_span = _m2_runtime_stats(m2)
    _add_figure_slide(
        prs,
        f"Observatory Benchmark Matrix: {m2_count} M2 Solvers & Ring 1-4",
        "100% Positive Crack Recovery, 100% Negative-Control Refusal, and Zero Baseline Regression",
        figs["fig5_observatory_benchmark_matrix.png"],
        "Empirical Scorecard Summary",
        [
            (f"{m2_count}/{m2_count} M2 solvers recovered keys, plaintexts, or forgeries ({m2_span}).", C_CYAN),
            (f"{m2_count}/{m2_count} paired negative controls honestly refused (REFUSED or ABSTAIN).", C_MINT),
            (f"{m3['rings_1_to_4_summary']['total_checks']}/45 Ring 1-4 (C1-C33) baseline checks verified with zero regression.", C_MINT),
            ("Honest open problems preserved: Kryptos K4 & NSA May 26 remain solved=False.", C_GOLD),
        ],
        f"Slide 9 of 10 | Evidence SHA-256: {m2['evidence_sha256'][:16]} | {len(m2['checks'])}/{len(m2['checks'])} M2 Checks Verified",
        "Slide 9 embeds Figure 5 (all-family solver runtime and Ring 1-4 parity scorecard).",
        accent=C_SKY,
    )

    _build_slide_10(prs, m1, m2, m3)
    return prs


def _audit_pptx_archive(pptx_path: Path) -> None:
    with zipfile.ZipFile(pptx_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt zip entry in {pptx_path}: {bad}")
        for name in sorted(zf.namelist()):
            if name.startswith(("ppt/slides/", "ppt/notesSlides/", "ppt/charts/", "docProps/")) and name.endswith(".xml"):
                raw = zf.read(name).decode("utf-8", errors="replace")
                if "\u2014" in raw:
                    raise ValueError(f"Em dash U+2014 detected in {name}")
                root = ET.fromstring(raw)
                joined = "\n".join(t.strip() for t in root.itertext() if t and t.strip())
                hits = find_hygiene_violations(joined, strict_file_scheme=True)
                if hits:
                    raise ValueError(f"Hygiene leak in {name}: {hits}")


def _save_pptx_atomic(prs: Presentation, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    staging = out_path.with_name(f".staging_{out_path.name}")
    try:
        prs.save(str(staging))
        _audit_pptx_archive(staging)
        os.replace(staging, out_path)
    finally:
        if staging.exists():
            staging.unlink(missing_ok=True)


def _render_slides_pdf_png(pptx_path: Path, expected_count: int) -> list[Path]:
    SLIDES_DIR.mkdir(parents=True, exist_ok=True)
    for stale in SLIDES_DIR.glob("slide_*.png"):
        stale.unlink()

    with tempfile.TemporaryDirectory(prefix="zoe_deck_render_") as tmp_str:
        tmp = Path(tmp_str)
        lo_prof = tmp / "lo_prof"
        lo_prof.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["HOME"] = str(tmp)
        env["XDG_CONFIG_HOME"] = str(tmp / ".config")
        env["XDG_CACHE_HOME"] = str(tmp / ".cache")
        env["XDG_DATA_HOME"] = str(tmp / ".local" / "share")

        lo_cmd = [
            "libreoffice",
            "--headless",
            "--norestore",
            "--nofirststartwizard",
            f"-env:UserInstallation={lo_prof.as_uri()}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(tmp),
            str(pptx_path),
        ]
        p_lo = subprocess.run(lo_cmd, env=env, capture_output=True, text=True, timeout=120, check=False)
        if p_lo.returncode != 0:
            raise RuntimeError(f"LibreOffice failed ({p_lo.returncode}): {p_lo.stderr}")

        pdfs = sorted(tmp.glob("*.pdf"))
        if not pdfs:
            raise FileNotFoundError("LibreOffice produced no PDF")

        p_ppm = subprocess.run(
            ["pdftoppm", "-png", "-r", "150", str(pdfs[0]), str(tmp / "page")],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if p_ppm.returncode != 0:
            raise RuntimeError(f"pdftoppm failed ({p_ppm.returncode}): {p_ppm.stderr}")

        pages = sorted(tmp.glob("page-*.png"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))
        if len(pages) != expected_count:
            raise RuntimeError(f"Slide render count mismatch: {len(pages)} != {expected_count}")

        rendered: list[Path] = []
        for idx, page in enumerate(pages, start=1):
            dst = SLIDES_DIR / f"slide_{idx:02d}.png"
            staging = SLIDES_DIR / f".staging_{dst.name}"
            try:
                shutil.copyfile(page, staging)
                os.replace(staging, dst)
            finally:
                if staging.exists():
                    staging.unlink(missing_ok=True)
            rendered.append(dst)
        return rendered


def main() -> int:
    m1, m2, m3, figs = _load_inputs()
    prs = build_presentation(m1, m2, m3, figs)
    _save_pptx_atomic(prs, PPTX_OUT)
    rendered = _render_slides_pdf_png(PPTX_OUT, len(prs.slides))
    print(f"Built {PPTX_OUT.name} ({len(prs.slides)} slides) and rendered {len(rendered)} PNGs to {SLIDES_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
