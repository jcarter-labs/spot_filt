"""Offline tests with a fake cluster on localhost: python -m unittest test_cluster_test"""
import socketserver
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import cluster_test as c

GOOD = "DX de G4ZFE-#:    7010.0  W1AW         CW 20 dB 25 WPM CQ             0040Z"
BAD = "DX de K1XX-#:     7010.0  W1AW         CW 20 dB 25 WPM CQ             0040Z"


class Fake(socketserver.StreamRequestHandler):
    def handle(self):
        srv = self.server
        self.wfile.write(b"\xff\xfb\x01Welcome\r\nlogin: ")
        for raw in self.rfile:
            line = raw.replace(b"\xff\xfe\x01", b"").decode().strip()
            srv.got.append(line)
            if srv.mode == "refuse":
                self.wfile.write(b"Login refused: N6YU already has a local session.\r\n")
                return
            if len(srv.got) == 1:
                self.wfile.write(b"password: " if srv.mode == "password" else b"N6YU de FAKE arc6>\r\n")
            elif line == "show/dx/options":
                if srv.mode != "no options":
                    old = "No filter" if srv.mode == "unset" else "set dx filter Not Skimmer"
                    self.wfile.write(f"DX configuration options:\r\n   Filter: {old}\r\n   Mode: FILTER\r\n".encode())
            elif line.lower().startswith("set dx filter"):
                self.wfile.write(b"Unknown command\r\n" if srv.mode == "reject" else
                                 f"DX filter set to: x\r\n{GOOD}\r\n".encode())
                if srv.mode == "drop":
                    return
            elif line == "bye":
                return


class SessionTest(unittest.TestCase):
    def run_one(self, mode="ok"):
        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Fake)
        srv.daemon_threads, srv.mode, srv.got = True, mode, []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(c, "LOGS", Path(d)):
            stop = threading.Event()
            s = c.Session("NC7J", srv.server_address, "N6YU", "SET DX FILTER new", stop, pause=0.6)
            s.start()
            self.assertTrue(s.settled.wait(10))
            time.sleep(0.3)
            stop.set()
            s.join(15)
            self.assertFalse(s.is_alive())
        return s, srv.got

    def test_full_run_puts_old_filter_back_and_logs_off(self):
        s, got = self.run_one()
        self.assertIsNone(s.error)
        self.assertTrue(s.restored)
        self.assertEqual(got, ["N6YU", "show/dx/options", "SET DX FILTER new", "show/dx/options",
                               "show/skimmer", "set dx filter Not Skimmer", "bye"])
        self.assertIn(GOOD, [line for _, line in s.spots])

    def test_no_old_filter_is_restored_by_clearing(self):
        self.assertEqual(self.run_one("unset")[1][-2:], ["set dx filter", "bye"])

    def test_unreadable_old_filter_changes_nothing(self):
        s, got = self.run_one("no options")
        self.assertIn("not changed", s.error)
        self.assertEqual(got, ["N6YU", "show/dx/options"])

    def test_refusal_reason_is_shown(self):
        self.assertIn("already has a local session", self.run_one("refuse")[0].error)

    def test_password_prompt_sends_nothing_more(self):
        s, got = self.run_one("password")
        self.assertIn("password", s.error)
        self.assertTrue(s.restored)  # filter never changed
        self.assertEqual(got, ["N6YU"])

    def test_rejected_filter_is_reported(self):
        s, got = self.run_one("reject")
        self.assertIn("not confirmed", s.error)
        self.assertEqual(got[-1], "bye")
        self.assertIn("OLD FILTER NOT CONFIRMED", c.report([s], ["G4ZFE"], c.BANDS["EU"], "NC7J"))

    def test_dropped_connection_is_reported(self):
        s, _ = self.run_one("drop")
        self.assertTrue(s.error)
        self.assertFalse(s.completed)  # must not shorten the period for the others
        self.assertFalse(s.restored)


class BandsTest(unittest.TestCase):
    def run_main(self, bands):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(c, "LOGS", Path(d)), \
                mock.patch.object(c, "Session") as session, \
                mock.patch.object(c, "report", return_value=""), mock.patch.object(c, "save_spots"), \
                mock.patch("sys.stdout"), mock.patch("sys.stderr"), \
                mock.patch("sys.argv", ["x", "--call", "N6YU", "--bands", bands, "--minutes", "0"]):
            c.main()
        return session.call_args.args[3]

    def test_bands_reach_the_filter(self):
        line = self.run_main("80,40")
        self.assertIn("(Band=80 OR Band=40)", line)
        self.assertNotIn("Band=20", line)

    def test_north_america_uses_the_built_in_list(self):
        self.assertIn("(Spotter=[W6YX-#,AK6RI-1-#,N6TV-#,N6WAI-1-#,K6FOD-#,WA7LNW-#,ND7K-#,K7CO-#,NG7M-#,N7VVX-#,KD7EFG-#])", self.run_main("40"))

    def test_band_we_cannot_check_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_main("30")


class AnalyzeTest(unittest.TestCase):
    def fake(self, name, spots, start=0.0, end=120.0):
        return mock.Mock(server=name, spots=spots, started=start, ended=end, completed=True, error=None, restored=True)

    def test_parse(self):
        self.assertEqual(c.parse_spot(GOOD), ("G4ZFE", 40, "W1AW", True))
        self.assertEqual(c.parse_spot("DX de ON6URE-1-#:14025.4  VE3YAA  CW 10 dB")[0], "ON6URE-1")
        self.assertFalse(c.parse_spot("DX de W4BR:   7015.0  IK4ZGO    0040Z")[3])
        self.assertIsNone(c.parse_spot("Hello N6YU"))

    def test_counts_only_the_common_period(self):
        a = self.fake("NC7J", [(5, GOOD), (20, GOOD), (30, GOOD)], start=10)
        b = self.fake("EA1DX", [(23, GOOD), (40, BAD), (115, GOOD)], end=70)
        title, rows = c.analyze([a, b], ["G4ZFE"], c.BANDS["EU"], "NC7J")
        self.assertIn("1.0 min", title)
        self.assertEqual(rows[0], ["NC7J", 2, 2.0, 1, 1, 0, 1, 0])
        self.assertEqual(rows[1], ["EA1DX", 2, 2.0, 1, 1, 1, 1, 3])

    def test_save_spots(self):
        with tempfile.TemporaryDirectory() as d:
            c.save_spots([self.fake("NC7J", [(2, GOOD)]), self.fake("K3LR", [(1, GOOD)])], Path(d) / "s.csv")
            rows = (Path(d) / "s.csv").read_text().splitlines()
        self.assertEqual([r.split(",")[1:] for r in rows[1:]],
                         [["K3LR", "G4ZFE", "40", "W1AW"], ["NC7J", "G4ZFE", "40", "W1AW"]])

    def test_no_reference(self):
        out = c.report([self.fake("EA1DX", [(1, GOOD)])], ["G4ZFE"], c.BANDS["EU"], "NC7J")
        self.assertIn("EA1DX", out)


if __name__ == "__main__":
    unittest.main()
