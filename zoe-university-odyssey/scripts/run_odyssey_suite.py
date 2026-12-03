#!/usr/bin/env python3
"""Deterministic offline end-to-end runner for zoe-university-odyssey."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

_PKG_ROOT = Path(__file__).resolve().parents[1]
_SRC_DIR = _PKG_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from zoe_university_odyssey.cli import run_offline_suite, verify_package_offline


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the offline zoe-university-odyssey synthesis suite."
    )
    parser.add_argument(
        "--package-root",
        default=str(_PKG_ROOT),
        help="Package root directory containing data/ and evidence/.",
    )
    parser.add_argument("--data-dir", default=None, help="Optional cache data/ override.")
    parser.add_argument("--evidence-dir", default=None, help="Optional evidence/ override.")
    parser.add_argument("--repo-root", default=None, help="Optional zoe-monorepo root override.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    run_summary = run_offline_suite(
        package_root=Path(args.package_root),
        data_dir=args.data_dir,
        evidence_dir=args.evidence_dir,
        repo_root=args.repo_root,
    )
    verify_summary = verify_package_offline(
        package_root=Path(args.package_root),
        data_dir=args.data_dir,
        evidence_dir=args.evidence_dir,
    )
    payload = {
        "ok": bool(run_summary["ok"] and verify_summary["ok"]),
        "run": run_summary,
        "verify": verify_summary,
    }
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
