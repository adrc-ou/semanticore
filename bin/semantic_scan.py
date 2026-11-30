#!/usr/bin/env python
"""semantic_scan.py BOOK_DIR — evidence lists for the P7 semantic pass (docs/playbook.md §P7).

This does NOT judge meaning; it produces the short lists a reader judges from, so the semantic pass
is anchored in re-runnable output instead of a vague impression of "something reads odd". Everything
here is dictionary-free on purpose: the checks are *internal* consistency (a name spelled two ways,
a period followed by a lowercase word, a quote left open, a doubled word at a line join), which is
exactly what a misread glyph or a mis-assembled paragraph leaves behind.

  1 name variants      tokens that look like the same proper name spelled differently
  2 citation agreement in-text (Author, year) tokens vs the years cited for that author elsewhere
  3 terminal-mark sense sentence starts that are lowercase, marks followed by a lowercase word,
                       unbalanced quotation marks or parentheses within a sentence
  4 join artifacts      doubled words, space before punctuation, missing space, stray hyphen joins
  5 rare tokens         tokens occurring once (candidate misreads, since a misread letter usually
                       makes a word unique)

Read the lists, then decide; open a native-resolution window with bin/bandcrop.py for anything the
text alone cannot settle, and consult the ambiguity record before changing a mark.
"""
import json, pathlib, re, sys
from collections import Counter, defaultdict
import difflib
import pymupdf

B = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PDF = B / json.loads((B / "book.json").read_text())["output"]
doc = pymupdf.open(PDF)

# running furniture repeats on most pages; it is not content
FOOT = re.compile(r"^(Young Citizens of the World|Social Studies as Citizenship Education|\d{1,2})$")
def content_lines(ls):
    return [l.strip() for l in ls if l.strip() and not FOOT.match(l.strip())]

PAGES = []
for i in range(doc.page_count):
    txt = doc[i].get_text()
    lines = [l for l in txt.split("\n")]
    PAGES.append((i, lines, txt))
BODY = []
for i, lines, _ in PAGES:
    BODY.extend(content_lines(lines))
FULL = "\n".join(BODY)   # furniture (running titles, folios) is not content: leaving it in
                         # makes quotations look unbalanced wherever they cross a page
FLAT = re.sub(r"\s+", " ", FULL)


print(f"### semantic_scan: {PDF.name}  ({doc.page_count} pages, {len(FLAT.split())} words)\n")

# ---------- 1. proper-name variants ----------
name_re = re.compile(r"\b([A-Z][A-Za-zÀ-ÿ]{2,}(?:[-\s][A-Z][A-Za-zÀ-ÿ]{1,})?)")
counts = Counter()
for m in name_re.finditer(FLAT):
    tok = m.group(1).strip()
    if tok in ("The", "This", "That", "These", "They", "There", "What", "When", "How", "Why",
               "After", "Before", "However", "Thus", "Then", "It", "In", "If", "As", "A",
               "First", "Second", "Most", "Many", "Some", "All", "Any", "Each", "Every",
               "For", "And", "But", "Or", "Nor", "So", "Yet", "Both", "Such", "Other",
               "Several", "During", "Because", "While", "Since", "Although", "Whether"):
        continue
    counts[tok] += 1
surnames = {t: c for t, c in counts.items() if c >= 1 and len(t) > 3}
groups, used = [], set()
for tok in sorted(surnames, key=lambda t: -surnames[t]):
    if tok in used:
        continue
    near = [tok]
    for other in surnames:
        if other == tok or other in used:
            continue
        if difflib.SequenceMatcher(None, tok.lower(), other.lower()).ratio() >= 0.82:
            near.append(other)
    if len(near) > 1:
        groups.append(near); used.update(near)
print("### 1. name clusters whose members differ in spelling (judge each; the counts tell you which")
print("###    is the majority spelling, but a minority may be the correct one — decide, don't vote)")
if not groups:
    print("   none found at ratio >= 0.82")
for g in groups:
    print("   " + " | ".join(f"{t}({surnames[t]})" for t in sorted(g, key=lambda x: -surnames[x])))
print()

