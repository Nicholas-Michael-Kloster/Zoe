"""CLI runner for the Zoe Creative Showcase opaque-box E2E test suite."""

from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

_TESTS_E2E_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS_E2E_DIR.parent
_ROOT_STR = str(_REPO_ROOT)
_PKG_STR = str(_TESTS_E2E_DIR)

# Prepend repo root and strip tests_e2e/ from sys.path to prevent dual-import registry splits.
sys.path[:] = [_ROOT_STR] + [p for p in sys.path if p not in (_ROOT_STR, _PKG_STR)]

from tests_e2e.e2e_common import RunContext, discover_tests, run_selected_tests


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_e2e.py",
        description="Opaque-box E2E test runner for Zoe Creative Showcase (Tiers 1-4).",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=_REPO_ROOT,
        help="Target showcase directory to test (default: parent of tests_e2e).",
    )
    parser.add_argument(
        "--tier",
        type=int,
        choices=[1, 2, 3, 4],
        action="append",
        default=None,
        help="Filter to specific test tier (repeatable: --tier 1 --tier 2).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Enumerate registered test cases and exit 0.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run suite self-tests against ephemeral mock & mutation fixtures.",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=None,
        help="Optional path to write structured JSON report.",
    )
    return parser


def _write_json_report(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def _handle_list(tiers: set[int] | None, json_out: Path | None) -> int:
    specs = discover_tests()
    if tiers is not None:
        specs = [s for s in specs if s.tier in tiers]

    by_tier: dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0}
    by_feature: dict[str, dict[str, int]] = {}
    for spec in specs:
        by_tier[spec.tier] = by_tier.get(spec.tier, 0) + 1
        fb = by_feature.setdefault(spec.feature, {"T1": 0, "T2": 0, "T3": 0, "T4": 0, "total": 0})
        fb[f"T{spec.tier}"] += 1
        fb["total"] += 1

    print(f"Registered E2E Tests ({len(specs)} total):")
    for spec in specs:
        print(f"  [T{spec.tier}] [{spec.feature:>3}] {spec.id} - {spec.name}")

    print("\nSummary by Tier:")
    for t in (1, 2, 3, 4):
        print(f"  Tier {t}: {by_tier.get(t, 0)}")

    print("\nSummary by Feature:")
    for feat in sorted(by_feature, key=lambda f: int(f[1:])):
        row = by_feature[feat]
        print(
            f"  {feat:>3}: total={row['total']:>3}  "
            f"T1={row['T1']:>2}  T2={row['T2']:>2}  T3={row['T3']:>2}  T4={row['T4']:>2}"
        )

    if json_out is not None:
        _write_json_report(
            json_out,
            {
                "total": len(specs),
                "by_tier": {str(k): v for k, v in by_tier.items()},
                "by_feature": by_feature,
                "tests": [
                    {
                        "id": s.id,
                        "tier": s.tier,
                        "feature": s.feature,
                        "name": s.name,
                        "module": s.module,
                    }
                    for s in specs
                ],
            },
        )
    return 0


def _handle_self_test(json_out: Path | None) -> int:
    self_mod_path = _TESTS_E2E_DIR / "test_self_suite.py"
    if not self_mod_path.is_file():
        print(
            "Self-test suite not yet installed: tests_e2e/test_self_suite.py is absent.",
            file=sys.stderr,
        )
        return 2

    mod = importlib.import_module("tests_e2e.test_self_suite")
    result = mod.run_self_tests()
    if json_out is not None and isinstance(result, dict):
        _write_json_report(json_out, result)
    if isinstance(result, dict):
        return 0 if result.get("ok", False) else 1
    return 0 if result else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    tiers = set(args.tier) if args.tier else None

    if args.list:
        return _handle_list(tiers=tiers, json_out=args.json)

    if args.self_test:
        return _handle_self_test(json_out=args.json)

    target_dir = args.target.resolve()
    if not target_dir.is_dir():
        print(f"Error: target directory does not exist: {target_dir}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="zoe_e2e_") as tmp_dir:
        ctx = RunContext.from_target(target_dir=target_dir, scratch_dir=Path(tmp_dir))
        summary = run_selected_tests(ctx, tiers=tiers)

    print(
        f"Target: {summary['target_dir']} | Tiers: {summary['tiers_requested']} | "
        f"Total: {summary['total']} | Passed: {summary['passed']} | "
        f"Failed: {summary['failed']} | Errors: {summary['errors']} | "
        f"Duration: {summary['duration_s']:.3f}s"
    )
    print("\nBy Tier:")
    for t_key in sorted(summary["by_tier"]):
        b = summary["by_tier"][t_key]
        print(
            f"  Tier {t_key}: total={b['total']} passed={b['passed']} "
            f"failed={b['failed']} errors={b['errors']}"
        )

    failures = [r for r in summary["results"] if r["status"] != "PASS"]
    if failures:
        print("\nFailures / Errors:")
        for item in failures[:40]:
            print(f"  [{item['status']}] {item['id']}: {item['message']}")
        if len(failures) > 40:
            print(f"  ... and {len(failures) - 40} more failures/errors.")

    if args.json is not None:
        _write_json_report(args.json, summary)

    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
