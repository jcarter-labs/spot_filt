import argparse
import getpass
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

    band_expr = " OR ".join(f"Band={b}" for b in spec.bands)
    parts.append(f"({band_expr})")

    spotter_list = ",".join(spec.spotters)
    parts.append(f"(Spotter=[{spotter_list}])")

    return "SET DX FILTER " + " AND ".join(parts)


def render_cc(spec: FilterSpec) -> str:
    raise NotImplementedError("CC Cluster grammar not yet implemented")


def render_dxspider(spec: FilterSpec) -> str:
    raise NotImplementedError("DX Spider grammar not yet implemented")


RENDERERS = {
    "ar6": render_ar6,
    "cc": render_cc,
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
        help="Cluster type: ar6, cc, dxspider. Default: ar6"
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

    args = parser.parse_args()

    if args.update or args.qrz_grid_lookup:
        try:
            if args.update:
                finder.update()
            if args.qrz_grid_lookup:
                finder.qrz_grids(input("QRZ username: ").strip(), getpass.getpass("QRZ password (hidden): "))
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

    spotters = SPOTTER_TIERS[args.spotters]
    if args.grid:
        try:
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
    )

    renderer = RENDERERS[args.cluster]
    try:
        print(renderer(spec))
    except NotImplementedError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
