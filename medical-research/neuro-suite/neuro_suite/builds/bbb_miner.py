"""Build 6 (Flora -2,1): FDA-Approved Drug-Repurposing & BBB Bioactivity Miner."""

from __future__ import annotations

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
import math
import re
import statistics
import sys
import time
import urllib.parse
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.cns_mpo import (
    _opt_float,
    _ramp,
    compute_cns_mpo_score,
    score_chembl_molecule,
)
from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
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
from neuro_suite.core.validation import (
    ValidationError,
    validate_float_range,
    validate_int_range,
    validate_nonempty_str,
    validate_positive_float,
)

BUILD_ID = 6
SISTER = "Flora"
COORDS = (-2, 1)
SUBCOMMAND = "bbb-miner"

USER_AGENT = "NeuroSuite-FloraBBBDrugMiner/1.0 (open-biomedical-pharmacology; non-clinical)"

# Verified Homo sapiens single-protein ChEMBL target IDs (via UniProt Swiss-Prot xrefs)
TARGETS: dict[str, dict[str, str]] = {
    "CHEMBL2695": {
        "gene": "PTK2",
        "uniprot": "Q05397",
        "pathway": "FAK1 (NF2-mutant meningioma vulnerability)",
    },
    "CHEMBL4722": {
        "gene": "AURKA",
        "uniprot": "O14965",
        "pathway": "Aurora-A (high-grade meningioma ferroptosis axis, PMID 38642502)",
    },
    "CHEMBL5971": {
        "gene": "SMO",
        "uniprot": "Q99835",
        "pathway": "Smoothened GPCR (skull-base meningioma Hedgehog driver)",
    },
    "CHEMBL279": {
        "gene": "KDR",
        "uniprot": "P35968",
        "pathway": "VEGFR2 (peritumoral cerebral edema & tumor angiogenesis)",
    },
    "CHEMBL203": {
        "gene": "EGFR",
        "uniprot": "P00533",
        "pathway": "EGFR (glioblastoma / CNS metastasis RTK driver)",
    },
    "CHEMBL4282": {
        "gene": "AKT1",
        "uniprot": "P31749",
        "pathway": "AKT1 (skull-base meningioma E17K & glioma PI3K/AKT)",
    },
    "CHEMBL4794": {
        "gene": "TRPV1",
        "uniprot": "Q8NER1",
        "pathway": "TRPV1 (meningeal / dural trigeminal pain nociceptor)",
    },
    "CHEMBL3798": {
        "gene": "CALCRL",
        "uniprot": "Q16602",
        "pathway": "CGRP receptor subunit (trigeminovascular migraine pathway)",
    },
    "CHEMBL1804": {
        "gene": "SSTR2",
        "uniprot": "P30874",
        "pathway": "Somatostatin receptor 2 (meningioma radioligand & signaling target)",
    },
}

TARGET_BY_GENE: dict[str, str] = {
    meta["gene"].upper(): tid for tid, meta in TARGETS.items()
}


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
    timeout: float = 25.0,
    *,
    client: HttpClient | None = None,
) -> Any:
    """Fetch JSON via shared neuro_suite.core.http.HttpClient."""
    active_client = client if client is not None else get_default_client()
    return active_client.fetch_json(url, timeout=timeout)


def parse_targets(raw_targets: str | None) -> dict[str, dict[str, str]]:
    """Parse and validate comma-separated gene symbols or ChEMBL target IDs."""
    if raw_targets is None:
        return {k: dict(v) for k, v in TARGETS.items()}
    if not isinstance(raw_targets, str) or not raw_targets.strip():
        raise ValidationError(
            "--targets must be a non-empty comma-separated list of panel genes "
            f"({', '.join(sorted(TARGET_BY_GENE))}) or ChEMBL target IDs (e.g., CHEMBL279)."
        )

    selected: dict[str, dict[str, str]] = {}
    segments = raw_targets.split(",")
    for seg in segments:
        tok = seg.strip().upper()
        if not tok:
            raise ValidationError(
                f"Empty target segment in --targets={raw_targets!r}."
            )
        if tok in TARGETS:
            if tok not in selected:
                selected[tok] = dict(TARGETS[tok])
        elif tok in TARGET_BY_GENE:
            tid = TARGET_BY_GENE[tok]
            if tid not in selected:
                selected[tid] = dict(TARGETS[tid])
        elif re.fullmatch(r"CHEMBL\d+", tok):
            if tok not in selected:
                selected[tok] = {
                    "gene": tok,
                    "uniprot": "",
                    "pathway": "Custom ChEMBL target",
                }
        else:
            raise ValidationError(
                f"Unknown target {seg.strip()!r}. Valid panel genes: "
                f"{', '.join(sorted(TARGET_BY_GENE))} or ChEMBL target IDs like CHEMBL279."
            )

    if not selected:
        raise ValidationError("At least one valid target must be selected.")
    return selected


