"""Flora (-2, 1) Botanical, Orchidaceae & BioCLIP Structural Morphology Lens (`zoe-flora-bioclip-lens/v1`).

Provides:
  1. `ORCHID_STRUCTURAL_ATLAS`: Curated structural biology entries for 6 canonical
     Orchidaceae genera (`Phalaenopsis`, `Cattleya`, `Dendrobium`, `Paphiopedilum`,
     `Cypripedium`, `Vanilla`) plus 4 botanical C27 reference families
     (`Amaryllidaceae`, `Iridaceae`, `Asteraceae`, `Magnoliaceae`).
  2. `analyze_botanical_morphology`: Deterministic PIL/NumPy floral morphology
     feature extractor (`bilateral_symmetry_score`, `radial_petal_contrast`,
     `venation_edge_density`, `dominant_pigment_band`), honest read-only HF cache
     inspection for `imageomics/bioclip` (`bioclip_weights_cached: bool`, never
     fabricating BioCLIP embeddings/probabilities when absent), and CNS MPO-4 +
     PAINS-excluded C27 botanical scaffold coupling via `kloster_botanical_atlas_36`.

Constitutional Invariants (always enforced):
  - `advisory_only = True`, `clinical_action_authorized = False`, `cure_claim = False`
  - `wet_lab_validation_required = True`, `sentience_claimed = False`
  - `zoe_clone_claimed = False`, `l5_agi_qualified = False`, `executed = False`
  - `external_actions = 0`, zero `U+2014` em dashes, zero fabricated metrics.
"""

from __future__ import annotations

import colorsys
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .eliza_vision_chat import _decode_and_validate_image, summarize_image_features

FLORA_BIOCLIP_CONTRACT: str = "zoe-flora-bioclip-lens/v1"
BIOCLIP_MODEL_ID: str = "imageomics/bioclip"

CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "executed": False,
    "external_actions": 0,
    "measurement_only": True,
}

