# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The plan](#the-plan)
- [The columns](#the-columns)

## The report

Write `llms-txt-report.md` into the run folder. Take the numbers and tables from `04_build.md`. Leave out "Markdown copies" when there are none and nobody asked. Keep every other section.

```text
# llms.txt for [site]

[Date]. [n] pages found, [n] listed in [n] sections, [n] more in the last section. [n] pages of the proposed last section were dropped.

**Start with this:** [one action, for example: "Put llms.txt at https://www.example.com/llms.txt, then run the check."]

## In short

[Three to five sentences. What the file covers. What the owner should look at first. Which inputs were missing. No forecast.]

## What this file can and cannot do

[The sentences from 04_build.md, shortened if you like, with none of the limits left out]

## What is in the file

| Section | Pages | What it holds |
|---|---|---|

## What was left out, and why

[By reason, with counts. Then the pages the owner asked for with --must that cannot be listed, the pages nobody could open in a browser, and the pages the owner may want back, each with its reason]

## Your current file

[Its findings, most severe first, and what the new file changes. Or: "There was none. That is not a fault, nobody has to have one."]

## Markdown copies

[How many pages have one, and what the file links]

## The five questions

[The table: question, link to follow, found. Say who did the test, and what a missing link means]

## How to put it live

[The steps from 04_build.md]

## Keeping it current

[When to run it again: after new products, prices or a new menu. The command with --previous]

## Limits

[From 04_build.md, those that matter here. The items of "Check before you publish" that are still open]

## Open questions

[What only the owner knows, and what you assumed because no answer came]
```

## Which file is for whom

| File | Written by | For |
|---|---|---|
| `llms.txt` | finalize | The site |
| `llms-full.txt` | finalize `--full` | The site, if the owner wants one |
| `llms-txt-report.md` | You | The owner |
| `page-choices.csv` | finalize | The owner: every page found, and what was decided |
| `changes.csv` | finalize | The owner, when a file is live today |
| `04_build.md`, `04_build.json` | finalize | You, for the report. The next run reads the JSON |
| `02_candidates.md`, `02_candidates.json` | measure | You, before you fill in the plan |
| `03_plan.json` | measure, then you | finalize |
| `pages.csv`, `current-links.csv`, `since-last.csv` | measure | Looking something up |
| `01_crawl.json` | measure | `read` and `finalize` |
| `llms-check.md`, `llms-check.json`, `llms-links.csv` | check `--out` | Whoever repairs a file |

Keep the run folder. The next run needs `04_build.json`.

## The plan

`03_plan.json` is the only file you edit.

| Field | What to write |
|---|---|
| `fingerprint` | Leave it. It ties the plan to its run |
| `name` | The name of the site. `name_guess` comes from the markup, else from the title of the start page |
| `summary` | One line, at most 300 characters: what the site is, for whom, where |
| `details` | Paragraphs for the top part, each a text in the list. What the business is and is not, and what is often mixed up. No line may begin with `#` or `##` |
| `sections` | Each with a `name`, a `summary` (one plain sentence, or empty) and its `pages`. `"more": true` marks the last section, which `llms-full.txt` leaves out |
| `left_out` | A `url` and a `why` for each proposed page or `--must` page that you do not list |
| `tests` | At least five entries: `question`, the `link` to follow, and `found`, true or false. Write the questions before the lines. An entry without a question is refused |
| `ask` | Questions for the owner, as plain sentences |

A page in a section:

| Field | What to write |
|---|---|
| `url` | The address of the page, not of its Markdown copy |
| `name` | The text of the link. It is filled in from the H1 or the title. No square brackets |
| `note` | Your line. Always empty at first |
| `override` | The reason to list a page that the tool left out |
| `external` | `true` for a page of another site |
| `reviewed` | `true` once you have read a page with `"changed": true` again |

`carried` and `changed` are written by the tool.

## The columns

Sheets are CSV files that Excel, Numbers and Google Sheets open. A cell that starts with `=`, `+`, `-` or `@` has an apostrophe in front, so that no text from a page runs as a formula. An empty cell means not known.

**`pages.csv`**, every address that was found:

| Column | What it holds |
|---|---|
| `url`, `kind` | The address, and the kind of page |
| `decision` | `proposed`, `more`, `not listed` or `left out` |
| `section` | Where it was proposed |
| `code`, `reason` | Why the tool left it out |
| `points`, `why` | Its place in the order, in words |
| `must` | Named with `--must` |
| `status`, `final` | The answer, and where a redirect leads |
| `title`, `h1`, `description`, `lang` | From the page |
| `canonical`, `noindex` | From the tags or the headers |
| `words`, `text_hash` | Of the main text |
| `depth` | Clicks from the start page |
| `in_sitemap`, `lastmod` | From the sitemaps |
| `start_links`, `inlinks` | Whether the start page links to it, and how many pages do |
| `clicks` | From the Search Console export |
| `in_current` | The current llms.txt lists it |
| `script_hints` | Signs that a script builds the page |
| `closed_to_all` | robots.txt closes it to all crawlers |
| `md_copy`, `md_how` | The Markdown copy, and how it is known |

**`current-links.csv`** and **`llms-links.csv`**, the links of a file:

| Column | What it holds |
|---|---|
| `line`, `section`, `name`, `address`, `notes` | As the file has them |
| `url` | The whole address |
| `status`, `final`, `result` | The answer |
| `findings` | The ids from `method.md` |
| `page`, `decision`, `reason` | Only in `current-links.csv`: the page behind the link, and what the tool decided about it |

**`since-last.csv`**: `page`, `change`, `section`, `line`.

**`page-choices.csv`**: `url`, `kind`, `section`, `decision` (`listed`, `more`, `left out by the tool`, `left out by you`, `not listed`), `reason`, `name`, `line`, `md_copy`, `points`, `why`, `clicks`, `inlinks`, `words`, `status`, `closed_to` (the crawlers that robots.txt names and closes the page to, joined by `;`, empty when there are none).

`not listed` has two meanings there: there was no place for the page in the proposal, or it stood in the last section and was dropped from the plan without a reason. The column `reason` says which: "the places ran out", or "it stood in the last section of the proposal, and the plan does not list it". Count the second for the first line of the report.

**`changes.csv`**:

| Column | What it holds |
|---|---|
| `change` | `added`, `removed`, `kept`, or `kept` with `moved`, `name changed` and `line changed` |
| `old_address`, `new_address` | As each file has them |
| `old_section`, `new_section`, `old_name`, `new_name`, `old_line`, `new_line` | The same |
| `reason` | Why a link was removed |
