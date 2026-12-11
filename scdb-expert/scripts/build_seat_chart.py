#!/usr/bin/env python3
"""Build the seat-history chart for one court of appeals.

One lane per authorized judgeship on a shared time axis, each occupancy filled
by the occupant's Judicial Common Space score, plus a full occupancy table.

    python scripts/build_seat_chart.py --circuit 2 --out /tmp/second.html
    python scripts/build_seat_chart.py --circuit 2 --notes notes.html --out out.html

The page is written in the Artifact source convention: no doctype, html, head or
body tags, since the artifact publisher supplies those. To serve it from
../docs/ instead, pass it through scripts/wrap_artifact.py afterwards.

--notes takes a file of <p>...</p> paragraphs for the footer. They are
circuit-specific editorial, so there is no sensible default; without the flag
the footer carries only the provenance line.

Palette, bins (|0.15| / |0.30| / |0.50|) and layout are fixed here on purpose:
the circuits are meant to be comparable to one another, so do not retune them
for a single court. See references/data_notes.md.
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scdb  # noqa: E402

ORDINAL_WORD = {
    1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven",
    8: "Eight", 9: "Nine", 10: "Ten", 11: "Eleven", 12: "Twelve",
    13: "Thirteen", 14: "Fourteen", 15: "Fifteen", 16: "Sixteen",
    17: "Seventeen", 18: "Eighteen", 19: "Nineteen", 20: "Twenty",
    21: "Twenty-one", 22: "Twenty-two", 23: "Twenty-three", 24: "Twenty-four",
    25: "Twenty-five", 26: "Twenty-six", 27: "Twenty-seven",
    28: "Twenty-eight", 29: "Twenty-nine", 30: "Thirty",
}


def court_name(circuit, circuit_name):
    """Full name of the court, as the FJC styles it."""
    if circuit == 12:
        return "U.S. Court of Appeals for the District of Columbia Circuit"
    if circuit == 13:
        return "U.S. Court of Appeals for the Federal Circuit"
    return f"U.S. Court of Appeals for the {circuit_name} Circuit"


def short_name(circuit, circuit_name):
    """Name for the browser tab and gallery."""
    if circuit == 12:
        return "D.C. Circuit Seats"
    if circuit == 13:
        return "Federal Circuit Seats"
    return f"{circuit_name} Circuit Seats"


def left_by(row):
    """How the occupancy ended, and what became of the judge afterwards.

    These are two different events and the distinction is the whole point of a
    seat chart. A judge vacates the judgeship on taking senior status; the FJC's
    termination reason ("Death", "Retirement") may be decades later and is about
    leaving the bench, not the seat. So the seat is vacated by senior status
    whenever the occupancy ends in the senior-status year, and the termination
    reason is carried separately for the tooltip.

    Returns (why, after) -- e.g. ("Senior status", "Death, 2009").
    """
    import pandas as pd
    because = row.left_because
    because = because.strip() if isinstance(because, str) and because.strip() else ""
    went_senior = not pd.isna(row.senior_year) and row.end == row.senior_year
    if went_senior:
        after = ""
        if because and not pd.isna(row.termination_year):
            after = f"{because}, {int(row.termination_year)}"
        return "Senior status", after
    return because, ""


def collect(circuit, y1):
    seats = scdb.seats()
    spells = scdb.seats("spells")
    s = seats[seats.circuit == circuit].sort_values("seat_no")
    sp = spells[spells.circuit == circuit].sort_values(["seat_no", "occupancy"])
    if s.empty:
        raise SystemExit(f"no seats found for circuit {circuit}")

    import pandas as pd
    out, has_state = [], False
    for seat in s.itertuples():
        occ = []
        for r in sp[sp.seat_no == seat.seat_no].itertuples():
            state = "" if pd.isna(r.state) else str(r.state)
            has_state = has_state or bool(state)
            end = y1 if r.sitting else int(r.occ_end)
            why, after = left_by(r)
            occ.append([
                r.judge_name,
                state,
                None if pd.isna(r.jcs) else round(float(r.jcs), 4),
                int(r.occ_start),
                end,
                why,
                bool(r.sitting),
                after,
            ])
        if not occ:
            continue
        # the FJC export is inconsistent about the space in "92 Stat.1629"
        statute = "" if pd.isna(seat.created_by) else str(seat.created_by)
        statute = re.sub(r"\s+", " ", statute).strip()
        statute = re.sub(r"\bStat\.(?=\d)", "Stat. ", statute)
        out.append({
            "no": int(seat.seat_no),
            "statute": statute,
            "year": int(seat.first_year),
            "occ": occ,
        })
    return out, has_state, s, sp


TEMPLATE = r"""<title>__TITLE__</title>
<meta name="claude:search" content="__SEARCH__">
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap">
<style>
/* Layout: __NLANES__ seat lanes on one shared __Y0__-__Y1__ time axis, then a full table.
   Ideology uses a validated diverging ramp: blue = liberal, red = conservative,
   binned at |0.15| / |0.30| / |0.50|. */
