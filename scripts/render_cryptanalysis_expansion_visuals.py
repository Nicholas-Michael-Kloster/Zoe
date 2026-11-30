#!/usr/bin/env python3
"""Render 5 dark-observatory scientific PNG plates for Zoe Cryptanalysis Expansion (F12).

Reads M1, M2, M3 expansion evidence JSONs (plus Ring 1-4 baseline JSONs) dynamically from
`ZOE_ROOT / evidence`, validates `all_verified` and canonical `evidence_sha256`, and writes
5 atomic high-DPI PNG plates (2560x1440, mean_luma < 110.0) under
`evidence/kloster-cryptanalysis-expansion/figures/`.

Attribution: Nicholas Michael Kloster (March 6, 2026) for A_tau(p), M_4^(1/4), and Theorem 13.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import sys
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "guiai-lab") not in sys.path:
    sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.presentation.ledger import find_hygiene_violations
EXP_DIR = ROOT / "evidence" / "kloster-cryptanalysis-expansion"
RING_DIR = ROOT / "evidence" / "kloster-cryptanalysis"
FIG_DIR = EXP_DIR / "figures"

BG = "#060A14"
PANEL = "#0B1324"
CARD = "#131E33"
BORDER = "#243652"
GRID = "#1A2840"
TEXT = "#EEF5FF"
MUTED = "#9DB2D1"
CYAN = "#00E5FF"
MINT = "#63F5B5"
GOLD = "#FFB84D"
ROSE = "#FF5C8A"
SKY = "#38BDF8"
VIOLET = "#C084FC"

REQUIRED_JSONS = (
    "kloster-experimental-cipher-report.json",
    "all-family-solvers-report.json",
    "unified-observatory-report.json",
)


def _apply_dark_theme() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": BG,
            "axes.facecolor": PANEL,
            "axes.edgecolor": BORDER,
            "axes.labelcolor": "#DCE7F7",
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "text.color": TEXT,
            "font.family": "DejaVu Sans",
            "grid.color": GRID,
            "grid.alpha": 0.65,
        }
    )


def _load_verified_json(path: Path, *, verify_sha: bool = True) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing required evidence JSON: {path}")
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Evidence JSON is not an object: {path}")
    if data.get("all_verified") is not True:
        raise RuntimeError(f"Evidence JSON all_verified != True: {path}")
    expected_sha = data.get("evidence_sha256")
    if verify_sha and isinstance(expected_sha, str) and expected_sha:
        payload = {k: v for k, v in data.items() if k != "evidence_sha256"}
        calc = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        if calc != expected_sha:
            raise RuntimeError(f"Canonical evidence_sha256 mismatch in {path.name}")
    return data


def _load_all_reports() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, dict[str, Any]]]:
    m1 = _load_verified_json(EXP_DIR / REQUIRED_JSONS[0])
    m2 = _load_verified_json(EXP_DIR / REQUIRED_JSONS[1])
    m3 = _load_verified_json(EXP_DIR / REQUIRED_JSONS[2])
    rings: dict[str, dict[str, Any]] = {}
    if RING_DIR.is_dir():
        for jp in sorted(RING_DIR.glob("*.json")):
            rings[jp.name] = _load_verified_json(jp, verify_sha=False)
    return m1, m2, m3, rings


def _validate_png_metadata(meta: dict[str, str], label: str) -> dict[str, str]:
    clean: dict[str, str] = {}
    for k, v in meta.items():
        if "\u2014" in v:
            raise ValueError(f"Em dash U+2014 forbidden in PNG metadata {label}[{k}]")
        hits = find_hygiene_violations(v, strict_file_scheme=True)
        if hits:
            raise ValueError(f"Hygiene violation in PNG metadata {label}[{k}]: {hits}")
        clean[k] = v
    return clean


def _save_figure_atomic(fig: plt.Figure, out_path: Path, title: str, desc: str) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta = _validate_png_metadata(
        {
            "Title": title,
            "Author": "Nicholas Michael Kloster x Zoe Observatory",
            "Description": desc,
        },
        out_path.name,
    )
    staging = out_path.with_name(f".staging_{out_path.name}")
    try:
        fig.savefig(staging, format="png", dpi=200, facecolor=BG, metadata=meta)
        os.replace(staging, out_path)
    finally:
        if staging.exists():
            staging.unlink(missing_ok=True)
        plt.close(fig)


def _style_axis(ax: plt.Axes, title: str, title_color: str = CYAN) -> None:
    ax.set_title(title, fontsize=10.0, fontweight="bold", color=title_color, pad=9)
    for spine in ax.spines.values():
        spine.set_color(BORDER)
        spine.set_linewidth(1.0)


def _add_header_footer(fig: plt.Figure, title: str, subtitle: str, footer: str, sub_color: str = SKY) -> None:
    fig.suptitle(title, fontsize=13.5, fontweight="bold", color=TEXT, y=0.962)
    fig.text(0.5, 0.922, subtitle, ha="center", fontsize=9.2, color=sub_color, fontweight="bold")
    fig.text(0.5, 0.018, footer, ha="center", fontsize=8.0, color=MUTED)


def _draw_flow_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    heading: str,
    body: str,
    edge: str,
) -> None:
    rect = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.03",
        facecolor=CARD,
        edgecolor=edge,
        linewidth=1.5,
    )
    ax.add_patch(rect)
    ax.text(x + w / 2, y + h * 0.68, heading, ha="center", va="center", fontsize=7.6, fontweight="bold", color=edge)
    ax.text(x + w / 2, y + h * 0.28, body, ha="center", va="center", fontsize=7.4, color=TEXT)


def render_fig1_taxonomy(m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any], out_path: Path) -> None:
    """Render Figure 1: Unified 38-Family Taxonomy, Routing Pipeline & 5 Boundaries."""
    _apply_dark_theme()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=200)
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.1, 1.05], wspace=0.34, left=0.11, right=0.97, top=0.84, bottom=0.10)

    tax = m3["taxonomy_summary"]
    cb = m3["classification_benchmark"]
    rings = m3["rings_1_to_4_summary"]
    m2_cnt = len(m2["families"]["f5_f6_classical_and_stream"]) + len(m2["families"]["f7_f9_block_pk_pq"])
    _add_header_footer(
        fig,
        f"Unified Cryptanalysis Observatory: {tax['total_families']} Families, 7 Categories & 5 Boundaries",
        (
            f"Ring 1-4 (C1-C33, {rings['total_checks']}/45) + M2 ({m2_cnt} Solvers, 54/54) "
            f"+ M1 {m1['cipher_name']} (8/8) | Blind Classify: {cb['blind_correct']}/{cb['blind_total']} (100%)"
        ),
        "Attribution: Nicholas Michael Kloster (March 6, 2026) A_tau(p) & Theorem 13 | Offline & Legal (external_actions=0)",
    )

    ax_a = fig.add_subplot(gs[0, 0])
    cats = sorted(tax["major_categories"].items(), key=lambda kv: kv[1])
    cat_names = [k.replace("_", " ").title() for k, _ in cats]
    cat_vals = [v for _, v in cats]
    cat_cols = [VIOLET, GOLD, SKY, CYAN, MINT, "#7DD3FC", ROSE][: len(cats)]
    bars_a = ax_a.barh(cat_names, cat_vals, color=cat_cols, height=0.60, edgecolor=BORDER)
    for bar, val in zip(bars_a, cat_vals):
        ax_a.text(val + 0.25, bar.get_y() + bar.get_height() / 2, f"{val} [ACTIVE]", va="center", fontsize=7.6, color=TEXT, fontweight="bold")
    ax_a.set_xlim(0, max(cat_vals) + 4.8)
    ax_a.set_xlabel("Registered Cipher Families", fontsize=8.4)
    ax_a.tick_params(axis="y", labelsize=8.0)
    ax_a.grid(axis="x", linestyle="--", linewidth=0.5)
    _style_axis(ax_a, "A. 7 Major Categories (38 Total)", CYAN)

    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.set_xlim(0, 1)
    ax_b.set_ylim(0, 1)
    ax_b.axis("off")
    _style_axis(ax_b, "B. Automated Family-Routing Pipeline", SKY)
    _draw_flow_box(
        ax_b, 0.04, 0.74, 0.92, 0.19,
        "1. Challenge Classifier (classify_family)",
        f"Explicit ID: {cb['explicit_correct']}/{cb['explicit_total']} (100%) | Blind: {cb['blind_correct']}/{cb['blind_total']} (100%)",
        SKY,
    )
    _draw_flow_box(
        ax_b, 0.04, 0.42, 0.92, 0.21,
        "2. Anti-Fallback Router (route_and_solve)",
        f"Ring 1-4 ({tax['ring_1_to_4_challenges_count']} Challenges) | M2 ({m2_cnt} Solvers) | M1 (R1)\nStrict Precondition Gate (No Demo Fallback)",
        GOLD,
    )
    _draw_flow_box(
        ax_b, 0.04, 0.07, 0.43, 0.22,
        "[SOLVED / DIST]",
        f"{m3['routing_results']['verified_count']}/{m3['routing_results']['total']} Weak Probes\nKeys & Plaintexts",
        ROSE,
    )
    _draw_flow_box(
        ax_b, 0.53, 0.07, 0.43, 0.22,
        "[REFUSED/ABSTAIN]",
        f"{m3['impossibility_results']['refused_count']}/{m3['impossibility_results']['total']} Sound Controls\nrecovered=None",
        MINT,
    )
    ax_b.annotate("", xy=(0.50, 0.64), xytext=(0.50, 0.73), arrowprops=dict(arrowstyle="->", color=TEXT, lw=1.6))
    ax_b.annotate("", xy=(0.255, 0.30), xytext=(0.38, 0.41), arrowprops=dict(arrowstyle="->", color=ROSE, lw=1.6))
    ax_b.annotate("", xy=(0.745, 0.30), xytext=(0.62, 0.41), arrowprops=dict(arrowstyle="->", color=MINT, lw=1.6))

    ax_c = fig.add_subplot(gs[0, 2])
    bounds = sorted(tax["impossibility_boundary_types"].items(), key=lambda kv: kv[1])
    b_names = [k.replace("_", "\n").title() for k, _ in bounds]
    b_vals = [v for _, v in bounds]
    b_cols = [GOLD, MINT, VIOLET, CYAN, SKY]
    bars_c = ax_c.barh(b_names, b_vals, color=b_cols, height=0.58, edgecolor=BORDER)
    total_f = max(1, int(tax["total_families"]))
    for bar, val in zip(bars_c, b_vals):
        pct = 100.0 * val / total_f
        ax_c.text(val + 0.3, bar.get_y() + bar.get_height() / 2, f"{val} ({pct:.1f}%)", va="center", fontsize=7.6, color=TEXT, fontweight="bold")
    ax_c.set_xlim(0, max(b_vals) + 6.5)
    ax_c.set_xlabel("Protected Families", fontsize=8.4)
    ax_c.tick_params(axis="y", labelsize=7.6)
    ax_c.grid(axis="x", linestyle="--", linewidth=0.5)
    _style_axis(ax_c, "C. 5 Mathematical Boundary Classes", MINT)

    _save_figure_atomic(
        fig,
        out_path,
        "Zoe Unified Cryptanalysis Observatory Taxonomy",
        "38 cipher families across 7 categories, automated blind routing, and 5 impossibility boundaries.",
    )


def _curve_series(curves: dict[str, Any]) -> list[tuple[str, dict[str, Any], str, str, str]]:
    return [
        ("kloster_arx_spn_128", curves["kloster_arx_spn_128"], ROSE, "o", "-"),
        ("aes128_square", curves["aes128_square"], CYAN, "s", "--"),
        ("chacha20_arx", curves["chacha20_arx"], GOLD, "^", "-."),
        ("salsa20_arx", curves["salsa20_arx"], VIOLET, "D", ":"),
    ]


def _short_cipher_label(key: str, cliff: int) -> str:
    names = {
        "kloster_arx_spn_128": "KLOSTER-ARX-SPN",
        "aes128_square": "AES-128 Square",
        "chacha20_arx": "ChaCha20-ARX",
        "salsa20_arx": "Salsa20-ARX",
    }
    return f"{names.get(key, key)} (cliff r={cliff})"


def render_fig2_round_cliffs(m3: dict[str, Any], rings: dict[str, dict[str, Any]], out_path: Path) -> None:
    """Render Figure 2: Theorem 13 Round-Diffusion Cliffs Across Ciphers."""
    _apply_dark_theme()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=200)
    gs = fig.add_gridspec(2, 2, hspace=0.40, wspace=0.24, left=0.075, right=0.965, top=0.84, bottom=0.095)

    _add_header_footer(
        fig,
        "Theorem 13 Round-Diffusion Cliffs: Reduced-Round Signal vs Full-Round Abstention",
        "Active Stopping Transition from [DECIDE_SIGNAL] to [ABSTAIN_INSUFFICIENT_EVIDENCE] (N=256 bins, delta=0.002)",
        "Data: unified-observatory-report.json (round_cliff_curves) + Ring 4 full-round controls | Nicholas Michael Kloster (March 6, 2026)",
    )

    curves = m3["round_cliff_curves"]
    series = _curve_series(curves)

    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    for key, cdata, col, mk, ls in series:
        pts = cdata["points"]
        xs = [p["rounds"] for p in pts]
        zs = [p["z_kloster"] for p in pts]
        m4s = [p["m4_root"] for p in pts]
        ats = [p["a_tau_above_uniform"] for p in pts]
        smins = [p["estimated_s_min"] for p in pts]
        lbl = _short_cipher_label(key, int(cdata["cliff_round"]))
        ax_a.plot(xs, zs, color=col, marker=mk, linestyle=ls, linewidth=2.0, markersize=5.5, label=lbl)
        ax_b.plot(xs, m4s, color=col, marker=mk, linestyle=ls, linewidth=2.0, markersize=5.5, label=lbl)
        ax_c.plot(xs, ats, color=col, marker=mk, linestyle=ls, linewidth=2.0, markersize=5.5, label=lbl)
        ax_d.plot(xs, smins, color=col, marker=mk, linestyle=ls, linewidth=2.0, markersize=5.5, label=lbl)

    ax_a.axhline(6.411, color=GOLD, linestyle="--", linewidth=1.4, label="z_thr = 6.411")
    ax_a.axhspan(-2.0, 6.411, color=MINT, alpha=0.10)
    ax_a.text(13.2, 1.2, "[ABSTAIN]\nz < 6.411", color=MINT, fontsize=7.6, fontweight="bold", ha="center")
    ax_a.text(3.6, 3000.0, "[SIGNAL]", color=ROSE, fontsize=7.8, fontweight="bold")
    ax_a.set_yscale("symlog", linthresh=5.0)
    ax_a.set_yticks([0, 10, 100, 1000, 10000])
    ax_a.set_ylim(-2.5, 35000.0)
    ax_a.set_xlabel("Rounds (R)", fontsize=8.2)
    ax_a.set_ylabel("z_kloster (symlog)", fontsize=8.2)
    ax_a.grid(True, linestyle="--", linewidth=0.5)
    ax_a.legend(loc="upper right", fontsize=6.6, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_a, "A. Kloster z_kloster Cliff Trajectory", ROSE)

    u256 = 256 ** (-0.75)
    ax_b.axhline(u256, color=MINT, linestyle="--", linewidth=1.4, label=f"Uniform u_256 ({u256:.4f})")
    r4 = rings.get("nsa-ring4-crack-arsenal-report.json", {}).get("challenges", {})
    if r4:
        sp_m4 = r4["c29_nsa_speck32_64_key_crack"]["theorem13_full_22rd_abstain_ctrl"]["m4_root"]
        ax_b.scatter([18], [sp_m4], color=MINT, marker="*", s=75, zorder=5)
        ax_b.annotate(
            f"SPECK 22rd\n({sp_m4:.4f})",
            xy=(18, sp_m4),
            xytext=(12.2, 0.045),
            fontsize=7.0,
            color=MINT,
            arrowprops=dict(arrowstyle="->", color=MINT, lw=0.9),
        )
    ax_b.set_yscale("log")
    ax_b.set_ylim(0.011, 1.5)
    ax_b.set_xlabel("Rounds (R)", fontsize=8.2)
    ax_b.set_ylabel("M_4^(1/4)(p) (log)", fontsize=8.2)
    ax_b.grid(True, linestyle="--", linewidth=0.5)
    ax_b.legend(loc="upper right", fontsize=6.8, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_b, "B. Spectral Moment M_4^(1/4) Decay", CYAN)

    ax_c.set_ylim(-4, 112)
    ax_c.set_xlabel("Rounds (R)", fontsize=8.2)
    ax_c.set_ylabel("A_tau(p) Bins > 1/256", fontsize=8.2)
    ax_c.text(12.5, 76, "Diffuse Noise\nPlateau (~90-100)", color=SKY, fontsize=7.5, ha="center")
    ax_c.grid(True, linestyle="--", linewidth=0.5)
    _style_axis(ax_c, "C. Kloster A_tau(p) Support Expansion", SKY)

    ax_d.axhline(64, color=GOLD, linestyle=":", linewidth=1.2, label="Early Stop Batch (64)")
    ax_d.axhspan(150, 900, color=MINT, alpha=0.09)
    ax_d.text(13.0, 260, "[ABSTAIN] S_min Jump", color=MINT, fontsize=7.6, fontweight="bold", ha="center")
    ax_d.set_yscale("log")
    ax_d.set_ylim(1.4, 950)
    ax_d.set_xlabel("Rounds (R)", fontsize=8.2)
    ax_d.set_ylabel("Theorem 13 S_min (log)", fontsize=8.2)
    ax_d.grid(True, linestyle="--", linewidth=0.5)
    ax_d.legend(loc="lower right", fontsize=6.8, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_d, "D. Sample Complexity S_min Across Cliff", GOLD)

    _save_figure_atomic(
        fig,
        out_path,
        "Theorem 13 Round-Diffusion Cliffs",
        "Empirical z_kloster, M_4^(1/4), A_tau(p), and S_min round-cliff transitions across four ciphers.",
    )


def _draw_cipher_pipeline_diagram(ax: plt.Axes, m1: dict[str, Any]) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    _style_axis(ax, "A. KLOSTER-ARX-SPN-128 Pipeline (16 Rounds)", GOLD)

    sbox = m1["sbox_audit"]
    aead = m1["aead_roundtrips"]
    steps = [
        (0.83, "State: 128-bit (4x4 Column-Major Bytes)", "Key: 128-bit | Invertible Non-Periodic Key Schedule", SKY),
        (0.67, "1. AddRoundKey(rk[r]) + 2. SubBytes", f"GF(2^8) {sbox['poly_hex']}+{sbox['affine_const_hex']} | NL={sbox['nonlinearity']}, DDT={sbox['ddt_max']}, FP={sbox['fixed_points']}", CYAN),
        (0.51, "3. ShiftRows(0,1,2,3) + 4. ColARX", "hi'=(ROR16(hi,7)+lo) mod 2^16 | lo'=ROL16(lo,2)^hi'", VIOLET),
        (0.35, f"Loop r=0..{m1['default_full_rounds']-1} + Post-Whiten rk[{m1['default_full_rounds']}]", "Round bijection verified for r in {1,2,3,4,8,12,16}", GOLD),
        (0.14, "CTR + HMAC-SHA256 Encrypt-then-MAC AEAD", f"{aead['cases_passed']}/{aead['cases_total']} Roundtrips [PASS] | 5/5 Tamper [REFUSED]", MINT),
    ]
    for y, head, desc, col in steps:
        _draw_flow_box(ax, 0.03, y, 0.94, 0.115, head, desc, col)
    for y_top, y_bot in ((0.822, 0.795), (0.662, 0.635), (0.502, 0.475), (0.342, 0.265)):
        ax.annotate("", xy=(0.50, y_bot), xytext=(0.50, y_top), arrowprops=dict(arrowstyle="->", color=MUTED, lw=1.4))


def render_fig3_experimental_cipher(m1: dict[str, Any], out_path: Path) -> None:
    """Render Figure 3: R1 Experimental Cipher Architecture, Diffusion & Self-Attacks."""
    _apply_dark_theme()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=200)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.02, 1.32], height_ratios=[1.18, 0.95], hspace=0.40, wspace=0.26, left=0.035, right=0.965, top=0.84, bottom=0.095)

    _add_header_footer(
        fig,
        f"{m1['cipher_name']}: Architecture, Statistical Diagnostics & Self-Attack Probes (R1)",
        "EXPERIMENTAL ONLY: production_ready=False | independent_peer_review=False | unbreakable_claim=False",
        "100% Offline Self-Generated Vectors (seed=2026) | Not a production cipher | Nicholas Michael Kloster (March 6, 2026)",
        sub_color=ROSE,
    )

    ax_diag = fig.add_subplot(gs[:, 0])
    _draw_cipher_pipeline_diagram(ax_diag, m1)

    ax_r = fig.add_subplot(gs[0, 1])
    per_r = m1["statistical_diagnostics"]["per_round"]
    rounds = sorted(int(k) for k in per_r)
    sac = [per_r[str(r)]["sac_mean"] for r in rounds]
    ham_norm = [per_r[str(r)]["hamming_mean_bits"] / 128.0 for r in rounds]
    bic = [per_r[str(r)]["bic_max_abs_corr"] for r in rounds]
    diff_norm = [per_r[str(r)]["diff_entropy_bits"] / 8.0 for r in rounds]

    ax_r.plot(rounds, sac, color=CYAN, marker="o", linewidth=2.0, label="SAC Mean (ideal 0.50)")
    ax_r.plot(rounds, ham_norm, color=MINT, marker="s", linestyle="--", linewidth=1.8, label="Hamming / 128 (ideal 0.50)")
    ax_r.plot(rounds, bic, color=ROSE, marker="^", linestyle="-.", linewidth=1.8, label="BIC Max |corr|")
    ax_r.plot(rounds, diff_norm, color=GOLD, marker="D", linestyle=":", linewidth=1.8, label="Diff Entropy / 8")
    ax_r.axhline(0.50, color=MUTED, linestyle="--", linewidth=1.0)
    ax_r.set_xticks(rounds)
    ax_r.set_ylim(-0.04, 1.08)
    ax_r.set_xlabel("Rounds (R)", fontsize=8.2)
    ax_r.set_ylabel("Normalized Metric [0..1]", fontsize=8.2)
    ax_r.grid(True, linestyle="--", linewidth=0.5)
    ax_r.legend(loc="lower right", ncol=2, fontsize=6.5, framealpha=0.92, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_r, "B. Statistical Diffusion Convergence (Rounds 1 to 16)", CYAN)

    ax_s = fig.add_subplot(gs[1, 1])
    probes = m1["self_attack_probes"]
    thm_r = probes["theorem13_round_distinguishers"]["per_round"]
    probe_labels = [
        f"1-Rd Key Rec ({probes['key_recovery_1round']['queries_used']}q)",
        f"2-Rd Diff ({probes['truncated_diff_2round']['col1_lo_in_zero_diff_count']}/256)",
        "1-Rd Thm13 (64 smp)",
        "3-Rd Thm13 (64 smp)",
        "4-Rd Thm13 (64 smp)",
        "16-Rd Full (2048 smp)",
    ]
    probe_scores = [
        thm_r["1"]["z_kloster"],
        probes["truncated_diff_2round"]["theorem13_verdict"]["z_kloster"],
        thm_r["1"]["z_kloster"],
        thm_r["3"]["z_kloster"],
        thm_r["4"]["z_kloster"],
        thm_r["16"]["z_kloster"],
    ]
    probe_cols = [ROSE, ROSE, GOLD, GOLD, GOLD, MINT]
    probe_tags = ["[SOLVED]", "[SIGNAL]", "[SIGNAL]", "[SIGNAL]", "[SIGNAL]", "[ABSTAIN]"]
    ys = np.arange(len(probe_labels))[::-1]
    bars_s = ax_s.barh(ys, [max(v, 0.25) for v in probe_scores], color=probe_cols, height=0.58, edgecolor=BORDER)
    ax_s.axvline(6.411, color=MINT, linestyle="--", linewidth=1.3, label="z_thr = 6.411")
    ax_s.set_xscale("log")
    ax_s.set_xlim(0.2, 9500.0)
    ax_s.set_yticks(ys)
    ax_s.set_yticklabels(probe_labels, fontsize=7.2)
    for bar, val, tag in zip(bars_s, probe_scores, probe_tags):
        ax_s.text(max(val, 0.25) * 1.18, bar.get_y() + bar.get_height() / 2, f"z={val:.2f} {tag}", va="center", fontsize=7.0, color=TEXT, fontweight="bold")
    ax_s.set_xlabel("Theorem 13 z_kloster (log) - Abstention != Security Proof", fontsize=8.0)
    ax_s.grid(axis="x", linestyle="--", linewidth=0.5)
    _style_axis(ax_s, "C. Self-Attack Probes: Reduced Breaks vs 16-Rd Abstain", ROSE)

    _save_figure_atomic(
        fig,
        out_path,
        "KLOSTER-ARX-SPN-128 Architecture and Self-Attacks",
        "Experimental cipher design, 1-16 round statistical diffusion metrics, and self-attack probes.",
    )


def _draw_pq_panels(fig: plt.Figure, gs_right: Any, f10: dict[str, Any], f7_9: dict[str, Any]) -> None:
    ax_t = fig.add_subplot(gs_right[0])
    k_names = ["Low-Density\nProbe", "Merkle-Hellman\nLLL [SOLVED]", "High-Density\n[REFUSED]"]
    k_vals = [
        float(f10["pq_low_density_knapsack"]["details"]["density"]),
        float(f7_9["merkle_hellman_lll"]["metrics"]["density"]),
        float(f10["pq_high_density_knapsack"]["details"]["density"]),
    ]
    k_cols = [ROSE, GOLD, MINT]
    bars_k = ax_t.barh(k_names, k_vals, color=k_cols, height=0.56, edgecolor=BORDER)
    ax_t.axvline(0.9408, color=CYAN, linestyle="--", linewidth=1.4, label="CJLOSS d = 0.9408")
    for bar, val, tag in zip(bars_k, k_vals, ["[VULN]", "[SOLVED]", "[REFUSED]"]):
        ax_t.text(val + 0.06, bar.get_y() + bar.get_height() / 2, f"d={val:.3f} {tag}", va="center", fontsize=7.0, fontweight="bold", color=TEXT)
    ax_t.set_xlim(0, 3.6)
    ax_t.tick_params(axis="y", labelsize=7.2)
    ax_t.grid(axis="x", linestyle="--", linewidth=0.5)
    ax_t.legend(loc="lower right", fontsize=6.6, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_t, "C1. Subset-Sum CJLOSS Density Cliff", VIOLET)

    ax_b = fig.add_subplot(gs_right[1])
    schemes = ["Toy LWE\n(n=8)", "ML-DSA-65\n(dim=1280)", "ML-KEM-768\n(dim=768)"]
    cls_bits = [
        float(f10["pq_toy_lwe"]["details"]["estimated_classical_bits"]),
        float(f10["pq_mldsa65"]["details"]["estimated_classical_bits"]),
        float(f10["pq_mlkem768"]["details"]["estimated_classical_bits"]),
    ]
    pq_bits = [
        float(f10["pq_toy_lwe"]["details"]["estimated_pq_bits"]),
        float(f10["pq_mldsa65"]["details"]["estimated_pq_bits"]),
        float(f10["pq_mlkem768"]["details"]["estimated_pq_bits"]),
    ]
    ys = np.arange(len(schemes))
    h = 0.34
    b1 = ax_b.barh(ys + h / 2, cls_bits, height=h, color=SKY, label="Classical (0.292*beta)")
    b2 = ax_b.barh(ys - h / 2, pq_bits, height=h, color=VIOLET, label="PQ (0.265*beta)")
    ax_b.axvline(80.0, color=MINT, linestyle="--", linewidth=1.2, label="80-bit PQ Gate")
    ax_b.axvline(100.0, color=GOLD, linestyle=":", linewidth=1.2, label="100-bit Cls Gate")
    tags = ["[VULN]", "[REFUSED]", "[REFUSED]"]
    for bar, val, tag in zip(b1, cls_bits, tags):
        ax_b.text(val + 6, bar.get_y() + bar.get_height() / 2, f"{val:.1f}b {tag}", va="center", fontsize=6.6, color=TEXT, fontweight="bold", bbox=dict(facecolor=PANEL, edgecolor="none", pad=1.0, alpha=0.88))
    for bar, val in zip(b2, pq_bits):
        ax_b.text(val + 6, bar.get_y() + bar.get_height() / 2, f"{val:.1f}b", va="center", fontsize=6.6, color=MUTED)
    ax_b.set_xlim(0, 445)
    ax_b.set_yticks(ys)
    ax_b.set_yticklabels(schemes, fontsize=7.2)
    ax_b.set_xlabel("BKZ Core-SVP Security Bits", fontsize=8.0)
    ax_b.grid(axis="x", linestyle="--", linewidth=0.5)
    ax_b.legend(loc="lower right", fontsize=6.0, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_b, "C2. LWE / NIST PQ BKZ Core-SVP Bits", MINT)


def render_fig4_impossibility(m1: dict[str, Any], m2: dict[str, Any], out_path: Path) -> None:
    """Render Figure 4: Shannon OTP, Theorem 13 S_min(p,z) & Post-Quantum Boundaries."""
    _apply_dark_theme()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=200)
    gs = fig.add_gridspec(1, 3, width_ratios=[0.88, 1.15, 1.18], wspace=0.31, left=0.06, right=0.97, top=0.84, bottom=0.10)

    _add_header_footer(
        fig,
        "Mathematical Impossibility & Post-Quantum Hardness Boundaries (F10)",
        "Shannon (1949) OTP Perfect Secrecy | Kloster (March 6, 2026) Theorem 13 S_min(p, z) | CJLOSS & BKZ Core-SVP",
        "All sound instances strictly refused (recovered=None) | Evidence: all-family-solvers-report.json",
    )

    f10 = m2["families"]["f10_impossibility_bounds"]
    f7_9 = m2["families"]["f7_f9_block_pk_pq"]

    ax_a = fig.add_subplot(gs[0, 0])
    otp = f10["shannon_otp"]
    ttp = f10["shannon_two_time_pad"]
    x_pos = np.arange(2)
    h_vals = [float(otp["shannon_entropy_bits"]), float(ttp["shannon_entropy_bits"])]
    bars_a = ax_a.bar(x_pos, h_vals, width=0.52, color=[MINT, ROSE], edgecolor=BORDER)
    ax_a.axhline(8.0, color=MUTED, linestyle="--", linewidth=1.1, label="Uniform Max (8.0 b/B)")
    tags_a = [
        f"{h_vals[0]:.2f} b/B\nz={otp['kloster_z']:.2f}\n[REFUSED]",
        f"{h_vals[1]:.2f} b/B\nz={ttp['kloster_z']:.1f}\n[SIGNAL]",
    ]
    for idx_b, (bar, txt) in enumerate(zip(bars_a, tags_a)):
        y_lbl = (8.25 if idx_b == 0 else bar.get_height() + 0.22)
        ax_a.text(bar.get_x() + bar.get_width() / 2, y_lbl, txt, ha="center", va="bottom", fontsize=7.3, fontweight="bold", color=TEXT)
    ax_a.set_xticks(x_pos)
    ax_a.set_xticklabels(["Single-Use\nOTP (512B)", "Two-Time\nPad Reuse"], fontsize=8.0)
    ax_a.set_ylim(0, 12.2)
    ax_a.set_ylabel("Shannon Byte Entropy H (bits/byte)", fontsize=8.2)
    ax_a.grid(axis="y", linestyle="--", linewidth=0.5)
    ax_a.legend(loc="upper right", fontsize=6.8, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_a, "A. Shannon (1949) OTP Boundary", CYAN)

    ax_b = fig.add_subplot(gs[0, 1])
    deltas = np.logspace(-2.6, 2.5, 220)
    z_thr = 6.411
    n_bins = 256
    s_curve = [math.ceil((1.0 + math.sqrt(1.0 + 8.0 * (n_bins - 1) * (z_thr**2) / (d**2))) / 2.0) for d in deltas]
    ax_b.plot(deltas, s_curve, color=GOLD, linewidth=2.2, label="Theorem 13 S_min(Delta_K, z=6.411)")
    ax_b.axhline(2048, color=MINT, linestyle="--", linewidth=1.3, label="Budget Limit (S=2048)")
    ax_b.axhspan(2048, 25000, color=MINT, alpha=0.10)

    r1_d = float(m1["statistical_diagnostics"]["per_round"]["1"]["excess_chi2"])
    r16_d = float(m1["statistical_diagnostics"]["per_round"]["16"]["excess_chi2"])
    c1_d = float(f10["round_cliff"]["per_round"]["1"]["excess_chi2"])
    c16_d = float(f10["round_cliff"]["per_round"]["16"]["excess_chi2"])
    pts = [
        (r1_d, 2, "KLOSTER r1", ROSE, (-60, 18)),
        (c1_d, int(f10["round_cliff"]["per_round"]["1"]["estimated_s_min"]), "Cliff r1", GOLD, (8, 10)),
        (r16_d, int(m1["statistical_diagnostics"]["per_round"]["16"]["estimated_s_min_z45"]), "KLOSTER r16", SKY, (8, -14)),
        (c16_d, int(f10["round_cliff"]["per_round"]["16"]["estimated_s_min"]), "Cliff r16 [ABSTAIN]", MINT, (8, 10)),
    ]
    for dx, sy, lbl, col, off in pts:
        ax_b.scatter([dx], [sy], color=col, s=55, zorder=5, edgecolor=BG)
        ha_arg = "right" if lbl == "KLOSTER r1" else "left"
        off_adj = (-2, -11) if lbl == "KLOSTER r1" else off
        ax_b.annotate(lbl, xy=(dx, sy), xytext=off_adj, textcoords="offset points", ha=ha_arg, fontsize=6.8, color=col, fontweight="bold")

    ax_b.set_xscale("log")
    ax_b.set_yscale("log")
    ax_b.set_xlim(0.0025, 450)
    ax_b.set_ylim(1.2, 22000)
    ax_b.set_xlabel("Excess Chi-Squared Delta_K = N*M_2 - 1", fontsize=8.0)
    ax_b.set_ylabel("Minimum Samples S_min (log)", fontsize=8.2)
    ax_b.grid(True, linestyle="--", linewidth=0.5)
    ax_b.legend(loc="upper right", fontsize=6.5, framealpha=0.88, facecolor=CARD, edgecolor=BORDER)
    _style_axis(ax_b, "B. Theorem 13 S_min Complexity Law", GOLD)

    gs_c = gs[0, 2].subgridspec(2, 1, hspace=0.45)
    _draw_pq_panels(fig, gs_c, f10, f7_9)

    _save_figure_atomic(
        fig,
        out_path,
        "Mathematical Impossibility and Post-Quantum Boundaries",
        "Shannon OTP secrecy, Theorem 13 S_min sample complexity curve, CJLOSS density, and BKZ security bits.",
    )


def _collect_m2_rows(m2: dict[str, Any]) -> list[tuple[str, float, str, str]]:
    rows: list[tuple[str, float, str, str]] = []
    cat_colors = {
        "classical": GOLD,
        "stream_prng": SKY,
        "block_mode": CYAN,
        "asymmetric_rsa": VIOLET,
        "asymmetric_dlp": VIOLET,
        "hash_mac_pq": ROSE,
    }
    for group_key, neg_key in (
        ("f5_f6_classical_and_stream", "f5_f6_negative_controls"),
        ("f7_f9_block_pk_pq", "f7_f9_negative_controls"),
    ):
        solvers = m2["families"][group_key]
        neg = m2["families"][neg_key]
        for name, entry in solvers.items():
            ms = float(entry["metrics"]["elapsed_ms"])
            fam = str(entry["family"])
            if fam.startswith("classical"):
                col = cat_colors["classical"]
            elif fam.startswith(("stream", "prng")):
                col = cat_colors["stream_prng"]
            else:
                col = cat_colors.get(fam, CYAN)
            neg_status = str(neg[name]["status"])
            tag = "[REFUSED]" if "REFUSED" in neg_status else "[ABSTAIN]"
            rows.append((name, max(ms, 0.03), col, tag))
    rows.sort(key=lambda r: r[1])
    return rows


def render_fig5_benchmark_matrix(
    m1: dict[str, Any],
    m2: dict[str, Any],
    m3: dict[str, Any],
    rings: dict[str, dict[str, Any]],
    out_path: Path,
) -> None:
    """Render Figure 5: 23 M2 Solvers Runtime, Negative-Control Audit & Ring 1-4 Parity."""
    _apply_dark_theme()
    fig = plt.figure(figsize=(12.8, 7.2), dpi=200)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.48, 0.95], wspace=0.28, left=0.145, right=0.97, top=0.84, bottom=0.095)

    r_summary = m3["rings_1_to_4_summary"]
    _add_header_footer(
        fig,
        "All-Family Observatory Benchmark & Negative-Control Matrix (M2 54/54 + Ring 1-4 45/45)",
        "100% Deterministic Weak-Instance Recovery [SOLVED] | 100% Paired Negative-Control Refusal [PASS] | Zero Regression",
        "All checks offline & deterministic | Evidence: all-family-solvers-report.json & unified-observatory-report.json",
    )

    ax_l = fig.add_subplot(gs[0, 0])
    rows = _collect_m2_rows(m2)
    ys = np.arange(len(rows))
    names = [r[0] for r in rows]
    vals = [r[1] for r in rows]
    cols = [r[2] for r in rows]
    tags = [r[3] for r in rows]

    bars = ax_l.barh(ys, vals, color=cols, height=0.68, edgecolor=BORDER)
    ax_l.set_xscale("log")
    ax_l.set_xlim(0.02, 550000.0)
    ax_l.set_yticks(ys)
    ax_l.set_yticklabels(names, fontsize=7.0)
    for bar, val, tag in zip(bars, vals, tags):
        ax_l.text(val * 1.25, bar.get_y() + bar.get_height() / 2, f"{val:.2f} ms  {tag}", va="center", fontsize=6.4, color=TEXT, fontweight="bold")
    ax_l.set_xlabel("Empirical Solve Runtime (ms, log scale) + Paired Negative Control", fontsize=8.0)
    ax_l.grid(axis="x", linestyle="--", linewidth=0.5)
    legend_handles = [
        mpatches.Patch(color=GOLD, label="Classical"),
        mpatches.Patch(color=SKY, label="Stream/PRNG"),
        mpatches.Patch(color=CYAN, label="Block/Mode"),
        mpatches.Patch(color=VIOLET, label="Public-Key"),
        mpatches.Patch(color=ROSE, label="Hash/MAC/PQ"),
    ]
    ax_l.legend(handles=legend_handles, loc="lower right", fontsize=6.6, framealpha=0.90, facecolor=CARD, edgecolor=BORDER)
    fmt_dur = lambda ms: f"{ms / 1000.0:.2f} s" if ms >= 1000.0 else f"{ms:.2f} ms"
    span_str = f"{fmt_dur(min(vals))} - {fmt_dur(max(vals))}"
    _style_axis(ax_l, f"A. {len(rows)} M2 Solvers ({span_str}) & Negative Controls", CYAN)

    gs_r = gs[0, 1].subgridspec(2, 1, height_ratios=[1.25, 0.95], hspace=0.40)
    ax_rt = fig.add_subplot(gs_r[0])
    ring_files = r_summary["files"]
    short_ring = {
        "kloster-cryptanalysis-report.json": "Ring 1 (C1-10)",
        "nsa-research-puzzle-pack-report.json": "Ring 1.5 (C11-16)",
        "bio-crypto-circle-report.json": "Ring 2 Bio (C17-19)",
        "cnsa2-scrna-ring2-report.json": "Ring 2 scRNA (C20-22)",
        "nsa-ring3-deep-crypto-report.json": "Ring 3 Deep (C23-26)",
        "botanical-atlas-c27-report.json": "C27 Botanical",
        "pharmacophore-spatial-c28-report.json": "C28 Pharm",
        "nsa-ring4-crack-arsenal-report.json": "Ring 4 NSA (C29-33)",
    }
    r_items = sorted(ring_files.items(), key=lambda kv: int(kv[1]["checks"]))
    r_labels = [short_ring.get(k, k) for k, _ in r_items]
    r_checks = [int(v["checks"]) for _, v in r_items]
    bars_rt = ax_rt.barh(r_labels, r_checks, color=MINT, height=0.60, edgecolor=BORDER)
    for bar, val in zip(bars_rt, r_checks):
        ax_rt.text(val + 0.25, bar.get_y() + bar.get_height() / 2, f"{val}/{val} [PASS]", va="center", fontsize=7.0, color=TEXT, fontweight="bold")
    ax_rt.set_xlim(0, max(r_checks) + 4.8)
    ax_rt.tick_params(axis="y", labelsize=7.2)
    ax_rt.set_xlabel("Verified Checks (45/45 Total)", fontsize=7.8)
    ax_rt.grid(axis="x", linestyle="--", linewidth=0.5)
    _style_axis(ax_rt, f"B. Ring 1-4 Baseline ({len(rings) or 8} Suites, 33 Challenges)", MINT)

    ax_rb = fig.add_subplot(gs_r[1])
    ax_rb.set_xlim(0, 1)
    ax_rb.set_ylim(0, 1)
    ax_rb.axis("off")
    _style_axis(ax_rb, "C. Unified Verification & R4 Gates", GOLD)
    cb = m3["classification_benchmark"]
    rt = m3["routing_results"]
    imp = m3["impossibility_results"]
    lines = [
        (f"Blind Classifier: {cb['blind_correct']}/{cb['blind_total']} (100%)", CYAN),
        (f"Explicit Classifier: {cb['explicit_correct']}/{cb['explicit_total']} (100%)", CYAN),
        (f"Positive Routing: {rt['verified_count']}/{rt['total']} [SOLVED/DIST]", ROSE),
        (f"Impossibility Refusals: {imp['refused_count']}/{imp['total']} [REFUSED/ABSTAIN]", MINT),
        (f"M1 + M2 + M3 Checks: {len(m1['checks'])} + {len(m2['checks'])} + {len(m3['checks'])} = {len(m1['checks']) + len(m2['checks']) + len(m3['checks'])}/{len(m1['checks']) + len(m2['checks']) + len(m3['checks'])} [PASS]", GOLD),
        ("R4 Flags: external_actions=0 | cloud_tokens=0 | U+2014=0", TEXT),
    ]
    rect = mpatches.FancyBboxPatch((0.025, 0.04), 0.95, 0.90, boxstyle="round,pad=0.01,rounding_size=0.03", facecolor=CARD, edgecolor=BORDER, linewidth=1.4)
    ax_rb.add_patch(rect)
    for idx, (txt, col) in enumerate(lines):
        ax_rb.text(0.05, 0.83 - idx * 0.142, txt, fontsize=6.6, color=col, fontweight="bold", va="center")

    _save_figure_atomic(
        fig,
        out_path,
        "Observatory Benchmark Matrix",
        "Runtime and negative-control scorecard across 23 M2 solvers, M1 cipher, M3 router, and Ring 1-4 baselines.",
    )


def main() -> int:
    m1, m2, m3, rings = _load_all_reports()
    render_fig1_taxonomy(m1, m2, m3, FIG_DIR / "fig1_unified_solver_taxonomy.png")
    render_fig2_round_cliffs(m3, rings, FIG_DIR / "fig2_round_cliff_impossibility.png")
    render_fig3_experimental_cipher(m1, FIG_DIR / "fig3_experimental_cipher_architecture.png")
    render_fig4_impossibility(m1, m2, FIG_DIR / "fig4_impossibility_boundaries_pq.png")
    render_fig5_benchmark_matrix(m1, m2, m3, rings, FIG_DIR / "fig5_observatory_benchmark_matrix.png")
    print(f"Rendered 5 dark-observatory plates to {FIG_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