# ---------- 2. citation agreement ----------
cite = re.compile(r"\((?:[A-Z][A-Za-z'’\-]+(?:,? (?:&|and|et al\.?) [A-Z][A-Za-z'’\-]+)*(?:,? (?:&|and) [A-Z][A-Za-z'’\-]+)?)[:,] (\d{4}[a-z]?|[in press]{9})\)")
by_auth = defaultdict(Counter)
for m in re.finditer(r"\(([A-Z][A-Za-z'’\-]+)[^)]*?(\d{4})\)", FLAT):
    by_auth[m.group(1)][m.group(2)] += 1
print("### 2. citation authors whose years differ (each cluster is legitimate if the book really")
print("###    cites that author twice; a one-digit difference is the typo to look for)")
odd = 0
for a, ys in sorted(by_auth.items()):
    if len(ys) > 1:
        odd += 1
        print(f"   {a}: " + ", ".join(f"{y}x{c}" for y, c in sorted(ys.items())))
if not odd:
    print("   none")
print()

# ---------- 3. terminal-mark sense ----------
print("### 3. places a sentence-terminal mark does not yield a sentence (strongest punctuation signal)")
hits = 0
ABBREV = r"\b(?:no|vs|etc|e\.g|i\.e|cf|p|pp|vol|vols|mr|mrs|dr|prof|msr|Inc|Ltd|St|Ave|Jan|Feb|Sep|Oct|Dec|U\.S|Fig|ed|eds|trans|approx|dept|est|fl|ga|mi|ny|ca|Ph|D|Jr|Sr|Al)\.?$"
for m in re.finditer(r"([.!?])\s+([a-z])(\w+)", FLAT):
    pre = FLAT[max(0, m.start() - 60):m.start()]
    # an initial ("U.S.", "B.", "1787.") or a reference page ("p. 31).") is not a wrong mark
    if re.search(ABBREV, pre, re.I) or re.search(r"\b[A-Z]\.$|\d\.$", pre):
        continue
    hits += 1
    print(f"   after {m.group(1)!r}: …{pre[-40:]}|{m.group(1)} {m.group(2)}{m.group(3)}…")
if not hits:
    print("   none")
bad = 0
ABBR = re.compile(r"\b(?:p|pp|no|vol|vols|e\.g|i\.e|cf|U\.S|Dr|Mr|Mrs|Prof|Inc|Ltd|St|Jr|Sr|approx|dept|est|Fig|ed|eds|D|B)\.\s*$")
def sentences(text):
    out, cur = [], ""
    for piece in re.split(r"(?<=[.!?])\s+", text):
        if cur and ABBR.search(cur[-14:]):
            cur = cur + " " + piece
            continue
        if cur:
            out.append(cur)
        cur = piece
    if cur:
        out.append(cur)
    return out
print("###    unbalanced quotation marks or parentheses inside a sentence")
bad = 0
for sent in sentences(FLAT):
    if sent.count("“") != sent.count("”"):
        bad += 1; print(f"   quotes: …{' '.join(sent.split())[:110]}…")
    if sent.count("(") != sent.count(")"):
        bad += 1; print(f"   parens: …{' '.join(sent.split())[:110]}…")
if not bad:
    print("   none")
print()

# ---------- 4. join artifacts ----------
print("### 4. artifacts left by joins and keying (doubled words, spacing, stray hyphens)")
found = 0
for m in re.finditer(r"\b(\w{2,})\s+\1\b", FLAT, re.I):
    found += 1; print(f"   doubled: {m.group(0)!r} in …{FLAT[max(0,m.start()-45):m.end()+30]}…")
for m in re.finditer(r"\s+([,.;:!?])", FLAT):
    found += 1; print(f"   space before {m.group(1)!r}: …{FLAT[max(0,m.start()-45):m.end()+25]}…")
for m in re.finditer(r"\b(\w+)-\s?(\w+)\b", FLAT):
    a, b = m.group(1), m.group(2)
    if a.lower() in ("well","long","short","high","low","full","life","group","decision","social",
                     "civic","multi","cross","non","pre","post","mid","self","all","any","by","in","on","of","off","up"):
        continue
    if len(a) <= 4 and a.islower() and not b[0].isupper():
        found += 1; print(f"   odd hyphen: {m.group(0)!r} in …{FLAT[max(0,m.start()-40):m.end()+25]}…")
