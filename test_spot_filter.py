"""Offline tests: python -m unittest test_spot_filter"""
import contextlib
import datetime as dt
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import skimmer_finder as f
import spot_filter

HEAD = "callsign,de_pfx,de_cont,freq,band,dx,dx_pfx,dx_cont,mode,db,date,speed,tx_mode\n"
NODES = {"G1AA": "IO91WM", "G2BB": "IO91RM", "G2BB-1": "IO91RM", "G3CC": "IO92BL",
         "G4DD": "IO93AA", "MM5EE": "IO86HA", "W1XX": "FN42AA"}
NOW = dt.datetime(2026, 12, 26, 12, tzinfo=dt.timezone.utc)


def feed(nodes=NODES, first=99999999):
    return "".join(f"<tr><td><a href='x'>{c}</a></td><td>40m,20m</td><td>{g}</td><td>G</td><td>EU</td>"
                   f"<td>27</td><td>14</td><td><span>{first:010d}</span>3 years ago</td>"
                   f"<td><span>0000000005</span>online</td></tr>" for c, g in nodes.items())


def archive(hours, dx=("W1AW",), band="20m", day="2026-12-25"):
    """hours: {call: iterable of hours it spotted in}"""
    body = HEAD
    for call, hs in hours.items():
        for h in hs:
            for d in dx:
                body += f"{call},G,EU,14020.0,{band},{d},K,NA,CQ,20,{day} {h:02d}:01:00,25,CW\n"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", body + "(9 rows)\n")
    return b.getvalue()


REAL_FIND = f.find
ALL_ON = {c: range(24) for c in NODES}


class Tmp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.data = Path(t.name) / "data"
        self.none = Path(t.name) / "no_overrides.csv"
        self.urls = []

    def server(self, day=None, nodes=None):
        day = archive(ALL_ON) if day is None else day

        def opener(url, timeout):
            self.urls.append(url)
            body = (nodes or feed()).encode() if url == f.NODES_URL else day(url) if callable(day) else day
            if isinstance(body, Exception):
                raise body
            return io.BytesIO(body)
        return opener

    def update(self, day=None, nodes=None, now=NOW, **k):
        self.log = []
        f.update(self.data, self.none, now, self.server(day, nodes), log=self.log.append, **k)

    def find(self, grid="IO91wm", tier="local", bands=(20,), today=NOW.date()):
        return REAL_FIND(grid, tier, bands, self.data, self.none, today)

    def calls(self, **k):
        return [g["call"] for g in self.find(**k)[0]]


