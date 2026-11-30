#!/usr/bin/env python
"""colmeasure.py BOOK_DIR — measure the printed type column from the SOURCE SHEETS so the layout
fidelity claim has a source-side number that anyone can re-run.

Sheets are photographed at slightly different scales (a page box can be 1348 or 1400 px for the
same nominal page), so every result is normalised to a fraction of the sheet's own paper width
before being compared with the design column. Sparse halftone dots and thin pen strokes are
rejected by requiring a column of ink to span at least --minrows scan lines, and only bands that
look like printed lines (height, width) are measured. Percentiles are reported because first
lines are indented and short block-final lines do not reach the right edge.
"""
import argparse, json, pathlib, statistics as st
import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("book")
ap.add_argument("--minrows", type=int, default=3, help="ink must span this many scan lines to count")
ap.add_argument("--lo", type=float, default=40.0, help="ignore ink this close to the paper edge (pt)")
ap.add_argument("--dpi", type=float, default=200.0)
a = ap.parse_args()

B = pathlib.Path(a.book)
g = json.loads((B / "book.json").read_text())["geom"]
S = a.dpi / 72
design = {"left": float(g["v_colx"]), "col": float(g["col"]), "page": float(g["pw"])}
fr_l = design["left"] / design["page"]
fr_r = (design["left"] + design["col"]) / design["page"]
print(f"design column: x {design['left']:.1f}..{design['left']+design['col']:.1f} pt on a "
      f"{design['page']:.0f} pt page  = {fr_l:.4f}..{fr_r:.4f} of paper width")
print(f"filter: ink must span >= {a.minrows} scan lines; ink within {a.lo:.0f} pt of the paper edge ignored\n")

Ls, Rs, Ws = [], [], []
for f in sorted((B / "pages").glob("p*.json")):
    d = json.loads(f.read_text())
    if not d.get("blocks"):
        continue
    src = d.get("source") or {}
    if not src.get("page_box"):
        continue
    x0, y0, w0, h0 = src["page_box"]
    img = np.asarray(Image.open(B / src["scan"]).convert("L"))
    dark = (img == 0)
    y0i, y1i = int(y0), int(min(img.shape[0], y0 + h0))
    x0i, x1i = int(x0), int(min(img.shape[1], x0 + w0))
    sub = dark[y0i:y1i, x0i:x1i]
    # ignore the outer margin band where facing-page slivers and fore-edge ink live
    guard = int(a.lo * S)
    rows = sub.sum(axis=1)
    bands, s = [], None
    for i, v in enumerate(rows):
        if v > 4 and s is None:
            s = i
        elif v <= 4 and s is not None:
            if 9 <= i - s <= 45:
                bands.append((s, i))
            s = None
    if s is not None:
        bands.append((s, len(rows)))
    lefts, rights = [], []
    for t, b in bands:
        seg = sub[t:b, :]
        colhits = (seg.sum(axis=0) >= a.minrows)
        cols = np.where(colhits)[0]
        cols = cols[(cols > guard) & (cols < sub.shape[1] - guard)]
        if len(cols) < 30:
            continue
        lefts.append(cols[0] / S)
        rights.append(cols[-1] / S)
    if len(lefts) < 6:
        continue
    paper_pt = w0 / S
    lq = np.percentile(lefts, 10) / paper_pt
    rq = np.percentile(rights, 90) / paper_pt
    medw = (np.median(rights) - np.median(lefts)) / paper_pt
    verso = d.get("side", "v") == "v"
    # verso sheets have the fore edge on the left, recto on the right: mirror so both read inward
    if verso:
        lq_show, rq_show = lq, rq
    else:
        lq_show, rq_show = 1 - rq, 1 - lq
    Ls.append(lq_show); Rs.append(rq_show); Ws.append(rq_show - lq_show)
    print(f"  {f.name} {src['scan']:14s} {len(lefts):3d} lines, paper {paper_pt:5.1f} pt wide: "
          f"column {lq_show:.4f}..{rq_show:.4f} of paper width (width {rq_show-lq_show:.4f})")

if not Ls:
    raise SystemExit("no sheets measured")
ml, mr, mw = st.median(Ls), st.median(Rs), st.median(Ws)
print(f"\nsource median: column {ml:.4f}..{mr:.4f} of paper width, width {mw:.4f}")
print(f"design       : column {fr_l:.4f}..{fr_r:.4f} of paper width, width {fr_r-fr_l:.4f}")
print(f"agreement    : left {abs(ml-fr_l)*design['page']:+.2f} pt, right {abs(mr-fr_r)*design['page']:+.2f} pt, "
      f"width {abs(mw-(fr_r-fr_l))/(fr_r-fr_l)*100:.2f}% of the design column")
tol = 5.0
print(f"verdict: {'WITHIN' if abs(mw-(fr_r-fr_l))/(fr_r-fr_l)*100 <= tol else 'OUTSIDE'} the {tol:.0f}% tolerance "
      f"(n={len(Ws)} sheets; re-run: venv/bin/python bin/colmeasure.py <book-dir>)")
