// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - MZ-A4-ARM-HAND (maison_zoe_arm_dmanus5_module)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : DMLS Ti-6Al-4V Sculpted Hand + Champagne-Gold PVD Stabilizer Rings & Kinetic Cuff
// Pairing : Printable sculpted 5-fingered hand with precision phalanx docking grooves + 4 interlocking stabilizer/Hall-flux calibration rings & kinetic wrist cuff
// Topology: Watertight 2-Manifold | 28142 tris (13862 body + 14280 wearable) | 0 open edges
// Envelope: 129.41 x 83.65 x 258.51 mm | Min Wall >= 2.2 mm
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
        import("maison_zoe_arm_dmanus5_module.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
