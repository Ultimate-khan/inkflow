# 07 — Publishing

Inkflow prepares exact packages; the owner publishes. There is no hidden
upload API and no claim of account acceptance.

## Before the package

- Research the author's *actual* country requirements from official sources
  at preparation time (eligibility, identity, tax forms, payout, currency).
  Save them as `country` evidence. Tutorials explain process; only official
  pages decide eligibility. Never invent addresses, phone numbers, tax
  advice or workarounds.
- Metadata: title, subtitle, description, categories and keywords must fit
  the actual book and observed search behaviour. Observed phrases are
  candidates, not measured search volume. Cover and listing claims must
  match the contents.
- Public author identity: draft an original bio grounded in the author's
  real background; study public examples for genre fit only.

## The package

`publish prepare` requires: id, channel (kdp_ebook / kdp_paperback /
lulu_print / lulu_ebook), a **current** edition_id, territories,
rights_declaration, isbn_decision, ai_disclosure, price, currency. All are
explicit — the CLI blocks on any missing field or a stale edition.

`prepare` never submits. The owner then completes the real platform flow:
login, sensitive identity/tax fields, rights declarations, AI-content
disclosure, preview, and the final publish click. Guide them screen by
screen; they act.

## After the click

Record reality with `publish outcome`: submitted / uncertain /
retailer_approved / listing_verified / rejected, with `reported_by`. These
are owner-reported states, honestly labelled — only `listing_verified`
moves the project to the `published` stage. An uncertain outcome is
reconciled before any retry; a timeout is not permission to resubmit.

## Wide distribution

KDP and Lulu are the prepared channels. IngramSpark, Draft2Digital, Kobo,
Apple Books and Google Play each have their own eligibility, file and
pricing rules — research them fresh with official sources before promising
a route.
