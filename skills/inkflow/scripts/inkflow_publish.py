#!/usr/bin/env python3
"""inkflow publish — owner-review packages and outcome records.

A package is only creatable when a current edition exists and the owner has
supplied every consequential decision (rights, territories, ISBN stance,
AI disclosure, price). `prepare` never submits anything. `outcome` records
what the owner reports from the real platform — local records are receipts
of claims, not proof of a live listing.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

from inkflow_store import (blocked, bump, check_revision, connect, content_sha,
                           envelope, load_input, need, now_iso, require_stage,
                           sha256_text, stale_editions)

CHANNELS = {"kdp_ebook", "kdp_paperback", "lulu_print", "lulu_ebook"}
OUTCOME_STATES = {"submitted", "uncertain", "retailer_approved",
                  "listing_verified", "rejected"}


def op_prepare(args):
    data = load_input(args)
    missing = need(data, "id", "channel", "edition_id", "territories",
                   "rights_declaration", "isbn_decision", "ai_disclosure",
                   "price", "currency")
    if missing:
        return blocked(missing,
                       message="Every consequential decision must be explicit.")
    if data["channel"] not in CHANNELS:
        return envelope("ERROR", error="unknown channel",
                        valid=sorted(CHANNELS))
    try:
        price = Decimal(str(data["price"]))
    except InvalidOperation:
        return envelope("ERROR", error="price must be a decimal string")
    if price < 0:
        return envelope("ERROR", error="price cannot be negative")
    conn = connect(args.workspace)
    gate = require_stage(conn, "produce")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    edition = conn.execute("SELECT * FROM editions WHERE id=?",
                           (data["edition_id"],)).fetchone()
    if not edition:
        return envelope("ERROR", error="unknown edition_id")
    if data["edition_id"] in stale_editions(conn):
        return blocked(["stale_edition"],
                       message="The edition predates current content; "
                               "export a fresh edition first.")
    payload = {k: v for k, v in data.items() if k != "expected_revision"}
    digest = sha256_text(json.dumps(payload, sort_keys=True))
    source = content_sha(conn)
    conn.execute(
        "INSERT OR REPLACE INTO packages"
        "(id,channel,payload,sha256,source_sha,created_at) "
        "VALUES (?,?,?,?,?,?)",
        (data["id"], data["channel"], json.dumps(payload, sort_keys=True),
         digest, source, now_iso()))
    new_revision = bump(conn, stage="publish_ready")
    return envelope(package_id=data["id"], channel=data["channel"],
                    package_sha=digest, revision=new_revision,
                    next=("Owner completes the real platform flow. Record "
                          "what actually happened with `publish outcome`."))


def op_outcome(args):
    data = load_input(args)
    missing = need(data, "id", "package_id", "state", "reported_by")
    if missing:
        return blocked(missing)
    if data["state"] not in OUTCOME_STATES:
        return envelope("ERROR", error="unknown outcome state",
                        valid=sorted(OUTCOME_STATES))
    conn = connect(args.workspace)
    gate = require_stage(conn, "publish_ready")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    package = conn.execute("SELECT id FROM packages WHERE id=?",
                           (data["package_id"],)).fetchone()
    if not package:
        return envelope("ERROR", error="unknown package_id")
    conn.execute(
        "INSERT INTO outcomes(id,package_id,state,notes,created_at) "
        "VALUES (?,?,?,?,?)",
        (data["id"], data["package_id"], data["state"], data.get("notes"),
         now_iso()))
    stage = "published" if data["state"] == "listing_verified" else None
    new_revision = bump(conn, stage=stage)
    return envelope(outcome_id=data["id"], state=data["state"],
                    revision=new_revision,
                    note=("This records an owner-reported platform state; it "
                          "is not independent verification."))


OPS = {"prepare": op_prepare, "outcome": op_outcome}
