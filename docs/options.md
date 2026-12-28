# Options

Every option is optional. With none, you get the `local` skimmers on 40, 20 and 15 m.

**`--spotters` has two defaults.** On the command line it is `local`. The questions in `--setup` suggest `regional`.

| Option | Value | Default | What it does |
|---|---|---|---|
| `-h, --help` | — | — | Show the built-in help, then exit. |
| `--bands` | LIST | `40,20,15` | Bands in meters. Valid: 160, 80, 60, 40, 30, 20, 17, 15, 12, 10, 6. |
| `--spotters` | local or regional | `local` | Which skimmers to use; see [Distances](#distances). |
| `--grid` | GRID | saved grid | Your 4- or 6-character grid square, such as `IO91` or `IO91wm`. Overrides the saved one for this run. Uses saved data, so run `--update` first. |
| `--state` | LIST | — | Only spots of stations in these US states or Canadian provinces and territories, such as `WV` or `BC,AB,ON`. |
| `--cont` | CODE | — | Only spots of stations on one continent: AF, AN, AS, EU, NA, OC or SA. Not yet tested live. |
| `--call-prefix` | LIST | — | Only spots of callsigns starting with these prefixes, such as `JA` or `G,M,F`. |
| `--country` | LIST | — | Only spots of stations in these countries, by country prefix, such as `DL` or `GM,F`. `UK` means England, Scotland, Wales, Northern Ireland, Isle of Man, Jersey and Guernsey. Not yet tested live. |
| `--cluster` | ar6 or dxspider | your saved cluster's type, or `ar6` | Cluster software: AR-Cluster 6, or DXSpider. |
| `--setup` | — | — | Set or change your saved callsign, grid square and cluster, then choose skimmers and bands and get a filter. |
| `--update` | — | — | Go online: download the RBN skimmer list and any missing daily files from the last 7 days, then exit. |
| `--status` | — | — | List every option with its current and allowed values, and the age of the saved data, then exit. |
| `--qrz-grid-lookup` | — | — | Go online: look up the operator's QRZ grid for skimmers that list none, then exit. Asks for your own QRZ login and never saves it. |

## Distances

| | `local` | `regional` |
|---|---|---|
| Anywhere with a grid square | up to 13 within 100 km (62 mi) | up to 13 within 400 km (249 mi); those within 100 km come first |
| Built-in California lists | 4 within 80 km (50 mi) of `CM87vk` | 12 within about 1,600 km (1,000 mi) of `CM87vk` |

You get the California lists if your saved grid is within 100 km of `CM87vk`, near San Francisco Bay, or if you have no grid at all. They need no `--update`. To choose from current data there instead, give the grid yourself: `--grid CM87vk`.

## Rules

- Write lists with commas and no spaces.
- Use only one of `--state`, `--cont`, `--call-prefix` and `--country`.
- `--country` uses callsign country prefixes, not internet codes: Germany is `DL`, Spain is `EA`, England is `G`. A wrong prefix is not detected; you would see no spots or the wrong country.
- `--cont` does not work with DXSpider.
- `--update` and `--qrz-grid-lookup` print no filter and ignore `--grid` and the filter options: the update covers skimmers worldwide. Use both together to run the update first.
- With a grid, saved or given, the tool asks before it downloads data that is missing or more than 5 days old.

## Saved setup

- `--setup` saves your callsign, grid square and cluster in `data/settings.json`, on this PC only. Git ignores that file. Skimmers and bands are not saved.
- If nothing is saved and you give no `--grid`, the tool first asks for your callsign, grid square and cluster. In a script with no input, it skips that and uses the built-in California lists.

## Examples

After `--setup` you can leave out `--grid`. These use central London, `IO91wm`.

```
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters regional
python spot_filter.py --grid IO91wm --bands 40,20,15,10 --spotters local
python spot_filter.py --grid IO91wm --spotters regional --cluster dxspider
python spot_filter.py --grid IO91wm --spotters regional --country UK
python spot_filter.py --grid IO91wm --spotters regional --country DL,F
python spot_filter.py --grid IO91wm --spotters regional --cont AS
python spot_filter.py --grid IO91wm --spotters regional --call-prefix JA
python spot_filter.py --grid IO91wm --spotters regional --state WV
```

In PowerShell, add `| Set-Clipboard` to copy the filter instead of showing it. Only the filter is copied: it goes to stdout, while the skimmer table and warnings go to stderr.
