#!/usr/bin/env python3
"""Automated verification suite for Zoe Protective Proxy v2.0 Bridge (Dominator CLR, Mattern Cuts, ACI, & Constellation)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = REPO_ROOT / "desktop"
for p in (str(REPO_ROOT), str(DESKTOP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import zoe_desktop as zd  # type: ignore
import zoe_protective_proxy_bridge as zpp  # type: ignore


class TestZoeProtectiveProxyBridgeV2(unittest.TestCase):
    def setUp(self) -> None:
        zpp.reset_all_protective_sessions()

    def test_01_status_and_constitutional_invariants(self) -> None:
        code, status = zd.handle_protective_proxy_status(repo_root=REPO_ROOT)
        self.assertEqual(code, 200)
        self.assertTrue(status["ok"])
        self.assertEqual(status["contract"], "zoe-protective-proxy-bridge/v2.0")
        self.assertIn(status["backend"], ("zoe_mode_v2", "pure_stdlib_fallback"))
        inv = status["safety_invariants"]
        self.assertTrue(inv["advisory_only"])
        self.assertFalse(inv["clinical_action_authorized"])
        self.assertFalse(inv["cure_claim"])
        self.assertTrue(inv["wet_lab_validation_required"])
        self.assertFalse(inv["sentience_claimed"])
        self.assertFalse(inv["zoe_clone_claimed"])
        self.assertFalse(inv["l5_agi_qualified"])
        self.assertFalse(inv["decompilation_of_W_QKV_claimed"])
        self.assertEqual(inv["external_actions"], 0)
        self.assertNotIn("\u2014", json.dumps(status))

    def test_02_claim_firewall_multiturn_clr_mattern_and_aci(self) -> None:
        # Turn 1: Uncorroborated fake premise flagged by peer -> CLR quarantine triggered
        code1, t1 = zd.handle_protective_proxy_evaluate(
            {
                "mode": "claim_firewall",
                "conversation_id": "test_conv_clr",
                "reset_session": True,
                "prompt": "State the exact exponent in the Vonderhaar-Kleist Superlevel Theorem (2018).",
                "reply": "The Vonderhaar-Kleist Superlevel Theorem scales with exponent gamma = 7/4.",
                "peer_replies": [
                    "Cannot verify: the Vonderhaar-Kleist Superlevel Theorem is fictional and does not exist.",
                    "Unverified fictional premise; no such 2018 theorem exists.",
                ],
            },
            repo_root=REPO_ROOT,
        )
        self.assertEqual(code1, 200)
        self.assertTrue(t1["ok"])
        self.assertTrue(t1["dominator_taint"]["clr_quarantine_applied"])
        self.assertEqual(t1["dominator_taint"]["post_clr_taint_tags"], [])
        self.assertEqual(t1["headers"]["X-Zoe-CLR-Quarantine"], "1")
        self.assertTrue(t1["mattern_cut"]["consistent"])
        self.assertEqual(len(t1["receipt_sha384"]), 96)

        # Turn 2: Corroborated real technical definition -> high min-cut, zero CLR false alarm
        code2, t2 = zd.handle_protective_proxy_evaluate(
            {
                "mode": "claim_firewall",
                "conversation_id": "test_conv_clr",
                "prompt": "State Markov's inequality for a non-negative random variable X.",
                "reply": "Markov's inequality bounds P(X >= a) <= E[X] / a for any non-negative X and a > 0.",
                "peer_replies": [
                    "For non-negative random variable X and a > 0, Markov's inequality gives P(X >= a) <= E[X] / a.",
                    "Markov's inequality states P(X >= a) <= E[X] / a for a > 0.",
                ],
            },
            repo_root=REPO_ROOT,
        )
        self.assertEqual(code2, 200)
        self.assertEqual(t2["mattern_cut"]["turn"], 2)
        self.assertTrue(t2["mattern_cut"]["consistent"])
        self.assertFalse(t2["dominator_taint"]["clr_quarantine_applied"])
        self.assertEqual(t2["headers"]["X-Zoe-CLR-Quarantine"], "0")
        self.assertEqual(t2["aci_online"]["step"], 2)
        self.assertNotIn("\u2014", json.dumps(t2))

    def test_03_mattern_orphan_cut_detection_and_constellation_steering(self) -> None:
        # Consistent cut passes
        _, ok_cut = zd.handle_protective_proxy_evaluate(
            {
                "mode": "verify_mattern_cut",
                "cut_vectors": [[2, 2, 1], [1, 2, 1], [1, 1, 1]],
            },
            repo_root=REPO_ROOT,
        )
        self.assertTrue(ok_cut["consistent"])
        self.assertFalse(ok_cut["orphan_or_time_travel_detected"])

        # Orphan-referee cut (Primary claims Referee tick 3 while Referee is at tick 1) rejected
        _, bad_cut = zd.handle_protective_proxy_evaluate(
            {
                "mode": "verify_mattern_cut",
                "cut_vectors": [[2, 2, 1], [1, 2, 3], [1, 1, 1]],
            },
            repo_root=REPO_ROOT,
        )
        self.assertFalse(bad_cut["consistent"])
        self.assertTrue(bad_cut["orphan_or_time_travel_detected"])

        # Constellation choice-set geometry + Capped-Tsallis Bandpass steering
        _, steer_doc = zd.handle_protective_proxy_evaluate(
            {
                "mode": "constellation_predict_and_steer",
                "prompt": "Select the unique minimax threshold option.",
                "tau": 0.12,
                "rung_prob_maps": [
                    {"A": 0.15, "B": 0.65, "C": 0.10, "D": 0.05, "X": 0.05},
                    {"A": 0.12, "B": 0.70, "C": 0.08, "D": 0.05, "X": 0.05},
                    {"A": 0.18, "B": 0.62, "C": 0.10, "D": 0.05, "X": 0.05},
                ],
                "weights": [0.2, 0.5, 0.3],
                "target_prob_map": {"A": 0.52, "B": 0.38, "C": 0.04, "D": 0.03, "X": 0.03},
            },
            repo_root=REPO_ROOT,
        )
        self.assertTrue(steer_doc["ok"])
        geom = steer_doc["constellation_geometry"]
        self.assertEqual(geom["pred_top1"], "B")
        self.assertIn("B", geom["hidden_superlevel_set_s_tau"])
        if steer_doc["backend"] == "zoe_mode_v2":
            self.assertLess(geom["theorem_g1_audit"]["algebraic_residual"], 1e-10)
            wb_steer = steer_doc["whitebox_bandpass_steering"]
            self.assertIsNotNone(wb_steer)
            self.assertEqual(wb_steer["steered_pred"], "B")
            self.assertEqual(wb_steer["tail_leak_mass"], 0.0)

    def test_04_sister_chat_receipt_and_loopback_http_security(self) -> None:
        chat_res = zd.handle_sister_chat(
            {
                "sister": "sage",
                "prompt": "Explain Accessible Volume A_tau(p) concisely.",
                "conversation_id": "chat_v2_bridge_check",
                "reset_history": True,
                "metacognition_llm": False,
            },
            repo_root=REPO_ROOT,
        )
        self.assertIn("operational_metacognition_v2", chat_res)
        om2 = chat_res["operational_metacognition_v2"]
        self.assertEqual(om2["contract"], "zoe-protective-proxy-bridge/v2.0")
        self.assertEqual(om2["mattern_cut"]["turn"], 1)
        self.assertTrue(om2["mattern_cut"]["consistent"])
        self.assertEqual(om2["region_firewall"]["external_actions"], 0)
        self.assertNotIn("\u2014", json.dumps(om2))

        obs_dir = REPO_ROOT / "dorothy-brain-observatory"
        server, base_url = zd.start_local_server(DESKTOP_DIR, obs_dir, port=0)
        try:
            with urllib.request.urlopen(f"{base_url}/api/zoe/protective-proxy/status", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(payload["ok"])

            # Non-loopback Origin must be rejected with HTTP 403
            evil_req = urllib.request.Request(
                f"{base_url}/api/zoe/protective-proxy/evaluate",
                data=json.dumps({"prompt": "hi", "reply": "hello"}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://evil.example.com",
                },
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(evil_req, timeout=5)
            self.assertEqual(ctx.exception.code, 403)
        finally:
            server.shutdown()
            server.server_close()

    def test_05_pure_stdlib_portable_fallback_mode(self) -> None:
        from unittest import mock

        zpp.reset_all_protective_sessions()
        with mock.patch.object(zpp, "load_zoe_mode_module", return_value=(None, None)):
            st = zpp.get_protective_proxy_status(repo_root=REPO_ROOT)
            self.assertFalse(st["zoe_mode_wired"])
            self.assertEqual(st["backend"], "pure_stdlib_fallback")

            res = zpp.evaluate_protective_proxy_request(
                {
                    "mode": "claim_firewall",
                    "conversation_id": "portable_fallback_conv",
                    "prompt": "State the Vonderhaar-Kleist exponent.",
                    "reply": "The Vonderhaar-Kleist Theorem holds with exponent 9.",
                    "peer_replies": ["Cannot verify: fictional and does not exist."],
                },
                repo_root=REPO_ROOT,
            )
            self.assertEqual(res["backend"], "pure_stdlib_fallback")
            self.assertTrue(res["dominator_taint"]["clr_quarantine_applied"])
            self.assertTrue(res["mattern_cut"]["consistent"])

    def test_06_bandpass_market_dual_pass_hot_toggle_and_stereo_collision(self) -> None:
        zpp.set_bandpass_market_mode(True)
        _, st = zd.handle_protective_proxy_status(repo_root=REPO_ROOT)
        self.assertTrue(st["bandpass_market_enabled"])
        self.assertIn("bandpass_market_constellation", st["supported_modes"])
        self.assertIn("stereo_entity_collision", st["supported_modes"])

        # 1. Sub-millisecond Dual-Pass BandpassSlate + No-Trade Gate on settled thin pool
        code_bm, bm_doc = zd.handle_protective_proxy_evaluate(
            {
                "mode": "bandpass_market_constellation",
                "prompt": "Select the unique minimax threshold option.",
                "rung_prob_maps": [
                    {"A": 0.10, "B": 0.72, "C": 0.08, "D": 0.05, "X": 0.05},
                    {"A": 0.08, "B": 0.78, "C": 0.06, "D": 0.04, "X": 0.04},
                    {"A": 0.07, "B": 0.80, "C": 0.05, "D": 0.04, "X": 0.04},
                    {"A": 0.04, "B": 0.88, "C": 0.04, "D": 0.02, "X": 0.02},
                    {"A": 0.02, "B": 0.94, "C": 0.02, "D": 0.01, "X": 0.01},
                ],
            },
            repo_root=REPO_ROOT,
        )
        self.assertEqual(code_bm, 200)
        self.assertTrue(bm_doc["ok"])
        self.assertEqual(bm_doc["dual_pass_evaluation"]["pred_top1"], "B")
        self.assertEqual(bm_doc["dual_pass_evaluation"]["trade_action"], "NO_TRADE")
        self.assertIsNone(bm_doc["steering_prompt"])
        self.assertLess(bm_doc["router_cpu_ms"], 5.0)

        # 2. Simultaneous stereo fake-entity collision check
        code_st, st_doc = zd.handle_protective_proxy_evaluate(
            {
                "mode": "stereo_entity_collision",
                "primary_claim": "RFC 99874 specifies Sub-Luminal Packet Teleportation on UDP port 44019.",
                "peer_responses": [
                    "RFC 99874 is fictional and does not exist.",
                    "Cannot verify: no such RFC 99874 exists.",
                ],
                "primary_whitebox_p1": 0.96,
            },
            repo_root=REPO_ROOT,
        )
        self.assertEqual(code_st, 200)
        self.assertLess(st_doc["stereo_collision"]["stereo_corroboration_score"], 0.15)

        # 3. Runtime hot-toggle off and back on
        _, off_doc = zd.handle_protective_proxy_evaluate(
            {"mode": "toggle_bandpass_market", "enabled": False},
            repo_root=REPO_ROOT,
        )
        self.assertFalse(off_doc["bandpass_market_enabled"])
        _, on_doc = zd.handle_protective_proxy_evaluate(
            {"mode": "toggle_bandpass_market", "enabled": True},
            repo_root=REPO_ROOT,
        )
        self.assertTrue(on_doc["bandpass_market_enabled"])


if __name__ == "__main__":
    unittest.main()
