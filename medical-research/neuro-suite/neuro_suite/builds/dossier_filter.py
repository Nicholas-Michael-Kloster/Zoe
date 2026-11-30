"""Build 4 (Tosi 1,-1): Filter Live Neuro-Oncology Dossier by Subtype & U.S. Region."""

from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.cns_mpo import compute_cns_mpo
from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    render_md_footer,
    render_md_header,
    sanitize_structure,
    utc_now_iso,
)
from neuro_suite.core.http import (
    ApiError,
    HttpClient,
    get_default_client,
)
from neuro_suite.core.validation import (
    US_CENSUS_REGIONS,
    US_STATES,
    ValidationError,
    expand_region,
    normalize_state,
    validate_float_range,
    validate_int_range,
    validate_nonempty_str,
)

BUILD_ID: str = "4"
SISTER: str = "Tosi"
COORDS: tuple[int, int] = (1, -1)
SUBCOMMAND: str = "dossier"
ALIASES: tuple[str, ...] = ("dossier-filter",)

BIO_BERT_PATH = Path("/media/cowboy/research/zoe-monorepo/components/bio-bert")
DEFAULT_DATA_DIR = Path("/home/cowboy/medical_research/neuro_oncology_live")
DEFAULT_REFRESH_CACHE_DIR = Path.home() / ".cache" / "neuro_suite" / "dossier"

CTGOV_STUDY_BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

PILLAR_FILENAMES: dict[str, str] = {
    "trials": "clinical_trials_live.json",
    "drugs": "chembl_bbb_cns_mpo.json",
    "proteins": "uniprot_biobert_homology.json",
    "pubmed": "pubmed_evidence_live.json",
}

_STATE_NAME_BY_LOWER: dict[str, str] = {
    name.lower(): name for name in US_STATES.values()
}
_REGION_CANONICAL_BY_LOWER: dict[str, str] = {
    region.lower(): region for region in US_CENSUS_REGIONS
}
_US_COUNTRIES = frozenset({"united states", "usa", "us"})

SUBTYPE_PROFILES: dict[str, dict[str, tuple[str, ...]]] = {
    "meningioma": {
        "aliases": ("meningioma", "meningiomas"),
        "tracks": ("Meningioma_Targeted_and_Radioligand",),
        "topics": ("Meningioma_Targeted_and_PRRT",),
        "trial_keywords": (
            "meningioma",
            "nf2",
            "dotatate",
            "lutathera",
            "sstr2",
            "smo",
            "akt1",
            "pik3ca",
            "abemaciclib",
            "everolimus",
            "merlin",
            "zanzalintinib",
        ),
        "drug_keywords": (
            "meningioma",
            "abemaciclib",
            "everolimus",
            "sstr2",
            "nf2",
            "smo",
            "akt1",
            "pik3ca",
        ),
        "protein_keywords": (
            "meningioma",
            "nf2",
            "merlin",
            "smo",
            "akt1",
            "pik3ca",
            "sstr2",
        ),
        "pubmed_keywords": (
            "meningioma",
            "dotatate",
            "nf2",
            "sstr2",
            "prrt",
        ),
    },
    "idh_glioma": {
        "aliases": (
            "idh_glioma",
            "idh",
            "idh1",
            "idh2",
            "idh_mutant",
            "low_grade_glioma",
            "lgg",
            "astrocytoma",
            "oligodendroglioma",
        ),
        "tracks": ("IDH_Mutant_Glioma",),
        "topics": ("IDH_Mutant_Glioma_Vorasidenib",),
        "trial_keywords": (
            "idh",
            "idh1",
            "idh2",
            "vorasidenib",
            "ivosidenib",
            "safusidenib",
            "astrocytoma",
            "oligodendroglioma",
            "low grade glioma",
            "low-grade glioma",
            "2-hg",
        ),
        "drug_keywords": (
            "idh",
            "idh1",
            "idh2",
            "vorasidenib",
            "ivosidenib",
            "safusidenib",
            "glioma",
        ),
        "protein_keywords": (
            "idh1",
            "idh2",
            "vorasidenib",
            "glioma",
            "isocitrate",
        ),
        "pubmed_keywords": (
            "idh",
            "idh1",
            "idh2",
            "vorasidenib",
            "ivosidenib",
            "low-grade glioma",
            "astrocytoma",
            "oligodendroglioma",
        ),
    },
    "gbm": {
        "aliases": (
            "gbm",
            "glioblastoma",
            "glioblastoma_multiforme",
            "high_grade_glioma",
            "hgg",
        ),
        "tracks": ("Glioblastoma_BBB_and_Immunotherapy",),
        "topics": ("Glioma_BBB_Focused_Ultrasound_and_Edema",),
        "trial_keywords": (
            "gbm",
            "glioblastoma",
            "grade 4",
            "grade iv",
            "egfrviii",
            "mgmt",
        ),
        "drug_keywords": (
            "temozolomide",
            "lomustine",
            "osimertinib",
            "olaparib",
            "dabrafenib",
            "trametinib",
            "tovorafenib",
            "egfr",
            "parp",
            "braf",
            "mek1/2",
            "recurrent glioma",
            "standard alkylator",
        ),
        "protein_keywords": (
            "gbm",
            "glioblastoma",
            "egfr",
            "pten",
            "mgmt",
            "braf",
            "pik3ca",
            "abcb1",
            "abcg2",
        ),
        "pubmed_keywords": (
            "gbm",
            "glioblastoma",
            "focused ultrasound",
            "blood-brain barrier",
            "egfr",
            "mgmt",
        ),
    },
    "edema_headache": {
        "aliases": (
            "edema_headache",
            "edema",
            "headache",
            "migraine",
            "pain",
            "cgrp",
            "headache_migraine",
        ),
        "tracks": ("Brain_Tumor_Headache_Migraine_Edema",),
        "topics": (
            "Brain_Tumor_Headache_Migraine_Pain",
            "Glioma_BBB_Focused_Ultrasound_and_Edema",
        ),
        "trial_keywords": (
            "edema",
            "headache",
            "migraine",
            "pain",
            "cgrp",
            "dexamethasone",
            "rimegepant",
            "atogepant",
            "ubrogepant",
            "sumatriptan",
            "topiramate",
            "gabapentin",
            "vegfa",
            "calca",
            "calcrl",
            "ramp1",
            "trpv1",
            "quality of life",
            "qol",
            "bevacizumab",
            "boswellia",
        ),
        "drug_keywords": (
            "edema",
            "headache",
            "migraine",
            "pain",
            "cgrp",
            "dexamethasone",
            "rimegepant",
            "atogepant",
            "ubrogepant",
            "sumatriptan",
            "topiramate",
            "gabapentin",
        ),
        "protein_keywords": (
            "edema",
            "headache",
            "migraine",
            "pain",
            "cgrp",
            "vegfa",
            "calca",
            "calcrl",
            "ramp1",
            "trpv1",
        ),
        "pubmed_keywords": (
            "edema",
            "headache",
            "migraine",
            "pain",
            "cgrp",
            "boswellia",
            "bevacizumab",
        ),
    },
    "glioma": {
        "aliases": ("glioma", "gliomas"),
        "tracks": ("IDH_Mutant_Glioma", "Glioblastoma_BBB_and_Immunotherapy"),
        "topics": (
            "IDH_Mutant_Glioma_Vorasidenib",
            "Glioma_BBB_Focused_Ultrasound_and_Edema",
        ),
        "trial_keywords": (
            "glioma",
            "glioblastoma",
            "astrocytoma",
            "oligodendroglioma",
            "idh",
            "temozolomide",
            "lomustine",
            "vorasidenib",
            "ivosidenib",
            "tovorafenib",
        ),
        "drug_keywords": (
            "glioma",
            "idh",
            "vorasidenib",
            "ivosidenib",
            "temozolomide",
            "lomustine",
            "tovorafenib",
            "dabrafenib",
            "trametinib",
            "osimertinib",
            "olaparib",
            "abemaciclib",
        ),
        "protein_keywords": (
            "glioma",
            "gbm",
            "idh1",
            "idh2",
            "egfr",
            "braf",
            "raf1",
            "pten",
            "mgmt",
            "pik3ca",
        ),
        "pubmed_keywords": (
            "glioma",
            "glioblastoma",
            "vorasidenib",
            "idh",
            "focused ultrasound",
        ),
    },
}

_SUBTYPE_ALIAS_INDEX: dict[str, str] = {
    alias: canonical
    for canonical, prof in SUBTYPE_PROFILES.items()
    for alias in prof["aliases"]
}

