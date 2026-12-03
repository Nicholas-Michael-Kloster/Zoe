"""Verification suite for Zoe GEM OS Carbon v5.0, Mobile OS/App Carbon v5.0, 9-Sister Audit, and 10-Book Pricing Engine."""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parents[1]
_GUIAI_ROOT = _REPO_ROOT / "guiai-lab"
if str(_GUIAI_ROOT) not in sys.path:
    sys.path.insert(0, str(_GUIAI_ROOT))

from guiai.gem.nuclide_pricing_strategy_engine import (  # noqa: E402
    NUCLIDE_6_PILLAR_CATALOG,
    OREILLY_10_PRICING_BOOKS,
    NuClidePricingStrategyEngine,
)
from guiai.gem.zoe_gem_and_mobile_os_carbon_v5 import (  # noqa: E402
    NineSistersCarbonAuditor,
    ZoeGemOSCarbonV5,
    ZoeMobileAppCarbonV5,
    ZoeMobileOSCarbonV5,
)


def test_gem_os_carbon_v5_vdi_non_overlap_and_receipts() -> None:
    os_shell = ZoeGemOSCarbonV5()
    tiling = os_shell.verify_vdi_tiling_non_overlap()
    assert tiling["vdi_non_overlap_verified"] is True
    assert tiling["overlap_count"] == 0
    assert tiling["total_registered_workspaces"] == 6

    r1 = os_shell.dispatch_command("open ablation spatial ir")
    r2 = os_shell.dispatch_command("open pricing desk")
    assert r1["active_workspace"] == "ABLATION.APP"
    assert r2["active_workspace"] == "PRICING_DESK.APP"
    assert r1["receipt_sha384"] != r2["receipt_sha384"]
    assert r2["advisory_only"] is True
    assert r2["clinical_action_authorized"] is False


def test_mobile_os_and_app_carbon_v5_governor_and_kevlar() -> None:
    low_batt = ZoeMobileOSCarbonV5(battery_pct=12.0).select_mobile_stem_and_refresh(task_complexity_a_tau=8)
    assert low_batt["selected_stem_tier"] == "gear1_eliza"
    assert low_batt["ltpo_refresh_hz"] == 60
    assert low_batt["cloud_tokens_used"] == 0

    high_batt = ZoeMobileOSCarbonV5(battery_pct=88.0, offline_lock=True).select_mobile_stem_and_refresh(task_complexity_a_tau=4)
    assert high_batt["selected_stem_tier"] == "local_qwen_npu"
    assert high_batt["ltpo_refresh_hz"] == 120
    assert high_batt["zapps_count"] == 15

    assert ZoeMobileOSCarbonV5.audit_mobile_ipc_uri("zoe://talk/theorem21")["allowed"] is True
    assert ZoeMobileOSCarbonV5.audit_mobile_ipc_uri("javascript:alert(1)")["allowed"] is False

    snap = ZoeMobileAppCarbonV5.build_mobile_snapshot("vision_hud", battery_pct=91.0)
    assert snap["verified_baselines"]["android_junit_passed"] == 162
    assert snap["verified_baselines"]["pixel7_espresso_passed"] == 50
    assert snap["constitutional"]["l5_agi_qualified"] is False


def test_nine_sisters_carbon_scorecard_improvement() -> None:
    audit = NineSistersCarbonAuditor.run_full_ecosystem_audit()
    assert audit["domain_count"] == 10
    assert audit["mean_carbon_v5_score"] >= 98.0
    assert audit["net_improvement_pts"] >= 40.0
    assert len(audit["audit_sha384"]) == 96


def test_oreilly_10_book_pricing_engine_and_humanitarian_fence() -> None:
    assert len(OREILLY_10_PRICING_BOOKS) == 10
    assert len(NUCLIDE_6_PILLAR_CATALOG) == 18

    summary = NuClidePricingStrategyEngine.audit_catalog_profitability_and_ethics()
    assert summary["humanitarian_prosthetics_cad_free"] is True
    assert summary["min_commercial_contribution_margin"] >= 0.58
    assert summary["direct_researcher_support"]["x_handle"] == "@nicholasplus"
    assert summary["direct_researcher_support"]["cashapp_cashtag"] == "$nicholasplus"

    eve = NuClidePricingStrategyEngine.compute_nagle_eve(4500.0, 3000.0, 500.0, value_capture_share=0.20)
    assert eve["total_eve_usd"] == 7000.0
    assert eve["recommended_value_price_usd"] == 5000.0
    assert eve["customer_surplus_usd"] == 2000.0

    oyer = NuClidePricingStrategyEngine.compute_oyer_gov_rate_buildup()
    assert 270.0 <= oyer["fully_burdened_bill_rate_usd"] <= 285.0

    sen_low = NuClidePricingStrategyEngine.compute_sen_smart_compute_price(utilization=0.30, kv_prefix_shared=True)
    sen_high = NuClidePricingStrategyEngine.compute_sen_smart_compute_price(utilization=0.95, kv_prefix_shared=False)
    assert sen_low["local_edge_price_usd"] == 0.0
    assert sen_high["effective_cloud_burst_per_1k_usd"] > sen_low["effective_cloud_burst_per_1k_usd"] * 10.0

    wf = NuClidePricingStrategyEngine.compute_pocket_price_waterfall(6500.0, annual_discount=0.20, academic_discount=0.20, volume_discount=0.10)
    assert wf["applied_discount_pct"] == 30.0
