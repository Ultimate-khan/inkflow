# 04 — Editorial review

Reviews are hash-bound records: every `book review` stores the project's
content fingerprint, and `status` lists `stale_reviews` the moment any
chapter, plan, bible or source changes. A stale review never unlocks
anything.

## Recording reviews

`book review`: id, target_kind (chapter|book), target_id, role (author /
editorial / reader / cover / visual / rights), result (pass /
changes_requested), reviewer name, reviewer_type (human|model), notes.

Enforced in code:

- a `model` reviewer can never be marked `independent`;
- a current `changes_requested` blocks a later `pass` for the same role until
  the text is revised and re-reviewed;
- export requires a **current passing review for every chapter**.

## Practice

- Review structure, logic, repetition, voice drift and factual claims
  against the current text, chapter by chapter. Tie every note to a quote.
- Model critique (including yours) is a first pass, labelled as such.
  Independent human editorial review and real-reader feedback are separate
  gates — arrange them before publication and record them honestly.
- For nonfiction, keep a claim ledger mentally or in notes: each factual
  claim either traces to a stored source or gets softened/removed. The
  toolkit stores sources; judgement stays human.
- When the author revises, record the new chapter revision and re-review
  only what changed materially; `status` shows exactly what went stale.
