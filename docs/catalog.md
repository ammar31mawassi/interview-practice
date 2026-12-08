# Extend the catalog

Use UTF-8 JSON or CSV. Keep working files in `local-data/` or outside the checkout. Copy source text into a record only when redistribution is permitted. Review provenance and external links before importing.

```powershell
search-q catalog status
search-q catalog status --json
search-q catalog validate .\local-data\incoming.json
search-q catalog import .\local-data\incoming.json
search-q catalog validate .\local-data\corrections.csv --update
search-q catalog import .\local-data\corrections.csv --update
search-q catalog add-question .\local-data\question.json
search-q catalog add-association .\local-data\association.json
```

`validate` simulates the entire transaction and reports proposed actions or conflicts. Imports with conflicts roll back. Identical rows can be reapplied and do not duplicate questions or reports. `--update` lets a batch update a prior batch record by ID. To edit a seed or manually curated record, run the corresponding `add-*` command with `--update` and the complete canonical record. This preserves curated fields from batch overwrites. The last successful import is recorded even if the import was identical. A material change invalidates cached rankings.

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
