"""Build 5 (Mono 2,-1): Live FDA Polypharmacy, CYP450 & Seizure Clash Auditor."""

from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.cns_mpo import compute_cns_mpo_score, score_chembl_molecule
from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str as _core_clean_str,
    dumps_json,
    render_md_footer,
    render_md_header,
    strip_em_dashes,
)
from neuro_suite.core.http import (
    ApiError,
    HttpClient,
    HttpNotFoundError,
    HttpRateLimitError,
    get_default_client,
)
from neuro_suite.core.validation import ValidationError, validate_nonempty_str

BUILD_ID = 5
SISTER = "Mono"
COORDS = (2, -1)
SUBCOMMAND = "clash-audit"

USER_AGENT = "NeuroSuite-MonoClashAuditor/1.0 (open-biomedical-safety; non-clinical)"

ENZYMES: list[str] = [
    "CYP3A4",
    "CYP3A",
    "CYP1A2",
    "CYP2C9",
    "CYP2C19",
    "CYP2D6",
    "P-gp",
    "BCRP",
    "UGT",
]

RISK_PATTERNS: dict[str, list[str]] = {
    "Seizure / Convulsion Risk": [
        r"\bseizure[s]?\b",
        r"\bconvulsion[s]?\b",
        r"\bepilep[a-z]+\b",
        r"\bseizure threshold\b",
        r"\bseizure control\b",
    ],
    "QT Prolongation / Arrhythmia": [
        r"\bqt[c]?\s*(?:interval\s+)?prolongation\b",
        r"\bprolong(?:s|ed|ation)?\s+(?:of\s+)?(?:the\s+)?qt[c]?(?:\s+interval)?\b",
        r"\btorsades de pointes\b",
    ],
    "Hepatotoxicity / Liver Enzymes": [
        r"\bhepatotox[a-z]+\b",
        r"\btransaminase[s]?\b",
        r"\bliver injury\b",
        r"\bhepatic failure\b",
        r"\bhepatic necrosis\b",
        r"\balt\b.{0,40}\bast\b",
    ],
    "Serotonin Syndrome": [
        r"\bserotonin syndrome\b",
        r"\bserotonin toxicity\b",
    ],
    "GI Bleeding / Ulceration": [
        r"\bgastrointestinal bleeding\b",
        r"\bgi bleeding\b",
        r"\bpeptic ulcer[a-z]*\b",
        r"\bgastrointestinal hemorrhage\b",
        r"\bgastrointestinal ulceration\b",
        r"\bgi hemorrhage\b",
    ],
    "CNS Depression / Sedation": [
        r"\bsomnolence\b",
        r"\bcns depression\b",
        r"\bcentral nervous system depression\b",
        r"\bsedation\b",
        r"\bdrowsiness\b",
    ],
}

_QT_NEGATION_RE = re.compile(
    r"\b(?:does\s+not|did\s+not|do\s+not|not\s+associated\s+with|"
    r"no\s+clinically\s+(?:significant|relevant|meaningful)|"
    r"no\s+evidence\s+of|without)\b.{0,55}"
    r"\b(?:qt[c]?\s*(?:interval\s+)?prolong|prolong(?:s|ed|ation)?\s+(?:of\s+)?(?:the\s+)?qt[c]?|"
    r"torsades\s+de\s+pointes)",
    flags=re.IGNORECASE,
)

CLASS_KEYWORDS: dict[str, list[str]] = {
    "dexamethasone": ["corticosteroid", "glucocorticoid", "steroid"],
    "prednisone": ["corticosteroid", "glucocorticoid", "steroid"],
    "sumatriptan": ["triptan", "5-ht1", "serotonin"],
    "rizatriptan": ["triptan", "5-ht1", "serotonin"],
    "rimegepant": ["cgrp", "gepant"],
    "ubrogepant": ["cgrp", "gepant"],
    "atogepant": ["cgrp", "gepant"],
    "levetiracetam": ["antiepileptic", "anticonvulsant"],
    "carbamazepine": ["antiepileptic", "anticonvulsant", "cyp3a4 inducer"],
    "phenytoin": ["antiepileptic", "anticonvulsant", "cyp3a4 inducer"],
    "valproic acid": ["antiepileptic", "anticonvulsant", "valproate"],
    "topiramate": ["antiepileptic", "anticonvulsant", "carbonic anhydrase"],
    "gabapentin": ["gabapentinoid", "anticonvulsant"],
    "ibuprofen": ["nsaid", "nonsteroidal anti-inflammatory"],
    "naproxen": ["nsaid", "nonsteroidal anti-inflammatory"],
    "vorasidenib": ["idh"],
    "temozolomide": ["alkylating"],
    "lomustine": ["nitrosourea", "alkylating"],
    "abemaciclib": ["cdk4", "cdk6"],
    "osimertinib": ["egfr"],
    "tovorafenib": ["raf"],
}

_SALT_SUFFIX_RE = re.compile(
    r"\b(?:sulfate|hydrochloride|hcl|sodium|potassium|phosphate|"
    r"maleate|tartrate|fumarate|mesylate|acetate|succinate|hydrate|"
    r"citrate|besylate|bromide|chloride|calcium|disodium)\b",
    flags=re.IGNORECASE,
)

_NON_DRUG_HEADINGS = frozenset({
    "drug",
    "drugs",
    "clinical",
    "in",
    "metabolism",
    "elimination",
    "pharmacokinetics",
    "cyp",
    "cyp3a",
    "cyp3a4",
    "cyp1a2",
    "cyp2c9",
    "cyp2c19",
    "cyp2d6",
    "p-gp",
    "bcrp",
    "ugt",
    "effect",
    "effects",
    "other",
    "table",
    "concomitant",
    "coadministration",
    "co-administration",
    "strong",
    "moderate",
    "weak",
    "potent",
    "hepatic",
    "renal",
    "enzyme",
    "enzymes",
    "transporter",
    "transporters",
    "substrates",
    "substrate",
    "inhibitors",
    "inhibitor",
    "inducers",
    "inducer",
    "summary",
    "warning",
    "warnings",
    "precautions",
    "section",
    "use",
    "avoid",
    "agents",
    "note",
    "important",
    "comment",
    "comments",
    "caution",
    "key",
    "overview",
    "dosage",
    "administration",
    "management",
    "recommendation",
    "recommendations",
    "general",
    "background",
    "mechanism",
    "information",
    "interaction",
    "interactions",
    "example",
    "examples",
    "indication",
    "indications",
})

_GENERIC_SUBJECT_WORDS = frozenset({
    "it",
    "this",
    "the",
    "that",
    "which",
    "who",
    "both",
    "these",
    "those",
    "drug",
    "medication",
    "agent",
    "compound",
    "product",
    "therapy",
})


def clean_str(s: Any) -> str:
    """Sanitize arbitrary text using core formatting rules (zero U+2014)."""
    return _core_clean_str(s)


def compute_cns_mpo(
    mw: float | None,
    alogp: float | None,
    psa: float | None,
    hbd: float | None,
    pka: float | None = None,
) -> float | None:
    """Delegate scalar Wager CNS-MPO calculation to neuro_suite.core.cns_mpo."""
    return compute_cns_mpo_score(mw, alogp, psa, hbd, pka)


def fetch_json(
    url: str,
    timeout: float = 15.0,
    *,
    client: HttpClient | None = None,
) -> Any:
    """Fetch JSON via shared neuro_suite.core.http.HttpClient."""
    active_client = client if client is not None else get_default_client()
    return active_client.fetch_json(url, timeout=timeout)


def validate_regimen_drugs(drugs: Sequence[str]) -> list[str]:
    """Validate and case-insensitively deduplicate >= 2 non-empty medication names."""
    if isinstance(drugs, str):
        raise ValidationError("drugs must be a sequence of medication names, not a string.")
    distinct: list[str] = []
    seen: set[str] = set()
    for raw in drugs:
        cleaned = validate_nonempty_str(raw, "drug", max_length=200)
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            distinct.append(cleaned)
    if len(distinct) < 2:
        raise ValidationError(
            "At least 2 distinct non-empty medication names are required."
        )
    return distinct


def _strip_salt(name: str) -> str:
    stripped = _SALT_SUFFIX_RE.sub("", name)
    return re.sub(r"\s+", " ", stripped).strip()


def fetch_rxnorm_info(
    drug_name: str,
    *,
    client: HttpClient | None = None,
) -> dict[str, Any]:
    """Resolve medication name to RxCUI and base ingredient via NLM RxNorm REST API.

    Uses /REST/rxcui.json, /properties.json, and /related.json?tty=IN only.
    Never queries the discontinued /REST/interaction/interaction.json endpoint.
    """
    active_client = client if client is not None else get_default_client()
    q = urllib.parse.urlencode({"name": drug_name, "search": "2"})
    url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?{q}"
    try:
        data = active_client.fetch_json(url, timeout=15.0)
    except HttpNotFoundError:
        return {
            "found": False,
            "rxcui": None,
            "name": None,
            "tty": None,
            "ingredient_rxcui": None,
            "ingredient_name": None,
        }

    id_group = data.get("idGroup") if isinstance(data, dict) else None
    raw_ids = id_group.get("rxnormId") if isinstance(id_group, dict) else None
    ids = raw_ids if isinstance(raw_ids, list) else []
    if not ids:
        return {
            "found": False,
            "rxcui": None,
            "name": None,
            "tty": None,
            "ingredient_rxcui": None,
            "ingredient_name": None,
        }

    rxcui = str(ids[0])
    tty: str | None = None
    cname: str | None = None
    try:
        pdata = active_client.fetch_json(
            f"https://rxnav.nlm.nih.gov/REST/rxcui/{urllib.parse.quote(rxcui)}/properties.json",
            timeout=15.0,
        )
        props = pdata.get("properties") if isinstance(pdata, dict) else None
        if isinstance(props, dict):
            tty = clean_str(props.get("tty")) or None
            cname = clean_str(props.get("name")) or None
    except HttpNotFoundError:
        pass

    ingredient_rxcui: str | None = rxcui if tty == "IN" else None
    ingredient_name: str | None = cname if tty == "IN" else None

    if tty != "IN":
        try:
            rdata = active_client.fetch_json(
                f"https://rxnav.nlm.nih.gov/REST/rxcui/{urllib.parse.quote(rxcui)}/related.json?tty=IN",
                timeout=15.0,
            )
            rel_group = rdata.get("relatedGroup") if isinstance(rdata, dict) else None
            raw_cgroups = (
                rel_group.get("conceptGroup")
                if isinstance(rel_group, dict)
                else None
            )
            cgroups = raw_cgroups if isinstance(raw_cgroups, list) else []
            for cg in cgroups:
                if isinstance(cg, dict) and cg.get("tty") == "IN":
                    raw_cprops = cg.get("conceptProperties")
                    cprops = raw_cprops if isinstance(raw_cprops, list) else []
                    if cprops and isinstance(cprops[0], dict):
                        ingredient_rxcui = str(cprops[0].get("rxcui") or "") or None
                        ingredient_name = clean_str(cprops[0].get("name")) or None
                        break
        except HttpNotFoundError:
            pass

    return {
        "found": True,
        "rxcui": rxcui,
        "name": cname,
        "tty": tty,
        "ingredient_rxcui": ingredient_rxcui,
        "ingredient_name": ingredient_name,
    }


