#!/usr/bin/env python3
"""inkflow core tests — run with `python -m unittest` or pytest.

Covers the code-enforced gates that distinguish inkflow: the five-choice
research gate, revision conflicts, hash-based staleness, review gating of
exports, and report-import rules. Uses throwaway workspaces.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["INKFLOW_MEMORY_DIR"] = tempfile.mkdtemp(prefix="inkflow-mem-")

import inkflow  # noqa: E402


def run(*argv):
    """Invoke the CLI and return the parsed envelope."""
    from io import StringIO
    buffer = StringIO()
    stdout = sys.stdout
    sys.stdout = buffer
    try:
        inkflow.main(list(argv))
    finally:
        sys.stdout = stdout
    return json.loads(buffer.getvalue())


def observed():
    return "2026-01-15T10:00:00+00:00"


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="inkflow-ws-")
        result = run("init", "--workspace", self.dir, "--input-json",
                     json.dumps({"title": "T", "country": "US",
                                 "language": "en"}))
        self.assertEqual(result["status"], "OK", result)

    def seed_sources(self, count=10):
        for i in range(count):
            result = run("research", "source", "--workspace", self.dir,
                         "--input-json", json.dumps({
                             "id": f"s{i}", "url": f"https://example.com/{i}",
                             "title": f"Source {i}", "excerpt": "text",
                             "kind": "listing", "observed_at": observed()}))
            self.assertEqual(result["status"], "OK", result)

    def seed_options(self, set_id="niches"):
        options = [{
            "id": f"o{i}", "title": f"Idea {i}", "reader": "someone",
            "gap": "a gap", "contrary_evidence": "a counterpoint",
            "effort_and_cost": "low", "next_test": "a prototype",
            "evidence_ids": [f"s{i * 2}", f"s{i * 2 + 1}"],
        } for i in range(5)]
        return run("research", "options", "--workspace", self.dir,
                   "--input-json", json.dumps({"set_id": set_id,
                                               "options": options}))

    def seed_through_voice(self):
        self.seed_sources()
        self.assertEqual(self.seed_options()["status"], "OK")
        result = run("research", "choose", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "set_id": "niches", "option_id": "o0",
                         "decision_basis": "author picked it"}))
        self.assertEqual(result["status"], "OK", result)
        result = run("book", "persona", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "reader": "r", "tone": "t", "viewpoint": "v",
                         "vocabulary": "plain"}))
        self.assertEqual(result["status"], "OK", result)
        result = run("book", "sample", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "body": "A short sample.", "provenance":
                         "ai_assisted"}))
        self.assertEqual(result["status"], "OK", result)
        sha = result["sample_sha"]
        result = run("book", "accept-sample", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "sample_sha": sha, "decision_basis": "author ok"}))
        self.assertEqual(result["status"], "OK", result)

    def seed_plan_and_chapter(self):
        self.seed_through_voice()
        result = run("book", "plan", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "title": "T", "author": "A", "language": "en",
                         "route": "nonfiction", "promise": "p",
                         "reader": "r", "voice": "v",
                         "chapters": [{"id": "c1", "title": "One",
                                       "purpose": "p",
                                       "deliverable": "d"}]}))
        self.assertEqual(result["status"], "OK", result)
        result = run("book", "chapter", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "c1", "title": "One", "body": "# Hello\nText.",
                         "provenance": "ai_generated", "rights_basis": "own",
                         "change_summary": "first draft"}))
        self.assertEqual(result["status"], "OK", result)


class ResearchGateTests(WorkspaceCase):
    def test_choose_blocked_without_options(self):
        result = run("research", "choose", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "set_id": "niches", "option_id": "o0",
                         "decision_basis": "x"}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_options_rejected_with_fewer_than_five(self):
        self.seed_sources()
        result = run("research", "options", "--workspace", self.dir,
                     "--input-json", json.dumps({"set_id": "n", "options": [
                         {"id": "o0", "title": "t", "reader": "r",
                          "gap": "g", "contrary_evidence": "c",
                          "effort_and_cost": "e", "next_test": "n",
                          "evidence_ids": ["s0", "s1"]}]}))
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("exactly 5", json.dumps(result))

    def test_options_rejected_without_evidence(self):
        options = [{
            "id": f"o{i}", "title": "t", "reader": "r", "gap": "g",
            "contrary_evidence": "c", "effort_and_cost": "e",
            "next_test": "n", "evidence_ids": []} for i in range(5)]
        result = run("research", "options", "--workspace", self.dir,
                     "--input-json", json.dumps({"set_id": "n",
                                                 "options": options}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_source_rejects_future_observation(self):
        result = run("research", "source", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "f", "url": "https://example.com",
                         "title": "t", "excerpt": "e", "kind": "listing",
                         "observed_at": "2999-01-01T00:00:00+00:00"}))
        self.assertEqual(result["status"], "ERROR")

    def test_source_rejects_non_https(self):
        result = run("research", "source", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "h", "url": "http://example.com",
                         "title": "t", "excerpt": "e", "kind": "listing",
                         "observed_at": observed()}))
        self.assertEqual(result["status"], "ERROR")


class VoiceAndDraftTests(WorkspaceCase):
    def test_plan_blocked_before_sample_acceptance(self):
        self.seed_sources()
        self.seed_options()
        run("research", "choose", "--workspace", self.dir, "--input-json",
            json.dumps({"set_id": "niches", "option_id": "o0",
                        "decision_basis": "x"}))
        result = run("book", "plan", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "title": "T", "author": "A", "language": "en",
                         "route": "nonfiction", "promise": "p",
                         "reader": "r", "voice": "v", "chapters": [
                             {"id": "c1", "title": "t", "purpose": "p",
                              "deliverable": "d"}]}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_human_authored_requires_attester(self):
        self.seed_sources()
        self.seed_options()
        run("research", "choose", "--workspace", self.dir, "--input-json",
            json.dumps({"set_id": "niches", "option_id": "o0",
                        "decision_basis": "x"}))
        result = run("book", "sample", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "body": "mine", "provenance": "human_authored"}))
        self.assertEqual(result["status"], "ERROR")

    def test_chapter_outside_plan_rejected(self):
        self.seed_plan_and_chapter()
        result = run("book", "chapter", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "nope", "title": "x", "body": "y",
                         "provenance": "ai_generated", "rights_basis": "own",
                         "change_summary": "sneaky"}))
        self.assertEqual(result["status"], "ERROR")

    def test_revision_conflict_detected(self):
        self.seed_plan_and_chapter()
        result = run("book", "chapter", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "c1", "title": "One", "body": "v2",
                         "provenance": "ai_generated", "rights_basis": "own",
                         "change_summary": "edit", "expected_revision": 0}))
        self.assertEqual(result["status"], "CONFLICT")


class ReviewAndExportTests(WorkspaceCase):
    def test_export_blocked_without_reviews(self):
        self.seed_plan_and_chapter()
        result = run("export", "--workspace", self.dir, "--input-json",
                     json.dumps({"id": "e1", "format": "epub"}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_model_cannot_be_independent(self):
        self.seed_plan_and_chapter()
        result = run("book", "review", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r1", "target_kind": "chapter",
                         "target_id": "c1", "role": "editorial",
                         "result": "pass", "reviewer": "gpt",
                         "reviewer_type": "model", "independent": True}))
        self.assertEqual(result["status"], "ERROR")

    def test_pass_blocked_by_open_change_request(self):
        self.seed_plan_and_chapter()
        result = run("book", "review", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r1", "target_kind": "chapter",
                         "target_id": "c1", "role": "author",
                         "result": "changes_requested", "reviewer": "me",
                         "reviewer_type": "human"}))
        self.assertEqual(result["status"], "OK", result)
        result = run("book", "review", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r2", "target_kind": "chapter",
                         "target_id": "c1", "role": "author",
                         "result": "pass", "reviewer": "me",
                         "reviewer_type": "human"}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_full_export_flow_and_staleness(self):
        self.seed_plan_and_chapter()
        result = run("book", "review", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r1", "target_kind": "chapter",
                         "target_id": "c1", "role": "author",
                         "result": "pass", "reviewer": "me",
                         "reviewer_type": "human"}))
        self.assertEqual(result["status"], "OK", result)
        result = run("export", "--workspace", self.dir, "--input-json",
                     json.dumps({"id": "e1", "format": "epub"}))
        self.assertEqual(result["status"], "OK", result)
        path = Path(result["path"])
        self.assertTrue(path.is_file())
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            self.assertIn("mimetype", names)
            self.assertIn("OEBPS/content.opf", names)
            self.assertIn("OEBPS/nav.xhtml", names)
            info = zf.getinfo("mimetype")
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
        # editing the chapter must mark the review and edition stale
        result = run("book", "chapter", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "c1", "title": "One", "body": "changed",
                         "provenance": "ai_generated", "rights_basis": "own",
                         "change_summary": "edit"}))
        self.assertEqual(result["status"], "OK", result)
        status = run("status", "--workspace", self.dir)
        self.assertIn("r1", status["stale_reviews"])
        self.assertIn("e1", status["stale_editions"])
        # and the stale review no longer unlocks export
        result = run("export", "--workspace", self.dir, "--input-json",
                     json.dumps({"id": "e2", "format": "epub"}))
        self.assertEqual(result["status"], "BLOCKED")

    def test_publish_prepare_gated_on_current_edition(self):
        self.test_full_export_flow_and_staleness()  # leaves stale edition
        result = run("publish", "prepare", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "p1", "channel": "kdp_ebook",
                         "edition_id": "e1", "territories": "all",
                         "rights_declaration": "own",
                         "isbn_decision": "none for ebook",
                         "ai_disclosure": "ai-assisted",
                         "price": "4.99", "currency": "USD"}))
        self.assertEqual(result["status"], "BLOCKED")


class FinanceTests(WorkspaceCase):
    def _report_csv(self, rows):
        path = Path(self.dir) / "report.csv"
        path.write_text("date,amount\n" +
                        "\n".join(f"{d},{a}" for d, a in rows),
                        encoding="utf-8")
        return str(path)

    def test_import_requires_authorization(self):
        path = self._report_csv([("2026-01-01", "10.00")])
        result = run("goal", "report-import", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r1", "kind": "royalties", "file": path,
                         "currency": "USD", "period_start": "2026-01-01",
                         "period_end": "2026-01-31",
                         "column_map": {"date": "date", "amount": "amount"}}))
        self.assertEqual(result["status"], "ERROR")

    def test_import_progress_and_missing_kinds(self):
        path = self._report_csv([("2026-01-01", "10.00"),
                                 ("2026-01-02", "5.50")])
        result = run("goal", "report-import", "--workspace", self.dir,
                     "--input-json", json.dumps({
                         "id": "r1", "kind": "royalties", "file": path,
                         "currency": "USD", "period_start": "2026-01-01",
                         "period_end": "2026-01-31", "authorized": True,
                         "column_map": {"date": "date", "amount": "amount"},
                         "source_total": "15.50"}))
        self.assertEqual(result["status"], "OK", result)
        self.assertEqual(result["total"], "15.50")
        result = run("goal", "set", "--workspace", self.dir, "--input-json",
                     json.dumps({"metric": "pre_tax_profit", "amount": "100",
                                 "currency": "USD", "period": "monthly"}))
        self.assertEqual(result["status"], "OK", result)
        progress = run("goal", "progress", "--workspace", self.dir)
        self.assertEqual(progress["totals"]["USD"]["royalties"], "15.50")
        self.assertEqual(progress["totals"]["USD"]["goal_progress_pct"],
                         "15.5")
        self.assertIn("ads", progress["missing_report_kinds"])

    def test_duplicate_import_rejected(self):
        path = self._report_csv([("2026-01-01", "10.00")])
        payload = {"id": "r1", "kind": "royalties", "file": path,
                   "currency": "USD", "period_start": "2026-01-01",
                   "period_end": "2026-01-31", "authorized": True,
                   "column_map": {"date": "date", "amount": "amount"}}
        self.assertEqual(run("goal", "report-import", "--workspace", self.dir,
                             "--input-json", json.dumps(payload))["status"],
                         "OK")
        payload["id"] = "r2"
        result = run("goal", "report-import", "--workspace", self.dir,
                     "--input-json", json.dumps(payload))
        self.assertEqual(result["status"], "ERROR")


class GuideTests(unittest.TestCase):
    def setUp(self):
        os.environ["INKFLOW_MEMORY_DIR"] = tempfile.mkdtemp(
            prefix="inkflow-mem2-")

    def test_confirm_blocked_until_intake_complete(self):
        result = run("guide", "create", "--input-json",
                     json.dumps({"label": "Author"}))
        self.assertEqual(result["status"], "OK", result)
        pid = result["profile_id"]
        result = run("guide", "confirm", "--input-json",
                     json.dumps({"profile_id": pid}))
        self.assertEqual(result["status"], "BLOCKED")
        result = run("guide", "answer", "--input-json", json.dumps({
            "profile_id": pid,
            "answers": {"password": "secret"}}))
        self.assertEqual(result["status"], "ERROR")


if __name__ == "__main__":
    unittest.main(verbosity=2)
