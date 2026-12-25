# Deliverables: the blog audit report

| File | Written by | Purpose |
|---|---|---|
| `blog-audit-report.md` | You | Findings, decisions and plan |
| `blog-audit.csv` | `finalize` step | One row per post with its decision. The working sheet |
| `redirects.csv` | `finalize` step | Old and new addresses for merged and removed posts |
| `04_summary.md` | `finalize` step | Counts behind the report |
| `02_summary.md`, `posts.csv`, `other-pages.csv` | `inventory` step | Every fact, before any decision |

Take every number from these files. Do not retype from memory, and do not add totals up by hand: the blog's total clicks, the change between the two periods and the share held by the top posts are under "Traffic" in `02_summary.md`.

The CSV files start with a byte-order mark, so that spreadsheet programs show accented letters correctly. To read one with a script, open it as `utf-8-sig`.

## blog-audit-report.md

```markdown
# Blog audit: [blog]

Crawled [date]. [N] posts. Search data: [the period as the user described it, compared with which period / none].
[The exports do not carry their dates. If the user did not say, write "dates not known" and list it under Open questions.]

[Only when there is no Search Console export:]
**This audit has no search data.** It cannot say which posts bring visitors, which are losing them, or which have none. The decisions below rest on the pages alone. Export the data (`references/search-console-export.md`) and run the audit again before removing anything.

[Only when traffic is unknown for some posts:]
**Traffic is not known for [n] of [N] posts**, because the export stopped at 1,000 rows. Not known does not mean none.

## Summary
| | |
|---|---|
| Posts | [N], of which [n] can appear in search |
| Clicks on posts in the period | [n], [up or down x%] |
| Share of clicks held by the top [n] posts | [x%] |
| Posts with no clicks | [n] |
| Posts to change | [n]: [refresh, expand, retitle, merge, remove counts] |

[Three or four sentences. What the blog lives on, what it is losing, and the one thing to do about it, in terms of what the blog is for.]

## What to do first
[The priority 1 posts, five at most. For each: what to do, why this one, and what in the post needs to change.]
1. **[Refresh] [title]** ([address]). [Clicks fell from x to y. The prices are from 2023 and the second product no longer exists. Replace both, add ...]

## Decisions
[One table per action with posts in it. Leave out empty ones. For keep, give the count and point to the sheet.]

### Refresh ([n])
| Post | Clicks | Change | Priority | Why |
|---|---|---|---|---|

### Expand ([n])
### Retitle ([n])
[Add a column with a suggested new title.]
### Merge ([n])
| Post | Into | Clicks | Why |
|---|---|---|---|
### Remove ([n])
| Post | Redirect to | Clicks | Links from other sites | Why |
|---|---|---|---|---|
### Review ([n])
[Who has to answer what.]
### Keep ([n])

## Posts on the same topic
[Each group: the posts, what joined them, and what was decided. Name the groups you looked at and left alone, and why.]

## Patterns across the blog
[Two to five findings about how the blog is run, not about single posts. Examples: no post since May shows a date. 34 of 80 posts are linked from no other post. Every post by one template lacks a description. Say what to change in the routine so the pattern stops.]

## Fixes
| Fix | Posts |
|---|---|
[From 04_summary.md. Name first the ones that share a cause and can be mended once, in the template.]

[Broken links in menus and footers, and addresses that no longer work but still get clicks or links.]

## How the numbers were made
[Pages read, and what was left out. Which exports, which dates, how many rows matched. How many posts you read in full. How many suggestions you changed. Any threshold you changed.]

## Limits
- Thresholds such as 300 words or 730 days are rules of thumb for picking posts to look at. They are not Google's rules.
- Clicks are from Google search only.
- Position is an average over all searches in the period.
- The crawl was made on [date] and does not run JavaScript.
- [Only the blog's folder was crawled, so links from the rest of the site are not counted.]
- [Links from other sites were not checked / come from the Top linked pages export.]
- [Posts with unknown traffic. Posts not read in full.]

## Open questions
- [Anything you assumed or could not settle.]

## Files
- `blog-audit.csv`: every post and its decision
- `redirects.csv`: redirects to set up
- `04_summary.md`: the counts
```

## Writing notes

- **Lead with what to do**, not with how many problems were found. A list of 300 flags is not a plan.
- **Give the reason with its number.** "Lost 170 of 420 clicks" tells more than "underperforming".
- **Do not promise a result.** Nobody can say how many clicks a refresh will bring back.
- **Use plain names.** "No post links to it", not `weakly_linked`.
- **Say "not known" when it is not known.** Never leave a blank that reads as zero.
- **Be careful with "duplicate".** It sounds like an offence. Say what is true: two posts answer the same question, and one of them would do.

## The columns of blog-audit.csv

| Column | Meaning |
|---|---|
| url, title | The post. The site's name is taken off the title |
| action, priority, note | Your decision |
| merge_into, redirect_to | Where the address should lead, for merge and remove |
| suggested, changed | The script's suggestion, and whether you changed it |
| clicks, impressions, ctr, position | The current period. CTR is a share: 0.044 is 4.4%. Old addresses that redirect to the post are added in |
| clicks_previous, clicks_change, clicks_change_pct | Against the earlier period. The last one is blank when the earlier period had no clicks |
| traffic_known | `false` means the numbers are missing, not zero |
| views, conversions | From the analytics export. Blank means not in the file |
| external_links, linking_sites | From the Top linked pages export. Blank means not in the file |
| published, last_touched, days_since_touched | Dates from the page's markup |
| words | Words in the main content |
| links_in | Crawled pages that link to it, menus and lists included |
| body_links_in | Pages, other than lists of posts, that link to it from inside their text |
| indexable | `false` when search engines are told to skip it |
| topic_group | Posts with the same mark look alike in topic |
| flags | Short names, explained in `method.md` |
| fixes | Repairs to make whatever the decision |

`posts.csv` has more: the reasons, headings, images, links out, reading ease, top queries and the first words of the text.
