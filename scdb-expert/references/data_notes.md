# Data notes: provenance, harmonization, known quirks

## Provenance

Built by `scripts/build_combined.py` from the official SCDB citation-organized CSVs
(exact files, row counts, and SHA-256 checksums are in `data/MANIFEST.json`):

| era | release | terms | case rows | justice rows |
|---|---|---|---|---|
| Legacy | SCDB_Legacy_07 (Oct 1, 2021) | 1791–1945 | 19,861 | 172,213 |
| Modern | SCDB_2026_01 | 1946–2025 (last decision 2026-06-30) | 9,409 | 84,256 |
| **combined** | | 1791–2025 | **29,270** | **256,469** |

Value labels and codebook text come from the SCDB 2023_01 codebook (the latest one
supplied). Every code in the 2026_01 data has a label in that codebook except
those listed under "Undocumented codes" below.

The SCDB is now hosted by Penn State (scdb.psu.edu / scdb.la.psu.edu), formerly
Washington University in St. Louis (scdb.wustl.edu). Modern releases usually
appear each fall after the term ends; Legacy releases are infrequent.

Judicial Common Space tables (`data/jcs/`) have their own provenance, checks, and
quirks in `jcs.md` and `data/jcs/MANIFEST.json`; rebuild them with
`python scripts/build_jcs.py --src <folder with the raw JCS CSVs>`.

Courts of Appeals tables (`data/coa/`) come from the Comprehensive Court of Appeals
Database (CCAD), Release 09-2026, by Sapiro-Gheiler and Kastellec (Princeton):

| table | rows | columns | source |
|---|---|---|---|
| `coa_cases.csv.gz` | 512,263 | 74 of the CCAD's 809 | CCAD 09-2026 |
| `crosswalk.csv.gz` | 8,265 | 17 | derived here, not in any source release |

The CCAD ships as a 5.85 GB **uncompressed** RData file holding one data frame,
`case_frame` — 512,263 rows × 809 columns, serialization version 2, XDR. It is too
large to bundle and cannot be read without R, so `scripts/coa_slice.R` extracts a
slice on a machine that has both, and `scripts/build_coa.py` turns that slice into
the two tables above. Row counts, SHA-256 digests, and the matcher settings are in
`data/coa/MANIFEST.json`.

The crosswalk is **derived, not official** — neither database carries the other's
citation. `coa.md` documents the matching design, the confidence tiers, both
validations, and the coverage limits. It also documents three places where the CCAD
codebook and the data disagree; those are the first thing to re-check on a new
release. The CCAD redistributes the Songer Courts of Appeals Database and the FJC
Integrated Database, so cite those separately when using `songer_gt_*` or `idb_*`
fields.

State supreme court election tables (`data/state/`) come from Herbert M.
Kritzer's State Supreme Court Election Archive (updated February 9, 2024),
vendored unmodified as `.7z` files in `state-elections-raw/`:

| table | rows | source file |
|---|---|---|
| `elections.csv.gz` | 2,672 | `ElectionDataset.7z` (saved 2024-03-07; corrects the copy in `AllFiles.7z`) |
| `seats.csv.gz` | 2,302 | `AllFiles.7z` → `SeatsDataset.xlsx` |
| `retention.csv.gz` | 896 | `RetentionDataset.7z` (identical to the AllFiles copy) |
| `selection.csv`, `states.csv` | 68, 50 | derived here |

`scripts/build_state_elections.py` makes 76 logged corrections (`fixes.csv`):
duplicate keys, rows filed under the wrong state, Montana/Utah election-type
coding, and Arizona's 2022 retention counts, which repeated 2020's. It
converts the archive's `-9` missing-value code to blank. `state_elections.md`
documents the corrections, the quirks left uncorrected, and how the
selection spans are derived.

## What the build changed (and didn't)

The schema is identical to the official files (53 case columns; 61 justice
columns = the 53 plus 8 justice-level variables). Changes:

1. **Encoding.** Legacy CSVs are cp1252 (a `§` in lawMinor breaks UTF-8 readers);
   all output is UTF-8.
