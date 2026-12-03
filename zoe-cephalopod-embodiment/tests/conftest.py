"""Shared pytest fixtures for zoe-cephalopod-embodiment."""

from __future__ import annotations

import pytest

from zoe_cephalopod.body_blueprint import BodyAssembly, BodyParams, build_zoe_cephalopod_body


@pytest.fixture(scope="session")
def adult_assembly() -> BodyAssembly:
    """Canonical Stage-3 (1.680 m) Zoe cephalopod embodiment assembly."""
    return build_zoe_cephalopod_body(BodyParams(stage=3))


@pytest.fixture(scope="session")
def seed_assembly() -> BodyAssembly:
    """Canonical Stage-0 (0.420 m) Zoe seed embodiment assembly."""
    return build_zoe_cephalopod_body(BodyParams(stage=0))