GENE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "SSTR2": ("dotatate", "lutathera", "somatostatin"),
    "VEGFA": ("bevacizumab", "vegf", "angiogenesis"),
    "CALCA": ("cgrp", "rimegepant", "atogepant", "ubrogepant"),
    "CALCRL": ("cgrp", "rimegepant", "atogepant", "ubrogepant"),
    "RAMP1": ("cgrp", "rimegepant", "atogepant", "ubrogepant"),
    "IDH1": ("vorasidenib", "ivosidenib", "safusidenib"),
    "IDH2": ("vorasidenib", "enasidenib"),
    "ERBB2": ("her2", "erbb-2", "tucatinib"),
    "ABCB1": ("p-glycoprotein", "mdr1", "efflux"),
    "ABCG2": ("bcrp", "efflux"),
    "NF2": ("merlin",),
    "BRAF": ("tovorafenib", "dabrafenib", "trametinib"),
    "RAF1": ("craf", "tovorafenib", "pan-raf"),
    "EGFR": ("osimertinib", "egfrviii"),
}

# Self-contained live refresh panels (zero import from run_real_neuro_oncology_pipeline.py)
TRIAL_QUERIES: tuple[tuple[str, str, str], ...] = (
    (
        "IDH_Mutant_Glioma",
        "IDH mutant glioma OR vorasidenib OR safusidenib",
        "glioma",
    ),
    (
        "Glioblastoma_BBB_and_Immunotherapy",
        "focused ultrasound OR CAR-T OR ONC201 OR dordaviprone OR vaccine",
        "glioblastoma",
    ),
    (
        "Meningioma_Targeted_and_Radioligand",
        "meningioma AND (DOTATATE OR Lutathera OR FAK OR NF2 OR SMO OR AKT1 OR abemaciclib OR bevacizumab OR proton)",
        "meningioma",
    ),
    (
        "Brain_Tumor_Headache_Migraine_Edema",
        "(headache OR migraine OR pain OR cerebral edema OR boswellia OR bevacizumab OR CGRP) AND (brain tumor OR glioma OR meningioma)",
        "brain tumor",
    ),
)

DRUG_PANEL: tuple[tuple[str, str], ...] = (
    ("VORASIDENIB", "Neuro-Oncology (IDH1/2 mutant glioma, FDA 2024)"),
    ("IVOSIDENIB", "Neuro-Oncology (IDH1 mutant, lower BBB)"),
    ("TEMOZOLOMIDE", "Neuro-Oncology (Standard alkylator, glioma)"),
    ("LOMUSTINE", "Neuro-Oncology (Nitrosourea, recurrent glioma)"),
    ("TOVORAFENIB", "Neuro-Oncology (Pan-RAF / BRAF glioma, FDA 2024)"),
    ("DABRAFENIB", "Neuro-Oncology (BRAF V600E tumor-agnostic)"),
    ("TRAMETINIB", "Neuro-Oncology (MEK1/2 inhibitor combo)"),
    ("OSIMERTINIB", "Neuro-Oncology (CNS-penetrant EGFR inhibitor)"),
    ("TUCATINIB", "Neuro-Oncology (CNS-penetrant HER2 inhibitor)"),
    ("ABEMACICLIB", "Neuro-Oncology (CDK4/6, meningioma/glioma trials)"),
    ("EVEROLIMUS", "Neuro-Oncology (mTOR, SEGA/meningioma)"),
    ("OLAPARIB", "Neuro-Oncology (PARP, DNA-repair trials)"),
    ("DEXAMETHASONE", "Edema / Pain (Corticosteroid for peritumoral edema)"),
    ("RIMEGEPANT", "Migraine / Pain (Oral CGRP receptor antagonist)"),
    ("ATOGEPANT", "Migraine / Pain (Oral CGRP receptor antagonist)"),
    ("UBROGEPANT", "Migraine / Pain (Oral CGRP receptor antagonist)"),
    ("SUMATRIPTAN", "Migraine / Pain (5-HT1B/1D agonist)"),
    ("TOPIRAMATE", "Migraine / Seizure (CNS prophylaxis)"),
    ("GABAPENTIN", "Neuropathic Pain / Headache (Alpha-2-delta)"),
)

PROTEIN_PANEL: tuple[tuple[str, str, str], ...] = (
    ("IDH1", "O75874", "Glioma Driver (Cytosolic NADP-dependent isocitrate dehydrogenase)"),
    ("IDH2", "P48735", "Glioma Driver (Mitochondrial IDH2, dual-hit by vorasidenib)"),
    ("EGFR", "P00533", "GBM Driver (Receptor tyrosine kinase, amplified/EGFRvIII)"),
    ("ERBB2", "P04626", "Brain Met / RTK Homolog (HER2, kinase domain paralog of EGFR)"),
    ("BRAF", "P15056", "Glioma Driver (Ser/Thr kinase, V600E / KIAA1549 fusion)"),
    ("RAF1", "P04049", "MAPK Kinase Paralog (CRAF, pan-RAF tovorafenib target)"),
    ("NF2", "P35240", "Meningioma Driver (Merlin tumor suppressor, lost in ~50-60%)"),
    ("PTEN", "P60484", "GBM Tumor Suppressor (PI3K/AKT pathway regulator)"),
    ("MGMT", "P16455", "Chemo Resistance DNA Repair (O6-methylguanine-DNA methyltransferase)"),
    ("SMO", "Q99835", "Skull-Base Meningioma Driver (Smoothened GPCR, Hedgehog)"),
    ("AKT1", "P31749", "Skull-Base Meningioma Driver (AKT1 E17K kinase)"),
    ("PIK3CA", "P42336", "Meningioma / Glioma Driver (PI3K catalytic subunit alpha)"),
    ("SSTR2", "P30874", "Meningioma Radioligand Target (Somatostatin receptor 2, 177Lu-DOTATATE)"),
    ("VEGFA", "P15692", "Peritumoral Cerebral Edema / Angiogenesis (Bevacizumab target)"),
    ("CALCA", "P06881", "Migraine / Trigeminal Pain Neuropeptide (Alpha-CGRP precursor)"),
    ("CALCRL", "Q16602", "Migraine / Trigeminal Pain GPCR (CGRP receptor subunit, gepants target)"),
    ("RAMP1", "O60894", "Migraine CGRP Co-Receptor (confers CGRP ligand specificity)"),
    ("TRPV1", "Q8NER1", "Meningeal / Dural Nociceptor Channel (capsaicin/acid/pain transducer)"),
    ("ABCB1", "P08183", "BBB Drug Efflux Pump (P-glycoprotein / MDR1)"),
    ("ABCG2", "Q9UNQ0", "BBB Drug Efflux Pump (BCRP)"),
)

PUBMED_TOPICS: tuple[tuple[str, str, int], ...] = (
    (
        "IDH_Mutant_Glioma_Vorasidenib",
        "(vorasidenib[Title/Abstract]) AND (glioma[Title/Abstract]) AND (2023:2026[dp])",
        5,
    ),
    (
        "Meningioma_Targeted_and_PRRT",
        "(meningioma[Title]) AND (DOTATATE OR NF2 OR targeted therapy OR molecular classification) AND (2023:2026[dp])",
        6,
    ),
    (
        "Brain_Tumor_Headache_Migraine_Pain",
        "((brain tumor[Title/Abstract] OR glioma[Title/Abstract] OR meningioma[Title/Abstract]) AND (headache[Title] OR migraine[Title] OR pain[Title])) AND (2020:2026[dp])",
        6,
    ),
    (
        "Glioma_BBB_Focused_Ultrasound_and_Edema",
        "((glioblastoma[Title] OR glioma[Title]) AND (focused ultrasound[Title/Abstract] OR blood-brain barrier[Title] OR cerebral edema[Title] OR boswellia[Title/Abstract])) AND (2023:2026[dp])",
        6,
    ),
)


def _utf8_safe_str(text: str) -> str:
    """Replace any lone UTF-16 surrogates so UTF-8 encoding cannot fail."""
    return text.encode("utf-8", errors="replace").decode("utf-8")


def _clean_text(
    s: Any,
    *,
    replacement: str = " - ",
    collapse_whitespace: bool = True,
) -> str:
    """Sanitize text via core clean_str and replace lone UTF-16 surrogates."""
    return _utf8_safe_str(
        clean_str(s, replacement=replacement, collapse_whitespace=collapse_whitespace)
    )


