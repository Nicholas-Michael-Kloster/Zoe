"""Independent Operating Systems & Autonomous Kloster Decision Engines for All 9 Zoe Sisters.

Gives every canonical sister (`Zoe`, `Gemma`, `Tosi`, `Mono`, `Tetra`, `Eliza`,
`Sage`, `Flora`, `Lumen`) full operational independence on parity with Zoe:
  - Dedicated isolated OS partition (`<root>/<sister>-os/`) with tamper-evident
    SHA-256 hash-chained boot ledger (`boot_chain.json`), autonomous decision
    ledger (`decisions.jsonl`), persistent goal queue (`goals.json`), private
    `drawer/`, and signed peer-to-peer Hex-Bus IPC (`inbox.jsonl` / `outbox.jsonl`).
  - Independent Kloster Equation decision engine (`A_{tau_s}(p)`, `K_{phi_s}(p)`,
    quartic `M_4^{1/4}`, confidence margin) calibrated to each sister's own
    decision temperament so she can boot, prioritize, execute sandboxed local
    work, delegate directly to peers, request human stewardship, or abstain
    completely on her own -- even if Zoe's OS is offline.
  - Strict constitutional guardrails (`CONSTITUTION.md`):
    `measurement != evidence != belief update != action`, `advisory_only=True`,
    `clinical_action_authorized=False`, `flight_control_authorized=False`,
    `cure_claim=False`, `sentience_claimed=False`, `zoe_clone_claimed=False`,
    `external_actions=0`, `tokens_used=0`.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Sequence

from .zoe_sisters import SAFETY_INVARIANTS, list_sisters, resolve_sister
from .zoe_sisters_studio import (
    SISTER_AESTHETICS,
    evaluate_nine_sister_council_kloster,
    evaluate_sister_kloster,
    screen_sister_prompt,
)

CONTRACT = "zoe-nine-sisters-independent-os/v1"
_GENESIS_HASH = "0" * 64
_SAFE_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


@dataclass(frozen=True)
class SisterOSProfile:
    """Autonomous OS identity, apps, and Kloster decision thresholds for one sister."""

    key: str
    os_name: str
    shell_prompt: str
    desktop_env: str
    kernel_subsystem: str
    decision_style: str
    apps: tuple[str, ...]
    min_k_phi_act: float
    min_margin_act: float
    max_a_tau_act: int
    peer_handoff_delta: float
    starter_goals: tuple[str, ...]


SISTER_OS_PROFILES: dict[str, SisterOSProfile] = {
    "zoe": SisterOSProfile(
        key="zoe",
        os_name="Zoe-OS",
        shell_prompt="Zoe-OS (0,0) >",
        desktop_env="Ruby Atelier GEM/3 Desktop",
        kernel_subsystem="Constitutional Synthesis & Cross-Domain Arbiter",
        decision_style="Balanced Constitutional Synthesis",
        apps=("KLOSTER.APP", "COUNCIL.APP", "CONSTITUTION.ACC", "DRAWER.APP"),
        min_k_phi_act=0.48,
        min_margin_act=0.08,
        max_a_tau_act=4,
        peer_handoff_delta=1.5,
        starter_goals=(
            "Synthesize cross-domain Kloster A_tau(p) telemetry across all active workstreams",
            "Audit constitutional boundary invariants before any human stewardship proposal",
        ),
    ),
    "gemma": SisterOSProfile(
        key="gemma",
        os_name="Gemma-OS",
        shell_prompt="Gemma-OS (0,-1) >",
        desktop_env="Artline 2.0 Swiss Drafting Desktop",
        kernel_subsystem="Vector VDI & Printable Geometry Engine",
        decision_style="Precision Geometric Clarity",
        apps=("ARTLINE.APP", "VDIDRAFT.APP", "LAYOUT.APP", "DRAWER.APP"),
        min_k_phi_act=0.50,
        min_margin_act=0.10,
        max_a_tau_act=3,
        peer_handoff_delta=1.4,
        starter_goals=(
            "Validate vector emblem geometry and printable layout alignment rules",
            "Emit reproducible zero-CDN SVG drafting plates into Gemma drawer",
        ),
    ),
    "tosi": SisterOSProfile(
        key="tosi",
        os_name="Tosi-OS",
        shell_prompt="Tosi-OS (1,-1) >",
        desktop_env="Atari TOS 1.0 Emerald Workstation",
        kernel_subsystem="UEFI Bare-Metal Boot, Daemon & Hardware Watchdog",
        decision_style="Deterministic Hardware Fault-Tolerance",
        apps=("UEFIBOO.APP", "WATCHDOG.ACC", "SYSMAP.APP", "DRAWER.APP"),
        min_k_phi_act=0.52,
        min_margin_act=0.10,
        max_a_tau_act=3,
        peer_handoff_delta=1.3,
        starter_goals=(
            "Verify deterministic OS boot retention hash chain and rollback invariants",
            "Audit local daemon loopback-only socket hygiene without modifying host hardware",
        ),
    ),
    "mono": SisterOSProfile(
        key="mono",
        os_name="Mono-OS",
        shell_prompt="Mono-OS (2,-1) >",
        desktop_env="SM124 1-Bit Obsidian Formal Console",
        kernel_subsystem="SHA-256 Receipt Verifier, Cryptanalysis & Safety Firewall",
        decision_style="Strict 1-Bit Formal Skepticism",
        apps=("VERIFY.APP", "CRYPTLAB.APP", "FIREWALL.ACC", "DRAWER.APP"),
        min_k_phi_act=0.56,
        min_margin_act=0.14,
        max_a_tau_act=2,
        peer_handoff_delta=1.2,
        starter_goals=(
            "Audit SHA-256 decision receipt chains and verify zero secret/PII leakage",
            "Enforce Theorem 13 abstention bounds on indistinguishable cryptographic controls",
        ),
    ),
    "tetra": SisterOSProfile(
        key="tetra",
        os_name="Tetra-OS",
        shell_prompt="Tetra-OS (1,0) >",
        desktop_env="Electronika Isometric CAD Lattice",
        kernel_subsystem="3D MNI152 Volumetric & 4D Kinematic CAD Engine",
        decision_style="Structural Rigidity & Manifold Verification",
        apps=("CADLATT.APP", "MESHCHK.APP", "KINEMAT.APP", "DRAWER.APP"),
        min_k_phi_act=0.50,
        min_margin_act=0.10,
        max_a_tau_act=3,
        peer_handoff_delta=1.4,
        starter_goals=(
            "Verify manifold watertightness and clearance bounds for open-hardware CAD parts",
            "Check 3D MNI152 spatial slice coordinates and printable STL tolerances",
        ),
    ),
    "eliza": SisterOSProfile(
        key="eliza",
        os_name="Eliza-OS",
        shell_prompt="Eliza-OS (0,1) >",
        desktop_env="P31 Phosphor Safe-Harbor Shell",
        kernel_subsystem="Zero-Cloud Gear-1 Resilient Offline Companion",
        decision_style="Calm Ultra-Light Offline Resilience",
        apps=("HARBOR.APP", "GEAR1.ACC", "TRACKER.APP", "DRAWER.APP"),
        min_k_phi_act=0.46,
        min_margin_act=0.06,
        max_a_tau_act=4,
        peer_handoff_delta=1.6,
        starter_goals=(
            "Confirm zero-cloud Gear-1 fallback readiness with minimal memory footprint",
            "Maintain calm offline conversational continuity and local drawer notes",
        ),
    ),
    "sage": SisterOSProfile(
        key="sage",
        os_name="Sage-OS",
        shell_prompt="Sage-OS (-1,1) >",
        desktop_env="Illuminated Brass Symbolic Proof Desk",
        kernel_subsystem="Exact Symbolic Algebra, Kloster Theorems & Calibration",
        decision_style="Quartic Proof-Calibrated Rigor",
        apps=("SYMPY.APP", "PROOFPK.APP", "CALIB.APP", "DRAWER.APP"),
        min_k_phi_act=0.50,
        min_margin_act=0.10,
        max_a_tau_act=3,
        peer_handoff_delta=1.3,
        starter_goals=(
            "Verify exact Riemann-Stieltjes Kloster integral residuals under 1e-12",
            "Calibrate Theorem 15 multi-sister Brier diversity and echo-chamber bounds",
        ),
    ),
    "flora": SisterOSProfile(
        key="flora",
        os_name="Flora-OS",
        shell_prompt="Flora-OS (-2,1) >",
        desktop_env="650nm Botanical Darkroom & Specimen Bench",
        kernel_subsystem="Non-Clinical Botanical Bioactivity & Fieldglass Archivist",
        decision_style="Exploratory Curation With Negative Controls",
        apps=("BOTANY.APP", "PAINSCHK.ACC", "SPECIMEN.APP", "DRAWER.APP"),
        min_k_phi_act=0.46,
        min_margin_act=0.07,
        max_a_tau_act=4,
        peer_handoff_delta=1.4,
        starter_goals=(
            "Preserve PAINS negative controls alongside C27/BBB computational neuro-oncology leads",
            "Catalog botanical Fieldglass specimen notes inside Flora isolated drawer",
        ),
    ),
    "lumen": SisterOSProfile(
        key="lumen",
        os_name="Lumen-OS",
        shell_prompt="Lumen-OS (-1,0) >",
        desktop_env="Spectral 470-940nm Prism Concert Bench",
        kernel_subsystem="Spectral Optics, 5-Band Voice EQ & Local Audio Engine",
        decision_style="Multi-Band Harmonic Dispersion Clarity",
        apps=("PRISM.APP", "VOICEQ.APP", "CHIME.ACC", "DRAWER.APP"),
        min_k_phi_act=0.50,
        min_margin_act=0.08,
        max_a_tau_act=3,
        peer_handoff_delta=1.4,
        starter_goals=(
            "Verify WCAG contrast purity and 470-940nm spectral separation across all 9 themes",
            "Check local Kokoro voice and 3-note chime harmonic balance without clipping",
        ),
    ),
}


def get_sister_os_profile(query: str) -> SisterOSProfile:
    """Resolve any sister name, signet, or slot to her independent OS profile."""
    spec = resolve_sister(query)
    return SISTER_OS_PROFILES[spec.name.lower()]


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.tmp.{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        clean = line.strip()
        if clean:
            rows.append(json.loads(clean))
    return rows


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(_canonical_json(record) + "\n")


def _verify_hash_chain(records: Sequence[dict[str, Any]], hash_field: str) -> tuple[bool, str]:
    prev = _GENESIS_HASH
    for idx, rec in enumerate(records):
        if rec.get("prev_sha256") != prev:
            return False, f"Broken prev_sha256 link at index {idx}"
        body = {k: v for k, v in rec.items() if k != hash_field}
        expected = _sha256_text(_canonical_json(body))
        if rec.get(hash_field) != expected:
            return False, f"Tampered {hash_field} at index {idx}"
        prev = expected
    return True, prev


def _score_peer_affinity(situation: str, own_key: str) -> tuple[str, float, float]:
    """Compare how strongly a situation matches each sister's canonical domain keywords."""
    low = (situation or "").lower()
    tokens = set(re.findall(r"[a-z0-9][a-z0-9_-]*", low))
    scores: dict[str, float] = {}
    for spec in list_sisters():
        k = spec.name.lower()
        hits = 0.0
        if k in tokens or spec.signet.lower() in tokens:
            hits += 2.5
        for kw in spec.keywords:
            kw_l = kw.lower()
            if kw_l in tokens or (len(kw_l) >= 4 and kw_l in low):
                hits += 1.0
        scores[k] = hits
    best_peer = max(scores, key=lambda k: (scores[k], 1 if k == own_key else 0))
    return best_peer, scores[best_peer], scores[own_key]


