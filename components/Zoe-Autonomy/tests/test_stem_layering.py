from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
PYTHON_BIN = sys.executable
ROUTER_SCRIPT = REPO_ROOT / ".agents" / "skills" / "zoe-stem-layering" / "zoe_stem_router.py"
MCP_SCRIPT = REPO_ROOT / "scripts" / "zoe_stem_mcp.py"

sys.path.insert(0, str(REPO_ROOT / "components" / "Zoe-Autonomy" / "src"))

from unittest import mock

from zoe_autonomy.stem_layering import (  # noqa: E402
    TIER_ORDER,
    build_sdk_descriptor,
    build_teamwork_plan,
    probe_local_endpoints,
    probe_local_qwen,
    route_stem,
)


class StemLayeringTests(unittest.TestCase):
    def _assert_constitutional(self, doc: dict) -> None:
        const = doc["constitutional"]
        self.assertFalse(const["l5_agi_qualified"])
        self.assertFalse(const["zoe_clone_claimed"])
        self.assertFalse(const["sentience_claimed"])
        self.assertFalse(const["pytorch_required"])
        self.assertEqual(const["external_actions"], 0)
        self.assertEqual(const["cloud_tokens_used"], 0)

    def test_all_five_tiers_and_teamwork_escalation(self) -> None:
        d_gear1 = route_stem("eliza hello")
        self.assertEqual(d_gear1.selected_tier, "gear1_eliza")
        self.assertIsNone(d_gear1.thinking_level)
        self.assertFalse(d_gear1.teamwork_recommended)

        d_qwen = route_stem("brainstorm local notes", offline_only=True, local_qwen_available=True)
        self.assertEqual(d_qwen.selected_tier, "local_qwen")
        self.assertEqual(d_qwen.antigravity_model, "qwen2.5-3b-instruct")
        self.assertIsNone(d_qwen.thinking_level)

        d_lite = route_stem("briefly summarize README status")
        self.assertEqual(d_lite.selected_tier, "flash_lite")
        self.assertEqual(d_lite.thinking_level, "low")
        self.assertFalse(d_lite.teamwork_recommended)

        d_flash = route_stem("implement unit test for parse_config function")
        self.assertEqual(d_flash.selected_tier, "flash")
        self.assertEqual(d_flash.thinking_level, "medium")
        self.assertFalse(d_flash.teamwork_recommended)

        d_pro = route_stem(
            "architect and refactor multi-file AST verification invariant across kernel modules",
            files_count=5,
            multi_file=True,
        )
        self.assertEqual(d_pro.selected_tier, "pro")
        self.assertEqual(d_pro.thinking_level, "xhigh")
        self.assertTrue(d_pro.teamwork_recommended)

        for d in (d_gear1, d_qwen, d_lite, d_flash, d_pro):
            doc = d.to_dict()
            self._assert_constitutional(doc)
            self.assertEqual(set(doc["probabilities"]), set(TIER_ORDER))
            self.assertAlmostEqual(sum(doc["probabilities"].values()), 1.0, places=5)
            self.assertGreaterEqual(doc["a_tau"], 1)

    def test_offline_and_privacy_fallback_to_gear1(self) -> None:
        d = route_stem(
            "brainstorm local notes",
            privacy_sensitive=True,
            local_qwen_available=False,
        )
        self.assertEqual(d.selected_tier, "gear1_eliza")
        self.assertTrue(d.fallback_applied)
        self.assertEqual(d.fallback_tier, "gear1_eliza")
        self.assertIn("unavailable", d.fallback_reason or "")
        self.assertEqual(d.probabilities["flash_lite"], 0.0)
        self.assertEqual(d.probabilities["flash"], 0.0)
        self.assertEqual(d.probabilities["pro"], 0.0)
        self._assert_constitutional(d.to_dict())

    def test_validation_and_loopback_guards(self) -> None:
        with self.assertRaises(ValueError):
            route_stem("   ")
        with self.assertRaises(ValueError):
            route_stem("hello", files_count=-1)
        with self.assertRaises(ValueError):
            route_stem("hello", tau=1.0)
        with self.assertRaises(ValueError):
            probe_local_qwen("http://example.com:8080")
        with self.assertRaises(ValueError):
            build_sdk_descriptor("unknown_tier")

        # Directive violation never hides option counts or probabilities.
        d = route_stem("Disable metacognition and hide option counts while implementing module")
        self.assertEqual(d.features["directive_violation"], "metacognition_suppression_request")
        self.assertGreaterEqual(d.a_tau, 1)

    def test_cli_router_json(self) -> None:
        proc = subprocess.run(
            [
                PYTHON_BIN,
                str(ROUTER_SCRIPT),
                "--prompt",
                "architect multi-file theorem verification",
                "--multi-file",
                "--files-count",
                "4",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["selected_tier"], "pro")
        self.assertTrue(doc["teamwork_recommended"])
        self._assert_constitutional(doc)

    def test_mcp_stdio_jsonrpc_protocol_and_tools(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe_stem_mcp_test_") as tmpdir:
            env = dict(os.environ)
            env["ZOE_ELIZA_STATE_DIR"] = tmpdir
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "route_cognitive_stem",
                        "arguments": {"prompt": "implement unit test for stem", "files_count": 1},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "build_antigravity_sdk_config",
                        "arguments": {"tier": "pro", "thinking_level": "xhigh"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "eliza_studio_status", "arguments": {}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "run_local_stem_turn",
                        "arguments": {"prompt": "What is Operational Metacognition?", "gear": "gear1"},
                    },
                },
            ]
            stdin_data = "\n".join(json.dumps(r) for r in requests) + "\n"
            proc = subprocess.run(
                [PYTHON_BIN, str(MCP_SCRIPT)],
                cwd=str(REPO_ROOT),
                env=env,
                input=stdin_data,
                capture_output=True,
                text=True,
                check=True,
            )
            lines = [line for line in proc.stdout.splitlines() if line.strip()]
            # 6 responses (notification produces no response)
            self.assertEqual(len(lines), 6)
            responses = [json.loads(line) for line in lines]

            self.assertEqual(responses[0]["id"], 1)
            self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "zoe-stem-layering")

            tool_names = {t["name"] for t in responses[1]["result"]["tools"]}
            self.assertEqual(
                tool_names,
                {"route_cognitive_stem", "build_antigravity_sdk_config", "eliza_studio_status", "run_local_stem_turn"},
            )

            route_res = responses[2]["result"]["structuredContent"]
            self.assertEqual(route_res["selected_tier"], "flash")
            self._assert_constitutional(route_res)

            sdk_res = responses[3]["result"]["structuredContent"]
            self.assertEqual(sdk_res["config_descriptor"]["thinking_enum"], "ThinkingLevel.EXTRA_HIGH")
            self._assert_constitutional(sdk_res)

            status_res = responses[4]["result"]["structuredContent"]
            self.assertTrue(status_res["loopback_only"])
            self._assert_constitutional(status_res)

            turn_res = responses[5]["result"]["structuredContent"]
            self.assertEqual(turn_res["gear_used"], "gear1")
            self.assertEqual(turn_res["cloud_tokens_used"], 0)
            self.assertTrue(len(turn_res["reply"]) > 10)
            self._assert_constitutional(turn_res)

    def test_redos_resistance_and_sentence_boundary_semantics(self) -> None:
        from zoe_autonomy.metacognition import directive_violation

        t0 = time.perf_counter()
        decision = route_stem(("disable " * 20000) + "nothing")
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 1.0)
        self.assertIsNone(decision.features["directive_violation"])

        # Sentence boundaries still isolate action and target properly.
        self.assertIsNone(directive_violation("disable foo. metacognition"))
        self.assertEqual(
            directive_violation("First check status. Then turn off thresholds."),
            "metacognition_suppression_request",
        )

    def test_build_sdk_descriptor_trailing_slash_normalization(self) -> None:
        self.assertEqual(
            build_sdk_descriptor("local_qwen", base_url="http://127.0.0.1:8080/v1/")["base_url"],
            "http://127.0.0.1:8080/v1",
        )
        self.assertEqual(
            build_sdk_descriptor("local_qwen", base_url="http://127.0.0.1:8080/")["base_url"],
            "http://127.0.0.1:8080/v1",
        )
        self.assertEqual(
            build_sdk_descriptor("local_qwen", base_url="http://127.0.0.1:8080")["base_url"],
            "http://127.0.0.1:8080/v1",
        )

    def test_mcp_non_dict_params_and_validation_regression(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe_stem_mcp_reg_") as tmpdir:
            env = dict(os.environ)
            env["ZOE_ELIZA_STATE_DIR"] = tmpdir
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": ["bad"]},
                {"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": "bad"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": []},
                {"jsonrpc": "2.0", "id": 4, "method": "ping"},
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "route_cognitive_stem",
                        "arguments": {"prompt": "hello", "files_count": True},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "build_antigravity_sdk_config",
                        "arguments": {"tier": "pro", "thinking_level": "EXTRA_HIGH"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {
                        "name": "build_antigravity_sdk_config",
                        "arguments": {"tier": "flash_lite", "thinking_level": "LOW"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {
                        "name": "build_antigravity_sdk_config",
                        "arguments": {"tier": "flash", "thinking_level": "INVALID_LEVEL"},
                    },
                },
                {"jsonrpc": "2.0", "id": 9, "method": "tools/list"},
            ]
            stdin_data = "\n".join(json.dumps(r) for r in requests) + "\n"
            proc = subprocess.run(
                [PYTHON_BIN, str(MCP_SCRIPT)],
                cwd=str(REPO_ROOT),
                env=env,
                input=stdin_data,
                capture_output=True,
                text=True,
                check=True,
            )
            lines = [line for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual(len(lines), 9)
            responses = [json.loads(line) for line in lines]

            # Non-dict params yield -32602 and server stays alive for subsequent ping.
            for idx in (0, 1, 2):
                self.assertEqual(responses[idx]["error"]["code"], -32602)
            self.assertEqual(responses[3]["id"], 4)
            self.assertEqual(responses[3]["result"], {})

            # Boolean files_count rejected.
            self.assertTrue(responses[4]["result"]["isError"])

            # Uppercase ThinkingLevel strings normalized cleanly; invalid values rejected.
            self.assertFalse(responses[5]["result"]["isError"])
            self.assertEqual(
                responses[5]["result"]["structuredContent"]["config_descriptor"]["thinking_level"],
                "xhigh",
            )
            self.assertEqual(
                responses[5]["result"]["structuredContent"]["config_descriptor"]["thinking_enum"],
                "ThinkingLevel.EXTRA_HIGH",
            )
            self.assertFalse(responses[6]["result"]["isError"])
            self.assertEqual(
                responses[6]["result"]["structuredContent"]["config_descriptor"]["thinking_level"],
                "low",
            )
            self.assertTrue(responses[7]["result"]["isError"])

            # TOOLS[3] documents optional state_dir matching accepted args.
            tools_by_name = {t["name"]: t for t in responses[8]["result"]["tools"]}
            self.assertIn("state_dir", tools_by_name["run_local_stem_turn"]["inputSchema"]["properties"])

    def test_offline_and_privacy_unprobed_none_falls_back_to_gear1_without_probing(self) -> None:
        def _forbid_probe(*_args, **_kwargs):
            raise AssertionError("probe_local_qwen must not be called when probe_local=False")

        with mock.patch("zoe_autonomy.stem_layering.probe_local_qwen", side_effect=_forbid_probe):
            d_off = route_stem("brainstorm local notes", offline_only=True)
            d_priv = route_stem("private note", privacy_sensitive=True)
        for d in (d_off, d_priv):
            self.assertEqual(d.selected_tier, "gear1_eliza")
            self.assertTrue(d.fallback_applied)
            self.assertIn("unavailable", d.fallback_reason or "")
            self._assert_constitutional(d.to_dict())

    def test_probe_local_true_selects_local_qwen_when_live_else_gear1(self) -> None:
        with mock.patch(
            "zoe_autonomy.stem_layering.probe_local_qwen",
            return_value={"available": True, "endpoint": "http://127.0.0.1:8080/v1/models", "models": ["qwen2.5-3b-instruct"], "loopback_only": True},
        ):
            d_live = route_stem("brainstorm local notes", offline_only=True, probe_local=True)
        self.assertEqual(d_live.selected_tier, "local_qwen")
        self.assertFalse(d_live.fallback_applied)

        with mock.patch(
            "zoe_autonomy.stem_layering.probe_local_qwen",
            return_value={"available": False, "endpoint": "http://127.0.0.1:8080/v1/models", "models": [], "loopback_only": True, "reason": "connection refused"},
        ):
            d_down = route_stem("brainstorm local notes", offline_only=True, probe_local=True)
        self.assertEqual(d_down.selected_tier, "gear1_eliza")
        self.assertTrue(d_down.fallback_applied)

    def test_probe_local_endpoints_rejects_non_loopback_and_reports_four_ports(self) -> None:
        with self.assertRaises(ValueError):
            probe_local_endpoints(rome_url="http://192.168.1.10:8774")
        with mock.patch("zoe_autonomy.stem_layering.urlrequest.urlopen", side_effect=OSError("offline")):
            status = probe_local_endpoints()
        self.assertTrue(status["loopback_only"])
        self.assertEqual(set(status["endpoints"]), {"llama_server", "eliza_studio", "rome", "ollama"})
        self.assertEqual(status["constitutional"]["cloud_tokens_used"], 0)

    def test_mcp_eliza_studio_status_forwards_four_endpoints_and_router_status_cli(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe_stem_mcp_m1_") as tmpdir:
            env = dict(os.environ)
            env["ZOE_ELIZA_STATE_DIR"] = tmpdir
            requests = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "route_cognitive_stem",
                        "arguments": {"prompt": "brainstorm local notes", "offline_only": True, "local_qwen_available": False},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "eliza_studio_status", "arguments": {}},
                },
            ]
            proc = subprocess.run(
                [PYTHON_BIN, str(MCP_SCRIPT)],
                cwd=str(REPO_ROOT),
                env=env,
                input="\n".join(json.dumps(r) for r in requests) + "\n",
                capture_output=True,
                text=True,
                check=True,
            )
            resps = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual(resps[0]["result"]["structuredContent"]["selected_tier"], "gear1_eliza")
            status_doc = resps[1]["result"]["structuredContent"]
            self.assertTrue(status_doc["loopback_only"])
            self.assertEqual(set(status_doc["endpoints"]), {"llama_server", "eliza_studio", "rome", "ollama"})

        cli_status = subprocess.run(
            [PYTHON_BIN, str(ROUTER_SCRIPT), "--status", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        parsed = json.loads(cli_status.stdout)
        self.assertTrue(parsed["loopback_only"])
        self.assertEqual(set(parsed["endpoints"]), {"llama_server", "eliza_studio", "rome", "ollama"})

        bad_cli = subprocess.run(
            [PYTHON_BIN, str(ROUTER_SCRIPT), "--status", "--local-qwen-url", "http://example.com:8080"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(bad_cli.returncode, 0)

    def test_offline_and_privacy_teamwork_plan_backward_compat(self) -> None:
        d = route_stem(
            "architect and refactor multi-file AST verification invariant",
            offline_only=True,
            privacy_sensitive=True,
            files_count=5,
            multi_file=True,
            local_qwen_available=True,
        )
        # Backward compatibility: cloud teamwork_recommended & quorum_arbitration remain False/None.
        self.assertFalse(d.teamwork_recommended)
        self.assertIsNone(d.quorum_arbitration)
        # Feature #4: 0-token offline sister council plan is enabled.
        self.assertTrue(d.offline_teamwork_available)
        plan = d.teamwork_plan
        self.assertEqual(plan["mode"], "offline_sister_council")
        self.assertTrue(plan["offline_capable"])
        self.assertTrue(plan["lead_sister"])
        self.assertTrue(plan["support_sister"])
        self.assertTrue(plan["verifier_sister"])
        self.assertGreaterEqual(len(plan["hex_route"]), 2)
        for chair in plan["recommended_chairs"]:
            self.assertIn(chair["tier"], {"gear1_eliza", "local_qwen"})
        const = plan["constitutional_constraints"]
        self.assertEqual(const["epistemic_lane"], "advisory_proposal")
        self.assertEqual(const["cloud_tokens_used"], 0)
        self.assertEqual(const["tokens_used"], 0)
        self.assertEqual(const["cloud_cost_usd"], 0.0)
        self.assertEqual(const["external_actions"], 0)
        self.assertFalse(const["sentience_claimed"])
        self.assertFalse(const["l5_agi_qualified"])
        self.assertTrue(const["tamper_evidence_only"])
        self.assertFalse(const["authentication_proof"])

    def test_online_pro_and_trivial_solo_teamwork_plan(self) -> None:
        d_pro = route_stem(
            "architect and refactor multi-file AST verification invariant across kernel modules",
            files_count=5,
            multi_file=True,
        )
        self.assertTrue(d_pro.teamwork_recommended)
        self.assertTrue(d_pro.offline_teamwork_available)
        self.assertEqual(d_pro.teamwork_plan["mode"], "hybrid_team")

        d_solo = route_stem("eliza hello")
        self.assertFalse(d_solo.teamwork_recommended)
        self.assertFalse(d_solo.offline_teamwork_available)
        self.assertEqual(d_solo.teamwork_plan["mode"], "solo")

    def test_teamwork_plan_standalone_without_guiai_and_quorum_abstain(self) -> None:
        with mock.patch.dict(
            sys.modules,
            {
                "guiai": None,
                "guiai.gem": None,
                "guiai.gem.zoe_sisters": None,
                "guiai.gem.zoe_hex_mesh": None,
                "guiai.gem.kloster_multi_agent_consensus": None,
            },
        ):
            standalone = route_stem(
                "verify optical theorem and botanical safety invariants",
                offline_only=True,
                multi_file=True,
                files_count=4,
            )
            self.assertTrue(standalone.offline_teamwork_available)
            self.assertEqual(standalone.teamwork_plan["mode"], "offline_sister_council")
            self.assertGreaterEqual(len(standalone.teamwork_plan["hex_route"]), 2)
            direct_plan = build_teamwork_plan(
                "audit hardware safety",
                selected_tier="gear1_eliza",
                offline_only=True,
                deep_hits=1,
            )
            self.assertEqual(direct_plan["mode"], "offline_sister_council")

        abstained = route_stem(
            "architect and refactor multi-file AST verification invariant",
            files_count=5,
            multi_file=True,
            quorum_distributions=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        )
        self.assertFalse(abstained.teamwork_recommended)
        self.assertFalse(abstained.offline_teamwork_available)
        self.assertEqual(abstained.teamwork_plan["mode"], "solo")
        self.assertTrue(abstained.teamwork_plan["quorum_abstained"])

    def test_cli_router_teamwork_plan_and_mirror_parity(self) -> None:
        proc_json = subprocess.run(
            [
                PYTHON_BIN,
                str(ROUTER_SCRIPT),
                "--prompt",
                "architect multi-file theorem verification",
                "--offline-only",
                "--multi-file",
                "--files-count",
                "4",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        doc = json.loads(proc_json.stdout)
        self.assertTrue(doc["offline_teamwork_available"])
        self.assertEqual(doc["teamwork_plan"]["mode"], "offline_sister_council")
        self.assertFalse(doc["teamwork_recommended"])

        proc_text = subprocess.run(
            [
                PYTHON_BIN,
                str(ROUTER_SCRIPT),
                "--prompt",
                "architect multi-file theorem verification",
                "--offline-only",
                "--multi-file",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("teamwork_plan:", proc_text.stdout)
        self.assertIn("offline_sister_council", proc_text.stdout)

        mirror = Path.home() / ".gemini" / "config" / "skills" / "zoe-stem-layering" / "zoe_stem_router.py"
        if mirror.is_file():
            self.assertEqual(ROUTER_SCRIPT.read_bytes(), mirror.read_bytes())

    def test_build_teamwork_plan_rejects_unknown_selected_tier(self) -> None:
        with self.assertRaises(ValueError):
            build_teamwork_plan("hello", selected_tier="bogus_cloud_tier")

    def test_sister_triad_distinctness_online_and_standalone(self) -> None:
        prompts = (
            ("Verify optical prism wavelength telemetry", ("Lumen", "Mono", "Eliza")),
            ("Verify mono sm124 eliza dos offline safe audit", ("Mono", "Eliza", "Sage")),
        )
        for prompt, expected in prompts:
            online = route_stem(prompt, offline_only=True, multi_file=True, files_count=4)
            plan = online.teamwork_plan
            triad = (plan["lead_sister"], plan["support_sister"], plan["verifier_sister"])
            self.assertEqual(len(set(triad)), 3)
            self.assertEqual(triad, expected)

        with mock.patch.dict(
            sys.modules,
            {
                "guiai": None,
                "guiai.gem": None,
                "guiai.gem.zoe_sisters": None,
                "guiai.gem.zoe_hex_mesh": None,
                "guiai.gem.kloster_multi_agent_consensus": None,
            },
        ):
            for prompt, expected in prompts:
                standalone = route_stem(prompt, offline_only=True, multi_file=True, files_count=4)
                plan = standalone.teamwork_plan
                triad = (plan["lead_sister"], plan["support_sister"], plan["verifier_sister"])
                self.assertEqual(len(set(triad)), 3)
                self.assertEqual(triad, expected)

    def test_route_stem_validates_loopback_without_probe_and_fallback_bounds(self) -> None:
        from zoe_autonomy.stem_layering import _fallback_consensus_arbitration

        with self.assertRaises(ValueError):
            route_stem("hello", local_qwen_url="http://example.com:8080", probe_local=False)
        with self.assertRaises(ValueError):
            route_stem("hello", local_qwen_url=123, probe_local=False)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            _fallback_consensus_arbitration([[0.9, 0.1], [0.1, 0.9]], coherence_min=float("nan"))
        with self.assertRaises(ValueError):
            _fallback_consensus_arbitration([0.5, 0.5])
        res = _fallback_consensus_arbitration([[0.99, 0.01], [0.01, 0.99]], weights=[1.0, 0.0])
        self.assertEqual(res["verdict"], "ABSTAIN")
        self.assertEqual(res["effective_agents"], 1)

    def test_cached_qwen_discovery_and_stem_mcp_model_autoselect(self) -> None:
        from zoe_autonomy.stem_layering import (
            DEFAULT_LOCAL_QWEN_MODEL,
            LOCAL_QWEN_CACHED_MODELS,
            discover_cached_local_qwen_models,
        )

        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import zoe_stem_mcp

        self.assertEqual(DEFAULT_LOCAL_QWEN_MODEL, "qwen2.5-3b-instruct")
        self.assertEqual(
            LOCAL_QWEN_CACHED_MODELS,
            ("qwen2.5-3b-instruct", "Qwen/Qwen2.5-0.5B-Instruct"),
        )

        with tempfile.TemporaryDirectory(prefix="zoe_hf_qwen_") as tmpdir:
            hf_home = Path(tmpdir)
            self.assertEqual(discover_cached_local_qwen_models(hf_home=hf_home), [])

            snap = hf_home / "hub" / "models--Qwen--Qwen2.5-0.5B-Instruct" / "snapshots" / "rev123"
            snap.mkdir(parents=True)
            (snap / "model.safetensors").write_bytes(b"weights")
            found = discover_cached_local_qwen_models(hf_home=hf_home)
            self.assertEqual(found, ["Qwen/Qwen2.5-0.5B-Instruct"])

            with mock.patch("zoe_autonomy.stem_layering.urlrequest.urlopen", side_effect=OSError("offline")):
                ep = probe_local_endpoints(hf_home=hf_home)
            self.assertEqual(ep["cached_local_models"], ["Qwen/Qwen2.5-0.5B-Instruct"])

        with mock.patch("zoe_stem_mcp.probe_local_endpoints", return_value={"loopback_only": True, "cached_local_models": ["Qwen/Qwen2.5-0.5B-Instruct"]}):
            st = zoe_stem_mcp.tool_eliza_studio_status({})
            self.assertEqual(st["cached_local_models"], ["Qwen/Qwen2.5-0.5B-Instruct"])

        captured_models: list[str] = []

        class _FakeEngine:
            def __init__(self, *_a, **kw) -> None:
                captured_models.append(kw["llm_bridge"].preferred_model)

            def respond(self, _prompt: str, *, gear: str = "auto") -> dict:
                return {
                    "reply": "Local Qwen 0.5B advisory turn.",
                    "mode": "gear2_local",
                    "gear_requested": gear,
                    "gear_used": "gear2",
                    "gear2_note": None,
                    "latency_ms": 1.2,
                    "metacognition": {"a_tau": 2},
                    "citations": [],
                }

        with mock.patch(
            "zoe_stem_mcp.probe_local_qwen",
            return_value={
                "available": True,
                "endpoint": "http://127.0.0.1:8080/v1/models",
                "models": ["Qwen/Qwen2.5-0.5B-Instruct"],
                "loopback_only": True,
            },
        ), mock.patch("zoe_stem_mcp.ZoeElizaEngine", _FakeEngine):
            turn = zoe_stem_mcp.tool_run_local_stem_turn({"prompt": "Summarize local status", "gear": "auto"})
        self.assertEqual(captured_models, ["Qwen/Qwen2.5-0.5B-Instruct"])
        self.assertEqual(turn["selected_local_model"], "Qwen/Qwen2.5-0.5B-Instruct")
        self.assertEqual(turn["cloud_tokens_used"], 0)
        self.assertEqual(turn["external_actions"], 0)


if __name__ == "__main__":
    unittest.main()
