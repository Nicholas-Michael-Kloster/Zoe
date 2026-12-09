"""Comprehensive verification suite for Tiny Zoe Nano-SIM (Shim 6) and Zoe Trinity.

Verifies byte-for-byte APDU parity across:
  1. `zoe_autonomy.kloster_calculus` (exact floating-point layer-cake calculus)
  2. `zoe_autonomy.shims.tiny_zoe_cell` (Shim 6 pure-stdlib `TinyZoeBridge`)
  3. `mobile/card/host/zoe_cell.py` (host Q0.15 codec + `TinyZoeSimulator`)
  4. `mobile/tools/zoe_trinity.py` (multi-plane Zoe Trinity with `nextos`/`aza` & `INS 0x03`)

Also verifies standalone `aza_core/` mirrorability (`VmRSS <= 45 MiB`), hard heavy-ML
import ban, `manifest.py` optional Android handling, all 8 constitutional invariants,
Epistemic Firewall, and zero `U+2014` em dashes across all owned files.
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from zoe_autonomy import kloster_calculus as kc
from zoe_autonomy.shims import tiny_zoe_cell as shim6

CARD_HOST_DIR = REPO_ROOT / "mobile" / "card" / "host"
MOBILE_TOOLS_DIR = REPO_ROOT / "mobile" / "tools"
CONFORMANCE_FIXTURES = REPO_ROOT / "mobile" / "conformance" / "accessible-volume.json"

EXPECTED_INVARIANTS = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

OWNED_FILES = [
    REPO_ROOT / "mobile/card/src/main/java/research/nuclide/zoe/card/ZoeCard.java",
    REPO_ROOT / "mobile/card/src/test/java/research/nuclide/zoe/card/ZoeCardTest.java",
    REPO_ROOT / "mobile/card/host/zoe_cell.py",
    REPO_ROOT / "mobile/card/host/test_zoe_cell.py",
    REPO_ROOT / "mobile/card/host/manifest.py",
    REPO_ROOT / "mobile/card/README.md",
    REPO_ROOT / "mobile/tools/zoe_trinity.py",
    REPO_ROOT / "mobile/tools/test_zoe_trinity.py",
    REPO_ROOT / "components/Zoe-Autonomy/src/zoe_autonomy/shims/tiny_zoe_cell.py",
    REPO_ROOT / "components/Zoe-Autonomy/tests/test_tiny_zoe_and_trinity.py",
]


def _load_module(name: str, path: Path, extra_sys_path: Path | None = None):
    if extra_sys_path is not None and str(extra_sys_path) not in sys.path:
        sys.path.insert(0, str(extra_sys_path))
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def host_zoe_cell():
    return _load_module("test_host_zoe_cell", CARD_HOST_DIR / "zoe_cell.py")


@pytest.fixture(scope="module")
def host_manifest():
    return _load_module("test_host_manifest", CARD_HOST_DIR / "manifest.py")


@pytest.fixture(scope="module")
def trinity_mod():
    return _load_module("test_mobile_zoe_trinity", MOBILE_TOOLS_DIR / "zoe_trinity.py", extra_sys_path=MOBILE_TOOLS_DIR)


def test_worked_example_four_way_parity(host_zoe_cell, trinity_mod) -> None:
    probs = [0.70, 0.20, 0.08, 0.02]
    tau_min = 0.05
    tau_max = 0.25

    # 1. kloster_calculus exact references
    a_min_kc = kc.accessible_volume(probs, tau_min)
    a_max_kc = kc.accessible_volume(probs, tau_max)
    k_band_kc = kc.kloster_functional_knot(probs, lambda u: max(0.0, min(u, tau_max) - tau_min))
    m2_kc = kc.kloster_functional_knot(probs, lambda u: u * u)
    m4_kc = kc.m4_lipschitz_norm(probs)

    assert a_min_kc == 3
    assert a_max_kc == 1
    assert abs(k_band_kc - 0.38) <= 1e-15
    assert abs(m2_kc - 0.5368) <= 1e-15

    # 2. Shim 6 TinyZoeBridge
    bridge = shim6.TinyZoeBridge()
    assert bridge.kloster_calculus_attached is True
    packet = bridge.evaluate_full_packet(probs, tau_min, tau_max=tau_max)
    info = packet["info"]
    meas = packet["measure"]
    wit = packet["kloster_witness"]

    assert info["identifier"] == "ZOE/NUCLIDE"
    assert info["protocol_version"] == 1
    assert info["max_probabilities"] == 64
    assert meas["apdu_request_hex"] == "800200000A0666599A199A0A3D028F"
    assert meas["apdu_response_hex"] == "00030001000406669000"
    assert wit["apdu_request_hex"] == "800300000C06662000599A199A0A3D028F"
    assert wit["apdu_response_hex"] == "0003000130A544B49000"
    assert wit["a_min_q15"] == 3 and wit["a_max_q15"] == 1
    assert wit["k_band_q15"] == 12453 and wit["m2_q15"] == 17588
    assert wit["parity_ok"] is True
    assert abs(wit["k_band_float"] - k_band_kc) <= 1e-15
    assert abs(wit["m2_energy_float"] - m2_kc) <= 1e-15
    assert abs(wit["m2_norm_float"] - math.sqrt(m2_kc)) <= 1e-15
    assert abs(wit["m4_quartic_float"] - m4_kc) <= 1e-15

    # 3. mobile/card/host/zoe_cell.py exact simulator
    host_sim = host_zoe_cell.TinyZoeSimulator()
    h_enc_m, h_meas, h_resp_m = host_sim.measure(probs, tau_min)
    h_enc_w, h_wit, h_resp_w = host_sim.kloster_witness(probs, tau_min, tau_max)
    assert h_enc_m.apdu.hex().upper() == meas["apdu_request_hex"]
    assert h_resp_m.hex().upper() == meas["apdu_response_hex"]
    assert h_enc_w.apdu.hex().upper() == wit["apdu_request_hex"]
    assert h_resp_w.hex().upper() == wit["apdu_response_hex"]
    assert (h_wit.a_min, h_wit.a_max, h_wit.k_band_q15, h_wit.m2_q15) == (3, 1, 12453, 17588)

    # 4. mobile/tools/zoe_trinity.py
    trinity = trinity_mod.measurement(probs, tau_min, tau_max=tau_max)
    assert trinity["tiny"]["request"] == meas["apdu_request_hex"]
    assert trinity["tiny"]["response"] == meas["apdu_response_hex"]
    assert trinity["kloster"]["witnessRequest"] == wit["apdu_request_hex"]
    assert trinity["kloster"]["witnessResponse"] == wit["apdu_response_hex"]
    assert trinity["kloster"]["kBandQ15"] == wit["k_band_q15"]
    assert trinity["kloster"]["m2Q15"] == wit["m2_q15"]
    assert abs(trinity["kloster"]["K_band"] - k_band_kc) <= 1e-15
    assert abs(trinity["kloster"]["M_2"] - m2_kc) <= 1e-15
    assert abs(trinity["kloster"]["M_2_sqrt"] - math.sqrt(m2_kc)) <= 1e-15
    assert abs(trinity["kloster"]["M_4_quartic"] - m4_kc) <= 1e-15


def test_randomized_1_to_64_cross_implementation_byte_parity(host_zoe_cell, trinity_mod) -> None:
    bridge = shim6.TinyZoeBridge()
    host_sim = host_zoe_cell.TinyZoeSimulator()
    rng = random.Random(20261209)

    for size in range(1, shim6.MAX_PROBABILITIES + 1):
        weights = [rng.random() + 1e-6 for _ in range(size)]
        total = math.fsum(weights)
        probs = [w / total for w in weights]
        t_min, t_max = sorted((rng.random() * 0.6, rng.random()))

        # Shim 6 vs host zoe_cell vs Zoe Trinity byte-for-byte identity
        shim_wit = bridge.kloster_witness(probs, t_min, t_max)
        h_enc, h_dec, h_raw = host_sim.kloster_witness(probs, t_min, t_max)
        tr = trinity_mod.measurement(probs, t_min, tau_max=t_max)

        assert shim_wit["parity_ok"] is True
        assert shim_wit["apdu_request_hex"] == h_enc.apdu.hex().upper() == tr["kloster"]["witnessRequest"]
        assert shim_wit["apdu_response_hex"] == h_raw.hex().upper() == tr["kloster"]["witnessResponse"]
        assert shim_wit["k_band_q15"] == h_dec.k_band_q15 == tr["kloster"]["kBandQ15"]
        assert shim_wit["m2_q15"] == h_dec.m2_q15 == tr["kloster"]["m2Q15"]

        # Exact kloster_calculus reference parity
        k_band_ref = kc.kloster_functional_knot(probs, lambda u: max(0.0, min(u, t_max) - t_min))
        m2_ref = kc.kloster_functional_knot(probs, lambda u: u * u)
        assert abs(shim6.kloster_bandpass(probs, t_min, t_max) - k_band_ref) <= 1e-14
        assert abs(shim6.m2_collision_norm(probs) - math.sqrt(m2_ref)) <= 1e-14
        assert abs(tr["kloster"]["K_band"] - k_band_ref) <= 1e-14
        assert abs(tr["kloster"]["M_2"] - m2_ref) <= 1e-14


def test_conformance_fixtures_and_tau_one_boundary(host_zoe_cell, trinity_mod) -> None:
    bridge = shim6.TinyZoeBridge()
    host_sim = host_zoe_cell.TinyZoeSimulator()
    cases = json.loads(CONFORMANCE_FIXTURES.read_text(encoding="utf-8"))["cases"]
    for case in cases:
        probs = case["probabilities"]
        tau = case["tau"]
        m_shim = bridge.measure(probs, tau)
        _, m_host, raw_host = host_sim.measure(probs, tau)
        tr = trinity_mod.measurement(probs, tau)

        assert m_shim["zoe_accessible"] == case["accessible"]
        assert m_shim["tiny_accessible"] == m_host.accessible == tr["tiny"]["accessible"]
        assert m_shim["apdu_response_hex"] == raw_host.hex().upper() == tr["tiny"]["response"]
        # Full packet handles tau == 1.0 cleanly without throwing
        pkt = bridge.evaluate_full_packet(probs, tau)
        assert pkt["kloster_witness"]["parity_ok"] is True
        assert pkt["kloster_witness"]["apdu_response_hex"].endswith("9000")


def test_square_q15_exact_three_way_equivalence(host_zoe_cell, trinity_mod) -> None:
    for p in range(shim6.SCALE + 1):
        expected = (p * p) >> 15
        assert shim6.square_q15(p) == expected
        assert host_zoe_cell.square_q15(p) == expected
        assert trinity_mod._square_q15(p) == expected


def test_trinity_nextos_and_aza_sources(trinity_mod) -> None:
    assert {"android", "apple", "laptop", "nextos", "aza"} == trinity_mod.SOURCES
    state = trinity_mod.TrinityState()
    s1 = state.measure("nextos", [0.70, 0.20, 0.08, 0.02], 0.05, tau_max=0.25)
    s2 = state.measure("aza", [0.25, 0.25, 0.25, 0.25], 0.0, tau_max=1.0)
    assert [ev["source"] for ev in s2["events"]] == ["nextos", "aza"]
    assert s1["active"]["kloster"]["witnessResponse"] == "0003000130A544B49000"
    assert s2["active"]["kloster"]["kBandQ15"] == 32768
    assert s2["active"]["kloster"]["m2Q15"] == 8192
    with pytest.raises(ValueError):
        state.measure("untrusted_device", [1.0], 0.5)


def test_raw_apdu_error_status_words() -> None:
    bridge = shim6.TinyZoeBridge()
    assert bridge.transmit_raw(b"\x00\x01\x00\x00") == b"\x6E\x00"
    assert bridge.transmit_raw(b"\x80\x03\x01\x00") == b"\x6A\x86"
    assert bridge.transmit_raw(b"\x80\x7F\x00\x00") == b"\x6D\x00"
    assert bridge.transmit_raw(b"\x80\x03\x00\x00\x04\x00\x00\x80\x00") == b"\x67\x00"
    # tau_min > tau_max -> 0x6984
    bad_tau = bytes((0x80, 0x03, 0, 0, 6)) + struct.pack(">3H", 8192, 1638, 32768)
    assert bridge.transmit_raw(bad_tau) == b"\x69\x84"
    # wrap-around sum 3 * 0x8000 -> 0x6984
    wrap_sum = bytes((0x80, 0x03, 0, 0, 10)) + struct.pack(">5H", 0, 32768, 32768, 32768, 32768)
    assert bridge.transmit_raw(wrap_sum) == b"\x69\x84"


def test_constitutional_invariants_and_epistemic_firewall(host_manifest, trinity_mod) -> None:
    bridge = shim6.TinyZoeBridge()
    pkt = bridge.evaluate_full_packet([0.70, 0.20, 0.08, 0.02], 0.05, tau_max=0.25)

    for section in (pkt, pkt["info"], pkt["measure"], pkt["kloster_witness"]):
        assert section["organization"] == "Nuclide Research"
        assert section["epistemic_firewall"] == "measurement != evidence != belief update != action"
        assert section["constitutional_invariants"] == EXPECTED_INVARIANTS
        assert section["measurement_only"] is True

    m_data = host_manifest.build(REPO_ROOT / "mobile" / "card")
    assert m_data["schema_version"] == 1
    assert m_data["organization"] == "Nuclide Research"
    assert m_data["epistemic_firewall"] == "measurement != evidence != belief update != action"
    assert m_data["constitutional_invariants"] == EXPECTED_INVARIANTS
    assert "0x03" in m_data["protocol"]["instructions"]

    tr_snap = trinity_mod.TrinityState().snapshot()
    assert tr_snap["organization"] == "Nuclide Research"
    assert tr_snap["epistemicFirewall"] == "measurement != evidence != belief update != action"
    assert tr_snap["constitutional"] == EXPECTED_INVARIANTS


def test_standalone_aza_core_mirror_no_heavy_ml_imports_and_rss_cap(tmp_path: Path) -> None:
    aza_dir = tmp_path / "aza_core"
    aza_dir.mkdir()
    src_shim = REPO_ROOT / "components/Zoe-Autonomy/src/zoe_autonomy/shims/tiny_zoe_cell.py"
    shutil.copy2(src_shim, aza_dir / "tiny_zoe_cell.py")

    probe = (
        "import json, pathlib, sys; "
        f"sys.path.insert(0, {str(aza_dir)!r}); "
        "import tiny_zoe_cell as tz; "
        "tz.assert_no_heavy_ml_imports(); "
        "b = tz.TinyZoeBridge(); "
        "p = b.evaluate_full_packet([0.70, 0.20, 0.08, 0.02], 0.05, tau_max=0.25); "
        "rss_kb = 0; "
        "status = pathlib.Path('/proc/self/status'); "
        "rss_kb = next((int(l.split()[1]) for l in status.read_text().splitlines() if l.startswith('VmRSS:')), 0) if status.exists() else 0; "
        "print(json.dumps({"
        "'attached': b.kloster_calculus_attached, "
        "'banned_loaded': tz.detect_heavy_ml_imports(), "
        "'req': p['kloster_witness']['apdu_request_hex'], "
        "'resp': p['kloster_witness']['apdu_response_hex'], "
        "'parity_ok': p['kloster_witness']['parity_ok'], "
        "'rss_mib': rss_kb / 1024.0"
        "}))"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )
    out = json.loads(completed.stdout.strip())
    assert out["attached"] is False
    assert out["banned_loaded"] == []
    assert out["req"] == "800300000C06662000599A199A0A3D028F"
    assert out["resp"] == "0003000130A544B49000"
    assert out["parity_ok"] is True
    assert out["rss_mib"] <= 45.0


def test_zero_em_dashes_across_all_owned_files() -> None:
    for path in OWNED_FILES:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found forbidden U+2014 em dash in {path}"
