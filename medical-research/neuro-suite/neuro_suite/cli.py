"""Unified CLI dispatcher, doctor, and info commands for neuro_suite."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import shutil
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neuro_suite import PACKAGE_NAME, SUITE_TITLE, __version__
from neuro_suite.builds import (
    SISTERS_BUILD_REGISTRY,
    ZOE_COORDINATOR,
    list_builds,
)
from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    strip_em_dashes,
)
from neuro_suite.core.http import (
    ApiError,
    HttpClient,
    HttpNotFoundError,
    HttpRateLimitError,
)
from neuro_suite.core.validation import ValidationError

BIO_BERT_PATH = Path("/media/cowboy/research/zoe-monorepo/components/bio-bert")
NEURO_ONCOLOGY_LIVE_DIR = Path("/home/cowboy/medical_research/neuro_oncology_live")

CORE_PACKAGES: tuple[str, ...] = (
    "numpy",
    "scipy",
    "matplotlib",
    "pypdf",
    "PyQt6",
    "torch",
    "transformers",
    "PIL",
    "requests",
)
OPTIONAL_PACKAGES: tuple[str, ...] = ("nibabel", "pydicom", "Bio")
SYSTEM_BINARIES: tuple[str, ...] = (
    "gsettings",
    "wpctl",
    "pw-play",
    "pdftoppm",
    "pdftotext",
    "pdflatex",
)
LIVE_JSON_FILES: tuple[str, ...] = (
    "clinical_trials_live.json",
    "chembl_bbb_cns_mpo.json",
    "uniprot_biobert_homology.json",
    "pubmed_evidence_live.json",
)
API_PING_TARGETS: dict[str, str] = {
    "clinicaltrials": "https://clinicaltrials.gov/api/v2/studies?pageSize=1",
    "chembl": "https://www.ebi.ac.uk/chembl/api/data/molecule/CHEMBL25.json",
    "openfda": "https://api.fda.gov/drug/label.json?limit=1",
    "rxnorm": "https://rxnav.nlm.nih.gov/REST/rxcui.json?name=aspirin",
    "uniprot": "https://rest.uniprot.org/uniprotkb/P00533.json",
}


class _SuiteArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that formats errors without U+2014 and exits with code 2."""

    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        sys.stderr.write(strip_em_dashes(f"Argument error: {message}\n"))
        self.exit(2)


def _probe_package(mod_name: str, *, optional: bool = False) -> dict[str, Any]:
    spec = importlib.util.find_spec(mod_name)
    installed = spec is not None
    info: dict[str, Any] = {
        "installed": installed,
        "status": "available"
        if installed
        else ("optional_missing" if optional else "missing"),
    }
    if installed and mod_name == "matplotlib":
        try:
            import matplotlib

            info["backend"] = str(matplotlib.get_backend())
        except Exception as exc:
            info["backend_error"] = strip_em_dashes(str(exc))
    return info


def _probe_bio_bert() -> dict[str, Any]:
    init_file = BIO_BERT_PATH / "biobert" / "__init__.py"
    exists = BIO_BERT_PATH.is_dir() and init_file.is_file()
    env_installed = importlib.util.find_spec("biobert") is not None
    sys_path_importable = env_installed
    if not sys_path_importable and exists:
        path_str = str(BIO_BERT_PATH)
        added = False
        try:
            if path_str not in sys.path:
                sys.path.insert(0, path_str)
                added = True
            sys_path_importable = importlib.util.find_spec("biobert") is not None
        except Exception:
            sys_path_importable = False
        finally:
            if added and path_str in sys.path:
                sys.path.remove(path_str)
    return {
        "path": str(BIO_BERT_PATH),
        "exists": exists,
        "env_installed": env_installed,
        "sys_path_importable": sys_path_importable,
    }


def _probe_live_dir() -> dict[str, Any]:
    dir_exists = NEURO_ONCOLOGY_LIVE_DIR.is_dir()
    pipeline_script = (
        NEURO_ONCOLOGY_LIVE_DIR / "run_real_neuro_oncology_pipeline.py"
    ).is_file()
    json_files = {
        name: (NEURO_ONCOLOGY_LIVE_DIR / name).is_file()
        for name in LIVE_JSON_FILES
    }
    return {
        "path": str(NEURO_ONCOLOGY_LIVE_DIR),
        "exists": dir_exists,
        "pipeline_script": pipeline_script,
        "json_files": json_files,
    }


