# Interview Practice

Run `search-q "<JOB_LINK>"` in PowerShell to get up to five coding exercises for a role. A fresh SQLite catalog includes 2,776 questions across backend, frontend, systems, QA, data, SQL, and programming fundamentals. This includes 150 curated LeetCode links and exercises from Exercism, BigCodeBench, Google MBPP, OpenAI HumanEval, PostgreSQL Exercises, and QuixBugs. Seven sourced associations cover Amazon and Microsoft.

## Setup

Install Python 3.10 or later with SQLite JSON functions. In your usual PowerShell edition, run:

```powershell
& 'C:\Users\ammar\OneDrive\Desktop\AmmarBots\interview-practice\setup.ps1'
```

For a checkout in a different directory, run `./setup.ps1` from that checkout. Setup seeds a local database and installs `search-q` in the current session and that PowerShell edition's current-user profile. Re-running setup updates its own profile block. A shell started with `-NoProfile` can use `search-q.ps1` by absolute path.

```powershell
search-q "https://job-boards.greenhouse.io/savantbio/jobs/8162787"
search-q "https://job-boards.greenhouse.io/savantbio/jobs/8162787" --refresh --json
search-q "https://www.linkedin.com/jobs/view/1234" --file ".\description.txt" --employer "Actual employer"
Get-Content -Raw ".\description.txt" | search-q --text - --title "Backend Engineer"
search-q --title "QA Engineer" --text "Experience with Playwright and TypeScript is required."
```

If access fails or the posting is incomplete, use copied text or a local UTF-8/UTF-16 file. Include header lines such as `Role: Backend Engineer`, `Company: Acme`, and `Requirements:` when you have them. You may include the original URL with the text so it appears in the result. Local input is marked as user-supplied. `--employer` resolves recruiter listings and `--title` can supply a missing or ambiguous title.

`--json` emits one object. Successful output contains `posting`, `ranking`, and `questions`. Each question carries matching requirements, formats and languages, score components, and employer evidence with report links when available. Input failures return exit code 2 with `error` and `fallback` fields when using JSON. Terminal results include public URLs when available and the prompt for original or licensed exercises.

See the [live example and timings](docs/verification.md), [catalog extension guide](docs/catalog.md), and [source and licensing decisions](docs/sources.md).

## Frontend and QA practice

The [frontend and QA pack](data/frontend-qa.json) includes six frontend coding prompts based on H5BP and Microsoft assignments and ten hands-on Playwright prompts. Each entry includes acceptance checks and an upstream reference. Existing installations load the pack on their next command.

```powershell
search-q catalog list --tag playwright
search-q catalog list --tag flaky-tests --json
search-q catalog list --tag api-mocking --json
```

The [product search and pagination lab](exercises/product-catalog/README.md) includes a local Kaggle product fixture and runnable Playwright tests for empty results, simulated outages, and retries.

## Browse LeetCode questions

```powershell
search-q catalog list --source LeetCode
search-q catalog list --source LeetCode --tag sql
search-q catalog list --source LeetCode --json
```

These commands read the local catalog and show public question links. Open a link on LeetCode for the full prompt and judge. For adding your own links or requesting authorized bulk access, see [how to get more LeetCode questions](docs/catalog.md#add-public-leetcode-links).

### Add Codeforces

```powershell
search-q catalog refresh-codeforces
search-q catalog list --source Codeforces --tag number-theory
search-q catalog status
```

The refresh reads the official API's main problemset and acmsguru archive. On December 11, 2026, it added 10,892 distinct records after deduplication. The importer stores public links, topic tags, and available ratings in the local database. Search results and catalog listings label portable questions as **Language-flexible** and list the available languages when a source supplies separate tracks. See [counts, sources, and benchmark results](docs/exercise-bank.md).

## How it works

- The reader uses documented public Greenhouse, Lever, and Ashby APIs and a fallback for static HTML and JobPosting JSON-LD. It identifies stated facts with excerpts, records topic inferences separately, and keeps an unknown employer explicit.
- Ranking uses indexed skill lookups. Required and format matches set the relevance tier. The next comparison combines role strength with coverage of new skills and penalties for repeated primary topics. For a mixed SQL and programming role, the shortlist reserves room for both when the catalog has a match. Credible, recent reports from the hiring employer can resolve a close ranking, followed by preferred skills, language and difficulty fit, and stable ID. Reports for other employers are labeled and add no score.
- The default database is `%LOCALAPPDATA%\InterviewPractice\catalog.sqlite3`. Set `INTERVIEW_PRACTICE_DB` to an absolute file path for a separate catalog. The database stores the local catalog, fetched descriptions, parsed excerpts, and ranking results. A live verification is reusable for 12 hours, and `--refresh` checks the listing immediately. New posting content, catalog changes, or updated ranking code invalidate old rankings. A warm URL lookup reuses the last verified time, parsed job, and ranking. Searches use Python and SQLite without a model, question-bank crawl, or API key.
- The catalog is local. Specialized skill gaps and sparse company reports mean some roles will get fewer than five suggestions. The rules cover common English posting layouts and some Hebrew headings. JavaScript-only career sites, login walls, and unusual posting markup can require a text fallback.

Run the offline tests with `py -3 -m unittest discover -s tests -v`. Public postings can expire after verification. A model-assisted parser, additional ATS adapters, and a hosted service are future extensions.

Run `py -3 -m benchmarks.ranking --check` for the [15-posting ranking benchmark](benchmarks/README.md). It checks required-skill coverage, near-duplicates, and representative ranking regressions.

Run `py -3 -m benchmarks.live` for the [public posting benchmark](benchmarks/live-results.md). It uses the same scoring against real job descriptions and reports unavailable listings separately.

See the [qualification extraction benchmark](benchmarks/qualifications.md) for a before-and-after comparison on English and mixed Hebrew/English postings.
