"""Build 1 (Gemma 0,-1): Instant State / Biomarker U.S. Brain Tumor Clinical Trial Matcher."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import textwrap
import urllib.parse
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    render_md_footer,
    strip_em_dashes,
    utc_now_iso,
)
from neuro_suite.core.http import (
    ApiError,
    HttpClient,
    HttpNotFoundError,
    HttpRateLimitError,
    get_default_client,
)
from neuro_suite.core.validation import (
    US_STATES,
    ValidationError,
    normalize_state,
    validate_int_range,
    validate_nonempty_str,
)

BUILD_ID: str = "1"
SISTER: str = "Gemma"
COORDS: tuple[int, int] = (0, -1)
SUBCOMMAND: str = "trials"

CTGOV_STUDIES_URL = "https://clinicaltrials.gov/api/v2/studies"
VALID_PHASES: tuple[str, ...] = (
    "EARLY_PHASE1",
    "PHASE1",
    "PHASE2",
    "PHASE3",
    "PHASE4",
    "NA",
)

PHASE_ALIASES: dict[str, str] = {
    "EARLY_PHASE1": "EARLY_PHASE1",
    "EARLY PHASE 1": "EARLY_PHASE1",
    "EARLYPHASE1": "EARLY_PHASE1",
    "PHASE 0": "EARLY_PHASE1",
    "PHASE0": "EARLY_PHASE1",
    "0": "EARLY_PHASE1",
    "PHASE1": "PHASE1",
    "PHASE 1": "PHASE1",
    "1": "PHASE1",
    "I": "PHASE1",
    "PHASE I": "PHASE1",
    "PHASE2": "PHASE2",
    "PHASE 2": "PHASE2",
    "2": "PHASE2",
    "II": "PHASE2",
    "PHASE II": "PHASE2",
    "PHASE3": "PHASE3",
    "PHASE 3": "PHASE3",
    "3": "PHASE3",
    "III": "PHASE3",
    "PHASE III": "PHASE3",
    "PHASE4": "PHASE4",
    "PHASE 4": "PHASE4",
    "4": "PHASE4",
    "IV": "PHASE4",
    "PHASE IV": "PHASE4",
    "NA": "NA",
    "N/A": "NA",
    "NOT APPLICABLE": "NA",
    "NOT_APPLICABLE": "NA",
}

_STATE_NAME_BY_LOWER: dict[str, str] = {
    name.lower(): name for name in US_STATES.values()
}

_US_COUNTRIES = frozenset({"united states", "usa", "us"})


def _utf8_safe_str(text: str) -> str:
    """Replace any lone UTF-16 surrogates so UTF-8 encoding and PDF rendering cannot fail."""
    return text.encode("utf-8", errors="replace").decode("utf-8")


def _clean_text(
    s: Any,
    *,
    replacement: str = " - ",
    collapse_whitespace: bool = True,
) -> str:
    """Sanitize arbitrary text via core clean_str and replace lone UTF-16 surrogates."""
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


def _normalize_loc_state(raw_state: Any) -> str:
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


def normalize_phase(raw: str | None) -> str | None:
    """Normalize and validate a ClinicalTrials.gov v2 study phase filter."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValidationError(f"phase must be a string, got {type(raw).__name__}.")
    stripped = raw.strip()
    if not stripped:
        return None
    collapsed = re.sub(r"[\s_-]+", " ", stripped).upper()
    underscore = collapsed.replace(" ", "_")
    for key in (underscore, collapsed, stripped.upper()):
        if key in PHASE_ALIASES:
            return PHASE_ALIASES[key]
    raise ValidationError(
        f"Invalid phase {raw!r}. Valid phases: {', '.join(VALID_PHASES)}."
    )


def validate_search_params(
    tumor: str,
    marker: str | None,
    state: str | None,
    phase: str | None,
    limit: int,
) -> tuple[str, str | None, str | None, str | None, int]:
    """Validate and normalize trial search parameters (raises ValidationError -> exit 2)."""
    tumor_raw = validate_nonempty_str(tumor, "tumor", max_length=200)
    tumor_clean = _clean_text(tumor_raw)
    if not tumor_clean:
        raise ValidationError("tumor must not be empty.")

    marker_clean: str | None = None
    if marker is not None:
        if not isinstance(marker, str):
            raise ValidationError(
                f"marker must be a string, got {type(marker).__name__}."
            )
        cleaned_m = _clean_text(marker)
        if cleaned_m:
            if len(cleaned_m) > 200:
                raise ValidationError("marker exceeds maximum length of 200 characters.")
            marker_clean = cleaned_m

    state_full = normalize_state(state, required=False)
    phase_norm = normalize_phase(phase)
    limit_int = validate_int_range(limit, 1, 50, "limit")
    return tumor_clean, marker_clean, state_full, phase_norm, limit_int