def _is_transient_upstream_error(exc: ApiError) -> bool:
    """Return True for transient upstream 429/5xx or read-timeout ApiErrors."""
    if exc.status_code in {429, 500, 502, 503, 504}:
        return True
    msg = (exc.message or "").lower()
    return "timed out" in msg


def _child_retry_client(client: HttpClient, max_retries: int = 1) -> HttpClient:
    """Return a child HttpClient with capped retries, sharing opener/throttling/sleep."""
    if type(client) is not HttpClient or client.max_retries <= max_retries:
        return client
    child = HttpClient(
        user_agent=client.user_agent,
        timeout=client.timeout,
        max_retries=max_retries,
        backoff_base=client.backoff_base,
        max_backoff=client.max_backoff,
        host_intervals=client.host_intervals,
        default_interval=client.default_interval,
        opener=client._opener,
        sleep_fn=client.sleep_fn,
        clock_fn=client.clock_fn,
    )
    child._lock = client._lock
    child._last_request_ts = client._last_request_ts
    return child


def fetch_approved_bbb_drugs(
    min_mpo: float = 4.0,
    *,
    client: HttpClient | None = None,
    max_offset: int = 10000,
) -> dict[str, dict[str, Any]]:
    """Pull Phase 4 approved small-molecule drugs from EBI ChEMBL with CNS-viable MW/TPSA."""
    eff_min_mpo = validate_float_range(min_mpo, 0.0, 6.0, "min-mpo")
    active_client = client if client is not None else get_default_client()

    sys.stderr.write(
        "[Step 1] Fetching all FDA/Phase-4 small-molecule drugs (MW <= 500, TPSA <= 115) from EBI ChEMBL...\n"
    )
    sys.stderr.flush()

    approved: dict[str, dict[str, Any]] = {}
    total_scanned = 0

    def _fetch_molecule_page(
        page_offset: int,
        page_limit: int = 500,
        page_client: HttpClient | None = None,
    ) -> dict[str, Any]:
        params = urllib.parse.urlencode(
            {
                "max_phase": "4",
                "molecule_type": "Small molecule",
                "molecule_properties__full_mwt__lte": "500",
                "molecule_properties__psa__lte": "115",
                "only": (
                    "molecule_chembl_id,pref_name,oral,first_approval,"
                    "molecule_properties,atc_classifications"
                ),
                "limit": str(page_limit),
                "offset": str(page_offset),
            }
        )
        url = f"https://www.ebi.ac.uk/chembl/api/data/molecule.json?{params}"
        req_client = page_client if page_client is not None else active_client
        res = req_client.fetch_json(url, timeout=25.0)
        return dict(res) if isinstance(res, Mapping) else {}

    def _fetch_molecule_window(
        page_offset: int,
        page_limit: int = 500,
        win_client: HttpClient | None = None,
    ) -> list[dict[str, Any]]:
        req_client = win_client if win_client is not None else active_client
        try:
            return [_fetch_molecule_page(page_offset, page_limit, req_client)]
        except ApiError as exc:
            if (
                active_client.max_retries > 0
                and page_limit > 125
                and _is_transient_upstream_error(exc)
            ):
                active_client.sleep_fn(2.0)
                half = page_limit // 2
                rem = page_limit - half
                child_client = _child_retry_client(active_client, max_retries=1)
                left = _fetch_molecule_window(page_offset, half, child_client)
                left_meta = left[-1].get("page_meta") if left else None
                left_total = (
                    left_meta.get("total_count")
                    if isinstance(left_meta, Mapping)
                    else None
                )
                if isinstance(left_total, int) and (page_offset + half) >= left_total:
                    return left
                right = _fetch_molecule_window(page_offset + half, rem, child_client)
                return left + right
            raise

    def _ingest_molecules(mols: list[Any]) -> None:
        nonlocal total_scanned
        for m in mols:
            if not isinstance(m, dict):
                continue
            total_scanned += 1
            cid = clean_str(m.get("molecule_chembl_id"))
            name = clean_str(m.get("pref_name"))
            if not cid or not name:
                continue

            props = m.get("molecule_properties")
            if not isinstance(props, Mapping):
                props = {}
            mw = _opt_float(props.get("full_mwt"))
            alogp = _opt_float(props.get("alogp"))
            psa = _opt_float(props.get("psa"))
            hbd = _opt_float(props.get("hbd"))
            mpo_res = score_chembl_molecule(m)
            mpo = mpo_res["score"]
            if mpo is None or mpo < eff_min_mpo:
                continue

            approved[cid] = {
                "chembl_id": cid,
                "drug": name,
                "oral": bool(m.get("oral")),
                "first_approval": m.get("first_approval"),
                "mw": mw,
                "alogp": alogp,
                "tpsa": psa,
                "hbd": int(hbd) if hbd is not None else None,
                "cns_mpo": mpo,
                "bbb_class": mpo_res["bbb_class"],
                "atc": m.get("atc_classifications") if isinstance(m.get("atc_classifications"), list) else [],
            }

    first_pages = _fetch_molecule_window(0, 500)
    first_mols: list[Any] = []
    first_meta: Mapping[str, Any] = {}
    for pdata in first_pages:
        raw_pmols = pdata.get("molecules")
        if isinstance(raw_pmols, list) and raw_pmols:
            first_mols.extend(raw_pmols)
        raw_pmeta = pdata.get("page_meta")
        if isinstance(raw_pmeta, Mapping):
            first_meta = raw_pmeta

    if first_mols:
        _ingest_molecules(first_mols)
        total_count = first_meta.get("total_count")
        if first_meta.get("next"):
            offset = len(first_mols)
            if offset >= max_offset:
                sys.stderr.write(
                    f"  [warn] molecule pagination reached max_offset={max_offset}; stopping early.\n"
                )
                sys.stderr.flush()
            elif isinstance(total_count, int) and total_count > offset and max_offset >= 1000:
                stop_at = min(total_count, max_offset)
                rem_offsets = list(range(offset, stop_at, 500))
                ex = ThreadPoolExecutor(max_workers=min(3, len(rem_offsets)))
                try:
                    futures: list[Future[list[dict[str, Any]]]] = [
                        ex.submit(_fetch_molecule_window, off, 500)
                        for off in rem_offsets
                    ]
                    page_groups = [fut.result() for fut in futures]
                except BaseException:
                    ex.shutdown(wait=False, cancel_futures=True)
                    raise
                else:
                    ex.shutdown(wait=True)
                for pgroup in page_groups:
                    for pdata in pgroup:
                        pmols = pdata.get("molecules")
                        if isinstance(pmols, list) and pmols:
                            _ingest_molecules(pmols)
                if total_count > max_offset:
                    sys.stderr.write(
                        f"  [warn] molecule pagination reached max_offset={max_offset}; stopping early.\n"
                    )
                    sys.stderr.flush()
            else:
                while True:
                    page_group = _fetch_molecule_window(offset, 500)
                    group_mols: list[Any] = []
                    page_meta: Mapping[str, Any] = {}
                    for pdata in page_group:
                        raw_mols = pdata.get("molecules")
                        if isinstance(raw_mols, list) and raw_mols:
                            group_mols.extend(raw_mols)
                        raw_meta = pdata.get("page_meta")
                        if isinstance(raw_meta, Mapping):
                            page_meta = raw_meta
                    if not group_mols:
                        break
                    _ingest_molecules(group_mols)
                    if not page_meta.get("next"):
                        break
                    offset += len(group_mols)
                    if offset >= max_offset:
                        sys.stderr.write(
                            f"  [warn] molecule pagination reached max_offset={max_offset}; stopping early.\n"
                        )
                        sys.stderr.flush()
                        break

    sys.stderr.write(
        f"  -> Scanned {total_scanned} Phase 4 small molecules -> {len(approved)} pass Wager CNS-MPO >= {eff_min_mpo}\n"
    )
    sys.stderr.flush()
    return approved