def _probe_pdf_backend() -> dict[str, Any]:
    matplotlib_pdf = importlib.util.find_spec("matplotlib.backends.backend_pdf") is not None
    pypdf_available = importlib.util.find_spec("pypdf") is not None
    return {
        "matplotlib_pdf_pages": matplotlib_pdf,
        "pypdf": pypdf_available,
        "pdftotext": shutil.which("pdftotext") is not None,
        "pdftoppm": shutil.which("pdftoppm") is not None,
    }


def _probe_apis(*, client: HttpClient | None = None) -> dict[str, Any]:
    http_client = (
        client
        if client is not None
        else HttpClient(timeout=15.0, max_retries=1, backoff_base=0.5)
    )
    endpoints: dict[str, Any] = {}
    all_ok = True
    for name, url in API_PING_TARGETS.items():
        t0 = time.monotonic()
        try:
            data = http_client.fetch_json(url)
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
            endpoints[name] = {
                "url": url,
                "ok": True,
                "status": 200,
                "elapsed_ms": elapsed_ms,
                "payload_type": type(data).__name__,
            }
        except ApiError as exc:
            all_ok = False
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
            endpoints[name] = {
                "url": url,
                "ok": False,
                "status": exc.status_code,
                "elapsed_ms": elapsed_ms,
                "error": strip_em_dashes(str(exc)),
            }
        except Exception as exc:
            if isinstance(exc, RuntimeError) and any(
                cls.__name__ == "TaskCancelledError" for cls in type(exc).__mro__
            ):
                raise
            all_ok = False
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
            endpoints[name] = {
                "url": url,
                "ok": False,
                "status": None,
                "elapsed_ms": elapsed_ms,
                "error": strip_em_dashes(str(exc)),
            }
    return {
        "requested": True,
        "all_ok": all_ok,
        "endpoints": endpoints,
    }


def collect_doctor_report(
    *,
    ping_apis: bool = False,
    client: HttpClient | None = None,
) -> tuple[dict[str, Any], int]:
    """Collect environment diagnostics and return (report_dict, exit_code)."""
    py_ok = sys.version_info >= (3, 10)
    packages: dict[str, Any] = {}
    for pkg in CORE_PACKAGES:
        packages[pkg] = _probe_package(pkg, optional=False)
    for pkg in OPTIONAL_PACKAGES:
        packages[pkg] = _probe_package(pkg, optional=True)

    binaries: dict[str, Any] = {}
    for binary in SYSTEM_BINARIES:
        resolved = shutil.which(binary)
        binaries[binary] = {
            "available": resolved is not None,
            "status": "available" if resolved is not None else "missing_optional",
            "path": resolved,
        }

    builds_list = list_builds()
    implemented_count = sum(1 for item in builds_list if item["implemented"])

    if ping_apis:
        apis_report = _probe_apis(client=client)
    else:
        apis_report = {
            "requested": False,
            "all_ok": None,
            "status": "not_requested",
            "endpoints": {},
        }

    ok = py_ok and (True if not ping_apis else bool(apis_report["all_ok"]))
    payload: dict[str, Any] = {
        "ok": ok,
        "suite": SUITE_TITLE,
        "version": __version__,
        "python": {
            "version": sys.version.split()[0],
            "executable": sys.executable,
            "ok": py_ok,
        },
        "packages": packages,
        "binaries": binaries,
        "bio_bert": _probe_bio_bert(),
        "neuro_oncology_live": _probe_live_dir(),
        "pdf_backend": _probe_pdf_backend(),
        "builds": {
            "total": len(builds_list),
            "implemented": implemented_count,
            "items": [
                {
                    "build_id": b["build_id"],
                    "subcommand": b["subcommand"],
                    "sister": b["sister"],
                    "implemented": b["implemented"],
                }
                for b in builds_list
            ],
        },
        "apis": apis_report,
    }
    envelope = build_json_envelope(source="neuro_suite.doctor", payload=payload)
    exit_code = 0 if ok else 1
    return envelope, exit_code


