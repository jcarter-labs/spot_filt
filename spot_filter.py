import argparse
import ctypes
import getpass
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import skimmer_finder as finder

SPOTTER_TIERS = {
    "local": [
        "W6YX-#", "AK6RI-1-#", "N6TV-#", "N6WAI-1-#",
    ],
    "regional": [
        "W6YX-#", "AK6RI-1-#", "N6TV-#", "N6WAI-1-#",
        "K6FOD-#", "WA7LNW-#", "ND7K-#", "K7CO-#", "NG7M-#",
        "N7VVX-#", "N7TUG-#", "KD7EFG-#",
    ],
}
BUILT_IN_CENTRE = "CM87vk"
BUILT_IN_REACH = {"local": "80 km (50 mi)", "regional": "about 1,600 km (1,000 mi)"}

# name: (region, place, host, port, renderer). All six tested live 27-28 December 2026.
CLUSTERS = {
    "NC7J": ("NA", "Utah", "dxc.nc7j.com", 7373, "ar6"),
    "W4MYA": ("NA", "Virginia", "dxc.w4mya.us", 7373, "ar6"),
    "K3LR": ("NA", "Pennsylvania", "dx.k3lr.com", 23, "ar6"),
    "G3FCA-8": ("EU", "London", "arc6.ddns.net", 7373, "ar6"),
    "EA1DX": ("EU", "Spain", "ea1dx.lynxdxg.com", 7373, "ar6"),
    "DL2ND-8": ("EU", "Germany", "194.36.145.88", 7373, "ar6"),
}
REGIONS = {"NA": "North America", "EU": "Europe"}
TYPE_NAMES = {"ar6": "AR-Cluster 6", "dxspider": "DXSpider"}
SETTINGS = Path(__file__).resolve().parent / "data" / "settings.json"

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


def check_bands(text: str) -> list[int]:
    bands = []
    for b in (b.strip() for b in text.split(",")):
        if not b.isdecimal() or int(b) not in VALID_BANDS:
            raise ValueError(f"'{b}' is not a valid band; use e.g. 40,20,15")
        bands.append(int(b))
    return bands


def parse_bands(band_str: str) -> list[int]:
    try:
        return check_bands(band_str)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def parse_countries(text: str) -> list[str]:
    """Cluster country prefixes, with UK expanded and repeats dropped."""
    out = []
    for c in (c.strip().upper() for c in text.split(",")):
        if not re.fullmatch(r"(?=.*[A-Z])[A-Z0-9]{1,4}(/[A-Z])?", c):
            raise ValueError(f"'{c}' is not a country prefix; use callsign prefixes such as DL, EA or GM, or UK")
        out += UK if c == "UK" else [c]
    return list(dict.fromkeys(out))


def check_call(text: str) -> str:
    call = text.strip().upper()
    if not re.fullmatch(r"(?=.*\d)(?=.*[A-Z])[A-Z0-9/]{3,12}(-\d{1,2})?", call):
        raise ValueError(f"'{text}' is not a callsign (use e.g. W1AW or W1AW-7)")
    return call


def check_grid(text: str) -> str:
    finder.latlon(text)
    g = text.strip()
    return g[:4].upper() + g[4:].lower()


def check_cluster(text: str) -> str:
    """A cluster name, or its number in the menu"""
    names = list(CLUSTERS)
    if text.isdecimal() and 1 <= int(text) <= len(names):
        return names[int(text) - 1]
    if text.upper() in CLUSTERS:
        return text.upper()
    raise ValueError(f"'{text}' is not in the list; type a number from 1 to {len(names)}")