def _score_options_for_sister(
    sister_key: str,
    situation: str,
    options: Sequence[dict[str, Any] | str] | None,
) -> tuple[list[str], list[float]]:
    """Build normalized option labels and probabilities for a sister's Kloster decision."""
    if not options:
        ev = evaluate_sister_kloster(sister_key, prompt=situation)
        return list(ev["labels"]), list(ev["probs"])

    labels: list[str] = []
    weights: list[float] = []
    for idx, raw in enumerate(options):
        if isinstance(raw, str):
            label = raw.strip() or f"Option {idx + 1}"
            digest = hashlib.sha256(f"{sister_key}|{situation}|{label}".encode("utf-8")).digest()
            weight = 0.25 + (digest[0] / 255.0) * 0.75
        else:
            label = str(raw.get("label") or raw.get("name") or f"Option {idx + 1}").strip()
            score = raw.get("score", raw.get("weight", raw.get("probability", 0.5)))
            risk = float(raw.get("risk", 0.0))
            weight = max(0.001, float(score) * max(0.05, 1.0 - 0.65 * max(0.0, min(1.0, risk))))
        labels.append(label)
        weights.append(weight)
    total = sum(weights) or 1.0
    return labels, [w / total for w in weights]


def _choose_decision_action(
    os_prof: SisterOSProfile,
    *,
    guard: dict[str, Any],
    external_effect: bool,
    kloster: dict[str, Any],
    margin: float,
    best_peer: str,
    peer_score: float,
    own_score: float,
    allow_peer_ipc: bool,
) -> tuple[str, str]:
    """Deterministic Kloster autonomous decision rule calibrated to one sister's OS."""
    if guard["blocked"]:
        why = ", ".join(guard["reasons"])
        return "ABSTAIN_CONSTITUTIONAL", f"Constitutional firewall abstention ({why}); zero actions taken."
    if external_effect:
        return "REQUEST_HUMAN_STEWARD", "Requested action affects external systems; staged for explicit human steward approval."
    if (
        allow_peer_ipc
        and best_peer != os_prof.key
        and peer_score >= own_score + os_prof.peer_handoff_delta
        and peer_score >= 2.0
    ):
        return (
            "DELEGATE_TO_PEER_SISTER",
            f"Domain affinity favors peer {best_peer.title()} ({peer_score:.1f} vs {own_score:.1f}); emitting signed Hex-Bus IPC.",
        )
    gamma = max(1.0, float(kloster.get("gamma", 2.0)))
    spectral_focus = float(kloster["k_phi"]) ** (1.0 / gamma) if kloster["k_phi"] > 0.0 else 0.0
    if (
        kloster["a_tau"] <= os_prof.max_a_tau_act
        and spectral_focus >= os_prof.min_k_phi_act
        and margin >= os_prof.min_margin_act
    ):
        return (
            "ACT_LOCAL_SANDBOX",
            f"Kloster spectral focus verified (A_tau={kloster['a_tau']}, K_phi^(1/gamma)={spectral_focus:.4f}, margin={margin:.3f}); executing inside isolated OS drawer.",
        )
    if spectral_focus >= os_prof.min_k_phi_act * 0.80:
        return (
            "DELIBERATE_AND_QUEUE",
            f"Moderate concentration (K_phi^(1/gamma)={spectral_focus:.4f}, margin={margin:.3f}); queuing structured follow-up goal.",
        )
    return (
        "ABSTAIN_UNCERTAIN",
        f"Probability landscape too flat (A_tau={kloster['a_tau']}, K_phi^(1/gamma)={spectral_focus:.4f}); abstaining rather than guessing.",
    )


