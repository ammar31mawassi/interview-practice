"""Build the bundled exercise bank from the snapshots listed in docs/exercise-bank.md."""

import argparse
import ast
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from practice.catalog import ROOT, SEED_BATCHES, distinct_keys, load_batch, question
from practice.posting import clean

MBPP_SHA = "b8e0b28339f42b33d9aa52afcbdb924e9ba66fb8"
TRACK_LANGUAGES = {"sqlite": "sql", "csharp": "c#", "cpp": "c++"}
TRACK_LABELS = {"sqlite": "SQLite", "csharp": "C#", "cpp": "C++", "javascript": "JavaScript",
                "typescript": "TypeScript", "php": "PHP"}
PORTABLE_MODULES = {"collections", "math", "itertools", "operator", "random", "re", "statistics", "string"}
TOPICS = {
    "binary-search": r"binary search|bisect",
    "dynamic-programming": r"dynamic programming|edit distance|longest common subsequence",
    "regex": r"regular expression|regex",
    "graphs": r"graph|shortest path|adjacency|breadth.first|depth.first",
    "trees": r"binary tree|tree traversal|binary search tree|trie",
    "linked-lists": r"linked list",
    "sorting": r"sort(?:ed|ing)?|quicksort|mergesort",
    "data-validation": r"validat(?:e|ion)|schema check",
    "data-pipelines": r"csv|dataframe|data frame|pandas",
    "hash-maps": r"dictionary|hash map|dict",
    "strings": r"string|palindrome|substring|anagram",
    "arrays": r"array|list|tuple|sequence",
    "matrix": r"matrix|matrices|grid",
    "number-theory": r"prime|divisor|divisibility|modular|greatest common divisor",
    "math": r"integer|number|factorial|digit|product|arithmetic",
}
PYTHON_BEHAVIOR = re.compile(
    r"\b(?:python|numpy|pandas|scipy|matplotlib|sklearn|dataframe|beautifulsoup|"
    r"PyTorch|TensorFlow|dictionary comprehension|list comprehension|lambda function|"
    r"enumerate\(\)|yield keyword|itertools|collections\.|functools|Counter class|pickle|"
    r"using (?:a |the )?(?:built-in|tuple|lambda|set\(\)|map\(\)|reduce\(\)))", re.I
)


def row(item_id, title, source, url, prompt="", *, portable=True, languages=(), topic=None, license_id=None):
    title = clean(title).strip()
    prompt = clean(prompt).strip()
    searchable = f"{title} {prompt.splitlines()[0] if prompt else ''}"
    matched = [tag for tag, pattern in TOPICS.items() if re.search(r"\b(?:" + pattern + r")\b", searchable, re.I)]
    primary = topic or (matched[0] if matched else "programming")
    result = {
        "kind": "question", "id": item_id, "equivalent_key": item_id, "title": title,
        "source": source, "url": url, "topics": sorted({primary, *matched}), "primary_topic": primary,
        "skills": ["programming"], "language_scope": "neutral" if portable else "specific",
        "languages": list(languages), "catalog_group": "exercise-bank",
        "provenance": f"{source} upstream exercise. See docs/exercise-bank.md for snapshot and credit.",
    }
    if prompt:
        result.update(question_text=prompt, license=license_id, attribution=source)
    return result


def human_title(value):
    return value.replace("_", " ").replace("-", " ").capitalize()


