"""Measure search-q ranking quality on real postings, or replay local snapshots."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.ranking import score, summarize
from practice import catalog, posting, ranking, requirements

MANIFEST = Path(__file__).with_name("live-postings.json")


def fetch(case):
    try:
        return case["id"], asdict(posting.fetch(posting.canonical(case["url"])))
    except (OSError, ValueError) as error:
        return case["id"], {"error": str(error)}


def run(cases, snapshots, as_of):
    results = []
    unavailable = []
    with TemporaryDirectory() as directory, closing(catalog.connect(Path(directory) / "live.sqlite3")) as db:
        catalog.bootstrap(db)
        available_tags = {row[0] for row in db.execute("SELECT DISTINCT tag FROM question_tag")}
        for case in cases:
            snapshot = snapshots.get(case["id"], {})
            if not isinstance(snapshot, dict) or not snapshot.get("description"):
                reason = snapshot.get("error", "Missing snapshot") if isinstance(snapshot, dict) else str(snapshot)
                unavailable.append({"id": case["id"], "url": case["url"], "reason": reason})
                continue
            listing = posting.Listing(**snapshot)
            parsed = requirements.analyze(listing)
            items = ranking.rank(db, parsed, as_of)
            row = score(case, parsed, items)
            preferred = set(case.get("preferred_skills", []))
            row["required_extracted"] = row["required"] - len(row["missing_from_parser"])
            row["preferred_expected"] = len(preferred)
            row["preferred_extracted"] = len(preferred & (parsed["preferred"].keys() - parsed["required"].keys()))
            row["preferred_mislabeled_required"] = sorted(preferred & parsed["required"].keys())
            options = {skill: {skill} for skill in case["skills"]}
            options.update({name: set(tags) for name, tags in case.get("skill_alternatives", {}).items()})
            missed = row["missing_from_parser"] + row["missing_from_top_five"]
            row["catalog_gaps"] = sorted(skill for skill in missed if not options[skill] & available_tags)
            results.append(row | {"url": case["url"], "title": listing.title, "employer": listing.employer,
                                  "reader": listing.source})
    extraction = {field: sum(row[field] for row in results)
                  for field in ("required_extracted", "preferred_expected", "preferred_extracted")}
    extraction["preferred_mislabeled_required"] = sum(len(row["preferred_mislabeled_required"]) for row in results)
    return summarize(results) | {"extraction": extraction, "unavailable": unavailable}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--snapshot", type=Path, help="Replay a local snapshot file")
    mode.add_argument("--save-snapshot", type=Path, help="Fetch live and save listing text locally for replay")
    parser.add_argument("--as-of", type=datetime.fromisoformat, help="Date used for evidence age, YYYY-MM-DD")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="Use a different set of labeled postings")
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    if args.snapshot:
        snapshots = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            snapshots = dict(pool.map(fetch, cases))
        if args.save_snapshot:
            with args.save_snapshot.open("x", encoding="utf-8") as out:
                json.dump(snapshots, out, ensure_ascii=False)
    today = args.as_of.date() if args.as_of else datetime.now(timezone.utc).date()
    report = run(cases, snapshots, today)
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return int(report["postings"] < 12)


if __name__ == "__main__":
    raise SystemExit(main())
