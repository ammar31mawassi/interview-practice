"""PowerShell-facing command line and versioned local caches."""

import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import catalog, codeforces, posting, ranking, requirements

CACHE_TTL = timedelta(hours=12)
MAX_FILE = posting.MAX_DESCRIPTION * 4


def fingerprint(value):
    return hashlib.sha256(catalog.encode(value).encode("utf-8")).hexdigest()


def logic_fingerprint():
    return [hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            for module in (posting, requirements, ranking, catalog)]


def local_text(args):
    if args.file:
        with args.file.open("rb") as source:
            data = source.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValueError("The description file exceeds the size limit.")
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        return data.decode(encoding)
    return args.text if args.text != "-" else sys.stdin.read(posting.MAX_DESCRIPTION + 1)


def search(db, args):
    url = posting.canonical(args.url) if args.url else None
    verified = None
    if args.text is not None or args.file:
        raw = local_text(args).strip()
        if len(raw) > posting.MAX_DESCRIPTION:
            raise ValueError("The description text exceeds 65,536 characters.")
        if not raw:
            raise ValueError("The description is empty.")
        listing = posting.Listing(None, None, posting.clean(raw), "Local file" if args.file else "Pasted text", url)
        verification = "user-supplied"
    else:
        if not url:
            raise ValueError("Provide a job URL, --text, or --file.")
        saved = db.execute("SELECT * FROM posting_cache WHERE url=? AND version=?",
                           (url, posting.READER_VERSION)).fetchone()
        now = datetime.now(timezone.utc)
        previous = posting.Listing(**json.loads(saved["listing"])) if saved else None
        if (saved and not args.refresh and not posting.expired(previous.expires)
                and now - datetime.fromisoformat(saved["verified"]) < CACHE_TTL):
            listing = previous
            verified = saved["verified"]
            verification = "cached"
        else:
            try:
                listing = posting.fetch(url)
            except posting.PostingUnavailable:
                if saved:
                    db.execute("DELETE FROM posting_cache WHERE url=? AND verified=?", (url, saved["verified"]))
                raise
            facts = requirements.analyze(listing, args.employer, args.title)
            if not any(facts[field] for field in ("required", "preferred", "mentioned")) \
                    and not requirements.GATE.search(listing.description):
                raise posting.PostingError("The live page did not provide identifiable job requirements.")
            verified = catalog.utc_now()
            verification = "live"
            db.execute("""INSERT INTO posting_cache VALUES (?, ?, ?, ?)
                          ON CONFLICT(url) DO UPDATE SET version=excluded.version, verified=excluded.verified,
                          listing=excluded.listing WHERE excluded.verified >= posting_cache.verified""",
                       (url, posting.READER_VERSION, verified, catalog.encode(asdict(listing))))

    today = datetime.now(timezone.utc).date()
    with catalog.transaction(db):
        revision = catalog.revision(db)
        cache_key = fingerprint([
            asdict(listing), args.employer, args.title, revision, logic_fingerprint(), today.isoformat(),
        ])
        row = db.execute("SELECT * FROM ranking_cache WHERE cache_key=?", (cache_key,)).fetchone()
        if row:
            analyzed, results = json.loads(row["analyzed"]), json.loads(row["questions"])
        else:
            analyzed = requirements.analyze(listing, args.employer, args.title)
            results = ranking.rank(db, analyzed, today)
            db.execute("INSERT INTO ranking_cache VALUES (?, ?, ?)",
                       (cache_key, catalog.encode(analyzed), catalog.encode(results)))
    return {
        "posting": {**analyzed, "url": listing.url, "source": listing.source,
                    "verification": verification, "verified_at": verified},
        "ranking": {"cache_hit": row is not None, "catalog_revision": revision},
        "questions": results,
    }


def words(values):
    return ", ".join(values) or "none identified"


def language_label(item):
    if item["language_scope"] == "neutral":
        return "Language-flexible"
    if len(item["languages"]) > 1:
        return "Available in " + words(item["languages"])
    if item["languages"] or item["runtimes"]:
        return words(item["languages"] + item["runtimes"])
    return "Language unspecified"


