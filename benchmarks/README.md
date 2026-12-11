# Ranking benchmark

From the project directory, run the offline benchmark with Python:

```powershell
py -3 -m benchmarks.ranking
py -3 -m benchmarks.ranking --json
py -3 -m benchmarks.ranking --check
```

The 15 synthetic job postings are representative fixtures, with manually labeled skills. They cover backend, frontend, QA, data, embedded, systems design, and general algorithms. The suite includes an out-of-catalog control and a synthetic weak company association attached to an off-topic problem. It seeds a temporary SQLite database, runs the production parser and ranker, and fixes the evidence date to December 11, 2026. It uses no network, model, or personal catalog.

Coverage counts a labeled skill once when the parser identifies it as required and at least one recommendation in the top five carries that tag. A language-neutral coding exercise can count for a single required language when the ranker explicitly recommends that language and the exercise matches a role requirement. The report distinguishes parser misses from recognized skills missing from the shortlist. The out-of-catalog control has a gold skill and remains in the denominator.

Near-duplicate flags identify reviewed task families and pairs sharing a primary topic and strongly overlapping specific topic tags. They are heuristics. Distinct exercises may share a pattern, and untagged variants may escape detection. The gate also checks the first recommendation for the accessibility case, the expected system design format, the weak company evidence case, and zero results for the unsupported role.

| Metric | Baseline at `b9489a3` | After changes |
| --- | ---: | ---: |
| Labeled required skills covered | 69/74 (93.2%) | 73/74 (98.6%) |
| Near-duplicate pairs flagged | 1 | 0 |
| Off-topic recommendation from weak company evidence | 0 | 0 |

The parser now recognizes plural aggregations, stacks, and trees. The shortlist gives more weight to newly covered required skills and penalizes repeated, closely related topics. The two overlapping responsive-layout tasks in the accessibility shortlist now give way to an additional keyboard-interaction exercise. The system design shortlist explicitly suggests Java for compatible language-neutral coding practice.

The 14 supported postings now cover all 73 labeled skills. The optical packaging control correctly returns no exercises. The benchmark measures behavior on these fixtures. It does not estimate relevance across all live postings.
