# <book> completion checklist — the only thing that grants DONE

Contract: `docs/verification-protocol.md` §6. Drafted at P0, adopted only after a
consensus swarm audits its **coverage**, then append-only. No item is ever
deleted or reworded to make it pass; an item ends `closed` (consensus) or
`waived` (operator, in their own words). No item may require reading the whole
book — split page ranges into batches small enough for one fresh verifier.

| id | item — one falsifiable claim | kind | deciding evidence (re-runnable) | status | receipts |
|---|---|---|---|---|---|
| C001 | strict extraction roundtrip is exact, including every join space | instrument | `venv/bin/python bin/validate_pdf.py out/remediated.pdf --book .` → PASS | open | |
| C002 | text never overflows or occludes, pages 1–40 | visual | primary, native-res pass; page list + per-page verdict recorded in REVIEW.md | open | |

`kind`: `instrument` (a command decides) · `visual` (primary looks at the stated
range, at the resolution the judgment needs) · `record` (an existing ledger is
audited for gaps).
`status`: `open` → `validating` → `closed` · `waived`

## Coverage census — every one of these must appear as one or more items

- [ ] each AGENTS.md defect category that applies to this book, per page range
- [ ] each playbook gate P0–P5, and both SHIPS-ONLY-IF-COMPLETE passes (P6-L layout, P6.5 verbatim)
- [ ] every explicit request in the operator brief
- [ ] every ISSUES.md row (resolved, or waived below)
- [ ] every figure in IMAGES.md (ladder rung taken, or its restoration claim closed)
- [ ] ship mechanics: one UA-2 deliverable; qpdf and veraPDF green; strict
      extraction exact; structure/role/association gates green; document
      metadata and producer string correct

## Appended after adoption (new findings; same coverage audit applies)

| id | item | kind | evidence | added because | status |
|---|---|---|---|---|---|
| S01 | P7 semantic pass run: the extracted text was read as prose, and every passage the reader flagged is recorded in SEMANTIC.md with its decision | record | SEMANTIC.md + `venv/bin/python bin/semantic_scan.py <book-dir>` output (name clusters, citation-year clusters, terminal-mark sense, join artifacts, rare tokens) | gates prove the text matches the scan, not that it makes sense | |
| S02 | no paragraph-terminal mark yields impossible prose (a comma or colon before a new capitalised paragraph, a period severing a dependent clause); each queried mark was checked against the ambiguity record before changing | instrument+visual | `semantic_scan.py` section 3 reports 0 unexplained hits; each residual hit has a SEMANTIC.md entry choosing a candidate and saying why | a pen stroke crossing the baseline is indistinguishable from a comma tail at ordinary zoom | |
| S03 | every proper name is spelled one way throughout; where the document disagrees with itself, the correct form was determined (text context → ambiguity record → native-resolution window → web search with the subject positively identified) and all references updated | instrument+record | `semantic_scan.py` section 1 clusters are each dispositioned in SEMANTIC.md as same-entity, distinct-people, or corrected | a misread letter in a name is a silent content error | |
| S04 | citations cohere with the reference strings (author/year agreement, quoted-attribute sense, headings describing the body under them, no dangling internal references) | record | `semantic_scan.py` section 2 clusters dispositioned; SEMANTIC.md lists the coherence checks that passed | transcription can be letter-perfect and still cite the wrong year | |
| S05 | source-side grammar/typographical oddities that P7 noticed but did NOT change are listed in the [sic] roster (or in SEMANTIC.md §3 with the reason they are authorial, not ours) | record | ISSUES.md [sic] roster cross-checked against SEMANTIC.md findings | prevents a later session from 'correcting' the author | |

## Waived by the operator (quote them; never paraphrase, never self-waive)

| id | item | operator's words |
|---|---|---|
| | | |

## Final re-validation (run once everything is closed)

Every item is checked again — the primary re-reads each one, and an independent
consensus loop double-checks each one, in waves. A failed item reopens and the
cycle resumes; a newly discovered gap becomes a new item, not a shrug.

| wave | items | verdict | who re-derived it |
|---|---|---|---|
| | | | |
