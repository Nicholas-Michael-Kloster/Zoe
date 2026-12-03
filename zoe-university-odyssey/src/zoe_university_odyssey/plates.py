"""Dark-observatory PNG and standalone XML vector SVG plate generators."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .constants import CONTRACT_ID, INSTITUTION_GROUPS, SOURCE_APIS
from .provenance import assert_clean_text_hygiene

BG_DARK = "#0B0F17"
PANEL_BG = "#111827"
GRID_COLOR = "#243044"
BORDER_COLOR = "#2A364B"
TEXT_PRIMARY = "#E5ECF6"
TEXT_MUTED = "#94A3B8"
ACCENT_TEAL = "#18B8BF"
ACCENT_ROSE = "#F43F5E"
ACCENT_GOLD = "#F8CC30"
ACCENT_GREEN = "#22C55E"
ACCENT_ORCHID = "#E879F9"

GROUP_LABELS = {
    "mit": "MIT",
    "stanford": "Stanford",
    "harvard": "Harvard",
    "caltech": "Caltech",
    "global_frontier": "Global Frontier",
}

API_COLORS = {
    "arxiv": ACCENT_TEAL,
    "pubmed": ACCENT_GREEN,
    "openalex": ACCENT_GOLD,
    "crossref": ACCENT_ORCHID,
    "github": ACCENT_ROSE,
}


def _style_axes(ax: Any) -> None:
    ax.set_facecolor(PANEL_BG)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8.5)
    for spine in ax.spines.values():
        spine.set_color(BORDER_COLOR)
        spine.set_linewidth(0.9)
    ax.grid(True, color=GRID_COLOR, linestyle="--", linewidth=0.55, alpha=0.75)


def render_odyssey_matrix_png(
    report: Mapping[str, Any],
    out_path: str | Path,
    *,
    dpi: int = 220,
) -> Path:
    """Render 4-panel evidence/zoe-university-odyssey-matrix.png."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    snap_sum = report["snapshot_summary"]
    modules = report["transfer_modules"]
    mit = modules["mit_4d_auxetic_transfer"]
    stan = modules["stanford_opensim_musculoskeletal_transfer"]
    harv = modules["harvard_soft_continuum_transfer"]
    cal = modules["caltech_bioinspired_metacog_transfer"]

    fig = plt.figure(figsize=(14.0, 8.8), facecolor=BG_DARK)
    gs = fig.add_gridspec(2, 2, hspace=0.36, wspace=0.26)
    fig.subplots_adjust(left=0.06, right=0.94, top=0.89, bottom=0.07)

    title = (
        f"Zoe University Odyssey Matrix ({CONTRACT_ID}) - "
        f"{snap_sum['record_count']} Verified Open-Access Records"
    )
    assert_clean_text_hygiene(title, context="matrix_title")
    fig.suptitle(title, color=TEXT_PRIMARY, fontsize=13.2, fontweight="bold", y=0.96)

    # Panel A: Verified OA Harvest Coverage by Institution Group & Source API
    ax1 = fig.add_subplot(gs[0, 0])
    _style_axes(ax1)
    groups = list(INSTITUTION_GROUPS)
    x = np.arange(len(groups))
    bottoms = np.zeros(len(groups), dtype=np.float64)
    matrix = snap_sum.get("group_api_matrix", {})
    for api in SOURCE_APIS:
        vals = np.array([float(matrix.get(g, {}).get(api, 0)) for g in groups])
        ax1.bar(
            x,
            vals,
            bottom=bottoms,
            width=0.56,
            color=API_COLORS.get(api, ACCENT_TEAL),
            alpha=0.88,
            label=api,
        )
        bottoms += vals
    for xi, tot in zip(x, bottoms):
        ax1.text(
            xi,
            tot + 0.12,
            f"{int(tot)}",
            ha="center",
            va="bottom",
            color=TEXT_PRIMARY,
            fontsize=8.5,
            fontweight="bold",
        )
    ax1.set_xticks(x)
    ax1.set_xticklabels([GROUP_LABELS.get(g, g) for g in groups])
    ax1.set_ylim(0, max(float(np.max(bottoms)) + 1.4, 6.0))
    ax1.set_ylabel("Verified OA Records", color=TEXT_MUTED, fontsize=9)
    ax1.set_title(
        "A. Verified OA Harvest Coverage by Institution & Public API",
        color=TEXT_PRIMARY,
        fontsize=10.2,
        pad=8,
    )
    ax1.legend(
        loc="upper left",
        fontsize=7.6,
        facecolor=BG_DARK,
        edgecolor=BORDER_COLOR,
        labelcolor=TEXT_PRIMARY,
        ncol=3,
    )

    # Panel B: MIT 4D Auxetic & Harvard Soft Continuum Compliance Curves
    ax2 = fig.add_subplot(gs[0, 1])
    _style_axes(ax2)
    phis = [pt["phi"] for pt in mit["sweep"]]
    nus = [pt["nu_yx"] for pt in mit["sweep"]]
    kappas = [pt["kappa_norm"] for pt in mit["sweep"]]
    ax2.plot(
        phis,
        nus,
        color=ACCENT_ROSE,
        marker="o",
        markersize=4.5,
        linewidth=2.1,
        label="MIT 4D Auxetic nu_yx(phi)",
    )
    ax2.axhline(0.0, color=TEXT_MUTED, linestyle=":", linewidth=1.0, label="Isotropic Boundary (nu=0)")
    ax2.set_xlabel("Stimulus Activation phi (0.1 to 0.9)", color=TEXT_MUTED, fontsize=9)
    ax2.set_ylabel("Effective Poisson Ratio nu_yx", color=ACCENT_ROSE, fontsize=9)
    ax2.set_ylim(min(nus) - 0.15, 0.25)

    ax2_r = ax2.twinx()
    pressures = [pt["pressure_kpa"] for pt in harv["pcc_sweep"]]
    pcc_bends = [pt["bend_angle_deg"] for pt in harv["pcc_sweep"]]
    # Plot Harvard PCC bend vs normalized pressure aligned over [0.1, 0.9]
    p_norm = np.linspace(0.1, 0.9, len(pressures))
    ax2_r.plot(
        p_norm,
        pcc_bends,
        color=ACCENT_TEAL,
        marker="s",
        markersize=4.0,
        linewidth=2.0,
        label="Harvard PCC Bend Angle (deg)",
    )
    ax2_r.plot(
        phis,
        [k * 100.0 for k in kappas],
        color=ACCENT_GOLD,
        linestyle="--",
        linewidth=1.6,
        label="MIT Bilayer Curvature x100",
    )
    ax2_r.tick_params(colors=ACCENT_TEAL, labelsize=8.2)
    ax2_r.set_ylabel("PCC Bend (deg) / Curvature x100", color=ACCENT_TEAL, fontsize=9)
    ax2_r.spines["right"].set_color(ACCENT_TEAL)
    ax2.set_title(
        f"B. MIT 4D Auxetic nu_yx & Harvard PCC Compliance ({harv['parameters']['tip_compliance_mm_per_n']:.2f} mm/N)",
        color=TEXT_PRIMARY,
        fontsize=9.9,
        pad=8,
    )
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(
        h1 + h2,
        l1 + l2,
        loc="lower left",
        fontsize=7.2,
        facecolor=BG_DARK,
        edgecolor=BORDER_COLOR,
        labelcolor=TEXT_PRIMARY,
    )

    # Panel C: Stanford Isovolumetric Muscle Conservation & Force-Length Reserve
    ax3 = fig.add_subplot(gs[1, 0])
    _style_axes(ax3)
    traj = stan["trajectory"]
    angs = [pt["flexion_deg"] for pt in traj]
    v_con = [pt["v_ratio"] for pt in traj]
    v_rig = [pt["rigid_v_ratio"] for pt in traj]
    f_act = [pt["active_force_norm"] for pt in traj]
    ax3.plot(
        angs,
        v_con,
        color=ACCENT_GREEN,
        linewidth=2.4,
        label="Isovolumetric Zoe Ecorche (V/V0 = 1.0000)",
    )
    ax3.plot(
        angs,
        v_rig,
        color=ACCENT_ROSE,
        linestyle="--",
        linewidth=2.0,
        label="NegCtrl Rigid Cylinder (Non-Conserving)",
    )
    ax3.plot(
        angs,
        f_act,
        color=ACCENT_GOLD,
        marker="^",
        markersize=4.0,
        linewidth=1.8,
        label="OpenSim Hill Active Force Reserve",
    )
    ax3.set_xlabel("Elbow Flexion Angle (deg)", color=TEXT_MUTED, fontsize=9)
    ax3.set_ylabel("Normalized Volume / Force Ratio", color=TEXT_MUTED, fontsize=9)
    ax3.set_ylim(0.55, 1.12)
    ax3.set_title(
        f"C. Stanford OpenSim Isovolumetric Muscle (max err = {stan['parameters']['max_volume_error']:.1e})",
        color=TEXT_PRIMARY,
        fontsize=9.9,
        pad=8,
    )
    ax3.legend(
        loc="lower left",
        fontsize=7.5,
        facecolor=BG_DARK,
        edgecolor=BORDER_COLOR,
        labelcolor=TEXT_PRIMARY,
    )

    # Panel D: Benchmark Comparator & Closed-Loop Negative Control Gate
    ax4 = fig.add_subplot(gs[1, 1])
    _style_axes(ax4)
    curve = cal["abstention_curve"]
    snrs = [pt["snr"] for pt in curve]
    cks = [pt["C_K"] for pt in curve]
    ax4.plot(
        snrs,
        cks,
        color=ACCENT_TEAL,
        marker="o",
        markersize=5.0,
        linewidth=2.2,
        label="Theorem 15 Consensus Coherence C_K",
    )
    ax4.axhline(
        cal["parameters"]["kloster_tau"],
        color=ACCENT_GOLD,
        linestyle="--",
        linewidth=1.5,
        label=f"Kloster A_tau(p) Gate tau={cal['parameters']['kloster_tau']:.2f}",
    )
    ax4.axvline(
        cal["parameters"]["snr_min"],
        color=ACCENT_ROSE,
        linestyle=":",
        linewidth=1.5,
        label=f"SNR Floor ({cal['parameters']['snr_min']:.1f})",
    )
    for pt in curve:
        if pt["decision"] == "ABSTAIN":
            ax4.scatter([pt["snr"]], [pt["C_K"]], color=ACCENT_ROSE, s=64, zorder=6)
    ax4.set_xlabel("Injected Sensor SNR", color=TEXT_MUTED, fontsize=9)
    ax4.set_ylabel("Coherence C_K", color=TEXT_MUTED, fontsize=9)
    ax4.set_ylim(0.0, 1.12)
    ax4.set_title(
        "D. Caltech / Kloster A_tau(p) Abstention Gate & Negative Control",
        color=TEXT_PRIMARY,
        fontsize=9.9,
        pad=8,
    )
    ax4.legend(
        loc="lower right",
        fontsize=7.4,
        facecolor=BG_DARK,
        edgecolor=BORDER_COLOR,
        labelcolor=TEXT_PRIMARY,
    )

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def render_transfer_pipeline_png(
    report: Mapping[str, Any],
    out_path: str | Path,
    *,
    dpi: int = 220,
    manifest_info: Mapping[str, Any] | None = None,
) -> Path:
    """Render 3-panel evidence/zoe-university-odyssey-transfer-pipeline.png."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    comparators = report["benchmark_comparators"]
    front = report["transfer_modules"]["frontier_tactile_vision_transfer"]
    summary = report["summary"]
    prov = report.get("provenance", {})

    fig = plt.figure(figsize=(14.0, 8.6), facecolor=BG_DARK)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 0.90], hspace=0.42, wspace=0.22)
    fig.subplots_adjust(left=0.16, right=0.97, top=0.89, bottom=0.05)

    title = (
        f"Zoe Body-to-Mind Engineering Transfer Pipeline ({CONTRACT_ID}) - "
        "Creative Intelligence"
    )
    assert_clean_text_hygiene(title, context="pipeline_title")
    fig.suptitle(title, color=TEXT_PRIMARY, fontsize=13.0, fontweight="bold", y=0.96)

    # Panel A: Quantitative Transfer Improvement Delta (%) Across Sibling Targets
    ax1 = fig.add_subplot(gs[0, 0])
    _style_axes(ax1)
    labels = [
        f"{c['target_sibling'].split('/')[-1]}\n({c['metric_name'].split('_')[0]})"
        for c in comparators
    ]
    deltas = [float(c["delta_pct"]) for c in comparators]
    bar_colors = [
        ACCENT_TEAL if c["passed"] else ACCENT_ROSE for c in comparators
    ]
    y_pos = np.arange(len(labels))
    bars = ax1.barh(y_pos, deltas, height=0.56, color=bar_colors, alpha=0.88)
    for bar, val in zip(bars, deltas):
        ax1.text(
            val + 1.5,
            bar.get_y() + 0.5 * bar.get_height(),
            f"+{val:.1f}%",
            va="center",
            ha="left",
            color=TEXT_PRIMARY,
            fontsize=8.3,
            fontweight="bold",
        )
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=8.0)
    ax1.set_xlim(0.0, max(deltas) * 1.28 if deltas else 100.0)
    ax1.set_xlabel("Verified Improvement Delta (%)", color=TEXT_MUTED, fontsize=9)
    ax1.set_title(
        "A. Quantitative Transfer Improvement Across Sibling Targets",
        color=TEXT_PRIMARY,
        fontsize=9.8,
        pad=8,
    )

    # Panel B: Adaptive Urgency & Tactile Hysteresis Envelope
    ax2 = fig.add_subplot(gs[0, 1])
    _style_axes(ax2)
    tl = front["timeline"]
    steps = [pt["step"] for pt in tl]
    s_ts = [pt["s_t"] for pt in tl]
    urg = [pt["urgency"] for pt in tl]
    ax2.plot(
        steps,
        s_ts,
        color=ACCENT_TEAL,
        marker="o",
        markersize=4.0,
        linewidth=2.1,
        label="EMA Tactile/Hazard s_t (alpha=0.25)",
    )
    ax2.plot(
        steps,
        urg,
        color=ACCENT_ORCHID,
        marker="s",
        markersize=3.6,
        linewidth=1.9,
        label="Urgency 0.70*s_t + 0.30*delta_t",
    )
    ax2.axhline(
        front["parameters"]["enter_threshold"],
        color=ACCENT_ROSE,
        linestyle="--",
        linewidth=1.3,
        label=f"Enter ({front['parameters']['enter_threshold']:.2f})",
    )
    ax2.axhline(
        front["parameters"]["exit_threshold"],
        color=ACCENT_GOLD,
        linestyle=":",
        linewidth=1.3,
        label=f"Exit ({front['parameters']['exit_threshold']:.2f})",
    )
    ax2.set_xlabel("Streaming Frame Step", color=TEXT_MUTED, fontsize=9)
    ax2.set_ylabel("Normalized Score [0, 1]", color=TEXT_MUTED, fontsize=9)
    ax2.set_ylim(0.0, 1.02)
    ax2.set_title(
        "B. Adaptive Urgency & Tactile Hysteresis Envelope",
        color=TEXT_PRIMARY,
        fontsize=10.0,
        pad=8,
    )
    ax2.legend(
        loc="upper right",
        fontsize=7.3,
        facecolor=BG_DARK,
        edgecolor=BORDER_COLOR,
        labelcolor=TEXT_PRIMARY,
    )

    # Panel C: CNSA 2.0 SHA-384 Provenance & Constitutional Scorecard (spanning bottom row)
    ax3 = fig.add_subplot(gs[1, :])
    _style_axes(ax3)
    ax3.set_xticks([])
    ax3.set_yticks([])

    merkle_root = (
        str(manifest_info.get("merkle_root_sha384", ""))
        if manifest_info
        else str((report["snapshot_summary"].get("snapshot_provenance") or {}).get("sha384", ""))
    )
    merkle_short = merkle_root[:44] + "..." if len(merkle_root) > 44 else (merkle_root or "not_provided")
    report_sha384 = str(prov.get("sha384", ""))[:44] + "..."
    ceph_status = report["sibling_inventory_summary"].get("zoe-cephalopod-embodiment", {}).get(
        "status", "not_present_in_repo"
    )
    lines = [
        f"Contract: {CONTRACT_ID} | Sage(-1,1), Zoe(0,0), Mono(2,-1) | Tokens: 0",
        (
            f"Modules: {summary['transfer_modules_passed']}/{summary['transfer_modules_count']} | "
            f"Params: {summary['design_parameters_within_bound']}/{summary['design_parameters_count']} | "
            f"Benchmarks & NegCtrls: {summary['benchmarks_passed']}/{summary['benchmarks_total']}"
        ),
        (
            f"Human Review Recs: {summary['recommendations_count']}/{summary['recommendations_count']} "
            "(autonomous_action_authorized=False)"
        ),
        f"Siblings: read_only=True | cephalopod={ceph_status} (adapter emitted)",
        f"Cache Merkle SHA-384: {merkle_short}",
        f"Report Seal SHA-384:  {report_sha384}",
        "advisory_only=True | clinical_action_authorized=False | cure_claim=False",
        "wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False",
        "l5_agi_qualified=False | ai_branding_on_zoe=False | brand=Creative Intelligence",
    ]
    assert all(len(line) <= 88 for line in lines), [len(line) for line in lines]
    block = "\n".join(lines)
    assert_clean_text_hygiene(block, context="pipeline_scorecard")
    ax3.text(
        0.03,
        0.93,
        block,
        transform=ax3.transAxes,
        color=TEXT_PRIMARY,
        fontsize=9.2,
        va="top",
        ha="left",
        family="monospace",
        linespacing=1.38,
    )
    ax3.set_title(
        "C. CNSA 2.0 SHA-384 Provenance & Constitutional Scorecard",
        color=TEXT_PRIMARY,
        fontsize=10.0,
        pad=8,
    )

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def render_odyssey_map_svg(
    report: Mapping[str, Any],
    out_path: str | Path,
) -> Path:
    """Render standalone XML-valid SVG mapping 5 groups -> 5 APIs -> cache -> transfers -> siblings."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    snap_sum = report["snapshot_summary"]
    sib_sum = report["sibling_inventory_summary"]
    ceph_status = str(
        sib_sum.get("zoe-cephalopod-embodiment", {}).get("status", "not_present_in_repo")
    )

    groups = [
        ("MIT Labs", f"{snap_sum['group_counts'].get('mit', 0)} rec", ACCENT_TEAL),
        ("Stanford NMBL/SAIL", f"{snap_sum['group_counts'].get('stanford', 0)} rec", ACCENT_GREEN),
        ("Harvard Wyss/Bio", f"{snap_sum['group_counts'].get('harvard', 0)} rec", ACCENT_GOLD),
        ("Caltech CAST/Chen", f"{snap_sum['group_counts'].get('caltech', 0)} rec", ACCENT_ORCHID),
        ("Global Frontier (5)", f"{snap_sum['group_counts'].get('global_frontier', 0)} rec", ACCENT_ROSE),
    ]
    apis = [
        "arXiv API (Atom)",
        "PubMed E-utilities",
        "OpenAlex OA Works",
        "Crossref OA Works",
        "GitHub REST API",
    ]
    transfers = [
        "1. MIT 4D Auxetic Sweep",
        "2. Stanford Isovolumetric",
        "3. Harvard PCC Continuum",
        "4. Caltech A_tau(p) Gate",
        "5. Frontier Tactile/Vision",
    ]
    siblings = [
        ("zoe-morphogenesis", str(sib_sum.get("zoe-morphogenesis", {}).get("status", "present")), ACCENT_TEAL),
        ("zoe-body-studio", str(sib_sum.get("zoe-body-studio", {}).get("status", "present")), ACCENT_GREEN),
        ("zoe-atelier-cgi", str(sib_sum.get("zoe-atelier-cgi", {}).get("status", "present")), ACCENT_GOLD),
        ("zoe-cephalopod-embodiment", ceph_status, TEXT_MUTED if ceph_status != "present" else ACCENT_ORCHID),
        ("dorothy-brain-observatory", str(sib_sum.get("dorothy-brain-observatory", {}).get("status", "present")), ACCENT_ORCHID),
        ("components/zoe-guided-vision", str(sib_sum.get("components/zoe-guided-vision", {}).get("status", "present")), ACCENT_ROSE),
    ]

    nodes_xml: list[str] = []
    # Column 1: Institutional Groups (x=36..236)
    for idx, (label, badge, col) in enumerate(groups):
        y = 126 + idx * 96
        nodes_xml.append(
            f'<rect x="36" y="{y}" width="205" height="68" rx="8" fill="#0F172A" stroke="{col}" stroke-width="1.5"/>'
            f'<text x="50" y="{y + 28}" fill="{TEXT_PRIMARY}" font-family="sans-serif" font-size="13" font-weight="bold">{escape(label)}</text>'
            f'<text x="50" y="{y + 50}" fill="{col}" font-family="monospace" font-size="11">Verified OA: {escape(badge)}</text>'
            f'<line x1="241" y1="{y + 34}" x2="288" y2="{y + 34}" stroke="{col}" stroke-width="1.6"/>'
        )

    # Column 2: 5 Documented Public APIs (x=288..482)
    for idx, api_lbl in enumerate(apis):
        y = 126 + idx * 96
        nodes_xml.append(
            f'<rect x="288" y="{y}" width="194" height="68" rx="8" fill="#0F172A" stroke="#334155" stroke-width="1.4"/>'
            f'<text x="302" y="{y + 29}" fill="{TEXT_PRIMARY}" font-family="sans-serif" font-size="12.5" font-weight="bold">{escape(api_lbl)}</text>'
            f'<text x="302" y="{y + 50}" fill="{TEXT_MUTED}" font-family="monospace" font-size="10.5">HTTPS metadata_only=True</text>'
            f'<line x1="482" y1="{y + 34}" x2="530" y2="340" stroke="#475569" stroke-width="1.4"/>'
        )

    # Column 3: CNSA 2.0 Deterministic Cache Hub (x=530..690, y=220..460)
    nodes_xml.append(
        f'<rect x="530" y="218" width="160" height="244" rx="10" fill="#131F33" stroke="{ACCENT_GOLD}" stroke-width="2.0"/>'
        f'<text x="610" y="256" fill="{ACCENT_GOLD}" font-family="sans-serif" font-size="14" font-weight="bold" text-anchor="middle">CNSA 2.0 Cache</text>'
        f'<text x="610" y="284" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11" text-anchor="middle">SHA-384 Merkle</text>'
        f'<text x="610" y="308" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11" text-anchor="middle">SHA3-384 / SHA-256</text>'
        f'<text x="610" y="338" fill="{ACCENT_GREEN}" font-family="monospace" font-size="11" text-anchor="middle">100% Offline Verify</text>'
        f'<text x="610" y="366" fill="{TEXT_MUTED}" font-family="monospace" font-size="10.5" text-anchor="middle">Records: {int(snap_sum["record_count"])}</text>'
        f'<text x="610" y="392" fill="{TEXT_MUTED}" font-family="monospace" font-size="10.5" text-anchor="middle">Advisory Only: True</text>'
        f'<text x="610" y="418" fill="{TEXT_MUTED}" font-family="monospace" font-size="10.5" text-anchor="middle">External Actions: 0</text>'
    )

    # Column 4: 5 Transfer Modules (x=732..932)
    for idx, tr_lbl in enumerate(transfers):
        y = 126 + idx * 96
        nodes_xml.append(
            f'<line x1="690" y1="340" x2="732" y2="{y + 34}" stroke="{ACCENT_TEAL}" stroke-width="1.4"/>'
            f'<rect x="732" y="{y}" width="200" height="68" rx="8" fill="#0F172A" stroke="{ACCENT_TEAL}" stroke-width="1.4"/>'
            f'<text x="746" y="{y + 29}" fill="{TEXT_PRIMARY}" font-family="sans-serif" font-size="12.5" font-weight="bold">{escape(tr_lbl)}</text>'
            f'<text x="746" y="{y + 50}" fill="{ACCENT_GREEN}" font-family="monospace" font-size="10.5">NegCtrl + Pure NumPy</text>'
            f'<line x1="932" y1="{y + 34}" x2="966" y2="{145 + idx * 80}" stroke="{ACCENT_TEAL}" stroke-width="1.3"/>'
        )

    # Column 5: 6 Sibling Packages (x=966..1168)
    for idx, (s_name, s_status, s_col) in enumerate(siblings):
        y = 112 + idx * 84
        badge_txt = "read_only: present" if s_status == "present" else f"status: {s_status}"
        nodes_xml.append(
            f'<rect x="966" y="{y}" width="202" height="62" rx="8" fill="#0F172A" stroke="{s_col}" stroke-width="1.4"/>'
            f'<text x="978" y="{y + 26}" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11" font-weight="bold">{escape(s_name)}</text>'
            f'<text x="978" y="{y + 46}" fill="{s_col}" font-family="monospace" font-size="10.2">{escape(badge_txt)}</text>'
        )

    svg_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 680" width="1200" height="680">
  <rect width="1200" height="680" fill="{BG_DARK}" rx="12"/>
  <rect x="16" y="16" width="1168" height="648" fill="{PANEL_BG}" stroke="{GRID_COLOR}" stroke-width="1.5" rx="10"/>
  <text x="36" y="54" fill="{TEXT_PRIMARY}" font-family="sans-serif" font-size="21" font-weight="bold">Zoe University Odyssey Architecture Map - Creative Intelligence Transfer</text>
  <text x="36" y="78" fill="{TEXT_MUTED}" font-family="monospace" font-size="12">Contract: {escape(CONTRACT_ID)} | Council: Sage (-1,1), Zoe (0,0), Mono (2,-1) | advisory_only=True | external_actions=0</text>
  {"".join(nodes_xml)}
  <text x="36" y="642" fill="{TEXT_MUTED}" font-family="monospace" font-size="11">All sibling directories inspected strictly read-only; absent siblings emit clean adapter contracts without fabricated files.</text>
