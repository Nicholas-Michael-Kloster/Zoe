"""Shared pytest fixtures for zoe-atelier-cgi."""

from __future__ import annotations

import pytest

from zoe_atelier_cgi import PoseState, load_morphogenesis_bundle


@pytest.fixture(scope="session")
def morphogenesis_bundle():
    """Load real read-only zoe-morphogenesis artifacts once per test session."""
    return load_morphogenesis_bundle()


@pytest.fixture(scope="session")
def fallback_bundle(tmp_path_factory):
    """Build deterministic fallback bundle when source directory does not exist."""
    missing = tmp_path_factory.mktemp("missing_morpho") / "nonexistent"
    return load_morphogenesis_bundle(missing)


@pytest.fixture(scope="session")
def neutral_pose() -> PoseState:
    return PoseState.from_preset("vitruvian_neutral")


@pytest.fixture(scope="session")
def contrapposto_pose() -> PoseState:
    return PoseState.from_preset("contrapposto_flex")


@pytest.fixture(scope="session")
def dynamic_pose() -> PoseState:
    return PoseState.from_preset("dynamic_reach")
