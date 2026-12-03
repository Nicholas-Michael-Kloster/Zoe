"""Optional CadQuery B-Rep STEP export recipe for Zoe Morphogenesis (zoe-morphogenesis/v1).

Run only in an environment where cadquery / OCCT is installed:
    python3 cadquery_step_recipe.py --out zoe_morphogenesis_4d.step
"""

from __future__ import annotations

import argparse
from pathlib import Path

STAGE = 3
STAGE_T = 1.000000
STIMULUS_PHI = 0.738500
THORAX_RADIUS_MM = 68.840200
CRANIAL_SCALE = 1.000000


def build_step_assembly(out_step: Path) -> Path:
    import cadquery as cq  # type: ignore

    assy = cq.Assembly()
    cranial = (
        cq.Workplane("XY")
        .transformed(offset=(0.0, 0.0, 115.0 * 1.000000 * CRANIAL_SCALE))
        .sphere(38.0 * 1.000000 * CRANIAL_SCALE)
    )
    thorax = (
        cq.Workplane("XY")
        .circle(THORAX_RADIUS_MM)
        .circle(max(12.0, THORAX_RADIUS_MM - 4.2 * 1.000000))
        .extrude(84.0 * 1.000000, both=True)
    )
    resonator = (
        cq.Workplane("XY")
        .transformed(offset=(0.0, 0.0, 64.0 * 1.000000))
        .circle(33.5 * 1.000000)
        .circle(24.5 * 1.000000)
        .extrude(8.0 * 1.000000, both=True)
    )
    assy.add(cranial, name="cranial_sensor_bay", color=cq.Color("#94A3B8"))
    assy.add(thorax, name="auxetic_4d_thorax_shell", color=cq.Color("#F43F5E"))
    assy.add(resonator, name="acoustic_resonator_44", color=cq.Color("#18B8BF"))
    out_step.parent.mkdir(parents=True, exist_ok=True)
    assy.save(str(out_step))
    return out_step


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional CadQuery STEP export for Zoe Morphogenesis")
    parser.add_argument("--out", type=Path, default=Path("zoe_morphogenesis_4d.step"))
    args = parser.parse_args()
    build_step_assembly(args.out)


if __name__ == "__main__":
    main()
