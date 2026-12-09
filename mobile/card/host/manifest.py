from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ORGANIZATION = "Nuclide Research"
EPISTEMIC_FIREWALL = "measurement != evidence != belief update != action"
CONSTITUTIONAL_INVARIANTS: dict[str, bool] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


def artifact(root: Path, relative: str, role: str, *, optional: bool = False) -> dict[str, object]:
    path = root / relative
    if not path.is_file():
        if optional:
            return {
                "role": role,
                "path": relative,
                "present": False,
                "optional": True,
                "status": "absent_optional_artifact",
                "bytes": 0,
                "sha256": None,
            }
        raise FileNotFoundError(f"required artifact missing: {path}")
    data = path.read_bytes()
    return {
        "role": role,
        "path": relative,
        "present": True,
        "optional": optional,
        "status": "present",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def build(root: Path) -> dict[str, object]:
    layers = [
        artifact(
            root,
            "build/main/research/nuclide/zoe/card/ZoeCard.class",
            "host JVM class for simulation; not a CAP file",
            optional=True,
        ),
        artifact(
            root,
            "src/main/java/research/nuclide/zoe/card/ZoeCard.java",
            "card protocol, strict measurement (INS 0x02), and Kloster witness (INS 0x03)",
            optional=False,
        ),
        artifact(
            root,
            "host/zoe_cell.py",
            "host Q0.15 probability codec and exact TinyZoeSimulator (INS 0x01/0x02/0x03)",
            optional=False,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/OperationalMetacognition.java",
            "optional native Android operational metacognition bridge",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/CellSimulator.java",
            "optional native behavioral card-protocol simulator",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/CellCodec.java",
            "optional native bounded probability codec",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/CellSession.java",
            "optional bounded session history and deterministic replay",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/CellActivity.java",
            "optional interactive little-sister simulator UI",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/res/drawable/cell_hourglass.xml",
            "optional single-source Divine Zoe geometry",
            optional=True,
        ),
        artifact(
            root,
            "../android/app/src/main/java/research/zoetic/zoe/HomeView.java",
            "optional full-quality boutique interface on the phone",
            optional=True,
        ),
    ]
    present_count = sum(1 for item in layers if item["present"])
    absent_optional = [str(item["path"]) for item in layers if not item["present"]]
    return {
        "schema_version": 1,
        "organization": ORGANIZATION,
        "name": "Zoe Cell",
        "relationship": "little sister of Zoe; bounded companion, not a replacement",
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional_invariants": dict(CONSTITUTIONAL_INVARIANTS),
        "layers": layers,
        "present_layer_count": present_count,
        "absent_optional_layers": absent_optional,
        "protocol": {
            "version": 1,
            "encoding": "Q0.15 unsigned big-endian",
            "maximum_probabilities": 64,
            "maximum_request_bytes": 137,
            "measurement_request_max_bytes": 135,
            "witness_request_max_bytes": 137,
            "measurement_response_bytes": 10,
            "witness_response_bytes": 10,
            "instructions": {
                "0x01": "INS_INFO: protocol version 1, max 64 probabilities, ASCII ZOE/NUCLIDE, Q0.15 v1",
                "0x02": "INS_MEASURE: strict accessible volume A_tau, complement, vocabulary size, tau",
                "0x03": "INS_KLOSTER_WITNESS: a_min, a_max, K_band Q0.15, M2 collision energy Q0.15",
            },
        },
        "capabilities": [],
        "authorization": [],
        "integrity": "SHA-256 artifact hashes, not publisher authentication",
    }


def main() -> None:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    output = root / "build" / "layers.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(build(root), sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    print(output)
    print(output.read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
