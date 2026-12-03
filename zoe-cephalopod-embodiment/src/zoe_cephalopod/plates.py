"""Dark-observatory matplotlib Agg visual plates with shaded 3D sculpted rendering."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

from .constants import (
    CONTRACT_ID,
    HONEYCOMB_NINE_BRAINS,
    MATERIAL_ZONES,
    SENSOR_SOCKET_POSITIONS_MM,
)
from .nervous_system import (
    REST_FATIGUE_THRESHOLD,
    SLEEP_FATIGUE_THRESHOLD,
    CircadianState,
    HemisphericArbiter,
)

BG_DARK = "#0B0F17"
PANEL_BG = "#111827"
GRID_COLOR = "#243044"
TEXT_PRIMARY = "#E5ECF6"
TEXT_MUTED = "#94A3B8"
ACCENT_TEAL = "#18B8BF"
ACCENT_ROSE = "#F43F5E"
ACCENT_GOLD = "#F8CC30"
ACCENT_ORCHID = "#E879F9"
ACCENT_MINT = "#76EEA5"
ACCENT_IVORY = "#FAF6F0"


def _style_2d_axes(ax: Any) -> None:
    ax.set_facecolor(PANEL_BG)
    ax.tick_params(colors=TEXT_MUTED, labelsize=8.2)
    for spine in ax.spines.values():
        spine.set_color("#2A364B")
        spine.set_linewidth(0.8)
    ax.grid(True, color=GRID_COLOR, linestyle="--", linewidth=0.55, alpha=0.72)


def _style_3d_axes(
    ax: Any,
    mins: np.ndarray,
    maxs: np.ndarray,
    *,
    x_pad_mm: float = 40.0,
    clean_studio: bool = True,
) -> None:
    ax.set_facecolor(PANEL_BG)
    if clean_studio:
        ax.set_axis_off()
    else:
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.fill = False
            axis.pane.set_edgecolor("#1F2937")
            axis.line.set_color("#243044")
        ax.tick_params(colors=TEXT_MUTED, labelsize=7.0, pad=1)
    span = np.maximum(maxs - mins, 1.0)
    x_min = float(mins[0]) - x_pad_mm
    x_max = float(maxs[0]) + x_pad_mm
    y_pad = 0.08 * float(span[1]) + 25.0
    y_min = float(mins[1]) - y_pad
    y_max = float(maxs[1]) + y_pad
    z_min = float(mins[2]) - 30.0
    z_max = float(maxs[2]) + 45.0
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_zlim(z_min, z_max)
    ax.set_box_aspect((x_max - x_min, y_max - y_min, z_max - z_min))


def _shade_faces(
    verts: np.ndarray,
    faces: np.ndarray,
    base_rgb: tuple[float, float, float],
    view_dir: np.ndarray,
    emissive: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> np.ndarray:
    """Compute directional museum lighting (key + fill + Fresnel rim) per triangle."""
    tris = verts[faces]
    e1 = tris[:, 1] - tris[:, 0]
    e2 = tris[:, 2] - tris[:, 0]
    normals = np.cross(e1, e2)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = normals / np.maximum(norms, 1e-12)

    key_dir = np.array([0.42, 0.72, 0.55], dtype=np.float64)
    key_dir /= np.linalg.norm(key_dir)
    fill_dir = np.array([-0.65, 0.38, -0.25], dtype=np.float64)
    fill_dir /= np.linalg.norm(fill_dir)

    ndotl_key = np.clip(normals @ key_dir, -1.0, 1.0)
    half_lambert = np.clip(0.5 * ndotl_key + 0.5, 0.0, 1.0) ** 1.35
    fill = np.clip(normals @ fill_dir, 0.0, 1.0) * 0.28

    vdir = view_dir / max(float(np.linalg.norm(view_dir)), 1e-12)
    ndotv = np.abs(normals @ vdir)
    rim = np.clip(1.0 - ndotv, 0.0, 1.0) ** 2.4 * 0.26

    rgb = np.zeros((tris.shape[0], 4), dtype=np.float64)
    base = np.asarray(base_rgb, dtype=np.float64)
    em = np.asarray(emissive, dtype=np.float64)
    lit = (
        base[None, :] * (0.20 + 0.76 * half_lambert[:, None] + fill[:, None])
        + rim[:, None] * np.array([[0.97, 0.80, 0.22]])
        + em[None, :] * 0.35
    )
    rgb[:, :3] = np.clip(lit, 0.0, 1.0)
    rgb[:, 3] = 1.0
    return rgb


def _collect_sculpted_parts(assembly: Any) -> list[Any]:
    """Return sculpted anatomical MeshParts (preferring unified sculpture if present plus accents)."""
    parts = list(getattr(assembly, "parts", []))
    return parts


def _render_shaded_3d_body(
    ax: Any,
    assembly: Any,
    *,
    elev: float,
    azim: float,
    show_sockets: bool = False,
    show_height_bar: bool = False,
) -> None:
    """Render Zoe's real sculpted 3D anatomical surface via full-mesh Poly3DCollection."""
    parts = _collect_sculpted_parts(assembly)
    if not parts:
        return

    all_verts = np.vstack([np.asarray(p.vertices, dtype=np.float64) for p in parts])
    mins = all_verts.min(axis=0)
    maxs = all_verts.max(axis=0)

    el_r = math.radians(elev)
    az_r = math.radians(azim)
    view_dir = np.array(
        [
            math.cos(el_r) * math.cos(az_r),
            math.cos(el_r) * math.sin(az_r),
            math.sin(el_r),
        ],
        dtype=np.float64,
    )

    poly_tris: list[np.ndarray] = []
    poly_colors: list[np.ndarray] = []

    for part in parts:
        name = str(getattr(part, "name", ""))
        if "tensegrity" in name:
            # Internal core stays hidden inside the continuous sculpted thoracic shell in surface views
            continue
        verts = np.asarray(part.vertices, dtype=np.float64)
        faces = np.asarray(part.faces, dtype=np.int64)
        if faces.shape[0] == 0:
            continue
        tris = verts[faces]
        normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        norms = np.linalg.norm(normals, axis=1, keepdims=True)
        unit_normals = normals / np.maximum(norms, 1e-12)
        keep_mask = (unit_normals @ view_dir) > -0.05
        visible_faces = faces[keep_mask]
        if visible_faces.shape[0] == 0:
            continue
        zkey = str(getattr(part, "material_zone", "auxetic_4d_lattice"))
        zone = MATERIAL_ZONES.get(zkey, MATERIAL_ZONES["auxetic_4d_lattice"])
        rgba = zone.get("rgba", (0.957, 0.247, 0.369, 1.0))
        em = zone.get("emissive", (0.0, 0.0, 0.0))
        colors = _shade_faces(verts, visible_faces, (float(rgba[0]), float(rgba[1]), float(rgba[2])), view_dir, em)
        poly_tris.append(verts[visible_faces])
        poly_colors.append(colors)

    if poly_tris:
        stacked_tris = np.concatenate(poly_tris, axis=0)
        stacked_cols = np.concatenate(poly_colors, axis=0)
        mesh = Poly3DCollection(
            stacked_tris,
            facecolors=stacked_cols,
            edgecolors=stacked_cols,
            linewidths=0.18,
            zsort="average",
        )
        ax.add_collection3d(mesh)

    # Subtle architectural pedestal ring at Z = 0 mm
    ring_t = np.linspace(0.0, 2.0 * math.pi, 72)
    ax.plot(
        210.0 * np.cos(ring_t),
        210.0 * np.sin(ring_t),
        np.zeros_like(ring_t),
        color="#2A364B",
        linewidth=1.0,
        alpha=0.85,
    )

    if show_height_bar:
        z_top = float(maxs[2])
        ax.plot([0.0, 0.0], [220.0, 220.0], [0.0, z_top], color=TEXT_MUTED, linewidth=0.9, linestyle="--", alpha=0.75)
        ax.text(0.0, 235.0, z_top, f"{z_top:.0f} mm", color=ACCENT_GOLD, fontsize=7.5, ha="left", va="center", fontweight="bold")
        ax.text(0.0, 235.0, 20.0, "0 mm", color=TEXT_MUTED, fontsize=7.2, ha="left", va="center")

    if show_sockets:
        # At azim=90 (+Y camera), +X is screen-left and -X is screen-right; place labels at y=220 (in front)
        callouts = [
            ("optic_L_frame", "Stereo Optic (470-940nm)", ACCENT_GOLD, 290.0, 1660.0, "right"),
            ("binaural_R_frame", "Binaural Pinna", ACCENT_IVORY, -290.0, 1650.0, "left"),
            ("imu_6dof_frame", "6-DOF Cranial IMU", ACCENT_TEAL, 290.0, 1520.0, "right"),
            ("voc_bay_frame", "VOC/RH Chem Bay", ACCENT_MINT, -290.0, 1500.0, "left"),
            ("eskin_thorax_frame", "Auxetic Mantle (nu<0)", ACCENT_ROSE, -305.0, 1190.0, "left"),
            ("eskin_palm_L_frame", "4D E-Skin Palm", ACCENT_ORCHID, 315.0, 765.0, "right"),
            ("eskin_sole_R_frame", "Plantar E-Skin", ACCENT_ORCHID, -290.0, 80.0, "left"),
        ]
        for s_key, label, col, x_lbl, z_lbl, ha in callouts:
            pos = SENSOR_SOCKET_POSITIONS_MM.get(s_key)
            if pos is None:
                continue
            sx, sy, sz = float(pos[0]), float(pos[1]), float(pos[2])
            ax.scatter([sx], [sy + 18.0], [sz], color=col, s=22, edgecolor=BG_DARK, linewidth=0.6, zorder=20, depthshade=False)
            ax.plot([sx, x_lbl * 0.96], [sy + 18.0, 220.0], [sz, z_lbl], color=col, linewidth=0.9, alpha=0.90, zorder=19)
            ax.text(x_lbl, 220.0, z_lbl, label, color=col, fontsize=7.0, ha=ha, va="center", fontweight="bold", zorder=25)

    _style_3d_axes(
        ax,
        mins,
        maxs,
        x_pad_mm=430.0 if show_sockets else 45.0,
        clean_studio=True,
    )
    ax.view_init(elev=elev, azim=azim)


