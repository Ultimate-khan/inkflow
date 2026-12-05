# 08 — Money and marketing

## Goal tracking

`goal set` records metric (revenue / royalties / pre_tax_profit), amount,
currency and period. `goal progress` computes totals from imported reports:
royalties minus ads minus costs. Missing report kinds are listed as gaps,
never zeroed. Ad-attributed retail sales are not royalties.

## Report imports

`goal report-import` takes the owner's exported CSV with an explicit
`column_map` (date + amount headers), period, currency, `source_total` (must
reconcile with parsed rows) and `authorized: true`. Duplicates and
overlapping periods are rejected unless the new report `supersedes` the old
ones. Split currencies, marketplaces and titles into separate imports.

KDP: Reports → Payments/Month-to-date exports. Amazon Ads: Sponsored
Products reports from the ads console. Imports are the default route; no
credential is ever stored.

## Marketing ethics

- Reviews are optional, unbiased and written by real readers. No bought
  reviews, swaps, or positive-only outreach.
- One bounded experiment at a time: channel, hypothesis, budget cap,
  success measure, stop condition — agreed before spending. Reporting lag
  means a stop rule cannot guarantee an exact spend cap; say so.
- Recommend channels from where the book's readers actually are, not every
  platform.

## Improving

Compare actuals against the goal. Weak results → diagnose (cover, blurb,
price, targeting, book itself) or run a smaller test — not "more titles" by
default. Forecasts require at least three finalized periods and are
historical repetition scenarios, plainly labelled, never demand predictions.