:root {
  --surface: #fcfcfb;
  --plane: #f9f9f7;
  --ink: #0b0b0b;
  --ink-2: #52514e;
  --muted: #898781;
  --grid: #e1e0d9;
  --axis: #c3c2b7;
  --hair: rgba(11, 11, 11, 0.10);

  --lib-1: #86b6ef; --lib-1-ink: #0b0b0b;
  --lib-2: #5598e7; --lib-2-ink: #0b0b0b;
  --lib-3: #256abf; --lib-3-ink: #ffffff;
  --lib-4: #104281; --lib-4-ink: #ffffff;
  --con-1: #ef9796; --con-1-ink: #0b0b0b;
  --con-2: #e86b6a; --con-2-ink: #0b0b0b;
  --con-3: #c22f2e; --con-3-ink: #ffffff;
  --con-4: #8f2222; --con-4-ink: #ffffff;
  --none: #e8e7e2; --none-ink: #52514e; --none-edge: #b5b3ab;

  --serif: "Source Serif 4", Georgia, "Times New Roman", serif;
  --sans: system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --surface: #1a1a19;
    --plane: #0d0d0d;
    --ink: #f0efec;
    --ink-2: #c3c2b7;
    --muted: #898781;
    --grid: #2c2c2a;
    --axis: #383835;
    --hair: rgba(255, 255, 255, 0.10);

    --lib-1: #1c5cab; --lib-1-ink: #ffffff;
    --lib-2: #2a78d6; --lib-2-ink: #ffffff;
    --lib-3: #5598e7; --lib-3-ink: #0b0b0b;
    --lib-4: #9ec5f4; --lib-4-ink: #0b0b0b;
    --con-1: #8f2222; --con-1-ink: #ffffff;
    --con-2: #c22f2e; --con-2-ink: #ffffff;
    --con-3: #e34948; --con-3-ink: #ffffff;
    --con-4: #f4a3a2; --con-4-ink: #0b0b0b;
    --none: #383835; --none-ink: #c3c2b7; --none-edge: #52514e;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --surface: #1a1a19;
  --plane: #0d0d0d;
  --ink: #f0efec;
  --ink-2: #c3c2b7;
  --muted: #898781;
  --grid: #2c2c2a;
  --axis: #383835;
  --hair: rgba(255, 255, 255, 0.10);

  --lib-1: #1c5cab; --lib-1-ink: #ffffff;
  --lib-2: #2a78d6; --lib-2-ink: #ffffff;
  --lib-3: #5598e7; --lib-3-ink: #0b0b0b;
  --lib-4: #9ec5f4; --lib-4-ink: #0b0b0b;
  --con-1: #8f2222; --con-1-ink: #ffffff;
  --con-2: #c22f2e; --con-2-ink: #ffffff;
  --con-3: #e34948; --con-3-ink: #ffffff;
  --con-4: #f4a3a2; --con-4-ink: #0b0b0b;
  --none: #383835; --none-ink: #c3c2b7; --none-edge: #52514e;
}

body {
  margin: 0;
  background: var(--plane);
  color: var(--ink);
  font-family: var(--sans);
  font-size: 14px;
  line-height: 1.5;
}
.wrap {
  max-width: 1120px;
  margin: 0 auto;
  padding-left: max(16px, env(safe-area-inset-left, 0px));
  padding-right: max(16px, env(safe-area-inset-right, 0px));
  padding-block: 32px 48px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}
h1 {
  font-family: var(--serif);
  font-weight: 600;
  font-size: clamp(26px, 5vw, 38px);
  letter-spacing: -0.015em;
  line-height: 1.12;
  margin: 0;
  text-wrap: balance;
}
.standfirst {
  margin: 0;
  max-width: 62ch;
  color: var(--ink-2);
  font-size: 15px;
}
h2 {
  font-family: var(--serif);
  font-weight: 600;
  font-size: 19px;
  margin: 0 0 2px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--hair);
  border-radius: 8px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}
.eyebrow {
  font-size: 11px;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  color: var(--muted);
}

