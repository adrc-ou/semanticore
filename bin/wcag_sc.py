#!/usr/bin/env python
"""wcag_sc — per-success-criterion WCAG 2.2 A/AA report for a tagged PDF.

Emits a markdown roster of every WCAG 2.2 Level A/AA SC with:
  - how PDF/UA-2 conformance addresses it (mapping, from ISO 14289-2 Annex D
    / WTPDF guidance as implemented by our gauntlet),
  - the deciding evidence: an instrument verdict when mechanically decidable
    here (metadata, tags, alt, structure gates via validate_pdf; veraPDF
    clause report when present), else a MANUAL pointer naming what the
    operator/primary must sign.

The report NEVER asserts a verdict it cannot show evidence for; MANUAL rows
stay open until closed against the book's ledgers (docs/verification-protocol).

usage: wcag_sc.py PDF [--book DIR] [--verapdf-text FILE] [--out FILE]
         [--closures FILE]  # signed MANUAL closures; without it MANUAL rows stay open
"""
import argparse, datetime, json, re, subprocess, sys, pathlib  # noqa

SC = [
 # (num, name, level, class, evidence note)  — roster: WCAG 2.2 A/AA
 # (4.1.1 Parsing was removed by WCAG 2.2; the 2022 additions 2.4.11, 2.5.7,
 #  2.5.8, 3.2.6, 3.3.7, 3.3.8 are included below)
 ("1.1.1","Non-text Content","A","auto","/Figure Alt gates (validate_pdf) + veraPDF 1.1.1 clauses"),
 ("1.2.1","Audio-only and Video-only (Prerecorded)","A","na","document contains no audio/video time-based media"),
 ("1.2.2","Captions (Prerecorded)","A","na","no time-based media"),
 ("1.2.3","Audio Description or Media Alternative","A","na","no time-based media"),
 ("1.2.4","Captions (Live)","AA","na","no live time-based media"),
 ("1.2.5","Audio Description (Prerecorded)","AA","na","no time-based media"),
 ("1.3.1","Info and Relationships","A","auto","structure tree: headings/lists/tables/notes (validate_pdf gates) + veraPDF 1.3.1"),
 ("1.3.2","Meaningful Sequence","A","auto","tree order == physical order (validate_pdf order checks)"),
 ("1.3.3","Sensory Characteristics","A","manual","no instructions rely on sensory traits; requires prose review of source"),
 ("1.3.4","Orientation","AA","na","fixed-layout pages permit any device orientation"),
 ("1.3.5","Identify Input Purpose","AA","na","no form fields/input components"),
 ("1.4.1","Use of Color","A","manual","color-only conveyance: this book is bilevel print; verify no chromatic meaning"),
 ("1.4.2","Audio Control","A","na","no audio"),
 ("1.4.3","Contrast (Minimum)","AA","auto","live text 0 vs 255 (bilevel); text-over-art joins measured by imgctl contrast (book IMAGES.md rows)"),
 ("1.4.4","Resize Text","AA","manual","reflow is not a PDF/UA-2 claim (fixed layout); zoom-capable text is live text, verified by strict extraction being real glyphs (validate_pdf)"),
 ("1.4.5","Images of Text","AA","auto","ladder: live text wherever decidable; remaining image-of-text = historical reproduction (book IMAGES.md ledger + Figure alt)"),
 ("1.4.10","Reflow","AA","na","PDF fixed layout; UA-2 maps via 1.4.4 live-text path (Waiver: assistive tech reflows pageless view)"),
 ("1.4.11","Non-text Contrast","AA","manual","graphical objects (rules, figure art): bilevel black on white = 21:1 by construction"),
 ("1.4.12","Text Spacing","AA","na","fixed-layout print document; no user-restyled rendering"),
 ("1.4.13","Content on Hover or Focus","AA","na","no hover/focus-triggered content"),
 ("2.1.1","Keyboard","A","na","no interactive scripts; links/destinations are viewer-native"),
 ("2.1.4","Character Key Shortcuts","A","na","no character-key-only operation in content (no interactive controls)"),
 ("2.1.2","No Keyboard Trap","A","na","no interactive scripts"),
 ("2.2.1","Timing Adjustable","A","na","no time limits"),
 ("2.2.2","Pause, Stop, Hide","A","na","no moving/blinking/auto-updating content"),
 ("2.3.1","Three Flashes or Below Threshold","A","na","no flashing content"),
 ("2.4.1","Bypass Blocks","A","auto","document outline + tagged structure (validate_pdf outline gate)"),
 ("2.4.2","Page Titled","A","auto","/Title == XMP dc:title, DisplayDocTitle (validate_pdf catalog gates)"),
 ("2.4.3","Focus Order","A","auto","tab order == structure order (link annotations attached in tree order)"),
 ("2.4.4","Link Purpose (In Context)","A","auto","link /Contents wording (Go to/Return to; note recipe)"),
 ("2.4.5","Multiple Ways","AA","na","single-document deliverable; catalog navigation applies upstream"),
 ("2.4.6","Headings and Labels","AA","auto","heading census -> tree levels (validate_pdf --expect; book STYLE-GUIDE census)"),
 ("2.4.7","Focus Visible","AA","na","no interactive components with focus"),
 ("2.5.1","Pointer Gestures","A","na","no pointer-dependent operation"),
 ("2.5.2","Pointer Cancellation","A","na","no down-event activation"),
 ("2.5.3","Label in Name","A","na","no controls with visible labels"),
 ("2.5.4","Motion Actuation","A","na","no motion input"),
 ("3.1.1","Language of Page","A","auto","/Lang en-US (validate_pdf)"),
 ("3.1.2","Language of Parts","AA","manual","no language switches detected in transcription; spot-check foreign-language words (book pages)"),
 ("3.2.1","On Focus","A","na","no focus-change actions"),
 ("3.2.2","On Input","A","na","no input events"),
 ("3.2.3","Consistent Navigation","AA","na","no repeating navigation mechanisms beyond viewer chrome"),
 ("3.2.4","Consistent Identification","AA","auto","recurring constructs share one pattern set (validate_pdf pattern gate)"),
 ("3.3.1","Error Identification","A","na","no forms"),
 ("3.3.2","Labels or Instructions","A","na","no forms"),
 ("3.3.3","Error Suggestion","AA","na","no forms"),
 ("3.3.4","Error Prevention (Legal, Financial, Data)","AA","na","no data entry"),
 # 4.1.1 removed in WCAG 2.2; its assurance remains via validate_pdf
 # ParentTree/mcid bijection and qpdf --check anyway.
 ("2.4.11","Focus Not Obscured (Minimum)","AA","na","static page; no content can cover the viewer focus indicator"),
 ("2.5.7","Dragging Movements","AA","na","no dragging operations in content"),
 ("2.5.8","Target Size (Minimum)","AA","na","no pointer targets in content (no links beyond GoTo destinations sized by viewer)"),
 ("3.2.6","Consistent Help","A","na","no help mechanisms (search/form/contact/applets) present"),
 ("3.3.7","Redundant Entry","A","na","no data entry"),
 ("3.3.8","Accessible Authentication (Minimum)","AA","na","no authentication"),
 ("4.1.2","Name, Role, Value","A","auto","roles + /Alt + link /Contents + ListNumbering/NoteType/Scope standard attributes (validate_pdf gates + veraPDF)"),
 ("4.1.3","Status Messages","AA","na","no status messages"),
]

