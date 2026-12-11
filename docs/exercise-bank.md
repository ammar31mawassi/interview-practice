# Expanded exercise catalog

On December 11, 2026, the catalog grew from 348 to **2,776 bundled questions**. The installed catalog has **13,668** after the Codeforces refresh. The Codeforces API returned 11,565 main problemset entries and 453 acmsguru entries. The importer retained 10,892 and skipped 1,126 duplicate-title or version entries. All entries had public problem identifiers.

| Added source | Questions retained | Content and provenance |
| --- | ---: | --- |
| Exercism | 159 | GitHub links for active concept and practice exercises across 17 tracks. Tasks with a shared slug count once. Existing entries also gain available language tags where the track matches. [Exercism](https://github.com/exercism) |
| OpenAI HumanEval | 158 | Task docstrings and source links, with readable titles derived from entry points. MIT. [Source](https://github.com/openai/human-eval/tree/b9453e8f1865df0a0057a1383767caa400acfbcf) · [MIT notice](HUMANEVAL-LICENSE.txt) |
| Google MBPP | 874 | Google Research prompts. When a task ID appears in both versions, the sanitized wording takes precedence. Titles and tags are added here. CC BY 4.0. [Dataset card](https://huggingface.co/datasets/google-research-datasets/mbpp) · [Pinned source](https://github.com/google-research/google-research/tree/b8e0b28339f42b33d9aa52afcbdb924e9ba66fb8/mbpp) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| BigCodeBench | 1,126 | Instruct prompts from v0.1.4. Titles are derived from the opening line and trimmed for display. Tags and a language scope are added here. Apache-2.0. [Release data](https://huggingface.co/datasets/bigcode/bigcodebench/tree/b74c0d0bf70d2c0bc459be537895cca163007f1a/data) · [Apache license](BIGCODEBENCH-LICENSE.txt) |
| QuixBugs | 40 | Each debugging exercise has one record with links to its Python and Java versions. [Pinned upstream project](https://github.com/jkoppel/QuixBugs/tree/4257f44b0ff1181dedaedee6a447e133219fcebf) |
| PostgreSQL Exercises | 71 | Public exercise links with PostgreSQL and SQL topic tags for aggregates, joins, recursive CTEs, window functions, and fundamentals. [Published exercises](https://pgexercises.com/) · [Pinned definitions](https://github.com/AlisdairO/pgexercises/tree/c226557fd393c6c977d4ec398caa5a4cec2089c4/questions) |
| Codeforces | 10,892 | Local refresh imports titles, IDs, tags, and ratings where available. The public repository ships the importer. [Official API method](https://codeforces.com/apiHelp/methods#problemset.problems) · [acmsguru archive](https://codeforces.com/problemsets/acmsguru) |

The bundled prompts exclude reference solutions and benchmark tests. The LeetCode entries remain public links with original summaries. For Codeforces, the rating band is easy through 1,200, medium from 1,201 through 1,800, and hard above 1,800. Unrated problems show unknown difficulty.

## Duplicate and language checks

Each bank is checked against existing catalog rows by normalized title, canonical URL, equivalent key, and normalized prompt when prompt text is available. The Codeforces check also folds common explicit difficulty-version suffixes into one title. Multiple upstream language implementations count as one exercise. Differently worded exercises based on the same algorithm can still require manual review.

The catalog and recommendation output label portable tasks as **Language-flexible**. Exercism tracks and QuixBugs show their available languages. The Python-origin prompt banks retain Python where the prompt calls for a Python library or behavior. Portability refers to the exercise itself. Upstream tests and judges have their own language support.

## Ranking replay

All three suites were replayed against a copy of the expanded local database. The real posting suites used the previously saved descriptions and the same requirement labels.

| Suite | Before | After | Flagged near-duplicate pairs after |
| --- | ---: | ---: | ---: |
| 15 synthetic postings | 73/74 | 73/74 | 0 |
| 15 real postings | 86/89 | 86/89 | 0 |
| 12 qualification postings | 54/55 | 55/55 | 0 |

PHP coverage accounted for the improvement in the qualification suite. The larger banks use the same skill index as curated questions. Within a relevance tier, the ranker favors curated entries and gives additional weight to uncovered required skills. For a copy of a local catalog, pass `--catalog <database-path>` to either benchmark runner.

## Rebuild the bundled bank

The builder takes a folder of source snapshots. Run `py -3 -m scripts.build_exercise_bank <snapshot-folder>` from the repository root with PyArrow installed for Parquet support. Ordinary setup, searching, and API refresh use only the Python standard library.

| Input name | Contents |
| --- | --- |
| `bigcode.parquet` | [Pinned v0.1.4 Parquet](https://huggingface.co/datasets/bigcode/bigcodebench/resolve/b74c0d0bf70d2c0bc459be537895cca163007f1a/data/v0.1.4-00000-of-00001.parquet) |
| `humaneval.jsonl.gz` | [Pinned HumanEval data](https://raw.githubusercontent.com/openai/human-eval/b9453e8f1865df0a0057a1383767caa400acfbcf/data/HumanEval.jsonl.gz) |
| `mbpp.jsonl` and `sanitized-mbpp.json` | Both files from the pinned MBPP source above |
| `quixbugs.zip` and `quixbugs.sha` | GitHub ZIP archive and full QuixBugs commit above |
| `pgexercises.zip` | GitHub ZIP archive at the PostgreSQL Exercises commit above |
| `exercism.json` | Object keyed by track repository name. Each value has `sha` and the `exercises` object from that revision's `config.json`. |

Exercism input revisions

```text
bash        529fc0d53c33076f3058862464a5ff696b9517a2
c           3d7fc1cf38c0c3236d8345f8d166c9cb767184f7
cpp         bb4cfcce36a8164db830a675937f9cc9898048b9
csharp      ffe4e413058923a518221e907cf360ec0433c139
elixir      6b35872e87378f6ce93eb81fbf299cf5f3b7597c
go          514d499c3d7ea7e9d03fc52fbe6774cbc6a5e0b3
java        ec90229f76b1d308e2a8cfa7ba822095d9dc93bb
javascript  ed04d5958be1d57da167bd978e271ed5895e89d5
kotlin      0eec019986c057619d034f9055b37f038d7be7a7
php         e99af4eb811b5e062d3a344101c2e0c6ffbef55b
python      455380b0db764b60387355d248690f402e4d98ed
r           f0e98996c64379f04fd4909b9b75c2e8989ece77
ruby        9c8127cd31142dc6e43565f27334939a62633c30
rust        9ec3e70e4e6dcce1ce9153a964a663fee58e4022
sqlite      4128e99ef731d08f2a89160de179cb652e11ccdf
swift       0e5bba8da35d614cf0ee28c23d7edcf28a49262d
typescript  73ab2c1b210431092f5a45683a96e2d3fb3012d1
```
