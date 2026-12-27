"""Offline: python -m unittest manuals/test_fetch_manuals.py"""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fetch_manuals as m


class Fetch(unittest.TestCase):
    def run_fetch(self, body=None, host=None):
        def opener(req, timeout):
            r = io.BytesIO(body or (b"%PDF-1.7" if req.full_url.endswith(".pdf") else b"<!doctype html><html>ok"))
            r.geturl = lambda: host or req.full_url
            return r
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        return m.fetch(self.dir, opener, log=lambda s: None)

    def test_saves_all(self):
        self.assertEqual(self.run_fetch(), [])
        self.assertTrue(all((self.dir / n).exists() for n in m.MANUALS))

    def test_rejects_hijacked_site_and_wrong_type(self):
        for kw in ({"host": "https://example.com/x"}, {"body": b"oops"}):
            self.assertEqual(self.run_fetch(**kw), list(m.MANUALS))
            self.assertEqual(list(self.dir.iterdir()), [])

    def test_sources_are_https_on_known_hosts(self):
        for u in m.MANUALS.values():
            self.assertTrue(u.startswith("https://") and m.urlparse(u).hostname in m.HOSTS)


if __name__ == "__main__":
    unittest.main()
