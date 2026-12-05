#!/usr/bin/env python3
"""inkflow research — evidence records and the enforced five-choice gate.

The gate is code, not convention: `options` refuses a comparison set that is
not exactly five distinct options, each backed by at least two stored
evidence records with a real HTTPS URL, a non-empty excerpt and a
non-future observation time. `choose` refuses anything else.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from inkflow_store import (blocked, bump, check_revision, connect, envelope,
                           load_input, need, now_iso, require_stage,
                           sha256_text)

HTTPS_RE = re.compile(r"^https://[^\s]+$", re.IGNORECASE)
EVIDENCE_KINDS = {"listing", "review", "sample", "discussion",
                  "search_trend", "keyword_metric", "ad_metric", "policy",
                  "country", "cover", "sales", "reader_feedback", "author_notes"}
REQUIRED_OPTION_FIELDS = ["title", "reader", "gap", "contrary_evidence",
                          "effort_and_cost", "next_test"]


def _parse_observed(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    if parsed.tzinfo is None:
        return None  # timezone-aware observations only
    return parsed


def op_source(args):
    data = load_input(args)
    missing = need(data, "id", "url", "title", "excerpt", "kind", "observed_at")
    if missing:
        return blocked(missing)
    if data["kind"] not in EVIDENCE_KINDS:
        return envelope("ERROR", error=f"unknown evidence kind: {data['kind']}",
                        kinds=sorted(EVIDENCE_KINDS))
    if data["kind"] != "author_notes" and not HTTPS_RE.match(data["url"]):
        return envelope("ERROR",
                        error="external evidence needs a public https:// URL")
    observed = _parse_observed(data["observed_at"])
    if observed is None:
        return envelope("ERROR",
                        error="observed_at must be timezone-aware ISO-8601")
    if observed > datetime.now(timezone.utc):
        return envelope("ERROR", error="observed_at cannot be in the future")
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    digest = sha256_text("|".join([data["id"], data["url"], data["title"],
                                   data["excerpt"], data["observed_at"]]))
    conn.execute(
        "INSERT OR REPLACE INTO sources"
        "(id,url,title,excerpt,kind,observed_at,marketplace,format,sha256,"
        " created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (data["id"], data["url"], data["title"], data["excerpt"], data["kind"],
         data["observed_at"], data.get("marketplace"), data.get("format"),
         digest, now_iso()))
    new_revision = bump(conn)
    return envelope(source_id=data["id"], sha256=digest, revision=new_revision)


def op_sources(args):
    conn = connect(args.workspace)
    rows = conn.execute(
        "SELECT id,url,title,kind,observed_at,marketplace,format "
        "FROM sources ORDER BY created_at").fetchall()
    return envelope(sources=[dict(r) for r in rows], count=len(rows))


def _validate_option_set(conn, options: list) -> list[str]:
    """Return human-readable reasons the set cannot gate research."""
    problems: list[str] = []
    if len(options) != 5:
        problems.append(f"need exactly 5 options, got {len(options)}")
        return problems  # further checks would be noise
    ids = [o.get("id") for o in options]
    if len(set(ids)) != 5:
        problems.append("option ids must be distinct")
    known_sources = {r["id"] for r in conn.execute("SELECT id FROM sources")}
    for opt in options:
        oid = opt.get("id", "?")
        for field in REQUIRED_OPTION_FIELDS:
            value = opt.get(field)
            if not value or (isinstance(value, str) and not value.strip()):
                problems.append(f"option {oid}: missing {field}")
        evidence_ids = opt.get("evidence_ids") or []
        if len(evidence_ids) < 2:
            problems.append(f"option {oid}: needs at least 2 evidence_ids")
        for eid in evidence_ids:
            if eid not in known_sources:
                problems.append(f"option {oid}: unknown evidence id {eid}")
    return problems


def op_options(args):
    data = load_input(args)
    missing = need(data, "set_id", "options")
    if missing:
        return blocked(missing)
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    options = data["options"]
    if not isinstance(options, list):
        return envelope("ERROR", error="options must be a list")
    problems = _validate_option_set(conn, options)
    if problems:
        return blocked(["options"], problems=problems,
                       message="The five-choice gate refused this set.")
    digest = sha256_text(json.dumps(options, sort_keys=True))
    conn.execute("DELETE FROM options WHERE set_id=?", (data["set_id"],))
    for opt in options:
        conn.execute(
            "INSERT INTO options(set_id,option_id,payload,sha256,created_at) "
            "VALUES (?,?,?,?,?)",
            (data["set_id"], opt["id"], json.dumps(opt, sort_keys=True),
             sha256_text(json.dumps(opt, sort_keys=True)), now_iso()))
    new_revision = bump(conn)
    return envelope(set_id=data["set_id"], options_sha=digest,
                    count=len(options), revision=new_revision,
                    next="Present the five choices; record the author's pick "
                         "with `research choose`.")


def op_choose(args):
    data = load_input(args)
    missing = need(data, "set_id", "option_id", "decision_basis")
    if missing:
        return blocked(missing)
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    rows = conn.execute("SELECT * FROM options WHERE set_id=?",
                        (data["set_id"],)).fetchall()
    if len(rows) != 5:
        return blocked(["options"],
                       message="No complete five-option set is stored; "
                               "run `research options` first.")
    payloads = [json.loads(r["payload"]) for r in rows]
    problems = _validate_option_set(conn, payloads)
    if problems:
        return blocked(["options"], problems=problems,
                       message="Stored options no longer pass the gate; "
                               "refresh evidence and resave.")
    digest = sha256_text(json.dumps(payloads, sort_keys=True))
    known = {r["option_id"] for r in rows}
    if data["option_id"] not in known:
        return envelope("ERROR", error="option_id is not in the stored set",
                        valid=sorted(known))
    conn.execute(
        "INSERT OR REPLACE INTO choices"
        "(kind,option_id,basis,options_sha,created_at) VALUES (?,?,?,?,?)",
        (data["set_id"], data["option_id"], data["decision_basis"], digest,
         now_iso()))
    new_revision = bump(conn, stage="research")
    chosen = next(p for p in payloads if p["id"] == data["option_id"])
    return envelope(set_id=data["set_id"], chosen=chosen,
                    revision=new_revision,
                    next="Build the voice: `book persona` then `book sample` "
                         "and `book accept-sample`.")


OPS = {
    "source": op_source,
    "sources": op_sources,
    "options": op_options,
    "choose": op_choose,
}
