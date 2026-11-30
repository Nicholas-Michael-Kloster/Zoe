"""Zoe Singularity — non-invasive unified observatory & entry-point core."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from .audit import run_doctor, run_verify
from .catalog import (
    ARTLINE_STUDIOS,
    COLORS,
    GITHUB_PAGES_REPOS,
    PROTECTED_PATHS,
    ROOMS_CATALOG,
    SISTERS,
    WORKSTREAMS_CATALOG,
)
from .constitution import (
    CONSTITUTIONAL_METADATA,
    assert_not_protected_path,
    get_constitutional_metadata,
    is_protected_path,
    scan_text_for_prohibited_claims,
)
from .discovery import (
    build_map_payload,
    build_sisters_roster,
    build_snapshot,
    discover_artline,
    discover_decks,
    discover_os_units,
    discover_pages,
    discover_rooms,
    discover_roundtable,
    discover_workstreams,
    normalize_snapshot_for_wire,
    scan_live_agy_ptys,
)
from .launcher import (
    LaunchValidationError,
    UnknownLaunchTargetError,
    build_launch_catalog,
    execute_launch,
    list_launch_targets,
)
from .prober import (
    MONITORED_PORTS,
    MONITORED_SYSTEMD_UNITS,
    PORT_SPECS,
    probe_adb_devices,
    probe_all_ports,
    probe_port,
    probe_systemd_unit,
    probe_systemd_units,
)

__version__ = "0.1.0"
__app_name__ = "zoe_singularity"

__all__ = [
    "ARTLINE_STUDIOS",
    "COLORS",
    "CONSTITUTIONAL_METADATA",
    "GITHUB_PAGES_REPOS",
    "LaunchValidationError",
    "MONITORED_PORTS",
    "MONITORED_SYSTEMD_UNITS",
    "PORT_SPECS",
    "PROTECTED_PATHS",
    "ROOMS_CATALOG",
    "SISTERS",
    "UnknownLaunchTargetError",
    "WORKSTREAMS_CATALOG",
    "__app_name__",
    "__version__",
    "assert_not_protected_path",
    "build_launch_catalog",
    "build_map_payload",
    "build_sisters_roster",
    "build_snapshot",
    "discover_artline",
    "discover_decks",
    "discover_os_units",
    "discover_pages",
    "discover_rooms",
    "discover_roundtable",
    "discover_workstreams",
    "execute_launch",
    "get_constitutional_metadata",
    "is_protected_path",
    "list_launch_targets",
    "normalize_snapshot_for_wire",
    "probe_adb_devices",
    "probe_all_ports",
    "probe_port",
    "probe_systemd_unit",
    "probe_systemd_units",
    "run_doctor",
    "run_verify",
    "scan_live_agy_ptys",
    "scan_text_for_prohibited_claims",
]
