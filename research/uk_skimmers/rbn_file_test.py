"""Fetch one RBN daily archive, or profile one already on disk. Stdlib only.

  python -I rbn_file_test.py fetch 20261222 DEST_DIR   (live: contacts RBN once)
  python -I rbn_file_test.py profile DEST_DIR/20261222.zip   (offline)
"""
import csv, datetime, io, json, re, sys, time, zipfile
from pathlib import Path

URL = "https://data.reversebeacon.net/rbn_history/{}.zip"
DEADLINE_S = 55
MAX_ZIP = 150_000_000
MAX_CSV = 2_000_000_000
REQUIRED = ("callsign", "band", "dx", "db", "date")


def fetch(day, dest, opener=None, clock=time.monotonic):
    """Download one dated file; stop at DEADLINE_S; never leave a partial file."""
    if not re.fullmatch(r"\d{8}", day):
        raise ValueError("day must be YYYYMMDD")
    datetime.datetime.strptime(day, "%Y%m%d")
    if opener is None:
        from urllib.request import Request, urlopen
        opener = lambda u: urlopen(Request(u, headers={"User-Agent": "rbn-file-test/1.0"}), timeout=15)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out, part = dest / f"{day}.zip", dest / f"{day}.zip.part"
    if out.exists():
        raise FileExistsError(out)
    start, size = clock(), 0
    try:
        with opener(URL.format(day)) as r, open(part, "wb") as f:
            while chunk := r.read(65536):
                size += len(chunk)
                if size > MAX_ZIP:
                    raise RuntimeError("file larger than expected limit")
                if clock() - start > DEADLINE_S:
                    raise TimeoutError(f"stopped at {DEADLINE_S} s after {size} bytes")
                f.write(chunk)
        if not zipfile.is_zipfile(part):
            raise ValueError("response is not a zip file")
        part.rename(out)
    finally:
        part.unlink(missing_ok=True)
    return {"file": str(out), "bytes": size, "seconds": round(clock() - start, 2)}


def peak_memory_mb():
    """Peak working set of this process (Windows), else None."""
    try:
        import ctypes
        from ctypes import wintypes as w

        class PMC(ctypes.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "pf", "ppf")]
        p = PMC()
        p.cb = ctypes.sizeof(p)
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = w.HANDLE
        k.K32GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
        ok = k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
        return round(p.peak / 1e6, 1) if ok else None
    except (ImportError, AttributeError, OSError):
        return None


def profile(path):
    """Stream one archive, building the summaries the scoring method needs."""
    t0 = time.perf_counter()
    active, bands, spotter_id, heard = {}, {}, {}, {}
    rows = bad = disorder = 0
    days, trailer, prev = set(), None, ""
    with zipfile.ZipFile(path) as z:
        members = [m for m in z.infolist() if not m.is_dir()]
        if len(members) != 1:
            raise ValueError(f"expected one file in archive, found {len(members)}")
        if members[0].file_size > MAX_CSV:
            raise ValueError("uncompressed size exceeds limit")
        with z.open(members[0]) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, "utf-8", errors="replace", newline=""))
            header = [h.strip().lower() for h in next(reader, [])]
            missing = [c for c in REQUIRED if c not in header]
            if missing:
                raise ValueError(f"missing columns {missing}; header is {header}")
            ic, ib, ix, idb, idt = (header.index(c) for c in REQUIRED)
            for r in reader:
                if not r:
                    continue
                if r[0].startswith("("):
                    trailer = ",".join(r)
                    continue
                try:
                    if len(r) != len(header):
                        raise ValueError
                    when, call, band = r[idt], r[ic], r[ib]
                    hour = int(when[11:13])
                    float(r[idb])
                    if not call or not 0 <= hour <= 23:
                        raise ValueError
                except (ValueError, IndexError):
                    bad += 1
                    continue
                rows += 1
                disorder += when < prev
                prev = when
                days.add(when[:10])
                bands[band] = bands.get(band, 0) + 1
                k = (call, band, hour)
                active[k] = active.get(k, 0) + 1
                bit = 1 << spotter_id.setdefault(call, len(spotter_id))
                h = (r[ix], band, hour)
                heard[h] = heard.get(h, 0) | bit
    return {
        "file": Path(path).name, "zip_mb": round(Path(path).stat().st_size / 1e6, 1),
        "csv_mb": round(members[0].file_size / 1e6, 1), "header": header,
        "grid_column": any("grid" in h or "loc" in h for h in header),
        "rows": rows, "bad_rows": bad, "trailer": trailer, "days": sorted(days),
        "out_of_order": disorder, "spotters": len(spotter_id),
        "suffixed_spotters": sum("-" in c for c in spotter_id),
        "spotter_band_hours": len(active), "distinct_dx_band_hours": len(heard),
        "bands": dict(sorted(bands.items(), key=lambda b: -b[1])),
        "seconds": round(time.perf_counter() - t0, 2), "peak_memory_mb": peak_memory_mb(),
        "spotter_names": sorted(spotter_id),
    }


def main(argv):
    if len(argv) == 3 and argv[0] == "fetch":
        print(json.dumps(fetch(argv[1], argv[2]), indent=1))
    elif len(argv) == 2 and argv[0] == "profile":
        print(json.dumps(profile(argv[1]), indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
