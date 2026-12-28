# Finding local RBN skimmers from the UK

A deterministic method, its evidence and its costs. 26 December 2026

## Summary of findings

- **Use node grid + great-circle distance + seven days of spots.** The node list says where a skimmer is; the archive says whether it works. Neither suffices alone.[^1]
- **Built and run.** `spot_filter.py --grid` implements the method: local 100 km, regional 400 km, 13 at most: local ones first, then by uptime, spots and distance. The first seven-day update took 25 s. **Note, 28 December:** regional is now 1,000 km (621 mi); the 400 km figures in this report are the earlier limit.[^2]
- **No UK recipe or ready-made tool surfaced** in RBN-OPS, QRZ, eHam or the wider-web search.
- **Local coverage is patchy.** Listed within 100 km: London 8 nodes; Manchester, Newcastle and Plymouth none. The tool says so rather than returning an empty filter.
- **The list must refresh.** 6 of 21 British Isles nodes were first seen under 30 days ago.[^3]
- **Compute is not the constraint.** Two real files tested: an ordinary day parses in 0.6 s, the largest contest day in 13 s and 80 MB of memory.
- **Grids look sound in the British Isles.** 16 of 19 callsigns checked match QRZ exactly; one, G7NVQ, differs by 58 km. No wider published audit was found.

## Approach

Four researchers covered RBN-OPS on groups.io, the QRZ forums, eHam and the wider web, reading only. RBN’s node list and archive index were viewed directly; distances and scoring were then tested offline.

- **Access.** groups.io and QRZ through an existing signed-in browser; eHam forums are public. One eHam review page showed a bot check and was left alone.
- **Selection priority.** On the air, then reliable, then sensitive. Extra or slightly deaf spotters cost little.
- **Constraint.** Same input, same output. No AI in the method.
- **Real files.** Two archives were profiled: 22 December (ordinary) and 28 November (CQ WW CW). The finished tool then ran on seven days, 19–25 December.

## Findings in detail

### 1. Location: available, self-declared

- The node list carries callsign, bands, grid, DXCC, zones, first seen and last seen. No distance column.[^4]
- Position comes solely from the grid typed into the operator’s Skimmer software.[^5]
- Do not substitute a callbook address. In 17% of one callbook’s answers, locator and lat/long disagreed by more than 100 km.[^6]
- Suffixes can mean different sites: KM3T-1 and -3 are listed 62 km from KM3T-2. Key on the full ID.[^7]
- British Isles: England 13, Scotland 5, Ireland 2, Northern Ireland 1. Wales, Isle of Man, Jersey and Guernsey: none listed.

**Local coverage is uneven.** Each dot is one listed skimmer. Filled: UK or Ireland. Hollow: Belgium, Netherlands or France. Right: node counts within 100 and 400 km.[^8]

![Distance from ten cities to each listed skimmer, up to 400 km](uk-skimmer-distances.svg)

<details>
<summary>Data table</summary>

| City | Nearest, km | Node | ≤100 | ≤400 | 10th nearest, km |
|---|---:|---|---:|---:|---:|
| London | 41 | G4ZFE | 8 | 22 | 157 |
| Norwich | 30 | G3YPP | 4 | 24 | 196 |
| Inverness | 14 | GM0UDL | 3 | 6 | 610 |
| Birmingham | 28 | G6AD | 3 | 17 | 141 |
| Cardiff | 59 | G0KTN | 2 | 16 | 244 |
| Glasgow | 60 | MM9PSY | 2 | 8 | 437 |
| Belfast | 17 | GI4DOH | 1 | 11 | 379 |
| Manchester | 109 | G4IRN | 0 | 17 | 240 |
| Newcastle | 160 | MM0ZBH | 0 | 18 | 326 |
| Plymouth | 163 | G0KTN | 0 | 14 | 342 |

</details>

### 2. Activity: a live snapshot misleads

- Viewed at about 21:45 UTC, G4IRN was the only online British Isles node showing 30 or 20 m. The rest showed low bands, 6 m or nothing.[^9]
- Listed bands change through the day: G4IRN’s 30 and 20 m entries vanished between two views on 26 December. Take bands from actual spots.[^10]
- Near is not equivalent. MM0ZBH reports UK skimmers favour different directions, and suggests 7-day or monthly averages.[^11]
- Over-sensitive neighbours annoy more than deaf ones. 5BWAZ blocked two whose spots were about 80% unworkable.[^12]

### 3. Archive: cheap on most days, no grids

- One zipped CSV per UTC day, 13 fields. Spotter call, band, SNR and time; **no spotter grid**. Join to the node list.[^13]
- 25 December: 3.5 MB, 358,534 spots, 297 skimmers.[^14]
- Worst case, CQ WW CW: 87 MB, about 8 M spots, 2.3 GB peak RAM in one tool. Stream it.[^15]
- Measured: 22 Dec, 401,298 rows, 0.6 s, 28 MB peak. 28 Nov, 8,047,661 rows, 12.9 s, 80 MB. No bad or out-of-order rows in either.[^16]
- Transfer: one user fetched 50 MB in about 6 s; another saw about 40 KB/s on a bad day.[^17]
- Published by about 00:20 UTC on the one day checked. No schedule is stated, and a file has been missing before. Retry, then tolerate gaps.[^18]

