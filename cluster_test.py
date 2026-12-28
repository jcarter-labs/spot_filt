"""Run the same skimmer filter on several AR-Cluster 6 servers at once and compare them.

Connects to live servers under your callsign, so start it yourself:
    python cluster_test.py --call N6YU
Raw logs go to data/cluster_test/. It never sends a password.
"""
import argparse
import datetime as dt
import re
import socket
import statistics
import sys
import threading
import time
from pathlib import Path

import skimmer_finder as finder
import spot_filter

SERVERS = {
    "NC7J": ("dxc.nc7j.com", 7373),
    "G3FCA-8": ("arc6.ddns.net", 7373),
    "EA1DX": ("ea1dx.lynxdxg.com", 7373),
    "DL2ND-8": ("194.36.145.88", 7373),
}
REFERENCE = "NC7J"
BANDS = [160, 80, 40, 20, 15, 10]
EDGES = {160: (1800, 2000), 80: (3500, 4000), 40: (7000, 7300), 20: (14000, 14350),
         15: (21000, 21450), 10: (28000, 29700)}
SPOT = re.compile(r"^DX de ([A-Z0-9/-]+?)(-#)?:\s*(\d+\.\d+)\s+(\S+)\s+(.*)$")
LOGS = Path(__file__).parent / "data" / "cluster_test"


def parse_spot(line):
    """(skimmer, band, station, is a CW skimmer spot) or None"""
    m = SPOT.match(line.strip())
    if not m:
        return None
    call, mark, freq, dx, rest = m.groups()
    band = next((b for b, (lo, hi) in EDGES.items() if lo <= float(freq) <= hi), None)
    return call, band, dx, bool(mark) and rest.startswith("CW")


class Session(threading.Thread):
    def __init__(self, name, address, call, filter_line, stop, restore=None, pause=5.0):
        super().__init__(daemon=True)
        self.server, self.address, self.call = name, address, call
        self.filter_line, self.restore = filter_line, restore
        self.stop_event, self.pause = stop, pause
        self.settled = threading.Event()   # filter accepted, or this server has failed
        self.sock = self.log = None
        self.raw, self.text = b"", ""
        self.spots = []                    # (seconds, line)
        self.started = self.ended = None   # period with our filter in force
        self.completed = False             # stayed connected until the test ended
        self.restored = True
        self.error = None

    def send(self, text):
        self.log.write(f"\n>>> {text}\n")
        self.sock.sendall(text.encode("ascii") + b"\r\n")

    def read(self):
        """Read whatever arrives within a short time; refuse all telnet options."""
        try:
            data = self.sock.recv(65536)
        except socket.timeout:
            return
        if not data:
            raise ConnectionError("server closed the connection")
        data = self.raw + data
        self.raw = b""
        cut = data.rfind(b"\xff", max(0, len(data) - 2))
        if cut >= 0:                       # option split between two reads
            data, self.raw = data[:cut], data[cut:]
        for verb, option in re.findall(rb"\xff([\xfb\xfd])(.)", data, re.S):
            self.sock.sendall(b"\xff" + (b"\xfe" if verb == b"\xfb" else b"\xfc") + option)
        text = re.sub(rb"\xff[\xfb-\xfe].", b"", data, flags=re.S).decode("latin-1").replace("\r", "")
        self.log.write(text)
        self.text += text
        *lines, _ = self.text[self.line_start:].split("\n")
        for line in lines:
            self.line_start += len(line) + 1
            if line.startswith("DX de "):
                self.spots.append((time.monotonic(), line))

    line_start = 0

    def wait_for(self, pattern, seconds):
        """True once pattern shows up in text received from now on"""
        start, end = len(self.text), time.monotonic() + seconds
        while time.monotonic() < end:
            self.read()
            if re.search(pattern, self.text[start:], re.I):
                return True
        return False

    def ask(self, command, pattern="(?!)"):
        self.send(command)
        return self.wait_for(pattern, self.pause)

    def run(self):
        try:
            with open(LOGS / f"{self.server}_{dt.datetime.now(dt.timezone.utc):%Y%m%d_%H%M%SZ}.log",
                      "w", encoding="utf-8") as self.log, \
                    socket.create_connection(self.address, timeout=15) as self.sock:
                self.sock.settimeout(0.5)
                self.session()
        except OSError as e:
            self.error = self.error or str(e)
        finally:
            self.settled.set()

    def session(self):
        if not self.wait_for(r"(login|call(sign)?)\W*$", 3 * self.pause):
            self.error = "no login prompt"
            return
        self.send(self.call)
        self.wait_for(r"password\W*$|>\s*$", 2 * self.pause)
        if re.search(r"password\W*$", self.text, re.I):
            self.error = "asks for a password; stopped"
            return
        self.ask("show/dx/options")
        self.restored = self.restore is None
        try:
            self.send(self.filter_line)
            if not self.wait_for("DX filter set to", 3 * self.pause):
                self.error = "filter not confirmed; see the log"
                return
            self.started = time.monotonic()
            self.settled.set()
            while not self.stop_event.is_set():
                self.read()
            self.ended, self.completed = time.monotonic(), True
            self.ask("show/dx/options")
            self.ask("show/skimmer")
        finally:
            if self.restore:
                self.restored = self.ask(self.restore, "DX filter set to")
            self.send("bye")