def _parse_study(
    study: Any,
    *,
    state_full: str | None,
    phase_norm: str | None,
) -> dict[str, Any] | None:
    """Parse one ClinicalTrials.gov v2 study payload with full null-safety."""
    st = _as_dict(study)
    ps = _as_dict(st.get("protocolSection"))
    idm = _as_dict(ps.get("identificationModule"))
    stm = _as_dict(ps.get("statusModule"))
    dsm = _as_dict(ps.get("designModule"))
    arm = _as_dict(ps.get("armsInterventionsModule"))
    clm = _as_dict(ps.get("contactsLocationsModule"))
    elm = _as_dict(ps.get("eligibilityModule"))
    spm = _as_dict(ps.get("sponsorCollaboratorsModule"))
    cdm = _as_dict(ps.get("conditionsModule"))

    nct = _clean_text(idm.get("nctId"))
    if not nct:
        return None

    raw_phases = [
        _clean_text(p).upper()
        for p in _as_list(dsm.get("phases"))
        if p is not None and _clean_text(p)
    ]
    norm_phases = [PHASE_ALIASES.get(p, p) for p in raw_phases] or ["NA"]
    if phase_norm and phase_norm not in norm_phases:
        return None

    local_sites: list[str] = []
    us_states_set: set[str] = set()
    us_total = 0

    for raw_loc in _as_list(clm.get("locations")):
        loc = _as_dict(raw_loc)
        country = _clean_text(loc.get("country")).lower()
        if country not in _US_COUNTRIES:
            continue
        us_total += 1
        loc_state_norm = _normalize_loc_state(loc.get("state"))
        if loc_state_norm:
            us_states_set.add(loc_state_norm)

        if not state_full or loc_state_norm.lower() == state_full.lower():
            fac = _clean_text(loc.get("facility"))
            city = _clean_text(loc.get("city"))
            lstatus = _clean_text(loc.get("status")).upper()
            if not lstatus or lstatus == "RECRUITING":
                loc_parts = ", ".join(p for p in (city, loc_state_norm) if p)
                if fac and loc_parts:
                    site_label = f"{fac} ({loc_parts})"
                elif fac:
                    site_label = fac
                elif loc_parts:
                    site_label = loc_parts
                else:
                    site_label = "U.S. Recruiting Site"
                local_sites.append(site_label)

    if state_full and not local_sites:
        return None

    contacts: list[str] = []
    for raw_c in _as_list(clm.get("centralContacts"))[:2]:
        c = _as_dict(raw_c)
        parts = [
            x
            for x in (
                _clean_text(c.get("name")),
                _clean_text(c.get("phone")),
                _clean_text(c.get("email")),
            )
            if x
        ]
        if parts:
            contacts.append(" | ".join(parts))

    interventions: list[str] = []
    for raw_iv in _as_list(arm.get("interventions"))[:4]:
        iv = _as_dict(raw_iv)
        iv_type = _clean_text(iv.get("type"))
        iv_name = _clean_text(iv.get("name"))
        if iv_type and iv_name:
            interventions.append(f"{iv_type}: {iv_name}")
        elif iv_name or iv_type:
            interventions.append(iv_name or iv_type)

    conditions = [
        _clean_text(c) for c in _as_list(cdm.get("conditions")) if _clean_text(c)
    ]

    elig_raw = _clean_text(elm.get("eligibilityCriteria"))
    elig_snippet = (elig_raw[:320] + "...") if len(elig_raw) > 320 else elig_raw

    enrollment_info = _as_dict(dsm.get("enrollmentInfo"))
    lead_sponsor = _as_dict(spm.get("leadSponsor"))
    comp_struct = _as_dict(stm.get("primaryCompletionDateStruct"))

    return {
        "nct_id": nct,
        "url": f"https://clinicaltrials.gov/study/{nct}",
        "title": _clean_text(idm.get("briefTitle")),
        "phases": raw_phases or ["N/A"],
        "status": _clean_text(stm.get("overallStatus")),
        "enrollment": enrollment_info.get("count"),
        "sponsor": _clean_text(lead_sponsor.get("name")),
        "conditions": conditions,
        "interventions": interventions,
        "us_site_count": us_total,
        "us_states": sorted(us_states_set),
        "matching_sites": local_sites[:5],
        "central_contacts": contacts,
        "min_age": _clean_text(elm.get("minimumAge")),
        "eligibility_excerpt": elig_snippet,
        "primary_completion": _clean_text(comp_struct.get("date")),
    }


