# spot_filter Design Notes

Updated 28 December 2026. To install and run the tool, see the [README](../README.md).

## Goal

Show only DX cluster spots heard by skimmers near the operator, so the spots reflect what that station might hear. The choice of skimmers must be repeatable and must not depend on AI.

## Design choices

| Choice | Why |
|---|---|
| Fixed ranking rules, no AI | The same data and options give the same filter. |
| A week of RBN data | One outage or a day of poor propagation does not distort the choice. |
| 13 skimmers at most | The longest list tested on NC7J. |
| Filled in rings: 100, 500, then 1,000 km | Ranking by uptime alone let skimmers 900 km away push out ones under 300 km. |
| No filter when no skimmer is in range | An empty list would look like a dead cluster. |
| Prints text and never connects | You stay in control of your login and your old filter. |
| Goes online only when you ask or agree | Normal use needs no network or password. |
| CW skimmer spots only | They are automatic, and RBN records which skimmer heard what. |

## How skimmers are chosen

1. Keep those in range that have CW spots in the newest saved day and used the chosen bands that week.
2. Drop any with uptime below 25%. Hours when the neighbors were silent too do not count.
3. Fill the 13 places from the nearest ring outward. Within a ring, rank by uptime, then spots per day, then distance.

[Full rules](background.md#how-skimmers-are-chosen)

## Coverage in the UK

Skimmers chosen on 40, 20 and 15 m from data for 20–26 December:

| Near | Local, 100 km | Regional, 1,000 km | Regional over 500 km away |
|---|---|---|---|
| London | 8 | 13 | 0 |
| Newcastle | 0 | 13 | 0 |
| Plymouth | 0 | 13 | 0 |
| Inverness | 3 | 13 | 7 |
| Belfast | 1 | 13 | 0 |

## Live tests

These used the skimmer lists of the time, before the range became 1,000 km. No spot broke the filter in any of them.

| Clusters | When (UTC) | Filter | Skimmer spots |
|---|---|---|---|
| NC7J | 27 Dec, 1950–2014 | London | 313 |
| NC7J | 27 Dec, 2243–2301 | Western US | 535 |
| W3LPL (DXSpider) | 27 Dec, 2242–2302 | Western US | 109 |
| G3FCA-8, EA1DX, DL2ND-8 | 28 Dec, 0045–0055 | London | 24, the same on all three |
| NC7J, W4MYA, K3LR | 28 Dec, 0135–0145 | Western US | 45, the same on all three |
| G3FCA-8, EA1DX, DL2ND-8 | 28 Dec, 1634–1644 | London | 465, the same on all three |

- **Speed:** in the last run, 90% of spots reached all three clusters within 0.34 seconds of each other.
- **AR-Cluster 6 shows more stations than DXSpider.** Over the same 19 minutes, NC7J showed 136 and W3LPL 68. [Other differences](clusters.md#differences-between-cluster-types)

## Country filter

`--country` uses the cluster's own country data. `--call-prefix G` would let in Scottish `GM` stations and miss English `M` ones. English regions cannot be filtered, because callsigns do not show them.

## Known limits

- **Skimmer operators enter their own grid squares.** Of 19 checked against QRZ, 16 matched; one was 58 km off.
- **Where skimmers are few, regional reaches far,** as in Inverness.
- **A quiet cluster can look like a broken filter.** If no listed skimmer hears anything, nothing arrives.

## Yet to do

1. Test the clusters by day and in a contest.
2. Test `--country` and `--cont` live.
3. Test the 1,000 km lists live, including callsigns with a slash, such as `K2PO/7`.
4. Follow the README's install steps on a PC that has never had the tool.