/* ---- legend ---- */
.legend { display: flex; flex-wrap: wrap; gap: 18px; align-items: flex-end; }
.ramp { display: flex; flex-direction: column; gap: 5px; }
.ramp-swatches { display: flex; }
.ramp-swatches span {
  width: 30px; height: 13px;
  border-top: 1px solid var(--hair); border-bottom: 1px solid var(--hair);
}
.ramp-scale {
  display: flex; justify-content: space-between;
  font-size: 11px; color: var(--muted);
  font-variant-numeric: tabular-nums;
}
.key { display: flex; align-items: center; gap: 7px; font-size: 12px; color: var(--ink-2); }
.key i {
  width: 16px; height: 13px; display: inline-block; border-radius: 2px;
  background: var(--none); border: 1px dashed var(--none-edge);
}

/* ---- timeline ---- */
.scroller { overflow-x: auto; }
.chart { min-width: 860px; }
.axis-top, .axis-bot {
  display: grid;
  grid-template-columns: 148px 1fr;
  font-size: 11px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}
.ticks { position: relative; height: 16px; }
.ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.lanes { display: flex; flex-direction: column; gap: 7px; margin: 5px 0; }
.lane { display: grid; grid-template-columns: 148px 1fr; align-items: stretch; gap: 10px; }
.lane-label { display: flex; flex-direction: column; justify-content: center; gap: 1px; }
.lane-label b { font-size: 13px; font-weight: 600; }
.lane-label small { font-size: 10.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
.track {
  position: relative;
  height: 38px;
  background:
    repeating-linear-gradient(to right, var(--grid) 0 1px, transparent 1px var(--decade));
  border-left: 1px solid var(--axis);
  border-bottom: 1px solid var(--grid);
  min-width: 0;
}
.bar {
  position: absolute; top: 3px; bottom: 3px;
  border: none; padding: 0 6px;
  border-radius: 3px;
  font: inherit; font-size: 11.5px;
  display: flex; align-items: center; gap: 5px;
  overflow: hidden; white-space: nowrap;
  cursor: pointer;
  box-shadow: 0 0 0 2px var(--surface);
  text-align: left;
}
.bar:focus-visible { outline: 2px solid var(--ink); outline-offset: 1px; z-index: 5; }
.bar .nm { font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
.bar .sc { font-variant-numeric: tabular-nums; opacity: 0.82; }
.bar.ongoing { border-top-right-radius: 0; border-bottom-right-radius: 0; }
.l1 { background: var(--lib-1); color: var(--lib-1-ink) }
.l2 { background: var(--lib-2); color: var(--lib-2-ink) }
.l3 { background: var(--lib-3); color: var(--lib-3-ink) }
.l4 { background: var(--lib-4); color: var(--lib-4-ink) }
.c1 { background: var(--con-1); color: var(--con-1-ink) }
.c2 { background: var(--con-2); color: var(--con-2-ink) }
.c3 { background: var(--con-3); color: var(--con-3-ink) }
.c4 { background: var(--con-4); color: var(--con-4-ink) }
.n0 {
  background: var(--none); color: var(--none-ink);
  border: 1px dashed var(--none-edge);
  padding: 0 5px;
}

/* ---- tooltip ---- */
#tip {
  position: fixed; z-index: 20; pointer-events: none;
  background: var(--surface); color: var(--ink);
  border: 1px solid var(--hair);
  border-radius: 6px; padding: 9px 11px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.16);
  font-size: 12px; max-width: 270px;
  display: flex; flex-direction: column; gap: 3px;
}
#tip b { font-size: 13px; }
#tip .row { color: var(--ink-2); }
#tip .row span { color: var(--ink); font-variant-numeric: tabular-nums; }

/* ---- table ---- */
table { border-collapse: collapse; width: 100%; font-size: 12.5px; }
caption { text-align: left; color: var(--muted); font-size: 11.5px; padding-bottom: 8px; }
th, td { padding: 6px 10px 6px 0; text-align: left; vertical-align: top; }
th { font-size: 11px; letter-spacing: 0.05em; text-transform: uppercase; color: var(--muted); font-weight: 600; border-bottom: 1px solid var(--axis); }
td { border-bottom: 1px solid var(--grid); }
.num { text-align: right; font-variant-numeric: tabular-nums; padding-right: 14px; }
tbody tr:hover td { background: var(--plane); }
.seatcell { font-weight: 600; }
footer { color: var(--muted); font-size: 12px; max-width: 70ch; }
footer p { margin: 0 0 6px; }
@media (max-width: 560px) {
  .axis-top, .axis-bot, .lane { grid-template-columns: 112px 1fr; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important } }
</style>

