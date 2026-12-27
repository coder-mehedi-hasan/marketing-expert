# Deliverables

## The tracker folder

```
rival-tracker/
  tracker.json                      sites and sources, watch list, decisions, log of snapshots
  snapshots/2026-12-26.json         one for each snapshot day
  reports/2026-12-26/               the regular report: this snapshot and the one right before it
  reports/2026-12-26_from_2026-10-26/   any other pair, compared with --from
```

| File in a report folder | Made by | Who it is for |
|---|---|---|
| `rival-digest.md` | You | The person who decides |
| `actions.csv` | `finalize` | Whoever does the work |
| `03_summary.md`, `03_summary.json` | `finalize` | You, as the source for the digest |
| `01_facts.md` | `compare` | You, before you decide |
| `changes.csv` | `compare` | Anyone who wants to check a finding |
| `01_changes.json` | `compare` | `finalize`, and other tools |
| `02_decisions.template.json` | `compare` | You. Copy it to `02_decisions.json` and fill it in |

The sheets open in any spreadsheet program. A script should read them as `utf-8-sig`. Text that begins with `=`, `+`, `-` or `@` gets an apostrophe in front, so that a title from another site cannot run as a formula.

## rival-digest.md

Keep it to one page if you can. Take each number from `03_summary.md` or `changes.csv`, and leave out a section that has nothing in it, apart from the last three.

```markdown
# What the rivals did: [day after the earlier snapshot] to [later snapshot]

This shows what they published, changed and removed. It does not show what ranks or what is read.

[Only if it applies, one line each, from "Read this first" in 03_summary.md.]

## Do first
[Three at most. If nothing needs doing, say so in one line.]
1. **[Action]**, about [n] hours. [Why, in one sentence.] Next step: [next step].

| Rival | New | Changed, says the site | No longer listed | Dated in the last 30 days | Middle month before |
|---|---|---|---|---|---|
[Copy "0 dated, 3 with no date" as it stands. A bare 0 would say that nothing was published.]

## Act on
[One line for each, with the finding behind it and what we can add.]

## Watching
[What, since when, and what would make it worth acting on. Say what moved this time, and what was closed on the watch list.]

## Still open from earlier looks
[From "Acted on before" in 03_summary.md: day, action, and whether it was done, if the user said so. The tracker does not know. What nobody could tell goes under "Open questions".]

## What they published
### [Rival]: [n] new pages
[Up to five that matter for this reader: title, address, stated date. Then "and (n) more, in changes.csv".]

## What they changed
[Page, the day the site states, and what differs in title, headings and length. "Not read again" or "read for the first time" where that is so.]

## What they took away
[Page, and what its address answers now.]

## How often they publish
[One or two sentences, with the user's own pace beside it when it is known. Name a shift only when 03_summary.md or the facts do.]

## Limits
- What ranks, what is read and what earns money cannot be seen from outside.
- Dates of publication and change are the sites' own statements.
- [Rivals not read, read in part, or known by their addresses only.]
- [Feeds that may have missed pages, and sitemap dates that could not be used.]
- [Pages opened by hand before deciding: (n). / None were opened, because no tool for reading web pages was at hand.]

## Open questions
- [What was assumed because no answer came.]
- [What only the user can say, such as whether they have their own data on a theme.]

## Next look
From [date] on. [What to look at first then.]
```

For the first look, call it "What the rivals published: [start] to [snapshot], by their own dates". Leave out the columns and sections on changes and removals, because nothing can be said about them yet. Name the rivals whose pages state no date: the facts list those pages under "Cannot tell".

## The sheets

An empty cell means that the value is not known. It does not mean zero.

**`changes.csv`**, one row for each event:

| Columns | Meaning |
|---|---|
| `site`, `event`, `page_id`, `url` | Which site, what happened, which page. `method.md` lists the events |
| `title`, `title_from` | The title, and whether it is from a feed, a news sitemap, the page or its address |
| `published`, `published_from` | The stated publication date and where it stands |
| `changed`, `changed_from` | The stated change date and where it stands: feed, page or sitemap |
| `first_seen`, `last_seen` | Days on which this tracker first and last saw the page listed |
| `read_status` | The answer when the script read the page, such as 200. Empty when it was not read |
| `words`, `words_before` | Length at the latest reading, and at the one before when the page changed |
| `headings_added`, `headings_removed` | H2 and H3 headings, between two readings |
| `check`, `redirect_to` | For a page that is gone: still there, redirect, 404, 410, other, or not checked |
| `theme` | The name of its theme |
| `your_closest_page`, `on_watch`, `already_planned` | The user's side |

**`actions.csv`**, one row for each `act`: `item`, `kind`, `signal`, `sites`, `label`, `action`, `next_step`, `own_page`, `hours`, `note`, `because` (why it has its label, then what was found), `page_ids`, `pages`, `decided_on`.
