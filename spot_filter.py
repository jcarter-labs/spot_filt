import argparse
import getpass
import re
import sys
from dataclasses import dataclass

import skimmer_finder as finder

SPOTTER_TIERS = {
    "local": [
        "W6YX-#", "AK6RI-1-#", "N6TV-#",
    ],
    "regional": [
        "W6YX-#", "AK6RI-1-#", "N6TV-#",
        "K6FOD-#", "WA7LNW-#", "ND7K-#", "K7CO-#", "NG7M-#",
        "N7VVX-#", "N7TUG-#", "KD7EFG-#", "KW7MM-#", "KW7MM-2-#",
    ],
}

VALID_BANDS = {160, 80, 60, 40, 30, 20, 17, 15, 12, 10, 6}

VALID_CONTINENTS = {"AF", "AN", "AS", "EU", "NA", "OC", "SA"}

# Clusters treat each UK nation and island as its own country.
UK = ["G", "GM", "GW", "GI", "GD", "GJ", "GU"]


@dataclass
class FilterSpec:
    bands: list[int]
    spotters: list[str]
    mode: str = "CW"
    skimmer: bool = True
    skim_busted: bool = False
    state: list[str] | None = None
    cont: str | None = None
    call_prefix: list[str] | None = None
    country: list[str] | None = None


def render_ar6(spec: FilterSpec) -> str:
    parts = ["Skimmer", "NOT SkimBusted", f"Mode={spec.mode}"]

    if spec.state:
        if len(spec.state) == 1:
            parts.append(f"State={spec.state[0]}")
        else:
            parts.append(f"State=[{','.join(spec.state)}]")
    if spec.cont:
        parts.append(f"Cont={spec.cont}")
    if spec.call_prefix:
        if len(spec.call_prefix) == 1:
            parts.append(f"Call={spec.call_prefix[0]}*")
        else:
            parts.append(f"Call=[{','.join(p + '*' for p in spec.call_prefix)}]")

    if spec.country:
        one = len(spec.country) == 1
        parts.append(f"Cty={spec.country[0]}" if one else f"Cty=[{','.join(spec.country)}]")

    band_expr = " OR ".join(f"Band={b}" for b in spec.bands)
    parts.append(f"({band_expr})")

    spotter_list = ",".join(spec.spotters)
    parts.append(f"(Spotter=[{spotter_list}])")

    return "SET DX FILTER " + " AND ".join(parts)


def render_dxspider(spec: FilterSpec) -> str:
    """Syntax from the DXSpider wiki. RBN spots carry base callsigns only, and 'by' matches prefixes."""
    if spec.cont:
        raise ValueError("DXSpider cannot filter by continent; leave out --cont")
    calls = dict.fromkeys(finder.base_call(s.removesuffix("-#")) for s in spec.spotters)
    rule = f"on {','.join(f'{b}m' for b in spec.bands)} and by {','.join(calls)}"
    if spec.state:
        rule += f" and call_state {','.join(spec.state)}"
    if spec.call_prefix:
        rule += f" and call {','.join(spec.call_prefix)}"
    if spec.country:
        rule += f" and call_dxcc {','.join(spec.country)}"
    return "\n".join(["clear/rbn all", f"accept/rbn 1 {rule}", f"set/skimmer {spec.mode.lower()}", "show/filter"])


RENDERERS = {
    "ar6": render_ar6,
    "dxspider": render_dxspider,
}


def parse_bands(band_str: str) -> list[int]:
    bands = []
    for b in band_str.split(","):
        val = int(b.strip())
        if val not in VALID_BANDS:
            print(f"Error: {val} is not a valid band.", file=sys.stderr)
            sys.exit(1)
        bands.append(val)
    return bands


def parse_countries(text: str) -> list[str]:
    """Cluster country prefixes, with UK expanded and repeats dropped."""
    out = []
    for c in (c.strip().upper() for c in text.split(",")):
        if not re.fullmatch(r"(?=.*[A-Z])[A-Z0-9]{1,4}(/[A-Z])?", c):
            raise ValueError(f"'{c}' is not a country prefix; use callsign prefixes such as DL, EA or GM, or UK")
        out += UK if c == "UK" else [c]
    return list(dict.fromkeys(out))


def spotters_near(grid: str, tier: str, bands: list[int]) -> list[str]:
    """Active skimmers near a grid. Table and warnings go to stderr so stdout stays pasteable."""
    chosen, nearest, info = finder.find(grid, tier, bands)
    if info["age"] > finder.STALE_DAYS:
        print(f"Warning: skimmer data is {info['age']} days old; run --update.", file=sys.stderr)
    if not chosen:
        msg = f"no active skimmers within {info['limit_km']} km of {grid} on those bands"
        if nearest:
            msg += f"; nearest is {nearest['call']} at {nearest['km']:.0f} km"
            if tier == "local" and nearest["km"] <= finder.LIMIT_KM["regional"]:
                msg += ". Try --spotters regional"
        raise finder.FinderError(msg)
    print(finder.table(chosen, info) + "\n", file=sys.stderr)
    return [f"{g['call']}-#" for g in chosen]


def offer_update():
    """Ask before going online if saved data is missing or old. stderr only: stdout may be the clipboard."""
    age = finder.data_age()
    if (age is not None and age <= finder.STALE_DAYS) or not sys.stdin.isatty():
        return
    why = "There is no skimmer data yet." if age is None else f"Skimmer data is {age} days old."
    print(f"{why} Download it now? This can take up to a minute. [y/N] ", end="", file=sys.stderr, flush=True)
    try:
        yes = input().strip().lower() in ("y", "yes")
    except EOFError:
        yes = False
    if yes:
        finder.update(log=lambda m: print(m, file=sys.stderr))


