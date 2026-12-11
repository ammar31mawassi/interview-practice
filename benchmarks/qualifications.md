# Qualification extraction benchmark

Checked December 11, 2026 using 12 public listings absent from the earlier 15-posting benchmark. Eight are primarily English and four are primarily Hebrew with English technical terms. The four Hebrew listings are from the same recruiting site. This measures the selected postings and does not establish performance across all Hebrew sites.

I labeled required and preferred technical skills from each posting, then compared the previous parser at `1b7446b` with the adapted parser against the same local snapshots. The qualification benchmark uses the existing ranker and catalog for both runs. A preferred skill counts only when extracted as preferred without also being marked required. Top-five coverage counts a labeled requirement when it is extracted as required and a recommended exercise covers it.

| Metric | Before | After |
| --- | ---: | ---: |
| Required skills correctly extracted | 38/55 (69.1%) | 55/55 (100%) |
| Preferred skills correctly extracted | 13/16 (81.3%) | 16/16 (100%) |
| Labeled preferred skills misclassified as required | 2 | 0 |
| Required skills covered in the top five | 37/55 (67.3%) | 54/55 (98.2%) |
| Near-duplicate pairs flagged | 0 | 0 |

| Public posting | Required extracted, before → after | Covered in top five, before → after |
| --- | ---: | ---: |
| [At-Bay Backend Engineer](https://job-boards.greenhouse.io/atbayjobs/jobs/6621630003) | 4 → 4 of 4 | 4 → 4 of 4 |
| [Monticello Software Engineer, Data](https://job-boards.greenhouse.io/monticelloam/jobs/4418765009) | 4 → 5 of 5 | 4 → 5 of 5 |
| [ID.me Frontend Engineer](https://job-boards.greenhouse.io/idme/jobs/7856370003) | 8 → 8 of 8 | 8 → 8 of 8 |
| [Forma.ai Staff Frontend Engineer](https://job-boards.greenhouse.io/formaaiinc/jobs/4489736005) | 7 → 7 of 7 | 7 → 7 of 7 |
| [INFUSE Lead Frontend and WordPress Developer](https://job-boards.greenhouse.io/infuse/jobs/4751780005) | 5 → 5 of 5 | 4 → 4 of 5 |
| [Pagaya AI Senior Backend Engineer](https://job-boards.greenhouse.io/pagayais/jobs/7981453003) | 2 → 3 of 3 | 2 → 3 of 3 |
| [Ebury Staff Fullstack Engineer](https://job-boards.greenhouse.io/ebury/jobs/5040939101) | 3 → 4 of 4 | 3 → 4 of 4 |
| [Aspenview QA Automation Specialist](https://job-boards.greenhouse.io/aspenviewtech/jobs/4442996009) | 4 → 4 of 4 | 4 → 4 of 4 |
| [Comblack Python Developer](https://comblack.co.il/careers/position-25558/) | 1 → 4 of 4 | 1 → 4 of 4 |
| [Comblack Python and GenAI Developer](https://comblack.co.il/careers/position-26092/) | 0 → 3 of 3 | 0 → 3 of 3 |
| [Comblack Backend and AI Developer](https://comblack.co.il/careers/position-25955/) | 0 → 4 of 4 | 0 → 4 of 4 |
| [Comblack QA](https://comblack.co.il/careers/position-26104/) | 0 → 4 of 4 | 0 → 4 of 4 |

The adaptation uses Job Hunt's approach to splitting inline headings, sentence and bullet boundaries, and qualification clauses. The implementation lives in `search-q` and uses the existing skill vocabulary and evidence model. It recognizes attached Hebrew prefixes and English technology names, keeps optional parentheticals from downgrading surrounding requirements, and stops parsing when the page enters a related-jobs section. The reader also preserves a trailing slash in HTTP redirects, which resolved redirect loops for the Hebrew listings. The [Job Hunt MIT notice](../docs/JOB-HUNT-LICENSE.txt) covers the adapted approach.

The remaining miss is PHP for the INFUSE role. The parser extracted PHP as required and the starter catalog has no PHP exercise. Unit fixtures cover flattened bilingual headings, clause-local preferences, and qualification boundaries. The original synthetic and 15-posting benchmarks were also checked for regressions.

```powershell
py -3 -m benchmarks.live --manifest benchmarks/qualification-postings.json
```

Use `--save-snapshot` with a new local file and `--snapshot` to replay the same text. The checked-in manifest holds URLs and labels, while the downloaded text stays local. A future live rerun may encounter closed or edited postings.