if not found:
    print("   none")
print()

# ---------- 5. rare tokens ----------
words = re.findall(r"[A-Za-zÀ-ÿ’']{4,}", FLAT)
cnt = Counter(w.lower() for w in words)
rare = sorted({w for w in words if cnt[w.lower()] == 1})
print(f"### 5. tokens appearing exactly once ({len(rare)} of {len(set(w.lower() for w in words))} distinct) —")
print("###    a misread letter usually makes a word unique, so scan this list for anything that is")
print("###    not a real word, a name, or a listed [sic]")
for i in range(0, len(rare), 12):
    print("   " + "  ".join(rare[i:i+12]))

# ---------- 6. speech act vs terminal mark ----------
# A sentence's grammar commits it to a mark: an interrogative takes "?", and sentences in a parallel
# series take the same mark as each other. This catches marks that are individually plausible but
# locally wrong — the class a pixel reading is worst at, because a degraded "?" and a ":" can leave
# almost the same ink, while the grammar is unambiguous.
WH = r"^(What|When|Where|Which|Who|Whom|Why|How|Is|Are|Was|Were|Do|Does|Did|Can|Could|Will|Would|Should|May|Might|Must|Have|Has|Had)\b"
ABBR = re.compile(r"\b(?:p|pp|no|vol|e\.g|i\.e|cf|U\.S|Mr|Mrs|Dr|Prof|Inc|Ltd|Jr|Sr|St|approx|dept|est|Fig|ed|eds|D|B)\.\s*$")
def sentences(text):
    out, cur = [], ""
    for tok in re.split(r"(?<=[.!?])\s+", text):
        if cur and ABBR.search(cur[-14:]):
            cur = cur + " " + tok; continue
        if cur: out.append(cur)
        cur = tok
    if cur: out.append(cur)
    return out
# split on ":" as well, so a clause that ends in a colon reports that mark rather than
# absorbing the next sentence
SENTS = [x for x in re.split(r"(?<=[.!?:])\s+", FLAT) if x.strip()]
print("### 6a. interrogative-form sentences that do not end in '?' (speech-act / mark mismatch)")
bad = 0
for k, sent in enumerate(SENTS):
    m = re.match(WH, sent.strip())
    if m and not sent.rstrip().endswith("?"):
        bad += 1
        print(f"   [s{k}] opens {m.group(1)!r} but ends {sent.rstrip()[-1]!r}: {sent[:130].strip()}")
if not bad: print("   none")
print("### 6b. parallel series: same two-word opener, differing terminal marks (the series IS the evidence)")
runs = defaultdict(list)
for k, sent in enumerate(SENTS):
    m = re.match(WH, sent.strip())
    if m:
        runs[" ".join(sent.split()[:2]).lower()].append((k, sent.rstrip()[-1]))
flagged = 0
for op, ms in sorted(runs.items()):
    marks = [c for _, c in ms]
    if len(marks) >= 2 and len(set(marks)) > 1:
        flagged += 1
        print(f"   {op!r}: {len(marks)} sentences, marks = {''.join(marks)}  <<< INCONSISTENT "
              f"(majority {Counter(marks).most_common(1)[0][0]!r} at {[k for k,c in ms if c != Counter(marks).most_common(1)[0][0]]})")
if not flagged: print("   none")
print("### 6c. ':' or ';' followed by a capitalised start — legitimate when it introduces a quotation")
print("###     or a list; flag only where the next words are not that (judge each line)")
for k, sent in enumerate(SENTS):
    t = sent.rstrip()
    if (t.endswith(":") or t.endswith(";")) and k + 1 < len(SENTS):
        nxt = SENTS[k + 1].strip()
        if re.match(r"^[A-Z]", nxt) and not re.search(r"(?:wrote|said|follows|following|listed|means|is|are|answers?)[:,]?\s*$", t, re.I) and not re.search(r"\(\d{4}[,;]|&\s|et al", t):
            print(f"   [s{k}] …{t[-60:]!r}  ==>  {nxt[:60]!r}")