def mine_wetlab_activities(
    approved: Mapping[str, Mapping[str, Any]],
    max_nm: float = 500.0,
    *,
    targets: Mapping[str, Mapping[str, str]] | None = None,
    client: HttpClient | None = None,
) -> list[dict[str, Any]]:
    """Query real published ChEMBL IC50 / Ki / Kd <= max_nm assays across selected human targets."""
    eff_max_nm = validate_positive_float(max_nm, "max-nm")
    active_targets: dict[str, dict[str, str]] = (
        {k: dict(v) for k, v in targets.items()}
        if targets is not None
        else {k: dict(v) for k, v in TARGETS.items()}
    )
    if not approved or not active_targets:
        return []

    active_client = client if client is not None else get_default_client()
    sys.stderr.write(
        f"[Step 2] Mining live wet-lab IC50/Ki/Kd <= {eff_max_nm:.0f} nM assays across {len(active_targets)} human target(s)...\n"
    )
    sys.stderr.flush()

    tids_csv = ",".join(active_targets.keys())
    cids = sorted(approved.keys())
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}

    batch_size = 75
    batches: list[tuple[int, list[str]]] = [
        (i, cids[i : i + batch_size]) for i in range(0, len(cids), batch_size)
    ]
    total_batches = len(batches)
    failed_batches = 0
    last_error: ApiError | None = None

    def _fetch_activity_batch(
        batch_start: int,
        batch: list[str],
        batch_client: HttpClient | None = None,
    ) -> list[tuple[str, str, dict[str, Any]]]:
        offset = 0
        out_items: list[tuple[str, str, dict[str, Any]]] = []
        req_client = batch_client if batch_client is not None else active_client
        while True:
            params = urllib.parse.urlencode(
                {
                    "target_chembl_id__in": tids_csv,
                    "molecule_chembl_id__in": ",".join(batch),
                    "standard_type__in": "IC50,Ki,Kd",
                    "standard_units": "nM",
                    "standard_value__lte": str(eff_max_nm),
                    "standard_relation__in": "=,<=,<",
                    "only": (
                        "molecule_chembl_id,target_chembl_id,standard_type,"
                        "standard_value,assay_chembl_id,document_chembl_id,document_journal"
                    ),
                    "limit": "1000",
                    "offset": str(offset),
                }
            )
            url = f"https://www.ebi.ac.uk/chembl/api/data/activity.json?{params}"
            data = req_client.fetch_json(url, timeout=25.0)
            raw_acts = data.get("activities") if isinstance(data, Mapping) else None
            activities = raw_acts if isinstance(raw_acts, list) else []
            for act in activities:
                if not isinstance(act, dict):
                    continue
                cid = act.get("molecule_chembl_id")
                tid = act.get("target_chembl_id")
                sv = act.get("standard_value")
                if (
                    not cid
                    or not tid
                    or sv is None
                    or cid not in approved
                    or tid not in active_targets
                ):
                    continue
                val = _opt_float(sv)
                if val is None or val <= 0.0 or val > eff_max_nm:
                    continue
                out_items.append(
                    (
                        str(cid),
                        str(tid),
                        {
                            "type": clean_str(act.get("standard_type", "")),
                            "value_nm": val,
                            "assay_id": clean_str(act.get("assay_chembl_id", "")),
                            "doc_id": clean_str(act.get("document_chembl_id", "")),
                            "journal": clean_str(act.get("document_journal") or ""),
                        },
                    )
                )

            raw_meta = data.get("page_meta") if isinstance(data, Mapping) else None
            page_meta = raw_meta if isinstance(raw_meta, Mapping) else {}
            if not page_meta.get("next") or not activities:
                break
            offset += len(activities)
            if offset >= 10000:
                sys.stderr.write(
                    f"  [warn] batch {batch_start} activity pagination reached offset=10000; stopping early.\n"
                )
                sys.stderr.flush()
                break
        return out_items

    def _fetch_activity_batch_resilient(
        batch_start: int,
        batch: list[str],
        batch_client: HttpClient | None = None,
    ) -> list[tuple[str, str, dict[str, Any]]]:
        req_client = batch_client if batch_client is not None else active_client
        try:
            return _fetch_activity_batch(batch_start, batch, req_client)
        except ApiError as exc:
            if (
                active_client.max_retries > 0
                and len(batch) > 19
                and _is_transient_upstream_error(exc)
            ):
                active_client.sleep_fn(2.0)
                mid = (len(batch) + 1) // 2
                child_client = _child_retry_client(active_client, max_retries=1)
                left_items: list[tuple[str, str, dict[str, Any]]] | None = None
                left_err: ApiError | None = None
                right_items: list[tuple[str, str, dict[str, Any]]] | None = None
                right_err: ApiError | None = None
                try:
                    left_items = _fetch_activity_batch_resilient(
                        batch_start, batch[:mid], child_client
                    )
                except ApiError as l_exc:
                    left_err = l_exc
                try:
                    right_items = _fetch_activity_batch_resilient(
                        batch_start + mid, batch[mid:], child_client
                    )
                except ApiError as r_exc:
                    right_err = r_exc

                if left_items is not None and right_items is not None:
                    return left_items + right_items
                if left_items is not None and right_err is not None:
                    sys.stderr.write(
                        f"  [warn] sub-batch {batch_start + mid} API error: {clean_str(str(right_err))}\n"
                    )
                    sys.stderr.flush()
                    return left_items
                if right_items is not None and left_err is not None:
                    sys.stderr.write(
                        f"  [warn] sub-batch {batch_start} API error: {clean_str(str(left_err))}\n"
                    )
                    sys.stderr.flush()
                    return right_items
                if left_err is not None:
                    raise left_err
                assert right_err is not None
                raise right_err
            raise

    if total_batches <= 2:
        for batch_start, batch in batches:
            try:
                for cid_s, tid_s, rec in _fetch_activity_batch_resilient(batch_start, batch):
                    grouped.setdefault((cid_s, tid_s), []).append(rec)
            except ApiError as exc:
                failed_batches += 1
                last_error = exc
                sys.stderr.write(
                    f"  [warn] batch {batch_start} API error: {clean_str(str(exc))}\n"
                )
                sys.stderr.flush()
    else:
        ex_act = ThreadPoolExecutor(max_workers=6)
        try:
            act_futures: list[tuple[int, Future[list[tuple[str, str, dict[str, Any]]]]]] = [
                (b_start, ex_act.submit(_fetch_activity_batch_resilient, b_start, b_cids))
                for b_start, b_cids in batches
            ]
            for b_start, fut in act_futures:
                try:
                    batch_items = fut.result()
                except ApiError as exc:
                    failed_batches += 1
                    last_error = exc
                    sys.stderr.write(
                        f"  [warn] batch {b_start} API error: {clean_str(str(exc))}\n"
                    )
                    sys.stderr.flush()
                else:
                    for cid_s, tid_s, rec in batch_items:
                        grouped.setdefault((cid_s, tid_s), []).append(rec)
        except BaseException:
            ex_act.shutdown(wait=False, cancel_futures=True)
            raise
        else:
            ex_act.shutdown(wait=True)

    if total_batches > 0 and failed_batches == total_batches and last_error is not None:
        raise last_error

    hits: list[dict[str, Any]] = []
    for (cid, tid), recs in grouped.items():
        vals = [r["value_nm"] for r in recs]
        med_nm = round(statistics.median(vals), 2)
        min_nm = round(min(vals), 2)
        drug_info = approved[cid]
        tgt_info = active_targets[tid]
        hits.append(
            {
                "drug": clean_str(drug_info["drug"]),
                "chembl_id": cid,
                "target_gene": clean_str(tgt_info["gene"]),
                "target_chembl_id": tid,
                "target_pathway": clean_str(tgt_info["pathway"]),
                "cns_mpo": drug_info["cns_mpo"],
                "mw": drug_info["mw"],
                "tpsa": drug_info["tpsa"],
                "alogp": drug_info["alogp"],
                "oral": drug_info["oral"],
                "first_approval": drug_info["first_approval"],
                "atc": drug_info["atc"],
                "median_nm": med_nm,
                "best_nm": min_nm,
                "assay_count": len(recs),
                "assay_types": sorted({r["type"] for r in recs if r["type"]}),
                "sample_assays": sorted({r["assay_id"] for r in recs if r["assay_id"]})[:4],
                "sample_docs": sorted({r["doc_id"] for r in recs if r["doc_id"]})[:3],
            }
        )

    hits.sort(
        key=lambda h: (h["median_nm"], -h["cns_mpo"], h["drug"], h["target_gene"])
    )
    sys.stderr.write(
        f"  -> Discovered {len(hits)} unique FDA-approved BBB-penetrant (drug, target) wet-lab hits!\n"
    )
    sys.stderr.flush()
    return hits


