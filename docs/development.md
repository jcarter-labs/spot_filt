# Development

The tool uses only Python's standard library, so there is nothing else to install.

## Run the tests

All tests run offline. From the repository folder:

```
python -m unittest test_spot_filter test_cluster_test
python -m unittest manuals/test_fetch_manuals.py
cd research/uk_skimmers
python -m unittest test_uk_skimmers
```

The first command also checks the documentation: every option is listed, every documented command is valid, and every link inside the repository works.

## Files

- **`spot_filter.py`**: the command-line tool, saved setup and filter text for each cluster type.
- **`skimmer_finder.py`**: the skimmer list, daily files, scoring and selection behind `--grid` and `--update`.
- **`skimmer_grid_overrides.csv`**: grid squares corrected by hand.
- **`spot_filt.cmd`**: a Windows launcher. Add this folder to your PATH, then type `spot_filt` from any folder, with the same options: `spot_filt --spotters regional`.
- **`manuals/`**: [a script that fetches local copies](../manuals/README.md) of the AR-Cluster 6, CC Cluster and DXSpider manuals.

## Compare clusters live

`cluster_test.py` logs in to a region's three clusters at once with the same filter and compares them:

```
python cluster_test.py --call N0CALL --region EU --bands 80,40
```

- **It goes online under your callsign,** so use your own, and run it yourself.
- It restores each server's old filter and never sends a password.
- `--region NA` uses the built-in California list. `--region EU` uses the skimmers near `--grid`, which is London unless you change it, and needs `--update` first.
- Logs go to `data/cluster_test/`.

## Research and decisions

- [Project status](status_report_2026-12-27.html): the project log, with live test results and what is left to do. Download it and open it in a browser.
- [UK skimmer method](../research/uk_skimmers/uk_skimmer_method_report.html): why this method was chosen. Download it to view it, as above. The same folder holds the grid evidence and the tools that test the RBN archive.
- [Filter decision record](../adr/nc7j_filter_adr.md): how the AR-Cluster 6 filter language was worked out: field names, grouping rules and tested filters. It includes standing filters for general CW contests (ADR-8) and All Asia DX CW (ADR-10).
- [North America clusters](../research/na_clusters/cluster_research_methodology.md): methodology. The same folder has the [ranking](../research/na_clusters/na_cluster_ranking_2026-08.md), live checks, [NC7J spotter groups](../research/na_clusters/nc7j_spotter_groups.md) and [RBN reference sites](../research/na_clusters/rbn_reference_sites.md).