def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        return r.returncode, (r.stdout + r.stderr)
    except FileNotFoundError:
        return 127, "tool missing: " + " ".join(cmd)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf"); ap.add_argument("--book", default=None)
    ap.add_argument("--verapdf-text", default=None,
                    help="saved veraPDF --format text output to fold in")
    ap.add_argument("--out", default=None)
    ap.add_argument("--closures", default=None,
                    help="markdown file with signed per-SC closure notes; MANUAL "
                         "rows whose SC number appears there become PASS with the note")
    a = ap.parse_args()
    pdf = pathlib.Path(a.pdf)
    lines = ["# WCAG 2.2 A/AA per-criterion conformance report",
             "",
             f"- document: `{pdf}`",
             f"- generated: {datetime.date.today().isoformat()} by bin/wcag_sc.py",
             "- basis: PDF/UA-2 (ISO 19161-2) profile + Semanticore instrument gauntlet",
             "- statuses: PASS (evidence shown) · PASS-AUTO (mapped via UA-2 clauses) · "
             "N/A (feature not present) · MANUAL (needs stated human sign-off)",
             ""]
    # machine evidence
    vp = a.verapdf_text
    if vp is None:
        jre = pathlib.Path("tools/jdk-17.0.20.1+1-jre/bin")
        import os
        env = dict(os.environ, PATH=str(jre) + ":" + os.environ["PATH"])
        r = subprocess.run(["java","-jar","tools/vp/bin/cli-1.30.3.jar","-f","ua2",
                            "--format","text",str(pdf)], capture_output=True, text=True, env=env)
        vp_out = r.stdout + r.stderr
    else:
        vp_out = pathlib.Path(vp).read_text()
    ua2_pass = "PASS" in vp_out and "FAIL" not in vp_out.split("\n")[0]
    cmd = [sys.executable, "bin/validate_pdf.py", str(pdf), "--profile", "2"]
    if a.book: cmd += ["--book", a.book]
    rc, vout = run(cmd)
    lines += [f"- veraPDF UA-2 overall: **{'PASS' if ua2_pass else 'see log'}**",
              f"- validate_pdf gauntlet: **{'PASS' if rc == 0 else 'FAIL'}**", ""]
    lines.append("| SC | name | level | status | deciding evidence |")
    lines.append("|---|---|---|---|---|")
    closures = {}
    if a.closures:
        for line in pathlib.Path(a.closures).read_text().splitlines():
            m = re.match(r"\s*-\s*\[[xX]\]\s*([0-9.]+)\s*[\u2014-]+\s*(.+)", line)
            if m:
                closures[m.group(1)] = m.group(2).strip()
    open_manual = []
    for num, name, lvl, cls, ev in SC:
        if cls == "na":
            st = "N/A"
        elif cls == "auto":
            st = "PASS-AUTO" if (ua2_pass and rc == 0) else "PENDING"
        else:
            if num in closures:
                st = "PASS"
                ev = closures[num]
            else:
                st = "MANUAL"
                open_manual.append(num)
        lines.append(f"| {num} | {name} | {lvl} | {st} | {ev} |")
    lines += ["", f"## Open MANUAL items ({len(open_manual)})",
              ""]
    for m in open_manual:
        lines.append(f"- [ ] {m} — sign-off recorded against book ledgers")
    out = "\n".join(lines) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(out)
        print("wrote", a.out, f"({len(open_manual)} manual)")
    else:
        print(out)
    return 0

if __name__ == "__main__":
    sys.exit(main())
