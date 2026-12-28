# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The audit file](#the-audit-file)
- [The columns](#the-columns)

## The report

Write `ai-site-audit.md` into the run folder. Copy the access table and the fix table from `04_summary.md` as they are. Leave out a section that has nothing in it, except the last two.

```markdown
# Can AI answer engines read [site]?

[Date]. [n] pages read, [n] judged closely.

**Start with this:** [fix 1 in one sentence, and why it comes first]

## In short

[Three to five sentences. Who may read the site and whether that is what the owner wants. What a crawler that runs no scripts gets. Whether the facts stand on the site. No forecast.]

## What you want, and what robots.txt says

You want: [search, user fetches, training]. [If training was not stated: the question to the owner, and that nothing was called wrong.]

[The access table from 04_summary.md]

[One line for each row that is not as the owner wants. Say where the operator may fetch all the same.]

[With a log: what the crawlers got from the server, the period, and who turned them away. It stands under "From your log" in 04_summary.md. Without: that a firewall cannot be seen from outside.]

## Fixes, in order

[The fix table from 04_summary.md]

### 1. [Fix]

- **What is wrong:** [what was found, with the address or the quote]
- **What to do:** [the change, exact enough to carry out]
- **What it rests on:** [documented by whom, or a rule of thumb, or this tool's choice]

[The same for each fix]

## New wording

[For each rewrite: the page, the present words, the new words, and what the old ones left out. The sheet is passages.csv]

## Your facts

[Which facts stand in the text, which only in markup or an image, which nowhere, and where a page says otherwise]

## Left as it is

[What failed and gets no fix, with the reason. "Failed checks, and where each went" in 04_summary.md lists every one]

## Since the last audit

[Only with an earlier audit: what is fixed, what broke, what is new]

## Limits

- No AI tool was asked anything. This says whether they can read the site, not whether they cite it.
- [What was not checked, and why: no look, no log, pages robots.txt shut, a crawl cut short]
- What the operators say was read on [date in 04_summary.md]. It changes.
- No operator gives a rule, a number or a guarantee for being cited. Bing describes what makes content more likely to be chosen, and some checks rest on that. No fix here promises a citation.

## Open questions

- [Google's Search generative AI control, if nobody has looked]
- [Training, if the owner has not said]
- [Every assumption made because an answer was missing]
```

## Which file is for whom

| File | For | What it is |
|---|---|---|
| `ai-site-audit.md` | The owner | The report |
| `fixes.csv` | Whoever plans the work | The fixes in order, with an empty `done` |
| `passages.csv` | Whoever edits the texts | Present and new wording, with an empty `done` |
| `access.csv` | The developer | One row for each crawler and one for the shared signal |
| `page-sheet.csv` | The developer | One row for every address, with the state of each check |
| `checks.csv` | Whoever asks "how do you know" | Every check of the site and the key pages, with its rule and basis |
| `facts.csv` | The owner | Where each fact stands |
| `changes.csv` | Everybody, on a later audit | What changed |
| `04_summary.md`, `04_summary.json` | You | What the report is made from. A later audit needs the JSON file |

The other files (`01_crawl.json`, `01_readings.json`, `02_checks.json`, `02_checks.md`, `03_audit.json`, `page-N.md`) are for the work in between.

## The audit file

`03_audit.json`, as `measure` writes it. Change only what is named here.

| Field | What goes in |
|---|---|
| `owner.google_ai_control` | `included`, `excluded` or `unknown` |
| `facts[].verdict` | `consistent`, `contradicted` or `not_checked`. Contradicted needs a quote. It and not_checked need a `why` |
| `pages[].look` | The answer of the script in `look.md`, or `null`. The `look` command puts it in |
| `pages[].judgments[].verdict` | `pass`, `fail` or `not_checked` |
| `pages[].judgments[].quotes` | Words copied from the page. A pass always needs one, and so does a fail of J3, J5 and J6 |
| `pages[].judgments[].why` | At least five words. Needed for a fail and for not_checked |
| `pages[].rewrites[]` | `{"id": "r1", "kind": "opening", "current": "...", "new": "...", "answers": ["J1"]}`. `answers` names J1, J3 or J4. `kind` is `opening`, `passage` or `add`. An `add` puts in a text where nothing stood: leave `current` empty, and say in `where`, in at least three words, where it goes, such as `"where": "after the first paragraph"` |
| A failed J1 or J3 | Needs a rewrite that answers it and a fix that names it. Where R1 failed on the page too, there is no text to rewrite, and the fix alone is enough. Or it goes under `left_out` |
| `fixes[]` | `{"rank": 1, "what": "...", "checks": ["A2"], "pages": [1, 3], "effort": "small", "who": "developer"}`. `effort` is `small`, `medium` or `large`. `who` is `developer`, `content` or `owner`, or left out. `pages` holds numbers of key pages and is for page checks only. Left out, the fix covers every page on which they failed. With `pages`, the fix leaves out every other page on which the check failed, also those that are no key pages |
| `left_out[]` | `{"check": "A4", "page": null, "why": "..."}`. `null` stands for the site, or for every page |

## The columns

Cells with several entries are parted by semicolons. A cell that starts with `=`, `+`, `-` or `@` gets an apostrophe in front, so that a spreadsheet does not run it.

**`access.csv`**

| Column | What it is |
|---|---|
| `operator`, `crawler`, `purpose`, `kind` | The row of the register. `kind` is `signal` for the shared training signal |
| `at_home` | `allowed`, `disallowed`, `no wish stated` or `not known`, for the path `/` |
| `decided_by`, `rule` | The group and the rule that decided |
| `addresses_disallowed`, `examples` | How many known addresses are shut, and up to five with their rule |
| `you_want`, `verdict` | The wish, and `as you want`, `not as you want` or `for you to decide` |
| `operator_says`, `source` | The operator's words in ours, and the page |
| `log_requests`, `log_refused`, `log_first_day`, `log_last_day` | From the log. Empty without one |

**`checks.csv`**

| Column | What it is |
|---|---|
| `scope`, `url` | `site`, or `page` with its address |
| `id`, `group`, `check` | The check |
| `state`, `value` | The result, and what was found |
| `rule`, `basis`, `source` | The rule, what kind of rule it is, and whose |
| `weight` | `blocker`, `major` or `minor` |
| `fix_rank` | The fix that deals with it. Empty when it was left out |

**`page-sheet.csv`**

| Column | What it is |
|---|---|
| `url`, `key_page` | The address, and its number when it is a key page |
| `status` | The answer, or the error |
| `words`, `main_words` | Words on the page and in its main content, from the HTML |
| `title`, `h1`, `robots_values`, `canonical`, `in_sitemap`, `jsonld_types` | As the HTML and the header give them |
| `published`, `changed` | Dates from the markup |
| `failed` | The checks that failed, for sorting |
| `P1` to `P9`, `R1` to `R4`, `S1` to `S6` | The state of each check |

**`passages.csv`**: `page`, `url`, `id`, `kind`, `current`, `new`, `answers`, `done`. For an added text `current` holds "(new)" and where it goes.

**`facts.csv`**: `fact`, `label`, `value`, `state` (`stated`, `markup only`, `image only` or `nowhere`), `pages_stated`, `examples`, `markup_only` and `image_only` (pages where it stands only so), `near_misses`, `verdict`, `quote`. Written with `--facts` only.

**`fixes.csv`**: `rank`, `what`, `checks`, `key_pages`, `pages_affected` (all pages, key pages among them, or "the site"), `effort`, `who`, `done`.

**`changes.csv`**

| Column | What it is |
|---|---|
| `scope`, `url` | `site`, or `page` with its address |
| `kind`, `id` | `check`, `crawler`, `rewrite`, `fact` or `key page`, and which one |
| `change` | A check: `fixed` (it failed and does not any more), `broke` (it fails now and did not), `now checked`, `no longer checked`, or `changed` for every other change. A crawler: `now` and its new state. A rewrite: `used`, `not used` or `not read`. A fact: `changed`. A key page: `only in this audit` or `only in the earlier audit` |
| `then`, `now`, `note` | Before, after, and a word on it |