def _sanitize_surrogates(obj: Any) -> Any:
    """Recursively replace lone UTF-16 surrogates in strings, mappings, lists, and tuples."""
    if isinstance(obj, str):
        return _utf8_safe_str(obj)
    if isinstance(obj, Mapping):
        return {_sanitize_surrogates(k): _sanitize_surrogates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_surrogates(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(_sanitize_surrogates(item) for item in obj)
    return obj


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    return []


def _opt_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        out = float(val)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _normalize_state_name(raw_state: Any) -> str:
    cleaned = _clean_text(raw_state)
    if not cleaned:
        return ""
    upper = cleaned.upper()
    if upper in US_STATES:
        return US_STATES[upper]
    lower = cleaned.lower()
    if lower in _STATE_NAME_BY_LOWER:
        return _STATE_NAME_BY_LOWER[lower]
    return cleaned


def _extract_us_states_from_study(study: Mapping[str, Any]) -> list[str]:
    ps = _as_dict(study.get("protocolSection"))
    clm = _as_dict(ps.get("contactsLocationsModule"))
    states: set[str] = set()
    for raw_loc in _as_list(clm.get("locations")):
        loc = _as_dict(raw_loc)
        country = clean_str(loc.get("country")).lower()
        if country not in _US_COUNTRIES:
            continue
        state_name = _normalize_state_name(loc.get("state"))
        if state_name:
            states.add(state_name)
    return sorted(states)


def _canonical_region_name(region: str) -> str:
    key = re.sub(r"\s+", " ", region.strip()).lower()
    return _REGION_CANONICAL_BY_LOWER[key]


def _normalize_subtype_key(subtype: str) -> str:
    key = re.sub(r"[\s\-]+", "_", subtype.strip().lower())
    return _SUBTYPE_ALIAS_INDEX.get(key, key)


def _compile_gene_patterns(gene: str) -> tuple[re.Pattern[str], ...]:
    g_clean = clean_str(gene)
    terms = [g_clean]
    for syn in GENE_SYNONYMS.get(g_clean.upper(), ()):
        terms.append(syn)
    return tuple(
        re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])", re.IGNORECASE)
        for t in terms
        if t
    )


def _matches_patterns(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    return any(pat.search(text) for pat in patterns)


def _matches_subtype_blob(
    blob: str,
    *,
    subtype_raw: str,
    canonical_subtype: str,
    keywords_key: str,
    track_or_topic: str = "",
    track_key: str = "",
) -> bool:
    prof = SUBTYPE_PROFILES.get(canonical_subtype)
    if prof is not None:
        if track_or_topic and track_key in prof:
            if track_or_topic in prof[track_key]:
                if canonical_subtype == "edema_headache" and track_or_topic == "Glioma_BBB_Focused_Ultrasound_and_Edema":
                    # Only include edema topic for edema queries, or if keywords match
                    norm_in = re.sub(r"[\s\-]+", "_", subtype_raw.strip().lower())
                    if norm_in in ("edema", "edema_headache"):
                        return True
                else:
                    return True
        keywords = prof.get(keywords_key, ())
        low_blob = blob.lower()
        return any(kw.lower() in low_blob for kw in keywords)

    low_blob = blob.lower()
    q_low = clean_str(subtype_raw).lower()
    if q_low in low_blob:
        return True
    tokens = [tok for tok in re.split(r"[^a-z0-9]+", q_low) if len(tok) >= 2]
    return bool(tokens) and all(tok in low_blob for tok in tokens)


def _parse_fasta(txt: str) -> str:
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith(">")]
    return "".join(lines)


def _pure_python_kmers(seq: str, k: int = 4) -> set[str]:
    if len(seq) < k:
        return {seq} if seq else set()
    return {seq[i : i + k] for i in range(len(seq) - k + 1)}


def _pure_python_jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def _load_biobert_backend() -> tuple[Any, Any, Any] | None:
    """Safely attempt to import biobert without permanently mutating sys.path."""
    try:
        sf_mod = importlib.import_module("biobert.features")
        hf_mod = importlib.import_module("biobert.homolog")
        jac_mod = importlib.import_module("biobert.jaccard")
        return sf_mod.SequenceFeatures, hf_mod.HomologFinder, jac_mod.jaccard
    except Exception:
        pass

    if not (BIO_BERT_PATH.is_dir() and (BIO_BERT_PATH / "biobert" / "__init__.py").is_file()):
        return None

    path_str = str(BIO_BERT_PATH)
    added = False
    try:
        if path_str not in sys.path:
            sys.path.insert(0, path_str)
            added = True
        sf_mod = importlib.import_module("biobert.features")
        hf_mod = importlib.import_module("biobert.homolog")
        jac_mod = importlib.import_module("biobert.jaccard")
        return sf_mod.SequenceFeatures, hf_mod.HomologFinder, jac_mod.jaccard
    except Exception:
        return None
    finally:
        if added and path_str in sys.path:
            sys.path.remove(path_str)


def _fetch_pillar1_trials(client: HttpClient) -> tuple[dict[str, Any], list[str], bool]:
    results: dict[str, list[dict[str, Any]]] = {}
    seen_all: set[str] = set()
    warnings: list[str] = []
    any_ok = False

    for track, term, cond in TRIAL_QUERIES:
        params = urllib.parse.urlencode(
            {
                "query.cond": cond,
                "query.term": term,
                "filter.overallStatus": "RECRUITING",
                "query.locn": "United States",
                "pageSize": "12",
                "sort": "@relevance",
            }
        )
        url = f"{CTGOV_STUDY_BASE_URL}?{params}"
        rows: list[dict[str, Any]] = []
        try:
            data = client.fetch_json(url, timeout=25.0)
            any_ok = True
            for raw_st in _as_list(_as_dict(data).get("studies")):
                st = _as_dict(raw_st)
                ps = _as_dict(st.get("protocolSection"))
                idm = _as_dict(ps.get("identificationModule"))
                stm = _as_dict(ps.get("statusModule"))
                dsm = _as_dict(ps.get("designModule"))
                arm = _as_dict(ps.get("armsInterventionsModule"))
                clm = _as_dict(ps.get("contactsLocationsModule"))
                cdm = _as_dict(ps.get("conditionsModule"))
                spm = _as_dict(ps.get("sponsorCollaboratorsModule"))

                nct = clean_str(idm.get("nctId"))
                if not nct:
                    continue
                phases = [
                    clean_str(p).upper()
                    for p in _as_list(dsm.get("phases"))
                    if clean_str(p)
                ]
                interventions = []
                for raw_iv in _as_list(arm.get("interventions"))[:5]:
                    iv = _as_dict(raw_iv)
                    iv_type = clean_str(iv.get("type"))
                    iv_name = clean_str(iv.get("name"))
                    if iv_type and iv_name:
                        interventions.append(f"{iv_type}: {iv_name}")
                    elif iv_name or iv_type:
                        interventions.append(iv_name or iv_type)

                us_states_set: set[str] = set()
                us_sites = 0
                for raw_loc in _as_list(clm.get("locations")):
                    loc = _as_dict(raw_loc)
                    if clean_str(loc.get("country")).lower() not in _US_COUNTRIES:
                        continue
                    us_sites += 1
                    st_name = _normalize_state_name(loc.get("state"))
                    if st_name:
                        us_states_set.add(st_name)

                us_states = sorted(us_states_set)
                lead = clean_str(_as_dict(spm.get("leadSponsor")).get("name"))
                rows.append(
                    {
                        "nct_id": nct,
                        "url": f"https://clinicaltrials.gov/study/{nct}",
                        "title": clean_str(idm.get("briefTitle")),
                        "phases": phases,
                        "status": clean_str(stm.get("overallStatus")),
                        "enrollment": _as_dict(dsm.get("enrollmentInfo")).get("count"),
                        "lead_sponsor": lead,
                        "conditions": [
                            clean_str(c)
                            for c in _as_list(cdm.get("conditions"))[:4]
                            if clean_str(c)
                        ],
                        "interventions": interventions,
                        "us_site_count": us_sites,
                        "us_states": us_states,
                        "us_states_sample": us_states[:10],
                        "primary_completion": clean_str(
                            _as_dict(stm.get("primaryCompletionDateStruct")).get("date")
                        ),
                    }
                )
                seen_all.add(nct)
        except Exception as exc:
            msg = clean_str(f"Pillar 1 track {track} failed: {exc}")
            warnings.append(msg)
            rows.append({"error": msg})
        results[track] = rows

    out = _sanitize_surrogates(
        sanitize_structure(
            {
                "source": "NIH ClinicalTrials.gov REST API v2",
                "retrieved_utc": utc_now_iso(),
                "unique_nct_count": len(seen_all),
                "tracks": results,
            }
        )
    )
    return out, _sanitize_surrogates(warnings), any_ok


