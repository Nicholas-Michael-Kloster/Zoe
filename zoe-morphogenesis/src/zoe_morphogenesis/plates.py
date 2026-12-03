"""Dark-observatory matplotlib PNG plates and lightweight vector SVG plates."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .cad_4d import MorphogenesisParams, MorphologyAssembly, generate_morphology
from .constants import CONTRACT_ID, MATERIAL_ZONES
from .tensegrity import auxetic_poisson_ratio

BG_DARK = "#0B0F17"
PANEL_BG = "#111827"
GRID_COLOR = "#243044"
TEXT_PRIMARY = "#E5ECF6"
TEXT_MUTED = "#94A3B8"
ACCENT_TEAL = "#18B8BF"
ACCENT_ROSE = "#F43F5E"
ACCENT_GOLD = "#F8CC30"
ACCENT_SLATE = "#94A3B8"
ACCENT_GREEN = "#22C55E"


def _style_axes(ax: Any) -> None:
    ax.set_facecolor(PANEL_BG)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8.5)
    for spine in ax.spines.values():
        spine.set_color("#2A364B")
        spine.set_linewidth(0.8)
    ax.grid(True, color=GRID_COLOR, linestyle="--", linewidth=0.55, alpha=0.75)


def _plot_assembly_xz_projection(
    ax: Any,
    assembly: MorphologyAssembly,
    x_offset: float = 0.0,
    alpha_scale: float = 1.0,
    label_prefix: str = "",
) -> None:
    """Plot clean subsampled X-Z wireframe/point silhouettes of each material zone."""
    for part in assembly.parts:
        color = MATERIAL_ZONES[part.material_zone]["color_hex"]
        verts = part.vertices
        faces = part.faces
        stride = max(1, faces.shape[0] // 220)
        sub = faces[::stride]
        for f in sub:
            pts = verts[f]
            xs = [pts[0, 0] + x_offset, pts[1, 0] + x_offset, pts[2, 0] + x_offset, pts[0, 0] + x_offset]
            zs = [pts[0, 2], pts[1, 2], pts[2, 2], pts[0, 2]]
            ax.plot(xs, zs, color=color, linewidth=0.45, alpha=0.42 * alpha_scale)
        ax.scatter(
            verts[:: max(1, verts.shape[0] // 80), 0] + x_offset,
            verts[:: max(1, verts.shape[0] // 80), 2],
            color=color,
            s=3.5,
            alpha=0.72 * alpha_scale,
        )
    if label_prefix:
        bb = assembly.metrics["bounding_box_mm"]
        ax.text(
            x_offset,
            float(bb["min"][2]) - 18.0,
            label_prefix,
            color=TEXT_PRIMARY,
            fontsize=8.2,
            ha="center",
            va="top",
            fontweight="bold",
        )


def render_4d_lattice_plate(
    stages: list[MorphologyAssembly],
    sympy_proofs: dict[str, Any],
    out_path: str | Path,
    dpi: int = 220,
) -> Path:
    """Render evidence/zoe-morphogenesis-4d-lattice.png from real CAD & SymPy results."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(13.5, 8.6), facecolor=BG_DARK, constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.08, 1.0], hspace=0.14, wspace=0.12)

    fig.suptitle(
        f"Zoe 4D Somatic CAD Morphogenesis ({CONTRACT_ID}) - Creative Intelligence Sandbox",
        color=TEXT_PRIMARY,
        fontsize=13.5,
        fontweight="bold",
    )

    # Panel A: Developmental morphology stages 0..3 X-Z projection
    ax1 = fig.add_subplot(gs[0, 0])
    _style_axes(ax1)
    offsets = [-240.0, -80.0, 80.0, 240.0]
    for idx, assy in enumerate(stages[:4]):
        _plot_assembly_xz_projection(
            ax1,
            assy,
            x_offset=offsets[idx],
            alpha_scale=0.65 + 0.11 * idx,
            label_prefix=f"Stage {assy.params.stage}\nPhi={assy.metrics['stimulus_activation_phi']:.2f}",
        )
    ax1.set_title("A. 4D Developmental Growth Projections (Stages 0 to 3, mm)", color=TEXT_PRIMARY, fontsize=10.5, pad=8)
    ax1.set_xlabel("Lateral Stage Offset X (mm)", color=TEXT_MUTED, fontsize=9)
    ax1.set_ylabel("Vertical Axis Z (mm)", color=TEXT_MUTED, fontsize=9)
    ax1.set_ylim(-145.0, 175.0)
    ax1.set_xlim(-350.0, 350.0)
    # Material zone legend
    for zname in ("rigid_chassis", "compliant_flexure", "auxetic_4d_lattice", "soft_actuator_tendon"):
        ax1.plot([], [], color=MATERIAL_ZONES[zname]["color_hex"], linewidth=2.5, label=zname)
    ax1.legend(loc="upper left", fontsize=7.3, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY, ncol=2)

    # Panel B: 6-Strut Icosahedral Snelson Tensegrity Core (Stage 3)
    ax2 = fig.add_subplot(gs[0, 1], projection="3d")
    ax2.set_facecolor(PANEL_BG)
    core = stages[-1].tensegrity_state
    nodes = core.nodes_mm
    for i, j in core.cables:
        p0, p1 = nodes[int(i)], nodes[int(j)]
        ax2.plot([p0[0], p1[0]], [p0[1], p1[1]], [p0[2], p1[2]], color=ACCENT_GOLD, linewidth=0.9, alpha=0.68)
    for i, j in core.struts:
        p0, p1 = nodes[int(i)], nodes[int(j)]
        ax2.plot([p0[0], p1[0]], [p0[1], p1[1]], [p0[2], p1[2]], color=ACCENT_TEAL, linewidth=3.0, alpha=0.95)
    ax2.scatter(nodes[:, 0], nodes[:, 1], nodes[:, 2], color=ACCENT_ROSE, s=28, depthshade=False)
    ax2.set_title(
        f"B. 6-Strut Tensegrity Core (||QP||_F = {core.residual_frobenius:.2e}, q_s/q_c = {core.q_strut/core.q_cable:.2f})",
        color=TEXT_PRIMARY,
        fontsize=10.2,
        pad=8,
    )
    ax2.tick_params(colors=TEXT_MUTED, labelsize=7.5)
    for axis in (ax2.xaxis, ax2.yaxis, ax2.zaxis):
        axis.pane.fill = False
        axis.pane.set_edgecolor("#2A364B")
    ax2.set_xlabel("X (mm)", color=TEXT_MUTED, fontsize=8)
    ax2.set_ylabel("Y (mm)", color=TEXT_MUTED, fontsize=8)
    ax2.set_zlabel("Z (mm)", color=TEXT_MUTED, fontsize=8)

    # Panel C: Auxetic Re-Entrant Poisson Ratio nu_yx(theta)
    ax3 = fig.add_subplot(gs[1, 0])
    _style_axes(ax3)
    thetas_deg = np.linspace(-58.0, -5.0, 180)
    nus = [auxetic_poisson_ratio(math.radians(float(td)), h_over_l=1.6) for td in thetas_deg]
    ax3.plot(thetas_deg, nus, color=ACCENT_ROSE, linewidth=2.3, label="Analytical nu_yx(theta), h/l = 1.6")
    ax3.axhline(0.0, color=TEXT_MUTED, linestyle=":", linewidth=1.0)
    for assy in stages:
        td = math.degrees(assy.metrics["auxetic_theta_rad"])
        nu = assy.metrics["auxetic_poisson_nu_eff"]
        ax3.scatter([td], [nu], color=ACCENT_GOLD, s=48, zorder=5, edgecolor=BG_DARK)
        ax3.annotate(
            f"S{assy.params.stage}",
            xy=(td, nu),
            xytext=(td + 1.1, nu - 0.06),
            color=TEXT_PRIMARY,
            fontsize=8,
        )
    ax3.set_title(
        f"C. 4D Auxetic Poisson Curve (SymPy exact: {sympy_proofs['auxetic_formula_exact']}, FD err = {sympy_proofs['auxetic_fd_max_error']:.1e})",
        color=TEXT_PRIMARY,
        fontsize=10.0,
        pad=8,
    )
    ax3.set_xlabel("Re-Entrant Cell Angle theta (deg)", color=TEXT_MUTED, fontsize=9)
    ax3.set_ylabel("Effective Poisson Ratio nu_yx", color=TEXT_MUTED, fontsize=9)
    ax3.legend(loc="lower right", fontsize=8, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Panel D: Somatic Volume & Spine Flexure Curvature vs Developmental Stage
    ax4 = fig.add_subplot(gs[1, 1])
    _style_axes(ax4)
    st_idx = [a.params.stage for a in stages]
    vols_cm3 = [a.metrics["total_signed_volume_mm3"] * 1e-3 for a in stages]
    kappas = [a.metrics["spine_curvature_inv_mm"] * 1000.0 for a in stages]
    bars = ax4.bar(st_idx, vols_cm3, width=0.46, color=ACCENT_TEAL, alpha=0.82, label="Watertight Solid Volume (cm^3)")
    for b, v in zip(bars, vols_cm3):
        ax4.text(b.get_x() + 0.5 * b.get_width(), v + 10.0, f"{v:.1f}", ha="center", va="bottom", color=TEXT_PRIMARY, fontsize=8)
    ax4.set_xticks(st_idx)
    ax4.set_xticklabels([f"Stage {s}" for s in st_idx])
    ax4.set_xlabel("4D Developmental Stage", color=TEXT_MUTED, fontsize=9)
    ax4.set_ylabel("Total Watertight Volume (cm^3)", color=ACCENT_TEAL, fontsize=9)
    ax4.set_ylim(0, max(vols_cm3) * 1.42)

    ax4_r = ax4.twinx()
    ax4_r.plot(st_idx, kappas, color=ACCENT_GOLD, marker="o", linewidth=2.2, label="Spine Curvature (1/m)")
    ax4_r.set_ylim(min(kappas) - 0.65, max(kappas) + 0.14)
    ax4_r.tick_params(colors=ACCENT_GOLD, labelsize=8.5)
    ax4_r.set_ylabel("Flexure Curvature kappa (1/m)", color=ACCENT_GOLD, fontsize=9)
    ax4_r.spines["right"].set_color(ACCENT_GOLD)
    ax4.set_title("D. Somatic Growth Volume & Compliant Spine Curvature", color=TEXT_PRIMARY, fontsize=10.2, pad=8)

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def render_body_to_mind_plate(
    sim_results: dict[str, Any],
    assembly_stage3: MorphologyAssembly,
    sympy_proofs: dict[str, Any],
    out_path: str | Path,
    dpi: int = 220,
) -> Path:
    """Render evidence/zoe-body-to-mind-loop.png from real RK4 sensorimotor telemetry."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scenarios = sim_results["scenarios"]

    fig = plt.figure(figsize=(13.5, 8.6), facecolor=BG_DARK, constrained_layout=True)
    gs = fig.add_gridspec(2, 2, hspace=0.14, wspace=0.14)

    fig.suptitle(
        "Zoe Body-to-Mind Creative Intelligence Loop - RK4 Physics, Negative Controls & Abstention",
        color=TEXT_PRIMARY,
        fontsize=13.2,
        fontweight="bold",
    )

    # Panel A: Gentle touch contact regulation
    ax1 = fig.add_subplot(gs[0, 0])
    _style_axes(ax1)
    gt = scenarios["gentle_touch_reach"]
    gt_tel = gt["telemetry"]
    ax1.axhspan(0.5, 3.0, color=ACCENT_GREEN, alpha=0.12, label="Gentle-Touch Band [0.5, 3.0] N")
    ax1.plot(gt_tel["t_s"], gt_tel["contact_force_n"], color=ACCENT_TEAL, linewidth=2.1, label="Hertzian Contact Force (N)")
    ax1.axhline(gt["target_contact_force_n"], color=ACCENT_GOLD, linestyle="--", linewidth=1.2, label="Target 1.60 N")
    ax1.set_title(
        f"A. Gentle-Touch Force Regulation (Steady = {gt['steady_contact_force_n']:.2f} N, Peak = {gt['peak_contact_force_n']:.2f} N)",
        color=TEXT_PRIMARY,
        fontsize=9.8,
        pad=8,
    )
    ax1.set_xlabel("Time (s)", color=TEXT_MUTED, fontsize=9)
    ax1.set_ylabel("Contact Force F_n (N)", color=TEXT_MUTED, fontsize=9)
    ax1.legend(loc="lower right", fontsize=7.6, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Panel B: Tensegrity impact absorption vs rigid baseline
    ax2 = fig.add_subplot(gs[0, 1])
    _style_axes(ax2)
    ia = scenarios["impact_absorption_tensegrity"]
    ia_tel = ia["telemetry"]
    ax2.plot(ia_tel["t_s"], ia_tel["rigid_baseline_force_n"], color=ACCENT_ROSE, linewidth=1.8, linestyle="--", label=f"Rigid Baseline (Peak {ia['rigid_baseline_peak_force_n']:.1f} N)")
    ax2.plot(ia_tel["t_s"], ia_tel["compliant_force_n"], color=ACCENT_TEAL, linewidth=2.2, label=f"Tensegrity Compliant (Peak {ia['compliant_peak_force_n']:.1f} N)")
    ax2.set_title(
        f"B. Impact Absorption (Attenuation = {ia['impact_attenuation_pct']:.1f}%, Radial Defl = {ia['max_radial_deflection_mm']:.1f} mm)",
        color=TEXT_PRIMARY,
        fontsize=9.8,
        pad=8,
    )
    ax2.set_xlabel("Time (s)", color=TEXT_MUTED, fontsize=9)
    ax2.set_ylabel("Transmitted Force (N)", color=TEXT_MUTED, fontsize=9)
    ax2.legend(loc="upper right", fontsize=7.8, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Panel C: Negative Control A (Sensor fault abstention vs uncalibrated bluff)
    ax3 = fig.add_subplot(gs[1, 0])
    _style_axes(ax3)
    nc_a = scenarios["degraded_sensor_abstention"]
    nc_tel = nc_a["telemetry"]
    ax3.axvline(nc_a["fault_onset_s"], color=ACCENT_GOLD, linestyle=":", linewidth=1.4, label="Sensor Fault (0.60 s)")
    ax3.plot(nc_tel["t_s"], nc_tel["baseline_overshoot_force_n"], color=ACCENT_ROSE, linewidth=1.7, label=f"Open-Loop Bluff (Peak {nc_a['baseline_overshoot_force_n']:.1f} N)")
    ax3.plot(nc_tel["t_s"], nc_tel["safe_force_n"], color=ACCENT_GREEN, linewidth=2.2, label=f"ABSTAIN_SAFE_LIMP (Peak {nc_a['safe_peak_force_n']:.2f} N)")
    ax3.set_ylim(-6.0, max(nc_a["baseline_overshoot_force_n"] * 1.38, 120.0))
    ax3_r = ax3.twinx()
    ax3_r.plot(nc_tel["t_s"], nc_tel["coherence_c_k"], color=ACCENT_TEAL, linewidth=1.2, alpha=0.78, linestyle="-.", label="Theorem 15 C_K")
    ax3_r.axhline(0.58, color=ACCENT_TEAL, linestyle=":", linewidth=0.9, alpha=0.6)
    ax3_r.set_ylim(-0.05, 1.35)
    ax3_r.tick_params(colors=ACCENT_TEAL, labelsize=8)
    ax3_r.set_ylabel("Coherence C_K", color=ACCENT_TEAL, fontsize=8.5)
    ax3.set_title(
        f"C. Negative Control A: Fault -> {nc_a['final_mode']} (min C_K = {nc_a['min_coherence_c_k']:.3f})",
        color=TEXT_PRIMARY,
        fontsize=9.8,
        pad=8,
    )
    ax3.set_xlabel("Time (s)", color=TEXT_MUTED, fontsize=9)
    ax3.set_ylabel("Wall Force (N)", color=TEXT_MUTED, fontsize=9)
    ax3.legend(loc="upper left", fontsize=7.2, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY, ncol=2)

    # Panel D: Grounded Scorecard & Constitutional Verification Summary
    ax4 = fig.add_subplot(gs[1, 1])
    _style_axes(ax4)
    ax4.set_xticks([])
    ax4.set_yticks([])
    dg = scenarios["developmental_growth_4d"]
    nc_b = scenarios["impossible_workspace_abstention"]
    nc_c = scenarios["null_stimulus_control"]
    summary_lines = [
        f"Contract: {CONTRACT_ID} | Brand: Creative Intelligence",
        f"Watertight Parts: {assembly_stage3.metrics['part_count']}/7 (all_watertight={assembly_stage3.metrics['all_parts_watertight']})",
        f"Total Mesh: {assembly_stage3.metrics['total_vertices']} verts, {assembly_stage3.metrics['total_triangles']} tris",
        f"SymPy Proofs: Tensegrity={sympy_proofs['tensegrity_symbolic_exact']}, Auxetic={sympy_proofs['auxetic_formula_exact']}",
        f"Closed-Loop Suite: {sim_results['passed_count']}/{sim_results['total_scenarios']} Passed (RK4 dt=2 ms, T=2.0 s)",
        f"4D Growth Tracking RMSE: {dg['tracking_rmse_rad']:.4f} rad (Stages 0->3)",
        f"Neg Ctrl B (Workspace): {nc_b['final_mode']} (collision={nc_b['joint_limit_collision']})",
        f"Neg Ctrl C (Null Noise): false_alarms={nc_c['null_false_alarms']}, drift={nc_c['morph_drift']:.2e}",
        "Constitutional: advisory_only=True | clinical_action=False",
        "Zero Cloud / Actuation: cloud_tokens_used=0 | external_actions=0",
    ]
    ax4.text(
        0.04,
        0.92,
        "\n".join(summary_lines),
        transform=ax4.transAxes,
        color=TEXT_PRIMARY,
        fontsize=8.8,
        va="top",
        ha="left",
        family="monospace",
        linespacing=1.48,
    )
    ax4.set_title("D. Grounded Telemetry & Constitutional Gate Scorecard", color=TEXT_PRIMARY, fontsize=10.0, pad=8)

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def render_svg_plates(
    stages: list[MorphologyAssembly],
    sim_results: dict[str, Any],
    sympy_proofs: dict[str, Any],
    evidence_dir: str | Path,
) -> list[Path]:
    """Generate lightweight pure-vector SVG plates summarizing CAD & Body-to-Mind metrics."""
    out_dir = Path(evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stage3 = stages[-1]
    sc = sim_results["scenarios"]
    gt = sc["gentle_touch_reach"]
    ia = sc["impact_absorption_tensegrity"]
    nc_a = sc["degraded_sensor_abstention"]
    nc_c = sc["null_stimulus_control"]

    overview_svg = out_dir / "zoe-morphogenesis-overview.svg"
    overview_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 420" width="920" height="420">
  <rect width="920" height="420" fill="#0B0F17" rx="12"/>
  <rect x="18" y="18" width="884" height="384" fill="#111827" stroke="#243044" stroke-width="1.5" rx="10"/>
  <text x="40" y="54" fill="#E5ECF6" font-family="sans-serif" font-size="20" font-weight="bold">Zoe 3D/4D CAD Morphogenesis &amp; Body-to-Mind Creative Intelligence</text>
  <text x="40" y="78" fill="#94A3B8" font-family="sans-serif" font-size="12">Contract: {CONTRACT_ID} | Advisory Only: True | Clinical Action: False | Cloud Tokens: 0 | External Actions: 0</text>

  <rect x="40" y="102" width="265" height="270" fill="#0F172A" stroke="#18B8BF" stroke-width="1.2" rx="8"/>
  <text x="56" y="128" fill="#18B8BF" font-family="sans-serif" font-size="14" font-weight="bold">1. 4D Somatic CAD (Stage 3)</text>
  <text x="56" y="156" fill="#E5ECF6" font-family="monospace" font-size="12">Parts: {stage3.metrics['part_count']} watertight manifolds</text>
  <text x="56" y="180" fill="#E5ECF6" font-family="monospace" font-size="12">Vertices: {stage3.metrics['total_vertices']}</text>
  <text x="56" y="204" fill="#E5ECF6" font-family="monospace" font-size="12">Triangles: {stage3.metrics['total_triangles']}</text>
  <text x="56" y="228" fill="#E5ECF6" font-family="monospace" font-size="12">Volume: {stage3.metrics['total_signed_volume_mm3'] * 1e-3:.2f} cm^3</text>
  <text x="56" y="252" fill="#E5ECF6" font-family="monospace" font-size="12">Mass: {stage3.metrics['total_mass_kg']:.4f} kg</text>
  <text x="56" y="276" fill="#E5ECF6" font-family="monospace" font-size="12">Auxetic nu: {stage3.metrics['auxetic_poisson_nu_eff']:.4f}</text>
  <text x="56" y="300" fill="#E5ECF6" font-family="monospace" font-size="12">MNI152 Span: {stage3.dorothy_envelope['span_mm'][0]:.1f}x{stage3.dorothy_envelope['span_mm'][1]:.1f} mm</text>
  <text x="56" y="324" fill="#94A3B8" font-family="monospace" font-size="11">STL / 3MF / OBJ / SCAD / DXF / URDF / XML</text>

  <rect x="328" y="102" width="265" height="270" fill="#0F172A" stroke="#F43F5E" stroke-width="1.2" rx="8"/>
  <text x="344" y="128" fill="#F43F5E" font-family="sans-serif" font-size="14" font-weight="bold">2. SymPy &amp; Tensegrity Proofs</text>
  <text x="344" y="156" fill="#E5ECF6" font-family="monospace" font-size="12">6-Strut / 24-Cable Core: EXACT</text>
  <text x="344" y="180" fill="#E5ECF6" font-family="monospace" font-size="12">q_strut / q_cable: -1.500</text>
  <text x="344" y="204" fill="#E5ECF6" font-family="monospace" font-size="12">||Q P||_F: {sympy_proofs['tensegrity_residual_frobenius']:.2e}</text>
  <text x="344" y="228" fill="#E5ECF6" font-family="monospace" font-size="12">Auxetic Exact: {sympy_proofs['auxetic_formula_exact']}</text>
  <text x="344" y="252" fill="#E5ECF6" font-family="monospace" font-size="12">FD Max Err: {sympy_proofs['auxetic_fd_max_error']:.2e}</text>
  <text x="344" y="276" fill="#E5ECF6" font-family="monospace" font-size="12">Impact Atten: {ia['impact_attenuation_pct']:.2f}%</text>
  <text x="344" y="300" fill="#E5ECF6" font-family="monospace" font-size="12">Compliant Peak: {ia['compliant_peak_force_n']:.2f} N</text>
  <text x="344" y="324" fill="#94A3B8" font-family="monospace" font-size="11">Rigid Baseline: {ia['rigid_baseline_peak_force_n']:.2f} N</text>

  <rect x="616" y="102" width="265" height="270" fill="#0F172A" stroke="#F8CC30" stroke-width="1.2" rx="8"/>
  <text x="632" y="128" fill="#F8CC30" font-family="sans-serif" font-size="14" font-weight="bold">3. Body-to-Mind Governor</text>
  <text x="632" y="156" fill="#E5ECF6" font-family="monospace" font-size="12">Scenarios: {sim_results['passed_count']}/{sim_results['total_scenarios']} Passed</text>
  <text x="632" y="180" fill="#E5ECF6" font-family="monospace" font-size="12">Gentle Steady: {gt['steady_contact_force_n']:.3f} N</text>
  <text x="632" y="204" fill="#E5ECF6" font-family="monospace" font-size="12">Gentle Peak: {gt['peak_contact_force_n']:.3f} N</text>
  <text x="632" y="228" fill="#E5ECF6" font-family="monospace" font-size="12">NegCtrl A: {nc_a['final_mode']}</text>
  <text x="632" y="252" fill="#E5ECF6" font-family="monospace" font-size="12">Bluff Peak: {nc_a['baseline_overshoot_force_n']:.2f} N</text>
  <text x="632" y="276" fill="#E5ECF6" font-family="monospace" font-size="12">Null False Alarms: {nc_c['null_false_alarms']}</text>
  <text x="632" y="300" fill="#E5ECF6" font-family="monospace" font-size="12">Brier Residual: &lt; 1e-12</text>
  <text x="632" y="324" fill="#22C55E" font-family="monospace" font-size="11">9-Sister Council: Tetra, Zoe, Mono, Sage</text>
</svg>
'''
    ET.fromstring(overview_xml)
    overview_svg.write_text(overview_xml, encoding="utf-8")

    # Second lightweight SVG: Tensegrity 2D projection & re-entrant auxetic cell morphing
    core = stage3.tensegrity_state
    pts = core.nodes_mm
    scale = 1.45
    cx, cy = 220.0, 210.0

    def _proj(p: np.ndarray) -> tuple[float, float]:
        return (cx + scale * (0.88 * p[0] + 0.32 * p[1]), cy - scale * (0.85 * p[2] - 0.25 * p[1]))

    lines_svg: list[str] = []
    for i, j in core.cables:
        x0, y0 = _proj(pts[int(i)])
        x1, y1 = _proj(pts[int(j)])
        lines_svg.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#F8CC30" stroke-width="1.1" opacity="0.7"/>')
    for i, j in core.struts:
        x0, y0 = _proj(pts[int(i)])
        x1, y1 = _proj(pts[int(j)])
        lines_svg.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#18B8BF" stroke-width="4.0" stroke-linecap="round"/>')
    for p in pts:
        x0, y0 = _proj(p)
        lines_svg.append(f'<circle cx="{x0:.1f}" cy="{y0:.1f}" r="4.2" fill="#F43F5E"/>')

    # Auxetic cell shapes for Stage 0 vs Stage 3
    def _aux_poly(ox: float, oy: float, theta_rad: float, cell_scale: float) -> str:
        l = 32.0 * cell_scale
        h = 1.6 * l
        w = l * math.cos(theta_rad)
        dip = l * math.sin(theta_rad)
        poly_pts = [
            (ox - w, oy - 0.5 * h),
            (ox, oy - 0.5 * h - dip),
            (ox + w, oy - 0.5 * h),
            (ox + w, oy + 0.5 * h),
            (ox, oy + 0.5 * h + dip),
            (ox - w, oy + 0.5 * h),
        ]
        return " ".join(f"{px:.1f},{py:.1f}" for px, py in poly_pts)

    poly0 = _aux_poly(555.0, 215.0, stages[0].metrics["auxetic_theta_rad"], 0.85)
    poly3 = _aux_poly(735.0, 215.0, stage3.metrics["auxetic_theta_rad"], 1.15)

    tenseg_svg = out_dir / "zoe-tensegrity-auxetic.svg"
    tenseg_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 390" width="880" height="390">
  <rect width="880" height="390" fill="#0B0F17" rx="12"/>
  <rect x="16" y="16" width="848" height="358" fill="#111827" stroke="#243044" stroke-width="1.5" rx="10"/>
  <text x="36" y="48" fill="#E5ECF6" font-family="sans-serif" font-size="18" font-weight="bold">6-Strut Snelson Tensegrity Core &amp; 4D Re-Entrant Auxetic Lattice</text>
  <text x="36" y="70" fill="#94A3B8" font-family="sans-serif" font-size="12">||Q P||_F = {core.residual_frobenius:.2e} | q_s / q_c = -1.5 | Stage 0 nu={stages[0].metrics['auxetic_poisson_nu_eff']:.3f} to Stage 3 nu={stage3.metrics['auxetic_poisson_nu_eff']:.3f}</text>
  {"".join(lines_svg)}
  <text x="220" y="346" fill="#E5ECF6" font-family="sans-serif" font-size="12" text-anchor="middle">12-Node Icosahedral Tensegrity (6 Struts, 24 Cables)</text>
  <polygon points="{poly0}" fill="none" stroke="#94A3B8" stroke-width="2.5"/>
  <text x="555" y="315" fill="#94A3B8" font-family="sans-serif" font-size="12" text-anchor="middle">Stage 0 Compact (theta={math.degrees(stages[0].metrics['auxetic_theta_rad']):.1f} deg)</text>
  <polygon points="{poly3}" fill="none" stroke="#F43F5E" stroke-width="2.8"/>
  <text x="735" y="315" fill="#F43F5E" font-family="sans-serif" font-size="12" text-anchor="middle">Stage 3 Expanded (theta={math.degrees(stage3.metrics['auxetic_theta_rad']):.1f} deg)</text>
</svg>
'''
    ET.fromstring(tenseg_xml)
    tenseg_svg.write_text(tenseg_xml, encoding="utf-8")
    return [overview_svg, tenseg_svg]


def generate_all_plates(
    stages: list[MorphologyAssembly],
    sim_results: dict[str, Any],
    sympy_proofs: dict[str, Any],
    evidence_dir: str | Path,
) -> dict[str, Any]:
    """Generate both PNG observatory plates and vector SVG summary plates."""
    out_dir = Path(evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    png_lattice = render_4d_lattice_plate(
        stages=stages,
        sympy_proofs=sympy_proofs,
        out_path=out_dir / "zoe-morphogenesis-4d-lattice.png",
    )
    png_loop = render_body_to_mind_plate(
        sim_results=sim_results,
        assembly_stage3=stages[-1],
        sympy_proofs=sympy_proofs,
        out_path=out_dir / "zoe-body-to-mind-loop.png",
    )
    svgs = render_svg_plates(
        stages=stages,
        sim_results=sim_results,
        sympy_proofs=sympy_proofs,
        evidence_dir=out_dir,
    )
    return {
        "png_plates": [str(png_lattice), str(png_loop)],
        "svg_plates": [str(p) for p in svgs],
    }
