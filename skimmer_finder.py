"""Find active RBN skimmers near a grid square. Stdlib only, no AI.

update() is the only function that goes online. find() uses saved data only.
"""
import csv
import datetime as dt
import io
import json
import math
import re
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OVERRIDES = HERE / "skimmer_grid_overrides.csv"

NODES_URL = "https://reversebeacon.net/cont_includes/status.php?t=skt"
DAY_URL = "https://data.reversebeacon.net/rbn_history/{}.zip"

LIMIT_KM = {"local": 100, "regional": 400}
MAX_SPOTTERS = 13        # longest spotter list vetted on NC7J
WINDOW_DAYS = 7
MIN_UPTIME = 0.25        # drop only persistently intermittent nodes
PEER_KM = 500
MIN_PEERS = 5            # sparse areas: use the nearest five instead
STALE_DAYS = 2
NODE_REFRESH_S = 20 * 3600
UPDATE_BUDGET_S = 55     # whole update, network and parsing
MAX_ZIP = 150_000_000
MAX_CSV = 2_000_000_000


class FinderError(Exception):
    """A problem to show the user as one line."""


# ---------- geography ----------

def latlon(grid):
    """Centre of a 4- or 6-character Maidenhead locator."""
    g = grid.strip().upper()
    if not re.fullmatch(r"[A-R]{2}\d\d([A-X]{2})?", g):
        raise ValueError(f"'{grid}' is not a valid grid square (use e.g. IO91 or IO91wm)")
    lon = (ord(g[0]) - 65) * 20 - 180 + int(g[2]) * 2
    lat = (ord(g[1]) - 65) * 10 - 90 + int(g[3])
    if len(g) == 4:
        return lat + 0.5, lon + 1.0
    return lat + (ord(g[5]) - 64.5) / 24, lon + (ord(g[4]) - 64.5) / 12


