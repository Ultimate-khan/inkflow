# 09 — Kimi-native operations

Inkflow runs inside Kimi Work — use the host's real surfaces instead of
building parallel machinery.

## Progress dashboards

When a project has real state worth watching (chapters drafted, reviews
pending, royalties vs goal), offer a Widget: render `status` and
`goal progress` JSON into a small dashboard face. Create widgets only when
the author wants a persistent view; place them on a dashboard the author
chooses.

## Scheduled monitoring

When the author asks for reminders or periodic review (weekly progress
check, report-import reminder, price/promo windows), create a
`local_conversation` scheduled job in the project workspace rather than a
custom background worker. Confirm cadence and timezone with the author
first; create it disabled unless they ask to enable it; report trigger,
next fire time and timezone. A saved schedule is only real once verified in
the task list.

## Research browsing

Use the built-in browser (InAppBrowser) for live marketplace research with
the author's own session where login is needed. Stop at CAPTCHAs and access
denials. Save observations as evidence via `research source` with real URLs
and excerpts.

## Workspaces

Each book lives in its own workspace directory containing `inkflow.sqlite3`
and `editions/`. Author profiles live in the shared memory directory
(`doctor` prints it) so returning authors are recognized across projects.
Client work gets a separate workspace per client.

## Exports and deliverables

Deliverables (EPUB/PDF/DOCX, cover files, report analyses) are linked to
the author as files. Summaries stay short; the files carry the detail.
