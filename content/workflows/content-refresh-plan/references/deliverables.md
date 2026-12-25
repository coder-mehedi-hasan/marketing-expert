# Deliverables

| File | Made by | Who it is for |
|---|---|---|
| `content-refresh-plan.md` | You | The person who decides |
| `briefs/NN-page-name.md` | `finalize` | The writer. One page each |
| `refresh-plan.csv` | `finalize` | Whoever runs the schedule and compares the numbers later |
| `04_summary.md` | `finalize` | You, as the source for the report |
| `02_facts.md`, `pages.csv`, `queries.csv`, `candidates.csv` | `read` and `candidates` | Anyone who wants to check a finding |

The sheets open in any spreadsheet program. A script should read them as `utf-8-sig`.

## content-refresh-plan.md

Keep it to about two pages. The detail lives in the briefs. Take each number from `04_summary.md` or `refresh-plan.csv`, and leave out a section that has nothing in it, apart from the last two.

```markdown
# Content refresh plan: [site]

Made on [date]. Search data: [period], compared with [previous period] and [the same months last year / no figures from last year].
[If the user did not give the dates, write "dates not given" and list it under Open questions.]

[Only if it applies, one line each, from "Read this first" in 04_summary.md:]
**[For example: no figures from last year were given, so some of these falls may be the season.]**

## Do first
[Three items at most, the cheapest and most urgent, whoever has to do them. Take them from: small repairs (minutes), pages to investigate that lost clicks (a question to one person), and the first pages of week 1. Give the reason in numbers, and say who can do it.]
1. [Ask (who) whether noindex on (page) was meant. It went from (n) clicks to none.]
2. [Mend the broken link in (page). It needs no brief.]
3. [Start the brief for (page).]

## This week
1. **[Action]: [page title]** ([address]), about [n] hours. [What happened to it, in one sentence with numbers. What to change, in one sentence.] Brief: `briefs/01-[name].md`
[Only the pages of week 1. If one is already under "Do first", keep its line there short and give the detail here.]

## What we found
[Three or four sentences. How many pages lost clicks and what lay behind it: position, season, title, a technical fault. Which finding matters most, given what the pages are for.]

| | |
|---|---|
| Pages looked at | [n] |
| Pages read | [n] |
| Pages with work | [n]: [counts by action] |
| Clicks lost on those pages (between the two periods, or against last year for a page that fades slowly) | [n] |
| Hours planned | [n], over [n] weeks at [n] hours a week |

Clicks lost are what these pages lost. They are not a promise of what comes back.

## Schedule
| Week | Page | Action | Hours | What happened | Look again on |
|---|---|---|---|---|---|

## Not a content problem
[Pages to investigate, with the clicks now and before from 04_summary.md. For each: what is in the way, who can answer, and what happens after each answer. One already under "Do first" needs only the last part.]

## Leave these alone
[Two groups, as in 04_summary.md: the pages that were read and left, and the strong or rising pages that step 1 never picked. One reason each. This list saves work, so do not cut it.]

## Small repairs
[Pages without a brief that have a broken or moved link in their text, with the link, from "Small repairs" in 04_summary.md. These can be done today.]

## How to tell whether it worked
On the date in the last column, export the same report again with a period of the same length that starts after the change. Set it beside the baseline in `refresh-plan.csv`.
- Look at position and at the single searches first, then at clicks.
- One page going up or down proves little. Look at the refreshed pages together, beside pages that nobody touched.
- If a page has not moved after two such periods, this was the wrong fix. Go back to the question of what happened, instead of refreshing it again.

## Limits
- The plan does not see rival pages or what the results page looks like. [Or: The results for [searches] were looked at on [date], from [place].]
- It has no search volumes. Impressions of the site's own pages stand in for demand.
- It compares [two / three] periods and does not know the pages' whole history.
- Hours are estimates.
- [Pages whose searches were not exported, pages that could not be read, a full export of 1,000 rows, changed thresholds.]

## Open questions
- [Everything you assumed because no answer came.]
- [What only the user can settle: whether a product is still sold, whether noindex was meant.]
```

