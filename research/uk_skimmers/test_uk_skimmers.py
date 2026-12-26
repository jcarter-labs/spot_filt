import io, tempfile, unittest, zipfile
from pathlib import Path
import grid_check as g
import rbn_file_test as t

HEAD = "callsign,de_pfx,de_cont,freq,band,dx,dx_pfx,dx_cont,mode,db,date,speed,tx_mode\n"


def row(call="G4ZFE", dx="W1AW", time="2026-12-22 10:00:00", db="20", band="20m"):
    return f"{call},G,EU,14020.0,{band},{dx},K,NA,CQ,{db},{time},25,CW\n"


def make_zip(text, names=("a.csv",)):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n in names:
            z.writestr(n, text)
    return b.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)

    def save(self, text, **k):
        p = self.dir / "x.zip"
        p.write_bytes(make_zip(text, **k))
        return p


class Profile(Base):
    def test_counts(self):
        r = t.profile(self.save(HEAD + row() + row("G0TMX-1", time="2026-12-22 09:00:00")
                                + row(db="") + "short,row\n" + "(4 rows)\n"))
        self.assertEqual((r["rows"], r["bad_rows"], r["out_of_order"]), (2, 2, 1))
        self.assertEqual((r["spotters"], r["suffixed_spotters"]), (2, 1))
        self.assertEqual(r["trailer"], "(4 rows)")
        self.assertFalse(r["grid_column"])

    def test_two_spotters_same_dx_is_one_heard_entry(self):
        r = t.profile(self.save(HEAD + row() + row("G3AKX")))
        self.assertEqual((r["distinct_dx_band_hours"], r["spotter_band_hours"]), (1, 2))

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "missing columns"):
            t.profile(self.save("a,b\n1,2\n"))

    def test_multiple_members(self):
        with self.assertRaisesRegex(ValueError, "expected one file"):
            t.profile(self.save(HEAD, names=("a", "b")))


class Fetch(Base):
    def test_saves(self):
        body = make_zip(HEAD)
        r = t.fetch("20261222", self.dir, opener=lambda u: io.BytesIO(body))
        self.assertEqual(r["bytes"], len(body))
        self.assertEqual([p.name for p in self.dir.iterdir()], ["20261222.zip"])

    def test_deadline_leaves_nothing(self):
        ticks = iter([0, 100])
        with self.assertRaises(TimeoutError):
            t.fetch("20261222", self.dir, opener=lambda u: io.BytesIO(b"x"), clock=lambda: next(ticks))
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_html_error_page_rejected(self):
        with self.assertRaisesRegex(ValueError, "not a zip"):
            t.fetch("20261222", self.dir, opener=lambda u: io.BytesIO(b"<html>"))
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_bad_day(self):
        for d in ("../../x", "20261340"):
            with self.assertRaises(ValueError):
                t.fetch(d, self.dir, opener=lambda u: self.fail("contacted server"))


class Grid(unittest.TestCase):
    def test_known_position(self):
        lat, lon = g.latlon("IO91wm")
        self.assertAlmostEqual(lat, 51.52, 2)
        self.assertAlmostEqual(lon, -0.125, 2)

    def test_distance(self):
        self.assertAlmostEqual(g.km("IO91wm", "IO81ti"), 157, delta=1)

    def test_flags(self):
        n = lambda c, gr: {"callsign": c, "grid": gr, "entity": "G"}
        r = list(g.check([n("G1AA-1", "IO91wm"), n("G1BB", "FN42aa"), n("G1CC", "ZZ99")],
                         g.read_qrz("call=G1AA  grid=IO81ti")))
        self.assertEqual([x[2] for x in r], ["ASK OPERATOR", "OUTSIDE ENTITY", "BAD LOCATOR"])


if __name__ == "__main__":
    unittest.main()