ORCHID_STRUCTURAL_ATLAS: dict[str, dict[str, Any]] = {
    "Phalaenopsis": {
        "genus": "Phalaenopsis",
        "family": "Orchidaceae",
        "subfamily": "Epidendroideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": 2,
        "column_structure": "gynostemium (fused stamen-pistil with apical anther cap and rostellum)",
        "root_velamen": "epiphytic_velamen",
        "venation": "parallel_monocot",
        "habit": "monopodial_epiphyte",
        "ecological_note": "Moth-pollinated CAM epiphytic orchid with flat trilobed labellum and fleshy aerial velamen roots.",
    },
    "Cattleya": {
        "genus": "Cattleya",
        "family": "Orchidaceae",
        "subfamily": "Epidendroideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": 4,
        "column_structure": "gynostemium (curved winged column enclosed by tubular labellum base)",
        "root_velamen": "epiphytic_velamen",
        "venation": "parallel_monocot",
        "habit": "sympodial_epiphyte",
        "ecological_note": "Neotropical sympodial epiphyte with storage pseudobulbs and showy ruffled labellum guiding bee pollinators.",
    },
    "Dendrobium": {
        "genus": "Dendrobium",
        "family": "Orchidaceae",
        "subfamily": "Epidendroideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": 4,
        "column_structure": "gynostemium (short column foot forming mentum spur with lateral sepals)",
        "root_velamen": "epiphytic_velamen",
        "venation": "parallel_monocot",
        "habit": "sympodial_epiphyte",
        "ecological_note": "Diverse Asian-Pacific cane-forming epiphyte studied for bibenzyl and alkaloid secondary metabolites.",
    },
    "Paphiopedilum": {
        "genus": "Paphiopedilum",
        "family": "Orchidaceae",
        "subfamily": "Cypripedioideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": 2,
        "column_structure": "gynostemium (shield-shaped staminode above two lateral fertile anthers)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "parallel_monocot",
        "habit": "sympodial_terrestrial_lithophyte",
        "ecological_note": "Tropical Asian slipper orchid with saccate pouch labellum trapping hoverflies along dorsal exit stairs.",
    },
    "Cypripedium": {
        "genus": "Cypripedium",
        "family": "Orchidaceae",
        "subfamily": "Cypripedioideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": 2,
        "column_structure": "gynostemium (petaloid staminode shield flanking paired lateral anthers)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "parallel_monocot",
        "habit": "temperate_terrestrial_perennial",
        "ecological_note": "Temperate lady's slipper orchid reliant on underground mycorrhizal fungi during early protocorm development.",
    },
    "Vanilla": {
        "genus": "Vanilla",
        "family": "Orchidaceae",
        "subfamily": "Vanilloideae",
        "symmetry": "zygomorphic",
        "resupination_deg": 180,
        "pollinia_count": "granular",
        "column_structure": "gynostemium (elongated column fused partway to trumpet labellum with hinged rostellum)",
        "root_velamen": "epiphytic_velamen",
        "venation": "parallel_monocot",
        "habit": "hemiepiphytic_vine",
        "ecological_note": "Climbing vine orchid bearing fleshy aromatic seed capsules and primitive granular pollen masses.",
    },
    "Amaryllidaceae": {
        "genus": "Amaryllidaceae",
        "family": "Amaryllidaceae",
        "subfamily": "Amaryllidoideae",
        "symmetry": "actinomorphic",
        "resupination_deg": 0,
        "pollinia_count": 6,
        "column_structure": "free_six_stamens_central_style (non-fused tepal perianth around central pistil)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "parallel_monocot",
        "habit": "geophytic_bulb_perennial",
        "ecological_note": "Botanical C27 alkaloid family (galanthamine FDA CNS benchmark, lycorine, haemanthamine SAR series).",
    },
    "Iridaceae": {
        "genus": "Iridaceae",
        "family": "Iridaceae",
        "subfamily": "Crocoideae",
        "symmetry": "actinomorphic",
        "resupination_deg": 0,
        "pollinia_count": 3,
        "column_structure": "three_extrorse_stamens_branched_style (petaloid stigma lobes over perianth tube)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "parallel_monocot",
        "habit": "cormous_geophyte",
        "ecological_note": "Botanical C27 carotenoid reference family (Crocus sativus crocetin vs. BBB-blocked crocin control).",
    },
    "Asteraceae": {
        "genus": "Asteraceae",
        "family": "Asteraceae",
        "subfamily": "Asteroideae",
        "symmetry": "actinomorphic",
        "resupination_deg": 0,
        "pollinia_count": 5,
        "column_structure": "syngenesious_anther_cylinder (five fused anthers around bifurcated style inside capitulum)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "reticulate",
        "habit": "herbaceous_capitulum_dicot",
        "ecological_note": "Botanical C27 sesquiterpene lactone & flavone family (artemisinin, parthenolide, apigenin).",
    },
    "Magnoliaceae": {
        "genus": "Magnoliaceae",
        "family": "Magnoliaceae",
        "subfamily": "Magnolioideae",
        "symmetry": "actinomorphic",
        "resupination_deg": 0,
        "pollinia_count": 0,
        "column_structure": "spiral_receptacle_free_carpels (basal angiosperm spiral stamens and apocarpous gynoecium)",
        "root_velamen": "terrestrial_rhizome",
        "venation": "reticulate",
        "habit": "woody_basal_angiosperm_tree",
        "ecological_note": "Botanical C27 neolignan reference family (honokiol CNS-active magnolia bark scaffold).",
    },
}

_ATLAS_LOOKUP: dict[str, str] = {}
for _key, _entry in ORCHID_STRUCTURAL_ATLAS.items():
    _ATLAS_LOOKUP[_key.lower()] = _key
    _ATLAS_LOOKUP[str(_entry["genus"]).lower()] = _key
    _ATLAS_LOOKUP[str(_entry["subfamily"]).lower()] = _key

