# Options

Every option is optional. With none, you get the `local` skimmers on 40, 20 and 15 m.

**`--spotters` has two defaults.** On the command line it is `local`. The questions in `--setup` suggest `regional`.

| Option | Value | Default | What it does |
|---|---|---|---|
| `-h, --help` | — | — | Show the built-in help, then exit. |
| `--bands` | LIST | `40,20,15` | Bands in meters. Valid: 160, 80, 60, 40, 30, 20, 17, 15, 12, 10, 6. |
| `--spotters` | local or regional | `local` | Which skimmers to use; see [Distances](#distances). |
| `--grid` | GRID | saved grid | Your 4- or 6-character grid square, such as `IO91` or `IO91wm`. Saved, and used for this and later runs until you change it; see [Saved setup](hints.md#saved-setup). |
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

You get the California lists if your grid is within 100 km of `CM87vk`, near San Francisco Bay, or if you have no grid at all. They need no `--update`.

[Rules, saved setup, copying and more examples](hints.md)

