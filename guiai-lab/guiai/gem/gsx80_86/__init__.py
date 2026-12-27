"""Clean-room Digital Research / GSS GSX-80 & GSX-86 Virtual Device Interface Suite.

Implements an original, specification-grounded clean-room runtime covering all
10 architectural layers of GSX-80 and GSX-86 (GDOS trap dispatch, GKS Level 0a
automaton, 16-bit exact MulDiv NDC geometry, Hershey vector stroke fonts, 45
hardware driver families with 5 live backends, GSS-Plot & DR Graph charting,
Access-10 Tektronix 4010/4014 emulation, CP/M .PRL/.CMD/UNRUN/OMF binary
analyzers, and a Halbwachs synchronous verification wrapper with C99 FFI).

Zero proprietary Digital Research or Graphic Software Systems source code or
binaries are contained in this package.
"""

from __future__ import annotations

CONSTITUTIONAL_INVARIANTS: dict[str, bool] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

__all__ = [
    "CONSTITUTIONAL_INVARIANTS",
    "muldiv",
    "gdos",
    "gks_kernel",
    "hershey",
    "drivers",
    "plot_graph",
    "access10",
    "cpm_tools",
    "halbwachs_guard",
]
