# Clusters

## Clusters in the setup menu

All six run AR-Cluster 6, and the filter was tested live on each on 27–28 December 2026. Setup does not show the addresses, so take yours from here:

| Region | Cluster | Place | Address |
|---|---|---|---|
| North America | NC7J | Utah | `dxc.nc7j.com:7373` |
| North America | W4MYA | Virginia | `dxc.w4mya.us:7373` |
| North America | K3LR | Pennsylvania | `dx.k3lr.com:23` |
| Europe | G3FCA-8 | London | `arc6.ddns.net:7373` |
| Europe | EA1DX | Spain | `ea1dx.lynxdxg.com:7373` |
| Europe | DL2ND-8 | Germany | `194.36.145.88:7373` |

In 10-minute tests in the evening and at night, the three in each region sent identical spots, so pick by proximity or preference. They have not been tested in daytime or in a contest.

Setup lists only the three in the region nearer your grid square. To use one from the other region, type its name.

## Setup, screen by screen

`python spot_filter.py --setup` asks five short questions. Press Enter to accept a value in [brackets]:

```
Your callsign: N0CALL
Operating grid square, e.g. IO91wm: IO91wm

Cluster to use:
  Europe
    1  G3FCA-8  London        AR-Cluster 6
    2  EA1DX    Spain         AR-Cluster 6
    3  DL2ND-8  Germany       AR-Cluster 6
Cluster number [1]:

Now make a filter. Skimmers to use, by distance from IO91wm:
    1  local     up to 13 within 100 km (62 mi)
    2  regional  up to 13 within 1,000 km (621 mi), filled from within 100, 500, then 1,000 km
Skimmers, 1 or 2 [2]:
Bands in meters [40,20,15]:
```

Your settings and the chosen skimmers come next, in gray, then the filter in bold green. Callsign, grid square and cluster are saved as soon as you choose a cluster.

To copy a filter without going through setup again, give your skimmers and bands in the command:

```
python spot_filter.py --spotters regional --bands 40,20,15 | Set-Clipboard
```

## Log in

- Connect your logger's cluster window, such as N1MM's, or any telnet program, to an address in [the table](#clusters-in-the-setup-menu). For example, `telnet dxc.nc7j.com 7373`. Log in with your callsign. The tool never connects or logs in for you.
- **Use a different login for each program.** AR-Cluster allows one session for each full callsign, so add a suffix, such as `N0CALL-7` for N1MM. You can enter that login as your callsign in `--setup`.

## Save your old filter

A new filter replaces the old one completely. NC7J also keeps your filter after you log out, so the old one does not come back by itself.

**AR-Cluster 6**

1. Before you paste the new filter, send `show/dx/options`.
2. Find the line that starts with `Filter:`. Copy everything after that word, from `set dx filter` to the end, into a text file.
3. To go back, paste the saved line into the cluster window. If you had no filter, send `set dx filter` by itself to clear the new one.

**DXSpider**

1. Before you paste, send `show/filter` and keep a copy of the reply.
2. The new filter's first line, `clear/rbn all`, removes your existing RBN (skimmer) filters. Sending that line by itself also removes the new filter. Putting an old DXSpider filter back has not been tested.

Whether a DXSpider cluster keeps your filter after you log out is not known.

## Which software does it run?

The welcome text or the prompt says:

| You see | Use |
|---|---|
| `AR-Cluster`, or a prompt ending in `arc6>` | `--cluster ar6` |
| `DXSpider` | `--cluster dxspider` |
| `CC Cluster`, or a prompt ending in `CCC >` | Not supported |

You need `--cluster` only for a cluster that is not in the setup menu. Without it, the tool uses your saved cluster's type, or `ar6` if no cluster is saved. Any AR-Cluster 6 node takes the same filter. Check again now and then, because clusters change software.

## Check that it worked

- **AR-Cluster 6:** look for `DX filter set to:` right after you paste. `show/dx/options` shows the filter again later.
- **DXSpider:** look for a line starting `filter1 accept` with your bands and callsigns. `show/filter` shows it again.
- **Then watch the spots.** On AR-Cluster 6, every callsign after `DX de` should be a skimmer in your filter. On DXSpider that is true of skimmer spots only.
- **No spots?** If none of the skimmers is hearing anything, nothing arrives and the cluster gives no warning.

## Differences between cluster types

- **AR-Cluster 6 shows more stations.** NC7J and W3LPL (DXSpider) ran the same filter side by side for 19 minutes on 27 December 2026. NC7J showed 136 stations, counted once per band, and W3LPL showed 68. DXSpider merges reports of a station and keeps at most nine, which probably explains the gap.
- **DXSpider filters skimmer spots only.** Spots typed in by people still appear.
- **DXSpider ignores skimmer suffixes** such as `-1`, so it cannot tell two skimmers with the same callsign apart.
- **DXSpider has no continent filter,** so `--cont` gives an error.
- **CC Cluster is not supported.** A live test on N2WQ (CC Cluster 3.397, 27 December 2026) found no way to filter by skimmer callsign.

## Filter language references

The `HELP` text on NC7J points to `www.ab5k.net`, which no longer has the manual. Use these instead:

- [AR-Cluster filter commands, K3LR copy](https://www.k3lr.com/w9zrx/AR-Cluster%20Filter%20Commands.pdf), also [on the RBN site](https://cms.reversebeacon.net/sites/cms.reversebeacon.net/files/2018/04/26/AR-ClusterV6%20Filter%20Commands.pdf)
- [N5PA's worked examples and contest filters](https://www.n5pa.com/ham.arcluster.php)
- [Manuals for all three cluster types](../manuals/README.md)
