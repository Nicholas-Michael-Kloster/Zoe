#!/usr/bin/env python3
import errno
import http.client
import io
import json
import socket
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from trinity_memory import Journal, JournalError
import zoe_trinity
from zoe_trinity import (
    FALLBACK_PORT,
    Handler,
    PORT,
    SOURCES,
    TrinityServer,
    TrinityState,
    bind_trinity_server,
    measurement,
    resolve_port,
)


class TrinityApiTest(unittest.TestCase):
    def setUp(self):
        self.server = TrinityServer(("127.0.0.1", 0), Handler)
        self.server.state = TrinityState()
        self.server.pair_code = None
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        headers = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body)
            headers["Content-Type"] = "application/json"
            headers.setdefault("X-Zoe-Protocol", "1")
        connection.request(method, path, payload, headers)
        response = connection.getresponse()
        data = response.read()
        content_type = response.getheader("Content-Type", "")
        connection.close()
        return response.status, json.loads(data) if "json" in content_type else data

    def measure(self, source="android", tau=0.05):
        return self.request("POST", "/api/measure", {
            "source": source, "probabilities": [0.70, 0.20, 0.08, 0.02], "tau": tau,
        })

    def test_three_planes_share_exact_measurements(self):
        status, first = self.measure("android")
        self.assertEqual(200, status)
        self.assertEqual(3, first["active"]["zoe"]["accessible"])
        self.assertEqual(3, first["active"]["tiny"]["accessible"])
        self.assertEqual("800200000A0666599A199A0A3D028F", first["active"]["tiny"]["request"])
        self.assertEqual("00030001000406669000", first["active"]["tiny"]["response"])
        status, second = self.measure("laptop", 0.20)
        self.assertEqual(200, status)
        self.assertEqual(2, second["revision"])
        self.assertEqual(1, second["active"]["zoe"]["accessible"])
        self.assertEqual(1, second["active"]["tiny"]["accessible"])
        self.assertEqual(["android", "laptop"], [event["source"] for event in second["events"]])
        status, third = self.measure("apple")
        self.assertEqual(200, status)
        self.assertEqual("apple", third["events"][-1]["source"])

    def test_simultaneous_sources_keep_ordered_revisions(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(lambda index: self.measure("android" if index % 2 else "laptop"), range(24)))
        self.assertTrue(all(status == 200 for status, _ in responses))
        status, state = self.request("GET", "/api/state")
        self.assertEqual(200, status)
        self.assertEqual(24, state["revision"])
        self.assertEqual(list(range(1, 25)), [event["ordinal"] for event in state["events"]])
        self.assertEqual({"android", "laptop"}, {event["source"] for event in state["events"]})

    def test_invalid_measurements_never_change_state(self):
        invalid = [
            {"source": "tiny", "probabilities": [1], "tau": 0},
            {"source": "android", "probabilities": [], "tau": 0},
            {"source": "android", "probabilities": [0.5] * 65, "tau": 0},
            {"source": "android", "probabilities": [0.5, 0.4], "tau": 0},
            {"source": "android", "probabilities": [True, False], "tau": 0},
            {"source": "android", "probabilities": [1], "tau": -0.1},
            {"source": "android", "probabilities": [float("nan"), 0], "tau": 0},
        ]
        for body in invalid:
            with self.subTest(body=body):
                status, _ = self.request("POST", "/api/measure", body)
                self.assertEqual(400, status)
        status, state = self.request("GET", "/api/state")
        self.assertEqual(0, state["revision"])
        self.assertEqual([], state["events"])

    def test_protocol_origin_host_and_pair_guards(self):
        status, _ = self.request("POST", "/api/measure", {"source": "android", "probabilities": [1], "tau": 0},
                                 {"X-Zoe-Protocol": "0"})
        self.assertEqual(403, status)
        status, _ = self.request("GET", "/api/state", headers={"Origin": "https://example.invalid"})
        self.assertEqual(403, status)
        status, _ = self.request("GET", "/api/state", headers={"Host": "example.invalid"})
        self.assertEqual(403, status)
        self.server.pair_code = "a-long-test-pairing-code"
        status, _ = self.request("GET", "/api/state")
        self.assertEqual(403, status)
        status, state = self.request("GET", "/api/state", headers={"X-Zoe-Pair": "a-long-test-pairing-code"})
        self.assertEqual(200, status)
        self.assertEqual("Zoe Trinity", state["name"])

    def test_reset_clears_only_the_live_view(self):
        self.measure("android")
        status, state = self.request("POST", "/api/reset", {"source": "laptop"})
        self.assertEqual(200, status)
        self.assertEqual(2, state["revision"])
        self.assertEqual([], state["events"])
        self.assertFalse(state["memory"]["enabled"])
        self.assertEqual(3, state["active"]["zoe"]["accessible"])

    def test_unknown_and_oversized_requests_are_bounded(self):
        status, _ = self.request("GET", "/not-here")
        self.assertEqual(404, status)
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request("POST", "/api/measure", "{}", {
            "Content-Type": "application/json", "Content-Length": "16385", "X-Zoe-Protocol": "1",
        })
        response = connection.getresponse()
        self.assertEqual(413, response.status)
        response.read()
        connection.close()

    def test_dashboard_has_no_external_assets(self):
        status, page = self.request("GET", "/")
        self.assertEqual(200, status)
        html = page.decode("utf-8")
        self.assertIn("ZOE <i>TRINITY</i>", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("https://", html)

    def test_nextos_and_aza_sources_publish_kloster_witness(self):
        self.assertEqual({"android", "apple", "laptop", "nextos", "aza"}, SOURCES)
        status, first = self.measure("nextos", 0.05)
        self.assertEqual(200, status)
        self.assertEqual("nextos", first["events"][-1]["source"])
        kloster = first["active"]["kloster"]
        self.assertAlmostEqual(0.38, kloster["K_band"], places=12)
        self.assertAlmostEqual(0.5368, kloster["M_2"], places=12)
        self.assertAlmostEqual(0.5368 ** 0.5, kloster["M_2_sqrt"], places=12)
        self.assertAlmostEqual((0.70 ** 4 + 0.20 ** 4 + 0.08 ** 4 + 0.02 ** 4) ** 0.25, kloster["M_4_quartic"], places=12)
        self.assertEqual("800300000C06662000599A199A0A3D028F", kloster["witnessRequest"])
        self.assertEqual("0003000130A544B49000", kloster["witnessResponse"])
        self.assertEqual(12453, kloster["kBandQ15"])
        self.assertEqual(17588, kloster["m2Q15"])
        self.assertEqual("measurement != evidence != belief update != action", kloster["epistemicFirewall"])
        self.assertTrue(kloster["constitutional"]["advisory_only"])
        self.assertFalse(kloster["constitutional"]["clinical_action_authorized"])

        status, second = self.request("POST", "/api/measure", {
            "source": "aza",
            "probabilities": [0.25, 0.25, 0.25, 0.25],
            "tau": 0.0,
            "tauMax": 1.0,
        })
        self.assertEqual(200, status)
        self.assertEqual("aza", second["events"][-1]["source"])
        kloster_aza = second["active"]["kloster"]
        self.assertAlmostEqual(1.0, kloster_aza["K_band"], places=12)
        self.assertAlmostEqual(0.25, kloster_aza["M_2"], places=12)
        self.assertAlmostEqual(0.5, kloster_aza["M_2_sqrt"], places=12)
        self.assertAlmostEqual(0.25 ** 0.75, kloster_aza["M_4_quartic"], places=12)
        self.assertEqual(32768, kloster_aza["kBandQ15"])
        self.assertEqual(8192, kloster_aza["m2Q15"])
        self.assertTrue(kloster_aza["witnessResponse"].endswith("9000"))

        # Degenerate high tau > default tau_max stays valid and clamps tauMax to tau
        high_tau = measurement([0.70, 0.20, 0.08, 0.02], 0.60)
        self.assertEqual(0.60, high_tau["kloster"]["tauMax"])
        self.assertEqual(0.0, high_tau["kloster"]["K_band"])
        self.assertEqual(0, high_tau["kloster"]["kBandQ15"])
        self.assertTrue(high_tau["kloster"]["witnessResponse"].endswith("9000"))

        status, reset_state = self.request("POST", "/api/reset", {"source": "aza"})
        self.assertEqual(200, status)
        self.assertEqual([], reset_state["events"])


class TrinityJournalTest(unittest.TestCase):
    def test_reload_reset_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trinity.jsonl"
            journal = Journal(path)
            state = TrinityState(journal)
            state.measure("android", [0.70, 0.20, 0.08, 0.02], 0.05)
            state.reset("laptop")
            state.measure("apple", [0.25, 0.25, 0.25, 0.25], 0.25)
            journal.close()

            restored_journal = Journal(path)
            restored = TrinityState(restored_journal)
            snapshot = restored.snapshot()
            self.assertEqual(3, snapshot["revision"])
            self.assertEqual(3, snapshot["memory"]["records"])
            self.assertEqual(1, len(snapshot["events"]))
            self.assertEqual("apple", snapshot["events"][0]["source"])
            self.assertEqual(0, snapshot["active"]["zoe"]["accessible"])
            restored_journal.close()

            lines = path.read_text(encoding="utf-8").splitlines()
            lines[0] = lines[0].replace('"accessible":3', '"accessible":2', 1)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaises(JournalError):
                Journal(path)

    def test_new_journal_is_private_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.jsonl"
            journal = Journal(path)
            state = TrinityState(journal)
            state.measure("android", [1.0], 1.0)
            self.assertEqual(0o600, path.stat().st_mode & 0o777)
            self.assertTrue(journal.records[0]["hash"])
            journal.close()
            with self.assertRaises(JournalError):
                Journal(Path(directory) / "missing" / "memory.jsonl")

    def test_journal_persists_nextos_and_aza_custom_tau_max(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trinity_kloster.jsonl"
            journal = Journal(path)
            state = TrinityState(journal)
            state.measure("nextos", [0.70, 0.20, 0.08, 0.02], 0.05, tau_max=0.30)
            state.measure("aza", [0.25, 0.25, 0.25, 0.25], 0.0, tau_max=1.0)
            journal.close()

            reloaded_journal = Journal(path)
            reloaded = TrinityState(reloaded_journal)
            snap = reloaded.snapshot()
            self.assertEqual(2, snap["revision"])
            self.assertEqual(["nextos", "aza"], [ev["source"] for ev in snap["events"]])
            self.assertEqual(1.0, snap["active"]["kloster"]["tauMax"])
            self.assertEqual(32768, snap["active"]["kloster"]["kBandQ15"])
            reloaded_journal.close()


class TrinityPortConfigTest(unittest.TestCase):
    def test_port_default_env_and_cli_precedence(self):
        self.assertEqual(8767, PORT)
        self.assertEqual(18767, FALLBACK_PORT)
        self.assertEqual(8767, resolve_port(None, env={}))
        self.assertEqual(18767, resolve_port(None, env={"ZOE_TRINITY_PORT": "18767"}))
        self.assertEqual(19001, resolve_port(19001, env={"ZOE_TRINITY_PORT": "18767"}))
        for bad in (-1, 65536, "not-a-port", True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    resolve_port(bad, env={})
        with self.assertRaises(ValueError):
            resolve_port(None, env={"ZOE_TRINITY_PORT": "99999"})

    def test_port_collision_guidance_and_auto_port_fallback(self):
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        try:
            with self.assertRaises(OSError) as ctx:
                bind_trinity_server("127.0.0.1", busy_port, auto_port=False)
            self.assertEqual(errno.EADDRINUSE, ctx.exception.errno)
            self.assertIn("--port 18767", str(ctx.exception))
            self.assertIn("ZOE_TRINITY_PORT=18767", str(ctx.exception))
            self.assertIn("--auto-port", str(ctx.exception))

            # Explicit 8767 collision mentions zoe-voice recommendation cleanly
            with mock.patch.object(
                zoe_trinity,
                "TrinityServer",
                side_effect=OSError(errno.EADDRINUSE, "Address already in use"),
            ):
                with self.assertRaises(OSError) as ctx8767:
                    bind_trinity_server("127.0.0.1", PORT, auto_port=False)
                self.assertEqual(errno.EADDRINUSE, ctx8767.exception.errno)
                self.assertIn("zoe-voice", str(ctx8767.exception))
                self.assertIn("--port 18767", str(ctx8767.exception))

            # --auto-port pivots cleanly to an open port
            server, bound_port, notice = bind_trinity_server(
                "127.0.0.1",
                busy_port,
                auto_port=True,
                fallback_port=0,
            )
            try:
                self.assertNotEqual(busy_port, bound_port)
                self.assertGreater(bound_port, 0)
                self.assertIsNotNone(notice)
                self.assertIn(str(bound_port), notice)
            finally:
                server.server_close()

            # main() reports clean JSON collision guidance to stderr and exits 2
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                with self.assertRaises(SystemExit) as sys_exit:
                    zoe_trinity.main(["--port", str(busy_port)])
            self.assertEqual(2, sys_exit.exception.code)
            err_doc = json.loads(err_buf.getvalue())
            self.assertEqual(18767, err_doc["recommended_port"])
            self.assertIn("--port 18767", err_doc["error"])
        finally:
            blocker.close()

    def test_main_honors_explicit_port_flag(self):
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            zoe_trinity.main(["--port", "0", "--duration", "0.05"])
        banner = json.loads(out_buf.getvalue().strip())
        self.assertGreater(banner["port"], 0)
        self.assertEqual(f"http://127.0.0.1:{banner['port']}", banner["deck"])
        self.assertIn(f"adb reverse tcp:{banner['port']} tcp:{banner['port']}", banner["android"])


if __name__ == "__main__":
    unittest.main()