def mbpp(root):
    full = [json.loads(line) for line in (root / "mbpp.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    sanitized = {item["task_id"]: item for item in json.loads((root / "sanitized-mbpp.json").read_bytes())}
    for line_number, item in enumerate(full, 1):
        task_id = item["task_id"]
        chosen = sanitized.get(task_id, item)
        prompt = chosen.get("prompt") or chosen["text"]
        signatures = re.findall(r"^\s*def\s+(\w+)\s*\(", chosen["code"], re.M)
        name = human_title(signatures[-1]) if signatures else f"MBPP {task_id}"
        portable = not PYTHON_BEHAVIOR.search(prompt)
        yield row(f"mbpp-{task_id}", name, "Google MBPP",
                  f"https://github.com/google-research/google-research/blob/{MBPP_SHA}/"
                  f"mbpp/mbpp.jsonl#L{line_number}", prompt, portable=portable,
                  languages=() if portable else ("python",), license_id="CC BY 4.0")


def humaneval(root):
    with gzip.open(root / "humaneval.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            task_id = int(item["task_id"].split("/")[-1])
            function = next(entry for entry in ast.parse(item["prompt"]).body
                            if isinstance(entry, ast.FunctionDef) and entry.name == item["entry_point"])
            prompt = ast.get_docstring(function) or ""
            portable = not PYTHON_BEHAVIOR.search(prompt)
            yield row(f"humaneval-{task_id}", human_title(item["entry_point"]), "OpenAI HumanEval",
                      f"https://huggingface.co/datasets/openai/openai_humaneval/viewer/openai_humaneval/test?row={task_id}",
                      prompt, portable=portable, languages=() if portable else ("python",), license_id="MIT")


def bigcode(root):
    import pyarrow.parquet

    columns = ["task_id", "instruct_prompt", "libs"]
    for index, item in enumerate(pyarrow.parquet.read_table(root / "bigcode.parquet", columns=columns).to_pylist()):
        task_id = int(item["task_id"].split("/")[-1])
        prompt = item["instruct_prompt"].strip()
        first = re.split(r"(?<=[.!?])\s|\n|\sArgs:", prompt, maxsplit=1)[0].rstrip(".")
        title = first if len(first) <= 125 else first[:122].rsplit(" ", 1)[0] + "…"
        modules = set(item["libs"] or [])
        portable = (modules <= PORTABLE_MODULES and not PYTHON_BEHAVIOR.search(prompt)
                    and not re.search(r"\b(?:module|library|package)\b", prompt, re.I))
        yield row(f"bigcode-{task_id}", title or f"BigCodeBench {task_id}", "BigCodeBench",
                  f"https://huggingface.co/datasets/bigcode/bigcodebench/viewer/default/v0.1.4?row={index}",
                  prompt, portable=portable, languages=() if portable else ("python",), license_id="Apache-2.0")


def exercism(root):
    tracks = json.loads((root / "exercism.json").read_bytes())
    by_slug = defaultdict(dict)
    for name, snapshot in tracks.items():
        for group in ("practice", "concept"):
            for item in snapshot["exercises"].get(group, ()):
                if item.get("status", "active") == "active":
                    by_slug[item["slug"]][name] = (snapshot["sha"], group, item["name"])
    variants = {}
    rows = []
    for slug, options in sorted(by_slug.items()):
        primary = min(options, key=lambda name: (name not in ("python", "javascript"), name != "python", name))
        # SQL and shell tracks can apply a different exercise contract to a common slug.
        allowed = options if primary in {"sqlite", "bash"} else options.keys() - {"sqlite", "bash"}
        languages = sorted(TRACK_LANGUAGES.get(name, name) for name in allowed)
        sha, group, title = options[primary]
        url = f"https://github.com/exercism/{primary}/tree/{sha}/exercises/{group}/{slug}"
        item_id = f"ex-{slug}"
        variants[item_id] = languages
        rows.append(row(item_id, title, "Exercism " + TRACK_LABELS.get(primary, primary.capitalize()), url, portable=False,
                        languages=languages, topic="sql" if primary == "sqlite" else None))
    return rows, variants


def quixbugs(root):
    sha = (root / "quixbugs.sha").read_text().strip()
    with ZipFile(root / "quixbugs.zip") as archive:
        members = set(archive.namelist())
        for name in sorted(archive.namelist()):
            path = PurePosixPath(name)
            if path.parent.name != "python_programs" or path.suffix != ".py" or path.stem.startswith("_"):
                continue
            java = path.parents[1] / "java_programs" / (path.stem.upper() + ".java")
            if str(java) not in members or path.stem == "node":
                continue
            slug = path.stem.replace("_", "-")
            yield row(f"quix-{slug}", f"Debug {human_title(path.stem).lower()}", "QuixBugs",
                      f"https://github.com/jkoppel/QuixBugs/blob/{sha}/python_programs/{path.name}",
                      portable=False, languages=("java", "python"), topic="debugging") | {
                          "reference_url": f"https://github.com/jkoppel/QuixBugs/blob/{sha}/java_programs/{java.name}",
                      }


def postgres(root):
    sql_topics = {"aggregates": "sql-aggregation", "joins": "sql-joins", "recursive": "sql-ctes"}
    with ZipFile(root / "pgexercises.zip") as archive:
        for name in sorted(archive.namelist()):
            path = PurePosixPath(name)
            if path.suffix != ".ex" or path.parents[1].name != "questions":
                continue
            group = path.parent.name
            slug = path.stem.split("-", 1)[1]
            content = archive.read(name).decode("utf-8")
            title = content.split("|QUESTIONNAME|", 1)[1].split("|QUESTION|", 1)[0].strip()
            query = content.split("|QUERY|", 1)[1].split("|ANSWER|", 1)[0]
            topic = sql_topics.get(group, "sql")
            if re.search(r"\bover\s*\(", query, re.I):
                topic = "sql-window-functions"
            item = row(f"pgex-{group}-{slug}", title, "PostgreSQL Exercises",
                       f"https://pgexercises.com/questions/{group}/{slug}.html", portable=False,
                       languages=("sql",), topic=topic)
            yield {**item, "topics": sorted({"sql", topic}), "skills": [], "runtimes": ["postgresql"],
                   "formats": ["sql"], "difficulty": "easy" if group == "basic" else "medium"}


def new_questions(rows):
    existing = [question(item) for version, files in SEED_BATCHES.items() if version != "seed_6"
                for filename in files for item in load_batch(ROOT / "data" / filename) if item["kind"] == "question"]
    known = {fp for item in existing for fp in distinct_keys(item)}
    for row_data in rows:
        fingerprints = set(distinct_keys(question(row_data)))
        if not fingerprints & known:
            known.update(fingerprints)
            yield row_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path)
    root = parser.parse_args().snapshots
    exercises, variants = exercism(root)
    rows = list(new_questions([*exercises, *humaneval(root), *mbpp(root), *bigcode(root),
                              *quixbugs(root), *postgres(root)]))
    data = ROOT / "data"
    (data / "bulk-licensed.json").write_text(
        "[\n" + ",\n".join("  " + json.dumps(item, ensure_ascii=False) for item in rows) + "\n]\n", encoding="utf-8"
    )
    (data / "exercism-variants.json").write_text(json.dumps(variants, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
