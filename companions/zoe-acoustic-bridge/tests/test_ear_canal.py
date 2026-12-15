#!/usr/bin/env python3
"""Automated verification tests for Zoe Acoustic & Cross-Modal Transducer."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ear_canal as ec  # noqa: E402
import zoe_247_stack as z247  # noqa: E402
import zoe_ears_mouth_sign_app as zems  # noqa: E402
import zoe_wake_word as zww  # noqa: E402


class TestEarCanalBridge(unittest.TestCase):
    def test_wake_and_sleep_phrase_detection(self) -> None:
        for ok_phrase in (
            "Hi Zoe, it's Nick",
            "hi zoe its nick",
            "Hello Zoe",
            "Hi Zoe",
            "Hey Zoey, it's Nick!",
            "Hello Zoe this is Nicholas",
            "Hi Zoe, it's Nick, can we listen to whales?",
        ):
            self.assertTrue(zww.is_wake_phrase(ok_phrase), f"Missed wake phrase: {ok_phrase}")
        for non_wake in ("Hi there friend", "The weather is nice today", "Zoe built a CAD model"):
            self.assertFalse(zww.is_wake_phrase(non_wake), f"False wake trigger: {non_wake}")
        for sleep_p in ("Bye Zoe", "goodbye zoey", "Zoe, go to sleep", "standby zoe"):
            self.assertTrue(zww.is_sleep_phrase(sleep_p), f"Missed sleep phrase: {sleep_p}")

    def test_pure_stdlib_and_safety_flags(self) -> None:
        res = ec.ear_canal_transduce()
        for key in ("medical_device_cleared", "neural_implant_interface_cleared", "clinical_action_authorized", "cure_claim", "sentience_claimed", "executed"):
            self.assertIs(res["safety"][key], False)
            self.assertIs(res["bci_benchtop_frame"][key], False)
        self.assertEqual(res["safety"]["tokens_used"], 0)
        self.assertEqual(res["bci_benchtop_frame"]["channel_count"], 32)
        self.assertEqual(len(res["bci_benchtop_frame"]["channel_rates_hz"]), 32)
        self.assertEqual(res["recognition"]["style_id"], "QUIET_LISTENING_IDLE")

    def test_all_five_favorite_presets_classify_cleanly(self) -> None:
        expected = {
            "whale": "WHALE_SONG_OCEANIC",
            "muscle_car": "AMERICAN_MUSCLE_CAR_V8",
            "tom_cruise": "TOM_CRUISE_ACTION_CINEMA",
            "sign_language": "SIGN_LANGUAGE_CROSS_MODAL",
            "storytelling": "WARM_STORYTELLING_SPEECH",
        }
        for preset, exp_style in expected.items():
            data = ec.synthesize_preset(preset)
            res = ec.ear_canal_transduce(
                samples=data["samples"],
                sample_rate=data["sample_rate"],
                hand_sign=data["hand_sign"],
                eye_vision=data["eye_vision"],
                mouth_state=data["mouth_state"],
            )
            self.assertEqual(res["recognition"]["style_id"], exp_style, f"Preset {preset} misclassified: {res['recognition']}")
            self.assertGreaterEqual(res["recognition"]["confidence"], 0.70)
            frame = res["bci_benchtop_frame"]
            self.assertEqual(len(frame["channel_rates_hz"]), 32)
            self.assertTrue(all(0.0 <= r <= 120.0 for r in frame["channel_rates_hz"]))
            self.assertEqual(len(frame["frame_sha256"]), 64)

    def test_sign_language_hand_eye_vision_mouth_coordination(self) -> None:
        res = ec.ear_canal_transduce(
            samples=[0.0] * 1600,
            hand_sign={"velocity": 0.9, "spatial_height": 0.8, "symmetry": 0.75, "gloss": "LOVE-WHALES"},
            eye_vision={"gaze_lock": 0.95, "eyebrow_raise": 0.88, "scene_salience": 0.9},
            mouth_state={"jaw_open": 0.55, "lip_round": 0.72},
        )
        coord = res["hand_eye_vision_mouth"]
        self.assertEqual(coord["sign_gloss"], "LOVE-WHALES")
        self.assertEqual(coord["prosody"], "QUESTION_RISING_BROW")
        self.assertEqual(coord["mouth_viseme"], "ROUNDED_OO")
        self.assertEqual(res["recognition"]["dominant_modality"], "hand_vision_mouth")

    def test_cad_artifacts_watertight_and_hygiene(self) -> None:
        cad_dir = ROOT / "cad"
        manifest = json.loads((cad_dir / "cad_manifest.json").read_text(encoding="utf-8"))
        topo = manifest["topology"]
        self.assertTrue(topo["watertight_manifold"])
        self.assertEqual(topo["open_edges"], 0)
        self.assertEqual(topo["non_manifold_edges"], 0)
        self.assertEqual(topo["degenerate_tris"], 0)
        self.assertGreater(topo["volume_cm3"], 20.0)

        stl_bytes = (cad_dir / "zoe_acoustic_horn.stl").read_bytes()
        n_tris = struct.unpack("<I", stl_bytes[80:84])[0]
        self.assertEqual(len(stl_bytes), 84 + n_tris * 50)

        dxf_txt = (cad_dir / "zoe_acoustic_horn.dxf").read_text(encoding="utf-8")
        self.assertIn("AC1009", dxf_txt)
        self.assertIn("EOF", dxf_txt)

        # Repo hygiene: zero unexpected .md files (allow root README.md), zero private home-dir leaks, zero autoplay attrs/CDNs in HTML
        md_files = [
            p for p in ROOT.rglob("*.md")
            if ".pytest_cache" not in p.parts
            and ".git" not in p.parts
            and p != ROOT / "README.md"
        ]
        self.assertEqual(md_files, [])
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"(?i)<(audio|video)[^>]*\bautoplay\b")
        private_prefix = "/" + "home/" + "cowboy"
        self.assertNotIn(private_prefix, html)
        self.assertNotRegex(html, r"<(script|link)[^>]+https?://")


class TestWakeAndFrontierDefaults(unittest.TestCase):
    def test_gui_env_handles_empty_vars_and_prepends_user_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            home = base / "home"
            rt = base / "run_user"
            home.mkdir()
            rt.mkdir()
            (rt / "bus").write_text("", encoding="utf-8")
            (rt / "wayland-0").write_text("", encoding="utf-8")

            old_auth = rt / ".mutter-Xwaylandauth.OLD"
            new_auth = rt / ".mutter-Xwaylandauth.NEW"
            old_auth.write_text("old", encoding="utf-8")
            new_auth.write_text("new", encoding="utf-8")
            os.utime(old_auth, (1000, 1000))
            os.utime(new_auth, (2000, 2000))

            local_bin = home / ".local" / "bin"
            user_bin = home / "bin"
            sec_bin = home / "security-tools" / "bin"
            nvm_bin = home / ".nvm" / "versions" / "node" / "v24.16.0" / "bin"
            for d in (local_bin, user_bin, sec_bin, nvm_bin):
                d.mkdir(parents=True)

            fake_env = {
                "HOME": str(home),
                "XDG_RUNTIME_DIR": str(rt),
                "DBUS_SESSION_BUS_ADDRESS": "",
                "WAYLAND_DISPLAY": "",
                "DISPLAY": "",
                "XAUTHORITY": "",
                "PATH": f"{user_bin}:/usr/bin",
            }
            with mock.patch.dict(os.environ, fake_env, clear=True), mock.patch.object(Path, "home", return_value=home):
                env = zww._gui_env()

            self.assertEqual(env["XDG_RUNTIME_DIR"], str(rt))
            self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], f"unix:path={rt}/bus")
            self.assertEqual(env["WAYLAND_DISPLAY"], "wayland-0")
            self.assertTrue(env["DISPLAY"].startswith(":"))
            self.assertEqual(env["XAUTHORITY"], str(new_auth))
            parts = env["PATH"].split(os.pathsep)
            self.assertEqual(parts[:4], [str(local_bin), str(user_bin), str(sec_bin), str(nvm_bin)])
            self.assertEqual(parts.count(str(user_bin)), 1)

    def test_activate_zoe_computer_stack_propagates_env_to_all_subprocesses(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for rel in (
                "security-tools/bin/python3",
                "security-tools/bin/zoe",
                "zoe-voice/.venv/bin/python",
                "zoe-voice/.venv/bin/zoe-voice",
                "zoe-voice/zoe_local_llm_server.py",
                "zoe-voice/zoe_talk_bridge.py",
                "zoe-voice/zoe_video_call.py",
                "zoe_gem_desktop.py",
                "zoe-ears-mouth-sign",
            ):
                p = home / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("#!/bin/sh\n", encoding="utf-8")

            sentinel_env = {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0", "PATH": "/tmp/custom:/usr/bin"}
            popen_calls: list[tuple[list[str], dict]] = []

            def fake_popen(cmd, **kwargs):
                popen_calls.append((cmd, kwargs))
                return mock.MagicMock()

            http_results = iter(
                [
                    False, True,   # :8080 down then up
                    False, True,   # :8765 down then up
                    False, True,   # :8766 down then up
                    False, True, True,  # :8767 down, poll up, final check up
                    False, True,   # :8768 down, poll up
                    False, True,   # :8769 down, poll up
                    False, True,   # :8774 down then up
                ]
            )

            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(zww, "_gui_env", return_value=sentinel_env),
                mock.patch.object(zww, "_http_ok", side_effect=lambda *a, **kw: next(http_results)),
                mock.patch.object(zww, "_proc_running", return_value=False),
                mock.patch.object(zww.subprocess, "Popen", side_effect=fake_popen),
            ):
                status = zww.activate_zoe_computer_stack()

            self.assertTrue(all(status.values()))
            self.assertEqual(len(popen_calls), 8)
            for cmd, kwargs in popen_calls:
                self.assertIn("env", kwargs, f"Missing env=env on Popen call: {cmd}")
                self.assertEqual(kwargs["env"], sentinel_env)
            joined_cmds = [" ".join(c[0]) for c in popen_calls]
            self.assertTrue(any("zoe_talk_bridge.py" in c for c in joined_cmds))
            self.assertTrue(any("clara --serve --port 8768" in c for c in joined_cmds))
            self.assertTrue(any("zoe_video_call.py --port 8769" in c for c in joined_cmds))

    def test_wake_daemon_and_cli_default_gear_frontier_and_talk_timeout(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ZOE_DEFAULT_GEAR", None)
            daemon = zww.ZoeWakeDaemon()
            self.assertEqual(daemon.gear, "frontier")

            captured_argv: dict[str, str] = {}

            def capture_daemon(*, voice: str, gear: str, idle_sleep_sec: float):
                captured_argv["voice"] = voice
                captured_argv["gear"] = gear
                d = mock.MagicMock()
                d.running = False
                return d

            with (
                mock.patch.object(sys, "argv", ["zoe_wake_word.py"]),
                mock.patch.object(zww, "ZoeWakeDaemon", side_effect=capture_daemon),
                mock.patch.object(zww.signal, "signal"),
            ):
                rc = zww.main()
            self.assertEqual(rc, 0)
            self.assertEqual(captured_argv["gear"], "frontier")

            # Verify >=200s HTTP timeout on POST /api/talk in zoe_wake_word.py
            talk_timeouts: list[float] = []

            def fake_http_json(url: str, payload=None, timeout: float = 60.0):
                talk_timeouts.append(timeout)
                return {"reply": "ok", "audio_url": None}

            with (
                mock.patch.object(zww, "_http_json", side_effect=fake_http_json),
                mock.patch.object(zww, "_close_mic_stream", create=True),
                mock.patch.object(daemon, "_close_mic_stream"),
                mock.patch.object(daemon, "_write_state"),
                mock.patch.object(zww.time, "sleep"),
            ):
                daemon._speak_turn("check status")
            self.assertTrue(talk_timeouts and talk_timeouts[0] >= 200.0)

    def test_ears_mouth_sign_app_talk_timeout_at_least_200s(self) -> None:
        timeouts: list[float] = []

        def fake_http_json(url: str, payload=None, timeout: float = 45.0):
            timeouts.append(timeout)
            return {"reply": "ok", "mode": "frontier", "gear_used": "frontier", "audio_url": None}

        class _ImmediateThread:
            def __init__(self, target, daemon=True):
                self._target = target

            def start(self) -> None:
                self._target()

        fake_app = SimpleNamespace(
            voice_var=SimpleNamespace(get=lambda: "zoe"),
            gear_var=SimpleNamespace(get=lambda: "frontier"),
            tmp_dir=Path(tempfile.gettempdir()),
            active_gloss="NONE",
            hand_vel=SimpleNamespace(get=lambda: 0.2),
            brow_raise=SimpleNamespace(get=lambda: 0.3),
            gaze_lock=SimpleNamespace(get=lambda: 0.9),
            _append_log=lambda *a, **kw: None,
            _reset_mic_btn=lambda: None,
            root=SimpleNamespace(after=lambda *a, **kw: None),
        )
        with (
            mock.patch.object(zems, "_http_json", side_effect=fake_http_json),
            mock.patch.object(zems.threading, "Thread", _ImmediateThread),
        ):
            zems.ZoeEarsMouthSignApp._ask_zoe_and_speak(fake_app, "test command")

        self.assertTrue(timeouts and timeouts[0] >= 200.0)

    def test_ears_mouth_sign_app_ruby_and_teal_speaker_palette(self) -> None:
        self.assertEqual(zems.CRIMSON_RUBY, "#ff3b5c")
        self.assertEqual(zems.CRIMSON_RUBY_TEXT, "#ff5c77")
        self.assertEqual(zems.OCEAN_TEAL, "#18b8bf")
        self.assertEqual(zems.OCEAN_TEAL_TEXT, "#22c4cc")

        inserted: list[tuple[str, tuple[str, ...]]] = []

        class _FakeChatLog:
            def configure(self, **_kw) -> None:
                pass

            def insert(self, _idx: str, text: str, *tags: str) -> None:
                inserted.append((text, tags))

            def see(self, _idx: str) -> None:
                pass

        fake_app = SimpleNamespace(
            chat_log=_FakeChatLog(),
            root=SimpleNamespace(after=lambda _delay, fn: fn()),
        )
        zems.ZoeEarsMouthSignApp._append_log(fake_app, "You", "Ocean teal text", "user")
        zems.ZoeEarsMouthSignApp._append_log(fake_app, "Zoe", "Crimson ruby text", "zoe")
        self.assertIn(("You: ", ("user",)), inserted)
        self.assertIn(("Ocean teal text\n\n", ("user_body",)), inserted)
        self.assertIn(("Zoe: ", ("zoe",)), inserted)
        self.assertIn(("Crimson ruby text\n\n", ("zoe_body",)), inserted)

    def test_ear_canal_rejects_nonpositive_sample_rate_and_nonfinite_samples(self) -> None:
        for bad_sr in (0, -16000, False):
            with self.assertRaises(ValueError, msg=f"sample_rate={bad_sr!r}"):
                ec.ear_canal_transduce(samples=[0.1, -0.1], sample_rate=bad_sr)
        for bad_sample in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError, msg=f"sample={bad_sample!r}"):
                ec.ear_canal_transduce(samples=[0.0, bad_sample], sample_rate=16000)

    def test_activate_zoe_computer_stack_reports_false_when_gui_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(zww, "_gui_env", return_value={"PATH": "/usr/bin"}),
                mock.patch.object(zww, "_http_ok", return_value=True),
                mock.patch.object(zww, "_proc_running", return_value=False),
            ):
                status = zww.activate_zoe_computer_stack()
            self.assertFalse(status["native_ears_mouth_sign"])


class TestStackSupervision247(unittest.TestCase):
    def test_activate_zoe_computer_stack_headless_never_spawns_gui(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for rel in (
                "security-tools/bin/python3",
                "security-tools/bin/zoe",
                "zoe-voice/.venv/bin/python",
                "zoe-voice/.venv/bin/zoe-voice",
                "zoe-voice/zoe_local_llm_server.py",
                "zoe-voice/zoe_talk_bridge.py",
                "zoe-voice/zoe_video_call.py",
                "zoe_gem_desktop.py",
                "zoe-ears-mouth-sign",
            ):
                p = home / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("#!/bin/sh\n", encoding="utf-8")

            popen_calls: list[list[str]] = []

            def fake_popen(cmd, **_kwargs):
                popen_calls.append(cmd)
                return mock.MagicMock()

            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(zww, "_gui_env", return_value={"PATH": "/usr/bin"}),
                mock.patch.object(zww, "_http_ok", return_value=True),
                mock.patch.object(zww, "_proc_running", return_value=False),
                mock.patch.object(zww.subprocess, "Popen", side_effect=fake_popen),
            ):
                status = zww.activate_zoe_computer_stack(launch_gui=False)

            self.assertFalse(status["native_ears_mouth_sign"])
            self.assertEqual(popen_calls, [])
            for key in (
                "llm_8080",
                "eliza_8765",
                "voice_8766",
                "bridge_8767",
                "clara_8768",
                "video_8769",
                "rome_8774",
            ):
                self.assertTrue(status[key], f"Expected {key} True")

    def test_clara_8768_and_video_call_8769_bounded_readiness_polling(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for rel in (
                "security-tools/bin/zoe",
                "zoe-voice/.venv/bin/python",
                "zoe-voice/zoe_video_call.py",
            ):
                p = home / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("#!/bin/sh\n", encoding="utf-8")

            polls: dict[str, int] = {"8768": 0, "8769": 0}
            popen_calls: list[list[str]] = []

            def fake_http_ok(url: str, timeout: float = 1.5) -> bool:
                if ":8768/" in url:
                    polls["8768"] += 1
                    return polls["8768"] >= 4  # initial False + 2 polling False + 3rd poll True
                if ":8769/" in url:
                    polls["8769"] += 1
                    return polls["8769"] >= 3  # initial False + 1 polling False + 2nd poll True
                return True

            def fake_popen(cmd, **_kwargs):
                popen_calls.append(cmd)
                return mock.MagicMock()

            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(zww, "_gui_env", return_value={"PATH": "/usr/bin"}),
                mock.patch.object(zww, "_http_ok", side_effect=fake_http_ok),
                mock.patch.object(zww.time, "sleep") as sleep_mock,
                mock.patch.object(zww.subprocess, "Popen", side_effect=fake_popen),
            ):
                status = zww.activate_zoe_computer_stack(
                    launch_gui=False,
                    services=("clara_8768", "video_8769"),
                )

            self.assertTrue(status["clara_8768"])
            self.assertTrue(status["video_8769"])
            self.assertFalse(status["native_ears_mouth_sign"])
            self.assertEqual(polls["8768"], 4)
            self.assertEqual(polls["8769"], 3)
            self.assertEqual(sleep_mock.call_count, 3)
            self.assertEqual(len(popen_calls), 2)
            self.assertIn("clara", popen_calls[0])
            self.assertIn("8768", popen_calls[0])
            self.assertTrue(popen_calls[1][1].endswith("zoe_video_call.py"))
            self.assertIn("8769", popen_calls[1])

            # Bounded failure: never loops infinitely when endpoint stays down
            with (
                mock.patch.object(zww, "_http_ok", return_value=False),
                mock.patch.object(zww.time, "sleep") as bounded_sleep,
            ):
                self.assertFalse(zww._wait_http_ok("http://127.0.0.1:8768/api/status", attempts=4, delay_s=0.1))
            self.assertEqual(bounded_sleep.call_count, 3)

    def test_247_stack_supervise_once_non_breaking_across_all_ports(self) -> None:
        probed_urls: list[str] = []
        activate_calls: list[dict[str, object]] = []

        def fake_http_ok(url: str, timeout: float = 1.5) -> bool:
            probed_urls.append(url)
            # Multiple ports down at once: :8080, :8768, :8769
            if any(p in url for p in (":8080/", ":8768/", ":8769/")):
                return False
            return True

        def fake_activate(*, launch_gui: bool = True, services=None):
            activate_calls.append({"launch_gui": launch_gui, "services": services})
            return {
                "llm_8080": True,
                "clara_8768": True,
                "video_8769": True,
                "native_ears_mouth_sign": False,
            }

        with (
            mock.patch.object(z247.zww, "_http_ok", side_effect=fake_http_ok),
            mock.patch.object(z247.zww, "activate_zoe_computer_stack", side_effect=fake_activate),
        ):
            res = z247.supervise_once(timeout=2.0)

        # Must probe all 7 ports without breaking on the first down port (:8080)
        self.assertEqual(len(probed_urls), 7)
        self.assertIn("http://127.0.0.1:8768/api/status", probed_urls)
        self.assertIn("http://127.0.0.1:8769/api/status", probed_urls)
        self.assertIn("http://127.0.0.1:8774/api/health", probed_urls)
        self.assertEqual(
            activate_calls,
            [{"launch_gui": False, "services": ("llm_8080", "clara_8768", "video_8769")}],
        )
        self.assertTrue(all(res.values()))

    def test_activate_zoe_computer_stack_rejects_invalid_services(self) -> None:
        for bad in ("clara_8768", b"clara_8768", ("unknown_9999",), ("llm_8080", "bogus_1234")):
            with self.assertRaises(ValueError, msg=f"services={bad!r}"):
                zww.activate_zoe_computer_stack(launch_gui=False, services=bad)  # type: ignore[arg-type]

    def test_wait_http_ok_clamps_negative_delay_and_bounds(self) -> None:
        seen_timeouts: list[float] = []

        def fake_http_ok(_url: str, timeout: float = 1.5) -> bool:
            seen_timeouts.append(timeout)
            return False

        with (
            mock.patch.object(zww, "_http_ok", side_effect=fake_http_ok),
            mock.patch.object(zww.time, "sleep") as sleep_mock,
        ):
            self.assertFalse(
                zww._wait_http_ok(
                    "http://127.0.0.1:8768/api/status",
                    attempts=0,
                    delay_s=-0.5,
                    timeout=0.0,
                )
            )
        self.assertEqual(seen_timeouts, [0.05])
        sleep_mock.assert_not_called()

        with (
            mock.patch.object(zww, "_http_ok", return_value=False),
            mock.patch.object(zww.time, "sleep") as sleep_mock,
        ):
            self.assertFalse(
                zww._wait_http_ok(
                    "http://127.0.0.1:8768/api/status",
                    attempts=3,
                    delay_s=-0.5,
                )
            )
        self.assertEqual(sleep_mock.call_args_list, [mock.call(0.0), mock.call(0.0)])

    def test_spoken_talk_to_zoe_wake_patterns_and_negative_controls(self) -> None:
        positives = (
            "Hi Zoe, it's Nick",
            "Hey Zoey",
            "Wake up Zoe",
            "I want to talk to Zoe",
            "Can I talk to Zoe?",
            "May I speak with Zoe please",
            "Let me talk to Zoe",
            "Talk to Zoe",
            "Chat with Zoe",
            "Fire up Zoe",
            "Open Zoe",
            "Start up Zoe",
        )
        for phrase in positives:
            self.assertTrue(zww.is_wake_phrase(phrase), f"Expected wake match for: {phrase!r}")

        negatives = (
            "The weather is nice today",
            "What time is dinner",
            "Open the browser window",
            "Can I get a glass of water",
        )
        for phrase in negatives:
            self.assertFalse(zww.is_wake_phrase(phrase), f"Unexpected false wake match for: {phrase!r}")

    def test_activate_zoe_computer_stack_launches_talk_to_zoe_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            talk_bin = home / "bin" / "talk-to-zoe"
            talk_bin.parent.mkdir(parents=True, exist_ok=True)
            talk_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            sentinel_env = {"DISPLAY": ":0", "PATH": "/usr/bin"}
            popen_calls: list[tuple[list[str], dict]] = []

            def fake_popen(cmd, **kwargs):
                popen_calls.append((cmd, kwargs))
                return mock.MagicMock()

            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.object(zww, "_gui_env", return_value=sentinel_env),
                mock.patch.object(zww, "_http_ok", return_value=True),
                mock.patch.object(zww, "_proc_running", return_value=True),
                mock.patch.object(zww.subprocess, "Popen", side_effect=fake_popen),
            ):
                status = zww.activate_zoe_computer_stack(launch_gui=True)

            self.assertTrue(status.get("talk_to_zoe_desktop"))
            self.assertEqual(len(popen_calls), 1)
            self.assertEqual(popen_calls[0][0], [str(talk_bin), "--port", "8770", "--skip-live-llm"])
            self.assertEqual(popen_calls[0][1]["env"], sentinel_env)


if __name__ == "__main__":
    unittest.main()
