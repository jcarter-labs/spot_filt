# Background

## How skimmers are chosen

- **In range:** within 100 km of your grid square for `local`, or 1,000 km (621 mi) for `regional`.
- **On the air:** a skimmer must have CW spots in the newest saved day of RBN data, normally the previous day if you have just updated. It must also have used one of your `--bands` that week.
- **Reliable:** a skimmer with uptime below 25% is dropped. Uptime is the hours it spotted, divided by the hours when at least two neighboring skimmers spotted on its bands. Dead bands and missing files do not count against it.
- **Ranked:** skimmers within 100 km come first, then those within 500 km, then those within 1,000 km. Within each ring, the order is uptime (to the whole percent), then spots per day, then distance. The first 13 are used. Distant skimmers only fill places that nearer ones leave empty.
- **Spots per day:** CW spots on your `--bands`, averaged over the saved days.
- **No match:** no filter is printed. The message names the nearest active skimmer.

The tool lists the chosen skimmers with their uptime, spots per day, distance in km and miles, and whether each is local or regional. On the screen, the list is gray and the filter is bold green. If few skimmers are near you, the list is short: it is never filled from beyond the limit. `new` marks one that joined RBN during the week; it is scored from its first day.

**No grid set:** the tool uses a short built-in California list, without checking that each skimmer is on the air.

### Skimmers with a missing or wrong grid

- **Missing:** a skimmer that lists no grid square is skipped. To have these considered, run `.\spot_filt --qrz-grid-lookup` after `--update`. It is optional and uses the operator's grid from QRZ.
- **Marked `QRZ grid`:** the skimmer list shows this because a home address need not be the receiver site. Portable calls such as `DF4UE/EA8` are left out.
- **Wrong:** add a line to `src/skimmer_grid_overrides.csv`. It takes effect at once and beats both RBN and QRZ.

## What goes online, and when

When you run `spot_filter.py`:

| When | What happens |
|---|---|
| `--update`, or a normal run after you answer `y` | Downloads the skimmer list and daily files from RBN |
| `--qrz-grid-lookup` | Sends your QRZ login and the skimmers' callsigns to QRZ |
| Anything else | Nothing goes online |

- The first update fetches seven daily files. They came to about 57 MB for 19–25 December 2026. Later updates fetch only the days you are missing.
- An update stops after about a minute. If it says days are left, run it again.
- Raw files are deleted. Small summaries stay in the `data` folder.
- Your saved callsign, grid square and cluster stay on this PC. The tool does not send them anywhere.

## Passwords

- Making filters, `--grid`, `--setup` and `--update` need no account or password.
- `--qrz-grid-lookup` needs your own QRZ login. It asks each time, hides the password as you type, sends it only to QRZ over HTTPS, and never saves it. QRZ may return fewer details without a paid subscription.
- Never put a password in a command line or a script. If you use Claude Code, keep passwords out of its `.claude/` settings too: commands you approve can be saved there and committed.

## Files

- **`src/spot_filter.py`**: the command-line tool, saved setup and filter text for each cluster type.
- **`src/skimmer_finder.py`**: the skimmer list, daily files, scoring and selection behind every grid-based filter and `--update`.
- **`src/skimmer_grid_overrides.csv`**: grid squares corrected by hand.
- **`spot_filt.cmd`**: the Windows launcher, kept at the top so one folder on your PATH is enough. It runs `src/spot_filter.py`. [Add its folder to your PATH](../README.md#install) to use it from any folder.
- **`tests/`**: the offline tests, and `cluster_test.py`, which compares live clusters.
- **`data/`**: your saved setup and the downloaded RBN data. Created on this PC; Git ignores it.
- **`manuals/`**: [a script that fetches local copies](../manuals/README.md) of the AR-Cluster 6, CC Cluster and DXSpider manuals.

## Tests

The tool uses only Python's standard library. All tests run offline. From the repository folder:

```
python -m unittest discover tests
python -m unittest manuals/test_fetch_manuals.py
cd research/uk_skimmers
python -m unittest test_uk_skimmers
```

The first command also checks the documentation: every option is listed, every documented command is valid, and every link inside the repository works.

## Compare clusters live

`tests/cluster_test.py` logs in to a region's three clusters at once with the same filter and compares them:

```
python tests/cluster_test.py --call N0CALL --region EU --bands 80,40
```

- **It goes online under your callsign,** so use your own, and run it yourself.
- It restores each server's old filter and never sends a password.
- `--region NA` uses the built-in California list of 11 skimmers. `--region EU` uses the skimmers near `--grid`, which is London unless you change it, and needs `--update` first.
- Logs go to `data/cluster_test/`.

## Research and decisions

- [Design Notes](design-notes.md): design choices, live test results and what is left to do. Also as [HTML](design-notes.html).
- [UK skimmer method](uk_skimmer_method_report.md): why this method was chosen. Also as [HTML](uk_skimmer_method_report.html). The [research folder](../research/uk_skimmers) holds the grid evidence and the tools that test the RBN archive.
- **HTML versions:** GitHub shows these as code. Download one and open it in a browser. Change both versions together; a test checks that their words and links match.
- [Filter decision record](../adr/nc7j_filter_adr.md): how the AR-Cluster 6 filter language was worked out: field names, grouping rules and tested filters. It includes standing filters for general CW contests (ADR-8) and All Asia DX CW (ADR-10).
- [North America clusters](../research/na_clusters/cluster_research_methodology.md): methodology. The same folder has the [ranking](../research/na_clusters/na_cluster_ranking_2026-08.md), live checks, [NC7J spotter groups](../research/na_clusters/nc7j_spotter_groups.md) and [RBN reference sites](../research/na_clusters/rbn_reference_sites.md).