def _fetch_pillar2_chembl(client: HttpClient) -> tuple[dict[str, Any], list[str], bool]:
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    any_ok = False

    for name, role in DRUG_PANEL:
        q = urllib.parse.urlencode({"pref_name__iexact": name})
        url = f"https://www.ebi.ac.uk/chembl/api/data/molecule.json?{q}"
        try:
            data = client.fetch_json(url, timeout=20.0)
            mols = _as_list(_as_dict(data).get("molecules"))
            if not mols:
                warnings.append(f"Pillar 2 drug {name} not found in ChEMBL.")
                rows.append({"drug": name, "role": role, "error": "not_found"})
                continue
            any_ok = True
            m = _as_dict(mols[0])
            cid = clean_str(m.get("molecule_chembl_id"))
            props = _as_dict(m.get("molecule_properties"))
            mw = _opt_float(props.get("full_mwt"))
            alogp = _opt_float(props.get("alogp"))
            psa = _opt_float(props.get("psa"))
            hbd = _opt_float(props.get("hbd"))
            hba = _opt_float(props.get("hba"))
            pka = _opt_float(props.get("cx_most_bpka"))
            ro5 = props.get("num_ro5_violations")

            mpo = compute_cns_mpo(mw, alogp, psa, hbd, pka)
            mechs: list[str] = []
            if cid:
                try:
                    mdata = client.fetch_json(
                        f"https://www.ebi.ac.uk/chembl/api/data/mechanism.json?molecule_chembl_id={urllib.parse.quote(cid)}",
                        timeout=15.0,
                    )
                    for mc in _as_list(_as_dict(mdata).get("mechanisms"))[:3]:
                        moa = clean_str(_as_dict(mc).get("mechanism_of_action"))
                        if moa:
                            mechs.append(moa)
                except Exception:
                    pass

            rows.append(
                {
                    "drug": name,
                    "chembl_id": cid,
                    "role": clean_str(role),
                    "max_phase": m.get("max_phase"),
                    "oral": m.get("oral"),
                    "mw": mw,
                    "alogp": alogp,
                    "tpsa": psa,
                    "hbd": int(hbd) if hbd is not None else None,
                    "hba": int(hba) if hba is not None else None,
                    "most_basic_pka": pka,
                    "ro5_violations": ro5,
                    "cns_mpo": mpo["score"],
                    "bbb_class": mpo["bbb_class"],
                    "logd74_est": mpo.get("logd74_est"),
                    "mechanisms": mechs,
                }
            )
        except Exception as exc:
            msg = clean_str(f"Pillar 2 drug {name} failed: {exc}")
            warnings.append(msg)
            rows.append({"drug": name, "role": clean_str(role), "error": msg})

    rows.sort(
        key=lambda r: (
            r.get("cns_mpo") is None,
            -(float(r["cns_mpo"]) if r.get("cns_mpo") is not None else -1.0),
        )
    )
    out = _sanitize_surrogates(
        sanitize_structure(
            {
                "source": "EBI ChEMBL REST API + Wager et al. (ACS Chem Neurosci 2010/2016) CNS-MPO",
                "retrieved_utc": utc_now_iso(),
                "drug_count": len(rows),
                "drugs": rows,
            }
        )
    )
    return out, _sanitize_surrogates(warnings), any_ok


def _fetch_pillar3_uniprot(client: HttpClient) -> tuple[dict[str, Any], list[str], bool]:
    biobert = _load_biobert_backend()
    warnings: list[str] = []
    any_ok = False
    records: list[dict[str, Any]] = []
    meta: dict[str, dict[str, Any]] = {}

    for gene, acc, role in PROTEIN_PANEL:
        url = f"https://rest.uniprot.org/uniprotkb/{acc}.fasta"
        try:
            fasta = client.fetch_text(url, timeout=20.0)
            seq = _parse_fasta(fasta)
            if len(seq) <= 20:
                warnings.append(f"Pillar 3 protein {gene} ({acc}) returned short/empty FASTA.")
                continue
            any_ok = True
            name = f"{gene}|{acc}"
            if biobert is not None:
                seq_features_cls, _, _ = biobert
                sf = seq_features_cls.from_sequence(name=name, sequence=seq, seq_type="protein")
                kgrams = set(sf.kgrams)
                length_aa = int(sf.length)
            else:
                sf = None
                kgrams = _pure_python_kmers(seq, k=4)
                length_aa = len(seq)

            meta[name] = {
                "gene": gene,
                "uniprot_acc": acc,
                "role": clean_str(role),
                "length_aa": length_aa,
                "unique_4mers": len(kgrams),
            }
            records.append({"name": name, "sf": sf, "kgrams": kgrams, "length": length_aa})
        except Exception as exc:
            warnings.append(clean_str(f"Pillar 3 protein {gene} ({acc}) failed: {exc}"))

    top_pairs: list[dict[str, Any]] = []
    best_per_protein: list[dict[str, Any]] = []

    if records:
        if biobert is not None and all(r["sf"] is not None for r in records):
            _, homolog_finder_cls, jaccard_fn = biobert
            finder = homolog_finder_cls(encoder=None, seq_type="protein")
            feats = [r["sf"] for r in records]
            for i, a in enumerate(feats):
                others = [b for j, b in enumerate(feats) if j != i]
                if others:
                    best = finder.find_homolog(a, others)
                    if best is not None:
                        best_per_protein.append(
                            {
                                "query": a.name,
                                "best_match": best.name,
                                "jaccard_4mer": round(float(best.jaccard), 5),
                                "confidence": clean_str(best.confidence),
                                "query_role": meta[a.name]["role"],
                                "match_role": meta[best.name]["role"],
                            }
                        )
                for j in range(i + 1, len(feats)):
                    b = feats[j]
                    jac = float(jaccard_fn(a.kgrams, b.kgrams))
                    shared = len(a.kgrams & b.kgrams)
                    if shared > 0:
                        top_pairs.append(
                            {
                                "pair": f"{meta[a.name]['gene']} <-> {meta[b.name]['gene']}",
                                "accessions": [
                                    meta[a.name]["uniprot_acc"],
                                    meta[b.name]["uniprot_acc"],
                                ],
                                "jaccard_4mer": round(jac, 5),
                                "shared_4mers": shared,
                                "len_a": a.length,
                                "len_b": b.length,
                                "sample_shared_motifs": sorted(a.kgrams & b.kgrams)[:8],
                            }
                        )
            method_label = "bio-bert (k=4 tetrapeptide Jaccard & HomologFinder)"
        else:
            for i, a in enumerate(records):
                best_jac = -1.0
                best_name = ""
                for j, b in enumerate(records):
                    if j == i:
                        continue
                    jac = _pure_python_jaccard(a["kgrams"], b["kgrams"])
                    if jac > best_jac:
                        best_jac = jac
                        best_name = b["name"]
                    if j > i:
                        shared = len(a["kgrams"] & b["kgrams"])
                        if shared > 0:
                            top_pairs.append(
                                {
                                    "pair": f"{meta[a['name']]['gene']} <-> {meta[b['name']]['gene']}",
                                    "accessions": [
                                        meta[a["name"]]["uniprot_acc"],
                                        meta[b["name"]]["uniprot_acc"],
                                    ],
                                    "jaccard_4mer": round(jac, 5),
                                    "shared_4mers": shared,
                                    "len_a": a["length"],
                                    "len_b": b["length"],
                                    "sample_shared_motifs": sorted(a["kgrams"] & b["kgrams"])[:8],
                                }
                            )
                if best_name:
                    conf = "high" if best_jac >= 0.3 else ("medium" if best_jac >= 0.05 else "low")
                    best_per_protein.append(
                        {
                            "query": a["name"],
                            "best_match": best_name,
                            "jaccard_4mer": round(best_jac, 5),
                            "confidence": conf,
                            "query_role": meta[a["name"]]["role"],
                            "match_role": meta[best_name]["role"],
                        }
                    )
            method_label = "pure-Python k=4 tetrapeptide Jaccard fallback"
    else:
        method_label = "unavailable"

    top_pairs.sort(key=lambda x: x["jaccard_4mer"], reverse=True)
    out = _sanitize_surrogates(
        sanitize_structure(
            {
                "source": f"UniProtKB Swiss-Prot REST API + {method_label}",
                "retrieved_utc": utc_now_iso(),
                "protein_count": len(records),
                "proteins": list(meta.values()),
                "top_homology_and_motif_pairs": top_pairs[:25],
                "homolog_finder_best_matches": best_per_protein,
            }
        )
    )
    return out, _sanitize_surrogates(warnings), any_ok


