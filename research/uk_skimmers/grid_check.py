"""Check self-declared node grids. Offline, stdlib only.

  python grid_check.py NODES.csv [QRZ_OUTPUT.txt]

Always: locator format, and a coarse box per DXCC entity (catches gross errors only).
With saved QRZ results (call=X grid=Y lines): distance between node grid and QRZ grid.
A mismatch is a question, not proof: the licence address need not be the receiver site.
"""
import csv, math, re, sys

BOX = {"G": (49.8, 55.9, -6.5, 1.8), "GM": (54.6, 60.9, -8.7, -0.7),  # lat, lat, lon, lon
       "GI": (54.0, 55.4, -8.2, -5.4), "EI": (51.4, 55.5, -10.7, -5.9)}
FLAG_KM = 25


def latlon(grid):
    """Centre of a 4- or 6-character Maidenhead locator."""
    g = grid.strip().upper()
    if not re.fullmatch(r"[A-R]{2}\d\d([A-X]{2})?", g):
        raise ValueError(f"bad locator {grid!r}")
    lon = (ord(g[0]) - 65) * 20 - 180 + int(g[2]) * 2
    lat = (ord(g[1]) - 65) * 10 - 90 + int(g[3])
    if len(g) == 4:
        return lat + .5, lon + 1.0
    return lat + (ord(g[5]) - 64.5) / 24, lon + (ord(g[4]) - 64.5) / 12


def km(a, b):
    p, l, q, m = map(math.radians, (*latlon(a), *latlon(b)))
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin((m - l) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def in_entity(grid, entity):
    lat, lon = latlon(grid)
    a, b, c, d = BOX[entity]
    return a <= lat <= b and c <= lon <= d


def read_qrz(text):
    """Map call -> grid from call=X grid=Y lines."""
    out = {}
    for line in text.splitlines():
        c, g = re.search(r"\bcall=(\S+)", line), re.search(r"\bgrid=(\S+)", line)
        if c and g:
            out[c[1].upper()] = g[1]
    return out


def check(nodes, qrz):
    for n in nodes:
        call, grid = n["callsign"], n["grid"]
        try:
            status = "ok" if in_entity(grid, n["entity"]) else "OUTSIDE ENTITY"
        except ValueError:
            yield call, grid, "BAD LOCATOR", None
            continue
        other = qrz.get(re.sub(r"-\d+$", "", call).upper())
        dist = None
        if other:
            try:
                dist = round(km(grid, other))
                if dist > FLAG_KM:
                    status = "ASK OPERATOR"
            except ValueError:
                status = "BAD QRZ GRID"
        yield call, grid, status, dist


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8", newline="") as f:
        nodes = list(csv.DictReader(f))
    qrz = read_qrz(open(sys.argv[2], encoding="utf-8-sig").read()) if len(sys.argv) == 3 else {}
    for call, grid, status, dist in check(nodes, qrz):
        print(f"{call:10}{grid:8}{status:16}{'' if dist is None else f'{dist} km from QRZ grid'}")
