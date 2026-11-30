"""CLI tests for neuro_suite (doctor, info, dynamic dispatch, exit codes)."""

from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from neuro_suite import cli
from neuro_suite.builds import SISTERS_BUILD_REGISTRY
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.http import ApiError, HttpClient
from neuro_suite.core.validation import ValidationError


def test_cli_help_version_and_no_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--help"]) == 0
    captured = capsys.readouterr()
    assert "neuro-suite" in captured.out
    assert EM_DASH not in captured.out

    assert cli.main(["--version"]) == 0
    captured = capsys.readouterr()
    assert "0.1.0" in captured.out

    assert cli.main([]) == 2
    captured = capsys.readouterr()
    assert "usage: neuro-suite" in captured.err
    assert "Traceback" not in captured.err


def test_cli_invalid_flags_return_exit_2_without_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["--does-not-exist"]) == 2
    captured = capsys.readouterr()
    assert "Argument error:" in captured.err
    assert "Traceback" not in captured.err
    assert EM_DASH not in captured.err

    assert cli.main(["info", "--bogus-flag"]) == 2
    captured = capsys.readouterr()
    assert "Argument error:" in captured.err
    assert "Traceback" not in captured.err


def test_cli_info_text_and_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["info"]) == 0
    text_out = capsys.readouterr().out
    assert "Zoe" in text_out
    assert "advisory_only=True" in text_out
    assert EM_DASH not in text_out

    assert cli.main(["info", "--json"]) == 0
    json_out = capsys.readouterr().out
    assert EM_DASH not in json_out
    payload = json.loads(json_out)
    assert payload["source"] == "neuro_suite.info"
    assert payload["advisory_only"] is True
    assert payload["clinical_action_authorized"] is False
    assert payload["sentience_claimed"] is False
    assert payload["zoe_coordinator"]["sister"] == "Zoe"
    assert payload["zoe_coordinator"]["coords"] == [0, 0]
    assert len(payload["builds"]) == 8
    subcommands = {b["subcommand"] for b in payload["builds"]}
    assert subcommands == {spec["subcommand"] for spec in SISTERS_BUILD_REGISTRY}


def test_cli_doctor_offline_and_ping_apis(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert cli.main(["doctor"]) == 0
    doc_text = capsys.readouterr().out
    assert "Python:" in doc_text
    assert "bio-bert:" in doc_text
    assert EM_DASH not in doc_text

    assert cli.main(["doctor", "--json"]) == 0
    doc_json = capsys.readouterr().out
    assert EM_DASH not in doc_json
    report = json.loads(doc_json)
    assert report["ok"] is True
    assert report["advisory_only"] is True
    assert report["clinical_action_authorized"] is False
    assert report["sentience_claimed"] is False
    assert report["apis"]["requested"] is False
    assert report["packages"]["nibabel"]["status"] in ("available", "optional_missing")

    # Mocked API ping success
    monkeypatch.setattr(HttpClient, "fetch_json", lambda self, url, **kw: {"ok": True})
    assert cli.main(["doctor", "--ping-apis", "--json"]) == 0
    ping_ok = json.loads(capsys.readouterr().out)
    assert ping_ok["apis"]["requested"] is True
    assert ping_ok["apis"]["all_ok"] is True

    # Mocked API ping failure -> clean exit 1 without traceback
    def _fail_api(self: HttpClient, url: str, **kw: Any) -> Any:
        raise ApiError("simulated outage", url=url, status_code=503)

    monkeypatch.setattr(HttpClient, "fetch_json", _fail_api)
    assert cli.main(["doctor", "--ping-apis", "--json"]) == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    ping_fail = json.loads(captured.out)
    assert ping_fail["apis"]["all_ok"] is False
    assert ping_fail["ok"] is False


def test_cli_unimplemented_and_dynamic_build_dispatch(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Simulate an unimplemented build module cleanly returning exit 1
    real_import = importlib.import_module

    def _fake_import_missing(name: str, package: str | None = None) -> Any:
        if name == "neuro_suite.builds.trials":
            exc = ModuleNotFoundError(f"No module named {name!r}")
            exc.name = name
            raise exc
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _fake_import_missing)
    assert cli.main(["trials", "--help"]) == 0
    assert cli.main(["trials", "--tumor", "glioblastoma"]) == 1
    captured = capsys.readouterr()
    assert "not yet implemented" in captured.err
    assert "Traceback" not in captured.err

    # Simulate an implemented build module with success, ValidationError (2), and ApiError (1)
    fake_mod = types.ModuleType("neuro_suite.builds.trials")

    def _reg_parser(subparsers: argparse._SubParsersAction[Any]) -> argparse.ArgumentParser:
        p = subparsers.add_parser("trials", help="Mock trials")
        p.add_argument("--mode", default="ok")
        return p

    def _run_cli(args: argparse.Namespace) -> int:
        if args.mode == "bad_val":
            raise ValidationError("invalid tumor parameter")
        if args.mode == "bad_api":
            raise ApiError("upstream timeout")
        return 0

    fake_mod.register_parser = _reg_parser  # type: ignore[attr-defined]
    fake_mod.run_cli = _run_cli  # type: ignore[attr-defined]

    def _fake_import_present(name: str, package: str | None = None) -> Any:
        if name == "neuro_suite.builds.trials":
            return fake_mod
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _fake_import_present)
    assert cli.main(["trials", "--mode", "ok"]) == 0
    assert cli.main(["trials", "--mode", "bad_val"]) == 2
    err_val = capsys.readouterr().err
    assert "Validation error:" in err_val
    assert "Traceback" not in err_val

    assert cli.main(["trials", "--mode", "bad_api"]) == 1
    err_api = capsys.readouterr().err
    assert "Error:" in err_api
    assert "Traceback" not in err_api


def test_cli_subprocess_module_and_console_script() -> None:
    proc_mod = subprocess.run(
        [sys.executable, "-m", "neuro_suite", "info", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_mod.returncode == 0
    assert EM_DASH not in proc_mod.stdout
    data = json.loads(proc_mod.stdout)
    assert data["name"] == "neuro_suite"
    assert data["advisory_only"] is True

    console_bin = Path(sys.executable).parent / "neuro-suite"
    if console_bin.exists():
        proc_bin = subprocess.run(
            [str(console_bin), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc_bin.returncode == 0
        assert "neuro-suite" in proc_bin.stdout
        assert EM_DASH not in proc_bin.stdout