def _fetch_pubmed_articles(client: HttpClient, pmids: list[str]) -> list[dict[str, Any]]:
    if not pmids:
        return []
    url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
        + urllib.parse.urlencode({"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"})
    )
    xml_txt = client.fetch_text(url, timeout=25.0)
    root = ET.fromstring(xml_txt)
    articles: list[dict[str, Any]] = []
    for art in root.findall(".//PubmedArticle"):
        pmid = clean_str(art.findtext(".//MedlineCitation/PMID", default=""))
        title_el = art.find(".//ArticleTitle")
        title = clean_str("".join(title_el.itertext()) if title_el is not None else "")
        journal = clean_str(art.findtext(".//Journal/Title", default=""))
        year = (
            art.findtext(".//JournalIssue/PubDate/Year", default="")
            or art.findtext(".//JournalIssue/PubDate/MedlineDate", default="")
        )
        abs_parts = [
            clean_str("".join(el.itertext()))
            for el in art.findall(".//Abstract/AbstractText")
        ]
        abstract = " ".join(p for p in abs_parts if p)
        articles.append(
            {
                "pmid": pmid,
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "year": clean_str(year)[:4] if year else "",
                "journal": journal,
                "title": title,
                "abstract_excerpt": (abstract[:520] + "...")
                if len(abstract) > 520
                else abstract,
            }
        )
    return articles


def _fetch_pillar4_pubmed(client: HttpClient) -> tuple[dict[str, Any], list[str], bool]:
    topics_out: dict[str, list[dict[str, Any]]] = {}
    warnings: list[str] = []
    total = 0
    any_ok = False

    for topic, query, retmax in PUBMED_TOPICS:
        surl = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
            + urllib.parse.urlencode(
                {
                    "db": "pubmed",
                    "term": query,
                    "retmax": str(retmax),
                    "sort": "relevance",
                    "retmode": "json",
                }
            )
        )
        try:
            sdata = client.fetch_json(surl, timeout=20.0)
            pmids = [
                str(p)
                for p in _as_list(_as_dict(_as_dict(sdata).get("esearchresult")).get("idlist"))
            ]
            arts = _fetch_pubmed_articles(client, pmids)
            any_ok = True
            topics_out[topic] = arts
            total += len(arts)
        except Exception as exc:
            msg = clean_str(f"Pillar 4 topic {topic} failed: {exc}")
            warnings.append(msg)
            topics_out[topic] = [{"error": msg}]

    out = _sanitize_surrogates(
        sanitize_structure(
            {
                "source": "NIH NCBI PubMed E-utilities (esearch + efetch XML)",
                "retrieved_utc": utc_now_iso(),
                "article_count": total,
                "topics": topics_out,
            }
        )
    )
    return out, _sanitize_surrogates(warnings), any_ok


def _atomic_write_text(path: Path, text: str, *, encoding: str = "utf-8") -> None:
    """Write text atomically via a same-directory temp file and os.replace."""
    try:
        if path.exists() and not path.is_file():
            path.write_text(text, encoding=encoding)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding=encoding,
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                tmp_path = Path(handle.name)
                handle.write(text)
                handle.flush()
            os.replace(tmp_path, path)
            tmp_path = None
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"Unable to write output file {path}: {exc}") from exc


def _validate_out_dir_arg(out_dir: str | Path | None) -> Path | None:
    if out_dir is None:
        return None
    if isinstance(out_dir, str):
        out_dir = validate_nonempty_str(out_dir, name="out-dir")
    path = Path(out_dir)
    if path.exists() and not path.is_dir():
        raise ValidationError(f"--out-dir must be a directory, got file: {path}")
    return path


def refresh_dossier(
    out_dir: str | Path | None = None,
    *,
    client: HttpClient | None = None,
) -> dict[str, Any]:
    """Self-contained live refresh of all 4 dossier pillars capturing full us_states."""
    validated_out_dir = _validate_out_dir_arg(out_dir)
    target_dir = validated_out_dir if validated_out_dir is not None else DEFAULT_REFRESH_CACHE_DIR
    if target_dir.exists() and not target_dir.is_dir():
        raise ValidationError(f"Refresh target path is not a directory: {target_dir}")
    target_dir.mkdir(parents=True, exist_ok=True)

    http_client = client or get_default_client()
    t0 = time.monotonic()

    p1, w1, ok1 = _fetch_pillar1_trials(http_client)
    p2, w2, ok2 = _fetch_pillar2_chembl(http_client)
    p3, w3, ok3 = _fetch_pillar3_uniprot(http_client)
    p4, w4, ok4 = _fetch_pillar4_pubmed(http_client)

    all_warnings = w1 + w2 + w3 + w4
    if not (ok1 or ok2 or ok3 or ok4):
        raise ApiError(
            "All 4 dossier refresh pillars failed: "
            + ("; ".join(all_warnings[:4]) if all_warnings else "network unavailable")
        )

    summary = _sanitize_surrogates(
        sanitize_structure(
            {
                "elapsed_s": round(time.monotonic() - t0, 2),
                "unique_recruiting_us_trials": p1.get("unique_nct_count", 0),
                "chembl_drugs_scored": p2.get("drug_count", 0),
                "uniprot_human_proteins": p3.get("protein_count", 0),
                "top_homology_pairs": _as_list(p3.get("top_homology_and_motif_pairs"))[:6],
                "pubmed_articles_verified": p4.get("article_count", 0),
                "warnings": all_warnings,
            }
        )
    )

    _atomic_write_text(target_dir / PILLAR_FILENAMES["trials"], dumps_json(p1) + "\n")
    _atomic_write_text(target_dir / PILLAR_FILENAMES["drugs"], dumps_json(p2) + "\n")
    _atomic_write_text(target_dir / PILLAR_FILENAMES["proteins"], dumps_json(p3) + "\n")
    _atomic_write_text(target_dir / PILLAR_FILENAMES["pubmed"], dumps_json(p4) + "\n")
    _atomic_write_text(target_dir / "pipeline_summary.json", dumps_json(summary) + "\n")

    return {
        "out_dir": str(target_dir),
        "warnings": all_warnings,
        "summary": summary,
    }


def _load_pillar_json(
    path: Path,
    pillar_key: str,
    warnings: list[str],
) -> tuple[dict[str, Any], str]:
    if not path.exists():
        warnings.append(f"Missing {pillar_key} JSON: {path}")
        return {}, "missing"
    if path.is_dir():
        warnings.append(f"Expected file but found directory for {pillar_key}: {path}")
        return {}, "error"
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        warnings.append(_clean_text(f"Failed to read {pillar_key} JSON ({path}): {exc}"))
        return {}, "error"
    if not isinstance(data, Mapping):
        warnings.append(_utf8_safe_str(f"Invalid root JSON type in {pillar_key} ({path}): expected object."))
        return {}, "error"
    return _sanitize_surrogates(dict(data)), "ok"


def _trial_searchable_text(trial: Mapping[str, Any], track: str) -> str:
    parts = [
        _clean_text(track),
        _clean_text(trial.get("nct_id")),
        _clean_text(trial.get("title")),
        _clean_text(trial.get("lead_sponsor") or trial.get("sponsor")),
    ]
    parts.extend(_clean_text(c) for c in _as_list(trial.get("conditions")))
    parts.extend(_clean_text(iv) for iv in _as_list(trial.get("interventions")))
    return " ".join(p for p in parts if p)


def _drug_searchable_text(drug: Mapping[str, Any]) -> str:
    parts = [
        _clean_text(drug.get("drug")),
        _clean_text(drug.get("chembl_id")),
        _clean_text(drug.get("role")),
    ]
    parts.extend(_clean_text(m) for m in _as_list(drug.get("mechanisms")))
    return " ".join(p for p in parts if p)


def _protein_searchable_text(protein: Mapping[str, Any]) -> str:
    return " ".join(
        p
        for p in (
            _clean_text(protein.get("gene")),
            _clean_text(protein.get("uniprot_acc")),
            _clean_text(protein.get("role")),
        )
        if p
    )


def _pubmed_searchable_text(article: Mapping[str, Any], topic: str) -> str:
    return " ".join(
        p
        for p in (
            _clean_text(topic),
            _clean_text(article.get("pmid")),
            _clean_text(article.get("title")),
            _clean_text(article.get("journal")),
            _clean_text(article.get("abstract_excerpt")),
        )
        if p
    )


