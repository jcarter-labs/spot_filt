"""Offline tests for the packaged QRZ script: python -m unittest skills/test_qrz_lookup.py"""
import contextlib
import io
import unittest
import zipfile
from pathlib import Path
from types import ModuleType
from unittest import mock

SKILL = Path(__file__).with_name("qrz-lookup.skill")
with zipfile.ZipFile(SKILL) as z:
    TEXT = {n: z.read(n).decode() for n in z.namelist()}
q = ModuleType("qrz_lookup")
exec(TEXT["qrz-lookup/scripts/qrz_lookup.py"], q.__dict__)


def reply(xml):
    return io.BytesIO(f'<QRZDatabase xmlns="http://xmldata.qrz.com">{xml}</QRZDatabase>'.encode())


class QrzLookup(unittest.TestCase):
    def run_main(self, replies, tty=True):
        self.sent = []

        def opener(req, timeout):
            self.sent.append((req.full_url, req.data.decode()))
            return reply(replies.pop(0))
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.argv", ["x", "g1aa"]), mock.patch("sys.stdin") as stdin, \
                mock.patch("builtins.input", return_value="N0CALL"), \
                mock.patch("getpass.getpass", return_value="hunter2"), \
                mock.patch("urllib.request.urlopen", opener), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            stdin.isatty.return_value = tty
            code = q.main()
        return code, out.getvalue(), err.getvalue()

    def test_lookup_keeps_password_out_of_url_and_output(self):
        code, out, err = self.run_main(["<Session><Key>K1</Key></Session>",
                                        "<Callsign><call>G1AA</call><grid>IO91wm</grid></Callsign>"])
        self.assertEqual((code, out), (0, "call=G1AA  grid=IO91wm\n"))
        self.assertEqual([u for u, _ in self.sent], [q.BASE_URL] * 2)
        self.assertIn("username=N0CALL&password=hunter2", self.sent[0][1])
        self.assertNotIn("hunter2", out + err + self.sent[1][1])

    def test_bad_login_stops_without_showing_password(self):
        code, _, err = self.run_main(["<Session><Error>Username/password incorrect</Error></Session>"])
        self.assertEqual((code, len(self.sent)), (1, 1))
        self.assertNotIn("hunter2", err)

    def test_refuses_without_a_terminal(self):
        self.assertEqual(self.run_main([], tty=False)[0], 2)
        self.assertEqual(self.sent, [])

    def test_no_built_in_user(self):
        self.assertNotIn("n6yu", "".join(TEXT.values()).lower())


if __name__ == "__main__":
    unittest.main()
