"""Catalog validation, transactional imports, indexed retrieval, and local storage."""

import csv
import json
import os
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .posting import canonical, clean

ROOT = Path(__file__).resolve().parents[1]
STALE_DAYS = 540
SEED_BATCHES = {
    "seed_1": ("questions.json", "associations.json"),
    "seed_2": ("leetcode-expansion.csv", "exercism-expansion.csv"),
    "seed_3": ("frontend-qa.json",),
    "seed_4": ("product-exercise-guides.json",),
    "seed_5": ("live-benchmark-exercises.json",),
    "seed_6": ("bulk-licensed.json",),
}
EVIDENCE_TYPES = {
    "employer-published": "Employer-published example",
    "candidate-reported": "Candidate-reported anecdote",
    "inferred": "Inferred relevance",
    "unknown": "Unknown evidence quality",
}
DIFFICULTIES = {"easy", "medium", "hard", "unknown"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS question(
    id TEXT PRIMARY KEY, title_key TEXT NOT NULL, source_key TEXT NOT NULL,
    url TEXT UNIQUE, equivalent_key TEXT UNIQUE, data TEXT NOT NULL, origin TEXT NOT NULL,
    UNIQUE(source_key, title_key)
);
CREATE TABLE IF NOT EXISTS question_alias(
    alias TEXT PRIMARY KEY, question_id TEXT NOT NULL REFERENCES question(id)
);
CREATE INDEX IF NOT EXISTS question_title_lookup ON question(title_key);
CREATE TABLE IF NOT EXISTS question_tag(
    question_id TEXT NOT NULL REFERENCES question(id), tag TEXT NOT NULL,
    PRIMARY KEY(question_id, tag)
);
CREATE INDEX IF NOT EXISTS question_tag_lookup ON question_tag(tag, question_id);
CREATE TABLE IF NOT EXISTS employer_alias(
    alias TEXT PRIMARY KEY, employer TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS association(
    id TEXT PRIMARY KEY, question_id TEXT NOT NULL REFERENCES question(id),
    employer TEXT NOT NULL, source_key TEXT NOT NULL, data TEXT NOT NULL, origin TEXT NOT NULL,
    UNIQUE(question_id, employer, source_key)
);
CREATE INDEX IF NOT EXISTS association_employer ON association(employer, question_id);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO state VALUES ('revision', '0');
CREATE TABLE IF NOT EXISTS posting_cache(
    url TEXT PRIMARY KEY, version INTEGER NOT NULL, verified TEXT NOT NULL, listing TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ranking_cache(
    cache_key TEXT PRIMARY KEY, analyzed TEXT NOT NULL, questions TEXT NOT NULL
);
"""


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript(SCHEMA)
    return db


def database_path():
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return Path(os.environ.get("INTERVIEW_PRACTICE_DB") or local / "InterviewPractice" / "catalog.sqlite3")


@contextmanager
def transaction(db, *, write=True):
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    else:
        db.commit()


def key(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(re.findall(r"[^\W_]+", value))


def string(row, field, default="", *, limit=10_000):
    value = row.get(field)
    if value is None or value == "":
        return default
    if not isinstance(value, str) or len(value) > limit or clean(value) != value:
        raise ValueError(f"{field} must be text up to {limit:,} characters without control characters")
    return value.strip() or default


def required(row, field):
    value = string(row, field, limit=250)
    if not value:
        raise ValueError(f"{field} is required")
    return value


def identifier(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,99}", value):
        raise ValueError("IDs and equivalence keys use lowercase letters, digits, dots, hyphens or underscores")
    return value


def labels(row, field):
    values = row.get(field) or []
    if isinstance(values, str):
        values = values.split("|")
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError(f"{field} must be a list of strings or a pipe-delimited CSV field")
    values = sorted({value.strip().lower() for value in values if value.strip()})
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9.+#_-]{0,63}", value) for value in values):
        raise ValueError(f"{field} contains an invalid tag")
    return values


def link(row, field):
    value = string(row, field, limit=2000)
    if not value:
        return None
    parsed = urlsplit(value)
    value = canonical(value)
    if parsed.hostname == "github.com" and re.fullmatch(r"L\d+(?:-L\d+)?", parsed.fragment):
        value += "#" + parsed.fragment
    host = urlsplit(value).hostname
    if re.search(r"\s", value) or "." not in host or host.endswith((".localhost", ".local")):
        raise ValueError(f"{field} must be a public web link")
    return value


def question(row):
    item = {field: required(row, field) for field in ("id", "title", "source", "provenance")}
    item["id"] = identifier(item["id"])
    equivalent = string(row, "equivalent_key")
    item["equivalent_key"] = identifier(equivalent) if equivalent else None
    item["url"] = link(row, "url")
    if reference := link(row, "reference_url"):
        item["reference_url"] = reference
    if guide := string(row, "exercise_path", limit=250):
        if not re.fullmatch(r"exercises/(?:[a-z0-9_-]+/)*[a-zA-Z0-9_-]+\.md", guide):
            raise ValueError("exercise_path must point to a Markdown guide under exercises/")
        item["exercise_path"] = guide
    item["difficulty"] = string(row, "difficulty", "unknown").lower()
    if item["difficulty"] not in DIFFICULTIES:
        raise ValueError("difficulty must be easy, medium, hard or unknown")
    for field in ("topics", "skills", "languages", "runtimes", "formats"):
        item[field] = labels(row, field)
    scope = required(row, "language_scope").lower()
    if scope not in {"neutral", "specific", "unknown"}:
        raise ValueError("language_scope must be neutral, specific or unknown")
    if scope == "specific" and not (item["languages"] or item["runtimes"]):
        raise ValueError("language-specific questions need a language or runtime")
    item["language_scope"] = scope
    if group := string(row, "catalog_group"):
        if group not in {"exercise-bank", "competitive-programming"}:
            raise ValueError("unsupported catalog_group")
        item["catalog_group"] = group
    if row.get("source_rating") is not None:
        rating = row["source_rating"]
        if type(rating) is not int or not 1 <= rating <= 10_000:
            raise ValueError("source_rating must be an integer between 1 and 10,000")
        item["source_rating"] = rating
    item["primary_topic"] = required(row, "primary_topic").lower()
    if item["primary_topic"] not in item["topics"]:
        raise ValueError("primary_topic must occur in topics")
    for field in ("summary", "question_text", "license", "attribution"):
        item[field] = string(row, field) or None
    if item["source"].casefold() == "leetcode" or (
        item["url"] and urlsplit(item["url"]).hostname in {"leetcode.com", "www.leetcode.com"}
    ):
        if not item["url"] or not re.fullmatch(r"https://(?:www\.)?leetcode\.com/problems/[a-z0-9-]+(?:/description)?(?:\?.*)?", item["url"]):
            raise ValueError("LeetCode exercises need a public canonical problem URL")
        slug = urlsplit(item["url"]).path.split("/")[2]
        item["url"] = f"https://leetcode.com/problems/{slug}/"
        item["source"] = "LeetCode"
        if item["question_text"]:
            raise ValueError("LeetCode entries store links and original summaries only")
    if item["question_text"] and not (item["license"] and item["attribution"]):
        raise ValueError("question_text requires a verified reuse license and attribution")
    return item


def association(row):
    item = {field: required(row, field) for field in ("id", "question_id", "employer")}
    for field in ("id", "question_id"):
        item[field] = identifier(item[field])
    item["evidence_type"] = string(row, "evidence_type", "unknown").lower()
    if item["evidence_type"] not in EVIDENCE_TYPES:
        raise ValueError(f"evidence_type must be one of {', '.join(EVIDENCE_TYPES)}")
    item["source_url"] = link(row, "source_url")
    item["report_date"] = string(row, "report_date") or None
    if item["report_date"]:
        parsed = date.fromisoformat(item["report_date"])
        if parsed.isoformat() != item["report_date"] or parsed > datetime.now(timezone.utc).date():
            raise ValueError("report_date must be a past or current YYYY-MM-DD date")
    item["notes"] = string(row, "notes") or None
    if item["evidence_type"] in {"candidate-reported", "employer-published"} and not item["source_url"]:
        raise ValueError("candidate reports and employer examples require a supporting URL")
    return item


def employer_key(db, employer):
    if not employer:
        return None
    normalized = key(employer)
    row = db.execute("SELECT employer FROM employer_alias WHERE alias = ?", (normalized,)).fetchone()
    return row["employer"] if row else normalized


def linked_id(db, question_id):
    alias = db.execute("SELECT question_id FROM question_alias WHERE alias = ?", (question_id,)).fetchone()
    return alias["question_id"] if alias else question_id


def tags(item):
    return set(item["topics"] + item["skills"] + item["languages"] + item["runtimes"])


def write_question(db, item, origin):
    db.execute("""INSERT INTO question VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET title_key=excluded.title_key, source_key=excluded.source_key,
            url=excluded.url, equivalent_key=excluded.equivalent_key, data=excluded.data, origin=excluded.origin""",
               (item["id"], key(item["title"]), key(item["source"]), item["url"],
                item["equivalent_key"], encode(item), origin))
    db.execute("DELETE FROM question_tag WHERE question_id = ?", (item["id"],))
    db.executemany("INSERT INTO question_tag VALUES (?, ?)",
                   [(item["id"], tag) for tag in sorted(tags(item))])


def put_question(db, item, update, origin):
    original_id = item["id"]
    current_id = linked_id(db, original_id)
    current = db.execute("SELECT * FROM question WHERE id = ?", (current_id,)).fetchone()
    matches = db.execute("""SELECT * FROM question WHERE url = ? OR equivalent_key = ?
                          OR (source_key = ? AND title_key = ?)""",
                         (item["url"], item["equivalent_key"], key(item["source"]), key(item["title"]))).fetchall()
    duplicates = [row for row in matches if row["id"] != current_id]
    if len(duplicates) > 1 or (current and duplicates):
        raise ValueError("the ID, URL, title or equivalence key points to conflicting questions")
    if duplicates:
        winner = duplicates[0]
        prior = json.loads(winner["data"])
        if prior["url"] and item["url"] and prior["url"] != item["url"] and (
            not item["equivalent_key"] or item["equivalent_key"] != prior["equivalent_key"]
        ):
            raise ValueError("different URLs share a title; use a reviewed equivalence key or a distinct title")
        db.execute("INSERT INTO question_alias VALUES (?, ?)", (original_id, winner["id"]))
        if (update and (origin == "manual" or winner["origin"] == "batch")
                and item["equivalent_key"] and item["equivalent_key"] == prior["equivalent_key"]
                and item["source"] == "LeetCode" and prior["source"] != "LeetCode"):
            write_question(db, {**item, "id": winner["id"]}, origin)
            return f"promoted {original_id} to the canonical link for {winner['id']}"
        return f"aliased {original_id} to {winner['id']}; kept existing fields"
    if current:
        if current["data"] == encode({**item, "id": current_id}):
            return "unchanged"
        if current_id != original_id:
            # Re-importing an equivalent alias must not replace the canonical record.
            if current in matches:
                return f"unchanged alias for {current_id}; kept existing fields"
            raise ValueError(f"{original_id} is an alias for {current_id}; update the canonical ID")
        if origin == "seed" and current["origin"] != "seed":
            raise ValueError(f"local edit to {current_id}; kept existing fields")
        if not update or (current["origin"] in {"seed", "manual"} and origin == "batch"):
            raise ValueError("existing fields differ; review and use catalog add-question --update on the canonical ID")
    write_question(db, item, origin)
    return "updated" if current else "added"


def put_association(db, item, update, origin):
    question_id = linked_id(db, item["question_id"])
    if db.execute("SELECT 1 FROM question WHERE id = ?", (question_id,)).fetchone() is None:
        raise ValueError(f"unknown question ID {item['question_id']}")
    item = {**item, "question_id": question_id}
    employer = employer_key(db, item["employer"])
    if not employer:
        raise ValueError("employer must include a name")
    source = item["source_url"] or ""
    current = db.execute("SELECT * FROM association WHERE id = ?", (item["id"],)).fetchone()
    duplicate = db.execute("SELECT * FROM association WHERE question_id=? AND employer=? AND source_key=?",
                           (question_id, employer, source)).fetchone()
    if current and duplicate and current["id"] != duplicate["id"]:
        raise ValueError("association ID conflicts with a different existing report")
    if duplicate and not current:
        return f"unchanged duplicate of {duplicate['id']}; kept existing report"
    if current:
        if current["data"] == encode(item):
            return "unchanged"
        if origin == "seed" and current["origin"] != "seed":
            raise ValueError("local edit to report; kept existing fields")
        if not update or (current["origin"] in {"seed", "manual"} and origin == "batch"):
            raise ValueError("existing report differs; review and use catalog add-association --update")
    db.execute("""INSERT INTO association VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET question_id=excluded.question_id, employer=excluded.employer,
               source_key=excluded.source_key, data=excluded.data, origin=excluded.origin""",
               (item["id"], question_id, employer, source, encode(item), origin))
    return "updated" if current else "added"


def revision(db):
    return int(db.execute("SELECT value FROM state WHERE key='revision'").fetchone()[0])


def invalidate(db):
    db.execute("UPDATE state SET value = CAST(value AS INTEGER) + 1 WHERE key='revision'")
    db.execute("DELETE FROM ranking_cache")


CONTEST_VERSION = re.compile(r"\s*\((?:(?:very )?(?:easy|medium|hard|simplified|extended) version|version [a-z0-9]+)\)\s*$", re.I)


def distinct_keys(item):
    title = CONTEST_VERSION.sub("", item["title"])
    yield "title", key(title)
    for field in ("url", "equivalent_key"):
        if value := item.get(field):
            yield field, value
    if prompt := item.get("question_text"):
        if normalized := key(prompt):
            yield "prompt", normalized


def import_bank(db, rows, origin):
    """Import a source snapshot inside a transaction, preserving existing catalog records."""
    added = updated = duplicates = unchanged = 0
    owners = {}
    existing = {}
    for row in db.execute("SELECT data, origin FROM question"):
        item = json.loads(row["data"])
        existing[item["id"]] = row
        for fingerprint in distinct_keys(item):
            owners.setdefault(fingerprint, item["id"])
    aliases = {row[0] for row in db.execute("SELECT alias FROM question_alias")}
    for raw in rows:
        item = question(raw)
        item_id = item["id"]
        fingerprints = list(distinct_keys(item))
        prior = existing.get(item_id)
        if (item_id in aliases or (prior and prior["origin"] != origin)
                or any(owners.get(fp, item_id) != item_id for fp in fingerprints)):
            duplicates += 1
            continue
        if prior and prior["data"] == encode(item):
            unchanged += 1
            continue
        if prior:
            for fp in distinct_keys(json.loads(prior["data"])):
                if owners.get(fp) == item_id:
                    del owners[fp]
            updated += 1
        else:
            added += 1
        write_question(db, item, origin)
        existing[item_id] = {"data": encode(item), "origin": origin}
        for fp in fingerprints:
            owners[fp] = item_id
    if added or updated:
        invalidate(db)
        db.execute("INSERT OR REPLACE INTO state VALUES ('last_import', ?)", (utc_now(),))
    return {"added": added, "updated": updated, "duplicates": duplicates, "unchanged": unchanged}


def update_exercism_languages(db):
    path = ROOT / "data" / "exercism-variants.json"
    variants = json.loads(path.read_text(encoding="utf-8"))
    changed = False
    for stored in db.execute("SELECT data FROM question WHERE source_key LIKE 'exercism %' AND origin='seed'").fetchall():
        item = json.loads(stored["data"])
        available = set(variants.get(item["id"], variants.get(item["equivalent_key"], [])))
        previous = set(item["languages"])
        normalized = {"c++" if language == "cpp" else language for language in previous}
        if available & normalized and previous != normalized | available:
            write_question(db, {**item, "languages": sorted(normalized | available)}, "seed")
            changed = True
    if changed:
        invalidate(db)


def import_rows(db, rows, *, update=False, preview=False, origin="batch", merge_seed=False):
    changes = []
    conflicts = []
    validated = []
    for number, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or row.get("kind") not in ("question", "association"):
                raise ValueError("kind must be question or association")
            kind = row["kind"]
            normalized = question(row) if kind == "question" else association(row)
            validated.append((number, kind, normalized))
        except ValueError as error:
            conflicts.append({"row": number, "reason": str(error)})
    if conflicts:
        return {"preview": preview, "applied": False, "changes": changes, "conflicts": conflicts}
    changed = False
    # Questions come first so a report can use an alias appearing later in the input.
    for number, kind, item in sorted(validated, key=lambda entry: entry[1] != "question"):
        if merge_seed:
            db.execute("SAVEPOINT seed_row")
        try:
            operation = put_question if kind == "question" else put_association
            action = operation(db, item, update, origin)
            changes.append({"row": number, "id": item["id"], "action": action})
            changed |= not action.startswith("unchanged")
        except (ValueError, sqlite3.IntegrityError) as error:
            if merge_seed:
                db.execute("ROLLBACK TO seed_row")
            conflicts.append({"row": number, "id": item["id"], "reason": str(error)})
        finally:
            if merge_seed:
                db.execute("RELEASE seed_row")
    applied = not preview and (merge_seed or not conflicts)
    if applied:
        if changed:
            invalidate(db)
        if rows:
            db.execute("INSERT OR REPLACE INTO state VALUES ('last_import', ?)", (utc_now(),))
    return {"preview": preview, "applied": applied, "changes": changes, "conflicts": conflicts}


def load_batch(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        if Path(path).suffix.lower() == ".csv":
            reader = csv.DictReader(source)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("CSV needs a unique header row")
            rows = list(reader)
            if any(None in row for row in rows):
                raise ValueError("CSV contains a row with more values than the header")
        elif Path(path).suffix.lower() == ".json":
            rows = json.load(source)
        else:
            raise ValueError("provide a .csv or .json import file")
    if not isinstance(rows, list):
        raise ValueError("JSON must contain an array of records")
    return rows


def bootstrap(db):
    versions = set(SEED_BATCHES)
    installed = {row[0] for row in db.execute("SELECT key FROM state WHERE key GLOB 'seed_[0-9]*'")}
    if versions <= installed:
        return
    with transaction(db):
        for version, files in SEED_BATCHES.items():
            if db.execute("SELECT 1 FROM state WHERE key = ?", (version,)).fetchone():
                continue
            if version == "seed_1":
                aliases = json.loads((ROOT / "data" / "employer-aliases.json").read_text(encoding="utf-8-sig"))
                for canonical_name, names in aliases.items():
                    db.executemany("INSERT OR IGNORE INTO employer_alias VALUES (?, ?)",
                                   [(key(name), key(canonical_name)) for name in [canonical_name, *names]])
            rows = [row for filename in files for row in load_batch(ROOT / "data" / filename)]
            if version == "seed_6":
                import_bank(db, rows, "licensed-bank")
                update_exercism_languages(db)
                db.execute("INSERT INTO state VALUES (?, '[]')", (version,))
                continue
            result = import_rows(db, rows, origin="seed", update=version == "seed_4",
                                 merge_seed=version != "seed_1")
            if not result["applied"]:
                raise ValueError(f"starter catalog failed validation: {result['conflicts']}")
            db.execute("INSERT INTO state VALUES (?, ?)", (version, encode(result["conflicts"])))


def batch(db, rows, *, update=False, preview=False, origin="batch"):
    with transaction(db):
        db.execute("SAVEPOINT import_batch")
        result = import_rows(db, rows, update=update, preview=preview, origin=origin)
        if preview or result["conflicts"]:
            db.execute("ROLLBACK TO import_batch")
        db.execute("RELEASE import_batch")
        return result


def candidates(db, wanted):
    if not wanted:
        return []
    parameters = sorted(wanted)
    placeholders = ",".join("?" for _ in parameters)
    return [json.loads(row["data"]) for row in db.execute(
        f"""SELECT data FROM question WHERE id IN (
             SELECT question_id FROM question_tag WHERE tag IN ({placeholders}))""", parameters)]


def list_questions(db, *, source=None, tag=None):
    filters = []
    params = []
    if source:
        filters.append("source_key = ?")
        params.append(key(source))
    if tag:
        filters.append("id IN (SELECT question_id FROM question_tag WHERE tag = ?)")
        params.append(tag.strip().lower())
    where = " WHERE " + " AND ".join(filters) if filters else ""
    rows = db.execute("SELECT data FROM question" + where + " ORDER BY source_key, title_key, id", params)
    return [json.loads(row["data"]) for row in rows]


def associations_for(db, question_ids):
    if not question_ids:
        return {}
    # json_each keeps the parameter count constant for large catalogs.
    rows = db.execute("""SELECT data, employer FROM association
                         WHERE question_id IN (SELECT value FROM json_each(?))""", (encode(question_ids),))
    result = {}
    for row in rows:
        item = json.loads(row["data"])
        result.setdefault(item["question_id"], []).append({**item, "employer_key": row["employer"]})
    return result


def status(db):
    last = db.execute("SELECT value FROM state WHERE key='last_import'").fetchone()
    questions = [json.loads(row["data"]) for row in db.execute("SELECT data FROM question")]
    reports = [json.loads(row["data"]) for row in db.execute("SELECT data FROM association")]
    expiry = (datetime.now(timezone.utc).date() - timedelta(days=STALE_DAYS)).isoformat()
    seed_conflicts = []
    for row in db.execute("SELECT value FROM state WHERE key GLOB 'seed_[0-9]*' ORDER BY key"):
        if row["value"] != "installed":  # The first release stored this marker instead of JSON.
            seed_conflicts.extend(json.loads(row["value"]))
    return {
        "questions": len(questions), "by_source": counts(item["source"] for item in questions),
        "by_primary_topic": counts(item["primary_topic"] for item in questions),
        "languages": counts(lang for item in questions for lang in item["languages"]),
        "language_neutral": sum(item["language_scope"] == "neutral" for item in questions),
        "multi_language": sum(item["language_scope"] == "neutral" or len(item["languages"]) > 1
                              for item in questions),
        "associations": len(reports), "evidence_types": counts(item["evidence_type"] for item in reports),
        "stale_evidence_days": STALE_DAYS,
        "stale_associations": [item["id"] for item in reports if item["report_date"] and item["report_date"] < expiry],
        "undated_associations": [item["id"] for item in reports if not item["report_date"]],
        "last_successful_import": last["value"] if last else None, "catalog_revision": revision(db),
        "seed_conflicts": seed_conflicts,
    }


def counts(values):
    counts_by_value = {}
    for value in values:
        counts_by_value[value] = counts_by_value.get(value, 0) + 1
    return dict(sorted(counts_by_value.items()))
