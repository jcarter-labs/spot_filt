"""Offline tests: python -m unittest discover tests"""
import argparse
import contextlib
import csv
import datetime as dt
import html
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import skimmer_finder as f
import spot_filter

HEAD = "callsign,de_pfx,de_cont,freq,band,dx,dx_pfx,dx_cont,mode,db,date,speed,tx_mode\n"
NODES = {"G1AA": "IO91WM", "G2BB": "IO91RM", "G2BB-1": "IO91RM", "G3CC": "IO92BL",
         "G4DD": "IO93AA", "MM5EE": "IO86HA", "W1XX": "FN42AA",
         "W6AA": "CM87VJ", "K6BB": "DM04WC", "W7CC": "DM37GD", "K7DD": "CN87TQ"}      # 5, 522, 774 and 1,140 km from CM87vk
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
        f.update(self.data, now, self.server(day, nodes), log=self.log.append, **k)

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
        self.assertEqual(self.calls(tier="regional"), ["G1AA", "G2BB", "G2BB-1", "G3CC", "G4DD", "MM5EE"])

    def test_requested_limits(self):
        self.assertEqual(f.LIMIT_KM, {"local": 100, "regional": 1000})
        self.assertEqual(f.reach("local"), "100 km (62 mi)")
        self.assertEqual(f.reach("regional"), "1,000 km (621 mi)")

    def test_regional_stops_at_exactly_1000_km(self):
        for home, nodes, distances in (
                ("IO91wm", {"DL1IN": "JO39XG", "F1OUT": "IN54JU"}, [999.996, 1000.000]),
                ("CM87vk", {"K7IN": "CN43GA", "K6OUT": "CL69LJ"}, [999.994, 1000.010])):
            near, far = [f.km(home, g) for g in nodes.values()]
            self.assertEqual([round(near, 3), round(far, 3)], distances)
            self.assertLess(near, 1000)
            self.assertGreater(far, 1000)
            self.data = self.data.parent / home
            self.update(archive({c: range(24) for c in nodes}), feed(nodes))
            self.assertEqual(self.calls(grid=home, tier="regional"), list(nodes)[:1])

    def test_limit_text_comes_from_the_limit(self):
        with mock.patch.dict(f.LIMIT_KM, regional=2000):
            self.assertEqual(f.reach("regional"), "2,000 km (1243 mi)")

    def test_table_shows_distance_and_range(self):
        self.update()
        chosen, _, info = self.find("CM87vk", "regional")
        lines = f.table(chosen, info).splitlines()
        self.assertTrue(lines[0].startswith("Skimmers within 1,000 km (621 mi) of CM87vk, "))
        self.assertEqual([x.split() for x in lines[1:]], [
            ["Call", "Uptime", "Spots/day", "km", "mi", "Range"],
            ["W6AA", "100%", "24", "5", "3", "local"], ["K6BB", "100%", "24", "522", "325", "regional"],
            ["W7CC", "100%", "24", "774", "481", "regional"]])

    def test_never_more_than_13(self):
        many = {f"G{i}ZZ": f"IO91{chr(97 + i % 24)}{chr(97 + i % 20)}" for i in range(20)}
        self.update(archive({c: range(24) for c in many}), feed(many))
        chosen, _, _ = self.find(tier="regional")
        self.assertEqual(len(chosen), 13)
        self.assertEqual([g["km"] for g in chosen], sorted(g["km"] for g in chosen))  # all else equal

    def test_rank_uptime_then_spots_then_distance(self):
        g = lambda call, up, spots, km: {"call": call, "uptime": up, "spots": spots, "km": km}
        nodes = [g("near", 1, 10, 1), g("nearer", 1, 10, 0.5), g("busy", 0.996, 500, 90),
                 g("patchy", 0.9, 9999, 2), g("unknown", None, 9999, 1)]
        self.assertEqual([n["call"] for n in sorted(nodes, key=f.rank)],
                         ["busy", "nearer", "near", "patchy", "unknown"])

    def test_local_skimmers_fill_first(self):
        self.update(archive({**ALL_ON, "G1AA": range(12)}))     # local but patchy
        self.assertEqual(self.calls(tier="regional"), ["G2BB", "G2BB-1", "G1AA", "G3CC", "G4DD", "MM5EE"])
        with mock.patch.object(f, "MAX_SPOTTERS", 3):
            self.assertEqual(self.calls(tier="regional"), ["G2BB", "G2BB-1", "G1AA"])

    def test_rings_fill_from_the_nearest_outward(self):
        g = lambda call, up, km: {"call": call, "uptime": up, "spots": 10, "km": km}
        nodes = [g("far", 1, 501), g("middle", 0.5, 500), g("edge", 0.4, 101), g("local", 0.3, 100), g("last", 0.9, 999)]
        self.assertEqual([n["call"] for n in sorted(nodes, key=f.rank)], ["local", "middle", "edge", "far", "last"])
        self.assertEqual(f.rings(), "100, 500, then 1,000 km")

    def test_better_far_skimmer_displaces_nearer_one(self):
        self.update(archive({**ALL_ON, "G1AA": range(12)}))
        with mock.patch.object(f, "MAX_SPOTTERS", 2):
            self.assertEqual(self.calls(), ["G2BB", "G2BB-1"])
        self.assertEqual(self.find()[1]["call"], "G1AA")        # still the nearest

    def test_spots_only_on_chosen_bands(self):
        self.update()
        self.assertEqual(self.find()[0][0]["spots"], 24)
        self.assertEqual(self.find(bands=(20, 40))[0][0]["spots"], 24)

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

    def new(self, today):
        return [g["call"] for g in self.find(today=today)[0] if g["new"]]

    def test_ageing_data_does_not_make_a_node_new(self):
        self.update(nodes=feed(first=7 * 86400))        # joined 19 Dec, as the window opened
        for days in (0, 1, 2, 5, 30):
            self.assertEqual(self.new(NOW.date() + dt.timedelta(days=days)), [], days)

    def test_new_node_stays_new_as_data_ages(self):
        self.update(nodes=feed(first=2 * 86400))        # joined 24 Dec
        for days in (0, 5):
            self.assertEqual(self.new(NOW.date() + dt.timedelta(days=days)), ["G1AA", "G2BB", "G2BB-1"])

    def test_node_list_without_a_fetch_time_marks_nothing_new(self):
        self.update(nodes=feed(first=86400))
        path = self.data / "nodes.json"
        nodes = json.loads(path.read_text())["nodes"]
        for saved in ({"nodes": nodes}, {"fetched": 0, "nodes": nodes}):
            path.write_text(json.dumps(saved))
            self.assertEqual(self.new(NOW.date()), [])

    def test_wrong_band_excluded(self):
        self.update()
        self.assertEqual(self.calls(bands=(10,)), [])

    def test_only_cw_is_counted(self):
        p = self.data.parent / "x.zip"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("x", HEAD + "".join(
                f"G1AA,G,EU,1,{b},W1A,K,NA,CQ,9,2026-12-25 {h}:00:00,25,{m}\n"
                for b, h, m in (("20m", 10, "CW"), ("20m", 10, "CW"), ("40m", 11, "CW"), ("20m", 12, "RTTY"))))
        self.assertEqual(f.summarise(p), {"G1AA": {"hours": {"20m": 1 << 10, "40m": 1 << 11},
                                                   "spots": {"20m": 2, "40m": 1}}})

    def test_same_site_is_not_a_peer(self):
        self.assertNotIn("G2BB-1", f.peers_of("G2BB", NODES, NODES))

    def test_overrides_win(self):
        self.update()
        o = self.data.parent / "o.csv"
        o.write_text("callsign,grid,source\nG1AA,IO86HA,test\n")
        self.assertEqual(f.load_grids(self.data, o)[0]["G1AA"], "IO86HA")


