"""Verification tests for Qwen4-35B-A3B (1M context + MTP speculative decoding) in Zoe."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = REPO_ROOT / "desktop"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

import zoe_model_router as zmr  # noqa: E402


def test_qwen4_35b_a3b_registered_in_zoe_catalog() -> None:
    """Qwen4-35B-A3B is registered as a free local 1M-context model on port 8088."""
    by_id = {m.id: m for m in zmr.MODEL_CATALOG}
    assert "qwen4-35b-a3b" in by_id
    spec = by_id["qwen4-35b-a3b"]
    assert spec.context_tokens == 1_048_576
    assert spec.cost_tier == "free_local"
    assert spec.requires_cloud_escalation is False
    assert zmr.DEFAULT_QWEN4_8088_URL == "http://127.0.0.1:8088"
    for alias in ("qwen4", "qwen4-35b", "qwen/qwen4-35b-a3b"):
        assert zmr._MODEL_ALIASES.get(alias) == "qwen4-35b-a3b"


def test_provision_qwen4_35b_mtp_plan_json() -> None:
    """Provisioner emits a valid RAM-matched Unsloth GGUF + MTP speculative decoding plan."""
    script = REPO_ROOT / "scripts" / "provision_qwen4_35b_mtp.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script), "--plan"],
        capture_output=True,
        text=True,
        check=True,
    )
    plan = json.loads(proc.stdout)
    assert plan["contract"] == "zoe-qwen4-35b-a3b-mtp/v1"
    assert plan["license"] == "Apache-2.0"
    assert plan["endpoint"] == "http://127.0.0.1:8088/v1"
    prof = plan["selected_profile"]
    assert prof["max_native_ctx"] == 1_048_576
    assert "mtp-Qwen4-35B-A3B" in prof["mtp_file"]
    assert len(prof["shards"]) == 2
