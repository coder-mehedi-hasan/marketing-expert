# Deliverables

## keyword-research.md

Write it for the person who owns the site. Take every number from `04_summary.md` or the sheets, and name its source. Leave out a section that has nothing to say, except "Limits" and "Open questions".

```markdown
# Keyword research: [site], [subject]

[Date]. Seeds: [seeds]. Language and country: [..]. Search Console period: [..]. Keyword Planner settings: [place, language, months, or "no file"].

## Start here

1. **[Page]** for "[main keyword]". [One sentence on why: where it stands, with the figure and its source.] First step: [action].
2. ...
3. ...

## The list at a glance

| | Count |
|---|---|
| Keywords found | |
| Without brand: at the top or on page one | |
| Without brand: close behind page one | |
| Without brand: not seen | |
| Targets: improve, new, keep | |
| Left out | |

[Two or three sentences on what stands out.]

## Keyword map

| Priority | Page | Main keyword | Supporting keywords | Monthly searches (Google Ads) | Impressions | Position | Brief |
|---|---|---|---|---|---|---|---|

## Pages to improve

### [Page]: "[main keyword]"

- Where it stands: [position, impressions, clicks]
- What holds the first places: [what was seen, with the date, or "not looked at"]
- What to do: [first step, then what the brief adds]
- Other page: [the competing page and what happens to it, or leave the line out]

## Pages to build

### "[main keyword]"

- Why a new page: [what was looked for and not found]
- Evidence: [figures with their source, kinds of source, footing here and in the broader family]
- What holds the first places: [..]
- First step: [..]

## Left out, and why

| What | Why |
|---|---|
| [left out by an exclude rule, skipped target, later target] | [reason] |

[Strong keywords without a place, each with a reason.]

## What the figures are

[One line for each source used: what it counts, and what it cannot show.]

## Since the last research

[Only with an earlier run: what moved, from changes.csv.]

## Limits

- No difficulty score: no free source gives one. Footing and the results page stand in for it.
- [What was missing: Keyword Planner, Search Console, page exports, a results page.]
- [Pages not read, a file at 1,000 rows, a language without word lists.]
- Families and levels are rules of thumb, and nothing here is a forecast.

## Open questions

- [What you assumed because no answer came.]
- [What only the user can decide.]

Run this again [date, about 90 days after the first page went live] with `--previous [this folder]`.
```

Up to five pages get a short section each, as above. With more, write one line per page, and let the briefs hold the detail. The table "The list in numbers" in `04_summary.md` has the counts for "The list at a glance".

## The brief

`finalize` writes one for each `new` and `improve` target, numbered by priority:

1. The page and the main keyword, with priority, page type, intent, fit and the first step
2. The keywords, with Google Ads monthly searches, impressions, clicks, position and state
3. Where the site stands: the page shown now, a competing page, the words on the page, the footing of this page's searches and of the broader family, and where other searches of the family went
4. What holds the first places now, as you noted it
5. Questions in this family, 10 at most
6. Peak months, when there are any
7. What the figures cannot show
8. How to tell whether it worked, with a line for the day it went live

Your words appear in it: `first_step`, `note`, `page_type`, `serp`. To change a brief, change the plan and run `finalize` again.

## The sheets

All are CSV files with a header row, in UTF-8. Several values in one cell are separated by semicolons. An empty cell means that no source gave a value. It never means zero.

### keyword-map.csv

One row for each keyword of a `new`, `improve` or `keep` target, in target order.

| Column | Meaning |
|---|---|
| `target`, `label`, `decision`, `priority` | The target it belongs to |
| `page`, `page_type` | The page to aim at, or "new page" with the proposed address |
| `role` | `primary` or `support` |
| `keyword_id`, `keyword` | The keyword |
| `intent` | The intent of the target, as decided in the plan |
| `intent_by_words` | The script's guess for this keyword |
| `ads_low`, `ads_high` | Keyword Planner's monthly searches. Equal when the file held one figure |
| `gsc_impressions`, `gsc_clicks`, `gsc_position`, `state` | The site's own figures on Google |
| `page_shown_now`, `is_target_page` | The page Google shows, and whether it is the one to aim at |
| `demand` | Level within this list |

### targets.csv

One row for each target of every decision.

| Column | Meaning |
|---|---|
| `order`, `target`, `label`, `decision`, `fit`, `priority`, `page`, `page_type`, `intent`, `primary` | As decided |
| `supports` | How many supporting keywords |
| `merge_into` | For a merged target |
| `about_seed` | "yes" when the family is about one of the seeds, "no" when it only came from the files |
| `keywords` to `highest_ads_keyword` | The figures of the keywords the target ends with. `method.md` says which those are |
| `footing`, `parent_footing` | Footing of those keywords, and of the next broader family |
| `results_page_looked_at` | The date, or "not looked" |
| `first_step`, `note`, `brief` | Your words, and the file |

### keyword-sheet.csv and keywords.csv

Every keyword with every figure. `keyword-sheet.csv` adds what became of it.

| Column | Meaning |
|---|---|
| `status`, `target`, `status_note` | `primary`, `support`, `excluded`, `skipped`, `later`, `brand` or `not placed`, with the target and the reason. For "not placed" the note says whether the family is in the plan, is outside it, or the keyword stands alone |
| `spellings`, `seed`, `family`, `intent`, `demand`, `kinds` | See `method.md` |
| `also_fits` | Other families it fits equally well |
| `ads_low` to `ads_peak_months` | Keyword Planner. `ads_spellings` says how many spellings had a figure |
| `other_volumes` | Other sheets, each with its label and figure: `sheet "bing": 9,200` |
| `gsc_impressions` to `gsc_counted_by` | Search Console. `gsc_ctr` is clicks divided by impressions, worked out here |
| `state`, `current_page`, `competing_page` | Where the site stands |
| `candidate_page`, `candidate_by` | A page found by its words, and where the words stood |
| `in_title`, `in_h1`, `in_address` | Whether all words of the keyword stand there, on the current or candidate page |
| `bing_impressions`, `bing_clicks`, `bing_position` | The site's own figures on Bing |
| `suggested_for`, `trends`, `lists` | Where else it was seen. "top under 1" is Google's "<1" in Trends |

### Files of the earlier steps

- `collected.csv`: what step 1 found, before the site was read.
- `for-keyword-planner.csv`: the list to upload.
- `families.csv`: every family with its evidence, suggestion and reasons, whether it is about a seed (`about_seed`), whether it is in the plan, and the ids of its broader family (`parent`) and its narrower ones (`narrower`).
- `changes.csv`: with `--previous`, each earlier target then and now.