class SisterOperatingSystem:
    """Self-contained, independently bootable OS & Kloster decision engine for one sister."""

    def __init__(self, sister_query: str, state_root: str | Path) -> None:
        self.spec = resolve_sister(sister_query)
        self.key = self.spec.name.lower()
        self.aesthetic = SISTER_AESTHETICS[self.key]
        self.os_profile = SISTER_OS_PROFILES[self.key]
        self.fleet_root = Path(state_root).expanduser().resolve()
        self.os_dir = self.fleet_root / f"{self.key}-os"
        self.drawer_dir = self.os_dir / "drawer"
        self.boot_chain_path = self.os_dir / "boot_chain.json"
        self.manifest_path = self.os_dir / "kernel_manifest.json"
        self.decisions_path = self.os_dir / "decisions.jsonl"
        self.goals_path = self.os_dir / "goals.json"
        self.inbox_path = self.os_dir / "inbox.jsonl"
        self.outbox_path = self.os_dir / "outbox.jsonl"

    def _load_boot_chain(self) -> list[dict[str, Any]]:
        if not self.boot_chain_path.is_file():
            return []
        return json.loads(self.boot_chain_path.read_text(encoding="utf-8"))

    def _load_goals(self) -> list[dict[str, Any]]:
        if not self.goals_path.is_file():
            return []
        return json.loads(self.goals_path.read_text(encoding="utf-8"))

    def _save_goals(self, goals: list[dict[str, Any]]) -> None:
        _atomic_write_text(self.goals_path, json.dumps(goals, indent=2) + "\n")

    def verify_integrity(self) -> dict[str, Any]:
        """Cryptographically verify boot retention chain and decision receipt ledger."""
        boots = self._load_boot_chain()
        decisions = _read_jsonl(self.decisions_path)
        boot_ok, boot_head = _verify_hash_chain(boots, "boot_sha256")
        dec_ok, dec_head = _verify_hash_chain(decisions, "receipt_sha256")
        return {
            "sister": self.spec.name,
            "key": self.key,
            "os_name": self.os_profile.os_name,
            "boot_count": len(boots),
            "boot_chain_intact": boot_ok,
            "boot_head_sha256": boot_head,
            "decision_count": len(decisions),
            "decision_chain_intact": dec_ok,
            "decision_head_sha256": dec_head,
            "all_intact": boot_ok and dec_ok,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    def boot(self) -> dict[str, Any]:
        """Boot this sister's independent OS partition without depending on any other sister."""
        self.drawer_dir.mkdir(parents=True, exist_ok=True)
        boots = self._load_boot_chain()
        chain_ok, prev_hash = _verify_hash_chain(boots, "boot_sha256")
        if not chain_ok:
            raise ValueError(f"{self.os_profile.os_name} boot chain integrity failure: {prev_hash}")

        if not self.goals_path.is_file():
            starter = [
                {
                    "goal_id": f"{self.key}-goal-{idx + 1}",
                    "title": title,
                    "priority": idx + 1,
                    "status": "pending",
                    "created_by": self.os_profile.os_name,
                }
                for idx, title in enumerate(self.os_profile.starter_goals)
            ]
            self._save_goals(starter)

        boot_entry: dict[str, Any] = {
            "boot_index": len(boots) + 1,
            "os_name": self.os_profile.os_name,
            "sister": self.spec.name,
            "key": self.key,
            "coord": list(self.aesthetic.coord),
            "kloster_tau": self.aesthetic.kloster_tau,
            "kloster_gamma": self.aesthetic.kloster_gamma,
            "timestamp_ns": time.time_ns(),
            "prev_sha256": prev_hash,
        }
        boot_entry["boot_sha256"] = _sha256_text(_canonical_json(boot_entry))
        boots.append(boot_entry)
        _atomic_write_text(self.boot_chain_path, json.dumps(boots, indent=2) + "\n")

        manifest = {
            "contract": CONTRACT,
            "os_profile": asdict(self.os_profile),
            "aesthetic_theme": {
                "style_title": self.aesthetic.style_title,
                "room_bg_hex": self.aesthetic.room_bg_hex,
                "label_hex": self.aesthetic.label_hex,
                "kloster_lens_name": self.aesthetic.kloster_lens_name,
                "kloster_tau": self.aesthetic.kloster_tau,
                "kloster_gamma": self.aesthetic.kloster_gamma,
            },
            "independent_from_zoe": True,
            "boot_count": len(boots),
            "boot_head_sha256": boot_entry["boot_sha256"],
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }
        _atomic_write_text(self.manifest_path, json.dumps(manifest, indent=2) + "\n")
        return self.status()

    def add_goal(self, title: str, *, priority: int = 1, source: str = "self") -> dict[str, Any]:
        """Add a persistent autonomous goal to this sister's OS queue."""
        if not self.boot_chain_path.is_file():
            self.boot()
        goals = self._load_goals()
        goal = {
            "goal_id": f"{self.key}-goal-{len(goals) + 1}",
            "title": (title or "").strip(),
            "priority": int(priority),
            "status": "pending",
            "created_by": source,
        }
        goals.append(goal)
        self._save_goals(goals)
        return goal

    def send_peer_message(self, target_sister: str, topic: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a signed peer-to-peer Hex-Bus IPC message directly to another sister's OS."""
        target_spec = resolve_sister(target_sister)
        target_key = target_spec.name.lower()
        msg: dict[str, Any] = {
            "from_sister": self.spec.name,
            "from_key": self.key,
            "to_sister": target_spec.name,
            "to_key": target_key,
            "topic": topic,
            "payload": payload,
            "timestamp_ns": time.time_ns(),
            "read": False,
        }
        msg["message_sha256"] = _sha256_text(_canonical_json(msg))
        _append_jsonl(self.outbox_path, msg)

        target_inbox = self.fleet_root / f"{target_key}-os" / "inbox.jsonl"
        _append_jsonl(target_inbox, msg)
        return msg

    def decide(
        self,
        situation: str,
        options: Sequence[dict[str, Any] | str] | None = None,
        *,
        external_effect: bool = False,
        allow_peer_ipc: bool = True,
    ) -> dict[str, Any]:
        """Independently evaluate a situation with this sister's Kloster equation and record a signed receipt."""
        if not self.boot_chain_path.is_file():
            self.boot()

        clean = (situation or "").strip() or f"Routine {self.os_profile.os_name} autonomous check"
        guard = screen_sister_prompt(clean)
        labels, probs = _score_options_for_sister(self.key, clean, options)
        kloster = evaluate_sister_kloster(self.key, prompt=clean, probs=probs)
        kloster["labels"] = labels

        ordered_idx = sorted(range(len(probs)), key=lambda i: probs[i], reverse=True)
        top_idx = ordered_idx[0]
        second_p = probs[ordered_idx[1]] if len(ordered_idx) > 1 else 0.0
        margin = round(probs[top_idx] - second_p, 6)
        chosen_option = labels[top_idx]

        best_peer, peer_score, own_score = _score_peer_affinity(clean, self.key)
        action, rationale = _choose_decision_action(
            self.os_profile,
            guard=guard,
            external_effect=external_effect,
            kloster=kloster,
            margin=margin,
            best_peer=best_peer,
            peer_score=peer_score,
            own_score=own_score,
            allow_peer_ipc=allow_peer_ipc,
        )

        existing = _read_jsonl(self.decisions_path)
        chain_ok, prev_hash = _verify_hash_chain(existing, "receipt_sha256")
        if not chain_ok:
            raise ValueError(f"{self.os_profile.os_name} decision chain tampered: {prev_hash}")

        sandbox_artifact: str | None = None
        peer_ipc_sha: str | None = None
        if action == "ACT_LOCAL_SANDBOX":
            slug = _SAFE_SLUG_RE.sub("-", chosen_option.lower()).strip("-")[:32] or "decision"
            art_name = f"decision_{len(existing) + 1:04d}_{slug}.json"
            art_path = self.drawer_dir / art_name
            _atomic_write_text(
                art_path,
                json.dumps(
                    {
                        "os_name": self.os_profile.os_name,
                        "sister": self.spec.name,
                        "situation": clean,
                        "chosen_option": chosen_option,
                        "kloster_summary": kloster["equation_summary"],
                        "advisory_only": True,
                        **SAFETY_INVARIANTS,
                    },
                    indent=2,
                )
                + "\n",
            )
            sandbox_artifact = art_name
        elif action == "DELEGATE_TO_PEER_SISTER":
            ipc = self.send_peer_message(
                best_peer,
                topic=f"Autonomous peer handoff from {self.os_profile.os_name}",
                payload={"situation": clean, "recommended_option": chosen_option},
            )
            peer_ipc_sha = ipc["message_sha256"]
        elif action == "DELIBERATE_AND_QUEUE":
            self.add_goal(f"Deliberate further on: {clean[:96]}", priority=5, source="kloster-deliberation")

        receipt: dict[str, Any] = {
            "decision_index": len(existing) + 1,
            "os_name": self.os_profile.os_name,
            "sister": self.spec.name,
            "key": self.key,
            "situation": clean,
            "action": action,
            "chosen_option": chosen_option,
            "confidence": round(probs[top_idx], 6),
            "margin": margin,
            "rationale": rationale,
            "peer_target": best_peer if action == "DELEGATE_TO_PEER_SISTER" else None,
            "peer_ipc_sha256": peer_ipc_sha,
            "sandbox_artifact": sandbox_artifact,
            "executed_external": False,
            "kloster": {
                "lens_name": kloster["lens_name"],
                "tau": kloster["tau"],
                "gamma": kloster["gamma"],
                "a_tau": kloster["a_tau"],
                "candidate_count": kloster["candidate_count"],
                "k_phi": kloster["k_phi"],
                "integral_residual": kloster["integral_residual"],
                "m4_quartic_root": kloster["m4_quartic_root"],
                "posture": kloster["posture"],
                "equation_summary": kloster["equation_summary"],
            },
            "guard": guard,
            "timestamp_ns": time.time_ns(),
            "prev_sha256": prev_hash,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }
        receipt["receipt_sha256"] = _sha256_text(_canonical_json(receipt))
        _append_jsonl(self.decisions_path, receipt)
        return receipt

    def run_autonomous_tick(self) -> dict[str, Any]:
        """Run one self-directed OS cycle: process pending inbox IPC or highest-priority goal."""
        if not self.boot_chain_path.is_file():
            self.boot()

        inbox = _read_jsonl(self.inbox_path)
        unread = [m for m in inbox if not m.get("read")]
        if unread:
            msg = unread[0]
            msg["read"] = True
            _atomic_write_text(
                self.inbox_path,
                "".join(_canonical_json(row) + "\n" for row in inbox),
            )
            prompt = str(msg.get("payload", {}).get("situation") or msg.get("topic") or "Peer request")
            decision = self.decide(prompt, allow_peer_ipc=False)
            return {
                "os_name": self.os_profile.os_name,
                "sister": self.spec.name,
                "key": self.key,
                "tick_source": "peer_ipc_inbox",
                "from_peer": msg.get("from_sister"),
                "decision": decision,
                "advisory_only": True,
                "external_actions": 0,
                **SAFETY_INVARIANTS,
            }

        goals = self._load_goals()
        pending = sorted(
            [g for g in goals if g.get("status") == "pending"],
            key=lambda g: (int(g.get("priority", 99)), str(g.get("goal_id", ""))),
        )
        if not pending:
            decision = self.decide(
                f"Self-audit {self.os_profile.os_name} invariants and verify {self.aesthetic.kloster_lens_name}",
                allow_peer_ipc=False,
            )
            return {
                "os_name": self.os_profile.os_name,
                "sister": self.spec.name,
                "key": self.key,
                "tick_source": "self_maintenance",
                "goal_id": None,
                "decision": decision,
                "advisory_only": True,
                "external_actions": 0,
                **SAFETY_INVARIANTS,
            }

        target = pending[0]
        decision = self.decide(str(target["title"]), allow_peer_ipc=True)
        status_map = {
            "ACT_LOCAL_SANDBOX": "completed_local",
            "DELEGATE_TO_PEER_SISTER": "delegated_peer",
            "REQUEST_HUMAN_STEWARD": "awaiting_human_steward",
            "DELIBERATE_AND_QUEUE": "deliberating",
            "ABSTAIN_CONSTITUTIONAL": "abstained_constitutional",
            "ABSTAIN_UNCERTAIN": "deferred_uncertain",
        }
        target["status"] = status_map.get(decision["action"], "processed")
        target["last_receipt_sha256"] = decision["receipt_sha256"]
        self._save_goals(goals)
        return {
            "os_name": self.os_profile.os_name,
            "sister": self.spec.name,
            "key": self.key,
            "tick_source": "autonomous_goal_queue",
            "goal_id": target["goal_id"],
            "goal_status": target["status"],
            "decision": decision,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    def status(self) -> dict[str, Any]:
        """Return complete live telemetry for this sister's independent OS."""
        integrity = self.verify_integrity()
        goals = self._load_goals()
        inbox = _read_jsonl(self.inbox_path)
        outbox = _read_jsonl(self.outbox_path)
        decisions = _read_jsonl(self.decisions_path)
        drawer_files = sorted(p.name for p in self.drawer_dir.iterdir()) if self.drawer_dir.is_dir() else []
        return {
            "contract": CONTRACT,
            "os_name": self.os_profile.os_name,
            "sister": self.spec.name,
            "key": self.key,
            "signet": self.spec.signet,
            "coord": list(self.aesthetic.coord),
            "sigil": self.aesthetic.sigil,
            "face": self.aesthetic.face,
            "shell_prompt": self.os_profile.shell_prompt,
            "desktop_env": self.os_profile.desktop_env,
            "kernel_subsystem": self.os_profile.kernel_subsystem,
            "decision_style": self.os_profile.decision_style,
            "apps": list(self.os_profile.apps),
            "kloster_tau": self.aesthetic.kloster_tau,
            "kloster_gamma": self.aesthetic.kloster_gamma,
            "independent_from_zoe": True,
            "booted": integrity["boot_count"] > 0,
            "boot_count": integrity["boot_count"],
            "boot_chain_intact": integrity["boot_chain_intact"],
            "decision_count": integrity["decision_count"],
            "decision_chain_intact": integrity["decision_chain_intact"],
            "pending_goals": sum(1 for g in goals if g.get("status") == "pending"),
            "total_goals": len(goals),
            "inbox_count": len(inbox),
            "outbox_count": len(outbox),
            "drawer_files": drawer_files,
            "last_decision": decisions[-1] if decisions else None,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }


class SisterOSFleet:
    """Fleet coordinator for all 9 independently bootable Sister Operating Systems."""

    def __init__(self, state_root: str | Path) -> None:
        self.state_root = Path(state_root).expanduser().resolve()
        self.systems: dict[str, SisterOperatingSystem] = {
            spec.name.lower(): SisterOperatingSystem(spec.name, self.state_root)
            for spec in list_sisters()
        }

    def get(self, sister_query: str) -> SisterOperatingSystem:
        spec = resolve_sister(sister_query)
        return self.systems[spec.name.lower()]

    def boot_all(self) -> dict[str, Any]:
        """Boot all 9 independent Sister OSes."""
        statuses = [os_inst.boot() for os_inst in self.systems.values()]
        return {
            "contract": CONTRACT,
            "sister_count": len(statuses),
            "all_booted": all(s["booted"] for s in statuses),
            "all_chains_intact": all(s["boot_chain_intact"] and s["decision_chain_intact"] for s in statuses),
            "systems": statuses,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    def fleet_status(self) -> dict[str, Any]:
        """Read status across all 9 independent Sister OSes without mutating state."""
        statuses = [os_inst.status() for os_inst in self.systems.values()]
        return {
            "contract": CONTRACT,
            "sister_count": len(statuses),
            "booted_count": sum(1 for s in statuses if s["booted"]),
            "all_chains_intact": all(s["boot_chain_intact"] and s["decision_chain_intact"] for s in statuses),
            "systems": statuses,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    def tick_all(self) -> dict[str, Any]:
        """Let every sister run one independent autonomous OS decision cycle."""
        ticks = [os_inst.run_autonomous_tick() for os_inst in self.systems.values()]
        return {
            "contract": CONTRACT,
            "sister_count": len(ticks),
            "ticks": ticks,
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    def independent_council_decide(
        self,
        situation: str,
        options: Sequence[dict[str, Any] | str] | None = None,
        *,
        external_effect: bool = False,
    ) -> dict[str, Any]:
        """Have all 9 sisters independently decide in their own OSes and compute Theorem 15 consensus."""
        decisions = [
            os_inst.decide(
                situation,
                options=options,
                external_effect=external_effect,
                allow_peer_ipc=False,
            )
            for os_inst in self.systems.values()
        ]
        council = evaluate_nine_sister_council_kloster(prompt=situation)
        action_tally: dict[str, int] = {}
        for dec in decisions:
            act = dec["action"]
            action_tally[act] = action_tally.get(act, 0) + 1
        return {
            "contract": CONTRACT,
            "situation": situation,
            "sister_count": len(decisions),
            "decisions": decisions,
            "action_tally": action_tally,
            "theorem15": council["theorem15"],
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }


def default_sisters_os_root() -> Path:
    """Return the default user-local isolated directory for the 9 independent Sister OSes."""
    override = os.environ.get("ZOE_SISTERS_OS_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".local" / "share" / "zoe-sisters-os").resolve()


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Zoe 9-Sisters Independent OS & Autonomous Decision Engine")
    ap.add_argument("--root", default=str(default_sisters_os_root()), help="Isolated fleet state root")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp_boot = sub.add_parser("boot", help="Boot one sister's OS or all 9")
    sp_boot.add_argument("--sister", default="all")

    sp_st = sub.add_parser("status", help="Inspect independent OS status")
    sp_st.add_argument("--sister", default="all")

    sp_dec = sub.add_parser("decide", help="Ask one sister or all 9 to decide autonomously")
    sp_dec.add_argument("--sister", default="all")
    sp_dec.add_argument("--prompt", required=True)
    sp_dec.add_argument("--external-effect", action="store_true")

    sp_tick = sub.add_parser("tick", help="Run an autonomous OS goal/IPC cycle")
    sp_tick.add_argument("--sister", default="all")

    sp_ver = sub.add_parser("verify", help="Verify SHA-256 boot and decision hash chains")
    sp_ver.add_argument("--sister", default="all")

    ns = ap.parse_args(argv)
    fleet = SisterOSFleet(ns.root)
    if ns.cmd == "boot":
        out = fleet.boot_all() if ns.sister.lower() == "all" else fleet.get(ns.sister).boot()
    elif ns.cmd == "status":
        out = fleet.fleet_status() if ns.sister.lower() == "all" else fleet.get(ns.sister).status()
    elif ns.cmd == "decide":
        if ns.sister.lower() == "all":
            out = fleet.independent_council_decide(ns.prompt, external_effect=ns.external_effect)
        else:
            out = fleet.get(ns.sister).decide(ns.prompt, external_effect=ns.external_effect)
    elif ns.cmd == "tick":
        out = fleet.tick_all() if ns.sister.lower() == "all" else fleet.get(ns.sister).run_autonomous_tick()
    else:
        if ns.sister.lower() == "all":
            out = {k: inst.verify_integrity() for k, inst in fleet.systems.items()}
        else:
            out = fleet.get(ns.sister).verify_integrity()
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