def _text_matches_query(blob: str, query: str) -> bool:
    q_low = query.lower().strip()
    if not q_low:
        return True
    if q_low in blob:
        return True
    tokens = [tok for tok in re.split(r"[^a-z0-9]+", q_low) if len(tok) >= 2]
    return bool(tokens) and all(tok in blob for tok in tokens)


def _trial_matches_filters(
    trial: Mapping[str, Any],
    *,
    tumor_clean: str,
    marker_clean: str | None,
    state_full: str | None,
    phase_norm: str | None,
) -> bool:
    raw_phases = [
        _clean_text(p).upper() for p in _as_list(trial.get("phases")) if _clean_text(p)
    ]
    norm_phases = [PHASE_ALIASES.get(p, p) for p in raw_phases] or ["NA"]
    if phase_norm and phase_norm not in norm_phases:
        return False

    if state_full:
        state_low = state_full.lower()
        states = [
            _normalize_loc_state(s).lower()
            for s in _as_list(trial.get("us_states"))
            if _clean_text(s)
        ]
        sample_states = [
            _normalize_loc_state(s).lower()
            for s in _as_list(trial.get("us_states_sample"))
            if _clean_text(s)
        ]
        sites = [
            _clean_text(s).lower()
            for s in _as_list(trial.get("matching_sites"))
            if _clean_text(s)
        ]
        state_matched = (
            state_low in states
            or state_low in sample_states
            or any(state_low in site for site in sites)
        )
        if not state_matched:
            return False

    blob_parts: list[str] = [
        _clean_text(trial.get("title")),
        _clean_text(trial.get("sponsor")),
        _clean_text(trial.get("eligibility_excerpt")),
        _clean_text(trial.get("track")),
    ]
    for key in ("conditions", "interventions"):
        blob_parts.extend(_clean_text(x) for x in _as_list(trial.get(key)))
    blob = " ".join(p for p in blob_parts if p).lower()

    if not _text_matches_query(blob, tumor_clean):
        return False
    if marker_clean and not _text_matches_query(blob, marker_clean):
        return False
    return True


def _normalize_cached_trial(
    raw_item: Mapping[str, Any],
    *,
    track_name: str | None = None,
    state_full: str | None = None,
) -> dict[str, Any] | None:
    nct = _clean_text(raw_item.get("nct_id"))
    if not nct:
        return None
    phases = [
        PHASE_ALIASES.get(_clean_text(p).upper(), _clean_text(p).upper())
        for p in _as_list(raw_item.get("phases"))
        if _clean_text(p)
    ]
    us_states_raw = _as_list(raw_item.get("us_states")) or _as_list(
        raw_item.get("us_states_sample")
    )
    us_states = sorted(
        {_normalize_loc_state(s) for s in us_states_raw if _normalize_loc_state(s)}
    )
    matching_sites = [
        _clean_text(s)
        for s in _as_list(raw_item.get("matching_sites"))
        if _clean_text(s)
    ]
    if not matching_sites and state_full and state_full in us_states:
        matching_sites = [f"Cached U.S. trial site ({state_full})"]
    elif not matching_sites and us_states:
        matching_sites = [f"U.S. states: {', '.join(us_states[:5])}"]

    sponsor = _clean_text(raw_item.get("sponsor") or raw_item.get("lead_sponsor"))
    conditions = [
        _clean_text(c) for c in _as_list(raw_item.get("conditions")) if _clean_text(c)
    ]
    interventions = [
        _clean_text(iv) for iv in _as_list(raw_item.get("interventions")) if _clean_text(iv)
    ]
    contacts = [
        _clean_text(c)
        for c in _as_list(raw_item.get("central_contacts"))
        if _clean_text(c)
    ]
    us_site_count = raw_item.get("us_site_count")
    if us_site_count is None:
        us_site_count = len(matching_sites) if matching_sites else len(us_states)

    out: dict[str, Any] = {
        "nct_id": nct,
        "url": _clean_text(raw_item.get("url")) or f"https://clinicaltrials.gov/study/{nct}",
        "title": _clean_text(raw_item.get("title")),
        "phases": phases or ["NA"],
        "status": _clean_text(raw_item.get("status")),
        "enrollment": raw_item.get("enrollment"),
        "sponsor": sponsor,
        "conditions": conditions,
        "interventions": interventions,
        "us_site_count": us_site_count,
        "us_states": us_states,
        "matching_sites": matching_sites[:5],
        "central_contacts": contacts[:2],
        "min_age": _clean_text(raw_item.get("min_age")),
        "eligibility_excerpt": _clean_text(raw_item.get("eligibility_excerpt")),
        "primary_completion": _clean_text(raw_item.get("primary_completion")),
    }
    if track_name:
        out["track"] = _clean_text(track_name)
    return out


