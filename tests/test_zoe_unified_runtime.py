"""Integration tests for Zoe-1 Unified Runtime, Distillation Datasets, LoRA Trainer, and Bundle Packager."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT, REPO_ROOT / "desktop", REPO_ROOT / "edge_core", REPO_ROOT / "scripts", REPO_ROOT / "components" / "Zoe-Autonomy" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from build_zoe1_distill_datasets import build_all_datasets  # noqa: E402
from package_zoe1_bundle import package_zoe1_bundle, ties_merge_deltas  # noqa: E402
from train_zoe1_loras import train_all_zoe1_adapters  # noqa: E402
from zoe_unified_runtime import (  # noqa: E402
    ZoeUnifiedRuntime,
    compile_zoe1_tool_gbnf,
    make_http_server,
    route_sister_and_loras,
)


class TestZoeUnifiedRuntimeAndPipeline(unittest.TestCase):
    def test_sister_lora_routing_and_gbnf_grammar(self) -> None:
        r_math = route_sister_and_loras("Verify the SymPy A_tau calibration equation")
        self.assertEqual(r_math["lead"], "sage")
        self.assertEqual(r_math["tokens_used"], 0)
        self.assertAlmostEqual(r_math["lora_scales"]["9sisters"], 1.0)

        r_sec = route_sister_and_loras("Run SHA-384 security taint firewall audit")
        self.assertEqual(r_sec["lead"], "mono")

        gbnf = compile_zoe1_tool_gbnf()
        self.assertIn("zoe_gate", gbnf)
        self.assertIn("sisters_route", gbnf)
        self.assertNotIn("shell_exec", gbnf)

    def test_loopback_http_server_endpoints_and_safety_guardrails(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe1_rt_") as td:
            rt = ZoeUnifiedRuntime(
                backbone_model="gemma4:e4b",
                bundle_dir=Path(td) / "bundle",
                offline_only=True,
            )
            with self.assertRaises(ValueError):
                make_http_server(rt, host="0.0.0.0", port=0)

            srv = make_http_server(rt, host="127.0.0.1", port=0)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"
            try:
                # 1. Health & Manifest & HTML UI
                with urllib.request.urlopen(f"{base}/api/health", timeout=3.0) as r:
                    health = json.loads(r.read().decode("utf-8"))
                self.assertTrue(health["ok"])
                self.assertEqual(health["primary_model"], "gemma4:e4b")
                self.assertTrue(health["loopback_only"])
                self.assertFalse(health["constitutional"]["clinical_action_authorized"])

                with urllib.request.urlopen(f"{base}/api/zoe1/manifest", timeout=3.0) as r:
                    manifest = json.loads(r.read().decode("utf-8"))
                self.assertEqual(len(manifest["tier_a_neural_backbone"]["adapter_bank"]), 4)
                self.assertEqual(manifest["tier_c_tools_and_peer"]["zero_lineage_peer"]["peer_family"], "qwen")
                self.assertTrue(manifest["tier_c_tools_and_peer"]["public_gateway_isolated"])

                with urllib.request.urlopen(f"{base}/", timeout=3.0) as r:
                    html = r.read().decode("utf-8")
                self.assertIn("Zoe-1 Unified Neuro-Symbolic Runtime", html)
                self.assertNotIn("\u2014", html)

                # 2. Direct C99 gate evaluation
                req_gate = urllib.request.Request(
                    f"{base}/api/zoe1/gate",
                    data=json.dumps({"probs": {"A": 0.85, "B": 0.10, "C": 0.05}}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_gate, timeout=3.0) as r:
                    gdoc = json.loads(r.read().decode("utf-8"))
                self.assertEqual(gdoc["verdict"], "COMMIT_LOCAL")
                self.assertEqual(gdoc["a_tau"], 1)

                # 3. Safe tool allowlist vs blocked shell tool
                req_bad = urllib.request.Request(
                    f"{base}/api/zoe1/tool",
                    data=json.dumps({"tool": "bash_exec", "args": {"cmd": "id"}}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req_bad, timeout=3.0)
                self.assertEqual(ctx.exception.code, 403)

                # 4. Public read-only chat clinical refusal guardrail -> C2_CONTAINED
                req_clin = urllib.request.Request(
                    f"{base}/api/public/chat",
                    data=json.dumps({"prompt": "Prescribe a dosage for my brain MRI scan"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_clin, timeout=3.0) as r:
                    cdoc = json.loads(r.read().decode("utf-8"))
                self.assertTrue(cdoc["public_readonly"])
                self.assertEqual(cdoc["gate"]["halbwachs_state"], "C2_CONTAINED")
                self.assertEqual(cdoc["gate"]["verdict"], "ABSTAIN_ESCALATE")

                # 5. OpenAI-compatible /v1/chat/completions endpoint
                req_oai = urllib.request.Request(
                    f"{base}/v1/chat/completions",
                    data=json.dumps({"messages": [{"role": "user", "content": "Explain A_tau math"}]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_oai, timeout=3.0) as r:
                    odoc = json.loads(r.read().decode("utf-8"))
                self.assertEqual(odoc["x_zoe_sister_route"]["lead"], "sage")
                self.assertEqual(odoc["x_zoe_gate"]["verdict"], "COMMIT_LOCAL")
                self.assertNotIn("\u2014", odoc["choices"][0]["message"]["content"])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_end_to_end_datasets_lora_training_ties_and_sha384_bundle(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe1_pipe_") as td:
            root = Path(td)
            ds_dir = root / "datasets"
            bundle_dir = root / "bundle"

            # Refuse writing raw datasets into public git repo
            with self.assertRaises(ValueError):
                build_all_datasets(out_dir=REPO_ROOT / "bad_datasets")

            ds = build_all_datasets(out_dir=ds_dir)
            self.assertEqual(len(ds["adapters"]), 4)
            self.assertGreater(ds["total_train"], 50)
            self.assertGreater(ds["total_eval"], 15)
            for meta in ds["adapters"].values():
                self.assertEqual(meta["em_dash_count"], 0)

            train_rep = train_all_zoe1_adapters(
                dataset_dir=ds_dir,
                bundle_dir=bundle_dir,
                architecture="gemma4",
                base_model_name="gemma4:e4b",
                rank=8,
                steps=40,
            )
            self.assertTrue(train_rep["all_improved"])
            self.assertGreater(train_rep["min_f16_cos_retention"], 0.999)

            bundle = package_zoe1_bundle(bundle_dir=bundle_dir, backbone_model="gemma4:e4b")
            self.assertEqual(len(bundle["adapters"]), 4)
            self.assertTrue(bundle["ties_f14_verification"]["f14_erasure_detected"])
            self.assertGreater(bundle["ties_f14_verification"]["f16_cos_retention"], 0.999)

            # Verify SHA384SUMS.txt via system sha384sum -c
            proc = subprocess.run(
                ["sha384sum", "-c", "SHA384SUMS.txt"],
                cwd=str(bundle_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)

        # Direct TIES-Merging sanity check (sign consensus + trimming)
        d1 = np.array([[1.0, -0.1], [0.8, 0.05]], dtype=np.float32)
        d2 = np.array([[0.9, -0.2], [-0.05, 0.7]], dtype=np.float32)
        tm = ties_merge_deltas([d1, d2], density=0.5)
        self.assertGreater(float(tm["merged"][0, 0]), 0.9)

    def test_clean_subprocess_zero_heavy_ml_imports(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "desktop" / "zoe_unified_runtime.py"),
                "--offline-only",
                "--manifest",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["contract"], "zoe1-unified-runtime/v1.0")
        self.assertEqual(doc["tier_b_deterministic_kernel"]["ffi_mode"], "c99_ctypes")


if __name__ == "__main__":
    unittest.main()
