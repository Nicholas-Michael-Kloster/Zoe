// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - GLASS-POD-01 (maison_zoe_smart_glasses_bridge_pod)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : SLS Carbon-PA12 / Anodized u-LPBF Ti-6Al-4V Snap Clip (< 7.4 g) + 4-Layer Polyimide Flex-PCB
// Pairing : Universal snap-on bridge for Meta Ray-Ban Wayfarer & Snap Specs: 4x 400 Hz nose-bridge TMR sensors + upper geomag reference + Class-D planar rim coils + clip-on 250 Hz MZ-09 orbital reader ring
// Topology: Watertight 2-Manifold | 5184 tris (2000 body + 3184 wearable) | 0 open edges
// Envelope: 122.40 x 13.05 x 40.67 mm | Min Wall >= 0.75 mm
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
        import("maison_zoe_smart_glasses_bridge_pod.stl", convexity=12);
}

maison_zoe_sculptor_assembly();