class QrzGrids(Tmp):
    """G1AA is missing from the node list; QRZ knows its operator."""
    def setUp(self):
        super().setUp()
        self.update(archive({**ALL_ON, "G1AA-2": range(24), "DF4UE/EA8": range(24), "LOCAL": range(24)}),
                    feed({c: g for c, g in NODES.items() if c != "G1AA"}))
        self.asked = []

    def qrz(self, grid="IO91wm", error=""):
        def opener(req, timeout):
            self.assertNotIn("hunter2", req.full_url)
            body = req.data.decode()
            self.asked.append(body)
            xml = "<Session><Key>K1</Key></Session>" if "password=" in body else \
                f"<Callsign><grid>{grid}</grid></Callsign><Session><Error>{error}</Error></Session>"
            return io.BytesIO(f'<QRZDatabase xmlns="http://xmldata.qrz.com">{xml}</QRZDatabase>'.encode())
        f.qrz_grids("N0CALL", "hunter2", self.data, self.none, opener, log=lambda m: None)

    def test_operator_grid_fills_the_gap(self):
        self.assertNotIn("G1AA", self.calls())
        self.qrz()
        self.assertEqual([a for a in self.asked if "callsign" in a], ["s=K1&callsign=G1AA"] * 2)
        found = {g["call"]: g["qrz"] for g in self.find()[0]}
        self.assertEqual(found, {"G1AA": True, "G1AA-2": True, "G2BB": False, "G2BB-1": False})

    def test_password_never_saved_and_no_repeat_lookup(self):
        self.qrz(grid="")
        self.assertFalse(any("hunter2" in p.read_text() for p in self.data.iterdir()))
        self.asked.clear()
        self.qrz()
        self.assertEqual(self.asked, [])

    def test_rbn_grid_beats_qrz(self):
        (self.data / "qrz_grids.json").write_text('{"G2BB": "IO86HA"}')
        self.assertEqual(f.load_grids(self.data, self.none)[0]["G2BB"], "IO91RM")

    def test_qrz_refusal_stops(self):
        with self.assertRaisesRegex(f.FinderError, "Connection refused"):
            self.qrz(error="Connection refused")
        self.assertEqual(len(self.asked), 2)

    def test_not_found_continues(self):
        self.qrz(grid="", error="Not found: G1AA")
        self.assertEqual(len(self.asked), 3)