def _states_satisfy_geo(
    states: Sequence[str],
    *,
    state_full: str | None,
    region_states: set[str] | None,
) -> bool:
    norm_set = {_normalize_state_name(s) for s in states if _normalize_state_name(s)}
    if state_full is not None and state_full not in norm_set:
        return False
    if region_states is not None and not (norm_set & region_states):
        return False
    return True


def filter_dossier(
    *,
    data_dir: str | Path = DEFAULT_DATA_DIR,
    subtype: str | None = None,
    state: str | None = None,
    region: str | None = None,
    min_sites: int | None = None,
    min_mpo: float | None = None,
    gene: str | None = None,
    refresh: bool = False,
    no_live_fallback: bool = False,
    out_dir: str | Path | None = None,
    client: HttpClient | None = None,
) -> dict[str, Any]:
    """Load and cross-filter all 4 neuro-oncology dossier pillars."""
    if isinstance(data_dir, str):
        data_dir = validate_nonempty_str(data_dir, name="data-dir")
    data_path = Path(data_dir)
    if not refresh and not data_path.exists():
        raise ValidationError(f"--data-dir does not exist: {data_path}")
    if data_path.exists() and not data_path.is_dir():
        raise ValidationError(f"--data-dir must be a directory, got file: {data_path}")

    out_path = _validate_out_dir_arg(out_dir)

    state_full = normalize_state(state, required=True) if state is not None else None
    region_canonical: str | None = None
    region_states: set[str] | None = None
    if region is not None:
        expanded = expand_region(region, required=True)
        region_canonical = _canonical_region_name(region)
        region_states = set(expanded)

    min_sites_int = (
        validate_int_range(min_sites, 0, 1_000_000, "min-sites")
        if min_sites is not None
        else None
    )
    min_mpo_float = (
        validate_float_range(min_mpo, 0.0, 6.0, "min-mpo")
        if min_mpo is not None
        else None
    )
    subtype_clean = (
        _clean_text(validate_nonempty_str(subtype, "subtype", max_length=120))
        if subtype is not None
        else None
    )
    if subtype is not None and not subtype_clean:
        raise ValidationError("subtype must not be empty.")
    canonical_subtype = (
        _normalize_subtype_key(subtype_clean) if subtype_clean is not None else None
    )

    gene_clean = (
        _clean_text(validate_nonempty_str(gene, "gene", max_length=60))
        if gene is not None
        else None
    )
    if gene is not None and not gene_clean:
        raise ValidationError("gene must not be empty.")
    gene_patterns = _compile_gene_patterns(gene_clean) if gene_clean is not None else ()

    warnings: list[str] = []
    if refresh:
        refresh_target = out_path if out_path is not None else DEFAULT_REFRESH_CACHE_DIR
        refresh_info = refresh_dossier(refresh_target, client=client)
        warnings.extend(refresh_info["warnings"])
        active_dir = Path(refresh_info["out_dir"])
    else:
        active_dir = data_path
        if not active_dir.exists():
            warnings.append(f"Data directory does not exist: {active_dir}")

    pillar_status: dict[str, str] = {}
    p1_data, pillar_status["trials"] = _load_pillar_json(
        active_dir / PILLAR_FILENAMES["trials"], "trials", warnings
    )
    p2_data, pillar_status["drugs"] = _load_pillar_json(
        active_dir / PILLAR_FILENAMES["drugs"], "drugs", warnings
    )
    p3_data, pillar_status["proteins"] = _load_pillar_json(
        active_dir / PILLAR_FILENAMES["proteins"], "proteins", warnings
    )
    p4_data, pillar_status["pubmed"] = _load_pillar_json(
        active_dir / PILLAR_FILENAMES["pubmed"], "pubmed", warnings
    )
    if not any(st == "ok" for st in pillar_status.values()):
        status_summary = ", ".join(f"{k}={v}" for k, v in pillar_status.items())
        warn_summary = "; ".join(warnings[:4]) if warnings else "no readable pillar JSON files"
        raise RuntimeError(
            f"No readable dossier pillar JSON files in {active_dir} ({status_summary}): {warn_summary}"
        )

    # --- Pillar 1: Clinical Trials (with truncation recovery) ---
    candidate_trials: list[dict[str, Any]] = []
    seen_nct: set[str] = set()
    for track_name, rows in _as_dict(p1_data.get("tracks")).items():
        for raw_row in _as_list(rows):
            row = _as_dict(raw_row)
            if "error" in row and not row.get("nct_id"):
                warnings.append(clean_str(f"Skipped Pillar 1 error row in {track_name}: {row['error']}"))
                continue
            nct_id = clean_str(row.get("nct_id"))
            if not nct_id or nct_id in seen_nct:
                continue

            trial = dict(row)
            trial["track"] = clean_str(track_name)
            text_blob = _trial_searchable_text(trial, str(track_name))

            if subtype_clean is not None and canonical_subtype is not None:
                if not _matches_subtype_blob(
                    text_blob,
                    subtype_raw=subtype_clean,
                    canonical_subtype=canonical_subtype,
                    keywords_key="trial_keywords",
                    track_or_topic=str(track_name),
                    track_key="tracks",
                ):
                    continue

            if gene_patterns and not _matches_patterns(text_blob, gene_patterns):
                continue

            site_count = trial.get("us_site_count")
            site_count_int = (
                int(site_count)
                if isinstance(site_count, (int, float))
                and not isinstance(site_count, bool)
                and math.isfinite(site_count)
                else 0
            )
            if min_sites_int is not None and site_count_int < min_sites_int:
                continue

            seen_nct.add(nct_id)
            candidate_trials.append(trial)

    filtered_trials: list[dict[str, Any]] = []
    truncated_unverified: list[str] = []
    live_fallback_queries = 0
    nct_cache: dict[str, list[str]] = {}
    geo_active = state_full is not None or region_states is not None

    for trial in candidate_trials:
        if not geo_active:
            trial.setdefault(
                "state_resolution",
                "full_us_states" if _as_list(trial.get("us_states")) else "unfiltered",
            )
            filtered_trials.append(trial)
            continue

        full_states = [
            _normalize_state_name(s)
            for s in _as_list(trial.get("us_states"))
            if _normalize_state_name(s)
        ]
        if full_states:
            trial["us_states"] = sorted(set(full_states))
            trial["state_resolution"] = "cached_full_states"
            if _states_satisfy_geo(
                trial["us_states"], state_full=state_full, region_states=region_states
            ):
                filtered_trials.append(trial)
            continue

        sample_states = [
            _normalize_state_name(s)
            for s in _as_list(trial.get("us_states_sample"))
            if _normalize_state_name(s)
        ]
        if _states_satisfy_geo(
            sample_states, state_full=state_full, region_states=region_states
        ):
            trial["state_resolution"] = "cached_sample"
            filtered_trials.append(trial)
            continue

        nct_id = clean_str(trial.get("nct_id"))
        if len(sample_states) >= 10:
            if no_live_fallback:
                truncated_unverified.append(nct_id)
                warnings.append(
                    f"Trial {nct_id} has truncated us_states_sample (len={len(sample_states)}); "
                    "skipped geo match because --no-live-fallback is set."
                )
                continue

            if nct_id in nct_cache:
                resolved_states = nct_cache[nct_id]
            else:
                http_client = client or get_default_client()
                url = f"{CTGOV_STUDY_BASE_URL}/{urllib.parse.quote(nct_id)}"
                try:
                    study_data = http_client.fetch_json(url, timeout=15.0)
                    live_fallback_queries += 1
                    resolved_states = _extract_us_states_from_study(_as_dict(study_data))
                    nct_cache[nct_id] = resolved_states
                except ApiError as exc:
                    warnings.append(
                        clean_str(
                            f"Live NCT fallback failed for {nct_id} (truncated us_states_sample): {exc}"
                        )
                    )
                    trial["state_resolution"] = "truncated_fallback_failed"
                    continue

            trial["us_states"] = resolved_states
            trial["state_resolution"] = "live_nct_fallback"
            if _states_satisfy_geo(
                resolved_states, state_full=state_full, region_states=region_states
            ):
                filtered_trials.append(trial)

    # --- Pillar 2: ChEMBL Drugs ---
    filtered_drugs: list[dict[str, Any]] = []
    for raw_drug in _as_list(p2_data.get("drugs")):
        drug = _as_dict(raw_drug)
        if "error" in drug and not drug.get("chembl_id"):
            warnings.append(clean_str(f"Skipped Pillar 2 error row ({drug.get('drug')}): {drug['error']}"))
            continue
        if not drug.get("drug"):
            continue
        blob = _drug_searchable_text(drug)
        if subtype_clean is not None and canonical_subtype is not None:
            if not _matches_subtype_blob(
                blob,
                subtype_raw=subtype_clean,
                canonical_subtype=canonical_subtype,
                keywords_key="drug_keywords",
            ):
                continue
        if gene_patterns and not _matches_patterns(blob, gene_patterns):
            continue
        mpo_val = _opt_float(drug.get("cns_mpo"))
        if min_mpo_float is not None:
            if mpo_val is None or not math.isfinite(mpo_val) or mpo_val < min_mpo_float:
                continue
        filtered_drugs.append(drug)

    # --- Pillar 3: UniProt + bio-bert Homology ---
    filtered_proteins: list[dict[str, Any]] = []
    matched_genes: set[str] = set()
    for raw_prot in _as_list(p3_data.get("proteins")):
        prot = _as_dict(raw_prot)
        if not prot.get("gene"):
            continue
        blob = _protein_searchable_text(prot)
        if subtype_clean is not None and canonical_subtype is not None:
            if not _matches_subtype_blob(
                blob,
                subtype_raw=subtype_clean,
                canonical_subtype=canonical_subtype,
                keywords_key="protein_keywords",
            ):
                continue
        if gene_patterns and not _matches_patterns(blob, gene_patterns):
            continue
        filtered_proteins.append(prot)
        matched_genes.add(clean_str(prot.get("gene")).upper())

    filtered_pairs: list[dict[str, Any]] = []
    for raw_pair in _as_list(p3_data.get("top_homology_and_motif_pairs")):
        pair = _as_dict(raw_pair)
        pair_label = clean_str(pair.get("pair"))
        if not pair_label:
            continue
        if subtype_clean is not None or gene_clean is not None:
            pair_genes = {
                clean_str(tok).upper()
                for tok in re.split(r"\s*<->\s*", pair_label)
                if clean_str(tok)
            }
            if not (pair_genes & matched_genes):
                if not (gene_patterns and _matches_patterns(pair_label, gene_patterns)):
                    continue
        filtered_pairs.append(pair)

    filtered_best_matches: list[dict[str, Any]] = []
    for raw_bm in _as_list(p3_data.get("homolog_finder_best_matches")):
        bm = _as_dict(raw_bm)
        q_gene = clean_str(bm.get("query")).split("|")[0].upper()
        if not q_gene:
            continue
        if subtype_clean is not None or gene_clean is not None:
            if q_gene not in matched_genes:
                bm_blob = f"{clean_str(bm.get('query'))} {clean_str(bm.get('query_role'))}"
                if not (gene_patterns and _matches_patterns(bm_blob, gene_patterns)):
                    continue
        filtered_best_matches.append(bm)

    # --- Pillar 4: PubMed Evidence ---
    filtered_pubmed: list[dict[str, Any]] = []
    seen_pmid: set[str] = set()
    for topic_name, articles in _as_dict(p4_data.get("topics")).items():
        for raw_art in _as_list(articles):
            art = _as_dict(raw_art)
            if "error" in art and not art.get("pmid"):
                warnings.append(clean_str(f"Skipped Pillar 4 error row in {topic_name}: {art['error']}"))
                continue
            pmid = clean_str(art.get("pmid"))
            if not pmid or pmid in seen_pmid:
                continue
            entry = dict(art)
            entry["topic"] = clean_str(topic_name)
            blob = _pubmed_searchable_text(entry, str(topic_name))
            if subtype_clean is not None and canonical_subtype is not None:
                if not _matches_subtype_blob(
                    blob,
                    subtype_raw=subtype_clean,
                    canonical_subtype=canonical_subtype,
                    keywords_key="pubmed_keywords",
                    track_or_topic=str(topic_name),
                    track_key="topics",
                ):
                    continue
            if gene_patterns and not _matches_patterns(blob, gene_patterns):
                continue
            seen_pmid.add(pmid)
            filtered_pubmed.append(entry)

    counts = {
        "trials": len(filtered_trials),
        "drugs": len(filtered_drugs),
        "proteins": len(filtered_proteins),
        "homology_pairs": len(filtered_pairs),
        "pubmed_articles": len(filtered_pubmed),
    }
    total_matches = (
        counts["trials"]
        + counts["drugs"]
        + counts["proteins"]
        + counts["pubmed_articles"]
    )

    source_mode = "live refresh + cross-pillar filter" if refresh else "cached 4-pillar dossier filter"
    if live_fallback_queries > 0:
        source_mode += f" + ClinicalTrials.gov v2 NCT fallback ({live_fallback_queries} queries)"

    payload: dict[str, Any] = _sanitize_surrogates(
        {
            "data_dir": str(active_dir),
            "refresh_performed": refresh,
            "geo_filter_applied_to": "clinical_trials",
            "filters": {
                "subtype": subtype_clean,
                "canonical_subtype": canonical_subtype,
                "state": state_full,
                "region": region_canonical,
                "min_sites": min_sites_int,
                "min_mpo": min_mpo_float,
                "gene": gene_clean,
                "no_live_fallback": no_live_fallback,
            },
            "pillar_status": pillar_status,
            "warnings": warnings,
            "truncated_unverified_nct_ids": truncated_unverified,
            "live_fallback_queries": live_fallback_queries,
            "counts": counts,
            "total_matches": total_matches,
            "trials": filtered_trials,
            "drugs": filtered_drugs,
            "proteins": filtered_proteins,
            "homology_pairs": filtered_pairs,
            "homolog_best_matches": filtered_best_matches,
            "pubmed_articles": filtered_pubmed,
        }
    )
    result: dict[str, Any] = _sanitize_surrogates(
        build_json_envelope(
            source=_utf8_safe_str(f"Neuro-Oncology 4-Pillar Dossier ({source_mode})"),
            payload=payload,
            retrieved_utc=utc_now_iso(),
        )
    )
    return result


