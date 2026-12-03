"""Standardized Material Testing Baseline Templates (Li & Dai 2006, Ch. 5, 10, 15, 16, 19-23).

Provides ready-to-fill JSON and Markdown laboratory intake schemas for textile, soft-polymer,
4D elastomer, and non-invasive skin/ocular biomechanical characterization so physical bench
measurements feed directly into MechGemma (EDDBMS 5-tuples) and CellGemma (mechano-mimetic
PIEZO1/YAP1/TGFB1 perturbation screening).

Strict Non-Clinical Research Framing:
  advisory_only = True | clinical_action_authorized = False | wet_lab_validation_required = True
"""

from __future__ import annotations

import json
from typing import Any, Dict, List


MATERIAL_TESTING_INSTRUMENTS: List[Dict[str, Any]] = [
    {
        "instrument_id": "KES-FB1",
        "system": "Kawabata Evaluation System for Fabrics (KES-F)",
        "name": "KES-FB1 Tensile and Shear Tester",
        "chapter_ref": "Li & Dai (2006), Ch. 5 & Ch. 16",
        "standard": "KES-F Standard Low-Stress Protocol (F_max = 500 gf/cm = 490.3 N/m)",
        "parameters": [
            {"symbol": "EMT", "name": "Tensile extensibility at 500 gf/cm", "unit": "%", "eddbms_type": "Float", "reference_range": [2.0, 45.0]},
            {"symbol": "LT", "name": "Tensile linearity", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.45, 0.95]},
            {"symbol": "WT", "name": "Tensile energy per unit area", "unit": "J/m^2", "eddbms_type": "Float", "reference_range": [1.5, 35.0]},
            {"symbol": "RT", "name": "Tensile resilience", "unit": "%", "eddbms_type": "Float", "reference_range": [35.0, 88.0]},
            {"symbol": "G", "name": "In-plane shear rigidity", "unit": "gf/(cm*deg)", "eddbms_type": "Float", "reference_range": [0.25, 4.50]},
            {"symbol": "2HG", "name": "Shear hysteresis at 0.5 deg", "unit": "gf/cm", "eddbms_type": "Float", "reference_range": [0.20, 6.00]},
            {"symbol": "2HG5", "name": "Shear hysteresis at 5.0 deg", "unit": "gf/cm", "eddbms_type": "Float", "reference_range": [0.50, 12.00]},
        ],
    },
    {
        "instrument_id": "KES-FB2",
        "system": "Kawabata Evaluation System for Fabrics (KES-F)",
        "name": "KES-FB2 Pure Bending Tester",
        "chapter_ref": "Li & Dai (2006), Ch. 5 & Ch. 19",
        "standard": "Curvature sweep K in [-2.5, +2.5] cm^-1",
        "parameters": [
            {"symbol": "B", "name": "Bending rigidity per unit width", "unit": "gf*cm^2/cm", "eddbms_type": "Float", "reference_range": [0.01, 0.85]},
            {"symbol": "2HB", "name": "Bending moment hysteresis", "unit": "gf*cm/cm", "eddbms_type": "Float", "reference_range": [0.005, 0.60]},
        ],
    },
    {
        "instrument_id": "KES-FB3",
        "system": "Kawabata Evaluation System for Fabrics (KES-F)",
        "name": "KES-FB3 Lateral Compression Tester",
        "chapter_ref": "Li & Dai (2006), Ch. 16 & Ch. 17 (van Wyk Law)",
        "standard": "Platen area 2 cm^2, P_max = 50 gf/cm^2 (4.90 kPa)",
        "parameters": [
            {"symbol": "LC", "name": "Compression linearity", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.25, 0.80]},
            {"symbol": "WC", "name": "Compressional energy", "unit": "J/m^2", "eddbms_type": "Float", "reference_range": [0.05, 1.80]},
            {"symbol": "RC", "name": "Compressional resilience", "unit": "%", "eddbms_type": "Float", "reference_range": [30.0, 78.0]},
            {"symbol": "T0", "name": "Thickness at 0.5 gf/cm^2 (49 Pa)", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.20, 4.50]},
            {"symbol": "Tm", "name": "Thickness at 50 gf/cm^2 (4.90 kPa)", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.12, 3.20]},
        ],
    },
    {
        "instrument_id": "KES-FB4",
        "system": "Kawabata Evaluation System for Fabrics (KES-F)",
        "name": "KES-FB4 Surface Friction and Roughness Tester",
        "chapter_ref": "Li & Dai (2006), Ch. 10 & Ch. 23 (Asymmetric Friction)",
        "standard": "10-piano-wire contactor under 50 gf normal load; inner (skin) vs outer face",
        "parameters": [
            {"symbol": "MIU_in", "name": "Inner skin-side mean coefficient of friction", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.04, 0.65]},
            {"symbol": "MIU_out", "name": "Outer environment-side mean coefficient of friction", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.15, 0.85]},
            {"symbol": "MMD", "name": "Mean deviation of MIU", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.005, 0.080]},
            {"symbol": "SMD", "name": "Geometrical surface roughness", "unit": "um", "eddbms_type": "Float", "reference_range": [0.8, 18.0]},
        ],
    },
    {
        "instrument_id": "KES-YN1-G2",
        "system": "Kawabata Yarn & Single-Fiber Testers (KES-YN1 / KES-G2)",
        "name": "Single-Yarn Compression, Bending & Torsion Suite",
        "chapter_ref": "Li & Dai (2006), Ch. 16 & Ch. 18 (Choi Jamming & Prickle Buckling)",
        "standard": "Single-yarn diametral compression + protruding-end Euler buckling",
        "parameters": [
            {"symbol": "E_fiber", "name": "Fiber longitudinal Young modulus", "unit": "GPa", "eddbms_type": "Float", "reference_range": [0.5, 18.0]},
            {"symbol": "d_fiber", "name": "Mean fiber diameter", "unit": "um", "eddbms_type": "Float", "reference_range": [10.0, 42.0]},
            {"symbol": "l_protrude", "name": "Mean protruding fiber end length", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.5, 4.0]},
            {"symbol": "phi_jam", "name": "Critical fiber packing jamming fraction", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.52, 0.78]},
        ],
    },
    {
        "instrument_id": "FAST-1-4",
        "system": "CSIRO Fabric Assurance by Simple Testing (FAST)",
        "name": "FAST-1 Compression, FAST-2 Cantilever Bending, FAST-3 Extension, FAST-4 Dimensional Stability",
        "chapter_ref": "Li & Dai (2006), Ch. 5 & Ch. 15",
        "standard": "CSIRO FAST Rapid Tailorability & Formability Fingerprint",
        "parameters": [
            {"symbol": "ST", "name": "Surface layer thickness (T_2gf - T_100gf)", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.05, 1.20]},
            {"symbol": "C_bend", "name": "Cantilever bending length", "unit": "mm", "eddbms_type": "Float", "reference_range": [12.0, 40.0]},
            {"symbol": "E100_warp", "name": "Warp extension at 100 gf/cm", "unit": "%", "eddbms_type": "Float", "reference_range": [0.5, 12.0]},
            {"symbol": "EB5", "name": "Bias extension at 5 gf/cm (shear proxy)", "unit": "%", "eddbms_type": "Float", "reference_range": [1.0, 14.0]},
            {"symbol": "RS", "name": "Relaxation shrinkage", "unit": "%", "eddbms_type": "Float", "reference_range": [0.0, 5.0]},
            {"symbol": "HE", "name": "Hygral expansion", "unit": "%", "eddbms_type": "Float", "reference_range": [0.0, 8.0]},
        ],
    },
    {
        "instrument_id": "SHIRLEY-CT-GAMMA",
        "system": "Micro-CT Radon Packing & Shirley Y027A Yarn Abrasion",
        "name": "Radon Sinogram Packing & 3-Parameter Gamma Surface Length Model",
        "chapter_ref": "Li & Dai (2006), Ch. 16 (Radon CT & Gamma Abrasion R^2 = 0.9481)",
        "standard": "X-ray micro-CT sinogram inversion + Shirley reciprocating abrasion cycles-to-break",
        "parameters": [
            {"symbol": "alpha_gamma", "name": "Gamma shape parameter of surface fiber bridge length", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [1.2, 6.5]},
            {"symbol": "beta_gamma", "name": "Gamma scale parameter of surface fiber bridge length", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.2, 3.0]},
            {"symbol": "gamma_shift", "name": "Gamma threshold shift parameter", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.0, 0.8]},
            {"symbol": "N_abrasion", "name": "Shirley reciprocating rubs to yarn break", "unit": "cycles", "eddbms_type": "Float", "reference_range": [120.0, 5000.0]},
        ],
    },
    {
        "instrument_id": "SKIN-IN-VIVO-SUITE",
        "system": "Non-Invasive Soft-Tissue Biomechanical Characterization Suite",
        "name": "Cutometer, Twistometer, Durometer, Ballistometer & TUPS Ultrasound Indentometer",
        "chapter_ref": "Li & Dai (2006), Ch. 4, Ch. 8 & Ch. 22 (Zheng & Mak TUPS / Hayes Solution)",
        "standard": "Non-invasive epidermal/dermal/subcutaneous characterization over bony & soft landmarks",
        "parameters": [
            {"symbol": "Uf_cuto", "name": "Cutometer total suction distensibility (R0)", "unit": "mm", "eddbms_type": "Float", "reference_range": [0.15, 1.40]},
            {"symbol": "Ur_Uf", "name": "Cutometer biological elasticity ratio (R7 = Ur/Uf)", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.35, 0.88]},
            {"symbol": "theta_twist", "name": "Twistometer in-plane torsional angle", "unit": "deg", "eddbms_type": "Float", "reference_range": [1.5, 18.0]},
            {"symbol": "shore_OO", "name": "Durometer soft-tissue / elastomer Shore OO hardness", "unit": "Shore_OO", "eddbms_type": "Float", "reference_range": [10.0, 75.0]},
            {"symbol": "CoR_ballisto", "name": "Ballistometer dynamic impact coefficient of restitution", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.25, 0.78]},
            {"symbol": "h_TUPS", "name": "TUPS ultrasound soft-tissue thickness over underlying bone", "unit": "mm", "eddbms_type": "Float", "reference_range": [1.2, 38.0]},
            {"symbol": "E_Hayes", "name": "Hayes finite-thickness effective Young modulus", "unit": "kPa", "eddbms_type": "Float", "reference_range": [4.5, 180.0]},
            {"symbol": "C10_MR", "name": "Mooney-Rivlin first invariant constant C10", "unit": "kPa", "eddbms_type": "Float", "reference_range": [0.8, 35.0]},
            {"symbol": "C01_MR", "name": "Mooney-Rivlin second invariant constant C01", "unit": "kPa", "eddbms_type": "Float", "reference_range": [0.2, 15.0]},
            {"symbol": "k_perm", "name": "Biot/Mow interstitial hydraulic permeability", "unit": "m^4/(N*s)", "eddbms_type": "Float", "reference_range": [1e-16, 5e-14]},
        ],
    },
    {
        "instrument_id": "INSTRON-4D-ELASTOMER",
        "system": "Instron CRE Uniaxial/Biaxial & 4D Hygro/Thermo-Responsive Bench",
        "name": "Constant-Rate-of-Extension Hyperelastic & 4D Bilayer Curvature Protocol",
        "chapter_ref": "Maison Zoe Carbon v5.0 + Li & Dai (2006) Ch. 15 EDDBMS",
        "standard": "ASTM D412 / ISO 37 elastomer cyclic loading + 37 C saline curvature calibration",
        "parameters": [
            {"symbol": "E_4D_active", "name": "Active 4D layer modulus at 37 C", "unit": "MPa", "eddbms_type": "Float", "reference_range": [0.05, 8.0]},
            {"symbol": "E_4D_passive", "name": "Passive structural backing modulus", "unit": "MPa", "eddbms_type": "Float", "reference_range": [0.20, 45.0]},
            {"symbol": "eps_mismatch", "name": "Differential 4D swelling/thermal mismatch strain", "unit": "dimensionless", "eddbms_type": "Float", "reference_range": [0.005, 0.120]},
            {"symbol": "p_clamp_measured", "name": "Measured normal clamping pressure (< 4,230 Pa safety gate)", "unit": "Pa", "eddbms_type": "Float", "reference_range": [150.0, 4200.0]},
        ],
    },
]


