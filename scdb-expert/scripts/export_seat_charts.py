#!/usr/bin/env python3
"""Export every circuit's seat history as data tables and static plots.

Writes, under --out (default ../exports):

    tables/circuit-NN-name.csv     one row per occupancy, per circuit
    tables/all_circuits_seats.csv  the same rows for all thirteen, concatenated
    plots/circuit-NN-name.png      the timeline, 2x raster, for slides
    plots/circuit-NN-name.pdf      the same, vector, for print

The tables come from the same `collect()` the chart builder uses, so a CSV row
and a chart bar can never disagree. The plots are rendered from the committed
pages in ../docs, with the occupancy table and footer hidden, so they are the
chart exactly as published.

    python scripts/export_seat_charts.py                 # everything
    python scripts/export_seat_charts.py --tables-only   # skip the browser

Rendering needs Playwright with Chromium. Without it, --tables-only still works.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_seat_chart as bsc  # noqa: E402
import scdb  # noqa: E402

CIRCUITS = list(range(1, 14))
SLUG = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth",
        7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth", 11: "eleventh",
        12: "dc", 13: "federal"}

COLS = ["circuit", "circuit_name", "seat_no", "seat_id", "creating_statute",
        "seat_first_year", "occupancy", "judge_name", "state", "jcs",
        "year_from", "year_to", "still_sitting", "left_seat_by", "left_bench_by"]


def rows_for(circuit, y1):
    """One row per occupancy, matching the published chart row for row."""
    import pandas as pd
    seats = scdb.seats()
    spells = scdb.seats("spells")
    s = seats[seats.circuit == circuit].sort_values("seat_no")
    sp = spells[spells.circuit == circuit].sort_values(["seat_no", "occupancy"])
    out = []
    for seat in s.itertuples():
        for r in sp[sp.seat_no == seat.seat_no].itertuples():
            why, after = bsc.left_by(r)
            out.append({
                "circuit": circuit,
                "circuit_name": seat.circuit_name,
                "seat_no": int(seat.seat_no),
                "seat_id": seat.seat_id,
                "creating_statute": "" if pd.isna(seat.created_by) else seat.created_by,
                "seat_first_year": int(seat.first_year),
                "occupancy": int(r.occupancy),
                "judge_name": r.judge_name,
                "state": "" if pd.isna(r.state) else r.state,
                "jcs": "" if pd.isna(r.jcs) else round(float(r.jcs), 4),
                "year_from": int(r.occ_start),
                "year_to": y1 if r.sitting else int(r.occ_end),
                "still_sitting": int(bool(r.sitting)),
                "left_seat_by": why,
                "left_bench_by": after,
            })
    return out


def write_tables(out_dir, y1):
    tdir = os.path.join(out_dir, "tables")
    os.makedirs(tdir, exist_ok=True)
    everything = []
    for c in CIRCUITS:
        rows = rows_for(c, y1)
        everything += rows
        path = os.path.join(tdir, f"circuit-{c:02d}-{SLUG[c]}.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows)
        print(f"  {os.path.relpath(path, out_dir)}  {len(rows)} rows")
    path = os.path.join(tdir, "all_circuits_seats.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(everything)
    print(f"  {os.path.relpath(path, out_dir)}  {len(everything)} rows")
    return len(everything)


# hide everything but the first card, so the export is the timeline alone
TRIM = """
  const cards = document.querySelectorAll('.card');
  for (let i = 1; i < cards.length; i++) cards[i].remove();
  const f = document.querySelector('footer'); if (f) f.remove();
  const w = document.querySelector('.wrap');
  w.style.paddingBlock = '24px';
  document.querySelector('.scroller').style.overflow = 'visible';
"""


def render(out_dir, docs_dir, width):
    from playwright.sync_api import sync_playwright
    pdir = os.path.join(out_dir, "plots")
    os.makedirs(pdir, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for c in CIRCUITS:
            src = os.path.join(docs_dir, f"{SLUG[c]}_circuit_seats.html")
            if not os.path.exists(src):
                print(f"  skipped circuit {c}: no {os.path.basename(src)}")
                continue
            base = f"circuit-{c:02d}-{SLUG[c]}"

            # PNG at 2x, light theme, chart only
            ctx = browser.new_context(viewport={"width": width, "height": 900},
                                      device_scale_factor=2, color_scheme="light")
            page = ctx.new_page()
            page.goto("file://" + os.path.abspath(src))
            page.wait_for_timeout(600)
            page.evaluate(TRIM)
            page.wait_for_timeout(150)
            png = os.path.join(pdir, base + ".png")
            page.locator(".wrap").screenshot(path=png)
            ctx.close()

            # PDF, vector, sized to the trimmed content
            ctx = browser.new_context(viewport={"width": width, "height": 900},
                                      color_scheme="light")
            page = ctx.new_page()
            page.goto("file://" + os.path.abspath(src))
            page.wait_for_timeout(600)
            page.evaluate(TRIM)
            page.wait_for_timeout(150)
            h = page.evaluate("Math.ceil(document.querySelector('.wrap').getBoundingClientRect().height) + 8")
            pdf = os.path.join(pdir, base + ".pdf")
            page.pdf(path=pdf, width=f"{width}px", height=f"{h}px",
                     print_background=True, margin={"top": "0", "bottom": "0",
                                                    "left": "0", "right": "0"})
            ctx.close()
            print(f"  {base}.png + .pdf  ({h}px tall)")
        browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "..", "..", "exports"))
    ap.add_argument("--docs", default=os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "..", "..", "docs"))
    ap.add_argument("--width", type=int, default=1200,
                    help="render width in CSS px; the chart needs at least 1010")
    ap.add_argument("--tables-only", action="store_true")
    a = ap.parse_args()
    out = os.path.normpath(a.out)

    print("tables:")
    n = write_tables(out, 2026)
    if not a.tables_only:
        print("plots:")
        render(out, os.path.normpath(a.docs), a.width)
    print(f"\n{n} occupancies exported to {out}")


if __name__ == "__main__":
    main()
