// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - MZ-06-CERVICAL-YOKE (maison_zoe_cervical_clavicle_yoke)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : DMLS Ti-6Al-4V Neck Saddle + Champagne-Gold Clavicle Wings & Acromial Rings
// Pairing : Surface-molded cervical saddle collar interlocked with bifurcated S-curved clavicle wings & acromial shoulder rings (mates directly with MZ-A1 & MZ-05)
// Topology: Watertight 2-Manifold | 6304 tris (1232 body + 5072 wearable) | 0 open edges
// Envelope: 391.82 x 150.16 x 80.90 mm | Min Wall >= 2.4 mm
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
        import("maison_zoe_cervical_clavicle_yoke.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
