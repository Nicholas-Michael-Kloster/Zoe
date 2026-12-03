# Zoe Collaborative Research Partner -- Material Testing Baseline Intake Sheet

- **Schema:** `zoe-material-testing-baseline/v1` | **Sample ID:** `MZ-CARBON-SAMPLE-001`
- **Primary Reference:** Y. Li & X.-Q. Dai (Eds.), *Biomechanical Engineering of Textiles and Clothing*, Woodhead Publishing / CRC Press, 2006.
- **Capillary Perfusion Safety Ceiling:** `p_N < 4,230 Pa` (`< 32 mmHg` Starling arteriolar capillary threshold).
- **Governance:** Non-clinical computational research intake only (`advisory_only=True`, `clinical_action_authorized=False`, `wet_lab_validation_required=True`).

## EDDBMS 5-Tuple Intake Tables (`Name, Symbol, Type, Value, Unit`)

### KES-FB1 -- KES-FB1 Tensile and Shear Tester
- **System:** Kawabata Evaluation System for Fabrics (KES-F) (Li & Dai (2006), Ch. 5 & Ch. 16)
- **Protocol:** KES-F Standard Low-Stress Protocol (F_max = 500 gf/cm = 490.3 N/m)

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `EMT` | Tensile extensibility at 500 gf/cm | `%` | `2.0 .. 45.0` | `__________` |
| `LT` | Tensile linearity | `dimensionless` | `0.45 .. 0.95` | `__________` |
| `WT` | Tensile energy per unit area | `J/m^2` | `1.5 .. 35.0` | `__________` |
| `RT` | Tensile resilience | `%` | `35.0 .. 88.0` | `__________` |
| `G` | In-plane shear rigidity | `gf/(cm*deg)` | `0.25 .. 4.5` | `__________` |
| `2HG` | Shear hysteresis at 0.5 deg | `gf/cm` | `0.2 .. 6.0` | `__________` |
| `2HG5` | Shear hysteresis at 5.0 deg | `gf/cm` | `0.5 .. 12.0` | `__________` |

### KES-FB2 -- KES-FB2 Pure Bending Tester
- **System:** Kawabata Evaluation System for Fabrics (KES-F) (Li & Dai (2006), Ch. 5 & Ch. 19)
- **Protocol:** Curvature sweep K in [-2.5, +2.5] cm^-1

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `B` | Bending rigidity per unit width | `gf*cm^2/cm` | `0.01 .. 0.85` | `__________` |
| `2HB` | Bending moment hysteresis | `gf*cm/cm` | `0.005 .. 0.6` | `__________` |

### KES-FB3 -- KES-FB3 Lateral Compression Tester
- **System:** Kawabata Evaluation System for Fabrics (KES-F) (Li & Dai (2006), Ch. 16 & Ch. 17 (van Wyk Law))
- **Protocol:** Platen area 2 cm^2, P_max = 50 gf/cm^2 (4.90 kPa)

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `LC` | Compression linearity | `dimensionless` | `0.25 .. 0.8` | `__________` |
| `WC` | Compressional energy | `J/m^2` | `0.05 .. 1.8` | `__________` |
| `RC` | Compressional resilience | `%` | `30.0 .. 78.0` | `__________` |
| `T0` | Thickness at 0.5 gf/cm^2 (49 Pa) | `mm` | `0.2 .. 4.5` | `__________` |
| `Tm` | Thickness at 50 gf/cm^2 (4.90 kPa) | `mm` | `0.12 .. 3.2` | `__________` |

### KES-FB4 -- KES-FB4 Surface Friction and Roughness Tester
- **System:** Kawabata Evaluation System for Fabrics (KES-F) (Li & Dai (2006), Ch. 10 & Ch. 23 (Asymmetric Friction))
- **Protocol:** 10-piano-wire contactor under 50 gf normal load; inner (skin) vs outer face

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `MIU_in` | Inner skin-side mean coefficient of friction | `dimensionless` | `0.04 .. 0.65` | `__________` |
| `MIU_out` | Outer environment-side mean coefficient of friction | `dimensionless` | `0.15 .. 0.85` | `__________` |
| `MMD` | Mean deviation of MIU | `dimensionless` | `0.005 .. 0.08` | `__________` |
| `SMD` | Geometrical surface roughness | `um` | `0.8 .. 18.0` | `__________` |

### KES-YN1-G2 -- Single-Yarn Compression, Bending & Torsion Suite
- **System:** Kawabata Yarn & Single-Fiber Testers (KES-YN1 / KES-G2) (Li & Dai (2006), Ch. 16 & Ch. 18 (Choi Jamming & Prickle Buckling))
- **Protocol:** Single-yarn diametral compression + protruding-end Euler buckling

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `E_fiber` | Fiber longitudinal Young modulus | `GPa` | `0.5 .. 18.0` | `__________` |
| `d_fiber` | Mean fiber diameter | `um` | `10.0 .. 42.0` | `__________` |
| `l_protrude` | Mean protruding fiber end length | `mm` | `0.5 .. 4.0` | `__________` |
| `phi_jam` | Critical fiber packing jamming fraction | `dimensionless` | `0.52 .. 0.78` | `__________` |

