# Deliverables

## topic-cluster-map.md

Write it for the person who owns the site. Take every number from `04_summary.md` or the sheets, and name its source. Leave out a section that has nothing to say, except "Limits" and "Open questions".

```markdown
# Topic cluster map: [site]

[Date]. List: [where it came from, number of searches]. Search Console period: [.. or "no export"]. Pages: [how many were read, and how].

## Start here

1. **[Page]** for "[main keyword]". [One sentence on why: where it stands, with the figure and its source.] First step: [action].
2. ...
3. ...

## The map at a glance

**[Topic]** ([diagram and details](topics/01-label.md))

- [Hub page]: [searches], [coverage]
  - [Page]: [searches], [coverage]
  - [New page]: [searches], [coverage]

[Two or three sentences on what stands out: a topic without a hub, a gap in the middle of a strong topic.]

## [Topic]

- **Hub**: [page, and why this one]
- **Pages to improve**: [page, main keyword, position, first step]
- **Pages to build**: [main keyword, what was looked for and not found, the evidence for it]
- **Links to add or fix**: [the few that matter most, with a suggested anchor]
- **Folded together**: [which searches now share a page, and on what evidence]

## What the grouping rests on

| Evidence | Clusters |
|---|---|
| Results lists, with their source | |
| The page Google shows for this site | |
| Put together in the plan, by meaning | |
| Words alone | |

[Where the plan goes against a results list, and why.]

## Left out, and why

| What | Why |
|---|---|
| [excluded searches, topics that are off, skipped and later clusters] | [reason] |

## What the figures are

[One line for each source used: what it counts, and what it cannot show.]

## Since the last map

[Only with an earlier run: what moved and which links were added, from changes.csv.]

## Limits

- The grouping compares words, except where the table above says otherwise.
- "Topic cluster" and "hub" are ways of planning. No page of Google's read for this tool says that linking the pages of one subject improves their ranking.
- No difficulty score, and no sum of monthly searches.
- [What was missing: Search Console, page exports, Keyword Planner, results pages.]
- [Pages not read, a crawl that was cut short.]
- Nothing here is a forecast.

## Open questions

- [What you assumed because no answer came.]
- [What only the user can decide.]

Run this again [date, about 90 days after the first change went live] with `--previous [this folder]`.
```

Up to five topics get a section each. With more, write one line per topic and let the sheets hold the detail. Count the table "What the grouping rests on" from the column `grouped_by` in `clusters.csv`, over the clusters that are pages. Count each page once, by its strongest evidence, in the order of the table:

1. "results: one page" or "results: related". Not "apart", which speaks against a grouping.
2. "same page shown".
3. "merged in the plan", "moved here in the plan" or "chosen in the plan".
4. "words" and nothing else.

A list or a shown page counts only when the plan joined the two clusters it speaks about. If they stayed two pages, it is no evidence for the grouping of either.

## The topic sheet

`finalize` writes one for each topic that is not off and has a page:

1. Fit and hub.
2. The map as a Mermaid diagram. A solid arrow is a link in the hub's text today, a dotted one is on the list to add. A page to build has a dashed frame.
3. Pages, the hub first, then by priority.
4. Searches per page, the first 8 of each.
5. Links to add or fix, and those left out on purpose.
6. Joined with other pages, with the number of keywords, left for later, skipped.
7. What was looked up: one entry for each search, with the list and what the plan says was seen.
8. What the figures cannot show.
9. How to tell whether it worked.

Many Markdown viewers draw Mermaid blocks. Where the user's does not, paste the block or `cluster-map.mmd` into a Mermaid editor. A public editor sees the labels.

## The sheets

All CSV files are UTF-8 with a header row. A text that begins with `=`, `+`, `-` or `@` has an apostrophe in front, so that a spreadsheet does not run it as a formula. The apostrophe is not part of the search. An empty cell means "no figure" or "does not apply", never zero. Several values in one cell are separated by "; ".

**Columns that return in several sheets**

| Column | Meaning |
|---|---|
| `monthly_low`, `monthly_high`, `monthly_sheet` | The monthly figure and its sheet. `google-ads` is Google's own |
| `gsc_impressions`, `gsc_clicks`, `gsc_position` | Search Console. Added over a cluster, except the position |
| `best_position`, `on_page_one` | The best position with 10 or more impressions, and how many searches stand at 10.0 or better |
| `highest_monthly_...` | The highest monthly figure in the cluster, its sheet and its keyword. Never a sum |
| `kinds` | The kinds of source |
| `demand` | high, medium, low or unknown, within this list |
| `coverage` | See `method.md` |
| `grouped_by` | The evidence of the grouping, in words |
| `results_day`, `results_source` | The results list that was compared |

**From measure**

| File | One row for each | Beside the figures |
|---|---|---|
| `clusters.csv` | cluster | parent, `in_plan`, `suggested`, `because`, page and `page_by`, anchor, intents, `mixed_intent`, `fold_hint`, `pages_split`, `keyword_ids` |
| `keywords.csv` | keyword | cluster, `also_fits`, intent, state, `current_page`, `competing_page`, the decision of the research |
| `links.csv` | direction between hub and page | state, anchors, note, `links_from_topic` and `links_in_site`: how many pages of the topic, and of the pages read, link to the page in `to` |
| `to-look-up.csv` | search worth looking up | `compare_with`, reason |
| `results.template.csv` | place on a results page | to fill in |
| `changes.csv` | page or link of the earlier map | then and now, and `note_now` for a link. `kind` says cluster or link. `planned_page_exists` can say `found:` and an address |

**From finalize**

| File | One row for each | Beside the figures |
|---|---|---|
| `cluster-map.csv` | keyword on a page | page, `role` (main or other), the page's `intent` and `intent_by_words`, `page_shown_now`, `is_cluster_page`, `came_by` |
| `clusters.csv` | cluster | decision, `merged_into`, priority, page, main keyword, first step, note. It replaces the file of `measure` |
| `topics.csv` | topic | fit, hub, pages by decision, clusters by coverage, links by state, sheet |
| `keyword-sheet.csv` | keyword | `status`, `status_note`, the topic and cluster it ends in |
| `links-to-add.csv` | link to add, or to fix when `state_now` is `in the text` | state now, suggested anchor, and a note that says what to change |

`decision` in `clusters.csv` also knows `not decided` (outside the plan), `topic off` and `emptied` (every keyword was excluded or moved away). "Joined with other pages" in `04_summary.md` says where the keywords of merged and emptied clusters went. A merged cluster holds 0 keywords, because they count where they went.