def _load_cache_payload(path: Path) -> Any:
    try:
        if path.is_dir():
            raise RuntimeError(f"Cache path is a directory, expected a JSON file: {path}")
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise RuntimeError(f"Unable to read cache file {path}: {exc}") from exc
    try:
        return _sanitize_surrogates(json.loads(text))
    except (json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(f"Invalid JSON in cache file {path}: {exc}") from exc


def _search_from_cache(
    cache_path: str | Path,
    *,
    tumor_clean: str,
    marker_clean: str | None,
    state_full: str | None,
    phase_norm: str | None,
    limit_int: int,
) -> tuple[list[dict[str, Any]], str]:
    path = Path(cache_path)
    data = _load_cache_payload(path)
    seen_nct: set[str] = set()
    matches: list[dict[str, Any]] = []

    if isinstance(data, Mapping) and isinstance(data.get("studies"), list):
        for st in data["studies"]:
            parsed = _parse_study(st, state_full=state_full, phase_norm=phase_norm)
            if parsed is None:
                continue
            if parsed["nct_id"] in seen_nct:
                continue
            if _trial_matches_filters(
                parsed,
                tumor_clean=tumor_clean,
                marker_clean=marker_clean,
                state_full=state_full,
                phase_norm=phase_norm,
            ):
                seen_nct.add(parsed["nct_id"])
                matches.append(parsed)
    elif isinstance(data, Mapping) and isinstance(data.get("tracks"), Mapping):
        for track_name, items in data["tracks"].items():
            for raw_item in _as_list(items):
                item = _as_dict(raw_item)
                if "error" in item and not item.get("nct_id"):
                    continue
                norm = _normalize_cached_trial(
                    item, track_name=str(track_name), state_full=state_full
                )
                if norm is None or norm["nct_id"] in seen_nct:
                    continue
                if _trial_matches_filters(
                    norm,
                    tumor_clean=tumor_clean,
                    marker_clean=marker_clean,
                    state_full=state_full,
                    phase_norm=phase_norm,
                ):
                    seen_nct.add(norm["nct_id"])
                    matches.append(norm)
    elif isinstance(data, Mapping) and isinstance(data.get("trials"), list):
        for raw_item in data["trials"]:
            norm = _normalize_cached_trial(_as_dict(raw_item), state_full=state_full)
            if norm is None or norm["nct_id"] in seen_nct:
                continue
            if _trial_matches_filters(
                norm,
                tumor_clean=tumor_clean,
                marker_clean=marker_clean,
                state_full=state_full,
                phase_norm=phase_norm,
            ):
                seen_nct.add(norm["nct_id"])
                matches.append(norm)
    elif isinstance(data, list):
        for raw_item in data:
            norm = _normalize_cached_trial(_as_dict(raw_item), state_full=state_full)
            if norm is None or norm["nct_id"] in seen_nct:
                continue
            if _trial_matches_filters(
                norm,
                tumor_clean=tumor_clean,
                marker_clean=marker_clean,
                state_full=state_full,
                phase_norm=phase_norm,
            ):
                seen_nct.add(norm["nct_id"])
                matches.append(norm)
    else:
        raise RuntimeError(
            f"Unrecognized cache JSON structure in {path}: expected 'trials', 'tracks', or 'studies'."
        )

    source = f"Local cache ({path.name}) | NIH ClinicalTrials.gov REST API v2 schema"
    return matches[:limit_int], source


def search_trials(
    tumor: str,
    marker: str | None = None,
    state: str | None = None,
    phase: str | None = None,
    limit: int = 15,
    *,
    cache_path: str | Path | None = None,
    client: HttpClient | None = None,
    max_pages: int = 10,
) -> dict[str, Any]:
    """Query recruiting U.S. clinical trials from ClinicalTrials.gov v2 or local cache."""
    tumor_clean, marker_clean, state_full, phase_norm, limit_int = (
        validate_search_params(tumor, marker, state, phase, limit)
    )

    pages_fetched = 0
    cache_used = cache_path is not None

    if cache_path is not None:
        if isinstance(cache_path, str):
            cache_path = validate_nonempty_str(cache_path, name="cache")
        elif not str(cache_path).strip():
            raise ValidationError("cache must not be empty.")
        matches, source = _search_from_cache(
            cache_path,
            tumor_clean=tumor_clean,
            marker_clean=marker_clean,
            state_full=state_full,
            phase_norm=phase_norm,
            limit_int=limit_int,
        )
    else:
        http_client = client or get_default_client()
        page_size = 50 if (state_full or phase_norm) else min(50, max(limit_int, 15))
        params: dict[str, str] = {
            "query.cond": tumor_clean,
            "filter.overallStatus": "RECRUITING",
            "query.locn": state_full if state_full else "United States",
            "pageSize": str(page_size),
            "sort": "@relevance",
        }
        if marker_clean:
            params["query.term"] = marker_clean
        if phase_norm:
            params["filter.advanced"] = f"AREA[Phase]{phase_norm}"

        matches = []
        seen_nct: set[str] = set()
        next_token: str | None = None
        capped_pages = max(1, int(max_pages))

        while pages_fetched < capped_pages and len(matches) < limit_int:
            page_params = dict(params)
            if next_token:
                page_params["pageToken"] = next_token
            url = f"{CTGOV_STUDIES_URL}?{urllib.parse.urlencode(page_params)}"
            data = http_client.fetch_json(url)
            pages_fetched += 1
            if not isinstance(data, Mapping):
                raise ApiError(
                    f"Unexpected non-object JSON response from {url}",
                    url=url,
                )

            for st in _as_list(data.get("studies")):
                parsed = _parse_study(st, state_full=state_full, phase_norm=phase_norm)
                if parsed is None or parsed["nct_id"] in seen_nct:
                    continue
                seen_nct.add(parsed["nct_id"])
                matches.append(parsed)
                if len(matches) >= limit_int:
                    break

            raw_token = data.get("nextPageToken")
            next_token = str(raw_token).strip() if raw_token else None
            if not next_token:
                break

        source = "NIH ClinicalTrials.gov REST API v2 (live query)"

    payload: dict[str, Any] = _sanitize_surrogates(
        {
            "query": {
                "tumor": tumor_clean,
                "marker": marker_clean or "ANY",
                "state": state_full or "ALL_US",
                "phase": phase_norm or "ANY",
                "limit": limit_int,
            },
            "match_count": len(matches),
            "pages_fetched": pages_fetched,
            "cache_used": cache_used,
            "trials": matches,
        }
    )
    result: dict[str, Any] = _sanitize_surrogates(
        build_json_envelope(
            source=_utf8_safe_str(source),
            payload=payload,
            retrieved_utc=utc_now_iso(),
        )
    )
    return result


def render_brief(res: Mapping[str, Any]) -> str:
    """Render clinical trial search results as clean Markdown with zero U+2014."""
    q = _as_dict(res.get("query"))
    trials = _as_list(res.get("trials"))
    retrieved = _clean_text(res.get("retrieved_utc")) or utc_now_iso()
    source = _clean_text(res.get("source")) or "NIH ClinicalTrials.gov REST API v2"
    disclaimer = _clean_text(res.get("disclaimer")) or NON_CLINICAL_DISCLAIMER
    match_count = res.get("match_count", len(trials))

    lines = [
        "# U.S. Recruiting Clinical Trial Visit Brief",
        "",
        f"**Retrieved (UTC):** {retrieved}  ",
        f"**Source:** {source}  ",
        (
            f"**Query:** Tumor=`{_clean_text(q.get('tumor'))}` | "
            f"Marker=`{_clean_text(q.get('marker')) or 'ANY'}` | "
            f"State=`{_clean_text(q.get('state')) or 'ALL_US'}` | "
            f"Phase=`{_clean_text(q.get('phase')) or 'ANY'}`  "
        ),
        f"**Matches Found:** `{match_count}` actively recruiting U.S. studies  ",
        f"**Boundary:** {disclaimer}",
        "",
    ]

    if not trials:
        lines.append(
            "No actively recruiting trials matched all filters. "
            "Try broadening `--marker`, `--phase`, or omitting `--state`."
        )
        lines.append("")
    else:
        for idx, raw_t in enumerate(trials, 1):
            t = _as_dict(raw_t)
            phases_str = ", ".join(_clean_text(p) for p in _as_list(t.get("phases"))) or "N/A"
            nct_id = _clean_text(t.get("nct_id"))
            url = _clean_text(t.get("url"))
            title = _clean_text(t.get("title"))
            sponsor = _clean_text(t.get("sponsor")) or "Unspecified"
            us_sites = t.get("us_site_count", 0)
            enrollment = t.get("enrollment")
            enrollment_str = str(enrollment) if enrollment is not None else "N/A"
            lines.append(f"## {idx}. [{nct_id}]({url}) ({phases_str}) : {title}")
            lines.append(
                f"- **Sponsor:** {sponsor} | **U.S. Sites:** {us_sites} | "
                f"**Target Enrollment:** {enrollment_str}"
            )
            interventions = [_clean_text(iv) for iv in _as_list(t.get("interventions")) if _clean_text(iv)]
            if interventions:
                lines.append(f"- **Interventions:** {'; '.join(interventions)}")
            sites = [_clean_text(s) for s in _as_list(t.get("matching_sites")) if _clean_text(s)]
            if sites:
                state_lbl = _clean_text(q.get("state")) or "ALL_US"
                lines.append(f"- **Recruiting Sites ({state_lbl}):** {'; '.join(sites[:3])}")
            contacts = [_clean_text(c) for c in _as_list(t.get("central_contacts")) if _clean_text(c)]
            if contacts:
                lines.append(f"- **Study Contact:** {contacts[0]}")
            elig = _clean_text(t.get("eligibility_excerpt"))
            if elig:
                lines.append(f"- **Eligibility Excerpt:** {elig}")
            comp_date = _clean_text(t.get("primary_completion"))
            if comp_date:
                lines.append(f"- **Primary Completion:** {comp_date}")
            lines.append("")

    lines.append(
        render_md_footer(
            source=source,
            retrieved_utc=retrieved,
            disclaimer=disclaimer,
        )
    )
    rendered = _utf8_safe_str("\n".join(lines) + "\n")
    return assert_no_em_dashes(rendered, context="trials Markdown brief")


def _atomic_write_text(path: Path, text: str) -> None:
    """Atomically write UTF-8 text via a same-directory temp file and os.replace."""
    try:
        if path.exists() and not path.is_file():
            path.write_text(text, encoding="utf-8")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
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


def render_pdf_brief(res: Mapping[str, Any], out_pdf: str | Path) -> Path:
    """Render a strictly 1-page Letter printable PDF brief without importing pyplot."""
    import matplotlib as mpl
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    if isinstance(out_pdf, str):
        out_pdf = validate_nonempty_str(out_pdf, name="out_pdf")
    pdf_path = Path(out_pdf)
    if pdf_path.exists() and pdf_path.is_dir():
        raise ValidationError(f"out_pdf points to an existing directory: {pdf_path}")

    q = _as_dict(res.get("query"))
    trials = _as_list(res.get("trials"))
    retrieved = _clean_text(res.get("retrieved_utc")) or utc_now_iso()
    source = _clean_text(res.get("source")) or "NIH ClinicalTrials.gov REST API v2"
    disclaimer = _clean_text(res.get("disclaimer")) or NON_CLINICAL_DISCLAIMER
    match_count = res.get("match_count", len(trials))

    with mpl.rc_context({"text.parse_math": False}):
        fig = Figure(figsize=(8.5, 11.0), dpi=150)
        ax = fig.add_axes((0.04, 0.03, 0.92, 0.94))
        ax.set_xlim(0.0, 1.0)
        ax.set_ylim(0.0, 1.0)
        ax.axis("off")

        def _draw_text(
            x: float,
            y: float,
            txt: str,
            *,
            fontsize: float = 8.0,
            weight: str = "normal",
            color: str = "#111827",
            va: str = "top",
        ) -> None:
            safe = assert_no_em_dashes(_clean_text(txt), context="trials PDF text")
            ax.text(
                x,
                y,
                safe,
                fontsize=fontsize,
                fontweight=weight,
                fontfamily="DejaVu Sans",
                color=color,
                va=va,
                ha="left",
                transform=ax.transAxes,
                parse_math=False,
            )

        # Header block
        _draw_text(
            0.0,
            0.99,
            "U.S. Recruiting Clinical Trial Visit Brief (Non-Clinical Research Summary)",
            fontsize=12.5,
            weight="bold",
            color="#0f172a",
        )
        _draw_text(
            0.0,
            0.958,
            f"Retrieved (UTC): {retrieved}  |  Source: {source}",
            fontsize=7.5,
            color="#334155",
        )
        query_line = (
            f"Tumor: {_clean_text(q.get('tumor'))}  |  "
            f"Marker: {_clean_text(q.get('marker')) or 'ANY'}  |  "
            f"State: {_clean_text(q.get('state')) or 'ALL_US'}  |  "
            f"Phase: {_clean_text(q.get('phase')) or 'ANY'}  |  "
            f"Matches: {match_count}"
        )
        _draw_text(0.0, 0.936, query_line, fontsize=8.2, weight="bold", color="#1e293b")

        # Prominent non-clinical boundary banner
        ax.plot([0.0, 1.0], [0.912, 0.912], color="#94a3b8", linewidth=0.8)
        boundary_lines = textwrap.wrap(
            f"BOUNDARY (NOT medical advice): {disclaimer}", width=108
        )[:2]
        y_cur = 0.904
        for bline in boundary_lines:
            _draw_text(0.0, y_cur, bline, fontsize=7.0, color="#7f1d1d")
            y_cur -= 0.016
        ax.plot([0.0, 1.0], [y_cur - 0.004, y_cur - 0.004], color="#cbd5e1", linewidth=0.8)

        y_cur -= 0.018
        footer_top = 0.085
        body_floor = footer_top + 0.022
        line_h = 0.0155
        hdr_h = 0.0175

        if not trials:
            _draw_text(
                0.0,
                y_cur,
                "No actively recruiting trials matched all filters. Try broadening --marker, --phase, or omitting --state.",
                fontsize=8.5,
                color="#334155",
            )
        else:
            shown = 0
            for idx, raw_t in enumerate(trials, 1):
                t = _as_dict(raw_t)
                phases_str = ", ".join(_clean_text(p) for p in _as_list(t.get("phases"))) or "N/A"
                nct_id = _clean_text(t.get("nct_id"))
                title = _clean_text(t.get("title"))
                sponsor = _clean_text(t.get("sponsor")) or "Unspecified"
                us_sites = t.get("us_site_count", 0)
                enrollment = t.get("enrollment")
                enrollment_str = str(enrollment) if enrollment is not None else "N/A"

                hdr_lines = textwrap.wrap(
                    f"{idx}. {nct_id} ({phases_str}) : {title}", width=96
                )[:2]
                detail_parts = [
                    f"Sponsor: {sponsor} | U.S. Sites: {us_sites} | Enrollment: {enrollment_str}"
                ]
                interventions = [
                    _clean_text(iv) for iv in _as_list(t.get("interventions")) if _clean_text(iv)
                ]
                if interventions:
                    detail_parts.append(f"Interventions: {'; '.join(interventions[:3])}")
                sites = [
                    _clean_text(s) for s in _as_list(t.get("matching_sites")) if _clean_text(s)
                ]
                if sites:
                    detail_parts.append(f"Sites: {'; '.join(sites[:2])}")
                contacts = [
                    _clean_text(c) for c in _as_list(t.get("central_contacts")) if _clean_text(c)
                ]
                if contacts:
                    detail_parts.append(f"Contact: {contacts[0]}")

                wrapped_details: list[str] = []
                for dp in detail_parts:
                    wrapped_details.extend(textwrap.wrap(dp, width=108)[:2])

                needed_h = (len(hdr_lines) * hdr_h) + (len(wrapped_details) * line_h) + 0.010
                if y_cur - needed_h < body_floor:
                    remaining = len(trials) - shown
                    if remaining > 0:
                        _draw_text(
                            0.0,
                            max(body_floor, y_cur),
                            f"... plus {remaining} additional matching trial(s) in Markdown/JSON output.",
                            fontsize=7.8,
                            weight="bold",
                            color="#1d4ed8",
                        )
                    break

                for hl in hdr_lines:
                    _draw_text(0.0, y_cur, hl, fontsize=8.3, weight="bold", color="#0f172a")
                    y_cur -= hdr_h
                for dl in wrapped_details:
                    _draw_text(0.015, y_cur, dl, fontsize=7.2, color="#334155")
                    y_cur -= line_h
                y_cur -= 0.008
                shown += 1

        # Footer block
        ax.plot([0.0, 1.0], [footer_top, footer_top], color="#94a3b8", linewidth=0.8)
        footer_lines = textwrap.wrap(f"Disclaimer: {disclaimer}", width=114)[:2]
        fy = footer_top - 0.012
        for fl in footer_lines:
            _draw_text(0.0, fy, fl, fontsize=6.8, color="#475569")
            fy -= 0.015
        _draw_text(
            0.0,
            fy,
            "Governance Flags: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            fontsize=6.8,
            weight="bold",
            color="#334155",
        )

        try:
            if pdf_path.exists() and not pdf_path.is_file():
                with PdfPages(pdf_path) as pdf:
                    pdf.savefig(fig)
                return pdf_path
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    dir=pdf_path.parent,
                    prefix=f".{pdf_path.stem}.",
                    suffix=".pdf",
                    delete=False,
                ) as handle:
                    tmp_path = Path(handle.name)
                with PdfPages(tmp_path) as pdf:
                    pdf.savefig(fig)
                os.replace(tmp_path, pdf_path)
                tmp_path = None
            finally:
                if tmp_path is not None:
                    tmp_path.unlink(missing_ok=True)
        except (OSError, UnicodeError) as exc:
            raise RuntimeError(f"Unable to write PDF file {pdf_path}: {exc}") from exc
    return pdf_path


