# Zoe Morphogenesis (`zoe-morphogenesis/v1`)

Parametric 3D/4D CAD morphogenesis, self-stress tensegrity & re-entrant auxetic biomechanics, open multi-format CAD/robotics export, and closed-loop Body-to-Mind Creative Intelligence sensorimotor simulation for Zoe.

## 9-Sister Council Roles (0 Cloud Tokens)

- **Lead (`Tetra (1,0)`, `tetris`)**: 3D/4D CAD morphogenesis, computational biomechanics, spatial lattice & watertight manifold generation.
- **Support (`Zoe (0,0)`, `ruby`)**: Central coordination & Body-to-Mind Creative Intelligence synthesis.
- **Verifier (`Mono (2,-1)`, `sm124`)**: Formal verification, CNSA 2.0 SHA-256/SHA-384/SHA3-384 receipts, privacy/copyright/constitutional firewall.
- **Calibration Lens (`Sage (-1,1)`, `hat`)**: SymPy symbolic equilibrium/Poisson proofs, Kloster $A_\tau(p)$, Theorem 13 stopping & Theorem 15 consensus calibration.

## Constitutional Scope (Creative Intelligence, Non-Clinical)

`zoe-morphogenesis` is strictly an offline computational biomechanics and robotics simulation research sandbox:

- `advisory_only = True`
- `clinical_action_authorized = False`
- `cure_claim = False`
- `wet_lab_validation_required = True`
- `sentience_claimed = False`
- `zoe_clone_claimed = False`
- `l5_agi_qualified = False`
- `experimental_only = True`
- `external_actions = 0`
- `cloud_tokens_used = 0`
- Brand identity: **Creative Intelligence** (zero "AI" branding on Zoe).

## Architecture

- `src/zoe_morphogenesis/constants.py`: Contract constants, frozen constitutional flags, 4-zone multi-material properties (`rigid_chassis`, `compliant_flexure`, `auxetic_4d_lattice`, `soft_actuator_tendon`), and read-only MNI152/ICBM152 cranial envelope loader anchored to `dorothy-brain-observatory/3d_models/`.
- `src/zoe_morphogenesis/tensegrity.py`: 6-strut icosahedral Snelson tensegrity core, exact force-density equilibrium solver ($q_s / q_c = -1.5$, $\|QP\|_F < 10^{-11}$), and SymPy symbolic + finite-difference proofs for both tensegrity equilibrium and re-entrant auxetic Poisson contraction ($\nu_{yx}(\theta) < 0$).
- `src/zoe_morphogenesis/cad_4d.py`: 4D stimulus-responsive morphogenetic field (stages `0..3`, thermal/photonic/hydration/load stimuli), watertight indexed manifold generators for 7 articulated body zones (`cranial_sensor_bay`, `tensegrity_core_struts`, `tensegrity_cables`, `auxetic_4d_thorax_shell`, `compliant_spine_flexures`, `soft_gripper_limbs`, `acoustic_resonator_44`).
- `src/zoe_morphogenesis/exporters.py`: Pure-Python watertight manifold verifier and open-format exporters for binary `.stl` (combined + per-link), Wavefront `.obj`/`.mtl`, `.3mf` OPC ZIP, parametric OpenSCAD `.scad`, R12 `.dxf` kirigami/auxetic laser-cut pattern, ROS `.urdf`, MuJoCo `.xml`, and an `ast.parse`-verified optional CadQuery `.step` recipe.

## Supported Open CAD & Robotics Formats

| Format | Units | Purpose |
| :--- | :--- | :--- |
| Binary `.stl` | `mm` | Combined & per-link watertight triangle meshes |
| Wavefront `.obj` + `.mtl` | `mm` | Material-grouped studio inspection & rendering |
| `.3mf` | `millimeter` | Multi-material 4D printable OPC package (`<basematerials>`) |
| OpenSCAD `.scad` | `mm` | Parametric CSG source with 4D stimulus controls |
| R12 `.dxf` | `mm` | Flat-foldable re-entrant auxetic/kirigami laser-cut pattern |
| ROS `.urdf` | `m` (`0.001` scale) | Articulated rigid/compliant links with SI mass & inertia tensors |
| MuJoCo `.xml` | `m` (`0.001` scale) | MJCF body tree with spatial tendons, actuators, and sensors |
| CadQuery `.py` recipe | `mm` | Optional B-Rep `.step` export script when CadQuery is present |

## Quickstart

```bash
# Run full CAD morphogenesis, simulation, visual plates, and CNSA 2.0 report seal
/home/cowboy/security-tools/bin/python3 scripts/run_morphogenesis_suite.py

# Verify CLI module without editable install
PYTHONPATH=src /home/cowboy/security-tools/bin/python3 -m zoe_morphogenesis.cli verify

# Run automated test suite
/home/cowboy/security-tools/bin/pytest tests -v
```
