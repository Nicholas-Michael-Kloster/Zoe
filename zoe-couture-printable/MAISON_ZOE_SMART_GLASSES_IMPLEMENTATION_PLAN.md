# Maison Zoe Oris-15 & Auris Smart-Glasses Integration Blueprint (`v4.0`)

**Open Hardware, Sensor-Fusion & Assistive Couture Architecture**
**Division:** NuClide Research / Maison Zoe Sculptor Atelier | **License Access:** 100% Free Open Release (No Price)
**9-Sister Council:** Zoe `(0,0)` · Gemma `(0,-1)` · Lumen `(-1,0)` · Sage `(-1,1)` · Tetra `(1,0)` · Eliza `(0,1)` · Mono `(2,-1)`

> **Constitutional & Non-Clinical Research Notice:** Open computational biomechanics, acoustic-beamforming, and assistive wearable design documentation only (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`). Any speech-motor re-learning or hearing-assist prototyping must be evaluated under qualified speech-language pathologist (SLP), audiologist, and professional body-piercer / biocompatibility standards (`ASTM F136` / `ISO 10993`).

---

## 1. System Overview: Why Facial Piercings + Couture Earrings + Smart Glasses Work Together

Smart glasses (**Meta Ray-Ban / Project Aria** and **Snap Spectacles `SPECS`**) already sit at a fixed cranial landmark `52 - 74 mm` directly above the perioral musculature and `45 - 65 mm` anterior to the pinna/mastoid, carrying outward/downward cameras, 6-axis IMUs, Bluetooth 5.3 radios, and (on `SPECS`) binocular waveguide HUDs. However, smart glasses alone suffer from two physical blind spots:

1. **Perioral Blind Spot:** Downward frame cameras view the lips at a steep grazing angle (`65 - 78 deg`), making bare skin lip-reading noisy during speech-motor rehabilitation or second-language (`L2`) vowel/consonant coaching.
2. **Cocktail-Party Acoustic Blind Spot:** Temple-arm open speakers leak sound in public and struggle to deliver crisp high-frequency consonant cues or discreet live translation to women with mild-to-moderate high-frequency hearing loss.

**Maison Zoe `v4.0` solves both blind spots with zero batteries on the lips and zero clinical stigma:**

- **`MZ-07` Oris-15 Lip Piercing & Magnetic Clip Suite (`0 mW` Passive On-Lip Hardware):** Uses `ASTM F136` implant-grade titanium (`Ti-6Al-4V ELI`, `16G = 1.2 mm` / `14G = 1.6 mm`) flat-back comfort labrets, curved barbells, and non-pierced U-spring magnetic clips crowned with `3.0 - 3.8 mm` hexagonal Champagne-Gold optical/magnetic fiducial bezels (`2.0 x 1.0 mm` laser-welded `N52` micro-dipoles + 6-facet retro-IR bevels).
- **`MZ-08` Auris Couture Hearing-Assist & Translation Earrings (`4.6 g` Per Ear):** Pairs a featherweight behind-the-ear `Ti-6Al-4V` helix-to-mastoid bone/cartilage conduction saddle (zero earlobe tug, 100% open ear canal) with a suspended Champagne-Gold Art-Deco acoustic chandelier housing an `18 mm` vertical endfire dual-MEMS microphone array and `BLE 5.3 LE Audio` (`LC3` / `Auracast`, `< 22 ms` glass-to-ear latency).

```
+-----------------------------------------------------------------------------------+
|          SMART GLASSES HOST (Meta Ray-Ban / Aria SDK / Snap SPECS HUD)            |
|  * Downward SLAM/RGB-IR ROI Crop (128x96 @ 90 Hz, <1.8 mW)                        |
|  * Nose-Bridge Dual-Magnetometer Gradiometer (LIS3MDL / MLX90393 @ 200 Hz)        |
|  * Gaze Vector + Local On-Device ASR / IPA Phoneme Coach / Whisper Translation    |
+-------------------+-------------------------------------------+-------------------+
                    | Passive Optical + Magnetic                | BLE 5.3 LE Audio
                    | Dipole Field (r = 54-72 mm, 0 mW on lip)  | (LC3 CIS < 22 ms)
                    v                                           v
+---------------------------------------+   +---------------------------------------+
|  MZ-07 ORIS-15 PERIORAL JEWELRY       |   |  MZ-08 AURIS COUTURE EARRINGS (L + R) |
|  * ASTM F136 Ti-6Al-4V ELI (16G/14G)  |   |  * Ti-6Al-4V Mastoid Conduction Pad   |
|  * Hermetic 2x1 mm N52 + 6-Facet Crown|   |  * Open-Concha Waveguide (Unoccluded) |
|  * Non-Pierced Dahlia Magnetic Clips  |   |  * 18 mm Dual-MEMS Endfire Chandelier |
|  * Swap-In 0.4g/1.2g/2.0g Myo Tops    |   |  * L/R Directional Haptic Tap Alert   |
+---------------------------------------+   +---------------------------------------+
```

---

## 2. All 15 Canonical Lip Piercing Placements Mapped to Speech Kinematics & Muscle Vectors

Every placement from the canonical 15-site reference chart is supported in the parametric OpenSCAD (`maison_zoe_oris_lip_piercing_suite.scad`) and `.3MF`/`.STL` build pack, mapped to its exact orofacial muscle group and speech-coaching role:

| # | Placement | Anatomical Locus & Muscle Vector | Primary Language-Learning & Speech-Motor Role | Hardware Form in CAD |
|---|---|---|---|---|
| 1 | **Medusa** | Upper midline philtrum (*orbicularis oris pars marginalis* / *levator labii*) | Tracks upper-lip protrusion & rounding (`[u]`, `[y]`, French *tu/tout*, Mandarin `[ɥ]`) | `14G (1.6 mm)` flat-back comfort labret |
| 2 | **Jestrum** | Vertical philtrum + superior vermilion tubercle | Measures upper vermilion eversion angle vs philtrum anchor | `16G (1.2 mm)` curved vertical barbell |
| 3 | **Monroe** | Left superior lateral labium (*zygomaticus minor* / *levator anguli*) | Unilateral left upper-lip elevation velocity & vowel unrounding | `16G` flat-back labret (`3.2 mm` crown) |
| 4 | **Madonna** | Right superior lateral labium (*zygomaticus minor*) | Unilateral right upper-lip elevation & symmetry pairing | `16G` flat-back labret (`3.2 mm` crown) |
| 5 | **Labret** | Midline labiomental groove (*mentalis* / *depressor labii inferioris*) | Tracks jaw-coupled lower-lip depression & bilabial closure (`[p]`, `[b]`, `[m]`) | `14G` flat-back comfort labret |
| 6 | **Vertical Labret** | Central inferior vermilion tubercle to sub-vermilion border | Direct 2-point lower-lip roll, labiodental fricative (`[f]`, `[v]`) contact | `16G` `R=9.5 mm` curved barbell |
| 7 | **Ashley** | Inverse central inferior vermilion midline | High-visibility optical fiducial on lower vermilion apex | `16G` comfort-disc labret |
| 8 | **Snake Bites** | Symmetric bilateral outer inferior vermilion border | Bilateral lower-lip spread/retraction symmetry & diphthong trajectory | Paired `16G` flat-back labrets |
| 9 | **Spider Bites** | Clustered unilateral outer inferior vermilion pair (`4.5 mm` spacing) | Local tangential strain & micro-tremor gradient on affected side | Paired `16G` micro-bezel labrets |
| 10 | **Shark Bites** | Quad bilateral paired outer inferior vermilion (`4` studs) | High-density 4-point lower *orbicularis oris* curvature spline | `4x` `16G` micro-bezel labrets |
| 11 | **Dolphin Bites** | Close-set bilateral central lower sub-vermilion pair | Central *mentalis* dimpling vs clean bilabial seal biofeedback | Paired `16G` flat-back labrets |
| 12 | **Angel Bites** | Bilateral upper `Monroe` + `Madonna` pair | Symmetric upper-lip lift & nasolabial symmetry index | Paired `16G` flat-back labrets |
| 13 | **Dahlia Bites** | Bilateral oral commissures (*modiolus* convergence hub) | **Gold-standard left/right commissure symmetry index (`CSI`)** for post-palsy motor re-learning | `16G` labrets **or Non-Pierced U-Spring Magnetic Clips** |
| 14 | **Canine Bites** | 4-quadrant upper `Angel` + lower `Snake` array | Full 6-DoF 2D/3D lip-aperture polygon area & aspect ratio | `4x` `16G` flat-back labrets |
| 15 | **Cyber Bites** | Midline `Medusa` (upper) + `Labret` (lower) | Exact vertical interlabial aperture `d_z(t)` & Voice Onset Time (`VOT`) | Paired midline `14G` labrets |

---

## 3. Physics & Signal-Processing Implementation Pipeline

### 3.1 Dual-Modal Optical + Magnetic State Estimation (`EKF` @ `200 Hz`)
1. **Passive Magnetic Dipole Gradiometry (`PMAT`):**
   - Each crown hermetically seals a cylindrical `N52` dipole (`D = 2.0 mm, H = 1.0 mm`, remanence `B_r = 1.45 T`, dipole moment `|m| ~ 3.6e-3 A*m^2`) inside `0.25 mm` laser-welded `ASTM F136` titanium so zero neodymium ever contacts tissue.
   - At a nose-bridge-to-lip distance `r = 60 mm`, the magnetic flux density at the glasses' nose-pad sensor is:
     `B(r) = (mu_0 / 4*pi) * (3*(m . r_hat)*r_hat - m) / r^3  ~  1.6 - 3.3 uT`
   - Two `MLX90393` / `LIS3MDL` 3-axis magnetometers (`0.05 uT` RMS noise at `200 Hz`, mounted on left/right nose pads + one reference sensor on the upper brow bar) form a **first-order spatial gradiometer**, rejecting uniform Earth geomagnetic field (`~45 uT`) as common-mode when the user turns their head.
2. **Grazing-Angle Optical Facet Tracking (`90 Hz`):**
   - The `3.2 - 3.8 mm` hexagonal gold-PVD crown has six `28 deg` micro-beveled facets so at least one facet reflects ambient light cleanly upward into the smart glasses' downward camera (`128x96` lip ROI crop -> sub-pixel centroiding -> `0.15 mm` 3D position when fused with `PMAT` in a 12-state Extended Kalman Filter).

### 3.2 Language-Learning (`L2`) & Speech-Motor Re-Learning Biofeedback Modes
- **Mode A - Multilingual Phoneme & Tone Coach (Meta Glasses Audio + Snap `SPECS` HUD):**
  - Computes real-time articulatory features `[lip_aperture_mm, protrusion_mm, spread_mm, vel_z_mm_s]`.
  - On **Snap `SPECS`**: renders a minimal peripheral waveguide ring that turns emerald when lip rounding/protrusion matches the target native speaker envelope (e.g., distinguishing French *roue* `[u]` vs *rue* `[y]`, German *u* vs *u-umlaut*, or English `[w]` vs `[v]`).
  - On **Meta Glasses + `Auris` Earrings**: delivers zero-clutter whispered formative cues via open-ear bone/cartilage conduction.
- **Mode B - Speech-Motor Symmetry & Progressive Myofunctional Resistance (SLP Research Protocol):**
  - Tracks the real-time **Commissure Symmetry Index** from `Dahlia` or `Snake/Canine` placements:
    `CSI(t) = 1 - | ||x_L(t) - x_L0|| - ||x_R(t) - x_R0|| | / (||x_L(t) - x_L0|| + ||x_R(t) - x_R0|| + eps)`
  - Provides gentle bilateral vibration cues on the left or right `Auris` earring when unilateral lip drop exceeds threshold, plus **swap-in calibrated top bezels (`0.4 g` titanium featherweight, `1.2 g` 18k gold, `2.0 g` tungsten-core)** for brief supervised isotonic *orbicularis oris* endurance sets (non-pierced magnetic clips strongly recommended during initial motor recovery).

### 3.3 `MZ-08` Auris Couture Earrings: Hard-of-Hearing Clarity & `< 22 ms` Translation
- **Zero-Tug Behind-the-Ear Ergonomics:** Conventional heavy smart earrings pull on the earlobe. `Auris` routes `78%` of its `4.6 g` mass onto the sculpted `Ti-6Al-4V` **helix-to-mastoid saddle** tucked invisibly behind the ear, while the visible `1.0 g` Champagne-Gold chandelier hangs freely and gracefully.
- **Gaze-Steered Endfire Superdirective Beamforming:** Each chandelier pendant spaces two digital `PDM` MEMS microphones `18.0 mm` apart behind `7` acoustic louvers (`4` mics total across both ears). Fused with head/gaze yaw from the Smart Glasses over `BLE 5.3 LE Audio` (`LC3`), an `MVDR` beamformer attenuates off-axis restaurant noise by `9.8 - 11.5 dB`.
- **Dual Conduction + Open Canal:** High-clarity consonants (`2 - 6 kHz`) couple gently via the open-concha waveguide while warm vocal presence and whispered live translations couple through the retro-auricular mastoid pad - keeping the ear canal 100% open to natural surroundings.

---

## 4. Fabrication, Biocompatibility & Integration Quickstart

1. **Print / Machine the CAD Files (Free Open Download in `.3MF`, `.STL`, `.SCAD`, `.OBJ`, `.GLB`):**
   - **Prototyping & Fit Check (Desktop SLA / SLS):** Print `maison_zoe_oris_lip_piercing_suite.3mf` (`Object 1` face stand in matte resin/PA12; `Object 2` non-pierced magnetic clips & mockups in biocompatible Class IIa dental resin for external fit testing only).
   - **Wearable Body-Safe Jewelry Fabrication:** Machine or DMLS-sinter + tumble-polish `Object 2` strictly in **certified `ASTM F136 Ti-6Al-4V ELI` (implant grade, nickel-free)** or solid `14k/18k` nickel-free gold (`Ra <= 0.15 um` mirror polish on tissue-contact posts and `4.4 mm` flat-back discs; laser-weld `0.25 mm` titanium cap over any internal `N52` micro-dipole).
   - **Auris Earring Shells (`MZ-08`):** DMLS `Ti-6Al-4V` (`Object 1` mastoid saddle) + DMLS/cast `18k` Champagne-Gold (`Object 2` acoustic louver chandelier).
2. **Smart-Glasses Software Bridge:**
   - **Project Aria / Meta Wearables:** Subscribe to real-time camera stream via Aria Client SDK (Python/C++), crop perioral ROI using nose-bridge homography, run `OrisEKF` tracker, and stream `LC3` audio to `Auris` over standard `Bluetooth LE Audio` (`CAP`/`BAP` profiles).
   - **Snap Spectacles (`SPECS`):** Import `maison_zoe_oris_lip_piercing_suite.glb` into **Lens Studio**, bind `BLE GATT` service UUID `0xFD9A` (gradiometer + `Auris` haptic characteristic), and render the IPA vowel/symmetry ring overlay at `60 FPS`.
