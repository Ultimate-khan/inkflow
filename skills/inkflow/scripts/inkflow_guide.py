#!/usr/bin/env python3
"""inkflow guide — author profiles, intake answers and session confirmation.

Author memory lives outside any single book workspace so returning authors
confirm saved answers instead of re-answering. Sensitive data (passwords,
identity documents, banking) must never be stored here.
"""
from __future__ import annotations

import json
import uuid

from inkflow_store import (blocked, connect_memory, envelope, load_input,
                           need, now_iso)

INTAKE_FIELDS = [
    "country", "conversation_language", "book_language", "experience",
    "existing_material", "interests", "reader", "book_type", "formats",
    "target_marketplace", "publishing_channels", "business_model",
    "content_creation_preference", "operating_mode", "account_status",
]
STRUCTURED_FIELDS = ["time", "budget", "marketing_budget", "goal",
                     "print_preferences"]
FORBIDDEN_KEYS = {"password", "passport", "id_document", "bank_account",
                  "card_number", "ssn", "tax_id"}


def _row_to_profile(row):
    return {
        "profile_id": row["id"],
        "label": row["label"],
        "revision": row["revision"],
        "data": json.loads(data),
        "created_at": row["created_at"],
    }


def op_list(_args):
    conn = connect_memory()
    rows = conn.execute(
        "SELECT id, label, created_at FROM profiles ORDER BY created_at").fetchall()
    return envelope(profiles=[{"profile_id": r["id"], "label": r["label"]}
                              for r in rows],
                    hint="Select an author explicitly; never assume the first.")


def op_create(args):
    data = load_input(args)
    missing = need(data, "label")
    if missing:
        return blocked(missing)
    conn = connect_memory()
    profile_id = "p-" + uuid.uuid4().hex[:10]
    conn.execute(
        "INSERT INTO profiles(id, label, data, revision, created_at) "
        "VALUES (?,?,?,0,?)",
        (profile_id, data["label"], "{}", now_iso()))
    conn.commit()
    return envelope(profile_id=profile_id, revision=0,
                    next="Collect intake answers with `guide answer`.")


def op_show(args):
    data = load_input(args)
    missing = need(data, "profile_id")
    if missing:
        return blocked(missing)
    conn = connect_memory()
    row = conn.execute("SELECT * FROM profiles WHERE id=?",
                       (data["profile_id"],)).fetchone()
    if not row:
        return envelope("ERROR", error="unknown profile_id")
    profile = _row_to_profile(row)
    answered = sorted(profile["data"].get("answers", {}).keys())
    profile["answered_fields"] = answered
    profile["missing_fields"] = [f for f in INTAKE_FIELDS
                                 if f not in answered]
    profile["confirmed"] = bool(profile["data"].get("confirmed"))
    return envelope(**profile)


def op_answer(args):
    data = load_input(args)
    missing = need(data, "profile_id", "answers")
    if missing:
        return blocked(missing)
    if not isinstance(data["answers"], dict):
        return envelope("ERROR", error="answers must be an object")
    lowered = {str(k).lower() for k in data["answers"]}
    leaked = sorted(lowered & FORBIDDEN_KEYS)
    if leaked:
        return envelope("ERROR",
                        error=f"refusing to store sensitive fields: {leaked}")
    conn = connect_memory()
    row = conn.execute("SELECT * FROM profiles WHERE id=?",
                       (data["profile_id"],)).fetchone()
    if not row:
        return envelope("ERROR", error="unknown profile_id")
    stored = json.loads(row["data"])
    if data.get("expected_revision") is not None and \
            int(data["expected_revision"]) != row["revision"]:
        return envelope("CONFLICT", current_revision=row["revision"],
                        message="Stale profile revision; reload before saving.")
    answers = stored.setdefault("answers", {})
    changed = []
    for key, value in data["answers"].items():
        if key not in INTAKE_FIELDS and key not in STRUCTURED_FIELDS:
            return envelope("ERROR", error=f"unknown intake field: {key}")
        if answers.get(key) != value:
            changed.append(key)
        answers[key] = value
    if changed:
        stored["confirmed"] = False  # any change invalidates confirmation
    stored["origin"] = data.get("origin", "author_stated")
    new_revision = row["revision"] + 1
    conn.execute("UPDATE profiles SET data=?, revision=? WHERE id=?",
                 (json.dumps(stored), new_revision, data["profile_id"]))
    conn.commit()
    still_missing = [f for f in INTAKE_FIELDS if f not in answers]
    return envelope(profile_id=data["profile_id"], revision=new_revision,
                    changed=changed, missing_fields=still_missing,
                    confirmed=False,
                    next="Confirm the remembered answers with `guide confirm`.")


def op_confirm(args):
    data = load_input(args)
    missing = need(data, "profile_id")
    if missing:
        return blocked(missing)
    conn = connect_memory()
    row = conn.execute("SELECT * FROM profiles WHERE id=?",
                       (data["profile_id"],)).fetchone()
    if not row:
        return envelope("ERROR", error="unknown profile_id")
    if data.get("expected_revision") is not None and \
            int(data["expected_revision"]) != row["revision"]:
        return envelope("CONFLICT", current_revision=row["revision"],
                        message="Stale profile revision; reload before confirming.")
    stored = json.loads(row["data"])
    answers = stored.get("answers", {})
    missing_fields = [f for f in INTAKE_FIELDS if f not in answers]
    if missing_fields:
        return blocked(["intake"], missing_fields=missing_fields,
                       message="Intake is incomplete; collect answers first.")
    stored["confirmed"] = True
    new_revision = row["revision"] + 1
    conn.execute("UPDATE profiles SET data=?, revision=? WHERE id=?",
                 (json.dumps(stored), new_revision, data["profile_id"]))
    conn.commit()
    return envelope(profile_id=data["profile_id"], revision=new_revision,
                    confirmed=True,
                    next="Start research with `research source` + `research options`.")


OPS = {
    "list": op_list,
    "create": op_create,
    "show": op_show,
    "answer": op_answer,
    "confirm": op_confirm,
}
