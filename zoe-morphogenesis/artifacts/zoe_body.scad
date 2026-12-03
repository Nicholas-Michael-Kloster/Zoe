// Zoe Morphogenesis (zoe-morphogenesis/v1) - Parametric 4D CAD Source (unit: mm)
// Constitutional Notice: advisory_only=True, clinical_action_authorized=False, Creative Intelligence research sandbox

$fn = 36;

// --- 4D Morphogenetic & Stimulus Parameters ---
stage = 3;
stage_t = 1.000000;
stage_scale = 1.000000;
stim_thermal = 0.800000;
stim_photonic = 0.720000;
stim_hydration = 0.650000;
stim_load_n = 1.600000;
stim_phi = 0.738500;
cranial_scale = 1.000000;
auxetic_theta_deg = -17.998896;
tensegrity_radius_mm = 68.840200;
mni152_span_mm = [137.006, 174.335, 128.433];

module auxetic_reentrant_cell(l_mm = 12.0, h_ratio = 1.6, theta_deg = auxetic_theta_deg, depth_mm = 4.2) {
    w = l_mm * cos(theta_deg);
    h = l_mm * h_ratio;
    dip = l_mm * sin(theta_deg);
    linear_extrude(height = depth_mm, center = true)
        difference() {
            polygon(points = [
                [-w, -0.5 * h],
                [0, -0.5 * h - dip],
                [w, -0.5 * h],
                [w, 0.5 * h],
                [0, 0.5 * h + dip],
                [-w, 0.5 * h]
            ]);
            offset(r = -1.6)
                polygon(points = [
                    [-w, -0.5 * h],
                    [0, -0.5 * h - dip],
                    [w, -0.5 * h],
                    [w, 0.5 * h],
                    [0, 0.5 * h + dip],
                    [-w, 0.5 * h]
                ]);
        }
}

module tensegrity_icosa_core(r_mm = tensegrity_radius_mm, strut_r = 2.8 * stage_scale) {
    s_mm = 0.5 * r_mm;
    for (sz = [-s_mm, s_mm])
        translate([0, 0, sz]) rotate([0, 90, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
    for (sx = [-s_mm, s_mm])
        translate([sx, 0, 0]) rotate([90, 0, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
    for (sy = [-s_mm, s_mm])
        translate([0, sy, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
}

module compliant_flexure_joint(height_mm = 18.0 * stage_scale, width_mm = 22.0 * stage_scale, thick_mm = 9.0 * stage_scale) {
    cube([width_mm, thick_mm, height_mm], center = true);
}

module soft_tendon_limb(side = 1, arm_len_mm = 86.0 * stage_scale) {
    curl = 0.55 + 0.95 * (0.5 * stim_photonic + 0.5 * stim_hydration);
    for (k = [0 : 10]) {
        t = k / 10;
        ang = curl * pow(t, 1.25) * 57.2958;
        translate([side * (tensegrity_radius_mm * 0.9 + arm_len_mm * t * cos(0.42 * ang)),
                   24.0 * stage_scale * sin(ang),
                   24.0 * stage_scale - 18.0 * stage_scale * t])
            sphere(r = (6.0 - 2.2 * t) * stage_scale);
    }
}

module acoustic_resonator_44(major_r = 29.0 * stage_scale * (1.0 + 0.08 * stim_phi), minor_r = 4.6 * stage_scale) {
    for (i = [0 : 43]) {
        a = i * 360 / 44;
        rotate([0, 0, a])
            translate([major_r, 0, 64.0 * stage_scale])
                sphere(r = minor_r * (1.0 + 0.14 * cos(11 * a)));
    }
}

module zoe_4d_body() {
    // Cranial sensor bay anchored to MNI152 span
    translate([0, 0, 115.0 * stage_scale * cranial_scale])
        scale([0.56 * cranial_scale * stage_scale, 0.56 * cranial_scale * stage_scale, 0.56 * cranial_scale * stage_scale])
            resize(mni152_span_mm)
                sphere(r = 50);

    color("#94A3B8") tensegrity_icosa_core();
    color("#F43F5E") acoustic_resonator_44();

    // Auxetic thorax ring of re-entrant cells
    color("#F43F5E")
    for (k = [0 : 7]) {
        rotate([0, 0, k * 45])
            translate([tensegrity_radius_mm * 0.96, 0, 0])
                rotate([90, 0, 90])
                    auxetic_reentrant_cell();
    }

    // Compliant spine flexures
    color("#18B8BF")
    for (s_idx = [-2 : 2]) {
        translate([0, 0, s_idx * 22.0 * stage_scale])
            compliant_flexure_joint();
    }

    // Bilateral soft manipulator limbs
    color("#F8CC30") {
        soft_tendon_limb(1);
        soft_tendon_limb(-1);
    }
}

zoe_4d_body();
