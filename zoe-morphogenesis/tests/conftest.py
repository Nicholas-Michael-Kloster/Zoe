"""Pytest configuration and shared fixtures for zoe-morphogenesis black-box tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_DIR.parent
SRC_DIR = PACKAGE_ROOT / "src"
REPO_ROOT = PACKAGE_ROOT.parent

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Return the zoe-monorepo root path."""
    return REPO_ROOT


@pytest.fixture(scope="session")
def package_root() -> Path:
    """Return the zoe-morphogenesis package root path."""
    return PACKAGE_ROOT


@pytest.fixture(scope="session")
def dorothy_envelope():
    """Load the Dorothy MNI152 cranial envelope (or deterministic fallback)."""
    from zoe_morphogenesis.constants import load_dorothy_cranial_envelope

    return load_dorothy_cranial_envelope(REPO_ROOT)


@pytest.fixture
def default_params():
    """Return baseline developmental stage-0 MorphogenesisParams."""
    from zoe_morphogenesis.cad_4d import MorphogenesisParams

    return MorphogenesisParams()


@pytest.fixture
def morphed_params():
    """Return activated stage-3 MorphogenesisParams for 4D delta testing."""
    from zoe_morphogenesis.cad_4d import MorphogenesisParams

    return MorphogenesisParams(
        stage=3,
        stage_t=1.0,
        stimulus_thermal=0.85,
        stimulus_photonic=0.75,
        stimulus_hydration=0.65,
        stimulus_load_n=2.0,
        cranial_scale=1.0,
        seed=42,
    )


@pytest.fixture
def export_dir(tmp_path: Path) -> Path:
    """Return an isolated temporary directory for CAD/robotics exports."""
    out = tmp_path / "exports"
    out.mkdir(parents=True, exist_ok=True)
    return out