def load_settings() -> dict | None:
    """Callsign, grid and cluster from --setup, or the grid alone if only --grid has been used."""
    if not SETTINGS.exists():
        return None
    try:
        s = json.loads(SETTINGS.read_text(encoding="utf-8"))
        if set(s) == {"grid"}:
            return {"grid": check_grid(s["grid"])}
        return {"call": check_call(s["call"]), "grid": check_grid(s["grid"]), "cluster": check_cluster(s["cluster"])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ValueError("your saved setup cannot be read; run: python spot_filter.py --setup") from None


def save_settings(new: dict):
    SETTINGS.parent.mkdir(exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(new, indent=1), encoding="utf-8")
    tmp.replace(SETTINGS)


def save_grid(grid: str, saved: dict | None) -> dict:
    """Make --grid the saved grid from now on. A failed save must not cost the user this filter."""
    old = saved["grid"] if saved else None
    new = {**(saved or {}), "grid": grid}
    if grid != old:
        try:
            save_settings(new)
            was = f" (was {old})" if old else ""
            print(f"Grid saved: {grid}{was}. Change it with --grid.", file=sys.stderr)
        except OSError as e:
            print(f"Warning: grid {grid} is used for this filter but could not be saved: {e}", file=sys.stderr)
    return new


def saved_type(saved: dict | None) -> str:
    return CLUSTERS[saved["cluster"]][4] if saved and "cluster" in saved else "ar6"


BOLD_GREEN, GRAY = "1;32", "90"      # terminal color codes


def check_spotters(text: str) -> str:
    tier = {"1": "local", "2": "regional"}.get(text, text.lower())
    if tier not in SPOTTER_TIERS:
        raise ValueError(f"'{text}' is not in the list; type 1 or 2")
    return tier


def print_color(text: str, color: str, stream):
    """Print in color on a real console. Anywhere else (pipe, file, clipboard) print the plain text only."""
    restore = None
    try:
        color_ok = stream.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
        if color_ok and sys.platform == "win32":
            # isatty() is also True for the null device; only a console has a console mode
            import msvcrt
            from ctypes import wintypes
            kernel32 = ctypes.WinDLL("kernel32")
            handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
            mode = wintypes.DWORD()
            color_ok = bool(kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
            wanted = mode.value | 0x0001 | 0x0004   # processed output, virtual terminal processing
            if color_ok and mode.value != wanted:
                color_ok = bool(kernel32.SetConsoleMode(handle, wanted))
                if color_ok:
                    def restore():
                        kernel32.SetConsoleMode(handle, mode)
    except (OSError, ValueError):
        color_ok = False
    try:
        print(f"\x1b[{color}m{text}\x1b[0m" if color_ok else text, file=stream, flush=True)
    finally:
        if restore:
            restore()


def ask(question: str, default: str | None, check):
    """Repeat until the answer is valid. stderr only: stdout may be the clipboard."""
    while True:
        hint = f" [{default}]" if default else ""
        print(f"{question}{hint}: ", end="", file=sys.stderr, flush=True)
        try:
            return check(input().strip() or default or "")
        except ValueError as e:
            print(f"  {e}", file=sys.stderr)


def setup(old: dict | None) -> dict:
    """Ask for callsign, grid and cluster, and save them on this PC. Enter keeps the value shown."""
    def say(text=""):
        print(text, file=sys.stderr)
    old = old or {}
    say("Setup: your answers are saved on this PC. Press Enter to accept a value in [brackets].")
    new = {"call": ask("Your callsign", old.get("call"), check_call),
           "grid": ask("Operating grid square, e.g. IO91wm", old.get("grid"), check_grid)}
    say("\nCluster to use:")
    region = None
    for i, (name, (reg, place, host, port, kind)) in enumerate(CLUSTERS.items(), 1):
        if reg != region:
            region = reg
            say(f"  {REGIONS[reg]}")
        say(f"    {i}  {name:<9}{place:<14}{TYPE_NAMES[kind]}")
    # Suggest the first cluster on the operator's side of the Atlantic
    near = "NA" if finder.latlon(new["grid"])[1] < -30 else "EU"
    suggested = next(n for n, c in CLUSTERS.items() if c[0] == near)
    number = list(CLUSTERS).index(old.get("cluster") or suggested) + 1
    new["cluster"] = ask("Cluster number", str(number), check_cluster)
    save_settings(new)
    _, _, host, port, _ = CLUSTERS[new["cluster"]]
    say(f"\nSaved: {new['call']}, {new['grid']}, {new['cluster']}.")
    say(f"To connect: telnet {host} {port}, then log in as {new['call']}.\n")
    return new


def tier_limits(built_in: bool) -> dict[str, str]:
    """How many skimmers each tier uses, and how far away they can be."""
    if built_in:
        limits = {t: f"{len(calls)} within {BUILT_IN_REACH[t]}" for t, calls in SPOTTER_TIERS.items()}
    else:
        limits = {t: f"up to {finder.MAX_SPOTTERS} within {km} km ({km / 1.609344:.0f} mi)"
                  for t, km in finder.LIMIT_KM.items()}
        limits["regional"] += f"; those within {finder.LIMIT_KM['local']} km come first"
    return limits


def ask_filter(tier: str, bands: str, grid: str, built_in: bool) -> tuple[str, str]:
    """After --setup: what the first filter should cover. Not saved."""
    centre = f"{BUILT_IN_CENTRE} (built-in California list)" if built_in else grid
    print(f"Now make a filter. Skimmers to use, by distance from {centre}:", file=sys.stderr)
    for i, (name, limit) in enumerate(tier_limits(built_in).items(), 1):
        print(f"    {i}  {name:<10}{limit}", file=sys.stderr)
    tier = ask("Skimmers, 1 or 2", str(list(SPOTTER_TIERS).index(tier) + 1), check_spotters)
    return tier, ",".join(map(str, ask("Bands in meters", bands, check_bands)))


def next_steps(tier: str, bands: str, cluster: str, extra: str = "", made: bool = True):
    """extra: other filter options given with --setup, which the next command must repeat."""
    first = "Next time" if made else "Setup saved, no filter made. Next time"
    reply = "DX filter set to:" if cluster == "ar6" else "filter1 accept"
    print_color(f"\n{first}: python spot_filter.py --spotters {tier} --bands {bands}{extra} | Set-Clipboard\n"
                f"Paste into your cluster window; look for '{reply}'. All options: --help", GRAY, sys.stderr)


def built_in_covers(grid: str) -> bool:
    """The built-in lists reach further than the finder does, so use them for a grid near their centre."""
    return finder.km(grid, BUILT_IN_CENTRE) <= finder.LIMIT_KM["local"]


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


def status(args, saved) -> str:
    """Every option with its value on this command line and what it accepts."""
    if args.grid:
        same = saved and saved["grid"] == args.grid
        grid = f"{args.grid} ({'saved' if same else 'not saved'})"
    else:
        grid = f"{saved['grid']} (saved)" if saved else "not set (California lists)"
    rows = [
        ("Option", "Value now", "Accepts"),
        ("--bands", args.bands, ",".join(map(str, sorted(VALID_BANDS, reverse=True)))),
        ("--spotters", args.spotters, ", ".join(SPOTTER_TIERS)),
        ("--grid", grid, "4 or 6 characters, e.g. IO91 or IO91wm"),
        ("--state", args.state or "not set", "US states, Canadian provinces, e.g. WV or BC,AB"),
        ("--cont", args.cont or "not set", ", ".join(sorted(VALID_CONTINENTS))),
        ("--call-prefix", args.call_prefix or "not set", "callsign starts, e.g. JA or G,M"),
        ("--country", args.country or "not set", "country prefixes, e.g. DL or GM,F; UK for all UK nations"),
        ("--cluster", args.cluster, ", ".join(RENDERERS)),
        ("--setup", "action", "no value"),
        ("--update", "action", "no value"),
        ("--qrz-grid-lookup", "action", "no value"),
        ("--status", "action", "no value"),
    ]
    w = [max(len(r[c]) for r in rows) + 2 for c in (0, 1)]
    lines = [f"{a:<{w[0]}}{b:<{w[1]}}{c}" for a, b, c in rows]
    if not saved:
        mine = "none; run --setup"
    elif "call" in saved:
        mine = f"{saved['call']}, {saved['grid']}, {saved['cluster']}"
    else:
        mine = f"grid {saved['grid']} only; --setup adds a callsign and cluster"
    return "\n".join(lines + ["", f"Saved setup: {mine}", f"Saved data: {finder.data_status()}"])


def main():
    near, listed = tier_limits(False), tier_limits(True)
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
               "  spot_filter.py --setup\n"
               "  spot_filter.py --update\n"
               "  spot_filter.py --grid IO91wm --spotters regional",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--bands", default="40,20,15",
        help="Comma-separated band list in meters (default: 40,20,15)"
    )
    parser.add_argument(
        "--spotters", choices=SPOTTER_TIERS.keys(),
        help="Which skimmers to use. Default: local. "
             f"By distance from your grid: local is {near['local']}; regional is {near['regional']}. "
             f"With no grid, or a grid within {finder.LIMIT_KM['local']} km of {BUILT_IN_CENTRE}, "
             f"the built-in California lists, by distance from {BUILT_IN_CENTRE}: "
             f"local is {listed['local']}; regional is {listed['regional']}"
    )
    parser.add_argument(
        "--grid",
        help="Your grid square (e.g. IO91wm): choose active skimmers near you, using saved data. "
             "It is saved and used for this and later runs until you change it"
    )
    parser.add_argument(
        "--setup", action="store_true",
        help="Set or change your saved callsign, grid square and cluster, then make a filter"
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
        "--cluster", choices=RENDERERS.keys(),
        help="Cluster type: ar6 or dxspider. Default: the type of your saved cluster, or ar6"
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

    going_online = args.update or args.qrz_grid_lookup
    saved = None
    try:
        saved = None if going_online else load_settings()
    except ValueError as e:
        if not args.setup:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    if args.setup:      # reject a bad --bands before asking anything
        args.bands = ",".join(map(str, parse_bands(args.bands)))
    if args.grid is not None and (args.setup or not going_online):
        try:
            args.grid = check_grid(args.grid)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    first_run = not (saved or args.grid or args.status or going_online) and sys.stdin.isatty()
    if args.setup or first_run:
        try:
            saved = setup({**(saved or {}), "grid": args.grid} if args.grid else saved)
            args.grid = None        # --grid was only the suggested answer
        except EOFError:
            if args.setup:
                print("\nError: setup not finished; run --setup in your own terminal window", file=sys.stderr)
                sys.exit(1)
            # Windows reports the null device as a terminal, so a script can get this far
            print("\nSetup skipped; using the built-in California lists.", file=sys.stderr)
    extra = "".join(f' {flag} "{value}"' if " " in value else f" {flag} {value}" for flag, value in (
        ("--state", args.state), ("--cont", args.cont),
        ("--call-prefix", args.call_prefix), ("--country", args.country), ("--cluster", args.cluster)) if value)
    if not args.cluster:
        args.cluster = saved_type(saved)
    suggested = args.spotters or "regional"
    args.spotters = args.spotters or "local"
    if args.setup:
        try:
            args.spotters, args.bands = ask_filter(
                suggested, args.bands, saved["grid"], built_in_covers(saved["grid"]))
            print(file=sys.stderr)
        except EOFError:
            print(file=sys.stderr)
            next_steps(suggested, args.bands, args.cluster, extra, made=False)
            return

    if args.status:
        print(status(args, saved))
        return

    if going_online:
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

    if args.grid:
        saved = save_grid(args.grid, saved)
    grid = None
    if saved:
        cluster = TYPE_NAMES[args.cluster]
        if "cluster" in saved and saved_type(saved) == args.cluster:
            cluster = f"{saved['cluster']} ({cluster})"
        who = f"{saved['call']}, " if "call" in saved else ""
        print(f"Using {who}{saved['grid']}, {cluster}. Change with --setup.", file=sys.stderr)
        if built_in_covers(saved["grid"]):
            print("Skimmers: built-in California list.\n", file=sys.stderr)
        else:
            grid = saved["grid"]
    spotters = SPOTTER_TIERS[args.spotters]
    if grid:
        try:
            offer_update()
            spotters = spotters_near(grid, args.spotters, bands)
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
        print_color(renderer(spec), BOLD_GREEN, sys.stdout)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    if args.setup:
        next_steps(args.spotters, args.bands, args.cluster, extra)


if __name__ == "__main__":
    main()
