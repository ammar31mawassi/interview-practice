# Public job posting benchmark

Verified 15 postings on December 11, 2026. The sample covers backend, frontend, QA, data, embedded software, distributed storage, and entry-level generalist engineering. Twelve postings came from Greenhouse, two from Ashby, and one from Lever. Four additional URLs were screened out because the reader could not retrieve a complete posting.

Before ranking, I labeled selected technical requirements from each posting. These labels exclude qualifications such as degrees and years of experience. An explicit choice of languages counts as one requirement. I replayed the same public posting snapshots against both revisions, then fetched the postings again against the updated implementation. The synthetic and live benchmarks use the same coverage and near-duplicate rules. A flag identifies a reviewed task family or substantial topic overlap. A zero count means the heuristic found no pairs.

| Benchmark | Required skills covered in the top five | Flagged pairs |
| --- | ---: | ---: |
| Synthetic benchmark | 73/74 (98.6%) | 0 |
| Public postings at `f66bda5` | 55/89 (61.8%) | 0 |
| Public postings after changes | 86/89 (96.6%) | 0 |

| Posting | Before | After |
| --- | ---: | ---: |
| [Savant Bio, backend data platform](https://job-boards.greenhouse.io/savantbio/jobs/8162787) | 4/4 | 4/4 |
| [Valtech, frontend](https://job-boards.greenhouse.io/valtech/jobs/5036466101) | 0/10 | 9/10 |
| [Newsweek, frontend](https://job-boards.greenhouse.io/newsweek/jobs/4731794006) | 8/9 | 9/9 |
| [Gridline, frontend](https://jobs.lever.co/gridline/2d6c2c20-5232-4228-be80-9e112c10cb14) | 3/3 | 3/3 |
| [Quo, web SDET](https://jobs.ashbyhq.com/quo/5fae1d50-08ca-45fa-8155-3c2b389db517/) | 5/5 | 5/5 |
| [Sift Stack, QA automation](https://jobs.ashbyhq.com/siftstack/7547d146-b268-4069-80b3-8879e4cd484f/) | 7/7 | 7/7 |
| [Ubiquiti, Python QA automation](https://job-boards.greenhouse.io/ubiquiti/jobs/4078002009) | 0/4 | 4/4 |
| [Cloudflare, data analyst](https://job-boards.greenhouse.io/cloudflare/jobs/8431131) | 4/8 | 7/8 |
| [Scalapay, credit risk data analyst](https://job-boards.greenhouse.io/scalapaysrl/jobs/5011578101) | 4/4 | 4/4 |
| [BaubleBar, analytics engineering](https://job-boards.greenhouse.io/baublebar/jobs/8303479) | 5/6 | 6/6 |
| [HELLBENDER, embedded Linux](https://job-boards.greenhouse.io/hellbenderinc/jobs/5224820008) | 4/5 | 4/5 |
| [Authentic, new-grad software engineer](https://job-boards.greenhouse.io/authenticinsurance/jobs/4114318009) | 3/5 | 5/5 |
| [Infinni, Java backend](https://job-boards.greenhouse.io/infinniinnovationssa/jobs/5016227101) | 7/8 | 8/8 |
| [Capco, QA automation](https://job-boards.greenhouse.io/capco/jobs/8420056) | 0/6 | 6/6 |
| [DoorDash, distributed caching](https://job-boards.greenhouse.io/doordashusa/jobs/8191134) | 1/5 | 5/5 |

The parser now handles real variants of qualification headings, HTML5, and prose that states SQL will be assessed. The ranker keeps optional languages from crowding out the required stack, gives uncovered required skills priority in the final two slots, and favors relevant data exercises when the posting explicitly requires SQL and data work. Three original exercises fill gaps in SQL CTEs, Python browser API contract testing, and Java profiling.

Remaining catalog gaps are headless CMS, Tableau, and embedded hardware interfaces such as SPI and I2C. The sample is mostly Greenhouse and includes postings used to diagnose the fixes, so the after score measures these cases and is not a held-out estimate.

## Rerun

```powershell
py -3 -m benchmarks.live
py -3 -m benchmarks.ranking --check
```

The live runner emits JSON with per-posting coverage, parser misses, catalog gaps, duplicate flags, exercise IDs, and fetch failures. Expired listings are reported and excluded from the current coverage denominator. The command returns a nonzero exit code if fewer than 12 postings can be read. For a paired comparison, use `--save-snapshot` with a new file outside the repository or under the ignored `local-data/` directory, then reuse that file with `--snapshot` and set `--as-of` to the same date. The repository contains URLs and labels only.