<div class="wrap">
  <header style="display:flex;flex-direction:column;gap:10px">
    <div class="eyebrow">__EYEBROW__</div>
    <h1>__H1__</h1>
    <p class="standfirst">Every seat on the court and everyone who has held it. A seat is an
    authorized judgeship, so a judge leaves it on taking senior status, not on leaving the
    bench. Fill shows the occupant's Judicial Common Space score.</p>
  </header>

  <section class="card">
    <div class="legend">
      <div class="ramp">
        <div class="eyebrow">Judicial Common Space score</div>
        <div class="ramp-swatches">
          <span style="background:var(--lib-4);border-left:1px solid var(--hair);border-radius:3px 0 0 3px"></span>
          <span style="background:var(--lib-3)"></span>
          <span style="background:var(--lib-2)"></span>
          <span style="background:var(--lib-1)"></span>
          <span style="background:var(--con-1)"></span>
          <span style="background:var(--con-2)"></span>
          <span style="background:var(--con-3)"></span>
          <span style="background:var(--con-4);border-right:1px solid var(--hair);border-radius:0 3px 3px 0"></span>
        </div>
        <div class="ramp-scale" style="width:240px">
          <span>&minus;0.70 liberal</span><span>0</span><span>conservative +0.70</span>
        </div>
      </div>
      <div class="key"><i></i> no score (appointed before 1924, or too recent)</div>
    </div>

    <div class="scroller">
      <div class="chart" id="chart"></div>
    </div>
  </section>

  <section class="card">
    <h2>Every occupancy</h2>
    <div class="scroller">
      <table id="tbl">
        <caption>__CAPTION__</caption>
        <thead>
          <tr>
            <th>Seat</th><th>#</th><th>Judge</th>__STATE_TH__
            <th class="num">JCS</th><th class="num">From</th><th class="num">To</th><th>Left by</th>
          </tr>
        </thead>
        <tbody></tbody>
      </table>
    </div>
  </section>

  <footer>
__NOTES__
  </footer>
</div>

<div id="tip" hidden></div>

<script>
const Y0 = __Y0__, Y1 = __Y1__, SPAN = Y1 - Y0 + 1;
const HAS_STATE = __HAS_STATE__;

// seat -> creating statute; occupancies in order
const SEATS = __SEATS__;

const bin = (v) => {
  if (v === null) return "n0";
  const a = Math.abs(v), arm = v < 0 ? "l" : "c";
  return arm + (a > 0.50 ? 4 : a > 0.30 ? 3 : a > 0.15 ? 2 : 1);
};
const surname = (n) => n.split(",")[0];
const pct = (y) => ((y - Y0) / SPAN) * 100;
const fmt = (v) => (v === null ? "—" : (v > 0 ? "+" : "−") + Math.abs(v).toFixed(3));

function ticks() {
  let h = '<div class="ticks">';
  const first = Math.ceil((Y0 + 4) / 20) * 20;
  for (let y = first; y <= Y1 - 5; y += 20) h += `<span style="left:${pct(y)}%">${y}</span>`;
  return h + "</div>";
}

const chart = document.getElementById("chart");
let html = `<div class="axis-top"><div></div>${ticks()}</div><div class="lanes">`;
for (const s of SEATS) {
  html += `<div class="lane"><div class="lane-label"><b>Seat ${s.no}</b>`
        + `<small>${s.statute} · ${s.year}</small></div>`
        + `<div class="track" style="--decade:${(10 / SPAN) * 100}%">`;
  for (const [name, st, jcs, a, b, why, on, after] of s.occ) {
    const w = ((b - a + 1) / SPAN) * 100;
    const label = w > 4.6
      ? `<span class="nm">${surname(name)}</span>`
        + (w > 8 && jcs !== null ? `<span class="sc">${fmt(jcs)}</span>` : "")
      : "";
    html += `<button class="bar ${bin(jcs)}${on ? " ongoing" : ""}"`
          + ` style="left:${pct(a)}%;width:${w}%"`
          + ` data-n="${name}" data-s="${st}" data-j="${jcs === null ? "" : jcs}"`
          + ` data-a="${a}" data-b="${on ? "present" : b}" data-w="${why}" data-f="${after}"`
          + ` aria-label="${surname(name)}, seat ${s.no}, ${a} to ${on ? "present" : b}">`
          + `${label}</button>`;
  }
  html += "</div></div>";
}
html += `</div><div class="axis-bot"><div></div>${ticks()}</div>`;
chart.innerHTML = html;

