"""Unit tests for Zoe-1 C99 Operational Metacognition Sampler Bridge & GGUF Metadata Sealer."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT, REPO_ROOT / "edge_core", REPO_ROOT / "scripts", REPO_ROOT / "components" / "Zoe-Autonomy" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from zoe_gguf_embed import (  # noqa: E402
    embed_zoe_metadata_gguf,
    inspect_gguf,
    measure_f14_retention,
    read_zoe_gguf_metadata,
    write_f16_lora_gguf,
)
from zoe_sampler_bridge import (  # noqa: E402
    GENESIS_SHA384,
    ZoeMetacognitionSampler,
    select_zero_lineage_peer,
)


class TestZoeSamplerBridgeAndGguf(unittest.TestCase):
    def test_c99_gate_commit_hysteresis_deliberate_abstain_and_hash_chain(self) -> None:
        sampler = ZoeMetacognitionSampler(primary_model="gemma4:e4b", tau=0.16)
        self.assertEqual(sampler.primary_family, "gemma")
        self.assertEqual(sampler.peer_spec["peer_family"], "qwen")

        # Tick 1: decisive single option -> COMMIT_LOCAL, lock_streak=1, early_exit_ready=False
        r1 = sampler.evaluate_step({"Paris": 0.86, "Lyon": 0.08, "Nice": 0.06}, compute_bandpass=True)
        self.assertEqual(r1["verdict"], "COMMIT_LOCAL")
        self.assertEqual(r1["halbwachs_state"], "C0_READY")
        self.assertEqual(r1["a_tau"], 1)
        self.assertGreaterEqual(r1["phi_4"], 0.85)
        self.assertEqual(r1["lock_streak"], 1)
        self.assertFalse(r1["early_exit_ready"])
        self.assertEqual(r1["prev_sha384"], GENESIS_SHA384)
        self.assertIsNotNone(r1["bandpass_kkt"])
        self.assertLessEqual(r1["bandpass_kkt"]["tail_leak"], 1e-12)
        self.assertLessEqual(r1["bandpass_kkt"]["kkt_residual"], 1e-10)

        # Tick 2: same top token repeats -> 2-tick pre-delayed streak clears early_exit_ready
        r2 = sampler.evaluate_step({"Paris": 0.88, "Lyon": 0.07, "Nice": 0.05})
        self.assertEqual(r2["verdict"], "COMMIT_LOCAL")
        self.assertEqual(r2["lock_streak"], 2)
        self.assertTrue(r2["early_exit_ready"])
        self.assertEqual(r2["prev_sha384"], r1["event_sha384"])

        # Tick 3: multi-modal split -> DELIBERATE, C1_ESCALATED, triggers zero-lineage peer
        r3 = sampler.evaluate_step({"Paris": 0.45, "Berlin": 0.43, "Rome": 0.12})
        self.assertEqual(r3["verdict"], "DELIBERATE")
        self.assertEqual(r3["halbwachs_state"], "C1_ESCALATED")
        self.assertEqual(r3["a_tau"], 2)
        self.assertTrue(r3["invoke_zero_lineage_peer"])
        self.assertEqual(r3["lock_streak"], 0)
        self.assertEqual(r3["prev_sha384"], r2["event_sha384"])

        # Tick 4: cross-family peer verification (gemma primary + qwen peer)
        r4 = sampler.evaluate_step(
            {"Paris": 0.45, "Berlin": 0.43, "Rome": 0.12},
            peer_probs={"Berlin": 0.80, "Paris": 0.15, "Rome": 0.05},
            peer_model="qwen3.5:4b",
        )
        self.assertTrue(r4["zero_lineage_verified"])
        self.assertGreater(r4["d_k"], 0.1)
        self.assertGreater(r4["vpin"], 0.5)

        # Tick 5: same-family peer MUST fail loudly (zero-lineage Theorem 15 guard)
        with self.assertRaises(ValueError):
            sampler.evaluate_step(
                {"Paris": 0.45, "Berlin": 0.43},
                peer_probs={"Paris": 0.45, "Berlin": 0.43},
                peer_model="gemma3:270m",
            )

        # Tick 6: flat support below tau=0.16 -> ABSTAIN_ESCALATE / C2_CONTAINED
        flat = {f"tok_{i}": 0.05 for i in range(20)}
        r6 = sampler.evaluate_step(flat)
        self.assertEqual(r6["verdict"], "ABSTAIN_ESCALATE")
        self.assertEqual(r6["halbwachs_state"], "C2_CONTAINED")
        self.assertEqual(r6["a_tau"], 0)

        # Tick 7: critical taint flag forces C2_CONTAINED regardless of sharpness
        r7 = sampler.evaluate_step({"Paris": 0.99, "Lyon": 0.01}, taint_critical=True)
        self.assertEqual(r7["verdict"], "ABSTAIN_ESCALATE")
        self.assertEqual(r7["halbwachs_state"], "C2_CONTAINED")

    def test_zero_lineage_peer_selector(self) -> None:
        p_gemma = select_zero_lineage_peer("gemma4:e4b")
        self.assertEqual(p_gemma["primary_family"], "gemma")
        self.assertNotEqual(p_gemma["peer_family"], "gemma")

        p_qwen = select_zero_lineage_peer("Qwen/Qwen4-35B-A3B")
        self.assertEqual(p_qwen["primary_family"], "qwen")
        self.assertEqual(p_qwen["peer_family"], "gemma")

    def test_f16_lora_gguf_roundtrip_embed_and_f14_retention(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zoe1_gguf_test_") as td:
            root = Path(td)
            rng = np.random.default_rng(42)
            a = rng.normal(0.0, 0.02, size=(8, 64)).astype(np.float32)
            b = rng.normal(0.0, 0.02, size=(64, 8)).astype(np.float32)

            src_lora = root / "test_lora_f16.gguf"
            rec = write_f16_lora_gguf(
                src_lora,
                {"blk.0.attn_q.weight.lora_a": a, "blk.0.attn_q.weight.lora_b": b},
                architecture="gemma4",
                alpha=16.0,
                rank=8,
                adapter_name="zoe1_test",
                base_model_name="gemma4:e4b",
            )
            self.assertEqual(rec["precision"], "F16")
            self.assertEqual(rec["tensor_count"], 2)

            orig_info = inspect_gguf(src_lora)
            with src_lora.open("rb") as fh:
                fh.seek(orig_info["data_offset"])
                orig_tensor_sha = hashlib.sha256(fh.read()).hexdigest()

            # Embed calibration + constitution KV metadata into a sealed copy without touching tensor bytes
            sealed = root / "test_lora_sealed.gguf"
            emb = embed_zoe_metadata_gguf(src_lora, sealed)
            self.assertEqual(emb["tensor_payload_sha256"], orig_tensor_sha)
            self.assertEqual(emb["tensor_count"], orig_info["tensor_count"])

            meta = read_zoe_gguf_metadata(sealed)
            self.assertTrue(meta["has_zoe_metadata"])
            self.assertTrue(meta["calibration_present"])
            self.assertTrue(meta["calibration_sha256_ok"])
            self.assertEqual(meta["constitution"]["clinical_action_authorized"], False)

            # Instantiate C99 sampler directly from the embedded GGUF metadata
            sampler = ZoeMetacognitionSampler.from_gguf(sealed, primary_model="gemma4:e4b")
            self.assertTrue(sampler.calibration_source.startswith("gguf:"))
            step = sampler.evaluate_step({"yes": 0.90, "no": 0.10})
            self.assertEqual(step["verdict"], "COMMIT_LOCAL")

        # Counterexample F14 check: Q4_0 erases small LoRA delta while F16 keeps > 0.999 cosine retention
        rng2 = np.random.default_rng(7)
        w0 = rng2.normal(0.0, 0.03, size=(128, 128)).astype(np.float32)
        dw = rng2.normal(0.0, 4e-4, size=(128, 128)).astype(np.float32)
        f14 = measure_f14_retention(w0, dw)
        self.assertTrue(f14["f14_erasure_detected"])
        self.assertLess(f14["q4_0_cos_retention"], 0.25)
        self.assertGreater(f14["f16_cos_retention"], 0.999)


if __name__ == "__main__":
    unittest.main()
