# How it works

## From options to filter

![How spot_filter.py builds a filter](dx-filter-pipeline.svg)

The tool prints text for you to paste: one `SET DX FILTER` line for AR-Cluster 6, or four lines for DXSpider. It never connects to the cluster itself.

## Which skimmers are used

- **In range:** within 100 km of your grid square for `local`, or 400 km for `regional`.
- **On the air:** a skimmer must have CW spots in the newest saved day, and have used one of your `--bands` that week.
- **Reliable:** a skimmer with uptime below 25% is dropped. Uptime is the hours it spotted, divided by the hours when at least two neighboring skimmers spotted on its bands. Dead bands and missing files do not count against it.
- **Ranked:** skimmers within 100 km come first, then the rest. Within each group, the order is uptime (to the whole percent), then spots per day, then distance. The first 13 are used.
- **Spots per day:** CW spots on your `--bands`, averaged over the saved days.
- **No match:** no filter is printed. The message names the nearest active skimmer.

The tool lists the chosen skimmers with their uptime, spots per day and distance. `new` marks one that joined RBN during the week; it is scored from its first day.

### Built-in California lists

These are fixed, so the rules above do not apply and the tool does not check that each skimmer is on the air. `local` has 4 skimmers within 80 km (50 mi) of `CM87vk`, and `regional` has 12 within about 1,600 km (1,000 mi). [When you get them](options.md#distances).

## Skimmers with a missing or wrong grid

- **Missing:** a skimmer that lists no grid square is skipped. To have these considered, run `python spot_filter.py --qrz-grid-lookup` after `--update`. It is optional and uses the operator's grid from QRZ.
- **Marked `QRZ grid`:** the skimmer list shows this because a home address need not be the receiver site. Portable calls such as `DF4UE/EA8` are left out.
- **Wrong:** add a line to `skimmer_grid_overrides.csv`. It takes effect at once and beats both RBN and QRZ.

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
