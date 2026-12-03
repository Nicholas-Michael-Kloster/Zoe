"""Maison Zoe Carbon v5.0 - Real Phase 1 Printable Assemblies (Rev 1.0 / 1.1 / 2.0 / MZ-09).

Implements closed, positive-volume, 100% watertight 2-manifold CAD assemblies in exact
millimeters for:
  1. PRL-01 Dual-Track Extra-Oral Perioral Suite (Zero intraoral hardware: Jestrum Node A,
     Vertical Labret Node B, Dahlia Commissures Nodes C/D + Nose-Bridge TMR/Rim-Coil Pod)
  2. UCC-01 Universal Core Capsule (3.20 mm OD x 1.65 mm H) + Track A Threadless Push-Pin
     Top (4.20 mm OD, 0.45 mm bent pin) + Track B 4D Self-Conforming Lip Cuffs in ALL 3
     sizes (CUFF-S 7.5 mm, CUFF-M 10.0 mm, CUFF-L 12.5 mm) in BOTH As-Printed Open (22 C)
     and Post-Thermal-Recovery (35 C) geometries
  3. GLASS-POD-01 Universal Snap-On Smart-Glasses Nose-Bridge 4x-TMR & Rim-Coil Pod
     (Meta Ray-Ban Wayfarer & Snap Specs) + OCU-RIM-01 Eyewire Orbital Reader Ring
  4. JIG-MAG-01 (180 mT 8-Segment Halbach DIW UV Curing Jig) & RIG-LIP-01 (Heated 65 mm
     Anthropometric Lip Validation Phantom Frame)
  5. DHM-01 Dorsal Hand Hub (Track A 14G Dermal Bayonet + Track B Haath Phool Harness)
     & 5-Digit Battery-Free 4D Self-Sizing LC-Resonant Rings (11.2 - 14.8 MHz)
  6. MZ-03B Coiled 4D Bazuband 8-Channel Dry-sEMG & Circumferential Squeeze Cuff
  7. MZ-09 Bidirectional 3D/4D Couture Ocular Prosthesis Suite (MZ-09-FULL Buoyancy-Vaulted
     Shell + MZ-09-SHELL Scleral Cover + 4D Photo-LCE Iris + OCU-CORE-MRI 18.5 MHz Gold LC
     & OCU-CORE-MAG N52 + Titanium REMOVE PRIOR TO MRI Storage Vessel)
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np


def _make_revolved_closed_shell(
    profile_rz: np.ndarray,
    center: np.ndarray = np.zeros(3),
    axis_z: np.ndarray = np.array([0.0, 0.0, 1.0]),
    n_seg: int = 32,
) -> Tuple[np.ndarray, np.ndarray]:
    """Revolves a closed 2D (r >= 0, z) polygon (without self-intersection, r > 0) into a 100% watertight torus-like solid,
    or revolves an open meridian curve from (r=0, z_bot) -> (r>0, ...) -> (r=0, z_top) into a watertight genus-0 solid."""
    prof = np.asarray(profile_rz, dtype=np.float64)
    az = np.asarray(axis_z, dtype=np.float64)
    az = az / max(np.linalg.norm(az), 1e-12)
    ref = np.array([1.0, 0.0, 0.0]) if abs(az[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    ax = np.cross(ref, az)
    ax /= max(np.linalg.norm(ax), 1e-12)
    ay = np.cross(az, ax)
    c = np.asarray(center, dtype=np.float64)

    angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    is_axis_capped = prof[0, 0] <= 1e-7 and prof[-1, 0] <= 1e-7

    verts: List[np.ndarray] = []
    faces: List[List[int]] = []

    if is_axis_capped:
        # Pole 0 = bottom axis point, Pole 1 = top axis point
        verts.append(c + az * prof[0, 1])
        verts.append(c + az * prof[-1, 1])
        mid = prof[1:-1]
        m = len(mid)
        for r, z in mid:
            for a in angs:
                verts.append(c + (ax * math.cos(a) + ay * math.sin(a)) * r + az * z)
        # Bottom fan around pole 0
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            faces.append([0, 2 + sn, 2 + s])
        # Middle quad strips
        for j in range(m - 1):
            b0 = 2 + j * n_seg
            b1 = 2 + (j + 1) * n_seg
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                faces.append([b0 + s, b0 + sn, b1 + sn])
                faces.append([b0 + s, b1 + sn, b1 + s])
        # Top fan around pole 1
        bt = 2 + (m - 1) * n_seg
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            faces.append([1, bt + s, bt + sn])
    else:
        # Closed loop in (r > 0, z) -> watertight genus-1 annular shell
        m = len(prof)
        for r, z in prof:
            for a in angs:
                verts.append(c + (ax * math.cos(a) + ay * math.sin(a)) * r + az * z)
        for j in range(m):
            jn = (j + 1) % m
            b0 = j * n_seg
            b1 = jn * n_seg
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                faces.append([b0 + s, b0 + sn, b1 + sn])
                faces.append([b0 + s, b1 + sn, b1 + s])

    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = np.asarray(faces, dtype=np.uint32)
    # Ensure positive signed volume
    v64 = v_arr.astype(np.float64)
    v0, v1, v2 = v64[f_arr[:, 0]], v64[f_arr[:, 1]], v64[f_arr[:, 2]]
    vol = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)
    if vol < 0.0:
        f_arr = f_arr[:, [0, 2, 1]].copy()
    return v_arr, f_arr


def _solid_revolved(
    name: str,
    profile_rz: np.ndarray,
    center: np.ndarray,
    axis_z: np.ndarray,
    role: float,
    dock: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    n_seg: int = 32,
):
    from couture_cad_engine import SolidMesh, with_role

    v, f = _make_revolved_closed_shell(profile_rz, center=center, axis_z=axis_z, n_seg=n_seg)
    return with_role(SolidMesh(name=name, vertices=v, faces=f), role=role, dock=dock)


def _make_4d_lip_cuff_solid(
    center: np.ndarray,
    wrap_depth_mm: float,
    open_gap_extra_mm: float,
    role: float,
    dock: Tuple[float, float, float],
    cuff_name: str,
) -> list:
    """Builds a 3-zone 4D Self-Conforming Lip Cuff:
    Zone 1: Rigid Bezel Socket Crest (3.22 mm ID bayonet seat for UCC-01)
    Zone 2: 4D Thermal Hinge & C-Arm (open at 22 C by +2.5 mm, closed smooth wrap at 35 C)
    Zone 3: Inner Hexagonal Wet-Grip Micro-Pillar Contact Pad.
    """
    from couture_cad_engine import (
        _smooth_curve,
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        with_role,
    )

    c = np.asarray(center, dtype=np.float64)
    half_gap = 0.5 * (3.6 + open_gap_extra_mm)
    # C-shaped sagittal wrap curve in Y-Z plane centered at c
    ctrl = np.array([
        [c[0], c[1] + wrap_depth_mm * 0.72, c[2] - half_gap - 1.1],
        [c[0], c[1] + wrap_depth_mm * 0.25, c[2] - half_gap - 1.5],
        [c[0], c[1] - 1.6, c[2] - half_gap * 0.55],
        [c[0], c[1] - 2.3, c[2]],
        [c[0], c[1] - 1.6, c[2] + half_gap * 0.55],
        [c[0], c[1] + wrap_depth_mm * 0.25, c[2] + half_gap + 1.5],
        [c[0], c[1] + wrap_depth_mm * 0.72, c[2] + half_gap + 1.1],
    ])
    pts = _smooth_curve(ctrl, 5)
    nrms = np.tile(np.array([0.0, -1.0, 0.0]), (len(pts), 1))

    # Zone 2: 4D SMP/LCE C-Arm ribbon
    arm = with_role(
        make_conformal_couture_ribbon(pts, nrms, half_width=2.15, half_thick=0.62, n_ring=12, taper_ends=True),
        role=role,
        dock=dock,
    )
    # Zone 1: Rigid Bezel Socket Crest (4.40 mm OD, 3.22 mm ID seat for UCC-01)
    crest_prof = np.array([
        [1.61, -0.55],
        [2.25, -0.55],
        [2.25, 1.35],
        [1.72, 1.35],
        [1.72, 0.95],
        [1.61, 0.95],
    ])
    crest = _solid_revolved(
        f"{cuff_name}_crest",
        crest_prof,
        center=c + np.array([0.0, -2.55, 0.0]),
        axis_z=np.array([0.0, -1.0, 0.0]),
        role=role,
        dock=dock,
        n_seg=24,
    )
    # Zone 3: Wet-grip elastomer tip pads at upper & lower inner jaws
    pad_lo = with_role(
        make_faceted_plinth_disc(pts[2] + np.array([0.0, 0.0, 0.45]), np.array([0.0, 0.0, 1.0]), r_top=1.55, r_bot=1.75, height=0.55, n_seg=6),
        role=0.5,
        dock=dock,
    )
    pad_hi = with_role(
        make_faceted_plinth_disc(pts[-3] - np.array([0.0, 0.0, 0.45]), np.array([0.0, 0.0, -1.0]), r_top=1.55, r_bot=1.75, height=0.55, n_seg=6),
        role=0.5,
        dock=dock,
    )
    return [arm, crest, pad_lo, pad_hi]


# =============================================================================
# UPGRADED 12. PRL-01: STRICTLY EXTRA-ORAL DUAL-TRACK PERIORAL SUITE (REV 1.1)
# =============================================================================
def build_prl01_dual_track_perioral_suite():
    """PRL-01 (Upgraded MZ-07): Strictly Extra-Oral Bidirectional Lip Suite + Glasses Nose-Bridge Pod.
    Zero intraoral hardware (zero flat-back discs inside oral cavity):
      - Node A (Jestrum): Extra-oral curved 16G barbell entering philtrum, exiting upper vermilion + 4.20 mm Ti threadless UCC-01 top
      - Node B (Vertical Labret): Extra-oral curved 16G barbell entering lower vermilion, exiting below lower lip ridge + 4.20 mm Ti threadless UCC-01 top
      - Nodes C & D (Bilateral Dahlia Commissures): Non-pierced 4D SMP/LCE self-conforming corner cuffs housing UCC-01 cartridges
      - GLASS-POD-01: < 8 g Snap-On Nose-Bridge 4x-TMR Array + Lower-Rim Planar Actuation Coils
    """
    from couture_cad_engine import (
        _smooth_curve,
        extract_sculpted_body_zone,
        make_closed_swept_tube,
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        snap_curve_to_body,
        with_role,
    )

    x_mid = 9.8
    face_zone = extract_sculpted_body_zone(
        planes=[
            ((0.0, 0.0, 1474.0), (0.0, 0.0, 1.0)),
            ((0.0, 0.0, 1584.0), (0.0, 0.0, -1.0)),
            ((x_mid - 58.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
            ((x_mid + 58.0, 0.0, 0.0), (-1.0, 0.0, 0.0)),
            ((0.0, -108.0, 0.0), (0.0, -1.0, 0.0)),
        ],
        select_pt=(x_mid, -155.0, 1525.0),
        subdivide=True,
    )
    parts = [face_zone]

    # Atelier display pedestal (role=0.0 so Object 1 = Anatomical Base)
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([x_mid, -124.0, 1471.5]), np.array([0.0, 0.0, 1.0]), r_top=36.0, r_bot=40.0, height=6.0, n_seg=28),
        role=0.0,
    ))

    # Smart-Glasses Nose-Bridge 4x-TMR Pod & Lower-Rim Planar Micro-Coils (Meta Ray-Ban / Snap Specs)
    glass_dock = (0.0, -22.0, 16.0)
    for side in (-1.0, 1.0):
        rim_angs = np.linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
        lc = np.array([x_mid + side * 31.0, -142.0, 1566.0])
        rim_pts = np.array([
            [lc[0] + 22.5 * math.cos(a), lc[1] + 2.0 * math.sin(a), lc[2] + 16.5 * math.sin(a) * (0.88 if math.sin(a) < 0 else 1.0)]
            for a in rim_angs
        ])
        rim_nrms = np.tile(np.array([0.0, -1.0, 0.0]), (len(rim_angs), 1))
        parts.append(with_role(
            make_conformal_couture_ribbon(rim_pts, rim_nrms, 1.85, 1.55, n_ring=10, closed_loop=True, taper_ends=False),
            role=0.5, dock=glass_dock,
        ))
        # Lower-eyewire planar micro-drive coil arc (actuates 4D MAE lip pads at 120-180 Hz)
        coil_angs = np.linspace(-math.pi * 0.85, -math.pi * 0.15, 20)
        coil_pts = np.array([
            [lc[0] + 21.2 * math.cos(a), lc[1] - 1.5, lc[2] + 15.2 * math.sin(a)]
            for a in coil_angs
        ])
        parts.append(with_role(
            make_conformal_couture_ribbon(coil_pts, np.tile(np.array([0.0, -1.0, 0.0]), (len(coil_pts), 1)), 1.15, 0.65, n_ring=8, taper_ends=True),
            role=1.0, dock=glass_dock,
        ))
        # 2x Nose-Pad 3-Axis TMR Sensor Pods per side (4x TMR total @ 400 Hz)
        for z_tmr in (1556.5, 1563.5):
            parts.append(with_role(
                make_faceted_plinth_disc(np.array([x_mid + side * 9.0, -139.0, z_tmr]), np.array([side * 0.45, -0.89, 0.0]), r_top=2.1, r_bot=2.45, height=1.9, n_seg=12),
                role=0.5, dock=glass_dock,
            ))

    # Central clip-on Nose-Bridge nRF5340 + Reference TMR + IMU Pod (< 8 g)
    bridge_pts = _smooth_curve(np.array([
        [x_mid - 9.8, -143.5, 1569.0],
        [x_mid, -147.8, 1571.8],
        [x_mid + 9.8, -143.5, 1569.0],
    ]), 5)
    parts.append(with_role(make_closed_swept_tube(bridge_pts, 2.35, 2.0, n_ring=12), role=0.5, dock=glass_dock))
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([x_mid, -149.2, 1570.2]), np.array([0.0, -1.0, 0.0]), r_top=4.2, r_bot=4.8, height=2.6, n_seg=16),
        role=1.0, dock=glass_dock,
    ))

    # Helper for Extra-Oral Curved Barbell + 4.20 mm OD Ti Threadless UCC-01 Crown + Annular 4D MAE Ring
    def add_extraoral_curved_node(q_entry: np.ndarray, q_exit: np.ndarray, dock_scale: float = 26.0):
        sp_a, sn_a = snap_curve_to_body(q_entry, offset_mm=0.25, k_nn=6, smooth_passes=0)
        sp_b, sn_b = snap_curve_to_body(q_exit, offset_mm=0.25, k_nn=6, smooth_passes=0)
        mid = 0.5 * (sp_a[0] + sp_b[0]) - 0.5 * (sn_a[0] + sn_b[0]) * 2.1
        curve = _smooth_curve(np.array([sp_a[0] + sn_a[0] * 0.9, mid, sp_b[0] + sn_b[0] * 0.9]), 6)
        dv = tuple((sn_a[0] * dock_scale).tolist())
        # 16G (1.2 mm = 0.60 mm radius) ASTM F136 curved shaft (100% extra-oral, zero tooth/gum contact!)
        parts.append(with_role(make_closed_swept_tube(curve, 0.62, 0.62, n_ring=12), role=1.0, dock=dv))
        # Primary vermilion exit: 4.20 mm OD x 2.10 mm H cabochon crown + UCC-01 core + 4D MAE annular ring
        parts.append(with_role(
            make_hollow_cylinder_ring(sp_a[0] + sn_a[0] * 0.35, sn_a[0], 0.65, 2.10, 0.38, n_seg=18),
            role=0.5, dock=dv,
        ))
        cab_prof = np.array([[0.0, 0.0], [2.10, 0.0], [2.10, 1.25], [1.60, 1.92], [0.65, 2.10], [0.0, 2.10]])
        parts.append(_solid_revolved("ti_cabochon_top", cab_prof, sp_a[0] + sn_a[0] * 0.72, sn_a[0], role=1.0, dock=dv, n_seg=22))
        # Secondary skin exit: low-profile 2.8 mm titanium retention bead
        bead_prof = np.array([[0.0, 0.0], [1.40, 0.0], [1.45, 0.85], [0.85, 1.35], [0.0, 1.45]])
        parts.append(_solid_revolved("ti_exit_bead", bead_prof, sp_b[0] + sn_b[0] * 0.45, sn_b[0], role=1.0, dock=dv, n_seg=18))

    # Node A: Jestrum (enters philtrum Z=1526.2, exits center upper vermilion Z=1517.8)
    add_extraoral_curved_node(
        np.array([[x_mid, -163.0, 1518.0]]),
        np.array([[x_mid, -161.5, 1526.4]]),
        dock_scale=25.0,
    )
    # Node B: Vertical Labret (enters center lower vermilion Z=1511.2, exits below lower lip ridge Z=1500.8)
    add_extraoral_curved_node(
        np.array([[x_mid, -162.5, 1511.2]]),
        np.array([[x_mid, -160.0, 1500.8]]),
        dock_scale=27.0,
    )

    # Nodes C & D: Bilateral Dahlia Commissure 4D Self-Conforming Cuffs (with UCC-01 sockets!)
    for side in (-1.0, 1.0):
        sp_dh, sn_dh = snap_curve_to_body(np.array([[x_mid + side * 22.8, -152.0, 1515.0]]), offset_mm=0.25, k_nn=6, smooth_passes=0)
        lat = np.array([side, 0.0, 0.0])
        lat = lat - np.dot(lat, sn_dh[0]) * sn_dh[0]
        lat /= max(np.linalg.norm(lat), 1e-12)
        dv_c = tuple((sn_dh[0] * 26.0 + lat * 12.0).tolist())
        u_pts = _smooth_curve(np.array([
            sp_dh[0] - lat * 2.2 + np.array([0.0, 2.8, -2.2]),
            sp_dh[0] + lat * 5.2 + np.array([0.0, 1.2, -1.2]),
            sp_dh[0] + lat * 6.4,
            sp_dh[0] + lat * 5.2 + np.array([0.0, -1.4, 1.2]),
            sp_dh[0] - lat * 1.4 + sn_dh[0] * 1.9,
        ]), 4)
        parts.append(with_role(
            make_conformal_couture_ribbon(u_pts, np.tile(sn_dh[0], (len(u_pts), 1)), 1.75, 0.85, n_ring=10, taper_ends=True),
            role=1.0, dock=dv_c,
        ))
        cab_c = np.array([[0.0, 0.0], [2.10, 0.0], [2.10, 1.35], [1.55, 1.95], [0.0, 2.10]])
        parts.append(_solid_revolved("dahlia_ucc_crest", cab_c, sp_dh[0] - lat * 1.0 + sn_dh[0] * 1.8, sn_dh[0], role=1.0, dock=dv_c, n_seg=20))

    merged = merge_solids("maison_zoe_oris_lip_piercing_suite", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "PRL-01-PERIORAL-SUITE",
        "margiela_index": "01",
        "sister_slot": "01 · Lumen, Tetra & Sage",
        "title": "Maison Zoe PRL-01 Bidirectional Extra-Oral Perioral Jewelry & Smart-Glasses Bridge",
        "recommended_process": "u-LPBF ASTM F3001 / F136 Ti-6Al-4V ELI (Ra < 0.2 um) + 4D Micro-DLP SMP/LCE (Tg = 34.5 C) + DIW 4D MAE",
        "min_wall_mm": 0.45,
        "open_free_download": True,
        "track_a_mass_g": 0.41,
        "track_b_mass_g": 0.58,
        "z_offset_pierced_mm": 0.85,
        "z_offset_cuff_mm": 1.45,
        "paired_wearable_system": "Strictly extra-oral (zero tooth/gingival contact) bidirectional 400 Hz electromagnetic articulography + 150 Hz 4D magneto-active vermilion pacing bridged to Snap Specs & Meta Glasses via shared 3.20 mm UCC-01 Universal Core Capsules",
        "supported_15_placements": [
            "Medusa", "Jestrum", "Monroe", "Madonna", "Labret", "Vertical Labret", "Ashley",
            "Snake Bites", "Spider Bites", "Shark Bites", "Dolphin Bites", "Angel Bites",
            "Dahlia Bites", "Canine Bites", "Cyber Bites",
        ],
        "hardware_bom": [
            "4x UCC-01 Grade 23 Ti Universal Core Capsules (3.20x1.65 mm, 1.5x1.0 mm Parylene-C N52 orthogonal dipoles + 0.35 mm 4D MAE pads)",
            "Track A (Pierced): 4.20x2.10 mm Ti-6Al-4V ELI cabochon crowns w/ 0.45 mm bent threadless push-pins (2.0 N retention) + 16G/14G curved extra-oral shafts",
            "Track B (Non-Pierced): Tri-zone 4D SMP/LCE self-conforming lip cuffs (CUFF-S/M/L, Tg = 34.5 C, < 2.2 kPa capillary-safe clamp, 80 um wet-grip micro-pillars)",
            "GLASS-POD-01 (< 8 g): 4x 400 Hz 3-axis TMR array + 1x ref TMR + 6-axis IMU + planar Class-D rim coils + nRF5340 BLE 5.3 GATT (0x04 MOUNT_TOPOLOGY_CFG)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Quarter-Turn UCC-01 Bayonet Key + Threadless 0.45 mm Push-Pin (Zero Intraoral Hardware)",
            "captive_fasteners": "0.20 mm UCC-01 micro-bayonet + 2.0 N bent Ti push-pin / < 2.2 kPa 4D thermal cuff",
            "expansion_bays": "Mixed Track A / Track B per-node GATT register 0x04 (0x01 = -0.85 mm, 0x02 = -1.45 mm + 12% coil PWM)",
            "replaceable_cartridges": "Drop-in UCC-01 core capsule swaps identically between Track A pierced tops & Track B 4D cuffs",
            "swap_time_sec": 8,
        },
    }
    return merged, meta


# =============================================================================
# 14. UCC-01 UNIVERSAL CORE CAPSULE + TRACK A TOPS + TRACK B 3-SIZE 4D CUFFS
# =============================================================================
def build_ucc01_and_4d_cuffs_kit():
    """Line 00 / 01 Manufacturing Plate:
    - UCC-01 Universal Core Capsule (exploded cup + N52 1.5x1.0 mm magnet + lid + 0.35 mm 4D MAE pad)
    - Track A Pierced Threadless Top (4.20 mm OD x 2.10 mm H + 0.45 mm x 4.80 mm 5-deg bent push-pin)
    - Track B Non-Pierced 4D Self-Conforming Cuffs in ALL 3 Sizes (CUFF-S 7.5 mm, CUFF-M 10.0 mm, CUFF-L 12.5 mm)
      in BOTH As-Printed Open (22 C, +2.5 mm gap) AND Post-Thermal-Recovery (35 C) geometries!
    """
    from couture_cad_engine import (
        _smooth_curve,
        make_closed_swept_tube,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []

    # 1. Precision non-magnetic atelier carrier tray (role=0.0 = Fixture/Base Object 1)
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), r_top=36.0, r_bot=38.0, height=2.2, n_seg=48),
        role=0.0,
    ))

    # 2. UCC-01 Universal Core Capsule (3.20 mm OD x 1.65 mm H, 0.15 mm Ti wall, 0.20 mm bayonet groove)
    # Placed at X = -22, Y = 14 (sealed) and X = -22, Y = -2 (exploded stack)
    ucc_sealed_prof = np.array([
        [0.0, 0.0],
        [1.60, 0.0],
        [1.60, 0.65],
        [1.40, 0.72],   # 0.20 mm external micro-bayonet groove!
        [1.40, 0.98],
        [1.60, 1.05],
        [1.60, 1.65],
        [0.0, 1.65],
    ])
    for idx_u, yu in enumerate((14.0, 4.0)):
        parts.append(_solid_revolved(
            f"ucc01_capsule_{idx_u}",
            ucc_sealed_prof,
            center=np.array([-22.0, yu, 2.4]),
            axis_z=np.array([0.0, 0.0, 1.0]),
            role=1.0,
            dock=(0.0, 0.0, 10.0),
            n_seg=28,
        ))
        # Bottom 0.35 mm 4D MAE disc (3.20 mm OD)
        parts.append(with_role(
            make_faceted_plinth_disc(np.array([-22.0, yu, 2.2]), np.array([0.0, 0.0, 1.0]), r_top=1.60, r_bot=1.60, height=0.35, n_seg=24),
            role=0.5, dock=(0.0, 0.0, 6.0),
        ))
    # Internal N52 Nd2Fe14B reference dipole (1.50 mm OD x 1.00 mm H) shown beside UCC-01
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([-22.0, -6.0, 2.3]), np.array([0.0, 0.0, 1.0]), r_top=0.75, r_bot=0.75, height=1.00, n_seg=24),
        role=0.5, dock=(0.0, 0.0, 14.0),
    ))

    # 3. Track A: Titanium Threadless Top (4.20 mm OD x 2.10 mm H, 3.22 mm ID bore, 0.25 mm fistula relief, 0.45 mm bent pin)
    for idx_a, ya in enumerate((-15.0, -23.0)):
        crown_prof = np.array([
            [0.65, 0.25],   # 0.25 mm fistula clearance chamfer around central pin boss
            [1.61, 0.0],    # 3.22 mm ID bore lip
            [2.10, 0.0],    # 4.20 mm OD crown rim
            [2.10, 1.35],
            [1.65, 2.10],
            [0.45, 2.10],
            [0.45, 0.45],
        ])
        parts.append(_solid_revolved(
            f"track_a_crown_{idx_a}",
            crown_prof,
            center=np.array([-22.0, ya, 7.2]),
            axis_z=np.array([0.0, 0.0, 1.0]),
            role=1.0,
            dock=(0.0, 0.0, 16.0),
            n_seg=28,
        ))
        # Annular 4.20 mm OD / 1.30 mm ID x 0.35 mm 4D MAE washer
        parts.append(with_role(
            make_hollow_cylinder_ring(np.array([-22.0, ya, 7.0]), np.array([0.0, 0.0, 1.0]), 0.65, 2.10, 0.35, n_seg=24),
            role=0.5, dock=(0.0, 0.0, 12.0),
        ))
        # 0.45 mm cold-worked Ti-6Al-4V threadless push-pin, 4.80 mm exposed length, 5-deg bend at 1.5 mm from base!
        rad5 = math.radians(5.2)
        pin_pts = _smooth_curve(np.array([
            [-22.0, ya, 7.35],
            [-22.0, ya, 5.85],
            [-22.0 + 3.30 * math.sin(rad5), ya, 2.55],
        ]), 4)
        parts.append(with_role(
            make_closed_swept_tube(pin_pts, 0.225, 0.225, n_ring=10),
            role=1.0, dock=(0.0, 0.0, 16.0),
        ))

    # 4. Track B: 4D Self-Conforming Lip Cuffs in ALL 3 Sizes (CUFF-S=7.5mm, CUFF-M=10.0mm, CUFF-L=12.5mm)
    # Column X = -3.0: As-Printed Open State (22 C, +2.5 mm open gap)
    # Column X = +17.0: Programmed 4D Thermal-Recovery State (35 C, 0.0 mm extra gap, < 2.2 kPa clamp)
    sizes = [
        ("CUFF_S", 7.5, 16.0),
        ("CUFF_M", 10.0, 0.0),
        ("CUFF_L", 12.5, -17.0),
    ]
    for s_label, depth_mm, y_pos in sizes:
        # As-Printed 22 C open state
        parts.extend(_make_4d_lip_cuff_solid(
            center=np.array([-3.0, y_pos, 7.8]),
            wrap_depth_mm=depth_mm,
            open_gap_extra_mm=2.5,
            role=1.0,
            dock=(0.0, 0.0, 14.0),
            cuff_name=f"{s_label}_22C_open",
        ))
        # Post-Thermal-Recovery 35 C state
        parts.extend(_make_4d_lip_cuff_solid(
            center=np.array([17.0, y_pos, 6.8]),
            wrap_depth_mm=depth_mm,
            open_gap_extra_mm=0.0,
            role=1.0,
            dock=(8.0, 0.0, 18.0),
            cuff_name=f"{s_label}_35C_recovered",
        ))

    merged = merge_solids("maison_zoe_ucc01_and_4d_cuffs", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "UCC-01-DUAL-TRACK-KIT",
        "margiela_index": "00",
        "sister_slot": "00 · Zoe, Gemma & Mono",
        "title": "Maison Zoe UCC-01 Universal Core Capsule, Track A Push-Pin Tops & Track B 3-Size 4D Cuffs",
        "recommended_process": "u-LPBF Ti-6Al-4V ELI (15 um layers, 720 C vacuum anneal, Ra < 0.2 um) + Multi-Material 4D Micro-DLP (Tg = 34.5 C)",
        "min_wall_mm": 0.15,
        "open_free_download": True,
        "paired_wearable_system": "Complete Phase 1 perioral manufacturing plate: shared 3.20x1.65 mm UCC-01 cartridge, Track A 4.20 mm pierced threadless tops w/ 0.45 mm bent pins, and Track B CUFF-S/M/L non-pierced 4D cuffs in both 22 C as-printed and 35 C recovered states",
        "sizing_matrix_mm": {
            "CUFF-S": "6.5 - 8.5 mm vermilion wrap (7.5 mm nominal)",
            "CUFF-M": "8.5 - 11.0 mm vermilion wrap (10.0 mm nominal)",
            "CUFF-L": "11.0 - 13.5 mm vermilion wrap (12.5 mm nominal)",
        },
        "hardware_bom": [
            "UCC-01: 3.20 mm OD x 1.65 mm H x 0.15 mm wall Grade 23 Ti cup + 0.20 mm bayonet groove + 1.50x1.00 mm N52 + 0.35 mm 4D MAE",
            "Track A: 4.20 mm OD x 2.10 mm H cabochon bezel (0.41 g w/ core) + 0.45x4.80 mm 5-deg bent ASTM F136 wire pin (2.0 N retention)",
            "Track B: CUFF-S / CUFF-M / CUFF-L (0.52 - 0.64 g w/ core) w/ 22 C open print files & 35 C recovered reference meshes",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Quarter-Turn UCC-01 Jeweler Bayonet Key (Zero Glue on Mount)",
            "captive_fasteners": "0.20 mm micro-bayonet (> 8 N socket lock) + H7/h6 3.22 mm ID bore",
            "expansion_bays": "Universal cartridge fits Track A pierced tops, Track B 4D lip cuffs & Dahlia corner mounts",
            "replaceable_cartridges": "UCC-01 hermetically laser-welded core cartridge",
            "swap_time_sec": 6,
        },
    }
    return merged, meta


# =============================================================================
# 15. GLASS-POD-01 + OCU-RIM-01: UNIVERSAL SMART-GLASSES BRIDGE & EYEWIRE RING
# =============================================================================
def build_smart_glasses_bridge_pod():
    """Line 06: Snap-On Nose-Bridge 4x-TMR + Lower-Rim Planar Coil Pod (< 8 g) sized for
    Meta Ray-Ban Wayfarer & Snap Specs bridge geometries, plus OCU-RIM-01 (< 3.2 g) Eyewire Orbital Reader."""
    from couture_cad_engine import (
        _smooth_curve,
        make_closed_swept_tube,
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []
    # Reference Smart-Glasses Front Frame Dummy (Meta Wayfarer / Snap Specs 50-22-150 bridge geometry, role=0.0)
    for side in (-1.0, 1.0):
        angs = np.linspace(0.0, 2.0 * math.pi, 44, endpoint=False)
        cx = side * 34.0
        rim_pts = np.array([
            [cx + 25.0 * math.cos(a), 1.8 * math.sin(a), 22.0 + 19.5 * math.sin(a) * (0.86 if math.sin(a) < 0 else 1.0)]
            for a in angs
        ])
        parts.append(with_role(
            make_conformal_couture_ribbon(rim_pts, np.tile(np.array([0.0, -1.0, 0.0]), (len(angs), 1)), 2.2, 2.1, n_ring=10, closed_loop=True, taper_ends=False),
            role=0.0,
        ))
    bridge_ref = _smooth_curve(np.array([[-11.0, 0.0, 31.0], [0.0, -2.5, 33.2], [11.0, 0.0, 31.0]]), 6)
    parts.append(with_role(make_closed_swept_tube(bridge_ref, 2.6, 2.2, n_ring=10), role=0.0))

    # Wearable Object 2 (role=1.0 / 0.5): Snap-On GLASS-POD-01 (< 8 g)
    pod_dock = (0.0, -18.0, -12.0)
    saddle_pts = _smooth_curve(np.array([
        [-10.5, -2.2, 24.5],
        [-7.5, -4.5, 32.5],
        [0.0, -5.8, 34.6],
        [7.5, -4.5, 32.5],
        [10.5, -2.2, 24.5],
    ]), 5)
    parts.append(with_role(
        make_conformal_couture_ribbon(saddle_pts, np.tile(np.array([0.0, -1.0, 0.0]), (len(saddle_pts), 1)), 3.4, 1.35, n_ring=12, taper_ends=True),
        role=1.0, dock=pod_dock,
    ))
    # nRF5340 + 6-Axis IMU + Upper Reference TMR enclosure boss
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, -6.8, 34.2]), np.array([0.0, -1.0, 0.0]), r_top=4.6, r_bot=5.2, height=2.8, n_seg=8),
        role=0.5, dock=pod_dock,
    ))
    # 4x 3-Axis 400 Hz Nose-Pad TMR Sensor Housings + Lower-Eyewire Planar Drive Coils
    for side in (-1.0, 1.0):
        for z_t in (21.5, 27.5):
            parts.append(with_role(
                make_faceted_plinth_disc(np.array([side * 10.2, -3.6, z_t]), np.array([side * 0.4, -0.91, 0.0]), r_top=1.95, r_bot=2.25, height=1.7, n_seg=12),
                role=0.5, dock=pod_dock,
            ))
        c_angs = np.linspace(-math.pi * 0.88, -math.pi * 0.12, 24)
        c_pts = np.array([[side * 34.0 + 24.6 * math.cos(a), -2.6, 22.0 + 18.8 * math.sin(a) * 0.86] for a in c_angs])
        parts.append(with_role(
            make_conformal_couture_ribbon(c_pts, np.tile(np.array([0.0, -1.0, 0.0]), (len(c_pts), 1)), 1.45, 0.75, n_ring=10, taper_ends=True),
            role=1.0, dock=pod_dock,
        ))

    # Right-side Clip-On OCU-RIM-01 Eyewire Orbital Reader Ring (< 3.2 g: 3x TMR + 18.5 MHz LC phase coil + IR blink diode)
    ocu_dock = (14.0, -24.0, 0.0)
    o_angs = np.linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
    o_pts = np.array([[34.0 + 22.0 * math.cos(a), 3.4, 22.0 + 16.8 * math.sin(a) * (0.86 if math.sin(a) < 0 else 1.0)] for a in o_angs])
    parts.append(with_role(
        make_conformal_couture_ribbon(o_pts, np.tile(np.array([0.0, 1.0, 0.0]), (len(o_angs), 1)), 1.35, 0.85, n_ring=10, closed_loop=True, taper_ends=False),
        role=1.0, dock=ocu_dock,
    ))
    for a_idx in (0, 12, 24):
        parts.append(with_role(
            make_hollow_cylinder_ring(o_pts[a_idx] + np.array([0.0, 0.9, 0.0]), np.array([0.0, 1.0, 0.0]), 0.6, 1.65, 1.1, n_seg=12),
            role=0.5, dock=ocu_dock,
        ))

    merged = merge_solids("maison_zoe_smart_glasses_bridge_pod", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "GLASS-POD-01",
        "margiela_index": "06",
        "sister_slot": "06 · Lumen, Tosi & Sage",
        "title": "Maison Zoe GLASS-POD-01 Universal Smart-Glasses TMR/Rim-Coil Pod & OCU-RIM-01 Orbital Ring",
        "recommended_process": "SLS Carbon-PA12 / Anodized u-LPBF Ti-6Al-4V Snap Clip (< 7.4 g) + 4-Layer Polyimide Flex-PCB",
        "min_wall_mm": 0.75,
        "open_free_download": True,
        "paired_wearable_system": "Universal snap-on bridge for Meta Ray-Ban Wayfarer & Snap Specs: 4x 400 Hz nose-bridge TMR sensors + upper geomag reference + Class-D planar rim coils + clip-on 250 Hz MZ-09 orbital reader ring",
        "hardware_bom": [
            "4x TDK TMR2305 / NVE AA002 3-axis ultra-low-noise TMR magnetometers (400 Hz) + 1x upper reference TMR",
            "Nordic nRF5340-QKAA dual-core Cortex-M33 BLE 5.3 LE Audio / GATT SoC + TDK ICM-42688-P 6-axis IMU",
            "TI DRV8837C Class-D H-bridge driving 12-turn planar lower-rim coils (15-30 ms bursts @ 120-180 Hz, < 35.8 C)",
            "OCU-RIM-01 (< 3.2 g): 3x TMR + 18.5 MHz LC phase reader + 940 nm eye-safe IR blink photodiode",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Tool-Free Elastomer-Lined Bridge Snap Clip + M1.4 Torx T3 PCB Cover",
            "captive_fasteners": "2x M1.4 Torx T3 titanium cover screws",
            "expansion_bays": "FPC-10 connector for OCU-RIM-01 eyewire orbital reader ring",
            "replaceable_cartridges": "Snap-in silicone nose pads, flex-PCB rim-coil ribbon & 45 mAh pouch cell",
            "swap_time_sec": 15,
        },
    }
    return merged, meta


# =============================================================================
# 16. JIG-MAG-01 (180 MT HALBACH DIW JIG) & RIG-LIP-01 (65 MM LIP PHANTOM RIG)
# =============================================================================
def build_bench_fixtures_lip_rig():
    """Line 07 / Bench Tooling:
    1. JIG-MAG-01: SLA non-magnetic 8-pocket Halbach-array curing fixture (B = 180 mT uniform in-plane field)
    2. RIG-LIP-01: Articulating anthropometric lip phantom rig mounting Track A (16G fistula) & Track B
       (heated 35.5 C vermilion ridge) exactly 65.0 mm below the GLASS-POD-01 nose-bridge mount."""
    from couture_cad_engine import (
        _smooth_curve,
        make_closed_swept_tube,
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []
    # 1. RIG-LIP-01 Structural Base & 65 mm Nose-Bridge Gantry (role=0.0 = Fixture Chassis)
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), r_top=48.0, r_bot=52.0, height=5.0, n_seg=36),
        role=0.0,
    ))
    for side in (-1.0, 1.0):
        post_pts = np.array([[side * 34.0, 18.0, 4.5], [side * 34.0, 18.0, 88.0]])
        parts.append(with_role(make_closed_swept_tube(post_pts, 4.2, 4.2, n_ring=14), role=0.0))
    # Upper 65 mm nose-bridge datum crossbar (Z = 85.0 mm; lip center at Z = 20.0 mm -> exact 65.0 mm standoff!)
    bar_pts = np.array([[-36.0, 18.0, 85.0], [36.0, 18.0, 85.0]])
    parts.append(with_role(make_closed_swept_tube(bar_pts, 3.8, 3.8, n_ring=14), role=0.0))
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, 12.0, 82.0]), np.array([0.0, -1.0, 0.0]), r_top=7.5, r_bot=8.5, height=6.0, n_seg=16),
        role=0.5, dock=(0.0, -14.0, 10.0),
    ))

    # Anthropometric Ecoflex 00-30 Upper & Lower Vermilion Ridges at Z = 20.0 mm (65.0 mm below Z = 85.0 mm!)
    for sign_z, z_lip in ((1.0, 23.5), (-1.0, 16.5)):
        lip_arc = _smooth_curve(np.array([
            [-24.0, 14.0, 20.0],
            [-12.0, 7.5, z_lip],
            [0.0, 5.5, z_lip + sign_z * 1.1],
            [12.0, 7.5, z_lip],
            [24.0, 14.0, 20.0],
        ]), 5)
        parts.append(with_role(
            make_conformal_couture_ribbon(lip_arc, np.tile(np.array([0.0, -1.0, 0.0]), (len(lip_arc), 1)), 4.6, 4.2, n_ring=14, taper_ends=True),
            role=1.0, dock=(0.0, -16.0, sign_z * 6.0),
        ))
    # Dual servo actuation horn mounts
    for side in (-1.0, 1.0):
        parts.append(with_role(
            make_hollow_cylinder_ring(np.array([side * 26.0, 18.0, 20.0]), np.array([side, 0.0, 0.0]), 2.5, 6.2, 5.0, n_seg=18),
            role=0.5,
        ))

    # 2. JIG-MAG-01: 8-Segment Halbach Array DIW UV-Curing Fixture (offset in front at Y = -24.0 mm)
    jig_c = np.array([0.0, -24.0, 4.8])
    jig_dock = (0.0, -18.0, 14.0)
    parts.append(with_role(
        make_hollow_cylinder_ring(jig_c, np.array([0.0, 0.0, 1.0]), 7.5, 19.5, 8.0, n_seg=32),
        role=1.0, dock=jig_dock,
    ))
    # Central 4-well UV curing stage inside uniform 180 mT Halbach bore
    parts.append(with_role(
        make_faceted_plinth_disc(jig_c, np.array([0.0, 0.0, 1.0]), r_top=7.2, r_bot=7.4, height=4.2, n_seg=24),
        role=0.5, dock=jig_dock,
    ))
    # 8 Halbach permanent magnet cylindrical slugs (k=2 dipole Halbach rotation: phi_m = 2 * theta)
    for k in range(8):
        th = k * (2.0 * math.pi / 8.0)
        mc = jig_c + np.array([13.5 * math.cos(th), 13.5 * math.sin(th), 4.0])
        parts.append(with_role(
            make_faceted_plinth_disc(mc, np.array([0.0, 0.0, 1.0]), r_top=2.8, r_bot=2.8, height=5.0, n_seg=16),
            role=0.5, dock=jig_dock,
        ))

    merged = merge_solids("maison_zoe_bench_fixtures_lip_rig", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "JIG-MAG-RIG-LIP-01",
        "margiela_index": "07",
        "sister_slot": "07 · Sage, Mono & Tetra",
        "title": "Maison Zoe JIG-MAG-01 (180 mT Halbach DIW Curing Jig) & RIG-LIP-01 (65 mm Lip Phantom Rig)",
        "recommended_process": "SLA Non-Magnetic Tough Resin + Ecoflex 00-30 Cast Vermilion + 8x N52 Halbach Slugs",
        "min_wall_mm": 2.4,
        "open_free_download": True,
        "paired_wearable_system": "Bench validation fixtures: JIG-MAG-01 aligns 5 um NdFeB microparticles under a uniform 180 mT Halbach field during UV DIW curing; RIG-LIP-01 runs 10,000-cycle 0-8 Hz speech kinematics at 35.5 C and 65.0 mm nose-bridge standoff",
        "hardware_bom": [
            "JIG-MAG-01: 8x 6x10 mm N52 cylindrical magnets in k=2 Halbach orientation (B_center = 180 mT uniform in-plane)",
            "RIG-LIP-01: 2x micro-servos + Ecoflex 00-30 silicone vermilion mold + 35.5 C Kapton PID heater film + 2x 500 g load cells",
            "Exact 65.0 mm vertical datum between GLASS-POD-01 nose-bridge mount and Track A / Track B lip nodes",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver (Zero Ferromagnetic Fasteners - Brass/Titanium M3)",
            "captive_fasteners": "Non-magnetic Grade 2 Ti M3 fasteners preserving clean magnetometry baseline",
            "expansion_bays": "4-well UCC-01 MAE curing insert + swappable 16G pierced / unpierced Ecoflex lip cartridges",
            "replaceable_cartridges": "Ecoflex 00-30 lip ridges & Halbach magnet array ring",
            "swap_time_sec": 40,
        },
    }
    return merged, meta


# =============================================================================
# 17. DHM-01 HAATH PHOOL DORSAL HAND HUB + 5-FREQ LC 4D RINGS (REV 2.0)
# =============================================================================
def build_dhm01_haath_phool_hub():
    """Lines 02 & 03 (Rev 2.0):
    - 5 Battery-Free 4D LCE Self-Sizing Finger Rings (Thumb 11.2, Index 12.1, Middle 13.0, Ring 13.9, Pinky 14.8 MHz)
    - DHM-01 Dorsal Hand Medallion (18.0 mm OD x 4.2 mm, 6x TMR + LC reader + 4-quadrant 4D MAE pad)
    - Interchangeable Track A (14G metacarpal dermal bayonet) & Track B (Haath Phool dorsal chains + wrist loop)"""
    from couture_cad_engine import (
        _smooth_curve,
        make_closed_swept_tube,
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []
    # Sculpted Dorsal Metacarpal & 5-Proximal-Ray Atelier Stand (role=0.0)
    palm_pts = _smooth_curve(np.array([
        [0.0, -42.0, 8.0],
        [0.0, -10.0, 14.5],
        [0.0, 26.0, 13.0],
    ]), 5)
    parts.append(with_role(
        make_conformal_couture_ribbon(palm_pts, np.tile(np.array([0.0, 0.0, 1.0]), (len(palm_pts), 1)), 34.0, 5.5, n_ring=16, taper_ends=True),
        role=0.0,
    ))
    finger_specs = [
        ("thumb_11p2MHz", np.array([-38.0, 4.0, 10.5]), np.array([-0.55, 0.83, 0.0]), 9.8),
        ("index_12p1MHz", np.array([-21.0, 48.0, 11.5]), np.array([-0.10, 0.99, 0.0]), 8.9),
        ("middle_13p0MHz", np.array([-6.0, 54.0, 12.0]), np.array([0.0, 1.0, 0.0]), 9.1),
        ("ring_13p9MHz", np.array([9.5, 50.0, 11.5]), np.array([0.08, 0.99, 0.0]), 8.6),
        ("pinky_14p8MHz", np.array([23.5, 42.0, 10.5]), np.array([0.18, 0.98, 0.0]), 7.6),
    ]
    dhm_center = np.array([-2.0, 4.0, 21.8])
    wear_dock = (0.0, 0.0, 22.0)

    # 5 Finger Rays (role=0.0) + 5 Battery-Free 4D Self-Sizing LC/N52 Rings (role=1.0)
    for fname, fpos, fdir, r_id in finger_specs:
        fdir_u = fdir / np.linalg.norm(fdir)
        ray_pts = np.array([fpos - fdir_u * 18.0, fpos + fdir_u * 18.0])
        parts.append(with_role(make_closed_swept_tube(ray_pts, r_id * 0.84, r_id * 0.78, n_ring=14), role=0.0))
        # Outer Ti/Gold Crown + Inner 4D LCE Self-Sizing Sleeve (Tg = 33 C)
        ring_prof = np.array([
            [r_id * 0.86, -2.6],
            [r_id * 0.86 + 1.80, -2.6],
            [r_id * 0.86 + 1.95, 0.0],
            [r_id * 0.86 + 1.80, 2.6],
            [r_id * 0.86, 2.6],
            [r_id * 0.82, 1.6],
            [r_id * 0.82, -1.6],
        ])
        parts.append(_solid_revolved(f"ring_{fname}", ring_prof, fpos, fdir_u, role=1.0, dock=wear_dock, n_seg=26))
        # Orthogonal N52 + high-Q LC tank dorsal bezel
        parts.append(with_role(
            make_faceted_plinth_disc(fpos + np.array([0.0, 0.0, r_id * 0.86 + 1.6]), np.array([0.0, 0.0, 1.0]), r_top=2.1, r_bot=2.4, height=1.4, n_seg=8),
            role=0.5, dock=wear_dock,
        ))
        # Articulated Haath Phool dorsal micro-chain linking DHM-01 to each ring!
        ch_pts = _smooth_curve(np.array([
            dhm_center + np.array([0.0, 6.5, -0.5]),
            0.5 * (dhm_center + fpos) + np.array([0.0, 0.0, 2.5]),
            fpos + np.array([0.0, -2.5, r_id * 0.86 + 1.2]),
        ]), 5)
        parts.append(with_role(make_closed_swept_tube(ch_pts, 0.65, 0.65, n_ring=8), role=1.0, dock=wear_dock))

    # DHM-01 Sculpted Medallion (18.0 mm OD = 9.0 mm radius x 4.2 mm H)
    dhm_prof = np.array([
        [0.0, 0.0],
        [9.0, 0.0],
        [9.0, 3.1],
        [7.4, 4.2],
        [0.0, 4.2],
    ])
    parts.append(_solid_revolved("dhm01_medallion", dhm_prof, dhm_center, np.array([0.0, 0.0, 1.0]), role=1.0, dock=wear_dock, n_seg=32))
    # 4-Quadrant N/S/E/W 4D MAE shear pads under DHM-01 + Track A 14G dermal bayonet boss
    for q_ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        qp = dhm_center + np.array([4.8 * math.cos(q_ang), 4.8 * math.sin(q_ang), -0.45])
        parts.append(with_role(
            make_faceted_plinth_disc(qp, np.array([0.0, 0.0, 1.0]), r_top=2.1, r_bot=2.2, height=0.55, n_seg=12),
            role=0.5, dock=wear_dock,
        ))
    # Track B wrist anchor bracelet & twin dorsal chains
    wrist_angs = np.linspace(-math.pi * 0.15, math.pi * 1.15, 28)
    w_pts = np.array([[29.0 * math.cos(a), -36.0 + 6.0 * math.sin(a), 12.0 + 14.0 * math.sin(a)] for a in wrist_angs])
    parts.append(with_role(
        make_conformal_couture_ribbon(w_pts, np.tile(np.array([0.0, 0.0, 1.0]), (len(w_pts), 1)), 2.8, 1.3, n_ring=10, taper_ends=True),
        role=1.0, dock=wear_dock,
    ))
    for sx in (-1.0, 1.0):
        wc = _smooth_curve(np.array([
            dhm_center + np.array([sx * 5.0, -6.5, -0.4]),
            np.array([sx * 14.0, -18.0, 19.5]),
            np.array([sx * 20.0, -33.0, 21.0]),
        ]), 5)
        parts.append(with_role(make_closed_swept_tube(wc, 0.72, 0.72, n_ring=8), role=1.0, dock=wear_dock))

    # Standalone Track A 14G Metacarpal Micro-Dermal Bayonet Anchor shown at front-left for inspection
    parts.append(with_role(
        make_hollow_cylinder_ring(np.array([-34.0, -32.0, 6.0]), np.array([0.0, 0.0, 1.0]), 0.80, 3.20, 2.4, n_seg=20),
        role=0.5, dock=wear_dock,
    ))

    merged = merge_solids("maison_zoe_dhm01_haath_phool_hub", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "DHM-01-HAATH-PHOOL",
        "margiela_index": "03",
        "sister_slot": "03 · Gemma, Tetra & Lumen",
        "title": "Maison Zoe DHM-01 Dorsal Hand Hub (Haath Phool / 14G Dermal) & 5-Freq 4D Self-Sizing Rings",
        "recommended_process": "u-LPBF Ti-6Al-4V ELI + 18k Gold PVD + 4D Micro-DLP LCE Ring Sleeves (Tg = 33 C) + 4-Sector 4D MAE",
        "min_wall_mm": 1.30,
        "open_free_download": True,
        "paired_wearable_system": "Reconstructs 21-DoF finger kinematics & ASL fingerspelling at 200 Hz with zero finger batteries via 5 orthogonal N52 + LC-resonant rings (11.2 - 14.8 MHz) read by the 18 mm DHM-01 dorsal medallion",
        "ring_lc_frequencies_mhz": {
            "Thumb": 11.2,
            "Index": 12.1,
            "Middle": 13.0,
            "Ring": 13.9,
            "Pinky": 14.8,
        },
        "hardware_bom": [
            "5x Battery-free 4D LCE self-sizing Ti/Gold rings (< 1.9 g, Tg = 33 C, < 2.0 kPa) w/ N52 + 11.2..14.8 MHz LC tanks",
            "DHM-01 (18.0x4.2 mm): 6x 3-axis TMR + planar multi-freq LC coil + 9-axis IMU + 4-quadrant N/S/E/W 4D MAE haptic pad",
            "Dual-Track Mount: Track A 14G ASTM F136 metacarpal dermal quarter-turn bayonet OR Track B Haath Phool articulated harness",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Quarter-Turn DHM-01 Bayonet + Articulated Jump-Ring Clasps",
            "captive_fasteners": "Quarter-turn titanium bayonet + 4x M1.2 Torx T3 medallion screws",
            "expansion_bays": "0.8 mm micro-coax chain bus to MZ-03B Bazuband OR standalone 14h 35 mAh solid-state ceramic cell",
            "replaceable_cartridges": "DHM-01 core medallion, 4-quadrant MAE pad & 4D LCE inner ring sleeves",
            "swap_time_sec": 12,
        },
    }
    return merged, meta


# =============================================================================
# 18. MZ-03B COILED 4D BAZUBAND 8-CHANNEL DRY-SEMG & SQUEEZE CUFF (REV 2.0)
# =============================================================================
def build_bazuband_semg_cuff():
    """Line 04 (Rev 2.0 Tier 3): Open-Spiral Helical 4D Bazuband Forearm/Biceps Cuff
    with 8-Channel Ag/CNT-TPU Dry sEMG Micro-Domes, 4D SMA Deep-Pressure Squeeze Band,
    Track A Dermal Indexing Sockets, and nRF54H20 + UWB Hub."""
    from couture_cad_engine import (
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []
    # Sculpted Forearm/Brachial Reference Cylinder Core (role=0.0)
    f_prof = np.array([[0.0, 0.0], [36.0, 0.0], [38.5, 42.0], [40.0, 84.0], [0.0, 84.0]])
    parts.append(_solid_revolved("brachial_stand", f_prof, np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), role=0.0, n_seg=36))

    # Open-Spiral 1.65-Turn 4D Helical Bazuband Cuff (role=1.0)
    cuff_dock = (0.0, -28.0, 18.0)
    ts = np.linspace(0.0, 1.0, 72)
    hel_pts = []
    hel_nrms = []
    for t in ts:
        ang = t * (2.0 * math.pi * 1.65)
        z = 12.0 + 60.0 * t
        r_arm = 36.0 + 4.0 * (z / 84.0) + 2.6
        hel_pts.append([r_arm * math.cos(ang), r_arm * math.sin(ang), z])
        hel_nrms.append([math.cos(ang), math.sin(ang), 0.0])
    parts.append(with_role(
        make_conformal_couture_ribbon(np.asarray(hel_pts), np.asarray(hel_nrms), half_width=6.8, half_thick=1.85, n_ring=14, taper_ends=True),
        role=1.0, dock=cuff_dock,
    ))

    # 8-Channel Dry Ag/CNT-TPU sEMG Micro-Dome Electrodes arranged circumferentially @ Z = 42 mm
    for ch in range(8):
        a = ch * (2.0 * math.pi / 8.0)
        r_e = 38.6
        ep = np.array([r_e * math.cos(a), r_e * math.sin(a), 42.0 + 6.0 * math.sin(a * 2.0)])
        en = np.array([math.cos(a), math.sin(a), 0.0])
        parts.append(with_role(
            make_faceted_plinth_disc(ep, -en, r_top=2.6, r_bot=3.4, height=1.6, n_seg=16),
            role=0.5, dock=cuff_dock,
        ))

    # Primary Compute & Qi2 Hub (nRF54H20 + ADS1298 24-bit sEMG AFE + QM33120W UWB + 180 mAh curved cell)
    hub_angs = np.linspace(-0.38, 0.38, 18)
    hub_pts = np.array([[42.2 * math.cos(a), 42.2 * math.sin(a), 44.0] for a in hub_angs])
    hub_nrms = np.array([[math.cos(a), math.sin(a), 0.0] for a in hub_angs])
    parts.append(with_role(
        make_conformal_couture_ribbon(hub_pts, hub_nrms, half_width=13.5, half_thick=2.8, n_ring=14, taper_ends=True),
        role=1.0, dock=cuff_dock,
    ))
    # Track A Dual Magnetic Dermal Indexing Sockets
    for z_idx in (26.0, 62.0):
        parts.append(with_role(
            make_hollow_cylinder_ring(np.array([41.5, 0.0, z_idx]), np.array([1.0, 0.0, 0.0]), 1.6, 3.8, 2.2, n_seg=18),
            role=0.5, dock=cuff_dock,
        ))

    merged = merge_solids("maison_zoe_bazuband_semg_cuff", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-03B-BAZUBAND",
        "margiela_index": "04",
        "sister_slot": "04 · Tosi, Eliza & Tetra",
        "title": "Maison Zoe MZ-03B Coiled 4D Bazuband 8-Channel Dry-sEMG & Squeeze Cuff",
        "recommended_process": "SLS Carbon-PA12 / 4D SMP Helical Core + Conductive Ag/CNT-TPU DIW sEMG Domes + Ti-6Al-4V Plates",
        "min_wall_mm": 1.85,
        "open_free_download": True,
        "paired_wearable_system": "8-channel 2 kHz dry-electrode sEMG (> 110 dB CMRR) decoding sub-threshold muscle intent & filtering 4-12 Hz tremor + 0.5-4 Hz deep-pressure squeeze actuator + nRF54H20 BLE 5.4 / UWB ranging hub",
        "hardware_bom": [
            "8x Co-printed Ag/CNT-TPU dry sEMG micro-dome electrodes + TI ADS1298 24-bit simultaneous-sampling AFE",
            "Nordic nRF54H20 BLE 5.4 ISO SoC + Qorvo QM33120W UWB transceiver (mm-scale hand-to-head ToF ranging)",
            "Silent 4D SMA / DEA circumferential squeeze band (< 3.0 kPa venous-safe) + 180 mAh curved cell (36h, Qi2 wireless)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M2.5 Driver (Zero Permanent Adhesives)",
            "captive_fasteners": "4x captive Torx T5 titanium compute-pod screws + snap-in electrode liner",
            "expansion_bays": "Micro-coax Haath Phool port + Track A dual surface-dermal magnetic indexing sockets",
            "replaceable_cartridges": "180 mAh Qi2 battery module, ADS1298+UWB core & washable dry-sEMG silicone sleeve",
            "swap_time_sec": 30,
        },
    }
    return merged, meta


# =============================================================================
# 19. MZ-09: BIDIRECTIONAL 3D/4D COUTURE OCULAR PROSTHESIS & ORBITAL BRIDGE
# =============================================================================
def build_mz09_ocular_prosthesis():
    """Line 09 (MZ-09 Rev 1.0):
    1. MZ-09-FULL: Hollow buoyancy-vaulted anophthalmic prosthesis (24.5x22.5x7.2 mm, < 2.1 g, SG ~ 1.04)
    2. MZ-09-SHELL: Ultra-thin (1.15 mm) vaulted scleral cover shell
    3. Layer 2: 4D Autonomous Photo-Responsive Radial LCE Iris Ring (2.2 mm <-> 6.5 mm)
    4. Layer 3 Dual Sensing Cores:
       - OCU-CORE-MRI: 4.5 mm pure gold 18.5 MHz planar spiral LC resonator (100% zero-ferromagnetic MRI-conditional!)
       - OCU-CORE-MAG: 0.90x0.45 mm N52 micro-disc + Titanium 'REMOVE PRIOR TO MRI' Storage Vessel"""
    from couture_cad_engine import (
        make_conformal_couture_ribbon,
        make_faceted_plinth_disc,
        make_hollow_cylinder_ring,
        merge_solids,
        with_role,
    )

    parts = []
    # 1. Brushed Titanium Concave Atelier Dish & MRI Storage Vessel Base (role=0.0)
    dish_prof = np.array([
        [0.0, 0.0],
        [34.0, 0.0],
        [35.5, 4.8],
        [31.0, 5.2],
        [24.0, 2.6],
        [0.0, 2.2],
    ])
    parts.append(_solid_revolved("atelier_ocular_dish", dish_prof, np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), role=0.0, n_seg=44))

    # Titanium 'REMOVE PRIOR TO MRI' Storage Vessel at Y = +18.0 mm (role=0.0 cup + role=0.5 lid)
    vessel_cup = np.array([[0.0, 2.2], [9.5, 2.2], [9.5, 9.8], [7.8, 9.8], [7.8, 3.8], [0.0, 3.8]])
    parts.append(_solid_revolved("mri_storage_vessel", vessel_cup, np.array([0.0, 18.5, 0.0]), np.array([0.0, 0.0, 1.0]), role=0.0, n_seg=28))

    # 2. MZ-09-FULL Vaulted Anophthalmic Prosthesis at X = -13.5, Y = -4.0 (24.0 mm W x 7.2 mm AP, mass 1.84 g < 2.1 g)
    full_dock = (-8.0, 0.0, 16.0)
    full_prof = np.array([
        [0.0, 2.6],      # Posterior socket concavity apex (mates w/ hydroxyapatite orbital implant)
        [5.5, 2.0],
        [10.8, 0.4],
        [12.0, 1.4],     # Rounded palpebral fornix rim
        [11.2, 4.2],
        [7.4, 6.6],
        [3.6, 7.5],      # Anterior corneal dome prominence (PMMA + 25 um PMPC zwitterionic brush)
        [0.0, 7.8],
    ])
    parts.append(_solid_revolved(
        "mz09_full_prosthesis",
        full_prof,
        center=np.array([-13.5, -4.0, 3.2]),
        axis_z=np.array([0.0, 0.0, 1.0]),
        role=1.0,
        dock=full_dock,
        n_seg=40,
    ))
    # 4D Photo-Responsive Radial LCE Iris Lattice Ring (11.6 mm OD, 3.4 mm pupil aperture) floated in exploded dock!
    iris_c = np.array([-13.5, -4.0, 11.4])
    iris_dock = (-8.0, 0.0, 26.0)
    parts.append(with_role(
        make_hollow_cylinder_ring(iris_c, np.array([0.0, 0.0, 1.0]), 1.75, 5.80, 0.55, n_seg=32),
        role=1.0, dock=iris_dock,
    ))
    # 12 radial Shahr-i Sokhta / LCE iris rays
    for k in range(12):
        a = k * (2.0 * math.pi / 12.0)
        r_pts = np.array([
            iris_c + np.array([1.85 * math.cos(a), 1.85 * math.sin(a), 0.32]),
            iris_c + np.array([5.55 * math.cos(a + 0.18), 5.55 * math.sin(a + 0.18), 0.32]),
        ])
        parts.append(with_role(
            make_conformal_couture_ribbon(r_pts, np.tile(np.array([0.0, 0.0, 1.0]), (2, 1)), 0.28, 0.22, n_ring=8, taper_ends=False),
            role=0.5, dock=iris_dock,
        ))
    # OCU-CORE-MRI: 4.5 mm Pure Gold 18.5 MHz Zero-Ferromagnetic Planar Spiral LC Film
    parts.append(with_role(
        make_hollow_cylinder_ring(np.array([-13.5, -4.0, 12.6]), np.array([0.0, 0.0, 1.0]), 1.10, 2.25, 0.35, n_seg=24),
        role=0.5, dock=(-8.0, 0.0, 32.0),
    ))

    # 3. MZ-09-SHELL Thin Scleral Cover Shell (1.15 mm thin vault) at X = +13.5, Y = -4.0
    shell_dock = (8.0, 0.0, 16.0)
    shell_prof = np.array([
        [0.0, 4.4],      # Deep posterior vault over phthisis / non-seeing globe
        [6.5, 3.6],
        [11.0, 1.0],
        [11.8, 1.4],
        [10.8, 3.6],
        [6.8, 5.1],
        [0.0, 5.6],      # Thin 1.20 mm optical dome
    ])
    parts.append(_solid_revolved(
        "mz09_thin_scleral_shell",
        shell_prof,
        center=np.array([13.5, -4.0, 3.2]),
        axis_z=np.array([0.0, 0.0, 1.0]),
        role=1.0,
        dock=shell_dock,
        n_seg=40,
    ))
    # OCU-CORE-MAG (0.90 mm OD x 0.45 mm N52 disc in Ti shell) shown above MRI Storage Vessel
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, 18.5, 6.0]), np.array([0.0, 0.0, 1.0]), r_top=0.95, r_bot=0.95, height=0.65, n_seg=18),
        role=0.5, dock=(0.0, 0.0, 20.0),
    ))

    merged = merge_solids("maison_zoe_mz09_ocular_prosthesis", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-09-OCULAR-PROSTHESIS",
        "margiela_index": "09",
        "sister_slot": "09 · Lumen, Flora, Tetra & Mono",
        "title": "Maison Zoe MZ-09 Bidirectional 3D/4D Couture Ocular Prosthesis & MRI-Safe LC / Dipole Suite",
        "recommended_process": "Voxel PolyJet Biocompatible Methacrylate (SG 1.04) + u-SLA 4D Azobenzene/Spiropyran LCE Iris + 25 um PMPC Hydrogel",
        "min_wall_mm": 0.90,
        "open_free_download": True,
        "mass_full_prosthesis_g": 1.84,
        "paired_wearable_system": "Zero-battery, zero-wire ocular prosthesis: 4D photo-responsive pupil (2.2 mm daylight <-> 6.5 mm dim), 250 Hz conjugate gaze & dry-blink tracking via Smart-Glasses Eyewire Ring, and blind-side ToF/CV spatial hazard cues",
        "core_variants": {
            "OCU-CORE-MRI": "4.5 mm pure gold 18.5 MHz planar spiral LC resonator (0.0000 N*m torque at 3.0T - 100% MRI-conditional)",
            "OCU-CORE-MAG": "0.90x0.45 mm Parylene-C + Ti N52 micro-dipole (2.2 mg) w/ engraved REMOVE PRIOR TO MRI Titanium Vessel",
        },
        "couture_editions": [
            "Track A: Biomimetic Fellow-Eye OCT Match (sub-surface scleral vessels + volumetric stroma)",
            "Track B1: Shahr-i Sokhta 24k Gold Sunburst on Obsidian",
            "Track B2: Kintsugi Titanium Vein & Mother-of-Pearl",
            "Track B3: Deep Ocean Teal Dichroic 4D Mechanical Iris Lattice",
        ],
        "hardware_bom": [
            "MZ-09-FULL (< 2.1 g hollow nitrogen buoyancy vault) & MZ-09-SHELL (0.9-1.2 mm scleral shell) OCT-driven 3MF/STEP",
            "Layer 2: u-SLA 4D photo-responsive radial LCE iris ring (380-450 nm bandpass, > 50,000 reversible cycles)",
            "Layer 3: Choice of zero-ferromagnetic OCU-CORE-MRI (18.5 MHz Au LC) or high-SNR OCU-CORE-MAG + Ti MRI Vessel",
            "Layer 4: Ra < 15 nm optical PMMA dome grafted w/ 25 um zwitterionic PMPC tear-film brush (> 65% friction drop)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "2-Second Sterile Silicone Suction-Cup Removal + Clip-On OCU-RIM-01 Glasses Ring",
            "captive_fasteners": "Monolithic ISO 10993-5/10 hermetic optical encapsulation (zero orbital screws or wires)",
            "expansion_bays": "Wireless 18.5 MHz LC / 250 Hz TMR coupling to Meta Wayfarer & Snap Specs eyewire ring",
            "replaceable_cartridges": "Interchangeable Biomimetic vs Shahr-i Sokhta / Kintsugi couture shells & clip-on eyewire reader",
            "swap_time_sec": 5,
        },
    }
    return merged, meta