const tbody = document.querySelector("#tbl tbody");
let rows = "";
for (const s of SEATS) {
  s.occ.forEach(([name, st, jcs, a, b, why, on, after], i) => {
    rows += `<tr><td class="seatcell">${i === 0 ? "Seat " + s.no : ""}</td>`
          + `<td class="num">${i + 1}</td><td>${name}</td>`
          + (HAS_STATE ? `<td>${st || "—"}</td>` : "")
          + `<td class="num">${fmt(jcs)}</td><td class="num">${a}</td>`
          + `<td class="num">${on ? "present" : b}</td><td>${why || "—"}</td></tr>`;
  });
}
tbody.innerHTML = rows;

const tip = document.getElementById("tip");
function show(el) {
  const d = el.dataset;
  tip.innerHTML = `<b>${d.n}</b>`
    + `<div class="row">Years <span>${d.a}–${d.b}</span></div>`
    + `<div class="row">JCS <span>${d.j === "" ? "no score" : fmt(parseFloat(d.j))}</span></div>`
    + (d.s ? `<div class="row">Home state <span>${d.s}</span></div>` : "")
    + (d.w ? `<div class="row">Left seat by <span>${d.w}</span></div>` : "")
    + (d.f ? `<div class="row">Left bench by <span>${d.f}</span></div>` : "");
  tip.hidden = false;
  const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
  let x = r.left + r.width / 2 - t.width / 2;
  x = Math.max(8, Math.min(x, window.innerWidth - t.width - 8));
  let y = r.top - t.height - 8;
  if (y < 8) y = r.bottom + 8;
  tip.style.left = x + "px";
  tip.style.top = y + "px";
}
const hide = () => { tip.hidden = true; };
for (const b of chart.querySelectorAll(".bar")) {
  b.addEventListener("pointerenter", () => show(b));
  b.addEventListener("focus", () => show(b));
  b.addEventListener("pointerleave", hide);
  b.addEventListener("blur", hide);
  b.addEventListener("click", () => show(b));
}
document.addEventListener("scroll", hide, true);
</script>
"""

PROVENANCE = (
    "    <p>Succession comes from the Federal Judicial Center&rsquo;s official seat "
    "identifiers. Scores are Judicial Common Space, time-invariant per judge, and are "
    "unavailable for judges appointed before 1924 and for the most recent appointees.</p>"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circuit", type=int, required=True,
                    help="1-11, 12 for D.C., 13 for Federal")
    ap.add_argument("--y1", type=int, default=2026, help="right edge of the axis")
    ap.add_argument("--notes", default=None,
                    help="file of <p> paragraphs for the footer")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    seats, has_state, s, sp = collect(a.circuit, a.y1)
    cname = str(s.circuit_name.iloc[0])
    y0 = int(s.first_year.min())
    n_seats, n_occ = len(seats), sum(len(x["occ"]) for x in seats)
    live = int(s.filled_now.sum())

    notes = PROVENANCE
    if a.notes:
        with open(a.notes, encoding="utf-8") as fh:
            notes = fh.read().rstrip("\n") + "\n" + PROVENANCE

    page = (TEMPLATE
            .replace("__TITLE__", html.escape(short_name(a.circuit, cname)))
            .replace("__EYEBROW__", html.escape(court_name(a.circuit, cname)))
            .replace("__SEARCH__", html.escape(
                f"A timeline of every authorized judgeship on the "
                f"{court_name(a.circuit, cname)}, {y0} to {a.y1}, with one lane per seat "
                f"and a bar for each judge who has held it. Bar colour shows the judge's "
                f"Judicial Common Space ideology score, blue for liberal and red for "
                f"conservative. Below the chart is a table of all {n_occ} occupancies with "
                f"dates, home states and how each judge left the seat. A seat history or "
                f"judicial succession chart for a federal court of appeals.", quote=True))
            .replace("__H1__", f"{ORDINAL_WORD.get(n_seats, n_seats)} judgeships, "
                               f"{y0} to {a.y1}")
            .replace("__CAPTION__", f"{n_occ} occupancies. Scores are Judicial Common "
                                    f"Space, time-invariant per judge.")
            .replace("__STATE_TH__", "<th>State</th>" if has_state else "")
            .replace("__NOTES__", notes)
            .replace("__NLANES__", str(n_seats))
            .replace("__HAS_STATE__", "true" if has_state else "false")
            .replace("__Y0__", str(y0))
            .replace("__Y1__", str(a.y1))
            .replace("__SEATS__", json.dumps(seats, indent=2, ensure_ascii=False)))

    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"{a.out}: circuit {a.circuit} ({cname}), {n_seats} seats "
          f"({live} filled now), {n_occ} occupancies, {y0}-{a.y1}, "
          f"state column {'on' if has_state else 'off'}, {len(page)/1024:.0f} KB")


if __name__ == "__main__":
    main()