def _parse_dailymed_spl_xml(xml_text: str) -> dict[str, str]:
    """Extract LOINC drug interaction / warning / pharmacology text from DailyMed SPL XML."""
    sections: dict[str, list[str]] = {
        "drug_interactions": [],
        "clinical_pharmacology": [],
        "warnings": [],
        "contraindications": [],
        "boxed_warning": [],
    }
    loinc_map = {
        "34073-7": "drug_interactions",
        "34090-1": "clinical_pharmacology",
        "43685-7": "warnings",
        "34071-1": "warnings",
        "34070-3": "contraindications",
        "34066-1": "boxed_warning",
    }
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return {k: "" for k in sections}

    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag != "section":
            continue
        code_val = ""
        for child in elem:
            ctag = child.tag.split("}")[-1]
            if ctag == "code":
                code_val = child.attrib.get("code", "")
                break
        target_key = loinc_map.get(code_val)
        if target_key:
            text_parts = [t.strip() for t in elem.itertext() if t and t.strip()]
            if text_parts:
                sections[target_key].append(clean_str(" ".join(text_parts)))

    return {k: clean_str(" ".join(v)) for k, v in sections.items()}


def fetch_dailymed_spls(
    drug_name: str,
    *,
    set_id: str = "",
    client: HttpClient | None = None,
    fetch_xml_fallback: bool = False,
) -> dict[str, Any]:
    """Query NLM DailyMed SPL metadata (and optionally SPL XML sections as fallback)."""
    active_client = client if client is not None else get_default_client()
    q = urllib.parse.urlencode({"drug_name": drug_name, "pagesize": "3"})
    url = f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?{q}"
    try:
        data = active_client.fetch_json(url, timeout=15.0)
    except HttpNotFoundError:
        data = {"data": []}

    raw_items = data.get("data") if isinstance(data, dict) else None
    items = raw_items if isinstance(raw_items, list) else []
    set_ids = [
        str(item["setid"])
        for item in items
        if isinstance(item, dict) and item.get("setid")
    ]
    latest_title = (
        clean_str(items[0].get("title")) if items and isinstance(items[0], dict) else ""
    )
    published_date = (
        clean_str(items[0].get("published_date"))
        if items and isinstance(items[0], dict)
        else ""
    )

    xml_sections: dict[str, str] = {}
    chosen_setid = set_id or (set_ids[0] if set_ids else "")
    if fetch_xml_fallback and chosen_setid:
        xml_url = (
            "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/"
            f"{urllib.parse.quote(chosen_setid)}.xml"
        )
        try:
            xml_text = active_client.fetch_text(xml_url, timeout=20.0)
            xml_sections = _parse_dailymed_spl_xml(xml_text)
        except HttpNotFoundError:
            xml_sections = {}

    out: dict[str, Any] = {
        "found": bool(set_ids),
        "count": len(set_ids),
        "set_ids": set_ids,
        "latest_title": latest_title,
        "published_date": published_date,
    }
    if any(xml_sections.values()):
        out["xml_sections"] = xml_sections
    return out


def _as_str_list(obj: dict[str, Any], key: str) -> list[str]:
    raw = obj.get(key)
    if isinstance(raw, list):
        return [str(x) for x in raw if x is not None]
    if isinstance(raw, str):
        return [raw]
    return []


def _score_openfda_result(rec: dict[str, Any], target_name: str) -> tuple[int, int, int, int]:
    """Rank OpenFDA label candidates: prefer single-ingredient labels with drug_interactions."""
    raw_ofda = rec.get("openfda")
    ofda = raw_ofda if isinstance(raw_ofda, dict) else {}
    generics = [clean_str(x).lower() for x in _as_str_list(ofda, "generic_name")]
    brands = [clean_str(x).lower() for x in _as_str_list(ofda, "brand_name")]
    q_low = target_name.lower()

    has_di = 1 if rec.get("drug_interactions") else 0
    has_pharm = 1 if rec.get("clinical_pharmacology") else 0
    is_single_ing = 1 if len(generics) == 1 else 0
    exact_match = 1 if (q_low in generics or q_low in brands) else 0
    return (has_di, is_single_ing, exact_match, has_pharm)


def fetch_fda_label(
    drug_name: str,
    *,
    client: HttpClient | None = None,
    normalized_name: str | None = None,
) -> dict[str, Any]:
    """Fetch verbatim FDA prescribing label sections from OpenFDA.

    HTTP 404 (HttpNotFoundError) advances to the next query variant and yields
    found=False when all variants are absent. Network/5xx/429 ApiErrors propagate.
    """
    active_client = client if client is not None else get_default_client()
    candidates = [drug_name]
    if normalized_name and normalized_name.strip().lower() != drug_name.strip().lower():
        candidates.append(normalized_name.strip())

    urls: list[tuple[str, str]] = []
    for qname in candidates:
        safe_q = qname.replace('"', "")
        for field in ("openfda.generic_name", "openfda.brand_name", "openfda.substance_name"):
            expr = f'{field}:"{safe_q}" AND _exists_:drug_interactions'
            urls.append(
                (qname, f"https://api.fda.gov/drug/label.json?search={urllib.parse.quote(expr)}&limit=10")
            )
    for qname in candidates:
        safe_q = qname.replace('"', "")
        for field in ("openfda.generic_name", "openfda.brand_name", "openfda.substance_name"):
            expr = f'{field}:"{safe_q}"'
            urls.append(
                (qname, f"https://api.fda.gov/drug/label.json?search={urllib.parse.quote(expr)}&limit=10")
            )

    best: dict[str, Any] | None = None
    for qname, url in urls:
        try:
            data = active_client.fetch_json(url, timeout=15.0)
        except HttpNotFoundError:
            continue

        raw_res = data.get("results") if isinstance(data, dict) else None
        res = raw_res if isinstance(raw_res, list) else []
        if not res:
            continue
        ranked = sorted(
            (r for r in res if isinstance(r, dict)),
            key=lambda r: _score_openfda_result(r, qname),
            reverse=True,
        )
        if ranked:
            best = ranked[0]
            break

    if best is None:
        return {
            "drug_query": drug_name,
            "found": False,
            "set_id": "",
            "effective_time": "",
            "generic_names": [],
            "brand_names": [],
            "boxed_warning": "",
            "contraindications": "",
            "drug_interactions": "",
            "warnings": "",
            "precautions": "",
            "clinical_pharmacology": "",
        }

    raw_ofda = best.get("openfda")
    ofda = raw_ofda if isinstance(raw_ofda, dict) else {}
    generics = [clean_str(x) for x in _as_str_list(ofda, "generic_name") if clean_str(x)]
    brands = [clean_str(x) for x in _as_str_list(ofda, "brand_name") if clean_str(x)]
    interactions = clean_str(" ".join(_as_str_list(best, "drug_interactions")))
    warnings = clean_str(
        " ".join(_as_str_list(best, "warnings_and_cautions") + _as_str_list(best, "warnings"))
    )
    precautions = clean_str(
        " ".join(_as_str_list(best, "precautions") + _as_str_list(best, "general_precautions"))
    )
    boxed = clean_str(" ".join(_as_str_list(best, "boxed_warning")))
    contra = clean_str(" ".join(_as_str_list(best, "contraindications")))
    pharm = clean_str(" ".join(_as_str_list(best, "clinical_pharmacology")))

    return {
        "drug_query": drug_name,
        "found": True,
        "set_id": clean_str(best.get("set_id", "")),
        "effective_time": clean_str(best.get("effective_time", "")),
        "generic_names": generics[:3],
        "brand_names": brands[:4],
        "boxed_warning": boxed,
        "contraindications": contra,
        "drug_interactions": interactions,
        "warnings": warnings,
        "precautions": precautions,
        "clinical_pharmacology": pharm,
    }


def _resolve_chembl_client(client: HttpClient | None) -> HttpClient:
    """Return injected client, monkeypatched custom client, or fast-fail ChEMBL client."""
    if client is not None:
        return client
    base = get_default_client()
    if type(base) is not HttpClient or base._opener is not None:
        return base
    return HttpClient(
        user_agent=base.user_agent,
        timeout=6.0,
        max_retries=1,
        host_intervals=base.host_intervals,
        default_interval=base.default_interval,
    )