def show_result(result):
    job = result["posting"]
    print(f"{job['title'] or 'Unknown role'} at {job['employer'] or 'Unknown employer'}")
    states = {"live": "Verified live", "cached": "Cached posting, last verified", "user-supplied": "User-supplied description"}
    print("  " + states[job["verification"]] + (f" {job['verified_at']}" if job["verified_at"] else "")
          + f" | {job['source']} | seniority {job['seniority']}")
    if job["url"]:
        print("  " + job["url"])
    if job["employer_overridden"]:
        print("  Employer supplied by the user.")
    print(f"  Languages · {words(job['languages'])}")
    for label, field in (("Required", "required"), ("Preferred", "preferred"),
                         ("Also mentioned", "mentioned"), ("Stated interview formats", "interview_formats")):
        print(f"  {label} · {words(job[field])}")
    print(f"  Inferred practice topics · {words(job['inferred_topics'])}")
    for tag, excerpts in list(job["required"].items())[:8]:
        print(f"  {tag} · “{excerpts[0]}”")
    if not result["questions"]:
        print("\nNo credible practice matches in the current catalog.")
    for number, item in enumerate(result["questions"], 1):
        print(f"\n{number}. {item['title']} · {item['difficulty'].capitalize()} · {item['source']}")
        print("   " + (item["url"] or "No public question link."))
        print("   " + language_label(item))
        if item.get("reference_url"):
            print("   Reference · " + item["reference_url"])
        if item.get("exercise_path"):
            print("   Local exercise guide · " + str(catalog.ROOT / item["exercise_path"]))
        print("   Tests " + words(sorted(set(item["topics"] + item["skills"]))))
        reasons = [f"{label} {words(item['matches'][field])}" for field, label in (
                   ("required", "required"), ("preferred", "preferred"), ("mentioned", "stated"),
                   ("inferred_topics", "inferred")) if item["matches"][field]]
        if item["matching_interview_formats"]:
            reasons.insert(0, "format " + words(item["matching_interview_formats"]))
        if item["matching_languages"]:
            reasons.append("language " + words(item["matching_languages"]))
        if item.get("practice_language"):
            reasons.append("practice in " + item["practice_language"])
        print("   Fits " + " | ".join(reasons))
        evidence = item["employer_evidence"]
        if not evidence:
            print("   No employer-specific evidence. Selected for role fit.")
        for report in evidence:
            other = " (another employer)" if report["relationship"] == "other-employer" else ""
            print(f"   {report['quality_label']} · {report['employer']}{other} · {report['report_date'] or 'date unknown'}")
            if report["notes"]:
                print("   " + report["notes"])
            if report["source_url"]:
                print("   " + report["source_url"])
        if item["summary"]:
            print("   " + item["summary"])
        if item["question_text"]:
            print("   " + item["question_text"].replace("\n", "\n   "))
            print(f"   {item['attribution']} · {item['license']}")