### Writing it

- Name the cause before the cure. "It fell from 720 clicks to 310 because it dropped from position 4.8 to 9.1" tells the reader why the work is worth doing.
- Write "may be the season". One earlier year does not prove it.
- If you overruled the script, there is no need to say so in the report. Give your reason for the decision.
- Do not put `order_score` in the report. Readers take it for clicks.

## What a brief contains

`finalize` builds each brief from the facts and from your entry in `03_plan.json`. It has to work for somebody who has seen nothing else.

| Part | Where it comes from |
|---|---|
| Page, job, time | Your `action`, `effort_hours`, and the schedule |
| What to change | Your `changes`, as a list to tick off |
| Title and description, now and new | The page, and your `new_title` and `new_description`. Blank means keep |
| Why this page | Your `note`, then the reasons and the numbers for each period, and any old address that redirects here |
| Searches to work on | The main search, and the searches that are losing or not clearly answered |
| Sentences to check | Headings with an old year, dated sentences and figures. Not in a retitle |
| Links to mend | Broken and redirected links in the text |
| What must stay | The address, and the searches the page does well on (position 5.0 or better, 5 clicks or more) with the place that holds each one |
| The date on the page | Follows from your `change_date` |
| How to tell whether it worked | A blank for the day it went live, and the day to look again |

The brief repeats your words exactly. If "What to change" is vague, the rest cannot save it.

Write each change so that it can be finished and ticked:

| Vague | Usable |
|---|---|
| Update the prices | Check the price of the Wren 5 (it says £34, March 2024) and of the Oxbow Pro. Say in the first paragraph when they were checked |
| Add keywords | Add a section on ratchet secateurs: who they suit, and one pair the shop sells |
| Improve the intro | Start with the two pairs you recommend. Move the paragraph on how the test was done to the end |

## refresh-plan.csv

One row per page that was read: first the pages with work in schedule order, then pages to investigate, then pages to leave alone.

| Column | Meaning |
|---|---|
| `order`, `week`, `weeks` | Place in the schedule, first week, and how many weeks it takes |
| `starts_on`, `ends_on` | First day of the first week and last day of the last week |
| `action`, `priority`, `effort_hours` | Your decision |
| `url`, `title` | The page, and its title when it was read |
| `diagnosis`, `season_check` | See `method.md`. `diagnosis` is blank when the page was not declining. For a `slow_decline` it compares with last year |
| `baseline_clicks`, `baseline_impressions`, `baseline_ctr`, `baseline_position` | The numbers now. CTR is a fraction: 0.025 is 2.5% |
| `changes`, `new_title`, `new_description`, `change_date`, `note` | From your plan |
| `recheck_on` | The day to compare again |
| `suggested` | What the script suggested |
| `repairs` | Broken and moved links in the text of a page that gets no brief |
| `brief` | The brief's file |

## The other sheets

- **`candidates.csv`**: every page looked at. `picked`, `types` and `reasons` say why it was chosen, `not_picked_because` why not. `clicks`, `clicks_previous` and `clicks_last_year` are the three periods, and the other numbers follow the same pattern. `clicks_lost`, `clicks_short_of_usual` and `reach_impressions` are the sizes behind `order_score`, which only sorts. For a `slow_decline`, `clicks_lost` is counted against last year.
- **`pages.csv`**: the facts of each page read: `read_from` (`fetched`, `audit crawl`, or `not read`), `blockers`, counts of words, headings, images and links, dates, and `signs_of_age`. `links_in` and `body_links_in` are filled only with an audit.
- **`queries.csv`**: one row per page and search, with numbers, where its words were found (`in_title`, `in_headings`, `in_first_paragraph`, `in_text`), `marks`, and `shared_with` for other pages shown for it.

In a column of traffic numbers, a blank means not known. It never means zero.
