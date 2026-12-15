"""Unit tests for scripts/zoe_workstation_doctor.py (0-token Linux workstation auditor)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import zoe_workstation_doctor as zwd  # noqa: E402


class TestZoeWorkstationDoctor(unittest.TestCase):
    def test_parse_duration_seconds(self) -> None:
        self.assertEqual(zwd.parse_duration_seconds("500ms"), 0.5)
        self.assertEqual(zwd.parse_duration_seconds("30s"), 30.0)
        self.assertEqual(zwd.parse_duration_seconds("5m"), 300.0)
        self.assertEqual(zwd.parse_duration_seconds("72h"), 259200.0)
        self.assertIsNone(zwd.parse_duration_seconds("invalid"))

    def test_systemd_mounts_fstab_timeout_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fstab_warn = Path(tmp) / "fstab.warn"
            fstab_warn.write_text(
                "UUID=1234 /media/test ntfs3 nofail,x-systemd.automount 0 0\n",
                encoding="utf-8",
            )
            res_warn = zwd.check_systemd_mounts(fstab_path=fstab_warn)
            self.assertFalse(res_warn["automount_entries"][0]["has_mount_timeout"])

            fstab_ok = Path(tmp) / "fstab.ok"
            fstab_ok.write_text(
                "UUID=1234 /media/test ntfs3 nofail,x-systemd.automount,x-systemd.mount-timeout=5s,x-systemd.device-timeout=5s 0 0\n",
                encoding="utf-8",
            )
            res_ok = zwd.check_systemd_mounts(fstab_path=fstab_ok)
            self.assertTrue(res_ok["automount_entries"][0]["has_mount_timeout"])
            self.assertTrue(res_ok["automount_entries"][0]["has_device_timeout"])

    def test_recent_bookmarks_symlinks_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".local" / "share").mkdir(parents=True)
            (home / ".config" / "gtk-3.0").mkdir(parents=True)
            valid_file = home / "valid.txt"
            valid_file.write_text("ok", encoding="utf-8")

            xbel = home / ".local" / "share" / "recently-used.xbel"
            xbel.write_text(
                f'<?xml version="1.0" encoding="UTF-8"?><xbel>'
                f'<bookmark href="file://{valid_file}"/>'
                f'<bookmark href="file:///media/external/research/missing.txt"/>'
                f"</xbel>",
                encoding="utf-8",
            )
            (home / "dangling_link").symlink_to("/nonexistent/target/path")

            res = zwd.check_recent_bookmarks_symlinks(home_dir=home)
            self.assertEqual(res["recent_total_file_entries"], 2)
            self.assertEqual(res["recent_missing_or_removable_entries"], 1)
            self.assertEqual(len(res["dangling_home_symlinks"]), 1)
            self.assertEqual(res["status"], "WARN")

    def test_live_audit_constitutional_and_hygiene_invariants(self) -> None:
        report = zwd.run_workstation_audit()
        self.assertEqual(len(report["checks"]), 8)
        const = report["constitutional"]
        self.assertTrue(const["advisory_only"])
        self.assertFalse(const["clinical_action_authorized"])
        self.assertFalse(const["cure_claim"])
        self.assertTrue(const["wet_lab_validation_required"])
        self.assertFalse(const["sentience_claimed"])
        self.assertFalse(const["zoe_clone_claimed"])
        self.assertFalse(const["l5_agi_qualified"])
        self.assertEqual(const["tokens_used"], 0)

        serialized = json.dumps(report)
        self.assertNotIn("\u2014", serialized)
        human = zwd.format_human_report(report)
        self.assertNotIn("\u2014", human)


if __name__ == "__main__":
    unittest.main()
