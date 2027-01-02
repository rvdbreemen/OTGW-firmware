"""Build the shareable report page from tpl.html and the result CSVs.

The page is one self-contained HTML file: tpl.html holds text, style and chart
code, and the marker /*DATA*/ is replaced by the runs as a JSON array. Each run
carries `l`, the key the charts select on:

    4   results.csv          rule of today (4 hour limit), first study
    8   results-limit8.csv   8 hour limit, first study
    40  fix/final.csv        rule of today, final run (top chart)
    3   fix/final.csv        room-moving rule 0.03 C, final run (top chart)

Only the runs of the top chart are taken from fix/final.csv: slow house
(100 h), 4 points mild, start 0.8.

Usage: python docs/sat/sim-2001/page/build.py [out.html]
Default output is index.html next to this file (not committed).
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parent
TOP_CHART_RULES = {"1,0": 40, "1,0.03": 3}


def trace(row):
    """Steps of the coefficient as [[day, value], ...]; must end at the end value."""
    steps = [[float(x) for x in s.split(":")] for s in row["trace"].split(";") if s]
    last = steps[-1][1] if steps else float(row["start"])
    assert abs(last - float(row["end"])) < 0.006, row
    return steps


def rows(name):
    with open(SIM / name, newline="", encoding="utf-8") as fh:
        yield from csv.DictReader(fh)


def runs():
    for key, name in ((4, "results.csv"), (8, "results-limit8.csv")):
        for r in rows(name):
            yield dict(l=key, n=r["schedule"], h=int(r["tau"]), s=float(r["start"]),
                       c=float(r["counted_per_day"]), t=trace(r))
    for r in rows("fix/final.csv"):
        if (r["schedule"], r["tau"], r["start"]) != ("4 points mild", "100", "0.8"):
            continue
        yield dict(l=TOP_CHART_RULES[r["rule"]], n=r["schedule"], h=100, s=0.8,
                   c=float(r["counted_per_day"]), t=trace(r))


def main(out):
    data = [json.dumps(r, separators=(",", ":")) for r in runs()]
    tpl = (HERE / "tpl.html").read_text(encoding="utf-8")
    assert tpl.count("/*DATA*/") == 1
    html = tpl.replace("/*DATA*/", "[\n" + ",\n".join(data) + "]")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    print("%s: %d runs, %d lines, %d bytes" % (out, len(data), html.count("\n"), len(html.encode("utf-8"))))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / "index.html")
