"""Tests for Zoe-GEM OS ecosystem suite, loopback guards, `zoe gemos` CLI, and verifier."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from guiai.gem import gemos_view, unified_cli
from guiai.gem.zoe_beta_release import build_beta_release_manifest
from guiai.gem.zoe_gem_os import builder
from guiai.gem.zoe_gem_os.zoe_phone_codex_sync import assert_loopback_url
import verify_zoe_gem_os_suite


class ZoeGemOsSuiteTests(unittest.TestCase):
    def _run_cli(self, argv: list[str], *, via_unified: bool = False) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = unified_cli.main(["gemos", *argv]) if via_unified else gemos_view.main(argv)
        return int(rc), buf.getvalue()

    def test_loopback_url_guard_enforces_constitution_art_vi_5(self) -> None:
        self.assertEqual(assert_loopback_url("http://127.0.0.1:8774/"), "http://127.0.0.1:8774")
        self.assertEqual(assert_loopback_url("http://localhost:8774"), "http://localhost:8774")
        self.assertEqual(assert_loopback_url("http://[::1]:8774"), "http://[::1]:8774")
        for bad in (
            "http://example.com:8774",
            "https://169.254.169.254/latest",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    assert_loopback_url(bad)

    def test_beta_release_manifest_rejects_non_loopback_rome_url(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe-beta-ssrf-") as td:
            with self.assertRaises(ValueError):
                build_beta_release_manifest(REPO_ROOT, out_dir=Path(td), rome_url="http://evil.invalid:8774")

    def test_unified_cli_gemos_status_pixel_themes_realms_braille(self) -> None:
        rc, out = self._run_cli(["status", "--json"], via_unified=True)
        self.assertEqual(rc, 0)
        st = json.loads(out)
        self.assertEqual(st["pixel_devices"], 9)
        self.assertEqual(st["gem_eras"], 8)
        self.assertEqual(st["viewmax_schemes"], 10)
        self.assertEqual(st["zoeverse_realms"], 9)
        self.assertEqual(st["sisters_count"], 9)
        self.assertEqual(st["external_actions"], 0)
        self.assertFalse(st["auto_flash_allowed"])
        self.assertFalse(st["sentience_claimed"])

        rc, out = self._run_cli(["pixel", "--device", "panther", "--json"])
        self.assertEqual(rc, 0)
        px = json.loads(out)
        self.assertTrue(px["ok"])
        self.assertTrue(px["deterministic"])
        self.assertFalse(px["auto_flash_allowed"])

        rc, out = self._run_cli(["themes", "--scheme", "zoe-viewmax3", "--json"])
        self.assertEqual(rc, 0)
        th = json.loads(out)
        self.assertEqual(th["slot"], 1)
        self.assertIn("[ViewMAX]", th["ini"])

        rc, out = self._run_cli(["realms", "--realm", "stem", "--json"])
        self.assertEqual(rc, 0)
        rl = json.loads(out)
        self.assertEqual(rl["key"], "stem")
        self.assertGreater(len(rl["vista"]), 0)

        rc, out = self._run_cli(["braille", "flower", "--cols", "28"])
        self.assertEqual(rc, 0)
        self.assertTrue(any(0x2800 <= ord(ch) <= 0x28FF for ch in out))

    def test_standalone_10_check_verifier_passes_offline(self) -> None:
        report = verify_zoe_gem_os_suite.run_suite(write_report=False)
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["contract"], "zoe-gem-os-suite-verifier/v2")
        self.assertEqual(report["checks_passed"], 10)
        self.assertEqual(report["checks_total"], 10)
        self.assertEqual(len(report["checks"]), 10)
        self.assertTrue(all(check["ok"] for check in report["checks"]))
        self.assertEqual(report["constitutional"]["external_actions"], 0)
        self.assertFalse(report["constitutional"]["sentience_claimed"])

    def test_zoe_gem_fb_links_zero_heap_edge_core_and_renders_hud(self) -> None:
        if not shutil.which("gcc"):
            self.skipTest("gcc not installed")
        fb_c = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_gem_fb.c"
        edge_c = REPO_ROOT / "edge_core" / "c" / "zoe_edge_core.c"
        self.assertTrue(fb_c.is_file())
        self.assertTrue(edge_c.is_file())

        with tempfile.TemporaryDirectory(prefix="zoe-gem-fb-edge-", dir="/tmp") as td:
            td_path = Path(td)
            linked_bin = td_path / "zoe_gem_fb_edge"
            standalone_bin = td_path / "zoe_gem_fb_standalone"
            ppm_path = td_path / "observatory_modal.ppm"

            linked_cmd = builder._zoe_gem_fb_compile_cmd(fb_c, linked_bin, static=False)
            self.assertIn("-DZOE_EDGE_CORE_LINKED=1", linked_cmd)
            self.assertIn(str(edge_c), linked_cmd)
            subprocess.run(linked_cmd, check=True, capture_output=True, text=True)

            standalone_cmd = [
                "gcc", "-O2", "-Wall", "-Wextra", "-Werror",
                str(fb_c), "-lm", "-o", str(standalone_bin),
            ]
            subprocess.run(standalone_cmd, check=True, capture_output=True, text=True)

            linked_proc = subprocess.run(
                [str(linked_bin), "--edge-selftest"],
                check=True, capture_output=True, text=True,
            )
            linked_data = json.loads(linked_proc.stdout)
            self.assertTrue(linked_data["ok"])
            self.assertTrue(linked_data["edge_core_linked"])
            self.assertTrue(linked_data["zero_heap"])
            self.assertEqual(linked_data["organization"], "Nuclide Research")
            self.assertEqual(linked_data["sisters"], 9)
            self.assertEqual(linked_data["A_tau"], 5)
            self.assertAlmostEqual(linked_data["K_phi_uniform"], 1.0, places=9)
            self.assertGreater(linked_data["K_phi"], 0.0)
            self.assertGreater(linked_data["M4_sharpness"], 0.0)
            self.assertLessEqual(linked_data["M4_sharpness"], 1.0)
            self.assertAlmostEqual(linked_data["K_band_sum"], 1.0, places=9)
            self.assertLessEqual(linked_data["K_band_max"], linked_data["tau_max"] + 1e-9)
            self.assertEqual(len(linked_data["K_band_p_star"]), 9)
            self.assertEqual(linked_data["GAM1_G_safety"], 1.0)
            self.assertGreater(linked_data["GAM1_P_rehab"], 0.0)
            self.assertEqual(linked_data["GAM1_veto_G_safety"], 0.0)
            self.assertEqual(linked_data["GAM1_veto_P_rehab"], 0.0)
            self.assertEqual(linked_data["advisory_only"], 1)
            self.assertEqual(linked_data["clinical_action_authorized"], 0)
            self.assertEqual(linked_data["cure_claim"], 0)
            self.assertEqual(linked_data["wet_lab_validation_required"], 1)
            self.assertEqual(linked_data["sentience_claimed"], 0)
            self.assertEqual(linked_data["zoe_clone_claimed"], 0)
            self.assertEqual(linked_data["l5_agi_qualified"], 0)
            self.assertEqual(
                linked_data["epistemic_firewall"],
                "measurement != evidence != belief update != action",
            )

            standalone_proc = subprocess.run(
                [str(standalone_bin), "--edge-selftest"],
                check=True, capture_output=True, text=True,
            )
            standalone_data = json.loads(standalone_proc.stdout)
            self.assertTrue(standalone_data["ok"])
            self.assertFalse(standalone_data["edge_core_linked"])
            self.assertEqual(standalone_data["A_tau"], linked_data["A_tau"])
            self.assertAlmostEqual(standalone_data["K_phi"], linked_data["K_phi"], places=5)
            self.assertAlmostEqual(standalone_data["M4_sharpness"], linked_data["M4_sharpness"], places=5)
            self.assertAlmostEqual(standalone_data["GAM1_P_rehab"], linked_data["GAM1_P_rehab"], places=6)

            subprocess.run(
                [
                    str(linked_bin),
                    "--demo-modal", "observatory",
                    "--size", "1024x768",
                    "--dump-ppm", str(ppm_path),
                ],
                check=True, capture_output=True, text=True,
            )
            raw = ppm_path.read_bytes()
            self.assertTrue(raw.startswith(b"P6\n1024 768\n255\n"))
            self.assertEqual(len(raw), len(b"P6\n1024 768\n255\n") + 1024 * 768 * 3)


if __name__ == "__main__":
    unittest.main()
