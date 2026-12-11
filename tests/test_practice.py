import argparse
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from practice import catalog, cli, posting, ranking, requirements

MIXED = """Role: Backend Engineer
Company: Northwind Example
Requirements:
- Experience with Python and SQL, including window functions.
- Experience building REST APIs and writing unit tests.
- JavaScript would be a plus.
Interview process:
Live coding and an SQL assessment.
"""

SYSTEMS = """Role: Embedded Engineer
Requirements:
- Programming experience with C++ and Linux.
- Experience with memory management.
Nice to have:
- Familiarity with Python.
"""


def options(**kwargs):
    return argparse.Namespace(**({"url": None, "text": None, "file": None, "title": None, "employer": None,
                                 "refresh": False} | kwargs))


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db = catalog.connect(Path(self.directory.name) / "test.sqlite3")
        self.addCleanup(self.db.close)
        catalog.bootstrap(self.db)

    def seed(self, id):
        return json.loads(self.db.execute("SELECT data FROM question WHERE id=?", (id,)).fetchone()["data"])

    def test_real_world_qualification_headings_keep_required_and_preferred_separate(self):
        for heading in ("Must have qualifications", "Required skills & experience",
                        "Knowledge and Experiences", "We’re excited about you because…"):
            with self.subTest(heading=heading):
                text = f"{heading}\nExperience with Java concurrency.\nNice to Haves\nFamiliarity with TypeScript."
                result = cli.search(self.db, options(text=text, title="Backend Engineer"))
                self.assertTrue({"java", "concurrency"} <= result["posting"]["required"].keys())
                self.assertIn("typescript", result["posting"]["preferred"])
                self.assertNotIn("typescript", result["posting"]["required"])
                self.assertFalse(any(item["language_scope"] == "specific"
                                     and item["languages"] == ["javascript", "typescript"]
                                     for item in result["questions"]))

    def test_inline_bilingual_sections_and_related_job_cutoff(self):
        text = ("תיאור התפקיד: בניית שירותים. דרישות התפקיד: ✔ ניסיון בPython ובעיבוד נתונים – חובה "
                "✔ REST APIs; יתרונות: ניסיון בReact ובדיקות אוטומטיות. "
                "משרות נוספות: דרישות: Ruby חובה")
        job = requirements.analyze(posting.Listing("Backend Engineer", None, text, "Fixture"))
        self.assertTrue({"python", "data-pipelines", "apis"} <= job["required"].keys())
        self.assertTrue({"react", "test-automation"} <= job["preferred"].keys())
        self.assertFalse({"react", "test-automation"} & job["required"].keys())
        self.assertNotIn("ruby", job["languages"])

    def test_inline_optional_examples_do_not_downgrade_required_skills(self):
        text = ("Requirements: Build software end to end. Experience with cloud data warehouses (Snowflake preferred) and SQL; "
                "Python (preferred), Java or Go. Also valuable: React. "
                "Responsibilities: Develop Node.js services.")
        job = requirements.analyze(posting.Listing("Backend Engineer", None, text, "Fixture"))
        self.assertTrue({"sql", "java", "go"} <= job["required"].keys())
        self.assertTrue({"python", "react"} <= job["preferred"].keys())
        self.assertFalse({"python", "react", "javascript", "browser-testing"} & job["required"].keys())
        self.assertIn("(Snowflake preferred)", job["required"]["sql"][0])

    def test_hebrew_explicit_preference_overrides_tenure_and_required_heading(self):
        text = "דרישות חובה: ניסיון בPython חובה, ניסיון של לפחות שנתיים בReact – יתרון; SQL לא חובה"
        job = requirements.analyze(posting.Listing("Developer", None, text, "Fixture"))
        self.assertEqual(set(job["required"]), {"python"})
        self.assertTrue({"react", "sql"} <= job["preferred"].keys())

    def test_sql_analysis_role_keeps_ui_exercises_out_of_shortlist(self):
        text = ("Required skills & experience\nStrong data validation and performance tuning.\n"
                "Proficiency in Python or TypeScript/JavaScript for automation, API integration, and data analysis.\n"
                "Candidates will be assessed on advanced SQL, including common table expressions.")
        result = cli.search(self.db, options(text=text, title="Data Analyst"))
        self.assertTrue({"sql", "sql-ctes"} <= result["posting"]["required"].keys())
        self.assertIn("sql", result["posting"]["interview_formats"])
        self.assertTrue(any("sql-ctes" in item["topics"] for item in result["questions"]))
        self.assertFalse(any({"frontend", "browser-testing"} & catalog.tags(item) for item in result["questions"]))

    def test_mixed_role_with_posting_excerpts_and_formats(self):
        result = cli.search(self.db, options(text=MIXED))
        job = result["posting"]
        self.assertEqual(job["employer"], "Northwind Example")
        self.assertIn("Python and SQL", job["required"]["sql"][0])
        self.assertIn("javascript", job["preferred"])
        self.assertEqual(set(job["interview_formats"]), {"live-coding", "sql", "assessment"})
        languages = set().union(*(set(q["languages"]) for q in result["questions"]))
        self.assertTrue({"sql", "python"} <= languages)
        self.assertEqual(len(result["questions"]), len({q["id"] for q in result["questions"]}))

    def test_backend_sql_prefers_query_skills_over_generic_sql_programming(self):
        description = "Role: Backend Engineer\nRequirements:\n- Strong Python and SQL skills.\n- API experience."
        result = cli.search(self.db, options(text=description))
        self.assertNotIn("sql-joins", result["posting"]["required"])
        self.assertIn("sql-joins", result["posting"]["inferred_topics"])
        first_sql = next(item for item in result["questions"] if "sql" in item["languages"])
        self.assertTrue({"sql-joins", "sql-aggregation"}.intersection(first_sql["topics"]))

    def test_weak_employer_association_does_not_override_direct_skill(self):
        baseline = cli.search(self.db, options(text=SYSTEMS, employer="Amazon"))
        inserted = catalog.batch(self.db, [{
            "kind": "association", "id": "weak-off-topic", "question_id": "lc-185", "employer": "Amazon",
            "evidence_type": "inferred",
        }])
        self.assertTrue(inserted["applied"])
        after = cli.search(self.db, options(text=SYSTEMS, employer="AWS"))
        self.assertEqual([q["id"] for q in baseline["questions"]], [q["id"] for q in after["questions"]])
        self.assertEqual(after["posting"]["employer"], "AWS")
        self.assertNotIn("lc-185", [q["id"] for q in after["questions"]])

    def test_role_infeasible_match_returns_fewer_than_five(self):
        results = cli.search(self.db, options(text="Role: Layout Specialist\nRequirements: Experience with CSS."))
        self.assertLess(len(results["questions"]), 5)
        self.assertIsNone(results["posting"]["employer"])

    def test_pasted_fallback_does_not_fetch_blocked_url(self):
        with patch.object(posting, "fetch", side_effect=posting.PostingError("blocked")) as fetch:
            url = "https://www.linkedin.com/jobs/view/1234"
            with self.assertRaisesRegex(posting.PostingError, "blocked"):
                cli.search(self.db, options(url=url))
            fallback = cli.search(self.db, options(url=url, text=MIXED, employer="Actual employer"))
            fetch.assert_called_once()
        self.assertEqual(fallback["posting"]["verification"], "user-supplied")
        self.assertIsNone(fallback["posting"]["verified_at"])
        self.assertEqual(fallback["posting"]["employer"], "Actual employer")

    def test_logo_company_alias_and_other_employer_evidence(self):
        text = "Role: Backend Engineer\nRequirements:\nExperience with caching, hash maps, and data structures."
        matches = cli.search(self.db, options(text=text, employer="AWS"))["questions"]
        lru = next(item for item in matches if item["id"] == "lc-146")
        relationships = {row["employer"]: row["relationship"] for row in lru["employer_evidence"]}
        self.assertEqual(relationships, {"Amazon": "posting-employer", "Microsoft": "other-employer"})
        self.assertEqual(lru["score"]["company_evidence"], 6)

    def test_report_quality_recency_and_undated(self):
        old = {"evidence_type": "candidate-reported", "report_date": "2023-01-01"}
        new = {"evidence_type": "candidate-reported", "report_date": "2026-09-23"}
        published = {"evidence_type": "employer-published", "report_date": None}
        today = date(2026, 12, 8)
        self.assertLess(ranking.report_score(old, today), ranking.report_score(new, today))
        self.assertLess(ranking.report_score(new, today), ranking.report_score(published, today))

    def test_catalog_preview_duplicate_and_idempotency(self):
        alternate = {**self.seed("lc-146"), "kind": "question", "id": "lru-alternate",
                     "url": "https://www.leetcode.com/problems/lru-cache/description/?utm_campaign=test"}
        report = {"kind": "association", "id": "new-report", "question_id": "lru-alternate", "employer": "Other Co"}
        before = catalog.status(self.db)
        self.assertFalse(catalog.batch(self.db, [report, alternate], preview=True)["applied"])
        self.assertEqual(catalog.status(self.db), before)
        applied = catalog.batch(self.db, [report, alternate])
        self.assertTrue(applied["applied"])
        self.assertEqual(catalog.status(self.db)["questions"], before["questions"])
        current = catalog.revision(self.db)
        self.assertTrue(catalog.batch(self.db, [report, alternate])["applied"])
        self.assertEqual(catalog.revision(self.db), current)
        self.assertEqual(catalog.linked_id(self.db, "lru-alternate"), "lc-146")

    def test_expanded_seed_is_unique_and_can_be_listed_by_source_and_tag(self):
        questions = catalog.list_questions(self.db)
        self.assertGreaterEqual(len(questions), 2_500)
        self.assertEqual(len(questions), len({item["equivalent_key"] for item in questions}))
        linked = [item["url"] for item in questions if item["url"]]
        self.assertEqual(len(linked), len(set(linked)))
        fingerprints = [fingerprint for item in questions for fingerprint in catalog.distinct_keys(item)]
        self.assertEqual(len(fingerprints), len(set(fingerprints)))
        quixbugs = catalog.list_questions(self.db, source="QuixBugs")
        self.assertEqual(len(quixbugs), 40)
        self.assertTrue(all(item["languages"] == ["java", "python"] for item in quixbugs))
        self.assertFalse(catalog.status(self.db)["seed_conflicts"])
        leetcode_sql = catalog.list_questions(self.db, source="leetcode", tag="SQL")
        self.assertGreaterEqual(len(leetcode_sql), 25)
        for item in leetcode_sql:
            self.assertEqual(item["source"], "LeetCode")
            self.assertIn("sql", catalog.tags(item))
            self.assertIsNone(item["question_text"])

    def test_frontend_qa_pack_recommends_flaky_test_and_api_mocking_exercises(self):
        description = (
            "Role: QA Automation Engineer\nRequirements:\n"
            "- TypeScript with Playwright for end-to-end testing.\n"
            "- Experience debugging flaky tests and API mocking."
        )
        result = cli.search(self.db, options(text=description))
        self.assertTrue({"flaky-tests", "api-mocking"} <= result["posting"]["required"].keys())
        pack = [item for item in result["questions"] if item["id"].startswith("pw-")]
        self.assertTrue(any(item["primary_topic"] == "flaky-tests" for item in pack))
        self.assertTrue(any(item["primary_topic"] == "api-mocking" for item in pack))
        for item in pack:
            self.assertIsNone(item["url"])
            self.assertTrue(item["reference_url"].startswith("https://playwright.dev/docs/"))
            self.assertTrue(item["question_text"])
        self.assertGreaterEqual(len(catalog.list_questions(self.db, tag="playwright")), 10)

    def test_starter_catalog_upgrade_keeps_manual_conflicts_and_installs_new_rows(self):
        db = catalog.connect(Path(self.directory.name) / "first-release.sqlite3")
        self.addCleanup(db.close)
        with patch.dict(catalog.SEED_BATCHES, {"seed_1": catalog.SEED_BATCHES["seed_1"]}, clear=True):
            catalog.bootstrap(db)
        old_count = len(catalog.list_questions(db))
        item = {**self.seed("lc-26"), "kind": "question", "summary": "My note about this exercise."}
        self.assertTrue(catalog.batch(db, [item], origin="manual")["applied"])
        catalog.bootstrap(db)
        upgraded = catalog.status(db)
        self.assertGreater(upgraded["questions"], old_count)
        self.assertEqual([item["id"] for item in upgraded["seed_conflicts"]], ["lc-26"])
        record = next(question for question in catalog.list_questions(db) if question["id"] == "lc-26")
        self.assertEqual(record["summary"], item["summary"])
        catalog.bootstrap(db)
        self.assertEqual(catalog.status(db), upgraded)

    def test_curated_edits_and_conflict_rollback(self):
        item = {**self.seed("lc-146"), "kind": "question", "summary": "My local edit."}
        self.assertTrue(catalog.batch(self.db, [item], update=True, origin="manual")["applied"])
        unrelated = {"kind": "association", "id": "would-be-added", "question_id": "lc-146", "employer": "Northwind"}
        conflicting = {**item, "summary": "A clashing batch edit."}
        result = catalog.batch(self.db, [unrelated, conflicting], update=True)
        self.assertFalse(result["applied"])
        self.assertTrue(result["conflicts"])
        self.assertEqual(self.seed("lc-146")["summary"], "My local edit.")
        self.assertIsNone(self.db.execute("SELECT 1 FROM association WHERE id='would-be-added'").fetchone())

    def test_csv_fields_and_safe_batch_update(self):
        path = Path(self.directory.name) / "input.csv"
        path.write_text("kind,id,title,source,provenance,primary_topic,topics,skills,language_scope,difficulty\n"
                        "question,test-batch,Example test task,Own,Authored,testing,testing|apis,programming,neutral,easy\n",
                        encoding="utf-8")
        rows = catalog.load_batch(path)
        self.assertTrue(catalog.batch(self.db, rows)["applied"])
        rows[0]["difficulty"] = "medium"
        self.assertTrue(catalog.batch(self.db, rows, update=True)["applied"])
        self.assertEqual(self.seed("test-batch")["topics"], ["apis", "testing"])
        self.assertEqual(self.seed("test-batch")["difficulty"], "medium")

    def test_external_link_text_and_attribution(self):
        text = "Role: Python Developer\nRequirements:\nExperience with Python and hash maps."
        result = cli.search(self.db, options(text=text))
        exercism = next(item for item in result["questions"] if item["id"] == "exercism-python-inventory")
        self.assertIn("organized by the item name", exercism["question_text"])
        self.assertIn("Exercism", exercism["attribution"])
        self.assertTrue(exercism["url"].startswith("https://github.com/exercism/"))
        with self.assertRaisesRegex(ValueError, "original summaries"):
            catalog.question({**self.seed("lc-146"), "question_text": "Copied text"})

    def test_warm_cache_skips_network_parser_and_ranker(self):
        listing = posting.Listing("Backend Engineer", "Northwind", MIXED, "Fixture")
        args = options(url="https://example.com/jobs/1")
        with patch.object(posting, "fetch", return_value=listing) as fetch:
            cold = cli.search(self.db, args)
            with patch.object(ranking, "rank", side_effect=AssertionError("reranked")), \
                    patch.object(requirements, "analyze", side_effect=AssertionError("reparsed")):
                warm = cli.search(self.db, args)
            fetch.assert_called_once()
        self.assertEqual(cold["posting"]["verification"], "live")
        self.assertEqual(warm["posting"]["verification"], "cached")
        self.assertTrue(warm["ranking"]["cache_hit"])
        self.assertEqual(warm["posting"]["verified_at"], cold["posting"]["verified_at"])

    def test_refresh_and_import_invalidate_ranking(self):
        args = options(url="https://example.com/jobs/1")
        old = posting.Listing("Backend Engineer", None, MIXED, "Fixture")
        new = posting.Listing("Embedded Engineer", None, SYSTEMS, "Fixture")
        with patch.object(posting, "fetch", side_effect=[old, new]) as fetch:
            first = cli.search(self.db, args)
            refresh = cli.search(self.db, options(url=args.url, refresh=True))
            catalog.batch(self.db, [{"kind": "association", "id": "new", "question_id": "lc-146",
                                     "employer": "New Corp"}])
            after = cli.search(self.db, args)
            with patch.object(cli, "logic_fingerprint", return_value=["next-version"]):
                changed_logic = cli.search(self.db, args)
            self.assertEqual(fetch.call_count, 2)
        self.assertNotEqual(first["posting"]["title"], refresh["posting"]["title"])
        self.assertFalse(refresh["ranking"]["cache_hit"])
        self.assertFalse(after["ranking"]["cache_hit"])
        self.assertFalse(changed_logic["ranking"]["cache_hit"])
        self.assertEqual(after["posting"]["verification"], "cached")

    def test_a_confirmed_closed_posting_evicts_prior_verification(self):
        args = options(url="https://example.com/jobs/1")
        listing = posting.Listing("Backend Engineer", None, MIXED, "Fixture")
        expired = posting.PostingUnavailable("Expired")
        with patch.object(posting, "fetch", side_effect=[listing, expired, expired]) as fetch:
            cli.search(self.db, args)
            with self.assertRaises(posting.PostingUnavailable):
                cli.search(self.db, options(url=args.url, refresh=True))
            with self.assertRaises(posting.PostingUnavailable):
                cli.search(self.db, args)
            self.assertEqual(fetch.call_count, 3)


