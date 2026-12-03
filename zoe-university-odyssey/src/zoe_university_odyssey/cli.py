"""Command-line interface for zoe-university-odyssey."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Sequence

from .cache import CacheVerificationError, load_verified_snapshot, verify_cache
from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    MANIFEST_FILENAME,
)
from .plates import generate_all_plates
from .provenance import assert_clean_text_hygiene, verify_payload_seal
from .siblings import default_repo_root, inspect_all_siblings
from .transfer_modules import run_all_transfers

EXPECTED_PLATE_FILES: tuple[str, ...] = (
    "zoe-university-odyssey-matrix.png",
    "zoe-university-odyssey-transfer-pipeline.png",
    "zoe-university-odyssey-map.svg",
    "zoe-university-odyssey-scorecard.svg",
)


def _default_package_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing symlink output path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    assert_clean_text_hygiene(text, context=path.name)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.stem}_",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def run_offline_suite(
    *,
    package_root: str | Path | None = None,
    data_dir: str | Path | None = None,
    evidence_dir: str | Path | None = None,
    repo_root: str | Path | None = None,
    dpi: int = 220,
) -> dict[str, Any]:
    """Verify offline cache, run all 5 transfer modules, render plates, and seal odyssey-report.json."""
    pkg_root = _default_package_root() if package_root is None else Path(package_root)
    d_dir = pkg_root / "data" if data_dir is None else Path(data_dir)
    e_dir = pkg_root / "evidence" if evidence_dir is None else Path(evidence_dir)
    r_root = default_repo_root() if repo_root is None else Path(repo_root)

    cache_res = verify_cache(d_dir, raise_on_error=True)
    snapshot = load_verified_snapshot(d_dir)
    manifest_info = json.loads((d_dir / MANIFEST_FILENAME).read_text(encoding="utf-8"))

    siblings = inspect_all_siblings(repo_root=r_root)
    report = run_all_transfers(snapshot, siblings=siblings, root_dir=r_root)

    report_path = e_dir / "odyssey-report.json"
    _atomic_write_json(report_path, report)

    plates = generate_all_plates(
        report,
        e_dir,
        manifest_info=manifest_info,
        dpi=dpi,
    )

    return {
        "ok": bool(cache_res.ok and report["summary"]["all_passed"]),
        "package_root": str(pkg_root),
        "data_dir": str(d_dir),
        "evidence_dir": str(e_dir),
        "cache_status": cache_res.status,
        "merkle_root_sha384": cache_res.actual_merkle_root_sha384,
        "record_count": cache_res.record_count,
        "report_path": str(report_path),
        "report_sha384": report["provenance"]["sha384"],
        "plates": plates["all_plates"],
        "summary": report["summary"],
    }


def verify_package_offline(
    *,
    package_root: str | Path | None = None,
    data_dir: str | Path | None = None,
    evidence_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Fast offline verification of cache manifest and (when present) sealed evidence report/plates."""
    pkg_root = _default_package_root() if package_root is None else Path(package_root)
    d_dir = pkg_root / "data" if data_dir is None else Path(data_dir)
    e_dir = pkg_root / "evidence" if evidence_dir is None else Path(evidence_dir)

    cache_res = verify_cache(d_dir, raise_on_error=False)
    errors = list(cache_res.errors)

    report_path = e_dir / "odyssey-report.json"
    evidence_checked = False
    report_seal_ok = False
    plates_present: list[str] = []

    if report_path.is_file():
        evidence_checked = True
        try:
            raw_text = report_path.read_text(encoding="utf-8")
            assert_clean_text_hygiene(raw_text, context="odyssey-report.json")
            report_obj = json.loads(raw_text)
            seal_ok, seal_errs = verify_payload_seal(
                report_obj, expected_contract_id=CONTRACT_ID
            )
            if not seal_ok:
                errors.extend(f"odyssey-report.json: {e}" for e in seal_errs)
            else:
                report_seal_ok = True
            if report_obj.get("constitutional_flags") != dict(CONSTITUTIONAL_FLAGS):
                errors.append("odyssey-report.json constitutional_flags mismatch")
            if not report_obj.get("summary", {}).get("all_passed", False):
                errors.append("odyssey-report.json summary.all_passed is not True")
        except Exception as exc:
            errors.append(f"failed to validate odyssey-report.json: {exc}")

        for fname in EXPECTED_PLATE_FILES:
            fpath = e_dir / fname
            if not fpath.is_file() or fpath.stat().st_size == 0:
                errors.append(f"missing or empty plate: {fpath}")
            else:
                plates_present.append(str(fpath))
                if fpath.suffix.lower() == ".svg":
                    try:
                        svg_text = fpath.read_text(encoding="utf-8")
                        assert_clean_text_hygiene(svg_text, context=fname)
                        ET.fromstring(svg_text)
                    except Exception as exc:
                        errors.append(f"invalid SVG {fname}: {exc}")

    return {
        "ok": len(errors) == 0,
        "status": "VERIFIED" if len(errors) == 0 else "FAILED",
        "cache": cache_res.to_dict(),
        "evidence_checked": evidence_checked,
        "report_seal_ok": report_seal_ok,
        "plates_present": plates_present,
        "errors": errors,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe-university-odyssey",
        description="Zoe University Odyssey verifiable open-access research & engineering transfer CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_harvest = sub.add_parser(
        "harvest",
        help="Run live public API harvest (arXiv, PubMed, OpenAlex, Crossref, GitHub).",
    )
    p_harvest.add_argument("--out-dir", default="data", help="Output cache directory.")
    p_harvest.add_argument(
        "--verify-only",
        action="store_true",
        help="Validate live API queries in memory without modifying disk files.",
    )

    p_vc = sub.add_parser(
        "verify-cache",
        help="Offline CNSA 2.0 SHA-384 Merkle and schema verification of cached snapshot.",
    )
    p_vc.add_argument("--data-dir", default="data", help="Cache directory to verify.")

    p_run = sub.add_parser(
        "run",
        help="Offline transfer execution, PNG/SVG plate rendering, and CNSA 2.0 report sealing.",
    )
    p_run.add_argument("--package-root", default=".", help="Package root containing data/ and evidence/.")
    p_run.add_argument("--data-dir", default=None, help="Optional override for data/ directory.")
    p_run.add_argument("--evidence-dir", default=None, help="Optional override for evidence/ directory.")
    p_run.add_argument("--repo-root", default=None, help="Optional override for zoe-monorepo root.")

    p_ver = sub.add_parser(
        "verify",
        help="Fast offline verification of cache and sealed report/plates if present.",
    )
    p_ver.add_argument("--package-root", default=".", help="Package root containing data/ and evidence/.")
    p_ver.add_argument("--data-dir", default=None, help="Optional override for data/ directory.")
    p_ver.add_argument("--evidence-dir", default=None, help="Optional override for evidence/ directory.")

    p_all = sub.add_parser(
        "all",
        help="Run verify-cache, offline transfer suite, plate rendering, and verify end-to-end.",
    )
    p_all.add_argument("--package-root", default=".", help="Package root containing data/ and evidence/.")
    p_all.add_argument("--data-dir", default=None, help="Optional override for data/ directory.")
    p_all.add_argument("--evidence-dir", default=None, help="Optional override for evidence/ directory.")
    p_all.add_argument("--repo-root", default=None, help="Optional override for zoe-monorepo root.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "harvest":
        harvester = importlib.import_module("zoe_university_odyssey.harvester")

        out_dir = None if args.verify_only and args.out_dir == "data" else Path(args.out_dir)
        result = harvester.run_live_harvest(
            out_dir=out_dir,
            verify_only=bool(args.verify_only),
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("ok", True) else 1

    if args.command == "verify-cache":
        res = verify_cache(Path(args.data_dir), raise_on_error=False)
        print(json.dumps(res.to_dict(), indent=2, sort_keys=True))
        return 0 if res.ok else 1

    if args.command == "run":
        try:
            summary = run_offline_suite(
                package_root=Path(args.package_root),
                data_dir=args.data_dir,
                evidence_dir=args.evidence_dir,
                repo_root=args.repo_root,
            )
            print(json.dumps(summary, indent=2, sort_keys=True))
            return 0 if summary["ok"] else 1
        except (CacheVerificationError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, sort_keys=True))
            return 1

    if args.command == "verify":
        res = verify_package_offline(
            package_root=Path(args.package_root),
            data_dir=args.data_dir,
            evidence_dir=args.evidence_dir,
        )
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res["ok"] else 1

    if args.command == "all":
        pkg_root = Path(args.package_root)
        d_dir = pkg_root / "data" if args.data_dir is None else Path(args.data_dir)
        vc_res = verify_cache(d_dir, raise_on_error=False)
        if not vc_res.ok:
            print(json.dumps({"ok": False, "stage": "verify-cache", "cache": vc_res.to_dict()}, indent=2, sort_keys=True))
            return 1
        run_summary = run_offline_suite(
            package_root=pkg_root,
            data_dir=args.data_dir,
            evidence_dir=args.evidence_dir,
            repo_root=args.repo_root,
        )
        ver_res = verify_package_offline(
            package_root=pkg_root,
            data_dir=args.data_dir,
            evidence_dir=args.evidence_dir,
        )
        combined = {
            "ok": bool(vc_res.ok and run_summary["ok"] and ver_res["ok"]),
            "run": run_summary,
            "verify": ver_res,
        }
        print(json.dumps(combined, indent=2, sort_keys=True))
        return 0 if combined["ok"] else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
