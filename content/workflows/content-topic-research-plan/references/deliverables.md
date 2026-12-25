# Deliverables

| File | Made by | Who it is for |
|---|---|---|
| `topic-research-plan.md` | You | The person who decides |
| `briefs/NN-topic-name.md` | `finalize` | The writer. One topic each |
| `topics.csv` | `finalize` | Whoever runs the schedule |
| `04_summary.md`, `04_summary.json` | `finalize` | You, as the source for the report |
| `02_facts.md`, `groups.csv`, `phrases.csv` | `group` and `collect` | Anyone who wants to check a finding |

The sheets open in any spreadsheet program. A script should read them as `utf-8-sig`.

## topic-research-plan.md

Keep it to about two pages. The detail lives in the briefs. Take each number from `04_summary.md` or `topics.csv`, and leave out a section that has nothing in it, apart from the last two.

```markdown
# Topic research plan: [site], [subject]

Made on [date]. Sources: [list them]. [If the results pages were looked at: "Results pages looked at on (date), from (place)."]

[Only if it applies, one line each, from "Read this first" in 04_summary.md.]

## Do first
[Three items at most. Give the reason with its number and what the number is, and say who can do it.]
1. **[Title]** ([new page / add to (address)]), about [n] hours. [Asked by customers (n) times. The site has nothing on it.] Brief: `briefs/01-[name].md`
2. [Ask (who) for (the fact a brief needs).]

## What we found
[Three or four sentences. What people ask about most often in the user's own lists, what the site already answers, and where it says nothing. Name the most useful surprise.]

| | |
|---|---|
| Phrases collected | [n], from [n] kinds of source |
| Topics decided | [n] |
| New pages | [n] |
| Additions to pages the site has | [n] |
| Hours planned | [n], over [n] weeks at [n] hours a week |

None of these numbers is a search volume. No free source publishes one.

## Schedule
| Week | Topic | New or add | Hours | Why (where it was asked) | Look again on |
|---|---|---|---|---|---|

## Add to existing pages
[The page, what to add, the brief. Quicker than a new page, so say it plainly.]

## Skipped, and why
[Strong evidence first, one reason each. This list saves the discussion from starting again next month.]

## Season
[When interest peaks, by which source, and what that means for the order. If a season is already lost, say which one to aim for.]

## How to tell whether it worked
Look at each page 90 days after it went live. In Search Console, open the Performance report, filter it to the page, and set its searches beside the questions in the brief. The 90 days are a rule of thumb. The number of clicks is not predicted here.

## Limits
- No search volume, difficulty or traffic forecast. No free source gives them.
- Suggestions show that a phrase is searched, not how often.
- What the site has was judged by comparing words on [n] pages, and [the pages named in the plan were read / were not read] by a person or agent.
- [The results pages were not looked at. / They were looked at on (date), and differ by place and day.]
- [Sources that failed or were not given.]
- The hours are estimates.

## Open questions
- [What was assumed because no answer came.]
- [Facts the briefs need, and who has them.]
```

## The brief

`finalize` writes it. A section without content is left out.

1. **Heading**: "New page" or "Add to an existing page", with the job, the time, the week, the priority, the format and what the page is for.
2. **The question it answers**: the main question, and where it was seen. When its wording was chosen for the plan, the brief says so.
3. **Questions to answer**: the `must_answer` ones as a checklist, each with where it was seen. "Also asked" follows, 15 at most.
4. **Evidence**: one row for each kind of source, one sentence on what each number is, and the groups that were merged in.
5. **What the site already has**: pages to link to and not repeat. For an addition, the page's headings now, the questions the page already has a place for, with the heading, and the questions no heading holds.
6. **Link to and from**: up to 5 pages that speak of the subject, found by comparing words.
7. **When**: the deadline and the season.
8. **Before writing**: the planner's note, and what was not looked at.
9. **How to tell whether it worked**: a line for the day it went live, and the day to look again.
10. **Questions from Stack Exchange**: links and licences.

## The sheets

An empty cell means that the source did not see it or was not used. It does not mean zero.

**`topics.csv`**, one row per topic, in the order of the schedule, then the skipped and merged ones:

| Columns | Meaning |
|---|---|
| `order`, `week`, `weeks`, `starts_on`, `ends_on` | Place in the schedule. `weeks` is how many calendar weeks the job touches |
| `decision`, `priority`, `effort_hours`, `title`, `main_question`, `format`, `purpose` | From the plan |
| `group`, `seed`, `label` | Which group it came from, the seed it was found under, and its name. `x1` and so on are topics made by hand |
| `evidence`, `phrases`, `kinds` | The label, how many phrases, and which kinds of source |
| `own_audience_count`, `other_lists_count` | Times asked in the user's own lists, and in lists with another label |
| `search_impressions`, `search_clicks`, `search_best_position`, `search_pages` | Search Console: how often this site was shown and clicked, its best average position, and the pages shown |
| `stack_questions`, `stack_views`, `stack_top_score`, `stack_without_accepted_answer` | Stack Exchange: questions, views of their pages, the best vote count, and how many have no accepted answer |
| `suggested_phrases`, `suggested_for_typed_texts` | Google's suggestions: how many phrases, and for how many typed texts. No measure of demand |
| `coverage`, `suggested`, `target_page` | What the site has, what the script suggested, and the page to add to |
| `merge_into`, `season`, `publish_before`, `recheck_on`, `brief`, `note` | The rest of the plan |

**`groups.csv`** has the same evidence columns for each group, plus `best_page`, `best_page_match` (which words matched where), `because` (the reason for the suggestion), `one_topic_with` and `phrase_ids`.

**`phrases.csv`** has one row per phrase with every place it was seen. `suggested_for` holds the typed texts that brought it up. The `stack_` columns give the year, link and licence of the question.