def km(a, b):
    p, l, q, m = map(math.radians, (*latlon(a), *latlon(b)))
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin((m - l) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def base_call(call):
    return re.sub(r"-\d+$", "", call)


def peers_of(call, grids, active):
    """Active nodes at other sites within PEER_KM, or the nearest few if sparse."""
    others = sorted((km(grids[call], grids[c]), c) for c in active
                    if c in grids and base_call(c) != base_call(call))
    others = [(d, c) for d, c in others if d > 0]
    near = [c for d, c in others if d <= PEER_KM]
    return near if len(near) >= MIN_PEERS else [c for _, c in others[:MIN_PEERS]]


# ---------- parsing ----------

NODE_RE = re.compile(
    r"(\S+)\s+(?:\d\S*m\s+)?([A-Ra-r]{2}\d\d(?:[A-Xa-x]{2})?)\s+\S+\s+"
    r"(?:NA|SA|EU|AF|AS|OC|AN)\s+\d+\s+\d+\s+(\d{10})\b.*?\b(\d{10})\b", re.S)


def parse_nodes(html):
    """Node feed -> {call: {grid, first_seen_days}}."""
    text = re.sub(r"<[^>]+>", " ", html)
    nodes = {m[1].upper(): {"grid": m[2].upper(), "first_seen_days": int(m[3]) // 86400}
             for m in NODE_RE.finditer(text)}
    if not nodes:
        raise FinderError("RBN node list was empty or has changed format")
    return nodes


def summarise(path, grids):
    """Stream one daily archive into per-spotter hours and sensitivity by band."""
    ids, key_band, bits, hours, spots = {}, [], {}, {}, {}
    with zipfile.ZipFile(path) as z:
        members = [m for m in z.infolist() if not m.is_dir()]
        if len(members) != 1 or members[0].file_size > MAX_CSV:
            raise FinderError(f"{Path(path).name}: unexpected archive contents")
        with z.open(members[0]) as raw:
            rows = csv.reader(io.TextIOWrapper(raw, "utf-8", errors="replace", newline=""))
            header = [h.strip().lower() for h in next(rows, [])]
            try:
                ic, ib, ix, idt = (header.index(c) for c in ("callsign", "band", "dx", "date"))
            except ValueError:
                raise FinderError(f"{Path(path).name}: columns have changed: {header}") from None
            width = len(header)
            for r in rows:
                if len(r) != width:
                    continue            # trailing "(n rows)" line or damaged row
                hh = r[idt][11:13]
                if not hh.isdigit() or int(hh) > 23:
                    continue
                call, band, hour = r[ic].upper(), r[ib], int(hh)
                key = (r[ix], band, hour)
                n = ids.get(key)
                if n is None:
                    n = ids[key] = len(ids)
                    key_band.append(band)
                b = bits.get(call)
                if b is None:
                    b = bits[call] = bytearray()
                    hours[call], spots[call] = {}, 0
                i = n >> 3
                if i >= len(b):
                    b.extend(bytes(i + 1 - len(b) + 1024))
                b[i] |= 1 << (n & 7)
                hours[call][band] = hours[call].get(band, 0) | 1 << hour
                spots[call] += 1
    if not spots:
        raise FinderError(f"{Path(path).name}: no usable spots")

    heard = {c: int.from_bytes(b, "little") for c, b in bits.items()}
    band_bytes = {b: bytearray(len(key_band) // 8 + 1) for b in set(key_band)}
    for n, band in enumerate(key_band):
        band_bytes[band][n >> 3] |= 1 << (n & 7)
    band_mask = {b: int.from_bytes(v, "little") for b, v in band_bytes.items()}

    out = {}
    for call in heard:
        sens = {}
        if call in grids:
            pool = 0
            for p in peers_of(call, grids, heard):
                pool |= heard[p]
            for band in hours[call]:
                on_band = pool & band_mask[band]
                sens[band] = [(on_band & heard[call]).bit_count(), on_band.bit_count()]
        out[call] = {"spots": spots[call], "hours": hours[call], "sens": sens}
    return out


# ---------- saved data ----------

def _write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf-8")
    tmp.replace(path)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_grids(data=DATA, overrides=OVERRIDES):
    """Return ({call: grid}, {call: first_seen_days}); override grids win."""
    path = data / "nodes.json"
    nodes = _read_json(path)["nodes"] if path.exists() else {}
    grids = {c: n["grid"] for c, n in nodes.items()}
    if overrides.exists():
        with open(overrides, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                latlon(r["grid"])
                grids[r["callsign"].upper()] = r["grid"].upper()
    return grids, {c: n["first_seen_days"] for c, n in nodes.items()}


def load_days(data=DATA, newest=None):
    """Summaries inside the window ending at the newest saved day."""
    files = sorted(data.glob("day_????????.json"))
    if not files:
        return {}
    last = dt.datetime.strptime(files[-1].stem[4:], "%Y%m%d").date()
    first = last - dt.timedelta(days=WINDOW_DAYS - 1)
    return {f.stem[4:]: _read_json(f) for f in files if f.stem[4:] >= f"{first:%Y%m%d}"}


# ---------- online update ----------

def _open(url, timeout):
    from urllib.request import Request, urlopen
    return urlopen(Request(url, headers={"User-Agent": "spot-filter/1.0"}), timeout=timeout)


def _download(url, dest, stop_at, opener, clock):
    size = 0
    with opener(url, 15) as r, open(dest, "wb") as f:
        while chunk := r.read(65536):
            size += len(chunk)
            if size > MAX_ZIP:
                raise FinderError("daily file is larger than expected")
            if clock() > stop_at:
                raise TimeoutError("time limit reached")
            f.write(chunk)
    if not zipfile.is_zipfile(dest):
        raise FinderError("RBN did not return a zip file")
    return size


def update(data=DATA, overrides=OVERRIDES, now=None, opener=_open, clock=time.monotonic, log=print):
    """Refresh node list (at most daily) and fetch missing days. Safe to re-run."""
    now = now or dt.datetime.now(dt.timezone.utc)
    stop_at = clock() + UPDATE_BUDGET_S
    data.mkdir(parents=True, exist_ok=True)
    path = data / "nodes.json"
    saved = _read_json(path) if path.exists() else {"fetched": 0, "nodes": {}}
    if now.timestamp() - saved["fetched"] >= NODE_REFRESH_S:
        try:
            with opener(NODES_URL, 15) as r:
                fresh = parse_nodes(r.read(5_000_000).decode("utf-8", "replace"))
            saved = {"fetched": now.timestamp(), "nodes": {**saved["nodes"], **fresh}}
            _write_json(path, saved)
            log(f"Node list: {len(fresh)} current, {len(saved['nodes'])} known")
        except (OSError, FinderError) as e:
            if not saved["nodes"]:
                raise FinderError(f"could not get the RBN node list: {e}") from e
            log(f"Node list not refreshed ({e}); using the saved copy")
    grids, _ = load_grids(data, overrides)

    wanted = [f"{now.date() - dt.timedelta(days=n):%Y%m%d}" for n in range(1, WINDOW_DAYS + 1)]
    todo = [d for d in wanted if not (data / f"day_{d}.json").exists()]
    if not todo:
        log("Daily files: already up to date")
    zip_path = data / "download.part"
    for n, day in enumerate(todo):
        if clock() > stop_at - 10:
            log(f"Time limit: {len(todo) - n} day(s) left; run --update again")
            break
        try:
            size = _download(DAY_URL.format(day), zip_path, stop_at, opener, clock)
            summary = summarise(zip_path, grids)
            _write_json(data / f"day_{day}.json", summary)
            log(f"{day}: {size / 1e6:.1f} MB, {len(summary)} skimmers")
        except (OSError, FinderError, zipfile.BadZipFile) as e:
            log(f"{day}: skipped ({e})")
        finally:
            zip_path.unlink(missing_ok=True)
    for f in data.glob("day_????????.json"):
        if f.stem[4:] < wanted[-1] and len(list(data.glob("day_*.json"))) > WINDOW_DAYS:
            f.unlink()


# ---------- selection ----------

def _union(masks):
    m = 0
    for x in masks:
        m |= x
    return m


def uptime(call, days, grids):
    """(hours up, hours expected). Expected = 2+ peers spotting on this node's bands."""
    covered = {b for d in days.values() for b in d.get(call, {}).get("hours", {})}
    active = {c for d in days.values() for c in d}
    peers = peers_of(call, grids, active)
    up = expected = 0
    for day in sorted(days):
        rec = days[day]
        mine = _union(rec.get(call, {}).get("hours", {}).values())
        seen = [_union(m for b, m in rec[p]["hours"].items() if b in covered)
                for p in peers if p in rec]
        for h in range(24):
            if sum(m >> h & 1 for m in seen) >= 2:
                expected += 1
                up += mine >> h & 1
    return up, expected


def find(grid, tier, bands, data=DATA, overrides=OVERRIDES, today=None):
    """Return (chosen, nearest, info). Raises FinderError if there is no data."""
    latlon(grid)
    days = load_days(data)
    if not days or not (data / "nodes.json").exists():
        raise FinderError("no skimmer data yet; run: spot_filter.py --update")
    grids, first_seen = load_grids(data, overrides)
    latest = max(days)
    want = {f"{b}m" for b in bands}
    today = today or dt.datetime.now(dt.timezone.utc).date()
    latest_date = dt.datetime.strptime(latest, "%Y%m%d").date()

    located = sorted((km(grid, grids[c]), c) for c in days[latest] if c in grids)
    good = []
    for dist, call in located:
        if good and dist > LIMIT_KM["regional"]:
            break
        if not any(want & set(d.get(call, {}).get("hours", {})) for d in days.values()):
            continue
        # A node that joined RBN mid-window is scored from its first appearance.
        scope = days
        joined = f"{today - dt.timedelta(days=first_seen.get(call, 9999)):%Y%m%d}"
        if joined > min(days):
            begin = min(d for d in days if call in days[d])
            scope = {d: v for d, v in days.items() if d >= begin}
        up, expected = uptime(call, scope, grids)
        ratio = up / expected if expected else None
        if ratio is not None and ratio < MIN_UPTIME:
            continue
        hit = total = 0
        for d in days.values():
            for band, (a, b) in d.get(call, {}).get("sens", {}).items():
                if band in want:
                    hit, total = hit + a, total + b
        good.append({"call": call, "km": dist, "uptime": ratio,
                     "sensitivity": hit / total if total else None,
                     "new": scope is not days})
    chosen = [g for g in good if g["km"] <= LIMIT_KM[tier]][:MAX_SPOTTERS]
    info = {"latest": latest, "days": len(days), "age": (today - latest_date).days,
            "limit_km": LIMIT_KM[tier]}
    return chosen, good[0] if good else None, info


def table(chosen, info):
    """Human-readable list, most sensitive first."""
    pct = lambda v: "  -" if v is None else f"{v:4.0%}"
    lines = [f"Skimmers within {info['limit_km']} km, {info['days']} day(s) to {info['latest']}, most sensitive first",
             f"{'Call':<10}{'km':>5}{'Uptime':>8}{'Hears':>7}"]
    for g in sorted(chosen, key=lambda g: -(g["sensitivity"] or 0)):
        lines.append(f"{g['call']:<10}{g['km']:>5.0f}{pct(g['uptime']):>8}{pct(g['sensitivity']):>7}"
                     + ("  new" if g["new"] else ""))
    return "\n".join(lines)