class Update(Tmp):
    def test_old_format_is_fetched_again(self):
        self.update()
        (self.data / "day_20261225.json").write_text('{"G1AA": {"spots": 5, "hours": {}, "sens": {}}}')
        self.assertEqual(self.find()[2]["days"], 6)
        self.urls.clear()
        self.update()
        self.assertEqual(self.urls, [f.DAY_URL.format("20261225")])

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

    def test_node_missing_from_fresh_list_keeps_its_join_date(self):
        joined = lambda: f.load_grids(self.data, self.none)[1]["G1AA"]
        rest = feed({c: g for c, g in NODES.items() if c != "G1AA"})
        self.update(nodes=feed(first=5 * 86400))
        self.assertEqual(joined(), dt.date(2026, 12, 21))
        for hours in (21, 42, 24 * 9):          # refreshes that are not whole days apart
            self.update(nodes=rest, now=NOW + dt.timedelta(hours=hours))
            self.assertEqual(joined(), dt.date(2026, 12, 21))

    def test_node_list_without_a_fetch_time_is_refreshed(self):
        self.data.mkdir(exist_ok=True)
        (self.data / "nodes.json").write_text(
            '{"nodes": {"G9ZZ": {"grid": "IO91WM", "first_seen_days": 3}}}')
        self.update()
        saved = json.loads((self.data / "nodes.json").read_text())
        self.assertEqual(saved["fetched"], NOW.timestamp())
        self.assertIn("G9ZZ", saved["nodes"])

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
    def run_cli(self, *args, typed=None):
        """typed: what the user answers at a prompt; None means no terminal."""
        self.stdin = io.StringIO(f"{typed}\n")
        self.stdin.isatty = lambda: typed is not None
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with mock.patch("sys.argv", ["spot_filter.py", *args]), \
                mock.patch("sys.stdin", self.stdin), \
                mock.patch.object(spot_filter, "SETTINGS", self.data.parent / "settings.json"), \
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
                         "(Spotter=[W6YX-#,AK6RI-1-#,N6TV-#,N6WAI-1-#])\n", ""))
        self.assertEqual(self.run_cli("--bands", "20", "--spotters", "regional", "--cont", "as")[1],
                         pre + "Cont=AS AND (Band=20) AND (Spotter=[W6YX-#,AK6RI-1-#,N6TV-#,N6WAI-1-#,K6FOD-#,WA7LNW-#,ND7K-#,K7CO-#,NG7M-#,N7VVX-#,KD7EFG-#])\n")

    def save(self, call="N0CALL", grid="IO91wm", cluster="G3FCA-8"):
        (self.data.parent / "settings.json").write_text(
            json.dumps({"call": call, "grid": grid, "cluster": cluster}))

    def test_first_run_asks_saves_and_prints_filter(self):
        self.update()
        with mock.patch.object(f, "data_age", lambda: 1):
            code, out, err = self.run_cli("--bands", "20", typed="n0call\nio91WM\n")
            self.assertEqual(code, 0)
            self.assertTrue(out.startswith("SET DX FILTER"))     # questions never reach the clipboard
            self.assertEqual(out.count("\n"), 1)
            self.assertIn("1  G3FCA-8  London", err)             # Europe suggested
            code, again, err = self.run_cli("--bands", "20", typed="")
        self.assertEqual(again, out)
        self.assertNotIn("Your callsign", err)
        self.assertIn("Using N0CALL, IO91wm, G3FCA-8 (AR-Cluster 6)", err)

    def test_setup_repeats_bad_answers_and_exits(self):
        code, out, err = self.run_cli("--setup", typed="nope\nW1AW\nZZ99\nFN31\n4\nk3lr")
        self.assertEqual((code, out), (0, ""))
        for text in ("not a callsign", "not a valid grid", "not in the list", "type a number from 1 to 3", "Cluster number [1]"):
            self.assertIn(text, err)
        self.assertEqual(self.saved()["cluster"], "K3LR")

    def test_setup_goes_on_to_a_filter(self):
        self.update()
        with mock.patch.object(f, "data_age", lambda: 1):
            code, out, err = self.run_cli("--setup", typed="W1AW\nCM87vk\n\n3\n1\n33\nfoo\n40, 20")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("\n"), 1)
        self.assertIn("(Band=40 OR Band=20) AND (Spotter=[W6AA-#])", out)
        for text in ("type 1 or 2", "'33' is not a valid band", "'foo' is not a valid band"):
            self.assertIn(text, err)

    def test_setup_defaults_make_a_regional_filter(self):
        self.update()
        with mock.patch.object(f, "data_age", lambda: 1):
            out, err = self.run_cli("--setup", typed="W1AW\nCM87vk\n\n\n")[1:]
        self.assertIn("(Spotter=[W6AA-#,K6BB-#,W7CC-#])", out)
        self.assertIn("(Band=40 OR Band=20 OR Band=15)", out)
        for gone in ("Setup:", "[brackets]", "Saved:", "To connect", "telnet", "Next time", "Paste", "Set-Clipboard"):
            self.assertNotIn(gone, err)
        self.assertTrue(err.startswith("Your callsign: "))
        self.assertIn("[1]: \nNow make a filter.", err)          # typed answers are not echoed here
        self.assertTrue(err.endswith("regional\n\n"))            # only the filter comes after the table

    def test_setup_shows_only_the_nearer_region(self):
        menus = {"NA": ("  North America\n    1  NC7J     Utah          AR-Cluster 6\n"
                        "    2  W4MYA    Virginia      AR-Cluster 6\n    3  K3LR     Pennsylvania  AR-Cluster 6\n"),
                 "EU": ("  Europe\n    1  G3FCA-8  London        AR-Cluster 6\n"
                        "    2  EA1DX    Spain         AR-Cluster 6\n    3  DL2ND-8  Germany       AR-Cluster 6\n")}
        for grid, region in (("CM87vk", "NA"), ("IO91wm", "EU"), ("BL11", "NA"), ("HP94", "EU"),
                             ("PM95", "NA"), ("QF56", "NA"), ("OF78", "EU"),     # Tokyo, Sydney, Perth
                             ("GG66", "NA"), ("JF96", "EU"), ("MK68", "EU")):    # Sao Paulo, Cape Town, Delhi
            with self.subTest(grid=grid):
                err = self.run_cli("--setup", typed=f"W1AW\n{grid}\n3")[2]
                self.assertIn(f"\nCluster to use:\n{menus[region]}Cluster number [", err)
                self.assertEqual(self.saved()["cluster"], {"NA": "K3LR", "EU": "DL2ND-8"}[region])

    def test_setup_takes_any_cluster_by_name(self):
        for name in spot_filter.CLUSTERS:
            for grid in ("CM87vk", "IO91wm"):
                self.run_cli("--setup", typed=f"W1AW\n{grid}\n{name.lower()}")
                self.assertEqual(self.saved()["cluster"], name)

    def test_saved_cluster_from_the_other_region(self):
        self.update()
        self.save(cluster="K3LR")
        self.assertIn("Using N0CALL, IO91wm, K3LR (AR-Cluster 6).", self.run_cli("--bands", "20")[2])
        self.assertIn("Cluster number [1]", self.run_cli("--setup", typed="\n\n")[2])
        self.assertEqual(self.saved()["cluster"], "G3FCA-8")

    def test_setup_filter_uses_the_other_options(self):
        self.update()
        with mock.patch.object(f, "data_age", lambda: 1):
            for args in (("--state", "WV,PA"), ("--cont", "AS"), ("--call-prefix", "JA, BY"), ("--country", "UK"),
                         ("--cluster", "dxspider", "--country", "DL,F")):
                code, out, err = self.run_cli("--setup", *args, typed="W1AW\nCM87vk\n\n2\n20")
                self.assertEqual(code, 0, err)
                self.assertEqual(self.run_cli("--spotters", "regional", "--bands", "20", *args)[1], out, args)

    def test_setup_suggests_the_options_given(self):
        self.update(archive(ALL_ON, band="40m"))
        with mock.patch.object(f, "data_age", lambda: 1):
            out, err = self.run_cli("--setup", "--spotters", "local", "--bands", "80, 40",
                                    typed="W1AW\nCM87vk\n\n\n")[1:]
        self.assertIn("Skimmers, 1 or 2 [1]", err)
        self.assertIn("(Band=80 OR Band=40) AND (Spotter=[W6AA-#])", out)

    def test_setup_rejects_bad_bands_before_asking(self):
        code, out, err = self.run_cli("--setup", "--bands", "7", typed="W1AW")
        self.assertEqual((code, out), (1, ""))
        self.assertNotIn("callsign", err)

    def test_setup_cut_short_does_not_claim_a_filter(self):
        for stop in (EOFError, KeyboardInterrupt):
            for answers in ([], ["1"]):         # at the skimmers question, then at the bands question
                with self.subTest(stop=stop, answers=answers), \
                        mock.patch("builtins.input", side_effect=["W1AW", "CM87vk", "", *answers, stop]):
                    code, out, err = self.run_cli("--setup", typed="")
                    self.assertEqual((code, out), (0, ""))
                    self.assertTrue(err.endswith(": \nSetup saved; no filter made.\n"))
                    self.assertEqual(self.saved()["call"], "W1AW")

    def test_setup_states_the_limits_that_apply(self):
        self.update()
        limits = ("by distance from {}:\n"
                  "    1  local     up to 13 within 100 km (62 mi)\n"
                  "    2  regional  up to 13 within 1,000 km (621 mi), filled from within 100, 500, then 1,000 km\n")
        california, london = limits.format("CM87vk"), limits.format("IO91wm")
        with mock.patch.object(f, "data_age", lambda: 1):
            for args, grid, wanted in (((), "CM87vk", california), ((), "IO91wm", london),
                                       (("--grid", "IO91wm"), "CM87vk", california),    # the answer wins
                                       (("--grid", "IO91wm"), "", london)):
                code, out, err = self.run_cli("--setup", *args, typed=f"W1AW\n{grid}\n\n2\n20")
                self.assertEqual((code, out.count("\n")), (0, 1))
                self.assertIn(wanted, err)

    def test_built_in_list_obeys_the_limits(self):
        with open(ROOT / "research" / "na_clusters" / "nc7j_spotter_groups.csv", encoding="utf-8", newline="") as fh:
            grids = {f"{r['Call']}-#": r["Grid"] for r in csv.DictReader(fh)}
        for tier, calls in spot_filter.SPOTTER_TIERS.items():
            for c in calls:
                self.assertLessEqual(f.km("CM87vk", grids[c]), f.LIMIT_KM[tier], c)
        self.assertEqual(set(grids), set(spot_filter.SPOTTER_TIERS["regional"]))

    def test_bad_bands_flag_is_one_line(self):
        for bad in ("foo", "33", "40,"):
            code, out, err = self.run_cli("--bands", bad)
            self.assertEqual((code, out, err.count("\n")), (1, "", 1), bad)

    def test_setup_enter_keeps_saved_values(self):
        self.save(cluster="EA1DX")
        self.assertIn("Cluster number [2]", self.run_cli("--setup", typed="\n\n")[2])
        self.assertRegex(self.run_cli("--status")[1], "Saved setup: N0CALL, IO91wm, EA1DX")

    def test_no_questions_without_a_terminal_or_when_grid_given(self):
        self.update()
        self.assertEqual(self.run_cli()[2], "")
        self.assertIsNone(self.saved())
        with mock.patch.object(f, "data_age", lambda: 1):
            self.assertNotIn("callsign", self.run_cli("--grid", "IO91wm", "--bands", "20", typed="")[2])

    def test_unfinished_setup_saves_nothing(self):
        code, out, err = self.run_cli("--setup", typed="W1AW")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("not finished", err)
        self.assertFalse((self.data.parent / "settings.json").exists())

    def test_first_run_with_no_answers_still_prints_a_filter(self):
        self.stdin = None
        with mock.patch("builtins.input", side_effect=EOFError):
            code, out, err = self.run_cli(typed="")
        self.assertEqual(code, 0)
        self.assertIn("W6YX-#", out)
        self.assertIn("Setup skipped", err)

    def test_damaged_settings(self):
        for text in ("{", "[]", '{"call": "W1AW"}', '{"call": 5, "grid": "IO91", "cluster": "NC7J"}'):
            (self.data.parent / "settings.json").write_text(text)
            code, out, err = self.run_cli()
            self.assertEqual((code, out, err.count("\n")), (1, "", 1), text)
            self.assertIn("--setup", err)
        self.assertEqual(self.run_cli("--setup", typed="W1AW\nFN31\n")[0], 0)

    def test_california_grid_gets_current_skimmers_around_it(self):
        self.update()
        self.save(grid="CM87vk", cluster="NC7J")
        for args in ((), ("--grid", "CM87vk"), ("--grid", "CM97aa")):
            out, err = self.run_cli("--spotters", "regional", *args)[1:]
            self.assertIn("(Spotter=[W6AA-#,K6BB-#,W7CC-#])", out)
            self.assertNotIn("built-in", err)
        self.assertIn("(Spotter=[W6AA-#])", self.run_cli("--spotters", "local")[1])

    def test_california_grid_without_data_is_treated_like_any_other(self):
        self.save(grid="CM87vk", cluster="NC7J")
        code, out, err = self.run_cli("--spotters", "regional")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("--update", err)
        with mock.patch.object(f, "data_age", lambda: None):
            self.assertIn("Download it now?", self.run_cli(typed="n")[2])

    def test_no_grid_uses_the_built_in_list_even_with_data(self):
        self.update()
        self.assertEqual(self.run_cli("--spotters", "regional"), (0,
                         "SET DX FILTER Skimmer AND NOT SkimBusted AND Mode=CW AND (Band=40 OR Band=20 OR Band=15) AND "
                         "(Spotter=[W6YX-#,AK6RI-1-#,N6TV-#,N6WAI-1-#,K6FOD-#,WA7LNW-#,ND7K-#,K7CO-#,NG7M-#,N7VVX-#,KD7EFG-#])\n", ""))

    def test_flags_beat_saved_setup(self):
        self.update()
        self.save(grid="CM87vk", cluster="NC7J")
        out, err = self.run_cli("--grid", "IO91wm", "--bands", "20", "--cluster", "dxspider")[1:]
        self.assertIn("by G1AA,G2BB", out)
        self.assertIn("Using N0CALL, IO91wm, DXSpider.", err)

    def test_built_in_lists_fit(self):
        for calls in spot_filter.SPOTTER_TIERS.values():
            self.assertLessEqual(len(set(calls)), f.MAX_SPOTTERS)
            self.assertEqual(len(set(calls)), len(calls))
        self.assertLess(set(spot_filter.SPOTTER_TIERS["local"]), set(spot_filter.SPOTTER_TIERS["regional"]))

    def test_dxspider(self):
        code, out, err = self.run_cli("--cluster", "dxspider", "--spotters", "regional", "--call-prefix", "g,m")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines(), [
            "clear/rbn all",
            "accept/rbn 1 on 40m,20m,15m and by W6YX,AK6RI,N6TV,N6WAI,K6FOD,WA7LNW,ND7K,K7CO,NG7M,N7VVX,KD7EFG and call G,M",
            "set/skimmer cw", "show/filter"])
        self.assertIn("and call_state BC,AB\n", self.run_cli("--cluster", "dxspider", "--state", "bc,ab")[1])
        code, out, err = self.run_cli("--cluster", "dxspider", "--cont", "EU")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("continent", err)

    def test_country(self):
        uk = "G,GM,GW,GI,GD,GJ,GU"
        for arg, ar6, spider in (("dl", "Cty=DL", "DL"), ("DL, f", "Cty=[DL,F]", "DL,F"),
                                 ("uk", f"Cty=[{uk}]", uk), ("GM,UK", "Cty=[GM,G,GW,GI,GD,GJ,GU]", "GM,G,GW,GI,GD,GJ,GU")):
            code, out, err = self.run_cli("--country", arg)
            self.assertEqual((code, err), (0, ""))
            self.assertIn(f" AND {ar6} AND (Band=40", out)
            out = self.run_cli("--country", arg, "--cluster", "dxspider")[1]
            self.assertIn(f" and call_dxcc {spider}\n", out)

    def test_country_rejects_bad_input(self):
        for bad in ("", "DL,", "Germany", "G]", "61"):
            code, out, err = self.run_cli("--country", bad)
            self.assertEqual((code, out), (1, ""), bad)
            self.assertIn("not a country prefix", err)
        self.assertEqual(self.run_cli("--country", "G", "--cont", "EU")[0], 2)

    def test_cc_cluster_is_gone(self):
        self.assertEqual(self.run_cli("--cluster", "cc")[0], 2)

    def test_status_lists_every_option_and_value(self):
        with mock.patch.object(f, "data_status", lambda: "none"):
            code, out, _ = self.run_cli("--status", "--grid", "IO91wm", "--cluster", "dxspider")
        self.assertEqual(code, 0)
        self.assertNotIn("SET DX", out)
        self.assertRegex(out, r"--grid +IO91wm ")
        self.assertRegex(out, r"--cluster +dxspider ")
        flags = set(re.findall(r"--[a-z][a-z-]+", self.run_cli("--help")[1])) - {"--help"}
        self.assertEqual(flags, set(re.findall(r"^--[a-z][a-z-]+", out, re.M)))

    def ask(self, age, typed):
        """Run --grid with data this old; return (update called, stdout, stderr)."""
        self.update()
        with mock.patch.object(f, "data_age", lambda: age), mock.patch.object(f, "update") as up:
            _, out, err = self.run_cli("--grid", "IO91wm", "--bands", "20", typed=typed)
        return up.called, out, err

    def test_asks_before_updating_old_or_missing_data(self):
        for age in (6, None):
            called, out, err = self.ask(age, "y")
            self.assertTrue(called)
            self.assertIn("[y/N]", err)
            self.assertTrue(out.startswith("SET DX FILTER"))     # prompt never reaches the clipboard
        self.assertFalse(self.ask(6, "")[0])

    def test_no_question_when_recent_or_no_terminal(self):
        for age, typed in ((5, "y"), (1, "y"), (9, None)):
            called, _, err = self.ask(age, typed)
            self.assertFalse(called)
            self.assertNotIn("[y/N]", err)

    def test_data_age(self):
        self.assertIsNone(f.data_age(self.data))
        self.update()
        self.assertEqual(f.data_age(self.data, NOW.date()), 1)
        self.assertIn("7 day(s), 20261219 to 20261225", f.data_status(self.data))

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
        self.assertEqual(self.run_cli("--grid", "nowhere")[::2], (1, "Error: 'nowhere' is not a valid grid square "
                                                                  "(use e.g. IO91 or IO91wm)\n"))
        code, out, err = self.run_cli("--grid", "IO91wm")       # no data
        self.assertEqual((code, out, err.count("Error: "), err.count("\n")), (1, "", 1, 3))

    def saved(self):
        path = self.data.parent / "settings.json"
        return json.loads(path.read_text()) if path.exists() else None

    def test_grid_is_saved_until_changed(self):
        self.update()
        self.save(grid="CM87vk", cluster="EA1DX")
        with mock.patch.object(f, "data_age", lambda: 1):
            code, first, err = self.run_cli("--grid", "io91WM", "--bands", "20", typed="")
            self.assertIn("Grid saved: IO91wm (was CM87vk). Change it with --grid.\n", err)
            self.assertEqual((code, first.count("\n"), first[:13]), (0, 1, "SET DX FILTER"))
            self.assertEqual(self.saved(), {"call": "N0CALL", "grid": "IO91wm", "cluster": "EA1DX"})
            for args in ((), ("--grid", "IO91WM")):             # later run, then the same grid again
                code, out, err = self.run_cli("--bands", "20", *args, typed="")
                self.assertEqual((code, out), (0, first))
                self.assertNotIn("Grid saved", err)
            self.assertIn("Grid saved: IO92bl (was IO91wm)", self.run_cli("--grid", "IO92bl", "--bands", "20")[2])

    def test_grid_alone_can_be_saved(self):
        self.update()
        with mock.patch.object(f, "data_age", lambda: 1):
            first, err = self.run_cli("--grid", "IO91wm", "--bands", "20", typed="")[1:]
            self.assertIn("Grid saved: IO91wm. Change it with --grid.\n", err)
            self.assertEqual(self.saved(), {"grid": "IO91wm"})
            code, out, err = self.run_cli("--bands", "20", typed="")
            self.assertEqual((code, out), (0, first))
            self.assertIn("Using IO91wm, AR-Cluster 6.", err)
            self.assertNotIn("Your callsign", err)
            self.assertIn("by G1AA,G2BB", self.run_cli("--bands", "20", "--cluster", "dxspider", typed="")[1])
        out = self.run_cli("--status")[1]
        self.assertRegex(out, r"--grid +IO91wm \(saved\)")
        self.assertIn("Saved setup: grid IO91wm only; --setup adds a callsign and cluster", out)
        err = self.run_cli("--setup", typed="W1AW\n\n\n2\n20")[2]
        self.assertIn("Your callsign: ", err)                   # nothing invented
        self.assertIn("e.g. IO91wm [IO91wm]", err)
        self.assertIn("Cluster number [1]", err)
        self.assertEqual(self.saved(), {"call": "W1AW", "grid": "IO91wm", "cluster": "G3FCA-8"})

    def test_grid_is_not_saved_when_the_command_is_wrong(self):
        self.save()
        before = self.saved()
        for args in (("--grid", "ZZ99"), ("--grid", ""), ("--grid", "FN31", "--bands", "7"),
                     ("--grid", "FN31", "--cont", "XX"), ("--grid", "FN31", "--country", "61")):
            code, out, err = self.run_cli(*args)
            self.assertEqual((code, out, err.count("\n"), self.saved()), (1, "", 1, before), args)

    def test_grid_is_saved_when_no_skimmer_is_near(self):
        self.update()
        self.assertEqual(self.run_cli("--grid", "IO94ex", "--bands", "20")[:2], (1, ""))
        self.assertIn("IO94ex", self.run_cli("--bands", "20", "--spotters", "regional")[2])
        self.assertEqual(self.saved(), {"grid": "IO94ex"})

    def test_grid_is_not_saved_without_a_filter(self):
        self.save()
        before = self.saved()
        with mock.patch.object(f, "update"), mock.patch.object(f, "qrz_grids"), \
                mock.patch("getpass.getpass", return_value=""):
            for flag in ("--status", "--update", "--qrz-grid-lookup"):
                code, out, err = self.run_cli(flag, "--grid", "FN31", typed="N0CALL")
                self.assertEqual((code, self.saved()), (0, before), flag)
                self.assertNotIn("Grid saved", err)
                if flag == "--status":
                    self.assertRegex(out, r"--grid +FN31 \(not saved\)")

    def test_grid_leaves_a_damaged_file_alone(self):
        path = self.data.parent / "settings.json"
        for text in ("{", '{"grid": "ZZ99"}', '{"grid": 5}', '{"grid": "IO91", "cluster": "NC7J"}'):
            path.write_text(text)
            code, out, err = self.run_cli("--grid", "IO91wm")
            self.assertEqual((code, out, path.read_text()), (1, "", text))
            self.assertIn("--setup", err)

    def test_grid_still_makes_a_filter_when_it_cannot_be_saved(self):
        self.update()
        with mock.patch.object(spot_filter, "save_settings", side_effect=PermissionError("locked")):
            code, out, err = self.run_cli("--grid", "IO91wm", "--bands", "20")
        self.assertEqual((code, out.count("\n")), (0, 1))
        self.assertIn("could not be saved: locked", err)
        self.assertNotIn("Grid saved", err)

    def test_setup_suggests_the_grid_given(self):
        self.update()
        self.save(grid="CM87vk", cluster="NC7J")
        self.assertEqual(self.run_cli("--setup", "--grid", "ZZ99", typed="")[:2], (1, ""))
        self.assertEqual(self.saved()["grid"], "CM87vk")
        with mock.patch.object(f, "data_age", lambda: 1):
            out, err = self.run_cli("--setup", "--grid", "io91WM", typed="\n\n\n2\n20")[1:]
            self.assertIn("e.g. IO91wm [IO91wm]", err)
            self.assertEqual(self.saved(), {"call": "N0CALL", "grid": "IO91wm", "cluster": "G3FCA-8"})
            self.assertEqual(self.run_cli("--spotters", "regional", "--bands", "20")[1], out)


