# Deliverables

## internal-linking-plan.md

Write it for the person who owns the site. Take every number from `04_summary.md` or the sheets. Leave out a section that has nothing to say, except "Limits" and "Open questions".

**The link to start with** is the first row of `link-sheet.csv` whose `check` is empty. The sheet follows the order in which the tool lists the pages to plan: priority pages in the owner's order, then pages with impressions, most first, then the rest by reason.

**"Links to add"**: paste that section from `04_summary.md`. Then rewrite only the reason lines under each page, as one or two sentences with their figures. Do not retype sentences. Addresses may be shortened to paths.

```markdown
# Internal linking plan: [site]

[Date]. Pages read: [number], on [date]. Search Console: [which exports, and their period, or "no export"].

## Read this first

- **Start with this link:** on [page], in "[sentence]", link "[words]" to [page]. [One sentence on why.]
- [Links to add] links to add for [pages] pages, [new sentences] of them in a new sentence.
- [If the crawl stopped at its limit, say so here, and what it means for "no links".]

## The site's links in numbers

| | Pages |
|---|---|
| Pages that can be indexed | |
| No page links to them | |
| Rank 4 to 20 and have few links in the text | [or "not measured, no export"] |
| More than three clicks from the start page | |
| Have links, but cannot be reached from the start page | |
| Linked only with generic words | |

Median of links from the text to a page: [number].

[Two sentences on what stands out.]

## Links to add

### [Page]

[Why: each reason in one sentence, with its figure and what it rests on.]

| Link | From | Sentence | Words | New sentence | Place |
|---|---|---|---|---|---|
| | | | | | |

[The notes on single links, as they stand in `04_summary.md`.]

## Links to fix

[Counts by problem, from `links-to-fix.csv`. The few that matter most. Which nofollow links to ask about.]

## Pages left out, and why

| Page | Why |
|---|---|

## Pages not planned in this run

[How many, for which reasons, and the most important ones by name.]

## Also seen

[Optional. From "Also seen" in `04_summary.md`: addresses Google shows that answer an error or redirect, pages no sitemap names. Not link problems, and worth a look.]

## Since the last plan

[Only with an earlier run: how many links were added, which were not, and the figures then and now, side by side. No sentence says that a link caused a change.]

## Limits

- "No link" means no link from the pages that were read.
- Links that a script adds in the browser are not seen.
- Links in the text and in the template are told apart by a guess.
- Position 4 to 20, three clicks and the median are conventions of the trade, not Google's.
- Nothing here is a forecast.
- [What else could not be seen in this run.]

## Open questions

- [What you assumed because no answer came.]
- [Links that point to the wrong page, facts in a new sentence the owner has to confirm, nofollow links that may be there on purpose.]
```

In `04_summary.md` every link has an id. `t03-2` is the second place listed for page `t03`. `x1`, `x2` and so on are the entries of `extra_links`, in the order of the plan. Under the table of a page stand the notes on its links, and "Left out" with the places that were not taken and the reason, when the plan gives one.

## 02_links.md

What you read before the plan, and not a deliverable. Each page to plan has a table of places with one sentence each. Below it, "Other sentences" lists up to three more from the same places, with their proposed words. In `02_links.json` they stand under `others`.

## link-sheet.csv

One row for each link to add, in the order of the plan. The editor works down it and fills `done`.

| Column | What it holds |
|---|---|
| `no` | Running number |
| `to`, `to_title` | The page that gets the link |
| `reasons` | Why it needs links. Blank for a page that only you chose |
| `from`, `from_title` | The page to edit |
| `sentence`, `words` | The sentence, and the words in it to link |
| `new_sentence`, `place` | `yes` when the sentence has to be written into the page, and where |
| `check` | Cautions for this row, in plain words. The tool's finding |
| `note` | What was read or decided about this link. The plan's own words, and no answer to every caution |
| `to_top_search` | The search with the most impressions for the page that gets the link |
| `to_position`, `to_impressions` | The figures of that page in the Pages export |
| `to_text_links_now`, `to_depth` | Pages that link to it from their text, and clicks from the start page, before this plan |
| `from_clicks` | Clicks of the page to edit, from the Pages export, else summed over its known searches |
| `done` | Empty, for the editor |

## links-to-fix.csv

| Column | What it holds |
|---|---|
| `problem` | `to an error page`, `nofollow`, `no words`, `generic words` or `through a redirect` |
| `to`, `final` | The address as it is linked, and where it ends. `final` is blank when it goes in a circle |
| `words`, `place` | The link text, and `text` or `template`. One template link is often one change for the whole site |
| `pages`, `examples` | How many pages hold it, and up to three of them |
| `basis`, `fix` | What the row rests on, and what to do |

## page-inventory.csv

One row for every address found. A blank figure is unknown. It is not zero.

| Column | What it holds |
|---|---|
| `url`, `state`, `why` | The address, its state, and the cause when it is not `page` |
| `list_page` | `yes` for a numbered page of a list |
| `title` | The title |
| `depth` | Clicks from the start page |
| `text_links_in`, `template_links_in` | Pages that link to it from their text, and pages that do so only from the template |
| `nofollow_links_in` | Pages whose only links to it are not followed |
| `via_redirect` | Pages that reach it through a redirect |
| `text_links_out` | Different pages it links to from its text |
| `sitewide` | Whether at least half of the pages link to it. Blank below ten pages |
| `in_sitemap`, `found_in` | Whether a sitemap names it, and how it was found. `given` means from your lists or an export |
| `clicks`, `impressions`, `position` | From the Pages export |
| `top_search`, `top_search_position`, `top_search_impressions` | Its search with the most impressions |
| `google_internal_links`, `external_links`, `linking_sites` | From the Links report |
| `reasons` | Why it needs links |
| `target` | Its id in the plan |
| `decision`, `links_planned` | Filled by `finalize` |

The links to an address that redirects, or that names another page as the main one, are counted at the page where they end.

## changes.csv

Only with `--previous`. Two kinds of rows.

| Column | What it holds |
|---|---|
| `kind` | `link` for a link of the earlier plan, `page` for a page it was made for |
| `change` | For a link: `added`, `not added`, `source gone`, `destination gone` or `not read this time` |
| `to`, `from` | The two pages |
| `words_planned`, `words_now` | The words in the plan, and the words on the page now |
| `note` | The state of a page that is gone |
| `text_links_then`, `text_links_now` | For a page |
| `position_then`, `position_now`, `impressions_then`, `impressions_now` | For a page, when both runs had the figure |
