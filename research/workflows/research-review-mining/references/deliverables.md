# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The file you fill in](#the-file-you-fill-in)
- [The columns](#the-columns)
- [For other tools](#for-other-tools)

## The report

Write `review-mining.md` into the run folder. Take the numbers and quotes from `04_mining.md`. Leave out "What changed since last time" on a first run, and "Beside the rivals" and "One card for each rival" when the run has no own product or no rival. Keep every other section. The five themes are a rule of thumb.

```text
# Review mining report for [name]

[Date]. [n, the reviews to code] reviews of [n] products from [n] files, [n] coded.

**Start with this:** [one action, for example: "Show the product team the twelve quotes on calendar sync."]

## In short

[Three to five sentences. What stands out for this user and these buyers. No forecast]

## What these reviews can and cannot show

[The points from 04_mining.md, shortened if you like, with none left out. Reviewers are not a sample of all customers. Where the files came from, in the words of 04_mining.md. If the sets cover different periods, the dates of each]

## The reviews behind this

| Product | Site | How it was got | Reviews | Dates |
|---|---|---|---|---|

[Say which pasted files were not checked against an untouched copy. For a page that a tool saved, give the words that say why that is allowed. If a pasted text stops in the middle of a sentence, say whether "Show more" was opened]

## What reviewers praise

[For each product the five themes with the most reviews, or all when there are fewer, each with its count and one or two quotes. "12 of 40 coded reviews", and never "30% of customers"]

## What reviewers complain about

[The same. Say when people with a high rating fault it too]

## What reviewers wish for

[The same]

## Beside the rivals

[The clear differences. Then in the same place: that the test assumes two random samples and reviews are not that, how many pairs were tested, that number times 0.05 with the words of 04_mining.md, and whether the sites or the periods differ]

## Who else they name, and why they switched

[Counts and quotes. Keep the count of a name apart from a comparison. "not said" means that the review gives no reason: say so, and do not guess one]

## One card for each rival

[Praised for, faulted for, the clear differences, the switches between the two]

## Moves

| # | Move | Kind | Rests on | First step |
|---|---|---|---|---|

## What changed since last time

[From since-last.csv and changes.csv. The counts among the new reviews alone say more than the change of the whole]

## Limits

[What you found for each point of "Check before you use it", and which are still open]

## Open questions

[What only the owner knows, and what you assumed because no answer came]
```

## Which file is for whom

| File | Written by | For |
|---|---|---|
| `review-mining.md` | You | The owner |
| `points.csv` | finalize | The owner: every point with its quote |
| `themes.csv`, `compare.csv`, `others.csv`, `switches.csv` | finalize | The owner, for sorting and filtering |
| `reviews.csv` | finalize | The owner: one row for each review, without its text |
| `findings.csv`, `moves.csv` | finalize | The owner and whoever does the work |
| `changes.csv` | finalize, on a later run | The owner |
| `04_mining.md`, `04_mining.json` | finalize | You, for the report, and other tools |
| `02_found.md`, `reviews/` | prepare | You, before and while you code |
| `03_coding.json` | prepare, then you | finalize, and the next run |
| `since-last.csv` | prepare, on a later run | You |
| `01_reviews.json` | read, prepare | Checking, and the next run. It holds the reviews as stored, with any email address or phone number inside a text. Not for publishing or passing on |

Keep the run folder. The next run needs `01_reviews.json` and `03_coding.json`.

## The file you fill in

`03_coding.json` is the only file you edit. Fields other than these are refused, and so is a file or a review that lacks one of them.

| Field | What to write |
|---|---|
| `run` | Leave it. It ties the file to its set |
| `market` | One line on who buys |
| `themes` | A list of `theme` (1 to 40 characters, without ` / `, and not `not said` or `not named`) and `about` (1 to 200 characters). The lengths are this tool's choice |
| `others` | Names that reviews compare the product with and that are no product of the run |
| `reviews` | One entry for each review, see below |
| `moves` | At most ten, see below |
| `ask` | Questions for the owner, as plain sentences |
| `notes` | One text: your reasons, and what you found for each point to check |

An entry in `reviews`:

| Field | What to write |
|---|---|
| `id`, `product` | Leave them |
| `points` | A list of points |
| `nothing` | For a review without a point: `no detail`, `off topic`, `not readable` or `other` |
| `same_as` | The id of the review that this one repeats |

A point:

| Field | Kinds | What to write |
|---|---|---|
| `kind` | all | `praise`, `complaint`, `wish`, `comparison` or `switch` |
| `theme` | all | A label from `themes`. For a switch, the reason the review gives. `""` in a switch or a comparison that gives none: the sheets show `not said`. Never empty in the other kinds |
| `quote` | all | One passage, copied from the title or from one part |
| `pick` | all | `true` to print this quote first. May be left out |
| `other` | comparison, switch | A product of the run, or a label from `others` |
| `other_as_written` | comparison, switch | The name as the review writes it |
| `favours` | comparison | `this`, `other` or `neither` |
| `direction` | switch | `to-this` or `from-this` |

A move:

| Field | What to write |
|---|---|
| `move` | What to do, in one sentence |
| `kind` | `say`, `fix`, `answer` or `ask` |
| `why` | The reason, with figures only from what it rests on |
| `rests_on` | A list of codes (`"D2"`), counts (`"Product / kind / Theme"`) or products (`"Product"`) |
| `first_step` | What somebody does this week |

## The columns

Sheets are CSV files in UTF-8 that spreadsheet programs open. A cell that starts with `=`, `+`, `-` or `@` has an apostrophe in front. That is this tool's own precaution, meant to keep a text from running as a formula. How each program treats it was not checked. An empty cell means not known or not said. Lists in a cell are joined with `; `.

**`reviews.csv`**, one row for each review of the set:

| Column | What it holds |
|---|---|
| `id`, `product`, `role` | The review, and whether its product is `own` or `rival` |
| `site`, `how` | Where it stood, and how the file was got |
| `date`, `rating`, `scale`, `band` | `band` is `low`, `middle`, `high` or `no rating` |
| `words` | Words in title and text |
| `points`, `kinds`, `themes` | How many points, and which kinds and themes, `not said` among them |
| `nothing`, `same_as` | As in your file |
| `also_in` | Site and file of other copies that were folded into this one |
| `source_id`, `link`, `extra` | The id and link of the file, and the kept columns as `Header: value` |
| `new` | On a later run: `yes` when it was not in the last set. Empty on a first run |

**`points.csv`** and **`themes.csv`** are under "For other tools".

**`compare.csv`**, one row for each rival, kind (praise, complaint) and theme: `kind`, `theme`, `own`, `own_reviews`, `own_of`, `own_share`, `rival`, `rival_reviews`, `rival_of`, `rival_share`, `mark` (`clear`, `not clear`, `too few`), `larger` (`own`, `rival`, `same`, or empty when the mark is `too few`).

**`others.csv`**, one row for each product and each other name:

| Column | What it holds |
|---|---|
| `product`, `role`, `other` | Whose reviews, and which name. "not named" stands for switches without a name |
| `reviews_with_the_name` | Reviews to code that hold the name as a word. Empty for a label that was not counted. Give it with `--also-named` to have it counted |
| `favour_this`, `favour_other`, `favour_neither` | Reviews with such a comparison |
| `switched_to_this`, `switched_from_this` | Reviews with such a switch |

**`switches.csv`**, one row for each review, origin, goal and theme (`not said` when the review gives no reason): `review`, `product` (whose review it is), `role`, `from`, `to`, `theme`, `direction`, `other_as_written`, `quote`, `rating`, `band`, `date`, `site`.

**`findings.csv`**: `code`, `products`, `theme`, `finding`, `figures`, `basis`. `method.md` explains the codes.

**`moves.csv`**: `number`, `move`, `kind`, `why`, `rests_on`, `first_step`.

**`since-last.csv`**, one row for each product:

| Column | What it holds |
|---|---|
| `product`, `role` | Whose reviews |
| `coded_last_time` | Coded reviews of the last run, without those with `same_as` |
| `to_code_now` | Reviews in the set now. Always `carried_over` plus `new` plus `to_code_again` |
| `carried_over` | In both sets, with the coding of last time |
| `new` | Not in the last set |
| `to_code_again` | In both sets, and the coding could not be carried. `02_found.md` says why |
| `no_longer_in_the_set` | In the last set, and not in this one |
| `changed_by_writer` | Of the new ones: those with the same site and the same id or link as one that is no longer in the set |

**`changes.csv`**, one row for each product, kind and theme: `product`, `kind`, `theme`, `last_reviews`, `last_of`, `now_reviews`, `now_of`, `new_reviews`, `new_of`. The last two count the new reviews alone. The two `last_` cells are empty for a product that was not in the last run.

## For other tools

These three are kept plain, so that another tool can read them.

**`points.csv`**, one row for each point:

| Column | What it holds |
|---|---|
| `point` | A number from 1, new in each `finalize` |
| `review` | The id of the review |
| `product`, `role` | As above |
| `kind`, `theme` | As in the coding. `not said` for a switch or a comparison that gives no reason |
| `quote` | The passage as the review holds it. A leading apostrophe may have been added, see above. `04_mining.json` has it without |
| `where` | `title`, or the label of the part. `text` for a pasted review |
| `other`, `other_as_written` | For a comparison and a switch |
| `favours`, `direction` | For a comparison, and for a switch |
| `pick` | `yes` or `no` |
| `rating`, `band`, `date`, `site` | Of the review |

**`themes.csv`**, one row for each product, kind and theme that has a count:

| Column | What it holds |
|---|---|
| `product`, `role`, `kind`, `theme`, `about` | What is counted. The theme `not said` has the `about` line "The review gives no reason" |
| `reviews` | Reviews with at least one such point |
| `of` | Coded reviews of the product |
| `share` | Whole percent. Empty below 20 coded reviews |
| `low`, `middle`, `high`, `no_rating` | The same count by star band |

**`04_mining.json`** is one object. A number that is not known is `null`.

| Key | What it holds |
|---|---|
| `tool`, `version`, `today`, `made`, `fingerprint` | The run. `made` is the day of the set |
| `market`, `ask`, `notes` | From your file |
| `options` | `since`, `max_reviews`, `also_named` |
| `counts` | `products`, `files`, `to_code`, `coded`, `points`, `themes`, `findings`, `moves` |
| `cautions`, `what_it_shows` | Lists of sentences. Show them wherever the numbers are shown. Both name the first and last date of each product when the periods are not the same |
| `products` | For each: `product`, `role`, `sites`, `to_code`, `repeated`, `coded`, `with_points`, `nothing`, `stars_all_rows`, `stars_coded`, `bands`, `mean_of_the_stars_in_this_set`, `scale`, `from`, `to` |
| `files` | For each: `product`, `name`, `site`, `how`, `allowed_by`, `note`, `read_on`, `raw`, `rows` |
| `theme_list` | The themes with their `about` lines, without `not said` |
| `themes`, `compare`, `others`, `switches`, `reviews`, `points`, `findings`, `moves` | The rows of the sheets of the same name |
| `tested` | `pairs` tested, `clear` ones, and `could_pass_by_chance`: `pairs` times 0.05, rounded to one decimal. About that many would pass the line on average if no two products differed and the assumptions of the test held. It is no ceiling, whatever its name suggests |
| `changes`, `previous_made` | On a later run. `null` and empty on a first one |
