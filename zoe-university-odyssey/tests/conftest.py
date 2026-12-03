"""Shared synthetic valid fixtures for offline unit tests (never mutates tracked data/)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from zoe_university_odyssey.cache import save_verified_snapshot
from zoe_university_odyssey.constants import (
    CONTRACT_ID,
    FRONTIER_CLUSTERS,
    INSTITUTION_GROUPS,
    SCHEMA_VERSION,
    SOURCE_APIS,
    constitutional_flags_dict,
    council_roles_dict,
)
from zoe_university_odyssey.schemas import HarvestSnapshot, ResearchArtifactRecord

_FETCHED_AT = "2026-12-03T01:45:00Z"


def _make_record(
    *,
    record_id: str,
    institution_group: str,
    lab_or_center: str,
    frontier_cluster: str | None,
    artifact_kind: str,
    title: str,
    source_api: str,
    identifier_type: str,
    identifier_value: str,
    target_sibling_packages: tuple[str, ...],
    engineering_domain: str,
    license_id: str,
    extracted_parameters: dict[str, Any],
) -> ResearchArtifactRecord:
    if source_api == "arxiv":
        query_url = f"https://export.arxiv.org/api/query?id_list={identifier_value}"
        url = f"https://arxiv.org/abs/{identifier_value}"
        doi = None
        arxiv_id = identifier_value
        pmid = None
    elif source_api == "pubmed":
        query_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
            f"?db=pubmed&id={identifier_value}&retmode=json"
        )
        url = f"https://pubmed.ncbi.nlm.nih.gov/{identifier_value}/"
        doi = None
        arxiv_id = None
        pmid = identifier_value
    elif source_api == "openalex":
        query_url = (
            "https://api.openalex.org/works"
            f"?filter=is_oa:true,doi:{identifier_value}"
        )
        url = f"https://doi.org/{identifier_value}"
        doi = identifier_value.lower()
        arxiv_id = None
        pmid = None
    elif source_api == "crossref":
        query_url = f"https://api.crossref.org/works/{identifier_value}"
        url = f"https://doi.org/{identifier_value}"
        doi = identifier_value.lower()
        arxiv_id = None
        pmid = None
    elif source_api == "github":
        query_url = f"https://api.github.com/repos/{identifier_value}"
        url = f"https://github.com/{identifier_value}"
        doi = None
        arxiv_id = None
        pmid = None
    else:
        raise ValueError(f"Unsupported test source_api: {source_api}")

    return ResearchArtifactRecord(
        record_id=record_id,
        institution_group=institution_group,
        lab_or_center=lab_or_center,
        frontier_cluster=frontier_cluster,
        artifact_kind=artifact_kind,
        title=title,
        authors_or_org=("Odyssey Synthetic Test Fixture",),
        year=2024,
        source_api=source_api,
        query_url=query_url,
        fetched_at_utc=_FETCHED_AT,
        http_status=200,
        identifier_type=identifier_type,
        identifier_value=identifier_value,
        doi=doi,
        arxiv_id=arxiv_id,
        pmid=pmid,
        url=url,
        is_open_access=True,
        license_id=license_id,
        metadata_only=True,
        target_sibling_packages=target_sibling_packages,
        engineering_domain=engineering_domain,
        extracted_parameters=extracted_parameters,
    )


def build_synthetic_records() -> tuple[ResearchArtifactRecord, ...]:
    """Return 17 deterministic synthetic valid records covering all 5 groups, 5 clusters, and 5 APIs."""
    raw = [
        # MIT (3)
        _make_record(
            record_id="mit_csail_drake_synth",
            institution_group="mit",
            lab_or_center="MIT CSAIL Robot Locomotion Group",
            frontier_cluster=None,
            artifact_kind="framework",
            title="Synthetic MIT Compliant Locomotion Framework Fixture",
            source_api="github",
            identifier_type="github_repo",
            identifier_value="synth-mit/drake-fixture",
            target_sibling_packages=("zoe-morphogenesis",),
            engineering_domain="4d_auxetic_morphogenesis",
            license_id="BSD-3-Clause",
            extracted_parameters={"dt_s": 0.002, "torque_limit_nm": 6.0},
        ),
        _make_record(
            record_id="mit_medialab_kinematics_synth",
            institution_group="mit",
            lab_or_center="MIT Media Lab",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic MIT Media Lab Computational Kinematics Fixture",
            source_api="arxiv",
            identifier_type="arxiv_id",
            identifier_value="2401.00001",
            target_sibling_packages=("zoe-morphogenesis", "zoe-atelier-cgi"),
            engineering_domain="4d_auxetic_morphogenesis",
            license_id="arXiv-OA",
            extracted_parameters={"auxetic_poisson_min": -0.65},
        ),
        _make_record(
            record_id="mit_self_assembly_4d_synth",
            institution_group="mit",
            lab_or_center="MIT Self-Assembly Lab",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic MIT Self-Assembly 4D Programmable Auxetic Fixture",
            source_api="openalex",
            identifier_type="doi",
            identifier_value="10.9999/odyssey.mit.001",
            target_sibling_packages=("zoe-morphogenesis",),
            engineering_domain="4d_auxetic_morphogenesis",
            license_id="CC-BY-4.0",
            extracted_parameters={"poisson_ratio": -0.45, "modulus_pa": 1.2e7},
        ),
        # Stanford (3)
        _make_record(
            record_id="stanford_bdml_tactile_synth",
            institution_group="stanford",
            lab_or_center="Stanford Biomimetics and Dexterous Manipulation Lab",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Stanford Dexterous Manipulation Tactile Fixture",
            source_api="arxiv",
            identifier_type="arxiv_id",
            identifier_value="2402.00002",
            target_sibling_packages=("zoe-morphogenesis", "components/zoe-guided-vision"),
            engineering_domain="musculoskeletal_opensim",
            license_id="arXiv-OA",
            extracted_parameters={"gentle_touch_max_n": 3.0},
        ),
        _make_record(
            record_id="stanford_opensim_core_synth",
            institution_group="stanford",
            lab_or_center="Stanford Neuromuscular Biomechanics Lab",
            frontier_cluster=None,
            artifact_kind="framework",
            title="Synthetic Stanford OpenSim Musculoskeletal Core Fixture",
            source_api="github",
            identifier_type="github_repo",
            identifier_value="synth-stanford/opensim-fixture",
            target_sibling_packages=("zoe-body-studio", "zoe-atelier-cgi"),
            engineering_domain="musculoskeletal_opensim",
            license_id="Apache-2.0",
            extracted_parameters={"stature_m": 1.68, "volume_conserving": True},
        ),
        _make_record(
            record_id="stanford_sail_neuro_synth",
            institution_group="stanford",
            lab_or_center="Stanford Wu Tsai Neurosciences Institute",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Stanford Embodied Biomechanics Fixture",
            source_api="pubmed",
            identifier_type="pmid",
            identifier_value="99000001",
            target_sibling_packages=("zoe-body-studio", "dorothy-brain-observatory"),
            engineering_domain="musculoskeletal_opensim",
            license_id="PubMed-OA-Index",
            extracted_parameters={"flexion_max_deg": 115.0},
        ),
        # Harvard (3)
        _make_record(
            record_id="harvard_biodesign_toolkit_synth",
            institution_group="harvard",
            lab_or_center="Harvard Biodesign Lab / Soft Robotics Toolkit",
            frontier_cluster=None,
            artifact_kind="dataset",
            title="Synthetic Harvard Soft Robotics Toolkit Actuator Fixture",
            source_api="crossref",
            identifier_type="doi",
            identifier_value="10.9999/odyssey.harvard.001",
            target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
            engineering_domain="soft_continuum_tensegrity",
            license_id="CC-BY-4.0",
            extracted_parameters={"tendon_modulus_pa": 4.5e5},
        ),
        _make_record(
            record_id="harvard_microrobotics_synth",
            institution_group="harvard",
            lab_or_center="Harvard Microrobotics Lab",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Harvard Compliant Micro-Actuator Continuum Fixture",
            source_api="arxiv",
            identifier_type="arxiv_id",
            identifier_value="2403.00003",
            target_sibling_packages=("zoe-morphogenesis",),
            engineering_domain="soft_continuum_tensegrity",
            license_id="arXiv-OA",
            extracted_parameters={"q_ratio": -1.5},
        ),
        _make_record(
            record_id="harvard_wyss_soft_synth",
            institution_group="harvard",
            lab_or_center="Harvard Wyss Institute",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Harvard Wyss Programmable Soft Matter Fixture",
            source_api="pubmed",
            identifier_type="pmid",
            identifier_value="99000002",
            target_sibling_packages=("zoe-morphogenesis", "zoe-cephalopod-embodiment"),
            engineering_domain="soft_continuum_tensegrity",
            license_id="PubMed-OA-Index",
            extracted_parameters={"max_contact_n": 3.0},
        ),
        # Caltech (3)
        _make_record(
            record_id="caltech_bioinspired_morph_synth",
            institution_group="caltech",
            lab_or_center="Caltech Bioinspired Engineering",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Caltech Bioinspired Morphing Mechanics Fixture",
            source_api="openalex",
            identifier_type="doi",
            identifier_value="10.9999/odyssey.caltech.001",
            target_sibling_packages=("zoe-morphogenesis",),
            engineering_domain="bioinspired_metacog",
            license_id="CC-BY-4.0",
            extracted_parameters={"kloster_tau": 0.58},
        ),
        _make_record(
            record_id="caltech_cast_control_synth",
            institution_group="caltech",
            lab_or_center="Caltech CAST",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Caltech CAST Lyapunov Stability Control Fixture",
            source_api="arxiv",
            identifier_type="arxiv_id",
            identifier_value="2404.00004",
            target_sibling_packages=("zoe-morphogenesis", "dorothy-brain-observatory"),
            engineering_domain="bioinspired_metacog",
            license_id="arXiv-OA",
            extracted_parameters={"snr_min": 4.0},
        ),
        _make_record(
            record_id="caltech_chen_neuro_synth",
            institution_group="caltech",
            lab_or_center="Caltech T and C Chen Institute for Neuroscience",
            frontier_cluster=None,
            artifact_kind="paper",
            title="Synthetic Caltech Neural Dynamics MNI152 Fixture",
            source_api="pubmed",
            identifier_type="pmid",
            identifier_value="99000003",
            target_sibling_packages=("dorothy-brain-observatory",),
            engineering_domain="bioinspired_metacog",
            license_id="PubMed-OA-Index",
            extracted_parameters={"mni_span_mm": [137.01, 174.34, 128.43]},
        ),
        # Global Frontier (5 covering all 5 frontier clusters)
        _make_record(
            record_id="frontier_berkeley_bair_synth",
            institution_group="global_frontier",
            lab_or_center="UC Berkeley BAIR / AUTOLAB",
            frontier_cluster="uc_berkeley_bair_autolab",
            artifact_kind="framework",
            title="Synthetic Berkeley BAIR Visuomotor Adaptation Fixture",
            source_api="arxiv",
            identifier_type="arxiv_id",
            identifier_value="2405.00005",
            target_sibling_packages=("components/zoe-guided-vision",),
            engineering_domain="tactile_vision_neuromorphic",
            license_id="arXiv-OA",
            extracted_parameters={"alpha_ema": 0.25},
        ),
        _make_record(
            record_id="frontier_cmu_eskin_synth",
            institution_group="global_frontier",
            lab_or_center="CMU Robotics Institute",
            frontier_cluster="cmu_robotics_eskin",
            artifact_kind="paper",
            title="Synthetic CMU Tactile E-Skin Hysteresis Fixture",
            source_api="openalex",
            identifier_type="doi",
            identifier_value="10.9999/odyssey.cmu.001",
            target_sibling_packages=("components/zoe-guided-vision", "zoe-morphogenesis"),
            engineering_domain="tactile_vision_neuromorphic",
            license_id="CC-BY-4.0",
            extracted_parameters={"enter_threshold": 0.55, "exit_threshold": 0.35},
        ),
        _make_record(
            record_id="frontier_eth_rsl_synth",
            institution_group="global_frontier",
            lab_or_center="ETH Zurich Robotic Systems Lab",
            frontier_cluster="eth_zurich_rsl",
            artifact_kind="framework",
            title="Synthetic ETH Zurich RSL Compliant Locomotion Fixture",
            source_api="github",
            identifier_type="github_repo",
            identifier_value="synth-ethz/rsl-fixture",
            target_sibling_packages=("zoe-morphogenesis",),
            engineering_domain="tactile_vision_neuromorphic",
            license_id="BSD-3-Clause",
            extracted_parameters={"impedance_stiffness": 1.25},
        ),
        _make_record(
            record_id="frontier_jhu_allen_synth",
            institution_group="global_frontier",
            lab_or_center="Johns Hopkins / Allen Brain Atlas",
            frontier_cluster="jhu_allen_brain",
            artifact_kind="dataset",
            title="Synthetic JHU Allen Brain Parcellation Fixture",
            source_api="pubmed",
            identifier_type="pmid",
            identifier_value="99000004",
            target_sibling_packages=("dorothy-brain-observatory",),
            engineering_domain="tactile_vision_neuromorphic",
            license_id="PubMed-OA-Index",
            extracted_parameters={"cortex_vertices": 81924},
        ),
        _make_record(
            record_id="frontier_oxcam_neuro_synth",
            institution_group="global_frontier",
            lab_or_center="Oxford / Cambridge Neuromorphic Neurobiology",
            frontier_cluster="oxford_cambridge_neuro",
            artifact_kind="paper",
            title="Synthetic Oxford Cambridge Neuromorphic Event Sparsity Fixture",
            source_api="crossref",
            identifier_type="doi",
            identifier_value="10.9999/odyssey.oxcam.001",
            target_sibling_packages=("components/zoe-guided-vision", "dorothy-brain-observatory"),
            engineering_domain="tactile_vision_neuromorphic",
            license_id="CC-BY-4.0",
            extracted_parameters={"event_sparsity": 0.88},
        ),
    ]
    sorted_recs = tuple(sorted(raw, key=lambda r: (r.institution_group, r.record_id)))
    return sorted_recs


@pytest.fixture
def synthetic_records() -> tuple[ResearchArtifactRecord, ...]:
    return build_synthetic_records()


@pytest.fixture
def synthetic_snapshot(
    synthetic_records: tuple[ResearchArtifactRecord, ...],
) -> HarvestSnapshot:
    return HarvestSnapshot(
        contract_id=CONTRACT_ID,
        schema_version=SCHEMA_VERSION,
        harvested_at_utc=_FETCHED_AT,
        constitutional_flags=constitutional_flags_dict(),
        council_roles=council_roles_dict(),
        institution_groups_covered=tuple(sorted(INSTITUTION_GROUPS)),
        frontier_clusters_covered=tuple(sorted(FRONTIER_CLUSTERS)),
        source_apis_used=tuple(sorted(SOURCE_APIS)),
        record_count=len(synthetic_records),
        records=synthetic_records,
        provenance=None,
    )


@pytest.fixture
def sealed_cache_dir(
    tmp_path: Path, synthetic_snapshot: HarvestSnapshot
) -> Path:
    data_dir = tmp_path / "data"
    save_verified_snapshot(synthetic_snapshot, data_dir)
    return data_dir
