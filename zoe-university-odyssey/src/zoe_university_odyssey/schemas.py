"""Typed schemas and fail-closed validators for verified research records and snapshots."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping
from urllib.parse import urlsplit

from .constants import (
    ALLOWED_API_HOSTS,
    ARTIFACT_KINDS,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    COUNCIL_ROLES,
    DISALLOWED_HOST_OR_URL_TOKENS,
    FRONTIER_CLUSTERS,
    IDENTIFIER_TYPES,
    INSTITUTION_GROUPS,
    MIN_RECORDS_GLOBAL_FRONTIER,
    MIN_RECORDS_US_GROUP,
    MIN_TOTAL_RECORDS,
    SCHEMA_VERSION,
    SIBLING_TARGETS,
    SOURCE_API_HOSTS,
    SOURCE_APIS,
)
from .provenance import normalize_for_json, verify_payload_seal

DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
PMID_RE = re.compile(r"^\d+$")
ARXIV_RE = re.compile(r"^(\d{4}\.\d{4,5}(v\d+)?|[a-z\-]+/\d{7}(v\d+)?)$")
GITHUB_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
RECORD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,}$")


class SchemaValidationError(ValueError):
    """Raised when a record, snapshot, or manifest fails schema or policy checks."""


def _is_valid_utc_iso8601(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return False
    if dt.tzinfo is None:
        return False
    offset = dt.utcoffset()
    return offset is not None and offset == timezone.utc.utcoffset(dt)


def _check_url_safety(url: Any, *, field_name: str, errors: list[str]) -> str | None:
    if not isinstance(url, str) or not url.strip():
        errors.append(f"{field_name} must be a non-empty HTTPS URL")
        return None
    raw = url.strip()
    parsed = urlsplit(raw)
    if parsed.scheme.lower() != "https":
        errors.append(f"{field_name} must use https scheme: {raw!r}")
    if not parsed.netloc or not parsed.hostname:
        errors.append(f"{field_name} missing valid hostname: {raw!r}")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        errors.append(f"{field_name} must not contain userinfo '@': {raw!r}")

    lowered = raw.lower()
    for token in DISALLOWED_HOST_OR_URL_TOKENS:
        if token in lowered:
            errors.append(
                f"{field_name} contains disallowed token {token!r}: {raw!r}"
            )
    return parsed.hostname.lower() if parsed.hostname else None


def _scan_nested_urls(obj: Any, *, prefix: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        stripped = obj.strip()
        lowered = stripped.lower()
        if lowered.startswith(("http://", "https://", "ftp://")):
            _check_url_safety(stripped, field_name=prefix, errors=errors)
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _scan_nested_urls(item, prefix=f"{prefix}[{idx}]", errors=errors)
    elif isinstance(obj, Mapping):
        for key, val in obj.items():
            _scan_nested_urls(val, prefix=f"{prefix}.{key}", errors=errors)


@dataclass(frozen=True)
class ResearchArtifactRecord:
    """Verified open-access metadata record fetched from a documented public API."""

    record_id: str
    institution_group: str
    lab_or_center: str
    frontier_cluster: str | None
    artifact_kind: str
    title: str
    authors_or_org: tuple[str, ...]
    year: int
    source_api: str
    query_url: str
    fetched_at_utc: str
    http_status: int
    identifier_type: str
    identifier_value: str
    doi: str | None
    arxiv_id: str | None
    pmid: str | None
    url: str
    is_open_access: bool
    license_id: str
    metadata_only: bool
    target_sibling_packages: tuple[str, ...]
    engineering_domain: str
    extracted_parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "institution_group": self.institution_group,
            "lab_or_center": self.lab_or_center,
            "frontier_cluster": self.frontier_cluster,
            "artifact_kind": self.artifact_kind,
            "title": self.title,
            "authors_or_org": list(self.authors_or_org),
            "year": self.year,
            "source_api": self.source_api,
            "query_url": self.query_url,
            "fetched_at_utc": self.fetched_at_utc,
            "http_status": self.http_status,
            "identifier_type": self.identifier_type,
            "identifier_value": self.identifier_value,
            "doi": self.doi,
            "arxiv_id": self.arxiv_id,
            "pmid": self.pmid,
            "url": self.url,
            "is_open_access": self.is_open_access,
            "license_id": self.license_id,
            "metadata_only": self.metadata_only,
            "target_sibling_packages": list(self.target_sibling_packages),
            "engineering_domain": self.engineering_domain,
            "extracted_parameters": normalize_for_json(self.extracted_parameters),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ResearchArtifactRecord:
        if not isinstance(data, Mapping):
            raise SchemaValidationError("record payload must be a mapping")
        required_keys = {
            "record_id",
            "institution_group",
            "lab_or_center",
            "frontier_cluster",
            "artifact_kind",
            "title",
            "authors_or_org",
            "year",
            "source_api",
            "query_url",
            "fetched_at_utc",
            "http_status",
            "identifier_type",
            "identifier_value",
            "doi",
            "arxiv_id",
            "pmid",
            "url",
            "is_open_access",
            "license_id",
            "metadata_only",
            "target_sibling_packages",
            "engineering_domain",
            "extracted_parameters",
        }
        missing = sorted(required_keys - set(data.keys()))
        if missing:
            raise SchemaValidationError(f"record missing required keys: {missing}")

        authors_raw = data["authors_or_org"]
        if not isinstance(authors_raw, (list, tuple)):
            raise SchemaValidationError("authors_or_org must be a list or tuple")
        siblings_raw = data["target_sibling_packages"]
        if not isinstance(siblings_raw, (list, tuple)):
            raise SchemaValidationError("target_sibling_packages must be a list or tuple")
        params_raw = data["extracted_parameters"]
        if not isinstance(params_raw, Mapping):
            raise SchemaValidationError("extracted_parameters must be a mapping")

        return cls(
            record_id=str(data["record_id"]),
            institution_group=str(data["institution_group"]),
            lab_or_center=str(data["lab_or_center"]),
            frontier_cluster=(
                None if data["frontier_cluster"] is None else str(data["frontier_cluster"])
            ),
            artifact_kind=str(data["artifact_kind"]),
            title=str(data["title"]),
            authors_or_org=tuple(str(x) for x in authors_raw),
            year=data["year"],
            source_api=str(data["source_api"]),
            query_url=str(data["query_url"]),
            fetched_at_utc=str(data["fetched_at_utc"]),
            http_status=data["http_status"],
            identifier_type=str(data["identifier_type"]),
            identifier_value=str(data["identifier_value"]),
            doi=None if data["doi"] is None else str(data["doi"]),
            arxiv_id=None if data["arxiv_id"] is None else str(data["arxiv_id"]),
            pmid=None if data["pmid"] is None else str(data["pmid"]),
            url=str(data["url"]),
            is_open_access=data["is_open_access"],
            license_id=str(data["license_id"]),
            metadata_only=data["metadata_only"],
            target_sibling_packages=tuple(str(x) for x in siblings_raw),
            engineering_domain=str(data["engineering_domain"]),
            extracted_parameters=dict(params_raw),
        )


@dataclass(frozen=True)
class HarvestSnapshot:
    """Deterministic snapshot of API-verified records across all 5 institutional groups."""

    contract_id: str
    schema_version: str
    harvested_at_utc: str
    constitutional_flags: dict[str, Any]
    council_roles: dict[str, Any]
    institution_groups_covered: tuple[str, ...]
    frontier_clusters_covered: tuple[str, ...]
    source_apis_used: tuple[str, ...]
    record_count: int
    records: tuple[ResearchArtifactRecord, ...]
    provenance: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "contract_id": self.contract_id,
            "schema_version": self.schema_version,
            "harvested_at_utc": self.harvested_at_utc,
            "constitutional_flags": normalize_for_json(self.constitutional_flags),
            "council_roles": normalize_for_json(self.council_roles),
            "institution_groups_covered": list(self.institution_groups_covered),
            "frontier_clusters_covered": list(self.frontier_clusters_covered),
            "source_apis_used": list(self.source_apis_used),
            "record_count": self.record_count,
            "records": [rec.to_dict() for rec in self.records],
        }
        if self.provenance is not None:
            payload["provenance"] = normalize_for_json(self.provenance)
        return payload

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HarvestSnapshot:
        if not isinstance(data, Mapping):
            raise SchemaValidationError("snapshot payload must be a mapping")
        required_keys = {
            "contract_id",
            "schema_version",
            "harvested_at_utc",
            "constitutional_flags",
            "council_roles",
            "institution_groups_covered",
            "frontier_clusters_covered",
            "source_apis_used",
            "record_count",
            "records",
        }
        missing = sorted(required_keys - set(data.keys()))
        if missing:
            raise SchemaValidationError(f"snapshot missing required keys: {missing}")

        records_raw = data["records"]
        if not isinstance(records_raw, (list, tuple)):
            raise SchemaValidationError("snapshot records must be a list or tuple")

        prov_raw = data.get("provenance")
        if prov_raw is not None and not isinstance(prov_raw, Mapping):
            raise SchemaValidationError("snapshot provenance must be a mapping")

        return cls(
            contract_id=str(data["contract_id"]),
            schema_version=str(data["schema_version"]),
            harvested_at_utc=str(data["harvested_at_utc"]),
            constitutional_flags=dict(data["constitutional_flags"]),
            council_roles=dict(data["council_roles"]),
            institution_groups_covered=tuple(
                str(x) for x in data["institution_groups_covered"]
            ),
            frontier_clusters_covered=tuple(
                str(x) for x in data["frontier_clusters_covered"]
            ),
            source_apis_used=tuple(str(x) for x in data["source_apis_used"]),
            record_count=data["record_count"],
            records=tuple(ResearchArtifactRecord.from_dict(r) for r in records_raw),
            provenance=dict(prov_raw) if prov_raw is not None else None,
        )


def collect_record_errors(
    record: ResearchArtifactRecord | Mapping[str, Any],
) -> list[str]:
    """Validate a ResearchArtifactRecord and return a list of error strings."""
    errors: list[str] = []
    if isinstance(record, Mapping):
        try:
            rec = ResearchArtifactRecord.from_dict(record)
        except Exception as exc:
            return [str(exc)]
    elif isinstance(record, ResearchArtifactRecord):
        rec = record
    else:
        return [f"expected ResearchArtifactRecord or mapping, got {type(record).__name__}"]

    try:
        normalize_for_json(rec.to_dict())
    except ValueError as exc:
        errors.append(str(exc))

    if not RECORD_ID_RE.fullmatch(rec.record_id):
        errors.append(f"invalid record_id: {rec.record_id!r}")

    if rec.institution_group not in INSTITUTION_GROUPS:
        errors.append(f"invalid institution_group: {rec.institution_group!r}")

    if not rec.lab_or_center.strip():
        errors.append("lab_or_center must be non-empty")

    if rec.institution_group == "global_frontier":
        if rec.frontier_cluster not in FRONTIER_CLUSTERS:
            errors.append(
                f"global_frontier record requires valid frontier_cluster, got {rec.frontier_cluster!r}"
            )
    elif rec.frontier_cluster is not None:
        errors.append(
            f"non-global_frontier record must have frontier_cluster=None, got {rec.frontier_cluster!r}"
        )

    if rec.artifact_kind not in ARTIFACT_KINDS:
        errors.append(f"invalid artifact_kind: {rec.artifact_kind!r}")

    if not rec.title.strip():
        errors.append("title must be non-empty")

    if not rec.authors_or_org or any(not a.strip() for a in rec.authors_or_org):
        errors.append("authors_or_org must contain at least one non-empty author/org")

    if isinstance(rec.year, bool) or not isinstance(rec.year, int) or not (1950 <= rec.year <= 2100):
        errors.append(f"year must be an integer in [1950, 2100], got {rec.year!r}")

    if rec.source_api not in SOURCE_APIS:
        errors.append(f"invalid source_api: {rec.source_api!r}")

    query_host = _check_url_safety(rec.query_url, field_name="query_url", errors=errors)
    if rec.source_api in SOURCE_API_HOSTS and query_host is not None:
        expected_host = SOURCE_API_HOSTS[rec.source_api]
        if query_host not in ALLOWED_API_HOSTS or query_host != expected_host:
            errors.append(
                f"query_url hostname {query_host!r} does not match expected API host "
                f"{expected_host!r} for source_api {rec.source_api!r}"
            )

    _check_url_safety(rec.url, field_name="url", errors=errors)
    _scan_nested_urls(rec.extracted_parameters, prefix="extracted_parameters", errors=errors)

    if not _is_valid_utc_iso8601(rec.fetched_at_utc):
        errors.append(f"fetched_at_utc must be ISO-8601 UTC, got {rec.fetched_at_utc!r}")

    if isinstance(rec.http_status, bool) or rec.http_status != 200:
        errors.append(f"http_status must be 200, got {rec.http_status!r}")

    if rec.identifier_type not in IDENTIFIER_TYPES:
        errors.append(f"invalid identifier_type: {rec.identifier_type!r}")
    elif not rec.identifier_value.strip():
        errors.append("identifier_value must be non-empty")
    else:
        val = rec.identifier_value
        if rec.identifier_type == "doi" and not DOI_RE.fullmatch(val):
            errors.append(f"identifier_value invalid DOI format: {val!r}")
        elif rec.identifier_type == "pmid" and not PMID_RE.fullmatch(val):
            errors.append(f"identifier_value invalid PMID format: {val!r}")
        elif rec.identifier_type == "arxiv_id" and not ARXIV_RE.fullmatch(val):
            errors.append(f"identifier_value invalid arXiv ID format: {val!r}")
        elif rec.identifier_type == "github_repo" and not GITHUB_REPO_RE.fullmatch(val):
            errors.append(f"identifier_value invalid GitHub repo format: {val!r}")

    if rec.doi is not None:
        if rec.doi != rec.doi.lower() or not DOI_RE.fullmatch(rec.doi):
            errors.append(f"doi must be normalized lowercase matching DOI regex: {rec.doi!r}")
    if rec.arxiv_id is not None and not ARXIV_RE.fullmatch(rec.arxiv_id):
        errors.append(f"arxiv_id invalid format: {rec.arxiv_id!r}")
    if rec.pmid is not None and not PMID_RE.fullmatch(rec.pmid):
        errors.append(f"pmid invalid format: {rec.pmid!r}")

    if rec.identifier_type == "doi" and rec.doi is not None:
        if rec.doi != rec.identifier_value.lower():
            errors.append("doi does not match identifier_value")
    if rec.identifier_type == "arxiv_id" and rec.arxiv_id is not None:
        if rec.arxiv_id != rec.identifier_value:
            errors.append("arxiv_id does not match identifier_value")
    if rec.identifier_type == "pmid" and rec.pmid is not None:
        if rec.pmid != rec.identifier_value:
            errors.append("pmid does not match identifier_value")

    if rec.is_open_access is not True:
        errors.append("is_open_access must be True")

    if not rec.license_id.strip():
        errors.append("license_id must be non-empty")
    else:
        lic_low = rec.license_id.lower()
        for token in DISALLOWED_HOST_OR_URL_TOKENS:
            if token in lic_low:
                errors.append(f"license_id contains disallowed token {token!r}")

    if rec.metadata_only is not True:
        errors.append("metadata_only must be True")

    if not rec.target_sibling_packages:
        errors.append("target_sibling_packages must be non-empty")
    else:
        unknown_siblings = [
            pkg for pkg in rec.target_sibling_packages if pkg not in SIBLING_TARGETS
        ]
        if unknown_siblings:
            errors.append(f"unknown target_sibling_packages: {unknown_siblings}")

    if not rec.engineering_domain.strip():
        errors.append("engineering_domain must be non-empty")

    return errors


def validate_record(
    record: ResearchArtifactRecord | Mapping[str, Any],
) -> ResearchArtifactRecord:
    """Validate a record or raise SchemaValidationError."""
    rec = (
        ResearchArtifactRecord.from_dict(record)
        if isinstance(record, Mapping)
        else record
    )
    errors = collect_record_errors(rec)
    if errors:
        raise SchemaValidationError("; ".join(errors))
    return rec


def collect_snapshot_errors(
    snapshot: HarvestSnapshot | Mapping[str, Any],
    *,
    require_provenance: bool = False,
) -> list[str]:
    """Validate a HarvestSnapshot and return a list of error strings."""
    errors: list[str] = []
    if isinstance(snapshot, Mapping):
        try:
            snap = HarvestSnapshot.from_dict(snapshot)
        except Exception as exc:
            return [str(exc)]
    elif isinstance(snapshot, HarvestSnapshot):
        snap = snapshot
    else:
        return [f"expected HarvestSnapshot or mapping, got {type(snapshot).__name__}"]

    try:
        snap_dict = snap.to_dict()
        normalize_for_json(snap_dict)
    except ValueError as exc:
        errors.append(str(exc))
        snap_dict = {}

    if snap.contract_id != CONTRACT_ID:
        errors.append(
            f"contract_id mismatch: expected {CONTRACT_ID!r}, got {snap.contract_id!r}"
        )
    if snap.schema_version != SCHEMA_VERSION:
        errors.append(
            f"schema_version mismatch: expected {SCHEMA_VERSION!r}, got {snap.schema_version!r}"
        )
    if not _is_valid_utc_iso8601(snap.harvested_at_utc):
        errors.append(
            f"harvested_at_utc must be ISO-8601 UTC, got {snap.harvested_at_utc!r}"
        )

    expected_flags = dict(CONSTITUTIONAL_FLAGS)
    if snap.constitutional_flags != expected_flags:
        errors.append("constitutional_flags do not match frozen CONSTITUTIONAL_FLAGS")

    for chair, expected_meta in COUNCIL_ROLES.items():
        actual_chair = snap.council_roles.get(chair)
        if not isinstance(actual_chair, Mapping):
            errors.append(f"council_roles missing chair {chair!r}")
            continue
        if actual_chair.get("sister") != expected_meta["sister"]:
            errors.append(f"council_roles[{chair!r}].sister mismatch")
        if list(actual_chair.get("coord", [])) != list(expected_meta["coord"]):
            errors.append(f"council_roles[{chair!r}].coord mismatch")

    if isinstance(snap.record_count, bool) or snap.record_count != len(snap.records):
        errors.append(
            f"record_count ({snap.record_count!r}) != len(records) ({len(snap.records)})"
        )
    if len(snap.records) < MIN_TOTAL_RECORDS:
        errors.append(
            f"record_count must be >= {MIN_TOTAL_RECORDS}, got {len(snap.records)}"
        )

    seen_ids: set[str] = set()
    sort_keys: list[tuple[str, str]] = []
    group_counts: Counter[str] = Counter()
    frontier_set: set[str] = set()
    api_set: set[str] = set()

    for idx, rec in enumerate(snap.records):
        rec_errs = collect_record_errors(rec)
        for err in rec_errs:
            errors.append(f"records[{idx}] ({rec.record_id}): {err}")
        if rec.record_id in seen_ids:
            errors.append(f"duplicate record_id: {rec.record_id!r}")
        seen_ids.add(rec.record_id)
        sort_keys.append((rec.institution_group, rec.record_id))
        group_counts[rec.institution_group] += 1
        if rec.institution_group == "global_frontier" and rec.frontier_cluster:
            frontier_set.add(rec.frontier_cluster)
        api_set.add(rec.source_api)

    if sort_keys != sorted(sort_keys):
        errors.append("records must be sorted deterministically by (institution_group, record_id)")

    for grp in INSTITUTION_GROUPS:
        min_req = (
            MIN_RECORDS_GLOBAL_FRONTIER
            if grp == "global_frontier"
            else MIN_RECORDS_US_GROUP
        )
        if group_counts[grp] < min_req:
            errors.append(
                f"institution_group {grp!r} requires >= {min_req} records, got {group_counts[grp]}"
            )

    expected_groups = sorted(group_counts.keys())
    if sorted(snap.institution_groups_covered) != expected_groups or set(
        snap.institution_groups_covered
    ) != set(INSTITUTION_GROUPS):
        errors.append("institution_groups_covered must cover all 5 institutional groups")

    expected_frontiers = sorted(frontier_set)
    if sorted(snap.frontier_clusters_covered) != expected_frontiers or set(
        snap.frontier_clusters_covered
    ) != set(FRONTIER_CLUSTERS):
        errors.append("frontier_clusters_covered must cover all 5 frontier clusters")

    expected_apis = sorted(api_set)
    if sorted(snap.source_apis_used) != expected_apis or set(
        snap.source_apis_used
    ) != set(SOURCE_APIS):
        errors.append("source_apis_used must cover all 5 documented public APIs")

    if require_provenance and snap.provenance is None:
        errors.append("snapshot provenance seal is required")
    elif snap.provenance is not None and snap_dict:
        ok, prov_errs = verify_payload_seal(snap_dict, expected_contract_id=CONTRACT_ID)
        if not ok:
            errors.extend(f"snapshot provenance: {e}" for e in prov_errs)

    return errors


def validate_snapshot(
    snapshot: HarvestSnapshot | Mapping[str, Any],
    *,
    require_provenance: bool = False,
) -> HarvestSnapshot:
    """Validate a HarvestSnapshot or raise SchemaValidationError."""
    snap = (
        HarvestSnapshot.from_dict(snapshot)
        if isinstance(snapshot, Mapping)
        else snapshot
    )
    errors = collect_snapshot_errors(snap, require_provenance=require_provenance)
    if errors:
        raise SchemaValidationError("; ".join(errors))
    return snap
