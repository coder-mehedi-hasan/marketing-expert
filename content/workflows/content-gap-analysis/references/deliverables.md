# Deliverables

| File | Made by | Who it is for |
|---|---|---|
| `content-gap-analysis.md` | You | The person who decides |
| `briefs/NN-topic-name.md` | `finalize` | The writer. One topic each |
| `gap-plan.csv` | `finalize` | Whoever runs the schedule |
| `04_summary.md`, `04_summary.json` | `finalize` | You, as the source for the report |
| `02_facts.md`, `topics.csv`, `pages.csv` | `compare` and `read` | Anyone who wants to check a finding |

The sheets open in any spreadsheet program. A script should read them as `utf-8-sig`.

## content-gap-analysis.md

Keep it to about two pages. The detail lives in the briefs. Take each number from `04_summary.md` or `gap-plan.csv`, and leave out a section that has nothing in it, apart from the last two.

```markdown
# Content gap analysis: [site]

Made on [date]. Compared with: [rivals]. [Topic research of (date) and Search Console export used / not used.]

This shows what these sites published. It does not show what they rank for or what is read.

[Only if it applies, one line each, from "Read this first" in 04_summary.md.]

## Do first
[Three items at most. Give the reason, and what the user will add.]
1. **[Title]** ([new page / add to (address)]), about [n] hours. [Customers asked (n) times. (n) of (n) rivals have a page, and this site has none.] What we add: [the angle in a few words]. Brief: `briefs/01-[name].md`
2. [Ask (who) for (the fact a brief needs).]

## What we found
[Three or four sentences. Where the rivals overlap, where this site already stands level, and which gaps turned out to be none after opening the pages.]

| | |
|---|---|
| Rival pages compared | [n], from [n] rivals ([n] known by their address only) |
| Your pages compared | [n] |
| Topics decided | [n] |
| New pages | [n] |
| Additions to pages you have | [n] |
| Hours planned | [n], over [n] weeks at [n] hours a week |

## What only you have
[The pages from "Yours alone" that matter, checked by eye. Say what to do with them: keep them current, link to them more.]

## Schedule
| Week | Topic | New or add | Hours | Why | Look again on |
|---|---|---|---|---|---|

## Add to existing pages
[The page, what to add, the brief.]

## Skipped, and why
[Strong signals first, one reason each. "We have nothing to add" is a good reason.]

## How to tell whether it worked
Look at each page 90 days after it went live. In Search Console, open the Performance report, filter it to the page, and read which searches it is shown for. The 90 days are a rule of thumb. The number of clicks is not predicted here.

## Limits
- What rivals rank for, and how many visitors they get, cannot be seen from outside.
- That several rivals have a page on a topic is not a measure of demand.
- Pages were matched by the words in titles and headings, and [the pages named in the plan were opened / were not opened] by a person or agent.
- [Rivals read in part, by address only, or not at all.]
- [The results pages were not looked at. / They were looked at on (date), and differ by place and day.]
- The hours are estimates.

## Open questions
- [What was assumed because no answer came.]
- [Angles to confirm, one line each, from 04_summary.md: "Can you really show (this)?"]
- [Topics that the topic research plan has too, and which of the two briefs should stay.]
- [Facts the briefs need, and who has them.]
```

## The brief

`finalize` writes it. A section without content is left out.

1. **Heading**: "New page" or "Add to an existing page", with the job, the time, the week, the priority and any deadline.
2. **What this page adds**: the angle. When `angle_confirmed` is false, a line says that the owner has to confirm it before anyone writes.
3. **Who has a page on it**: site, title, address, stated date, words and number of headings of each rival page.
4. **What their pages cover**: H2 and H3 headings of up to 3 rival pages that were read, 12 of each. One page for each rival comes first, the newest first. A line that reads like an instruction to an agent is marked.
5. **What your site already has**: for an addition, the headings of the page now. Then pages with a title or heading on the topic, pages that mention it, and up to 5 pages to link to and from. These were found by comparing words, so they need a check.
6. **Asked by your own audience**: up to 15 questions with how often each was asked. For a topic held together by one word, a question is listed only when it shares at least two telling words with the title and the name of the topic, and a line says how many hold that one word and how many of them are listed.
7. **Search Console**: how often the site was shown for searches on the topic, with a caution when one word holds the topic together.
8. **Before writing**: the planner's note, and what was not looked at.
9. **How to tell whether it worked**: a line for the day it went live, and the day to look again.

## The sheets

An empty cell means that the value is not known or the source was not given. It does not mean zero.

**`pages.csv`**, one row per page of every site: `site`, `role` (own or rival), `page_id`, `url`, `status`, `title`, `h1`, `headings`, `words`, `published`, `modified`, `lastmod` (from the sitemap), `known_from` (page or address), `kind`, `noindex`, `canonical_elsewhere` (the address it names as the main version, when that is another one).

**`topics.csv`**, one row per topic and per single page:

| Columns | Meaning |
|---|---|
| `topic`, `kind`, `label` | Id, "topic" or "single page", name |
| `signal` | strong, fair or thin |
| `rivals_with_page`, `rivals_read`, `rivals` | "2 of 3", and which |
| `rival_pages`, `known_from_address` | Pages in the topic, and how many were not read |
| `newest_date`, `newest_date_from` | The latest date, and whether it is published, modified or lastmod |
| `median_words` | Of the pages that were read |
| `own_audience_questions`, `own_audience_asked`, `most_asked`, `also_seen_in` | From the topic research folder |
| `searches`, `search_impressions`, `search_clicks`, `search_best_position`, `search_pages` | From Search Console |
| `on_your_site`, `best_page`, `best_page_match` | The verdict, the page behind it and what matched |
| `suggested`, `hint`, `because` | Where the script would start, "compare", "look first" or "already planned", and why |
| `already_planned` | Topics to write or add in the topic research plan that share its words |
| `held_by_one_word` | true when 3 or more pages share no telling word but the head. Empty for a single page |
| `your_closest_page`, `one_topic_with`, `page_ids` | The user's page closest to most of the rival pages, topics that may be the same, the pages |

**`gap-plan.csv`**, one row per topic in the order of the schedule, then the skipped and the merged ones. It has the signals above, and: `order`, `week`, `weeks`, `starts_on`, `ends_on`, `decision`, `priority`, `effort_hours`, `title`, `angle`, `angle_confirmed`, `on_your_site`, `suggested`, `target_page`, `merge_into`, `publish_before`, `recheck_on`, `brief`, `note`, `page_ids`.
