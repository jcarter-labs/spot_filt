# spot_filter

Makes a filter so your DX cluster shows only CW spots heard by skimmers near you.

## TL;DR

Skimmers are automatic receivers that report the stations they hear to the Reverse Beacon Network (RBN). If a skimmer near you hears a station, you have a better chance of hearing it too.

Works on AR-Cluster 6 nodes such as NC7J and G3FCA-8 and also produces filters compatible with DXSpider.

- **Near you:** picks up to 13 active skimmers within 100 km (`local`) or 1,000 km (621 mi) (`regional`) of your grid square.
- **Current:** ranks them by a week of RBN data.
- **Repeatable:** picks by fixed rules, so the same data and options give the same filter.
- **Private:** needs no password, and keeps your settings on your PC.

[Install it](#install), then run these three commands in PowerShell, in the tool's folder. They update the skimmer list, save your setup, and copy a filter:

```
.\spot_filt --update
.\spot_filt --setup
.\spot_filt --spotters regional --bands 40,20,15 | Set-Clipboard
```

Then [connect to your cluster](docs/clusters.md#clusters-in-the-setup-menu), paste the filter and press Enter.

## Install

You need a Windows PC and a DX cluster window, such as the one in N1MM.

1. **Install Python** from [python.org](https://www.python.org/downloads/) and let it add itself to PATH. Only version 3.14 has been tested.
2. **Get the tool.** Choose **Code > Download ZIP** on GitHub and unzip it where you want to keep it. Or, if you use Git, run `git clone https://github.com/jcarter-labs/spot_filter.git`.
3. **Open PowerShell in its folder.** In File Explorer, open the folder that holds `spot_filt.cmd`, type `powershell` in the address bar and press Enter.
4. **Optional: run it from any folder** by adding that folder to your PATH:
   1. In File Explorer, click the address bar and copy the folder's path.
   2. In the Start menu, search for `environment variables` and open **Edit environment variables for your account**.
   3. In the top list, select **Path** and choose **Edit**, then **New**. Paste the folder's path and choose **OK** twice.
   4. Open a new PowerShell window and try `spot_filt --status`. From then on, type `spot_filt` in place of `.\spot_filt`, from any folder.

## How to run

1. **Update live skimmer list.** Run `.\spot_filt --update`. The first download is about 57 MB. If it says days are left, run it again.
2. **Set up.** Run `.\spot_filt --setup` and answer five questions: callsign, grid square (such as `IO91wm`), cluster, skimmers and bands. Press Enter to accept a value in [brackets]. It saves the first three answers and prints your filter. For a DXSpider cluster, add `--cluster dxspider` here and to later commands, and pick any cluster in the list.
3. **Connect** your cluster window to your cluster's [address](docs/clusters.md#clusters-in-the-setup-menu) and [log in](docs/clusters.md#log-in) with your callsign.
4. **Copy and paste.** Read the warning below. Run `.\spot_filt --spotters regional --bands 40,20,15 | Set-Clipboard`, with your own choice of skimmers and bands. Then paste into your cluster window and press Enter.
5. **Check.** Look for `DX filter set to:` on AR-Cluster 6, or `filter1 accept` on DXSpider.

> **Warning:** the new filter replaces your old one, so [save the old one](docs/clusters.md#save-your-old-filter) first if you want it back. On AR-Cluster 6 you will then see only CW skimmer spots: no SSB, no digital, and nothing typed in by people.

## Examples

| To do this | Run |
|---|---|
| Update live skimmer list | `.\spot_filt --update` |
| Use skimmers within 1,000 km (621 mi), on two bands | `.\spot_filt --spotters regional --bands 80,40` |
| Use only skimmers within 100 km | `.\spot_filt --spotters local` |
| Change your grid square, for now and for later sessions | `.\spot_filt --spotters regional --grid IO91wm` |
| See only West Virginia stations | `.\spot_filt --spotters regional --state WV` |
| See only German and French stations (not yet tested live) | `.\spot_filt --spotters regional --country DL,F` |
| Make a filter for a DXSpider cluster | `.\spot_filt --spotters regional --cluster dxspider` |
| Check your settings and the age of the data | `.\spot_filt --status` |

Add `| Set-Clipboard` to a filter command to copy the filter instead of showing it.

### All options

```
.\spot_filt [--bands LIST] [--spotters {local,regional}] [--grid GRID]
            [--state LIST | --cont CODE | --call-prefix LIST | --country LIST]
            [--cluster {ar6,dxspider}]
.\spot_filt [--setup | --update | --qrz-grid-lookup | --status | --help]
```

[What each option does, with its values and default](docs/options.md)

## Clusters

Setup offers the three clusters in the region nearer your grid square: NC7J, W4MYA and K3LR in North America, or G3FCA-8, EA1DX and DL2ND-8 in Europe. In 10-minute tests, the three in each region sent identical spots, so pick by proximity or preference. Daytime and contest use are untested. [Addresses, logging in and cluster types](docs/clusters.md)

## Program flow

![Inputs, processing and output: your setup, options and RBN data select skimmers and make a filter for AR-Cluster 6 or DXSpider, which you paste into your logger or terminal](docs/program-flow-v4.svg)

## If something goes wrong

- **No filter printed:** read the `Error:` line. With no skimmer data, run `.\spot_filt --update`. With no skimmer close enough, try `--spotters regional`.
- **No spots arrive:** the skimmers may be hearing nothing on those bands. Try more bands, or `regional`.
- **The cluster rejects the filter:** [check which software it runs](docs/clusters.md#which-software-does-it-run).

## More

- [Options](docs/options.md): every option and the distances
- [Hints](docs/hints.md): rules, saved setup, copying, more examples and common snags
- [Clusters](docs/clusters.md): addresses, logging in, saving and checking a filter
- [Background](docs/background.md): how skimmers are chosen, passwords, files, tests and research
- [Design Notes](docs/design-notes.md): design choices, live test results and what is left to do
- [UK skimmer method](docs/uk_skimmer_method_report.md): the research behind the way skimmers are chosen
- [Report a problem](https://github.com/jcarter-labs/spot_filter/issues) · [MIT license](LICENSE)