2. **Missing values.** Legacy files write the literal `NULL` (lawMinor in 16,106
   Legacy cases; voteId on the 25 placeholder rows). Converted to blank, matching
   the Modern convention. After the build, blank = missing everywhere.
3. **Order.** Stable sort by caseId, so the files run chronologically by term;
   justice order within each case is untouched.

Verified: after steps 1–3, the combined files equal the concatenated sources
row-for-row. No other values were altered, recoded, or imputed.

## Known quirks

**25 placeholder rows (justice file only).** Legacy equally divided cases
(decisionType 5) with no recorded votes appear in the justice file as a single
row with `justice = -99`, `justiceName = "-99"`, blank voteId, `splitVote = -99`.
They have no case-file record (hence 29,295 caseIds in the justice file vs
29,270 in the case file). `scdb.load("justice")` drops them by default.

**Equally divided cases generally.** Case file reports majVotes/minVotes as 4–4
(175 cases) or 3–3 (10); justice rows have `vote = 8` and blank `majority`.

**Non-participation.** Non-participating justices have rows with blank vote,
opinion, direction, and majority. Votes 6 and 7 are treated as non-participation
on the merits by the codebook but carry `majority = 1`.

**Undocumented codes.**
- `caseOrigin` 154, 156, 157, 158, 161 — 7 Modern cases (e.g. 1982-092, 1988-038,
  1994-049, 2001-002, 2001-008, 2001-022, 2005-004). No label in the codebook;
  report as "unlabeled" rather than guessing.
- `firstAgreement` / `secondAgreement` = 0 — about 2,700 / 2,800 rows, both
  eras. Not a justice id; treat as "no join recorded".

**Missing U.S. Reports cites.** Roughly 30–75 cases per term from OT2016 onward
lack `usCite` (volumes not yet paginated when the release was built). Use
`sctCite`, `ledCite`, or `lexisCite`.

**Case names.** Modern names use typographic apostrophes/quotes (’ “ ”);
`scdb.find` normalizes them. Legacy names come from Lawyers' Edition and may
differ from common short names.

**Natural court codes** don't always match observed membership (see
`natural_courts.csv` and analysis_guide.md §1). Natural courts 101 (Jay 1) and
1708 (Roberts 8, the post-Ginsburg vacancy) have no decided cases.

**lawMinor** is free text with stray values ("NA", occasional dates).

**Ten-member Court.** Cases in the 1863–1864 terms can have 10 justice rows.

**CCAD quirks.** Three places where the CCAD codebook and the data disagree, all
established empirically and documented with the evidence in `coa.md`:

1. The disposition columns are described as using "the SCDB scheme" but are a
   *permutation* of it (codes 1-8 sit one below SCDB's; 9 and 0 wrap around).
   `coa_disposition_to_scdb()` handles it. CCAD code 11 has no SCDB equivalent and
   maps to SCDB 7 on the codebook's own recommendation.
2. The front matter says *every* direction variable uses the Songer convention.
   That holds only for the reproduced `songer_gt_*` fields; the LLM-coded direction
   columns are already in SCDB coding (1 conservative, 2 liberal, 3 unspecifiable)
   and must not be remapped. Remapping them makes liberal decisions vanish into
   "mixed" and puts the Ninth Circuit at 7% liberal instead of 34-48%.
3. `songer_gt_supct == 0` is presented as meaning the Supreme Court never reviewed
   the case. It does not: *Service v. Dulles*, *Storer Broadcasting*,
   *Massachusetts Bonding* and *FPC v. Memphis Light* are all flagged 0 despite
   being reversed by the Court. Use the flag for recall, never as a negative.

Also: `circuit` is missing for 59,266 cases, nearly all pre-1891 old-circuit-court
rows; `author_*` is blank for per curiam opinions and unmatched authors (8.6%);
`citation` is blank for 28,150 cases, concentrated in the 2020s where F.4th volumes
were unassigned at build time; and `songer_gt_casenum` is not unique (two KH-update
collisions), so key on `caseid`.

## Updating to a new release

1. Download the new citation-organized CSVs (case- and justice-centered) for the
   Modern release, and the Legacy files if a new Legacy release exists.
2. Put all four in one folder and run
   `python scripts/build_combined.py --src <folder>` (picks the highest-numbered
   release of each kind; rewrites data/ and regenerates justices.csv and
   natural_courts.csv).
3. If a new codebook PDF is released, run
   `python scripts/parse_codebook.py <codebook.pdf>` (needs `pdftotext`), then
   rebuild so the derived tables pick up new labels.
4. Re-check this file's quirks (e.g. whether undocumented codes got labels) and
   update the release table above and the SKILL.md header.

For a new CCAD release:

1. On a machine with R and the release's RData (the load needs ~6-8 GB of RAM),
   run `Rscript scripts/coa_slice.R` from the folder holding it. It writes
   `coa_columns.csv.gz` (all 809 columns documented), `coa_link.csv.gz` (every case,
   the bundled columns) and `coa_scotus_bridge.csv.gz`.
2. Run `python scripts/build_coa.py --coa coa_link.csv.gz`. It rebuilds both tables
   and the manifest, and bundles whatever judge columns the slice carries, so
   widening `want` in the R script is all it takes to add more.
3. **Re-check the three code-scheme quirks above against the new data**, since they
   are the codebook's own errors and may be fixed (or may move). The two
   reproducible tests are in `coa.md`: the criminal-appeal disposition cross-tab for
   direction, and the issue-area distribution of direction code 3.
4. Re-run the validations in `coa.md` and update the tier table there if the recall
   or false-positive figures move.

## Open threads and working constraints

Not about the data itself, but about working on it. Written down because these
otherwise live only in whichever conversation discovered them.

### The per-circuit seat charts are complete

All thirteen are built, in `../docs/*_circuit_seats.html`, each from
`scripts/build_seat_chart.py --circuit N --notes scripts/seat_notes/circuit-NN.html`
and then `scripts/wrap_artifact.py`. The palette is fixed in the builder so the thirteen stay comparable; don't
retune it for one court.

Judgeships that cross courts show up on two charts, which is a feature of the
FJC seat IDs rather than a bug: Martin Knapp's Mann-Elkins judgeship is seat 5
on the Second and seat 3 on the Fourth; the twelve seats that end in 1981 on the
Fifth are the Eleventh's twelve; the Eighth's seats 1 and 2 end in 1929 where
the Tenth's begin; and the D.C. Circuit's seat 8 reappears as the Ninth's lane
30 after the Court Security Improvement Act of 2007 moved the judgeship.

### Two name-matching faults, found via Terence Evans

He had no score on the Seventh Circuit chart although the JCS release scores
him. Two separate causes, both now fixed in `scripts/matchjcs.py`:

1. **A comma bug in `name_tokens`.** Commas survive the character filter so the
   partition on the first comma works, but they were never stripped afterwards,
   so a suffix after a second comma left a token spelled `"salvador,"`. Any
   name of the form `Surname, Given, Jr.` failed to match. This cost Salvador
   Mendoza (9th), James Hunter III (3rd) and John Biggs Jr. (3rd).
2. **`GIVEN_ALIASES`**, a short, hand-checked table of given-name variants that
   block an otherwise certain match. Found by listing unmatched judges with
   exactly one same-surname JCS entry in the same circuit, then confirming each
   by hand. Nicknames: Brad/Bradley Garcia (D.C.), Andy/Andrew Oldham (5th).
   **Misspellings in the JCS release itself**, which should be fixed at source
   rather than aliased here: `Evans, Terrance` should be Terence, and
   `Rao, Naomi` should be Neomi.

Together these recovered 8 occupancies (690 scored to 698) and 6 home states
(612 to 618). The same listing showed ten more same-surname pairs that are
genuinely different people and must not be matched, so fuzzy given-name
matching is the wrong fix here; the explicit table is deliberate.

Two JCS rows carry no score anyway and so gain nothing, but are worth noting as
source errors: `Sibley, Samuel` is missing Samuel Hale Sibley's middle name and
`Hutcheson, John Chappell, Jr.` should be Joseph.

### A home-state error in the research master

The master records **Morris S. Arnold** (Eighth Circuit, seat 9, 1992-2005) as
`state_abbrev = AZ`, `state_nm = Arizona`. He is an Arkansas judge, and Arizona
is not in the Eighth Circuit; his brother Richard S. Arnold is correctly `AR`.
Because the GHP construction keys on home-state senators, this may affect his
score and not only the `state` column. Left as the master has it rather than
patched here, and noted on the Eighth Circuit chart.

### Home states come from the research master, not the public release

The published JCS appeals-judge table carries no home state, so the `state`
column in `data/coa/coa_seat_spells.csv.gz` is filled from Chad's research
master (`judge_master_base_YYYY_with_jcs.dta`, column `state_abbrev`, with
`ZUSA` meaning no home state). That file is **not in this repo** and is not
public, so the rebuild needs it supplied:

```bash
python scripts/build_seats.py --fjc ../fjc-raw/federal-judicial-service.csv.gz \
    --states <judge master .dta> --out data/coa
```

`--states` uses the master for home states ONLY and leaves the scores on the
bundled `jcs("coa")` table, which is the score of record. `--master` is the older
flag and takes both from the master; the two are alternatives. Current coverage
is 612 of 868 appointments. The gap is mostly pre-1950 judges absent from the
master, plus the D.C. and Federal Circuits, which are nationwide courts whose
seats are not tied to a state and so are correctly blank.

### R cannot be executed in the Claude container

There is no R in it, and the CRAN and apt mirrors are off the sandbox allowlist,
so changes to `scdb.R` or `coalition_median.R` written there ship unverified. The
workaround used so far is to port the logic to Python against the same data and
check the outputs agree — for `coalition_median.R`, 9,401 cases and an identical
per-term winner list. Run R changes locally before trusting them.

### Chart conventions

Both chart pages share one diverging palette. The seat charts use it as a
**continuous** ramp: a bar's fill mixes pale-to-deep by `min(|jcs| / 0.70, 1)`,
so darkness is proportional to extremity and two judges a tenth apart never
share a fill. It replaced four fixed bins, which on a court whose scores cluster
(the Federal Circuit) collapsed 24 scored occupancies into two flat colours and
made a +0.557 look far more extreme than a -0.438 purely because 0.50 fell
between them. Label ink flips from dark to light where the fill passes relative
luminance 0.1845; that point differs by arm and by theme, so each has its own
measured `--flip-*`, and the worst text contrast across all 868 bars is 4.45:1.
A per-judge or per-justice *categorical* palette is not
an option — past about three series a scatter cannot clear colorblind separation
floors — so identity goes on direct labels and colour carries polarity only. Reuse
the same palette for the remaining circuits.

### Getting raw files into the container

Staging files off the iMac through the device bridge has returned HTTP 401, and the
device shell has no GitHub access either. The repo routes around both: the FJC
export lives in `../fjc-raw/`, so no transfer is needed to rebuild the seat tables.
If another raw file is ever needed, pushing it to the repo from the Mac is the
path that works.

### "Left by" means leaving the seat, not the bench

A judge vacates a judgeship on taking senior status; the FJC's termination reason
("Death", "Retirement") can be decades later and describes leaving the bench. A
seat chart has to use the first. `build_seat_chart.py` therefore labels an
occupancy "Senior status" whenever it ends in the senior-status year, and carries
the termination reason separately into the tooltip as "Left bench by".

This matters a lot: it is 17 of 37 occupancies on the First Circuit and 34 of 83
on the Second. Both published pages were regenerated under the corrected rule
once the home states were available, so the First and Second Circuit charts now
agree with each other and with their own standfirsts. Any further circuit built
with `build_seat_chart.py` inherits the rule.

### Deliverable convention

Analyses built from this repo come with R code that reproduces them. How the
numbers get computed along the way doesn't matter; what gets handed over does.
`scripts/coalition_median.R` is the pattern — the method stated in the header,
base R, no dependencies beyond `scdb.R`, and the sample size and caveats printed
by the script itself rather than left in a chat.