def cross_check_clinical_trials(
    hits: list[dict[str, Any]],
    top_n: int = 25,
    *,
    client: HttpClient | None = None,
) -> None:
    """Check live NIH ClinicalTrials.gov v2 for each top drug in brain tumors / glioma / meningioma."""
    eff_top_n = validate_int_range(top_n, 0, 100_000, "top-check")
    if eff_top_n == 0 or not hits:
        return

    active_client = client if client is not None else get_default_client()
    sys.stderr.write(
        f"[Step 3] Cross-checking top {min(eff_top_n, len(hits))} hits against live NIH ClinicalTrials.gov v2...\n"
    )
    sys.stderr.flush()

    checked_cache: dict[str, dict[str, Any]] = {}
    for h in hits[:eff_top_n]:
        dname = h["drug"]
        if dname not in checked_cache:
            params = urllib.parse.urlencode(
                {
                    "query.intr": dname,
                    "query.cond": "brain tumor OR glioma OR glioblastoma OR meningioma",
                    "pageSize": "5",
                }
            )
            url = f"https://clinicaltrials.gov/api/v2/studies?{params}"
            try:
                data = active_client.fetch_json(url, timeout=15.0)
                raw_studies = data.get("studies") if isinstance(data, Mapping) else None
                studies = raw_studies if isinstance(raw_studies, list) else []
                valid_ncts: list[str] = []
                recruiting = 0
                for s in studies:
                    if not isinstance(s, Mapping):
                        continue
                    ps_raw = s.get("protocolSection")
                    ps = ps_raw if isinstance(ps_raw, Mapping) else {}
                    idm_raw = ps.get("identificationModule")
                    idm = idm_raw if isinstance(idm_raw, Mapping) else {}
                    stm_raw = ps.get("statusModule")
                    stm = stm_raw if isinstance(stm_raw, Mapping) else {}
                    nct_id = clean_str(idm.get("nctId", ""))
                    if nct_id:
                        valid_ncts.append(nct_id)
                    if stm.get("overallStatus") == "RECRUITING":
                        recruiting += 1
                checked_cache[dname] = {
                    "brain_tumor_trials_found": len(valid_ncts),
                    "recruiting_count": recruiting,
                    "sample_ncts": valid_ncts[:3],
                    "repurposing_status": (
                        "VALIDATED_IN_BRAIN_TRIALS"
                        if valid_ncts
                        else "OVERLOOKED_REPURPOSING_CANDIDATE"
                    ),
                }
            except (ApiError, ValueError, KeyError, TypeError) as exc:
                checked_cache[dname] = {
                    "error": clean_str(str(exc)),
                    "repurposing_status": "CHECK_FAILED",
                }
        h["clinical_trial_check"] = dict(checked_cache[dname])