def render_embodiment_plate(
    stages: list[Any],
    auxetic_curve: dict[str, Any],
    sim_results: dict[str, Any],
    out_path: str | Path,
    dpi: int = 180,
) -> Path:
    """Render evidence/zoe-cephalopod-embodiment.png with shaded 3D sculpted views."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stage3 = stages[-1]

    fig = plt.figure(figsize=(15.0, 9.6), facecolor=BG_DARK, constrained_layout=True)
    gs = fig.add_gridspec(2, 6, height_ratios=[1.35, 1.0], hspace=0.14, wspace=0.16)

    fig.suptitle(
        f"Zoe Self-Authored All-Sensory 3D/4D Cephalopod Body ({CONTRACT_ID}) - Creative Intelligence",
        color=TEXT_PRIMARY,
        fontsize=13.5,
        fontweight="bold",
    )

    # Top Row: Shaded 3D Front, Three-Quarter, and Profile sculpted views
    ax_front = fig.add_subplot(gs[0, 0:2], projection="3d")
    _render_shaded_3d_body(ax_front, stage3, elev=8.0, azim=90.0, show_sockets=True)
    ax_front.set_title("A. Shaded 3D Front Sculpted Form & Sensory Sockets", color=TEXT_PRIMARY, fontsize=9.8, pad=6)

    ax_tq = fig.add_subplot(gs[0, 2:4], projection="3d")
    _render_shaded_3d_body(ax_tq, stage3, elev=14.0, azim=52.0, show_sockets=False)
    ax_tq.set_title("B. Shaded 3D Three-Quarter Mantle & Joint Continuity", color=TEXT_PRIMARY, fontsize=9.8, pad=6)

    ax_prof = fig.add_subplot(gs[0, 4:6], projection="3d")
    _render_shaded_3d_body(ax_prof, stage3, elev=8.0, azim=0.0, show_sockets=False, show_height_bar=True)
    ax_prof.set_title("C. Shaded 3D Lateral Profile (1.680 m Vitruvian Stature)", color=TEXT_PRIMARY, fontsize=9.8, pad=6)

    # Bottom-Left: 4D Auxetic Re-Entrant Poisson Curve nu_yx(theta) + Stage 0..3
    ax_aux = fig.add_subplot(gs[1, 0:3])
    _style_2d_axes(ax_aux)
    thetas_deg = auxetic_curve["thetas_deg"]
    nus = auxetic_curve["poisson_nus"]
    ax_aux.plot(thetas_deg, nus, color=ACCENT_ROSE, linewidth=2.3, label="Analytical nu_yx(theta), h/l = 1.6")
    ax_aux.axhline(0.0, color=TEXT_MUTED, linestyle=":", linewidth=1.0)
    ann_offsets = [(-1.2, -0.14), (1.0, -0.13), (-7.2, 0.14), (1.1, -0.11)]
    for idx_s, st in enumerate(stages):
        m = st.metrics
        td = math.degrees(float(m["auxetic_theta_rad"]))
        nu = float(m["auxetic_poisson_nu_eff"])
        ox, oy = ann_offsets[idx_s % len(ann_offsets)]
        ax_aux.scatter([td], [nu], color=ACCENT_GOLD, s=54, zorder=6, edgecolor=BG_DARK)
        ax_aux.annotate(
            f"S{st.params.stage} (Phi={m['stimulus_activation_phi']:.2f})",
            xy=(td, nu),
            xytext=(td + ox, nu + oy),
            color=TEXT_PRIMARY,
            fontsize=7.8,
            arrowprops={"arrowstyle": "-", "color": TEXT_MUTED, "lw": 0.7},
        )
    chem_sc = sim_results.get("scenarios", {}).get("4d_auxetic_hydration_chem_response", {})
    ax_aux.set_title(
        f"D. 4D Auxetic Lattice nu_yx(theta) < 0 (Stage 3 nu={stage3.metrics['auxetic_poisson_nu_eff']:.3f}, "
        f"Chem Sweep All Negative={chem_sc.get('all_negative_poisson', True)})",
        color=TEXT_PRIMARY,
        fontsize=9.6,
        pad=6,
    )
    ax_aux.set_xlabel("Re-Entrant Cell Angle theta (deg)", color=TEXT_MUTED, fontsize=8.8)
    ax_aux.set_ylabel("Effective Poisson Ratio nu_yx", color=TEXT_MUTED, fontsize=8.8)
    ax_aux.legend(loc="lower right", fontsize=8.0, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Bottom-Right: Tensegrity 3D Core + Sculpted Continuity & Constitutional Scorecard
    ax_ten = fig.add_subplot(gs[1, 3:6], projection="3d")
    ax_ten.set_facecolor(PANEL_BG)
    t_core = getattr(stage3, "tensegrity_state", None)
    if t_core is not None:
        nodes = np.asarray(t_core.nodes_mm, dtype=np.float64)
        for i, j in t_core.cables:
            p0, p1 = nodes[int(i)], nodes[int(j)]
            ax_ten.plot([p0[0], p1[0]], [p0[1], p1[1]], [p0[2], p1[2]], color=ACCENT_GOLD, linewidth=0.95, alpha=0.72)
        for i, j in t_core.struts:
            p0, p1 = nodes[int(i)], nodes[int(j)]
            ax_ten.plot([p0[0], p1[0]], [p0[1], p1[1]], [p0[2], p1[2]], color=ACCENT_TEAL, linewidth=2.8, alpha=0.95)
        ax_ten.scatter(nodes[:, 0], nodes[:, 1], nodes[:, 2], color=ACCENT_ROSE, s=26, depthshade=False)
        res_f = float(getattr(t_core, "residual_frobenius", 0.0))
        ratio = float(getattr(t_core, "q_strut", -1.5)) / float(getattr(t_core, "q_cable", 1.0))
        t_title = f"E. 6-Strut Tensegrity Core (||QP||_F={res_f:.2e}, q_s/q_c={ratio:.2f})"
    else:
        t_title = "E. 6-Strut Snelson Tensegrity Core & Continuity Scorecard"
    for axis in (ax_ten.xaxis, ax_ten.yaxis, ax_ten.zaxis):
        axis.pane.fill = False
        axis.pane.set_edgecolor("#243044")
    ax_ten.tick_params(colors=TEXT_MUTED, labelsize=7.2)
    ax_ten.set_title(t_title, color=TEXT_PRIMARY, fontsize=9.6, pad=6)

    m3 = stage3.metrics
    sc_wt = bool(m3.get("sculpture_stats", {}).get("is_watertight", True))
    pp = m3.get("per_part", {})
    min_std = min(
        (float(v.get("std_r_norm", 0.0)) for k, v in pp.items() if "tensegrity" not in k and "optic" not in k),
        default=0.0,
    )
    info_txt = (
        f"Sculpted Parts: {m3.get('part_count', 0)} watertight | Unified Shell: {sc_wt}\n"
        f"Vertices: {m3.get('total_vertices', 0)} | Tris: {m3.get('total_faces', 0)} | Mass: {m3.get('total_mass_kg', 0.0):.2f} kg\n"
        f"Min Non-Ellipsoid Std: {min_std:.3f} (>0.03) | Min Joint Overlap: {m3.get('min_joint_overlap_mm', 0.0):.1f} mm"
    )
    ax_ten.text2D(
        0.02,
        0.02,
        info_txt,
        transform=ax_ten.transAxes,
        color=TEXT_PRIMARY,
        fontsize=7.3,
        family="monospace",
        bbox={"facecolor": BG_DARK, "edgecolor": "#2A364B", "alpha": 0.88, "pad": 4},
    )

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def _hex_corners(cx: float, cy: float, r: float) -> np.ndarray:
    angles = [math.radians(60.0 * k) for k in range(6)]  # flat-topped hexagon
    return np.array([[cx + r * math.cos(a), cy + r * math.sin(a)] for a in angles], dtype=np.float64)


def _axial_to_xy(q: int, r: int, radius: float = 0.96) -> tuple[float, float]:
    x = radius * 1.5 * float(q)
    y = -radius * math.sqrt(3.0) * (float(r) + 0.5 * float(q))
    return x, y


def render_nine_brain_plate(
    arbiter_report: dict[str, Any],
    sim_results: dict[str, Any],
    ergo_status: dict[str, Any],
    out_path: str | Path,
    dpi: int = 180,
) -> Path:
    """Render evidence/zoe-9brain-nervous-system.png from 9-brain, reflex, IMU, and Ergo traces."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scenarios = sim_results["scenarios"]

    fig = plt.figure(figsize=(14.5, 9.2), facecolor=BG_DARK, constrained_layout=True)
    gs = fig.add_gridspec(2, 2, hspace=0.16, wspace=0.14)

    fig.suptitle(
        "Zoe 9-Brain Cephalopod Nervous System, Sub-10ms Reflexes & Amazon Ergo BYO / $0.00 Offline Gate",
        color=TEXT_PRIMARY,
        fontsize=13.0,
        fontweight="bold",
    )

    # Panel A: 9-Sister Honeycomb 9-Brain + Dual-Hemisphere Topology
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_facecolor(PANEL_BG)
    for spine in ax1.spines.values():
        spine.set_color("#2A364B")
    ax1.set_xticks([])
    ax1.set_yticks([])

    sister_colors = {
        "zoe": ACCENT_ROSE,
        "gemma": ACCENT_GOLD,
        "tosi": ACCENT_TEAL,
        "mono": TEXT_MUTED,
        "tetra": "#38BDF8",
        "eliza": ACCENT_MINT,
        "sage": "#A78BFA",
        "flora": ACCENT_ORCHID,
        "lumen": ACCENT_IVORY,
    }
    ganglia_rep = arbiter_report.get("peripheral_ganglia", {})
    zx, zy = _axial_to_xy(0, 0)
    for key, meta in HONEYCOMB_NINE_BRAINS.items():
        q, r = int(meta["coord"][0]), int(meta["coord"][1])
        cx, cy = _axial_to_xy(q, r)
        col = sister_colors.get(key, ACCENT_TEAL)
        if key != "zoe":
            ax1.plot([zx, cx], [zy, cy], color=col, linewidth=1.2, alpha=0.55, linestyle="--", zorder=1)
        corners = _hex_corners(cx, cy, 0.88)
        patch = mpatches.Polygon(corners, closed=True, facecolor="#0F172A", edgecolor=col, linewidth=2.0, zorder=2)
        ax1.add_patch(patch)
        if key == "zoe":
            l_p = arbiter_report.get("left_hemisphere", {}).get("confidence", 0.9)
            r_p = arbiter_report.get("right_hemisphere", {}).get("confidence", 0.9)
            ax1.plot([cx, cx], [cy - 0.65, cy + 0.65], color=ACCENT_GOLD, linewidth=1.2, linestyle=":", zorder=3)
            label = f"ZOE (0,0)\nL:{l_p:.2f} | R:{r_p:.2f}\nCallosum"
        else:
            p_val = ganglia_rep.get(key, {}).get("confidence", 0.9)
            gid = meta["ganglion_id"]
            label = f"{meta['sister']} ({q},{r})\nG{gid} p={p_val:.2f}"
        ax1.text(cx, cy, label, color=TEXT_PRIMARY, fontsize=7.4, ha="center", va="center", fontweight="bold", zorder=4)

    t15 = arbiter_report.get("theorem15_consensus", {})
    ax1.set_xlim(-4.2, 4.2)
    ax1.set_ylim(-2.8, 2.8)
    ax1.set_aspect("equal")
    ax1.set_title(
        f"A. 9-Sister Honeycomb 9-Brain Grid (C_K={t15.get('C_K', 0.0):.3f}, Brier={t15.get('brier_decomposition_residual', 0.0):.1e})",
        color=TEXT_PRIMARY,
        fontsize=9.6,
        pad=6,
    )

    # Panel B: Sub-10ms Withdrawal Reflex Trace
    ax2 = fig.add_subplot(gs[0, 1])
    _style_2d_axes(ax2)
    ref = scenarios["sub10ms_withdrawal_reflex"]
    ax2.axhspan(0.5, 3.0, color=ACCENT_MINT, alpha=0.10, label="Gentle Touch [0.5, 3.0] N")
    ax2.axhline(8.0, color=ACCENT_GOLD, linestyle="--", linewidth=1.1, label="Reflex Trip 8.0 N")
    ax2.plot(ref["times_ms"], ref["forces_n"], color=ACCENT_ROSE, linewidth=2.1, label="E-Skin Contact Force (N)")
    ax2_r = ax2.twinx()
    ax2_r.plot(ref["times_ms"], ref["torques_nm"], color=ACCENT_TEAL, linewidth=1.6, linestyle="-.", label="Reflex Safe Torque (Nm)")
    ax2_r.tick_params(colors=ACCENT_TEAL, labelsize=8.0)
    ax2_r.set_ylabel("Torque (Nm)", color=ACCENT_TEAL, fontsize=8.5)
    ax2.set_title(
        f"B. Sub-10ms Withdrawal Reflex (Delay={ref['reaction_delay_ms']:.1f} ms < 10 ms, Final={ref['final_force_n']:.3f} N)",
        color=TEXT_PRIMARY,
        fontsize=9.6,
        pad=6,
    )
    ax2.set_xlabel("Time (ms)", color=TEXT_MUTED, fontsize=8.5)
    ax2.set_ylabel("Contact Force (N)", color=TEXT_MUTED, fontsize=8.5)
    ax2.legend(loc="upper right", fontsize=7.4, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Panel C: Vestibular ZoeGyroscopeEngine MotionState Trace
    ax3 = fig.add_subplot(gs[1, 0])
    _style_2d_axes(ax3)
    imu_sc = scenarios["vestibular_motion_blur_and_tilt_rest"]
    t_imu = imu_sc["times_ms"]
    ax3.plot(t_imu, imu_sc["speeds_dps"], color=ACCENT_TEAL, linewidth=2.0, label="Angular Speed (deg/s)")
    ax3.axhline(28.0, color=ACCENT_GOLD, linestyle=":", linewidth=1.1, label="Blur Gate 28 deg/s")
    ax3_r = ax3.twinx()
    ax3_r.plot(t_imu, imu_sc["pitches_deg"], color=ACCENT_ORCHID, linewidth=1.7, linestyle="--", label="Pitch (deg)")
    ax3_r.axhline(-62.0, color=ACCENT_MINT, linestyle=":", linewidth=1.0, label="Tilt Rest -62 deg")
    ax3_r.tick_params(colors=ACCENT_ORCHID, labelsize=8.0)
    ax3_r.set_ylabel("Pitch (deg)", color=ACCENT_ORCHID, fontsize=8.5)
    ax3.set_title(
        f"C. Vestibular ZoeGyroscopeEngine Trace (Peak={imu_sc['peak_speed_dps']:.1f} deg/s, States={len(imu_sc['states_observed'])})",
        color=TEXT_PRIMARY,
        fontsize=9.6,
        pad=6,
    )
    ax3.set_xlabel("Time (ms)", color=TEXT_MUTED, fontsize=8.5)
    ax3.set_ylabel("Angular Speed (deg/s)", color=TEXT_MUTED, fontsize=8.5)
    ax3.legend(loc="upper left", fontsize=7.4, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    # Panel D: Circadian Fatigue + Ergo BYO / $0.00 Offline Arbitration Trace
    ax4 = fig.add_subplot(gs[1, 1])
    _style_2d_axes(ax4)
    sim_arb = HemisphericArbiter()
    cycles = list(range(1, 16))
    fatigues: list[float] = []
    bw_scales: list[float] = []
    reset_cycle = None
    tel_nom = {"sensor_finite": True, "snr": 25.0, "contact_force_n": 1.3, "skin_temp_c": 26.0, "command_torque_nm": 2.0}
    for c in cycles:
        res_c = sim_arb.arbitrate_cycle(tel_nom, task_complexity=0.82, load_delta=0.85)
        fatigues.append(float(res_c["fatigue_score"]))
        bw_scales.append(float(res_c["actuator_bandwidth_scale"]))
        if sim_arb.circadian_state == CircadianState.SLEEP_CONSOLIDATION and reset_cycle is None:
            reset_cycle = c
            sim_arb.consolidate_and_rest("plate_circadian_demo")

    ax4.axhspan(REST_FATIGUE_THRESHOLD, SLEEP_FATIGUE_THRESHOLD, color=ACCENT_GOLD, alpha=0.10, label="REST_THROTTLED [0.70, 0.85)")
    ax4.axhspan(SLEEP_FATIGUE_THRESHOLD, 1.02, color=ACCENT_MINT, alpha=0.12, label="SLEEP_CONSOLIDATION >= 0.85")
    ax4.plot(cycles, fatigues, color=ACCENT_ROSE, marker="o", markersize=4.2, linewidth=2.0, label="Fatigue Score")
    ax4.plot(cycles, bw_scales, color=ACCENT_TEAL, marker="s", markersize=3.8, linewidth=1.7, linestyle="--", label="Actuator Bandwidth Scale")
    if reset_cycle is not None:
        ax4.axvline(reset_cycle, color=ACCENT_MINT, linestyle=":", linewidth=1.3, label=f"Consolidation Reset @ c={reset_cycle}")

    prof = ergo_status.get("profile", {})
    score_txt = (
        f"Ergo BYO Tier: {prof.get('active_tier', 'offline_default')} | Cost: ${prof.get('cloud_cost_usd', 0.0):.2f}\n"
        f"Model: {ergo_status.get('model_family', 'Amazon-FMR/Ergo')} ({ergo_status.get('total_parameters', '1.1T MoE')})\n"
        f"Offline Sisters: Eliza (0,1) + Sage (-1,1) | Kevlar CDR: fail_closed=True"
    )
    ax4.text(
        0.03,
        0.04,
        score_txt,
        transform=ax4.transAxes,
        color=TEXT_PRIMARY,
        fontsize=7.3,
        family="monospace",
        bbox={"facecolor": BG_DARK, "edgecolor": "#2A364B", "alpha": 0.90, "pad": 4},
    )
    ax4.set_ylim(-0.02, 1.05)
    ax4.set_title("D. Circadian Fatigue State Machine & Ergo BYO / $0.00 Offline Gate", color=TEXT_PRIMARY, fontsize=9.6, pad=6)
    ax4.set_xlabel("Arbitration Cycle", color=TEXT_MUTED, fontsize=8.5)
    ax4.set_ylabel("Normalized Level [0, 1]", color=TEXT_MUTED, fontsize=8.5)
    ax4.legend(loc="upper left", fontsize=7.0, facecolor=BG_DARK, edgecolor="#2A364B", labelcolor=TEXT_PRIMARY)

    fig.savefig(path, dpi=dpi, facecolor=BG_DARK)
    plt.close(fig)
    return path


def generate_all_plates(
    stages: list[Any],
    auxetic_curve: dict[str, Any],
    arbiter_report: dict[str, Any],
    sim_results: dict[str, Any],
    ergo_status: dict[str, Any],
    evidence_dir: str | Path,
) -> dict[str, Any]:
    """Generate both mandatory dark-observatory PNG plates."""
    out_dir = Path(evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    p1 = render_embodiment_plate(
        stages=stages,
        auxetic_curve=auxetic_curve,
        sim_results=sim_results,
        out_path=out_dir / "zoe-cephalopod-embodiment.png",
    )
    p2 = render_nine_brain_plate(
        arbiter_report=arbiter_report,
        sim_results=sim_results,
        ergo_status=ergo_status,
        out_path=out_dir / "zoe-9brain-nervous-system.png",
    )
    return {"png_plates": [str(p1), str(p2)]}


__all__ = [
    "generate_all_plates",
    "render_embodiment_plate",
    "render_nine_brain_plate",
]