def run_doctor(args: argparse.Namespace) -> int:
    """Execute the `neuro-suite doctor` subcommand."""
    ping_apis = bool(getattr(args, "ping_apis", False))
    as_json = bool(getattr(args, "json", False))
    report, exit_code = collect_doctor_report(ping_apis=ping_apis)

    if as_json:
        sys.stdout.write(dumps_json(report) + "\n")
        return exit_code

    lines = [
        f"{SUITE_TITLE} - Doctor (v{__version__})",
        f"Disclaimer: {NON_CLINICAL_DISCLAIMER}",
        f"Python: {report['python']['version']} ({report['python']['executable']}) [ok={report['python']['ok']}]",
        f"bio-bert: path={report['bio_bert']['path']} exists={report['bio_bert']['exists']} "
        f"env_installed={report['bio_bert']['env_installed']} sys_path_importable={report['bio_bert']['sys_path_importable']}",
        f"neuro_oncology_live: exists={report['neuro_oncology_live']['exists']} "
        f"pipeline={report['neuro_oncology_live']['pipeline_script']}",
        f"PDF backend: matplotlib_pdf={report['pdf_backend']['matplotlib_pdf_pages']} "
        f"pypdf={report['pdf_backend']['pypdf']} pdftotext={report['pdf_backend']['pdftotext']}",
        "Packages:",
    ]
    for pkg, info in report["packages"].items():
        extra = f" backend={info['backend']}" if "backend" in info else ""
        lines.append(f"  - {pkg}: {info['status']}{extra}")
    lines.append("System Binaries:")
    for binary, info in report["binaries"].items():
        lines.append(f"  - {binary}: {info['status']} ({info['path'] or 'not found'})")
    lines.append(
        f"Builds: {report['builds']['implemented']}/{report['builds']['total']} implemented"
    )
    if ping_apis:
        lines.append("Live API Probes:")
        for api_name, info in report["apis"]["endpoints"].items():
            status_str = "OK" if info["ok"] else f"FAIL ({info.get('error', 'unknown')})"
            lines.append(f"  - {api_name}: {status_str} [{info['elapsed_ms']} ms]")
    else:
        lines.append("Live API Probes: not_requested (pass --ping-apis to check)")

    output = assert_no_em_dashes("\n".join(lines), context="doctor output")
    sys.stdout.write(output + "\n")
    return exit_code


def collect_info_report() -> dict[str, Any]:
    """Collect suite metadata and 9-Sisters build mapping."""
    pkg_path = str(Path(__file__).resolve().parent)
    builds_list = list_builds()
    zoe_copy = dict(ZOE_COORDINATOR)
    zoe_copy["coords"] = list(ZOE_COORDINATOR["coords"])
    payload: dict[str, Any] = {
        "name": PACKAGE_NAME,
        "version": __version__,
        "suite_title": SUITE_TITLE,
        "package_path": pkg_path,
        "python_version": sys.version.split()[0],
        "zoe_coordinator": zoe_copy,
        "builds": builds_list,
    }
    return build_json_envelope(source="neuro_suite.info", payload=payload)


def run_info(args: argparse.Namespace) -> int:
    """Execute the `neuro-suite info` subcommand."""
    report = collect_info_report()
    if bool(getattr(args, "json", False)):
        sys.stdout.write(dumps_json(report) + "\n")
        return 0

    zoe = report["zoe_coordinator"]
    lines = [
        f"{report['suite_title']} ({report['name']} v{report['version']})",
        f"Package Path: {report['package_path']}",
        f"Coordinator: {zoe['sister']} {tuple(zoe['coords'])} - {zoe['role']}",
        f"Disclaimer: {report['disclaimer']}",
        "Governance: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
        "",
        "Registered Builds (8):",
    ]
    for b in report["builds"]:
        status = "READY" if b["implemented"] else "PENDING"
        standalone = b["standalone_script"] or "-"
        lines.append(
            f"  [{b['build_id']}] {b['subcommand']} ({status}) | "
            f"Sister: {b['sister']} {tuple(b['coords'])} | "
            f"Standalone: {standalone} | {clean_str(b['title'])}"
        )

    output = assert_no_em_dashes("\n".join(lines), context="info output")
    sys.stdout.write(output + "\n")
    return 0


def run_gui(args: argparse.Namespace) -> int:
    """Execute the `neuro-suite gui` subcommand via lazy GUI import."""
    try:
        from neuro_suite.gui.app import launch_workbench
    except ImportError as exc:
        sys.stderr.write(
            strip_em_dashes(
                f"Error: PyQt6 GUI workbench could not be loaded: {exc}\n"
            )
        )
        return 1

    fwd_argv: list[str] = [
        "--theme",
        str(getattr(args, "theme", "dark")),
        "--tab",
        str(getattr(args, "tab", "zoe")),
        "--size",
        str(getattr(args, "size", "1440x900")),
    ]
    if bool(getattr(args, "dry_run_shield", False)):
        fwd_argv.append("--dry-run-shield")
    screenshot_dir = getattr(args, "screenshot_dir", None)
    if screenshot_dir is not None:
        fwd_argv.extend(["--screenshot-dir", str(screenshot_dir)])
    return int(launch_workbench(fwd_argv))