def status(args) -> str:
    """Every option with its value on this command line and what it accepts."""
    rows = [
        ("Option", "Value now", "Accepts"),
        ("--bands", args.bands, ",".join(map(str, sorted(VALID_BANDS, reverse=True)))),
        ("--spotters", args.spotters, ", ".join(SPOTTER_TIERS)),
        ("--grid", args.grid or "not set (California lists)", "4 or 6 characters, e.g. IO91 or IO91wm"),
        ("--state", args.state or "not set", "US states, Canadian provinces, e.g. WV or BC,AB"),
        ("--cont", args.cont or "not set", ", ".join(sorted(VALID_CONTINENTS))),
        ("--call-prefix", args.call_prefix or "not set", "callsign starts, e.g. JA or G,M"),
        ("--country", args.country or "not set", "country prefixes, e.g. DL or GM,F; UK for all UK nations"),
        ("--cluster", args.cluster, ", ".join(RENDERERS)),
        ("--update", "action", "no value"),
        ("--qrz-grid-lookup", "action", "no value"),
        ("--status", "action", "no value"),
    ]
    w = [max(len(r[c]) for r in rows) + 2 for c in (0, 1)]
    lines = [f"{a:<{w[0]}}{b:<{w[1]}}{c}" for a, b, c in rows]
    return "\n".join(lines + ["", f"Saved data: {finder.data_status()}"])


def main():
    parser = argparse.ArgumentParser(
        description="Generate a DX cluster filter command string for N1MM paste.",
        epilog="Examples:\n"
               "  spot_filter.py\n"
               "  spot_filter.py --bands 40,20,15,10\n"
               "  spot_filter.py --bands 40,20,15,10 --spotters regional --cont AS\n"
               "  spot_filter.py --state WV\n"
               "  spot_filter.py --call-prefix MB\n"
               "  spot_filter.py --call-prefix G,M,F,PA,ON\n"
               "  spot_filter.py --bands 40,20,17,15,12,10 --spotters regional --call-prefix JA,BY\n"
               "  spot_filter.py --country UK\n"
               "  spot_filter.py --update\n"
               "  spot_filter.py --grid IO91wm --spotters regional",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--bands", default="40,20,15",
        help="Comma-separated band list in meters (default: 40,20,15)"
    )
    parser.add_argument(
        "--spotters", choices=SPOTTER_TIERS.keys(), default="local",
        help="Spotter tier. Default: local. Built-in California lists: <=50mi or <=1000mi. "
             "With --grid: active skimmers within 100 km or 400 km, best 13 at most"
    )
    parser.add_argument(
        "--grid",
        help="Your grid square (e.g. IO91wm): choose active skimmers near you, using saved data"
    )
    parser.add_argument(
        "--update", action="store_true",
        help="Download recent RBN data, then exit"
    )
    parser.add_argument(
        "--qrz-grid-lookup", action="store_true",
        help="Optional: for skimmers with no grid, look up the operator's grid on QRZ, then exit. "
             "Asks for your own QRZ login and never saves it"
    )
    parser.add_argument(
        "--cluster", choices=RENDERERS.keys(), default="ar6",
        help="Cluster type: ar6 or dxspider. Default: ar6"
    )
    parser.add_argument(
        "--status", action="store_true",
        help="List every option with its current and allowed values, and the saved data, then exit"
    )

    dx_group = parser.add_mutually_exclusive_group()
    dx_group.add_argument(
        "--state",
        help="Filter spotted stations by US state or Canadian province/territory, comma-separated (e.g. WV or BC,AB,ON)"
    )
    dx_group.add_argument(
        "--cont",
        help="Filter spotted stations by continent (AF, AN, AS, EU, NA, OC, SA)"
    )
    dx_group.add_argument(
        "--call-prefix",
        help="Filter by callsign prefix, comma-separated for multiple (e.g. G,M or G,M,F,PA,ON)"
    )
    dx_group.add_argument(
        "--country",
        help="Filter spotted stations by country prefix, comma-separated (e.g. DL or GM,F). UK means all UK nations"
    )

    args = parser.parse_args()

    if args.status:
        print(status(args))
        return

    if args.update or args.qrz_grid_lookup:
        try:
            if args.update:
                finder.update()
            if args.qrz_grid_lookup:
                finder.qrz_grids(input("QRZ username: ").strip(), getpass.getpass("QRZ password (hidden): "))
        except EOFError:
            print("Error: run this in your own terminal window", file=sys.stderr)
            sys.exit(1)
        except finder.FinderError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        return

    bands = parse_bands(args.bands)

    if args.cont and args.cont.upper() not in VALID_CONTINENTS:
        print(
            f"Error: '{args.cont}' is not a valid continent. "
            f"Use one of: {', '.join(sorted(VALID_CONTINENTS))}",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        country = parse_countries(args.country) if args.country is not None else None
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    spotters = SPOTTER_TIERS[args.spotters]
    if args.grid:
        try:
            offer_update()
            spotters = spotters_near(args.grid, args.spotters, bands)
        except (finder.FinderError, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    spec = FilterSpec(
        bands=bands,
        spotters=spotters,
        state=[s.strip().upper() for s in args.state.split(",")] if args.state else None,
        cont=args.cont.upper() if args.cont else None,
        call_prefix=[p.strip().upper() for p in args.call_prefix.split(",")] if args.call_prefix else None,
        country=country,
    )

    renderer = RENDERERS[args.cluster]
    try:
        print(renderer(spec))
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
