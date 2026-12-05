#!/usr/bin/env python3
"""inkflow store — SQLite persistence, hashing, revisions and stage gates.

One database per book workspace plus one author-memory database.
All state changes go through here so that gates are enforced by code,
not by prompting alone.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOL = "inkflow"
VERSION = "0.1.0"

STAGES = [
    "intake",        # author confirmed for this session
    "research",      # five-evidenced-choices recorded, one chosen
    "voice",         # persona saved and sample accepted
    "draft",         # plan saved, chapters in progress
    "review",        # every chapter carries a current passing review
    "produce",       # at least one current edition exported
    "publish_ready", # a complete, current owner package exists
    "published",     # owner-reported outcome recorded
]

PROVENANCE = {"human_authored", "ai_assisted", "ai_generated", "unknown"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def envelope(status: str = "OK", **payload):
    ok = status == "OK"
    return {"tool": TOOL, "version": VERSION, "ok": ok, "status": status, **payload}


def blocked(missing, **payload):
    return envelope("BLOCKED", missing=missing, **payload)


def conflict(**payload):
    return envelope("CONFLICT", **payload)


def unavailable(reason, **payload):
    return envelope("UNAVAILABLE", reason=reason, **payload)


def error(message, **payload):
    return envelope("ERROR", error=message, **payload)


# ---------------------------------------------------------------------------
# paths

def memory_dir() -> Path:
    override = os.environ.get("INKFLOW_MEMORY_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
        return Path(base) / "inkflow" / "memory"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "inkflow" / "memory"


def workspace_db_path(workspace: str | Path) -> Path:
    return Path(workspace) / "inkflow.sqlite3"


# ---------------------------------------------------------------------------
# workspace database

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL,
  excerpt TEXT NOT NULL, kind TEXT NOT NULL, observed_at TEXT NOT NULL,
  marketplace TEXT, format TEXT, sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS options (
  set_id TEXT NOT NULL, option_id TEXT NOT NULL, payload TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY (set_id, option_id));
CREATE TABLE IF NOT EXISTS choices (
  kind TEXT PRIMARY KEY, option_id TEXT NOT NULL, basis TEXT NOT NULL,
  options_sha TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS personas (
  id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS samples (
  id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL,
  provenance TEXT NOT NULL, sha256 TEXT NOT NULL,
  accepted INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plans (
  revision INTEGER PRIMARY KEY, payload TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chapters (
  id TEXT NOT NULL, revision INTEGER NOT NULL, title TEXT NOT NULL,
  body TEXT NOT NULL, provenance TEXT NOT NULL, rights_basis TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY (id, revision));
CREATE TABLE IF NOT EXISTS bibles (
  route TEXT PRIMARY KEY, payload TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  id TEXT PRIMARY KEY, target_kind TEXT NOT NULL, target_id TEXT NOT NULL,
  role TEXT NOT NULL, result TEXT NOT NULL, reviewer TEXT NOT NULL,
  reviewer_type TEXT NOT NULL, independent INTEGER NOT NULL DEFAULT 0,
  notes TEXT, subject_sha TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY, path TEXT NOT NULL, provenance TEXT NOT NULL,
  rights_basis TEXT NOT NULL, alt_text TEXT NOT NULL,
  sha256 TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS editions (
  id TEXT PRIMARY KEY, format TEXT NOT NULL, path TEXT NOT NULL,
  sha256 TEXT NOT NULL, source_sha TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS packages (
  id TEXT PRIMARY KEY, channel TEXT NOT NULL, payload TEXT NOT NULL,
  sha256 TEXT NOT NULL, source_sha TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outcomes (
  id TEXT PRIMARY KEY, package_id TEXT NOT NULL, state TEXT NOT NULL,
  notes TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, currency TEXT NOT NULL,
  period_start TEXT NOT NULL, period_end TEXT NOT NULL,
  source_sha TEXT NOT NULL, source_total TEXT NOT NULL,
  rows_json TEXT NOT NULL, superseded_by TEXT,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS goal (
  id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL,
  created_at TEXT NOT NULL);
"""

MEMORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
  id TEXT PRIMARY KEY, label TEXT NOT NULL, data TEXT NOT NULL,
  revision INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
"""


def connect(workspace: str | Path) -> sqlite3.Connection:
    path = workspace_db_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def connect_memory() -> sqlite3.Connection:
    path = memory_dir() / "inkflow.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(MEMORY_SCHEMA)
    return conn


def get_meta(conn, key, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn, key, value):
    conn.execute(
        "INSERT INTO meta(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)))


def revision(conn) -> int:
    return int(get_meta(conn, "revision", "0"))


def check_revision(conn, expected) -> dict | None:
    """Return a CONFLICT envelope when the caller's revision is stale."""
    if expected is None:
        return None
    current = revision(conn)
    if int(expected) != current:
        return conflict(current_revision=current,
                        message="Stale revision; reload state before mutating.")
    return None


def bump(conn, stage: str | None = None) -> int:
    new = revision(conn) + 1
    set_meta(conn, "revision", new)
    if stage:
        advance_stage(conn, stage)
    conn.commit()
    return new


def stage(conn) -> str:
    return get_meta(conn, "stage", "intake")


def stage_index(name: str) -> int:
    return STAGES.index(name)


def advance_stage(conn, target: str):
    """Move the project stage forward only; never silently rewind."""
    current = stage(conn)
    if stage_index(target) > stage_index(current):
        set_meta(conn, "stage", target)


def require_stage(conn, minimum: str):
    """Return a BLOCKED envelope unless the project reached `minimum`."""
    current = stage(conn)
    if stage_index(current) < stage_index(minimum):
        return blocked(
            ["stage"],
            current_stage=current,
            required_stage=minimum,
            message=f"This step needs the '{minimum}' stage; project is at '{current}'.")
    return None


# ---------------------------------------------------------------------------
# content fingerprint used for staleness checks

def content_sha(conn) -> str:
    """Hash over current plan + latest chapter revisions + bibles + sources."""
    parts: list[str] = []
    plan = conn.execute(
        "SELECT sha256 FROM plans ORDER BY revision DESC LIMIT 1").fetchone()
    parts.append(plan["sha256"] if plan else "no-plan")
    for row in conn.execute(
            "SELECT c.sha256 FROM chapters c "
            "JOIN (SELECT id, MAX(revision) r FROM chapters GROUP BY id) m "
            "ON c.id=m.id AND c.revision=m.r ORDER BY c.id"):
        parts.append(row["sha256"])
    for row in conn.execute("SELECT sha256 FROM bibles ORDER BY route"):
        parts.append(row["sha256"])
    for row in conn.execute("SELECT sha256 FROM sources ORDER BY id"):
        parts.append(row["sha256"])
    return sha256_text("|".join(parts))


def stale_reviews(conn) -> list[str]:
    current = content_sha(conn)
    return [r["id"] for r in conn.execute(
        "SELECT id FROM reviews WHERE subject_sha != ?", (current,))]


def stale_editions(conn) -> list[str]:
    current = content_sha(conn)
    return [r["id"] for r in conn.execute(
        "SELECT id FROM editions WHERE source_sha != ?", (current,))]


def stale_packages(conn) -> list[str]:
    current = content_sha(conn)
    return [r["id"] for r in conn.execute(
        "SELECT id FROM packages WHERE source_sha != ?", (current,))]


# ---------------------------------------------------------------------------
# input loading

def load_input(args) -> dict:
    """Load a JSON input object from --input path or --input-json string."""
    raw = None
    if getattr(args, "input", None):
        raw = Path(args.input).read_text(encoding="utf-8")
    elif getattr(args, "input_json", None):
        raw = args.input_json
    if raw is None:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    return data


def need(data: dict, *fields: str) -> list[str]:
    """Return the list of missing/empty required fields."""
    missing = []
    for field in fields:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    return missing
