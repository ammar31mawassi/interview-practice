# Verification

Checked on December 8, 2026 from `C:\Users\ammar\OneDrive\Desktop\AmmarBots`, outside the checkout, using the installed PowerShell command.

## Expanded catalog

The installed upgrade returned 329 unique question IDs. Filtering the local list returned 150 LeetCode records, including 31 tagged SQL, and the unfiltered list included 159 Exercism records. The offline suite verifies unique URLs and equivalence keys, absence of LeetCode statements, and preservation of local edits during upgrades. Each new Exercism exercise directory was matched to its upstream track configuration and pinned Git tree. Representative new LeetCode links were checked against their public problem pages. [Capital Gain/Loss](https://leetcode.com/problems/capital-gainloss/), [Insert Delete GetRandom O(1)](https://leetcode.com/problems/insert-delete-getrandom-o1/), [Cache With Time Limit](https://leetcode.com/problems/cache-with-time-limit/), [Longest Common Subsequence](https://leetcode.com/problems/longest-common-subsequence/).

Rechecked live Greenhouse backend, frontend, data, and systems postings plus the Ashby QA posting after installing the expansion. All five repeat calls hit the ranking cache. The updated Savant Bio shortlist contains two Python pipeline exercises, Combine Two Tables, the [Exercism Python REST API exercise](https://github.com/exercism/python/tree/9cdb9ea4b19ab2124a3b78b473eb356173d2a3d9/exercises/practice/rest-api), and the cursor-pagination exercise. The Linqia posting returned Python REST API practice and [Managers with at Least 5 Direct Reports](https://leetcode.com/problems/managers-with-at-least-5-direct-reports/) for SQL.

## Original release

## Live example

[Backend Engineer — Data Platform at Savant Bio](https://job-boards.greenhouse.io/savantbio/jobs/8162787) was verified live at 20:53 Israel time. The listing calls for Python, SQL, production backend work, and pipeline orchestration. It did not state an interview format. The results had no employer-specific evidence.

| Rank | Exercise | Difficulty | Why it ranked |
| --- | --- | --- | --- |
| 1 | Resume a Failed Batch Import | Hard | Direct match for Python, backend services, and production data pipelines. Checkpointing and safe retries also match work described in the posting. Original prompt included. |
| 2 | Validate and Deduplicate an Event Feed | Medium | Practices Python ingestion, data quality, and validation behavior. Original prompt included. |
| 3 | Build a Cursor-Paginated Endpoint | Medium | Covers the required backend work and the API and data-model design responsibilities. Original prompt included. |
| 4 | Combine Two Tables | Easy | Direct SQL practice, with a join that retains unmatched records. [LeetCode](https://leetcode.com/problems/combine-two-tables/) |
| 5 | Implement a Concurrent Rate Limiter | Hard | Adds API reliability and concurrency practice for the backend component of the role. Original prompt included. |

## Public posting checks

Cold timings below include a live read. Warm timings include PowerShell and Python startup, SQLite reads, and output, with no live posting or model request. They are single-run measurements on this machine. The Savant Bio row measures the final example after requirement-heading tuning.

| Public posting | Reader and observed fit | Cold | Warm |
| --- | --- | ---: | ---: |
| [Linqia Backend Engineer](https://job-boards.greenhouse.io/linqia/jobs/8966176002) | Greenhouse. Python exercise, SQL exercise, and API practice. | 1.22 s | 0.46 s |
| [Gridline Frontend Engineer](https://jobs.lever.co/gridline/2d6c2c20-5232-4228-be80-9e112c10cb14) | Lever. TypeScript, React, and browser-focused exercises. | 3.20 s | 0.37 s |
| [Sift Stack QA Automation](https://jobs.ashbyhq.com/siftstack/7547d146-b268-4069-80b3-8879e4cd484f/) | Ashby. Browser automation, flaky-test debugging, and a unit-test exercise. | 2.94 s | 0.43 s |
| [HELLBENDER Embedded Linux](https://job-boards.greenhouse.io/hellbenderinc/jobs/5224820008) | Greenhouse. Binary decoding, Linux debugging, and memory. | 1.20 s | 0.49 s |
| [Savant Bio Data Platform](https://job-boards.greenhouse.io/savantbio/jobs/8162787) | Greenhouse. Python pipeline exercises, SQL and API reliability. | 1.00 s | 0.40 s |
| [Amazon Software Dev Engineer II, Prime Air](https://www.amazon.jobs/en/jobs/10617989/software-dev-engineer-ii-prime-air) | Public HTML. C++ embedded and concurrency tasks ahead of LRU Cache, which shows two Amazon anecdotes and a Microsoft variant. | 2.65 s | 0.55 s |

Opened the recommendation pages for [Combine Two Tables](https://leetcode.com/problems/combine-two-tables/), [Consecutive Numbers](https://leetcode.com/problems/consecutive-numbers/), [Debounce](https://leetcode.com/problems/debounce/), and [LRU Cache](https://leetcode.com/problems/lru-cache/). Also checked the [licensed Exercism instructions](https://raw.githubusercontent.com/exercism/python/bfad7ef55e18c905eab2777eb1022cde4317ba10/exercises/concept/inventory-management/.docs/instructions.md) and the report links listed in the [source notes](sources.md). Original prompts have no public exercise URL.

A LinkedIn URL returned the access fallback. Passing a pasted description through PowerShell with `--text -` and an employer override returned user-supplied results. A local file returned the licensed Exercism exercise with attribution. The offline fixtures cover an unidentified employer, a mixed SQL and programming role, a low-quality off-topic company association, expired and partial listings, JSON-LD, and the documented ATS readers. They also verify that warm searches skip the network, parser, and ranker, and that a posting refresh, a catalog update, or a ranking logic change recomputes the ranking.

Ran the CSV preview and import commands using a temporary catalog. Reapplying the same CSV marked the record unchanged and kept a single row. Ran setup twice and verified it left a single profile block with identical file contents after the second run.
