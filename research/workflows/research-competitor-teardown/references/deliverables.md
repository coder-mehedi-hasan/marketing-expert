# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The file you fill in](#the-file-you-fill-in)
- [The columns](#the-columns)

## The report

`competitor-teardown.md`, written by you from `04_teardown.md`. Leave out a section that has nothing to say, and name it under "Limits".

**How a statement is cited.** By the id of its line, such as (T1) or (R1). What has no line id is cited by its place: a release or a role by its sheet, (releases.csv) or (roles.csv), a count by its key, such as (count roles.remote), and a signal by its code, such as (S4). With several rivals, add the name: (S4, Tidewell).

**Where a signal goes.** Leave out one that says nothing for the user's purpose.

| Signal | Section of the report |
|---|---|
| S1, S2 | Limits |
| S3 | What it sells, and how it is packaged |
| S4 | What it shipped lately |
| S5, S8 | Whom it is hiring |
| S6 | Side by side |
| S7, S9 | What it shows as proof. S7 is the site's own statement in its markup |

**With several rivals:**

- The title names them all: "Competitor teardown: [rival], [rival] and [rival], for [own name or the user]".
- "In short" has one or two sentences for each rival, then what this means for the user.
- The sections from "What it claims" to "What that adds up to" are repeated for each rival, under a heading with its name.
- After the last rival, under "What that adds up to", one optional paragraph "Across the rivals" takes the readings about several sites.
- The side by side has a column for each site, the own site first when it was read.
- Moves, limits and open questions stand once, for all.

```text
# Competitor teardown: [rival], for [own name or the user]

[Date]. [The number of pages and sites and what they hold, copied from the head line of 04_teardown.md], read from [country, or "this computer, country not given"].
[The fixed sentence on what is never estimated, copied from 04_teardown.md.]

**Start with this:** [one action, with its move number]

## In short

[Three to five sentences. What the rival leads with, what it shows for it, what moved lately, and what this means for the user.]

## What this teardown can and cannot show

[The points of 04_teardown.md that matter for this run.]

## What it claims, and to whom

[The promise and the buyers it names, each with "says" or "names", a short quote and the id.]

## What it shows as proof

[Named customers, figures it states marked "its own figure, not checked", badges and standards.]

## What it sells, and how it is packaged

[Products and features it puts first, plans, free plan or trial, whether prices are shown.]

## What it shipped lately

| Month | Releases | What |
|---|---|---|

[Themes with their counts. The date of the newest release. What the changelog does not show.]

## Whom it is hiring

| Team | Open roles | Titles |
|---|---|---|

[Places. That these are the roles advertised on the day of the run.]

## From text you pasted

[What the lines of the section "pasted" say, with where the text came from. These are not the rival's own words, and nobody checked them.]

## What that adds up to

[The readings, each with the rows it rests on. Marked as conclusions.]

**Across the rivals.** [Optional, with several rivals only. The readings about more than one site.]

## Side by side

| Section | [Own name, when it was read] | [Rival] | [One more column for each rival] |
|---|---|---|---|

[With two sites or more. When the own site was read: where a rival names the user.]

## Moves

| # | Move | Kind | Rests on | First step |
|---|---|---|---|---|

[For a move of the kind test or watch: what to look at, and when.]

## What changed since last time

[Later runs only.]

## Limits

[What was not read and why. What rests on a look in a browser, on a page that a person saw and pasted, or on pasted text. Every line of "Check before you use it" that still holds.]

## Open questions

[What you assumed, and what only the user or a customer can answer.]
```

## Which file is for whom

| File | For | What it is |
|---|---|---|
| `competitor-teardown.md` | The user | The report |
| `lines.csv` | The user | Every statement with its page, line and words |
| `side-by-side.csv` | The user | The sections of all sites. With two sites or more |
| `releases.csv`, `roles.csv`, `sites.csv` | The user | The rows, and the counts of each site |
| `signals.csv`, `moves.csv` | The user | What to look at, and what to do |
| `changes.csv` | The user | What is not as it was. Later runs only |
| `04_teardown.md`, `04_teardown.json` | You | All of it in one place, as the source of the report |
| `02_found.md` | You | What was found, and what to do first |
| `03_teardown.json` | You | The file you fill in |
| `since-last.csv` | You | Which pages changed. Later runs only |
| `01_pages.json`, `pages/` | The check | Copies of the pages. Not for passing on |

## The file you fill in

`03_teardown.json`. Leave `run`, `site`, `role` and `state` as they are. A field with another name is refused.

| Field | What goes in |
|---|---|
| `market` | Who buys, in one line |
| `themes` | Up to 12 labels for releases |
| `sites` | One entry a site, with `skip`, `lines`, `releases`, `roles` |
| `skip` | A reason, when the site should stay out. The tool fills it when nothing was read |
| `read_again` | Only in a later run. Set it to `true` after reading the changed pages |
| `moves` | Up to 10 moves |
| `ask` | Questions for the user, as a list of texts |
| `notes` | Anything else, as one text |

**A line**

| Field | What goes in |
|---|---|
| `id` | A letter, then up to 11 letters, digits or `-`. Used once in the whole file |
| `section` | `claims`, `audience`, `proof`, `offer`, `packaging`, `shipped`, `hiring`, `sum`, `pasted`. The last one is for quotes from a page of the kind `pasted`, and only for them |
| `kind` | `quote` or `reading` |
| `text` | One statement, up to 300 characters |
| `evidence` | For a quote: 1 to 5 items, each with `page` (its label), `line` and `quote` |
| `rests_on` | For a reading: ids of quote lines, `count:Site:key`, `absent:Site:kind`, `signal:code:Site` |
| `note` | Free |

**A release row**

| Field | What goes in |
|---|---|
| `date` | `2026-11-18`, or `2026-11` when the page names only the month |
| `title` | As it stands on `line` |
| `theme` | Empty, or one of `themes` |
| `page`, `line` | Where the title stands |
| `date_line` | Where the date stands. Left out, it is `line` |
| `date_words` | The page's words for the date, when the tool does not read them |
| `note` | Free |

**A role row**

| Field | What goes in |
|---|---|
| `title` | As it stands on `line` |
| `team` | `engineering`, `data`, `product`, `design`, `marketing`, `sales`, `customer`, `operations`, `other` |
| `place` | As the page has it, or empty |
| `page`, `line` | Where the title stands |
| `posted` | `2026-11-18` when the page shows the date, or empty |
| `note` | Free |

**A move**

| Field | What goes in |
|---|---|
| `move` | What to do |
| `kind` | `say`, `test`, `ask`, `watch` |
| `why` | What it rests on, in words |
| `rests_on` | Ids of lines of any kind, and references |
| `first_step` | Something that can be done this week |
| `watch` | For `test` and `watch`: what to look at, and for `watch` when |

## The columns

All sheets are UTF-8 with a byte order mark. A cell that starts with `=`, `+`, `-` or `@` gets an apostrophe in front, as a precaution against a text being read as a formula.

| Sheet | Columns |
|---|---|
| `lines.csv` | `site`, `role`, `section`, `id`, `kind`, `text`, `page`, `line`, `quote`, `address`, `source`, `rests_on`, `marks`, `note`. One row for each quote, and one for each reading |
| `side-by-side.csv` | `section`, then one column for each site. Release and role rows are named first in their sections. The row "From text that was pasted" is there only when a site has such a line |
| `releases.csv` | `site`, `date`, `date_words`, `title`, `theme`, `page`, `line`, `address`, `days_ago`, `note` |
| `roles.csv` | `site`, `title`, `team`, `place`, `posted`, `page`, `line`, `address`, `note` |
| `sites.csv` | `site`, `role`, `state`, `address`, `skip`, one column for each kind of page, one for each count |
| `signals.csv` | `code`, `site`, `sentence`, `figures`, `basis` |
| `moves.csv` | `number`, `kind`, `move`, `why`, `rests_on`, `first_step`, `watch` |
| `changes.csv` | `site`, `what`, `name`, `change`, `before`, `after` |
| `since-last.csv` | `site`, `label`, `kind`, `change`, `lines_came`, `lines_gone`, `came`, `gone`, `heading_before`, `heading_after` |

`marks` holds none, one or several of these:

| Mark | What it means |
|---|---|
| `own figure` | The quote holds a figure the site states. It is its own figure, not checked. It can also be the size of the buyers or a discount |
| `hidden at load` | The markup hides the line when the page opens |
| `speaks to a tool` | The line holds words that speak to a program |
| `look` | The agent saw the page in a browser |
| `seen by a person` | A person opened the page and pasted what they saw |
| `pasted` | A text that is no page of the site |

Words from a line that speaks to a tool are in no file but `pages/`, `01_pages.json` and your own `03_teardown.json`. Where a quote, a title or a list would show them, it says "speaks to a tool: see Read this first".
