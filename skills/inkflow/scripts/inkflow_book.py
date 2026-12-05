#!/usr/bin/env python3
"""inkflow book — persona, accepted sample, plan, chapters, bible, reviews.

Every record is hash-bound. Editing a chapter, the plan, a bible or a source
changes the project's content fingerprint, which marks dependent reviews,
editions and packages stale. The CLI reports staleness; it never lets a stale
review count as current.
"""
from __future__ import annotations

import json

from inkflow_store import (PROVENANCE, blocked, bump, check_revision, connect,
                           content_sha, envelope, load_input, need, now_iso,
                           require_stage, sha256_text)

REVIEW_ROLES = {"author", "editorial", "reader", "cover", "visual", "rights"}
REVIEWER_TYPES = {"human", "model"}
ROUTES = {"nonfiction", "fiction", "children", "comics", "workbook",
          "coloring", "puzzles"}


def op_persona(args):
    data = load_input(args)
    missing = need(data, "reader", "tone", "viewpoint", "vocabulary")
    if missing:
        return blocked(missing)
    conn = connect(args.workspace)
    gate = require_stage(conn, "research")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    payload = {k: v for k, v in data.items() if k != "expected_revision"}
    digest = sha256_text(json.dumps(payload, sort_keys=True))
    conn.execute(
        "INSERT OR REPLACE INTO personas(id,payload,sha256,created_at) "
        "VALUES (1,?,?,?)", (json.dumps(payload, sort_keys=True), digest,
                             now_iso()))
    new_revision = bump(conn)
    return envelope(persona_sha=digest, revision=new_revision,
                    next="Draft a short sample and save it with `book sample`.")


def op_sample(args):
    data = load_input(args)
    missing = need(data, "body", "provenance")
    if missing:
        return blocked(missing)
    if data["provenance"] not in PROVENANCE:
        return envelope("ERROR", error="unknown provenance",
                        valid=sorted(PROVENANCE))
    if data["provenance"] == "human_authored" and not data.get("attested_by"):
        # code-enforced honesty: human authorship needs a named attester
        return envelope("ERROR",
                        error="human_authored provenance requires attested_by")
    conn = connect(args.workspace)
    gate = require_stage(conn, "research")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    digest = sha256_text(data["body"])
    cur = conn.execute(
        "INSERT INTO samples(body,provenance,sha256,accepted,created_at) "
        "VALUES (?,?,?,0,?)",
        (data["body"], data["provenance"], digest, now_iso()))
    new_revision = bump(conn)
    return envelope(sample_id=cur.lastrowid, sample_sha=digest,
                    accepted=False, revision=new_revision,
                    next="The author accepts with `book accept-sample`.")


def op_accept_sample(args):
    data = load_input(args)
    missing = need(data, "sample_sha", "decision_basis")
    if missing:
        return blocked(missing)
    conn = connect(args.workspace)
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    row = conn.execute(
        "SELECT id FROM samples WHERE sha256=? ORDER BY id DESC LIMIT 1",
        (data["sample_sha"],)).fetchone()
    if not row:
        return envelope("ERROR", error="no sample matches sample_sha")
    conn.execute("UPDATE samples SET accepted=0")
    conn.execute("UPDATE samples SET accepted=1 WHERE id=?", (row["id"],))
    new_revision = bump(conn, stage="voice")
    return envelope(accepted_sample=data["sample_sha"], revision=new_revision,
                    next="Plan the book with `book plan`.")


def op_plan(args):
    data = load_input(args)
    missing = need(data, "title", "author", "language", "route", "promise",
                   "reader", "voice", "chapters")
    if missing:
        return blocked(missing)
    if data["route"] not in ROUTES:
        return envelope("ERROR", error=f"unknown route: {data['route']}",
                        valid=sorted(ROUTES))
    if not isinstance(data["chapters"], list) or not data["chapters"]:
        return envelope("ERROR", error="chapters must be a non-empty list")
    for chapter in data["chapters"]:
        if not isinstance(chapter, dict) or need(chapter, "id", "title",
                                                 "purpose", "deliverable"):
            return envelope("ERROR",
                            error="each chapter needs id, title, purpose, "
                                  "deliverable")
    conn = connect(args.workspace)
    gate = require_stage(conn, "voice")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    accepted = conn.execute(
        "SELECT sha256 FROM samples WHERE accepted=1").fetchone()
    if not accepted:
        return blocked(["accepted_sample"],
                       message="No accepted sample; the voice gate is code.")
    payload = {k: v for k, v in data.items() if k != "expected_revision"}
    digest = sha256_text(json.dumps(payload, sort_keys=True))
    next_rev = (conn.execute("SELECT COALESCE(MAX(revision),0)+1 r "
                             "FROM plans").fetchone()["r"])
    conn.execute(
        "INSERT INTO plans(revision,payload,sha256,created_at) "
        "VALUES (?,?,?,?)",
        (next_rev, json.dumps(payload, sort_keys=True), digest, now_iso()))
    new_revision = bump(conn, stage="draft")
    return envelope(plan_revision=next_rev, plan_sha=digest,
                    revision=new_revision,
                    next="Draft chapters with `book chapter`.")


