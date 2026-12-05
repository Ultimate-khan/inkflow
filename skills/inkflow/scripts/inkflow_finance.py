#!/usr/bin/env python3
"""inkflow finance — royalty/ad/cost report imports and goal tracking.

Rules enforced in code:
- a report must carry `authorized: true` and a real file path;
- duplicate content and overlapping periods for the same kind+currency are
  rejected unless the new report explicitly supersedes the old one;
- missing reports are never treated as zero;
- ad-attributed sales never enter royalty totals (they are separate kinds).
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from inkflow_store import (blocked, bump, check_revision, connect, envelope,
                           load_input, need, now_iso, sha256_file)

REPORT_KINDS = {"royalties", "ads", "costs"}


def _decimal(value: str) -> Decimal | None:
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def op_report_import(args):
    data = load_input(args)
    missing = need(data, "id", "kind", "file", "currency", "period_start",
                   "period_end", "column_map")
    if missing:
        return blocked(missing)
    if data["kind"] not in REPORT_KINDS:
        return envelope("ERROR", error="unknown report kind",
                        valid=sorted(REPORT_KINDS))
    if data.get("authorized") is not True:
        return envelope("ERROR",
                        error="report import requires explicit "
                              "`authorized: true` — you must own this file")
    path = Path(data["file"])
    if not path.is_file():
        return envelope("ERROR", error=f"report file not found: {path}")
    column_map = data["column_map"]
    for field in ("date", "amount"):
        if field not in column_map:
            return blocked(["column_map"],
                           message=f"column_map needs a '{field}' header")
    digest = sha256_file(path)
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    duplicate = conn.execute(
        "SELECT id FROM reports WHERE source_sha=? AND superseded_by IS NULL",
        (digest,)).fetchone()
    if duplicate:
        return envelope("ERROR", error="identical report already imported",
                        existing_id=duplicate["id"])
    supersedes = data.get("supersedes") or []
    overlap = conn.execute(
        "SELECT id FROM reports WHERE kind=? AND currency=? AND "
        "superseded_by IS NULL AND NOT (period_end < ? OR period_start > ?)",
        (data["kind"], data["currency"], data["period_start"],
         data["period_end"])).fetchall()
    overlapping = {r["id"] for r in overlap}
    if overlapping - set(supersedes):
        return envelope("ERROR",
                        error="overlapping report periods; pass "
                              "`supersedes` to replace",
                        overlapping=sorted(overlapping))
    rows = []
    total = Decimal("0")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for raw in csv.DictReader(fh):
            amount = _decimal(raw.get(column_map["amount"], ""))
            if amount is None:
                continue  # unparsable rows are skipped, never zeroed in
            rows.append({"date": raw.get(column_map["date"], ""),
                         "amount": str(amount)})
            total += amount
    declared_total = data.get("source_total")
    if declared_total is not None and _decimal(declared_total) != total:
        return envelope("ERROR",
                        error="source_total does not reconcile with rows",
                        parsed_total=str(total))
    for old in supersedes:
        conn.execute("UPDATE reports SET superseded_by=? WHERE id=?",
                     (data["id"], old))
    conn.execute(
        "INSERT INTO reports(id,kind,currency,period_start,period_end,"
        "source_sha,source_total,rows_json,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (data["id"], data["kind"], data["currency"], data["period_start"],
         data["period_end"], digest, str(total), json.dumps(rows), now_iso()))
    new_revision = bump(conn)
    return envelope(report_id=data["id"], kind=data["kind"], rows=len(rows),
                    total=str(total), currency=data["currency"],
                    revision=new_revision)


def op_goal(args):
    data = load_input(args)
    missing = need(data, "metric", "amount", "currency", "period")
    if missing:
        return blocked(missing)
    if data["metric"] not in {"revenue", "royalties", "pre_tax_profit"}:
        return envelope("ERROR", error="unknown goal metric",
                        valid=["revenue", "royalties", "pre_tax_profit"])
    if _decimal(data["amount"]) is None:
        return envelope("ERROR", error="amount must be a decimal string")
    if data["period"] not in {"monthly", "cumulative"}:
        return envelope("ERROR", error="period must be monthly or cumulative")
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    payload = {k: v for k, v in data.items() if k != "expected_revision"}
    conn.execute("INSERT OR REPLACE INTO goal(id,payload,created_at) "
                 "VALUES (1,?,?)", (json.dumps(payload, sort_keys=True),
                                   now_iso()))
    new_revision = bump(conn)
    return envelope(goal=payload, revision=new_revision,
                    note="A goal is a scenario input, not a prediction.")


def op_progress(args):
    conn = connect(args.workspace)
    goal_row = conn.execute("SELECT payload FROM goal WHERE id=1").fetchone()
    if not goal_row:
        return blocked(["goal"], message="Set a goal first with `goal set`.")
    goal = json.loads(goal_row["payload"])
    totals: dict[str, dict[str, str]] = {}
    kinds_seen: set[str] = set()
    for row in conn.execute(
            "SELECT kind, currency, rows_json FROM reports "
            "WHERE superseded_by IS NULL"):
        kinds_seen.add(row["kind"])
        bucket = totals.setdefault(row["currency"],
                                   {"royalties": "0", "ads": "0", "costs": "0"})
        rows = json.loads(row["rows_json"])
        running = Decimal(bucket[row["kind"]])
        for entry in rows:
            running += Decimal(entry["amount"])
        bucket[row["kind"]] = str(running)
    missing_kinds = sorted(REPORT_KINDS - kinds_seen)
    currencies = {}
    for currency, bucket in totals.items():
        royalties = Decimal(bucket["royalties"])
        profit = royalties - Decimal(bucket["ads"]) - Decimal(bucket["costs"])
        target = Decimal(goal["amount"])
        currencies[currency] = {
            **bucket,
            "pre_tax_profit": str(profit),
            "goal_amount": goal["amount"],
            "goal_progress_pct": (
                None if target == 0
                else str((profit / target * 100).quantize(Decimal("0.1")))),
        }
    return envelope(goal=goal, totals=currencies,
                    missing_report_kinds=missing_kinds,
                    note=("Missing report kinds are gaps, not zeros. "
                          "Ad-attributed retail sales are not royalties."))


OPS = {
    "report-import": op_report_import,
    "set": op_goal,
    "progress": op_progress,
}
