// Zoe Cephalopod Embodiment (zoe-cephalopod-embodiment/v1) - Parametric 4D CAD Source (unit: mm, Z-up)
// Constitutional Notice: advisory_only=True, clinical_action_authorized=False, Creative Intelligence research

$fn = 40;

// --- 4D Morphogenetic & Stimulus Controls ---
stage = 3;
stage_t = 1.000000;
growth_scale = 1.000000;
stim_thermal = 0.650000;
stim_photonic = 0.500000;
stim_hydration = 0.400000;
stim_phi = 0.542500;
auxetic_theta_deg = -22.041686;
tensegrity_radius_mm = 67.821000;
cranial_scale = 1.000000;
mni152_span_mm = [137.006, 174.335, 128.433];

module sculpted_profile_section(rx, ry, mod_amp) {
    polygon(points = [
        for (k = [0 : 35])
            let(a = k * 10, rmod = 1.0 + mod_amp * cos(6 * a))
                [rx * rmod * cos(a), ry * rmod * sin(a)]
    ]);
}

module auxetic_reentrant_cell(l_mm = 12.0 * growth_scale, h_ratio = 1.6, theta_deg = auxetic_theta_deg, depth_mm = 4.0) {
    w = l_mm * cos(theta_deg);
    h = l_mm * h_ratio;
    dip = l_mm * sin(theta_deg);
    linear_extrude(height = depth_mm, center = true)
        difference() {
            polygon(points = [
                [-w, -0.5 * h], [0, -0.5 * h - dip], [w, -0.5 * h],
                [w, 0.5 * h], [0, 0.5 * h + dip], [-w, 0.5 * h]
            ]);
            offset(r = -1.5)
                polygon(points = [
                    [-w, -0.5 * h], [0, -0.5 * h - dip], [w, -0.5 * h],
                    [w, 0.5 * h], [0, 0.5 * h + dip], [-w, 0.5 * h]
                ]);
        }
}

module tensegrity_icosa_core(r_mm = tensegrity_radius_mm, strut_r = 2.6 * growth_scale) {
    s_mm = 0.5 * r_mm;
    translate([0, 0, 1190.0 * growth_scale]) {
        for (sz = [-s_mm, s_mm])
            translate([0, 0, sz]) rotate([0, 90, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
        for (sx = [-s_mm, s_mm])
            translate([sx, 0, 0]) rotate([90, 0, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
        for (sy = [-s_mm, s_mm])
            translate([0, sy, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
    }
}

module axial_sculpted_trunk() {
    // Continuous multi-station PCHIP-inspired anatomical hull (pelvis -> waist -> thorax -> neck -> cranium)
    stations = [
        [790, 76, 56], [855, 158, 104], [995, 114, 82], [1190, 148, 106],
        [1335, 178, 92], [1370, 68, 60], [1465, 58, 56], [1575, 70, 90], [1675, 24, 26]
    ];
    for (i = [0 : len(stations) - 2]) {
        z0 = stations[i][0] * growth_scale;
        z1 = stations[i + 1][0] * growth_scale;
        rx0 = stations[i][1] * growth_scale;
        ry0 = stations[i][2] * growth_scale;
        rx1 = stations[i + 1][1] * growth_scale;
        ry1 = stations[i + 1][2] * growth_scale;
        hull() {
            translate([0, 0, z0])
                linear_extrude(height = 1.0)
                    sculpted_profile_section(rx0, ry0, 0.04 * (1 + stim_phi));
            translate([0, 0, z1])
                linear_extrude(height = 1.0)
                    sculpted_profile_section(rx1, ry1, 0.04 * (1 + stim_phi));
        }
    }
}

module zoe_cephalopod_4d_assembly() {
    color("#F43F5E") axial_sculpted_trunk();
    color("#94A3B8") tensegrity_icosa_core();
    color("#18B8BF")
    for (k = [0 : 11]) {
        rotate([0, 0, k * 30])
            translate([150.0 * growth_scale, 0, 1190.0 * growth_scale])
                rotate([90, 0, 90])
                    auxetic_reentrant_cell();
    }
}

zoe_cephalopod_4d_assembly();
