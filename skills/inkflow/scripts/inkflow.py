#!/usr/bin/env python3
"""inkflow — unified CLI. Every operation prints one typed JSON envelope.

Usage:
  python inkflow.py doctor
  python inkflow.py init --workspace DIR --input in.json
  python inkflow.py status --workspace DIR
  python inkflow.py guide <list|create|show|answer|confirm> [--input f]
  python inkflow.py research <source|sources|options|choose> --workspace DIR
  python inkflow.py book <persona|sample|accept-sample|plan|chapter|bible|review>
  python inkflow.py export --workspace DIR --input in.json
  python inkflow.py goal <set|progress|report-import> --workspace DIR
  python inkflow.py publish <prepare|outcome> --workspace DIR

Mutations accept --input <file.json> or --input-json '<json>' and an
expected_revision inside the input for optimistic concurrency.
Statuses: OK (done), BLOCKED (gate, with reasons), CONFLICT (stale
revision), UNAVAILABLE (capability missing), ERROR (bad input).
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from inkflow_store import (TOOL, VERSION, blocked, connect, content_sha,
                           envelope, get_meta, load_input, need, now_iso,
                           set_meta, stale_editions, stale_packages,
                           stale_reviews, stage)

DOMAINS = {
    "guide": "inkflow_guide",
    "research": "inkflow_research",
    "book": "inkflow_book",
    "goal": "inkflow_finance",
    "publish": "inkflow_publish",
}


def cmd_doctor(_args):
    import sqlite3
    capabilities = {"sqlite": True, "epub": True}
    try:
        import reportlab  # noqa: F401
        capabilities["pdf"] = True
    except ImportError:
        capabilities["pdf"] = False
    try:
        import docx  # noqa: F401
        capabilities["docx"] = True
    except ImportError:
        capabilities["docx"] = False
    try:
        import pytest  # noqa: F401
        capabilities["pytest"] = True
    except ImportError:
        capabilities["pytest"] = False
    from inkflow_store import memory_dir
    mem = memory_dir()
    writable = False
    try:
        mem.mkdir(parents=True, exist_ok=True)
        probe = mem / ".probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        writable = True
    except OSError:
        pass
    return envelope(
        python=sys.version.split()[0],
        sqlite=sqlite3.sqlite_version,
        memory_dir=str(mem),
        memory_writable=writable,
        capabilities=capabilities,
        missing=[k for k, v in capabilities.items() if not v],
        note=("OK only means local capabilities were detected; it says "
              "nothing about accounts, marketplaces or demand."))


def cmd_init(args):
    data = load_input(args)
    missing = need(data, "title", "country", "language")
    if missing:
        return blocked(missing)
    db = Path(args.workspace) / "inkflow.sqlite3"
    if db.exists():
        return envelope("ERROR",
                        error="workspace already initialised; init never "
                              "overwrites")
    conn = connect(args.workspace)
    set_meta(conn, "title", data["title"])
    set_meta(conn, "country", data["country"])
    set_meta(conn, "language", data["language"])
    set_meta(conn, "stage", "intake")
    set_meta(conn, "revision", "0")
    set_meta(conn, "created_at", now_iso())
    conn.commit()
    return envelope(workspace=str(Path(args.workspace).resolve()),
                    title=data["title"], stage="intake", revision=0,
                    next="Save research evidence with `research source`.")


def cmd_status(args):
    conn = connect(args.workspace)
    chapters = conn.execute(
        "SELECT COUNT(*) n FROM (SELECT id FROM chapters GROUP BY id)"
    ).fetchone()["n"]
    sources = conn.execute("SELECT COUNT(*) n FROM sources").fetchone()["n"]
    reviews = conn.execute("SELECT COUNT(*) n FROM reviews").fetchone()["n"]
    editions = [dict(r) for r in conn.execute(
        "SELECT id, format, path, created_at FROM editions")]
    return envelope(
        title=get_meta(conn, "title"),
        stage=stage(conn),
        revision=int(get_meta(conn, "revision", "0")),
        content_sha=content_sha(conn),
        counts={"sources": sources, "chapters": chapters, "reviews": reviews,
                "editions": len(editions)},
        editions=editions,
        stale_reviews=stale_reviews(conn),
        stale_editions=stale_editions(conn),
        stale_packages=stale_packages(conn),
    )


def cmd_export(args):
    module = importlib.import_module("inkflow_export")
    return module.OPS["export"](args)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="inkflow")
    parser.add_argument("domain",
                        choices=["doctor", "init", "status", "export",
                                 *DOMAINS.keys()])
    parser.add_argument("operation", nargs="?")
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--input")
    parser.add_argument("--input-json")
    args = parser.parse_args(argv)
    try:
        if args.domain == "doctor":
            result = cmd_doctor(args)
        elif args.domain == "init":
            result = cmd_init(args)
        elif args.domain == "status":
            result = cmd_status(args)
        elif args.domain == "export":
            result = cmd_export(args)
        else:
            if not args.operation:
                result = blocked(["operation"],
                                 valid=sorted(
                                     importlib.import_module(
                                         DOMAINS[args.domain]).OPS))
            else:
                module = importlib.import_module(DOMAINS[args.domain])
                op = module.OPS.get(args.operation)
                result = op(args) if op else envelope(
                    "ERROR", error=f"unknown operation: {args.operation}",
                    valid=sorted(module.OPS))
    except Exception as exc:  # never dump a traceback at an author
        result = envelope("ERROR", error=f"{type(exc).__name__}: {exc}")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