def op_chapter(args):
    data = load_input(args)
    missing = need(data, "id", "title", "body", "provenance", "rights_basis",
                   "change_summary")
    if missing:
        return blocked(missing)
    if data["provenance"] not in PROVENANCE:
        return envelope("ERROR", error="unknown provenance",
                        valid=sorted(PROVENANCE))
    if data["provenance"] == "human_authored" and not data.get("attested_by"):
        return envelope("ERROR",
                        error="human_authored provenance requires attested_by")
    conn = connect(args.workspace)
    gate = require_stage(conn, "draft")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    plan = conn.execute(
        "SELECT payload FROM plans ORDER BY revision DESC LIMIT 1").fetchone()
    if plan:
        planned = {c["id"] for c in json.loads(plan["payload"])["chapters"]}
        if data["id"] not in planned:
            return envelope("ERROR",
                            error=f"chapter id '{data['id']}' is not in the "
                                  "current plan",
                            planned=sorted(planned))
    digest = sha256_text(data["body"])
    next_rev = conn.execute(
        "SELECT COALESCE(MAX(revision),0)+1 r FROM chapters WHERE id=?",
        (data["id"],)).fetchone()["r"]
    conn.execute(
        "INSERT INTO chapters(id,revision,title,body,provenance,rights_basis,"
        "sha256,created_at) VALUES (?,?,?,?,?,?,?,?)",
        (data["id"], next_rev, data["title"], data["body"], data["provenance"],
         data["rights_basis"], digest, now_iso()))
    new_revision = bump(conn)
    return envelope(chapter_id=data["id"], chapter_revision=next_rev,
                    sha256=digest, revision=new_revision,
                    note="Dependent reviews/editions covering older content "
                         "are now stale.")


def op_bible(args):
    data = load_input(args)
    missing = need(data, "route", "data")
    if missing:
        return blocked(missing)
    if data["route"] not in ROUTES:
        return envelope("ERROR", error=f"unknown route: {data['route']}",
                        valid=sorted(ROUTES))
    conn = connect(args.workspace)
    gate = require_stage(conn, "draft")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    payload = json.dumps(data["data"], sort_keys=True)
    digest = sha256_text(payload)
    conn.execute(
        "INSERT OR REPLACE INTO bibles(route,payload,sha256,created_at) "
        "VALUES (?,?,?,?)", (data["route"], payload, digest, now_iso()))
    new_revision = bump(conn)
    return envelope(route=data["route"], bible_sha=digest,
                    revision=new_revision)


def op_review(args):
    data = load_input(args)
    missing = need(data, "id", "target_kind", "target_id", "role", "result",
                   "reviewer", "reviewer_type")
    if missing:
        return blocked(missing)
    if data["role"] not in REVIEW_ROLES:
        return envelope("ERROR", error="unknown role",
                        valid=sorted(REVIEW_ROLES))
    if data["result"] not in {"pass", "changes_requested"}:
        return envelope("ERROR",
                        error="result must be pass or changes_requested")
    if data["reviewer_type"] not in REVIEWER_TYPES:
        return envelope("ERROR", error="unknown reviewer_type",
                        valid=sorted(REVIEWER_TYPES))
    independent = bool(data.get("independent"))
    if independent and data["reviewer_type"] != "human":
        # a model can never be recorded as an independent reviewer — in code
        return envelope("ERROR",
                        error="model reviews cannot be marked independent")
    conn = connect(args.workspace)
    gate = require_stage(conn, "draft")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    if data["target_kind"] == "chapter":
        row = conn.execute(
            "SELECT 1 FROM chapters WHERE id=? LIMIT 1",
            (data["target_id"],)).fetchone()
        if not row:
            return envelope("ERROR", error="unknown chapter target")
    elif data["target_kind"] != "book":
        return envelope("ERROR",
                        error="target_kind must be chapter or book")
    current = content_sha(conn)
    if data["result"] == "pass":
        open_change = conn.execute(
            "SELECT id FROM reviews WHERE target_kind=? AND target_id=? AND "
            "role=? AND result='changes_requested' AND subject_sha=?",
            (data["target_kind"], data["target_id"], data["role"],
             current)).fetchone()
        if open_change:
            return blocked(["changes_requested"],
                           review_id=open_change["id"],
                           message="A current change request blocks a pass "
                                   "for this role; revise or reconcile first.")
    conn.execute(
        "INSERT OR REPLACE INTO reviews"
        "(id,target_kind,target_id,role,result,reviewer,reviewer_type,"
        " independent,notes,subject_sha,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (data["id"], data["target_kind"], data["target_id"], data["role"],
         data["result"], data["reviewer"], data["reviewer_type"],
         1 if independent else 0, data.get("notes"), current, now_iso()))
    new_revision = bump(conn)
    return envelope(review_id=data["id"], subject_sha=current,
                    revision=new_revision)


OPS = {
    "persona": op_persona,
    "sample": op_sample,
    "accept-sample": op_accept_sample,
    "plan": op_plan,
    "chapter": op_chapter,
    "bible": op_bible,
    "review": op_review,
}
