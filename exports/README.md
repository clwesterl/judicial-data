# Exports

Seat histories for all thirteen federal courts of appeals, as data and as
pictures. Everything here is generated — don't hand-edit it; rebuild with

```bash
cd scdb-expert
python scripts/export_seat_charts.py
```

## `tables/`

`all_circuits_seats.csv` is the whole thing: 868 occupancies across 203 seats.
The per-circuit files are the same rows split out. One row per occupancy:

| column | |
|---|---|
| `circuit`, `circuit_name` | 1–11, 12 = D.C., 13 = Federal |
| `seat_no`, `seat_id` | the FJC seat identifier, e.g. `CA02-05` |
| `creating_statute`, `seat_first_year` | the act that authorized the judgeship |
| `occupancy` | 1 for the first holder of that seat, 2 for the next, … |
| `judge_name`, `state`, `jcs` | `state` blank where unknown or not applicable |
| `year_from`, `year_to` | the occupancy, closed at the next holder's start |
| `still_sitting` | 1 if the occupant holds the seat now |
| `left_seat_by` | how the **judgeship** was vacated — usually senior status |
| `left_bench_by` | what later ended their service, where that differs |

`left_seat_by` and `left_bench_by` are deliberately separate. A judge vacates a
judgeship on taking senior status, which is what opens the seat for a successor;
the FJC's termination reason can be decades later. Conflating them mislabels
about half the rows.

Coverage: 690 of 868 occupancies have a JCS score (the gap is pre-1950 judges
and the most recent appointees) and 612 have a home state (the gap is pre-1950
judges plus the D.C. and Federal Circuits, which are nationwide courts whose
seats are not tied to a state).

One known error, left as the source has it: the research master records Morris
S. Arnold, Eighth Circuit seat 9, as Arizona. He is an Arkansas judge. See
`scdb-expert/references/data_notes.md`.

## `plots/`

The timeline from each published page, with the occupancy table and footer
removed. `.png` is 2× raster at 1200px wide, for slides; `.pdf` is vector at the
same size, for print. Both are light-theme.

The colour ramp is identical across all thirteen and continuous: a bar's fill
mixes pale-to-deep by `min(|jcs| / 0.70, 1)`, so darkness is proportional to how
far the score sits from zero, blue one way and red the other. The circuits can
be compared to one another; don't retune it for a single court.

The interactive versions, with tooltips and the full occupancy table, are in
`../docs/`.
