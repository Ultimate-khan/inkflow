<p align="center">
  <img src="assets/banner.png" alt="Inkflow — goal-driven book production studio: Research · Write · Produce · Publish · Grow" width="100%">
</p>

<p align="center">
  <strong>Your goal. Your book. Your publishing studio.</strong><br>
  An evidence-gated AI book production toolkit for self-publishing on Amazon KDP, Kindle and beyond.
</p>

<p align="center">
  <a href="https://github.com/Ultimate-khan/inkflow/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/Ultimate-khan/inkflow/actions/workflows/tests.yml/badge.svg"></a>
  <a href="https://github.com/Ultimate-khan/inkflow/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Ultimate-khan/inkflow?color=1664FF"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-1664FF">
  <img alt="Platforms: Windows, macOS, Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey">
</p>

---

## What is Inkflow?

**Inkflow is a goal-driven AI book production studio** — a [Kimi Work](https://www.kimi.com/) plugin with a standalone Python CLI that takes a book from an income goal all the way to a published edition:

> **Research** readers and niches → **Write** with an original voice → **Produce** EPUB / PDF / DOCX editions → **Publish** on Amazon KDP and Lulu → **Grow** with royalty and ad tracking.

Most AI publishing workflows are prompt collections: the honesty rules live in prose and the model is trusted to follow them. **Inkflow moves the critical gates into code** — the toolkit refuses to skip steps and says exactly why.

## Features

- 🔍 **Evidence-gated niche research** — the signature *five-choice gate*: a niche or book idea can only be chosen from exactly five distinct options, each backed by at least two stored evidence records (HTTPS URL, excerpt, timezone-aware observation date). No evidence, no choice.
- ✍️ **Original voice development** — persona interview → short sample → explicit author acceptance. No book plan exists until the voice gate passes.
- 📖 **Versioned manuscript studio** — plan contracts, chapter revisions, story bibles (fiction / nonfiction / visual), provenance tracking (`human_authored` requires a named attester) and hash-bound story memory.
- ✅ **Review-gated export** — no EPUB, print PDF or editable DOCX until every chapter carries a *current* passing review. Editing content automatically marks dependent reviews, editions and publish packages **stale**.
- 🎨 **Cover design workflow** — comparable-cover research, native-pixel planning (~300 DPI at trim), thumbnail legibility checks, ebook vs. print wrap separation.
- 📦 **KDP / Lulu publish preparation** — exact owner-review packages requiring explicit rights, territory, ISBN, AI-disclosure and pricing decisions. The owner always performs the real account actions.
- 💰 **Royalty, ad and cost tracking** — CSV report imports with duplicate/overlap rejection and reconciliation; goal progress computed as *royalties − ads − costs*. Missing reports are gaps, never zeros.
- 🧪 **Tested** — an 18-test suite runs on Linux, Windows and macOS on every push.
- 🔓 **MIT licensed, stdlib-first** — core features need nothing but Python 3.11+; `reportlab` and `python-docx` are optional renderers.

## Honest by design

| Never in Inkflow | Why |
|---|---|
| Rank-to-sales or demand predictions | Nobody can honestly convert BSR into earnings |
| Model reviews marked "independent" | Enforced in code — independence requires a human |
| Unattended account actions | Logins, tax forms and the final publish click belong to the owner |
| Missing data treated as zero | Gaps are reported as gaps |

When a capability is missing, the CLI says `UNAVAILABLE`. When a prerequisite is unmet, it says `BLOCKED` with the exact reasons. When your state is stale, it says `CONFLICT`.

## Quick start

```sh
# check local capabilities
python skills/inkflow/scripts/inkflow.py doctor

# create a book workspace
python skills/inkflow/scripts/inkflow.py init --workspace ./my-book \
  --input-json '{"title":"My Book","country":"US","language":"en"}'

# see stage, staleness and counts at any time
python skills/inkflow/scripts/inkflow.py status --workspace ./my-book

# run the test suite
python -m unittest discover -s skills/inkflow/scripts -p "test_*.py"
```

## Install as a Kimi Work plugin

Download `inkflow-<version>.zip` from the [latest release](https://github.com/Ultimate-khan/inkflow/releases/latest) and import it through Kimi Work's Plugin Builder, or point Plugin Builder at this repository URL directly.

## Repository layout

```
kimi.plugin.json        plugin manifest (Kimi Work)
icon.svg                original icon
assets/                 banner and artwork
locales/                en-US base + zh-CN translation
skills/inkflow/
  SKILL.md              entry point and workflow routing
  references/           per-phase contracts: intake, research gate, voice,
                        editorial review, covers, production, publishing,
                        money & marketing, Kimi-native ops
  scripts/
    inkflow.py          unified CLI (typed JSON envelopes)
    inkflow_store.py    SQLite store, hashing, revisions, stage gates
    inkflow_guide.py    author profiles and intake
    inkflow_research.py evidence + the five-choice gate
    inkflow_book.py     persona, sample, plan, chapters, bible, reviews
    inkflow_export.py   EPUB (stdlib) / PDF (reportlab) / DOCX (python-docx)
    inkflow_finance.py  royalty/ad/cost imports and goal progress
    inkflow_publish.py  owner-review packages and outcomes
    test_inkflow.py     18-test suite (unittest / pytest compatible)
```

## Who is it for?

- **Indie authors and self-publishers** building a Kindle/KDP catalogue with discipline instead of guesswork
- **Freelancers** delivering book-production services (research briefs, manuscript development, covers, EPUB/PDF formatting) with per-client workspaces
- **Agent developers** who want a reference implementation of *code-enforced* workflow gates instead of prompt-only conventions

## Contributing

Issues, ideas and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Please keep the core principle intact: **gates in code, honesty in records**.

## License

[MIT](LICENSE). Book content created with Inkflow belongs to its author. Inkflow is an independent open-source project and is not affiliated with Amazon, Kindle Direct Publishing, Lulu or Moonshot AI.