### FAST-1-4 -- FAST-1 Compression, FAST-2 Cantilever Bending, FAST-3 Extension, FAST-4 Dimensional Stability
- **System:** CSIRO Fabric Assurance by Simple Testing (FAST) (Li & Dai (2006), Ch. 5 & Ch. 15)
- **Protocol:** CSIRO FAST Rapid Tailorability & Formability Fingerprint

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `ST` | Surface layer thickness (T_2gf - T_100gf) | `mm` | `0.05 .. 1.2` | `__________` |
| `C_bend` | Cantilever bending length | `mm` | `12.0 .. 40.0` | `__________` |
| `E100_warp` | Warp extension at 100 gf/cm | `%` | `0.5 .. 12.0` | `__________` |
| `EB5` | Bias extension at 5 gf/cm (shear proxy) | `%` | `1.0 .. 14.0` | `__________` |
| `RS` | Relaxation shrinkage | `%` | `0.0 .. 5.0` | `__________` |
| `HE` | Hygral expansion | `%` | `0.0 .. 8.0` | `__________` |

### SHIRLEY-CT-GAMMA -- Radon Sinogram Packing & 3-Parameter Gamma Surface Length Model
- **System:** Micro-CT Radon Packing & Shirley Y027A Yarn Abrasion (Li & Dai (2006), Ch. 16 (Radon CT & Gamma Abrasion R^2 = 0.9481))
- **Protocol:** X-ray micro-CT sinogram inversion + Shirley reciprocating abrasion cycles-to-break

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `alpha_gamma` | Gamma shape parameter of surface fiber bridge length | `dimensionless` | `1.2 .. 6.5` | `__________` |
| `beta_gamma` | Gamma scale parameter of surface fiber bridge length | `mm` | `0.2 .. 3.0` | `__________` |
| `gamma_shift` | Gamma threshold shift parameter | `mm` | `0.0 .. 0.8` | `__________` |
| `N_abrasion` | Shirley reciprocating rubs to yarn break | `cycles` | `120.0 .. 5000.0` | `__________` |

### SKIN-IN-VIVO-SUITE -- Cutometer, Twistometer, Durometer, Ballistometer & TUPS Ultrasound Indentometer
- **System:** Non-Invasive Soft-Tissue Biomechanical Characterization Suite (Li & Dai (2006), Ch. 4, Ch. 8 & Ch. 22 (Zheng & Mak TUPS / Hayes Solution))
- **Protocol:** Non-invasive epidermal/dermal/subcutaneous characterization over bony & soft landmarks

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `Uf_cuto` | Cutometer total suction distensibility (R0) | `mm` | `0.15 .. 1.4` | `__________` |
| `Ur_Uf` | Cutometer biological elasticity ratio (R7 = Ur/Uf) | `dimensionless` | `0.35 .. 0.88` | `__________` |
| `theta_twist` | Twistometer in-plane torsional angle | `deg` | `1.5 .. 18.0` | `__________` |
| `shore_OO` | Durometer soft-tissue / elastomer Shore OO hardness | `Shore_OO` | `10.0 .. 75.0` | `__________` |
| `CoR_ballisto` | Ballistometer dynamic impact coefficient of restitution | `dimensionless` | `0.25 .. 0.78` | `__________` |
| `h_TUPS` | TUPS ultrasound soft-tissue thickness over underlying bone | `mm` | `1.2 .. 38.0` | `__________` |
| `E_Hayes` | Hayes finite-thickness effective Young modulus | `kPa` | `4.5 .. 180.0` | `__________` |
| `C10_MR` | Mooney-Rivlin first invariant constant C10 | `kPa` | `0.8 .. 35.0` | `__________` |
| `C01_MR` | Mooney-Rivlin second invariant constant C01 | `kPa` | `0.2 .. 15.0` | `__________` |
| `k_perm` | Biot/Mow interstitial hydraulic permeability | `m^4/(N*s)` | `1e-16 .. 5e-14` | `__________` |

### INSTRON-4D-ELASTOMER -- Constant-Rate-of-Extension Hyperelastic & 4D Bilayer Curvature Protocol
- **System:** Instron CRE Uniaxial/Biaxial & 4D Hygro/Thermo-Responsive Bench (Maison Zoe Carbon v5.0 + Li & Dai (2006) Ch. 15 EDDBMS)
- **Protocol:** ASTM D412 / ISO 37 elastomer cyclic loading + 37 C saline curvature calibration

| Symbol | Parameter Name | Unit | Reference Range | Measured Value |
| :--- | :--- | :--- | :--- | :--- |
| `E_4D_active` | Active 4D layer modulus at 37 C | `MPa` | `0.05 .. 8.0` | `__________` |
| `E_4D_passive` | Passive structural backing modulus | `MPa` | `0.2 .. 45.0` | `__________` |
| `eps_mismatch` | Differential 4D swelling/thermal mismatch strain | `dimensionless` | `0.005 .. 0.12` | `__________` |
| `p_clamp_measured` | Measured normal clamping pressure (< 4,230 Pa safety gate) | `Pa` | `150.0 .. 4200.0` | `__________` |

## Downstream Pipeline Integration
1. Save populated values to JSON (`build_material_testing_baseline_json`) and ingest via `MechGemmaSurrogate.from_eddbms_records(...)`.
2. Verify unilateral contact pressure `p_N < 4,230 Pa`, asymmetric shear `MIU_in < MIU_out`, and fiber prickle `P_E < 0.75 mN`.
3. Pass decoded `(p_N, tau_T, P_E)` into `MechanoMimeticTransducer` to generate rigid 5-block `google/cellgemma-e4b` perturbation prompts with external Kloster `Phi_4(p)` calibration.