def show_payload(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def parse_catalog(argv):
    parser = argparse.ArgumentParser(prog="search-q catalog", description="Manage the local practice catalog.")
    commands = parser.add_subparsers(dest="command", required=True)
    refresh = commands.add_parser("refresh-codeforces", help="Fetch and merge public problems from Codeforces")
    refresh.add_argument("--json", action="store_true")
    status = commands.add_parser("status", help="Show coverage, evidence age and last import")
    status.add_argument("--json", action="store_true")
    listing = commands.add_parser("list", help="Browse the local questions and their links")
    listing.add_argument("--source", help="Filter by source name, such as LeetCode or Exercism Python")
    listing.add_argument("--tag", help="Filter by an indexed topic, skill, language, or runtime")
    listing.add_argument("--json", action="store_true", help="Print a JSON array of catalog records")
    for command in ("validate", "import"):
        sub = commands.add_parser(command, help="Preview a batch" if command == "validate" else "Apply a validated batch")
        sub.add_argument("file", type=Path)
        sub.add_argument("--update", action="store_true", help="Update a record from a previous batch with the same ID")
        sub.add_argument("--json", action="store_true")
    for command in ("add-question", "add-association"):
        sub = commands.add_parser(command, help="Add one record from a JSON object")
        sub.add_argument("file", type=Path)
        sub.add_argument("--update", action="store_true", help="Explicitly edit the canonical record")
        sub.add_argument("--json", action="store_true")
    return parser.parse_args(argv)


def parse_search(argv):
    parser = argparse.ArgumentParser(prog="search-q", description="Find up to five exercises for a job. "
                                     "Use search-q catalog --help to manage the local catalog.")
    parser.add_argument("url", nargs="?", help="Public URL of one job posting")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--text", help="Use pasted job text, or - to read standard input")
    source.add_argument("--file", type=Path, help="Read a local UTF-8 or UTF-16 description")
    parser.add_argument("--employer", help="Override the employer or supply it when unknown")
    parser.add_argument("--title", help="Override or supply the job title")
    parser.add_argument("--refresh", action="store_true", help="Verify the live posting again")
    parser.add_argument("--json", action="store_true", help="Print a JSON result")
    return parser.parse_args(argv)


def manage(db, args):
    if args.command == "refresh-codeforces":
        result = codeforces.refresh(db)
        if args.json:
            show_payload(result)
        else:
            print(f"Codeforces · {result['received']:,} received · {result['added']:,} added · "
                  f"{result['updated']:,} updated · {result['unchanged']:,} unchanged · "
                  f"{result['duplicates']:,} duplicates skipped · {result['missing_public_id']:,} missing public ID")
        return 0
    if args.command == "list":
        questions = catalog.list_questions(db, source=args.source, tag=args.tag)
        if args.json:
            show_payload(questions)
        elif questions:
            for item in questions:
                print(f"{item['title']} · {item['difficulty']} · {item['source']}")
                print(f"  {item['url'] or 'No public question link.'}")
                print("  " + language_label(item))
                if item.get("reference_url"):
                    print("  Reference · " + item["reference_url"])
                if item.get("exercise_path"):
                    print("  Local exercise guide · " + str(catalog.ROOT / item["exercise_path"]))
        else:
            print("No catalog questions match these filters.")
        return 0
    if args.command == "status":
        result = catalog.status(db)
        if args.json:
            show_payload(result)
        else:
            print(f"{result['questions']} questions · {result['associations']} employer associations")
            for field in ("by_source", "by_primary_topic", "languages", "language_neutral", "multi_language", "evidence_types",
                          "stale_associations", "undated_associations", "last_successful_import", "catalog_revision"):
                value = result[field]
                if isinstance(value, dict):
                    value = ", ".join(f"{name} ({count})" for name, count in value.items())
                if isinstance(value, list):
                    value = words(value)
                label = field.replace("_", " ").capitalize()
                if field == "stale_associations":
                    label += f" (older than {result['stale_evidence_days']} days)"
                print(f"  {label} · {value}")
            for conflict in result["seed_conflicts"]:
                print(f"  Starter catalog conflict for {conflict['id']} · {conflict['reason']}")
        return 0
    manual = args.command.startswith("add-")
    if manual:
        item = json.loads(args.file.read_text(encoding="utf-8-sig"))
        if not isinstance(item, dict):
            raise ValueError("provide a JSON object for the manual record")
        rows = [{**item, "kind": args.command.removeprefix("add-")}]
    else:
        rows = catalog.load_batch(args.file)
    result = catalog.batch(db, rows, update=args.update, preview=args.command == "validate",
                           origin="manual" if manual else "batch")
    if args.json:
        show_payload(result)
    else:
        print("Preview only" if result["preview"] else "Import applied" if result["applied"] else "Import rolled back")
        for change in result["changes"]:
            print(f"  {change['id']} · {change['action']}")
        for conflict in result["conflicts"]:
            print(f"  Conflict at row {conflict['row']} · {conflict['reason']}")
    return 2 if result["conflicts"] else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    management = bool(argv and argv[0] == "catalog")
    args = parse_catalog(argv[1:]) if management else parse_search(argv)
    try:
        with closing(catalog.connect(catalog.database_path())) as db:
            catalog.bootstrap(db)
            if management:
                return manage(db, args)
            result = search(db, args)
        (show_payload if args.json else show_result)(result)
        return 0
    except (ValueError, OSError, sqlite3.Error) as error:
        detail = posting.clean(error).replace("\n", " ")
        fallback = r"Use --text 'job description', pipe text to --text -, or pass --file .\description.txt."
        if args.json:
            show_payload({"error": detail, "fallback": None if management else fallback})
        else:
            print(detail, file=sys.stderr)
            if not management:
                print(fallback, file=sys.stderr)
        return 2