class FakeConsole(io.StringIO):
    def isatty(self):
        return True

    def fileno(self):
        return 1


class Color(Tmp):
    """Color on a real console only. The console calls are faked, except in the subprocess tests."""
    run_cli, save = CommandLine.run_cli, CommandLine.save

    def show(self, *args, console=True, vt=True, env=None, typed=None, exit_code=0):
        """Run main() with both streams on a fake Windows console; returns stdout, stderr, modes set."""
        kernel32 = mock.Mock()

        def get_mode(handle, ref):
            ref._obj.value = 3
            return int(console)
        kernel32.GetConsoleMode.side_effect = get_mode
        kernel32.SetConsoleMode.return_value = int(vt)
        clean = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "TERM")}
        with mock.patch.object(io, "StringIO", FakeConsole), \
                mock.patch.object(spot_filter.sys, "platform", "win32"), \
                mock.patch.dict(sys.modules, {"msvcrt": mock.Mock(get_osfhandle=lambda fd: fd)}), \
                mock.patch.object(spot_filter.ctypes, "WinDLL", lambda name: kernel32, create=True), \
                mock.patch.dict(os.environ, {**clean, **(env or {})}, clear=True):
            code, out, err = self.run_cli(*args, typed=typed)
        self.assertEqual(code, exit_code)
        modes = [getattr(c.args[1], "value", c.args[1]) for c in kernel32.SetConsoleMode.call_args_list]
        return out, err, modes

    def test_filter_is_bold_green_on_a_console(self):
        plain = self.run_cli()[1]
        out, _, modes = self.show()
        self.assertEqual(out, f"\x1b[1;32m{plain[:-1]}\x1b[0m\n")
        self.assertEqual(modes, [7, 3])             # turned on, then put back

    def test_every_dxspider_line_is_colored(self):
        args = ("--cluster", "dxspider")
        plain = self.run_cli(*args)[1]
        self.assertGreater(plain.count("\n"), 1)
        self.assertEqual(self.show(*args)[0], f"\x1b[1;32m{plain[:-1]}\x1b[0m\n")

    def test_plain_when_color_is_refused_or_impossible(self):
        plain = self.run_cli()[1]
        for why in ({"console": False}, {"vt": False}, {"env": {"NO_COLOR": "1"}}, {"env": {"TERM": "dumb"}}):
            with self.subTest(**why):
                self.assertEqual(self.show(**why)[0], plain)

    def test_settings_and_table_are_gray_and_the_filter_is_last(self):
        self.update()
        self.save(grid="CM87vk", cluster="NC7J")
        run = ("--bands", "40,20", "--spotters", "local")
        plain = self.run_cli(*run)[2]
        using, table = plain[:-1].split("\n", 1)
        self.assertTrue(using.startswith("Using ") and table.startswith("Skimmers within") and "W6AA" in table)
        gray = f"\x1b[90m{using}\x1b[0m\n\x1b[90m{table[:-1]}\x1b[0m\n\n"
        with mock.patch.object(f, "data_age", lambda: 1):
            out, err, _ = self.show(*run, typed="")
            self.assertEqual(err, gray)
            self.assertRegex(out, r"^\x1b\[1;32mSET DX [^\n]+\x1b\[0m\n$")
            both = io.StringIO()            # both streams in the order printed
            with mock.patch.object(spot_filter, "print_color", lambda text, color, stream: print(text, file=both)), \
                    mock.patch.object(spot_filter.sys, "stderr", both):
                self.show("--setup", typed="\n\n\n1\n40,20")
            err = self.show("--setup", typed="\n\n\n1\n40,20")[1]
        self.assertTrue(err.endswith("]: \n" + gray))            # the questions stay uncolored
        self.assertEqual(err.count("\x1b[90m"), 2)
        self.assertTrue(both.getvalue().splitlines()[-1].startswith("SET DX FILTER"))

    def test_warnings_and_errors_are_not_colored(self):
        self.update()
        self.save(grid="IO91wm")
        self.find = lambda g, t, b: Tmp.find(self, g, t, b, today=dt.date(2027, 1, 9))
        self.assertIn("\x1b[0m\nWarning: skimmer data is 15 days old; run --update.\n\x1b[90mSkimmers",
                      self.show("--bands", "20")[1])
        err = self.show("--grid", "IO94ex", "--bands", "20", exit_code=1)[1]
        self.assertIn("\nError: no active skimmers", err)
        self.assertNotIn("\x1b[90mError", err)

    def test_nothing_but_the_filter_reaches_a_pipe_or_file(self):
        """A real process. Its settings path is a file that does not exist, so nothing saved is read."""
        code = "import sys, pathlib, spot_filter as s; s.SETTINGS = pathlib.Path(sys.argv.pop(1)); s.main()"
        for args in ([], ["--cluster", "dxspider"]):
            with self.subTest(args=args):
                r = subprocess.run([sys.executable, "-c", code, str(self.data / "none.json"), *args],
                                   cwd=ROOT / "src", input=b"", capture_output=True)
                self.assertEqual((r.returncode, r.stderr), (0, b""))
                self.assertEqual(r.stdout.replace(b"\r\n", b"\n").decode(), self.run_cli(*args)[1])
                self.assertNotIn(b"\x1b", r.stdout)

    @unittest.skipUnless(sys.platform == "win32", "the Windows null device claims to be a terminal")
    def test_null_device_is_not_a_console(self):
        with open("NUL", "w") as nul, mock.patch.dict(os.environ, {"NO_COLOR": "", "TERM": ""}):
            self.assertTrue(nul.isatty())
            out = io.StringIO()
            out.isatty, out.fileno = nul.isatty, nul.fileno
            spot_filter.print_color("x", "90", out)
        self.assertEqual(out.getvalue(), "x\n")


ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
FLAG = r"--[a-z][a-z-]+"