**Weekends dominate volume.** Archive size per day, MB zipped. Dark: Saturday and Sunday. Weekday median 4.1.[^19]

![Daily archive zip size, 1 to 25 December 2026](rbn-archive-size.svg)

### 4. Separating outage from propagation

Score each node against its neighbours, not against the clock.[^20]

| Observation, per hour | Reading | Effect |
|---|---|---|
| Two or more peers spot; node silent | Node outage | Counts against node |
| Node and peers silent | Band closed | Ignored |
| All RBN silent, or file missing | Network outage | Ignored |
| Node never uses the peers’ bands | Not covered | Ignored |

- **Reliability** = hours node spotted ÷ hours two or more peers spotted on its bands.[^21]
- **Sensitivity** = share of peers’ distinct (DX call, band, hour) the node also reported. The tool now uses a simpler measure: CW spots per day on the chosen bands.
- **It finds outages.** On 28 November G3AKX was up 1 hour of 24 and G0TMX 6; both were up 24 of 24 on 22 December.[^22]
- **One day misleads.** Of 19 British Isles nodes active on 22 December, 8 were absent on 28 November, a contest day.[^23]
- **Peers** must be other sites. Nodes sharing a site fail together.
- **Blind spots.** A band dead all week looks “not covered”. Sparse areas such as northern Scotland need distant peers, which blurs the propagation test.

| 22 December | Hours up | Peers’ spots also heard |
|---|---:|---:|
| MM0ZBH | 24/24 | 57% |
| GM0MAK | 20/21 | 55% |
| GM0UDL | 24/24 | 51% |
| EI4HQ | 24/24 | 49% |
| G3AKX | 24/24 | 43% |
| G4IRN, MM9PSY | 24/24 | 41% |
| G3BJ | 9/23 | 34% |
| G4ZFE | 24/24 | 31% |
| G0KTN, G0TMX, M0NOJ | 24/24 | 29% |
| GI4DOH, MM9SQL | 24/24 | 26% |
| G3YPP, G7SOZ | 24/24 | 24% |
| G0TMX-1 | 12/21 | 16% |
| G7NVQ | 24/24 | 15% |
| G6AD | 6/24 | 15% |

### 5. Cluster filters: the list must be translated

- DXSpider filters by entity, zone or prefix, not distance. It merges skimmer copies and strips suffixes, so match base callsigns.[^24]
- AR-Cluster V6 accepts `spotter=k1ttt-#`, which suits explicit lists.[^25]
- Many nodes hide skimmer spots until `set/skimmer` is sent.[^26]
- Country filters are regional only. England is one entity; a bare `G` prefix misses M and 2E.[^27]

## Alternatives and tradeoffs