def build_material_testing_baseline_json(sample_id: str = "MZ-CARBON-SAMPLE-001") -> Dict[str, Any]:
    """Return a clean, standardized EDDBMS-ready JSON baseline intake packet."""
    eddbms_records: List[Dict[str, Any]] = []
    for inst in MATERIAL_TESTING_INSTRUMENTS:
        for param in inst["parameters"]:
            eddbms_records.append(
                {
                    "instrument_id": inst["instrument_id"],
                    "Name": param["name"],
                    "Symbol": param["symbol"],
                    "Type": param["eddbms_type"],
                    "Value": None,
                    "Unit": param["unit"],
                    "reference_range": param["reference_range"],
                }
            )
    return {
        "schema_id": "zoe-material-testing-baseline/v1",
        "sample_id": sample_id,
        "scientific_reference": (
            "Y. Li & X.-Q. Dai (Eds.), Biomechanical Engineering of Textiles and Clothing, "
            "Woodhead Publishing / CRC Press / The Textile Institute, 2006 (ISBN 978-1-84569-052-6)."
        ),
        "capillary_perfusion_ceiling_pa": 4230.0,
        "capillary_perfusion_ceiling_mmhg": 31.73,
        "eddbms_tuple_schema": ["Name", "Symbol", "Type", "Value", "Unit"],
        "instruments": MATERIAL_TESTING_INSTRUMENTS,
        "eddbms_blank_records": eddbms_records,
        "constitutional": {
            "advisory_only": True,
            "executed": False,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
        },
    }


