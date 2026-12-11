import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from practice import catalog, codeforces, posting, ranking, requirements


def problem(contest, index, name, *, rating=None, tags=()):
    return {"contestId": contest, "index": index, "name": name, "rating": rating,
            "tags": list(tags), "type": "PROGRAMMING"}


class CodeforcesTests(unittest.TestCase):
    def test_refresh_normalizes_topics_languages_and_versions(self):
        main = {"status": "OK", "result": {"problems": [
            problem(123, "A", "Two Sum", rating=1000),
            problem(124, "A1", "Unfamiliar Array (Easy Version)", rating=1000,
                    tags=["binary search", "dp", "geometry"]),
            problem(124, "A2", "Unfamiliar Array (Hard Version)", rating=2000, tags=["binary search", "dp"]),
        ]}}
        archive = {"status": "OK", "result": {"problems": [
            {"problemsetName": "acmsguru", "index": "553", "name": "Sultan's Pearls",
             "tags": ["*special"], "type": "PROGRAMMING"},
        ]}}
        rows, skipped = codeforces.problem_rows(main)
        extra = codeforces.problem_rows(archive, "acmsguru")
        with TemporaryDirectory() as directory, closing(catalog.connect(Path(directory) / "catalog.db")) as db:
            catalog.bootstrap(db)
            with patch.object(codeforces, "fetch", side_effect=[(rows, skipped), extra] * 2):
                first = codeforces.refresh(db)
                revision = catalog.revision(db)
                second = codeforces.refresh(db)
            self.assertEqual((first["received"], first["added"], first["duplicates"]), (4, 2, 2))
            self.assertEqual((second["added"], second["unchanged"], catalog.revision(db)), (0, 2, revision))
            match, = catalog.list_questions(db, source="Codeforces", tag="binary-search")
            self.assertEqual(match["language_scope"], "neutral")
            self.assertEqual(match["primary_topic"], "dynamic-programming")
            self.assertEqual(match["source_rating"], 1000)
            self.assertEqual(match["difficulty"], "easy")
            job = requirements.analyze(posting.Listing(
                "Algorithm Engineer", None, "Requirements: C++ and computational geometry.", "Pasted text", None,
            ))
            ranked = ranking.rank(db, job, date(2026, 12, 11))
            self.assertEqual(ranked[0]["id"], match["id"])
            self.assertEqual(ranked[0]["practice_language"], "c++")
            archive_item, = [item for item in catalog.list_questions(db, source="Codeforces")
                             if item["id"] == "cf-99999-553"]
            self.assertTrue(archive_item["url"].endswith("/acmsguru/problem/99999/553"))

    def test_failed_archive_request_leaves_catalog_unchanged(self):
        with TemporaryDirectory() as directory, closing(catalog.connect(Path(directory) / "catalog.db")) as db:
            rows = codeforces.problem_rows({"status": "OK", "result": {"problems": [
                problem(124, "A", "Unfamiliar Array"),
            ]}})
            with patch.object(codeforces, "fetch", side_effect=[rows, OSError("network error")]):
                with self.assertRaises(OSError):
                    codeforces.refresh(db)
            self.assertFalse(catalog.list_questions(db, source="Codeforces"))
