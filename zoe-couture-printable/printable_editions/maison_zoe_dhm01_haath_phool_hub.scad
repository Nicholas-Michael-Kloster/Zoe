// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - DHM-01-HAATH-PHOOL (maison_zoe_dhm01_haath_phool_hub)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : u-LPBF Ti-6Al-4V ELI + 18k Gold PVD + 4D Micro-DLP LCE Ring Sleeves (Tg = 33 C) + 4-Sector 4D MAE
// Pairing : Reconstructs 21-DoF finger kinematics & ASL fingerspelling at 200 Hz with zero finger batteries via 5 orthogonal N52 + LC-resonant rings (11.2 - 14.8 MHz) read by the 18 mm DHM-01 dorsal medallion
// Topology: Watertight 2-Manifold | 5316 tris (600 body + 4716 wearable) | 0 open edges
// Envelope: 88.80 x 120.89 x 27.29 mm | Min Wall >= 1.3 mm
// Framing : advisory_only=True, clinical_action_authorized=False, cure_claim=False
// ============================================================================

// --- User-Editable Sculptor & Wearable Docking Parameters ---
scale_factor               = 1.00;   // 1.00 = canonical 1:1 (or 4.00 on MZ-A0 1:4 atelier sculpture)
xy_ergonomic_fit           = 1.00;   // Custom anatomical / ring / cuff radial fit
z_proportion_scale         = 1.00;   // Axial anatomical proportion scale
wearable_dock_clearance_mm = 0.20;   // Precision slip-fit tolerance between body part & wearable
phalanx_ring_id_mm         = 17.30;  // US Size 7 canonical ring ID (US 4 = 14.8 .. US 13 = 22.2)
hall_fiducial_pocket_mm    = 2.55;   // N52 Hall-flux calibration fiducial seat diameter
torx_m3_bore_mm            = 3.20;   // ISO M3 clearance bore for single-tool Torx T5 fasteners

module maison_zoe_sculptor_assembly() {
    ring_ratio = (phalanx_ring_id_mm / 17.30);
    fit = xy_ergonomic_fit * (1.0 + (wearable_dock_clearance_mm - 0.20) / 100.0);
    scale([scale_factor * fit, scale_factor * fit, scale_factor * z_proportion_scale])
        import("maison_zoe_dhm01_haath_phool_hub.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
