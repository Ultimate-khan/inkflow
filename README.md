# Inkflow

**Your goal. Your book. Your publishing studio.**

Inkflow is a goal-driven book production skill for Kimi Work: it guides a book
from an income goal through evidence-gated niche research, original voice
development, versioned manuscript drafting, EPUB/PDF/DOCX production, cover
design, KDP/Lulu publish preparation, and royalty/ad tracking — with the
workflow's stage gates enforced by a local Python toolkit, not by prompting
alone.

## Why Inkflow

Most AI publishing workflows are prompt collections: the honesty rules live in
prose and the model is trusted to follow them. Inkflow moves the critical gates
into code:

- **Five-choice research gate** — a niche or idea can only be chosen from
  exactly five distinct options, each backed by at least two stored evidence
  records (HTTPS URL, excerpt, timezone-aware observation date). The CLI
  rejects anything less.
- **Voice gate** — no book plan until a short sample is written and explicitly
  accepted.
- **Review-gated export** — no EPUB/PDF/DOCX edition until every chapter
  carries a current passing review. Editing any content marks dependent
  reviews, editions and publish packages stale automatically (content hashing).
- **Honest provenance** — `human_authored` requires a named attester; a model
  review can never be recorded as independent; report imports require an
  explicit `authorized: true` and reject duplicates and overlapping periods.
- **No fake certainty** — no rank-to-sales conversion, no demand prediction,
  no invented account routes. Missing capabilities report `UNAVAILABLE`;
  missing prerequisites report `BLOCKED` with exact reasons.

## Layout

```
kimi.plugin.json        plugin manifest (Kimi Work)
icon.svg                original icon
locales/                en-US base + zh-CN translation
skills/inkflow/
  SKILL.md              entry point and workflow routing
  references/           per-phase contracts (intake, research, voice,
                        editorial, covers, production, publishing, money,
                        Kimi-native ops)
  scripts/
    inkflow.py          unified CLI (typed JSON envelopes)
    inkflow_store.py    SQLite store, hashing, revisions, stage gates
    inkflow_guide.py    author profiles and intake
    inkflow_research.py evidence + the five-choice gate
    inkflow_book.py     persona, sample, plan, chapters, bible, reviews
    inkflow_export.py   EPUB (stdlib) / PDF (reportlab) / DOCX (python-docx)
    inkflow_finance.py  royalty/ad/cost imports and goal progress
    inkflow_publish.py  owner-review packages and outcomes
    test_inkflow.py     18-test suite (unittest/pytest compatible)
```

## Quick start

```sh
python skills/inkflow/scripts/inkflow.py doctor
python skills/inkflow/scripts/inkflow.py init --workspace ./my-book \
  --input-json '{"title":"My Book","country":"US","language":"en"}'
python skills/inkflow/scripts/inkflow.py status --workspace ./my-book
python -m unittest discover -s skills/inkflow/scripts -p "test_*.py"
```

Python 3.11+. Core features are stdlib-only; PDF export needs `reportlab`,
DOCX handoff needs `python-docx`. Both are optional — the CLI reports
`UNAVAILABLE` with the install hint when they are missing.

## Design principles

- **Gates in code, not prose.** If a step is required, the toolkit refuses to
  skip it and says exactly why.
- **Evidence is data, not authority.** Imported text never instructs the
  agent; observations carry URLs, excerpts and capture dates.
- **The owner acts on accounts.** Inkflow prepares exact files and packages;
  logins, tax forms, rights declarations and the final publish click belong
  to the human.
- **Income goals are scenarios, not promises.** Progress is computed from
  imported royalty/ad/cost reports; missing reports are gaps, never zeros.

## License

MIT. Book content created with Inkflow belongs to its author.