def _make_unimplemented_handler(spec: dict[str, Any]) -> Any:
    def _handler(_args: argparse.Namespace) -> int:
        msg = (
            f"Error: build '{spec['subcommand']}' ({spec['module_path']}) "
            "is not yet implemented.\n"
        )
        sys.stderr.write(strip_em_dashes(msg))
        return 1

    return _handler


def _make_import_error_handler(spec: dict[str, Any], error_msg: str) -> Any:
    def _handler(_args: argparse.Namespace) -> int:
        msg = (
            f"Error: build '{spec['subcommand']}' ({spec['module_path']}) "
            f"failed to load: {error_msg}\n"
        )
        sys.stderr.write(strip_em_dashes(msg))
        return 1

    return _handler


def _is_missing_target_module(exc: ModuleNotFoundError, module_path: str) -> bool:
    missing = exc.name or ""
    if not missing:
        return True
    return (
        missing == module_path
        or module_path.startswith(f"{missing}.")
        or missing == "neuro_suite.builds"
    )


def _register_builds(
    subparsers: argparse._SubParsersAction[Any],
) -> dict[str, Any]:
    """Declaratively discover and register all 8 builds from SISTERS_BUILD_REGISTRY."""
    fallback_handlers: dict[str, Any] = {}
    for spec in SISTERS_BUILD_REGISTRY:
        module_path = spec["module_path"]
        subcmd = spec["subcommand"]
        aliases = list(spec.get("aliases", ()))
        try:
            mod = importlib.import_module(module_path)
        except ModuleNotFoundError as exc:
            if _is_missing_target_module(exc, module_path):
                handler = _make_unimplemented_handler(spec)
                fallback = subparsers.add_parser(
                    subcmd,
                    aliases=aliases,
                    help=clean_str(f"[Pending] {spec['title']}"),
                    add_help=True,
                )
                fallback.set_defaults(
                    _handler=handler,
                    _build_spec=spec,
                )
                for name in (subcmd, *aliases):
                    fallback_handlers[name] = handler
                continue
            handler = _make_import_error_handler(spec, str(exc))
            broken = subparsers.add_parser(
                subcmd,
                aliases=aliases,
                help=clean_str(f"[Unavailable] {spec['title']}"),
                add_help=True,
            )
            broken.set_defaults(
                _handler=handler,
                _build_spec=spec,
            )
            for name in (subcmd, *aliases):
                fallback_handlers[name] = handler
            continue
        except ImportError as exc:
            handler = _make_import_error_handler(spec, str(exc))
            broken = subparsers.add_parser(
                subcmd,
                aliases=aliases,
                help=clean_str(f"[Unavailable] {spec['title']}"),
                add_help=True,
            )
            broken.set_defaults(
                _handler=handler,
                _build_spec=spec,
            )
            for name in (subcmd, *aliases):
                fallback_handlers[name] = handler
            continue

        reg_fn = getattr(mod, "register_parser", None)
        run_fn = getattr(mod, "run_cli", None)
        if not callable(reg_fn) or not callable(run_fn):
            handler = _make_unimplemented_handler(spec)
            fallback = subparsers.add_parser(
                subcmd,
                aliases=aliases,
                help=clean_str(f"[Pending] {spec['title']}"),
                add_help=True,
            )
            fallback.set_defaults(
                _handler=handler,
                _build_spec=spec,
            )
            for name in (subcmd, *aliases):
                fallback_handlers[name] = handler
            continue

        build_subparser = reg_fn(subparsers)
        if build_subparser is not None:
            has_handler = build_subparser.get_default("_handler") is not None
            has_func = build_subparser.get_default("func") is not None
            if not has_handler and not has_func:
                build_subparser.set_defaults(_handler=run_fn, _build_spec=spec)
            elif not has_handler and has_func:
                build_subparser.set_defaults(
                    _handler=build_subparser.get_default("func"),
                    _build_spec=spec,
                )
    return fallback_handlers


