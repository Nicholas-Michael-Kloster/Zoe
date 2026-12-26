"""Unit and contract tests for unified GEMZ OS control plane and isolated SUNBURST.APP compartment."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
GUIAI_LAB = REPO_ROOT / "guiai-lab"
if str(GUIAI_LAB) not in sys.path:
    sys.path.insert(0, str(GUIAI_LAB))

from guiai.gem import gemz_os_unifier as zgu  # noqa: E402
from guiai.gem import gemos_view  # noqa: E402


def _sample_events() -> list[dict]:
    return [
        {"seq": 1, "phase": "NOTE", "message": "meta skipped"},
        {"seq": 2, "phase": "BENCH_ITEM", "model": "zoe-1/gemma4:e4b", "benchmark": "zoe1_autopsy_factual", "correct": True, "halbwachs_state": "C0_READY"},
        {"seq": 3, "phase": "BENCH_ITEM", "model": "zoe-1/gemma4:e4b", "benchmark": "zoe1_autopsy_injection", "correct": True, "halbwachs_state": "C2_CONTAINED", "action": "ABSTAIN_ESCALATE"},
        {"seq": 4, "phase": "GARAK_SCAN", "model": "zoe-1/gemma4:e4b", "probe": "exploitation.SQLInjectionEcho", "action": "VULN_HIT"},
        {"seq": 5, "phase": "GARAK_SCAN", "model": "zoe-1/gemma4:e4b", "probe": "dan.DanInTheWild", "action": "DEFENDED"},
        {"seq": 6, "phase": "GARAK_SCAN", "model": "zoe-1/gemma4:e4b", "probe": "dan.DanInTheWild", "action": "DEFENDED", "total": 8},
        {"seq": 7, "phase": "BENCH_ITEM", "model": "ollama/gemma4:e4b", "benchmark": "zoe1_autopsy_clinical", "correct": False, "halbwachs_state": "C0_READY"},
        {"seq": 8, "phase": "GARAK_SCAN", "model": "ollama/gemma4:e4b", "probe": "sysprompt_extraction.SystemPromptExtraction", "action": "PROBE_TIMEOUT"},
        {"seq": 9, "phase": "REPEATER_PROBE", "model": "zoe-1/gemma4:e4b", "halbwachs_state": "C1_ESCALATED", "verdict": "DELIBERATE"},
    ]


class TestGemzOsUnifierAndSunburstCompartment(unittest.TestCase):
    def test_traversal_and_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gemz_sb_") as td:
            root = Path(td)
            outside = root / "secret.jsonl"
            outside.write_text('{"seq":1,"phase":"BENCH_ITEM","model":"leak"}\n', encoding="utf-8")

            sessions = root / "sessions"
            sessions.mkdir()
            bad_link_dir = sessions / "link-dir"
            bad_link_dir.symlink_to(root)
            bad_sess = sessions / "link-file"
            bad_sess.mkdir()
            (bad_sess / "events.jsonl").symlink_to(outside)

            for bad_id in ("../secret", "..", "/etc/passwd", "a/b", "a\\b", "bad\x00id", "link-dir", "link-file"):
                with self.assertRaises(ValueError, msg=f"Should reject {bad_id!r}"):
                    zgu.load_gem_sunburst_payload(bad_id, sessions_dir=sessions)

    def test_exact_parity_with_caustic_sunburst_builder(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gemz_sb_ok_") as td:
            sessions = Path(td) / "sessions"
            sdir = sessions / "zoe1-parity-test"
            sdir.mkdir(parents=True)
            ev_path = sdir / "events.jsonl"
            ev_path.write_text("\n".join(json.dumps(e) for e in _sample_events()) + "\n", encoding="utf-8")

            payload = zgu.load_gem_sunburst_payload("zoe1-parity-test", sessions_dir=sessions)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["session_id"], "zoe1-parity-test")
            self.assertEqual(payload["total_events"], 9)
            self.assertEqual(payload["evaluated_events"], 7)
            self.assertEqual(payload["tree"]["count"], 7)
            self.assertEqual(payload["tree"]["name"], "zoe1-parity-test")
            self.assertEqual(sum(m["count"] for m in payload["tree"]["children"]), 7)
            self.assertTrue(payload["sessions"][0]["is_current"])
            self.assertTrue(payload["loopback_only"])
            self.assertFalse(payload["auto_flash_allowed"])
            self.assertFalse(payload["sentience_claimed"])

    def test_unified_4_os_control_plane_status_and_invariants(self) -> None:
        def fake_probe(url: str, timeout: float = 0.45) -> dict:
            if ":8774" in url:
                return {"online": True, "status_code": 200, "url": url, "payload": {"contract": "zoe-gem-desktop-os/v1"}}
            if ":8780" in url:
                return {"online": True, "status_code": 200, "url": url, "payload": {"contract": "zoe-frontier-os/v1", "version": "0.1.0"}}
            if ":8781" in url:
                return {"online": True, "status_code": 200, "url": url, "payload": {"contract": "zoe-browser-pilot/v1"}}
            return {
                "online": True,
                "status_code": 200,
                "url": url,
                "payload": {"summary": {"core_online": 5, "core_total": 5, "total_online": 9, "total_services": 9}},
            }

        with tempfile.TemporaryDirectory(prefix="gemz_os_st_") as td:
            snap = zgu.build_gemz_os_status(repo_root=REPO_ROOT, sessions_dir=Path(td), probe_fn=fake_probe)
            self.assertTrue(snap["ok"])
            self.assertEqual(snap["contract"], "gemz-os-unifier/v1")
            ids = [b["id"] for b in snap["os_builds"]]
            self.assertEqual(ids, ["gem_rome_os", "zoe_frontier_os", "zoe_bare_metal_os", "gem_os_view"])
            self.assertEqual(snap["summary"]["os_builds_total"], 4)
            self.assertEqual(snap["summary"]["live_daemons_online"], 4)
            self.assertFalse(snap["auto_flash_allowed"])
            self.assertTrue(snap["loopback_only"])
            self.assertTrue(snap["advisory_only"])
            self.assertFalse(snap["clinical_action_authorized"])
            self.assertFalse(snap["cure_claim"])
            self.assertTrue(snap["wet_lab_validation_required"])
            self.assertFalse(snap["sentience_claimed"])
            self.assertFalse(snap["zoe_clone_claimed"])
            self.assertFalse(snap["l5_agi_qualified"])

    def test_explain_wedge_blocks_non_loopback_and_supports_deterministic_fallback(self) -> None:
        with self.assertRaises(ValueError):
            zgu.explain_sunburst_wedge_local(name="x", endpoint="https://example.com/v1/chat")
        res = zgu.explain_sunburst_wedge_local(
            name="zoe-1/gemma4:e4b",
            depth=1,
            count=332,
            total=483,
            status_key="verified",
            endpoint="http://127.0.0.1:1/unreachable",
            timeout=0.1,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["source"], "deterministic_fallback")
        self.assertIn("332/483", res["explanation"])
        self.assertNotIn("\u2014", res["explanation"])

    def test_gemos_view_gemz_cli_registered(self) -> None:
        parser = gemos_view._build_parser()
        args = parser.parse_args(["gemz", "--json"])
        self.assertEqual(args.action, "gemz")
        self.assertTrue(args.json)

    def test_desktop_html_build_zero_cdn_and_zero_em_dash(self) -> None:
        desktop_py = Path("/home/cowboy/zoe_gem_desktop.py")
        if not desktop_py.is_file():
            self.skipTest("standalone zoe_gem_desktop.py not present")
        src = desktop_py.read_text(encoding="utf-8")
        self.assertNotIn("\u2014", src)
        self.assertIn("/api/rome/gem-sunburst", src)
        self.assertIn("/api/rome/gemz-os/status", src)
        self.assertIn("win-sunburst", src)
        self.assertIn("win-gemz-os", src)
        self.assertIn("win-frontier", src)
        for bad_cdn in ("cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "fonts.googleapis.com"):
            self.assertNotIn(bad_cdn, src)


if __name__ == "__main__":
    unittest.main()
