"""Fetch public problem metadata from the official Codeforces API."""

import json
import re
from urllib.request import Request, urlopen

from .catalog import import_bank, transaction

API_URL = "https://codeforces.com/api/problemset.problems"
MAX_RESPONSE = 16 * 1024 * 1024
TAGS = {
    "2-sat": "graphs", "binary search": "binary-search", "bitmasks": "bit-manipulation",
    "brute force": "enumeration", "chinese remainder theorem": "number-theory",
    "combinatorics": "combinatorics", "communication": "interactive",
    "constructive algorithms": "constructive-algorithms", "data structures": "data-structures",
    "dfs and similar": "graphs", "divide and conquer": "divide-and-conquer",
    "dp": "dynamic-programming", "dsu": "union-find", "expression parsing": "parsing",
    "fft": "math", "flows": "graphs", "games": "game-theory", "geometry": "geometry",
    "graph matchings": "graphs", "graphs": "graphs", "greedy": "greedy", "hashing": "hash-maps",
    "interactive": "interactive", "math": "math", "matrices": "matrix",
    "meet-in-the-middle": "meet-in-the-middle", "number theory": "number-theory",
    "probabilities": "probability", "schedules": "scheduling", "shortest paths": "graphs",
    "sortings": "sorting", "string suffix structures": "strings", "strings": "strings",
    "ternary search": "ternary-search", "trees": "trees", "two pointers": "two-pointers",
}
PRIMARY_ORDER = ("dynamic-programming", "graphs", "trees", "greedy", "binary-search",
                 "sorting", "strings", "number-theory", "math", "data-structures")


def problem_rows(payload, problemset=None):
    if not isinstance(payload, dict) or payload.get("status") != "OK":
        raise ValueError("Codeforces did not return a successful problemset response.")
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("problems"), list) or not result["problems"]:
        raise ValueError("Codeforces returned an empty or invalid problemset.")
    rows = []
    skipped = 0
    for problem in result["problems"]:
        if not isinstance(problem, dict):
            raise ValueError("Codeforces returned an invalid problem record.")
        archive = problemset == "acmsguru" and problem.get("problemsetName") == "acmsguru"
        contest, index = 99999 if archive else problem.get("contestId"), problem.get("index")
        if (type(contest) is not int or contest <= 0 or not isinstance(index, str)
                or not re.fullmatch(r"[A-Za-z0-9]+", index)):
            skipped += 1
            continue
        title, tags = problem.get("name"), problem.get("tags")
        if not isinstance(title, str) or not title.strip() or not isinstance(tags, list):
            raise ValueError("Codeforces returned a problem without a title or tags.")
        topics = {TAGS[tag] for tag in tags if tag in TAGS}
        primary = next((tag for tag in PRIMARY_ORDER if tag in topics), min(topics, default="algorithms"))
        rating = problem.get("rating")
        if type(rating) is not int or rating <= 0:
            rating = None
        difficulty = "unknown" if rating is None else "easy" if rating <= 1200 else "medium" if rating <= 1800 else "hard"
        portable = problem.get("type") == "PROGRAMMING"
        path = f"problemsets/acmsguru/problem/99999/{index}" if archive else f"problemset/problem/{contest}/{index}"
        rows.append({
            "id": f"cf-{contest}-{index.lower()}", "title": title.strip(), "source": "Codeforces",
            "url": f"https://codeforces.com/{path}",
            "difficulty": difficulty, "source_rating": rating, "topics": sorted(topics | {primary}),
            "primary_topic": primary, "skills": ["algorithms", "programming"] if portable else [],
            "language_scope": "neutral" if portable else "unknown",
            "catalog_group": "competitive-programming",
            "provenance": "Official Codeforces problemset.problems API. Metadata and public link.",
        })
    # Prefer the rated record and then the older contest when divisions share a title.
    rows.sort(key=lambda item: (item["source_rating"] is None, int(item["id"].split("-")[1]), item["id"]))
    return rows, skipped


def fetch(problemset=None):
    url = API_URL + "?problemsetName=acmsguru" if problemset == "acmsguru" else API_URL
    request = Request(url, headers={"User-Agent": "search-q/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=45) as response:
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError("Codeforces returned a response larger than the supported limit.")
    return problem_rows(json.loads(data), problemset)


def refresh(db):
    rows, skipped = fetch()
    archive, archive_skipped = fetch("acmsguru")
    with transaction(db):
        result = import_bank(db, [*rows, *archive], "codeforces-api")
    return {"received": len(rows) + len(archive) + skipped + archive_skipped,
            "missing_public_id": skipped + archive_skipped, **result}
