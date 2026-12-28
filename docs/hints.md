# Hints

## Rules

- Write lists with commas and no spaces.
- Use only one of `--state`, `--cont`, `--call-prefix` and `--country`.
- `--country` uses callsign country prefixes, not internet codes: Germany is `DL`, Spain is `EA`, England is `G`. A wrong prefix is not detected; you would see no spots or the wrong country.
- `--cont` does not work with DXSpider.
- `--update` and `--qrz-grid-lookup` print no filter and ignore `--grid` and the filter options: the update covers skimmers worldwide. Use both together to run the update first.
- If the skimmer data is missing or more than 5 days old, the tool asks before it downloads anything.

## Saved setup

- In `--setup`, press Enter to accept a value in [brackets].
- `--setup` saves your callsign, grid square and cluster in `data/settings.json`, on this PC only. Git ignores that file. Skimmers and bands are not saved.
- **Setup lists the three clusters in the region nearer your grid square.** If your saved cluster is in the other region, type its name to keep it. Enter picks the first one listed.
- **`--grid` changes the saved grid square.** It applies to that filter and every later one until you change it again. The tool says so when the grid changes: `Grid saved: IO91wm (was FN31pr). Change it with --grid.`
- Your callsign and cluster stay as they were.
- A mistyped grid is rejected and nothing is saved. A valid grid is saved even if no skimmer is in range or there is no skimmer data yet.
- With `--setup`, `--grid` is only the suggested answer to the grid question.
- `--status`, `--update` and `--qrz-grid-lookup` never change the saved grid.
- **You can save a grid without running setup.** The tool then makes AR-Cluster 6 filters unless you add `--cluster dxspider`, and asks no setup questions. Run `--setup` at any time to add your callsign and cluster.
- If nothing is saved and you give no `--grid`, the tool first asks for your callsign, grid square and cluster.

## Copying the filter

In PowerShell, add `| Set-Clipboard`:

```
python spot_filter.py --spotters regional --bands 40,20,15 | Set-Clipboard
```

Only the filter is copied; the skimmer list and messages still appear on the screen.

## Common snags

- **Different skimmers from last time:** without `--spotters`, a command uses `local`, but setup suggests `regional`. Add `--spotters regional` to get the same skimmers again. An update can also change the choice.
- **`python` is not recognized:** install Python with its PATH option on, then open a new PowerShell window.
- **`can't open file ... spot_filter.py`:** PowerShell is in another folder. Open it in the tool's folder, or [add the folder to your PATH](../README.md#install) and type `spot_filt`.
- **`spot_filt` is not recognized:** open a new PowerShell window after you change PATH. If you moved the folder, change its entry in PATH.
- **`your saved setup cannot be read`:** run `python spot_filter.py --setup` to replace it.

## More examples

These use your saved grid square. `--country` and `--cont` have not yet been tested live.

```
python spot_filter.py --bands 40,20,15,10 --spotters local
python spot_filter.py --spotters regional --country UK
python spot_filter.py --spotters regional --country DL,F --cluster dxspider
python spot_filter.py --spotters regional --cont AS
python spot_filter.py --spotters regional --call-prefix JA
python spot_filter.py --spotters regional --state BC,AB,ON
```
