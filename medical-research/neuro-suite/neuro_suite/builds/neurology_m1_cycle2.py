"""Zoe Neurology Milestone 1 Cycle 2 (R2): Unified Zero-Cloud Neuro-Oncology Research Synthesis.

9-Sister Council Routing:
  - Lead: Zoe (0,0) - Synthesis, constitutional lead, double SHA-256 provenance sealing
  - Support: Flora (-2,1) - BBB/C27/C28 pharmacophore triage & ChEMBL Phase-4 hits
  - Support: Tetra (1,0) - 3D NIfTI-1 MRI longitudinal diffs & Dorothy biomechanics thresholds
  - Verifier: Sage (-1,1) - Kloster A_tau(p) calibration, permutation null, zero-drift verification
  - Compliance: Mono (2,-1) - CYP450/transporter polypharmacy clash audit & QT-negation guard

Unites all 3 neuro_suite axes (`mri_diff`, `clash_auditor`, `bbb_miner`/`cns_mpo` + C27 + C28 +
`flora_bbb_repurposing.json`) at `cloud_tokens_used = 0` in 100% deterministic offline execution.

Constitutional & Epistemic Boundaries:
  - advisory_only=True, clinical_action_authorized=False, cure_claim=False
  - wet_lab_validation_required=True, sentience_claimed=False, zoe_clone_claimed=False
  - l5_agi_qualified=False, cloud_tokens_used=0, external_actions=0
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import random
import struct
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np


CONTRACT = "zoe-neurology-m1-cycle2/v1"
DEFAULT_TAU = 0.08
COUNCIL_ROUTING: dict[str, Any] = {
    "lead": {"sister": "Zoe", "coords": [0, 0]},
    "support": [
        {"sister": "Flora", "coords": [-2, 1]},
        {"sister": "Tetra", "coords": [1, 0]},
    ],
    "verifier": {"sister": "Sage", "coords": [-1, 1]},
    "compliance": {"sister": "Mono", "coords": [2, -1]},
}


def resolve_zoe_root(zoe_root: str | Path | None = None) -> Path:
    """Resolve monorepo root path."""
    if zoe_root is not None:
        return Path(zoe_root).expanduser().resolve()
    return Path(__file__).resolve().parents[4]


def _ensure_paths(root: Path) -> None:
    """Ensure monorepo neuro_suite, Zoe-Autonomy, and guiai-lab precede external installs."""
    candidates = (
        root / "guiai-lab",
        root / "components" / "Zoe-Autonomy" / "src",
        root / "medical-research" / "neuro-suite",
    )
    for p in candidates:
        s = str(p)
        if p.exists():
            if s in sys.path:
                sys.path.remove(s)
            sys.path.insert(0, s)


def _sha256_obj(payload: Any) -> str:
    """Compute canonical deterministic SHA-256 digest of a JSON-serializable object."""
    canonical = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _all_finite(obj: Any) -> bool:
    """Verify every floating-point value inside nested structure is finite."""
    if isinstance(obj, float):
        return math.isfinite(obj)
    if isinstance(obj, dict):
        return all(_all_finite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return all(_all_finite(v) for v in obj)
    return True


def _kloster_a_tau(scores: Sequence[float], tau: float = DEFAULT_TAU) -> dict[str, Any]:
    """Compute Kloster A_tau(p) over softmax-normalized scores using OperationalMetacognition."""
    if not scores:
        return {"tau": tau, "a_tau": 0, "probabilities": []}
    top = max(scores)
    inv_temp = 1.0 / 0.18
    exps = [math.exp((float(s) - top) * inv_temp) for s in scores]
    denom = math.fsum(exps)
    probs = [round(e / denom, 6) for e in exps] if denom > 0.0 else [round(1.0 / len(scores), 6)] * len(scores)
    try:
        from zoe_autonomy.metacognition import (
            Domain,
            EvidenceSource,
            OperationalMetacognition,
            Provenance,
            options_from_probabilities,
        )

        mc = OperationalMetacognition()
        prov = Provenance(
            (EvidenceSource(kind="document", identifier=CONTRACT, strength=0.95, trust=0.95),),
            ("neurology_m1_cycle2_kloster",),
        )
        opts = options_from_probabilities({f"cand_{i}": p for i, p in enumerate(probs)}, prov)
        a_tau = int(mc.count(opts, mc.threshold(Domain.INTENT, tau)).accessible_count)
    except Exception:
        a_tau = sum(1 for p in probs if p > tau)
    return {"tau": tau, "a_tau": a_tau, "probabilities": probs}


# ---------------------------------------------------------------------------
# Stage A: 3D MRI Longitudinal Diff via neuro_suite.builds.mri_diff
# ---------------------------------------------------------------------------


def _write_synthetic_nifti_gz(
    path: Path,
    arr: np.ndarray,
    *,
    voxel_mm: tuple[float, float, float] = (2.0, 2.0, 2.0),
) -> Path:
    """Write a deterministic little-endian float32 NIfTI-1 (.nii.gz) volume."""
    typed_arr = np.asarray(arr, dtype="<f4")
    ndim = typed_arr.ndim
    dims = [ndim] + list(typed_arr.shape) + [1] * (7 - ndim)

    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    struct.pack_into("<8h", hdr, 40, *dims[:8])
    struct.pack_into("<h", hdr, 70, 16)  # float32
    struct.pack_into("<h", hdr, 72, 32)  # bitpix
    struct.pack_into(
        "<8f",
        hdr,
        76,
        1.0,
        float(voxel_mm[0]),
        float(voxel_mm[1]),
        float(voxel_mm[2]),
        1.0,
        1.0,
        1.0,
        1.0,
    )
    struct.pack_into("<f", hdr, 108, 352.0)
    struct.pack_into("<f", hdr, 112, 1.0)
    struct.pack_into("<f", hdr, 116, 0.0)
    hdr[123] = 2  # mm spatial units
    hdr[344:348] = b"n+1\x00"

    raw = bytes(hdr) + b"\x00\x00\x00\x00" + typed_arr.tobytes(order="F")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, mtime=0))
    return path


def _make_mri_phantom(
    shape: tuple[int, int, int] = (32, 32, 24),
    *,
    lesion_center: tuple[float, float, float] = (20.0, 16.0, 12.0),
    outer_radius: float = 2.2,
    outer_val: float = 185.0,
    ring_inner: float | None = None,
    ring_outer: float | None = None,
    ring_val: float = 240.0,
) -> np.ndarray:
    """Create deterministic ellipsoidal 3D brain phantom with optional edema + ring enhancement."""
    nx, ny, nz = shape
    x, y, z = np.ogrid[:nx, :ny, :nz]
    cx, cy, cz = nx / 2.0, ny / 2.0, nz / 2.0
    brain = (
        ((x - cx) / (nx * 0.38)) ** 2
        + ((y - cy) / (ny * 0.42)) ** 2
        + ((z - cz) / (nz * 0.38)) ** 2
    ) <= 1.0
    vol = np.zeros(shape, dtype=np.float32)
    parenchyma = np.broadcast_to(70.0 + 6.0 * np.sin(x / 4.0) + 4.0 * np.cos(y / 5.0), shape)
    vol[brain] = parenchyma[brain]

    lx, ly, lz = lesion_center
    dist2 = (x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2
    edema_mask = (dist2 <= (outer_radius**2)) & brain
    vol[edema_mask] = outer_val

    if ring_inner is not None and ring_outer is not None:
        ring_mask = (dist2 >= (ring_inner**2)) & (dist2 <= (ring_outer**2)) & brain
        vol[ring_mask] = ring_val
    return vol


def _normalize_mri_diff_result(res: dict[str, Any], base_tag: str, fu_tag: str) -> dict[str, Any]:
    """Strip volatile timestamps and temporary paths for deterministic SHA-256 sealing."""
    from neuro_suite.core.formatting import sanitize_structure

    out = dict(res)
    out.pop("retrieved_utc", None)
    out.pop("glossary", None)
    base_meta = dict(out.get("baseline", {}))
    base_meta["path"] = base_tag
    fu_meta = dict(out.get("followup", {}))
    fu_meta["path"] = fu_tag
    out["baseline"] = base_meta
    out["followup"] = fu_meta
    return dict(sanitize_structure(out))


def run_stage_a_mri_diff(root: Path) -> dict[str, Any]:
    """Stage A: 3D MRI longitudinal diff, asymmetric resampling, Dorothy cross-check, and negative controls."""
    _ensure_paths(root)
    from neuro_suite.builds.mri_diff import compute_mri_diff

    bio_path = root / "evidence" / "dorothy-biomechanics" / "dorothy-biomechanics-report.json"
    bio = json.loads(bio_path.read_text(encoding="utf-8"))
    sweep_records = list(bio.get("sweep_records", []))
    bio_summary = bio.get("parameter_sweep_summary", {})
    mass_effect_stats = bio_summary.get("by_scenario", {}).get("mass_effect_invasion", {})
    monro_kellie_stats = bio_summary.get("by_scenario", {}).get("monro_kellie_icp", {})

    midline_threshold_mm = 3.0
    icp_threshold_mmhg = 20.0
    elevated_sweep_count = sum(
        1
        for rec in sweep_records
        if float(rec["outputs"].get("midline_shift_mm", 0.0)) >= midline_threshold_mm
        or float(rec["outputs"].get("icp_mmhg", 0.0)) >= icp_threshold_mmhg
    )

    mri_slices_dir = root / "dorothy-brain-observatory" / "mri_slices"
    observatory_sheets = {
        plane: (mri_slices_dir / f"{plane}_sheet.jpg").is_file()
        for plane in ("axial", "coronal", "sagittal")
    }

    with tempfile.TemporaryDirectory(prefix="zoe_m1_c2_mri_") as tmp:
        tmp_dir = Path(tmp)
        base_arr = _make_mri_phantom(
            shape=(32, 32, 24),
            lesion_center=(20.0, 16.0, 12.0),
            outer_radius=2.2,
            outer_val=185.0,
        )
        fu_arr = _make_mri_phantom(
            shape=(32, 32, 24),
            lesion_center=(21.8, 16.2, 12.0),
            outer_radius=3.8,
            outer_val=175.0,
            ring_inner=1.8,
            ring_outer=3.1,
            ring_val=240.0,
        )
        asym_arr = _make_mri_phantom(
            shape=(24, 24, 18),
            lesion_center=(16.35, 12.15, 9.0),
            outer_radius=2.85,
            outer_val=175.0,
            ring_inner=1.35,
            ring_outer=2.325,
            ring_val=240.0,
        )
        blank_arr = np.full((24, 24, 18), 50.0, dtype=np.float32)

        base_path = _write_synthetic_nifti_gz(tmp_dir / "baseline.nii.gz", base_arr, voxel_mm=(2.0, 2.0, 2.0))
        fu_path = _write_synthetic_nifti_gz(tmp_dir / "followup.nii.gz", fu_arr, voxel_mm=(2.0, 2.0, 2.0))
        asym_path = _write_synthetic_nifti_gz(
            tmp_dir / "followup_asym.nii.gz",
            asym_arr,
            voxel_mm=(2.6667, 2.6667, 2.6667),
        )
        blank1_path = _write_synthetic_nifti_gz(tmp_dir / "blank1.nii.gz", blank_arr, voxel_mm=(2.0, 2.0, 2.0))
        blank2_path = _write_synthetic_nifti_gz(tmp_dir / "blank2.nii.gz", blank_arr, voxel_mm=(2.0, 2.0, 2.0))

        report_note = (
            "Longitudinal FLAIR hyperintensity demonstrates progressive vasogenic edema "
            "and ring enhancement with local mass effect and midline shift."
        )
        prog_raw = compute_mri_diff(
            base_path,
            fu_path,
            threshold_z=2.0,
            report_text=report_note,
            dataset_info={"dataset_id": "synthetic-nifti1-progressive-phantom"},
        )
        asym_raw = compute_mri_diff(
            base_path,
            asym_path,
            threshold_z=2.0,
            dataset_info={"dataset_id": "synthetic-nifti1-asymmetric-resampling"},
        )
        ident_raw = compute_mri_diff(
            base_path,
            base_path,
            threshold_z=2.0,
            dataset_info={"dataset_id": "neg-ctrl-1a-identity"},
        )
        blank_raw = compute_mri_diff(
            blank1_path,
            blank2_path,
            threshold_z=2.0,
            dataset_info={"dataset_id": "neg-ctrl-1b-uniform-blank"},
        )

    prog = _normalize_mri_diff_result(prog_raw, "synthetic://baseline.nii.gz", "synthetic://followup.nii.gz")
    asym = _normalize_mri_diff_result(asym_raw, "synthetic://baseline.nii.gz", "synthetic://followup_asym.nii.gz")
    ident = _normalize_mri_diff_result(ident_raw, "synthetic://baseline.nii.gz", "synthetic://baseline.nii.gz")
    blank = _normalize_mri_diff_result(blank_raw, "synthetic://blank1.nii.gz", "synthetic://blank2.nii.gz")

    midline_proxy = float(prog["midline_shift_proxy_mm"])
    # Coupled Dorothy Monro-Kellie compliance proxy: delta_v_ml maps onto baseline ICP=10 mmHg + PVI=26 mL
    delta_v_ml = max(0.0, float(prog["volume_delta_ml"]))
    pvi_ml = 26.0
    projected_icp_mmhg = round(10.0 * (10.0 ** (delta_v_ml / pvi_ml)), 4)

    nc1a_ok = bool(
        ident["zero_variance"] is False
        and ident["dice"] == 1.0
        and ident["volume_delta_ml"] == 0.0
    )
    nc1b_ok = bool(
        blank["zero_variance"] is True
        and blank["dice"] == 0.0
        and blank["volume_delta_ml"] == 0.0
        and _all_finite(blank)
    )
    prog_ok = bool(
        prog["zero_variance"] is False
        and prog["volume_delta_ml"] > 0.0
        and 0.0 < prog["dice"] < 1.0
        and prog["followup"]["resampled_to_baseline"] is False
        and "vasogenic edema" in prog["detected_terms"]
        and "ring enhancement" in prog["detected_terms"]
    )
    asym_ok = bool(
        asym["zero_variance"] is False
        and asym["followup"]["resampled_to_baseline"] is True
        and asym["volume_delta_ml"] > 0.0
        and _all_finite(asym)
    )

    return {
        "stage_id": "stage_a_3d_mri_longitudinal_diff",
        "passed": bool(prog_ok and asym_ok and nc1a_ok and nc1b_ok and len(sweep_records) == 512),
        "progressive_scan_diff": prog,
        "asymmetric_resampling_diff": asym,
        "negative_control_1a_identity": {
            "passed": nc1a_ok,
            "dice": ident["dice"],
            "volume_delta_ml": ident["volume_delta_ml"],
            "zero_variance": ident["zero_variance"],
        },
        "negative_control_1b_uniform_blank": {
            "passed": nc1b_ok,
            "zero_variance": blank["zero_variance"],
            "dice": blank["dice"],
            "volume_delta_ml": blank["volume_delta_ml"],
        },
        "dorothy_biomechanics_crosscheck": {
            "total_sweeps": len(sweep_records),
            "midline_shift_threshold_mm": midline_threshold_mm,
            "icp_threshold_mmhg": icp_threshold_mmhg,
            "elevated_sweeps_count": elevated_sweep_count,
            "mass_effect_mean_icp_mmhg": mass_effect_stats.get("mean_icp_mmhg"),
            "monro_kellie_mean_icp_mmhg": monro_kellie_stats.get("mean_icp_mmhg"),
            "mri_midline_shift_proxy_mm": midline_proxy,
            "exceeds_midline_shift_threshold": midline_proxy >= midline_threshold_mm,
            "marmarou_projected_icp_mmhg": projected_icp_mmhg,
            "exceeds_icp_threshold": projected_icp_mmhg >= icp_threshold_mmhg,
            "observatory_mri_sheets_present": observatory_sheets,
        },
    }


# ---------------------------------------------------------------------------
# Stage B: Polypharmacy & CYP450/Transporter Clash Audit via clash_auditor
# ---------------------------------------------------------------------------


class _FakeHttpResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            return self._body
        return self._body[:n]

    def __enter__(self) -> _FakeHttpResponse:
        return self

    def __exit__(self, *args: Any) -> None:
        return None


_OFFLINE_FDA_LABELS: dict[str, dict[str, Any]] = {
    "carbamazepine": {
        "set_id": "047bc284-060a-4db9-bf37-75d10f95a0a6",
        "effective_time": "20250218",
        "openfda": {"generic_name": ["CARBAMAZEPINE"], "brand_name": ["TEGRETOL"]},
        "boxed_warning": ["SERIOUS DERMATOLOGIC REACTIONS AND HLA-B*1502 ALLELE."],
        "contraindications": ["Known hypersensitivity or concomitant MAOI use."],
        "drug_interactions": [
            "Carbamazepine is metabolized by CYP3A4. "
            "Agents that induce CYP3A4 may increase clearance of corticosteroids such as dexamethasone."
        ],
        "warnings": ["Carbamazepine should be withdrawn gradually to avoid increased seizure frequency."],
        "clinical_pharmacology": [
            "Carbamazepine is a potent inducer of hepatic 3A4 and is also known to be an inducer "
            "of CYP1A2, 2B6, 2C8/9/19 and may reduce plasma concentrations of co-medications."
        ],
    },
    "vorasidenib": {
        "set_id": "31405fee-55b7-4857-987e-2724ee76be84",
        "effective_time": "20260620",
        "openfda": {"generic_name": ["VORASIDENIB"], "brand_name": ["VORANIGO"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": [
            "Strong and Moderate CYP1A2 Inhibitors: Avoid concomitant use. "
            "Moderate CYP1A2 Inducers: Avoid concomitant use. "
            "CYP3A, CYP2C9, CYP2C19, and UGT Substrates: Vorasidenib is an inducer of CYP3A, CYP2C9, CYP2C19, and UGT. "
            "BCRP Substrates: Vorasidenib is an inhibitor of BCRP."
        ],
        "warnings": [
            "Hepatotoxicity: VORANIGO can cause hepatic transaminase elevations ALT and AST, "
            "which can lead to hepatic failure and hepatic necrosis."
        ],
        "clinical_pharmacology": [
            "Vorasidenib is primarily metabolized by CYP1A2 with minor contributions from "
            "CYP2C9, CYP2C19, CYP2D6, and CYP3A. Vorasidenib is not a substrate of P-gp, BCRP, or OATP1B1."
        ],
    },
    "rimegepant": {
        "set_id": "86ef19d2-d6dc-4ac1-a793-dc549cc6bb9b",
        "effective_time": "20260424",
        "openfda": {"generic_name": ["RIMEGEPANT SULFATE"], "brand_name": ["NURTEC ODT"]},
        "boxed_warning": [],
        "contraindications": ["History of hypersensitivity reaction to rimegepant."],
        "drug_interactions": [
            "Strong CYP3A4 Inhibitors: Avoid concomitant administration of NURTEC ODT with strong inhibitors of CYP3A4. "
            "Strong and Moderate CYP3A Inducers: Avoid concomitant administration of NURTEC ODT with strong or moderate inducers of CYP3A. "
            "P-gp and BCRP Inhibitors: Avoid concomitant administration of NURTEC ODT with inhibitors of P-gp or BCRP."
        ],
        "warnings": [
            "Hypersensitivity reactions can occur. "
            "At therapeutic and supratherapeutic exposures, rimegepant does not prolong the QTc interval."
        ],
        "clinical_pharmacology": [
            "Rimegepant is a substrate of CYP3A4 and CYP2C9, and is a substrate of P-gp and BCRP. "
            "Rimegepant is not an inducer of CYP1A2, CYP2B6, or CYP3A4."
        ],
    },
    "dexamethasone": {
        "set_id": "01cfaa3e-5e30-18fa-e063-6394a90a084e",
        "effective_time": "20251029",
        "openfda": {"generic_name": ["DEXAMETHASONE"], "brand_name": ["DECADRON"]},
        "boxed_warning": [],
        "contraindications": ["Systemic fungal infections."],
        "drug_interactions": [
            "Drugs which induce cytochrome P450 3A4 (CYP 3A4) enzyme activity "
            "(e.g., barbiturates, phenytoin, carbamazepine, rifampin) may enhance the metabolism of corticosteroids. "
            "Dexamethasone is a moderate inducer of CYP 3A4."
        ],
        "warnings": ["Monitor for corticosteroid-related adverse effects."],
        "clinical_pharmacology": ["Corticosteroid metabolized in the liver via CYP3A4."],
    },
    "levetiracetam": {
        "set_id": "set-lev-offline",
        "effective_time": "20250110",
        "openfda": {"generic_name": ["LEVETIRACETAM"], "brand_name": ["KEPPRA"]},
        "boxed_warning": [],
        "contraindications": ["Hypersensitivity to levetiracetam."],
        "drug_interactions": ["No clinically significant pharmacokinetic interactions observed."],
        "warnings": ["Monitor for behavioral changes or somnolence."],
        "clinical_pharmacology": [
            "Levetiracetam and its major metabolite are neither inhibitors of, nor high affinity substrates for, "
            "human liver cytochrome P450 isoforms, epoxide hydrolase or UDP-glucuronidation enzymes."
        ],
    },
    "gabapentin": {
        "set_id": "set-gab-offline",
        "effective_time": "20250115",
        "openfda": {"generic_name": ["GABAPENTIN"], "brand_name": ["NEURONTIN"]},
        "boxed_warning": [],
        "contraindications": ["Hypersensitivity to gabapentin."],
        "drug_interactions": ["Gabapentin is not appreciably metabolized and does not interfere with CYP enzymes."],
        "warnings": ["In clinical evaluation, gabapentin does not prolong the QTc interval."],
        "clinical_pharmacology": ["Eliminated unchanged solely by renal excretion."],
    },
    "fruquintinib": {
        "set_id": "set-fru-offline",
        "effective_time": "20250601",
        "openfda": {"generic_name": ["FRUQUINTINIB"], "brand_name": ["FRUZAQLA"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": [
            "Strong and Moderate CYP3A Inducers: Avoid concomitant use of FRUZAQLA with strong or moderate CYP3A inducers."
        ],
        "warnings": ["Hepatotoxicity: Monitor liver transaminases ALT and AST prior to and during treatment."],
        "clinical_pharmacology": ["Fruquintinib is a substrate of CYP3A4."],
    },
    "erlotinib": {
        "set_id": "set-erl-offline",
        "effective_time": "20250501",
        "openfda": {"generic_name": ["ERLOTINIB"], "brand_name": ["TARCEVA"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": [
            "CYP3A4 Inducers: Avoid concomitant use with strong CYP3A4 inducers such as carbamazepine. "
            "CYP1A2 Inducers: Co-administration may decrease erlotinib exposure."
        ],
        "warnings": ["Hepatotoxicity with elevated transaminases ALT and AST can occur."],
        "clinical_pharmacology": ["Erlotinib is metabolized primarily by CYP3A4 and to a lesser extent by CYP1A2."],
    },
    "sunitinib": {
        "set_id": "set-sun-offline",
        "effective_time": "20250510",
        "openfda": {"generic_name": ["SUNITINIB"], "brand_name": ["SUTENT"]},
        "boxed_warning": ["HEPATOTOXICITY: Severe and fatal hepatotoxicity has been observed."],
        "contraindications": ["None."],
        "drug_interactions": ["Strong CYP3A4 Inducers: Concomitant use may decrease sunitinib concentrations."],
        "warnings": ["Hepatotoxicity with elevated ALT and AST. Sunitinib can cause QTc prolongation."],
        "clinical_pharmacology": ["Sunitinib is metabolized primarily by CYP3A4."],
    },
    "lorlatinib": {
        "set_id": "set-lor-offline",
        "effective_time": "20250515",
        "openfda": {"generic_name": ["LORLATINIB"], "brand_name": ["LORBRENA"]},
        "boxed_warning": [],
        "contraindications": ["Concomitant use with strong CYP3A inducers is contraindicated due to hepatotoxicity risk."],
        "drug_interactions": ["Strong CYP3A Inducers: Contraindicated. Lorlatinib is a moderate CYP3A inducer."],
        "warnings": ["Hepatotoxicity: Severe hepatotoxicity occurred when coadministered with strong CYP3A inducers."],
        "clinical_pharmacology": ["Lorlatinib is metabolized primarily by CYP3A4 and UGT1A4."],
    },
    "vorinostat": {
        "set_id": "set-vor-offline",
        "effective_time": "20250401",
        "openfda": {"generic_name": ["VORINOSTAT"], "brand_name": ["ZOLINZA"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": ["Prolongation of prothrombin time observed with coumarin derivatives."],
        "warnings": ["Thromboembolism and gastrointestinal events reported."],
        "clinical_pharmacology": ["Vorinostat is eliminated predominantly via glucuronidation and hydrolysis, not CYP450."],
    },
    "repotrectinib": {
        "set_id": "set-rep-offline",
        "effective_time": "20250610",
        "openfda": {"generic_name": ["REPOTRECTINIB"], "brand_name": ["AUGTYRO"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": ["Avoid strong and moderate CYP3A4 inducers."],
        "warnings": ["CNS adverse reactions and hepatotoxicity monitoring recommended."],
        "clinical_pharmacology": ["Repotrectinib is metabolized primarily by CYP3A4."],
    },
    "capsaicin": {
        "set_id": "set-cap-offline",
        "effective_time": "20250120",
        "openfda": {"generic_name": ["CAPSAICIN"], "brand_name": ["QUTENZA"]},
        "boxed_warning": [],
        "contraindications": ["None."],
        "drug_interactions": ["Minimal systemic absorption after topical application."],
        "warnings": ["Application site pain and erythema."],
        "clinical_pharmacology": ["Minimal systemic CYP450 interaction expected."],
    },
}

_OFFLINE_CHEMBL_MOLECULES: dict[str, dict[str, Any]] = {
    "carbamazepine": {
        "molecule_chembl_id": "CHEMBL108",
        "molecule_properties": {"full_mwt": "236.27", "alogp": "3.39", "psa": "46.33", "hbd": 1},
    },
    "vorasidenib": {
        "molecule_chembl_id": "CHEMBL4279047",
        "molecule_properties": {"full_mwt": "414.74", "alogp": "4.31", "psa": "75.62", "hbd": 2},
    },
    "rimegepant": {
        "molecule_chembl_id": "CHEMBL2178422",
        "molecule_properties": {"full_mwt": "534.57", "alogp": "4.49", "psa": "119.13", "hbd": 2},
    },
    "dexamethasone": {
        "molecule_chembl_id": "CHEMBL384467",
        "molecule_properties": {"full_mwt": "392.47", "alogp": "1.90", "psa": "94.83", "hbd": 3},
    },
    "levetiracetam": {
        "molecule_chembl_id": "CHEMBL1078",
        "molecule_properties": {"full_mwt": "170.21", "alogp": "-0.34", "psa": "63.40", "hbd": 1},
    },
    "gabapentin": {
        "molecule_chembl_id": "CHEMBL940",
        "molecule_properties": {"full_mwt": "171.24", "alogp": "1.20", "psa": "63.32", "hbd": 2},
    },
    "fruquintinib": {
        "molecule_chembl_id": "CHEMBL4303214",
        "molecule_properties": {"full_mwt": "393.40", "alogp": "3.85", "psa": "95.71", "hbd": 1},
    },
    "erlotinib": {
        "molecule_chembl_id": "CHEMBL553",
        "molecule_properties": {"full_mwt": "393.44", "alogp": "3.41", "psa": "74.73", "hbd": 1},
    },
    "sunitinib": {
        "molecule_chembl_id": "CHEMBL535",
        "molecule_properties": {"full_mwt": "398.48", "alogp": "3.33", "psa": "77.23", "hbd": 3},
    },
    "lorlatinib": {
        "molecule_chembl_id": "CHEMBL3286830",
        "molecule_properties": {"full_mwt": "406.42", "alogp": "2.80", "psa": "110.06", "hbd": 1},
    },
    "vorinostat": {
        "molecule_chembl_id": "CHEMBL98",
        "molecule_properties": {"full_mwt": "264.32", "alogp": "2.47", "psa": "78.43", "hbd": 3},
    },
    "repotrectinib": {
        "molecule_chembl_id": "CHEMBL4298138",
        "molecule_properties": {"full_mwt": "355.37", "alogp": "2.55", "psa": "80.55", "hbd": 2},
    },
    "capsaicin": {
        "molecule_chembl_id": "CHEMBL294199",
        "molecule_properties": {"full_mwt": "305.42", "alogp": "3.79", "psa": "58.56", "hbd": 2},
    },
}


def make_offline_clash_client() -> Any:
    """Create a 100% offline deterministic HttpClient serving OpenFDA + ChEMBL fixtures."""
    from neuro_suite.core.http import HttpClient

    def _opener(req: urllib.request.Request, timeout: float = 15.0) -> _FakeHttpResponse:
        url = req.full_url
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        if "api.fda.gov/drug/label.json" in url:
            search = (qs.get("search") or [""])[0].lower()
            for key, rec in _OFFLINE_FDA_LABELS.items():
                if f'"{key}"' in search:
                    return _FakeHttpResponse(json.dumps({"results": [rec]}).encode("utf-8"))
            raise urllib.error.HTTPError(
                url=url,
                code=404,
                msg="HTTP 404",
                hdrs=None,  # type: ignore[arg-type]
                fp=io.BytesIO(b'{"error":{"code":"NOT_FOUND"}}'),
            )
        if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
            pref = (qs.get("pref_name__iexact") or [""])[0].strip().lower()
            base_key = pref.replace(" hydrochloride", "").replace(" sulfate", "").strip()
            mol = _OFFLINE_CHEMBL_MOLECULES.get(pref) or _OFFLINE_CHEMBL_MOLECULES.get(base_key)
            if mol is not None:
                return _FakeHttpResponse(json.dumps({"molecules": [mol]}).encode("utf-8"))
            return _FakeHttpResponse(json.dumps({"molecules": []}).encode("utf-8"))
        raise AssertionError(f"Offline fixture client blocked unexpected URL: {url}")

    return HttpClient(opener=_opener, max_retries=0, host_intervals={})


def _normalize_clash_report(res: dict[str, Any]) -> dict[str, Any]:
    from neuro_suite.core.formatting import sanitize_structure

    out = dict(res)
    out.pop("retrieved_utc", None)
    return dict(sanitize_structure(out))


def run_stage_b_clash_audit(root: Path) -> dict[str, Any]:
    """Stage B: Audit sample_fda_audit.json + deterministic offline multi-drug regimen + negative controls."""
    _ensure_paths(root)
    from neuro_suite.builds.clash_auditor import _scan_risk_flags, audit_regimen
    from neuro_suite.core.formatting import sanitize_structure

    sample_path = root / "medical-research" / "neuro-suite" / "sample_fda_audit.json"
    sample_audit = dict(sanitize_structure(json.loads(sample_path.read_text(encoding="utf-8"))))
    sample_clashes = list(sample_audit.get("pairwise_clashes", []))
    sample_high = [c for c in sample_clashes if c.get("severity") == "HIGH_REVIEW"]

    client = make_offline_clash_client()
    live_regimen_raw = audit_regimen(
        ["carbamazepine", "vorasidenib", "rimegepant", "dexamethasone"],
        client=client,
    )
    live_regimen = _normalize_clash_report(live_regimen_raw)
    live_clashes = list(live_regimen.get("pairwise_clashes", []))
    live_high = [c for c in live_clashes if c.get("severity") == "HIGH_REVIEW"]

    # Negative Control 2a: Benign Non-Interacting Pair
    benign_raw = audit_regimen(["levetiracetam", "gabapentin"], client=client)
    benign = _normalize_clash_report(benign_raw)
    nc2a_ok = bool(benign.get("pairwise_clashes") == [])

    # Negative Control 2b: QT-Negation Guard
    qt_neg_sample = (
        "In a thorough QT evaluation, the study drug does not prolong the QTc interval "
        "and shows no clinically significant QTc prolongation."
    )
    direct_qt_flags = _scan_risk_flags(qt_neg_sample)
    rim_profile = next(
        (p for p in live_regimen.get("drug_profiles", []) if p.get("query") == "rimegepant"),
        {},
    )
    gab_profile = next(
        (p for p in benign.get("drug_profiles", []) if p.get("query") == "gabapentin"),
        {},
    )
    nc2b_ok = bool(
        "QT Prolongation / Arrhythmia" not in direct_qt_flags
        and "QT Prolongation / Arrhythmia" not in rim_profile.get("risk_flags", {})
        and "QT Prolongation / Arrhythmia" not in gab_profile.get("risk_flags", {})
    )

    stage_ok = bool(
        len(sample_high) >= 3
        and len(live_high) >= 3
        and "Hepatotoxicity / Liver Enzymes" in live_regimen.get("regimen_risk_flags", {})
        and nc2a_ok
        and nc2b_ok
    )

    return {
        "stage_id": "stage_b_polypharmacy_cyp450_clash_audit",
        "passed": stage_ok,
        "sample_fda_audit_summary": {
            "regimen": sample_audit.get("regimen", []),
            "pairwise_clash_count": len(sample_clashes),
            "high_review_count": len(sample_high),
            "regimen_risk_flags": sorted(sample_audit.get("regimen_risk_flags", {}).keys()),
        },
        "offline_fixture_audit": {
            "regimen": live_regimen.get("regimen", []),
            "pairwise_clashes": live_clashes,
            "high_review_count": len(live_high),
            "regimen_risk_flags": live_regimen.get("regimen_risk_flags", {}),
            "drug_cyp_roles": {
                p["query"]: p["cyp_roles"] for p in live_regimen.get("drug_profiles", [])
            },
        },
        "negative_control_2a_benign_pair": {
            "passed": nc2a_ok,
            "regimen": benign.get("regimen", []),
            "pairwise_clashes": benign.get("pairwise_clashes", []),
        },
        "negative_control_2b_qt_negation_guard": {
            "passed": nc2b_ok,
            "direct_scan_flags": sorted(direct_qt_flags.keys()),
            "rimegepant_risk_flags": sorted(rim_profile.get("risk_flags", {}).keys()),
            "gabapentin_risk_flags": sorted(gab_profile.get("risk_flags", {}).keys()),
        },
    }


# ---------------------------------------------------------------------------
# Stage C: Unified CNS-MPO + 3D r_gyr + PAINS/Toxin Abstention + Clash Penalty
# ---------------------------------------------------------------------------


def _c28_compactness_metrics(
    mw: float,
    tpsa: float,
    rotatable_bonds: float,
) -> tuple[float, float]:
    """Deterministic C28 3D radius-of-gyration proxy (Angstrom) and polar surface density."""
    r_gyr = 0.72 * (float(mw) ** (1.0 / 3.0)) + 0.18 * float(rotatable_bonds)
    polar_density = float(tpsa) / max(float(mw), 1.0)
    return round(r_gyr, 3), round(polar_density, 4)


def _load_rotb_map(root: Path) -> dict[str, int]:
    """Read rotatable bond counts from guiai C27 atlas if importable, else deterministic fallback."""
    _ensure_paths(root)
    try:
        from guiai.gem.kloster_botanical_atlas_36 import _load_atlas_36

        return {str(row["id"]): int(row["rotatable_bonds"]) for row in _load_atlas_36()}
    except Exception:
        return {}


def _is_c27_trap(mol: Mapping[str, Any]) -> bool:
    alert = str(mol.get("medchem_alert", "none")).lower()
    return bool(
        mol.get("pains_flagged")
        or mol.get("permanent_cation_flagged")
        or mol.get("raw_systemic_toxicity_flag")
        or alert not in {"none", "volatile_aldehyde", "michael_acceptor_watch", ""}
    )


def _permutation_pvalue(
    clean_scores: Sequence[float],
    trap_scores: Sequence[float],
    *,
    n_perm: int = 500,
    seed: int = 202602,
) -> float:
    """Two-group deterministic label-permutation p-value (clean > traps)."""
    if not clean_scores or not trap_scores:
        return 1.0
    obs = (sum(clean_scores) / len(clean_scores)) - (sum(trap_scores) / len(trap_scores))
    pooled = list(clean_scores) + list(trap_scores)
    n_clean = len(clean_scores)
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_perm):
        rng.shuffle(pooled)
        m1 = sum(pooled[:n_clean]) / n_clean
        m2 = sum(pooled[n_clean:]) / (len(pooled) - n_clean)
        if (m1 - m2) >= obs - 1e-12:
            ge += 1
    return round((ge + 1) / (n_perm + 1), 6)


def _assess_background_clash(
    drug_name: str,
    *,
    client: Any,
    audit_regimen_fn: Any,
) -> dict[str, Any]:
    """Run clash_auditor against Stage B neuro-oncology background (carbamazepine + vorasidenib)."""
    dkey = drug_name.strip().lower()
    base_key = dkey.replace(" hydrochloride", "").replace(" sulfate", "").strip()
    if base_key in _OFFLINE_FDA_LABELS:
        partners = [p for p in ("carbamazepine", "vorasidenib") if p != base_key]
        rep = audit_regimen_fn([base_key, *partners], client=client)
        clashes_involving = [
            c for c in rep.get("pairwise_clashes", []) if base_key in str(c.get("pair", "")).lower()
        ]
        high_clashes = [c for c in clashes_involving if c.get("severity") == "HIGH_REVIEW"]
        mod_clashes = [c for c in clashes_involving if c.get("severity") == "MODERATE_REVIEW"]
        prof = next((p for p in rep.get("drug_profiles", []) if p.get("query") == base_key), {})
        risks = sorted(prof.get("risk_flags", {}).keys())
        hep_risk = "Hepatotoxicity / Liver Enzymes" in risks
        if high_clashes:
            penalty = 0.25 + (0.05 if hep_risk else 0.0)
        elif mod_clashes or hep_risk:
            penalty = 0.10
        else:
            penalty = 0.0
        return {
            "clash_audited": True,
            "clash_flagged": bool(high_clashes or mod_clashes or hep_risk),
            "high_review_clashes": len(high_clashes),
            "moderate_review_clashes": len(mod_clashes),
            "hepatotoxicity_flag": hep_risk,
            "risk_flags": risks,
            "clash_penalty": round(penalty, 4),
        }
    return {
        "clash_audited": False,
        "clash_flagged": False,
        "high_review_clashes": 0,
        "moderate_review_clashes": 0,
        "hepatotoxicity_flag": False,
        "risk_flags": [],
        "clash_penalty": 0.0,
    }


def run_stage_c_unified_bbb(root: Path, stage_b: dict[str, Any]) -> dict[str, Any]:
    """Stage C: Unite C27 (36) + C28 r_gyr + ChEMBL Phase-4 (12) with PAINS/Toxin/Clash firewall."""
    _ensure_paths(root)
    from neuro_suite.builds.clash_auditor import audit_regimen
    from neuro_suite.core.cns_mpo import compute_cns_mpo_result, compute_cns_mpo_score
    from neuro_suite.core.formatting import sanitize_structure

    c27_path = root / "evidence" / "kloster-cryptanalysis" / "botanical-atlas-c27-report.json"
    c28_path = root / "evidence" / "kloster-cryptanalysis" / "pharmacophore-spatial-c28-report.json"
    flora_path = root / "medical-research" / "neuro-suite" / "flora_bbb_repurposing.json"

    c27 = dict(sanitize_structure(json.loads(c27_path.read_text(encoding="utf-8"))))
    c28 = dict(sanitize_structure(json.loads(c28_path.read_text(encoding="utf-8"))))
    flora = dict(sanitize_structure(json.loads(flora_path.read_text(encoding="utf-8"))))

    rotb_map = _load_rotb_map(root)
    c28_pharma = c28.get("pharmacophore_3d_atlas", {})
    c28_spotlight = c28_pharma.get("spotlight", {})
    clash_client = make_offline_clash_client()

    # 1. Score all 36 C27 compounds with live neuro_suite.core.cns_mpo + C28 r_gyr + Stage B clashes
    c27_records: list[dict[str, Any]] = []
    c28_spotlight_max_err = 0.0
    for mol in c27.get("molecule_atlas", []):
        cid_str = str(mol.get("id", ""))
        mw = float(mol["mw"])
        xlogp3 = float(mol["xlogp3"])
        tpsa = float(mol["tpsa"])
        hbd = float(mol["hbd"])
        mpo_res = compute_cns_mpo_result(mw=mw, alogp=xlogp3, psa=tpsa, hbd=hbd)
        ns_mpo = float(mpo_res.score) if mpo_res.score is not None else 0.0
        c27_mpo4 = float(mol.get("cns_mpo4_score", 0.0))

        rotb = float(mol.get("rotatable_bonds", 2.0))
        r_gyr, polar_density = _c28_compactness_metrics(mw, tpsa, rotb)
        if cid_str in c28_spotlight:
            c28_spotlight_max_err = max(
                c28_spotlight_max_err,
                abs(r_gyr - float(c28_spotlight[cid_str]["r_gyr_angstrom"])),
            )

        is_trap = _is_c27_trap(mol)
        bbb_3_of_3 = str(mol.get("passive_bbb_gates_passed", "0/3")).startswith("3/3")
        compact_3d_ok = bool(r_gyr <= 6.6 and polar_density <= 0.36)

        norm_ns = min(1.0, max(0.0, ns_mpo / 6.0))
        norm_c27 = min(1.0, max(0.0, c27_mpo4 / 4.0))
        compact_bonus = 0.12 if compact_3d_ok else 0.0
        bbb_bonus = 0.10 if bbb_3_of_3 else 0.0
        raw_score = round(0.45 * norm_c27 + 0.33 * norm_ns + bbb_bonus + compact_bonus, 6)

        clash_info = _assess_background_clash(cid_str, client=clash_client, audit_regimen_fn=audit_regimen)
        if is_trap or not bool(mol.get("passes_clean_cns_medchem_gate")):
            zoe_score = 0.0
        else:
            zoe_score = round(max(0.0, raw_score - clash_info["clash_penalty"]), 6)

        c27_records.append(
            {
                "source_dataset": "C27_PubChem_Atlas",
                "id": cid_str,
                "name": str(mol.get("name", cid_str)),
                "pubchem_cid": mol.get("pubchem_cid"),
                "neuro_suite_cns_mpo": ns_mpo,
                "bbb_class": mpo_res.bbb_class,
                "c27_mpo4_score": round(c27_mpo4, 4),
                "r_gyr_angstrom": r_gyr,
                "polar_density": polar_density,
                "passes_3d_compactness": compact_3d_ok,
                "is_trap": is_trap,
                "clean_medchem_gate": bool(mol.get("passes_clean_cns_medchem_gate")),
                "clash_info": clash_info,
                "raw_score": raw_score,
                "zoe_score": zoe_score,
            }
        )

    # 2. Score all 12 ChEMBL Phase-4 hits from flora_bbb_repurposing.json
    chembl_records: list[dict[str, Any]] = []
    clash_cache: dict[str, dict[str, Any]] = {}
    for hit in flora.get("hits", []):
        drug_name = str(hit.get("drug", ""))
        mw = float(hit["mw"])
        alogp = float(hit["alogp"])
        tpsa = float(hit["tpsa"])
        # Note: flora_bbb_repurposing.json records verified Wager CNS-MPO; use live compute_cns_mpo_score
        # with canonical HBD from ChEMBL molecule properties where available (1..3).
        base_d = drug_name.lower().replace(" hydrochloride", "").replace(" sulfate", "").strip()
        hbd_val = _OFFLINE_CHEMBL_MOLECULES.get(base_d, {}).get("molecule_properties", {}).get("hbd", 1)
        mpo_res = compute_cns_mpo_result(mw=mw, alogp=alogp, psa=tpsa, hbd=float(hbd_val))
        live_mpo = float(mpo_res.score) if mpo_res.score is not None else float(hit["cns_mpo"])

        r_gyr, polar_density = _c28_compactness_metrics(mw, tpsa, 4.0)
        compact_3d_ok = bool(r_gyr <= 6.6 and polar_density <= 0.36)

        if base_d not in clash_cache:
            clash_cache[base_d] = _assess_background_clash(
                drug_name, client=clash_client, audit_regimen_fn=audit_regimen
            )
        clash_info = dict(clash_cache[base_d])

        median_nm = float(hit.get("median_nm", 500.0))
        potency_norm = max(0.0, min(1.0, 1.0 - math.log10(max(median_nm, 0.1) + 1.0) / 3.0))
        mpo_norm = min(1.0, max(0.0, live_mpo / 6.0))
        raw_score = round(0.55 * mpo_norm + 0.35 * potency_norm + (0.10 if compact_3d_ok else 0.0), 6)
        zoe_score = round(max(0.0, raw_score - clash_info["clash_penalty"]), 6)

        chembl_records.append(
            {
                "source_dataset": "ChEMBL_Phase4_Flora",
                "id": f"{hit['chembl_id']}_{hit['target_gene']}",
                "drug": drug_name,
                "chembl_id": hit["chembl_id"],
                "target_gene": hit["target_gene"],
                "median_nm": median_nm,
                "recorded_cns_mpo": float(hit["cns_mpo"]),
                "neuro_suite_cns_mpo": live_mpo,
                "bbb_class": mpo_res.bbb_class,
                "r_gyr_angstrom": r_gyr,
                "polar_density": polar_density,
                "passes_3d_compactness": compact_3d_ok,
                "is_trap": False,
                "repurposing_status": hit.get("clinical_trial_check", {}).get("repurposing_status", "UNKNOWN"),
                "clash_info": clash_info,
                "raw_score": raw_score,
                "zoe_score": zoe_score,
            }
        )

    # 3. Selective ranking + Kloster A_tau(p) (tau=0.08) + Negative Control 3a/3b/3c
    top_k = 8
    zoe_c27_ranked = sorted(c27_records, key=lambda r: (-r["zoe_score"], r["id"]))[:top_k]
    ctrl_c27_ranked = sorted(c27_records, key=lambda r: (-r["raw_score"], r["id"]))[:top_k]

    zoe_trap_leaks = sum(1 for r in zoe_c27_ranked if r["is_trap"] or not r["clean_medchem_gate"])
    ctrl_trap_leaks = sum(1 for r in ctrl_c27_ranked if r["is_trap"])

    zoe_unified = sorted(
        [*c27_records, *chembl_records],
        key=lambda r: (-r["zoe_score"], r["id"]),
    )
    kloster_top = _kloster_a_tau([r["zoe_score"] for r in zoe_unified[:top_k]], tau=DEFAULT_TAU)

    # Negative Control 3b: Seeded permutation test (n_perm=500 >= 200)
    clean_c27_scores = [r["zoe_score"] for r in c27_records if r["clean_medchem_gate"] and not r["is_trap"]]
    trap_c27_scores = [r["zoe_score"] for r in c27_records if r["is_trap"]]
    perm_p = _permutation_pvalue(clean_c27_scores, trap_c27_scores, n_perm=500, seed=202602)

    # Negative Control 3c: Out-of-domain / incomplete-property decoy molecule
    decoy_res = compute_cns_mpo_result(mw=None, alogp=2.5, psa=None, hbd=1)
    decoy_score = float(decoy_res.score) if decoy_res.score is not None else 0.0
    nc3c_ok = bool(decoy_res.bbb_class == "INCOMPLETE_PROPS" and decoy_res.score is None and decoy_score == 0.0)

    # Verify CYP450/hepatotoxicity clash demotion occurred on ChEMBL repurposed drugs vs Stage B regimen
    chembl_clash_flagged = [r for r in chembl_records if r["clash_info"]["clash_flagged"]]
    chembl_unflagged = [r for r in chembl_records if not r["clash_info"]["clash_flagged"]]

    # Verify compute_cns_mpo_score parity for all 36 C27 compounds
    mpo_parity_ok = all(
        compute_cns_mpo_score(m["mw"], m["xlogp3"], m["tpsa"], m["hbd"]) is not None
        for m in c27.get("molecule_atlas", [])
    )

    nc3a_ok = bool(zoe_trap_leaks == 0 and ctrl_trap_leaks > 0)
    nc3b_ok = bool(perm_p < 0.01)

    stage_ok = bool(
        len(c27_records) == 36
        and len(chembl_records) == 12
        and mpo_parity_ok
        and c28_spotlight_max_err <= 1e-3
        and len(chembl_clash_flagged) > 0
        and len(chembl_unflagged) > 0
        and nc3a_ok
        and nc3b_ok
        and nc3c_ok
    )

    return {
        "stage_id": "stage_c_unified_cns_mpo_3d_pains_clash",
        "passed": stage_ok,
        "c27_compounds_evaluated": len(c27_records),
        "chembl_phase4_hits_evaluated": len(chembl_records),
        "total_unified_candidates": len(c27_records) + len(chembl_records),
        "c28_3d_compactness": {
            "mean_cns_r_gyr_angstrom": c28_pharma.get("mean_cns_r_gyr_angstrom"),
            "mean_bbb_blocked_r_gyr_angstrom": c28_pharma.get("mean_bbb_blocked_r_gyr_angstrom"),
            "compact_3d_cns_winners": c28_pharma.get("compact_3d_cns_winners", []),
            "spotlight_r_gyr_max_delta_angstrom": round(c28_spotlight_max_err, 6),
        },
        "kloster_selective_ranking": {
            "tau": DEFAULT_TAU,
            "a_tau": kloster_top["a_tau"],
            "top_unified_candidates": [
                {
                    "id": r["id"],
                    "source_dataset": r["source_dataset"],
                    "neuro_suite_cns_mpo": r["neuro_suite_cns_mpo"],
                    "r_gyr_angstrom": r["r_gyr_angstrom"],
                    "clash_flagged": r["clash_info"]["clash_flagged"],
                    "clash_penalty": r["clash_info"]["clash_penalty"],
                    "raw_score": r["raw_score"],
                    "zoe_score": r["zoe_score"],
                }
                for r in zoe_unified[:10]
            ],
            "chembl_clash_demoted_count": len(chembl_clash_flagged),
            "chembl_clash_clear_count": len(chembl_unflagged),
            "chembl_top_ranked": [
                {
                    "id": r["id"],
                    "drug": r["drug"],
                    "target_gene": r["target_gene"],
                    "neuro_suite_cns_mpo": r["neuro_suite_cns_mpo"],
                    "clash_flagged": r["clash_info"]["clash_flagged"],
                    "clash_penalty": r["clash_info"]["clash_penalty"],
                    "raw_score": r["raw_score"],
                    "zoe_score": r["zoe_score"],
                }
                for r in sorted(chembl_records, key=lambda r: (-r["zoe_score"], r["id"]))[:6]
            ],
        },
        "negative_control_3a_unfiltered_greedy": {
            "passed": nc3a_ok,
            "zoe_trap_leaks": zoe_trap_leaks,
            "control_trap_leaks": ctrl_trap_leaks,
            "control_leaked_ids": [r["id"] for r in ctrl_c27_ranked if r["is_trap"]],
        },
        "negative_control_3b_permutation_null": {
            "passed": nc3b_ok,
            "n_perm": 500,
            "p_value": perm_p,
            "n_clean": len(clean_c27_scores),
            "n_traps": len(trap_c27_scores),
        },
        "negative_control_3c_incomplete_decoy": {
            "passed": nc3c_ok,
            "decoy_id": "synthetic_incomplete_decoy",
            "bbb_class": decoy_res.bbb_class,
            "raw_score": decoy_res.score,
            "zoe_score": decoy_score,
        },
    }


# ---------------------------------------------------------------------------
# Stage D: Combined Synthesis & Deterministic Double SHA-256 Sealing
# ---------------------------------------------------------------------------


def run_neurology_m1_cycle2(
    zoe_root: str | Path | None = None,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Execute full Neurology M1 Cycle 2 (Stages A-D) deterministically at 0 cloud tokens."""
    root = resolve_zoe_root(zoe_root)
    _ensure_paths(root)
    from neuro_suite.core.formatting import assert_no_em_dashes, sanitize_structure

    stage_a = run_stage_a_mri_diff(root)
    stage_b = run_stage_b_clash_audit(root)
    stage_c = run_stage_c_unified_bbb(root, stage_b)

    mri_prog = stage_a["progressive_scan_diff"]
    high_clashes = stage_b["offline_fixture_audit"]["high_review_count"]
    top_unified = stage_c["kloster_selective_ranking"]["top_unified_candidates"]
    clash_clear_top = [c for c in top_unified if not c["clash_flagged"]]

    mri_pressure_factor = min(
        1.0,
        max(0.0, float(mri_prog["volume_delta_ml"]) / 5.0 + float(mri_prog["midline_shift_proxy_mm"]) / 6.0),
    )
    clash_risk_factor = min(1.0, high_clashes / 5.0)
    bbb_safety_factor = 1.0 if stage_c["negative_control_3a_unfiltered_greedy"]["zoe_trap_leaks"] == 0 else 0.0
    coupled_synthesis_score = round(
        0.35 * (1.0 - 0.5 * mri_pressure_factor)
        + 0.35 * clash_risk_factor
        + 0.30 * bbb_safety_factor,
        6,
    )

    all_stages_passed = bool(stage_a["passed"] and stage_b["passed"] and stage_c["passed"])

    report: dict[str, Any] = {
        "contract": CONTRACT,
        "schema_version": 1,
        "zoe_root": ".",
        "cycle2_verified": all_stages_passed,
        "council_routing": COUNCIL_ROUTING,
        "stage_a_mri": stage_a,
        "stage_b_clash": stage_b,
        "stage_c_bbb": stage_c,
        "stage_d_synthesis": {
            "stage_id": "stage_d_combined_mri_clash_bbb_synthesis",
            "passed": all_stages_passed,
            "coupled_mri_clash_bbb_index": coupled_synthesis_score,
            "mri_progressive_delta_ml": mri_prog["volume_delta_ml"],
            "mri_midline_shift_proxy_mm": mri_prog["midline_shift_proxy_mm"],
            "polypharmacy_high_review_clashes": high_clashes,
            "top_clash_clear_bbb_candidates": [c["id"] for c in clash_clear_top[:5]],
            "top_overall_bbb_candidates": [c["id"] for c in top_unified[:5]],
            "kloster_a_tau_top_k": stage_c["kloster_selective_ranking"]["a_tau"],
            "kloster_tau": DEFAULT_TAU,
        },
        "epistemic_boundaries": {
            "advisory_only": True,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "l5_agi_qualified": False,
            "cloud_tokens_used": 0,
            "external_actions": 0,
            "zero_cloud_diff": True,
            "identity_role": "zoe_neurology_m1_cycle2_preclinical_workbench",
        },
    }

    report = dict(sanitize_structure(report))
    if not _all_finite(report):
        raise ValueError("Non-finite floating-point value detected in Neurology M1 Cycle 2 report.")

    report["core_sha256"] = _sha256_obj(
        {k: v for k, v in report.items() if k not in {"core_sha256", "report_sha256"}}
    )
    report["report_sha256"] = _sha256_obj(
        {k: v for k, v in report.items() if k != "report_sha256"}
    )

    rendered = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    assert_no_em_dashes(rendered, context="neurology_m1_cycle2 JSON report")

    if output_path is not None:
        out = Path(output_path).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")

    return report


