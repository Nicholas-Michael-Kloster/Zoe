"""Documented public-API research harvester for Zoe University Odyssey (M2).

Fetches strictly open-access metadata records over HTTPS from five documented
public APIs (arXiv, PubMed/NCBI E-utilities, OpenAlex, Crossref, and Public
GitHub REST API), validates every record against Milestone M1 schemas and
constitutional guardrails, and seals verified snapshots under CNSA 2.0.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlsplit

from .cache import save_verified_snapshot, verify_cache
from .constants import (
    ALLOWED_API_HOSTS,
    CONTRACT_ID,
    DISALLOWED_HOST_OR_URL_TOKENS,
    FRONTIER_CLUSTERS,
    INSTITUTION_GROUPS,
    SCHEMA_VERSION,
    SOURCE_API_HOSTS,
    USER_AGENT,
    constitutional_flags_dict,
    council_roles_dict,
)
from .provenance import assert_clean_text_hygiene, normalize_for_json
from .schemas import (
    ARXIV_RE,
    DOI_RE,
    GITHUB_REPO_RE,
    PMID_RE,
    HarvestSnapshot,
    ResearchArtifactRecord,
    validate_record,
    validate_snapshot,
)

DEFAULT_TIMEOUT_S: float = 15.0
RATE_LIMITED_API_MIN_INTERVAL_S: float = 0.40
DEFAULT_MAX_RETRIES: int = 3
DEFAULT_BACKOFF_BASE_S: float = 1.0

_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
_ARXIV_VERSION_SUFFIX_RE = re.compile(r"v\d+$")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|2100)\b")


class HarvesterError(RuntimeError):
    """Raised when a public-API harvest query or response verification fails."""


class DisallowedApiHostError(ValueError):
    """Raised when a request targets an unapproved host, non-HTTPS URL, or blocked token."""


@dataclass(frozen=True)
class HarvestQuerySpec:
    """Curated, constitutional public-API query specification for a target lab."""

    record_id: str
    institution_group: str
    lab_or_center: str
    frontier_cluster: str | None
    artifact_kind: str
    source_api: str
    query_identifier: str
    target_sibling_packages: tuple[str, ...]
    engineering_domain: str
    extracted_parameters: Mapping[str, Any]
    search_query: str | None = None


def _sanitize_text(text: str) -> str:
    collapsed = " ".join(text.replace("\u2014", " - ").split())
    assert_clean_text_hygiene(collapsed, context="harvester metadata")
    return collapsed


def _utc_now_iso8601() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_api_request_url(
    url: str,
    *,
    expected_source_api: str | None = None,
) -> str:
    """Validate an outbound URL against the strict HTTPS API host allowlist."""
    if not isinstance(url, str) or not url.strip():
        raise DisallowedApiHostError("API URL must be a non-empty string")
    raw = url.strip()
    parsed = urlsplit(raw)
    if parsed.scheme.lower() != "https":
        raise DisallowedApiHostError(f"Refusing non-HTTPS URL: {raw!r}")
    if not parsed.netloc or not parsed.hostname:
        raise DisallowedApiHostError(f"URL missing valid hostname: {raw!r}")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise DisallowedApiHostError(f"URL must not contain userinfo '@': {raw!r}")

    lowered = raw.lower()
    for token in DISALLOWED_HOST_OR_URL_TOKENS:
        if token in lowered:
            raise DisallowedApiHostError(
                f"URL contains disallowed token {token!r}: {raw!r}"
            )

    host = parsed.hostname.lower()
    if host not in ALLOWED_API_HOSTS:
        raise DisallowedApiHostError(
            f"Host {host!r} is not in ALLOWED_API_HOSTS ({sorted(ALLOWED_API_HOSTS)})"
        )
    if expected_source_api is not None:
        expected_host = SOURCE_API_HOSTS.get(expected_source_api)
        if expected_host is None or host != expected_host:
            raise DisallowedApiHostError(
                f"Host {host!r} does not match expected host {expected_host!r} "
                f"for source_api {expected_source_api!r}"
            )
    return host


def _is_safe_https_landing_url(url: Any) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False
    raw = url.strip()
    parsed = urlsplit(raw)
    if parsed.scheme.lower() != "https":
        return False
    if not parsed.netloc or not parsed.hostname:
        return False
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        return False
    lowered = raw.lower()
    return not any(tok in lowered for tok in DISALLOWED_HOST_OR_URL_TOKENS)


class _StrictApiRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Ensure any HTTP redirect stays strictly on HTTPS and an approved API host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_api_request_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PublicApiHttpClient:
    """Rate-limited, retrying HTTPS client enforcing the API host allowlist."""

    def __init__(
        self,
        *,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        min_spacing_s: float = RATE_LIMITED_API_MIN_INTERVAL_S,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_base_s: float = DEFAULT_BACKOFF_BASE_S,
        sleep_fn: Callable[[float], None] = time.sleep,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.timeout_s = float(timeout_s)
        self.min_spacing_s = max(0.35, float(min_spacing_s))
        self.max_retries = max(0, int(max_retries))
        self.backoff_base_s = max(0.0, float(backoff_base_s))
        self._sleep = sleep_fn
        self._monotonic = monotonic_fn
        self._last_request_by_host: dict[str, float] = {}
        self._rate_limited_hosts = frozenset(
            {
                SOURCE_API_HOSTS["arxiv"],
                SOURCE_API_HOSTS["pubmed"],
                SOURCE_API_HOSTS["crossref"],
            }
        )
        self._opener = urllib.request.build_opener(_StrictApiRedirectHandler())

    def _respect_rate_limit(self, host: str) -> None:
        if host not in self._rate_limited_hosts:
            return
        last_ts = self._last_request_by_host.get(host)
        if last_ts is not None:
            elapsed = self._monotonic() - last_ts
            remaining = self.min_spacing_s - elapsed
            if remaining > 0:
                self._sleep(remaining)

    def get_bytes(
        self,
        url: str,
        *,
        expected_source_api: str | None = None,
        accept: str = "application/json, application/atom+xml, application/xml;q=0.9",
    ) -> tuple[int, bytes, str]:
        """Perform an allowlisted HTTPS GET with backoff on 429/503."""
        host = validate_api_request_url(url, expected_source_api=expected_source_api)
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": accept,
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._respect_rate_limit(host)
            req = urllib.request.Request(url, headers=headers, method="GET")
            try:
                self._last_request_by_host[host] = self._monotonic()
                with self._opener.open(req, timeout=self.timeout_s) as resp:
                    status = int(getattr(resp, "status", 200))
                    body = resp.read()
                    fetched_at = _utc_now_iso8601()
                if status != 200:
                    raise HarvesterError(f"Expected HTTP 200 from {url}, got {status}")
                return status, body, fetched_at
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code in (429, 503) and attempt < self.max_retries:
                    delay = self.backoff_base_s * (2**attempt)
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    if retry_after and retry_after.isdigit():
                        delay = min(max(delay, float(retry_after)), 30.0)
                    self._sleep(delay)
                    continue
                raise HarvesterError(
                    f"HTTP {exc.code} from {url}: {exc.reason}"
                ) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep(self.backoff_base_s * (2**attempt))
                    continue
                raise HarvesterError(f"Network error querying {url}: {exc}") from exc

        raise HarvesterError(f"Exhausted retries for {url}: {last_error}")

    def get_json(
        self,
        url: str,
        *,
        expected_source_api: str | None = None,
    ) -> tuple[int, dict[str, Any], str]:
        status, raw, fetched_at = self.get_bytes(
            url,
            expected_source_api=expected_source_api,
            accept="application/json",
        )
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise HarvesterError(f"Invalid JSON from {url}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise HarvesterError(f"Expected JSON object from {url}")
        return status, parsed, fetched_at

    def get_text(
        self,
        url: str,
        *,
        expected_source_api: str | None = None,
        accept: str = "application/atom+xml, application/xml, text/xml",
    ) -> tuple[int, str, str]:
        status, raw, fetched_at = self.get_bytes(
            url,
            expected_source_api=expected_source_api,
            accept=accept,
        )
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HarvesterError(f"Non-UTF8 response from {url}: {exc}") from exc
        return status, text, fetched_at


def _normalize_arxiv_id(raw_id: str) -> str:
    candidate = raw_id.strip().rsplit("/", 1)[-1]
    base = _ARXIV_VERSION_SUFFIX_RE.sub("", candidate)
    if not ARXIV_RE.fullmatch(base):
        raise HarvesterError(f"Invalid arXiv identifier parsed: {raw_id!r}")
    return base


def _normalize_openalex_license(raw_license: Any) -> str:
    if not isinstance(raw_license, str) or not raw_license.strip():
        return "OpenAlex-OA"
    low = raw_license.strip().lower()
    mapping = {
        "cc-by": "CC-BY-4.0",
        "cc-by-4.0": "CC-BY-4.0",
        "cc-by-nc": "CC-BY-NC-4.0",
        "cc-by-sa": "CC-BY-SA-4.0",
        "cc0": "CC0-1.0",
        "public-domain": "Public-Domain",
    }
    if low in mapping:
        return mapping[low]
    cleaned = _sanitize_text(raw_license)
    if any(tok in cleaned.lower() for tok in DISALLOWED_HOST_OR_URL_TOKENS):
        return "OpenAlex-OA"
    return cleaned


def _normalize_openalex_url(work: Mapping[str, Any], doi_val: str | None) -> str:
    """Select an HTTPS OA landing URL, falling back to doi.org or openalex.org if http/empty."""
    oa_info = work.get("open_access")
    oa_url = oa_info.get("oa_url") if isinstance(oa_info, Mapping) else None
    if _is_safe_https_landing_url(oa_url):
        return str(oa_url).strip()

    primary_loc = work.get("primary_location")
    if isinstance(primary_loc, Mapping):
        landing = primary_loc.get("landing_page_url")
        if _is_safe_https_landing_url(landing):
            return str(landing).strip()

    if doi_val and DOI_RE.fullmatch(doi_val):
        return f"https://doi.org/{doi_val}"

    oa_id_raw = str(work.get("id") or "").strip()
    if oa_id_raw.startswith("http://openalex.org/"):
        oa_id_raw = "https://" + oa_id_raw[len("http://") :]
    if _is_safe_https_landing_url(oa_id_raw):
        return oa_id_raw

    raise HarvesterError("OpenAlex record lacks any safe HTTPS landing URL")


def _extract_crossref_open_license(message: Mapping[str, Any]) -> str:
    licenses = message.get("license")
    if not isinstance(licenses, list) or not licenses:
        raise HarvesterError("Crossref record has no license metadata; refusing non-OA work")

    for entry in licenses:
        if not isinstance(entry, Mapping):
            continue
        url = str(entry.get("URL") or "").strip()
        low = url.lower()
        if "creativecommons.org/licenses/by/" in low:
            if "4.0" in low:
                return "CC-BY-4.0"
            if "3.0" in low:
                return "CC-BY-3.0"
            return "CC-BY"
        if "creativecommons.org/licenses/by-sa/" in low:
            if "4.0" in low:
                return "CC-BY-SA-4.0"
            if "3.0" in low:
                return "CC-BY-SA-3.0"
            return "CC-BY-SA"
        if "creativecommons.org/licenses/by-nc/" in low:
            if "4.0" in low:
                return "CC-BY-NC-4.0"
            if "3.0" in low:
                return "CC-BY-NC-3.0"
            return "CC-BY-NC"
        if "creativecommons.org/publicdomain/zero/" in low:
            return "CC0-1.0"
        if "opensource.org/licenses/" in low or "spdx.org/licenses/" in low:
            return url.rstrip("/").rsplit("/", 1)[-1].upper()

    raise HarvesterError("Crossref record lacks a recognized open-access license")


def _extract_year(value: Any, *, fallback: int = 2024) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and 1950 <= value <= 2100:
        return value
    if isinstance(value, str):
        m = _YEAR_RE.search(value)
        if m:
            yr = int(m.group(1))
            if 1950 <= yr <= 2100:
                return yr
    return fallback


def fetch_arxiv_record(
    spec: HarvestQuerySpec,
    client: PublicApiHttpClient,
) -> ResearchArtifactRecord:
    """Fetch and validate an arXiv Atom XML metadata record."""
    if spec.search_query:
        query_url = (
            "https://export.arxiv.org/api/query"
            f"?search_query={urllib.parse.quote(spec.search_query)}&start=0&max_results=1"
        )
    else:
        arxiv_q = _normalize_arxiv_id(spec.query_identifier)
        query_url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv_q)}"

    status, xml_text, fetched_at = client.get_text(
        query_url,
        expected_source_api="arxiv",
    )
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise HarvesterError(f"Malformed arXiv Atom XML from {query_url}: {exc}") from exc

    entry = root.find("atom:entry", _ATOM_NS)
    if entry is None:
        raise HarvesterError(f"No arXiv <entry> returned for {spec.record_id}")

    raw_id = entry.findtext("atom:id", "", _ATOM_NS)
    arxiv_id = _normalize_arxiv_id(raw_id)
    title = _sanitize_text(entry.findtext("atom:title", "", _ATOM_NS))
    if not title:
        raise HarvesterError(f"Empty arXiv title for {spec.record_id}")

    authors: list[str] = []
    for author_el in entry.findall("atom:author", _ATOM_NS):
        name = _sanitize_text(author_el.findtext("atom:name", "", _ATOM_NS))
        if name:
            authors.append(name)
    if not authors:
        authors = [spec.lab_or_center]

    published = entry.findtext("atom:published", "", _ATOM_NS)
    year = _extract_year(published)

    doi_raw = entry.findtext("arxiv:doi", "", _ATOM_NS).strip().lower()
    doi_val = doi_raw if doi_raw and DOI_RE.fullmatch(doi_raw) else None

    params = dict(normalize_for_json(dict(spec.extracted_parameters)))
    primary_cat_el = entry.find("arxiv:primary_category", _ATOM_NS)
    primary_cat = (
        _sanitize_text(str(primary_cat_el.attrib.get("term")))
        if primary_cat_el is not None and primary_cat_el.attrib.get("term")
        else None
    )
    if primary_cat:
        params["primary_category"] = primary_cat
    categories: list[str] = []
    for cat_el in entry.findall("atom:category", _ATOM_NS):
        term = cat_el.attrib.get("term")
        if term:
            cleaned_term = _sanitize_text(str(term))
            if cleaned_term not in categories:
                categories.append(cleaned_term)
    if categories:
        params["categories"] = categories[:6]
    comment_raw = entry.findtext("arxiv:comment", "", _ATOM_NS)
    if comment_raw and comment_raw.strip():
        params["comment"] = _sanitize_text(comment_raw)[:180]

    rec = ResearchArtifactRecord(
        record_id=spec.record_id,
        institution_group=spec.institution_group,
        lab_or_center=spec.lab_or_center,
        frontier_cluster=spec.frontier_cluster,
        artifact_kind=spec.artifact_kind,
        title=title,
        authors_or_org=tuple(authors[:8]),
        year=year,
        source_api="arxiv",
        query_url=query_url,
        fetched_at_utc=fetched_at,
        http_status=status,
        identifier_type="arxiv_id",
        identifier_value=arxiv_id,
        doi=doi_val,
        arxiv_id=arxiv_id,
        pmid=None,
        url=f"https://arxiv.org/abs/{arxiv_id}",
        is_open_access=True,
        license_id="arXiv-OA",
        metadata_only=True,
        target_sibling_packages=spec.target_sibling_packages,
        engineering_domain=spec.engineering_domain,
        extracted_parameters=params,
    )
    return validate_record(rec)


def fetch_pubmed_record(
    spec: HarvestQuerySpec,
    client: PublicApiHttpClient,
) -> ResearchArtifactRecord:
    """Fetch and verify an OA-indexed PubMed record via esearch + esummary."""
    if spec.search_query:
        term = f"({spec.search_query}) AND pubmed pmc[sb]"
    else:
        pmid_clean = spec.query_identifier.strip()
        if not PMID_RE.fullmatch(pmid_clean):
            raise HarvesterError(f"Invalid PubMed PMID in spec: {pmid_clean!r}")
        term = f"{pmid_clean}[uid] AND pubmed pmc[sb]"

    esearch_url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=pubmed&term={urllib.parse.quote(term)}&retmode=json&retmax=1"
    )
    _, search_data, _ = client.get_json(esearch_url, expected_source_api="pubmed")
    id_list = search_data.get("esearchresult", {}).get("idlist", [])
    if not isinstance(id_list, list) or not id_list:
        raise HarvesterError(
            f"PubMed esearch confirmed zero OA (pubmed pmc[sb]) hits for {spec.record_id}"
        )
    pmid = str(id_list[0]).strip()
    if not PMID_RE.fullmatch(pmid):
        raise HarvesterError(f"Invalid PMID returned by esearch: {pmid!r}")

    esummary_url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        f"?db=pubmed&id={urllib.parse.quote(pmid)}&retmode=json"
    )
    status, sum_data, fetched_at = client.get_json(
        esummary_url,
        expected_source_api="pubmed",
    )
    rec_json = (sum_data.get("result") or {}).get(pmid)
    if not isinstance(rec_json, Mapping):
        raise HarvesterError(f"PubMed esummary missing result for PMID {pmid}")

    article_ids = rec_json.get("articleids") or []
    pmc_id: str | None = None
    doi_val: str | None = None
    if isinstance(article_ids, list):
        for aid in article_ids:
            if not isinstance(aid, Mapping):
                continue
            idtype = str(aid.get("idtype", "")).lower()
            val = str(aid.get("value", "")).strip()
            if idtype == "pmc" and val.upper().startswith("PMC"):
                pmc_id = val.upper()
            elif idtype == "doi" and DOI_RE.fullmatch(val.lower()):
                doi_val = val.lower()

    if pmc_id is None:
        raise HarvesterError(
            f"PubMed PMID {pmid} missing PMC OA identifier in esummary"
        )

    title = _sanitize_text(str(rec_json.get("title") or "").rstrip("."))
    if not title:
        raise HarvesterError(f"Empty PubMed title for PMID {pmid}")

    authors: list[str] = []
    for a in rec_json.get("authors") or []:
        if isinstance(a, Mapping) and a.get("name"):
            authors.append(_sanitize_text(str(a["name"])))
    if not authors:
        authors = [spec.lab_or_center]

    year = _extract_year(rec_json.get("pubdate"))

    params = dict(normalize_for_json(dict(spec.extracted_parameters)))
    params["pmcid"] = pmc_id
    if rec_json.get("source"):
        params["journal_or_venue"] = _sanitize_text(str(rec_json["source"]))
    pubtypes = [
        _sanitize_text(str(pt))
        for pt in (rec_json.get("pubtype") or [])
        if isinstance(pt, str) and pt.strip()
    ]
    if pubtypes:
        params["pubtype"] = pubtypes[:3]
    if isinstance(rec_json.get("pmcrefcount"), int) and not isinstance(rec_json.get("pmcrefcount"), bool):
        params["pmc_ref_count"] = int(rec_json["pmcrefcount"])

    rec = ResearchArtifactRecord(
        record_id=spec.record_id,
        institution_group=spec.institution_group,
        lab_or_center=spec.lab_or_center,
        frontier_cluster=spec.frontier_cluster,
        artifact_kind=spec.artifact_kind,
        title=title,
        authors_or_org=tuple(authors[:8]),
        year=year,
        source_api="pubmed",
        query_url=esummary_url,
        fetched_at_utc=fetched_at,
        http_status=status,
        identifier_type="pmid",
        identifier_value=pmid,
        doi=doi_val,
        arxiv_id=None,
        pmid=pmid,
        url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        is_open_access=True,
        license_id="PubMed-OA-Index",
        metadata_only=True,
        target_sibling_packages=spec.target_sibling_packages,
        engineering_domain=spec.engineering_domain,
        extracted_parameters=params,
    )
    return validate_record(rec)


def fetch_openalex_record(
    spec: HarvestQuerySpec,
    client: PublicApiHttpClient,
) -> ResearchArtifactRecord:
    """Fetch and verify an OpenAlex OA work with HTTPS canonical URL normalization."""
    if spec.search_query:
        query_url = (
            "https://api.openalex.org/works"
            f"?search={urllib.parse.quote(spec.search_query)}"
            "&filter=is_oa:true,has_doi:true&per-page=1"
        )
    else:
        doi_clean = spec.query_identifier.strip().lower()
        if not DOI_RE.fullmatch(doi_clean):
            raise HarvesterError(f"Invalid DOI in OpenAlex spec: {doi_clean!r}")
        query_url = (
            "https://api.openalex.org/works"
            f"?filter=is_oa:true,doi:{urllib.parse.quote(doi_clean, safe='/')}"
        )

    status, payload, fetched_at = client.get_json(
        query_url,
        expected_source_api="openalex",
    )
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise HarvesterError(f"No OpenAlex OA works returned for {spec.record_id}")

    work = results[0]
    if not isinstance(work, Mapping):
        raise HarvesterError(f"Invalid OpenAlex work object for {spec.record_id}")

    oa_meta = work.get("open_access")
    if not isinstance(oa_meta, Mapping) or oa_meta.get("is_oa") is not True:
        raise HarvesterError(
            f"OpenAlex record {spec.record_id} does not confirm open_access.is_oa=True"
        )

    doi_raw = str(work.get("doi") or "").strip().lower()
    if doi_raw.startswith("https://doi.org/"):
        doi_val = doi_raw[len("https://doi.org/") :]
    elif doi_raw.startswith("http://doi.org/"):
        doi_val = doi_raw[len("http://doi.org/") :]
    else:
        doi_val = doi_raw

    if not DOI_RE.fullmatch(doi_val):
        raise HarvesterError(f"OpenAlex work missing valid DOI: {doi_raw!r}")

    landing_url = _normalize_openalex_url(work, doi_val)
    title = _sanitize_text(str(work.get("title") or ""))
    if not title:
        raise HarvesterError(f"Empty OpenAlex title for {spec.record_id}")

    authors: list[str] = []
    for auth in work.get("authorships") or []:
        if not isinstance(auth, Mapping):
            continue
        author_obj = auth.get("author")
        if isinstance(author_obj, Mapping) and author_obj.get("display_name"):
            authors.append(_sanitize_text(str(author_obj["display_name"])))
    if not authors:
        authors = [spec.lab_or_center]

    year = _extract_year(work.get("publication_year"))

    best_oa = work.get("best_oa_location")
    primary_loc = work.get("primary_location")
    raw_lic = None
    if isinstance(best_oa, Mapping) and best_oa.get("license"):
        raw_lic = best_oa.get("license")
    elif isinstance(primary_loc, Mapping) and primary_loc.get("license"):
        raw_lic = primary_loc.get("license")
    license_id = _normalize_openalex_license(raw_lic)

    ids_map = work.get("ids") if isinstance(work.get("ids"), Mapping) else {}
    pmid_raw = str(ids_map.get("pmid") or "").strip().rstrip("/").rsplit("/", 1)[-1]
    pmid_val = pmid_raw if PMID_RE.fullmatch(pmid_raw) else None

    oa_short_id = str(work.get("id") or "").strip().rsplit("/", 1)[-1]
    params = dict(normalize_for_json(dict(spec.extracted_parameters)))
    if oa_short_id:
        params["openalex_id"] = oa_short_id
    if oa_meta.get("oa_status"):
        params["oa_status"] = _sanitize_text(str(oa_meta["oa_status"]))
    if isinstance(work.get("cited_by_count"), int) and not isinstance(work.get("cited_by_count"), bool):
        params["cited_by_count"] = int(work["cited_by_count"])
    if isinstance(work.get("referenced_works_count"), int) and not isinstance(work.get("referenced_works_count"), bool):
        params["referenced_works_count"] = int(work["referenced_works_count"])
    venue_src = primary_loc.get("source") if isinstance(primary_loc, Mapping) else None
    if isinstance(venue_src, Mapping) and venue_src.get("display_name"):
        params["journal_or_venue"] = _sanitize_text(str(venue_src["display_name"]))
    topics = [
        _sanitize_text(str(t["display_name"]))
        for t in (work.get("topics") or [])[:4]
        if isinstance(t, Mapping) and t.get("display_name")
    ]
    if topics:
        params["topics"] = topics

    rec = ResearchArtifactRecord(
        record_id=spec.record_id,
        institution_group=spec.institution_group,
        lab_or_center=spec.lab_or_center,
        frontier_cluster=spec.frontier_cluster,
        artifact_kind=spec.artifact_kind,
        title=title,
        authors_or_org=tuple(authors[:8]),
        year=year,
        source_api="openalex",
        query_url=query_url,
        fetched_at_utc=fetched_at,
        http_status=status,
        identifier_type="doi",
        identifier_value=doi_val,
        doi=doi_val,
        arxiv_id=None,
        pmid=pmid_val,
        url=landing_url,
        is_open_access=True,
        license_id=license_id,
        metadata_only=True,
        target_sibling_packages=spec.target_sibling_packages,
        engineering_domain=spec.engineering_domain,
        extracted_parameters=params,
    )
    return validate_record(rec)


def fetch_crossref_record(
    spec: HarvestQuerySpec,
    client: PublicApiHttpClient,
) -> ResearchArtifactRecord:
    """Fetch and verify an open-licensed Crossref metadata record."""
    doi_clean = spec.query_identifier.strip().lower()
    if not DOI_RE.fullmatch(doi_clean):
        raise HarvesterError(f"Invalid DOI in Crossref spec: {doi_clean!r}")

    query_url = f"https://api.crossref.org/works/{urllib.parse.quote(doi_clean, safe='/')}"
    status, payload, fetched_at = client.get_json(
        query_url,
        expected_source_api="crossref",
    )
    message = payload.get("message")
    if not isinstance(message, Mapping):
        raise HarvesterError(f"Crossref response missing 'message' for {doi_clean}")

    license_id = _extract_crossref_open_license(message)
    returned_doi = str(message.get("DOI") or doi_clean).strip().lower()
    if not DOI_RE.fullmatch(returned_doi):
        raise HarvesterError(f"Invalid DOI returned by Crossref: {returned_doi!r}")

    titles = message.get("title") or []
    raw_title = titles[0] if isinstance(titles, list) and titles else ""
    title = _sanitize_text(str(raw_title))
    if not title:
        raise HarvesterError(f"Empty Crossref title for {returned_doi}")

    authors: list[str] = []
    for a in message.get("author") or []:
        if not isinstance(a, Mapping):
            continue
        if a.get("name"):
            authors.append(_sanitize_text(str(a["name"])))
        else:
            full = " ".join(
                part for part in (str(a.get("given") or ""), str(a.get("family") or "")) if part
            )
            if full.strip():
                authors.append(_sanitize_text(full))
    if not authors:
        authors = [spec.lab_or_center]

    year = 2024
    for date_key in ("published-print", "published-online", "issued", "created"):
        date_obj = message.get(date_key)
        if isinstance(date_obj, Mapping):
            parts = date_obj.get("date-parts")
            if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
                year = _extract_year(parts[0][0])
                break

    params = dict(normalize_for_json(dict(spec.extracted_parameters)))
    if message.get("publisher"):
        params["publisher"] = _sanitize_text(str(message["publisher"]))
    container_titles = message.get("container-title") or []
    if isinstance(container_titles, list) and container_titles and str(container_titles[0]).strip():
        params["journal_or_venue"] = _sanitize_text(str(container_titles[0]))
    if isinstance(message.get("is-referenced-by-count"), int) and not isinstance(message.get("is-referenced-by-count"), bool):
        params["cited_by_count"] = int(message["is-referenced-by-count"])
    if isinstance(message.get("reference-count"), int) and not isinstance(message.get("reference-count"), bool):
        params["reference_count"] = int(message["reference-count"])

    rec = ResearchArtifactRecord(
        record_id=spec.record_id,
        institution_group=spec.institution_group,
        lab_or_center=spec.lab_or_center,
        frontier_cluster=spec.frontier_cluster,
        artifact_kind=spec.artifact_kind,
        title=title,
        authors_or_org=tuple(authors[:8]),
        year=year,
        source_api="crossref",
        query_url=query_url,
        fetched_at_utc=fetched_at,
        http_status=status,
        identifier_type="doi",
        identifier_value=returned_doi,
        doi=returned_doi,
        arxiv_id=None,
        pmid=None,
        url=f"https://doi.org/{returned_doi}",
        is_open_access=True,
        license_id=license_id,
        metadata_only=True,
        target_sibling_packages=spec.target_sibling_packages,
        engineering_domain=spec.engineering_domain,
        extracted_parameters=params,
    )
    return validate_record(rec)


def fetch_github_record(
    spec: HarvestQuerySpec,
    client: PublicApiHttpClient,
) -> ResearchArtifactRecord:
    """Fetch and verify a public, open-licensed GitHub repository via REST API."""
    repo_slug = spec.query_identifier.strip()
    if not GITHUB_REPO_RE.fullmatch(repo_slug):
        raise HarvesterError(f"Invalid GitHub repo slug in spec: {repo_slug!r}")

    query_url = f"https://api.github.com/repos/{repo_slug}"
    status, data, fetched_at = client.get_json(
        query_url,
        expected_source_api="github",
    )

    if data.get("private") is not False:
        raise HarvesterError(f"Refusing non-public GitHub repo: {repo_slug}")

    lic_obj = data.get("license")
    spdx = (
        str(lic_obj.get("spdx_id") or "").strip()
        if isinstance(lic_obj, Mapping)
        else ""
    )
    if not spdx or spdx.upper() in {"NOASSERTION", "NONE"}:
        raise HarvesterError(
            f"GitHub repo {repo_slug} lacks an explicit open SPDX license (got {spdx!r})"
        )

    full_name = str(data.get("full_name") or repo_slug).strip()
    if not GITHUB_REPO_RE.fullmatch(full_name):
        raise HarvesterError(f"Invalid GitHub full_name returned: {full_name!r}")

    desc = _sanitize_text(str(data.get("description") or full_name))
    title = _sanitize_text(f"{full_name}: {desc}")

    owner_obj = data.get("owner")
    owner_login = (
        _sanitize_text(str(owner_obj.get("login")))
        if isinstance(owner_obj, Mapping) and owner_obj.get("login")
        else full_name.split("/")[0]
    )

    year = _extract_year(data.get("pushed_at") or data.get("updated_at") or data.get("created_at"))

    params = dict(normalize_for_json(dict(spec.extracted_parameters)))
    if isinstance(data.get("stargazers_count"), int) and not isinstance(data.get("stargazers_count"), bool):
        params["github_stars"] = data["stargazers_count"]
    if isinstance(data.get("forks_count"), int) and not isinstance(data.get("forks_count"), bool):
        params["forks_count"] = data["forks_count"]
    if data.get("default_branch"):
        params["default_branch"] = _sanitize_text(str(data["default_branch"]))
    if isinstance(data.get("language"), str) and data["language"].strip():
        params["language"] = _sanitize_text(data["language"])
    gh_topics = [
        _sanitize_text(str(t))
        for t in (data.get("topics") or [])[:6]
        if isinstance(t, str) and t.strip()
    ]
    if gh_topics:
        params["topics"] = gh_topics

    rec = ResearchArtifactRecord(
        record_id=spec.record_id,
        institution_group=spec.institution_group,
        lab_or_center=spec.lab_or_center,
        frontier_cluster=spec.frontier_cluster,
        artifact_kind=spec.artifact_kind,
        title=title,
        authors_or_org=(owner_login,),
        year=year,
        source_api="github",
        query_url=query_url,
        fetched_at_utc=fetched_at,
        http_status=status,
        identifier_type="github_repo",
        identifier_value=full_name,
        doi=None,
        arxiv_id=None,
        pmid=None,
        url=f"https://github.com/{full_name}",
        is_open_access=True,
        license_id=spdx,
        metadata_only=True,
        target_sibling_packages=spec.target_sibling_packages,
        engineering_domain=spec.engineering_domain,
        extracted_parameters=params,
    )
    return validate_record(rec)


CURATED_QUERY_CATALOG: tuple[HarvestQuerySpec, ...] = (
    # --- MIT (5 records: CSAIL, Self-Assembly Lab, Han Lab, Media Lab) ---
    HarvestQuerySpec(
        record_id="mit_csail_softzoo_arxiv",
        institution_group="mit",
        lab_or_center="MIT CSAIL",
        frontier_cluster=None,
        artifact_kind="framework",
        source_api="arxiv",
        query_identifier="2303.09555",
        target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
        engineering_domain="4d_auxetic_morphogenesis",
        extracted_parameters={
            "domain_focus": "differentiable soft-body locomotion and morphology co-design",
        },
    ),
    HarvestQuerySpec(
        record_id="mit_han_lab_efficientvit_github",
        institution_group="mit",
        lab_or_center="MIT Han Lab / MIT CSAIL",
        frontier_cluster=None,
        artifact_kind="framework",
        source_api="github",
        query_identifier="mit-han-lab/efficientvit",
        target_sibling_packages=("components/zoe-guided-vision",),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "multi-scale linear attention for high-resolution vision",
        },
    ),
    HarvestQuerySpec(
        record_id="mit_medialab_wearable_motion_pubmed",
        institution_group="mit",
        lab_or_center="MIT Media Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="31438549",
        target_sibling_packages=("zoe-body-studio", "zoe-atelier-cgi"),
        engineering_domain="musculoskeletal_opensim",
        extracted_parameters={
            "domain_focus": "wireless wearable inertial motion sensing for biomechanics",
        },
    ),
    HarvestQuerySpec(
        record_id="mit_self_assembly_4d_origami_openalex",
        institution_group="mit",
        lab_or_center="MIT Self-Assembly Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="openalex",
        query_identifier="10.1088/0964-1726/23/9/094007",
        target_sibling_packages=("zoe-morphogenesis",),
        engineering_domain="4d_auxetic_morphogenesis",
        extracted_parameters={
            "domain_focus": "programmable 4D printing and active origami folding",
        },
    ),
    HarvestQuerySpec(
        record_id="mit_self_assembly_auxetics_openalex",
        institution_group="mit",
        lab_or_center="MIT CSAIL / Self-Assembly Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="openalex",
        query_identifier="10.1109/robosoft.2018.8404904",
        target_sibling_packages=("zoe-morphogenesis", "zoe-atelier-cgi"),
        engineering_domain="4d_auxetic_morphogenesis",
        extracted_parameters={
            "domain_focus": "compliant electric actuators based on handed shearing auxetics",
        },
    ),
    # --- Stanford (4 records: BDML, OpenSim Neuromuscular Biomechanics) ---
    HarvestQuerySpec(
        record_id="stanford_bdml_tactile_arxiv",
        institution_group="stanford",
        lab_or_center="Stanford Biomimetics and Dexterous Manipulation Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="arxiv",
        query_identifier="2210.00137",
        target_sibling_packages=("zoe-morphogenesis", "components/zoe-guided-vision"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "distributed tactile sensing for safe reaching in clutter",
        },
    ),
    HarvestQuerySpec(
        record_id="stanford_opensim_biomech_pubmed",
        institution_group="stanford",
        lab_or_center="Stanford Neuromuscular Biomechanics Lab / OpenSim",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="30048444",
        target_sibling_packages=("zoe-body-studio",),
        engineering_domain="musculoskeletal_opensim",
        extracted_parameters={
            "domain_focus": "musculoskeletal dynamics and neuromuscular control simulation",
        },
    ),
    HarvestQuerySpec(
        record_id="stanford_opensim_core_github",
        institution_group="stanford",
        lab_or_center="Stanford Neuromuscular Biomechanics Lab",
        frontier_cluster=None,
        artifact_kind="framework",
        source_api="github",
        query_identifier="opensim-org/opensim-core",
        target_sibling_packages=("zoe-body-studio", "zoe-atelier-cgi"),
        engineering_domain="musculoskeletal_opensim",
        extracted_parameters={
            "domain_focus": "open-source C++ musculoskeletal modeling and simulation core",
        },
    ),
    HarvestQuerySpec(
        record_id="stanford_opensim_moco_crossref",
        institution_group="stanford",
        lab_or_center="Stanford Neuromuscular Biomechanics Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="crossref",
        query_identifier="10.1371/journal.pcbi.1008493",
        target_sibling_packages=("zoe-body-studio", "zoe-morphogenesis"),
        engineering_domain="musculoskeletal_opensim",
        extracted_parameters={
            "domain_focus": "direct collocation optimal control for musculoskeletal systems",
        },
    ),
    # --- Harvard (4 records: Wyss Institute, Microrobotics Lab, Biodesign Lab) ---
    HarvestQuerySpec(
        record_id="harvard_biodesign_exosuit_pubmed",
        institution_group="harvard",
        lab_or_center="Harvard Biodesign Lab / Soft Robotics Toolkit",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="40203096",
        target_sibling_packages=("zoe-body-studio", "zoe-morphogenesis"),
        engineering_domain="soft_continuum_tensegrity",
        extracted_parameters={
            "domain_focus": "preference-based soft wearable exosuit assistance optimization",
        },
    ),
    HarvestQuerySpec(
        record_id="harvard_microrobotics_hinge_pubmed",
        institution_group="harvard",
        lab_or_center="Harvard Microrobotics Lab",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="30958173",
        target_sibling_packages=("zoe-morphogenesis",),
        engineering_domain="soft_continuum_tensegrity",
        extracted_parameters={
            "domain_focus": "compliant flexure hinge collision damping in microrobots",
        },
    ),
    HarvestQuerySpec(
        record_id="harvard_wyss_pneumatic_openalex",
        institution_group="harvard",
        lab_or_center="Harvard Wyss Institute",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="openalex",
        query_identifier="10.1002/adfm.201303288",
        target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
        engineering_domain="soft_continuum_tensegrity",
        extracted_parameters={
            "domain_focus": "rapidly actuating pneumatic elastomer networks",
        },
    ),
    HarvestQuerySpec(
        record_id="harvard_wyss_soft_compiler_arxiv",
        institution_group="harvard",
        lab_or_center="Harvard Wyss Institute / Soft Robotics Toolkit",
        frontier_cluster=None,
        artifact_kind="framework",
        source_api="arxiv",
        query_identifier="2202.03846",
        target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
        engineering_domain="soft_continuum_tensegrity",
        extracted_parameters={
            "domain_focus": "modular pneumatic circuit design compiler for soft robotics",
        },
    ),
    # --- Caltech (3 records: Bioinspired Engineering, CAST, T&C Chen Neuro) ---
    HarvestQuerySpec(
        record_id="caltech_bioinspired_morphobot_crossref",
        institution_group="caltech",
        lab_or_center="Caltech Bioinspired Engineering / CAST",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="crossref",
        query_identifier="10.1038/s41467-023-39018-y",
        target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
        engineering_domain="bioinspired_metacog",
        extracted_parameters={
            "domain_focus": "multi-modal locomotion morphing and appendage repurposing",
        },
    ),
    HarvestQuerySpec(
        record_id="caltech_cast_neural_fly_arxiv",
        institution_group="caltech",
        lab_or_center="Caltech CAST",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="arxiv",
        query_identifier="2205.06908",
        target_sibling_packages=("zoe-morphogenesis", "dorothy-brain-observatory"),
        engineering_domain="bioinspired_metacog",
        extracted_parameters={
            "domain_focus": "composite adaptive neural flight control under wind disturbances",
        },
    ),
    HarvestQuerySpec(
        record_id="caltech_chen_motor_cortex_pubmed",
        institution_group="caltech",
        lab_or_center="Caltech T and C Chen Institute for Neuroscience",
        frontier_cluster=None,
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="25999506",
        target_sibling_packages=("dorothy-brain-observatory", "zoe-body-studio"),
        engineering_domain="bioinspired_metacog",
        extracted_parameters={
            "domain_focus": "posterior parietal cortex motor imagery neural decoding",
        },
    ),
    # --- Global Frontier (8 records covering all 5 frontier clusters) ---
    HarvestQuerySpec(
        record_id="frontier_berkeley_bridge_v2_github",
        institution_group="global_frontier",
        lab_or_center="UC Berkeley BAIR / RAIL",
        frontier_cluster="uc_berkeley_bair_autolab",
        artifact_kind="dataset",
        source_api="github",
        query_identifier="rail-berkeley/bridge_data_v2",
        target_sibling_packages=("components/zoe-guided-vision",),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "large-scale robotic manipulation trajectory dataset",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_berkeley_dexnerf_arxiv",
        institution_group="global_frontier",
        lab_or_center="UC Berkeley AUTOLAB / BAIR",
        frontier_cluster="uc_berkeley_bair_autolab",
        artifact_kind="paper",
        source_api="arxiv",
        query_identifier="2110.14217",
        target_sibling_packages=("components/zoe-guided-vision", "zoe-atelier-cgi"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "neural radiance field grasping for transparent objects",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_cmu_magnetic_skin_crossref",
        institution_group="global_frontier",
        lab_or_center="CMU Robotics Institute",
        frontier_cluster="cmu_robotics_eskin",
        artifact_kind="paper",
        source_api="crossref",
        query_identifier="10.1002/aisy.201900025",
        target_sibling_packages=("components/zoe-guided-vision", "zoe-morphogenesis"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "soft magnetic electronic skin for continuous deformation sensing",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_cmu_robotsweater_arxiv",
        institution_group="global_frontier",
        lab_or_center="CMU Robotics Institute",
        frontier_cluster="cmu_robotics_eskin",
        artifact_kind="paper",
        source_api="arxiv",
        query_identifier="2303.02858",
        target_sibling_packages=("components/zoe-guided-vision", "zoe-body-studio"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "machine-knitted customizable tactile skins for robots",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_eth_anymal_openalex",
        institution_group="global_frontier",
        lab_or_center="ETH Zurich Robotic Systems Lab",
        frontier_cluster="eth_zurich_rsl",
        artifact_kind="paper",
        source_api="openalex",
        query_identifier="10.1109/iros.2016.7758092",
        target_sibling_packages=("zoe-morphogenesis",),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "series-elastic actuated quadrupedal locomotion and torque control",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_eth_ocs2_github",
        institution_group="global_frontier",
        lab_or_center="ETH Zurich Robotic Systems Lab",
        frontier_cluster="eth_zurich_rsl",
        artifact_kind="framework",
        source_api="github",
        query_identifier="leggedrobotics/ocs2",
        target_sibling_packages=("zoe-morphogenesis", "zoe-atelier-cgi"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "optimal control and model predictive control for switched systems",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_jhu_stalign_pubmed",
        institution_group="global_frontier",
        lab_or_center="Johns Hopkins University / Allen Brain Atlas",
        frontier_cluster="jhu_allen_brain",
        artifact_kind="paper",
        source_api="pubmed",
        query_identifier="38065970",
        target_sibling_packages=("dorothy-brain-observatory",),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "diffeomorphic metric mapping alignment to Allen CCF brain atlas",
        },
    ),
    HarvestQuerySpec(
        record_id="frontier_oxcam_neuromorphic_crossref",
        institution_group="global_frontier",
        lab_or_center="University of Oxford Centre for Neural Circuits and Behaviour",
        frontier_cluster="oxford_cambridge_neuro",
        artifact_kind="paper",
        source_api="crossref",
        query_identifier="10.1162/neco_a_01367",
        target_sibling_packages=("components/zoe-guided-vision", "dorothy-brain-observatory"),
        engineering_domain="tactile_vision_neuromorphic",
        extracted_parameters={
            "domain_focus": "surrogate gradient learning and sparse spiking neural networks",
        },
    ),
)

_FETCHERS: dict[
    str, Callable[[HarvestQuerySpec, PublicApiHttpClient], ResearchArtifactRecord]
] = {
    "arxiv": fetch_arxiv_record,
    "pubmed": fetch_pubmed_record,
    "openalex": fetch_openalex_record,
    "crossref": fetch_crossref_record,
    "github": fetch_github_record,
}


def harvest_catalog(
    catalog: Sequence[HarvestQuerySpec] = CURATED_QUERY_CATALOG,
    *,
    client: PublicApiHttpClient | None = None,
) -> HarvestSnapshot:
    """Execute the curated public-API catalog and return a validated HarvestSnapshot."""
    http_client = client if client is not None else PublicApiHttpClient()
    records: list[ResearchArtifactRecord] = []

    for spec in catalog:
        fetcher = _FETCHERS.get(spec.source_api)
        if fetcher is None:
            raise HarvesterError(f"Unsupported source_api in catalog: {spec.source_api!r}")
        rec = fetcher(spec, http_client)
        records.append(validate_record(rec))

    sorted_records = tuple(
        sorted(records, key=lambda r: (r.institution_group, r.record_id))
    )
    groups_covered = tuple(
        sorted({r.institution_group for r in sorted_records if r.institution_group in INSTITUTION_GROUPS})
    )
    clusters_covered = tuple(
        sorted(
            {
                r.frontier_cluster
                for r in sorted_records
                if r.frontier_cluster is not None and r.frontier_cluster in FRONTIER_CLUSTERS
            }
        )
    )
    apis_used = tuple(sorted({r.source_api for r in sorted_records}))

    snapshot = HarvestSnapshot(
        contract_id=CONTRACT_ID,
        schema_version=SCHEMA_VERSION,
        harvested_at_utc=_utc_now_iso8601(),
        constitutional_flags=constitutional_flags_dict(),
        council_roles=council_roles_dict(),
        institution_groups_covered=groups_covered,
        frontier_clusters_covered=clusters_covered,
        source_apis_used=apis_used,
        record_count=len(sorted_records),
        records=sorted_records,
        provenance=None,
    )
    return validate_snapshot(snapshot, require_provenance=False)


def run_live_harvest(
    out_dir: str | Path | None = "data",
    verify_only: bool = False,
    *,
    catalog: Sequence[HarvestQuerySpec] = CURATED_QUERY_CATALOG,
    client: PublicApiHttpClient | None = None,
) -> dict[str, Any]:
    """Run live public-API harvest, validate strictly, and optionally seal to out_dir."""
    snapshot = harvest_catalog(catalog=catalog, client=client)

    if verify_only:
        return {
            "ok": True,
            "mode": "verify_only",
            "verify_only": True,
            "wrote_files": False,
            "out_dir": None if out_dir is None else str(out_dir),
            "record_count": snapshot.record_count,
            "institution_groups_covered": list(snapshot.institution_groups_covered),
            "frontier_clusters_covered": list(snapshot.frontier_clusters_covered),
            "source_apis_used": list(snapshot.source_apis_used),
            "snapshot": snapshot.to_dict(),
        }

    target_dir = Path("data") if out_dir is None else Path(out_dir)
    saved = save_verified_snapshot(snapshot, target_dir)
    verified = verify_cache(target_dir, raise_on_error=True)
    return {
        "ok": verified.ok,
        "mode": "harvest_and_seal",
        "verify_only": False,
        "wrote_files": True,
        "out_dir": str(target_dir),
        "snapshot_path": saved["snapshot_path"],
        "manifest_path": saved["manifest_path"],
        "merkle_root_sha384": saved["merkle_root_sha384"],
        "record_count": verified.record_count,
        "institution_groups_covered": list(snapshot.institution_groups_covered),
        "frontier_clusters_covered": list(snapshot.frontier_clusters_covered),
        "source_apis_used": list(snapshot.source_apis_used),
    }