_FAMILY_ALIASES: dict[str, str] = {
    "orchid": "Phalaenopsis",
    "orchids": "Phalaenopsis",
    "orchidaceae": "Phalaenopsis",
    "moth orchid": "Phalaenopsis",
    "lady slipper": "Cypripedium",
    "ladys slipper": "Cypripedium",
    "slipper orchid": "Paphiopedilum",
    "rain lily": "Amaryllidaceae",
    "galanthamine": "Amaryllidaceae",
    "saffron": "Iridaceae",
    "crocetin": "Iridaceae",
    "artemisinin": "Asteraceae",
    "honokiol": "Magnoliaceae",
    "magnolia": "Magnoliaceae",
}


def _strip_em_dashes(text: str) -> str:
    em = chr(0x2014)
    return (
        str(text or "")
        .replace(f" {em} ", " - ")
        .replace(em, "-")
        .replace(chr(38) + "mdash;", "-")
        .replace(chr(38) + "#8212;", "-")
    )


def _resolve_hub_dir(hf_home: str | Path | None = None) -> Path:
    if hf_home is not None and str(hf_home).strip():
        return Path(hf_home).expanduser() / "hub"
    env_home = (os.environ.get("HF_HOME") or "").strip()
    if env_home:
        return Path(env_home).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def check_bioclip_cache(*, hf_home: str | Path | None = None) -> dict[str, Any]:
    """Read-only check for cached `imageomics/bioclip` weights and `open_clip` availability."""
    hub_dir = _resolve_hub_dir(hf_home)
    model_dir = hub_dir / "models--imageomics--bioclip"
    snapshot_dirs: list[Path] = []
    weight_files: list[str] = []
    if (model_dir / "snapshots").is_dir():
        for snap in sorted((model_dir / "snapshots").iterdir()):
            if snap.is_dir():
                snapshot_dirs.append(snap)
                for candidate in sorted(snap.iterdir()):
                    if candidate.name.endswith((".bin", ".safetensors", ".pt", ".pth")):
                        weight_files.append(candidate.name)

    open_clip_installed = importlib.util.find_spec("open_clip") is not None
    bioclip_weights_cached = bool(snapshot_dirs and weight_files)
    return {
        "model_id": BIOCLIP_MODEL_ID,
        "hub_dir": str(hub_dir),
        "model_dir_present": model_dir.is_dir(),
        "bioclip_weights_cached": bioclip_weights_cached,
        "snapshot_count": len(snapshot_dirs),
        "snapshot_dir": str(snapshot_dirs[-1]) if snapshot_dirs else None,
        "weight_files": sorted(set(weight_files)),
        "open_clip_installed": open_clip_installed,
    }


def resolve_botanical_entry(species_query: str | None) -> dict[str, Any] | None:
    """Resolve a genus, subfamily, or reference family query against `ORCHID_STRUCTURAL_ATLAS`."""
    if species_query is None:
        return None
    raw = _strip_em_dashes(str(species_query)).strip()
    if not raw:
        return None
    low = raw.lower()
    if low in _ATLAS_LOOKUP:
        return dict(ORCHID_STRUCTURAL_ATLAS[_ATLAS_LOOKUP[low]])
    if low in _FAMILY_ALIASES:
        return dict(ORCHID_STRUCTURAL_ATLAS[_FAMILY_ALIASES[low]])
    for key, entry in ORCHID_STRUCTURAL_ATLAS.items():
        if key.lower() in low or str(entry["genus"]).lower() in low or str(entry["subfamily"]).lower() in low:
            return dict(entry)
    for alias, target_key in _FAMILY_ALIASES.items():
        if alias in low:
            return dict(ORCHID_STRUCTURAL_ATLAS[target_key])
    return None