def run_bbb_miner(
    *,
    min_mpo: float = 4.0,
    max_nm: float = 500.0,
    top_check: int = 25,
    targets: str | Mapping[str, Mapping[str, str]] | None = None,
    client: HttpClient | None = None,
) -> dict[str, Any]:
    """Validate parameters, execute live ChEMBL + ClinicalTrials.gov mining, and return envelope."""
    eff_min_mpo = validate_float_range(min_mpo, 0.0, 6.0, "min-mpo")
    eff_max_nm = validate_positive_float(max_nm, "max-nm")
    eff_top_check = validate_int_range(top_check, 0, 100_000, "top-check")
    if isinstance(targets, str) or targets is None:
        eff_targets = parse_targets(targets)
    else:
        eff_targets = {k: dict(v) for k, v in targets.items()}
        if not eff_targets:
            raise ValidationError("At least one target must be provided.")

    t0 = time.perf_counter()
    approved = fetch_approved_bbb_drugs(min_mpo=eff_min_mpo, client=client)
    hits = mine_wetlab_activities(
        approved, max_nm=eff_max_nm, targets=eff_targets, client=client
    )
    cross_check_clinical_trials(hits, top_n=eff_top_check, client=client)

    payload: dict[str, Any] = {
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "min_mpo": eff_min_mpo,
        "max_nm": eff_max_nm,
        "top_check": eff_top_check,
        "approved_bbb_pool_size": len(approved),
        "targets_screened": eff_targets,
        "hit_count": len(hits),
        "hits": hits,
    }
    return build_json_envelope(
        source=(
            "EBI ChEMBL REST API (Phase 4 wet-lab IC50/Ki/Kd) + "
            "Pfizer Wager CNS-MPO + NIH ClinicalTrials.gov v2"
        ),
        payload=payload,
        disclaimer=NON_CLINICAL_DISCLAIMER,
    )


