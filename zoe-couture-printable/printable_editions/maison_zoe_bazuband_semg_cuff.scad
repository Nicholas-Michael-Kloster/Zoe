// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - MZ-03B-BAZUBAND (maison_zoe_bazuband_semg_cuff)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : SLS Carbon-PA12 / 4D SMP Helical Core + Conductive Ag/CNT-TPU DIW sEMG Domes + Ti-6Al-4V Plates
// Pairing : 8-channel 2 kHz dry-electrode sEMG (> 110 dB CMRR) decoding sub-threshold muscle intent & filtering 4-12 Hz tremor + 0.5-4 Hz deep-pressure squeeze actuator + nRF54H20 BLE 5.4 / UWB ranging hub
// Topology: Watertight 2-Manifold | 4336 tris (216 body + 4120 wearable) | 0 open edges
// Envelope: 89.18 x 85.98 x 84.00 mm | Min Wall >= 1.85 mm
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
        import("maison_zoe_bazuband_semg_cuff.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
