#!/usr/bin/env python
"""Row-parity instrument: monotone DP alignment of render baselines vs scan ink rows.
Filters thin rule rows (<5px ink height) and the furniture band. Prints the
worst contiguous run of deltas per block boundary so row_gap fixes read off
directly, then a verdict line: WITHIN TOLERANCE / OUT OF TOLERANCE /
LOW-CONFIDENCE. LOW-CONFIDENCE means the alignment itself is not trustworthy on
that sheet (a narrow column window over skewed or pen-marked print does that),
and it must never be read as a pass — widen the window or sign the page off
visually. Usage: lineparity.py SCAN PAGE_BOX_X,Y,W,H PDF PAGE COLX_PX [WIDTH_PX]
"""
import sys
import numpy as np
from PIL import Image
import pymupdf

scan, box, pdf, page = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
COLX = float(sys.argv[5])
WIN = float(sys.argv[6]) if len(sys.argv) > 6 else 50.0
x, y, w, h = map(float, box.split(","))
S = 200 / 72
sx0, sx1 = int(COLX) - 2, int(COLX) - 2 + int(WIN)   # page_box is already in scan px
a = np.asarray(Image.open(scan).convert("L")).astype(np.int32)
dark = (a == 0)[:, sx0:sx1]
prof = dark.sum(axis=1)

def bands(prof, thr=1, gap=6, minh=8, maxh=95):
    out, s = [], None
    for i, v in enumerate(prof):
        if v > thr and s is None: s = i
        elif v <= thr and s is not None:
            if i - s >= minh and i - s <= maxh: out.append((s, i))
            s = None
    if s is not None: out.append((s, len(prof)))
    return out

def rows_from(bnds):
    # merge bands split by thin intra-row gaps (ascender/descender): pitch-aware
    cs = sorted((b0 + b1) / 2 for b0, b1 in bnds)
    m = []
    for c in cs:
        if m and c - m[-1][-1] < 17: m[-1].append(c)
        else: m.append([c])
    return [float(np.mean(r)) for r in m]

sc = np.array(rows_from(bands(prof)))
sc = sc[10 * S < sc]                  # drop above-page junk
sc = sc / S                           # px -> pt within page box

doc = pymupdf.open(pdf)
pg = doc[page - 1]
bl = []
for b in pg.get_text("dict")["blocks"]:
    for l in b.get("lines", []):
        for sp in l["spans"]:
            oy = sp["origin"][1]
            bl.append((oy, sp["text"]))
bl.sort()
lines, last = [], None
for oy, t in bl:
    if oy > 688: continue              # furniture band
    if last is not None and abs(oy - last[0]) < 1.5:
        last[1] += " " + t
    else:
        last = [oy, t]; lines.append(last)
rend = np.array([l[0] for l in lines])

# DP align: monotone, allow skips both sides; cost = |r - s - shift|
NR, NS = len(rend), len(sc)
if NR == 0 or NS == 0: sys.exit("no rows")
# coarse global shift: match first text row (avoid furniture bias)
shift = sc[int(NS/4)] - rend[int(NR/4)]
INF = 1e9
dp = np.full((NR+1, NS+1), INF); bt = np.zeros((NR+1, NS+1), np.int8)
dp[0, 0] = 0
gapcost = 3.0
for i in range(NR+1):
    for j in range(NS+1):
        if i == 0 and j == 0: continue
        best, b = INF, 0
        if i > 0 and j > 0:
            c = dp[i-1, j-1] + abs((rend[i-1] + shift) - sc[j-1])
            if c < best: best, b = c, 1
        if i > 0:
            c = dp[i-1, j] + gapcost
            if c < best: best, b = c, 2
        if j > 0:
            c = dp[i, j-1] + gapcost
            if c < best: best, b = c, 3
        dp[i, j], bt[i, j] = best, b
# backtrack
pairs = []
i, j = NR, NS
while i > 0 or j > 0:
    b = bt[i, j]
    if b == 1: pairs.append((i-1, j-1)); i -= 1; j -= 1
    elif b == 2: i -= 1
    else: j -= 1
pairs.reverse()
print(f"# {scan.split('/')[-1]} p{page}: render={NR} scan={NS} shift={shift:.1f} window={WIN:.0f}px")
prev = None
deltas = []
steps = 0
for i, j in pairs:
    d = sc[j] - (rend[i] + shift)
    deltas.append(abs(d))
    step = "" if prev is None or abs(d - prev) < 4 else "  <== STEP"
    if step: steps += 1
    print(f"  r{rend[i]:7.1f}  s{sc[j]:7.1f}  d{d:+6.1f}  {lines[i][1][:50]}{step}")
    prev = d

if not deltas:
    sys.exit("# verdict: LOW-CONFIDENCE — no rows aligned; this run decides nothing")
cov = len(pairs) / max(1, min(NR, NS))
mx = max(deltas)
run = mxrun = 0
for d in deltas:
    run = run + 1 if d >= 8 else 0
    mxrun = max(mxrun, run)
big14 = sum(1 for d in deltas if d >= 14)
print(f"# summary: pairs={len(pairs)}/{min(NR, NS)} coverage={cov:.2f} max|d|={mx:.1f} "
      f"steps={steps} rows>=14pt={big14} longest_run>=8pt={mxrun}")
# An alignment that matched only part of the page, or that needed a large global
# shift to do it, says nothing about layout fidelity — say so instead of printing
# a small max delta that a reader would take for a pass.
if cov < 0.85 or abs(shift) >= 30:
    v = (f"LOW-CONFIDENCE — only {cov:.0%} of rows aligned, global shift {shift:.1f}pt; "
         f"this run cannot decide row parity (widen the column window, or sign the page off visually)")
elif big14 or mx >= 8:
    v = (f"OUT OF TOLERANCE — max|d|={mx:.1f}pt, {big14} rows at >=14pt, "
         f"longest run >=8pt = {mxrun}")
else:
    v = f"WITHIN TOLERANCE — max|d|={mx:.1f}pt on {len(pairs)} aligned rows, no sustained offset"
print("# verdict: " + v)