def render_markdown(out: dict[str, Any]) -> str:
    """Render standardized Markdown repurposing report with zero U+2014 em dashes."""
    retrieved = clean_str(out.get("retrieved_utc"))
    source = clean_str(out.get("source")) or (
        "EBI ChEMBL REST API + Pfizer Wager CNS-MPO + NIH ClinicalTrials.gov v2"
    )
    disclaimer = clean_str(out.get("disclaimer")) or NON_CLINICAL_DISCLAIMER
    targets_screened = out.get("targets_screened") or TARGETS

    header = render_md_header(
        "Flora Build #6: Live FDA-Approved BBB Drug-Repurposing Bioactivity Report",
        source=source,
        retrieved_utc=retrieved or None,
        metadata={
            "Filters": (
                f"FDA Phase 4 Small Molecules | Wager CNS-MPO >= {out['min_mpo']} | "
                f"Real Wet-Lab IC50/Ki/Kd <= {out['max_nm']} nM"
            ),
            "Pool Screened": (
                f"{out['approved_bbb_pool_size']} FDA-approved BBB-penetrant drugs across "
                f"{len(targets_screened)} human target(s)"
            ),
            "Verified Wet-Lab Hits": f"{out['hit_count']} unique (drug, target) nanomolar pairs",
        },
        disclaimer=disclaimer,
    )

    lines: list[str] = [
        header.rstrip(),
        "",
        "## Top Verified Phase 4 BBB-Penetrant Hits (Ranked by Median Wet-Lab Potency)",
        "",
        "| Drug | Target | Median nM (Assays) | CNS-MPO | MW / TPSA | Oral | Brain-Tumor Clinical Trial Status | ChEMBL Ref |",
        "| :--- | :--- | ---: | ---: | :--- | :--- | :--- | :--- |",
    ]
    hits = out.get("hits", [])
    if not hits:
        lines.append("| (none) | - | - | - | - | - | - | - |")
    else:
        for h in hits[:30]:
            ct = h.get("clinical_trial_check") or {}
            status = clean_str(ct.get("repurposing_status", "UNCHECKED"))
            ncts = ", ".join(clean_str(x) for x in ct.get("sample_ncts", [])[:2])
            ct_str = f"{status} ({ncts})" if ncts else status
            oral_s = "Yes" if h.get("oral") else "No"
            mw_str = f"{h['mw']:.0f}" if h.get("mw") is not None else "n/a"
            tpsa_str = f"{h['tpsa']:.1f}" if h.get("tpsa") is not None else "n/a"
            lines.append(
                f"| **{clean_str(h['drug'])}** | `{clean_str(h['target_gene'])}` | "
                f"**{h['median_nm']} nM** ({h['assay_count']}) | **{h['cns_mpo']:.2f}** | "
                f"{mw_str} / {tpsa_str} | {oral_s} | {ct_str} | `{clean_str(h['chembl_id'])}` |"
            )

    overlooked = [
        h
        for h in hits
        if (h.get("clinical_trial_check") or {}).get("repurposing_status")
        == "OVERLOOKED_REPURPOSING_CANDIDATE"
    ]
    lines.extend(
        [
            "",
            "## Highlighted Overlooked BBB-Penetrant Repurposing Candidates (`0` Brain Tumor Trials Found)",
            "",
        ]
    )
    if not overlooked:
        lines.append(
            "- No unchecked/0-trial overlooked candidates flagged in the top checked hits."
        )
    else:
        for h in overlooked[:12]:
            mw_s = f"{h['mw']:.1f}" if h.get("mw") is not None else "n/a"
            tpsa_s = f"{h['tpsa']:.1f}" if h.get("tpsa") is not None else "n/a"
            assays_s = ", ".join(clean_str(a) for a in h.get("sample_assays", [])[:2]) or "n/a"
            lines.append(
                f"- **{clean_str(h['drug'])} (`{clean_str(h['chembl_id'])}`) -> "
                f"`{clean_str(h['target_gene'])}` ({clean_str(h['target_pathway'])}):** "
                f"Median **{h['median_nm']} nM** (best `{h['best_nm']} nM` across "
                f"`{h['assay_count']}` ChEMBL assays `{assays_s}`), "
                f"Wager **CNS-MPO `{h['cns_mpo']:.2f}`** (MW `{mw_s}`, TPSA `{tpsa_s}`, "
                f"first approved `{h.get('first_approval')}`)."
            )

    lines.append("")
    lines.append(
        render_md_footer(
            source=source,
            retrieved_utc=retrieved or None,
            disclaimer=disclaimer,
        )
    )
    rendered = "\n".join(lines) + "\n"
    return assert_no_em_dashes(rendered, context="bbb-miner Markdown output")