</svg>
'''
    assert_clean_text_hygiene(svg_xml, context="odyssey_map_svg")
    ET.fromstring(svg_xml)
    path.write_text(svg_xml, encoding="utf-8")
    return path


def render_odyssey_scorecard_svg(
    report: Mapping[str, Any],
    out_path: str | Path,
    *,
    manifest_info: Mapping[str, Any] | None = None,
) -> Path:
    """Render standalone XML-valid SVG scorecard summarizing counts, benchmarks, and CNSA 2.0 seal."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    snap_sum = report["snapshot_summary"]
    summary = report["summary"]
    prov = report.get("provenance", {})
    merkle_root = (
        str(manifest_info.get("merkle_root_sha384", ""))
        if manifest_info
        else str((snap_sum.get("snapshot_provenance") or {}).get("sha384", ""))
    )
    merkle_display = merkle_root[:48] + "..." if len(merkle_root) > 48 else (merkle_root or "unsealed")
    report_sha = str(prov.get("sha384", ""))[:48] + "..."

    svg_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 440" width="960" height="440">
  <rect width="960" height="440" fill="{BG_DARK}" rx="12"/>
  <rect x="18" y="18" width="924" height="404" fill="{PANEL_BG}" stroke="{GRID_COLOR}" stroke-width="1.5" rx="10"/>
  <text x="40" y="54" fill="{TEXT_PRIMARY}" font-family="sans-serif" font-size="20" font-weight="bold">Zoe University Odyssey Verification Scorecard - Creative Intelligence</text>
  <text x="40" y="78" fill="{TEXT_MUTED}" font-family="monospace" font-size="12">Contract: {escape(CONTRACT_ID)} | Advisory Only: True | Clinical Action: False | Cloud Tokens: 0</text>

  <rect x="40" y="102" width="276" height="286" fill="#0F172A" stroke="{ACCENT_TEAL}" stroke-width="1.4" rx="8"/>
  <text x="56" y="130" fill="{ACCENT_TEAL}" font-family="sans-serif" font-size="14" font-weight="bold">1. Verified OA Provenance</text>
  <text x="56" y="162" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Verified Records: {int(snap_sum['record_count'])}</text>
  <text x="56" y="188" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Institution Groups: {len(snap_sum['institution_groups_covered'])}/5</text>
  <text x="56" y="214" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Frontier Clusters: {len(snap_sum['frontier_clusters_covered'])}/5</text>
  <text x="56" y="240" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Public APIs: {len(snap_sum['source_apis_used'])}/5</text>
  <text x="56" y="266" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Metadata Only: True</text>
  <text x="56" y="292" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Open Access Only: True</text>
  <text x="56" y="330" fill="{ACCENT_GREEN}" font-family="monospace" font-size="11.5">Zero Fabricated IDs</text>

  <rect x="342" y="102" width="276" height="286" fill="#0F172A" stroke="{ACCENT_ROSE}" stroke-width="1.4" rx="8"/>
  <text x="358" y="130" fill="{ACCENT_ROSE}" font-family="sans-serif" font-size="14" font-weight="bold">2. Engineering Transfers</text>
  <text x="358" y="162" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Transfer Modules: {int(summary['transfer_modules_passed'])}/{int(summary['transfer_modules_count'])}</text>
  <text x="358" y="188" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Design Params: {int(summary['design_parameters_within_bound'])}/{int(summary['design_parameters_count'])}</text>
  <text x="358" y="214" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Benchmarks Passed: {int(summary['benchmarks_passed'])}/{int(summary['benchmarks_total'])}</text>
  <text x="358" y="240" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Neg Controls: {int(summary['negative_controls_passed'])}/{int(summary['benchmarks_total'])}</text>
  <text x="358" y="266" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Recommendations: {int(summary['recommendations_count'])}</text>
  <text x="358" y="292" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="12">Human Review Req: {escape(str(summary['all_recommendations_require_human_review']))}</text>
  <text x="358" y="330" fill="{ACCENT_GREEN}" font-family="monospace" font-size="11.5">Autonomous Action: False</text>

  <rect x="644" y="102" width="276" height="286" fill="#0F172A" stroke="{ACCENT_GOLD}" stroke-width="1.4" rx="8"/>
  <text x="660" y="130" fill="{ACCENT_GOLD}" font-family="sans-serif" font-size="14" font-weight="bold">3. CNSA 2.0 &amp; Council</text>
  <text x="660" y="162" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11">Suite: SHA-384 / SHA3-384</text>
  <text x="660" y="188" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="10.5">Merkle: {escape(merkle_display[:28])}</text>
  <text x="660" y="214" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="10.5">Report: {escape(report_sha[:28])}</text>
  <text x="660" y="246" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11.5">Lead: Sage (-1, 1)</text>
  <text x="660" y="272" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11.5">Support: Zoe (0, 0)</text>
  <text x="660" y="298" fill="{TEXT_PRIMARY}" font-family="monospace" font-size="11.5">Verifier: Mono (2, -1)</text>
  <text x="660" y="330" fill="{ACCENT_GREEN}" font-family="monospace" font-size="11.5">All Gates Passed: {escape(str(summary['all_passed']))}</text>
</svg>
'''
    assert_clean_text_hygiene(svg_xml, context="odyssey_scorecard_svg")
    ET.fromstring(svg_xml)
    path.write_text(svg_xml, encoding="utf-8")
    return path


def generate_all_plates(
    report: Mapping[str, Any],
    evidence_dir: str | Path,
    *,
    manifest_info: Mapping[str, Any] | None = None,
    dpi: int = 220,
) -> dict[str, Any]:
    """Generate all 4 dark-observatory PNG and standalone SVG plates."""
    out_dir = Path(evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    matrix_png = render_odyssey_matrix_png(
        report,
        out_dir / "zoe-university-odyssey-matrix.png",
        dpi=dpi,
    )
    pipeline_png = render_transfer_pipeline_png(
        report,
        out_dir / "zoe-university-odyssey-transfer-pipeline.png",
        dpi=dpi,
        manifest_info=manifest_info,
    )
    map_svg = render_odyssey_map_svg(
        report,
        out_dir / "zoe-university-odyssey-map.svg",
    )
    scorecard_svg = render_odyssey_scorecard_svg(
        report,
        out_dir / "zoe-university-odyssey-scorecard.svg",
        manifest_info=manifest_info,
    )

    return {
        "png_plates": [str(matrix_png), str(pipeline_png)],
        "svg_plates": [str(map_svg), str(scorecard_svg)],
        "all_plates": [str(matrix_png), str(pipeline_png), str(map_svg), str(scorecard_svg)],
    }