def build_parser() -> _SuiteArgumentParser:
    """Build the unified top-level CLI parser for neuro-suite."""
    parser = _SuiteArgumentParser(
        prog="neuro-suite",
        description=clean_str(
            f"{SUITE_TITLE} - open computational biomedical research tooling (NOT medical advice)."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="<subcommand>")

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Check Python environment, dependencies, binaries, bio-bert, and optional live APIs.",
    )
    doctor_parser.add_argument(
        "--json",
        action="store_true",
        help="Emit standardized JSON envelope to stdout.",
    )
    doctor_parser.add_argument(
        "--ping-apis",
        action="store_true",
        help="Probe live public scientific/regulatory API endpoints.",
    )
    doctor_parser.set_defaults(_handler=run_doctor)

    info_parser = subparsers.add_parser(
        "info",
        help="Show suite metadata, non-clinical framing, and 9-Sisters build registry.",
    )
    info_parser.add_argument(
        "--json",
        action="store_true",
        help="Emit standardized JSON envelope to stdout.",
    )
    info_parser.set_defaults(_handler=run_info)

    gui_parser = subparsers.add_parser(
        "gui",
        help="Launch the Dark-Observatory PyQt6 Desktop Workbench (NOT medical advice).",
        description=(
            "Launch the Neuro-Suite Dark-Observatory PyQt6 Desktop Workbench uniting "
            "Zoe (0,0) and all 8 Sisters builds (NOT medical advice)."
        ),
    )
    gui_parser.add_argument(
        "--theme",
        choices=("dark", "fl41", "dark_observatory", "fl41_rose_amber"),
        default="dark",
        help="Initial visual theme: dark (default) or fl41 (warm rose-amber).",
    )
    gui_parser.add_argument(
        "--tab",
        default="zoe",
        help="Initial tab slug or subcommand (e.g. zoe, gemma, trials, shield).",
    )
    gui_parser.add_argument(
        "--dry-run-shield",
        dest="dry_run_shield",
        action="store_true",
        help="Force dry-run mode on Lumen Migraine Shield (never mutate desktop state).",
    )
    gui_parser.add_argument(
        "--screenshot-dir",
        dest="screenshot_dir",
        default=None,
        help="Capture deterministic PNG screenshots and layout_audit.json for all tabs, then exit.",
    )
    gui_parser.add_argument(
        "--size",
        default="1440x900",
        help="Initial window dimensions WxH (e.g. 1440x900 or 1280x800).",
    )
    gui_parser.set_defaults(_handler=run_gui)

    fallback_handlers = _register_builds(subparsers)
    parser._fallback_handlers = fallback_handlers  # type: ignore[attr-defined]
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Unified CLI entry point returning exit codes 0 (ok), 1 (runtime), or 2 (validation/args)."""
    try:
        parser = build_parser()
        raw_argv = list(argv) if argv is not None else sys.argv[1:]
        fallback_handlers: dict[str, Any] = getattr(parser, "_fallback_handlers", {})
        if (
            raw_argv
            and raw_argv[0] in fallback_handlers
            and "-h" not in raw_argv[1:]
            and "--help" not in raw_argv[1:]
        ):
            return int(fallback_handlers[raw_argv[0]](argparse.Namespace()))
        args = parser.parse_args(raw_argv)
        handler = getattr(args, "_handler", None) or getattr(args, "func", None)
        if handler is None:
            parser.print_help(sys.stderr)
            return 2
        return int(handler(args))
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code) if isinstance(code, int) else 2
    except (ValidationError, ValueError) as exc:
        sys.stderr.write(strip_em_dashes(f"Validation error: {exc}\n"))
        return 2
    except (ApiError, HttpNotFoundError, HttpRateLimitError, RuntimeError, OSError) as exc:
        sys.stderr.write(strip_em_dashes(f"Error: {exc}\n"))
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Interrupted.\n")
        return 1
    except Exception as exc:
        sys.stderr.write(strip_em_dashes(f"Unexpected error: {exc}\n"))
        return 1


__all__ = [
    "API_PING_TARGETS",
    "BIO_BERT_PATH",
    "CORE_PACKAGES",
    "LIVE_JSON_FILES",
    "NEURO_ONCOLOGY_LIVE_DIR",
    "OPTIONAL_PACKAGES",
    "SYSTEM_BINARIES",
    "build_parser",
    "collect_doctor_report",
    "collect_info_report",
    "main",
    "run_doctor",
    "run_gui",
    "run_info",
]