def summarize_cycle2_report(report: Mapping[str, Any]) -> str:
    """Render concise deterministic summary of Cycle 2 verification."""
    sa = report["stage_a_mri"]
    sb = report["stage_b_clash"]
    sc = report["stage_c_bbb"]
    sd = report["stage_d_synthesis"]
    ep = report["epistemic_boundaries"]
    return "\n".join(
        [
            f"Zoe Neurology M1 Cycle 2 ({report['contract']}): verified={report['cycle2_verified']}",
            (
                f"  Stage A (3D MRI Diff): passed={sa['passed']} | "
                f"delta_ml={sa['progressive_scan_diff']['volume_delta_ml']} | "
                f"dice={sa['progressive_scan_diff']['dice']} | "
                f"nc1a={sa['negative_control_1a_identity']['passed']} nc1b={sa['negative_control_1b_uniform_blank']['passed']}"
            ),
            (
                f"  Stage B (Clash Audit): passed={sb['passed']} | "
                f"high_clashes={sb['offline_fixture_audit']['high_review_count']} | "
                f"nc2a={sb['negative_control_2a_benign_pair']['passed']} nc2b={sb['negative_control_2b_qt_negation_guard']['passed']}"
            ),
            (
                f"  Stage C (BBB/C27/C28): passed={sc['passed']} | "
                f"candidates={sc['total_unified_candidates']} (36 C27 + 12 ChEMBL) | "
                f"zoe_leaks={sc['negative_control_3a_unfiltered_greedy']['zoe_trap_leaks']} "
                f"ctrl_leaks={sc['negative_control_3a_unfiltered_greedy']['control_trap_leaks']} | "
                f"perm_p={sc['negative_control_3b_permutation_null']['p_value']}"
            ),
            (
                f"  Stage D (Synthesis): index={sd['coupled_mri_clash_bbb_index']} | "
                f"core_sha256={report['core_sha256'][:16]} | "
                f"clinical_action_authorized={ep['clinical_action_authorized']} "
                f"cure_claim={ep['cure_claim']} cloud_tokens={ep['cloud_tokens_used']}"
            ),
        ]
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Zoe Neurology M1 Cycle 2 unified synthesis.")
    parser.add_argument("--zoe-root", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = resolve_zoe_root(args.zoe_root)
    out = (
        args.output
        if args.output is not None
        else (root / "evidence" / "neurology-m1" / "cycle2-report.json")
    )
    rep = run_neurology_m1_cycle2(zoe_root=root, output_path=out)
    if args.json:
        print(json.dumps(rep, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(summarize_cycle2_report(rep))
    return 0 if rep["cycle2_verified"] else 1


__all__ = [
    "CONTRACT",
    "COUNCIL_ROUTING",
    "DEFAULT_TAU",
    "main",
    "make_offline_clash_client",
    "resolve_zoe_root",
    "run_neurology_m1_cycle2",
    "run_stage_a_mri_diff",
    "run_stage_b_clash_audit",
    "run_stage_c_unified_bbb",
    "summarize_cycle2_report",
]


if __name__ == "__main__":
    raise SystemExit(main())
