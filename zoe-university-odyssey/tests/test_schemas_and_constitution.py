"""Tests for schemas, constitutional invariants, URL/OA firewall, and read-only siblings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from zoe_university_odyssey.constants import (
    ALLOWED_API_HOSTS,
    CONSTITUTIONAL_FLAGS,
    COUNCIL_ROLES,
    DISALLOWED_HOST_OR_URL_TOKENS,
    FRONTIER_CLUSTERS,
    INSTITUTION_GROUPS,
)
from zoe_university_odyssey.schemas import (
    HarvestSnapshot,
    SchemaValidationError,
    validate_record,
    validate_snapshot,
)
from zoe_university_odyssey.siblings import (
    default_repo_root,
    inspect_all_siblings,
    inspect_sibling_package,
)


def test_constitutional_flags_frozen_and_accurate() -> None:
    assert CONSTITUTIONAL_FLAGS["advisory_only"] is True
    assert CONSTITUTIONAL_FLAGS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_FLAGS["cure_claim"] is False
    assert CONSTITUTIONAL_FLAGS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_FLAGS["sentience_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["l5_agi_qualified"] is False
    assert CONSTITUTIONAL_FLAGS["experimental_only"] is True
    assert CONSTITUTIONAL_FLAGS["external_actions"] == 0
    assert CONSTITUTIONAL_FLAGS["cloud_tokens_used"] == 0
    assert CONSTITUTIONAL_FLAGS["ai_branding_on_zoe"] is False
    assert CONSTITUTIONAL_FLAGS["brand_identity"] == "Creative Intelligence"

    with pytest.raises(TypeError):
        CONSTITUTIONAL_FLAGS["advisory_only"] = False  # type: ignore[index]


def test_council_roles_and_registries() -> None:
    assert COUNCIL_ROLES["lead"]["sister"] == "Sage"
    assert tuple(COUNCIL_ROLES["lead"]["coord"]) == (-1, 1)
    assert COUNCIL_ROLES["support"]["sister"] == "Zoe"
    assert tuple(COUNCIL_ROLES["support"]["coord"]) == (0, 0)
    assert COUNCIL_ROLES["verifier"]["sister"] == "Mono"
    assert tuple(COUNCIL_ROLES["verifier"]["coord"]) == (2, -1)

    assert set(INSTITUTION_GROUPS) == {
        "mit",
        "stanford",
        "harvard",
        "caltech",
        "global_frontier",
    }
    assert set(FRONTIER_CLUSTERS) == {
        "eth_zurich_rsl",
        "cmu_robotics_eskin",
        "uc_berkeley_bair_autolab",
        "jhu_allen_brain",
        "oxford_cambridge_neuro",
    }
    assert ALLOWED_API_HOSTS == frozenset(
        {
            "export.arxiv.org",
            "eutils.ncbi.nlm.nih.gov",
            "api.openalex.org",
            "api.crossref.org",
            "api.github.com",
        }
    )


def test_validate_record_accepts_synthetic_fixture(synthetic_records) -> None:
    for rec in synthetic_records:
        validated = validate_record(rec)
        assert validated.record_id == rec.record_id


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://arxiv.org/abs/2401.00001",
        "https://user:secret@arxiv.org/abs/2401.00001",
        "https://sci-hub.example.org/10.1000/test",
        "https://libgen.example.org/book",
        "https://annas-archive.example.org/md5",
        "https://example.org/paywall-bypass",
        "https://example.org/torrent/file",
    ],
)
def test_validate_record_rejects_unsafe_urls(synthetic_records, bad_url: str) -> None:
    rec = replace(synthetic_records[0], url=bad_url)
    with pytest.raises(SchemaValidationError):
        validate_record(rec)


def test_validate_record_rejects_disallowed_query_host(synthetic_records) -> None:
    bad_query = replace(
        synthetic_records[0],
        query_url="https://evil.example.org/api/v1",
    )
    with pytest.raises(SchemaValidationError):
        validate_record(bad_query)


def test_validate_record_rejects_non_oa_non_metadata_non_200(synthetic_records) -> None:
    base = synthetic_records[0]
    for mutated in (
        replace(base, is_open_access=False),
        replace(base, metadata_only=False),
        replace(base, http_status=403),
    ):
        with pytest.raises(SchemaValidationError):
            validate_record(mutated)


def test_validate_record_rejects_bad_identifiers(synthetic_records) -> None:
    by_type = {r.identifier_type: r for r in synthetic_records}
    bad_cases = [
        replace(by_type["doi"], identifier_value="not-a-doi", doi="not-a-doi"),
        replace(by_type["pmid"], identifier_value="PMC12345", pmid="PMC12345"),
        replace(by_type["arxiv_id"], identifier_value="bad_arxiv", arxiv_id="bad_arxiv"),
        replace(by_type["github_repo"], identifier_value="onlyowner"),
    ]
    for bad in bad_cases:
        with pytest.raises(SchemaValidationError):
            validate_record(bad)


def test_validate_record_rejects_em_dash_and_zoe_ai_branding(synthetic_records) -> None:
    base = synthetic_records[0]
    with pytest.raises(SchemaValidationError):
        validate_record(replace(base, title="Bad \u2014 Title"))
    with pytest.raises(SchemaValidationError):
        validate_record(replace(base, title="Zoe AI Experiment"))
    with pytest.raises(SchemaValidationError):
        validate_record(replace(base, title="Zoe-AI Robotics"))
    with pytest.raises(SchemaValidationError):
        validate_record(replace(base, extracted_parameters={"nan_val": float("nan")}))


def test_validate_snapshot_passes_and_rejects_coverage_gaps(
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    validated = validate_snapshot(synthetic_snapshot)
    assert validated.record_count == 17

    # Missing frontier cluster / insufficient global_frontier count
    trimmed = tuple(
        r for r in synthetic_snapshot.records if r.frontier_cluster != "eth_zurich_rsl"
    )
    bad_snap = replace(
        synthetic_snapshot,
        records=trimmed,
        record_count=len(trimmed),
        frontier_clusters_covered=tuple(
            c for c in synthetic_snapshot.frontier_clusters_covered if c != "eth_zurich_rsl"
        ),
    )
    with pytest.raises(SchemaValidationError):
        validate_snapshot(bad_snap)

    # Unsorted records rejected
    reversed_snap = replace(
        synthetic_snapshot,
        records=tuple(reversed(synthetic_snapshot.records)),
    )
    with pytest.raises(SchemaValidationError):
        validate_snapshot(reversed_snap)

    # Tampered constitutional flags rejected
    bad_flags = dict(synthetic_snapshot.constitutional_flags)
    bad_flags["clinical_action_authorized"] = True
    with pytest.raises(SchemaValidationError):
        validate_snapshot(replace(synthetic_snapshot, constitutional_flags=bad_flags))


def test_disallowed_tokens_complete() -> None:
    for required in ("sci-hub", "libgen", "annas-archive", "paywall", "bypass"):
        assert required in DISALLOWED_HOST_OR_URL_TOKENS


def test_siblings_read_only_and_absent_handling(tmp_path: Path) -> None:
    # Isolated root with only one synthetic sibling; cephalopod and others absent
    morph_dir = tmp_path / "zoe-morphogenesis" / "src" / "zoe_morphogenesis"
    morph_dir.mkdir(parents=True)
    (morph_dir / "constants.py").write_text(
        'CONTRACT_ID = "zoe-morphogenesis/v1"\nGENTLE_TOUCH_MAX_N = 3.0\n',
        encoding="utf-8",
    )

    report = inspect_all_siblings(repo_root=tmp_path)
    assert report["zoe-morphogenesis"]["present"] is True
    assert report["zoe-morphogenesis"]["status"] == "present"
    assert report["zoe-morphogenesis"]["read_only"] is True
    assert "CONTRACT_ID" in report["zoe-morphogenesis"]["symbols"]
    assert report["zoe-morphogenesis"]["constants"]["GENTLE_TOUCH_MAX_N"] == 3.0

    absent = report["zoe-cephalopod-embodiment"]
    assert absent["present"] is False
    assert absent["status"] == "not_present_in_repo"
    assert absent["read_only"] is True

    # Real repo root read-only inspection succeeds cleanly without modifying anything
    real_root = default_repo_root()
    morph_real = inspect_sibling_package("zoe-morphogenesis", repo_root=real_root)
    assert morph_real["present"] is True
    assert morph_real["read_only"] is True
    assert "solve_icosahedral_tensegrity" in morph_real["symbols"]
