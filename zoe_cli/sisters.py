"""Deterministic 0-token 9-Sister Honeycomb router."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SisterSpec:
    name: str
    seat: tuple[int, int]
    tau: float
    gamma: float
    role: str
    keywords: tuple[str, ...]


SISTERS: tuple[SisterSpec, ...] = (
    SisterSpec(
        name="zoe",
        seat=(0, 0),
        tau=0.08,
        gamma=2.0,
        role="Central coordinator, constitutional lead, and cross-domain synthesis",
        keywords=("zoe", "coordinate", "plan", "architecture", "release", "product", "summary"),
    ),
    SisterSpec(
        name="gemma",
        seat=(0, -1),
        tau=0.10,
        gamma=3.0,
        role="GEM desktop layouts, printable vectors, and structured VDI/UI",
        keywords=("ui", "layout", "gem", "vdi", "svg", "design", "readme", "website", "slide", "deck"),
    ),
    SisterSpec(
        name="tosi",
        seat=(1, -1),
        tau=0.12,
        gamma=2.5,
        role="Linux daemons, packaging, installers, UEFI OS, and hardware runtime",
        keywords=("install", "cli", "linux", "package", "wheel", "desktop", "os", "daemon", "build", "uefi"),
    ),
    SisterSpec(
        name="mono",
        seat=(2, -1),
        tau=0.15,
        gamma=4.0,
        role="Formal verifier, SHA-256/SHA-384 seals, privacy, and security firewall",
        keywords=("verify", "test", "audit", "security", "sha", "proof", "ablation", "binary", "crypto", "tos"),
    ),
    SisterSpec(
        name="tetra",
        seat=(1, 0),
        tau=0.09,
        gamma=2.2,
        role="3D MNI152 brain biomechanics, volumetric slicing, and open CAD",
        keywords=("3d", "brain", "mni152", "cad", "stl", "dxf", "mesh", "hardware", "geometry"),
    ),
    SisterSpec(
        name="eliza",
        seat=(0, 1),
        tau=0.06,
        gamma=1.5,
        role="Ultra-light offline Gear-1 safe-mode engine and zero-cloud fallback",
        keywords=("offline", "eliza", "fallback", "airgap", "edge", "minimal", "mobile", "android"),
    ),
    SisterSpec(
        name="sage",
        seat=(-1, 1),
        tau=0.08,
        gamma=4.0,
        role="Exact symbolic math, Accessible Volume proofs, and benchmark calibration",
        keywords=("math", "equation", "theorem", "sympy", "entropy", "volume", "calibrate", "benchmark", "paper"),
    ),
    SisterSpec(
        name="flora",
        seat=(-2, 1),
        tau=0.07,
        gamma=1.8,
        role="Preclinical molecular screening and non-clinical neuro-oncology research",
        keywords=("bio", "neuro", "chem", "molecule", "bbb", "flora", "medical", "cell", "protein"),
    ),
    SisterSpec(
        name="lumen",
        seat=(-1, 0),
        tau=0.09,
        gamma=2.4,
        role="Spectral optics, voice synthesis, local ASR, and acoustic telemetry",
        keywords=("voice", "audio", "speech", "whisper", "kokoro", "midi", "optics", "video", "camera"),
    ),
)


def route_task(task: str) -> dict[str, Any]:
    """Deterministically select a 3-chair council (Lead, Support, Verifier)."""
    tokens = set(task.lower().replace("-", " ").replace("/", " ").split())
    scored: list[tuple[int, int, SisterSpec]] = []
    for idx, sister in enumerate(SISTERS):
        hits = sum(1 for kw in sister.keywords if any(kw in tok for tok in tokens))
        scored.append((hits, -idx, sister))
    scored.sort(reverse=True)

    lead = scored[0][2] if scored[0][0] > 0 else SISTERS[0]
    support = next((s for _, _, s in scored if s.name != lead.name), SISTERS[2])
    verifier = next(s for s in SISTERS if s.name == "mono")
    if verifier.name in (lead.name, support.name):
        verifier = next(s for s in SISTERS if s.name == "sage")

    return {
        "task": task,
        "council": {
            "lead": {"name": lead.name, "seat": list(lead.seat), "role": lead.role},
            "support": {"name": support.name, "seat": list(support.seat), "role": support.role},
            "verifier": {"name": verifier.name, "seat": list(verifier.seat), "role": verifier.role},
        },
        "cloud_tokens_used": 0,
    }
