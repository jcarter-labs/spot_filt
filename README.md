# spot_filter

## TL;DR

Makes a filter so your DX cluster shows only spots from skimmers near you. Works on AR-Cluster 6 nodes such as NC7J and DXSpider nodes such as W3LPL.

1. **Set your operating grid square.** Use 6 characters in the form `AA00bb`. The commands below use central London, `IO91wm`; put your own in its place each time, because the tool does not save it.
   ```
   --grid IO91wm
   ```
2. **Update the skimmer lists** for the local and regional filters. Do this first, to refresh the lists:
   ```
   python spot_filter.py --grid IO91wm --update
   ```
3. **Make your filter.** This copies it to the clipboard:
   ```
   python spot_filter.py --grid IO91wm --spotters regional --bands 40,20,15,10 | Set-Clipboard
   ```
   On a DXSpider cluster, add `--cluster dxspider`:
   ```
   python spot_filter.py --grid IO91wm --spotters regional --bands 40,20,15,10 --cluster dxspider | Set-Clipboard
   ```
4. **Paste it into your cluster window** and press Enter. Look for `DX filter set to:` on AR-Cluster, or `filter1 accept` on DXSpider.

- **No filter printed?** No skimmer is close enough. Use `--spotters regional` instead of `local`.
- **Data getting old?** `--grid` offers to update when the data is more than 5 days old.
- **In the western US?** Leave out `--grid` to use the built-in list, and skip steps 1 and 2.
- **Not sure what you can set?** Run `python spot_filter.py --status`.
- **`--qrz-grid-lookup` is optional.** Run it after step 2 only if you want skimmers that list no grid square to be considered. It needs your own QRZ login.

## Examples

All of these use central London, `IO91wm`. Add `| Set-Clipboard` to copy the filter instead of showing it.

**Update the skimmer lists**

```
python spot_filter.py --grid IO91wm --update
```

**Choose bands**

```
python spot_filter.py --grid IO91wm --bands 40,20,15,10
```

**Choose how far away the skimmers can be:** regional is within 400 km, local is within 100 km.

```
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters regional
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters local
```

**Set the cluster type:** use `ar6` for AR-Cluster 6 (the default) or `dxspider` for DXSpider. The cluster's welcome text says which it runs.

```
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters regional --cluster ar6
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters regional --cluster dxspider
```

**Show only some stations:** by country, continent, callsign prefix, or US state and Canadian province.

```
python spot_filter.py --grid IO91wm --spotters regional --country UK
python spot_filter.py --grid IO91wm --spotters regional --country DL,F
python spot_filter.py --grid IO91wm --spotters regional --cont AS
python spot_filter.py --grid IO91wm --spotters regional --call-prefix JA
python spot_filter.py --grid IO91wm --spotters regional --state WV
```

**Use the built-in western US list,** with no grid square:

```
python spot_filter.py --bands 40,20,15,10 --spotters regional
```

## Program Flow

![How spot_filter.py builds a filter](docs/dx-filter-pipeline.svg)

## How it works

Builds a filter that you paste into N1MM's cluster window, or any telnet window connected to the cluster. AR-Cluster 6 takes one `SET DX FILTER` line; DXSpider takes four lines. The script never connects to the cluster itself. Only `--update` and `--qrz-grid-lookup` go online, plus `--grid` if you agree to update old data.

**AR-Cluster 6 shows more stations.** NC7J and W3LPL ran the same filter side by side for 19 minutes on 27 December 2026. NC7J showed 136 stations (counted once per band) and W3LPL showed 68. DXSpider merges reports of a station and keeps at most nine, which probably explains the gap.

CC Cluster is not supported: a live test on N2WQ (CC Cluster 3.397, 27 December 2026) found no way to filter by skimmer callsign.

### How to run

From anywhere (if installed to PATH) or from the `spot_filt` directory:

```
python spot_filter.py [--bands LIST] [--spotters {local,regional}] [--grid GRID]
                      [--state LIST | --cont CODE | --call-prefix LIST | --country LIST]
                      [--cluster {ar6,dxspider}]
python spot_filter.py --update
python spot_filter.py --qrz-grid-lookup
python spot_filter.py --status
python spot_filter.py --help
```

### Options

| Option | Value | Default | What it does |
|---|---|---|---|
| `-h, --help` | — | — | Show the built-in help, then exit. |
| `--bands` | LIST | `40,20,15` | Bands in metres, comma-separated. Valid: 160, 80, 60, 40, 30, 20, 17, 15, 12, 10, 6. |
| `--spotters` | local or regional | `local` | Which skimmers to use. Without `--grid`: the built-in California lists, 3 skimmers within 50 mi or 13 within about 1,000 mi. With `--grid`: skimmers within 100 km or 400 km of you, 13 at most. |
| `--grid` | GRID | — | Your 4- or 6-character grid square, such as `IO91` or `IO91wm`. Uses saved data, so run `--update` first. |
| `--state` | LIST | — | Only spots of stations in these US states or Canadian provinces, such as `WV` or `BC,AB,ON`. |
| `--cont` | CODE | — | Only spots of stations on one continent: AF, AN, AS, EU, NA, OC or SA. |
| `--call-prefix` | LIST | — | Only spots of callsigns starting with these prefixes, such as `JA` or `G,M,F`. |
| `--country` | LIST | — | Only spots of stations in these countries, by country prefix, such as `DL` or `GM,F`. `UK` means England, Scotland, Wales, Northern Ireland, Isle of Man, Jersey and Guernsey. New; not yet tested live. |
| `--cluster` | ar6 or dxspider | `ar6` | Cluster software: AR-Cluster 6, or DXSpider. |
| `--update` | — | — | Go online: download the RBN node list and any missing daily files from the last 7 days, then exit. |
| `--status` | — | — | List every option with its current and allowed values, and the age of the saved data, then exit. |
| `--qrz-grid-lookup` | — | — | Go online: look up the operator's QRZ grid for skimmers that list none, then exit. Asks for your own QRZ login and never saves it. |

