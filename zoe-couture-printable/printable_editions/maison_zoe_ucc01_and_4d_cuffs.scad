// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - UCC-01-DUAL-TRACK-KIT (maison_zoe_ucc01_and_4d_cuffs)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : u-LPBF Ti-6Al-4V ELI (15 um layers, 720 C vacuum anneal, Ra < 0.2 um) + Multi-Material 4D Micro-DLP (Tg = 34.5 C)
// Pairing : Complete Phase 1 perioral manufacturing plate: shared 3.20x1.65 mm UCC-01 cartridge, Track A 4.20 mm pierced threadless tops w/ 0.45 mm bent pins, and Track B CUFF-S/M/L non-pierced 4D cuffs in both 22 C as-printed and 35 C recovered states
// Topology: Watertight 2-Manifold | 10128 tris (384 body + 9744 wearable) | 0 open edges
// Envelope: 76.00 x 76.00 x 14.10 mm | Min Wall >= 0.15 mm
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
        import("maison_zoe_ucc01_and_4d_cuffs.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