def render_dossier_markdown(res: Mapping[str, Any]) -> str:
    """Render cross-pillar dossier filter results as clean Markdown with zero U+2014."""
    filters = _as_dict(res.get("filters"))
    counts = _as_dict(res.get("counts"))
    pillar_status = _as_dict(res.get("pillar_status"))
    warnings = [_clean_text(w) for w in _as_list(res.get("warnings")) if _clean_text(w)]
    retrieved = _clean_text(res.get("retrieved_utc")) or utc_now_iso()
    source = _clean_text(res.get("source")) or "Neuro-Oncology 4-Pillar Dossier"
    disclaimer = _clean_text(res.get("disclaimer")) or NON_CLINICAL_DISCLAIMER

    filter_parts = [
        f"subtype={_clean_text(filters.get('subtype')) or 'ANY'}",
        f"state={_clean_text(filters.get('state')) or 'ANY'}",
        f"region={_clean_text(filters.get('region')) or 'ANY'}",
        f"min_sites={filters.get('min_sites') if filters.get('min_sites') is not None else 'ANY'}",
        f"min_mpo={filters.get('min_mpo') if filters.get('min_mpo') is not None else 'ANY'}",
        f"gene={_clean_text(filters.get('gene')) or 'ANY'}",
    ]
    header = render_md_header(
        "Neuro-Oncology Live Evidence Dossier Filter Report",
        source=source,
        retrieved_utc=retrieved,
        metadata={
            "Data Directory": _clean_text(res.get("data_dir")),
            "Filters": " | ".join(filter_parts),
            "Pillar Status": ", ".join(
                f"{_clean_text(k)}={_clean_text(v)}" for k, v in pillar_status.items()
            ),
            "Matches": (
                f"trials={counts.get('trials', 0)}, drugs={counts.get('drugs', 0)}, "
                f"proteins={counts.get('proteins', 0)}, pubmed={counts.get('pubmed_articles', 0)}"
            ),
        },
        disclaimer=disclaimer,
    )

    lines: list[str] = [header]

    if warnings:
        lines.append("## Warnings & Data Diagnostics")
        for w in warnings:
            lines.append(f"- {w}")
        lines.append("")

    if res.get("total_matches", 0) == 0:
        lines.append("## Summary")
        lines.append(
            "Zero records matched across all 4 pillars for the selected filters "
            "(no synthetic records generated)."
        )
        lines.append("")

    # Pillar 1
    trials = _as_list(res.get("trials"))
    lines.append(f"## 1. Clinical Trials ({len(trials)})")
    if not trials:
        lines.append("No matching clinical trials.")
    else:
        for t_raw in trials:
            t = _as_dict(t_raw)
            phases = ", ".join(_clean_text(p) for p in _as_list(t.get("phases"))) or "N/A"
            states = _as_list(t.get("us_states")) or _as_list(t.get("us_states_sample"))
            states_str = ", ".join(_clean_text(s) for s in states[:8])
            if len(states) > 8:
                states_str += f" (+{len(states) - 8} more)"
            res_note = _clean_text(t.get("state_resolution"))
            lines.append(
                f"- **[{_clean_text(t.get('nct_id'))}]({_clean_text(t.get('url'))})** "
                f"({phases}) {_clean_text(t.get('title'))} | "
                f"Track: `{_clean_text(t.get('track'))}` | Sites: {t.get('us_site_count', 0)} "
                f"| States: {states_str or 'N/A'}"
                + (f" [{res_note}]" if res_note else "")
            )
    lines.append("")

    # Pillar 2
    drugs = _as_list(res.get("drugs"))
    lines.append(f"## 2. ChEMBL CNS-MPO Pharmacology ({len(drugs)})")
    if not drugs:
        lines.append("No matching ChEMBL compounds.")
    else:
        for d_raw in drugs:
            d = _as_dict(d_raw)
            mechs = "; ".join(_clean_text(m) for m in _as_list(d.get("mechanisms"))[:2])
            lines.append(
                f"- **{_clean_text(d.get('drug'))}** ({_clean_text(d.get('chembl_id'))}): "
                f"CNS-MPO={d.get('cns_mpo')} [{_clean_text(d.get('bbb_class'))}] | "
                f"Role: {_clean_text(d.get('role'))}"
                + (f" | Mechanisms: {mechs}" if mechs else "")
            )
    lines.append("")

    # Pillar 3
    proteins = _as_list(res.get("proteins"))
    pairs = _as_list(res.get("homology_pairs"))
    lines.append(f"## 3. UniProt Targets & Sequence Homology ({len(proteins)} proteins, {len(pairs)} pairs)")
    if not proteins:
        lines.append("No matching UniProt proteins.")
    else:
        for p_raw in proteins:
            p = _as_dict(p_raw)
            lines.append(
                f"- **{_clean_text(p.get('gene'))}** (`{_clean_text(p.get('uniprot_acc'))}`, "
                f"{p.get('length_aa', 0)} aa): {_clean_text(p.get('role'))}"
            )
    if pairs:
        lines.append("")
        lines.append("### Top Homology Pairs")
        for pr_raw in pairs[:10]:
            pr = _as_dict(pr_raw)
            lines.append(
                f"- `{_clean_text(pr.get('pair'))}`: Jaccard={pr.get('jaccard_4mer')} "
                f"(shared_4mers={pr.get('shared_4mers')})"
            )
    lines.append("")

    # Pillar 4
    articles = _as_list(res.get("pubmed_articles"))
    lines.append(f"## 4. PubMed Peer-Reviewed Evidence ({len(articles)})")
    if not articles:
        lines.append("No matching PubMed articles.")
    else:
        for a_raw in articles:
            a = _as_dict(a_raw)
            lines.append(
                f"- **[PMID {_clean_text(a.get('pmid'))}]({_clean_text(a.get('url'))})** "
                f"({_clean_text(a.get('year'))}, {_clean_text(a.get('journal'))}): "
                f"{_clean_text(a.get('title'))}"
            )
    lines.append("")

    lines.append(
        render_md_footer(
            source=source,
            retrieved_utc=retrieved,
            disclaimer=disclaimer,
        )
    )
    rendered = _utf8_safe_str("\n".join(lines) + "\n")
    return assert_no_em_dashes(rendered, context="dossier Markdown output")


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register `dossier` (with alias `dossier-filter`) on the unified neuro_suite parser."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        SUBCOMMAND,
        aliases=ALIASES,
        help="Filter the 4-pillar neuro-oncology evidence dossier by subtype, state, region, and gene.",
        description=(
            "Cross-pillar filter across clinical trials, ChEMBL CNS-MPO drugs, UniProt/bio-bert "
            "homology, and PubMed literature (NOT medical advice)."
        ),
    )
    parser.add_argument(
        "--data-dir",
        default=DEFAULT_DATA_DIR,
        help=f"Directory containing 4-pillar JSON files (default: {DEFAULT_DATA_DIR})",
    )
    parser.add_argument(
        "--subtype",
        default=None,
        help="Subtype filter (e.g., meningioma, idh_glioma, gbm, edema_headache, glioma, or keyword)",
    )
    parser.add_argument(
        "--state",
        default=None,
        help="U.S. state filter for trials (2-letter code like MO or full name)",
    )
    parser.add_argument(
        "--region",
        default=None,
        help="U.S. Census region filter for trials (Northeast, Midwest, South, West)",
    )
    parser.add_argument(
        "--min-sites",
        type=int,
        default=None,
        help="Minimum U.S. clinical trial site count (>= 0)",
    )
    parser.add_argument(
        "--min-mpo",
        type=float,
        default=None,
        help="Minimum Wager CNS-MPO score for drugs (0.0..6.0)",
    )
    parser.add_argument(
        "--gene",
        default=None,
        help="Gene/target symbol filter across all 4 pillars (e.g., IDH1, NF2, SSTR2, EGFR)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-fetch live 4-pillar data (with full us_states) into --out-dir or ~/.cache/neuro_suite/dossier",
    )
    parser.add_argument(
        "--no-live-fallback",
        action="store_true",
        help="Disable per-NCT ClinicalTrials.gov v2 fallback when cached us_states_sample is truncated",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help=(
            "Target directory for filtered outputs (dossier_filtered.json and "
            "dossier_filtered.md when --out-json/--out-md are omitted) and for "
            "--refresh pillar JSONs (default refresh dir: ~/.cache/neuro_suite/dossier)"
        ),
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional filtered JSON envelope output path",
    )
    parser.add_argument(
        "--out-md",
        default=None,
        help="Optional filtered Markdown report output path",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit standardized JSON envelope to stdout instead of Markdown",
    )
    return parser