def _add_trial_arguments(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument(
        "--tumor",
        required=True,
        help="Tumor condition (e.g., meningioma, glioma, glioblastoma)",
    )
    parser.add_argument(
        "--marker",
        default=None,
        help="Optional biomarker or therapy keyword (e.g., NF2, IDH1, SSTR2, DOTATATE)",
    )
    parser.add_argument(
        "--state",
        default=None,
        help="Optional U.S. state (2-letter code like MO, KS, MN, TX or full name)",
    )
    parser.add_argument(
        "--phase",
        default=None,
        help="Optional phase filter (EARLY_PHASE1, PHASE1, PHASE2, PHASE3, PHASE4, NA)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=12,
        help="Max studies to return (1..50, default 12)",
    )
    parser.add_argument(
        "--cache",
        default=None,
        help="Optional local JSON cache path (Build 1 JSON, clinical_trials_live.json, or studies JSON)",
    )
    parser.add_argument(
        "--out-md",
        default=None,
        help="Optional Markdown brief output path",
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional JSON envelope output path",
    )
    parser.add_argument(
        "--out-pdf",
        default=None,
        help="Optional 1-page printable PDF brief output path",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit standardized JSON envelope to stdout instead of Markdown",
    )
    return parser


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register the `trials` subcommand on the unified neuro_suite parser."""
    parser = subparsers.add_parser(
        SUBCOMMAND,
        help="Live U.S. Brain Tumor Clinical Trial & Biomarker Matcher (ClinicalTrials.gov v2).",
        description=(
            "Query actively recruiting U.S. brain tumor clinical trials by condition, "
            "biomarker, U.S. state, and phase (NOT medical advice)."
        ),
    )
    return _add_trial_arguments(parser)


def _validate_path_arg(
    raw: str | Path | None,
    label: str,
    *,
    reject_dir: bool = True,
) -> Path | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        cleaned = validate_nonempty_str(raw, name=label.lstrip("-"))
        path = Path(cleaned)
    else:
        if not str(raw).strip():
            raise ValidationError(f"{label} must not be empty.")
        path = Path(raw)
    if reject_dir and path.exists() and path.is_dir():
        raise ValidationError(f"{label} points to an existing directory: {path}")
    return path


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 1 CLI logic and return process exit code."""
    cache_path = _validate_path_arg(getattr(args, "cache", None), "--cache", reject_dir=False)
    out_md = _validate_path_arg(getattr(args, "out_md", None), "--out-md", reject_dir=True)
    out_json = _validate_path_arg(getattr(args, "out_json", None), "--out-json", reject_dir=True)
    out_pdf = _validate_path_arg(getattr(args, "out_pdf", None), "--out-pdf", reject_dir=True)

    res = search_trials(
        args.tumor,
        marker=getattr(args, "marker", None),
        state=getattr(args, "state", None),
        phase=getattr(args, "phase", None),
        limit=getattr(args, "limit", 12),
        cache_path=cache_path,
    )

    json_text = dumps_json(_sanitize_surrogates(res))
    md_text = _utf8_safe_str(render_brief(res))

    if out_json is not None:
        _atomic_write_text(out_json, json_text + "\n")

    if out_md is not None:
        _atomic_write_text(out_md, md_text)

    if out_pdf is not None:
        render_pdf_brief(res, out_pdf)

    try:
        if bool(getattr(args, "json", False)):
            sys.stdout.write(json_text + "\n")
        else:
            sys.stdout.write(md_text)
        sys.stdout.flush()
    except UnicodeError as exc:
        raise RuntimeError(f"Unable to encode output: {exc}") from exc
    return 0


class _StandaloneParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        sys.stderr.write(strip_em_dashes(f"Argument error: {message}\n"))
        self.exit(2)


def build_standalone_parser() -> argparse.ArgumentParser:
    """Build standalone parser matching `find_trials.py` CLI contract."""
    parser = _StandaloneParser(
        prog="find_trials.py",
        description="Live U.S. Brain Tumor Clinical Trial & Biomarker Matcher (NOT medical advice).",
    )
    return _add_trial_arguments(parser)


def standalone_main(argv: Sequence[str] | None = None) -> int:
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
    except UnicodeError as exc:
        sys.stderr.write(strip_em_dashes(f"Error: {exc}\n"))
        return 1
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
    "CTGOV_STUDIES_URL",
    "VALID_PHASES",
    "PHASE_ALIASES",
    "US_STATES",
    "ValidationError",
    "clean_str",
    "normalize_state",
    "normalize_phase",
    "validate_search_params",
    "search_trials",
    "render_brief",
    "render_pdf_brief",
    "register_parser",
    "run_cli",
    "build_standalone_parser",
    "standalone_main",
]
