"""Cycle 28 verification suite: Real-Token PyTorch Bio-Helix, SymPy B49-B52, F20b/F21, and Live Hive math."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import torch
import torch.nn.functional as F

from zoe_cli.bio_helix_hive import (
    _extract_choice_probs,
    _run_code_sandbox,
    exact_mcnemar_two_sided,
    frtm_prob,
    hill3,
    jensen_shannon_bits,
    kloster_a_tau,
    kloster_phi4,
)
from zoe_cli.bio_helix_torch import (
    CooperativeBioHelixAdapter,
    verify_bio_helix_torch_invariants,
)


def test_sympy_b49_to_b52_and_f21_proved() -> None:
    proof_path = Path(__file__).resolve().parent.parent / "proofs" / "verify_zoe_cycle28_real_bio_helix.py"
    spec = importlib.util.spec_from_file_location("verify_zoe_cycle28_real_bio_helix", proof_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.run_all()
    assert res["all_proved"] is True
    assert res["passed"] == 4 and res["total"] == 4
    assert "F21" in res["counterexamples_proved"]
    assert res["constitutional"]["advisory_only"] is True


def test_pytorch_bio_helix_isometry_vjp_and_zero_init_drift() -> None:
    rep = verify_bio_helix_torch_invariants()
    assert rep["ok"] is True, rep
    assert rep["d896_fwd_norm_isometry_err"] < 1e-5
    assert rep["d896_bwd_grad_isometry_err"] < 1e-5
    assert rep["d64_vjp_vs_dense_err"] < 1e-4
    assert rep["d4096_radix8_isometry_err"] < 1e-4
    assert rep["zero_init_l0_drift_err"] == 0.0


def test_waddington_exon_dropout_mitigates_f20b_monopoly() -> None:
    """Confirm Waddington exon_dropout_p prevents single-helper monopoly on multi-helper training."""
    torch.manual_seed(28)
    d = 64
    x = torch.randn(40, d)
    # Linear target transformation
    w_true = torch.randn(d, 4) * 0.5
    y = (x @ w_true).argmax(dim=-1)
    head = torch.randn(4, d) * 0.4

    mod = CooperativeBioHelixAdapter(
        d,
        num_helpers=4,
        radices=(8, 8),
        alpha_inh=2.0,
        use_lateral_inhibition=True,
        exon_dropout_p=0.35,
        init_scale=0.12,
    )
    opt = torch.optim.AdamW(mod.parameters(), lr=3e-2)
    mod.train()
    for _ in range(60):
        opt.zero_grad()
        h_out, tel = mod(x, return_telemetry=True)
        loss = F.cross_entropy(h_out @ head.T, y) + 0.25 * tel["diversity_loss"]
        loss.backward()
        opt.step()

    mod.eval()
    with torch.no_grad():
        base_acc = float(((x @ head.T).argmax(dim=-1) == y).float().mean().item())
        full_out = mod(x)
        full_acc = float(((full_out @ head.T).argmax(dim=-1) == y).float().mean().item())
        q3_accs = []
        for k in range(4):
            ko_out = mod(x, knockout_idx=k)
            q3_accs.append(float(((ko_out @ head.T).argmax(dim=-1) == y).float().mean().item()))

    assert full_acc > base_acc
    # Every single Q3 knockout retains clear uplift over frozen base (no single-helper collapse)
    assert min(q3_accs) > base_acc


def test_hive_logprob_extraction_f21_sentinel_and_code_sandbox() -> None:
    letters = ["A", "B", "C", "D"]
    mock_resp = {
        "choices": [
            {
                "message": {"content": "B"},
                "logprobs": {
                    "content": [
                        {
                            "token": "B",
                            "logprob": -0.05,
                            "top_logprobs": [
                                {"token": "B", "logprob": -0.05},
                                {"token": "A", "logprob": -3.5},
                            ],
                        }
                    ]
                },
            }
        ]
    }
    probs, pred = _extract_choice_probs(mock_resp, letters)
    assert pred == "B"
    assert kloster_a_tau(probs, 0.12) == 1
    assert kloster_phi4(probs) > 0.90

    # Counterexample F21: overconfident model has near-zero self stimulus, but D_K sentinel wakes FRTM
    p_wrong_conf = [0.99, 0.004, 0.003, 0.003]
    p_peer_right = [0.02, 0.94, 0.02, 0.02]
    s_self = 1.0 - kloster_phi4(p_wrong_conf)
    assert frtm_prob(s_self, theta=0.30) < 0.01  # Pure FRTM is blind (F21)
    dk = jensen_shannon_bits(p_wrong_conf, p_peer_right)
    assert dk > 0.70
    assert frtm_prob(max(s_self, 2.5 * dk), theta=0.30) > 0.95  # Sentinel closes F21

    # Hill n_H=3 monotonicity & exact McNemar 6:0 check
    assert hill3(0.9) > hill3(0.4) > 0.0
    assert abs(exact_mcnemar_two_sided(6, 0) - 0.03125) < 1e-12

    # Isolated Python subprocess code sandbox check
    ok, passed, total = _run_code_sandbox(
        "def add2(a, b):\n    return a + b\n",
        "add2",
        [{"args": [2, 3], "expected": 5}, {"args": [-1, 4], "expected": 3}],
    )
    assert ok is True and passed == 2 and total == 2
