# Extend the catalog

Use UTF-8 JSON or CSV. Keep working files in `local-data/` or outside the checkout. Copy source text into a record only when redistribution is permitted. Review provenance and external links before importing.

```powershell
search-q catalog status
search-q catalog status --json
search-q catalog list --source LeetCode --tag sql
search-q catalog validate .\local-data\incoming.json
search-q catalog import .\local-data\incoming.json
search-q catalog validate .\local-data\corrections.csv --update
search-q catalog import .\local-data\corrections.csv --update
search-q catalog add-question .\local-data\question.json
search-q catalog add-association .\local-data\association.json
```

`validate` simulates the entire transaction and reports proposed actions or conflicts. Imports with conflicts roll back. Identical rows can be reapplied and do not duplicate questions or reports. `--update` lets a batch update a prior batch record by ID. To edit a seed or manually curated record, run the corresponding `add-*` command with `--update` and the complete canonical record. This preserves curated fields from batch overwrites. The last successful import is recorded even if the import was identical. A material change invalidates cached rankings.

Existing installs receive the expanded starter catalog the next time `search-q` opens the database. Conflicting local records are retained. `search-q catalog status --json` includes the affected IDs under `seed_conflicts` for review.

## Add public LeetCode links

1. Browse an official collection or a topic in the public problem list. Open the individual problem and confirm its title, difficulty, and public visibility. [Problemset](https://leetcode.com/problemset/), [Top Interview 150](https://leetcode.com/studyplan/top-interview-150/), [LeetCode 75](https://leetcode.com/studyplan/leetcode-75/), [SQL 50](https://leetcode.com/studyplan/top-sql-50/), [30 Days of JavaScript](https://leetcode.com/studyplan/30-days-of-javascript/).
2. Copy the individual `https://leetcode.com/problems/<slug>/` link, use `lc-<problem number>` when known, and add your own practice tags and one-sentence summary. Store the link and let the official site show the full statement. [LeetCode Terms of Service](https://leetcode.com/terms/).
3. Put a single JSON object in a file for `search-q catalog add-question <file>`, or prepare a CSV in the same format as [the LeetCode catalog expansion](../data/leetcode-expansion.csv). Run `search-q catalog validate <file.csv>` and then `search-q catalog import <file.csv>` for a reviewed batch.

If your goal is to share a collection on LeetCode, its official My List feature creates a shareable problem-list link. It is a collection on the site. [LeetCode My List help](https://support.leetcode.com/hc/en-us/articles/360013577094-How-to-use-My-List).

For an automated feed, bulk export, or permission to reproduce statements, request written authorization through LeetCode's support contact and specify the fields, storage, and reuse you need. I found no documented public catalog API, authorized bulk dataset, or official CSV export for problem content. The site's GraphQL endpoint and community wrappers are unofficial access paths. Premium adds on-site questions and company filtering under LeetCode's service terms. [Terms and contact](https://leetcode.com/terms/), [Premium help](https://support.leetcode.com/hc/en-us/articles/360011884094-What-will-I-get-with-a-premium-subscription), [Example community wrapper](https://github.com/noworneverev/leetcode-api).

## Questions

The manual command consumes a single object. Batch JSON is an array of objects that each have `kind: "question"` or `kind: "association"`. CSV uses the same field names with `kind` in the header. List fields in CSV use `|` separators. Use a blank CSV cell or JSON null for unknown nullable fields.

```json
{
  "id": "example-client-retry",
  "title": "Test Client Retry Behavior",
  "source": "Own exercise",
  "difficulty": "medium",
  "primary_topic": "test-automation",
  "topics": ["test-automation", "testing"],
  "skills": ["apis", "debugging"],
  "language_scope": "specific",
  "languages": ["python"],
  "runtimes": ["pytest"],
  "formats": ["take-home"],
  "url": null,
  "provenance": "Original exercise written for the local catalog.",
  "question_text": "Test a client that retries a timeout exactly once and surfaces the final error.",
  "license": "Original exercise",
  "attribution": "Local catalog contributor"
}
```

IDs are stable lowercase identifiers. `title`, `source`, `provenance`, `language_scope`, and a `primary_topic` included in `topics` are required. Difficulty accepts `easy`, `medium`, `hard`, or `unknown`. Language scope accepts `neutral`, `specific`, or `unknown`. Specific exercises require at least one language or runtime. See `practice/requirements.py` for tags searched by the parser. Imported bespoke tags are valid and can be picked up once a phrase is mapped to them. An optional `summary` should be your own wording. `question_text` requires attribution and a verified reuse license. LeetCode rows accept only a public problem URL and link metadata, with an original summary.

An exact canonical URL or normalized title within a source can identify duplicates. Use a shared `equivalent_key` only after checking the tasks are equivalent. Duplicate IDs found through a URL or equivalence match become aliases of the existing stable ID. Equivalent mirrors cannot overwrite canonical metadata through a regular import. A reviewed `add-question --update` with the shared key can promote a LeetCode link from a newly imported alias, or you can edit the canonical ID directly. A conflicting URL and ID is rejected for review.

Use `reference_url` for a tutorial, assignment, or documentation page that informed a prompt. Use `url` for the public page of the actual exercise. Multiple exercises can share a reference. To read the prompts for a specific topic in PowerShell, filter the JSON output.

```powershell
search-q catalog list --tag api-mocking --json |
    ConvertFrom-Json | Select-Object title, question_text, reference_url | Format-List
```

## Employer associations

```json
{
  "id": "local-example-company-fit",
  "question_id": "example-client-retry",
  "employer": "Example Company",
  "evidence_type": "inferred",
  "source_url": null,
  "report_date": null,
  "notes": "Practice suggestion based on the role's stated test-automation requirements."
}
```

Types are `employer-published`, `candidate-reported`, `inferred`, and `unknown`. Published examples and anecdotes require a supporting public link. Use the report publication date in `YYYY-MM-DD` format when known. Status lists reports older than 540 days and undated reports. Employer aliases for the seed are declared in `data/employer-aliases.json`. An association may use any known question ID or alias. Reports with the same canonical question, employer, and source URL are deduplicated.
