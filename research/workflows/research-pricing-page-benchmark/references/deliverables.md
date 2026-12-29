# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The file you fill in](#the-file-you-fill-in)
- [The columns](#the-columns)

## The report

Write `pricing-benchmark.md` into the run folder. Take the numbers and tables from `04_benchmark.md`. Leave out "What changed since last time" on a first run. In a run without an own page, leave out "What your page does not say" and "Where your page differs from most". Keep every other section.

```text
# Pricing page benchmark for [name]

[Date]. [n] pages read from [where], [n] plans, [n] of them in both billing views.

**Start with this:** [one action, for example: "Write 'per user' beside each price."]

## In short

[Three to five sentences. What stands out for this user and these buyers. Which pages were not read. No forecast and no verdict on the price]

## What this benchmark can and cannot show

[The points from 04_benchmark.md, shortened if you like, with none left out. Say where the pages were read from, and whether the buyers are somewhere else]

## The plans side by side

[The table. For many plans: the entry plan and the dearest plan of each site, and "every row is in plans.csv". A site that publishes no price has no row in the tool's table: add one with its name, "no price published" and the page's own words]

## Free plan, trial, unit and billing

[The packaging table. Then the entry prices that were compared, and those that were not, with the reason]

## Limits lined up

[The table. Say that the lining up is your judgment, and name a doubtful one]

## What each page puts first

[One line for each site]

## What your page does not say

[The findings G, in plain words. Say which are notes]

## Where your page differs from most

[The findings D, in plain words, each with its counts. A difference is not a fault]

## Moves

| # | Move | Kind | Rests on | First step | Watch |
|---|---|---|---|---|---|

## What changed since last time

[From changes.csv and since-last.csv]

## Limits

[What you found for each point of "Check before you use it", and which are still open. Which pages were seen in a browser or pasted by a person, when and from where. Which were left out and why]

## Open questions

[What only the owner knows, and what you assumed because no answer came]
```

## Which file is for whom

| File | Written by | For |
|---|---|---|
| `pricing-benchmark.md` | You | The owner |
| `plans.csv` | finalize | The owner: the plans and add-ons, in each billing view that was read |
| `limits.csv`, `sites.csv` | finalize | The owner, for sorting and filtering |
| `findings.csv`, `moves.csv` | finalize | The owner and whoever does the work |
| `changes.csv` | finalize, on a later run | The owner |
| `04_benchmark.md`, `04_benchmark.json` | finalize | You, for the report |
| `02_found.md` | measure, fetch, look | You, before you fill in the rows |
| `03_plans.json` | measure, then you | finalize, and the next run |
| `since-last.csv` | measure, on a later run | You |
| `01_pages.json`, `pages/` | measure, fetch, look | Checking. Not for publishing: the texts belong to the owners of the sites |

Keep the run folder. The next run needs `01_pages.json` and `03_plans.json`.

## The file you fill in

`03_plans.json` is the only file you edit. Fields other than those below are refused.

| Field | What to write |
|---|---|
| `run` | Leave it. It ties the file to its run |
| `market` | One line on who buys |
| `limit_labels` | The labels you use for limits |
| `sites` | One entry for each site, see below |
| `moves` | At most ten, see below |
| `ask` | Questions for the owner, as plain sentences |
| `notes` | One text: your reasons, such as why a `$` is USD, and what you found for each point to check |

An entry in `sites`:

| Field | What to write |
|---|---|
| `site`, `role`, `state` | Leave them |
| `skip` | The reason to leave the site out. The tool fills it in when nothing was read |
| `currency` | Three capital letters. A row may carry its own |
| `tax` | `included`, `excluded` or `not said`. May stay empty when no row has a price |
| `no_prices` | The page's own words, when it publishes no price at all |
| `stated_saving` | The percentage the page states, as a number, or null |
| `puts_first` | One line on what the page leads with |
| `read_again` | Only on a later run: `true` once you have read a changed page again. The tool takes it out when every text is that of last time |
| `plans` | The rows |

A row in `plans`:

| Field | What to write |
|---|---|
| `plan` | The name as the page has it |
| `kind` | `plan` or `add-on`. A fee that every customer pays on top is an `add-on` too |
| `view` | The label of the view the row comes from. `page` is the first |
| `billed` | `monthly`, `yearly`, `once`, `other`, or empty when the price is 0 or null |
| `per` | What the amount is for: `month`, `year`, `once`, `other`, `not said`, or empty when the price is 0 or null |
| `price` | The number as the page shows it, or null |
| `price_as_shown` | The price with its sign, copied. An attribute value is copied as it stands in `02_found.md` |
| `price_words` | What the page says instead of a price |
| `published` | `false` for a plan sold through sales |
| `starts_at` | `true` for a "from" price |
| `unit` | `flat` (one price, also when it covers a stated number of staff or bookings), `seat`, `usage`, `other`, or `not said` for a bare figure without a hint. May be empty when the price is 0 or null |
| `unit_words` | The page's words, such as "per user" |
| `free` | `true` for a free plan |
| `trial_days`, `trial_words` | The number, or null, and the page's words |
| `highlight` | The words of the badge, such as "Most popular" |
| `cta` | The words on the button |
| `limits` | A list, each with `label`, `as_shown` and `value`: a number, `"unlimited"`, or null for a limit in words |
| `terms` | A list of the page's words, such as "Cancel anytime" |
| `currency` | Only when it differs from that of the site |
| `note` | Anything else. A figure in it has to stand on the page |

A move:

| Field | What to write |
|---|---|
| `move` | What to do, in one sentence |
| `kind` | `say`, `test` or `ask` |
| `why` | The reason, with figures only from what it rests on |
| `rests_on` | A list of codes (`"G3"`), plans (`"Site / Plan"`) or sites (`"Site"`) |
| `first_step` | What somebody does this week |
| `watch` | What to look at while it runs. A `test` needs it |

## The columns

Sheets are CSV files that spreadsheet programs open. A cell that starts with `=`, `+`, `-` or `@` has an apostrophe in front, so that no text from a page runs as a formula. An empty cell means not known or not said.

**`plans.csv`**, one row for each row of yours:

| Column | What it holds |
|---|---|
| `site`, `role`, `plan`, `kind`, `view`, `billed` | As in your file. `role` is `own` or `rival` |
| `price_as_shown`, `price`, `currency`, `per` | The listed price |
| `per_month`, `per_year` | The price for a month and for a year |
| `worked_out` | Which of the two was worked out: `per month` or `per year` |
| `unit`, `unit_words`, `published`, `price_words`, `starts_at`, `free`, `trial_days`, `trial_words`, `highlight` | As in your file |
| `place` | The place of the plan on the page, such as "2 of 4". Empty for an add-on |
| `saving_percent`, `saving_months` | On the yearly row, worked out from the two listed prices. Below 0 when yearly billing costs more |
| `cta`, `terms`, `note` | As in your file |
| `source` | Who read the view and when, in the time of the computer with its offset. For a look: the day it was seen, or else the time it was stored, and from where |

**`limits.csv`**: `label`, `site`, `plan`, `billed`, `as_shown`, `value`.

**`sites.csv`**, one row for each site that was used:

| Column | What it holds |
|---|---|
| `site`, `role`, `state`, `address` | Which page |
| `plans`, `plans_with_price`, `add_ons` | Counts of names, not of rows. A free plan counts as one with a price |
| `free_plan`, `trial`, `trial_days`, `billing_views` | From the rows. Empty for a site without a plan row, because nothing is known |
| `entry_plan`, `entry_price`, `entry_per_month`, `entry_billed`, `entry_unit` | The cheapest published plan above 0 |
| `dearest_plan`, `dearest_price` | The dearest published plan in the same billing view |
| `not_published` | Plans without a published price, or "no price published" for a site with only `no_prices` |
| `highlighted`, `highlight_place`, `order`, `prices_ending_in_9` | Packaging |
| `units` | The units of the plans with a price. "flat, plus usage" means that an add-on is priced by usage |
| `tax` | As in your file |
| `currency` | The currency of the site, or the one that most of its rows carry |
| `largest_saving_percent`, `stated_saving_percent` | Worked out, and as the page says |
| `limit_labels`, `puts_first`, `no_prices` | From your file |
| `look_used` | From the views: `yes` when a row names a view that a browser or a person saw |

**`findings.csv`**: `code`, `kind`, `finding`, `figures`, `basis`. `method.md` explains the codes.

**`moves.csv`**: `number`, `move`, `kind`, `why`, `rests_on`, `first_step`, `watch`.

**`since-last.csv`**:

| Column | What it holds |
|---|---|
| `site`, `role` | Which site |
| `change` | `unchanged`, `text changed, same price mentions`, `price mentions changed`, `new in this run`, `not in this run`, `not read this time`, or `not compared` when the two runs share no view |
| `came`, `gone` | Amounts that are new, and amounts that left, view by view: `page: $14; yearly: $12` |
| `note` | Views that only one of the runs has |

**`changes.csv`**: `site`, `plan`, `billed`, `change` (`added`, `removed`, `changed`, `now publishes prices`, `no longer publishes prices` or `not compared`), `field` (`price`, `trial`, `highlight`, `no_prices` or `limit: ...`, empty for a whole plan or site), `before`, `after`. For `not compared`, `after` holds the reason.
