// Zoe Easily-Formed Logarithmic Acoustic Waveguide Shell ("Not-An-Ear" Canal)
// Open-Source Educational & Benchtop Prototype (medical_device_cleared = false)
// Units: millimeters | Zero support-material overhangs (< 45 deg flare)

$fn = 72;

profile = [
  [10.0, 0.0], [36.0, 0.0], [36.0, 6.0], [30.0, 8.5],
  [27.5, 16.0], [26.2, 24.0], [27.0, 32.0], [29.0, 38.0],
  [27.0, 40.5], [23.2, 40.5], [21.2, 38.0],
  [17.2, 32.0], [12.6, 25.0], [8.8, 18.0], [6.4, 13.0],
  [6.0, 7.0], [10.0, 4.0]
];

module zoe_acoustic_horn() {
  rotate_extrude(angle = 360)
    polygon(points = profile);
}

zoe_acoustic_horn();