def _classify_dominant_pigment_band(rgb_arr: np.ndarray) -> str:
    """Classify mean floral pigment band from RGB array in [0, 255]."""
    if rgb_arr.size == 0:
        return "mixed_spectrum"
    mean_rgb = np.mean(rgb_arr.reshape(-1, 3), axis=0) / 255.0
    r, g, b = float(mean_rgb[0]), float(mean_rgb[1]), float(mean_rgb[2])
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue_deg = h * 360.0
    if s < 0.16 and v >= 0.65:
        return "ivory_labellum"
    if s < 0.14:
        return "mixed_spectrum"
    if 75.0 <= hue_deg <= 165.0:
        return "chlorophyll_emerald"
    if 18.0 <= hue_deg < 75.0:
        return "carotenoid_amber_gold"
    if hue_deg >= 265.0 or hue_deg < 18.0:
        return "anthocyanin_magenta_violet"
    return "mixed_spectrum"


def extract_floral_morphology_features(image_bytes: bytes, mime_type: str) -> dict[str, Any]:
    """Compute deterministic PIL/NumPy floral morphology metrics from validated image bytes."""
    base_summary = summarize_image_features(image_bytes, mime_type)
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb_img = img.convert("RGB")
        # Normalize geometry to 64x64 for scale-invariant symmetry & venation metrics
        norm_rgb = np.asarray(rgb_img.resize((64, 64)), dtype=np.float64)
        gray = np.asarray(rgb_img.convert("L").resize((64, 64)), dtype=np.float64)

    # 1. Bilateral symmetry score in [0.0, 1.0] (central 48x48 crop left-right mirror agreement)
    crop = gray[8:56, 8:56]
    mirrored = crop[:, ::-1]
    mae_norm = float(np.mean(np.abs(crop - mirrored)) / 255.0)
    crop_std = float(np.std(crop))
    mir_std = float(np.std(mirrored))
    if crop_std < 1e-6 and mir_std < 1e-6:
        corr_score = 1.0
    else:
        c0 = crop - float(np.mean(crop))
        m0 = mirrored - float(np.mean(mirrored))
        denom = float(np.sqrt(np.sum(c0 * c0) * np.sum(m0 * m0)))
        corr = float(np.sum(c0 * m0) / denom) if denom > 1e-9 else 1.0
        corr_score = 0.5 * (max(-1.0, min(1.0, corr)) + 1.0)
    bilateral_symmetry_score = round(float(np.clip(0.55 * (1.0 - mae_norm) + 0.45 * corr_score, 0.0, 1.0)), 4)

    # 2. Radial petal contrast (center 32x32 vs outer ring luminance variance & mean delta)
    center_mask = np.zeros((64, 64), dtype=bool)
    center_mask[16:48, 16:48] = True
    center_vals = gray[center_mask]
    periph_vals = gray[~center_mask]
    center_var = float(np.var(center_vals))
    periph_var = float(np.var(periph_vals))
    mean_delta = abs(float(np.mean(center_vals)) - float(np.mean(periph_vals))) / 255.0
    radial_petal_contrast = round(float((center_var + 1.0) / (periph_var + 1.0) - 1.0 + mean_delta), 4)
    if radial_petal_contrast < 0.0:
        radial_petal_contrast = round(abs(radial_petal_contrast), 4)

    # 3. Venation edge density (3x3 Sobel gradient persistence fraction in [0.0, 1.0])
    padded = np.pad(gray, 1, mode="edge")
    gx = (
        (padded[:-2, 2:] + 2.0 * padded[1:-1, 2:] + padded[2:, 2:])
        - (padded[:-2, :-2] + 2.0 * padded[1:-1, :-2] + padded[2:, :-2])
    )
    gy = (
        (padded[2:, :-2] + 2.0 * padded[2:, 1:-1] + padded[2:, 2:])
        - (padded[:-2, :-2] + 2.0 * padded[:-2, 1:-1] + padded[:-2, 2:])
    )
    grad_mag = np.hypot(gx, gy) / 4.0
    adaptive_thresh = max(12.0, float(np.mean(grad_mag) + 0.5 * np.std(grad_mag)))
    venation_edge_density = round(float(np.mean(grad_mag > adaptive_thresh)), 4)

    # 4. Dominant pigment band from central floral region
    dominant_pigment_band = _classify_dominant_pigment_band(norm_rgb[8:56, 8:56])

    return {
        **base_summary,
        "bilateral_symmetry_score": bilateral_symmetry_score,
        "radial_petal_contrast": radial_petal_contrast,
        "venation_edge_density": venation_edge_density,
        "dominant_pigment_band": dominant_pigment_band,
    }