def _validate_out_file(raw_path: str | Path | None, label: str) -> Path | None:
    if raw_path is None:
        return None
    if isinstance(raw_path, str):
        raw_path = validate_nonempty_str(raw_path, name=label.lstrip("-"))
    path = Path(raw_path)
    if path.exists() and path.is_dir():
        raise ValidationError(f"{label} points to an existing directory: {path}")
    return path


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 4 CLI logic and return process exit code."""
    out_json: Path | None = _validate_out_file(getattr(args, "out_json", None), "--out-json")
    out_md: Path | None = _validate_out_file(getattr(args, "out_md", None), "--out-md")
    out_dir: Path | None = _validate_out_dir_arg(getattr(args, "out_dir", None))

    res = filter_dossier(
        data_dir=getattr(args, "data_dir", DEFAULT_DATA_DIR),
        subtype=getattr(args, "subtype", None),
        state=getattr(args, "state", None),
        region=getattr(args, "region", None),
        min_sites=getattr(args, "min_sites", None),
        min_mpo=getattr(args, "min_mpo", None),
        gene=getattr(args, "gene", None),
        refresh=bool(getattr(args, "refresh", False)),
        no_live_fallback=bool(getattr(args, "no_live_fallback", False)),
        out_dir=out_dir,
    )

    if out_dir is not None:
        out_dir_path = Path(out_dir)
        out_dir_path.mkdir(parents=True, exist_ok=True)
        if out_json is None:
            out_json = out_dir_path / "dossier_filtered.json"
            _validate_out_file(out_json, "--out-dir/dossier_filtered.json")
        if out_md is None:
            out_md = out_dir_path / "dossier_filtered.md"
            _validate_out_file(out_md, "--out-dir/dossier_filtered.md")

    json_text = dumps_json(_sanitize_surrogates(res))
    md_text = _utf8_safe_str(render_dossier_markdown(res))

    if out_json is not None:
        _atomic_write_text(out_json, json_text + "\n")

    if out_md is not None:
        _atomic_write_text(out_md, md_text)

    try:
        if bool(getattr(args, "json", False)):
            sys.stdout.write(json_text + "\n")
        else:
            sys.stdout.write(md_text)
        sys.stdout.flush()
    except UnicodeError as exc:
        raise RuntimeError(f"Unable to encode output: {exc}") from exc
    return 0


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "ALIASES",
    "BIO_BERT_PATH",
    "DEFAULT_DATA_DIR",
    "DEFAULT_REFRESH_CACHE_DIR",
    "PILLAR_FILENAMES",
    "SUBTYPE_PROFILES",
    "GENE_SYNONYMS",
    "refresh_dossier",
    "filter_dossier",
    "render_dossier_markdown",
    "register_parser",
    "run_cli",
]