| Method | Local | Regional | Gain | Cost |
|---|---|---|---|---|
| **Grid + distance + 7-day archive** | Yes | Yes | Separates outage from propagation | 39–56 MB first run in December; trusts declared grids |
| Grid + distance + published daily totals | Yes | Yes | Little data to handle | Hourly gaps invisible; relies on [W3RGA](https://w3rga.com/top-spotter/) or SM7IUN |
| [DXLab SpotCollector](https://dxlabsuite.com/dxlabwiki/BandFilterMaxOriginDX) | Partly | Yes | Exists now; per-band distance limit | Windows only; positions not from RBN’s list |
| Country or zone filter | No | Yes | One command, no upkeep | Cannot divide England |
| [HA8TKS nearest 10](https://www.ha8tks.hu/skimmer.php?s=g4zfe) | No | No | No setup | Rejected a grid; 8 of G4ZFE’s 9 neighbours not on the current list |
| Own skimmer | Yes | No | Hears what your antenna hears | Hardware; finds no one else’s |

- **Seven days or one.** One day is lighter but confuses a bad day with a bad node.
- **Radius or nearest *N*.** A tight radius keeps spots relevant but can come back empty. Chosen: 100 and 400 km, capped at the best 13.
- **Include or exclude.** Including a deaf node costs little; omitting a good one loses spots. Set thresholds low.

## Recommendation

**Use the first method, now built. Exclude only dead or persistently intermittent nodes; take local ones first, then rank by uptime, CW spots per day and distance.**

1. **Locate.** Node list, plus a small override table for wrong grids.
2. **Gate.** Require spots in the latest daily file. Drop nodes below 25% seven-day reliability.
3. **Select.** Local within 100 km, regional within 400 km, best 13 at most. Mark new nodes and score them from first appearance.
4. **Emit.** Explicit callsigns. AR-Cluster works now; CC Cluster and DXSpider output, and an optional block list, are not built.
5. **Maintain.** Fetch one file a day; keep hourly summaries, not raw spots.

**Still open**

- **Grid accuracy.** 19 of 20 British Isles callsigns compared with QRZ. 16 match exactly; M0LTE differs by 7 km, EI7KD 18 km, G7NVQ 58 km. MM9PSY has no QRZ record. Ask G7NVQ; keep the RBN grid meanwhile.[^28]
- **Missing locations.** Some active nodes have no listed grid, such as G1VWC. They are skipped until added to the override file.
- **Node-list retrieval.** Checked 26 Dec: robots.txt allows `/nodes/`, and blocks only `/raw_data/`. Dated files sit on `data.reversebeacon.net`, whose robots.txt has no disallow rules. Ask RBN before polling either on a schedule.
- **Live cluster test: passed.** NC7J, 27 December, 1950 to 2014Z, London regional filter on 160, 80, 40 and 20 m. All 313 spots came from listed skimmers; 12 of 13 sent spots.

[^1]: Evidence marks. **M**: measured or viewed directly for this report. **R**: source read by a researcher. **S**: search snippet only. **I**: inference.
[^2]: **M**. 26 Dec 2026, home connection. A repeat query takes 0.2 s.
[^3]: **M**. G7NVQ, M0NOJ, G0TMX-1, M0LTE, MM9SQL, GM0MAK. [RBN node list](https://reversebeacon.net/nodes/), 26 Dec, about 21:45 UTC.
[^4]: **M**. 334 skimmers in 24 h, 390 in 7 days. Rows shown ended at “2 days ago”, so nodes silent for 3–7 days may be missing.
[^5]: **R**. N4ZR, [#6214](https://groups.io/g/RBN-OPS/message/6214), Jun 2022; [RBN blog](https://reversebeacon.blogspot.com/2022/07), Jul 2022.
[^6]: **R**. LU5DX, [prn-generator](https://github.com/LU5DX/lu5dx-prn-generator), docs/RBN.md. The licence address need not be the receiver site.
[^7]: **R**. KM3T, [#9651](https://groups.io/g/RBN-OPS/message/9651), Nov 2026.
[^8]: **M**. 33 nodes transcribed: all 21 British Isles entries plus 12 near-Europe entries, not every European node. Three were offline at capture: G6AD, GX0FRE, EI7KD. City grids are approximate. In the HTML version, hover over a dot for its callsign.
[^9]: **M**. G6AD lists 60 and 40–15 m but was last seen 7 h earlier. A night-time snapshot would drop it.
[^10]: **M**. Two views of the node list.
[^11]: **R**. [#8841](https://groups.io/g/RBN-OPS/message/8841), Sep 2025.
[^12]: **R**. “RBN skimmers”, eHam Contesting board, Nov 2020. A US case.
[^13]: **R**. [N7DR rbn-analysis](https://github.com/N7DR/rbn-analysis). Has a trailing summary line; the author warns of rows out of time order; neither tested file had any.
[^14]: Size **M**, [archive index](https://reversebeacon.net/raw_data/). Counts **R**, [SM7IUN](https://sm7iun.se/rbn/statistics/).
[^15]: **R**. 28 Nov 2026 file size; RAM and row count from rbncompare on GitHub.
[^16]: **M**. Downloads took 2.2 s and 6.7 s. All seven days, 19–25 Dec, took 25 s to fetch and score.
[^17]: **R**. N4ZR [#7631](https://groups.io/g/RBN-OPS/message/7631), N6TV [#7630](https://groups.io/g/RBN-OPS/message/7630), Jun 2024.
[^18]: **R**. SM7IUN result timestamps; [#3760](https://groups.io/g/RBN-OPS/message/3760), Nov 2019.
[^19]: **M**. Sizes as listed by RBN. Any seven-day window includes one weekend.
[^20]: Proposed here; not found in any source. Checked on two test days, then run on seven.
[^21]: **M**. A first version scored each band separately. It marked G3YPP 54% on 22 Dec though it spotted in all 24 hours: it was penalising weak reception, not outage.
[^22]: **M**. Causes unknown. The archive shows silence, not why.
[^23]: **M**. G0TMX-1, G6AD, G7NVQ, G7SOZ, M0NOJ, GM0MAK, MM9SQL, GI4DOH absent from the archive; some had not yet joined RBN.
[^24]: **R**. [Accept filters](https://wiki.dxspider.net/wiki/Accept_filters), [RBN.mojo](https://wiki.dxspider.net/wiki/RBN.mojo).
[^25]: **S**. [#3426](https://groups.io/g/RBN-OPS/message/3426), Sep 2019. The same form is used in this project’s NC7J filters.
[^26]: **R**. DJ5CW, [QRZ](https://forums.qrz.com/index.php?threads/clusters-n1mm-and-cw-contesting.942185/), Jan 2025.
[^27]: **I**. The UK spans several DXCC entities: G, GM, GW, GI, GD, GJ, GU.
[^28]: **M**. Agreement is supporting evidence, not proof: one operator may have entered both. Near-Europe grids are unchecked.