def build_material_testing_baseline_markdown(sample_id: str = "MZ-CARBON-SAMPLE-001") -> str:
    """Render a printable, laboratory-ready Markdown intake checklist (zero U+2014 em dashes)."""
    lines = [
        "# Zoe Collaborative Research Partner -- Material Testing Baseline Intake Sheet",
        "",
        f"- **Schema:** `zoe-material-testing-baseline/v1` | **Sample ID:** `{sample_id}`",
        "- **Primary Reference:** Y. Li & X.-Q. Dai (Eds.), *Biomechanical Engineering of Textiles and Clothing*, Woodhead Publishing / CRC Press, 2006.",
        "- **Capillary Perfusion Safety Ceiling:** `p_N < 4,230 Pa` (`< 32 mmHg` Starling arteriolar capillary threshold).",
        "- **Governance:** Non-clinical computational research intake only (`advisory_only=True`, `clinical_action_authorized=False`, `wet_lab_validation_required=True`).",
        "",
        "## EDDBMS 5-Tuple Intake Tables (`Name, Symbol, Type, Value, Unit`)",
        "",
    ]
    for inst in MATERIAL_TESTING_INSTRUMENTS:
        lines.append(f"### {inst['instrument_id']} -- {inst['name']}")
        lines.append(f"- **System:** {inst['system']} ({inst['chapter_ref']})")
        lines.append(f"- **Protocol:** {inst['standard']}")
        lines.append("")
        lines.append("| Symbol | Parameter Name | Unit | Reference Range | Measured Value |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for p in inst["parameters"]:
            lo, hi = p["reference_range"]
            lines.append(f"| `{p['symbol']}` | {p['name']} | `{p['unit']}` | `{lo} .. {hi}` | `__________` |")
        lines.append("")
    lines.append("## Downstream Pipeline Integration")
    lines.append("1. Save populated values to JSON (`build_material_testing_baseline_json`) and ingest via `MechGemmaSurrogate.from_eddbms_records(...)`.")
    lines.append("2. Verify unilateral contact pressure `p_N < 4,230 Pa`, asymmetric shear `MIU_in < MIU_out`, and fiber prickle `P_E < 0.75 mN`.")
    lines.append("3. Pass decoded `(p_N, tau_T, P_E)` into `MechanoMimeticTransducer` to generate rigid 5-block `google/cellgemma-e4b` perturbation prompts with external Kloster `Phi_4(p)` calibration.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(json.dumps(build_material_testing_baseline_json(), indent=2)[:800])