def fetch_chembl_bbb(
    drug_name: str,
    *,
    client: HttpClient | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Fetch molecular properties from EBI ChEMBL and compute Wager CNS-MPO.

    Degrades gracefully on ChEMBL ApiError with explicit error metadata so FDA
    safety auditing continues cleanly.
    """
    active_client = _resolve_chembl_client(client)
    eff_timeout = (6.0 if client is None else 12.0) if timeout is None else float(timeout)
    q = urllib.parse.urlencode({"pref_name__iexact": drug_name})
    url = f"https://www.ebi.ac.uk/chembl/api/data/molecule.json?{q}"
    try:
        data = active_client.fetch_json(url, timeout=eff_timeout)
    except HttpNotFoundError:
        return {"found": False}
    except ApiError as exc:
        return {"found": False, "error": clean_str(str(exc))}

    raw_mols = data.get("molecules") if isinstance(data, dict) else None
    mols = raw_mols if isinstance(raw_mols, list) else []
    if not mols:
        return {"found": False}

    m = mols[0]
    for cand in mols:
        if isinstance(cand, dict) and cand.get("molecule_properties"):
            m = cand
            break
    if not isinstance(m, dict):
        return {"found": False}

    raw_props = m.get("molecule_properties")
    props = raw_props if isinstance(raw_props, dict) else {}
    mpo_res = score_chembl_molecule(m)

    def _safe_float(val: Any) -> float | None:
        if val is None or isinstance(val, bool):
            return None
        try:
            f = float(val)
        except (TypeError, ValueError):
            return None
        return f if f == f else None

    return {
        "found": True,
        "chembl_id": clean_str(m.get("molecule_chembl_id", "")),
        "mw": _safe_float(props.get("full_mwt")),
        "alogp": _safe_float(props.get("alogp")),
        "tpsa": _safe_float(props.get("psa")),
        "cns_mpo": mpo_res["score"],
        "bbb_class": mpo_res["bbb_class"],
    }


def _normalize_enzyme_text(text: str) -> str:
    """Canonicalize spaced/slashed/unprefixed CYP, P-gp, BCRP, and UGT mentions."""
    s = text
    s = re.sub(r"\bcytochrome\s+p\s*-?\s*450\s+", "CYP", s, flags=re.IGNORECASE)
    s = re.sub(r"\bCYP\s+([123][A-Z]\d?(?:/\d+)*)\b", r"CYP\1", s, flags=re.IGNORECASE)
    s = re.sub(
        r"\bhepatic\s+(3A4|3A5|3A|1A2|2B6|2C8|2C9|2C19|2D6|2E1)\b",
        r"CYP\1",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\bp[\s-]*glycoprotein\b|\bpgp\b", "P-gp", s, flags=re.IGNORECASE)
    s = re.sub(
        r"\bUDP[\s-]*glucuronosyltransferase\w*\b|\bUDP[\s-]*glucuronidation\b|\bUGT\d[A-Z]\d+\b",
        "UGT",
        s,
        flags=re.IGNORECASE,
    )

    # Expand slash groups such as CYP2C8/9/19 or 2C8/9/19 -> CYP2C8 CYP2C9 CYP2C19
    def _expand_slash(m: re.Match[str]) -> str:
        fam = m.group(1).upper()
        nums = m.group(2).split("/")
        return " ".join(f"CYP{fam}{n}" for n in nums if n)

    s = re.sub(r"\b(?:CYP)?([123][A-Z])(\d+(?:/\d+)+)\b", _expand_slash, s, flags=re.IGNORECASE)
    # Prefix standalone well-known CYP isoform codes (e.g., ", 2C9, 2C19, and 3A4")
    s = re.sub(
        r"(?<!CYP)\b(1A2|2B6|2C8|2C9|2C19|2D6|2E1|3A4|3A5)\b",
        r"CYP\1",
        s,
        flags=re.IGNORECASE,
    )
    return s


def _find_enzymes(norm_text: str) -> list[str]:
    """Return canonical ENZYMES found in already-normalized text."""
    low = norm_text.lower()
    found: list[str] = []
    for enz in ENZYMES:
        el = enz.lower()
        if enz == "CYP3A":
            pat = r"\bcyp3a(?!\d)\b"
        elif enz == "P-gp":
            pat = r"\bp-gp\b"
        elif enz == "UGT":
            pat = r"\bugt\b"
        else:
            pat = rf"\b{re.escape(el)}\b"
        if re.search(pat, low):
            found.append(enz)
    return found


def _enzymes_compatible(e1: str, e2: str) -> bool:
    return e1 == e2 or {e1, e2} == {"CYP3A", "CYP3A4"}


def _build_self_vocab(label: dict[str, Any]) -> tuple[list[str], list[str]]:
    raw_names: list[str] = []
    q = clean_str(label.get("drug_query", ""))
    if q:
        raw_names.append(q)
    for g in label.get("generic_names", [])[:3]:
        gs = clean_str(g)
        if gs:
            raw_names.append(gs)
            base = _strip_salt(gs)
            if base:
                raw_names.append(base)
    for b in label.get("brand_names", [])[:3]:
        bs = clean_str(b)
        if bs:
            raw_names.append(bs)

    self_names: list[str] = []
    seen_names: set[str] = set()
    for n in raw_names:
        nl = n.lower()
        if len(nl) >= 4 and nl not in seen_names:
            seen_names.add(nl)
            self_names.append(nl)

    class_terms: list[str] = []
    seen_cls: set[str] = set()
    for key in [q.lower(), *self_names]:
        for kw in CLASS_KEYWORDS.get(key, []):
            kwl = kw.lower()
            if kwl.startswith("cyp") or kwl in ("p-gp", "bcrp", "ugt"):
                continue
            for variant in (kwl, f"{kwl}s"):
                if variant not in seen_cls:
                    seen_cls.add(variant)
                    class_terms.append(variant)
    return self_names, class_terms


def _is_other_drug_heading(
    heading: str,
    self_names: list[str],
    self_class_terms: list[str],
) -> tuple[bool, str | None]:
    """Classify colon-prefixed subheadings as other-drug, effect-on-others, or neutral."""
    hl = heading.strip().lower()
    if not hl:
        return False, None

    if re.search(r"\beffect[s]?\s+of\b.{0,40}\bon\s+other\s+drugs\b", hl):
        return False, "on_others"
    if re.search(r"\beffect[s]?\s+of\s+other\s+drugs\s+on\b", hl):
        return False, "on_self"

    if any(re.search(rf"\b{re.escape(n)}\b", hl) for n in self_names):
        return False, None
    if any(re.search(rf"\b{re.escape(c)}\b", hl) for c in self_class_terms):
        return False, None

    # Strip section numbers like "7.1"
    stripped = re.sub(r"^\d+(?:\.\d+)*\s*", "", hl).strip()
    words = re.findall(r"[a-z0-9\-]+", stripped)
    if not words or len(words) > 4:
        return False, None
    if all(w in _NON_DRUG_HEADINGS or w.isdigit() for w in words):
        return False, None
    if any(w in ("cyp", "cyp3a", "cyp3a4", "cyp1a2", "cyp2c9", "cyp2c19", "cyp2d6", "p-gp", "bcrp", "ugt") for w in words):
        return False, None
    return True, None


def extract_cyp_roles(label: dict[str, Any]) -> dict[str, set[str]]:
    """Extract enzyme/transporter substrate, inhibitor, and inducer roles with clause-level subject attribution."""
    roles: dict[str, set[str]] = {"inducer": set(), "inhibitor": set(), "substrate": set()}
    raw_text = f"{label.get('drug_interactions', '')} {label.get('clinical_pharmacology', '')}"
    if not raw_text.strip():
        return roles

    self_names, self_class_terms = _build_self_vocab(label)
    self_alt = "|".join(re.escape(n) for n in self_names)
    class_alt = "|".join(re.escape(c) for c in self_class_terms)
    self_or_class_terms = self_names + self_class_terms

    section_mode: str | None = None
    sentences = re.split(r"(?<=[.!?])\s+", raw_text)

    for sent in sentences:
        sent_clean = sent.strip()
        if not sent_clean:
            continue

        # Update running section mode from section 7.x headers if present
        sent_low = sent_clean.lower()
        if re.search(r"\beffect[s]?\s+of\b.{0,45}\bon\s+other\s+drugs\b", sent_low):
            section_mode = "on_others"
        elif re.search(r"\beffect[s]?\s+of\s+other\s+drugs\s+on\b", sent_low):
            section_mode = "on_self"
        elif re.search(r"\b(?:metabolism|elimination|clinical pharmacology|in vitro studies)\b", sent_low):
            section_mode = None

        heading_is_other_drug = False
        colon_m = re.match(r"^([^:]{2,50}?)\s*:\s*(.+)$", sent_clean)
        if colon_m:
            heading_txt = colon_m.group(1)
            is_other, mode_hint = _is_other_drug_heading(
                heading_txt, self_names, self_class_terms
            )
            heading_is_other_drug = is_other
            if mode_hint is not None:
                section_mode = mode_hint

        split_pat = (
            r"(;|\s*,\s+(?:but|however|whereas|while|although)\s+|"
            r",?\s+\band\b\s+(?=(?:is|are|does|did|do|has|have|was|were|not|may|might|can|could|will|neither|"
            r"inhibits?|induces?|"
            r"an?\s+(?:(?:strong|moderate|potent|weak)\s+)?(?:(?:cyp\w*|p-gp|bcrp|ugt)\s+)?(?:substrate|inhibitor|inducer)s?|"
            r"(?:(?:strong|moderate|potent|weak)\s+)?(?:substrate|inhibitor|inducer)s?\s+(?:of|for))\b))"
        )
        parts = re.split(split_pat, sent_clean, flags=re.IGNORECASE)
        clause_pairs: list[tuple[str, str]] = []
        for idx in range(0, len(parts), 2):
            delim_raw = parts[idx - 1] if idx > 0 else ""
            if not delim_raw:
                delim_kind = "start"
            elif re.match(r"^\s*,?\s*and\b", delim_raw, flags=re.IGNORECASE):
                delim_kind = "and"
            else:
                delim_kind = "break"
            clause_pairs.append((delim_kind, parts[idx]))

        # Track whether sentence itself clearly names self as subject (for multi-clause sentences)
        sentence_mentions_self = bool(
            self_alt and re.search(rf"\b(?:{self_alt})\b", sent_low)
        )

        in_victim_relative = False
        in_victim_perp_list = False
        prev_positive_modal = False
        prev_self_copula = False

        for delim_kind, cl in clause_pairs:
            if delim_kind == "break":
                in_victim_relative = False
                in_victim_perp_list = False
                prev_positive_modal = False
                prev_self_copula = False

            cl_clean = cl.replace("\u2019", "'").replace("\u2018", "'")
            cl_norm = _normalize_enzyme_text(cl_clean)
            cl_low = cl_norm.lower()
            enzymes = _find_enzymes(cl_norm)
            if not enzymes:
                if delim_kind == "and":
                    if re.search(
                        r"\b(?:drugs|agents|medications|compounds|products)\s+(?:which|that)\s+"
                        r"(?:(?:may|can|could|might)\s+)?(?:inhibit|induce)s?\b",
                        cl_low,
                    ):
                        in_victim_relative = True
                continue

            neg_inhib = bool(
                re.search(
                    r"\b(?:is|are)\s+not\s+(?:an?\s+)?(?:strong\s+|moderate\s+|potent\s+|"
                    r"clinically\s+\w+\s+)?inhibitors?\b|\bneither\s+inhibitors?\s+of|"
                    r"\b(?:does|did|do|may|might|can|could|will|would)\s+not\s+(?:also\s+)?inhibit\b|"
                    r"^\s*not\s+(?:also\s+)?inhibit\b|"
                    r"\bcannot\s+(?:also\s+)?inhibit\b|"
                    r"\b(?:not\s+(?:expected|likely)\s+to|unlikely\s+to)\s+(?:also\s+)?inhibit\b|"
                    r"\bnot\s+an?\s+inhibitor",
                    cl_low,
                )
            )
            neg_induc = bool(
                re.search(
                    r"\b(?:is|are)\s+not\s+(?:an?\s+)?(?:strong\s+|moderate\s+|potent\s+|"
                    r"clinically\s+\w+\s+)?inducers?\b|\bneither\s+inducers?\s+of|"
                    r"\b(?:does|did|do|may|might|can|could|will|would)\s+not\s+(?:also\s+)?induce\b|"
                    r"^\s*not\s+(?:also\s+)?induce\b|"
                    r"\bcannot\s+(?:also\s+)?induce\b|"
                    r"\b(?:not\s+(?:expected|likely)\s+to|unlikely\s+to)\s+(?:also\s+)?induce\b|"
                    r"\bnot\s+an?\s+inducer",
                    cl_low,
                )
            )
            neg_sub = bool(
                re.search(
                    r"\b(?:is|are)\s+not\s+(?:an?\s+)?(?:high\s+affinity\s+)?substrates?\b|"
                    r"\bneither\s+[^.;]{0,40}\bsubstrates?\s+(?:of|for)|"
                    r"\bnor\s+(?:high\s+affinity\s+)?substrates?\s+(?:of|for)|"
                    r"\bnot\s+(?:extensively|primarily|significantly)\s+metabolized\s+(?:by|through|via)",
                    cl_low,
                )
            )

            mentions_self = bool(
                self_alt and re.search(rf"\b(?:{self_alt})\b", cl_low)
            )
            mentions_self_class = bool(
                class_alt and re.search(rf"\b(?:{class_alt})\b", cl_low)
            )

            self_is_example_perp = bool(
                self_alt
                and re.search(
                    rf"(?:inducer|inhibitor)s?\s+(?:such as|like|including)\s+[^.;]*\b(?:{self_alt})\b",
                    cl_low,
                )
            )
            self_is_appositive_perp = bool(
                self_alt
                and re.search(
                    rf"\b(?:{self_alt})\b\s*(?:,|\()\s*(?:an?\s+)?(?:strong|moderate|potent|weak)?\s*"
                    rf"(?:(?:(?:cyp\w*|p-gp|bcrp|ugt)(?:\s+|,\s*|\s+and\s+|\s+or\s+)){1,6})?(?:inhibitor|inducer)s?\b",
                    cl_low,
                )
            )
            other_drug_victim = bool(
                re.search(
                    r"\b(?:other\s+(?:[a-z0-9\-\(\)]+\s+){0,4}"
                    r"(?:drugs|compounds|medications|agents|products)|"
                    r"coadministered\s+drugs|concomitant\s+(?:drugs|medications)|"
                    r"(?:drugs|agents|medications|compounds)\s+(?:that|which)\s+are)\b"
                    r"[^.;]{0,60}\b(?:metabolized\s+(?:by|through|via)|substrates?\s+(?:of|for))\b",
                    cl_low,
                )
            ) or bool(
                re.search(
                    r"\b(?:that|which)\s+are\s+(?:primarily\s+|mainly\s+)?metabolized\s+(?:by|through|via)\b",
                    cl_low,
                )
            )

            # Check explicit perpetrator clause where self is the perpetrator, not victim
            self_acts_as_perp_in_clause = bool(
                self_alt
                and re.search(
                    rf"\b(?:{self_alt})\b(?:(?!\b(?:with|that|which|who|when|if|while|whereas|because)\b)[^.;]){{0,65}}"
                    rf"\b(?:is|are|acts?\s+as|(?:(?:is|are)\s+)?(?:also\s+)?known\s+to\s+be)\s+(?:an?\s+)?"
                    rf"(?:strong|moderate|potent|weak)?\s*"
                    rf"(?:(?!\b(?:with|that|which|substrate|substrates|drugs|agents|medications|contraindicated|avoid\w*|coadminister\w*)\b)[^,.;]){{0,35}}\b(?:inhibitor|inducer)s?\b|"
                    rf"\b(?:{self_alt})\b(?:(?!\b(?:with|that|which|who|when|if|while|whereas|because)\b)[^.;]){{0,25}}\b(?:also\s+)?(?:inhibits|induces)\b|"
                    rf"\b(?:{self_alt})\b\s+(?:may|can|could|might)\s+(?:also\s+)?(?:inhibit|induce)\b|"
                    rf"\b(?:{self_alt})\b's\s+(?:inhibit|induc)\w*\s+of\b|"
                    rf"\b(?:{self_alt})\b[^.;]{{0,20}}\bhas\s+the\s+potential\s+to\s+increase\b",
                    cl_low,
                )
            )

            # Determine if current clause continues a coordinated victim relative / perp-list clause
            continues_victim_relative = bool(
                delim_kind == "and"
                and in_victim_relative
                and not self_acts_as_perp_in_clause
                and re.match(
                    r"^\s*(?:(?:may|can|could|might)\s+(?:also\s+)?(?:inhibit|induce)s?|"
                    r"(?:also\s+)?(?:inhibit|induce)s?|"
                    r"are\s+(?:also\s+)?(?:strong|moderate|potent|weak)?\s*(?:inhibitors?|inducers?))\b",
                    cl_low,
                )
            )
            continues_victim_perp_list = bool(
                delim_kind == "and"
                and in_victim_perp_list
                and not self_acts_as_perp_in_clause
                and re.match(
                    r"^\s*(?:an?\s+)?(?:strong|moderate|potent|weak)?\s*"
                    r"(?:(?:cyp\w*|p-gp|bcrp|ugt)\s+)?(?:inhibitor|inducer)s?\b",
                    cl_low,
                )
            )
            inherited_victim_perp = bool(
                (continues_victim_relative or continues_victim_perp_list)
                and not neg_inhib
                and not neg_induc
                and not re.match(r"^\s*not\b", cl_low)
            )

            inherited_self_perp = bool(
                sentence_mentions_self
                and not heading_is_other_drug
                and not self_is_appositive_perp
                and not continues_victim_relative
                and not continues_victim_perp_list
                and re.match(
                    r"^\s*(?:(?:is|are|acts?\s+as|(?:(?:is|are)\s+)?(?:also\s+)?known\s+to\s+be)\s+(?:an?\s+)?(?:strong|moderate|potent|weak)?\s*"
                    r"(?:(?!\b(?:with|that|which|contraindicated|avoid\w*|coadminister\w*)\b)[^.;]){0,30}\b(?:inhibitor|inducer)s?\b|"
                    r"(?:may|can|could|might)\s+(?:also\s+)?(?:inhibit|induce)\b|"
                    r"(?:also\s+)?(?:inhibits|induces)\b)",
                    cl_low,
                )
            )

            # 1. Self as SUBSTRATE
            explicit_sub_is_self = False
            explicit_sub_is_generic = False
            if not neg_sub and not other_drug_victim and not continues_victim_relative and not continues_victim_perp_list:
                # 1a. Explicit "<self> is a substrate of <ENZ>" / "metabolized by <ENZ>"
                explicit_sub_m = re.search(
                    r"\b(?P<subj>[a-z0-9\-]+)\s+(?:is|are)\s+(?:a\s+)?(?:moderately\s+|highly\s+|partially\s+|weakly\s+)?"
                    r"(?:sensitive\s+|minor\s+|major\s+)?(?:substrate[s]?\s+(?:of|for)|(?:primarily\s+|mainly\s+|predominantly\s+|"
                    r"extensively\s+|partially\s+)?metabolized\s+(?:primarily\s+|mainly\s+|predominantly\s+)?(?:by|through|via)|"
                    r"(?:cleared|eliminated)\s+(?:primarily\s+|mainly\s+)?(?:by|through|via))\b",
                    cl_low,
                )
                if explicit_sub_m:
                    subj = explicit_sub_m.group("subj")
                    if subj in self_or_class_terms:
                        explicit_sub_is_self = True
                    elif (
                        subj in _GENERIC_SUBJECT_WORDS
                        and (mentions_self or sentence_mentions_self or mentions_self_class)
                        and not self_acts_as_perp_in_clause
                    ):
                        explicit_sub_is_generic = True
                elif (
                    self_alt
                    and re.search(
                        rf"\b(?:{self_alt})\b\s+(?:is|are)\s+(?:a\s+)?(?:moderately\s+|highly\s+|partially\s+|weakly\s+)?"
                        r"(?:sensitive\s+|minor\s+|major\s+)?(?:substrate[s]?\s+(?:of|for)|(?:primarily\s+|mainly\s+|predominantly\s+|"
                        r"extensively\s+|partially\s+)?metabolized\s+(?:primarily\s+|mainly\s+|predominantly\s+)?(?:by|through|via))",
                        cl_low,
                    )
                ):
                    explicit_sub_is_self = True
                elif (
                    delim_kind == "and"
                    and sentence_mentions_self
                    and not heading_is_other_drug
                    and not self_is_appositive_perp
                    and not self_acts_as_perp_in_clause
                    and (
                        re.match(
                            r"^\s*(?:is|are)\s+(?:a\s+)?(?:moderately\s+|highly\s+|partially\s+|weakly\s+)?"
                            r"(?:sensitive\s+|minor\s+|major\s+)?(?:substrate[s]?\s+(?:of|for)|(?:primarily\s+|mainly\s+|predominantly\s+|"
                            r"extensively\s+|partially\s+)?metabolized\s+(?:primarily\s+|mainly\s+|predominantly\s+)?(?:by|through|via)|"
                            r"(?:cleared|eliminated)\s+(?:primarily\s+|mainly\s+)?(?:by|through|via))\b",
                            cl_low,
                        )
                        or (
                            prev_self_copula
                            and re.match(
                                r"^\s*(?:an?\s+)?(?:moderately\s+|highly\s+|partially\s+|weakly\s+)?"
                                r"(?:sensitive\s+|minor\s+|major\s+)?(?:substrate[s]?\s+(?:of|for)|(?:cyp\w*|p-gp|bcrp|ugt)\s+substrates?\b)",
                                cl_low,
                            )
                        )
                    )
                ):
                    explicit_sub_is_generic = True

                if explicit_sub_is_self or (not heading_is_other_drug and explicit_sub_is_generic):
                    for enz in enzymes:
                        roles["substrate"].add(enz)

            if not neg_sub and not other_drug_victim:
                # 1b. Perpetrator-acting-on-self ("avoid CYP3A4 inhibitors/inducers",
                #     "Drugs which induce CYP 3A4 ... enhance the metabolism of corticosteroids",
                #     "Fluconazole, a moderate CYP3A4 inhibitor, increased tolvaptan AUC by 200%.")
                perp_phrase = bool(
                    re.search(
                        r"\b(?:cyp\w*|p-gp|bcrp|ugt)\s+(?:inducer|inhibitor)s?\b|"
                        r"\b(?:inducer|inhibitor)s?\s+of\s+[^.;]{0,40}\b(?:cyp\w*|p-gp|bcrp|ugt)\b|"
                        r"\bdrugs\s+(?:which|that)\s+(?:(?:may|can|could|might)\s+)?(?:induce|inhibit)\b",
                        cl_low,
                    )
                )
                victim_context = bool(
                    re.search(
                        r"\b(?:avoid|concomitant|coadministration|co-administration|"
                        r"should\s+not\s+be\s+(?:used|taken|administered|given)|"
                        r"not\s+recommended|contraindicated|"
                        r"exposure\s+(?:of|to)|plasma\s+concentrations?\s+of|"
                        r"metabolism\s+of|clearance\s+of)\b|"
                        r"\b(?:increase[ds]?|decrease[ds]?|reduce[ds]?|elevate[ds]?|alter[s]?)\s+"
                        r"(?:[^.;]{0,30}\s+)?(?:auc|cmax|exposure|concentrations?|levels?)\b",
                        cl_low,
                    )
                )
                not_clinically_sig = bool(
                    re.search(
                        r"\bnot\s+expected\s+to\s+have\s+a\s+clinically\s+(?:significant|relevant)\b|"
                        r"\bno\s+clinically\s+(?:significant|relevant)\s+(?:effect|interaction|impact)\b",
                        cl_low,
                    )
                )
                if (
                    not heading_is_other_drug
                    and ((perp_phrase and victim_context) or inherited_victim_perp)
                    and section_mode != "on_others"
                    and not not_clinically_sig
                    and not self_is_example_perp
                    and not self_is_appositive_perp
                    and not self_acts_as_perp_in_clause
                    and not inherited_self_perp
                ):
                    # Verify victim target is not explicitly another drug
                    victim_m = re.search(
                        r"\b(?:exposure\s+(?:of|to)|plasma\s+concentrations?\s+of|metabolism\s+of|"
                        r"auc\s+of|cmax\s+of)\s+([a-z0-9\-]+)",
                        cl_low,
                    )
                    vspan_m = re.search(
                        r"\b(?:increase[ds]?|decrease[ds]?|reduce[ds]?|elevate[ds]?|alter[s]?)\s+"
                        r"(?P<vspan>[^.;]{1,35}?)\s+(?:auc|cmax|exposure|concentrations?|levels?)\b",
                        cl_low,
                    )
                    victim_ok = True
                    if victim_m:
                        vword = victim_m.group(1)
                        if (
                            vword not in self_or_class_terms
                            and vword not in _GENERIC_SUBJECT_WORDS
                            and vword not in ("coadministered", "concomitant", "other")
                            and self_names
                        ):
                            victim_ok = False
                    elif vspan_m:
                        vspan = vspan_m.group("vspan").strip()
                        vwords = re.findall(r"[a-z0-9\-]+", vspan)
                        has_self_in_span = any(
                            re.search(rf"\b{re.escape(t)}\b", vspan)
                            for t in self_or_class_terms
                        )
                        if not has_self_in_span:
                            if any(w in ("other", "concomitant", "coadministered") for w in vwords):
                                victim_ok = False
                            elif self_names and not all(
                                w
                                in (
                                    _GENERIC_SUBJECT_WORDS
                                    | {
                                        "the",
                                        "a",
                                        "an",
                                        "its",
                                        "mean",
                                        "total",
                                        "steady-state",
                                        "systemic",
                                        "plasma",
                                        "serum",
                                        "blood",
                                        "overall",
                                    }
                                )
                                for w in vwords
                            ):
                                victim_ok = False
                    # Guard against "concomitant use of <self> with <ENZ> substrate"
                    if re.search(r"\bwith\s+(?:a\s+)?(?:sensitive\s+)?(?:cyp\w*|p-gp|bcrp|ugt)\s+substrate", cl_low):
                        victim_ok = False
                    if victim_ok:
                        for enz in enzymes:
                            roles["substrate"].add(enz)

            # 2. Self as INDUCER / INHIBITOR
            # Guard against victim phrasing like "avoid concomitant administration of SELF with an inhibitor of ENZ"
            victim_with_perp = (
                continues_victim_relative
                or continues_victim_perp_list
                or bool(
                    re.search(
                        r"\b(?:avoid|concomitant|coadministration|co-administration|"
                        r"should\s+not\s+be\s+(?:used|taken|administered|given)|"
                        r"not\s+recommended|contraindicated)\b[^.;]{0,60}"
                        r"\bwith\s+(?:an?\s+)?(?:strong|moderate|weak|potent)?\s*(?:[^.;]{0,40}\b)?"
                        r"(?:inhibitor|inducer)s?\b|"
                        r"\b(?:avoid|concomitant|coadministration|co-administration|"
                        r"should\s+not\s+be\s+(?:used|taken|administered|given)|"
                        r"not\s+recommended|contraindicated)\b[^.;]{0,60}"
                        r"\bwith\s+[^.;]{0,35}\b(?:which|that)\s+(?:(?:may|can|could|might)\s+)?(?:inhibit|induce)s?\b",
                        cl_low,
                    )
                )
            )

            clause_has_positive_modal = False
            clause_has_self_copula = False

            for role in ("inducer", "inhibitor"):
                is_neg = neg_induc if role == "inducer" else neg_inhib
                if is_neg:
                    continue
                stem = "induc" if role == "inducer" else "inhibit"
                noun = "inducer" if role == "inducer" else "inhibitor"
                verb = "induces" if role == "inducer" else "inhibits"
                verb_base = "induce" if role == "inducer" else "inhibit"

                weak_only = bool(
                    re.search(rf"\bweak\s+(?:[^.;]{{0,20}}\s+)?{noun}s?\b", cl_low)
                    and not re.search(rf"\b(?:strong|moderate|potent)\s+(?:[^.;]{{0,20}}\s+)?{noun}s?\b", cl_low)
                )

                # 2a. Explicit "<self> is/are a [strong/moderate/potent] inducer/inhibitor of <ENZ>"
                #     OR "<self> is/are a [strong/moderate] <ENZ> inducer/inhibitor"
                #     OR "<self> (inhibitor of <ENZ>)"
                #     OR "<self> may/can/could/might inhibit/induce <ENZ>"
                explicit_perp = False
                if not victim_with_perp and not weak_only:
                    modal_m = re.search(
                        rf"\b(?P<msubj>[a-z0-9\-]+)\s+(?:may|can|could|might)\s+(?:also\s+)?{verb_base}\b",
                        cl_low,
                    )
                    modal_bare = bool(
                        re.match(
                            rf"^\s*(?:may|can|could|might)\s+(?:also\s+)?{verb_base}\b",
                            cl_low,
                        )
                    )
                    modal_ellipsed = bool(
                        delim_kind == "and"
                        and prev_positive_modal
                        and re.match(rf"^\s*(?:also\s+)?{verb_base}\b", cl_low)
                    )
                    if self_alt and not heading_is_other_drug and re.search(
                        rf"\b(?:{self_alt})\b(?:(?!\b(?:with|that|which|who|when|if|while|whereas|because)\b)[^.;]){{0,80}}"
                        rf"\b(?:is|are|acts?\s+as|(?:(?:is|are)\s+)?(?:also\s+)?known\s+to\s+be)\s+(?:an?\s+)?"
                        rf"(?:strong|moderate|potent)?\s*(?:(?!\b(?:with|that|which|substrate|substrates|drugs|agents|medications|contraindicated|avoid\w*|coadminister\w*)\b)[^,.;]){{0,35}}"
                        rf"\b(?:{noun}s?\s+(?:of|for)|(?:cyp\w*|p-gp|bcrp|ugt)(?:(?!\b(?:is|are|was|were|that|which|drugs|agents|with)\b)[^,.;]){{0,30}}\b{noun}s?)\b|"
                        rf"\b(?:{self_alt})\b(?:(?!\b(?:with|that|which|who|when|if|while|whereas|because)\b)[^.;]){{0,40}}\b{verb}\b|"
                        rf"\b(?:{self_alt})\b(?:,\s*[^,;]{{1,35}},\s*|\s+)(?:may|can|could|might)\s+(?:also\s+)?{verb_base}\b|"
                        rf"\b(?:{self_alt})\b's\s+{stem}\w*\s+of\b",
                        cl_low,
                    ):
                        explicit_perp = True
                    elif modal_m and modal_m.group("msubj") in self_or_class_terms:
                        explicit_perp = True
                        clause_has_positive_modal = True
                    elif (
                        modal_m
                        and modal_m.group("msubj") in _GENERIC_SUBJECT_WORDS
                        and not heading_is_other_drug
                        and (mentions_self or sentence_mentions_self or mentions_self_class)
                        and not self_is_appositive_perp
                    ):
                        explicit_perp = True
                        clause_has_positive_modal = True
                    elif (
                        modal_bare
                        and not heading_is_other_drug
                        and sentence_mentions_self
                        and not self_is_appositive_perp
                    ):
                        explicit_perp = True
                        clause_has_positive_modal = True
                    elif (
                        modal_ellipsed
                        and not heading_is_other_drug
                        and sentence_mentions_self
                        and not self_is_appositive_perp
                    ):
                        explicit_perp = True
                        clause_has_positive_modal = True
                    elif self_alt and re.search(
                        rf"\b(?:{self_alt})\b\s*(?:,|\()\s*(?:an?\s+)?(?:strong|moderate|potent)?\s*"
                        rf"(?:(?:cyp\w*|p-gp|bcrp|ugt)[^.;]{{0,25}}\b{noun}s?|{noun}s?\s+(?:of|for))\b",
                        cl_low,
                    ):
                        explicit_perp = True
                    elif (
                        delim_kind == "and"
                        and prev_self_copula
                        and not heading_is_other_drug
                        and sentence_mentions_self
                        and not self_is_appositive_perp
                        and re.match(
                            rf"^\s*(?:an?\s+)?(?:strong|moderate|potent)?\s*"
                            rf"(?:(?:cyp\w*|p-gp|bcrp|ugt)\s+{noun}s?|{noun}s?\s+(?:of|for))\b",
                            cl_low,
                        )
                    ):
                        explicit_perp = True
                        clause_has_self_copula = True
                    elif (
                        not heading_is_other_drug
                        and sentence_mentions_self
                        and not self_is_appositive_perp
                        and not re.search(
                            r"\b(?:drugs|agents|medications|compounds|products|substances|medicines)\s+(?:that|which)\b",
                            cl_low,
                        )
                        and re.search(
                            rf"\b(?:is|are|acts?\s+as|(?:(?:is|are)\s+)?(?:also\s+)?known\s+to\s+be)\s+(?:an?\s+)?"
                            rf"(?:strong|moderate|potent)?\s*(?:(?!\b(?:with|that|which|substrate|substrates|drugs|agents|medications|contraindicated|avoid\w*|coadminister\w*)\b)[^,.;]){{0,20}}\b{noun}s?\s+(?:of|for)\b|"
                            rf"\b(?:is|are|acts?\s+as)\s+(?:an?\s+)?(?:strong|moderate|potent)?\s*"
                            rf"(?:cyp\w*|p-gp|bcrp|ugt)(?:(?!\b(?:is|are|was|were|that|which|drugs|agents|with)\b)[^,.;]){{0,30}}\b{noun}s?\b",
                            cl_low,
                        )
                    ):
                        subj_m = re.search(
                            rf"\b([a-z0-9\-]+)\s+(?:is|are|acts?\s+as)\s+(?:an?\s+)?"
                            rf"(?:strong|moderate|potent)?\s*[^.;]{{0,30}}\b{noun}s?\b",
                            cl_low,
                        )
                        if (
                            subj_m is None
                            or subj_m.group(1) in self_or_class_terms
                            or subj_m.group(1) in (_GENERIC_SUBJECT_WORDS - {"that", "which", "who"})
                        ):
                            explicit_perp = True
                            clause_has_self_copula = True

                    if (
                        explicit_perp
                        and not neg_inhib
                        and not neg_induc
                        and re.search(rf"\b(?:may|can|could|might)\s+(?:also\s+)?{verb_base}\b", cl_low)
                    ):
                        clause_has_positive_modal = True
                    if explicit_perp and not neg_inhib and not neg_induc and re.search(
                        rf"\b(?:is|are|acts?\s+as|known\s+to\s+be)\b[^.;]{{0,45}}\b{noun}s?\b",
                        cl_low,
                    ):
                        clause_has_self_copula = True

                # 2b. Example perpetrator: "<ENZ> inducers/inhibitors such as ... <self>"
                example_perp = bool(
                    self_alt
                    and re.search(
                        rf"{noun}s?\s+(?:such as|like|including)\s+[^.;]*\b(?:{self_alt})\b",
                        cl_low,
                    )
                )

                # 2c. Effect on other drugs: "concomitant use of <self> with <ENZ> substrates may decrease/increase..."
                effect_perp = False
                if (section_mode == "on_others" or (mentions_self and re.search(r"\bwith\s+[^.;]{0,30}\bsubstrates?\b", cl_low))) and not weak_only:
                    neg_effect_dec = bool(
                        re.search(
                            r"\b(?:did|does|do|may|might|can|could|will|would)\s+not\s+"
                            r"(?:[a-z]+ly\s+){0,2}(?:decrease|reduce|lower|affect|alter)\b|"
                            r"\bnot\s+expected\s+to\s+(?:[a-z]+ly\s+){0,2}(?:decrease|reduce|lower|affect|alter)\b|"
                            r"\bno\s+(?:clinically\s+)?(?:significant|relevant|meaningful)\s+"
                            r"(?:decrease|reduction|difference|differences|effect|effects|change|changes)\b|"
                            r"\bno\s+(?:decrease|reduction)\s+in\b|"
                            r"\bwithout\s+affecting\b",
                            cl_low,
                        )
                    )
                    neg_effect_inc = bool(
                        re.search(
                            r"\b(?:did|does|do|may|might|can|could|will|would)\s+not\s+"
                            r"(?:[a-z]+ly\s+){0,2}(?:increase|elevate|affect|alter)\b|"
                            r"\bnot\s+expected\s+to\s+(?:[a-z]+ly\s+){0,2}(?:increase|elevate|affect|alter)\b|"
                            r"\bno\s+(?:clinically\s+)?(?:significant|relevant|meaningful)\s+"
                            r"(?:increase|elevation|difference|differences|effect|effects|change|changes)\b|"
                            r"\bno\s+(?:increase|elevation)\s+in\b|"
                            r"\bwithout\s+affecting\b",
                            cl_low,
                        )
                    )
                    if (
                        role == "inducer"
                        and not neg_effect_dec
                        and re.search(
                            r"\b(?:decrease|reduce|lower)s?\s+(?:the\s+)?(?:plasma\s+)?(?:concentrations?|exposure|auc)\b",
                            cl_low,
                        )
                    ):
                        effect_perp = True
                    elif (
                        role == "inhibitor"
                        and not neg_effect_inc
                        and re.search(
                            r"\b(?:increase|elevate)s?\s+(?:the\s+)?(?:plasma\s+)?(?:concentrations?|exposure|auc)\b",
                            cl_low,
                        )
                    ):
                        effect_perp = True

                if explicit_perp or example_perp or effect_perp:
                    for enz in enzymes:
                        roles[role].add(enz)

            has_victim_rel_opener = bool(
                not self_acts_as_perp_in_clause
                and re.search(
                    r"\b(?:drugs|agents|medications|compounds|products)\s+(?:which|that)\s+"
                    r"(?:(?:may|can|could|might)\s+)?(?:inhibit|induce)s?\b",
                    cl_low,
                )
            )
            in_victim_relative = bool(continues_victim_relative or has_victim_rel_opener)
            in_victim_perp_list = bool(
                continues_victim_perp_list
                or (victim_with_perp and not self_acts_as_perp_in_clause and not in_victim_relative)
            )
            prev_positive_modal = bool(
                clause_has_positive_modal
                and not victim_with_perp
                and not in_victim_relative
                and not in_victim_perp_list
                and not neg_inhib
                and not neg_induc
                and not re.search(r"\b(?:may|might|can|could)\s+not\b|\bcannot\b", cl_low)
            )
            prev_self_copula = bool(
                (explicit_sub_is_self or explicit_sub_is_generic or clause_has_self_copula)
                and not (neg_sub or neg_inhib or neg_induc)
                and not victim_with_perp
                and not in_victim_relative
                and not in_victim_perp_list
            )

    return roles


def find_excerpt(text: str, needle: str, radius: int = 190) -> str:
    """Return cleaned context window around the first match of needle."""
    m = re.search(re.escape(needle), text, flags=re.IGNORECASE)
    if not m:
        return ""
    a = max(0, m.start() - radius // 2)
    b = min(len(text), m.end() + radius)
    return clean_str(text[a:b])


def _scan_risk_flags(full_warn: str) -> dict[str, str]:
    """Scan boxed warning, contraindications, warnings, and precautions for safety flags."""
    risks: dict[str, str] = {}
    if not full_warn.strip():
        return risks
    sentences = re.split(r"(?<=[.!?])\s+", full_warn)
    for rname, pats in RISK_PATTERNS.items():
        for sent in sentences:
            if rname == "QT Prolongation / Arrhythmia":
                qt_clauses = re.split(
                    r";|\s*,?\s+\b(?:but|however|whereas|while|although)\b\s+|"
                    r",\s+and\s+(?=(?:overdose|high\s+doses?|supratherapeutic)\b)",
                    sent,
                    flags=re.IGNORECASE,
                )
                matched_qt = False
                for cl in qt_clauses:
                    if _QT_NEGATION_RE.search(cl):
                        continue
                    for pat in pats:
                        m = re.search(pat, cl, flags=re.IGNORECASE)
                        if m:
                            risks[rname] = find_excerpt(sent, m.group(0), radius=160)
                            matched_qt = True
                            break
                    if matched_qt:
                        break
                if matched_qt:
                    break
                continue
            matched = False
            for pat in pats:
                m = re.search(pat, sent, flags=re.IGNORECASE)
                if m:
                    risks[rname] = find_excerpt(sent, m.group(0), radius=160)
                    matched = True
                    break
            if matched:
                break
    return risks


def audit_regimen(
    drugs: Sequence[str],
    *,
    use_rxnorm: bool = False,
    use_dailymed: bool = False,
    client: HttpClient | None = None,
    chembl_fast_fail: bool = False,
) -> dict[str, Any]:
    """Audit a polypharmacy regimen of >= 2 distinct medications against live FDA & ChEMBL."""
    validated_drugs = validate_regimen_drugs(drugs)
    active_client = client if client is not None else get_default_client()
    use_circuit = (client is None) or bool(chembl_fast_fail)
    if client is None:
        chembl_fast_client: HttpClient | None = _resolve_chembl_client(None)
    elif chembl_fast_fail and type(client) is HttpClient:
        chembl_fast_client = HttpClient(
            user_agent=client.user_agent,
            timeout=6.0,
            max_retries=1,
            host_intervals=client.host_intervals,
            default_interval=client.default_interval,
            opener=client._opener,
            sleep_fn=client.sleep_fn,
            clock_fn=client.clock_fn,
        )
    else:
        chembl_fast_client = client
    chembl_circuit_open = False
    chembl_circuit_error = ""

    profiles: list[dict[str, Any]] = []
    for d in validated_drugs:
        sys.stderr.write(f"  -> Pulling live FDA label + EBI ChEMBL for {d}...\n")
        sys.stderr.flush()

        rxnorm_info: dict[str, Any] | None = None
        normalized_name: str | None = None
        if use_rxnorm:
            rxnorm_info = fetch_rxnorm_info(d, client=active_client)
            normalized_name = rxnorm_info.get("ingredient_name") or rxnorm_info.get("name")

        fda = fetch_fda_label(
            d,
            client=active_client,
            normalized_name=normalized_name,
        )

        dailymed_info: dict[str, Any] | None = None
        if use_dailymed:
            needs_xml = (not fda.get("found")) or (not fda.get("drug_interactions"))
            dailymed_info = fetch_dailymed_spls(
                normalized_name or d,
                set_id=fda.get("set_id", ""),
                client=active_client,
                fetch_xml_fallback=needs_xml,
            )
            xml_sec = dailymed_info.get("xml_sections") or {}
            if any(xml_sec.values()):
                if not fda.get("found") and dailymed_info.get("found"):
                    fda["found"] = True
                    set_ids = dailymed_info.get("set_ids") or []
                    if set_ids and not fda.get("set_id"):
                        fda["set_id"] = set_ids[0]
                for field in (
                    "drug_interactions",
                    "clinical_pharmacology",
                    "warnings",
                    "contraindications",
                    "boxed_warning",
                ):
                    if not fda.get(field) and xml_sec.get(field):
                        fda[field] = xml_sec[field]

        chembl_lookup = (
            normalized_name
            if normalized_name
            else (
                _strip_salt(fda["generic_names"][0])
                if fda.get("generic_names")
                else d
            )
        )
        if use_circuit and chembl_circuit_open:
            bbb = {
                "found": False,
                "error": f"Skipped after earlier ChEMBL failure: {chembl_circuit_error}",
            }
        else:
            active_chembl_client = chembl_fast_client if use_circuit else client
            chembl_timeout = 6.0 if use_circuit else 12.0
            bbb = fetch_chembl_bbb(
                chembl_lookup or d,
                client=active_chembl_client,
                timeout=chembl_timeout,
            )
            if (
                not bbb.get("found")
                and not bbb.get("error")
                and chembl_lookup
                and chembl_lookup.lower() != d.lower()
            ):
                bbb = fetch_chembl_bbb(
                    d,
                    client=active_chembl_client,
                    timeout=chembl_timeout,
                )
            if use_circuit and bbb.get("error"):
                chembl_circuit_open = True
                chembl_circuit_error = clean_str(str(bbb["error"]))[:200]
                sys.stderr.write(
                    "  [warn] EBI ChEMBL BBB enrichment unavailable "
                    f"({chembl_circuit_error}); skipping remaining ChEMBL lookups for this audit.\n"
                )
                sys.stderr.flush()

        cyp = (
            extract_cyp_roles(fda)
            if fda.get("found")
            else {"inducer": set(), "inhibitor": set(), "substrate": set()}
        )

        full_warn = " ".join(
            part
            for part in (
                fda.get("boxed_warning", ""),
                fda.get("contraindications", ""),
                fda.get("warnings", ""),
                fda.get("precautions", ""),
            )
            if part
        )
        risks = _scan_risk_flags(full_warn)

        profile: dict[str, Any] = {
            "query": d,
            "fda_found": bool(fda.get("found")),
            "fda_set_id": fda.get("set_id", ""),
            "fda_effective_time": fda.get("effective_time", ""),
            "generics": fda.get("generic_names", []),
            "brands": fda.get("brand_names", []),
            "has_boxed_warning": bool(fda.get("boxed_warning")),
            "boxed_excerpt": fda.get("boxed_warning", "")[:320],
            "chembl": bbb,
            "cyp_roles": {k: sorted(v) for k, v in cyp.items()},
            "risk_flags": risks,
            "_raw_interactions": fda.get("drug_interactions", ""),
            "_raw_contra": fda.get("contraindications", ""),
        }
        if rxnorm_info is not None:
            profile["rxnorm"] = rxnorm_info
        if dailymed_info is not None:
            profile["dailymed"] = dailymed_info
        profiles.append(profile)

    # 1. Pairwise verbatim FDA mention scan + enzyme/transporter clash scan
    pairwise_clashes: list[dict[str, Any]] = []
    for i in range(len(profiles)):
        for j in range(i + 1, len(profiles)):
            a, b = profiles[i], profiles[j]
            evidence: list[str] = []

            for src, tgt in ((a, b), (b, a)):
                contra_blob = src["_raw_contra"]
                inter_blob = src["_raw_interactions"]
                if not contra_blob.strip() and not inter_blob.strip():
                    continue

                raw_terms: list[str] = [tgt["query"]]
                for g in tgt["generics"][:3]:
                    raw_terms.append(g)
                    base = _strip_salt(g)
                    if base:
                        raw_terms.append(base)
                raw_terms.extend(tgt["brands"][:2])
                raw_terms.extend(CLASS_KEYWORDS.get(tgt["query"].lower(), []))
                if tgt.get("rxnorm", {}).get("ingredient_name"):
                    raw_terms.append(tgt["rxnorm"]["ingredient_name"])
                for g in tgt["generics"][:1]:
                    raw_terms.extend(CLASS_KEYWORDS.get(_strip_salt(g).lower(), []))

                dedup_terms: list[str] = []
                seen_terms: set[str] = set()
                for t in raw_terms:
                    tc = clean_str(t)
                    if len(tc) >= 4 and tc.lower() not in seen_terms:
                        seen_terms.add(tc.lower())
                        dedup_terms.append(tc)

                for t in dedup_terms:
                    pat = rf"\b{re.escape(t)}\b"
                    if contra_blob and re.search(pat, contra_blob, flags=re.IGNORECASE):
                        ex = find_excerpt(contra_blob, t, radius=180)
                        evidence.append(
                            f"FDA Contraindications for {src['query']} mentions '{t}' "
                            f"(relevant to {tgt['query']}): \"...{ex}...\""
                        )
                        break
                    if inter_blob and re.search(pat, inter_blob, flags=re.IGNORECASE):
                        ex = find_excerpt(inter_blob, t, radius=180)
                        evidence.append(
                            f"FDA Drug Interactions for {src['query']} mentions '{t}' "
                            f"(relevant to {tgt['query']}): \"...{ex}...\""
                        )
                        break

            # CYP450 / P-gp / BCRP / UGT overlap (Inducer/Inhibitor vs Substrate)
            for mod_drug, sub_drug in ((a, b), (b, a)):
                for mod_type in ("inducer", "inhibitor"):
                    matched_labels: list[str] = []
                    seen_lbls: set[str] = set()
                    for me in mod_drug["cyp_roles"][mod_type]:
                        for se in sub_drug["cyp_roles"]["substrate"]:
                            if _enzymes_compatible(me, se):
                                lbl = me if me == se else f"{me}/{se}"
                                if lbl not in seen_lbls:
                                    seen_lbls.add(lbl)
                                    matched_labels.append(lbl)
                    if matched_labels:
                        effect = (
                            "may DECREASE blood/brain exposure of"
                            if mod_type == "inducer"
                            else "may INCREASE exposure/toxicity of"
                        )
                        evidence.append(
                            f"Enzyme/Transporter overlap ({', '.join(matched_labels)}): "
                            f"{mod_drug['query']} label cites {mod_type} activity and "
                            f"{sub_drug['query']} label cites substrate pathway ({effect} {sub_drug['query']})."
                        )

            if evidence:
                severity = (
                    "HIGH_REVIEW"
                    if any(
                        "Contraind" in e
                        or "Enzyme/Transporter" in e
                        or "avoid" in e.lower()
                        for e in evidence
                    )
                    else "MODERATE_REVIEW"
                )
                pairwise_clashes.append(
                    {
                        "pair": f"{a['query']} + {b['query']}",
                        "severity": severity,
                        "findings": evidence,
                    }
                )

    # 2. Overlapping regimen-wide warning flags
    overlap_risks: dict[str, list[str]] = {}
    for rname in RISK_PATTERNS:
        hit_drugs = [p["query"] for p in profiles if rname in p["risk_flags"]]
        if hit_drugs:
            overlap_risks[rname] = hit_drugs

    clean_profiles = [
        {k: v for k, v in p.items() if not k.startswith("_")} for p in profiles
    ]

    sources = ["Live U.S. FDA OpenFDA Drug Labeling API", "EBI ChEMBL REST API"]
    if use_rxnorm:
        sources.append("NLM RxNorm REST API")
    if use_dailymed:
        sources.append("NLM DailyMed SPL v2")

    payload: dict[str, Any] = {
        "regimen": validated_drugs,
        "drug_profiles": clean_profiles,
        "pairwise_clashes": pairwise_clashes,
        "regimen_risk_flags": overlap_risks,
    }
    return build_json_envelope(
        source=" + ".join(sources),
        payload=payload,
        disclaimer=NON_CLINICAL_DISCLAIMER,
    )


def render_markdown(report: dict[str, Any]) -> str:
    """Render standardized Markdown audit sheet with zero U+2014 em dashes."""
    retrieved = clean_str(report.get("retrieved_utc"))
    source = clean_str(report.get("source")) or "OpenFDA + EBI ChEMBL"
    disclaimer = clean_str(report.get("disclaimer")) or NON_CLINICAL_DISCLAIMER
    regimen = [clean_str(d) for d in report.get("regimen", [])]

    header = render_md_header(
        "FDA Drug-Interaction, CYP450 & BBB Safety Audit Sheet",
        source=source,
        retrieved_utc=retrieved or None,
        metadata={"Regimen Checked": ", ".join(regimen)},
        disclaimer=disclaimer,
    )
    lines: list[str] = [
        header.rstrip(),
        "",
        "## 1. Drug Profiles & Blood-Brain-Barrier Penetration (Live FDA + EBI ChEMBL)",
        "",
        "| Drug | FDA Label Effective | Boxed Warning | CNS-MPO (BBB) | CYP / Transporter Signals Found in FDA Label |",
        "| :--- | :--- | :--- | ---: | :--- |",
    ]
    for p in report.get("drug_profiles", []):
        ch = p.get("chembl", {})
        mpo = str(ch["cns_mpo"]) if ch.get("cns_mpo") is not None else "n/a"
        cyp_parts = []
        for role in ("inducer", "inhibitor", "substrate"):
            vals = p.get("cyp_roles", {}).get(role, [])
            if vals:
                cyp_parts.append(f"{role}: {', '.join(vals)}")
        cyp_str = "; ".join(cyp_parts) if cyp_parts else "none extracted"
        eff = p.get("fda_effective_time") or (
            "not found" if not p.get("fda_found") else "listed"
        )
        bw = "YES" if p.get("has_boxed_warning") else "no"
        lines.append(
            f"| **{clean_str(p.get('query'))}** | {clean_str(eff)} | {bw} | {mpo} | {clean_str(cyp_str)} |"
        )

    lines.extend(["", "## 2. Pairwise Interaction & Enzyme Clash Flags", ""])
    clashes = report.get("pairwise_clashes", [])
    if not clashes:
        lines.append(
            "- No direct pairwise FDA label mentions or CYP/P-gp clashes automatically triggered; still verify clinically with your pharmacist."
        )
    else:
        for cl in clashes:
            lines.append(f"### {clean_str(cl['pair'])} (`{clean_str(cl['severity'])}`)")
            for f in cl.get("findings", []):
                lines.append(f"- {clean_str(f)}")
            lines.append("")

    lines.extend(
        ["## 3. Regimen-Wide Safety & Seizure-Threshold Signals (Verbatim FDA Warnings)", ""]
    )
    risk_flags = report.get("regimen_risk_flags", {})
    if not risk_flags:
        lines.append("- No target safety warning flags detected in scanned FDA label sections.")
    else:
        for rname, dlist in risk_flags.items():
            tag = " [MULTI-DRUG OVERLAP]" if len(dlist) >= 2 else ""
            lines.append(
                f"- **{clean_str(rname)}{tag}:** {', '.join(clean_str(x) for x in dlist)}"
            )

    lines.extend(["", "## 4. FDA Label Citations (`set_id`)", ""])
    any_cited = False
    for p in report.get("drug_profiles", []):
        if p.get("fda_found"):
            any_cited = True
            brands = ", ".join(clean_str(b) for b in p.get("brands", [])[:3]) or "n/a"
            rx_txt = ""
            if isinstance(p.get("rxnorm"), dict) and p["rxnorm"].get("rxcui"):
                rx_txt = f", RxCUI `{clean_str(p['rxnorm']['rxcui'])}`"
            dm_txt = ""
            if isinstance(p.get("dailymed"), dict) and p["dailymed"].get("found"):
                dm_txt = f", DailyMed SPLs={p['dailymed'].get('count', 0)}"
            lines.append(
                f"- **{clean_str(p['query'])}:** FDA OpenFDA `set_id={clean_str(p.get('fda_set_id'))}` "
                f"(effective `{clean_str(p.get('fda_effective_time'))}`, brands: {brands}{rx_txt}{dm_txt})"
            )
    if not any_cited:
        lines.append("- No FDA OpenFDA `set_id` records matched the supplied medication queries.")

    lines.append("")
    lines.append(
        render_md_footer(
            source=source,
            retrieved_utc=retrieved or None,
            disclaimer=disclaimer,
        )
    )
    rendered = "\n".join(lines) + "\n"
    return assert_no_em_dashes(rendered, context="clash-audit Markdown output")


def _add_clash_arguments(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument(
        "drugs",
        nargs="*",
        help="List of 2+ distinct generic or brand medication names",
    )
    parser.add_argument(
        "--out-md",
        default=None,
        help="Optional Markdown audit sheet output path",
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional JSON envelope output path",
    )
    parser.add_argument(
        "--use-rxnorm",
        action="store_true",
        default=False,
        help="Normalize brand/generic names via NLM RxNorm rxcui.json and related.json",
    )
    parser.add_argument(
        "--use-dailymed",
        action="store_true",
        default=False,
        help="Verify SPLs via NLM DailyMed spls.json (with SPL XML fallback)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit standardized JSON envelope to stdout instead of Markdown",
    )
    return parser


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register the `clash-audit` subcommand on the unified neuro_suite parser."""
    parser = subparsers.add_parser(
        SUBCOMMAND,
        help="Live FDA OpenFDA + EBI ChEMBL polypharmacy, CYP450, and seizure clash auditor.",
        description=(
            "Audit 2+ medications against live FDA OpenFDA labels, EBI ChEMBL CNS-MPO, "
            "and optional NLM RxNorm/DailyMed (NOT medical advice)."
        ),
    )
    return _add_clash_arguments(parser)


def _validate_output_path(raw: str | Path | None, label: str) -> Path | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        cleaned = validate_nonempty_str(raw, name=label.lstrip("-"))
        path = Path(cleaned)
    else:
        if not str(raw).strip():
            raise ValidationError(f"{label} must not be empty.")
        path = Path(raw)
    if path.exists() and path.is_dir():
        raise ValidationError(f"{label} points to an existing directory: {path}")
    return path


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 5 CLI logic and return process exit code."""
    drugs = validate_regimen_drugs(getattr(args, "drugs", []))
    out_md = _validate_output_path(getattr(args, "out_md", None), "--out-md")
    out_json = _validate_output_path(getattr(args, "out_json", None), "--out-json")

    use_rxnorm = bool(getattr(args, "use_rxnorm", False))
    use_dailymed = bool(getattr(args, "use_dailymed", False))

    sys.stderr.write(
        f"[FDA Clash Auditor] Checking {len(drugs)} medications against live FDA OpenFDA + EBI ChEMBL...\n"
    )
    sys.stderr.flush()

    report = audit_regimen(
        drugs,
        use_rxnorm=use_rxnorm,
        use_dailymed=use_dailymed,
    )
    json_text = dumps_json(report)
    md_text = render_markdown(report)

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json_text + "\n", encoding="utf-8")

    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md_text, encoding="utf-8")

    if bool(getattr(args, "json", False)):
        sys.stdout.write(json_text + "\n")
    else:
        sys.stdout.write(md_text)
    return 0


class _StandaloneParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        sys.stderr.write(strip_em_dashes(f"Argument error: {message}\n"))
        self.exit(2)


def build_standalone_parser() -> argparse.ArgumentParser:
    """Build standalone parser matching `fda_clash_auditor.py` CLI contract."""
    parser = _StandaloneParser(
        prog="fda_clash_auditor.py",
        description="Live FDA OpenFDA + EBI ChEMBL drug clash & BBB auditor (NOT medical advice).",
    )
    return _add_clash_arguments(parser)


def main(argv: Sequence[str] | None = None) -> int:
    """Standalone entry point with standardized neuro_suite exit codes (0/1/2)."""
    try:
        parser = build_standalone_parser()
        args = parser.parse_args(list(argv) if argv is not None else None)
        return run_cli(args)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code) if isinstance(code, int) else 2
    except (ValidationError, ValueError) as exc:
        sys.stderr.write(strip_em_dashes(f"Validation error: {exc}\n"))
        return 2
    except (ApiError, HttpNotFoundError, HttpRateLimitError, RuntimeError, OSError) as exc:
        sys.stderr.write(strip_em_dashes(f"Error: {exc}\n"))
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Interrupted.\n")
        return 1
    except Exception as exc:
        sys.stderr.write(strip_em_dashes(f"Unexpected error: {exc}\n"))
        return 1


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "USER_AGENT",
    "ENZYMES",
    "RISK_PATTERNS",
    "CLASS_KEYWORDS",
    "ValidationError",
    "clean_str",
    "compute_cns_mpo",
    "fetch_json",
    "validate_regimen_drugs",
    "fetch_rxnorm_info",
    "fetch_dailymed_spls",
    "fetch_fda_label",
    "fetch_chembl_bbb",
    "extract_cyp_roles",
    "find_excerpt",
    "audit_regimen",
    "render_markdown",
    "register_parser",
    "run_cli",
    "build_standalone_parser",
    "main",
]