def analyze(sessions, skimmers, bands):
    """Compare servers over the time when the filter was in force on every server that stayed connected."""
    good = [s for s in sessions if s.completed]
    if not good:
        return "No server ran the filter to the end.", []
    start, end = max(s.started for s in good), min(s.ended for s in good)
    minutes = max(end - start, 0) / 60
    seen = {}
    rows = []
    for s in good:
        first, heard, broke, count = {}, set(), 0, 0
        for when, line in s.spots:
            spot = parse_spot(line)
            if not spot or not start <= when <= end:
                continue
            count += 1
            call, band, dx, cw = spot
            if cw and call in skimmers and band in bands:
                heard.add(call)
                first.setdefault((dx, band), when)
            else:
                broke += 1
        seen[s.server] = first
        rows.append([s.server, count, count / minutes if minutes else 0, len(first), len(heard), broke])
    ref = seen.get(REFERENCE)
    for row in rows:
        shared = seen[row[0]].keys() & ref.keys() if ref is not None else ()
        row.append(len(shared) if ref is not None else None)
        row.append(statistics.median(seen[row[0]][k] - ref[k] for k in shared) if shared else None)
    return f"Common period: {minutes:.1f} min", rows


def report(sessions, skimmers, bands):
    title, rows = analyze(sessions, skimmers, bands)
    out = [title]
    if rows:
        out.append(f"{'Server':<9}{'Spots':>6}{'/min':>7}{'Stations':>10}{'Also on ' + REFERENCE:>14}"
                   f"{'Skimmers':>10}{'Broke filter':>14}{'Median delay':>14}")
    for name, count, rate, stations, heard, broke, shared, delay in rows:
        out.append(f"{name:<9}{count:>6}{rate:>7.1f}{stations:>10}{'-' if shared is None else shared:>14}"
                   f"{f'{heard}/{len(skimmers)}':>10}{broke:>14}{'-' if delay is None else f'{delay:+.1f} s':>14}")
    out += [f"{s.server}: {s.error}" for s in sessions if s.error]
    out += [f"{s.server}: OLD FILTER NOT CONFIRMED. Log in and paste:\n{s.restore}"
            for s in sessions if not s.restored]
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description="Compare AR-Cluster 6 servers with one skimmer filter. Goes online.")
    p.add_argument("--call", required=True, help="your callsign, used to log in")
    p.add_argument("--grid", default="IO91wm", help="grid square for the skimmer list (default: IO91wm)")
    p.add_argument("--minutes", type=float, default=10, help="length of the comparison (default: 10)")
    args = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9/-]{3,12}", args.call):
        p.error("--call must be a callsign")
    try:
        skimmers = spot_filter.spotters_near(args.grid, "regional", BANDS)
    except (finder.FinderError, ValueError) as e:
        sys.exit(f"Error: {e}")
    line = spot_filter.render_ar6(spot_filter.FilterSpec(bands=BANDS, spotters=skimmers))
    # The filter N6YU normally keeps on the reference server
    old = spot_filter.render_ar6(spot_filter.FilterSpec(
        bands=[40, 20, 15, 10], spotters=spot_filter.SPOTTER_TIERS["regional"]))
    LOGS.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    sessions = [Session(n, a, args.call.upper(), line, stop, old if n == REFERENCE else None)
                for n, a in SERVERS.items()]
    for s in sessions:
        s.start()
    try:
        while not all(s.settled.is_set() for s in sessions):
            time.sleep(0.2)
        for s in sessions:
            print(f"{s.server}: {s.error or 'filter accepted'}")
        end = time.monotonic() + args.minutes * 60
        if any(s.started is not None for s in sessions):
            print(f"Collecting for {args.minutes:g} min. Ctrl+C stops early and still logs off.")
        while time.monotonic() < end and any(s.is_alive() for s in sessions):
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("Stopping early.")
    stop.set()
    for s in sessions:
        s.join(60)
    print(report(sessions, [c.removesuffix("-#") for c in skimmers], BANDS))
    print(f"Logs: {LOGS}")


if __name__ == "__main__":
    main()