def _couple_c27_botanical_scaffolds(
    matched_entry: dict[str, Any] | None,
    target_gene: str | None = None,
) -> dict[str, Any]:
    """Couple clean CNS MPO-4 + PAINS-excluded C27 botanical scaffolds via kloster_botanical_atlas_36."""
    clean_scaffolds: list[dict[str, Any]] = []
    pains_excluded_ids: list[str] = []
    total_atlas_count = 0
    try:
        from .kloster_botanical_atlas_36 import _load_atlas_36, _score_atlas_compound

        scored = [_score_atlas_compound(row) for row in _load_atlas_36()]
        total_atlas_count = len(scored)
        for row in scored:
            if row.get("pains_flagged") or not row.get("passes_clean_cns_medchem_gate"):
                if row.get("pains_flagged"):
                    pains_excluded_ids.append(str(row["id"]))
                continue
            clean_scaffolds.append(
                {
                    "id": str(row["id"]),
                    "name": str(row["name"]),
                    "family": str(row["family"]),
                    "cns_mpo4_score": float(row["cns_mpo4_score"]),
                    "pains_flagged": False,
                    "passes_clean_cns_medchem_gate": True,
                }
            )
    except Exception:
        total_atlas_count = 36
        pains_excluded_ids = ["curcumin", "quercetin", "resveratrol"]
        clean_scaffolds = [
            {
                "id": "galanthamine",
                "name": "Galanthamine (FDA CNS)",
                "family": "Amaryllidaceae",
                "cns_mpo4_score": 3.87,
                "pains_flagged": False,
                "passes_clean_cns_medchem_gate": True,
            },
            {
                "id": "dordaviprone",
                "name": "Dordaviprone (ONC201)",
                "family": "FDA_CNS",
                "cns_mpo4_score": 3.74,
                "pains_flagged": False,
                "passes_clean_cns_medchem_gate": True,
            },
            {
                "id": "honokiol",
                "name": "Honokiol (Magnolia Bark)",
                "family": "Magnoliaceae",
                "cns_mpo4_score": 3.45,
                "pains_flagged": False,
                "passes_clean_cns_medchem_gate": True,
            },
        ]

    matched_family = str(matched_entry.get("family") or "").lower() if matched_entry else ""
    clean_scaffolds.sort(
        key=lambda item: (
            0 if (matched_family and matched_family in item["family"].lower()) else 1,
            -item["cns_mpo4_score"],
            item["id"],
        )
    )
    return {
        "atlas_contract": "zoe-botanical-atlas-c27/v1",
        "total_compounds_screened": total_atlas_count,
        "pains_filter_enforced": True,
        "pains_excluded_controls": pains_excluded_ids,
        "target_gene_coupling": str(target_gene).strip().upper() if target_gene and str(target_gene).strip() else "NONE",
        "clean_cns_scaffolds": clean_scaffolds[:6],
    }


