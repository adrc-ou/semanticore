#!/usr/bin/env python
"""bandcrop.py — cut the SOURCE SCAN for a band of a page, so a sight judgment in a ledger can be
re-made by anyone instead of living in a scratch PNG.

  bandcrop.py PDF PAGE (--text NEEDLE | --y TOP BOT) [--out FILE] [--zoom N] [--full]

PDF coordinates are points, y measured from the top of the page (what pymupdf reports). A sheet is
photographed at a slightly different scale and skew from the page grid, so the crop is a WINDOW
(--lines model lines of context above and below the located text) rather than a claimed exact line:
nominal position plus window, and the reader confirms which line they are looking at from the words.
With --full the whole type column is cropped; otherwise the crop starts --width pt left of the mark.
"""
import argparse, json, pathlib, subprocess, sys
import pymupdf
from PIL import Image

S = 200 / 72
ROOT = pathlib.Path(__file__).resolve().parent.parent


def geom(pdf, page):
    """Locate the job dir from the artifact path, return page-box, column x and the sheet."""
    bookdir = pathlib.Path(pdf).resolve().parent.parent
    d = json.loads((bookdir / "pages" / f"p{page:03d}.json").read_text())
    g = json.loads((bookdir / "book.json").read_text())["geom"]
    colx = float(g["v_colx"]) if d.get("side", "v") == "v" else float(g["r_colx"])
    return bookdir, d, colx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf"); ap.add_argument("page", type=int)
    ap.add_argument("--text"); ap.add_argument("--y", nargs=2, type=float, metavar=("TOP", "BOT"))
    ap.add_argument("--out"); ap.add_argument("--zoom", type=float, default=2.5)
    ap.add_argument("--lines", type=float, default=2.0,
                    help="model lines (pitch) of context above and below; absorbs sheet skew")
    ap.add_argument("--width", type=float, default=108, help="pt of line to keep, left of the mark")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()

    bookdir, d, colx = geom(a.pdf, a.page)
    x0, y0, w0, h0 = d["source"]["page_box"]
    doc = pymupdf.open(a.pdf); pg = doc[a.page - 1]
    if a.text:
        hits = pg.search_for(a.text)
        if not hits:
            sys.exit(f"needle not found on page {a.page}: {a.text!r}")
        r = hits[0]
        top, bot, right = r.y0, r.y1, r.x1
    else:
        top, bot = a.y
        right = colx + float(json.loads((bookdir / "book.json").read_text())["geom"]["col"])
    pitch = float(json.loads((bookdir / "book.json").read_text())["geom"]["pitch"])
    pad = a.lines * pitch
    sy0, sy1 = y0 + (top - pad) * S, y0 + (bot + pad) * S
    if a.full:
        sx0, sx1 = x0 + (colx - 6) * S, x0 + (colx + 385 + 8) * S
    else:
        sx0, sx1 = x0 + max(colx - 4, right - a.width) * S, x0 + (right + 16) * S
    im = Image.open(bookdir / d["source"]["scan"]).convert("L")
    box = (int(max(0, sx0)), int(max(0, sy0)), int(min(im.width, sx1)), int(min(im.height, sy1)))
    crop = im.crop(box)
    crop = crop.resize((int(crop.width * a.zoom), int(crop.height * a.zoom)), Image.LANCZOS)
    out = a.out or str(ROOT / "work" / f"band_p{a.page:02d}_{int(top)}.png")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    crop.save(out)
    print(f"wrote {out}  {crop.size}")
    print(f"  re-make: bin/bandcrop.py {a.pdf} {a.page} "
          f"{'--text ' + repr(a.text) if a.text else '--y %g %g' % (a.y[0], a.y[1])} "
          f"--zoom {a.zoom} --lines {a.lines}{' --full' if a.full else ''} --out {out}")
    print(f"  sheet={d['source']['scan']} page_box={d['source']['page_box']} "
          f"located_pdf_pt=({top:.1f},{bot:.1f}) window=+-{pad:.1f}pt "
          f"scan_px=({box[0]},{box[1]})-({box[2]},{box[3]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