class Parsed(Exception):
    """Carries the parsed options out of main() before it does anything with them."""


def parse_only(argv):
    real = argparse.ArgumentParser.parse_args

    def stop(self, *a, **k):
        raise Parsed(real(self, *a, **k))
    with mock.patch.object(argparse.ArgumentParser, "parse_args", stop), \
            mock.patch("sys.argv", ["spot_filter.py", *argv]):
        spot_filter.main()


def help_flags():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
        parse_only(["--help"])
    return set(re.findall(FLAG, out.getvalue()))


def anchors(path):
    """Link targets GitHub makes from a page's headings"""
    heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in heads}


class Docs(unittest.TestCase):
    """README.md and docs/*.md against the real option parser. Runs no command and opens no link."""

    def test_cluster_addresses_are_documented(self):
        """The program does not print them, so the page must."""
        text = (ROOT / "docs" / "clusters.md").read_text(encoding="utf-8")
        for name, (region, place, host, port, *_) in spot_filter.CLUSTERS.items():
            self.assertIn(f"| {spot_filter.REGIONS[region]} | {name} | {place} | `{host}:{port}` |", text)

    def test_readme_syntax_lists_every_option(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        block = text.split("## All options", 1)[1].split("```")[1]
        self.assertEqual(help_flags(), set(re.findall(FLAG, block)))

    def test_options_table_has_a_row_for_every_option(self):
        text = (ROOT / "docs" / "options.md").read_text(encoding="utf-8")
        self.assertEqual(help_flags(), set(re.findall(rf"^\| `(?:-h, )?({FLAG})`", text, re.M)))

    def test_pages_and_diagram_give_the_regional_limit(self):
        for name in ("README.md", "docs/options.md", "docs/background.md", "docs/clusters.md"):
            self.assertIn(f.reach("regional"), (ROOT / name).read_text(encoding="utf-8"), name)
        diagram = (ROOT / "docs" / "program-flow-v4.svg").read_text(encoding="utf-8")
        self.assertIn(f"Within {f.LIMIT_KM['local']} or {f.LIMIT_KM['regional']:,} km of your grid", diagram)

    def test_documented_commands_are_valid(self):
        count = 0
        for path in DOCS:
            text = re.sub(r"^#+ .*$", "", path.read_text(encoding="utf-8"), flags=re.M)  # a title is not a command
            # "[" leaves out the syntax summary, which is not a command
            for cmd in re.findall(r"(?<=[`\n ])(?:\.\\)?spot_filt(?= )([^\n`|\[]*)(?=[\n`|])",
                                  text):
                count += 1
                with self.subTest(file=path.name, cmd=cmd), contextlib.redirect_stdout(io.StringIO()):
                    try:
                        parse_only(shlex.split(cmd))
                    except SystemExit as e:
                        self.assertEqual(e.code, 0)
                    except Parsed as p:
                        args = p.args[0]
                        spot_filter.check_bands(args.bands)
                        if args.grid:
                            spot_filter.check_grid(args.grid)
                        if args.country:
                            spot_filter.parse_countries(args.country)
                        if args.cont:
                            self.assertIn(args.cont, spot_filter.VALID_CONTINENTS)
        self.assertGreater(count, 10)

    def test_markdown_and_html_versions_match(self):
        """The same words and links in both, whatever the order: side notes in HTML are footnotes in Markdown."""
        blob = "https://github.com/jcarter-labs/spot_filt/blob/master/"
        # Named, not globbed: docs/ can also hold private pages that are not in git
        pages = [ROOT / "docs" / f"{name}.html" for name in ("design-notes", "uk_skimmer_method_report")]
        for page in pages:
            web = re.sub(r"<svg.*?</svg>", "", page.read_text(encoding="utf-8").split("<main>")[1], flags=re.S)
            text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", page.with_suffix(".md").read_text(encoding="utf-8"))
            links = [u if u.startswith("http") else blob + (u[3:] if u.startswith("../") else "docs/" + u)
                     for u in re.findall(r"\]\(([^)]+)\)", text)]
            text = re.sub(r"\]\([^)]+\)|\[\^\d+\]|^\d+\. |<[^>]+>", " ", text, flags=re.M)
            words = re.findall(r"\w+", html.unescape(re.sub(r"<[^>]+>", " ", web)))
            with self.subTest(page=page.name):
                self.assertGreater(len(words), 300)
                self.assertEqual(sorted(words), sorted(re.findall(r"\w+", text)))
                self.assertEqual(sorted(re.findall(r'href="([^"]+)"', web)), sorted(links))

    def test_relative_links_resolve(self):
        for path in DOCS:
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if link.startswith(("http://", "https://")):
                    continue
                name, _, anchor = link.partition("#")
                target = path.parent / name if name else path
                with self.subTest(file=path.name, link=link):
                    self.assertTrue(target.exists(), "missing file")
                    if anchor:
                        self.assertIn(anchor, anchors(target))


if __name__ == "__main__":
    unittest.main()
