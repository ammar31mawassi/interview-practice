"""Offline end-to-end ranking benchmark. Run python -m benchmarks.ranking."""

import argparse
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from practice import catalog, posting, ranking, requirements

AS_OF = date(2026, 12, 11)
FIXTURES = Path(__file__).with_name("postings.json")
DUPLICATE_FAMILIES = (
    {"lc-26", "lc-80"},       # In-place deduplication of a sorted array.
    {"lc-33", "lc-153"},      # Binary search around a rotation boundary.
    {"lc-125", "lc-234"},     # Palindrome checking. Different data structures can justify both.
    {"lc-184", "lc-185"},     # Salary rank by department, closely related SQL patterns.
    {"lc-207", "lc-210"},     # Feasibility and ordering on the same prerequisite graph.
    {"lc-175", "lc-577"},     # Keep unmatched rows with an outer join.
    {"lc-191", "lc-338"},     # Single-value and batched bit counts.
)
BROAD = {"programming", "algorithms", "data-structures", "testing", "frontend", "backend", "sql", "browser-testing", "test-automation"}


def primary_tags(item):
    return set(item["topics"]) - BROAD


def duplicate_pairs(items):
    flags = []
    for first, second in combinations(items, 2):
        a, b = primary_tags(first), primary_tags(second)
        ids = {first["id"], second["id"]}
        if any(ids <= family for family in DUPLICATE_FAMILIES):
            reason = "same task family"
        elif (first["primary_topic"] == second["primary_topic"] and len(a & b) >= 2
              and len(a & b) / len(a | b) >= 0.8):
            reason = "same primary skill and overlapping specific topics"
        else:
            continue
        flags.append({"ids": sorted(ids), "reason": reason})
    return flags


def evaluate(db, case):
    lines = ["Requirements:", *case["requirements"]]
    if preferred := case.get("preferred"):
        lines.extend(["Preferred qualifications:", *preferred])
    if interview := case.get("interview"):
        lines.extend(["Interview process:", *interview])
    parsed = requirements.analyze(posting.Listing(case["title"], case.get("employer"), "\n".join(lines), "Benchmark"))
    items = ranking.rank(db, parsed, AS_OF)
    return score(case, parsed, items)


def score(case, parsed, items):
    gold = {skill: {skill} for skill in case["skills"]}
    gold.update({name: set(options) for name, options in case.get("skill_alternatives", {}).items()})
    parsed_required = {name: options & parsed["required"].keys() for name, options in gold.items()}
    practiced = set().union(*(catalog.tags(item) for item in items))
    practiced.update(item["practice_language"] for item in items if item.get("practice_language"))
    covered = {name for name, tags in parsed_required.items() if tags & practiced}
    duplicates = duplicate_pairs(items)
    formats = set().union(*(set(item["matching_interview_formats"]) for item in items))
    first_tags = catalog.tags(items[0]) if items else set()
    return {
        "id": case["id"], "required": len(gold), "covered": len(covered),
        "missing_from_parser": sorted(name for name, tags in parsed_required.items() if not tags),
        "missing_from_top_five": sorted(name for name, tags in parsed_required.items() if tags and name not in covered),
        "missing_formats": sorted(set(case.get("formats", [])) - formats),
        "missing_first_result_skills": sorted(set(case.get("first_result_skills", [])) - first_tags),
        "excess_results": max(0, len(items) - case.get("max_results", 5)),
        "weak_evidence_pick": any(item["id"] == case.get("weak_report_for") for item in items),
        "near_duplicates": duplicates, "questions": [item["id"] for item in items],
    }


@contextmanager
def benchmark_catalog(path=None):
    with TemporaryDirectory() as directory, closing(catalog.connect(Path(directory) / "benchmark.sqlite3")) as db:
        if path is not None:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
                source.backup(db)
        catalog.bootstrap(db)
        yield db


def run(catalog_path=None):
    cases = json.loads(FIXTURES.read_text(encoding="utf-8-sig"))
    with benchmark_catalog(catalog_path) as db:
        reports = [{"kind": "association", "id": case["id"], "question_id": case["weak_report_for"],
                    "employer": case["employer"], "evidence_type": "inferred"}
                   for case in cases if "weak_report_for" in case]
        result = catalog.batch(db, reports)
        if not result["applied"]:
            raise ValueError(result["conflicts"])
        results = [evaluate(db, case) for case in cases]

    return summarize(results)


def summarize(results):
    covered = sum(item["covered"] for item in results)
    required = sum(item["required"] for item in results)
    return {"postings": len(results), "covered": covered, "required": required,
            "coverage": covered / required if required else None,
            "near_duplicate_pairs": sum(len(item["near_duplicates"]) for item in results), "cases": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true", help="Fail on a regression against the checked-in thresholds")
    parser.add_argument("--catalog", type=Path, help="Replay on a copy of an existing catalog database")
    args = parser.parse_args()
    report = run(args.catalog)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for case in report["cases"]:
            print(f"{case['id']}  {case['covered']}/{case['required']}  {', '.join(case['questions']) or 'no results'}")
            for field in ("missing_from_parser", "missing_from_top_five", "missing_formats", "near_duplicates",
                          "missing_first_result_skills", "excess_results", "weak_evidence_pick"):
                if case[field]:
                    print(f"  {field}: {case[field]}")
        print(f"Overall: {report['covered']}/{report['required']} ({report['coverage']:.1%}); "
              f"{report['near_duplicate_pairs']} flagged pairs")
    return int(args.check and not check(report))


def check(report):
    thresholds = json.loads(FIXTURES.with_name("thresholds.json").read_text(encoding="utf-8"))
    return (report["near_duplicate_pairs"] <= thresholds["max_near_duplicate_pairs"]
            and all(case["covered"] >= thresholds["minimum_covered"][case["id"]]
                    and not case["missing_formats"] and not case["excess_results"] and not case["weak_evidence_pick"]
                    and not case["missing_first_result_skills"]
                    for case in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