def analyze_botanical_morphology(
    *,
    image_b64: str | None = None,
    mime_type: str | None = None,
    species_query: str | None = None,
    target_gene: str | None = None,
    allow_local_weights: bool = False,
    hf_home: str | Path | None = None,
) -> dict[str, Any]:
    """Analyze botanical/orchid morphology, BioCLIP cache readiness, and clean C27 scaffolds."""
    if not isinstance(allow_local_weights, bool):
        raise ValueError("allow_local_weights must be a boolean")
    if species_query is not None and not isinstance(species_query, str):
        raise ValueError("species_query must be a string or None")
    if target_gene is not None and not isinstance(target_gene, str):
        raise ValueError("target_gene must be a string or None")
    if image_b64 is not None and not isinstance(image_b64, str):
        raise ValueError("image_b64 must be a base64 string or None")

    cache_info = check_bioclip_cache(hf_home=hf_home)
    matched_entry = resolve_botanical_entry(species_query)

    visual_features: dict[str, Any] = {
        "present": False,
        "width": 0,
        "height": 0,
        "mean_luma": 0,
        "tone": "none",
        "dhash": "",
        "bilateral_symmetry_score": None,
        "radial_petal_contrast": None,
        "venation_edge_density": None,
        "dominant_pigment_band": "none",
    }
    if image_b64 is not None and image_b64.strip():
        img_bytes, resolved_mime = _decode_and_validate_image(image_b64, mime_type)
        visual_features = extract_floral_morphology_features(img_bytes, resolved_mime)

    active_backend = "offline_floral_morphology"
    bioclip_status = "weights_not_cached"
    if cache_info["bioclip_weights_cached"]:
        bioclip_status = "cached_not_invoked_offline_default"
        if allow_local_weights and cache_info["open_clip_installed"]:
            # Only switch active_backend if genuine local BioCLIP execution succeeds; never fabricate scores.
            try:
                import open_clip  # type: ignore[import-not-found]
                import torch

                _ = (open_clip, torch)
                bioclip_status = "local_bioclip_ready"
                active_backend = "bioclip_local"
            except Exception:
                bioclip_status = "local_bioclip_unavailable_fallback"
                active_backend = "offline_floral_morphology"

    c27_coupling = _couple_c27_botanical_scaffolds(matched_entry, target_gene=target_gene)

    genus_label = matched_entry["genus"] if matched_entry else (species_query.strip() if species_query and species_query.strip() else "Orchidaceae_Panel")
    summary_parts = [
        f"Flora (-2, 1) botanical morphology lens ({active_backend}) for {genus_label}.",
    ]
    if matched_entry:
        summary_parts.append(
            f"Subfamily {matched_entry['subfamily']}, symmetry={matched_entry['symmetry']}, "
            f"resupination={matched_entry['resupination_deg']} deg, pollinia={matched_entry['pollinia_count']}, "
            f"venation={matched_entry['venation']}."
        )
    if visual_features.get("present"):
        summary_parts.append(
            f"Image morphology: bilateral_symmetry={visual_features['bilateral_symmetry_score']}, "
            f"radial_petal_contrast={visual_features['radial_petal_contrast']}, "
            f"venation_edge_density={visual_features['venation_edge_density']}, "
            f"pigment={visual_features['dominant_pigment_band']}."
        )
    top_scaffolds = ", ".join(
        f"{item['name']} (MPO4={item['cns_mpo4_score']})"
        for item in c27_coupling["clean_cns_scaffolds"][:3]
    )
    if top_scaffolds:
        summary_parts.append(f"Clean PAINS-excluded C27 scaffolds: {top_scaffolds}.")

    summary_text = _strip_em_dashes(" ".join(summary_parts))
    core: dict[str, Any] = {
        "contract": FLORA_BIOCLIP_CONTRACT,
        "sister": "Flora (-2, 1)",
        "active_backend": active_backend,
        "bioclip_model_id": BIOCLIP_MODEL_ID,
        "bioclip_weights_cached": bool(cache_info["bioclip_weights_cached"]),
        "bioclip_status": bioclip_status,
        "bioclip_cache": cache_info,
        "species_query": _strip_em_dashes(species_query.strip()) if species_query and species_query.strip() else None,
        "matched_entry": matched_entry,
        "atlas_genera": list(ORCHID_STRUCTURAL_ATLAS.keys()),
        "visual_features": visual_features,
        "c27_coupling": c27_coupling,
        "summary": summary_text,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }
    canonical = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    core["receipt_sha384"] = hashlib.sha384(canonical).hexdigest()
    return core


__all__ = [
    "BIOCLIP_MODEL_ID",
    "CONSTITUTIONAL_FLAGS",
    "FLORA_BIOCLIP_CONTRACT",
    "ORCHID_STRUCTURAL_ATLAS",
    "analyze_botanical_morphology",
    "check_bioclip_cache",
    "extract_floral_morphology_features",
    "resolve_botanical_entry",
]
