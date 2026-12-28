# Deliverables

## landing-page-audit.md

Write it for the person who owns the page. Take every number and quote from `04_summary.md` or the sheets. Leave out a section that has nothing to say, except "Limits" and "Open questions".

Copy the fix tables from `04_summary.md` as they are. Retyping them is how a rank or a check gets lost.

**"Start with this fix"** in `04_summary.md` is fix 1 of the first page that has a fix, in the order in which the pages were given to `measure`. The tool does not weigh pages against each other. With several pages, choose the page to begin with yourself, one with a blocker first, and say in the report that the order between pages is your judgment.

```markdown
# Landing page audit: [company or page]

[Date]. Pages read: [number]. Looked at in a browser: [phone and computer, one of them, or "no, the first screen is an estimate"].

## Read this first

- **Start with this fix:** [fix 1, and one sentence on why it stops visitors].
- [What the page does well, with its own words. One sentence.]
- [What could not be checked and matters.]

## [Page address]

### What a stranger learns from the first screen

| Question | Answer | The page's words, and why |
|---|---|---|
| What is offered? | | |
| Who is it for? | | |
| What do they get? | | |

[Two sentences: what a visitor would think this page is about.]

### Does it keep the promise that sent them?

[The ad, keyword, email or post, and what of it stands on the page. "Not checked" without one.]

### Fixes, in order

[The table from 04_summary.md.]

[For each of the first three: what stands there now, what to put there, and whether it rests on an official page or a rule of thumb.]

### Rewrites to test

[For each: the present words, the three options, and what each leads with. These are options to test, not forecasts.]

### Proof

[Named customers, results, quotations: what is there and what is missing. Which proof the user should look for.]

### The form

[Each field, and what the next step would lack without it.]

### Left out, and why

| Check | Why the page is right as it is |
|---|---|

## Also noticed

[What you saw outside the checks, such as two figures that contradict each other. Say that no check stands behind it. For each: where it stands, in the page's words, and what the user should confirm.]

## Your figures

[Each rate with its range, and each comparison with its whole text from 04_summary.md. Only with counts.]

## What changed since the last audit

[Only with an earlier audit: what was fixed, what broke, which rewrites are in use.]

## Limits

- [How the first screen was seen, or that it was estimated.]
- [What was not checked, and why.]
- Nothing in this report predicts a conversion rate. Rewrites are options to test.
- [The limits from 04_summary.md that matter for these pages.]

## Open questions

- [What you assumed, and what only the user can answer: which proof they may show, whether a field is needed, whether the page is a campaign page.]
```

## The files of a run

| File | Written by | What it is |
|---|---|---|
| `01_pages.json` | measure | Everything read, and every request sent |
| `page-1.md`, `page-2.md` ... | measure | The page as the tool read it, one line for each block |
| `02_checks.md`, `02_checks.json` | measure | Every check, and the evidence for the questions |
| `03_audit.json` | measure, filled in by you | Looks, judgments, rewrites, fixes |
| `03_audit.new.json` | measure, only when `03_audit.json` was edited | The blank file for the new measurement |
| `04_summary.md`, `04_summary.json` | finalize | The audit, for the report and for a later run |
| `checks.csv`, `rewrites.csv`, `fixes.csv` | finalize | The sheets |
| `changes.csv` | both, with `--previous` | What changed since the earlier audit |

The sheets are UTF-8 with a mark that makes Excel read accents correctly. A text that starts with `=`, `+`, `-` or `@` gets an apostrophe in front, so that it cannot run as a formula.

## checks.csv

One row for each check of each page, failed first in the suggested order.

| Column | What it holds |
|---|---|
| `page`, `url` | Number and address of the page |
| `id`, `group`, `check` | The check. `check` is a sentence that is true when it passes |
| `state` | `fail`, `pass`, `info`, `not_checked`, `na` |
| `certainty` | `measured`, `estimate`, `one request`, `seen`, `judged` |
| `value` | What was found, or why it was not checked |
| `rule`, `basis`, `source` | What is asked, and what that rests on |
| `weight` | `blocker`, `major`, `minor` |
| `fix_rank` | The fix that cites it. Blank when none does. A fact (`info`) can have one too |

## rewrites.csv

| Column | What it holds |
|---|---|
| `page`, `url`, `id` | The page and the rewrite |
| `element` | `headline`, `subheadline`, `button`, `form_button` |
| `current` | The words on the page now, or "none (the page has no main heading)" |
| `option_1`, `option_2`, `option_3` | Options to test |
| `answers` | The failed checks it answers |
| `done` | Blank, for whoever edits the page |

## fixes.csv

| Column | What it holds |
|---|---|
| `page`, `url`, `rank` | The page and the place in the order |
| `what` | What to change |
| `checks` | The failed checks it settles, and facts it acts on |
| `effort`, `who` | `small`, `medium`, `large`; `copy`, `design`, `developer` or blank |
| `done` | Blank, for whoever edits the page |

## changes.csv

| Column | What it holds |
|---|---|
| `page`, `url` | The page. `page` is blank for one that is only in the earlier audit |
| `kind` | `check`, `h1`, `main action`, `rewrite`, `page` |
| `id` | The check or the rewrite |
| `change` | `fixed`, `broke`, `now checked`, `no longer checked`, `changed`, `used`, `not used`, `only in this audit`, `only in the earlier audit`, `read now`, `not read now` |
| `then`, `now` | The state or the words in both audits |
| `note` | The check's title, which option is in use, or why a page was not read |

A page that could be read in only one of the two audits has one row, `read now` or `not read now`, and no row for each check.

`measure` leaves out what you judge and what a look decides. `finalize` writes the file again with everything.
