# spot_filter

Makes a filter so your DX cluster shows only CW spots heard by skimmers near you.

Skimmers are automatic receivers that report the stations they hear to the Reverse Beacon Network (RBN). If a skimmer near you hears a station, you have a better chance of hearing it too.

## TL;DR

You need a Windows PC and a DX cluster window, such as the one in N1MM. Type the commands in PowerShell.

1. **Install Python** from [python.org](https://www.python.org/downloads/) and let it add itself to PATH. Only version 3.14 has been tested.
2. **Get the tool.** Choose **Code > Download ZIP** on GitHub, unzip it, and open the folder that holds `spot_filter.py` in File Explorer. Type `powershell` in the address bar and press Enter. Or, if you use Git:
   ```
   git clone https://github.com/jcarter-labs/spot_filter.git
   cd spot_filter
   ```
3. **Download the skimmer data.** The first download is about 57 MB. If it says days are left, run it again:
   ```
   python spot_filter.py --update
   ```
4. **Set it up.** Answer five questions: callsign, grid square (such as `IO91wm`), cluster, skimmers and bands. All six clusters offered run AR-Cluster 6. It prints your filter, then a command that makes the same filter again and copies it:
   ```
   python spot_filter.py --setup
   ```

   Using a DXSpider cluster? Add `--cluster dxspider` to this command and to later ones. Pick any cluster in the list and ignore its address. [Which type do I have?](docs/clusters.md#which-software-does-it-run)

> **Before you paste:** the new filter replaces your old one, so [save the old one](docs/clusters.md#save-your-old-filter) if you want it back. On AR-Cluster 6 you will then see only CW skimmer spots: no SSB, no digital, and nothing typed in by people.

5. **Connect.** In your cluster window, connect to the address setup printed (or to your own cluster) and log in with your callsign. [Help with logging in](docs/clusters.md#log-in)
6. **Copy, paste and check.** Run the command printed under "Next time". It copies the filter without showing it. Paste into your cluster window and press Enter. Look for `DX filter set to:` on AR-Cluster 6, or `filter1 accept` on DXSpider.

**Next time,** open PowerShell in the same folder. One command makes and copies a filter:

```
python spot_filter.py --spotters regional --bands 40,20,15 | Set-Clipboard
```

## Why use it

- **Near you:** picks up to 13 active skimmers within 100 km (`local`) or 400 km (`regional`) of your grid square. Near San Francisco Bay it uses [fixed lists](docs/how-it-works.md#built-in-california-lists) instead.
- **Current:** ranks skimmers by a week of RBN data and skips those that have gone off the air.
- **Repeatable:** picks by fixed rules, not AI.
- **Private:** never connects to the cluster for you, and needs no password for normal use.
- **Works with** AR-Cluster 6 and DXSpider. CC Cluster cannot filter by skimmer callsign.

## Common changes

Without `--spotters`, a command uses `local`. The setup questions suggest `regional`, so add `--spotters regional` to get the same skimmers again.

| To do this | Run |
|---|---|
| Choose bands | `python spot_filter.py --spotters regional --bands 80,40` |
| Use only the closest skimmers (may be one or two) | `python spot_filter.py --spotters local` |
| Operate from another place today | `python spot_filter.py --spotters regional --grid IO91wm` |
| See only West Virginia stations | `python spot_filter.py --spotters regional --state WV` |
| Make a filter for a DXSpider cluster | `python spot_filter.py --spotters regional --cluster dxspider` |
| Check your settings and the age of the data | `python spot_filter.py --status` |

## All options

```
python spot_filter.py [--bands LIST] [--spotters {local,regional}] [--grid GRID]
                      [--state LIST | --cont CODE | --call-prefix LIST | --country LIST]
                      [--cluster {ar6,dxspider}]
python spot_filter.py --setup
python spot_filter.py --update
python spot_filter.py --qrz-grid-lookup
python spot_filter.py --status
python spot_filter.py --help
```

[What each option does, with its values and default](docs/options.md)

## If something goes wrong

- **No filter printed:** read the `Error:` line. If there is no skimmer data, run `python spot_filter.py --update`. If no skimmer is close enough, try `--spotters regional`.
- **No spots arrive:** the skimmers may be hearing nothing on those bands. Try more bands, or `regional`.
- **Asked to download data:** yours is missing or more than 5 days old. Type `y`.
- **The cluster rejects the filter:** it may run other software. [Check the cluster type](docs/clusters.md#which-software-does-it-run).

## More

- [Clusters](docs/clusters.md): addresses, logging in, saving and checking a filter
- [Options](docs/options.md): full reference and examples
- [How it works](docs/how-it-works.md): how skimmers are chosen, what goes online, passwords
- [Development](docs/development.md): tests, files and research
- [Report a problem](https://github.com/jcarter-labs/spot_filter/issues)
- [MIT license](LICENSE)