def _add_bbb_arguments(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument(
        "--min-mpo",
        type=float,
        default=4.0,
        help="Minimum Wager CNS-MPO BBB score in [0.0, 6.0] (default 4.0)",
    )
    parser.add_argument(
        "--max-nm",
        type=float,
        default=500.0,
        help="Maximum wet-lab IC50/Ki/Kd in nM > 0 (default 500)",
    )
    parser.add_argument(
        "--top-check",
        type=int,
        default=25,
        help="Top hits to cross-check live on ClinicalTrials.gov >= 0 (default 25)",
    )
    parser.add_argument(
        "--targets",
        type=str,
        default=None,
        help=(
            "Optional comma-separated target gene symbols "
            "(PTK2,AURKA,SMO,KDR,EGFR,AKT1,TRPV1,CALCRL,SSTR2) "
            "or ChEMBL target IDs (e.g. CHEMBL279)."
        ),
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional JSON envelope output path (default: print JSON to stdout)",
    )
    parser.add_argument(
        "--out-md",
        default=None,
        help="Optional Markdown report output path",
    )
    return parser


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register the `bbb-miner` subcommand on the unified neuro_suite parser."""
    parser = subparsers.add_parser(
        SUBCOMMAND,
        help="Live EBI ChEMBL Phase 4 BBB drug-repurposing & ClinicalTrials.gov v2 miner.",
        description=(
            "Screen FDA-approved (Phase 4) small molecules with Wager CNS-MPO >= threshold "
            "against human neuro-oncology/migraine targets (NOT medical advice)."
        ),
    )
    return _add_bbb_arguments(parser)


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
    """Execute Build 6 CLI logic and return process exit code."""
    out_json = _validate_output_path(getattr(args, "out_json", None), "--out-json")
    out_md = _validate_output_path(getattr(args, "out_md", None), "--out-md")

    out = run_bbb_miner(
        min_mpo=getattr(args, "min_mpo", 4.0),
        max_nm=getattr(args, "max_nm", 500.0),
        top_check=getattr(args, "top_check", 25),
        targets=getattr(args, "targets", None),
    )
    json_text = dumps_json(out)
    md_text = render_markdown(out)

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json_text + "\n", encoding="utf-8")

    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md_text, encoding="utf-8")

    if out_json is None:
        sys.stdout.write(json_text + "\n")
    else:
        sys.stderr.write(
            f"[DONE in {out['elapsed_s']}s] Saved outputs ({out['hit_count']} hit(s)).\n"
        )
        if out_md is None:
            sys.stdout.write(md_text[:3200] + ("\n" if not md_text[:3200].endswith("\n") else ""))
    return 0


class _StandaloneParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        sys.stderr.write(strip_em_dashes(f"Argument error: {message}\n"))
        self.exit(2)


def build_standalone_parser() -> argparse.ArgumentParser:
    """Build standalone parser matching `flora_bbb_drug_miner.py` CLI contract."""
    parser = _StandaloneParser(
        prog="flora_bbb_drug_miner.py",
        description="Live EBI ChEMBL Phase 4 BBB drug-repurposing miner (NOT medical advice).",
    )
    return _add_bbb_arguments(parser)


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
    "TARGETS",
    "TARGET_BY_GENE",
    "ValidationError",
    "_ramp",
    "compute_cns_mpo",
    "fetch_json",
    "parse_targets",
    "fetch_approved_bbb_drugs",
    "mine_wetlab_activities",
    "cross_check_clinical_trials",
    "run_bbb_miner",
    "render_markdown",
    "register_parser",
    "run_cli",
    "build_standalone_parser",
    "main",
]