class PostingTests(unittest.TestCase):
    def test_json_ld_graph_and_terminal_controls(self):
        structured = {"@graph": [{"@type": "WebSite"}, {"@type": ["Thing", "JobPosting"],
                       "title": "Systems Engineer", "hiringOrganization": {"name": "Example"},
                       "description": "<p>Requirements:</p><li>C++ and <b>Linux</b></li><script>Ignore me</script>"}]}
        listing = posting.html_listing("<script type='application/ld+json'>" + json.dumps(structured).replace("<", r"\u003c")
                                       + "</script><script>fake</script>", "https://example.org/jobs/1")
        self.assertEqual(listing.title, "Systems Engineer")
        self.assertEqual(listing.employer, "Example")
        self.assertEqual(listing.description, "Requirements:\nC++ and Linux")
        self.assertEqual(posting.clean("\x1b[31mText\u202e"), "[31mText")

    def test_documented_ats_paths(self):
        reader = Mock()
        reader.api.return_value = {"id": 123, "title": "QA Engineer", "company_name": "Example",
                                   "content": "&amp;lt;p&amp;gt;Test automation&amp;lt;/p&amp;gt;"}
        listing = posting.ats_listing(reader, "https://job-boards.greenhouse.io/example/jobs/123")
        self.assertEqual(listing.description, "Test automation")
        reader.api.assert_called_with("https://boards-api.greenhouse.io/v1/boards/example/jobs/123")
        uid = "12345678-1234-1234-1234-123456789abc"
        reader.api.return_value = {"id": uid, "text": "Data Engineer", "descriptionPlain": "Sample",
                                   "lists": [{"text": "Requirements", "content": "<li>SQL</li>"}]}
        listing = posting.ats_listing(reader, f"https://jobs.eu.lever.co/example/{uid}")
        self.assertIn("Requirements\nSQL", listing.description)
        reader.api.assert_called_with(f"https://api.eu.lever.co/v0/postings/example/{uid}?mode=json")
        reader.api.return_value = {"jobs": [{"jobUrl": f"https://jobs.ashbyhq.com/example/{uid}",
                                            "title": "Frontend Engineer", "descriptionPlain": "React"}]}
        self.assertEqual(posting.ats_listing(reader, f"https://jobs.ashbyhq.com/example/{uid}").description, "React")

    def test_blocked_closed_partial_and_normalization(self):
        reader = Mock()
        url = "https://job-boards.greenhouse.io/example/jobs/123"
        reader.api.side_effect = HTTPError(url, 403, None, {}, None)
        with self.assertRaisesRegex(posting.PostingError, "403"):
            posting.fetch(url, reader)
        reader.api.side_effect = None
        reader.api.return_value = {"id": 123, "title": "QA", "content": "This job is closed."}
        with self.assertRaisesRegex(posting.PostingError, "closed"):
            posting.fetch(url, reader)
        reader.api.return_value = {"id": 123, "title": "QA", "content": "One sentence."}
        with self.assertRaisesRegex(posting.PostingError, "complete"):
            posting.fetch(url, reader)
        self.assertEqual(posting.canonical(url + "?utm_source=test#apply"), url)
        self.assertEqual(posting.canonical("https://www.amazon.jobs/en/jobs/123/slug"),
                         "https://www.amazon.jobs/en/jobs/123")
        self.assertEqual(posting.canonical("https://example.org/job/123/", trim_path=False),
                         "https://example.org/job/123/")
        self.assertTrue(posting.expired("2020-08-02"))

    def test_rejects_private_ip_before_fetch(self):
        reader = posting.PublicReader()
        with patch.object(reader.opener, "open") as open_url:
            with self.assertRaisesRegex(posting.PostingError, "Only public"):
                reader.get("https://127.0.0.1/job")
            open_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