- Every option is optional. With none, you get the `local` list on 40, 20 and 15 m.
- Use only one of `--state`, `--cont`, `--call-prefix` and `--country`.
- `--country` uses callsign country prefixes, not internet codes: Germany is `DL`, Spain is `EA`, England is `G`. A wrong prefix is not detected; you would just see no spots or the wrong country.
- Write lists with commas and no spaces.
- `--update` and `--qrz-grid-lookup` print no filter. Use both together to run the update first. Other options, including `--grid`, are ignored: the update covers skimmers worldwide.
- With `--grid`, if the saved data is missing or more than 5 days old, you are asked whether to download it first.
- DXSpider: skimmer suffixes such as `-1` are ignored, `--cont` is not available, and existing RBN filters are cleared first. It filters skimmer spots only; spots typed in by people still appear.
- In PowerShell, add `| Set-Clipboard` to copy the filter.
- NC7J keeps your filter after you log out. A new filter replaces the old one completely.

## How skimmers are chosen

- **Run `--update` first.** After that, `--grid` offers to update when the data is more than 5 days old. The first run fetches seven daily files (about 57 MB for 19–25 December); later runs fetch one. Raw files are deleted; small summaries stay in `data/`.
- **Output:** the filter goes to stdout; the skimmer table and any warning go to stderr.
- **On:** a skimmer must have spots in the newest saved day, and have used one of your `--bands` that week.
- **Ranking:** skimmers within 100 km come first, then the rest. Within each group: uptime (to the whole percent), then spots per day, then distance. The first 13 are used.
- **Uptime:** hours it spotted ÷ hours when at least two neighbouring skimmers spotted on its bands. Dead bands and missing files don't count against it. Below 25% is dropped.
- **Spots/day:** CW spots on your `--bands`, averaged over the saved days.
- **No match:** no filter is printed; the message names the nearest active skimmer.
- **Missing grid:** `--qrz-grid-lookup` substitutes the operator's grid from QRZ. The table marks these `QRZ grid`, because a home address need not be the receiver site. Portable calls such as `DF4UE/EA8` are left out.
- **Wrong grid:** add a line to `skimmer_grid_overrides.csv`; it takes effect at once and beats both RBN and QRZ.

## Passwords

- Building filters, `--grid` and `--update` need no account or password.
- `--qrz-grid-lookup` needs your own QRZ login. It asks each time, hides the password as you type, sends it only to QRZ over HTTPS, and never saves it. QRZ may return fewer details without a paid subscription.
- Never put a password in a command line, a script or `.claude/` settings: commands you approve can be saved there and committed.

Tests: `python -m unittest test_spot_filter`

## Other files

- **skimmer_finder.py** — node list, daily archive scoring and selection behind `--grid` and `--update`.
- **research/uk_skimmers/** — why this method was chosen: report, grid evidence and archive test tools.
- **adr/nc7j_filter_adr.md** — Architecture Decision Record documenting the iterative discovery of AR-Cluster V6 filter syntax, confirmed field lists, boolean/grouping grammar, and live-tested filter strings for contest use. Includes standing filters for general CW contest operation (ADR-8) and All Asia DX CW (ADR-10).
- **research/na_clusters/** — North America DX cluster server research: methodology, ranking, live-verification results, and supporting reference docs (`nc7j_spotter_groups.md`, `rbn_reference_sites.md`).
- **manuals/** — fetches local copies of the AR-Cluster 6, CC Cluster and DXSpider manuals.
- **skills/** — Claude Code skill packages: `qrz-lookup.skill` (QRZ.com XML API callsign lookups) and `groupsio-fetch.skill` (authenticated groups.io access, with process doc `groupsio_access_process.md`).

## Filter reference

The AR-Cluster V6 `HELP` text on NC7J points to `www.ab5k.net`, which is dead (parked domain). Use these instead:

- [AR-Cluster Filter Commands (K3LR mirror)](https://www.k3lr.com/w9zrx/AR-Cluster%20Filter%20Commands.pdf)
- [AR-Cluster V6 Filter Commands (RBN mirror)](https://cms.reversebeacon.net/sites/cms.reversebeacon.net/files/2018/04/26/AR-ClusterV6%20Filter%20Commands.pdf)
- [N5PA worked examples & contest filter templates](https://www.n5pa.com/ham.arcluster.php)
