# 06 — Production and export

`export` produces real edition files in `<workspace>/editions/`, gated on a
current passing review for every chapter. Destinations are never
overwritten — new edition id, new file.

## Formats

- **epub** — EPUB 3 built with the standard library only: valid mimetype,
  container, OPF manifest, nav document, one XHTML file per chapter. Always
  available.
- **pdf** — print interior via reportlab (trim sizes 6×9, 5×8, 5.5×8.5,
  5.25×8, 8.5×11; mirrored margins; chapters start on a new page). If
  reportlab is missing the CLI returns UNAVAILABLE with the install hint.
- **docx** — editable handoff for human editors via python-docx, same
  availability rule.

The markdown subset is headings (`#`–`###`) and paragraphs. Tables, images
and code blocks are intentionally not auto-laid-out — complex interiors
(cookbooks, workbooks, comics, fixed-layout children's books) need a
dedicated layout pass and human inspection, stated plainly to the author.

## After export

1. Open the actual file. For EPUB run an external validator (EPUBCheck) when
   available — "not run" is never a pass.
2. For print, order a physical proof before declaring the interior done;
   screen preview cannot judge paper, margins in the hand or cover wrap.
3. Any content edit makes the edition stale (`status` → `stale_editions`);
   export a fresh one. `publish prepare` refuses stale editions in code.