class Geography(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(f.km("IO91wm", "IO81ti"), 157, delta=1)

    def test_bad_grid(self):
        for g in ("", "IO9", "ZZ99", "London"):
            with self.assertRaises(ValueError):
                f.latlon(g)


class Nodes(unittest.TestCase):
    def test_feed(self):
        n = f.parse_nodes(feed({"KH6LC": "BK29CW", "G0TMX-1": "JO02if", "K2PO/7": "CN85IJ"}, first=864000))
        self.assertEqual(set(n), {"KH6LC", "G0TMX-1", "K2PO/7"})
        self.assertEqual(n["G0TMX-1"], {"grid": "JO02IF", "first_seen_days": 10})

    def test_missing_bands_column(self):
        n = f.parse_nodes("<td>G7NVQ</td><td></td><td>IO91gg</td><td>G</td><td>EU</td><td>27</td>"
                          "<td>14</td><td>0000700000</td><td>8 days ago</td><td>0000000001</td>")
        self.assertEqual(n["G7NVQ"]["grid"], "IO91GG")

    def test_changed_format(self):
        with self.assertRaises(f.FinderError):
            f.parse_nodes("<html>maintenance</html>")


class Selection(Tmp):
    def test_limits_and_order(self):
        self.update()
        self.assertEqual(self.calls(), ["G1AA", "G2BB", "G2BB-1"])
        self.assertEqual(self.calls(tier="regional"), ["G1AA", "G2BB", "G2BB-1", "G3CC", "G4DD"])

    def test_requested_limits(self):
        self.assertEqual(f.LIMIT_KM, {"local": 100, "regional": 400})

    def test_never_more_than_13(self):
        many = {f"G{i}ZZ": f"IO91{chr(97 + i % 24)}{chr(97 + i % 20)}" for i in range(20)}
        self.update(archive({c: range(24) for c in many}), feed(many))
        chosen, _, _ = self.find(tier="regional")
        self.assertEqual(len(chosen), 13)
        self.assertEqual([g["km"] for g in chosen], sorted(g["km"] for g in chosen))

    def test_silent_on_latest_day_is_dropped(self):
        day = lambda url: archive({c: h for c, h in ALL_ON.items() if c != "G1AA" or "20261225" not in url})
        self.update(day)
        self.assertNotIn("G1AA", self.calls())

    def test_intermittent_dropped_but_deaf_kept(self):
        deaf = archive({**ALL_ON, "G1AA": range(3)}, dx=("W1AW", "K1TTT"))
        self.update(deaf)
        self.assertNotIn("G1AA", self.calls())
        body = {c: range(24) for c in NODES}
        self.data = self.data.parent / "d2"
        self.update(archive(body))
        self.assertIn("G1AA", self.calls())

    def test_dead_band_is_not_an_outage(self):
        self.update(archive({c: range(8, 16) for c in NODES}))
        self.assertTrue(all(g["uptime"] == 1 for g in self.find()[0]))

    def test_missing_day_is_not_an_outage(self):
        self.update(lambda u: OSError("404") if "20261223" in u else archive(ALL_ON))
        chosen, _, info = self.find()
        self.assertEqual(info["days"], 6)
        self.assertEqual(chosen[0]["uptime"], 1)

    def test_new_node_scored_from_first_appearance(self):
        day = lambda u: archive({c: h for c, h in ALL_ON.items() if c != "G1AA" or "20261225" in u})
        self.update(day, feed(first=86400))
        g = next(g for g in self.find()[0] if g["call"] == "G1AA")
        self.assertEqual((g["uptime"], g["new"]), (1, True))

    def test_old_node_returning_is_not_new(self):
        day = lambda u: archive({c: h for c, h in ALL_ON.items() if c != "G1AA" or "20261225" in u})
        self.update(day)
        self.assertNotIn("G1AA", self.calls())      # 1 day in 7

    def test_wrong_band_excluded(self):
        self.update()
        self.assertEqual(self.calls(bands=(10,)), [])

    def test_sensitivity(self):
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as a:
            rows = [("G1AA", "W1A"), ("G2BB", "W1A"), ("G2BB", "W1B"), ("G3CC", "W1C"), ("G3CC", "W1D")]
            a.writestr("x", HEAD + "".join(
                f"{c},G,EU,1,20m,{d},K,NA,CQ,9,2026-12-25 10:00:00,25,CW\n" for c, d in rows))
        p = self.data.parent / "x.zip"
        p.write_bytes(z.getvalue())
        s = f.summarise(p, NODES)
        self.assertEqual(s["G1AA"]["sens"]["20m"], [1, 4])
        self.assertEqual(s["G2BB"]["sens"]["20m"], [1, 3])

    def test_same_site_is_not_a_peer(self):
        self.assertNotIn("G2BB-1", f.peers_of("G2BB", NODES, NODES))

    def test_overrides_win(self):
        self.update()
        o = self.data.parent / "o.csv"
        o.write_text("callsign,grid,source\nG1AA,IO86HA,test\n")
        self.assertEqual(f.load_grids(self.data, o)[0]["G1AA"], "IO86HA")


class Update(Tmp):
    def test_seven_days_then_nothing(self):
        self.update()
        self.assertEqual(len(self.urls), 8)
        self.assertEqual(len(list(self.data.glob("day_*.json"))), 7)
        self.urls.clear()
        self.update()
        self.assertEqual(self.urls, [])
        self.assertFalse((self.data / "download.part").exists())

    def test_next_day_fetches_one_and_prunes(self):
        self.update()
        self.urls.clear()
        self.update(now=NOW + dt.timedelta(days=1))
        self.assertEqual(self.urls, [f.NODES_URL, f.DAY_URL.format("20261226")])
        self.assertEqual(len(list(self.data.glob("day_*.json"))), 7)

    def test_node_list_failure_uses_saved(self):
        self.update()
        self.update(nodes="<html>down</html>", now=NOW + dt.timedelta(days=1))
        self.assertIn("saved copy", self.log[0])
        self.assertEqual(self.calls(), ["G1AA", "G2BB", "G2BB-1"])

    def test_node_list_failure_first_run(self):
        with self.assertRaises(f.FinderError):
            self.update(nodes="<html>down</html>")

    def test_bad_downloads_skipped(self):
        self.update(b"<html>error</html>")
        self.assertEqual(sum("skipped" in m for m in self.log), 7)
        with self.assertRaisesRegex(f.FinderError, "--update"):
            self.find()

    def test_time_limit(self):
        t = iter(range(0, 10000, 20))
        self.update(clock=lambda: next(t))
        self.assertTrue(any("Time limit" in m or "time limit" in m for m in self.log))


class CommandLine(Tmp):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with mock.patch("sys.argv", ["spot_filter.py", *args]), \
                mock.patch.object(f, "find", lambda g, t, b: self.find(g, t, b)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                spot_filter.main()
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_existing_output_unchanged(self):
        pre = "SET DX FILTER Skimmer AND NOT SkimBusted AND Mode=CW AND "
        self.assertEqual(self.run_cli(), (0, pre + "(Band=40 OR Band=20 OR Band=15) AND "
                         "(Spotter=[W6YX-#,AK6RI-1-#,N6TV-#])\n", ""))
        self.assertEqual(self.run_cli("--bands", "20", "--spotters", "regional", "--cont", "as")[1],
                         pre + "Cont=AS AND (Band=20) AND (Spotter=[W6YX-#,AK6RI-1-#,N6TV-#,K6FOD-#,WA7LNW-#,"
                         "ND7K-#,K7CO-#,NG7M-#,N7VVX-#,N7TUG-#,KD7EFG-#,KW7MM-#,KW7MM-2-#])\n")

    def test_no_160_80_warning(self):
        self.assertEqual(self.run_cli("--bands", "160,80")[2], "")

    def test_grid(self):
        self.update()
        code, out, err = self.run_cli("--grid", "IO91wm", "--bands", "20")
        self.assertEqual((code, out), (0, "SET DX FILTER Skimmer AND NOT SkimBusted AND Mode=CW AND "
                         "(Band=20) AND (Spotter=[G1AA-#,G2BB-#,G2BB-1-#])\n"))
        self.assertIn("Uptime", err)

    def test_empty_local_gives_no_filter(self):
        self.update()
        code, out, err = self.run_cli("--grid", "IO94ex", "--bands", "20")
        self.assertEqual((code, out), (1, ""))
        self.assertRegex(err, r"no active skimmers within 100 km .*nearest is \S+ at \d+ km.*regional")

    def test_errors_are_one_line(self):
        for grid in ("nowhere", "IO91wm"):          # bad grid, then no data
            code, out, err = self.run_cli("--grid", grid)
            self.assertEqual((code, out, err.count("\n")), (1, "", 1))


if __name__ == "__main__":
    unittest.main()
