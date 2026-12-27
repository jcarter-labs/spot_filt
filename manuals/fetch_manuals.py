"""Download the cluster manuals listed below into this folder: python manuals/fetch_manuals.py

The copies are other people's copyright, so Git ignores them. Re-run to refresh.
A failed or suspicious download leaves the existing copy alone.
"""
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
AR, WIKI = "https://arcluster.org/user-guide/", "https://wiki.dxspider.net/wiki/"
MANUALS = {
    "ar6/user-guide.html": AR,
    "ar6/commands.html": AR + "commands.html",
    "ar6/sample-filters.html": AR + "sample-filters.html",
    "ar6/filter-commands.pdf": "https://www.k3lr.com/w9zrx/AR-Cluster%20Filter%20Commands.pdf",
    "cc/cc-user-manual.pdf": "https://www.g4ifb.com/CC_User_Manual.pdf",
    "dxspider/user-manual.html": WIKI + "DXSpider_User_Manual",
    "dxspider/filtering-manual.html": WIKI + "DXSpider_Filtering_Manual",
    "dxspider/accept-filters.html": WIKI + "Accept_filters",
    "dxspider/reject-filters.html": WIKI + "Reject_filters",
    "dxspider/command-reference.html": WIKI + "DXSpider_User_Command_Reference",
    "dxspider/rbn.html": WIKI + "RBN.mojo",
}
HOSTS = {"arcluster.org", "www.k3lr.com", "www.g4ifb.com", "wiki.dxspider.net", "wiki.dxcluster.org"}
BUDGET_S = 55
MAX_BYTES = 30_000_000


def fetch(dest=HERE, opener=urlopen, clock=time.monotonic, log=print):
    """Return the names that failed."""
    stop_at, failed = clock() + BUDGET_S, []
    for name, url in MANUALS.items():
        try:
            if clock() > stop_at - 10:
                raise OSError("time limit reached; run again")
            with opener(Request(url, headers={"User-Agent": "spot-filter/1.0"}), timeout=10) as r:
                host, body = urlparse(r.geturl()).hostname, r.read(MAX_BYTES)
            if host not in HOSTS:
                raise OSError(f"redirected to {host}")
            start = body[:2000].lstrip().lower()
            if not (body.startswith(b"%PDF-") if name.endswith(".pdf") else b"<html" in start):
                raise OSError("not the expected file type")
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            log(f"{name}: {len(body) / 1000:,.0f} kB")
        except OSError as e:
            failed.append(name)
            log(f"{name}: FAILED ({e})")
    return failed


if __name__ == "__main__":
    raise SystemExit(bool(fetch()))
