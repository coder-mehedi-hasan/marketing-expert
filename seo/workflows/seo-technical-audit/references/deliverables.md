# Files and the report template

## The run folder

| File | Made by | What it is |
|---|---|---|
| `01_crawl.json`, `pages.csv`, `links.csv`, `sitemap-urls.csv` | `crawl` | What the crawler saw |
| `02_speed.json`, `speed.csv` | `speed` (optional) | Speed figures for sample pages |
| `03_findings.json`, `03_findings.md` | `checks` | Every finding with counts, examples and its basis |
| `issue-urls.csv` | `checks` | One row for each address of each finding |
| `indexability.csv` | `checks` | One row for each fetched address: can it be indexed, and if not, why |
| `redirects.csv` | `checks` | Every redirect with its hops and its end |
| `broken-links.csv` | `checks` | One row for each page that carries a broken link or file |
| `hreflang.csv` | `checks` | Every language tag. Only when the site uses hreflang |
| `changes.csv` | `checks --previous` | What is new, fixed, still there or not seen |
| `03_plan.template.json` | `checks` | The form for the decisions |
| `03_plan.json` | you | The filled form |
| `04_audit.json`, `04_summary.md` | `finalize` | The checked plan, joined to the findings |
| `fix-list.csv` | `finalize` | One row for each job, in order |
| `fix-urls.csv` | `finalize` | One row for each address to fix, without those that are on purpose |
| `technical-seo-audit.md` | you | The report, from the template below |

## Columns

| File | Columns |
|---|---|
| `issue-urls.csv` | check, level, url, detail, page (the first page that carries the problem), section, status, clicks, impressions, change (only with `--previous`) |
| `indexability.csv` | url, status, indexable, reasons, canonical, canonical_status, meta_robots, x_robots, googlebot_allowed, in_sitemap, inlinks, depth, title, words, clicks, impressions |
| `redirects.csv` | start_url, hops, path (every hop with its status), final_url, final_status, kind, linked_from, in_sitemap |
| `broken-links.csv` | source_page, target, status, anchor_text, kind (page, image, script, stylesheet, external) |
| `hreflang.csv` | page, code, target, method, valid, target_status, returns |
| `changes.csv` | check, level, url, change, detail, page |
| `speed.csv` | url, strategy, why_picked, lab_score, lcp, cls, tbt, fcp, speed_index, field_of (page or whole site), field_lcp, field_lcp_category, field_inp, field_inp_category, field_cls, field_cls_category, error |
| `fix-list.csv` | priority, owner, id, title, level, count, unit, pages_affected, clicks, why, fix, example_1, example_2, example_3, basis, source, note |
| `fix-urls.csv` | priority, owner, id, level, url, detail, page, clicks |

An empty cell means not known or not checked. It never means zero. In `fix-list.csv`, `pages_affected` says "whole site" for a finding that is not tied to pages, and its `clicks` stay empty. For duplicates each `example` column holds one group: up to four of its pages and what they share.

## Template: `technical-seo-audit.md`

Fill in every section. Leave out the ones marked "only with" when they do not apply. Take every number from `04_summary.md`, `03_findings.md` or the CSV files. Text in brackets tells you what to write: replace it.

```markdown
# Technical SEO audit: [https://example.com], [date of the crawl]

## Do first

[Three actions at most, each in one or two sentences: what to do, on which pages, who does it, and why it comes first. If nothing is urgent, say so.]

## The site at a glance

| | |
|---|---|
| Addresses read | [number, and whether the page limit was reached] |
| HTML pages that work | [number] |
| Pages that can be indexed | [number: this is what the pages ask for, not what Google has indexed] |
| Pages with no blocker and no problem | [x of y (z%)] |
| Blockers, problems | [number of findings of each level] |
| Clicks in the export | [the total from the export line under "What this rests on", and the period as the user gave it, because a Pages export carries no dates. Or "no Search Console export was given"] |

[Two or three sentences: what state the site is in, in plain words.]

## What stops pages from being found or indexed

[Findings from robots.txt, noindex, broken canonicals, server errors and pages that need JavaScript. For each: what it is, how many pages, one example, what to do, and the basis in brackets, such as (documented by Google) or (rule of thumb). If there are none, say what was checked.]

## Broken links and redirects

[Same form. Name the targets that many pages link to. Point to broken-links.csv and redirects.csv for the rest.]

## Duplicates and canonicals

[Same form. Group by cause.]

## Sitemaps and robots.txt

[Same form.]

## Page tags, by template

| Kind of page | What is missing or wrong | Pages | One change that fixes it |
|---|---|---|---|

## Other languages

[Only with hreflang.]

## Speed

[Response time, large files, and the speed test if it was run. Say which figures are lab figures and which come from real visitors. If the test was not run, say so.]

## Left as it is, on purpose

[What was called intended, and why. This saves the next person the question.]

## Questions for you

[The findings decided "ask", each as one question that can be answered with a sentence.]

## The fix list

| Priority | What | Where | Who | Why |
|---|---|---|---|---|

[Full list: fix-list.csv. Every address: fix-urls.csv.]

## Since the last audit

[Only with a comparison: the date of the earlier audit, how many addresses are fixed, still there, new and not seen, and what got better or worse.]

## How this audit was made

[The start address, the date, how many pages, whether robots.txt was obeyed, whether images and outside links were checked, whether an export and a speed test were used, and how many example pages you opened yourself.]

## Limits

- The crawl is one moment, from one place, with one user agent. It does not run JavaScript, and it does not compare the phone version with the desktop version.
- "Can be indexed" is what the page asks for. Which pages Google has indexed stands only in Search Console.
- Only identical texts are found as duplicates.
- [The page limit, pages left out because of robots.txt, checks that did not run and why.]
- Statements marked "rule of thumb" are habits of the trade, not rules of a search engine.
- Nobody can promise what a fix does to rankings or clicks.

## Open questions

[What you assumed because no answer came.]

## Next audit

[When: after the fixes are live, or before the next large change. The command with --previous and the name of this run folder.]
```

## Writing the report

- Write for the person who will do the work. A shop owner in a site builder needs "in the page settings", a developer needs the template and the file.
- One cause, one entry. If http links, http canonicals and wrong sitemap entries come from one setting, write it once and name all three.
- Keep the basis next to the claim. The reader should see which points are rules and which are habits.
- Do not paste long lists of addresses into the report. Name one to three examples and the CSV file.
